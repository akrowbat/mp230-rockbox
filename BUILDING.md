# Building `rockbox-n177-firm.bin`

The public firmware payload (`dist/rockbox-n177-firm.bin`) is built from the
complete source tree in [`rockbox/`](rockbox/) — no vendor code is involved.

## Requirements

- Linux build host with Python 3, C compiler/make for the host tools
  (`build-essential`, `bzip2`, `xz-utils`, etc.; see Rockbox docs)
- Arm GNU toolchain, tested with **10.3-2021.10** (the same version pinned by
  upstream `tools/yp3/release.sh`):

  ```
  https://developer.arm.com/-/media/Files/downloads/gnu-rm/10.3-2021.10/gcc-arm-none-eabi-10.3-2021.10-x86_64-linux.tar.bz2
  SHA-256: 97dbb4f019ad1650b732faffcc881689cedc14e2b7ee863d390e0a41ef16c9a3
  ```

  Set `TC` to the compiler prefix (ending with `arm-none-eabi-`), e.g.:

  ```sh
  export TC=$PWD/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
  ```

## One-command build

From the repository root:

```sh
tools/build_firmware.sh
# or: tools/build_firmware.sh /path/to/rockbox-n177-firm.bin
```

The script configures an out-of-tree build in `build/`, builds
`rockbox.elf` and `lib/rbcodec/codecs/xip/codecs.flash` with
`-DYP3_RECOVERY_WATCHDOG -DYP3_BOARD_N177`, then runs
`tools/package_firmware.py` to create the 1,318,912-byte FIRM payload.

Environment variables:

- `TC` — Arm GNU compiler prefix (default `arm-none-eabi-`)
- `BUILD_DIR` — build directory (default `build/`)
- `JOBS` — parallel make jobs
- `VERSION` — Rockbox version string (default pinned to
  `4c411d16b2M-261217`, the string embedded in the tested release binary)

## Manual equivalent

```sh
export VERSION=4c411d16b2M-261217
mkdir -p build && cd build
../rockbox/tools/configure --no-ccache \
    --compiler-prefix="$TC" --target=yp3 --ram=1 --rbdir=/.rockbox --type=N
make -j"$(nproc)" \
    "$PWD/rockbox.elf" \
    "$PWD/lib/rbcodec/codecs/xip/codecs.flash" \
    EXTRA_DEFINES="-DYP3_RECOVERY_WATCHDOG -DYP3_BOARD_N177"
cd ..
python3 tools/package_firmware.py \
    build/rockbox.elf build/lib/rbcodec/codecs/xip/codecs.flash \
    dist/rockbox-n177-firm.bin
```

With the pinned `VERSION` and the pinned Arm GNU 10.3-2021.10 toolchain, a
clean rebuild of this source tree produces the exact release FIRM payload
(SHA-256 `d352ca4d1f9d63070b673e0f48c29ab6d6ef7b7d125d746552156cebc65f1559`).
`version.sh` embeds the version string in the binary, so building without
the pin yields a functionally equivalent image with a different build
version/hash.

Notes:

- Build the `rockbox.elf` target directly (as above) or expect the upstream
  build's final `SCRAMBLE YP3-UNIMPLEMENTED-IMAGE` error after `make bin`;
  the ELF is produced before that step.
- The XIP codecs are required for MP3 (`mpa`), AAC, Vorbis, Opus and WMA;
  `package_firmware.py` verifies the codec directory is present.
- `tools/verify_release.py` validates `dist/` checksums, FIRM CRCs, the XIP
  codec directory and the card archive before publishing a release.

## Source history

[`rockbox/`](rockbox/) is the complete source snapshot used for the release
(no `.git` history inside it). It is based on the upstream YP3 port snapshot
`822b9f5e99` (2026-11-21) plus the N177 changes described in
[`docs/porting-notes.md`](docs/porting-notes.md). See
[`docs/upstream.md`](docs/upstream.md) for upstream links and PR notes.
