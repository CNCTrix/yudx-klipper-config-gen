# YUDX Klipper Config Gen

Generate a complete machine `printer.cfg` for Klipper toolchanger builds — CoreXY or
Monolith kinematics. The output is a machine-only config: the toolchanger files
(`tool_0.cfg`…`tool_7.cfg`, `00_config.cfg`, etc.) are added separately by your
toolchanger's config generator (`configure.py --from-config` or equivalent).

This is a standalone config generator. It produces a machine `printer.cfg` that you
then combine with your toolchanger configuration. It is not tied to any specific
toolchanger repo.

## What it does

`yudx-klipper-config-gen` is a config generator: pick your hardware (mainboard,
bed size, probe, homing, kinematics, etc.) and it renders a complete, valid Klipper
`printer.cfg` for your machine — no extruder, hotend fan, part fans, or LEDs
(those come from your toolchanger's config generator).

Every generated bundle contains:

| File | Contents |
|------|----------|
| `printer.cfg` | Machine config: MCU, steppers (X/Y/Z), heater bed, fans, probe, leveling, safe-Z home, G32/PARK |
| `essential_macros.cfg` | PRINT_START, PRINT_END, bed mesh, input shaper starters |
| `manifest.json` | Every selection, assumptions, validation results, sources |

Copy `printer.cfg` (and `essential_macros.cfg`) into your Klipper config directory,
then run your toolchanger's config generator to add the toolchanger files.

## Kinematics

Two kinematics are supported:

| Kinematics | Description |
|------------|-------------|
| **CoreXY** (default) | Flying gantry, fixed bed, independent X/Y belts, 4 Z motors, QUAD_GANTRY_LEVEL |
| **Monolith** | Single belt drives X and Y together, 4 Z motors, QUAD_GANTRY_LEVEL |

## Carriage

Two carriage options:

| Carriage | Description |
|----------|-------------|
| **Direct wiring** (default) | Extruder, hotend fan, part fan, Z probe wired to the printer mainboard |
| **Fly Tool-Lite CAN** | Tool-Lite CAN board on the carriage; extruder, fans, probe on the Tool-Lite MCU |

With Tool-Lite, your toolchanger config generator adds the `[mcu toolhead]` section
with the CAN UUID.

## Usage

```bash
# See all options
python generate.py --list

# Basic CoreXY bundle
python generate.py --kinematics corexy --bed 300 --board octopus_v1_1 --out out/my-machine

# Monolith with Tool-Lite CAN carriage
python generate.py --kinematics monolith --bed 300 --board octopus_v1_1 --carriage tool-lite --out out/my-machine-tl

# Custom bed size
python generate.py --kinematics corexy --bed custom --build-x 350 --build-y 350 --build-z 300 --board manta_m8p_v1_1 --out out/custom

# Every combination (matrix)
python generate.py --matrix --out out/matrix
```

## Installation

Requires Python 3.10+. No third-party packages. Works on Windows, macOS, and Linux.

```bash
git clone https://github.com/CNCTrix/yudx-klipper-config-gen.git
cd yudx-klipper-config-gen
python generate.py --list
```

## Combining with your toolchanger config

This repo generates the **machine** config. Your toolchanger's config generator
adds the toolchanger files on top:

1. Generate machine `printer.cfg` here
2. Copy it to `~/printer_data/config/` on your Klipper host
3. Run your toolchanger's config generator (e.g. `configure.py --from-config`)
   to add `tool_0.cfg`…`tool_7.cfg`, `00_config.cfg`, etc.
4. Install both together for a complete config

## Mechanical build

The mechanical build, STLs, bill of materials and assembly guide live upstream in
[dumplinglab/YUDX-tool-changer](https://github.com/dumplinglab/YUDX-tool-changer).
This repo does not cover mechanical assembly.

## License

GPL-3.0. See [LICENSE](LICENSE).
