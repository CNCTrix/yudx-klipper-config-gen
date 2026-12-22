# YUDX Klipper Config Gen

Generate a machine `printer.cfg` for YUDX toolchanger builds — CoreXY or Monolith kinematics. This is a **standalone** config generator: it produces a machine-only config bundle that you then feed into `yudx-klipper`'s `configure.py --from-config` to add the toolchanger files (`tool_0.cfg`…`tool_7.cfg`, `00_config.cfg`, etc.).

## Run it now — Browser-based setup (no installation)

**[Open the setup generator](https://CNCTrix.github.io/yudx-klipper-config-gen/docs/index.html)** — step-by-step web form that runs entirely in your browser via Pyodide. Works on iPhone, Android, Windows, Mac, and Linux. Fill in your hardware choices and download the generated bundle.

> **Note:** GitHub Pages must be enabled for the `docs/` folder. In your repo settings, go to **Settings → Pages**, select branch `main` and folder `/docs`, then save. If Pages isn't enabled yet, the link above will show raw HTML instead of the working form.

## Quick start (command line)

```bash
# Clone the repo
git clone https://github.com/CNCTrix/yudx-klipper-config-gen.git
cd yudx-klipper-config-gen

# See all options
python generate.py --list

# Generate a machine config bundle (CoreXY, 300mm bed, Octopus V1.1 mainboard)
python generate.py --printer yudx_corexy --bed 300 --board octopus_v1_1 --out out/my-machine

# Monolith with Fly Tool-Lite CAN carriage
python generate.py --printer yudx_monolith --bed 300 --board octopus_v1_1 --carriage tool-lite --out out/my-yudx-tl
```

The generated bundle contains:

| File | Contents |
|------|----------|
| `printer.cfg` | Machine config: MCU, steppers (X/Y/Z), heater bed, fans, probe, leveling, G32/PARK |
| `essential_macros.cfg` | PRINT_START, PRINT_END, bed mesh, input shaper starters |
| `FIRMWARE.md` | MCU, bootloader, clock, flash commands per board |
| `WIRING_AND_BOM.md` | Wiring, power budget, fuse sizing |
| `VERIFY.md` — Commissioning checklist |
| `FRAME_FIT.md` — Optional frame fit check |
| `manifest.json` | Every selection, assumptions, validation results, sources |

Copy `printer.cfg` (and `essential_macros.cfg`) to `~/printer_data/config/` on your Klipper host, then run your toolchanger's config generator (`configure.py --from-config`) to add the toolchanger files.

## Kinematics

Two kinematics are supported:

| Kinematics | Description |
|------------|-------------|
| **CoreXY** (default) | Flying gantry, fixed bed, independent X/Y belts, 4 Z motors, QUAD_GANTRY_LEVEL |
| **Monolith** | Single belt drives X and Y together, 4 Z motors, QUAD_GANTRY_LEVEL |

## Carriage

Two carriage options:

| Carriage | Description |
|------------|-------------|
| **Direct wiring** (default) | Extruder, hotend fan, part fan, Z probe wired to the printer mainboard |
| **Fly Tool-Lite CAN** | Tool-Lite CAN board on the carriage; extruder, fans, probe on the Tool-Lite MCU |

With Tool-Lite, your toolchanger's config generator adds the `[mcu toolhead]` section with the CAN UUID.

## Installation

Requires Python 3.10+. No third-party packages. Works on Windows, macOS, and Linux.

```bash
git clone https://github.com/CNCTrix/yudx-klipper-config-gen.git
cd yudx-klipper-config-gen
python generate.py --list
```

## Combining with your toolchanger config

This repo generates the **machine** config. Your toolchanger's config generator adds the toolchanger files on top:

1. Generate machine `printer.cfg` here
2. Copy it to `~/printer_data/config/` on your Klipper host
3. Run your toolchanger's config generator (e.g. `configure.py --from-config`) to add `tool_0.cfg`…`tool_7.cfg`, `00_config.cfg`, etc.
4. Install both together for a complete config

## Mechanical build

The mechanical build, STLs, bill of materials and assembly guide live upstream in
[dumplinglab/YUDX-tool-changer](https://github.com/dumplinglab/YUDX-tool-changer).
This repo does not cover mechanical assembly.

## License

GPL-3.0. See [LICENSE](LICENSE).