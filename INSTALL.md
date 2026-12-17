# Installing Rockbox on the MP230 / N177

## 1. Check the hardware

This release is only for the **N177 / MP230** board described in
[`docs/hardware.md`](docs/hardware.md):

- Smartlink/JointsBee SL6801 SoC, 2 MiB Puya P25Q16H SPI NOR flash
- 128×160 ST7735S LCD
- 5-button d-pad + centre, physical slide power switch
- Board/firmware banner `N177_yp3_1.6.23` on an untouched device

If your player is a different SL6801 variant (different panel/board/button
wiring), do not flash this image. Make a backup first even if you think it is
an N177.

## 2. Requirements

- Linux PC (the provided flashing tool uses subprocess calls to
  `smtlink_dump`; other OSes work if you can build/run that tool)
- Python 3.8+ (standard library only)
- `smartlink_flash` built from
  <https://github.com/ilyakurdyukov/smartlink_flash>. Its source is not
  vendored in this repository. Follow its README for dependencies/udev
  rules, then e.g.:

  ```sh
  git clone https://github.com/ilyakurdyukov/smartlink_flash
  make -C smartlink_flash
  export SMTLINK=$PWD/smartlink_flash/smtlink_dump
  ```

- A microSD card (FAT32) and a way to write to it (card reader or the
  player's USB mass-storage mode)
- Your own backup of the device flash
- Your own copy of OpenPod's 2.0.43 factory-reset update file
  `fr-update.up` (the GN-438/2.0.43 conversion payload). It is vendor
  firmware and is **not** distributed here. The installer expects the known
  file with SHA-256:

  `82f0ae8c71a604f900c8d4aa235c046b91250f346e9623835daf8aecb29c35c8`

  You can pass `--vendor-update /path/to/fr-update.up`; the script checks
  this hash and refuses a different file unless `--vendor-sha256 skip` is
  explicitly supplied.

Before using the release assets you can check them with:

```sh
(cd dist && sha256sum -c SHA256SUMS)
python3 tools/verify_release.py
```

## 3. Enter ROM USB mode

1. Switch the player **OFF** and unplug USB.
2. Hold the boot key while plugging USB into the PC:
   - **UP** on the stock 1.6.23 loader
   - **RIGHT** on the 2.0.43 loader (after conversion or after this port)
3. Keep holding briefly; no screen activity is expected. Confirm:

   ```sh
   lsusb | grep 301a:2800
   ```

If `301a:2800` does not appear, switch OFF, unplug, and try once more with
the other direction key. Do not proceed if a different USB ID appears.

## 4. Back up your device first

With the player in ROM USB mode:

```sh
cd /path/to/mp230-rockbox
mkdir -p backups
python3 tools/n177_install.py backup --out backups/stock-n177.bin
```

The script reads the full 2 MiB flash and prints its SHA-256. Store this
backup safely; it is specific to your device and is needed for restore.
Do not commit/share it publicly.

## 5. Build the 2 MiB flash image locally

Stay in ROM USB mode if desired, or reconnect later. From the repository
root, with `SMTLINK` set or `--smtlink PATH` passed when flashing:

```sh
python3 tools/n177_install.py build-image \
    --backup backups/stock-n177.bin \
    --vendor-update /path/to/fr-update.up \
    --firmware dist/rockbox-n177-firm.bin \
    --out n177-rockbox-2M.bin
```

The tool:

- overlays the vendor 2.0.43 payload onto your backup (preserving your
  device-specific tail/settings),
- verifies the expected original bytes in the loader, applies the 16-byte
  ST7735S loader geometry fixes, and recomputes loader/boot-header CRCs,
- inserts the GPL Rockbox FIRM payload (including the XIP codecs) at
  `0xE000..0x150000`,
- recomputes the FIRM partition CRC at `0xD01C`, and
- validates the resulting CRCs and XIP codec directory.

The resulting file is 2,097,152 bytes.

## 6. Flash the image over ROM USB

With the player in ROM USB mode (`301a:2800`):

```sh
python3 tools/n177_install.py flash --image n177-rockbox-2M.bin
```

The tool reads the current flash, writes only differing 4 KiB sectors below
`0x1FC000`, reads every sector back and verifies it (retrying once on
failure), then does a final full compare. Settings/NVRAM at
`0x1FC000..0x200000` are intentionally left untouched.

**Do not unplug USB or power off during flashing.**

## 7. Install the card files

Extract the card archive into the **root** of the FAT32 microSD card so that
the card contains `/.rockbox/...` (not `/.rockbox/.rockbox/...`):

```sh
# example with the card mounted at /media/$USER/CARD
python3 tools/n177_install.py install-card \
    --archive dist/rockbox-n177-card.tar.xz \
    --dest /media/$USER/CARD
```

Alternatively extract manually:

```sh
tar -xJf dist/rockbox-n177-card.tar.xz -C /media/$USER/CARD
```

The archive contains the normal SRAM codecs plus themes, fonts, plugins and
their license files. MP3/AAC/Vorbis/Opus/WMA decoders are built into flash
(`rockbox-n177-firm.bin`), so they are not in `.rockbox/codecs/`.

## 8. First boot and checks

1. Switch the player OFF, unplug USB, then switch ON (normal boot from
   battery).
2. Confirm it reaches the Rockbox splash/theme/menu and stays on without
   "Battery empty!".
3. Test Up/Down/Left/Right and Select.
4. Play a WAV/FLAC file and an MP3 or Opus file from the card.
5. Optional: plug USB into the PC while Rockbox is running to test USB mass
   storage (`1209:0001`); eject/unmount cleanly before unplugging.

If the player stays dark or does not boot, do not panic: enter ROM USB as in
step 3 and restore your backup (see [`RECOVERY.md`](RECOVERY.md)).

## Troubleshooting

- **`301a:2800` not visible:** check USB cable/port, try the other boot key
  (UP/RIGHT), re-check the smartlink_flash udev/permissions setup.
- **No `.rockbox` / "Installation incomplete":** card archive was extracted
  to the wrong directory. It must be `/.rockbox` at card root.
- **Music folder tracks skip instantly:** make sure you flashed the FIRM
  image that contains the XIP codec area (release asset
  `dist/rockbox-n177-firm.bin`), not just an old card-only copy.
- **"Battery empty!" on unplug:** verify the flashed image is the current
  release (SHA-256 check in `release notes`); the battery PMU measurement
  fix is in this release. If battery is deeply discharged, leave USB
  connected for a while and reboot.
- **Flash verification fails:** do not interrupt power; re-run `flash`.
  The tool retries per sector; if the device is unresponsive, recover via
  ROM USB and restore your backup.
