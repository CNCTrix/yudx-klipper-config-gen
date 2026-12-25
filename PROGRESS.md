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
  - CoreXY (`yudx_corexy`): stock Voron CoreXY belt path; default gantry
    style is flying gantry. AB (2 XY drivers) or AWD (4 XY motors).
  - Monolith (`yudx_monolith`): Monolith Gantry CoreXY layout (two belts,
    flipped belt path, Y rails on the inner side of the Y extrusions; CoreXY
    has them on top); default gantry style is fixed
    gantry. AB or AWD. Both families write `kinematics: corexy` to
    `printer.cfg`; `monolith` is only the family label in the manifest.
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
- **Wiring and BOM** (`WIRING_AND_BOM.md`): choice-based bill of materials
  (mainboard and drivers incl. 48 V roles, X/Y/Z motors with AWD counts, XY
  pulley set incl. GT1.5, probe, bed thermistor, bed heater with MOSFET/SSR or
  mains SSR, thermal fuse, 24 V and 48 V supplies, CAN adapter and terminators,
  Tool-Lite board, fuses, wires, 24 V distribution block, mains AC distribution
  block or busbar (when more than one mains load is fitted), bed connector,
  endstops, controller fan) plus a "Not in this bill of materials" list that links
  yudx-klipper Step 2 for the eight hotend heaters and heater boards. The
  generator file notes that yudx-klipper's configure.py joins it with the
  toolchanger side into one combined WIRING_AND_BOM.md (via --from-config on
  the bundle folder or manifest.json, or --wiring-and-bom). A
  "Wiring connections" section gives per-choice stepper, homing/endstops
  (sensorless DIAG, Z virtual endstop), probe, fan and toolhead wiring. Pinout
  rows follow the choices: AWD gives a0/a1/b0/b1 with carriage endstops and the
  E-socket note; Z uses `[stepper_z]`. Selection stores the resolved 48 V roles
  (`hv_roles`), so the 48 V rail budget and BOM show the real roles.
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
  enclosure and power. Step 1's "Bed and power" section has bed power, mains
  supply, bed heater rating, bed thermistor, filament and XY pulley. The XY
  pulley select offers 16T/20T GT2 and the GT1.5 (1.5 mm pitch) upgrade
  pulleys 21T (31.5 mm), 26T (39 mm) and 27T (40.5 mm) per motor turn; the
  choice sets `xy_rotation_distance` and the manifest keeps it. The kit
  changes the XY drive pulleys only, not the Z pulleys. The DC bed
  hint and `WIRING_AND_BOM.md` show the board's BED output limit
  (`supply.bed_output_amps`, 10 A planning default) and warn when an external
  MOSFET is needed. `WIRING_AND_BOM.md` and `FIRMWARE.md` now compute the
  printer-side power budget (bed when DC, steppers, fans, electronics, 80 %
  rule, standard PSU size, 24/48 V rail, branch fuses and wire, mains inlet
  fuse for the whole machine, PSU mains input fuse, and circuit check). Hotend heaters and heater boards are not in this
  budget: the wiring guide and the page-top notice link to yudx-klipper Step 2
  (wire the boards) and `wiring/README.md` for their fuses and PSU, including a
  separate heater-board supply (negatives bonded at one point, positives never
  in parallel). The "printer side only" disclaimer sits at the top of the page
  in the `#notice` banner (not in the middle of Step 1). Every field label has a
  corexy-style **?** button that opens a short explanation from
  `docs/chat-knowledge.json` (43 topics, each with a guide link; cached in
  `sw.js`). 76 flags. Step 2
  shows every board with board version, firmware option and 24/48 V supply
  choice. Step 4 shows the leveling method (QGL or
  Z tilt by gantry style), bed mesh on/off, probe/homing, and Advanced
  geometry/motion overrides. State restores from URL hash and localStorage;
  `--explain` reasons open the owning step.
- **Frame fit**: `FRAME_FIT.md` is written only when measurements are supplied.
- **Motion motors**: `data/motion_motors.json` now carries all 13 motors from
  `corexy-klipper-config-gen` (LDO, StepperOnline HT, Phytron, SIBOOR, MOONS'
  and generic NEMA 17, 1.8° and 0.9°) plus the two earlier YUDX entries
  (`nema17_2_0`, `nema14_pancake_20`), 15 in total, the same list on X, Y and Z.
  0.9° motors write `full_steps_per_rotation: 400`; chamber-rated (HT) motors
  feed the enclosed-chamber warning. Custom rated current per axis, with
  run_current-vs-rating warnings, stays.
- **CLI**: `--matrix` (912 bundles, 0 failures), `--from-manifest` roundtrip,
  `--explain`, `--fail-on-errors`, `--no-starters`, `--list`.
- **Docs copies**: root `generate.py`, `yudxcfg/*.py`, `data/*.json` are byte-equal
  to their `docs/` copies. `data/flags.json` regenerated `yudxcfg/flags.py`
  (76 flags).

## Corexy comparison notes (2026-12-24)

- Done: Step 1 has the board's BED output limit and external-MOSFET warning
  (data already had `supply.bed_output_amps`).
- Done: real printer-side power budget in `WIRING_AND_BOM.md` (80 % load rule,
  standard PSU size, 24 V and 48 V rails, bed/mainboard/toolhead/PSU fuses and
  wire, mains inlet fuse and circuit check, AC bed SSR sizing, DC bed MOSFET
  rows, bed wiring section) and summary in `FIRMWARE.md`.
- Done: review row has one "Bed heater" row again; the separate "Hotend heater"
  row is gone.
- Decision (user, 2026-12-24): hotend heater power is removed from this
  generator. `grep` of `yudx-klipper` confirmed Step 2 and `wiring/README.md`
  size the eight hotend heaters, the Hydra / Micro 4 board fuses and a separate
  heater-board PSU (with the two-supply ground rule). `--hotend-watts` and the
  UI field from `bcb878e` are removed; both output files and the Step 1 hint
  point to yudx-klipper Step 2 and `wiring/README.md`.
- Done (2026-12-24): the full corexy motion-motor catalog is copied into
  `data/motion_motors.json` (and the `docs/` copy), keeping the old YUDX entries.
- Corrected (2026-12-25): Monolith is not a single-belt gantry. The Monolith
  Gantry is a CoreXY platform with two belts (flipped belt path, Y rails on the
  inner side of the Y extrusions, front X rail; CoreXY has them on top); the H-bot is the single-belt layout. Removed the
  "single belt" text from `data/printers.json`, `data/flags.json` (and
  regenerated `yudxcfg/flags.py`), `README.md` and `chat-knowledge.json`, and
  `printer.cfg` now writes `kinematics: corexy` for Monolith (`monolith` is not
  a valid Klipper kinematics value; the manifest keeps the family label).
  User clarification (2026-12-25): CoreXY mounts the Y rails on top of the Y
  extrusions; Monolith mounts them on the inner side. Wording updated in the
  same files.
- Done (2026-12-24): corexy-style **?** help buttons on every field, using the
  same `helpMap` / `chat-knowledge.json` pattern; YUDX-specific answers (machine
  only, flying/fixed gantry, AWD, 19 boards, 24/48 V, Tool-Lite, Omron probe,
  printer-side budget).
- Still different on purpose: corexy has more wizard fields (extruder, hotend
  fan, part fans, LEDs, probe offsets, etc.) that yudx leaves to the toolchanger
  generator. Corexy's bed-vs-aux PSU split remains corexy-only; yudx points to
  its heater-board supply guidance in yudx-klipper.

## Verification state (2026-12-24)

- Unit tests: 41 tests pass (`python -m unittest discover -s tests`), including
  BED output limit / MOSFET warning and computed power budget / fusing tests,
  the merged
  board catalog, AWD render/validation/warnings, gantry style
  selection (leveling, Z motor options and Z defaults), fixed-gantry 4/3/2 Z
  Z-tilt geometry, flying-gantry QGL, bed mesh toggle, variant/firmware
  selection, 48 V HV renders, geometry/motion overrides and manifest roundtrip.
- Matrix: `python3 generate.py --matrix --out out/matrix` wrote 912 bundles with
  0 failures across both printers and both gantry styles (rerun after the power
  budget change, exit 0).
- `node --check docs/app.js` passes. Docs copies are byte-equal.
- CLI smoke: CoreXY AWD on Fly 9, Monolith 2 Z with `--bed-mesh off`, and
  `--from-manifest` restore all wrote 0-error bundles; bad leveling exits 2 with
  the `leveling` explain reason.
- CI on `8b2ef3a` (2026-12-24): Unit tests, Browser tests (mobile + desktop),
  Live smoke test and pages build and deployment all passed.
- Disclaimer move to the page-top notice (commit `bdbe5a6`): browser tests and
  live smoke passed.
- Motor catalog (`85fd447`): CI unit tests passed on Ubuntu and Windows and
  browser/live smoke/Pages passed; two macOS jobs were cancelled by the runner
  (not a test failure), 41 unit tests pass locally.
- Help buttons (`8eb0204`): CI unit tests, live smoke and Pages passed; browser
  tests passed the new `help buttons explain each choice` test on all three
  projects, but the first loads-with-catalog test failed: its exact label text
  check saw `Gantry Style ?` because the help button is inside the label. Fix
  `1b2e212` uses `toContainText`. On `1b2e212`: browser tests (all projects,
  including the new help test), live smoke, Pages and the Ubuntu/Windows/
  macOS 3.10 unit jobs passed; two macOS unit jobs were still queued.
  `node --check docs/app.js` passes; all 69 helpMap field ids map to an existing
  topic and all 43 topics are used. Playwright still cannot launch on this PC.
- Monolith CoreXY correction (`6ac53d0`): Browser tests (all projects), Live
  smoke and Pages passed; all Ubuntu and Windows unit jobs passed. The three
  macOS unit jobs were cancelled by the runner (run 51692305070; not a test
  failure).
- Y rail wording (`2cf69d7`): Browser tests (all projects), Live smoke and Pages
  passed; all Ubuntu and Windows unit jobs passed. The three macOS unit jobs
  were cancelled by the runner (run 51692811613; not a test failure).
- Earlier `c82e649` (PROGRESS only) showed Unit tests as failure: two macOS jobs
  were cancelled by the runner, all other jobs passed.
- GT1.5 XY pulley option (`8d0a91e`, 2026-12-25): `xy_pulley` adds
  `gt15_21`, `gt15_26`, `gt15_27`; model maps them to 31.5, 39 and 40.5 mm
  rotation_distance, the manifest round-trips the choice, the help topic is
  updated, and flags.json / flags.py are regenerated (76 flags). 42 unit
  tests pass, `node --check docs/app.js` passes, JSON parses, docs copies
  are byte-equal. CLI run wrote `rotation_distance: 40.5` (Monolith, 27T)
  and `31.5` (CoreXY, 21T). Browser tests not changed (16T path only);
  the page was not viewed in a browser. CI on `8d0a91e`: Unit tests, Browser
  tests and Live smoke passed; the Pages run was cancelled as superseded. CI
  on `fae9395` (PROGRESS only): Browser tests, Live smoke and Pages passed;
  Unit tests shows failure only because two macOS jobs were cancelled (runner
  not acquired: "The job was not acquired by Runner of type hosted even after
  multiple attempts"). All Ubuntu and Windows unit jobs passed on both
  commits. `5b605a6` (PROGRESS only) also had one cancelled macOS 3.12 job;
  every other job passed.
- Wiring and BOM (`d43c784`, 2026-12-25): 48 unit tests pass (6 new wiring
  tests: default BOM, pulley/thermistor/Tool-Lite/adapter, AWD, sensorless,
  Z section names and AC bed, 48 V rail), `node --check docs/app.js` passes,
  docs copies are byte-equal. CLI samples: default, AWD on Octopus and
  Flyboard, Tool-Lite with U2C, AC bed on 230 V, sensorless XY, 48 V Super 8
  HV; all wrote 0-error bundles. CI on `d43c784`: Unit tests, Browser tests,
  Live smoke and Pages all passed. The page was not viewed in a browser.
- Browser bundle (`fd46f30`, 2026-12-25): the Generate bundle button runs the
  same docs/yudxcfg/render.py, and the browser tests now check the downloaded
  WIRING_AND_BOM.md: Tool-Lite board, CAN terminators, U2C adapter, NEMA 17
  2.0A X motor, custom Z motor, 16T GT2 pulley, generic_3950 thermistor, AWD
  four motors and carriage endstops. The docs/index.html results note now names
  the bill of materials first. 48 unit tests pass, `node --check` passes on
  app.js and form.spec.js, docs copies are byte-equal. CI on `fd46f30`: Unit
  tests, Browser tests, Live smoke and Pages all passed. Playwright still
  cannot run on this PC.
- Mains inlet fuse fix (2026-12-25): the "Mains inlet fuse or breaker" row
  was sized from the supplies only (6.3 A at 120 V for 250 W + 200 W) and
  left out an AC bed on the same inlet. The inlet fuse now covers the whole
  machine load (supplies + AC bed): 15 A and 14 AWG for the 120 V, 750 W
  bed, 250 W 24 V and 200 W 48 V supplies. The 6.3 A fuse is listed on its
  own as "PSU mains input" (18 AWG). The AC bed wiring section now uses the
  same wire gauge as the BOM (16 AWG for the 10 A bed fuse, was 14 AWG).
  49 unit tests pass (1 new), `node --check docs/app.js` passes, docs copies
  are byte-equal, CLI run for the Leviathan / 355 mm / AC 750 W / 48 V config
  wrote a 0-error bundle. CI on `bce6a1d`: Browser tests, Live smoke and Pages
  passed; Unit tests was still queued on runner capacity when checked.
- Mains AC distribution (2026-12-25): each mains load now has its own branch
  fuse from a mains distribution block: 24 V PSU, 48 V PSU (when fitted),
  AC bed (when fitted), and the YUDX heater-board 24 V PSU (sized in
  yudx-klipper) as an optional row in a new "Mains AC distribution" table.
  The block or busbar (rated at least the inlet fuse, live/neutral/earth) is
  in the BOM when more than one mains load is fitted. Per-supply branch fuses
  replace the single "PSU mains input" fuse: for the Leviathan / 355 mm /
  AC 750 W / 48 V 120 V config the BOM shows 5 A for the 24 V PSU, 5 A for
  the 48 V PSU, 10 A for the AC bed, 15 A inlet (14 AWG), plus the AC and
  24 V distribution blocks. The 48 V rail gets its own fuse and terminal, and
  the DC bed split note and mains section say each 24 V supply needs its own
  24 V block with negatives bonded once. 49 unit tests pass, docs copies are
  byte-equal, `node --check docs/app.js` passes, CLI bundles for the example
  and the default config wrote 0 errors. CI on `c7c1631`: Unit tests,
  Browser tests, Live smoke and Pages all passed.
- Handoff to yudx-klipper (2026-12-25): the generator WIRING_AND_BOM.md now
  says in "Not in this bill of materials" and in "Hotend heater boards
  (YUDX)" that yudx-klipper's configure.py reads it and writes one combined
  WIRING_AND_BOM.md (bundle folder or manifest.json with --from-config, or
  the file with --wiring-and-bom). The receiving change is in
  CNCTrix/yudx-klipper (R258): combined file with printer side plus
  toolchanger side, 280 unit tests pass there. 49 unit tests pass here,
  docs copies are byte-equal. CI on `a562d3d`: Browser tests, Live smoke
  and Pages passed; Unit tests was still queued on runner capacity (all
  Ubuntu and Windows jobs of `58c86eb` passed; two macOS jobs were
  cancelled by the runner).
- Browser tests are still not runnable on this PC (Playwright cannot launch:
  `libglib-2.0.so.0` missing, no sudo). CI covers them.
- Docs copies hash comparison: all equal.
- Nothing has run on a physical printer; this is a config generator only.

## Exact next step

The handoff note in WIRING_AND_BOM.md `a562d3d` is pushed (2026-12-25):
Browser tests, Live smoke and Pages passed; Unit tests was still queued
on runner capacity when checked. Receiving side: CNCTrix/yudx-klipper
R258 (`3ccee52`), Virtual config test green. Check Unit tests on
`a562d3d` next. The Playwright suite still cannot run on this PC
(`libglib-2.0.so.0` missing, no sudo); CI covers it. The live page was
not viewed by hand in a browser.
