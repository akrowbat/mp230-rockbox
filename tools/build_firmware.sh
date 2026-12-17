#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Build the GPL Rockbox firmware payload (core + XIP codecs) for the N177.
#
# Requirements:
#   * Python 3 and a C toolchain for the host build (gcc, make, etc.)
#   * Arm GNU toolchain 10.3-2021.10 recommended (set TC to its prefix,
#     e.g. TC=$PWD/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-)
#   * optionally JOBS=N
#
# Usage: tools/build_firmware.sh [OUT_FIRM]
# Default output: dist/rockbox-n177-firm.bin
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SRC="$ROOT/rockbox"
OUT=${1:-"$ROOT/dist/rockbox-n177-firm.bin"}
TC=${TC:-arm-none-eabi-}
BUILD=${BUILD_DIR:-"$ROOT/build"}
JOBS=${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}
DEFINES="-DYP3_RECOVERY_WATCHDOG -DYP3_BOARD_N177"
# The tested release binary embeds this Rockbox version string. Pin it so a
# clean source rebuild reproduces dist/rockbox-n177-firm.bin byte-for-byte.
VERSION=${VERSION:-4c411d16b2M-261217}
export VERSION

case "$TC" in
    */*) CC="$TC"gcc; PREFIX="$TC" ;;
    *)   CC=$(command -v "${TC}gcc" || true); PREFIX="${CC%gcc}" ;;
esac
if [ -z "$CC" ] || [ ! -x "$CC" ]; then
    echo "build_firmware.sh: ${TC}gcc not found; set TC to the Arm GNU toolchain prefix" >&2
    exit 1
fi
export TC="$PREFIX"

mkdir -p "$BUILD" "$(dirname "$OUT")"
cd "$BUILD"
if [ ! -f Makefile ]; then
    "$SRC/tools/configure" --no-ccache --compiler-prefix="$PREFIX" \
        --target=yp3 --ram=1 --rbdir=/.rockbox --type=N
fi
echo "building rockbox.elf and XIP codecs in $BUILD ..."
make -j"$JOBS" "$BUILD/rockbox.elf" "$BUILD/lib/rbcodec/codecs/xip/codecs.flash" \
    EXTRA_DEFINES="$DEFINES"
python3 "$ROOT/tools/package_firmware.py" \
    "$BUILD/rockbox.elf" "$BUILD/lib/rbcodec/codecs/xip/codecs.flash" "$OUT"
