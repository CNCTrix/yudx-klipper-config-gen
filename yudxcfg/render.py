"""Render a selected machine configuration into Klipper config files and notes.

The generated printer.cfg is machine-only. The extruder, hotend fan, part fans,
and LEDs come from your toolchanger's config generator, not from this generator.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import Any

from .model import Selection, awd_needs_toolhead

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


# AWD uses Klipper's generic Cartesian kinematics: carriages hold the endstops
# and travel limits, and each of the four XY motors is a stepper that drives one
# or both carriages. See Config_Reference "Generic Cartesian Kinematics".


def _awd_carriage_sections(
    sel: Selection, defaults: dict, geometry: dict, virtual_probe: bool,
    zero_homing_retract: bool,
) -> list[str]:
    pins = sel.pins
    x_limit = geometry.get("x_max", geometry["xy_max"])
    y_limit = geometry.get("y_max", geometry["xy_max"])
    out: list[str] = []
    for axis, role, limit in (("x", "x", x_limit), ("y", "y", y_limit)):
        pinset = pins[role]
        out.extend([
            f"[carriage carriage_{axis}]",
            f"axis: {axis}",
            f"endstop_pin: {pinset['endstop_pin']}",
            "position_min: 0",
            f"position_endstop: {limit}",
            f"position_max: {limit}",
            f"homing_speed: {defaults['xy_homing_speed']}",
            f"homing_retract_dist: {defaults['homing_retract_dist']}",
            f"homing_positive_dir: {defaults['homing_positive_dir']}",
            "",
        ])
    z_lines = ["[carriage carriage_z]", "axis: z"]
    if virtual_probe:
        z_lines.append("endstop_pin: probe:z_virtual_endstop")
        if zero_homing_retract:
            z_lines.append("homing_retract_dist: 0")
    else:
        z_lines.append(f"endstop_pin: {pins['z0']['endstop_pin']}")
        z_lines.append(f"position_endstop: {defaults['z_endstop_position']}")
        z_lines.append(f"homing_retract_dist: {defaults['z_homing_retract_dist']}")
    if virtual_probe and not zero_homing_retract:
        z_lines.append(f"homing_retract_dist: {defaults['z_homing_retract_dist']}")
    z_lines.extend([
        f"position_max: {geometry['z_max']}",
        f"position_min: {defaults['z_position_min']}",
        f"homing_speed: {defaults['z_homing_speed']}",
        f"second_homing_speed: {defaults['z_second_homing_speed']}",
        "",
    ])
    out.extend(z_lines)
    return out


def _awd_stepper(
    name: str, pins: dict, carriages: str, defaults: dict,
    z: bool = False, full_steps: str = "200",
) -> list[str]:
    lines = [f"[stepper {name}]", f"carriages: {carriages}"]
    for key in ("step_pin", "dir_pin", "enable_pin"):
        lines.append(f"{key}: {pins[key]}")
    lines.append(f"microsteps: {defaults['microsteps']}")
    if str(full_steps) != "200":
        lines.append(f"full_steps_per_rotation: {full_steps}")
    if z:
        lines.append(f"rotation_distance: {defaults['z_rotation_distance']}")
        if defaults.get("z_gear_ratio"):
            lines.append(f"gear_ratio: {defaults['z_gear_ratio']}")
    else:
        lines.append(f"rotation_distance: {defaults['xy_rotation_distance']}")
    lines.append("")
    return lines


def _awd_driver_section(stepper: str, role: str, pins: dict, driver: dict) -> str:
    """TMC section for a generic-kinematics stepper, named for that stepper."""
    rendered = _driver_section(role, pins, driver)
    rows = rendered.splitlines(True)
    header, rest = rows[0], rows[1:]
    driver_type = header[1:].split(" ")[0]
    return f"[{driver_type} stepper {stepper}]" + "\n" + "".join(rest)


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
    awd = sel.xy_drive == "awd"
    leveling = sel.leveling_method

    mesh_bounds, mesh_points = _mesh_layout(sel)
    if not sel.bed_mesh:
        mesh_bounds, mesh_points = None, 0

    warnings = []
    if awd:
        warnings.append(
            "AWD uses kinematics: generic_cartesian with carriage and stepper sections; it "
            "needs a Klipper version that supports generic Cartesian kinematics. Both "
            "motors on a belt must drive the same carriage in the same direction, so check "
            "belt paths and motor direction before homing."
        )
    if sel.board["confidence"] != "verified":
        warnings.append(
            f"BOARD DATA IS {sel.board['confidence'].upper()}: {sel.board['name']} "
            "has no official upstream template. Verify every pin on hardware."
        )
    if leveling == "z_tilt":
        warnings.append(
            "Fixed gantry (moving bed) Z rotation_distance defaults to 8 (TR8x8). Use 4 for TR8x4 or 2 for TR8x2."
        )
    if sel.board["id"] == "octopus_pro_v1_0":
        warnings.append(
            "Octopus Pro V1.0 was sold with several MCUs. Confirm the chip marking before flashing."
        )
    if sel.carriage == "tool-lite":
        warnings.append(
            "Tool-Lite carriage: your toolchanger's config generator adds the "
            "[mcu toolhead] section with the CAN UUID."
        )
    if sel.can_adapter:
        warnings.append(
            f"CAN adapter: {sel.can_adapter['manufacturer']} {sel.can_adapter['name']} "
            f"({sel.can_adapter['mcu']}) bridges the host to the Tool-Lite CAN bus."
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
    if probe_id == "yudx_omron":
        warnings.append(
            "Stock YUDX Omron D2F-01 probe: wire the switch normally closed with a "
            "pull-up. The switch button sits above the nozzle: never home Z, level "
            "the bed or run a mesh with a tool mounted."
        )
        if sel.carriage == "tool-lite":
            warnings.append(
                "The stock YUDX Omron probe is on the toolhead (Tool-Lite) board: "
                "set the probe pin for that MCU with --probe-pin or in "
                "toolchanger/00_config.cfg."
            )
    if mesh_bounds is None:
        if not sel.bed_mesh:
            warnings.append("Bed mesh omitted: bed mesh is disabled.")
        else:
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
        f"# Generated: {generated_on} by config gen",
        f"# Machine: {sel.name}",
        f"# Bed: {sel.bed}mm | Build area: {sel.build_x} x {sel.build_y} x {sel.build_z} mm",
        f"# Leveling: {leveling} | Z motors: {sel.z_motors} | XY drive: {sel.xy_drive.upper()}",
        f"# Bed mesh: {'on' if sel.bed_mesh else 'off'}",
        f"# Homing: XY={sel.xy_homing} | Z={sel.z_homing} via {probe_cfg.get('name', 'probe')}",
        f"# Mainboard: {sel.board['name']} / {sel.variant['label']}",
        f"# Firmware: {sel.firmware['label']}",
        f"# Pin data confidence: {sel.board['confidence']}",
        f"# Carriage: {sel.carriage} | Connection: {sel.connection or 'direct wiring'}",
        *(
            [
                f"# CAN adapter: {sel.can_adapter['manufacturer']} {sel.can_adapter['name']} "
                f"({sel.can_adapter['mcu']})"
            ]
            if sel.can_adapter
            else []
        ),
        "# Sources: " + ", ".join(sel.board["sources"]),
        "#",
        "# Machine config: extruder, hotend fan, part fans, and LEDs come",
        "# from your toolchanger's config generator, not from this generator.",
        "# Do not add them here.",
        "#",
        "# REQUIRED USER INPUT:",
        "#   1. [mcu] serial -> actual /dev/serial/by-id/... entry",
    ]
    out.append(f"#   2. Run your toolchanger's config generator on this printer.cfg")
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
        # Monolith Gantry is CoreXY in Klipper; "monolith" is only the family label.
        f"kinematics: {'generic_cartesian' if awd else 'corexy'}",
        f"max_velocity: {defaults['max_velocity']}",
        f"max_accel: {defaults['max_accel']}",
        f"max_z_velocity: {defaults['max_z_velocity']}",
        f"max_z_accel: {defaults['max_z_accel']}",
        f"square_corner_velocity: {defaults['square_corner_velocity']}",
        "",
    ])

    # Stepper and driver sections: X, Y, Z motors (no extruder in machine-only mode)
    motors = sel.motion_motors or {}
    if awd:
        out.extend(
            _awd_carriage_sections(sel, defaults, geometry, virtual_probe, zero_homing_retract)
        )
        awd_steppers = [
            ("a0", "x", "carriage_x-carriage_y"),
            ("a1", "x1", "carriage_x-carriage_y"),
            ("b0", "y", "carriage_x+carriage_y"),
            ("b1", "y1", "carriage_x+carriage_y"),
        ]
        for stepper, role_name, carriages in awd_steppers:
            axis = "x" if role_name.startswith("x") else "y"
            full_steps = (motors.get(axis) or {}).get("full_steps_per_rotation", "200")
            out.extend(
                _awd_stepper(
                    stepper, pins[role_name], carriages, defaults, full_steps=full_steps
                )
            )
        z_full_steps = (motors.get("z") or {}).get("full_steps_per_rotation", "200")
        for index in range(sel.z_motors):
            stepper = "z" if index == 0 else f"z{index}"
            out.extend(
                _awd_stepper(
                    stepper, pins[f"z{index}"], "carriage_z", defaults, z=True,
                    full_steps=z_full_steps,
                )
            )
        awd_drivers = [("a0", "x"), ("a1", "x1"), ("b0", "y"), ("b1", "y1")] + [
            ("z" if index == 0 else f"z{index}", f"z{index}")
            for index in range(sel.z_motors)
        ]
        for stepper, role_name in awd_drivers:
            out.append(
                _awd_driver_section(stepper, role_name, pins[role_name], driver)
            )
    else:
        for name in ["x", "y"] + [f"z{i}" for i in range(sel.z_motors)]:
            axis = "z" if name.startswith("z") else name
            full_steps = (motors.get(axis) or {}).get("full_steps_per_rotation", "200")
            out.append(
                _stepper_section(
                    name, pins[name], defaults, geometry, leveling,
                    virtual_endstop=virtual_probe and name == "z0",
                    zero_homing_retract=zero_homing_retract and name == "z0",
                    full_steps=full_steps,
                )
            )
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
        pin_value = probe_pin
        if probe_cfg.get("pull_up"):
            pin_value = "^" + str(pin_value or "").lstrip("^~!")
        out.extend([
            "[probe]",
            f"pin: {pin_value}",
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

    # Machine-only config: part fans and the hotend fan belong to the
    # toolchanger's config generator, so only the mainboard controller fan (if
    # the board has one) is emitted here.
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
    if leveling == "quad_gantry_level":
        qgl_lines = [
            "[quad_gantry_level]",
            "gantry_corners:",
            _lines(geometry["gantry_corners"]),
            "points:",
            _lines(geometry["points"]),
            f"speed: {defaults['qgl_speed']}",
            f"horizontal_move_z: {defaults['qgl_horizontal_move_z']}",
            f"retries: {defaults['qgl_retries']}",
            f"retry_tolerance: {defaults['qgl_retry_tolerance']}",
        ]
        if defaults.get("qgl_max_adjust"):
            qgl_lines.append(f"max_adjust: {defaults['qgl_max_adjust']}")
        qgl_lines.append("")
        out.extend(qgl_lines)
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
        if sel.leveling_method == "quad_gantry_level"
        else "Z_TILT_ADJUST"
    )
    home_command = "HOME_SEQ" if sel.xy_homing == "sensorless" else "G28"
    park_x, park_y = geometry["park"]
    out = []
    out += [
        "# ===== Essential start macros and calibration starters - review and tune =====",
        f"# Generated: {generated_on} by config gen",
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
        *(["    BED_MESH_CALIBRATE"] if mesh_bounds and sel.bed_mesh else []),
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
    if mesh_bounds and sel.bed_mesh:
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
        if not sel.bed_mesh:
            omitted = "# [bed_mesh] omitted: bed mesh is disabled."
        elif no_probe:
            omitted = "# [bed_mesh] omitted: no Z probe is fitted."
        else:
            omitted = "# [bed_mesh] omitted: probe offsets leave no usable mesh area."
        out.extend([omitted, ""])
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


# Conservative continuous ampacity for copper in a bundled harness (the NEC
# 60-75 °C column), not the higher free-air chassis ratings. A load at or below
# the number may use that gauge, and a fuse may never exceed it.
WIRE_GAUGES = (
    (7, "18 AWG"), (10, "16 AWG"), (15, "14 AWG"), (20, "12 AWG"),
    (30, "10 AWG"), (40, "8 AWG"), (55, "6 AWG"), (70, "4 AWG"),
)
STANDARD_PSU_WATTS = (250, 300, 350, 500, 600, 750, 1000)
HV_PSU_WATTS = (200, 350, 500)
FUSE_SIZES = (5, 6, 10, 13, 15, 16, 20, 25, 30, 40, 50, 60, 80, 100, 125, 150, 200)
# Standard inlet fuse/breaker sizes, in amps.
MAINS_FUSES = (5.0, 6.3, 10.0, 13.0, 15.0, 16.0, 20.0, 25.0)
# Most boards switch the bed through a 10 A (12 A peak) MOSFET even when the
# supply behind it is larger. `supply.bed_output_amps` overrides this.
DEFAULT_BED_OUTPUT_AMPS = 10.0
WIRE_BASIS = (
    "Wire gauges are conservative bundled-harness ampacities (60-75 °C "
    "insulation), not free-air chassis ratings."
)
YUDX_WIRING_STEP_URL = (
    "https://github.com/CNCTrix/yudx-klipper/blob/main/docs/"
    "getting-started-step-02-wire-the-boards.md"
)
YUDX_WIRING_URL = "https://github.com/CNCTrix/yudx-klipper/blob/main/wiring/README.md"


def _wire_for(amps: float) -> str:
    for limit, gauge in WIRE_GAUGES:
        if amps <= limit:
            return gauge
    return "larger than 4 AWG"


def _next_fuse(amps: float) -> str:
    for size in FUSE_SIZES:
        if amps <= size:
            return str(size)
    return str(FUSE_SIZES[-1])


def _fuse_and_wire(amps: float, headroom: float = 1.25) -> tuple[str, str]:
    """A fuse just above the load and wire that the fuse cannot overheat."""
    fuse = _next_fuse(max(amps, 0.1) * headroom)
    return fuse, _wire_for(float(fuse))


def _mains_values(sel: Selection) -> tuple[float, str]:
    """Mains voltage and frequency for the AC bed parts and the PSU note."""
    mains = sel.mains or {}
    return float(mains.get("voltage") or 230), str(mains.get("frequency") or "50")


def _mains_label(sel: Selection) -> str:
    volts, hz = _mains_values(sel)
    return str((sel.mains or {}).get("label") or f"{volts:g} V / {hz} Hz")


def _mains_supply(sel: Selection, budget: dict[str, Any]) -> dict[str, Any]:
    """Mains draw of the supplies and bed, with an inlet fuse and circuit check.

    The mains inlet feeds the 24 V PSU, the 48 V PSU (when fitted) and the AC
    bed (when fitted). The inlet fuse is sized for the whole load; each PSU and
    the AC bed get their own fused branch at the mains distribution block.
    """
    volts, hz = _mains_values(sel)
    psu_watts = budget["recommended"] + budget.get("hv_recommended", 0)

    def mains_amps(watts: float) -> float:
        # Supplies are typically 85-90 % efficient; use the conservative end.
        return watts / (volts * 0.85)

    def mains_fuse(value: float) -> float:
        wanted = max(value, 0.1) * 1.25
        return next(
            (size for size in MAINS_FUSES if wanted <= size),
            float((int(wanted) // 5 + 1) * 5),
        )

    amps = mains_amps(psu_watts)
    psu_fuse = mains_fuse(mains_amps(budget["recommended"]))
    hv_watts = budget.get("hv_recommended", 0) if budget.get("hv") else 0
    hv_psu_fuse = mains_fuse(mains_amps(hv_watts)) if hv_watts else 0.0
    mains_id = str((sel.mains or {}).get("id") or "")
    circuit = 20.0 if mains_id == "na_240_60" else (15.0 if volts <= 127 else 16.0)
    next_circuit = next(
        (size for size in (10.0, 15.0, 16.0, 20.0, 30.0, 32.0) if size > circuit),
        32.0,
    )
    bed = float(sel.bed_watts) if sel.bed_power == "ac" else 0.0
    load = mains_amps(psu_watts + bed)
    inlet_fuse = mains_fuse(load)
    inlet_wire = _wire_for(inlet_fuse)
    loads = 1 + (1 if hv_watts else 0) + (1 if bed else 0)
    lines: list[str] = []
    if bed or hv_watts:
        lines.append(
            f"- The supplies draw about {amps:.1f} A at {volts:g} V / {hz} Hz "
            f"({psu_watts} W at 85 % efficiency; a 90 % supply draws a little less)."
        )
    branch_bits = []
    if psu_fuse < inlet_fuse:
        branch_bits.append(f"{psu_fuse:g} A on the 24 V PSU branch")
    if hv_psu_fuse:
        branch_bits.append(f"{hv_psu_fuse:g} A on the 48 V PSU branch")
    if bed:
        branch_bits.append(f"{budget['ac_fuse']} A on the AC bed branch")
    if branch_bits:
        lines.append(
            "- Fused branches at the mains distribution block: "
            + ", ".join(branch_bits) + "."
        )
    if bed:
        lines.append(
            f"- The AC bed adds {bed / volts:.1f} A. The whole machine draws about "
            f"{load:.1f} A on the mains; fit a {inlet_fuse:g} A inlet fuse or "
            f"breaker and {inlet_wire} or larger mains wire to the block."
        )
    else:
        lines.append(
            f"- The machine draws about {amps:.1f} A at {volts:g} V / {hz} Hz "
            f"({psu_watts} W at 85 % efficiency; a 90 % supply draws a little "
            f"less); fit a {inlet_fuse:g} A inlet fuse or breaker."
        )
    if load > circuit * 0.8:
        lines.append(
            f"- The bed and supply together draw about {load:.1f} A on the mains, "
            f"over the 80 % rule for a {circuit:g} A branch at {volts:g} V; use a "
            f"{next_circuit:g} A circuit (or a smaller bed) instead."
        )
    return {"volts": volts, "hz": hz, "watts": psu_watts, "amps": amps,
            "fuse": inlet_fuse, "psu_fuse": psu_fuse,
            "psu_watts": budget["recommended"], "hv_psu_fuse": hv_psu_fuse,
            "hv_watts": hv_watts, "inlet_fuse": inlet_fuse,
            "inlet_wire": inlet_wire, "loads": loads, "bed": bed,
            "bed_amps": (bed / volts) if bed else 0.0, "circuit": circuit,
            "load": load, "lines": lines}


def _mains_branch_lines(
    sel: Selection, budget: dict[str, Any], mains_supply: dict[str, Any]
) -> list[str]:
    """Mains AC distribution: one fused branch per PSU and the AC bed."""
    volts = mains_supply["volts"]
    hz = mains_supply["hz"]
    yudx_psu_amps = 445 / (volts * 0.85)
    rows = [
        (
            "24 V PSU",
            f"{mains_supply['psu_watts']:g} W",
            f"{mains_supply['psu_watts'] / (volts * 0.85):.1f} A",
            f"{mains_supply['psu_fuse']:g} A",
            _wire_for(mains_supply["psu_fuse"]),
        ),
    ]
    if mains_supply["hv_watts"]:
        rows.append((
            "48 V PSU",
            f"{mains_supply['hv_watts']:g} W",
            f"{mains_supply['hv_watts'] / (volts * 0.85):.1f} A",
            f"{mains_supply['hv_psu_fuse']:g} A",
            _wire_for(mains_supply["hv_psu_fuse"]),
        ))
    if mains_supply["bed"]:
        rows.append((
            "AC bed heater",
            f"{mains_supply['bed']:g} W",
            f"{mains_supply['bed_amps']:.1f} A",
            f"{budget['ac_fuse']} A",
            budget["ac_wire"],
        ))
    rows.append((
        "YUDX heater-board 24 V PSU (if fitted)",
        "Sized in yudx-klipper, about 450 W with all eight heaters on",
        f"about {yudx_psu_amps:.1f} A",
        "Sized for the PSU",
        "See yudx-klipper",
    ))
    lines = [
        "### Mains AC distribution",
        "",
        f"The {volts:g} V / {hz} Hz inlet feeds these mains loads. When more than "
        f"one is fitted, split it at a mains distribution block or busbar rated "
        f"at least {mains_supply['inlet_fuse']:g} A, with live, neutral and "
        "earth. Give each load its own fused branch close to the block:",
        "",
        "| Load | Power | Current on mains | Branch fuse | Wire |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    current_note = (
        "- The supply currents include the 85 % efficiency allowance; the AC "
        f"bed current is the heater load at {volts:g} V."
        if mains_supply["bed"]
        else "- The supply currents include the 85 % efficiency allowance."
    )
    lines.extend([
        "",
        current_note,
        "- Where a branch fuse equals the inlet fuse, one fuse can protect that "
        "branch: fit it at the inlet, before the block.",
        "- The YUDX heater-board 24 V PSU is sized in yudx-klipper "
        f"[Wiring and power]({YUDX_WIRING_URL}). The inlet fuse and circuit check "
        "above cover the printer side only: if that PSU shares this inlet, add "
        f"its mains current (about {yudx_psu_amps:.1f} A at {volts:g} V for the "
        "all-heaters-on load) to the inlet load and fit a larger inlet fuse or "
        "breaker and wire.",
        "- Give each 24 V supply its own 24 V distribution block. Bond the "
        "negatives of two supplies at one star point only, and never join the "
        "positive outputs.",
        "- Keep mains wiring in its own compartment, away from the 24 V and 48 V "
        "wiring. Bond the frame, the bed plate and every PSU chassis to "
        "protective earth at the inlet earth.",
        "- A large DC bed can use its own 24 V supply: give that supply its own "
        "fused mains branch and its own 24 V distribution block.",
    ])
    return lines


def _power_budget(sel: Selection) -> dict[str, Any]:
    """Planning budget for the printer-side 24 V (and 48 V) rails.

    Printer side only: the eight hotend heaters and their heater boards draw
    from the YUDX heater boards and are sized in yudx-klipper Step 2.
    """
    bed = float(sel.bed_watts) if sel.bed_power == "dc" else 0.0
    pins = sel.pins or {}
    toolhead = sel.carriage == "tool-lite"
    xy_motors = 2 if sel.xy_drive == "ab" else 4
    motors = xy_motors + sel.z_motors + 1
    motor_watts = motors * 7
    controller_fan = 5 if pins.get("controller_fan_pin") else 0
    # Toolhead part fan and hotend fan run from the mainboard or the Tool-Lite,
    # both fed from the printer 24 V supply.
    toolhead_fans = 10
    fans = controller_fan + toolhead_fans
    electronics = 20 + (3 if toolhead else 0)
    hv = sel.psu_voltage == "48"
    hv_roles = list(sel.hv_roles or []) if hv else []
    hv_motors = len(hv_roles)
    hv_watts = hv_motors * 7
    lv_motor_watts = motor_watts - hv_watts
    total = bed + lv_motor_watts + fans + electronics
    # Size for an 80 % continuous load (1 / 0.8 = 1.25).
    headroom = 1.25

    def size_for(watts: float) -> int:
        wanted = watts * headroom
        return next(
            (size for size in STANDARD_PSU_WATTS if wanted <= size),
            int((wanted + 99) // 100 * 100),
        )

    recommended = size_for(total)
    aux_total = total - bed
    aux_recommended = size_for(aux_total)
    hv_recommended = 0
    if hv:
        hv_recommended = next(
            (size for size in HV_PSU_WATTS if hv_watts * headroom <= size),
            int((hv_watts * headroom + 49) // 50 * 50),
        )
    bed_amps = bed / 24.0
    bed_fuse, bed_wire = _fuse_and_wire(bed_amps) if bed else ("", "")
    board_branch_watts = (
        electronics
        + controller_fan
        + lv_motor_watts
        - (7 if toolhead else 0)
        + (0 if toolhead else toolhead_fans)
    )
    # A mainboard branch never needs less than a 10 A fuse in practice.
    board_fuse, board_wire = _fuse_and_wire(max(board_branch_watts / 24.0, 8.0))
    toolhead_amps = 0.0
    if toolhead:
        toolhead_amps = (toolhead_fans + 7) / 24.0 + 1.5
    toolhead_fuse, toolhead_wire = (
        _fuse_and_wire(toolhead_amps) if toolhead else ("", "")
    )
    psu_fuse, psu_wire = _fuse_and_wire(recommended / 24.0, 1.2)
    aux_fuse, aux_wire = _fuse_and_wire(aux_recommended / 24.0)
    hv_fuse, hv_wire = _fuse_and_wire(hv_watts / 48.0) if hv else ("", "")
    ac_fuse, ac_wire, ac_ssr = "", "", 0
    if sel.bed_power == "ac":
        volts, _ = _mains_values(sel)
        ac_amps = float(sel.bed_watts) / volts
        ac_fuse = _next_fuse(max(ac_amps, 0.1) * 1.25)
        ac_wire = _wire_for(float(ac_fuse))
        # A zero-cross SSR is usually derated heavily by its heatsink, so a
        # 25 A part is the sensible minimum even for a small bed.
        ac_ssr = max(25, int(ac_fuse))
    supply = sel.board.get("supply") or {}
    bed_output_amps = float(supply.get("bed_output_amps", DEFAULT_BED_OUTPUT_AMPS))
    return {
        "bed": bed,
        "bed_amps": bed_amps,
        "bed_fuse": bed_fuse,
        "bed_wire": bed_wire,
        "bed_output_amps": bed_output_amps,
        "needs_bed_mosfet": sel.bed_power == "dc" and bed_amps > bed_output_amps,
        "motors": motors,
        "motor_watts": motor_watts,
        "controller_fan": controller_fan,
        "toolhead_fans": toolhead_fans,
        "fans": fans,
        "electronics": electronics,
        "total": total,
        "headroom": headroom,
        "recommended": recommended,
        "psu_fuse": psu_fuse,
        "psu_wire": psu_wire,
        "board_fuse": board_fuse,
        "board_wire": board_wire,
        "toolhead_amps": toolhead_amps,
        "toolhead_fuse": toolhead_fuse,
        "toolhead_wire": toolhead_wire,
        "aux_total": aux_total,
        "aux_recommended": aux_recommended,
        "aux_fuse": aux_fuse,
        "aux_wire": aux_wire,
        "ac_fuse": ac_fuse,
        "ac_wire": ac_wire,
        "ac_ssr": ac_ssr,
        "hv": hv,
        "hv_motors": hv_motors,
        "hv_roles": hv_roles,
        "lv_motor_watts": lv_motor_watts,
        "hv_watts": hv_watts,
        "hv_fuse": hv_fuse,
        "hv_wire": hv_wire,
        "hv_recommended": hv_recommended,
        "total_amps": total / 24.0,
        "recommended_amps": recommended / 24.0,
        "aux_amps": aux_recommended / 24.0,
        "hv_amps": hv_recommended / 48.0 if hv else 0.0,
    }


def _bed_wiring_lines(sel: Selection, budget: dict[str, Any]) -> list[str]:
    watts = float(sel.bed_watts)
    bed_pin = (sel.pins.get("bed") or {}).get("heater_pin")
    sensor_pin = (sel.pins.get("bed") or {}).get("sensor_pin")
    if sel.bed_power == "ac":
        volts, hz = _mains_values(sel)
        amps = watts / volts
        fuse = budget["ac_fuse"]
        wire = budget["ac_wire"]
        ssr = budget["ac_ssr"]
        return [
            "### AC bed: mains silicone heater through an SSR",
            "",
            f"The bed is a {watts:g} W mains heater, so it is not connected to the "
            f"24 V rail. On your {volts:g} V / {hz} Hz supply it draws {amps:.1f} A.",
            "",
            f"The wattage is the heater's rating at {volts:g} V. A heater rated for "
            "another mains voltage delivers that voltage ratio squared of its "
            "rating, so check the label before relying on the number above.",
            "",
            "| Part | Requirement |",
            "| --- | --- |",
            f"| SSR | At least {ssr} A at {volts:g} V, zero-cross type, on a heatsink |",
            f"| Fuse or breaker | {fuse} A on the live conductor, matched to the mains wire |",
            f"| Mains wire | {wire} minimum (or the local code minimum), with a protective earth conductor |",
            "| Earth | Bond the bed plate and the frame to protective earth |",
            "| Thermal fuse | Fit one against the bed if the heater does not have one |",
            "",
            "**Wiring**",
            "",
            "1. Mains inlet -> inlet fuse or breaker -> bed fuse or breaker -> "
            "SSR load terminal 1.",
            "2. SSR load terminal 2 -> bed heater live.",
            "3. Mains neutral -> bed heater neutral.",
            "4. Protective earth -> bed plate and frame, on bare metal.",
            f"5. Mainboard `{bed_pin}` (BED output) -> SSR `DC+`; mainboard GND -> SSR `DC-`.",
            "   Check the SSR control range (3-32 V DC is typical).",
            f"6. Bed thermistor -> `{sensor_pin}` and GND; the thermistor has no polarity.",
            "",
            "`printer.cfg` keeps `max_power: 0.6`, which limits the bed to 60 % duty. "
            "That is deliberate and does not change any of the wiring above.",
        ]
    amps = watts / 24.0
    fuse, wire = _fuse_and_wire(amps)
    supply = sel.board.get("supply") or {}
    bed_output = float(supply.get("bed_output_amps", DEFAULT_BED_OUTPUT_AMPS))
    bed_output_watts = bed_output * 24.0
    bed_output_text = f"{bed_output_watts:g} W ({bed_output:g} A at 24 V)"
    bed_source = (
        ""
        if "bed_output_amps" in supply
        else "; the board's rating is not recorded, so this is the planning threshold"
    )
    mosfet = amps > bed_output
    mosfet_row = (
        f"| Bed MOSFET | Required: the bed draws {watts:g} W at 24 V ({amps:.1f} A), "
        f"above the board's {bed_output_text} BED output{bed_source}. Fit an external "
        f"MOSFET or SSR rated for at least {fuse} A |"
        if mosfet
        else f"| Bed MOSFET | Not needed: the bed draws {watts:g} W at 24 V "
        f"({amps:.1f} A), within the board's {bed_output_text} BED output{bed_source} |"
    )
    lines = [
        "### DC bed: 24 V heater through the BED output",
        "",
        f"The bed is a {watts:g} W 24 V heater and draws {amps:.1f} A. It is the "
        "largest load in the printer.",
        "",
        "| Part | Requirement |",
        "| --- | --- |",
        f"| Fuse | {fuse} A on the positive lead, close to the supply (the next "
        "standard size above 1.25x the draw, no larger than the wire's rating) |",
        f"| Wire | {wire} minimum for the {fuse} A fuse |",
        f"| Connector | Rated for at least {fuse} A, the fuse rating (XT60, Anderson "
        "or a terminal block, not a JST) |",
        mosfet_row,
        "| Thermal fuse | Fit one against the bed if the heater does not have one |",
        "",
        "**Wiring**",
        "",
        "1. 24 V supply + -> fuse -> bed heater +.",
        f"2. Bed heater - -> mainboard `{bed_pin}` (BED-, the output switches the low side).",
    ]
    if mosfet:
        lines.append(
            f"3. This bed draws {watts:g} W at 24 V ({amps:.1f} A), above the "
            f"board's {bed_output_text} BED output{bed_source}: wire the bed through "
            f"an external MOSFET or SSR rated for at least {fuse} A and drive it "
            "from the BED output instead."
        )
    else:
        lines.append(
            "3. If the mainboard's BED output is rated below the bed wattage at 24 V, "
            "wire the bed through an external MOSFET or SSR and drive that from the "
            "same BED output."
        )
    lines += [
        f"4. Bed thermistor -> `{sensor_pin}` and GND; the thermistor has no polarity.",
        "",
        WIRE_BASIS,
        "",
        "Keep the 24 V bed wiring short and separate from signal wiring; a loose "
        "bed connection is a fire risk, so crimp and strain-relieve it properly.",
    ]
    return lines


def render_firmware_md(selection: Selection, generated_on: str | None = None) -> str:
    """Render FIRMWARE.md - MCU, bootloader, clock reference, driver settings,
    bed/build area, CAN/USB setup, pin-data sources, compatibility warnings."""
    sel = selection
    generated_on = generated_on or date.today().isoformat()
    pins = sel.pins
    driver = sel.hv_driver or sel.driver
    board = sel.board
    firmware = sel.firmware
    toolhead = sel.carriage == "tool-lite"

    out = [
        "# Firmware - Klipper MCU Configuration",
        "",
        f"Generated: {generated_on} by config gen",
        f"Machine: {sel.name}",
        f"Board: {board['name']} / {sel.variant['label']}",
        f"XY drive: {sel.xy_drive.upper()} | Leveling: {sel.leveling_method} | Z motors: {sel.z_motors}",
        f"Bed mesh: {'on' if sel.bed_mesh else 'off'}",
        f"MCU: {firmware['mcu']}",
        f"Bootloader: {firmware['bootloader']}",
        f"Clock: {firmware['clock']}",
        f"Pin data confidence: {board['confidence']}",
        "",
        "## Source files:",
        *[
            f"- {s}" for s in board["sources"]
        ],
        "",
        "## Kconfig settings (make menuconfig)",
        "",
        "### Micro-controller",
        f"- Architecture: {board.get('architecture', 'STMicroelectronics STM32')}",
        f"- Processor model: {firmware.get('mcu', 'STM32F446')}",
        f"- Bootloader offset: {firmware.get('bootloader', '32KiB')}",
        f"- Clock reference: {firmware.get('clock', '8 MHz crystal')}",
        "",
        "### Communication interface",
        "- Communication interface: USB (serial)",
    ]

    out.extend([
        "",
        "### Stepper settings",
        "- Optimize stepper code for 'step on both edges': enable",
        "- GPIO pins to set at micro-controller startup: Not set",
        "",
        "## Driver configuration",
    ])

    driver_type = driver.get("type", "tmc2209")
    driver_mode = driver.get("mode", "uart")
    run_current = driver.get("run_current", {})
    sense = driver.get("sense_resistor", "0.110")

    out.extend([
        f"- Driver type: {driver_type}",
        f"- Driver mode: {driver_mode}",
        f"- Sense resistor: {sense}",
        "",
        "### Per-axis run current",
    ])

    roles = ["x", "y"]
    if sel.xy_drive == "awd":
        roles += ["x1", "y1"]
    roles += [f"z{index}" for index in range(sel.z_motors)]
    for role in roles:
        if role in pins:
            key = "xy" if role in ("x", "y", "x1", "y1") else "z"
            rc = run_current.get(role, run_current.get(key, "0.8"))
            out.append(f"- {role.upper()}: {rc} A")

    out.extend([
        "",
        "## Flash command",
    ])

    out.extend([
        "```bash",
        "make flash FLASH_DEVICE=0483:df11",
        "```",
        "",
        "# For STM32F446 in DFU mode (hold BOOT, press RESET, release BOOT)",
        "",
    ])

    if toolhead:
        out.extend([
            "## Tool-Lite carriage board",
            "",
            "- Tool-Lite is a CAN board; build its firmware for CAN at 1 Mbit/s and",
            "  flash it over CAN (for example with Katapult at `-i can0`).",
            "- Replace `<toolhead-uuid>` with the UUID from `canbus_query.py can0`.",
            "- Your toolchanger's config generator adds `[mcu toolhead]` with that UUID.",
            "",
        ])
        if sel.can_adapter:
            out.append(
                f"- USB-to-CAN adapter: {sel.can_adapter['manufacturer']} "
                f"{sel.can_adapter['name']} ({sel.can_adapter['mcu']})"
            )
            out.append("")
        else:
            out.extend([
                f"- {board['name']} has no native CAN bus; add a USB-to-CAN adapter",
                "  between the host and the Tool-Lite board.",
                "",
            ])

    out.extend([
        "## Communication setup",
    ])

    if toolhead:
        adapter_line = (
            f"- Adapter: {sel.can_adapter['manufacturer']} {sel.can_adapter['name']} "
            f"({sel.can_adapter['mcu']})"
            if sel.can_adapter
            else "- Adapter: USB-to-CAN adapter required (mainboard has no native CAN)"
        )
        out.extend([
            "### CAN bus (Tool-Lite CAN carriage)",
            "- Bitrate: 1000000",
            "- Interface: can0",
            adapter_line,
            "- Termination: 120 Ω at each end (adapter + Tool-Lite)",
            "",
        ])
    else:
        out.extend([
            "### USB",
            f"- Device path: /dev/serial/by-id/REPLACE_WITH_YOUR_MCU_ID",
            f"- Baud rate: 250000",
            "",
        ])

    budget = _power_budget(sel)
    out.extend([
        "## Power budget",
        f"- Bed heater: {sel.bed_watts or 'TBD'} W "
        f"({'AC mains' if sel.bed_power == 'ac' else '24 V DC'})",
        f"- Printer 24 V supply: {budget['recommended']} W or more (printer side only)",
        f"- PSU voltage: {sel.psu_voltage} V",
        "- Hotend heaters and heater boards: not in this budget; see yudx-klipper "
        f"[Step 2 - Wire the boards]({YUDX_WIRING_STEP_URL}) and "
        f"[Wiring and power]({YUDX_WIRING_URL}).",
        "",
        "## Compatibility warnings",
        "",
        "- Verify all pin assignments against your board's silkscreen before powering on.",
        "- Replace all `REPLACE_WITH_*` placeholders with actual values from your hardware.",
        "- Klipper will not start until all placeholders are replaced.",
        "",
        "## Next steps",
        "",
        "1. Flash the firmware to your mainboard (and Tool-Lite if applicable).",
        "2. Copy printer.cfg to your Klipper host and replace placeholders with real values.",
        "3. Run `FIRMWARE_RESTART` and verify MCUs connect.",
        "4. Follow docs/VERIFY.md for commissioning checks.",
        "5. Run your toolchanger's configure.py --from-config to add toolchanger files.",
        "",
    ])
    return "\n".join(out).rstrip() + "\n"


def render_verify_md(selection: Selection, generated_on: str | None = None) -> str:
    """Render VERIFY.md - On-printer commissioning checklist."""
    sel = selection
    generated_on = generated_on or date.today().isoformat()
    probe_cfg = sel.probe or {}
    probe_id = probe_cfg.get("id", "inductive")
    no_probe = probe_id in ("none", "sensorless")

    out = [
        "# Verification - Commissioning Checklist",
        "",
        f"Generated: {generated_on} by config gen",
        f"Machine: {sel.name}",
        "",
        "## Before powering on",
        "",
        "- [ ] All pin assignments verified against board silkscreen",
        "- [ ] All `REPLACE_WITH_*` placeholders replaced with real values",
        "- [ ] Heater fuses installed and rated correctly",
        "- [ ] Ground star point established (single ground reference)",
        "- [ ] All heater and thermistor pairs verified with multimeter",
        "- [ ] Emergency stop functional",
        "",
        "## Initial power-up",
        "",
        "1. Power on the host (Pi/CB/CM5) and verify it boots.",
        "2. Start Klipper: `sudo systemctl start klipper`",
        "3. Connect to Mainsail/Fluidd and verify the web interface loads.",
        "4. In the Machine panel, verify all MCUs connect (no `Unable to connect` errors).",
        "5. Check `HEAT_STATUS` shows all heaters with correct sensor readings.",
        "",
        "## Axis movement tests",
        "",
        "6. Home X axis: `G28 X` - verify it moves toward the endstop and stops.",
        "7. Home Y axis: `G28 Y` - verify it moves toward the endstop and stops.",
        "8. Home Z axis: `G28 Z` - verify it moves toward the probe/endstop and stops.",
        "9. Jog X +10 mm: `G0 X10` - verify movement in correct direction.",
        "10. Jog Y +10 mm: `G0 Y10` - verify movement in correct direction.",
        "11. Jog Z +5 mm: `G0 Z5` - verify movement in correct direction.",
        "12. Verify motor directions are correct (no axis moves opposite to expected).",
        "",
        "## Probe calibration",
        "",
        "13. Run `PROBE_CALIBRATE` and follow the on-screen prompts.",
        "14. Record the Z offset: `Z offset = <value>` mm.",
        "15. Run `PROBE_CALIBRATE` again to confirm consistency.",
        "",
    ]

    if not no_probe and sel.bed_mesh:
        out.extend([
            "## Bed mesh calibration",
            "",
            "16. Home all axes: `G28`.",
            "17. Run `BED_MESH_CALIBRATE`.",
            "18. Review the mesh map in Mainsail/Fluids for anomalies.",
            "",
        ])

    out.extend([
        "## Toolchanger integration",
        "",
        "19. Run your toolchanger's config generator (`configure.py --from-config`)",
        "    to add toolchanger files (`tool_0.cfg`...`tool_7.cfg`, `00_config.cfg`, etc.).",
        "20. Copy toolchanger/ next to printer.cfg on the Klipper host.",
        "21. Run `FIRMWARE_RESTART` and verify all MCUs connect.",
        "22. Run `TOOLCHANGER_STATUS` and verify all 8 tools are detected.",
        "",
        "## First tool change",
        "",
        "23. Cold tool change: `CHANGE_TOOL TOOL=1` - verify the tool changes successfully.",
        "24. Verify the new tool's heater and thermistor are active.",
        "25. Repeat for all 8 tools (T0 through T7).",
        "",
        "## Print readiness",
        "",
        "26. Run a calibration print (cold, no filament) to verify all systems.",
        "27. Run a test print with filament to verify extrusion and cooling.",
        "",
        "## Sign-off",
        "",
        "- [ ] All axes home correctly",
        "- [ ] All axes move in correct directions",
        "- [ ] Probe calibrates consistently",
        "- [ ] All 8 tools change successfully",
        "- [ ] All heaters heat and hold temperature",
        "- [ ] All fans spin and cool correctly",
        "- [ ] Bed mesh calibrates (if probe fitted)",
        "- [ ] First print completes successfully",
        "",
    ])
    return "\n".join(out).rstrip() + "\n"


def _wiring_stepper_roles(sel: Selection) -> list[tuple[str, str, str, str]]:
    # (label, pins key, driver role key, Klipper stepper section)
    if sel.xy_drive == "awd":
        roles = [
            ("a0 (X)", "x", "x", "[stepper a0]"),
            ("a1 (X)", "x1", "x1", "[stepper a1]"),
            ("b0 (Y)", "y", "y", "[stepper b0]"),
            ("b1 (Y)", "y1", "y1", "[stepper b1]"),
        ]
        for index in range(sel.z_motors):
            pins_key = "z0" if index == 0 else f"z{index}"
            stepper = "z" if index == 0 else f"z{index}"
            label = "Z" if index == 0 else f"Z{index}"
            roles.append((label, pins_key, pins_key, f"[stepper {stepper}]"))
        return roles
    roles = [("X", "x", "x", "[stepper_x]"), ("Y", "y", "y", "[stepper_y]")]
    for index in range(sel.z_motors):
        pins_key = "z0" if index == 0 else f"z{index}"
        stepper = "z" if index == 0 else f"z{index}"
        label = "Z" if index == 0 else f"Z{index}"
        roles.append((label, pins_key, pins_key, f"[stepper_{stepper}]"))
    return roles


def _wiring_driver_section(
    role_key: str, stepper_section: str, driver: dict[str, Any]
) -> str:
    tmc = f"tmc{int(str(_driver_type(driver, role_key)).replace('tmc', ''))}"
    return f"[{tmc} {stepper_section[1:]}"


def _wiring_bom_lines(
    sel: Selection, budget: dict[str, Any], mains_supply: dict[str, Any]
) -> list[str]:
    pins = sel.pins
    board = sel.board
    awd = sel.xy_drive == "awd"
    tool_lite = sel.carriage == "tool-lite"
    probe_cfg = sel.probe or {}
    probe_id = probe_cfg.get("id", "inductive")
    no_probe = probe_id in ("none", "sensorless")
    motors = sel.motion_motors or {}
    xy_qty = 2 if awd else 1
    z_qty = sel.z_motors
    rows: list[tuple[str, str, str, str]] = []

    def add(qty: str, part: str, spec: str, note: str = "") -> None:
        rows.append((qty, part, spec, note))

    driver_type = str(sel.driver.get("type", "")).upper()
    driver_mode = str(sel.driver.get("mode", "")).upper()
    board_note = f"Onboard drivers: {driver_type} ({driver_mode})"
    if budget["hv"]:
        hv_type = str((sel.hv_driver or {}).get("type", "")).upper()
        roles = ", ".join(str(role) for role in (budget.get("hv_roles") or sel.hv_roles or []))
        board_note += f"; {hv_type} on the 48 V input for {roles}"
    add(
        "1",
        board["name"],
        f"MCU {sel.firmware.get('mcu', '')}; {sel.variant.get('label', '')}",
        board_note,
    )

    def motor_row(axis: str, label: str) -> tuple[str, str, str]:
        motor = motors.get(axis) or {}
        name = motor.get("name") or f"{label} stepper motor"
        rated = motor.get("rated_current")
        steps = motor.get("full_steps_per_rotation", "200")
        spec = (
            f"{rated} A/phase, {steps} full steps/rev"
            if rated
            else f"{steps} full steps/rev"
        )
        return name, spec, str(motor.get("id", ""))

    x_name, x_spec, x_id = motor_row("x", "X")
    y_name, y_spec, y_id = motor_row("y", "Y")
    if (x_id, x_name, x_spec) == (y_id, y_name, y_spec):
        xy_note = "X: a0 and a1; Y: b0 and b1" if awd else "X and Y"
        add(str(xy_qty * 2), x_name, x_spec, xy_note)
    else:
        add(
            str(xy_qty),
            x_name,
            x_spec,
            "AWD: two X motors (a0 and a1)" if awd else "X driver output",
        )
        add(
            str(xy_qty),
            y_name,
            y_spec,
            "AWD: two Y motors (b0 and b1)" if awd else "Y driver output",
        )
    z_name, z_spec, _ = motor_row("z", "Z")
    add(str(z_qty), z_name, z_spec, f"{z_qty} Z motors")

    pulleys = {
        "gt15_21": ("21T GT1.5", "31.5", "16T GT2"),
        "gt15_26": ("26T GT1.5", "39", "20T GT2"),
        "gt15_27": ("27T GT1.5", "40.5", "20T GT2"),
    }
    if sel.xy_pulley in pulleys:
        label, distance, replaces = pulleys[sel.xy_pulley]
        add(
            "1 set",
            "XY pulley set",
            f"{label}, {distance} mm per motor turn",
            f"Replaces {replaces}; XY drive pulleys and idlers only, Z stays GT2",
        )
    elif sel.xy_pulley:
        add(
            "1 set",
            f"XY pulley, {sel.xy_pulley}T GT2",
            f"{float(sel.xy_pulley) * 2:g} mm per motor turn",
            "GT2 pitch 2 mm",
        )

    if not no_probe:
        probe_name = probe_cfg.get("name", probe_id)
        if probe_id == "bltouch":
            sensor = sel.probe_pin or "REPLACE_WITH_YOUR_BLTOUCH_SENSOR_PIN"
            control = sel.probe_control_pin or "REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN"
            spec = f"Sensor pin {sensor}, control pin {control}"
        elif probe_id in ("beacon", "cartographer"):
            serial = probe_cfg.get("serial_placeholder", "REPLACE_WITH_SERIAL")
            spec = f"Serial connection ({serial})"
        else:
            spec = f"Probe pin {sel.probe_pin or 'N/A'}"
        add(
            "1",
            probe_name,
            spec,
            f"Offsets X {sel.probe_x_offset}, Y {sel.probe_y_offset}; measure them",
        )

    thermistor = sel.bed_thermistor or {}
    if thermistor:
        sensor_type = thermistor.get("sensor_type", thermistor.get("id", ""))
        add(
            "1",
            f"Bed thermistor ({sensor_type})",
            "Fits [heater_bed] sensor_type",
            "Check the thermistor type against the bed",
        )
    else:
        add(
            "1",
            "Bed thermistor",
            "Type not chosen",
            f"printer.cfg has {THERMISTOR_PLACEHOLDER}; choose one with --bed-thermistor",
        )

    bed_watts = float(sel.bed_watts)
    if sel.bed_power == "ac":
        add(
            "1",
            f"Bed heater, {bed_watts:g} W",
            f"Mains AC, {mains_supply['volts']:g} V / {mains_supply['hz']} Hz",
            f"For the {sel.bed} mm bed; check the heater label",
        )
        add(
            "1",
            "SSR for the AC bed",
            f"At least {budget['ac_ssr']} A at {mains_supply['volts']:g} V, "
            "zero-cross, on a heatsink",
            f"Driven from the board BED output "
            f"({pins.get('bed', {}).get('heater_pin', 'N/A')})",
        )
    else:
        add(
            "1",
            f"Bed heater, {bed_watts:g} W",
            "24 V DC",
            f"For the {sel.bed} mm bed; check the heater label",
        )
        if budget["needs_bed_mosfet"]:
            add(
                "1",
                "External bed MOSFET or SSR",
                f"At least {budget['bed_fuse']} A, 24 V load",
                f"Bed draws {budget['bed_amps']:.1f} A; above the board BED output "
                f"of {budget['bed_output_amps']:g} A",
            )
    add(
        "1",
        "Thermal fuse for the bed",
        "Normally closed, rated above the bed top temperature",
        "Fit against the bed if the heater has none",
    )

    psu_note = (
        f"Input {mains_supply['volts']:g} V / {mains_supply['hz']} Hz; "
        "continuous rating, not peak"
    )
    if sel.bed_power == "dc" and bed_watts > 350:
        psu_note += (
            f". Or split: bed supply at least {bed_watts * budget['headroom']:.0f} W "
            f"and the rest at least {budget['aux_recommended']} W "
            f"({budget['aux_amps']:.1f} A); bond the negatives at one point"
        )
    if tool_lite:
        psu_note += "; includes the Tool-Lite board and toolhead fans"
    add(
        "1",
        "24 V DC power supply",
        f"At least {budget['recommended']} W ({budget['recommended_amps']:.1f} A)",
        psu_note,
    )
    if budget["hv"]:
        add(
            "1",
            "48 V DC power supply",
            f"At least {budget['hv_recommended']} W ({budget['hv_amps']:.1f} A)",
            "Feeds the board HV driver input only; bond 48 V 0 V to 24 V 0 V at one point",
        )

    native_can = bool(
        (board.get("can") or {}).get("native") or (pins.get("can") or {}).get("native")
    )
    if tool_lite:
        board_note = (
            "The toolchanger config generator adds [mcu toolhead] with its UUID"
        )
        if native_can:
            board_note += "; the mainboard has native CAN"
        add(
            "1",
            "Mellow Fly Tool-Lite CAN board (RP2040)",
            "CAN carriage board",
            board_note,
        )
        add(
            "2",
            "120 ohm CAN terminator",
            "One at each end of the CAN bus",
            "Adapter or mainboard CAN header, and the Tool-Lite board",
        )
    if sel.can_adapter:
        adapter = sel.can_adapter
        add(
            "1",
            f"{adapter.get('manufacturer', '')} {adapter.get('name', '')}".strip(),
            f"USB-to-CAN adapter, {adapter.get('mcu', '')}",
            "CANH/CANL to the Tool-Lite board at 1 Mbit/s"
            if not native_can
            else "Mainboard has native CAN, so this adapter is optional",
        )
    elif tool_lite and not native_can:
        add(
            "1",
            "USB-to-CAN adapter",
            "Required, not selected",
            "Choose one with --can-adapter",
        )

    if sel.bed_power == "ac":
        add(
            "1",
            f"Fuse or breaker, {budget['ac_fuse']} A",
            "AC bed mains branch",
            f"{budget['ac_wire']} wire minimum; from the mains inlet",
        )
    else:
        add(
            "1",
            f"Fuse, {budget['bed_fuse']} A",
            "24 V bed heater",
            f"{budget['bed_wire']} wire minimum; positive lead near the supply",
        )
    add(
        "1",
        f"Fuse, {budget['board_fuse']} A",
        "Mainboard 24 V branch",
        f"{budget['board_wire']} wire minimum; board, probe, controller fan",
    )
    if tool_lite:
        add(
            "1",
            f"Fuse, {budget['toolhead_fuse']} A",
            "Tool-Lite 24 V branch",
            f"{budget['toolhead_wire']} wire minimum",
        )
    add(
        "1",
        f"Fuse or breaker, {budget['psu_fuse']} A",
        "Main 24 V PSU feed",
        f"{budget['psu_wire']} wire minimum; before the distribution block",
    )
    if budget["hv"]:
        add(
            "1",
            f"Fuse, {budget['hv_fuse']} A",
            "48 V rail",
            f"{budget['hv_wire']} wire minimum; HV driver input only",
        )
    if mains_supply["psu_fuse"] < mains_supply["inlet_fuse"]:
        add(
            "1",
            f"Fuse or breaker, {mains_supply['psu_fuse']:g} A",
            "24 V PSU mains input",
            f"{_wire_for(mains_supply['psu_fuse'])} wire minimum; from the mains "
            "distribution block",
        )
    if mains_supply["hv_psu_fuse"]:
        add(
            "1",
            f"Fuse or breaker, {mains_supply['hv_psu_fuse']:g} A",
            "48 V PSU mains input",
            f"{_wire_for(mains_supply['hv_psu_fuse'])} wire minimum; from the "
            "mains distribution block",
        )
    add(
        "1",
        f"Mains inlet fuse or breaker, {mains_supply['inlet_fuse']:g} A",
        f"{mains_supply['volts']:g} V / {mains_supply['hz']} Hz input",
        f"{mains_supply['inlet_wire']} wire minimum; whole machine, matched to "
        "the mains cable",
    )
    if mains_supply["loads"] > 1:
        add(
            "1",
            "Mains distribution block or busbar (AC)",
            f"Rated at least {mains_supply['inlet_fuse']:g} A at "
            f"{mains_supply['volts']:g} V",
            "Live, neutral and earth; one fused branch per mains load; keep "
            "mains and DC wiring apart",
        )
    add(
        "1",
        "24 V distribution block or busbar",
        f"Rated at least {budget['psu_fuse']} A",
        "One per 24 V supply; one fused branch per circuit; ground star point "
        "at the PSU negative",
    )

    wire_rows = [
        ("24 V PSU feed", budget["psu_wire"], budget["psu_fuse"]),
        ("Mainboard branch", budget["board_wire"], budget["board_fuse"]),
    ]
    if sel.bed_power == "ac":
        wire_rows.append(("AC bed mains", budget["ac_wire"], budget["ac_fuse"]))
    else:
        wire_rows.append(("DC bed heater", budget["bed_wire"], budget["bed_fuse"]))
    if tool_lite:
        wire_rows.append(
            ("Tool-Lite branch", budget["toolhead_wire"], budget["toolhead_fuse"])
        )
    if budget["hv"]:
        wire_rows.append(("48 V rail", budget["hv_wire"], budget["hv_fuse"]))
    for label, wire, fuse in wire_rows:
        add("As needed", f"Wire, {wire}", f"{label}, {fuse} A fuse")

    if sel.bed_power == "dc":
        add(
            "1",
            f"Bed power connector, at least {budget['bed_fuse']} A",
            "XT60, Anderson or terminal block, not a JST",
            "Crimp and strain-relieve it",
        )
    if sel.xy_homing == "endstop":
        xy_pins = (
            f"X {pins.get('x', {}).get('endstop_pin', 'N/A')}, "
            f"Y {pins.get('y', {}).get('endstop_pin', 'N/A')}"
        )
        xy_note = (
            "To [carriage carriage_x] and [carriage carriage_y]; verify with M119"
            if awd
            else "To [stepper_x] and [stepper_y]; verify with M119"
        )
        add("2", "X/Y endstop switch or sensor", xy_pins, xy_note)
    if sel.z_homing == "endstop":
        add(
            "1",
            "Z endstop switch or sensor",
            f"Pin {pins.get('z0', {}).get('endstop_pin', 'N/A')}",
            "To [carriage carriage_z]; verify with M119"
            if awd
            else "To [stepper_z]; verify with M119",
        )
    controller_fan_pin = pins.get("controller_fan_pin")
    if controller_fan_pin:
        add(
            "1",
            "24 V controller fan",
            f"Pin {controller_fan_pin}",
            "Cools the mainboard and electronics compartment",
        )

    out = [
        "## Bill of materials",
        "",
        "Parts are sized from the selected machine, board, carriage, probe and power "
        "choices. Extruder, hotend, toolchanger and heater-board parts are listed "
        "separately at the end.",
        "",
        "| Qty | Part | Specification | Notes |",
        "| --- | --- | --- | --- |",
    ]
    for qty, part, spec, note in rows:
        out.append(f"| {qty} | {part} | {spec} | {note} |")
    out.extend([
        "",
        WIRE_BASIS,
        "",
        "**Not in this bill of materials**",
        "",
        "- The eight hotend heaters, the heater boards (Hydra or four Micro 4), "
        "their fuses and dock fans are sized in the yudx-klipper guide: "
        f"[Step 2 - Wire the boards]({YUDX_WIRING_STEP_URL}) and "
        f"[Wiring and power]({YUDX_WIRING_URL}).",
        "- The yudx-klipper configure.py reads this file (pass the bundle folder "
        "or manifest.json to --from-config, or this file with --wiring-and-bom) "
        "and writes one combined WIRING_AND_BOM.md with the heater boards, "
        "their 24 V fuses and the mains and 24 V distribution for the whole "
        "printer.",
        "- The extruder, extruder motor and driver, hotend, hotend fan, part fans "
        "and LEDs come from your toolchanger's config generator.",
        "- Frame, linear rails, belts, toolchanger hardware and the host computer "
        "are not generated here.",
    ])
    return out


def _wiring_pinout_lines(sel: Selection) -> list[str]:
    pins = sel.pins
    awd = sel.xy_drive == "awd"
    probe_cfg = sel.probe or {}
    probe_id = probe_cfg.get("id", "inductive")
    no_probe = probe_id in ("none", "sensorless")
    z_by_probe = sel.z_homing == "probe"
    driver = sel.hv_driver or sel.driver
    out = [
        "## Mainboard pinout",
        "",
        "| Function | Pin | Section |",
        "|----------|-----|---------|",
    ]
    if awd:
        x = pins.get("x", {})
        y = pins.get("y", {})
        out.append(
            f"| X carriage endstop | {x.get('endstop_pin', 'N/A')} | [carriage carriage_x] |"
        )
        out.append(
            f"| Y carriage endstop | {y.get('endstop_pin', 'N/A')} | [carriage carriage_y] |"
        )
        if z_by_probe:
            out.append(
                "| Z carriage endstop | probe:z_virtual_endstop | [carriage carriage_z] |"
            )
        else:
            out.append(
                f"| Z carriage endstop | {pins.get('z0', {}).get('endstop_pin', 'N/A')} "
                "| [carriage carriage_z] |"
            )
    for label, key, role_key, section in _wiring_stepper_roles(sel):
        p = pins.get(key, {})
        tmc_section = _wiring_driver_section(role_key, section, driver)
        out.append(f"| {label} step | {p.get('step_pin', 'N/A')} | {section} |")
        out.append(f"| {label} dir | {p.get('dir_pin', 'N/A')} | {section} |")
        out.append(f"| {label} enable | {p.get('enable_pin', 'N/A')} | {section} |")
        if not awd and label in ("X", "Y"):
            if sel.xy_homing == "sensorless":
                diag = sel.xy_diag_x if label == "X" else sel.xy_diag_y
                out.append(f"| {label} DIAG (stall homing) | {diag} | {tmc_section} |")
            else:
                out.append(
                    f"| {label} endstop | {p.get('endstop_pin', 'N/A')} | {section} |"
                )
        elif not awd and label == "Z":
            if z_by_probe:
                out.append(f"| Z endstop | probe:z_virtual_endstop | {section} |")
            else:
                out.append(
                    f"| Z endstop | {p.get('endstop_pin', 'N/A')} | {section} |"
                )
        out.append(f"| {label} driver | {p.get('driver_pin', 'N/A')} | {tmc_section} |")
    bed = pins.get("bed", {})
    out.append(f"| Bed heater | {bed.get('heater_pin', 'N/A')} | [heater_bed] |")
    out.append(f"| Bed thermistor | {bed.get('sensor_pin', 'N/A')} | [heater_bed] |")
    if not no_probe:
        if probe_id == "bltouch":
            sensor = sel.probe_pin or "REPLACE_WITH_YOUR_BLTOUCH_SENSOR_PIN"
            control = sel.probe_control_pin or "REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN"
            out.append(f"| Probe sensor | {sensor} | [bltouch] |")
            out.append(f"| Probe control | {control} | [bltouch] |")
        elif probe_id in ("beacon", "cartographer"):
            serial = probe_cfg.get("serial_placeholder", "REPLACE_WITH_SERIAL")
            section = probe_cfg.get("section", probe_id)
            out.append(f"| Probe serial | {serial} | [{section}] |")
        else:
            section = probe_cfg.get("section", "probe")
            out.append(f"| Probe | {sel.probe_pin or 'N/A'} | [{section}] |")
    controller_fan_pin = pins.get("controller_fan_pin")
    if controller_fan_pin:
        out.append(
            f"| Controller fan | {controller_fan_pin} | [heater_fan controller_fan] |"
        )
    return out


def _wiring_connection_lines(sel: Selection) -> list[str]:
    pins = sel.pins
    awd = sel.xy_drive == "awd"
    probe_cfg = sel.probe or {}
    probe_id = probe_cfg.get("id", "inductive")
    no_probe = probe_id in ("none", "sensorless")
    z_by_probe = sel.z_homing == "probe"
    driver = sel.hv_driver or sel.driver
    out = [
        "",
        "## Wiring connections",
        "",
        "Use this list with the pinout above. Verify every pin against the board "
        "silkscreen before powering on. The power, bed and CAN connections are in "
        "the sections below.",
        "",
        "### Stepper motors",
        "",
        "| Motor | Stepper section | Driver section | Step / Dir / Enable | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]
    for label, key, role_key, section in _wiring_stepper_roles(sel):
        p = pins.get(key, {})
        tmc_section = _wiring_driver_section(role_key, section, driver)
        pin_text = (
            f"{p.get('step_pin', 'N/A')} / {p.get('dir_pin', 'N/A')} / "
            f"{p.get('enable_pin', 'N/A')}"
        )
        note = "Bipolar motor; check coil pairs with a multimeter"
        if awd and key in ("x1", "y1") and awd_needs_toolhead(sel.board):
            note = "E socket on this board; the extruder must be on the toolhead board"
        elif awd and label.startswith("a"):
            note = "AWD X motor (generic_cartesian)"
        elif awd and label.startswith("b"):
            note = "AWD Y motor (generic_cartesian)"
        out.append(f"| {label} | {section} | {tmc_section} | {pin_text} | {note} |")
    out.extend(["", "### Homing and endstops", ""])
    if sel.xy_homing == "sensorless":
        out.append(
            "- X/Y stall homing: no X or Y endstop switches. Stall homing uses the "
            f"TMC DIAG pins X {sel.xy_diag_x}, Y {sel.xy_diag_y}. Check the board's "
            "DIAG wiring or jumpers and tune driver_SGTHRS / driver_SGT before homing."
        )
    elif awd:
        out.append(
            f"- X endstop -> `{pins.get('x', {}).get('endstop_pin', 'N/A')}` "
            "([carriage carriage_x]); Y endstop -> "
            f"`{pins.get('y', {}).get('endstop_pin', 'N/A')}` ([carriage carriage_y])."
        )
    else:
        out.append(
            f"- X endstop -> `{pins.get('x', {}).get('endstop_pin', 'N/A')}` "
            "([stepper_x]); Y endstop -> "
            f"`{pins.get('y', {}).get('endstop_pin', 'N/A')}` ([stepper_y])."
        )
    z_section = "[carriage carriage_z]" if awd else "[stepper_z]"
    if z_by_probe:
        out.append(
            f"- Z homes with the probe: {z_section} uses `probe:z_virtual_endstop`; "
            "no Z endstop switch is wired."
        )
    else:
        out.append(
            f"- Z endstop -> `{pins.get('z0', {}).get('endstop_pin', 'N/A')}` "
            f"({z_section})."
        )
    out.extend(["", "### Probe", ""])
    if no_probe:
        out.append(
            "- No Z probe is fitted: the Z axis uses the Z endstop above; bed mesh is omitted."
        )
    else:
        probe_name = probe_cfg.get("name", probe_id)
        if probe_id == "bltouch":
            sensor = sel.probe_pin or "REPLACE_WITH_YOUR_BLTOUCH_SENSOR_PIN"
            control = sel.probe_control_pin or "REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN"
            out.append(
                f"- {probe_name}: sensor pin `{sensor}`, control pin `{control}`."
            )
        elif probe_id in ("beacon", "cartographer"):
            serial = probe_cfg.get("serial_placeholder", "REPLACE_WITH_SERIAL")
            out.append(
                f"- {probe_name}: connects to the host by USB or CAN, not to a "
                "mainboard pin. Set the real path or UUID where the config has "
                f"`{serial}`."
            )
        else:
            out.append(f"- {probe_name}: probe pin `{sel.probe_pin or 'N/A'}`.")
            if probe_id == "yudx_omron":
                out.append(
                    "- Wire the stock Omron switch normally closed with a pull-up. "
                    "Its button sits above the nozzle: never home Z, level the bed "
                    "or run a mesh with a tool mounted."
                )
                if sel.carriage == "tool-lite":
                    out.append(
                        "- The stock probe is on the toolhead (Tool-Lite) board: set "
                        "its pin for that MCU with `--probe-pin` or in "
                        "`toolchanger/00_config.cfg`."
                    )
        out.append(
            f"- Offsets: X {sel.probe_x_offset}, Y {sel.probe_y_offset}. Measure the "
            "real offsets and z_offset on the printer."
        )
    controller_fan_pin = pins.get("controller_fan_pin")
    if controller_fan_pin:
        out.extend([
            "",
            "### Controller fan",
            "",
            f"- Controller fan -> `{controller_fan_pin}` ([heater_fan controller_fan]); "
            "use a 24 V fan.",
        ])
    out.extend(["", "### Toolhead and extruder", ""])
    if sel.carriage == "tool-lite":
        out.append(
            "- The extruder, hotend, hotend fan, part fans and LEDs are wired to the "
            "Tool-Lite carriage board. Their config sections come from your "
            "toolchanger's config generator, not from this bundle. The CAN link is "
            "in \"Carriage and CAN\" below."
        )
    else:
        out.append(
            "- Direct wiring: the extruder, hotend, hotend fan, part fans and LEDs "
            "run from the toolhead to the mainboard. Their config sections come "
            "from your toolchanger's config generator, not from this bundle."
        )
    return out


def render_wiring_md(selection: Selection, generated_on: str | None = None) -> str:
    """Render WIRING_AND_BOM.md - Wiring and bill of materials."""
    sel = selection
    generated_on = generated_on or date.today().isoformat()
    pins = sel.pins
    board = sel.board
    budget = _power_budget(sel)
    mains_supply = _mains_supply(sel, budget)

    out = [
        "# Wiring and Bill of Materials",
        "",
        f"Generated: {generated_on} by config gen",
        f"Machine: {sel.name}",
        f"Mainboard: {board['name']} / {sel.variant['label']}",
        f"XY drive: {sel.xy_drive.upper()} | Leveling: {sel.leveling_method} | Z motors: {sel.z_motors}",
        f"Carriage: {sel.carriage.replace('-', ' ').title()}",
        *(
            [f"Connection: CAN bus, adapter: {sel.can_adapter['manufacturer']} "
             f"{sel.can_adapter['name']} ({sel.can_adapter['mcu']})"]
            if sel.can_adapter
            else [f"Connection: {sel.connection or 'direct wiring'}"]
        ),
        "",
        *_wiring_bom_lines(sel, budget, mains_supply),
        "",
        *_wiring_pinout_lines(sel),
        *_wiring_connection_lines(sel),
    ]

    out.extend(["", "## Carriage and CAN", ""])
    if sel.carriage == "tool-lite":
        out.extend([
            "- Tool-Lite is a CAN carriage board; the mainboard is connected over CAN at 1 Mbit/s.",
            "- The toolchanger's config generator adds `[mcu toolhead]` with the Tool-Lite UUID.",
        ])
        if sel.can_adapter:
            out.extend([
                f"- USB-to-CAN adapter: {sel.can_adapter['manufacturer']} {sel.can_adapter['name']} "
                f"({sel.can_adapter['mcu']}). Connect it to a host USB port and wire CANH/CANL "
                "to the Tool-Lite board.",
                "- Fit a 120 Ω terminator at each end of the CAN bus (adapter and Tool-Lite).",
            ])
        elif (board.get("can") or {}).get("native") or (pins.get("can") or {}).get("native"):
            out.append("- The mainboard has a native CAN bus; no USB-to-CAN adapter is required.")
        else:
            out.extend([
                f"- {board['name']} has no native CAN bus: add a USB-to-CAN adapter between the "
                "host and the Tool-Lite board, with 120 Ω termination at each end of the bus.",
            ])
    else:
        out.append("- Direct wiring: the toolhead harness runs to the mainboard; no CAN board is fitted.")

    budget = _power_budget(sel)
    mains_supply = _mains_supply(sel, budget)
    out.extend([
        "",
        "## Power budget (printer side)",
        "",
        "This budget covers the printer mainboard side only: the bed heater (when "
        "DC), the X, Y, Z and extruder steppers, the fans and the electronics. The "
        "eight hotend heaters and their heater boards draw from the YUDX heater "
        "boards and are not part of this budget; see \"Hotend heater boards (YUDX)\" "
        "below.",
        "",
        "| Load | Watts | Note |",
        "| --- | --- | --- |",
    ])
    if sel.bed_power == "dc":
        out.append(
            f"| Bed heater | {budget['bed']:.0f} | {budget['bed_amps']:.1f} A at 24 V |"
        )
    else:
        out.append("| Bed heater | 0 | on mains, not on the 24 V supply |")
    motor_note = "7 W each, planning allowance"
    if budget["hv"]:
        motor_note = (
            f"7 W each; {budget['lv_motor_watts'] / 7:g} on 24 V, "
            f"{budget['hv_motors']} on the 48 V rail"
        )
    out.extend([
        f"| {budget['motors']} stepper motors | {budget['lv_motor_watts']:.0f} "
        f"| {motor_note} |",
        f"| Fans | {budget['fans']:.0f} | controller fan plus toolhead part and "
        "hotend fans |",
        f"| Mainboard and probe | {budget['electronics']:.0f} | electronics allowance |",
        f"| **Total** | **{budget['total']:.0f}** | |",
        f"| **At 80 % load** | **{budget['total'] * budget['headroom']:.0f}** | "
        f"**{budget['recommended']} W at 24 V ({budget['recommended_amps']:.1f} A)** |",
        "",
        f"Use a 24 V supply rated for at least {budget['recommended']} W "
        f"({budget['recommended_amps']:.1f} A) continuous. At full load the supply then "
        "runs at no more than 80 % of its rating, which keeps it cool and leaves room "
        "for modest growth; its own soft start handles inrush. Check that the "
        "nameplate rating is continuous, not peak.",
        "",
        "Budget assumptions: 7 W per stepper at the configured run current (roughly "
        "double at a 1.5 A/phase motor's rating), 5 W per fan, 20 W for the mainboard "
        "and probe, and 3 W for the Tool-Lite board. Replace them with measured "
        "values when you have them.",
        "",
    ])
    if sel.bed_power == "dc" and budget["bed"] > 350:
        out.extend([
            f"The DC bed alone is {budget['bed']:g} W ({budget['bed_amps']:.1f} A). "
            "Either size one supply for everything, as above, or give the bed its "
            f"own supply of at least {budget['bed'] * budget['headroom']:.0f} W and run "
            f"the rest on {budget['aux_recommended']} W "
            f"({budget['aux_amps']:.1f} A), with the negatives bonded at one point. "
            "Give each 24 V supply its own 24 V distribution block and its own "
            "fused mains branch.",
            "",
        ])
    if budget["hv"]:
        out.extend([
            "### 48 V rail",
            "",
            f"The {len(budget['hv_roles'])} HV-rated stepper roles draw "
            f"{budget['hv_watts']:.0f} W on the 48 V driver rail; the rest stay on "
            "24 V.",
            "",
            f"Use a 48 V supply rated for at least {budget['hv_recommended']} W "
            f"({budget['hv_amps']:.1f} A). Feed only the board's HV driver input, "
            "through its own fuse and terminal (not a tap from the 24 V block); "
            "bond the 48 V 0 V to the 24 V 0 V at one point and earth both "
            "chassis. Its mains input is a separate fused branch at the mains "
            "distribution block.",
            "",
        ])
    branches = []
    if budget["bed_fuse"]:
        branches.append(f"bed {budget['bed_fuse']} A")
    branches.append(f"mainboard {budget['board_fuse']} A")
    if sel.carriage == "tool-lite":
        branches.append(f"toolhead {budget['toolhead_fuse']} A")
    out.extend([
        "**24 V PSU wiring**",
        "",
        f"- PSU + -> main fuse or breaker of {budget['psu_fuse']} A -> the 24 V "
        "distribution block or busbar.",
        f"- Feed wire: {budget['psu_wire']} minimum for the {budget['psu_fuse']} A fuse.",
        "- Fused branches from the block: " + ", ".join(branches) + ".",
        "- Each PSU's mains input needs its own fuse or switch from the mains "
        "distribution block, protective earth and a strain-relieved compartment "
        "separate from the low-voltage side.",
        f"- It must accept your {mains_supply['volts']:g} V / {mains_supply['hz']} Hz "
        "supply: most supplies are 100-240 V, 50/60 Hz, and a 115/230 V selector "
        "model must be set to the matching voltage.",
        *mains_supply["lines"],
        "- If the YUDX heater boards use their own 24 V supply, fuse their branches "
        "separately and bond the two supply negatives at one point only. Never "
        "parallel the positive outputs of two supplies (yudx-klipper Wiring and "
        "power).",
        "",
        *_mains_branch_lines(sel, budget, mains_supply),
        "",
        *_bed_wiring_lines(sel, budget),
        "",
        "## Hotend heater boards (YUDX)",
        "",
        "The eight hotend heaters, the dock fans and any Tool-Lite board are powered "
        "from the YUDX heater boards (one Pulsar3D Hydra or four Mellow Fly Micro 4 "
        "boards), not from the mainboard. They are not part of the budget above.",
        "",
        "Their fuses, the 24 V branches and the PSU sizing (one supply for "
        "everything, or a separate supply for the heater boards) are in the "
        "yudx-klipper guide:",
        "",
        f"- [Step 2 - Wire the boards]({YUDX_WIRING_STEP_URL})",
        f"- [Wiring and power]({YUDX_WIRING_URL})",
        "",
        "In short: every heater board needs its own fused 24 V branch (Hydra: one "
        "5 A time-delay fuse; four Micro 4 boards: one 7.5 A or 10 A fuse per board). "
        "A separate 24 V supply for the heater boards is allowed; bond the negatives "
        "at one star point and never join the positive outputs.",
        "",
        "The yudx-klipper configure.py joins this printer side with its "
        "toolchanger side into one WIRING_AND_BOM.md in the build folder "
        "(--from-config <bundle>/manifest.json or --wiring-and-bom "
        "<bundle>/WIRING_AND_BOM.md).",
        "",
        "## Fusing recommendations",
        "",
        "| Circuit | Fuse | Wire gauge | Notes |",
        "| --- | --- | --- | --- |",
    ])
    if sel.bed_power == "ac":
        out.append(
            f"| AC bed heater | {budget['ac_fuse']} A | {budget['ac_wire']} | mains "
            f"live conductor; SSR at least {budget['ac_ssr']} A on a heatsink |"
        )
    else:
        bed_note = (
            "next standard size above 1.25x the bed draw"
            if not budget["needs_bed_mosfet"]
            else f"external MOSFET or SSR rated at least {budget['bed_fuse']} A "
            "(bed above the board BED output)"
        )
        out.append(
            f"| Bed heater (DC) | {budget['bed_fuse']} A | {budget['bed_wire']} "
            f"| {bed_note} |"
        )
    out.append(
        f"| Mainboard branch | {budget['board_fuse']} A | {budget['board_wire']} "
        "| board, probe, controller fan |"
    )
    if sel.carriage == "tool-lite":
        out.append(
            f"| Toolhead branch | {budget['toolhead_fuse']} A "
            f"| {budget['toolhead_wire']} | Tool-Lite CAN board |"
        )
    out.append(
        f"| 24 V PSU feed | {budget['psu_fuse']} A | {budget['psu_wire']} "
        "| main fuse before the distribution block |"
    )
    if budget["hv"]:
        out.append(
            f"| 48 V rail | {budget['hv_fuse']} A | {budget['hv_wire']} "
            "| HV driver input only |"
        )
    if mains_supply["psu_fuse"] < mains_supply["inlet_fuse"]:
        out.append(
            f"| 24 V PSU mains input | {mains_supply['psu_fuse']:g} A "
            f"| {_wire_for(mains_supply['psu_fuse'])} "
            "| from the mains distribution block |"
        )
    if mains_supply["hv_psu_fuse"]:
        out.append(
            f"| 48 V PSU mains input | {mains_supply['hv_psu_fuse']:g} A "
            f"| {_wire_for(mains_supply['hv_psu_fuse'])} "
            "| from the mains distribution block |"
        )
    out.append(
        f"| Mains inlet | {mains_supply['inlet_fuse']:g} A "
        f"| {mains_supply['inlet_wire']} "
        f"| {mains_supply['volts']:g} V / {mains_supply['hz']} Hz input; whole "
        "machine, matched to the mains cable |"
    )
    out.extend([
        "",
        WIRE_BASIS,
        "",
        "## Grounding",
        "",
        "- Single ground star point at the PSU negative terminal.",
        "- All MCU grounds connect to the star point.",
        "- Do not daisy-chain grounds between boards.",
        "- Cable shields grounded at the host end only.",
        "",
        "## Next steps",
        "",
        "1. Verify all pin assignments against your board's silkscreen.",
        "2. Verify wire gauges match fuse ratings.",
        "3. Verify ground star point is correct.",
        "4. Power on and verify all MCUs connect.",
        "",
    ])
    return "\n".join(out).rstrip() + "\n"


def _frame_value(value: Any, unit: str = "mm") -> str:
    if value is None or value == "":
        return "Not measured"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{number:g} {unit}" if unit else f"{number:g}"


def render_frame_fit_md(selection: Selection, generated_on: str | None = None) -> str:
    """Render FRAME_FIT.md - measured frame fit check.

    Returns an empty string when no frame measurement was supplied, so the
    bundle does not carry an empty report.
    """
    sel = selection
    fit = getattr(sel, "frame_fit", None)
    if not fit:
        return ""
    generated_on = generated_on or date.today().isoformat()
    outer = fit.get("outer_mm") or {}
    inner = fit.get("inner_mm") or {}
    rail = fit.get("rail_travel_mm") or {}
    gantry = fit.get("gantry_mm") or {}
    required = fit.get("required_inner_mm") or {}
    checks = fit.get("checks") or []
    warnings = fit.get("warnings") or []

    lines = [
        "# Frame Fit - Measured Fit Check",
        "",
        f"Generated: {generated_on} by config gen",
        f"Machine: {sel.name}",
        f"Bed: {sel.bed} mm | Build area: {sel.build_x} x {sel.build_y} x {sel.build_z} mm",
        "",
        "This is a measured planning check over the values you supplied. It is not a",
        "frame design or a cut list, and it does not account for the gantry stack,",
        "cable chain, electronics bay or panel thickness.",
        "",
        "## Measurements",
        "",
        "| Item | X / width | Y / depth | Z / height |",
        "| --- | --- | --- | --- |",
        f"| Frame outer envelope | {_frame_value(outer.get('x'))} | "
        f"{_frame_value(outer.get('y'))} | {_frame_value(outer.get('z'))} |",
        f"| Frame clear opening | {_frame_value(inner.get('x'))} | "
        f"{_frame_value(inner.get('y'))} | {_frame_value(inner.get('z'))} |",
        f"| Rail travel (usable) | {_frame_value(rail.get('x'))} | "
        f"{_frame_value(rail.get('y'))} | - |",
        f"| Gantry extrusion cut length | {_frame_value(gantry.get('x'))} | "
        f"{_frame_value(gantry.get('y'))} | - |",
        f"| Required clear opening | {_frame_value(required.get('x'))} | "
        f"{_frame_value(required.get('y'))} | {_frame_value(required.get('z'))} |",
        "",
        f"Extrusion width: {_frame_value(fit.get('extrusion_width_mm'))}  ",
        f"Edge margin: {_frame_value(fit.get('margin_mm'))}",
        "",
        "Missing clear openings are derived from the outer size minus twice the",
        "extrusion width when both are supplied. The required opening is",
        "`max(bed, build) + 2 x margin`.",
        "",
        "## Fit checks",
        "",
    ]
    if checks:
        lines += [
            "| Check | Available | Required | Result |",
            "| --- | --- | --- | --- |",
        ]
        for check in checks:
            result = "PASS" if check.get("ok") else "CHECK"
            lines.append(
                f"| {check['label']} | {_frame_value(check.get('available_mm'))} | "
                f"{_frame_value(check.get('required_mm'))} | {result} |"
            )
        lines.append("")
        if warnings:
            lines += [f"- **CHECK**: {warning}" for warning in warnings]
            lines.append("")
        else:
            lines += ["All supplied measurements pass the planning check.", ""]
    else:
        lines += [
            "No check could run: supply a frame opening (or frame outer size with "
            "extrusion width), rail travel or gantry cut length alongside the bed "
            "and build dimensions.",
            "",
        ]
    lines += [
        "## Notes",
        "",
        "- Measure all dimensions before ordering extrusion.",
        "- Account for extrusion end caps and corner brackets.",
        "- Leave clearance for cable management and dock alignment with heaters.",
        "- Inner height is compared with the build height only; add the gantry stack, "
        "bed stack and cable chain yourself.",
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"