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
- **YUDX printer families and drives**:
  - CoreXY (`yudx_corexy`): flying gantry, fixed bed, 4 Z motors,
    `quad_gantry_level`; AB (2 XY drivers) or AWD (4 XY motors).
  - Monolith (`yudx_monolith`): single belt, fixed gantry, moving bed, 2/3/4 Z
    motors (`z_tilt` with Z positions and probe points adjusted per motor
    count); AB or AWD.
  - AWD uses `kinematics: generic_cartesian` with `[carriage carriage_x/y/z]`
    and four XY steppers (`a0`, `a1`, `b0`, `b1`), plus their TMC sections.
    Boards without X1/Y1 sockets are rejected (`awd-slots`); AWD rejects
    sensorless XY homing (`awd-endstops`). On eight-driver boards the second X
    and Y motors reuse the E sockets and a compatibility warning says the
    extruder must come from the toolchanger/toolhead board.
- **Leveling and bed mesh**: leveling method follows the printer (QGL for CoreXY,
  Z tilt for Monolith) and is validated (`leveling` reason). `--bed-mesh off`
  omits `[bed_mesh]` and `BED_MESH_CALIBRATE`. Geometry overrides
  (`--gantry-corners`, `--z-positions`, `--level-points`) and motion overrides
  (`--z-rotation-distance`, `--z-gear-ratio`, `--max-velocity`, `--max-accel`,
  `--max-z-velocity`, `--max-z-accel`, `--square-corner-velocity`) are resolved,
  rendered and round-tripped through the manifest.
- **Mainboards**: 19 entries in `data/boards.json` — all 18 boards from
  `corexy-klipper-config-gen` (Octopus V1.1/Pro V1.0/Pro V1.1/Max EZ, Manta M8P
  V1.0/V1.1/V2.0, Leviathan V1.2, Kraken, Spider, Spider King, Spider V3.0,
  Monster8 V1.0/V2.0, Mellow Super 8 / HV / Super 8 Pro, Fly 9 FLY407ZG) with
  their versions, firmware options, HV 48 V driver data and CAN notes, plus the
  compatibility id `spider_v2_2` (Spider v2.2 pins). Variant overrides (pins,
  supply, driver) are applied; the variant's firmware is the default. 48 V uses
  the board's `driver.hv` data (for example Spider v2.2 X/Y on TMC5160 with
  0.075 sense resistor, Z stays TMC2209).
- **Custom bed size and build overrides**: any numeric `--bed` is accepted;
  geometry derives with the printer's leveling method (`qgl_geometry` or
  `z_tilt_geometry`) and warns to measure. `--build-x/y/z` rebuilds geometry.
- **Carriage**: direct wiring (`none`) or CAN-only Fly Tool-Lite (`tool-lite`).
  CAN adapter selection is validated and warned; native/unknown CAN states from
  the merged board data are handled (unknown warns to verify or fit an adapter).
- **Guided web wizard**: Step 1 has printer, revision, XY drive (AB/AWD), bed,
  Z motors (4 CoreXY; 2/3/4 Monolith), motors, enclosure and power. Step 2 shows
  every board with board version, firmware option and 24/48 V supply choice.
  Step 4 shows the leveling method (QGL or Z tilt by printer style), bed mesh
  on/off, probe/homing, and Advanced geometry/motion overrides. State restores
  from URL hash and localStorage; `--explain` reasons open the owning step.
- **Frame fit**: `FRAME_FIT.md` is written only when measurements are supplied.
- **Motion motors**: named NEMA models or custom rated current per axis, with
  run_current-vs-rating warnings.
- **CLI**: `--matrix` (912 bundles, 0 failures), `--from-manifest` roundtrip,
  `--explain`, `--fail-on-errors`, `--no-starters`, `--list`.
- **Docs copies**: root `generate.py`, `yudxcfg/*.py`, `data/*.json` are byte-equal
  to their `docs/` copies. `data/flags.json` regenerated `yudxcfg/flags.py`
  (76 flags).

## Verification state (2026-12-23)

- Unit tests: 37 tests pass (`python -m unittest discover -s tests`), including
  the merged board catalog, AWD render/validation/warnings, Monolith 2/3/4 Z
  Z-tilt geometry, leveling validation, bed mesh toggle, variant/firmware
  selection, 48 V HV renders, geometry/motion overrides and manifest roundtrip.
- Matrix: `python generate.py --matrix --out out/matrix` wrote 912 bundles with
  0 failures (4.6 s).
- CLI smoke: CoreXY AWD on Fly 9, Monolith 2 Z with `--bed-mesh off`, and
  `--from-manifest` restore all wrote 0-error bundles; bad leveling exits 2 with
  the `leveling` explain reason.
- Browser tests: NOT run in this sandbox. Playwright Chromium failed to launch
  because `libglib-2.0.so.0` is missing and `playwright install-deps` needs sudo
  (container has `no new privileges`). Tests were updated and extended; run
  `npm run test:browser` in CI or on a machine with browser dependencies.
- Docs copies hash comparison: all equal.
- Nothing has run on a physical printer; this is a config generator only.

## Exact next step

Run the Playwright browser tests (`npm ci && npx playwright install --with-deps
chromium webkit && npm run test:browser`) in CI or locally with browser system
libraries, then check the deployed Pages form at
`https://cnctrix.github.io/yudx-klipper-config-gen/` after the push.
