# Progress — YUDX Klipper Config Gen

Agent rule: this file holds the current state only. History is in
[PROGRESS-archive.md](PROGRESS-archive.md), and every revision is in `CHANGELOG.md`.

Location: `G:\Projects\yudx-klipper-config-gen` only; the OneDrive copy is retired.
Every CNCTrix repository carries the same `G:\Projects` + GitHub rule in `AGENTS.md`.

## Tech stack

- Python 3.10+ standard library only (no third-party packages)
- `generate.py` CLI entry point; `yudxcfg/` package with `model.py`, `render.py`,
  `validate.py`, `geometry.py`; all hardware data in `data/*.json`
- Klipper config parser (`ConfigFileReader`) used in CI to parse generated bundles
- YUDX-first: generates machine `printer.cfg` for YUDX toolchanger integration
- GPL-3.0

## What works now

- Repository initialized from `CNCTrix/corexy-klipper-config-gen` skeleton
- YUDX printer families: CoreXY (flying gantry) and Monolith
- YUDX mode is the default: machine-only `printer.cfg`, no extruder/toolhead
  sections (those come from `yudx-klipper`'s `toolchanger/` via
  `configure.py --from-config`)
- Carriage: direct wiring or Fly Tool-Lite CAN
- Manifest records `yudx: true` and `yudx_carriage` for `yudx-klipper`'s
  `inspect_config.py` → `convert_config.py` → `configure.py --from-config` flow

## Verification state

- Nothing tested yet — initial commit
- Nothing has run on a physical printer; this is a config generator only

## Exact next step

1. Implement `generate.py` CLI entry point
2. Implement `yudxcfg/model.py` — Selection, Catalog, resolve() with YUDX mode
3. Implement `yudxcfg/render.py` — machine-only printer.cfg rendering
4. Implement `yudxcfg/validate.py` — validation for YUDX mode
5. Create `data/printers.json` — YUDX CoreXY and Monolith families
6. Create `data/flags.json` — YUDX flags (yudx, yudx-carriage)
7. Create `data/boards.json` — mainboards for YUDX builds
8. Write tests for YUDX mode and Monolith
9. Run full test suite, commit and push to `CNCTrix/yudx-klipper-config-gen`
