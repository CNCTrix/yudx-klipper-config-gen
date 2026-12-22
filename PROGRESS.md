# Progress — YUDX Klipper Config Gen

Agent rule: this file holds the current state only. History is in
[PROGRESS-archive.md](PROGRESS-archive.md), and every revision is in `CHANGELOG.md`.

Location: `G:\Projects\yudx-klipper-config-gen` only; the OneDrive copy is retired.
Every CNCTrix repository carries the same `G:\Projects` + GitHub rule in `AGENTS.md`.

## Tech stack

- Python 3.10+ standard library only (no third-party packages)
- `generate.py` CLI entry point; `corexycfg/` package with `model.py`, `render.py`,
  `validate.py`, `geometry.py`, `ingest.py`, `flags.py`; all hardware data in
  `data/*.json`
- Klipper config parser (`ConfigFileReader`) and klippy loader used in CI to
  parse and load every generated bundle against pinned Klipper
- 416 tests (`python -m unittest discover -s tests`); Playwright browser tests
  for the guided web form
- GPL-3.0; guides users to generate a complete machine `printer.cfg` bundle

## What works now

- CoreXY printer family (`flying_gantry`, `moving_bed`) with 250/300/350 mm bed
  presets, AB and AWD XY drives, 2-4 Z motors
- 18 mainboards, 24 toolhead electronics boards, 46 mechanical toolhead designs
- 8 probe types, CAN/USB/direct wiring, USB-to-CAN adapters
- Guided web form (Pyodide, GitHub Pages), GitHub Actions generator form
- Full test suite: `python -m unittest discover -s tests` passes

## Planned: YUDX mode + Monolith

Permission granted to reference `dumplinglab/YUDX-tool-changer` (upstream) and
`CNCTrix/yudx-klipper` when designing. Nothing committed yet.

Plan:
- Add **Monolith** printer family (`kinematics: monolith`) alongside CoreXY
  `flying_gantry` in `data/printers.json` — own geometry table, defaults,
  bed sizes, no AWD option.
- Add **`--yudx` mode**: machine-only `printer.cfg`, suppress `[extruder]`,
  `[heater_fan hotend_fan]`, toolhead-specific sections — those come from
  `yudx-klipper`'s `toolchanger/` via `configure.py --from-config`.
- Add **`--yudx-carriage none|tool-lite`**: direct wiring vs Fly Tool-Lite CAN.
- Manifest records `yudx: true` and `yudx_carriage`; `yudx-klipper`'s
  `inspect_config.py` reads the generated `printer.cfg` → `machine.json`.
- `yudx-klipper` gets only a docs reference; no code changes to that repo yet.
- Files to create/modify: `data/printers.json` (monolith), `data/flags.json`
  (yudx, yudx-carriage), `corexycfg/model.py` (Selection + resolve), `render.py`
  (suppress extruder in YUDX mode), `validate.py` (adjust REQUIRED_SECTIONS),
  `generate.py` (wire flags), new tests for YUDX mode + monolith, docs updates.

## Verification state

- Local unit suite: `python -m unittest discover -s tests` passes on the base
  corexy-klipper-config-gen code
- CI workflows: `test.yml`, `browser-tests.yml`, `klipper-floor.yml`,
  `klipper-latest.yml`, `source-links.yml`, `live-smoke.yml`
- Nothing has run on a physical printer; this is a config generator only

## Exact next step

1. Implement Monolith printer family in `data/printers.json`
2. Implement `--yudx` and `--yudx-carriage` flags in `data/flags.json`
3. Add `yudx`/`yudx_carriage` to `Selection` dataclass and `Catalog.resolve()`
   in `corexycfg/model.py`
4. Update `corexycfg/render.py` to suppress extruder/toolhead sections in YUDX mode
5. Update `corexycfg/validate.py` REQUIRED_SECTIONS for YUDX mode
6. Wire flags in `generate.py`
7. Add tests for YUDX mode and monolith
8. Run full test suite, commit and push to `CNCTrix/yudx-klipper-config-gen`
