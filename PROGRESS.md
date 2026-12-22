# Progress — YUDX Klipper Config Gen

Agent rule: this file holds the current state only. History is in
[PROGRESS-archive.md](PROGRESS-archive.md), and every revision is in `CHANGELOG.md`.

Location: `G:\Projects\yudx-klipper-config-gen` only; the OneDrive copy is retired.
Every CNCTrix repository carries the same `G:\Projects` + GitHub rule in `AGENTS.md`.

## Tech stack

- Python 3.10+ standard library only (no third-party packages)
- `generate.py` CLI entry point; `yudxcfg/` package with `model.py`, `render.py`,
  `validate.py`, `flags.py`; all hardware data in `data/*.json`
- Klipper config parser (`ConfigFileReader`) used in CI to parse generated bundles
- YUDX-first: generates machine `printer.cfg` for YUDX toolchanger integration
- GPL-3.0

## What works now

- Repository cloned from `CNCTrix/corexy-klipper-config-gen` and fully rewritten
  as a YUDX-first config generator
- YUDX printer families: CoreXY (`yudx_corexy`) and Monolith (`yudx_monolith`)
  in `data/printers.json` with geometry tables, defaults, bed sizes (250/300/350 mm)
- YUDX mode is the default: machine-only `printer.cfg`, no `[extruder]`,
  `[heater_fan hotend_fan]`, `[fan]`, `[neopixel]` sections — those come from
  `yudx-klipper`'s `toolchanger/` via `configure.py --from-config`
- `--carriage none|tool-lite` for direct wiring vs Fly Tool-Lite CAN
- Manifest records `yudx: true` (implicit) and `yudx_carriage` for
  `yudx-klipper`'s `inspect_config.py` → `convert_config.py` →
  `configure.py --from-config` flow
- 9 unit tests pass: YUDX mode rendering, suppression of extruder sections,
  Monolith kinematics, Tool-Lite carriage, manifest fields
- Generator produces valid `printer.cfg` + `essential_macros.cfg` + `manifest.json`

## Verification state

- Local unit suite: 9 tests pass (`python -m unittest discover -s tests`)
- Generator manually verified: produces machine-only `printer.cfg` with no
  `[extruder]` section, `[include toolchanger/*.cfg]` comment, YUDX-specific
  user input instructions
- Nothing has run on a physical printer; this is a config generator only

## Exact next step

None — initial implementation complete. The sister repo is ready for use.
`yudx-klipper` docs (Step 4 Path 1) can be updated to reference this generator
as a future change.
