# YUDX Klipper Config Gen

Generate a machine `printer.cfg` for YUDX toolchanger builds — CoreXY or Monolith Gantry. Both are CoreXY in Klipper. This is a **standalone** config generator: it produces a machine-only config bundle that you then feed into `yudx-klipper`'s `configure.py --from-config` to add the toolchanger files (`tool_0.cfg`…`tool_7.cfg`, `00_config.cfg`, etc.).

## Run it now — Browser-based setup (no installation)

**[Open the setup generator](https://cnctrix.github.io/yudx-klipper-config-gen/)** — a five-step guided wizard that runs the real Python generator in your browser via Pyodide. Works on iPhone, Android, Windows, Mac, and Linux. Fill in your hardware choices and download the generated bundle. Advanced mode exposes every option, and the form keeps working offline after the first online visit. See [`docs/README.md`](docs/README.md) for the setup overview.

> **Note:** GitHub Pages must be enabled for the `docs/` folder. In your repo settings, go to **Settings → Pages**, select branch `main` and folder `/docs`, then save. Pages serves that folder as the site root, so the form lives at `/` (not `/docs/`).

## Quick start (command line)

```bash
# Clone the repo
git clone https://github.com/CNCTrix/yudx-klipper-config-gen.git
cd yudx-klipper-config-gen

# See all options
python generate.py --list

# Generate a machine config bundle (CoreXY, 300mm bed, Octopus V1.1 mainboard)
python generate.py --printer yudx_corexy --bed 300 --board octopus_v1_1 --out out/my-machine

# Monolith with Fly Tool-Lite CAN carriage and a USB-to-CAN adapter
python generate.py --printer yudx_monolith --bed 300 --board octopus_v1_1 \
  --carriage tool-lite --can-adapter btt_u2c_v2_1 --out out/my-yudx-tl

# Custom bed size (any numeric millimetre value)
python generate.py --printer yudx_corexy --bed 320 --board octopus_v1_1 --out out/my-custom

# CoreXY AWD (four XY motors) on a nine-driver board
python generate.py --printer yudx_corexy --bed 300 --board mellow_flyboard_407zg \
  --xy-drive awd --out out/my-awd

# Monolith with a fixed gantry, 2 Z motor moving bed, Z tilt and no bed mesh
python generate.py --printer yudx_monolith --bed 300 --board octopus_v1_1 \
  --gantry-style fixed_gantry --z-motors 2 --bed-mesh off --out out/my-monolith

# CoreXY with a fixed gantry and 3 Z motors
python generate.py --printer yudx_corexy --bed 300 --board octopus_v1_1 \
  --gantry-style fixed_gantry --z-motors 3 --out out/my-corexy-fixed
```

The generated bundle contains:

| File | Contents |
|------|----------|
| `printer.cfg` | Machine config: MCU, steppers (X/Y/Z), heater bed, controller fan, probe, leveling, safe Z home, G32/PARK |
| `essential_macros.cfg` | PRINT_START, PRINT_END, bed mesh (unless disabled) and input shaper starters (omitted with `--no-starters`) |
| `FIRMWARE.md` | MCU, bootloader, clock, flash commands per board, plus CAN/Tool-Lite notes |
| `WIRING_AND_BOM.md` | Choice-based bill of materials, per-choice wiring connections and pinout, power budget, fuse sizing, mains AC distribution (inlet, branch fuses, AC distribution block, 24 V and 48 V supplies), carriage and CAN adapter section |
| `VERIFY.md` | Commissioning checklist |
| `FRAME_FIT.md` | Measured frame fit check; only written when frame measurements are supplied |
| `manifest.json` | Every selection, assumptions, validation results, sources |

The machine config deliberately has no `[extruder]`, hotend fan, part fans or LEDs — those come from your toolchanger's config generator.

Copy `printer.cfg` (and `essential_macros.cfg`) to `~/printer_data/config/` on your Klipper host, then run your toolchanger's config generator (`configure.py --from-config`) to add the toolchanger files.

## Kinematics and gantry style

Two kinematics are supported:

| Kinematics | Description |
|------------|-------------|
| **CoreXY** (default) | Stock Voron CoreXY belt path, Y rails on top of the Y extrusions; default gantry style is flying gantry |
| **Monolith** | Monolith Gantry CoreXY layout (two belts, flipped belt path, Y rails on the inner side of the Y extrusions, front X rail); default gantry style is fixed gantry |

Each printer offers two gantry styles:

| Gantry style | Leveling | Z motors |
|--------------|----------|----------|
| **Flying gantry** | `[quad_gantry_level]`, fixed bed | 4 |
| **Fixed gantry** | `[z_tilt]`, moving bed | 4, 3 or 2 |

Both printers offer AB (two XY drivers) and AWD (four XY motors). AWD uses Klipper's `generic_cartesian` kinematics with carriage and four XY stepper sections (`a0`, `a1`, `b0`, `b1`). On an eight-driver board the second X and Y motors reuse the E sockets, so the extruder must be driven by your toolchanger or a toolhead board; the generator warns when this applies. Boards without X1/Y1 sockets are rejected for AWD.

Bed presets are 250, 300 and 350 mm. Any other numeric size is accepted as a custom bed and derives its leveling geometry (QGL corners/points or Z-tilt positions/points) from the bed and build dimensions. The generator can also override the geometry (`--gantry-corners`, `--z-positions`, `--level-points`) and motion values (`--z-rotation-distance`, `--z-gear-ratio`, `--max-velocity`, `--max-accel`, `--max-z-velocity`, `--max-z-accel`, `--square-corner-velocity`).

## Leveling and bed mesh

| Gantry style | Leveling | Bed mesh |
|--------------|----------|----------|
| Flying gantry | `[quad_gantry_level]` | `[bed_mesh]` and `BED_MESH_CALIBRATE` when a probe is fitted |
| Fixed gantry | `[z_tilt]` with one Z position per motor | `[bed_mesh]` and `BED_MESH_CALIBRATE` when a probe is fitted |

Use `--bed-mesh off` to omit `[bed_mesh]` and `BED_MESH_CALIBRATE`.

The probe list includes the **stock YUDX toolchanger Omron D2F-01 microswitch**
(`--probe yudx_omron`). It is a normally closed switch on the toolhead with a
pull-up; its starting offsets (X 3, Y 12) come from the upstream `dumplinglab/YUDX-tool-changer`
Klipper example, so measure them and `z_offset` on your printer. The switch
button sits above the nozzle: never home Z, level or mesh with a tool mounted.

## Mainboards

The board catalog matches `corexy-klipper-config-gen`: 18 boards with their versions, firmware options, HV 48 V driver data and CAN notes, plus the old `spider_v2_2` id for saved links. Boards with an HV driver input accept `--psu-voltage 48` when their driver data records HV drivers (`TMC5160`/`TMC2160`).

## Carriage

Two carriage options:

| Carriage | Description |
|------------|-------------|
| **Direct wiring** (default) | Extruder, hotend fan, part fan and Z probe wired to the printer mainboard |
| **Fly Tool-Lite CAN** | Tool-Lite CAN board on the carriage; extruder, fans and probe are on the Tool-Lite MCU |

Tool-Lite is CAN-only. Many of the supported mainboards have a native CAN bus; on a board without native CAN, select a USB-to-CAN adapter (`--can-adapter`) and the generator warns if none is picked. With Tool-Lite, your toolchanger's config generator adds the `[mcu toolhead]` section with the CAN UUID.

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
