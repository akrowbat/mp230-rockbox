#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Backup, build, flash and restore Rockbox on the N177 / MP230 (SL6801).

This tool deliberately does NOT contain or download any vendor firmware.
To build a flashable image for a fresh stock N177 (1.6.23) device you need:

  * a backup of your own device flash (made with the ``backup`` command), and
  * your own copy of OpenPod's 2.0.43 factory-reset update ``fr-update.up``
    (the payload is overlaid locally; see INSTALL.md).

The Rockbox firmware payload comes from the release asset
``dist/rockbox-n177-firm.bin`` (GPL source is in this repository).

Flashing talks to the device through ilyakurdyukov/smartlink_flash's
``smtlink_dump`` (build/fetch it separately; pass --smtlink or set SMTLINK).
Every written 4 KiB sector is read back and verified; settings/NVRAM at
0x1FC000..0x200000 are left alone unless --full is requested.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_FIRMWARE = REPO_ROOT / "dist" / "rockbox-n177-firm.bin"
DEFAULT_CARD_ARCHIVE = REPO_ROOT / "dist" / "rockbox-n177-card.tar.xz"

IMAGE_SIZE = 2 * 1024 * 1024
SETTINGS_START = 0x1FC000
FIRM_START = 0xE000
FIRM_LEN_OFFSET = 0xD018
FIRM_CRC_OFFSET = 0xD01C
FIRM_ASSET_SIZE = 0x142000
CODEC_AREA_ABS = 0xE0000
CODEC_AREA_REL = CODEC_AREA_ABS - FIRM_START
CODEC_AREA_SIZE = 0x70000
CODEC_DIR_MAGIC = 0x44435850  # CODEC_XIP_DIR_MAGIC
VENDOR_UPDATE_OFFSET = 0x100
VENDOR_UPDATE_SPAN = 0x1A3038
VENDOR_UPDATE_SHA256 = "82f0ae8c71a604f900c8d4aa235c046b91250f346e9623835daf8aecb29c35c8"
FIRM_RELEASE_SHA256 = "d352ca4d1f9d63070b673e0f48c29ab6d6ef7b7d125d746552156cebc65f1559"
CARD_RELEASE_SHA256 = "d0d67be6c4bf08235009e1f44d52aa1caee839f99d58544cf447572be402507f"
DEVICE_ID = "301a:2800"

# Loader-resident display-driver geometry edits for the N177 ST7735S panel
# (inside the 2.0.43 loader's LCD clone; 16 bytes).  The script verifies the
# expected original bytes before changing them.
LOADER_EDITS = {
    0x79EA: (0x00, 0x08),
    0x7A0C: (0xA0, 0xA8),
    0x7A18: (0x00, 0x08),
    0x7A50: (0xE0, 0xE8),
    0x7A54: (0x60, 0x68),
    0x7A58: (0x20, 0x28),
    0x7A5C: (0xC0, 0xC8),
    0x7A60: (0x40, 0x48),
    0x7A64: (0x80, 0x88),
    0x7A98: (0xE0, 0x80),
    0x7A99: (0x01, 0x00),
    0x7A9A: (0x40, 0xA0),
    0x7A9B: (0x01, 0x00),
    0x7ABF: (0xF4, 0xF0),
    0x7AC1: (0x73, 0x03),
    0x7AC2: (0xF0, 0x80),
}


def crc16(data: bytes, init: int = 0xFFFF) -> int:
    c = init
    for b in data:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) if (c & 0x8000) else (c << 1)
        c &= 0xFFFF
    return c


def fail(msg: str) -> "NoReturn":
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(2)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_file(path: str, label: str = "file") -> bytes:
    p = pathlib.Path(path)
    try:
        return p.read_bytes()
    except OSError as e:
        fail(f"cannot read {label} {p}: {e}")


def validate_firmware_asset(data: bytes, name: str = "firmware") -> None:
    if len(data) != FIRM_ASSET_SIZE:
        fail(f"{name}: expected {FIRM_ASSET_SIZE} bytes, got {len(data)}")
    if data[:4] != struct.pack("<I", 0x30):
        fail(f"{name}: bad FIRM header length field")
    crc = struct.unpack_from("<I", data, 0x1C)[0]
    if crc16(data[0x30:0x1030]) != crc:
        fail(f"{name}: FIRM header CRC mismatch")
    if data[0x10:0x18] != struct.pack("<II", 0x00804C00, 0x00804C01):
        fail(f"{name}: unexpected FIRM load/entry fields")
    area = data[CODEC_AREA_REL:CODEC_AREA_REL + CODEC_AREA_SIZE]
    d = area[CODEC_AREA_SIZE - 0x100:CODEC_AREA_SIZE - 0x100 + 0x100]
    magic, count = struct.unpack_from("<II", d, 0)
    if magic != CODEC_DIR_MAGIC or count != 5:
        fail(f"{name}: missing/invalid XIP codec directory (magic={magic:#x}, count={count})")
    names = [d[8 + i * 16:8 + i * 16 + 12].split(b"\0")[0].decode("ascii", "replace")
             for i in range(count)]
    if sorted(names) != ["aac", "mpa", "opus", "vorbis", "wma"]:
        fail(f"{name}: unexpected XIP codecs: {names}")
    for i in range(count):
        _, addr = struct.unpack_from("<12sI", d, 8 + i * 16)
        off = addr - 0xC00000 - 0xE0000
        if off < 0 or off >= CODEC_AREA_SIZE:
            fail(f"{name}: codec {names[i]} address out of range")


def validate_full_image(data: bytes, name: str = "image") -> None:
    if len(data) != IMAGE_SIZE:
        fail(f"{name}: expected 2 MiB, got {len(data)}")
    loader_off, loader_len = struct.unpack_from("<II", data, 0x0C)
    if loader_off + loader_len > len(data):
        fail(f"{name}: invalid loader geometry")
    if crc16(data[loader_off:loader_off + loader_len]) != struct.unpack_from("<I", data, 0x14)[0]:
        fail(f"{name}: loader CRC mismatch")
    if crc16(data[:0x5C]) != struct.unpack_from("<I", data, 0x5C)[0]:
        fail(f"{name}: boot-header CRC mismatch")
    firm_at = 0xE000
    validate_firmware_asset(data[firm_at:firm_at + FIRM_ASSET_SIZE], name)
    firm_len = struct.unpack_from("<I", data, FIRM_LEN_OFFSET)[0]
    if firm_len <= FIRM_ASSET_SIZE or 0xE000 + firm_len > len(data):
        fail(f"{name}: bad FIRM partition length")
    if crc16(data[0xE000:0xE000 + firm_len]) != struct.unpack_from("<I", data, FIRM_CRC_OFFSET)[0]:
        fail(f"{name}: FIRM partition CRC mismatch")


def apply_loader_edits(img: bytearray) -> None:
    for off, (old, new) in LOADER_EDITS.items():
        if img[off] != old:
            fail(f"loader edit at 0x{off:04X}: expected byte 0x{old:02X}, got 0x{img[off]:02X} "
                 "(base image is not the expected 2.0.43 update)")
        img[off] = new
    loader_off, loader_len = struct.unpack_from("<II", img, 0x0C)
    struct.pack_into("<I", img, 0x14, crc16(img[loader_off:loader_off + loader_len]))
    struct.pack_into("<I", img, 0x5C, crc16(img[:0x5C]))


def build_2m_image(backup: bytes, vendor_update: bytes, firmware: bytes,
                   vendor_sha256: str) -> bytes:
    if len(backup) != IMAGE_SIZE:
        fail("backup must be a 2 MiB flash dump")
    if vendor_sha256 != "skip" and sha256(vendor_update) != vendor_sha256.lower():
        fail("vendor update SHA-256 does not match the expected OpenPod 2.0.43 "
             f"payload ({VENDOR_UPDATE_SHA256}); pass --vendor-sha256 skip only if you "
             "are sure this is the right image")
    validate_firmware_asset(firmware, "firmware asset")
    if len(vendor_update) < VENDOR_UPDATE_OFFSET + VENDOR_UPDATE_SPAN:
        fail("vendor update is too short or not an fr-update.up payload")
    payload = vendor_update[VENDOR_UPDATE_OFFSET:]
    img = bytearray(backup)
    img[:VENDOR_UPDATE_SPAN] = payload[:VENDOR_UPDATE_SPAN]
    apply_loader_edits(img)
    img[FIRM_START:FIRM_START + FIRM_ASSET_SIZE] = firmware
    firm_len = struct.unpack_from("<I", img, FIRM_LEN_OFFSET)[0]
    if firm_len <= FIRM_ASSET_SIZE or 0xE000 + firm_len > IMAGE_SIZE:
        fail("unexpected FIRM partition length in vendor base")
    struct.pack_into("<I", img, FIRM_CRC_OFFSET, crc16(img[0xE000:0xE000 + firm_len]))
    validate_full_image(bytes(img), "assembled image")
    return bytes(img)


def find_smtlink(explicit: str | None) -> pathlib.Path:
    candidates = []
    if explicit:
        candidates.append(pathlib.Path(explicit))
    if os.environ.get("SMTLINK"):
        candidates.append(pathlib.Path(os.environ["SMTLINK"]))
    for name in ("smtlink_dump",):
        w = shutil.which(name)
        if w:
            candidates.append(pathlib.Path(w))
    candidates += [
        REPO_ROOT / "smartlink_flash" / "smtlink_dump",
        pathlib.Path.cwd() / "smartlink_flash" / "smtlink_dump",
    ]
    for p in candidates:
        if p.is_file() and os.access(p, os.X_OK):
            return p
    fail("smtlink_dump not found (build/fetch "
         "https://github.com/ilyakurdyukov/smartlink_flash and pass --smtlink PATH "
         "or set SMTLINK)")


def smt_run(smt: pathlib.Path, args: list[str], timeout: int = 240) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([str(smt), "--id", DEVICE_ID] + args,
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        fail(f"smtlink_dump timed out: {' '.join(args)}")


def require_rom_usb(smt: pathlib.Path, tmp: pathlib.Path) -> bytes:
    out = tmp / "now.bin"
    r = smt_run(smt, ["init", "flash_id", "read_flash", "0", "2M", str(out)], timeout=180)
    if r.returncode != 0 or not out.exists() or len(out.read_bytes()) != IMAGE_SIZE:
        fail("could not read 2 MiB flash from 301a:2800. Put the player in ROM USB "
             "mode (switch OFF, unplug, plug while holding the boot key: UP on the "
             "1.6.23 loader, RIGHT on the 2.0.43 loader) and check lsusb.")
    return out.read_bytes()


def flash_bytes(smt: pathlib.Path, target: bytes, limit: int) -> None:
    if len(target) != IMAGE_SIZE:
        fail("target image must be 2 MiB")
    with tempfile.TemporaryDirectory(prefix="n177-flash-") as td:
        tmp = pathlib.Path(td)
        cur = require_rom_usb(smt, tmp)
        sectors = [s for s in range(0, limit, 0x1000)
                   if cur[s:s + 0x1000] != target[s:s + 0x1000]]
        print(f"{len(sectors)} sector(s) differ below 0x{limit:x}; writing with readback verification")
        for i, s in enumerate(sectors, 1):
            tag = f"0x{s:06X}"
            pf = tmp / f"w_{tag}.bin"
            gf = tmp / f"r_{tag}.bin"
            pf.write_bytes(target[s:s + 0x1000])
            ok = False
            for attempt in (1, 2):
                try:
                    if gf.exists():
                        gf.unlink()
                except OSError:
                    pass
                r = smt_run(smt, ["write_flash", f"0x{s:X}", "0", "0x1000", str(pf),
                                  "read_flash", f"0x{s:X}", "0x1000", str(gf)], timeout=60)
                if r.returncode == 0 and gf.exists() and gf.read_bytes() == target[s:s + 0x1000]:
                    ok = True
                    break
            if not ok:
                fail(f"sector {tag} write/readback verification failed (attempt {attempt})")
            if i == len(sectors) or i % 16 == 0:
                print(f"  [{i}/{len(sectors)}] {tag} ok", flush=True)
        aft = tmp / "after.bin"
        r = smt_run(smt, ["read_flash", "0", "2M", str(aft)], timeout=180)
        if r.returncode != 0 or not aft.exists() or len(aft.read_bytes()) != IMAGE_SIZE:
            fail("final flash readback failed")
        aft_data = aft.read_bytes()
        if aft_data[:limit] != target[:limit]:
            bad = next(i for i in range(limit) if aft_data[i] != target[i])
            fail(f"final verification failed at 0x{bad:x}")
        print(f"DONE: flash matches target below 0x{limit:x}")


def cmd_backup(args: argparse.Namespace) -> None:
    smt = find_smtlink(args.smtlink)
    out = pathlib.Path(args.out)
    if out.exists() and not args.force:
        fail(f"{out} already exists (use --force to overwrite)")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="n177-backup-") as td:
        tmp = pathlib.Path(td)
        data = require_rom_usb(smt, tmp)
    out.write_bytes(data)
    print(f"backup written: {out} ({len(data)} bytes)")
    print(f"sha256: {sha256(data)}")
    print("Keep this file safe: restore needs your own backup.")


def cmd_build_image(args: argparse.Namespace) -> None:
    backup = read_file(args.backup, "backup")
    vendor = read_file(args.vendor_update, "vendor update")
    firmware_path = pathlib.Path(args.firmware)
    firmware = read_file(args.firmware, "firmware asset")
    if (firmware_path.resolve() == DEFAULT_FIRMWARE.resolve()
            and sha256(firmware) != FIRM_RELEASE_SHA256):
        fail("release firmware asset checksum mismatch; re-download it or run "
             "tools/verify_release.py")
    img = build_2m_image(backup, vendor, firmware, args.vendor_sha256)
    out = pathlib.Path(args.out)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(img)
    except OSError as e:
        fail(f"cannot write {out}: {e}")
    print(f"built {out} ({len(img)} bytes)")
    print(f"sha256: {sha256(img)}")
    print("next: enter ROM USB and run: n177_install.py flash --image " + str(out))


def cmd_flash(args: argparse.Namespace) -> None:
    smt = find_smtlink(args.smtlink)
    image = read_file(args.image, "image")
    validate_full_image(image, args.image)
    flash_bytes(smt, image, SETTINGS_START)
    print("Settings/NVRAM at 0x1FC000+ were not touched.")


def cmd_restore(args: argparse.Namespace) -> None:
    smt = find_smtlink(args.smtlink)
    backup = read_file(args.backup, "backup")
    if len(backup) != IMAGE_SIZE:
        fail("backup must be 2 MiB")
    limit = IMAGE_SIZE if args.full else SETTINGS_START
    flash_bytes(smt, backup, limit)
    if not args.full:
        print("Settings/NVRAM at 0x1FC000+ were not touched (use --full to restore them).")


def cmd_verify(args: argparse.Namespace) -> None:
    data = read_file(args.image, "image")
    if len(data) == FIRM_ASSET_SIZE:
        validate_firmware_asset(data, args.image)
        digest = sha256(data)
        print(f"OK: firmware asset {len(data)} bytes sha256 {digest}")
        if digest != FIRM_RELEASE_SHA256:
            print(f"note: sha256 differs from the release asset ({FIRM_RELEASE_SHA256})")
    elif len(data) == IMAGE_SIZE:
        validate_full_image(data, args.image)
        print(f"OK: full image {len(data)} bytes sha256 {sha256(data)}")
    else:
        fail("expected 0x142000-byte firmware asset or 2 MiB full image")


def cmd_card(args: argparse.Namespace) -> None:
    archive = pathlib.Path(args.archive)
    dest = pathlib.Path(args.dest)
    if not archive.is_file():
        fail(f"archive not found: {archive}")
    if not dest.is_dir():
        fail(f"destination is not a directory: {dest}")
    if (archive.resolve() == DEFAULT_CARD_ARCHIVE.resolve()
            and sha256_file(archive) != CARD_RELEASE_SHA256):
        fail("release card archive checksum mismatch; re-download it or run "
             "tools/verify_release.py")
    dest_root = dest.resolve()
    try:
        with tarfile.open(archive, "r:xz") as tf:
            members = tf.getmembers()
            for m in members:
                n = m.name
                if not (n == ".rockbox" or n.startswith(".rockbox/")):
                    fail(f"unexpected path in card archive: {n}")
                if not (m.isfile() or m.isdir()):
                    fail(f"unsupported tar member: {n}")
                if m.issym() or m.islnk():
                    fail(f"unsafe tar member: {n}")
                p = pathlib.PurePosixPath(n)
                if p.is_absolute() or ".." in p.parts:
                    fail(f"unsafe tar member: {n}")
                target = dest_root.joinpath(*p.parts)
                try:
                    target.relative_to(dest_root)
                except ValueError:
                    fail(f"unsafe tar member: {n}")
            for m in members:
                target = dest_root.joinpath(*pathlib.PurePosixPath(m.name).parts)
                if m.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    src = tf.extractfile(m)
                    if src is None:
                        fail(f"cannot extract tar member: {m.name}")
                    with src, target.open("wb") as out:
                        shutil.copyfileobj(src, out)
                    os.chmod(target, 0o755 if (m.mode & 0o111) else 0o644)
    except (tarfile.TarError, OSError) as e:
        fail(f"cannot extract card archive: {e}")
    print(f"extracted {archive.name} into {dest} (expected {dest / '.rockbox'})")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_smt(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--smtlink", help="path to smartlink_flash smtlink_dump")

    sp = sub.add_parser("backup", help="read and save this device's 2 MiB flash")
    add_smt(sp)
    sp.add_argument("--out", required=True, help="output backup .bin")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_backup)

    sp = sub.add_parser("build-image", help="build a 2 MiB flashable image locally")
    sp.add_argument("--backup", required=True, help="your 2 MiB dump from `backup`")
    sp.add_argument("--vendor-update", required=True,
                    help="OpenPod 2.0.43 factory-reset fr-update.up (not distributed here)")
    sp.add_argument("--vendor-sha256", default=VENDOR_UPDATE_SHA256,
                    help="expected SHA-256 of the vendor update, or 'skip'")
    sp.add_argument("--firmware", default=str(DEFAULT_FIRMWARE),
                    help="Rockbox FIRM asset (default: dist/rockbox-n177-firm.bin)")
    sp.add_argument("--out", required=True, help="output 2 MiB image")
    sp.set_defaults(func=cmd_build_image)

    sp = sub.add_parser("flash", help="write a built image via ROM USB with verification")
    add_smt(sp)
    sp.add_argument("--image", default="n177-rockbox-2M.bin")
    sp.set_defaults(func=cmd_flash)

    sp = sub.add_parser("restore", help="restore the 2.0.43/1.6.23 flash from a backup")
    add_smt(sp)
    sp.add_argument("--backup", required=True)
    sp.add_argument("--full", action="store_true",
                    help="also restore settings/NVRAM 0x1FC000..0x200000")
    sp.set_defaults(func=cmd_restore)

    sp = sub.add_parser("verify", help="validate a FIRM asset or full 2 MiB image")
    sp.add_argument("--image", required=True)
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("install-card", help="extract the card archive to an SD-card root")
    sp.add_argument("--archive", default=str(DEFAULT_CARD_ARCHIVE))
    sp.add_argument("--dest", required=True, help="root of mounted SD card")
    sp.set_defaults(func=cmd_card)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
