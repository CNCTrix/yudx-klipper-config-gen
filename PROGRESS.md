# Progress — YUDX Klipper Config Gen

Agent rule: this file holds the current state only. Every revision is in git history.

Location: `G:\Projects\yudx-klipper-config-gen` only; the OneDrive copy is retired.
Every CNCTrix repository carries the same `G:\Projects` + GitHub rule in `AGENTS.md`.

## Tech stack

- Python 3.10+ standard library only (no third-party packages)
- `generate.py` CLI entry point; `yudxcfg/` package (`model.py`, `render.py`,
  `validate.py`, `flags.py`); all hardware data in `data/*.json`
- `docs/` is the GitHub Pages site root: five-step guided wizard
  (`index.html`, `app.js`, `styles.css`) runs the real Python generator in the
  browser with Pyodide and fetches the same `generate.py`, `yudxcfg/*.py` and
  `data/*.json` files (kept as copies under `docs/`). Offline shell via `sw.js`
- Live form: `https://cnctrix.github.io/yudx-klipper-config-gen/`
- Playwright browser tests in `tests/browser/` (Chromium desktop + Android, WebKit
  iPhone); workflows `test.yml`, `browser-tests.yml`, `live-smoke.yml`
- GPL-3.0

## What works now

- **Standalone machine config generator** — no dependencies on `yudx-klipper` or
  any other repo. YUDX mode is default: machine-only `printer.cfg` with no
  `[extruder]`, hotend fan, part fans or LEDs; controller fan is kept.
- **YUDX printer families**: CoreXY (`yudx_corexy`) and Monolith (`yudx_monolith`),
  4 Z motors with QUAD_GANTRY_LEVEL, bed presets 250/300/350 mm.
- **Custom bed size**: any numeric `--bed` value is accepted; quad-gantry-level
  geometry is derived from the bed and build dimensions with a measured-geometry
  warning. `--build-x/y/z` overrides rebuild the geometry.
- **Boards**: `octopus_v1_1`, `octopus_pro_v1_0`, `manta_m8p_v1_1`, `spider_v2_2`
  with verified 24 V TMC2209 UART maps; none has a native CAN bus.
- **Carriage**: direct wiring (`none`) or CAN-only Fly Tool-Lite (`tool-lite`).
  Connection must be `auto`/`can`; a USB-to-CAN adapter is selectable and
  validated (warning when missing on a non-native board), and written to the
  manifest, `printer.cfg`, `FIRMWARE.md` and `WIRING_AND_BOM.md`.
- **Guided web wizard**: Machine and size, Mainboard, Carriage and CAN, Probe and
  homing, Review and download. Advanced mode exposes every option (build area,
  frame fit, motors and rated currents, variant/firmware, connection/adapter,
  probe offsets/pins, homing, Z switch position, bed soak, output name).
  Custom bed has its own numeric field. State restores from the URL hash and
  localStorage; invalid links fall back to defaults. Generator errors are shown
  readably, with `--explain` reason codes opening the owning step/field.
- **Frame fit**: `FRAME_FIT.md` is only written when frame measurements are
  supplied (stale copies are removed); it compares clear opening, rail travel and
  gantry cuts with the bed/build requirement and has no bogus toolhead rows.
- **Motion motors**: named NEMA models or custom rated current per axis, with
  run_current-vs-rating warnings.
- **CLI**: `--matrix` (42 bundles, 0 validation errors), `--from-manifest`
  roundtrip, `--explain`, `--fail-on-errors`, `--no-starters` (verified bug fix:
  `resolve()` now stores `starters` on Selection).
- **Data fix**: restored YUDX-specific pin maps for the four boards (bed,
  controller fan, probe pins) and YUDX Octopus/Manta/Spider confidence + sources.

## Verification state (2026-12-22)

- Unit tests CI matrix: on `045176f`, 8 of 9 jobs passed (Ubuntu 3.10/3.11/3.12,
  Windows 3.10/3.11/3.12, macOS 3.10/3.11); the macOS 3.12 job was cancelled after
  15 minutes queued — "The job was not acquired by Runner of type hosted even
  after multiple attempts" (GitHub macOS arm64 capacity, not a test failure).
- Unit tests: 25 tests pass locally (`python -m unittest discover -s tests`), covering
  machine-only output, CAN-only Tool-Lite, adapter/connection validation, custom
  bed, build overrides, Z motor options, motion motors, frame-fit pass/fail/derive,
  manifest roundtrip and `--no-starters`.
- Browser tests: 73 passed, 11 skipped (generation-only tests on Android and
  offline test on non-Chromium) across desktop-chromium, iphone-webkit and
  android-chromium. Covers 5-step navigation, advanced options, custom bed and
  build validation, Tool-Lite/adapter, probe/homing, state restore/shared links,
  generation of custom bed, frame fit, CAN adapter, motors/thermistor/pulley,
  no-start/no-starters, bed soak, error field focus and `--explain` reason focus.
- Offline reload + generation verified on desktop Chromium.
- Matrix: 42 bundles written, 0 validation errors.
- Docs copies hashes verified equal to root `generate.py`, `yudxcfg/*.py`,
  `data/*.json` (sync these after editing root backend files).
- Nothing has run on a physical printer; this is a config generator only.
- Live Pages smoke: first run failed because the workflow grepped `^FLAGS = {`
  while `yudxcfg/flags.py` emits the typed `FLAGS: dict[...] = {`; fixed in
  `045176f`, live smoke then passed (all 20 Pages files return 200, data content
  checks OK).
- Live site spot-check: loaded `https://cnctrix.github.io/yudx-klipper-config-gen/`
  in Chromium, advanced mode, 5-step review and generated 6 downloads
  (`printer.cfg`, `essential_macros.cfg`, `FIRMWARE.md`, `VERIFY.md`,
  `WIRING_AND_BOM.md`, `manifest.json`) with 0 errors, 0 warnings.

## Exact next step

Re-run the `Unit tests` matrix when GitHub has macOS arm64 runner capacity:
on `045176f` 8 of 9 jobs passed (`ubuntu` 3.10-3.12, `windows` 3.10-3.12,
`macos` 3.10-3.11); `macos-latest` 3.12 was cancelled after 15 min queued with
"The job was not acquired by Runner of type hosted even after multiple attempts"
(runner capacity, not a test failure). Browser tests and live smoke are green.
Then spot-check the deployed form on a phone at
`https://cnctrix.github.io/yudx-klipper-config-gen/`.
