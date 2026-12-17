# Tools

All scripts use only the Python 3 standard library (package/build scripts
also need `arm-none-eabi-` tools and a host toolchain for building).

## `n177_install.py`

| Subcommand | Purpose |
|---|---|
| `backup --out FILE` | Read the device's 2 MiB flash via ROM USB (`301a:2800`) and save it |
| `build-image --backup FILE --vendor-update FR_UPDATE --out FILE` | Build the 2 MiB flash image locally; requires your own backup + OpenPod `fr-update.up`; applies N177 loader edits, inserts the FIRM payload, recomputes CRCs |
| `flash --image FILE` | Write differing 4 KiB sectors below `0x1FC000` via ROM USB, verify every sector and do a full compare |
| `restore --backup FILE [--full]` | Restore from your backup (`--full` also restores settings/NVRAM) |
| `verify --image FILE` | Validate a FIRM payload (`0x142000` B) or a full 2 MiB image (CRCs + XIP codec directory) |
| `install-card --archive FILE --dest DIR` | Safely extract the `.rockbox` card archive to an SD-card root |

`smtlink_dump` is found via `--smtlink PATH`, `$SMTLINK`, `PATH`, or
`./smartlink_flash/smtlink_dump`. Build it from
<https://github.com/ilyakurdyukov/smartlink_flash>; it is not vendored here.

## `build_firmware.sh`

Builds the Rockbox core (`rockbox.elf`) and XIP codec image
(`lib/rbcodec/codecs/xip/codecs.flash`) from `../rockbox/`, then packages
`dist/rockbox-n177-firm.bin` using `package_firmware.py`.

Environment: `TC` (Arm GNU prefix, e.g. `/path/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-`),
`BUILD_DIR`, `JOBS`, and `VERSION` (default `4c411d16b2M-261217`, pinned so
a clean rebuild reproduces the release FIRM payload byte-for-byte).

To verify downloaded release assets and the source tree:

```sh
(cd dist && sha256sum -c SHA256SUMS)
python3 tools/verify_release.py
```

## `package_firmware.py`

```sh
TC=/path/to/arm-none-eabi- package_firmware.py ROCKBOX_ELF CODECS_FLASH OUT.bin
```

Runs `../rockbox/tools/yp3/package.py` on a temporary 2 MiB 0xFF base,
inserts `codecs.flash` at flash `0xE0000`, and extracts/validates the
`0x142000`-byte FIRM payload `[0xE000, 0x150000)`.

## `verify_release.py`

Checks `dist/SHA256SUMS`, pinned release hashes, firmware header/CRCs, XIP
codec directory, card archive members/license files, required source files
and repository hygiene (no nested `.git` or private/vendor files) before
publishing.
