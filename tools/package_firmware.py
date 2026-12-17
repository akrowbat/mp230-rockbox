#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Package rockbox.elf + XIP codecs.flash into the GPL FIRM flash payload.

Usage: package_firmware.py ROCKBOX_ELF CODECS_FLASH OUT.bin

The 1,318,912-byte output is the flash region [0xE000, 0x150000): the 0x30
byte FIRM header, the Rockbox sections with the early SRAM mirror, and the
XIP codec area at flash 0xE0000..0x150000.  It contains no vendor bootloader
bytes.  The source is the Rockbox tree in this repository.

The Arm GNU toolchain prefix comes from $TC (default arm-none-eabi-).
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import n177_install as n177  # noqa: E402


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    elf = pathlib.Path(sys.argv[1]).resolve()
    codecs = pathlib.Path(sys.argv[2]).resolve()
    out = pathlib.Path(sys.argv[3])
    for p in (elf, codecs):
        if not p.is_file():
            raise SystemExit(f"missing input: {p}")
    codec_data = codecs.read_bytes()
    if len(codec_data) != n177.CODEC_AREA_SIZE:
        raise SystemExit(f"{codecs}: expected {n177.CODEC_AREA_SIZE:#x} bytes, "
                         f"got {len(codec_data):#x}")
    with tempfile.TemporaryDirectory(prefix="n177-pkg-") as td:
        tmp = pathlib.Path(td)
        base = tmp / "base.bin"
        base.write_bytes(b"\xff" * n177.IMAGE_SIZE)
        full = tmp / "full.bin"
        env = os.environ.copy()
        p = subprocess.run([sys.executable, str(ROOT / "rockbox/tools/yp3/package.py"),
                            str(elf), str(base), str(full)],
                           env=env, capture_output=True, text=True)
        if p.returncode != 0:
            sys.stderr.write(p.stdout + p.stderr)
            raise SystemExit("package.py failed")
        print(p.stdout.strip())
        img = bytearray(full.read_bytes())
    img[n177.CODEC_AREA_ABS:n177.CODEC_AREA_ABS + n177.CODEC_AREA_SIZE] = codec_data
    firm = bytes(img[n177.FIRM_START:n177.FIRM_START + n177.FIRM_ASSET_SIZE])
    n177.validate_firmware_asset(firm, str(out))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(firm)
    print(f"wrote {out} ({len(firm)} bytes)")
    print(f"sha256: {hashlib.sha256(firm).hexdigest()}")


if __name__ == "__main__":
    main()
