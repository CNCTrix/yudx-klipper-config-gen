# Progress — YUDX Klipper Config Gen

Agent rule: this file holds the current state only. History is in
[PROGRESS-archive.md](PROGRESS-archive.md), and every revision is in `CHANGELOG.md`.

Location: `G:\Projects\yudx-klipper-config-gen` only; the OneDrive copy is retired.
Every CNCTrix repository carries the same `G:\Projects` + GitHub rule in `AGENTS.md`.

## Tech stack

- Python 3.10+ standard library only (no third-party packages)
- `generate.py` CLI entry point; `yudxcfg/` package with `model.py`, `render.py`,
  `validate.py`, `geometry.py`, `ingest.py`, `flags.py`; all hardware data in
  `data/*.json`
- Browser-based generator via pure JavaScript in `docs/app.js` — all hardware
  data embedded, works entirely offline in the browser (no Pyodide, no server)
- GitHub Pages serves `/docs/` for the web form
- GPL-3.0

## What works now

- **Standalone machine config generator** — no dependencies on `yudx-klipper` or
  any other repo
- **YUDX printer families**: CoreXY (`yudx_corexy`) and Monolith (`yudx_monolith`)
  with geometry tables, defaults, bed sizes (250/300/350 mm)
- **YUDX mode is default**: machine-only `printer.cfg`, no `[extruder]`,
  `[heater_fan hotend_fan]`, `[fan]`, `[neopixel]` sections — those come from
  the user's toolchanger config generator
- **`--carriage none|tool-lite`**: direct wiring vs Fly Tool-Lite CAN
- **`docs/` folder**: browser-based guided form (`docs/index.html` + `docs/app.js`)
  — users can build a `printer.cfg` entirely in the browser at
  `https://cnctrix.github.io/yudx-klipper-config-gen/docs/index.html`; works on
  desktop and mobile, offline after load
- **CI**: `test.yml` runs unit tests on push; `live-smoke.yml` checks deployed
  files return HTTP 200 daily

## Verification state

- Local unit suite: 9 tests pass (`python -m unittest discover -s tests`)
- Generator manually verified: produces machine-only `printer.cfg` with no
  `[extruder]` section, `[include toolchanger/*.cfg]` comment, YUDX-specific
  user input instructions
- Web form tested: `docs/app.js` loads in browser, all config sections generate
  correctly (mcu, printer, steppers x/y/z0-z3, heater_bed, probe, controller
  fan, idle_timeout, quad_gantry_level, safe_z_home, G32, PARK), no undefined
  variables; download produces valid `printer.cfg`
- Nothing has run on a physical printer; this is a config generator only

## Exact next step

Verify the deployed web form at
`https://cnctrix.github.io/yudx-klipper-config-gen/docs/index.html` loads and
generates a config on desktop and mobile; enable GitHub Pages for `docs/` if not
already live.
