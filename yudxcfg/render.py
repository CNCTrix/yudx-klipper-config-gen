"""Render a selected YUDX configuration into Klipper config files and notes.

YUDX mode is the default: the generated printer.cfg is machine-only. The
extruder, hotend fan, part fans, and LEDs come from yudx-klipper's
toolchanger/ via configure.py --from-config, not from this generator.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import Any

from .model import Selection

SERIAL_PLACEHOLDER = "/dev/serial/by-id/REPLACE_WITH_YOUR_MCU_ID"
THERMISTOR_PLACEHOLDER = "REPLACE_WITH_YOUR_THERMISTOR"


def _lines(values: list[str], indent: str = "   ") -> str:
    return "\n".join(f"{indent}{value}" for value in values)


def _current_role(name: str) -> str:
    if name[0] in ("x", "y"):
        return "xy"
    if name.startswith("z"):
        return "z"
    return "e"


def _klipper_name(name: str) -> str:
    """Map an internal motor key to its Klipper section name."""
    if name == "z0":
        return "z"
    return name


def _driver_type(driver: dict, name: str) -> str:
    """Return the driver type actually used for one motor."""
    return driver.get("per_motor", {}).get(name, {}).get("type", driver["type"])


def _driver_section(
    name: str, pins: dict, driver: dict,
    sensorless: bool = False, diag_pin: str | None = None,
) -> str:
    role = _current_role(name)
    override = driver.get("per_motor", {}).get(name, {})
    driver_type = override.get("type", driver["type"])
    mode = override.get("mode", driver["mode"])
    run_current = override.get("run_current", driver["run_current"][role])
    sense = override.get(
        "sense_resistor",
        driver["sense_resistor"].get(role, driver["sense_resistor"].get("default")),
    )
    if sense is None or run_current is None:
        raise ValueError(f"no driver current/sense data for {name}")

    target = "extruder" if name == "e" else f"stepper_{_klipper_name(name)}"
    lines = [f"[tmc{int(str(driver_type).replace('tmc', ''))} {target}]"]
    if mode == "uart":
        lines.append(f"uart_pin: {pins['driver_pin']}")
    elif mode == "spi_bus":
        lines.append(f"spi_bus: {override.get('spi_bus', driver.get('spi_bus', 'spi4'))}")
        lines.append(f"cs_pin: {pins['driver_pin']}")
    elif mode == "spi_software":
        lines.append(f"cs_pin: {pins['driver_pin']}")
        spi = driver["spi"]
        lines.append(f"spi_software_miso_pin: {spi['miso']}")
        lines.append(f"spi_software_mosi_pin: {spi['mosi']}")
        lines.append(f"spi_software_sclk_pin: {spi['sclk']}")
    else:
        raise ValueError(f"unsupported driver mode {mode!r} for {name}")

    for key, value in override.get("extra", driver.get("extra", {})).items():
        lines.append(f"{key}: {value}")
    lines.append(f"run_current: {run_current}")
    if driver_type != "tmc2240":
        lines.append(f"sense_resistor: {sense}")
    if sensorless:
        diag = diag_pin
        if "REPLACE_WITH" in (diag or ""):
            diag = "^" + (diag or "")
        elif diag and not diag.startswith(("^", "!", "~")):
            diag = "^" + diag
        if driver_type == "tmc5160":
            lines.append(f"diag1_pin: {diag}")
            lines.append("driver_SGT: -64  # tune with SET_TMC_FIELD")
        else:
            lines.append(f"diag_pin: {diag}")
            lines.append("driver_SGTHRS: 255  # 255 = most sensitive; tune with SET_TMC_FIELD")
    return "\n".join(lines) + "\n"


def _stepper_section(
    name: str, pins: dict, defaults: dict, geometry: dict, leveling: str,
    virtual_endstop: bool = False, zero_homing_retract: bool = False,
    xy_virtual_endstop: str | None = None, full_steps: str = "200",
) -> str:
    lines = [f"[stepper_{_klipper_name(name)}]"]
    for key in ("step_pin", "dir_pin", "enable_pin"):
        lines.append(f"{key}: {pins[key]}")
    lines.append(f"microsteps: {defaults['microsteps']}")
    if str(full_steps) != "200":
        lines.append(f"full_steps_per_rotation: {full_steps}")

    if name == "x" or name == "y":
        lines.append(f"rotation_distance: {defaults['xy_rotation_distance']}")
        if xy_virtual_endstop:
            lines.append(f"endstop_pin: {xy_virtual_endstop}:virtual_endstop")
        else:
            lines.append(f"endstop_pin: {pins['endstop_pin']}")
        lines.append("position_min: 0")
        limit = geometry.get(f"{name}_max", geometry["xy_max"])
        lines.append(f"position_endstop: {limit}")
        lines.append(f"position_max: {limit}")
        lines.append(f"homing_speed: {20 if xy_virtual_endstop else defaults['xy_homing_speed']}")
        lines.append(
            f"homing_retract_dist: {0 if xy_virtual_endstop else defaults['homing_retract_dist']}"
        )
        lines.append(f"homing_positive_dir: {defaults['homing_positive_dir']}")
    elif name.startswith("z"):
        lines.append(f"rotation_distance: {defaults['z_rotation_distance']}")
        if defaults.get("z_gear_ratio"):
            lines.append(f"gear_ratio: {defaults['z_gear_ratio']}")
        if name == "z0":
            if virtual_endstop:
                lines.append("endstop_pin: probe:z_virtual_endstop")
                if zero_homing_retract:
                    lines.append("homing_retract_dist: 0")
            else:
                lines.append(f"endstop_pin: {pins['endstop_pin']}")
                lines.append(f"position_endstop: {defaults['z_endstop_position']}")
            lines.append(f"position_max: {geometry['z_max']}")
            lines.append(f"position_min: {defaults['z_position_min']}")
            lines.append(f"homing_speed: {defaults['z_homing_speed']}")
            lines.append(f"second_homing_speed: {defaults['z_second_homing_speed']}")
            if not zero_homing_retract:
                lines.append(f"homing_retract_dist: {defaults['z_homing_retract_dist']}")
    return "\n".join(lines) + "\n"


def render_printer_cfg(selection: Selection, generated_on: str | None = None) -> str:
    sel = selection
    defaults = sel.defaults
    pins = sel.pins
    driver = sel.hv_driver or sel.driver
    geometry = sel.geometry
    generated_on = generated_on or date.today().isoformat()
    mcu = "mcu"

    probe_cfg = sel.probe or {}
    probe_id = probe_cfg.get("id", "inductive")
    no_probe = probe_id in ("none", "sensorless")
    virtual_probe = sel.z_homing == "probe"
    zero_homing_retract = probe_id in ("cartographer", "beacon")

    mesh_bounds, mesh_points = _mesh_layout(sel)

    warnings = []
    if sel.board["confidence"] != "verified":
        warnings.append(
            f"BOARD DATA IS {sel.board['confidence'].upper()}: {sel.board['name']} "
            "has no official upstream template. Verify every pin on hardware."
        )
    if sel.printer["leveling"] == "z_tilt":
        warnings.append(
            "YUDX Monolith Z rotation_distance defaults to 40 (TR8x8). Use 4 for TR8x4 or 2 for TR8x2."
        )
    if sel.board["id"] == "octopus_pro_v1_0":
        warnings.append(
            "Octopus Pro V1.0 was sold with several MCUs. Confirm the chip marking before flashing."
        )
    if sel.carriage == "tool-lite":
        warnings.append(
            "YUDX with Tool-Lite carriage: run yudx-klipper's "
            "configure.py --toolhead-board tool-lite --toolhead <UUID> in "
            "Step 6 to add the CAN toolhead MCU."
        )
    warnings.extend(sel.build_warnings or [])
    warnings.extend(sel.compat_warnings or [])
    if sel.starters:
        warnings.append(
            "Essential start macros, bed mesh and input-shaper starters are in "
            "essential_macros.cfg; tune them for your slicer and machine before printing."
        )
    if "REPLACE_WITH" in (sel.probe_control_pin or ""):
        warnings.append("BLTouch control pin is a placeholder; supply it with --probe-control-pin.")
    if probe_id in ("beacon", "cartographer"):
        warnings.append(
            f"{probe_cfg['name']} serial/UUID is a placeholder; fill it from "
            "ls /dev/serial/by-id/ or canbus_query.py can0."
        )
    if probe_id == "sensorless":
        warnings.append("Sensorless homing requires real diag pins and SGTHRS tuning before use.")
    if mesh_bounds is None:
        warnings.append(
            "Bed mesh omitted: no Z probe is fitted."
            if no_probe
            else "Bed mesh omitted: probe offsets leave no usable mesh area inside the bed."
        )
    if sel.xy_homing == "sensorless":
        if "REPLACE_WITH" in sel.xy_diag_x or "REPLACE_WITH" in sel.xy_diag_y:
            warnings.append(
                "XY uses TMC stall homing with placeholder diag pins; supply "
                "--xy-diag-x/--xy-diag-y before homing."
            )
        warnings.append(
            "Tune driver_SGTHRS / driver_SGT with SET_TMC_FIELD before relying on XY stall homing."
        )
    if sel.z_homing == "endstop" and probe_cfg.get("virtual_endstop"):
        warnings.append(
            f"{probe_cfg['name']} normally requires Z virtual-endstop homing; "
            "confirm a physical Z endstop is wired."
        )

    out: list[str] = [
        "# ===========================================================================",
        "# DRAFT CONFIGURATION - REVIEW EVERY SECTION BEFORE POWERING THE PRINTER",
        "# ===========================================================================",
        f"# Generated: {generated_on} by yudx-klipper-config-gen",
        f"# Machine: {sel.name}",
        f"# Bed: {sel.bed}mm | Build area: {sel.build_x} x {sel.build_y} x {sel.build_z} mm",
        f"# Leveling: {sel.printer['leveling']} | Z motors: {sel.z_motors}",
        f"# Homing: XY={sel.xy_homing} | Z={sel.z_homing} via {probe_cfg.get('name', 'probe')}",
        f"# Mainboard: {sel.board['name']} / {sel.variant['label']}",
        f"# Firmware: {sel.firmware['label']}",
        f"# Pin data confidence: {sel.board['confidence']}",
        "# Sources: " + ", ".join(sel.board["sources"]),
        "#",
        "# YUDX machine config: extruder, hotend fan, part fans, and LEDs come",
        "# from yudx-klipper's toolchanger/ via configure.py --from-config.",
        "# Do not add them here.",
        "#",
        "# REQUIRED USER INPUT:",
        "#   1. [mcu] serial -> actual /dev/serial/by-id/... entry",
    ]
    out.append(f"#   2. Run yudx-klipper's inspect_config.py on this printer.cfg")
    out.append("#      then convert_config.py and configure.py --from-config to build")
    out.append("#      the toolchanger/ folder (extruder, hotend fan, part fans, LEDs).")
    out.append("#   3. Copy toolchanger/ next to printer.cfg on the Klipper host.")
    out.append("#   4. Thermistor types, safe Z home XY, probe offset, PID and rotation distances")
    for warning in warnings:
        out.append(f"# WARNING: {warning}")
    out.extend([
        "# ===========================================================================",
        "",
        "[mcu]",
        f"serial: {SERIAL_PLACEHOLDER}",
    ])
    if sel.board.get("host"):
        out.append(f"# Host note: {sel.board['host']}")
    out.extend([
        "",
        "[printer]",
        f"kinematics: {sel.kinematics}",
        f"max_velocity: {defaults['max_velocity']}",
        f"max_accel: {defaults['max_accel']}",
        f"max_z_velocity: {defaults['max_z_velocity']}",
        f"max_z_accel: {defaults['max_z_accel']}",
        f"square_corner_velocity: {defaults['square_corner_velocity']}",
        "",
    ])

    # Stepper sections: X, Y, Z motors (no extruder in YUDX mode)
    for name in ["x", "y"] + [f"z{i}" for i in range(sel.z_motors)]:
        out.append(
            _stepper_section(
                name, pins[name], defaults, geometry, sel.printer["leveling"],
                virtual_endstop=virtual_probe and name == "z0",
                zero_homing_retract=zero_homing_retract and name == "z0",
            )
        )

    # Driver sections for X, Y, Z motors
    for name in ["x", "y"] + [f"z{i}" for i in range(sel.z_motors)]:
        out.append(
            _driver_section(
                name, pins[name], driver,
                sensorless=sel.xy_homing == "sensorless" and name in ("x", "y"),
                diag_pin=sel.xy_diag_x if name == "x" else sel.xy_diag_y,
            )
        )

    # Heater bed
    out.extend([
        "[heater_bed]",
        f"heater_pin: {pins['bed']['heater_pin']}",
        f"sensor_type: {(sel.bed_thermistor or {}).get('sensor_type') or THERMISTOR_PLACEHOLDER}",
        f"sensor_pin: {pins['bed']['sensor_pin']}",
        "max_power: 0.6",
        "min_temp: 0",
        "max_temp: 120",
        "control: pid",
        "",
    ])

    # Probe
    probe_pin = sel.probe_pin
    if probe_id == "bltouch":
        control_pin = sel.probe_control_pin
        sensor = probe_pin or "REPLACE_WITH_YOUR_BLTOUCH_SENSOR_PIN"
        if not sensor.startswith("^"):
            sensor = "^" + sensor
        out.extend([
            "[bltouch]",
            f"sensor_pin: {sensor}",
            f"control_pin: {control_pin or 'REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN'}",
            f"x_offset: {sel.probe_x_offset}",
            f"y_offset: {sel.probe_y_offset}",
            "z_offset: 0",
            "speed: 10.0",
            "samples: 3",
            "sample_retract_dist: 3.0",
            "",
        ])
    elif probe_id == "beacon":
        out.extend([
            "[beacon]",
            f"serial: {probe_cfg['serial_placeholder']}",
            f"x_offset: {sel.probe_x_offset}",
            f"y_offset: {sel.probe_y_offset}",
            "trigger_distance: 2",
            "# Calibrate with BEACON_CALIBRATE; set home_xy_position in [safe_z_home].",
            "",
        ])
    elif probe_id == "cartographer":
        out.extend([
            "[cartographer]",
            "mcu: cartographer",
            f"x_offset: {sel.probe_x_offset}",
            f"y_offset: {sel.probe_y_offset}",
            "verbose: no",
            "# Calibrate with CARTOGRAPHER_CALIBRATE.",
            "",
        ])
    elif no_probe:
        out.append("# No Z probe is fitted: [stepper_z] uses the mainboard Z endstop.")
        if probe_id == "sensorless":
            out.extend([
                "# XY stall homing is available with xy_homing=sensorless; fill in the real DIAG",
                "# pins and tune driver_SGTHRS (TMC2209/2240) or driver_SGT (TMC5160) first.",
            ])
        else:
            out.append(
                "# X/Y home on their endstops; choose sensorless XY homing to use TMC stall guard."
            )
        out.append("")
    else:
        out.extend([
            "[probe]",
            f"pin: {probe_pin}",
            f"x_offset: {sel.probe_x_offset}",
            f"y_offset: {sel.probe_y_offset}",
            "z_offset: 0",
            "speed: 10.0",
            "samples: 3",
            "samples_result: median",
            "sample_retract_dist: 3.0",
            "samples_tolerance: 0.006",
            "samples_tolerance_retries: 3",
            "",
        ])

    # Fans
    fan_pin = pins.get("fan_pin")
    if fan_pin:
        out.extend(["[fan]", f"pin: {fan_pin}", "kick_start_time: 0.5", ""])
    hotend_fan_pin = pins.get("hotend_fan_pin")
    if hotend_fan_pin and sel.carriages != "tool-lite":
        # Hotend fan on Tool-Lite is on the Tool-Lite MCU, configured by yudx-klipper
        out.append(
            f"# Hotend fan: size not specified; check the design's shroud"
        )
        out.extend([
            "[heater_fan hotend_fan]",
            f"pin: {hotend_fan_pin}",
            "kick_start_time: 0.5",
            "heater: extruder",
            "heater_temp: 50.0",
            "",
        ])
    if sel.carriage != "tool-lite" and pins.get("controller_fan_pin"):
        out.extend([
            "[heater_fan controller_fan]",
            f"pin: {pins['controller_fan_pin']}",
            "kick_start_time: 0.5",
            "heater: heater_bed",
            "heater_temp: 45.0",
            "",
        ])

    out.extend(["[idle_timeout]", "timeout: 1800", ""])

    # Leveling
    if sel.printer["leveling"] == "quad_gantry_level":
        out.extend([
            "[quad_gantry_level]",
            "gantry_corners:",
            _lines(geometry["gantry_corners"]),
            "points:",
            _lines(geometry["points"]),
            f"speed: {defaults['qgl_speed']}",
            f"horizontal_move_z: {defaults['qgl_horizontal_move_z']}",
            f"retries: {defaults['qgl_retries']}",
            f"retry_tolerance: {defaults['qgl_retry_tolerance']}",
            f"max_adjust: {defaults['qgl_max_adjust']}",
            "",
        ])
        level_command = "QUAD_GANTRY_LEVEL"
    else:
        out.extend([
            "[z_tilt]",
            "z_positions:",
            _lines(geometry.get("z_positions", [])),
            "points:",
            _lines(geometry["points"]),
            f"speed: {defaults['qgl_speed']}",
            f"horizontal_move_z: {defaults['qgl_horizontal_move_z']}",
            f"retries: {defaults['qgl_retries']}",
            f"retry_tolerance: {defaults['qgl_retry_tolerance']}",
            "",
        ])
        level_command = "Z_TILT_ADJUST"

    safe_x = min(float(sel.bed), float(sel.build_x)) / 2
    safe_y = min(float(sel.bed), float(sel.build_y)) / 2
    home_command = "HOME_SEQ" if sel.xy_homing == "sensorless" else "G28"
    if sel.xy_homing == "sensorless":
        sequence = [
            "[gcode_macro HOME_SEQ]",
            "gcode:",
            "    G90",
            "    G28 Y0",
            "    G0 Y5 F1200",
            "    G4 P2000",
            "    G28 X0",
            "    G0 X5 F1200",
        ]
        if virtual_probe:
            sequence.append(f"    G0 X{safe_x:g} Y{safe_y:g} F6000")
        sequence.extend(["    G28 Z0", ""])
        out.extend(sequence)

    if virtual_probe:
        home_xy = (safe_x, safe_y)
        home_note = (
            "# Probe homing: usable-area centre; refine after PROBE_CALIBRATE "
            "if the probe is far from the nozzle."
        )
    elif sel.z_endstop_x and sel.z_endstop_y:
        switch_x, switch_y = sel.z_endstop_x, sel.z_endstop_y
        home_xy = (float(switch_x), float(switch_y))
        home_note = "# Physical Z switch: Z homes at the measured switch position."
    else:
        home_xy = (safe_x, safe_y)
        home_note = (
            "# Physical Z endstop: bed centre by default. Enter a custom switch "
            "position only if yours is elsewhere."
        )
    out.extend([
        "[safe_z_home]",
        home_note,
        f"home_xy_position: {home_xy[0]:g},{home_xy[1]:g}",
        f"speed: {defaults['safe_z_speed']}",
        f"z_hop: {defaults['safe_z_hop']}",
        "",
    ])
    final_home = ["    G28 Z0"]
    destination = (
        "the probe position" if virtual_probe
        else "the switch position" if sel.z_endstop_x and sel.z_endstop_y
        else "the bed centre"
    )
    final_note = (
        f"# Final Z home after leveling: the safe Z home returns to {destination}."
    )
    out.extend([
        "[gcode_macro G32]",
        final_note,
        "gcode:",
        f"    {home_command}",
        f"    {level_command}",
        *final_home,
        f"    G0 X{geometry['park'][0]} Y{geometry['park'][1]} Z20 F6000",
        "",
        "[gcode_macro PARK]",
        "gcode:",
        "    G90",
        f"    G0 X{geometry['park'][0]} Y{geometry['park'][1]} Z20 F6000",
        "",
    ])
    if sel.starters:
        out.extend([
            "",
            "# Essential start macros, bed mesh and input-shaper starter live in their",
            "# own file so they can be edited or replaced without touching this one.",
            "[include essential_macros.cfg]",
        ])
    else:
        out.extend([
            "# Slicer-specific PRINT_START / PRINT_END macros are intentionally omitted.",
            "# Add your own after the basic commissioning checks in VERIFY.md pass.",
        ])
    return "\n".join(out).rstrip() + "\n"


def _mesh_layout(sel: Selection):
    """The usable bed-mesh rectangle and the point count that fits it."""
    if (sel.probe or {}).get("id") in ("none", "sensorless"):
        return None, 0
    margin = 10.0
    bed_size = float(sel.bed)
    probe_x = float(sel.probe_x_offset)
    probe_y = float(sel.probe_y_offset)
    mesh_min_x = max(margin, margin + probe_x)
    mesh_max_x = min(bed_size - margin, float(sel.build_x) - margin + probe_x)
    mesh_min_y = max(margin, margin + probe_y)
    mesh_max_y = min(bed_size - margin, float(sel.build_y) - margin + probe_y)
    if mesh_min_x >= mesh_max_x or mesh_min_y >= mesh_max_y:
        return None, 0
    span = min(mesh_max_x - mesh_min_x, mesh_max_y - mesh_min_y)
    return (mesh_min_x, mesh_max_x, mesh_min_y, mesh_max_y), max(
        3, min(7, int(round(span / 60)) + 1)
    )


def render_macros_cfg(selection: Selection, generated_on: str | None = None) -> str:
    """Render the essential start macros and calibration starters as their own file."""
    sel = selection
    if not sel.starters:
        return ""
    geometry = sel.geometry
    generated_on = generated_on or date.today().isoformat()
    mesh_bounds, mesh_points = _mesh_layout(sel)
    probe_id = (sel.probe or {}).get("id", "inductive")
    no_probe = probe_id in ("none", "sensorless")
    level_command = (
        "QUAD_GANTRY_LEVEL"
        if sel.printer["leveling"] == "quad_gantry_level"
        else "Z_TILT_ADJUST"
    )
    home_command = "HOME_SEQ" if sel.xy_homing == "sensorless" else "G28"
    park_x, park_y = geometry["park"]
    out = [
        "# ===== Essential start macros and calibration starters - review and tune =====",
        f"# Generated: {generated_on} by yudx-klipper-config-gen",
        f"# Machine: {sel.name}",
        "# printer.cfg includes this file; copy it next to printer.cfg and keep both.",
        "",
        "[gcode_macro PRINT_START]",
        "# Heat soak in seconds: edit variable_soak, or pass SOAK= from the slicer.",
        f"variable_soak: {sel.bed_soak}",
        "gcode:",
        "    {% set BED = params.BED|default(60)|int %}",
        "    {% set EXTRUDER = params.EXTRUDER|default(220)|int %}",
        "    {% set SOAK = params.SOAK|default(soak)|int %}",
        "    M140 S{BED}",
        "    M190 S{BED}",
        "    G4 P{SOAK * 1000}",
        "    M104 S0",
        f"    {home_command}",
        f"    {level_command}",
        "    G28 Z0",
        *(["    BED_MESH_CALIBRATE"] if mesh_bounds else []),
        f"    G0 X{park_x} Y{park_y} Z20 F6000",
        "    M109 S{EXTRUDER}",
        "    # Add your slicer purge/prime line here.",
        "",
        "[gcode_macro PRINT_END]",
        "gcode:",
        "    M400",
        "    G92 E0",
        "    G1 E-4 F3600",
        "    G91",
        "    G1 Z2 F1200",
        "    G90",
        f"    G0 X{park_x} Y{park_y} Z20 F6000",
        "    M104 S0",
        "    M140 S0",
        "    M106 S0",
        "    M84",
        "",
    ]
    if mesh_bounds:
        out.extend([
            "[bed_mesh]",
            f"mesh_min: {mesh_bounds[0]:g},{mesh_bounds[2]:g}",
            f"mesh_max: {mesh_bounds[1]:g},{mesh_bounds[3]:g}",
            f"probe_count: {mesh_points},{mesh_points}",
            "algorithm: bicubic",
            "speed: 200",
            "horizontal_move_z: 5",
            "",
        ])
    else:
        out.extend([
            "# [bed_mesh] omitted: no Z probe is fitted."
            if no_probe
            else "# [bed_mesh] omitted: probe offsets leave no usable mesh area.",
            "",
        ])
    out.extend([
        "[input_shaper]",
        "# Add input shaper settings here after measuring resonances.",
        "# Example:",
        "# [input_shaper]",
        "# shaper_type: mzi",
        "# shaper_freq: 43.0",
        "# shaper_damping_ratio: 0.1",
        "",
    ])
    return "\n".join(out).rstrip() + "\n"
