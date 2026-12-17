# Rockbox for the MP230 / N177 (Smartlink SL6801)

Unofficial source-level port of Rockbox to the **N177 / MP230** MP3 player
(Smartlink/JointsBee SL6801, 2 × Cortex-M4F, 2 MiB SPI NOR, 128×160 ST7735S
LCD, 5-button d-pad + centre, physical slide power switch).

This repository contains the complete patched Rockbox source, the tools to
back up and flash the device over its ROM USB mode, and prebuilt GPL release
assets. No N177/MP230 or OpenPod vendor firmware images are redistributed
here.

## Status

Tested on an N177/MP230 with the ST7735S panel and `N177_yp3_1.6.23` stock
firmware, converted to the 2.0.43 boot baseline. Verified on hardware:

- flash boot from battery (no "Battery empty!" shutdown)
- ST7735S display, Rockbox splash/theme/menu
- Up / Down / Left / Right / Select navigation
- PMU battery measurement, charger setup and charge-current handling
- USB mass storage (`1209:0001`, class 8, two bulk endpoints)
- playback of WAV/APE/FLAC and the flash-resident XIP codecs
  MP3, AAC, Vorbis, **Opus** and WMA

Only N177/MP230 boards matching the hardware described in
[`docs/hardware.md`](docs/hardware.md) are supported. Flashing the wrong
board/image can brick the player; always make and keep your own backup.

## Quick start

Read [`INSTALL.md`](INSTALL.md) in full first. In short:

```sh
# 0. Verify the checked-in release assets (optional but recommended)
(cd dist && sha256sum -c SHA256SUMS)

# 1. Get flashing tools; enter ROM USB (301a:2800) on the player
git clone https://github.com/ilyakurdyukov/smartlink_flash
make -C smartlink_flash
export SMTLINK=$PWD/smartlink_flash/smtlink_dump

# 2. Back up your own device (2 MiB)
python3 tools/n177_install.py backup --out backups/stock-n177.bin

# 3. Build a flash image locally. You supply your own OpenPod 2.0.43
#    fr-update.up; the script verifies its SHA-256 before using it.
python3 tools/n177_install.py build-image \
    --backup backups/stock-n177.bin \
    --vendor-update fr-update.up \
    --out n177-rockbox-2M.bin

# 4. Enter ROM USB again and flash with per-sector verification
python3 tools/n177_install.py flash --image n177-rockbox-2M.bin

# 5. Extract the card files to the SD-card root, then switch ON
python3 tools/n177_install.py install-card \
    --archive dist/rockbox-n177-card.tar.xz --dest /media/$USER/CARD
```

The flashing tool writes only sectors below `0x1FC000`, preserving the
settings/NVRAM area at `0x1FC000..0x200000`. Keep your backup; recovery and
restore instructions are in [`RECOVERY.md`](RECOVERY.md).

## Release files

- **`dist/rockbox-n177-firm.bin`** — GPL firmware payload for flash
  `[0xE000, 0x150000)` (`0x142000` bytes), containing the Rockbox core and
  the XIP codecs (AAC/MPA/Vorbis/Opus/WMA). SHA-256:
  `d352ca4d1f9d63070b673e0f48c29ab6d6ef7b7d125d746552156cebc65f1559`.
- **`dist/rockbox-n177-card.tar.xz`** — `.rockbox` card tree (themes,
  plugins, fonts, licenses, normal `codecs/`). Extract it at the SD-card root.
  SHA-256 is in [`dist/SHA256SUMS`](dist/SHA256SUMS).
- **`dist/SHA256SUMS`** — checksums for both files. Verify with
  `(cd dist && sha256sum -c SHA256SUMS)`.

The vendor 2.0.43 bootloader/update (`fr-update.up`) is **not** included.
The installer builds the 2 MiB flash image locally from your own backup plus
your own copy of that update, then inserts the GPL firmware payload.

## Building from source

The full modified Rockbox tree is in [`rockbox/`](rockbox/). It is based on
the YP3 port source snapshot `822b9f5e99` (2026-11-21), plus the N177 changes
listed in [`docs/porting-notes.md`](docs/porting-notes.md).

```sh
export TC=/path/to/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
tools/build_firmware.sh
```

With the pinned toolchain/defines/version this rebuilds the exact release
FIRM payload. See [`BUILDING.md`](BUILDING.md) for requirements, toolchain
details, manual commands and verification.

## Recovery

If anything goes wrong, the device can be returned to ROM USB (`301a:2800`):
switch OFF, unplug USB, then plug while holding the boot key (UP on the
stock 1.6.23 loader, RIGHT on the 2.0.43 loader). Then use your saved backup:

```sh
python3 tools/n177_install.py restore --backup backups/stock-n177.bin
```

See [`RECOVERY.md`](RECOVERY.md) for details and troubleshooting.

## Documentation

- [`INSTALL.md`](INSTALL.md) — step-by-step installation
- [`RECOVERY.md`](RECOVERY.md) — recovery and restore
- [`BUILDING.md`](BUILDING.md) — building the firmware payload
- [`docs/hardware.md`](docs/hardware.md) — N177 hardware and flash layout
- [`docs/porting-notes.md`](docs/porting-notes.md) — technical findings
- [`docs/upstream.md`](docs/upstream.md) — upstreaming notes
- [`CREDITS.md`](CREDITS.md) — projects and licenses

## License

Rockbox is free software under the GNU General Public License, version 2 or
later; our changes and tools use `GPL-2.0-or-later`. See [`LICENSE`](LICENSE)
and the license files shipped in the card archive
(`.rockbox/docs/COPYING.txt`, `.rockbox/docs/LICENSES.txt` and per-component
license files). No warranty; flash at your own risk.
