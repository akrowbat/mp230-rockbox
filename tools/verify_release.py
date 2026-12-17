#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check dist/ assets, repository contents and hygiene before publishing."""
from __future__ import annotations

import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tarfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import n177_install as n177  # noqa: E402

EXPECTED_ASSETS = {
    "rockbox-n177-firm.bin": n177.FIRM_RELEASE_SHA256,
    "rockbox-n177-card.tar.xz": n177.CARD_RELEASE_SHA256,
}

REQUIRED_ROOT_FILES = (
    "README.md",
    "INSTALL.md",
    "RECOVERY.md",
    "BUILDING.md",
    "CREDITS.md",
    "RELEASE_NOTES.md",
    "LICENSE",
    "tools/n177_install.py",
    "tools/build_firmware.sh",
    "tools/package_firmware.py",
    "rockbox/tools/configure",
    "rockbox/firmware/target/arm/sl6801/yp3/button-yp3.c",
    "rockbox/docs/COPYING",
    ".github/workflows/release.yml",
)


def release_paths() -> list[pathlib.PurePosixPath]:
    """Return tracked + untracked-not-ignored paths, or all files without git."""
    if (ROOT / ".git").exists():
        try:
            out = subprocess.check_output(
                ["git", "-C", str(ROOT), "ls-files", "-z", "--cached",
                 "--others", "--exclude-standard"],
                stderr=subprocess.DEVNULL)
            return [pathlib.PurePosixPath(p.decode())
                    for p in out.split(b"\0") if p]
        except (OSError, subprocess.CalledProcessError):
            pass
    paths = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            p = pathlib.Path(base) / name
            paths.append(pathlib.PurePosixPath(p.relative_to(ROOT).as_posix()))
    return paths


def check_repository() -> None:
    for rel in REQUIRED_ROOT_FILES:
        if not (ROOT / rel).is_file():
            raise SystemExit(f"missing required source file: {rel}")
    if (ROOT / "rockbox" / ".git").exists():
        raise SystemExit("rockbox/ must not contain a nested .git directory")

    paths = release_paths()
    if not any(p.parts and p.parts[0] == "rockbox" for p in paths):
        raise SystemExit("rockbox/ source tree is missing from the release files")

    forbidden_exact = {
        "fr-update.up", "n177-rockbox-2M.bin", "rockbox-n177-2M.bin",
        "stock-2M.bin", "stock-backup.bin", "smtlink_dump",
    }
    forbidden_root_dirs = {
        "artifacts", "backup", "backups", "smartlink_flash", "rockslop-cli",
    }
    for p in paths:
        if p.suffix == ".up" or p.name in forbidden_exact:
            raise SystemExit(f"forbidden/private/vendor file in repo: {p}")
        if p.parts and p.parts[0] in forbidden_root_dirs:
            raise SystemExit(f"forbidden/private/vendor directory in repo: {p.parts[0]}")
    print(f"repository hygiene OK: {len(paths)} release files checked")


def check_dist() -> None:
    dist = ROOT / "dist"
    sums_path = dist / "SHA256SUMS"
    if not sums_path.is_file():
        raise SystemExit("dist/SHA256SUMS missing")
    sums = {}
    for line in sums_path.read_text().splitlines():
        if not line.strip():
            continue
        m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line.strip())
        if not m:
            raise SystemExit(f"bad SHA256SUMS line: {line!r}")
        digest, name = m.groups()
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise SystemExit(f"unsafe SHA256SUMS filename: {name!r}")
        if name in sums:
            raise SystemExit(f"duplicate SHA256SUMS entry: {name}")
        p = dist / name
        if not p.is_file():
            raise SystemExit(f"missing asset: {p}")
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != digest:
            raise SystemExit(f"{name}: sha256 mismatch ({got} != {digest})")
        sums[name] = digest
        print(f"sha256 OK: {name}")

    for name, expected in EXPECTED_ASSETS.items():
        if sums.get(name) != expected:
            raise SystemExit(f"dist/SHA256SUMS does not match pinned release hash for {name}")

    firw = dist / "rockbox-n177-firm.bin"
    n177.validate_firmware_asset(firw.read_bytes(), str(firw))
    print("firmware payload OK")

    archive = dist / "rockbox-n177-card.tar.xz"
    count = 0
    seen = set()
    with tarfile.open(archive, "r:xz") as tf:
        for m in tf.getmembers():
            n = m.name
            if not (n == ".rockbox" or n.startswith(".rockbox/")):
                raise SystemExit(f"unexpected member in card archive: {n}")
            if not (m.isfile() or m.isdir()) or m.issym() or m.islnk():
                raise SystemExit(f"unsupported/unsafe tar member: {n}")
            p = pathlib.PurePosixPath(n)
            if p.is_absolute() or ".." in p.parts:
                raise SystemExit(f"unsafe member in card archive: {n}")
            if n == ".rockbox/debug" or n.startswith(".rockbox/debug/") or "/debug/" in n:
                raise SystemExit(f"debug directory must not be shipped: {n}")
            seen.add(n)
            if m.isfile():
                count += 1
    required = (
        ".rockbox/docs/COPYING.txt",
        ".rockbox/docs/LICENSES.txt",
        ".rockbox/fonts/COPYING-fonts.txt",
        ".rockbox/codecs",
        ".rockbox/licenses",
        ".rockbox/licenses/apps/LICENSE.rockgpt-weights.txt",
    )
    for req in required:
        if req not in seen:
            raise SystemExit(f"card archive missing {req}")
    print(f"card archive OK: {count} files")
    print("release verification passed")


def main() -> None:
    check_repository()
    check_dist()


if __name__ == "__main__":
    main()
