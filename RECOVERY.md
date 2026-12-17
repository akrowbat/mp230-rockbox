# Recovery and restore

The SL6801 boot ROM always exposes a USB recovery mode at `301a:2800`. The
stock loader / boot key varies by loader generation:

- stock 1.6.23 loader: hold **UP** while plugging USB
- 2.0.43 loader (after conversion or with this port): hold **RIGHT** while
  plugging USB

Procedure:

1. Switch the player OFF and unplug USB.
2. Hold the appropriate direction key and plug USB into the PC.
3. Confirm `lsusb | grep 301a:2800`. No display activity is normal.
4. If it does not appear, retry with the other direction key; the device
   must be completely off between attempts.

No reset hole is needed. If Rockbox hangs/faults, the release build's
watchdog may power it off; power-cycle with the slide switch and enter ROM
USB as above.

## Restore your original flash

You must have the backup made before installing (see `INSTALL.md`).

```sh
python3 tools/n177_install.py restore \
    --backup backups/stock-n177.bin
```

The restore command writes only sectors below `0x1FC000`, leaving
settings/NVRAM at `0x1FC000..0x200000` untouched. Use `--full` if you
explicitly want to overwrite the settings/NVRAM area as well:

```sh
python3 tools/n177_install.py restore --backup backups/stock-n177.bin --full
```

Every written 4 KiB sector is read back and verified, followed by a final
full-flash compare.

If you no longer have a usable card, the player can still enter ROM USB
without a card inserted. Recovery does not require `.rockbox` on the card.

## Recovering from a failed/partial flash

The boot ROM loader is separated from the Rockbox FIRM region, and the
flasher writes/verifies 4 KiB sectors. If power is lost during a flash:

1. Do not factory reset random images.
2. Re-enter ROM USB (`301a:2800`) as above.
3. Run `restore` with your backup, or re-run `flash` with the built image.
4. If the tool reports a sector mismatch, re-run; do not power off while it
   is writing.

## What is *not* distributed

- Stock firmware backups (`stock-n177.bin`, etc.): unique to each unit and
  vendor firmware; make and keep your own.
- OpenPod's `fr-update.up` (2.0.43 vendor update): obtain it yourself from
  OpenPod or your own archive; the installer verifies its SHA-256.
- The full 2 MiB image produced locally may contain the vendor 2.0.43
  bootloader/update bytes; keep it private to your device.
