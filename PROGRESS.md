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
- **YUDX printer families, gantry styles and drives**:
  - CoreXY (`yudx_corexy`): independent X/Y belts; default gantry style is
    flying gantry. AB (2 XY drivers) or AWD (4 XY motors).
  - Monolith (`yudx_monolith`): single belt drives X and Y together; default
    gantry style is fixed gantry. AB or AWD.
  - Both printers offer **Flying gantry** (4 Z motors, fixed bed,
    `quad_gantry_level`) and **Fixed gantry** (4, 3 or 2 Z motors, moving bed,
    `z_tilt` with Z positions and probe points adjusted per motor count). The
    style also sets the Z mechanics defaults (flying: 40 mm rotation, 80:16
    gear; fixed: 8 mm rotation, no gear ratio) and derives leveling geometry
    when the style differs from the printer profile.
  - AWD uses `kinematics: generic_cartesian` with `[carriage carriage_x/y/z]`
    and four XY steppers (`a0`, `a1`, `b0`, `b1`), plus their TMC sections.
    Boards without X1/Y1 sockets are rejected (`awd-slots`); AWD rejects
    sensorless XY homing (`awd-endstops`). On eight-driver boards the second X
    and Y motors reuse the E sockets and a compatibility warning says the
    extruder must come from the toolchanger/toolhead board.
- **Probes**: includes the stock YUDX toolchanger Omron D2F-01 microswitch
  (`yudx_omron`) from `dumplinglab/YUDX-tool-changer`: normally closed with a
  pull-up, starting offsets X 3 / Y 12 from the upstream Klipper example, and a
  warning to park the tool (the switch sits above the nozzle).
- **Leveling and bed mesh**: leveling method follows the selected gantry style
  (QGL for flying, Z tilt for fixed) and is validated (`leveling` reason).
  `--bed-mesh off`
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
- **Guided web wizard**: Step 1 has printer, Gantry Style (flying/fixed),
  XY drive (AB/AWD), bed, Z motors (4 for flying; 4/3/2 for fixed), motors,
  enclosure and power. Step 1's "Bed and hotend power" section has bed power,
  mains supply, bed heater rating, hotend heater rating (each tool), bed
  thermistor, filament and XY pulley. `--hotend-watts` (77 flags) sets the
  hotend cartridge rating; blank assumes 100 W per heater, above 500 W is
  rejected, and the value goes to `manifest.json` and both power tables. Step 2
  shows every board with board version, firmware option and 24/48 V supply
  choice. Step 4 shows the leveling method (QGL or
  Z tilt by gantry style), bed mesh on/off, probe/homing, and Advanced
  geometry/motion overrides. State restores from URL hash and localStorage;
  `--explain` reasons open the owning step.
- **Frame fit**: `FRAME_FIT.md` is written only when measurements are supplied.
- **Motion motors**: named NEMA models or custom rated current per axis, with
  run_current-vs-rating warnings.
- **CLI**: `--matrix` (912 bundles, 0 failures), `--from-manifest` roundtrip,
  `--explain`, `--fail-on-errors`, `--no-starters`, `--list`.
- **Docs copies**: root `generate.py`, `yudxcfg/*.py`, `data/*.json` are byte-equal
  to their `docs/` copies. `data/flags.json` regenerated `yudxcfg/flags.py`
  (76 flags).

## Corexy comparison notes (2026-12-24)

- Done: Step 1 now has the corexy "Bed and hotend power" section (bed heater
  power, mains, bed watts, hotend watts). Hotend watts default 100 W per heater,
  max 500 W, saved in the manifest and rendered.
- Still different, not changed yet:
  - Corexy shows the board's BED output limit and an external-MOSFET warning
    next to the bed power choice; yudx shows a fixed 24 V / SSR text.
  - Corexy computes a real PSU power budget (80 % load rule), branch fuses and
    feed wire in `WIRING_AND_BOM.md`; yudx prints a fixed table with a fixed
    total (150-250 W) and fixed fuses.
  - Corexy has `--hotend-watts` in step 1's review row; yudx now shows a
    separate "Hotend heater" row.
  - Corexy has more wizard fields (extruder, hotend fan, part fans, LEDs,
    probe offsets, etc.) that yudx leaves to the toolchanger generator on
    purpose.

## Verification state (2026-12-24)

- Unit tests: 41 tests pass (`python -m unittest discover -s tests`), including
  hotend-watts default/value/validation and manifest roundtrip, the merged
  board catalog, AWD render/validation/warnings, gantry style
  selection (leveling, Z motor options and Z defaults), fixed-gantry 4/3/2 Z
  Z-tilt geometry, flying-gantry QGL, bed mesh toggle, variant/firmware
  selection, 48 V HV renders, geometry/motion overrides and manifest roundtrip.
- Matrix: `python3 generate.py --matrix --out out/matrix` wrote 912 bundles with
  0 failures across both printers and both gantry styles.
- `node --check docs/app.js` passes. Docs copies are byte-equal.
- CLI smoke: CoreXY AWD on Fly 9, Monolith 2 Z with `--bed-mesh off`, and
  `--from-manifest` restore all wrote 0-error bundles; bad leveling exits 2 with
  the `leveling` explain reason.
- CI on `bcb878e` (2026-12-24): Unit tests, Browser tests (mobile + desktop),
  Live smoke test and pages build and deployment all passed. The live page at
  `https://cnctrix.github.io/yudx-klipper-config-gen/` serves the new
  "Bed and hotend power" section with the Hotend heater rating field.
- Browser tests are still not runnable on this PC (Playwright cannot launch:
  `libglib-2.0.so.0` missing, no sudo). CI covers them.
- Docs copies hash comparison: all equal.
- Nothing has run on a physical printer; this is a config generator only.

## Exact next step

Run the Playwright browser tests (`npm ci && npx playwright install --with-deps
chromium webkit && npm run test:browser`) in CI or locally with browser system
libraries, then check the deployed Pages form at
`https://cnctrix.github.io/yudx-klipper-config-gen/` after the push.
