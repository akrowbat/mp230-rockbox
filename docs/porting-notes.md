# Porting notes and findings

This port started from the upstream YP3 Rockbox source snapshot
`822b9f5e99` (2026-11-21) and adapted it for the N177 / MP230 board. The
complete source is in [`../rockbox/`](../rockbox/).

## Changes made for N177

### Board/panel (`YP3_BOARD_N177`)

- Added the N177 board variant compile flag (`YP3_BOARD_N177`).
- `lcd-yp3.c`: ST7735S plain-DCS init table extracted byte-exact from stock
  1.6.23 (SWRESET → 120 ms, SLPOUT → 240 ms, 16-byte E0/E1 gamma curves,
  MADCTL `0xC8`, column/row offsets 0). The original GC9106 path remains
  intact for non-N177 builds.
- `gpio-yp3.h`: overridable pin descriptors for board calibration.

### Early bring-up / boot chain

- `crt0.S`: take `VTOR` and disable SysTick before `.data`/`.bss` disturb
  the loader RAM image. This avoids stale loader handlers firing early.
- `xip-setup.inc`: enable pad clock gate `0x46` before `GPIO_MUX`, program
  XIP_READ and mux before `XIP_MAP`, and verify readbacks. N177 XIP works
  with NOR clock selector `0x631` and quad read (`0x02a6bdeb`). (An earlier
  “quad stalls” result was caused by leaving the loader's slow source-0
  XIP clock in place.)
- `nor-clock-yp3.c`: N177's loader leaves selector `0x2b` in a gate-on
  source-0 state (`0x501` etc.); accept that precondition for N177,
  preserve unrelated bits and verify exact readback.
- `recovery-flags-yp3.c`: accept power-state-dependent PMU boot values on
  N177 while still verifying every PMU bridge write/readback strictly.
- `config/yp3.h`: `USBPOWER_BTN_IGNORE (~0)` so a stale polled key at USB
  insertion cannot force charge-only USB mode; Rockbox USB now enumerates as
  `1209:0001` Mass Storage.

### Battery / charger (`power-yp3.c`, `pmu-yp3.h`)

Ported the upstream fixes for a PMU that lost power:

- `PMU[0x47]` bit 0 must be set in a separate write before requesting a
  conversion with bit 4; setting both together does not convert. Without
  bit 0 the PMU reads 0 -> 2800 mV -> “Battery empty!” shutdown.
- N177 needs ~30 ms for a conversion; use 50 ms (`sleep(HZ/20+1)`), plus
  retry of low first readings every 500 ms up to 10 times.
- Write charger setup (`0x13`, `0x14`, `0x16`, `0x17`, `0x1c`) before the
  first reading; use 150 mA charge current (conservative 0.5C for the
  300 mAh cell). If the PMU lost power, defaults differ (`0x14=0x54`,
  `0x16=0x99`); the setup restores the proper 4.25 V tier/current.

### Keys (`button-yp3.c`, `adc-yp3.c`)

- N177 uses the YP3-A-style four-way ADC ladder on channel 1 (GPIO3.0),
  with channel config `0x07ff0030`.
- Measured values and bands are documented in
  [`hardware.md`](hardware.md). Added the testable Home chord
  `Up+Left` (`BUTTON_UP|BUTTON_LEFT`).
- GPIO3.12 is unused on N177; N177 skips the GPIO Left/Right probe.

### XIP codecs packaging

The upstream YP3 target moves AAC, MP3 (`mpa`), Vorbis, Opus and WMA
decoders to flash (`HAVE_XIP_CODECS`). The card `.rockbox/codecs/` tree only
holds the SRAM-resident codecs (WAV/APE/FLAC/etc.). The release image must
include `lib/rbcodec/codecs/xip/codecs.flash` (0x70000 bytes) at flash
`0xE0000..0x150000`. Earlier local images omitted it, causing MP3/Opus/WMA
tracks to skip instantly while WAV/APE/FLAC played. `tools/package_firmware.py`
now inserts and validates the codec area and directory.

## Verified behaviour (N177 hardware)

- Real flash boot on battery reaches the menu/theme and stays up; no
  “Battery empty!” shutdown.
- Key navigation and centre Select work.
- Music playback works for WAV/APE/FLAC and for MP3/Opus (XIP codecs).
- USB mode enumerates `1209:0001` Mass Storage (class 8, two bulk endpoints)
  and mounts the 29.1 GiB card.
- Final reference build checksums (reproducible from the inputs):
  - full image locally assembled from a standard stock backup + OpenPod
    `fr-update.up` + `dist/rockbox-n177-firm.bin`:
    `986da42b51e27ec0342834573bbba51d83617bcc4d98d8506b825b06e75c4232`
  - FIRM payload (`dist/rockbox-n177-firm.bin`):
    `d352ca4d1f9d63070b673e0f48c29ab6d6ef7b7d125d746552156cebc65f1559`
  - loader CRC `0x2261`, boot-header CRC `0x4351`, FIRM table CRC changes
    with the assembled tail; reference image table CRC `0xa271`, FIRM header
    CRC `0xabbb`, prefix 1092 B.

## Known limitations / cautions

- Only tested on an N177/MP230 with ST7735S panel and 1.6.23 stock firmware
  converted to the 2.0.43 boot baseline. Other SL6801 boards/panels are not
  supported by this image.
- Other features inherited from the upstream YP3 target (Bluetooth, FM
  radio, recording, plugins, etc.) were not independently re-validated on
  N177 hardware in this work.
- The battery charge current is set conservatively to 150 mA; the cell
  rating is not known from a datasheet. Battery voltage conversion and
  curves follow the upstream YP3 target (`2800 mV + 14.173 mV/step`).
- The vendor 2.0.43 bootloader/update and stock backups are not part of this
  repository; the installer builds the flash image locally from files the
  user supplies, avoiding redistribution of vendor code.
- `fr-update.up` is verified by its SHA-256 before use. The 16 loader edits
  are verified against expected old bytes and applied only to the known
  2.0.43 update.

## Repository provenance

- Upstream Rockbox YP3 port source: <https://github.com/jaydens-tasty-slop/rockbox>
- This tree is based on source snapshot `822b9f5e99` (2026-11-21); upstream
  master has continued evolving since then (newer board detection,
  YP3-S/A support, battery fixes, etc.).
- See [`upstream.md`](upstream.md) for notes on upstreaming this board
  support.
