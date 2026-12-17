# N177 / MP230 hardware notes

## Identity

- **Device:** MP230 / board string `N177`, sold as MP230-class Smartlink/JointsBee player
- **SoC:** Smartlink/JointsBee SL6801 (“YP3”), 2 × Cortex-M4F r0p1 (dual-core)
- **Flash:** Puya P25Q16H, 2 MiB SPI NOR, ID `0x14851485`, XIP alias `0xC00000`
- **RAM:** 512 KiB SRAM at `0x00800000` (user RAM used by Rockbox)
- **LCD:** 160×128 RGB565 ST7735S (128×160 framebuffer, rotated)
- **Input:** 5-button d-pad + centre; physical slide power switch
- **Storage:** microSD over SDIO
- **USB:** stock card reader `301a:2801`; ROM USB recovery `301a:2800`
  - Normal Rockbox USB: `1209:0001` Mass Storage (class 8, 2 bulk endpoints)
  - ROM USB entry key: **UP** on the stock 1.6.23 loader; **RIGHT** on the
    2.0.43 loader (after conversion / this release)

## Flash layout

| Flash range | Contents |
|---|---|
| `0x000000..0x00E000` | Boot header + loader code (vendor 2.0.43 baseline with N177 loader edits) |
| `0x00D000` | Partition table (`FIRM` at `0xE000`, length `0x192570`, CRC-16/CCITT at `0xD01C`) |
| `0x00E000..0x150000` | Rockbox FIRM payload (release asset): header, core, early SRAM mirror, and XIP codec area |
| `0x150000..0x1A0570` | Remainder of the vendor FIRM partition (preserved from the 2.0.43 baseline) |
| `0x00E0000..0x150000` | XIP codec area within the payload (`0x70000` bytes; directory at `0x14FF00`) |
| `0x01A1000..0x01A3038` | TONE partition/vendor data (from the 2.0.43 conversion; preserved) |
| `0x01FC000..0x200000` | Settings/NVRAM (`PSMP`), preserved by the flasher |

### Firmware packaging details

- FIRM header at `0xE000` is 0x30 bytes:
  - `+0x10` = destination `0x00804C00`
  - `+0x14` = entry `0x00804C01` (Thumb)
  - `+0x18` = copied prefix length `0x1000`
  - `+0x1C` = CRC-16/CCITT (init `0xFFFF`) over the `0x1000` bytes after
    the header
- Rockbox core sections are placed at LMA − `0xC00000`; the first
  `__yp3_early_code_end - .text` bytes (1092 B in this release) are mirrored
  at flash `0xE430`, where the loader copies them to SRAM `0x804C00` /
  `0x804C01`.
- The XIP codec area is a fixed `0x70000`-byte region at flash `0xE0000`.
  `codecs.flash` contains 5 codecs in slots: `aac`, `vorbis`, `opus`, `mpa`
  (MP3), `wma`; a directory (`0x44435850` magic) sits at the end
  (`0x14FF00`).
- Loader CRC is at `+0x14` over the loader image (`0x60..0xC94C`), and the
  boot-header CRC is at `+0x5C` over bytes `0..0x5B`.

## Loader geometry edits (N177 ST7735S)

The 2.0.43 loader carries its own LCD driver clone that is still live during
boot. For the ST7735S panel the installer applies 16 byte edits at
`0x79EA..0x7AC2` before recomputing the loader/boot-header CRCs. These edits
change the loader's panel geometry/madctl setup from the GN-438 GC9106 values
to the N177 ST7735S orientation. The tool verifies the original bytes before
patching.

The Rockbox LCD driver itself uses the plain-DCS ST7735S init table extracted
from stock 1.6.23 (`MADCTL=0xC8`, column/row offsets 0, 16-byte gamma tables
`E0/E1`, SWRESET/SLPOUT delays 120/240 ms).

## Keys

The N177 uses the YP3-A-style switch-board key ladder on **GPIO3.0 / ADC
channel 1**:

- ADC controller `0x40096000`; key sample register at `+0x34` (channel 1)
- Channel 1 config used by stock N177: `0x07ff0030`
- Measured raw 12-bit values:
  - idle `0xfea..0xff1`
  - Right `0x000`
  - Left `0x3bb..0x3bd`
  - Up `0x7fd`
  - Down `0xaaa`
- Debounced band edges (matching the other switch-board/YP3-A mapping):

  | raw < | buttons |
  |---|---|
  | `0x050` | `BUTTON_RIGHT` |
  | `0x250` | none |
  | `0x330` | `BUTTON_UP | BUTTON_LEFT` (Home chord) |
  | `0x410` | `BUTTON_LEFT` |
  | `0x6a0` | none |
  | `0x860` | `BUTTON_UP` |
  | `0x900` | none |
  | `0xb10` | `BUTTON_DOWN` |
  | otherwise | none |

GPIO3.12 is not used for keys on N177. GPIO1.30 is routed to ADC channel 0
on this hardware and is not part of the keypad. Centre/Select is handled by
the PMU key-event line on GPIO2.2 (PMU regs `0x31/0x30/0x4a` and power status
`0x2a`).

## PMU / battery / charger

The PMU is an indexed 8-bit register bridge at `0x40085100`
(`CMD 0x40000060|reg<<8` for writes, `0x40000061|reg<<8` for reads).

- `PMU[0x2a]` bit 2 = external USB power present; bit 1 = centre key down
- `PMU[0x17]` bit 2 = charger enabled
- `PMU[0x2e]` = 7-bit battery ADC result; conversion:
  `mV = 2800 + (raw & 0x7f) * 14173 / 1000`
- `PMU[0x47]` bit 0 = battery measurement enable; bit 4 = conversion request

A PMU that lost power (flat battery or the slide power switch OFF) clears
`PMU[0x47]` bit 0. Sampling without enabling it returns 0 (2800 mV), which
caused the old “Battery empty!” shutdown. The fix:

1. Read `PMU[0x47]`; set bit 0 in its own write if clear.
2. Set bit 4 in a second write; wait 50 ms on N177 (25 ms was still stale;
   30 ms produced ~eventual valid value, 50 ms gives margin).
3. Read `PMU[0x2e]`; clear bit 4 while keeping bit 0 set.
4. On the first reading, if result < 2999 mV retry every 500 ms up to 10
   times (stock behaviour).
5. Before the first reading write the charger setup (stock values from
   upstream): `PMU[0x13]`, `PMU[0x14]=0x34` (4.25 V tier),
   `PMU[0x16]` with 150 mA charge current (conservative for the 300 mAh
   cell), `PMU[0x17]` bits 4 set/0 clear, `PMU[0x1c]=0x80|(low bits)`.

Measured valid raw value while charging on USB: `0xe5` ≈ 4231 mV.

## Bootloader / recovery behaviour

- Verified boot path requires the 2.0.43 bootloader baseline with the N177
  loader geometry edits. The release image is built locally from the user's
  backup + the OpenPod 2.0.43 update; no vendor firmware is redistributed.
- Production build flags: `-DYP3_RECOVERY_WATCHDOG -DYP3_BOARD_N177`.
  The recovery watchdog is fed by a heartbeat thread; on a fault/hang it
  resets and, in release builds with `YP3_WATCHDOG_POWEROFF`, powers off
  rather than entering USB, so recovery is via power-cycle + ROM USB key.
- The PMU reason-7 recovery path and strict PMU readback checks are kept;
  N177 PMU boot values depend on power state and are accepted only by the
  N177 board preconditions.
- Fast XIP uses NOR clock selector `0x631` (PLL2 source) + quad read mode
  (`0x02a6bdeb`) and enables pad clock gate `0x46` before touching GPIO_MUX;
  every clock/map readback is verified.
