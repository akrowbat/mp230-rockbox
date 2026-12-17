# Rockbox for MP230 / N177 — release notes

## Contents

- `rockbox-n177-firm.bin` — GPL Rockbox FIRM payload for flash
  `[0xE000, 0x150000)` (1,318,912 bytes), including the XIP codecs
  AAC (`aac`), MP3 (`mpa`), Vorbis, Opus and WMA.
  SHA-256: `d352ca4d1f9d63070b673e0f48c29ab6d6ef7b7d125d746552156cebc65f1559`
- `rockbox-n177-card.tar.xz` — `.rockbox` card tree (themes, plugins, fonts,
  normal codecs, license files), 34,043,436 bytes. Extract at the SD-card
  root. SHA-256 is in `SHA256SUMS` below.
- `SHA256SUMS` — checksums for the release assets.

The full 2 MiB flash image for a fresh device is built locally by
`tools/n177_install.py build-image` from:

1. the user's own 2 MiB flash backup,
2. the user's own OpenPod 2.0.43 `fr-update.up`
   (SHA-256 `82f0ae8c71a604f900c8d4aa235c046b91250f346e9623835daf8aecb29c35c8`),
3. `dist/rockbox-n177-firm.bin`.

No vendor firmware or full 2 MiB image containing vendor bootloader bytes
is distributed in this release. The complete corresponding source for the
firmware payload is in this repository at the matching release tag
(`rockbox/`), built into `dist/rockbox-n177-firm.bin` with
`tools/build_firmware.sh` (Arm GNU 10.3-2021.10, pinned defines/version).

## Verified hardware

- N177 / MP230, Smartlink SL6801, 2 MiB Puya P25Q16H, ST7735S 128×160 LCD,
  5-button d-pad + centre, physical slide power switch
- Tested with stock 1.6.23 backup converted to the 2.0.43 boot baseline

## Fixes and features in this port

- Real-flash boot and fast XIP bring-up (pad gate `0x46`, NOR clock `0x631`,
  quad read `0x02a6bdeb`, verified readbacks)
- ST7735S panel init (plain DCS, MADCTL `0xC8`, 16-byte gamma) and loader
  geometry fixes (16-byte patch applied by installer)
- N177 key ladder on ADC channel 1: four directions plus Up+Left Home chord
- Battery PMU fix: `PMU[0x47]` measurement enable bit 0 written separately
  before conversion bit 4, 50 ms conversion wait, low-first-reading retry,
  charger setup (`0x13/0x14/0x16/0x17/0x1c`) with 150 mA charge current
- USB mass storage mode fixed (`USBPOWER_BTN_IGNORE`) -> `1209:0001`
  class 8 mass storage
- XIP codec area packaged at `0xE0000..0x150000` so MP3/AAC/Vorbis/Opus/WMA
  play from flash; WAV/APE/FLAC use card `.rockbox/codecs`

## Reference assembly checksum

Using the maintainer's stock backup and the standard OpenPod `fr-update.up`,
`tools/n177_install.py build-image` reproduces the tested 2 MiB image with
SHA-256:

`986da42b51e27ec0342834573bbba51d83617bcc4d98d8506b825b06e75c4232`

(The exact full-image hash depends on the user's backup sector at
`0x1FC000+`, which the flasher/restore intentionally preserves; the FIRM
payload hash above is fixed for this release.)

## Checksums

See `SHA256SUMS`:

```
d352ca4d1f9d63070b673e0f48c29ab6d6ef7b7d125d746552156cebc65f1559  rockbox-n177-firm.bin
d0d67be6c4bf08235009e1f44d52aa1caee839f99d58544cf447572be402507f  rockbox-n177-card.tar.xz
```

## Cautions

- Only for N177/MP230 hardware described in `docs/hardware.md`.
- Back up your own device first; use `tools/n177_install.py restore` with
  your backup if anything goes wrong.
- The firmware relies on the vendor 2.0.43 boot baseline; do not flash the
  FIRM payload onto a different board/loader.
- Other Rockbox/YP3 features (Bluetooth, FM, recording, etc.) were not
  re-validated on N177 in this work.
