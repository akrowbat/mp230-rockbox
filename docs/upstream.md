# Upstreaming notes

This repository is a self-contained port based on the upstream YP3 Rockbox
source snapshot `822b9f5e99` (2026-11-21). The upstream repository is
<https://github.com/jaydens-tasty-slop/rockbox>.

## What is here

- Complete modified source tree in [`../rockbox/`](../rockbox/)
- N177 board variant behind `-DYP3_BOARD_N177`
- Build/package tools and release assets
- Technical details in [`hardware.md`](hardware.md) and
  [`porting-notes.md`](porting-notes.md)

## Upstream status / suggested PR work

Upstream master has moved on since the snapshot used here and already has
several related improvements (newer YP3 board variants, ST7735-type panel
support, battery measurement/charger fixes, fast-XIP work, etc.). For an
upstream contribution, the N177 support should be rebased onto current
upstream `master` and adapted to its board-detection model rather than
submitted as a compile-time `YP3_BOARD_N177` fork.

Useful upstream deliverables:

1. **Board identification/detection** for N177/MP230 (stock firmware length
   or board string; distinguish from YP3-S/A and GN-438/YP3).
2. **ST7735S panel init** for N177 (plain DCS, MADCTL 0xC8, 16-byte gamma;
   no GalaxyCore register-page choreography).
3. **Key ladder table** for N177/YP3-A-style wiring (ADC channel 1 raw bands
   documented in `hardware.md`), including the Up+Left Home chord.
4. **XIP codec packaging** awareness: ensure release/package paths include
   `codecs.flash` at flash `0xE0000..0x150000`.
5. **Loader-resident LCD geometry edits** note for the 2.0.43 loader on N177
   (16 bytes in the loader LCD clone; applied by the local installer).

The current `rockbox/` tree in this repository is complete source for the
released firmware and remains buildable as documented in
[`../BUILDING.md`](../BUILDING.md).

## Upstream links

- Rockbox YP3 source: <https://github.com/jaydens-tasty-slop/rockbox>
- Rockslop project/player info: <https://rockslop.jayd.ml/players/yp3>
- smartlink_flash (ROM USB tool): <https://github.com/ilyakurdyukov/smartlink_flash>
- OpenPod / GN-438 2.0.43 factory update: <https://zeroproj.github.io/OpenPod/>
  (vendor `fr-update.up` is not redistributed here)
