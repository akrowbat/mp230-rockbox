# Credits and notices

This is an unofficial community port. It is not affiliated with or endorsed
by Smartlink / JointsBee / Shenzhen Shenju, OpenPod, or the Rockbox project.

## Software

- **Rockbox** — free software under the GNU General Public License, version
  2 or later. Source and license texts: [`rockbox/`](rockbox/),
  [`LICENSE`](LICENSE), `rockbox/docs/COPYING`, and `rockbox/docs/LICENSES`.
- **Upstream YP3 Rockbox port** by jaydens-tasty-slop / rockslop —
  <https://github.com/jaydens-tasty-slop/rockbox> and
  <https://rockslop.jayd.ml/players/yp3>. This project builds on the YP3
  target source snapshot `822b9f5e99` (2026-11-21).
- **smartlink_flash** by ilyakurdyukov — <https://github.com/ilyakurdyukov/smartlink_flash>.
  The ROM-USB backup/flash path uses its `smtlink_dump` tool. Its source and
  binary are not redistributed in this repository; fetch/build it separately
  and comply with its upstream terms.
- **OpenPod** — <https://zeroproj.github.io/OpenPod/>. The vendor 2.0.43
  factory-reset update `fr-update.up` is not redistributed here; users
  supply their own file, which the installer verifies by SHA-256.

## Card archive contents

The `.rockbox` card archive contains Rockbox themes, fonts, plugins and data
from the upstream release tree, each under its own license. All license and
attribution files shipped in that tree are preserved (see
`.rockbox/docs/COPYING.txt`, `.rockbox/docs/LICENSES.txt`,
`.rockbox/fonts/*LICENSE*`, `.rockbox/licenses/`). The build's
`.rockbox/debug/` directory is omitted because it contains build-host debug
data and is not needed on the device. The RockGPT weights license and
provenance note is preserved at
`.rockbox/licenses/apps/LICENSE.rockgpt-weights.txt`.

## Hardware information

Board, panel, key, PMU and loader findings were obtained by reverse
engineering the user's own N177/MP230 device and public open-source tools.
No N177/MP230 or OpenPod vendor firmware is distributed in this repository
or in the release assets.

## License of this repository

Our source modifications, scripts and documentation are provided under
GPL-2.0-or-later unless a file states otherwise. Rockbox as a whole is
GPLv2-or-later; see [`LICENSE`](LICENSE). There is NO WARRANTY; flashing
firmware can brick your device. Use at your own risk.
