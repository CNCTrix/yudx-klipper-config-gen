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
- Browser-based generator via Pyodide in `docs/` — runs entirely in the browser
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
- **`docs/` folder**: browser-based guided form running via Pyodide — users can
  build a config entirely in the browser at
  `https://cnctrix.github.io/yudx-klipper-config-gen/docs/index.html`
- **CI**: `test.yml` runs unit tests on push; `live-smoke.yml` checks deployed
  files return HTTP 200 daily

## Verification state

- Local unit suite: 9 tests pass (`python -m unittest discover -s tests`)
- Generator manually verified: produces machine-only `printer.cfg` with no
  `[extruder]` section, `[include toolchanger/*.cfg]` comment, YUDX-specific
  user input instructions
- Web form tested: Pyodide loads, catalog resolves, config generates in browser
- Nothing has run on a physical printer; this is a config generator only

## Exact next step

None — initial implementation complete. Enable GitHub Pages for
`docs/` folder in repo settings to make the web form live at
`https://cnctrix.github.io/yudx-klipper-config-gen/docs/index.html`.
