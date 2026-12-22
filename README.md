# YUDX Klipper Config Gen

Generate a complete machine `printer.cfg` for YUDX toolchanger builds — CoreXY or
Monolith kinematics, with YUDX mode as the default. The output is consumed by
[yudx-klipper](https://github.com/CNCTrix/yudx-klipper)'s
`inspect_config.py` → `convert_config.py` → `configure.py --from-config` flow to
add the `toolchanger/` files (8 hotends, docks, latch, macros).

This is a sister repository to [CNCTrix/yudx-klipper](https://github.com/CNCTrix/yudx-klipper).
It generates the machine config; yudx-klipper adds the toolchanger on top.

## What it does

`yudx-klipper-config-gen` is a config generator: pick your hardware (mainboard,
bed size, probe, homing, etc.) and it renders a complete, valid Klipper
`printer.cfg` for your YUDX machine — no extruder, hotend fan, part fans, or LEDs
(those come from yudx-klipper's toolchanger via `configure.py --from-config`).

Every generated bundle contains:

| File | Contents |
|------|----------|
| `printer.cfg` | Machine config: MCU, steppers (X/Y/Z), heater bed, fans, probe, leveling, safe-Z home, G32/PARK |
| `essential_macros.cfg` | PRINT_START, PRINT_END, bed mesh, input shaper starters |
| `manifest.json` | Every selection, assumptions, validation results, sources |

Copy `printer.cfg` (and `essential_macros.cfg`) into your Klipper config directory,
then follow [yudx-klipper](https://github.com/CNCTrix/yudx-klipper) Step 4 Path 2
to add the toolchanger files.

## Kinematics

YUDX supports two kinematics:

| Kinematics | Description |
|------------|-------------|
| **CoreXY** (default) | Flying gantry, fixed bed, independent X/Y belts, 4 Z motors, QUAD_GANTRY_LEVEL |
| **Monolith** | Single belt drives X and Y together, 4 Z motors, QUAD_GANTRY_LEVEL |

## Carriage

YUDX supports two carriage options:

| Carriage | Description |
|----------|-------------|
| **Direct wiring** (default) | Extruder, hotend fan, part fan, Z probe wired to the printer mainboard |
| **Fly Tool-Lite CAN** | Tool-Lite CAN board on the carriage; extruder, fans, probe on the Tool-Lite MCU |

With Tool-Lite, run `yudx-klipper`'s `configure.py --toolhead-board tool-lite --toolhead <UUID>` in Step 6.

## Usage

```bash
# See all options
python generate.py --list

# Basic YUDX CoreXY bundle
python generate.py --kinematics corexy --bed 300 --board octopus_v1_1 --out out/my-yudx

# YUDX Monolith with Tool-Lite CAN carriage
python generate.py --kinematics monolith --bed 300 --board octopus_v1_1 --carriage tool-lite --out out/my-yudx-tl

# Custom bed size
python generate.py --kinematics corexy --bed custom --build-x 350 --build-y 350 --build-z 300 --board manta_m8p_v1_1 --out out/custom

# Every combination (matrix)
python generate.py --matrix --out out/matrix
```

## Installation

Requires Python 3.10+. No third-party packages.

```bash
git clone https://github.com/CNCTrix/yudx-klipper-config-gen.git
cd yudx-klipper-config-gen
python generate.py --list
```

## Relationship to yudx-klipper

This repo generates the **machine** config. [yudx-klipper](https://github.com/CNCTrix/yudx-klipper)
adds the **toolchanger** on top:

1. Generate machine `printer.cfg` here
2. Copy it to `~/printer_data/config/` on your Klipper host
3. Follow [yudx-klipper Step 4 Path 2](https://github.com/CNCTrix/yudx-klipper/blob/main/docs/getting-started-step-04.md#have-a-printer-already)
   to inspect, convert, and build the toolchanger files
4. Install both together for a complete YUDX config

## Mechanical build

The mechanical build, STLs, bill of materials and assembly guide live upstream in
[dumplinglab/YUDX-tool-changer](https://github.com/dumplinglab/YUDX-tool-changer).
This repo does not cover mechanical assembly.

## License

GPL-3.0. See [LICENSE](LICENSE).
