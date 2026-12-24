"""Load and resolve machine hardware data into a concrete configuration selection.

Machine-only mode is the default: every Selection generates a machine config with
no extruder, hotend fan, part fans, or LEDs. Those come from your toolchanger's
config generator, not from this generator.
"""

from __future__ import annotations

import copy
from copy import deepcopy
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# RMS current a stepper driver can carry continuously.
TMC_RUN_CURRENT_LIMIT = {
    "tmc2208": 1.4,
    "tmc2209": 1.4,
    "tmc2240": 2.1,
    "tmc5160": 3.0,
}

# Highest supply a driver IC tolerates.
TMC_SUPPLY_LIMIT = {
    "tmc2208": 36,
    "tmc2209": 29,
    "tmc2240": 36,
}
HV_DRIVER_TYPES = {"tmc5160", "tmc2160"}


def driver_roles(pins: dict[str, Any], xy_drive: str, z_motors: int) -> list[str]:
    """Motor roles that use the mainboard's own driver sockets."""
    roles = ["x", "y"]
    if xy_drive == "awd":
        roles += ["x1", "y1"]
    roles += [f"z{index}" for index in range(z_motors)]
    return roles


def hv_driver_roles(driver: dict[str, Any], roles: list[str]) -> list[str]:
    """Roles whose configured driver is rated for a 48 V supply."""
    hv = driver.get("hv") or {}
    if hv.get("type") in HV_DRIVER_TYPES:
        covered = hv.get("roles")
        return [role for role in roles if covered is None or role in covered]
    per_motor = driver.get("per_motor") or {}
    return [
        role
        for role in roles
        if (per_motor.get(role) or {}).get("type", driver["type"]) in HV_DRIVER_TYPES
    ]


def hv_driver_config(
    driver: dict[str, Any], hv_roles: list[str]
) -> dict[str, Any] | None:
    """The driver data a 48 V build uses: ``driver.hv`` overrides on its roles."""
    hv = driver.get("hv") or {}
    if not hv or not hv_roles:
        return None
    if hv.get("roles") is None:
        # Every socket takes the HV driver, so the base type changes too.
        merged = dict(driver)
        merged.update({"type": hv["type"], "mode": hv["mode"]})
        if hv.get("spi_bus"):
            merged["spi_bus"] = hv["spi_bus"]
        if hv.get("spi"):
            merged["spi"] = hv["spi"]
        if hv.get("sense_resistor"):
            merged["sense_resistor"] = {"default": hv["sense_resistor"]}
        return merged
    merged = dict(driver)
    per_motor = dict(driver.get("per_motor") or {})
    for role in hv_roles:
        entry = {
            key: value for key, value in hv.items() if key not in ("roles", "spi")
        }
        for key in ("run_current", "sense_resistor"):
            value = entry.get(key)
            if isinstance(value, dict):
                resolved = value.get(role) or value.get("default")
                if resolved is None:
                    entry.pop(key)
                else:
                    entry[key] = resolved
        per_motor[role] = entry
    merged["per_motor"] = per_motor
    if hv.get("spi"):
        merged["spi"] = hv["spi"]
    return merged


def awd_needs_toolhead(board: dict) -> bool:
    """True when AWD's second X and Y motors take the extruder's socket."""
    pins = board["pins"]
    e_step = (pins.get("e") or {}).get("step_pin")
    return bool(e_step) and any(
        (pins.get(role) or {}).get("step_pin") == e_step for role in ("x1", "y1")
    )

# Motion motors are NEMA 17/23 steppers.
MOTION_RATED_CURRENT_MAX = 10.0
DEFAULT_MOTION_MOTOR = "nema17_1_5"

# Practical chamber range.
MIN_CHAMBER_TEMP = -20.0
MAX_CHAMBER_TEMP = 100.0

# Class H (>= 180C) motors sold for enclosed 3D printers often publish no
# ambient rating. Treat them as usable to 60C.
CLASS_H_CHAMBER_ALLOWANCE_C = 60.0


def _celsius(value: Any) -> float | None:
    """Parse a catalog temperature, returning None when it is not published."""
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def thermistor_limit_c(thermistor: dict[str, Any] | None) -> float | None:
    """Return a thermistor's top usable temperature, or None when unrecorded."""
    return _celsius((thermistor or {}).get("max_temp_c"))


def class_h_allowance_c(motor: dict[str, Any]) -> float | None:
    """The 60C engineering allowance for a chamber-rated Class H motor."""
    if motor.get("max_ambient_c") is not None or not motor.get("chamber_rated"):
        return None
    insulation = _celsius(motor.get("insulation_class_c"))
    if insulation is None or insulation < 180.0:
        return None
    return CLASS_H_CHAMBER_ALLOWANCE_C


def motor_covers_chamber(motor: dict[str, Any], chamber_c: float | None) -> bool:
    """True when the motor's published range or Class H allowance covers it."""
    if chamber_c is None:
        return False
    minimum = _celsius(motor.get("min_ambient_c"))
    if minimum is not None and chamber_c < minimum:
        return False
    maximum = _celsius(motor.get("max_ambient_c"))
    if maximum is not None:
        return chamber_c <= maximum
    if not motor.get("chamber_rated"):
        return False
    allowance = class_h_allowance_c(motor)
    return allowance is not None and chamber_c <= allowance


def _current_amps(driver: dict[str, Any], role: str | None) -> float | None:
    """Read one driver's run_current, or its only value for a toolhead."""
    currents = driver.get("run_current")
    if isinstance(currents, dict):
        value = currents.get("e" if role is None else role)
    else:
        value = currents if role is None else None
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def typical_bed_watts(printer: dict[str, Any], bed: str, power: str) -> str:
    """A planning wattage for the bed heater."""
    values = (printer.get("sizes", {}).get(str(bed)) or {}).get("bed_heaters") or {}
    value = values.get(f"{power}_watts")
    if value:
        return str(value)
    area_cm2 = (float(bed) / 10.0) ** 2
    rate = 0.6 if power == "ac" else 0.4
    return f"{int(round(area_cm2 * rate / 10.0) * 10)}"


def effective_extruder_current(
    motor: dict[str, Any] | None, extruder: dict[str, Any] | None
) -> str | None:
    """Return the lower of the extruder recommendation and the motor current."""
    candidates: list[tuple[float, str]] = []
    for config in (extruder, motor):
        if not config or config.get("run_current") is None:
            continue
        try:
            candidates.append((float(config["run_current"]), str(config["run_current"])))
        except (TypeError, ValueError):
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0])[1]


def motor_current_warning(
    motor: dict[str, Any],
    driver: dict[str, Any] | None,
    role: str | None,
    current: str | float | None = None,
) -> str | None:
    """Warn when the effective motor current exceeds the motor's rating."""
    try:
        rated = float(motor.get("rated_current"))
    except (TypeError, ValueError):
        return None
    amps = float(current) if current is not None else None
    if amps is None and motor.get("run_current") is not None:
        amps = _current_amps({"run_current": motor["run_current"]}, None)
    if amps is None and driver is not None:
        amps = _current_amps(driver, role)
    if amps is None or amps <= rated:
        return None
    return (
        f"{motor.get('name', motor.get('id'))}: run_current {amps:g} A is above the "
        f"motor's {rated:g} A rated current; lower run_current or fit the "
        "motor the design expects."
    )


class ConfigError(ValueError):
    """Raised for an invalid selection or malformed data file.

    ``reason`` is a stable code that the CLI's ``--explain`` and the guided form
    use to send the user to the step that caused the rejection.
    """

    def __init__(
        self,
        message: str,
        *,
        reason: str = "invalid",
        field: str = "",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.field = field
        self.details = details or {}

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"reason": self.reason, "message": str(self)}
        if self.field:
            payload["field"] = self.field
        if self.details:
            payload["details"] = self.details
        return payload


def _load(filename: str) -> dict[str, Any]:
    path = DATA_DIR / filename
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"missing data file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge ``override`` into a copy of ``base``."""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _number(value: Any, label: str, positive: bool = False) -> float:
    """Parse a finite number, raising ConfigError with a readable label."""
    try:
        number = float(str(value))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{label} must be a number") from exc
    if not math.isfinite(number):
        raise ConfigError(f"{label} must be a finite number")
    if positive and number <= 0:
        raise ConfigError(f"{label} must be greater than zero")
    return number


def _number_text(value: Any, label: str, positive: bool = False) -> str:
    """Normalise a numeric override while keeping it a string for rendering."""
    return f"{_number(value, label, positive=positive):g}"


def _optional_text(value: Any, label: str, positive: bool = True) -> str:
    """Normalise an optional measurement, keeping an empty value empty."""
    if value is None or str(value).strip() == "":
        return ""
    return _number_text(value, label, positive=positive)


def _pair(x: float, y: float) -> str:
    return f"{x:g},{y:g}"


def qgl_geometry(
    x: float, y: float, z: float,
    probe_x: float | None = None, probe_y: float | None = None,
) -> dict[str, Any]:
    """Quad-gantry-level geometry for a flying-gantry YUDX CoreXY or Monolith.

    Corners and park follow the machine travel; probe points stay on the bed
    when the travel limits are larger than the bed.
    """
    px = x if probe_x is None else min(x, probe_x)
    py = y if probe_y is None else min(y, probe_y)
    margin_x = min(50.0, px * 0.2)
    margin_y = min(75.0, py * 0.3)
    left, right = margin_x, px - margin_x
    front = min(25.0, py * 0.1)
    back = py - margin_y
    return {
        "xy_max": f"{x:g}",
        "x_max": f"{x:g}",
        "y_max": f"{y:g}",
        "z_max": f"{z:g}",
        "gantry_corners": [_pair(-60, -10), _pair(x + 60, y + 70)],
        "points": [
            _pair(left, front),
            _pair(left, back),
            _pair(right, back),
            _pair(right, front),
        ],
        "park": [f"{x / 2:g}", f"{y - 5:g}"],
    }


def parse_pairs(value: str | list[str] | tuple[str, ...], label: str) -> list[str]:
    """Parse ``"x,y;x,y"`` (or a list) into normalised coordinate pairs."""
    if isinstance(value, str):
        parts = [part for part in re.split(r"[;|]", value) if part.strip()]
    else:
        parts = list(value)
    pairs: list[str] = []
    for part in parts:
        match = re.fullmatch(
            r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", str(part)
        )
        if not match:
            raise ValueError(f"{label} must be coordinate pairs like 50,25;50,275")
        pairs.append(_pair(float(match.group(1)), float(match.group(2))))
    return pairs


def z_tilt_geometry(
    x: float, y: float, z: float,
    probe_x: float | None = None, probe_y: float | None = None,
) -> dict[str, Any]:
    """Z-tilt geometry for a fixed-gantry Monolith with a moving bed."""
    px = x if probe_x is None else min(x, probe_x)
    py = y if probe_y is None else min(y, probe_y)
    margin_x = min(30.0, px * 0.2)
    left, right = margin_x, px - margin_x
    mid_y = py - min(55.0, py * 0.3)
    return {
        "xy_max": f"{x:g}",
        "x_max": f"{x:g}",
        "y_max": f"{y:g}",
        "z_max": f"{z:g}",
        "z_positions": [
            _pair(-66, 11),
            _pair(x / 2, y + 52),
            _pair(x + 66, 11),
        ],
        "points": [
            _pair(left, 5),
            _pair(px / 2, mid_y),
            _pair(right, 5),
        ],
        "park": [f"{x / 2:g}", f"{y - 5:g}"],
    }


def derive_geometry(
    leveling: str,
    x: float, y: float, z: float,
    probe_x: float | None = None, probe_y: float | None = None,
) -> dict[str, Any]:
    if leveling == "quad_gantry_level":
        return qgl_geometry(x, y, z, probe_x, probe_y)
    return z_tilt_geometry(x, y, z, probe_x, probe_y)


def _adjust_z_geometry(
    geometry: dict[str, Any], requested_z: int
) -> tuple[dict[str, Any], list[str]]:
    """Derive 2 or 4 Z motor positions and probe points from the 3-screw table."""
    geometry = deepcopy(geometry)
    warnings: list[str] = []
    positions = geometry.get("z_positions") or []
    points = geometry.get("points") or []
    mid_y = float(geometry["y_max"]) / 2
    if positions and points:
        if requested_z == 2:
            left_x = positions[0].split(",")[0].strip()
            right_x = positions[-1].split(",")[0].strip()
            geometry["z_positions"] = [f"{left_x},{mid_y:g}", f"{right_x},{mid_y:g}"]
            left_point = points[0].split(",")[0].strip()
            right_point = points[-1].split(",")[0].strip()
            geometry["points"] = [f"{left_point},{mid_y:g}", f"{right_point},{mid_y:g}"]
            warnings.append(
                "2 Z motors sit centre-left and centre-right: Z_TILT_ADJUST corrects "
                "left/right tilt only, so tram front/back by hand and verify the screw "
                "and probe positions for your bed."
            )
        elif requested_z == 4 and len(positions) >= 2 and len(points) >= 2:
            left_x = positions[0].split(",")[0].strip()
            right_x = positions[-1].split(",")[0].strip()
            ys = [float(entry.split(",")[1]) for entry in positions[:2]]
            xs = [float(entry.split(",")[0]) for entry in points]
            probe_ys = [float(entry.split(",")[1]) for entry in points]
            front_y, back_y = min(ys), max(ys)
            front_probe, back_probe = min(probe_ys), max(probe_ys)
            left_probe, right_probe = min(xs), max(xs)
            geometry["z_positions"] = [
                f"{left_x},{front_y:g}", f"{right_x},{front_y:g}",
                f"{left_x},{back_y:g}", f"{right_x},{back_y:g}",
            ]
            geometry["points"] = [
                f"{left_probe:g},{front_probe:g}", f"{right_probe:g},{front_probe:g}",
                f"{left_probe:g},{back_probe:g}", f"{right_probe:g},{back_probe:g}",
            ]
            warnings.append(
                "4 Z motors are placed at the four corners, derived from the 3-screw "
                "table: the Z positions and the four probe points need checking "
                "against your bed before printing."
            )
    return geometry, warnings


def _frame_fit(
    frame: dict[str, str],
    *,
    bed_mm: float,
    build_x: float,
    build_y: float,
    build_z: float,
) -> dict[str, Any] | None:
    """Compare measured frame values with the selected bed and build area.

    Returns None when no frame measurement was supplied. Missing inner sizes
    are derived from outer sizes and extrusion width when both are given.
    """
    if not any(frame.values()):
        return None

    def number(key: str) -> float | None:
        text = frame.get(key) or ""
        return float(text) if text else None

    extrusion = number("extrusion_width")
    margin = number("margin") or 0.0
    outer = {axis: number(f"outer_{axis}") for axis in ("x", "y", "z")}
    inner: dict[str, float | None] = {}
    for axis in ("x", "y", "z"):
        measured = number(f"inner_{axis}")
        if measured is None and outer[axis] is not None and extrusion is not None:
            measured = outer[axis] - 2 * extrusion
        inner[axis] = measured
    rail = {axis: number(f"rail_{axis}") for axis in ("x", "y")}
    gantry = {axis: number(f"gantry_{axis}") for axis in ("x", "y")}

    required_x = max(bed_mm, build_x) + 2 * margin
    required_y = max(bed_mm, build_y) + 2 * margin
    checks: list[dict[str, Any]] = []

    def add_check(label: str, available: float | None, required: float, detail: str) -> None:
        if available is None:
            return
        ok = available >= required
        checks.append({
            "label": label,
            "available_mm": available,
            "required_mm": required,
            "ok": ok,
            "detail": detail.format(available=available, required=required),
        })

    add_check(
        "Frame clear opening X",
        inner["x"],
        required_x,
        "Frame inner X is {available:g} mm; the bed/build needs at least "
        "{required:g} mm (max(bed, build) + 2 x margin).",
    )
    add_check(
        "Frame clear opening Y",
        inner["y"],
        required_y,
        "Frame inner Y is {available:g} mm; the bed/build needs at least "
        "{required:g} mm (max(bed, build) + 2 x margin).",
    )
    add_check(
        "Frame clear opening Z",
        inner["z"],
        build_z,
        "Frame inner Z is {available:g} mm; the build height is {required:g} mm. "
        "This does not include the gantry stack or cable chain.",
    )
    add_check(
        "Rail travel X",
        rail["x"],
        max(bed_mm, build_x),
        "X rail travel is {available:g} mm; the bed/build needs {required:g} mm.",
    )
    add_check(
        "Rail travel Y",
        rail["y"],
        max(bed_mm, build_y),
        "Y rail travel is {available:g} mm; the bed/build needs {required:g} mm.",
    )
    add_check(
        "X gantry cut fits opening",
        inner["x"],
        gantry["x"] or 0.0,
        "The X gantry cut is {required:g} mm and the frame opening is {available:g} mm.",
    )
    add_check(
        "Y gantry cut fits opening",
        inner["y"],
        gantry["y"] or 0.0,
        "The Y gantry cut is {required:g} mm and the frame opening is {available:g} mm.",
    )
    # Only keep gantry checks when a measurement was actually supplied.
    checks = [
        check for check in checks
        if check["label"] not in ("X gantry cut fits opening", "Y gantry cut fits opening")
        or check["required_mm"] > 0
    ]
    return {
        "outer_mm": outer,
        "inner_mm": inner,
        "rail_travel_mm": rail,
        "gantry_mm": gantry,
        "required_inner_mm": {"x": required_x, "y": required_y, "z": build_z},
        "extrusion_width_mm": extrusion,
        "margin_mm": margin,
        "checks": checks,
        "warnings": [check["detail"] for check in checks if not check["ok"]],
    }


def _gear_ratio(value: Any) -> str:
    """Validate a Klipper gear ratio, with ``none`` clearing the profile value."""
    text = str(value).strip().lower()
    if text in ("", "none", "off"):
        return ""
    match = re.fullmatch(r"(\d+(?:\.\d+)?):(\d+(?:\.\d+)?)", text)
    if not match or float(match.group(2)) == 0:
        raise ConfigError("--z-gear-ratio must look like 80:16, or none to omit it")
    return f"{float(match.group(1)):g}:{float(match.group(2)):g}"


@dataclass(frozen=True)
class Selection:
    """A resolved machine hardware selection.

    Machine-only mode is the default: extruder, hotend fan, part fans, and LEDs are
    suppressed. They come from your toolchanger's config generator, not from this generator.
    """

    printer: dict[str, Any]
    revision: dict[str, Any]
    gantry_style: dict[str, Any]
    bed: str
    geometry: dict[str, Any]
    board: dict[str, Any]
    variant: dict[str, Any]
    firmware: dict[str, Any]
    pins: dict[str, Any]
    driver: dict[str, Any]
    motion_motors: dict[str, dict[str, Any]] | None = None
    hv_driver: dict[str, Any] | None = None
    carriage: str = "none"
    connection: str | None = None
    can_adapter: dict[str, Any] | None = None
    probe: dict[str, Any] | None = None
    probe_pin: str | None = None
    probe_control_pin: str | None = None
    probe_x_offset: str = "0"
    probe_y_offset: str = "25.0"
    xy_homing: str = "endstop"
    z_homing: str = "probe"
    xy_diag_x: str = "REPLACE_WITH_X_DIAG_PIN"
    xy_diag_y: str = "REPLACE_WITH_Y_DIAG_PIN"
    z_endstop_x: str = ""
    z_endstop_y: str = ""
    build_x: str = ""
    build_y: str = ""
    build_z: str = ""
    custom_bed: bool = False
    build_overridden: bool = False
    build_warnings: list[str] | None = None
    compat_warnings: list[str] | None = None
    starters: bool = True
    bed_soak: int = 120
    bed_power: str = "dc"
    bed_watts: str = ""
    hotend_watts: str = ""
    psu_voltage: str = "24"
    mains: dict[str, Any] | None = None
    enclosed: bool = False
    chamber_temp: str = ""
    xy_motor_mount: str = "chamber"
    bed_thermistor: dict[str, Any] | None = None
    xy_pulley: str = ""
    filament: str = "1.75"
    hv_roles: list[str] | None = None
    frame_outer_x: str = ""
    frame_outer_y: str = ""
    frame_outer_z: str = ""
    frame_inner_x: str = ""
    frame_inner_y: str = ""
    frame_inner_z: str = ""
    frame_rail_x: str = ""
    frame_rail_y: str = ""
    frame_gantry_x: str = ""
    frame_gantry_y: str = ""
    frame_extrusion_width: str = ""
    frame_margin: str = ""
    frame_fit: dict[str, Any] | None = None
    z_motor_count: int | None = None
    xy_drive: str = "ab"
    leveling: str = ""
    bed_mesh: bool = True
    geometry_overrides: dict[str, list[str]] | None = None
    defaults_overrides: dict[str, str] | None = None

    @property
    def defaults(self) -> dict[str, Any]:
        values = dict(self.printer["defaults"])
        if self.defaults_overrides:
            values.update(self.defaults_overrides)
        return values

    @property
    def z_motors(self) -> int:
        return int(self.z_motor_count or self.printer["z_motors"])

    @property
    def kinematics(self) -> str:
        """Kinematics: corexy or monolith."""
        return self.printer["kinematics"]

    @property
    def leveling_method(self) -> str:
        """Resolved bed leveling method: quad_gantry_level or z_tilt."""
        return self.leveling or self.printer.get("leveling", "quad_gantry_level")

    @property
    def name(self) -> str:
        style = self.gantry_style.get("label") or self.revision["label"]
        return (
            f"{self.printer['name']} {style} "
            f"{self.bed}mm on {self.board['name']} ({self.variant['label']})"
        )

    @property
    def slug(self) -> str:
        parts = [
            self.printer["id"],
            self.gantry_style.get("id") or self.revision["id"],
            f"{self.bed}mm",
            self.board["id"],
            self.variant["id"],
            self.firmware["id"],
        ]
        if self.xy_drive != "ab":
            parts.append(self.xy_drive)
        if self.z_motor_count and int(self.z_motor_count) != int(self.printer["z_motors"]):
            parts.append(f"z{self.z_motor_count}")
        if self.leveling and self.leveling != self.printer.get("leveling"):
            parts.append(self.leveling)
        if self.custom_bed or self.build_overridden:
            parts.extend([f"x{self.build_x}", f"y{self.build_y}", f"z{self.build_z}"])
        return "-".join(str(p) for p in parts)


def index_by_id(items: list[dict[str, Any]], kind: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for item in items:
        key = item.get("id")
        if not key:
            raise ConfigError(f"{kind} entry without an id")
        if key in result:
            raise ConfigError(f"duplicate {kind} id: {key}")
        result[key] = item
    return result


class Catalog:
    def __init__(self) -> None:
        self.printers = index_by_id(_load("printers.json")["printers"], "printer")
        self.boards = index_by_id(_load("boards.json")["boards"], "board")
        thermistor_data = _load("thermistors.json")["thermistors"]
        self.thermistors = index_by_id(thermistor_data, "thermistor")
        self.thermistors_by_sensor = {
            str(item["sensor_type"]): item for item in thermistor_data
        }
        probe_data = _load("probes.json")["probes"]
        self.probes = index_by_id(probe_data, "probe")
        self.mains = index_by_id(_load("mains.json")["mains"], "mains supply")
        self.motion_motors = index_by_id(
            _load("motion_motors.json")["motors"], "motion motor"
        )
        can_data = _load("can_adapters.json")["adapters"]
        self.can_adapters = index_by_id(can_data, "CAN adapter")

    def printer_options(self) -> list[str]:
        return list(self.printers)

    def revision_options(self, printer_id: str) -> list[str]:
        return [r["id"] for r in self.printers[printer_id]["revisions"]]

    def gantry_style_options(self, printer_id: str) -> list[str]:
        return [s["id"] for s in self.printers[printer_id].get("gantry_styles", [])]

    def bed_options(self, printer_id: str) -> list[str]:
        return list(self.printers[printer_id]["sizes"])

    def board_options(self) -> list[str]:
        return list(self.boards)

    def variant_options(self, board_id: str) -> list[str]:
        return [v["id"] for v in self.boards[board_id]["variants"]]

    def firmware_options(self, board_id: str) -> list[str]:
        return [f["id"] for f in self.boards[board_id]["firmware_options"]]

    def probe_options(self) -> list[str]:
        return list(self.probes)

    def motion_motor_options(self) -> list[str]:
        return list(self.motion_motors)

    def can_adapter_options(self) -> list[str]:
        return list(self.can_adapters)

    def resolve(
        self,
        printer_id: str,
        revision_id: str | None,
        bed: str | int,
        board_id: str,
        variant_id: str | None,
        firmware_id: str | None,
        carriage: str = "none",
        connection: str | None = None,
        can_adapter_id: str | None = None,
        build_x: str | int | None = None,
        build_y: str | int | None = None,
        build_z: str | int | None = None,
        starters: bool = True,
        probe_id: str | None = None,
        probe_pin: str | None = None,
        probe_control_pin: str | None = None,
        probe_x_offset: str | None = None,
        probe_y_offset: str | None = None,
        xy_homing: str = "endstop",
        z_homing: str = "probe",
        xy_diag_x: str | None = None,
        xy_diag_y: str | None = None,
        z_endstop_x: str | None = None,
        z_endstop_y: str | None = None,
        bed_soak: str | None = None,
        z_motors: int | None = None,
        motor_x: str | None = None,
        motor_y: str | None = None,
        motor_z: str | None = None,
        rated_x: str | None = None,
        rated_y: str | None = None,
        rated_z: str | None = None,
                bed_power: str | None = None,
        bed_watts: str | None = None,
        hotend_watts: str | None = None,
        psu_voltage: str | None = None,
        mains: str | None = None,
        enclosed: bool = False,
        chamber_temp: str | None = None,
        xy_motor_mount: str | None = None,
        bed_thermistor: str | None = None,
        xy_pulley: str | None = None,
        filament: str | None = None,
        frame_outer_x: str | None = None,
        frame_outer_y: str | None = None,
        frame_outer_z: str | None = None,
        frame_inner_x: str | None = None,
        frame_inner_y: str | None = None,
        frame_inner_z: str | None = None,
        frame_rail_x: str | None = None,
        frame_rail_y: str | None = None,
        frame_gantry_x: str | None = None,
        frame_gantry_y: str | None = None,
        frame_extrusion_width: str | None = None,
        frame_margin: str | None = None,
        xy_drive: str | None = None,
        gantry_style: str | None = None,
        leveling: str | None = None,
        bed_mesh: bool = True,
        gantry_corners: str | None = None,
        z_positions: str | None = None,
        level_points: str | None = None,
        z_rotation_distance: str | None = None,
        z_gear_ratio: str | None = None,
        max_velocity: str | None = None,
        max_accel: str | None = None,
        max_z_velocity: str | None = None,
        max_z_accel: str | None = None,
        square_corner_velocity: str | None = None,
    ) -> Selection:
        bed = str(bed)
        if printer_id not in self.printers:
            raise ConfigError(
                f"unknown printer {printer_id!r}; choose from {', '.join(self.printer_options())}",
                reason="unknown-printer",
                field="printer",
                details={"printer": printer_id},
            )
        printer = self.printers[printer_id]

        drive_options = [entry["id"] for entry in printer.get("xy_drives", [{"id": "ab"}])]
        resolved_drive = (xy_drive or drive_options[0]).strip().lower()
        if resolved_drive not in drive_options:
            offered = ", ".join(option.upper() for option in drive_options)
            raise ConfigError(
                f"{printer['name']} offers {offered} XY drive, not "
                f"{resolved_drive.upper()}",
                reason="xy-drive",
                field="printer",
                details={
                    "printer": printer_id,
                    "drive": resolved_drive,
                    "allowed": drive_options,
                },
            )

        styles = {entry["id"]: entry for entry in printer.get("gantry_styles") or []}
        if not styles:
            fallback_id = printer.get("gantry_style") or "flying_gantry"
            styles = {
                fallback_id: {
                    "id": fallback_id,
                    "label": "Flying gantry" if fallback_id == "flying_gantry" else "Fixed gantry",
                    "leveling": printer.get("leveling", "quad_gantry_level"),
                    "z_motors": int(printer["z_motors"]),
                    "z_motor_options": [
                        int(v) for v in printer.get("z_motor_options", [printer["z_motors"]])
                    ],
                    "defaults": {},
                }
            }
        default_style_id = printer.get("gantry_style") or next(iter(styles))
        resolved_style_id = (gantry_style or default_style_id).strip().lower()
        if resolved_style_id not in styles:
            offered = ", ".join(styles)
            raise ConfigError(
                f"{printer['name']} offers gantry style {offered}, not {resolved_style_id}",
                reason="gantry-style",
                field="printer",
                details={
                    "printer": printer_id,
                    "gantry_style": resolved_style_id,
                    "allowed": list(styles),
                },
            )
        style = styles[resolved_style_id]

        allowed_leveling = [style.get("leveling", printer.get("leveling", "quad_gantry_level"))]
        resolved_leveling = (leveling or allowed_leveling[0]).strip().lower()
        if resolved_leveling not in allowed_leveling:
            raise ConfigError(
                f"{style.get('label', resolved_style_id)} uses {allowed_leveling[0]}, "
                f"not {resolved_leveling}",
                reason="leveling",
                field="printer",
                details={
                    "printer": printer_id,
                    "gantry_style": resolved_style_id,
                    "leveling": resolved_leveling,
                    "allowed": allowed_leveling,
                },
            )

        style_z = int(style.get("z_motors", printer["z_motors"]))
        requested_z = style_z if z_motors is None else int(z_motors)
        z_options = [
            int(v)
            for v in style.get("z_motor_options", printer.get("z_motor_options", [style_z]))
        ]
        if requested_z not in z_options:
            raise ConfigError(
                f"{style.get('label', resolved_style_id)} supports "
                f"{', '.join(str(v) for v in z_options)} Z motors, not {requested_z}",
                reason="z-motor-option",
                field="printer",
                details={
                    "printer": printer_id,
                    "gantry_style": resolved_style_id,
                    "requested": requested_z,
                    "allowed": z_options,
                },
            )

        if revision_id is None:
            revision = printer["revisions"][0]
        else:
            revisions = {r["id"]: r for r in printer["revisions"]}
            if revision_id not in revisions:
                raise ConfigError(
                    f"unknown revision {revision_id!r} for printer {printer_id!r}",
                    reason="unknown-revision",
                    field="revision",
                    details={"printer": printer_id, "revision": revision_id},
                )
            revision = revisions[revision_id]

        bed = str(bed).strip()
        custom_bed = bed not in printer["sizes"]
        build_warnings: list[str] = []
        if custom_bed:
            bed_value = _number(bed, "bed size", positive=True)
            nearest = min(
                printer["sizes"], key=lambda key: abs(float(key) - bed_value)
            )
            size = deepcopy(printer["sizes"][nearest])
            bed = f"{bed_value:g}"
            size["xy_max"] = bed
            size["x_max"] = bed
            size["y_max"] = bed
            size["park"] = [f"{bed_value / 2:g}", f"{max(1, bed_value - 5):g}"]
            build_warnings.append(
                f"Custom bed {bed}mm: leveling geometry is derived from the build "
                "dimensions. Measure the gantry corners and Z positions before relying on it."
            )
        else:
            size = printer["sizes"][bed]

        def _given(value: Any) -> bool:
            return value is not None and str(value).strip() != ""

        geometry = {
            "x_max": size["x_max"],
            "y_max": size["y_max"],
            "z_max": size["z_max"],
            "xy_max": size["xy_max"],
            "gantry_corners": size.get("gantry_corners", []),
            "points": size.get("points", []),
            "park": size.get("park", []),
            "z_positions": size.get("z_positions", []),
        }
        xy_overridden = _given(build_x) or _given(build_y)
        build_overridden = xy_overridden or _given(build_z)
        if _given(build_x):
            geometry["x_max"] = _number_text(build_x, "build X", positive=True)
        if _given(build_y):
            geometry["y_max"] = _number_text(build_y, "build Y", positive=True)
        if _given(build_z):
            geometry["z_max"] = _number_text(build_z, "build Z", positive=True)
        if build_overridden:
            geometry["xy_max"] = geometry["x_max"]
            geometry["park"] = [
                f"{float(geometry['x_max']) / 2:g}",
                f"{max(1.0, float(geometry['y_max']) - 5):g}",
            ]
        style_changed = resolved_leveling != printer.get("leveling", "quad_gantry_level")
        if custom_bed or build_overridden or style_changed:
            geometry = derive_geometry(
                resolved_leveling,
                float(geometry["x_max"]),
                float(geometry["y_max"]),
                float(geometry["z_max"]),
                probe_x=float(bed),
                probe_y=float(bed),
            )
        if resolved_leveling == "z_tilt" and len(geometry.get("z_positions", [])) != requested_z:
            geometry, adjust_warnings = _adjust_z_geometry(geometry, requested_z)
            build_warnings.extend(adjust_warnings)
        if xy_overridden and not custom_bed:
            build_warnings.append(
                "QGL/Z-tilt corners, points and Z positions were derived from the "
                "custom build dimensions; measure them on the frame before leveling."
            )

        geometry_overrides: dict[str, list[str]] = {}
        try:
            if gantry_corners:
                if resolved_leveling != "quad_gantry_level":
                    raise ConfigError(
                        "--gantry-corners is only used with QGL printers",
                        reason="geometry", field="printer",
                    )
                pairs = parse_pairs(gantry_corners, "--gantry-corners")
                if len(pairs) != 2:
                    raise ConfigError(
                        "--gantry-corners needs exactly two X,Y pairs",
                        reason="geometry", field="printer",
                    )
                geometry["gantry_corners"] = pairs
                geometry_overrides["gantry_corners"] = pairs
            if z_positions:
                if resolved_leveling != "z_tilt":
                    raise ConfigError(
                        "--z-positions is only used with Z-tilt printers",
                        reason="geometry", field="printer",
                    )
                pairs = parse_pairs(z_positions, "--z-positions")
                if len(pairs) != requested_z:
                    raise ConfigError(
                        f"--z-positions needs {requested_z} X,Y pairs for "
                        f"{requested_z} Z motors",
                        reason="geometry", field="printer",
                    )
                geometry["z_positions"] = pairs
                geometry_overrides["z_positions"] = pairs
            if level_points:
                pairs = parse_pairs(level_points, "--level-points")
                expected = 4 if resolved_leveling == "quad_gantry_level" else requested_z
                if len(pairs) != expected:
                    raise ConfigError(
                        f"--level-points needs {expected} X,Y pairs for this printer",
                        reason="geometry", field="printer",
                    )
                geometry["points"] = pairs
                geometry_overrides["points"] = pairs
        except ConfigError:
            raise
        except ValueError as exc:
            raise ConfigError(str(exc), reason="geometry", field="printer") from exc

        if board_id not in self.boards:
            raise ConfigError(
                f"unknown board {board_id!r}; choose from {', '.join(self.board_options())}",
                reason="unknown-board",
                field="board",
                details={"board": board_id},
            )
        board = self.boards[board_id]

        if variant_id is None:
            variant = board["variants"][0]
        else:
            variants = {v["id"]: v for v in board["variants"]}
            if variant_id not in variants:
                raise ConfigError(
                    f"unknown variant {variant_id!r} for board {board_id!r}",
                    reason="unknown-variant",
                    field="variant",
                    details={"board": board_id, "variant": variant_id},
                )
            variant = variants[variant_id]

        resolved_firmware_id = (
            firmware_id
            or variant.get("firmware")
            or board["firmware_options"][0]["id"]
        )
        firmwares = {f["id"]: f for f in board["firmware_options"]}
        if resolved_firmware_id not in firmwares:
            raise ConfigError(
                f"unknown firmware {resolved_firmware_id!r} for board {board_id!r}",
                reason="unknown-firmware",
                field="firmware",
                details={"board": board_id, "firmware": resolved_firmware_id},
            )
        firmware = firmwares[resolved_firmware_id]

        variant_override = variant.get("override") or {}
        pins = deep_merge(board["pins"], variant_override.get("pins") or {})
        driver = deep_merge(board["driver"], variant_override.get("driver") or {})
        if variant_override.get("supply"):
            board = dict(board)
            board["supply"] = deep_merge(
                board.get("supply") or {}, variant_override["supply"]
            )

        z_roles = sorted(role for role in pins if re.fullmatch(r"z\d+", role))
        if len(z_roles) < requested_z or any(
            f"z{index}" not in pins for index in range(requested_z)
        ):
            raise ConfigError(
                f"board {board_id} exposes {len(z_roles)} Z driver(s); "
                f"{printer['name']} needs {requested_z}",
                reason="z-drivers",
                field="board",
                details={
                    "board": board_id,
                    "available": len(z_roles),
                    "needed": requested_z,
                },
            )

        # Validate carriage
        if carriage not in ("none", "tool-lite"):
            raise ConfigError(
                f"--carriage must be 'none' or 'tool-lite', got {carriage!r}",
                reason="carriage",
                field="carriage",
                details={"carriage": carriage},
            )

        # Validate probe
        if probe_id and probe_id not in self.probes:
            raise ConfigError(
                f"unknown probe {probe_id!r}; choose from {', '.join(self.probe_options())}",
                reason="unknown-probe",
                field="probe",
                details={"probe": probe_id},
            )
        probe = self.probes[probe_id or "inductive"]
        if probe["id"] in ("none", "sensorless"):
            z_homing = "endstop"

        if bool(z_endstop_x) != bool(z_endstop_y):
            raise ConfigError(
                "--z-endstop-x and --z-endstop-y must be given together (the switch XY)",
                reason="z-endstop",
                field="z_endstop_x",
            )
        resolved_z_x = resolved_z_y = ""
        if z_endstop_x and z_endstop_y:
            switch_x = _number(z_endstop_x, "Z switch X")
            switch_y = _number(z_endstop_y, "Z switch Y")
            resolved_z_x = f"{switch_x:g}"
            resolved_z_y = f"{switch_y:g}"

        resolved_soak = 120
        if bed_soak is not None and str(bed_soak).strip() != "":
            try:
                soak = int(str(bed_soak).strip())
            except ValueError as exc:
                raise ConfigError(
                    "--bed-soak must be a whole number of seconds"
                ) from exc
            if soak < 0:
                raise ConfigError("--bed-soak must be zero or more seconds")
            resolved_soak = soak

        supply = (board.get("supply") or (pins.get("supply") if isinstance(pins, dict) else None) or {})
        resolved_psu_voltage = str(psu_voltage or "24").strip().lower().rstrip("v")
        if resolved_psu_voltage not in ("24", "48"):
            raise ConfigError(
                "--psu-voltage must be 24 or 48",
                reason="psu-voltage",
                field="board",
            )
        if resolved_psu_voltage == "48" and not supply.get("driver_hv"):
            raise ConfigError(
                f"{board['name']} has no recorded 48 V driver input; use 24 V or a "
                "mainboard with an HV driver supply",
                reason="psu-voltage",
                field="board",
                details={"board": board_id},
            )
        hv_roles: list[str] = []
        hv_driver: dict[str, Any] | None = None
        if resolved_psu_voltage == "48":
            # Machine-only mode: the extruder is not on the mainboard, so the E
            # socket is never part of the mainboard driver budget.
            roles = driver_roles(pins, resolved_drive, requested_z)
            hv_roles = hv_driver_roles(driver, roles)
            hv_driver = hv_driver_config(driver, hv_roles)
            if not hv_roles:
                driver_type = str(driver["type"]).lower()
                limit = TMC_SUPPLY_LIMIT.get(driver_type)
                volts = f", a {limit} V part" if limit else ""
                raise ConfigError(
                    f"{board['name']} configures {driver_type.upper()} drivers{volts}; "
                    "48 V needs HV-rated drivers (TMC5160 or TMC2160) in the HV "
                    "sockets. Use 24 V, or a board whose data records HV drivers.",
                    reason="psu-voltage",
                    field="board",
                    details={"board": board_id},
                )
            declared = supply.get("hv_drivers")
            if declared and len(hv_roles) > int(declared):
                raise ConfigError(
                    f"{board['name']} records {declared} HV sockets but "
                    f"{len(hv_roles)} driver roles use HV-rated drivers",
                    reason="psu-voltage",
                    field="board",
                    details={"board": board_id},
                )

        resolved_bed_power = str(bed_power or "dc").strip().lower()
        if resolved_bed_power not in ("ac", "dc"):
            raise ConfigError(
                "--bed-power must be 'ac' or 'dc'",
                reason="bed-power",
                field="printer",
                details={"bed_power": resolved_bed_power},
            )
        mains_id = str(mains or "na_120_60").strip().lower()
        if mains_id not in self.mains:
            raise ConfigError(
                f"unknown mains supply {mains_id!r}; choose from "
                f"{', '.join(self.mains)}",
                reason="mains",
                field="mains",
                details={"mains": mains_id, "allowed": list(self.mains)},
            )
        resolved_mains = self.mains[mains_id]

        if bed_watts is not None and str(bed_watts).strip() != "":
            watts = _number(bed_watts, "bed heater rating", positive=True)
        else:
            watts = _number(
                typical_bed_watts(printer, bed, resolved_bed_power),
                "bed heater rating",
                positive=True,
            )
        if watts > 3000:
            raise ConfigError("--bed-watts is above 3000 W; check the heater label")
        resolved_bed_watts = f"{watts:g}"

        if hotend_watts is not None and str(hotend_watts).strip() != "":
            hotend_value = _number(
                hotend_watts, "hotend heater rating", positive=True
            )
        else:
            # A conservative cartridge size for the 24 V hotends in the catalog.
            hotend_value = 100.0
        if hotend_value > 500:
            raise ConfigError("--hotend-watts is above 500 W; check the heater label")
        resolved_hotend_watts = f"{hotend_value:g}"

        # Probe pin resolution
        default_probe_pin = None
        if pins.get("probe_pin"):
            default_probe_pin = pins["probe_pin"]
        resolved_probe_pin = deep_merge(
            {"pin": default_probe_pin}, {"pin": probe_pin} if probe_pin else {}
        )["pin"]

        default_control = None
        if probe.get("needs_control_pin"):
            default_control = "REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN"
        resolved_control = deep_merge(
            {"pin": default_control}, {"pin": probe_control_pin} if probe_control_pin else {}
        )["pin"]

        compat_warnings: list[str] = []
        if resolved_drive == "awd":
            if xy_homing == "sensorless":
                raise ConfigError(
                    "AWD needs wired X and Y endstops; sensorless homing has one DIAG "
                    "pin per motor and this generator only knows X and Y",
                    reason="awd-endstops",
                    field="probe",
                    details={"printer": printer_id, "drive": "awd"},
                )
            for extra in ("x1", "y1"):
                if extra not in pins or not pins[extra].get("step_pin"):
                    raise ConfigError(
                        f"board {board_id} has no {extra.upper()} driver slot; AWD needs "
                        "four XY drivers (a nine-driver board such as the Mellow "
                        "Flyboard FLY407ZG has them)",
                        reason="awd-slots",
                        field="board",
                        details={"board": board_id, "missing": extra},
                    )
            if awd_needs_toolhead(board):
                compat_warnings.append(
                    f"{board['name']} has no free driver socket once X, Y and the "
                    "Z motors are wired, so AWD reuses the E sockets for the second "
                    "X and Y motors; the extruder must be driven by your toolchanger "
                    "or a toolhead board."
                )
        pins_can = pins.get("can") if isinstance(pins, dict) else None
        can_info = board.get("can") or pins_can or {}
        can_state = can_info.get("native")
        can_native = can_state is True
        requested_connection = str(connection or "auto").strip().lower()
        resolved_connection = None
        resolved_can_adapter = None
        if carriage == "tool-lite":
            if requested_connection in ("", "auto"):
                requested_connection = "can"
            if requested_connection != "can":
                raise ConfigError(
                    "Tool-Lite is a CAN carriage board; --connection must be "
                    f"'can' or 'auto', got {connection!r}",
                    reason="toolhead-connection",
                    field="carriage",
                    details={"connection": connection},
                )
            resolved_connection = "can"
            if can_adapter_id:
                if can_adapter_id not in self.can_adapters:
                    raise ConfigError(
                        f"unknown CAN adapter {can_adapter_id!r}; choose from "
                        f"{', '.join(self.can_adapter_options())}",
                        reason="can-adapter",
                        field="can-adapter",
                        details={"adapter": can_adapter_id},
                    )
                resolved_can_adapter = self.can_adapters[can_adapter_id]
                if can_native:
                    compat_warnings.append(
                        f"{board['name']} has a native CAN bus; the "
                        f"{resolved_can_adapter['name']} adapter is not required."
                    )
            elif can_state == "unknown":
                compat_warnings.append(
                    f"CAN support on {board['name']} is not documented; add a "
                    "USB-to-CAN adapter (--can-adapter) or verify the board before "
                    "wiring the Tool-Lite."
                )
            elif not can_native:
                compat_warnings.append(
                    f"{board['name']} has no native CAN bus; add a USB-to-CAN "
                    "adapter (--can-adapter) between the host and the Tool-Lite."
                )
        else:
            if can_adapter_id:
                raise ConfigError(
                    "--can-adapter requires --carriage tool-lite",
                    reason="can-adapter-connection",
                    field="can-adapter",
                )
            if requested_connection not in ("", "auto"):
                raise ConfigError(
                    "--connection requires --carriage tool-lite",
                    reason="connection-without-toolhead",
                    field="carriage",
                )

        # Motion motors
        motion_motors: dict[str, dict[str, Any]] = {}
        motion_ratings: dict[str, str] = {}
        for axis, choice, custom in (
            ("x", motor_x, rated_x),
            ("y", motor_y, rated_y),
            ("z", motor_z, rated_z),
        ):
            label = f"{axis.upper()} motor"
            custom_text = "" if custom is None else str(custom).strip()
            if choice and custom_text:
                raise ConfigError(
                    f"choose --{axis}-motor or --{axis}-rated-current for the "
                    f"{label}, not both",
                    reason="motion-motor",
                    field="printer",
                    details={"axis": axis},
                )
            if custom_text:
                amps = _number(
                    custom_text, f"{label} rated current", positive=True
                )
                if amps > MOTION_RATED_CURRENT_MAX:
                    raise ConfigError(
                        f"{label} rated current {amps:g} A is above "
                        f"{MOTION_RATED_CURRENT_MAX:g} A; check the label on the motor"
                    )
                motion_motors[axis] = {
                    "id": f"custom_{axis}",
                    "name": f"Custom {label}",
                    "rated_current": f"{amps:g}",
                    "full_steps_per_rotation": "200",
                }
                motion_ratings[axis] = f"{amps:g}"
                continue
            motor_choice = choice or DEFAULT_MOTION_MOTOR
            if motor_choice not in self.motion_motors:
                raise ConfigError(
                    f"unknown {label.lower()} {motor_choice!r}; choose from "
                    f"{', '.join(self.motion_motor_options())}",
                    reason="motion-motor",
                    field="printer",
                    details={"axis": axis, "motor": motor_choice},
                )
            motion_motors[axis] = self.motion_motors[motor_choice]

        for axis in ("x", "y", "z"):
            motor = motion_motors[axis]
            role = "xy" if axis in ("x", "y") else "z"
            label = (
                motor["name"]
                if motor["id"].startswith("custom_")
                else f"{axis.upper()} motor ({motor['name']})"
            )
            warning = motor_current_warning(
                {**motor, "name": label}, driver, role
            )
            if warning:
                compat_warnings.append(warning)

        resolved_chamber_temp = chamber_temp or ""
        resolved_motor_mount = xy_motor_mount or "chamber"
        chamber_c = _celsius(resolved_chamber_temp)
        if enclosed and resolved_motor_mount == "chamber":
            gantry = (motion_motors["x"], motion_motors["y"])
            if not all(motor_covers_chamber(motor, chamber_c) for motor in gantry):
                if chamber_c is None:
                    compat_warnings.append(
                        "Enclosed: no chamber temperature was supplied, so the X/Y "
                        "gantry motors' published ambient ratings cannot be checked. "
                        "Set the chamber temperature and fit HT motors rated for it."
                    )
                else:
                    compat_warnings.append(
                        f"Enclosed: chamber {resolved_chamber_temp} C. The selected "
                        "X/Y gantry motors are not covered by a published ambient "
                        "rating or by the 60 C Class H allowance."
                    )

        resolved_frame = {
            "outer_x": _optional_text(frame_outer_x, "frame outer X"),
            "outer_y": _optional_text(frame_outer_y, "frame outer Y"),
            "outer_z": _optional_text(frame_outer_z, "frame outer Z"),
            "inner_x": _optional_text(frame_inner_x, "frame inner X"),
            "inner_y": _optional_text(frame_inner_y, "frame inner Y"),
            "inner_z": _optional_text(frame_inner_z, "frame inner Z"),
            "rail_x": _optional_text(frame_rail_x, "rail travel X"),
            "rail_y": _optional_text(frame_rail_y, "rail travel Y"),
            "gantry_x": _optional_text(frame_gantry_x, "X gantry cut length"),
            "gantry_y": _optional_text(frame_gantry_y, "Y gantry cut length"),
            "extrusion_width": _optional_text(frame_extrusion_width, "extrusion width"),
            "margin": _optional_text(frame_margin, "frame margin", positive=False),
        }
        if resolved_frame["margin"] and float(resolved_frame["margin"]) < 0:
            raise ConfigError("frame margin cannot be negative")
        frame_fit = _frame_fit(
            resolved_frame,
            bed_mm=float(bed),
            build_x=float(geometry["x_max"]),
            build_y=float(geometry["y_max"]),
            build_z=float(geometry["z_max"]),
        )

        resolved_probe_x = str(
            probe_x_offset
            if probe_x_offset not in (None, "")
            else probe["x_offset"]
        )
        resolved_probe_y = str(
            probe_y_offset
            if probe_y_offset not in (None, "")
            else probe["y_offset"]
        )
        _number(resolved_probe_x, "probe X offset")
        _number(resolved_probe_y, "probe Y offset")

        resolved_thermistor = None
        if bed_thermistor:
            resolved_thermistor = self.thermistors_by_sensor.get(bed_thermistor)
            if not resolved_thermistor:
                raise ConfigError(
                    f"unknown bed thermistor {bed_thermistor!r}",
                    reason="unknown-thermistor",
                    field="bed-thermistor",
                    details={"bed_thermistor": bed_thermistor},
                )

        resolved_pulley = _optional_text(xy_pulley, "XY pulley teeth")
        resolved_filament = filament or "1.75"
        defaults_overrides: dict[str, Any] = dict(style.get("defaults") or {})
        if resolved_pulley:
            defaults_overrides["xy_rotation_distance"] = (
                f"{float(resolved_pulley) * 2:g}"
            )
        if z_rotation_distance is not None and str(z_rotation_distance).strip() != "":
            defaults_overrides["z_rotation_distance"] = _number_text(
                z_rotation_distance, "--z-rotation-distance", positive=True
            )
        if z_gear_ratio is not None:
            defaults_overrides["z_gear_ratio"] = _gear_ratio(z_gear_ratio)
        for key, value, label in (
            ("max_velocity", max_velocity, "--max-velocity"),
            ("max_accel", max_accel, "--max-accel"),
            ("max_z_velocity", max_z_velocity, "--max-z-velocity"),
            ("max_z_accel", max_z_accel, "--max-z-accel"),
        ):
            if value is not None and str(value).strip() != "":
                defaults_overrides[key] = _number_text(value, label, positive=True)
        if square_corner_velocity is not None and str(square_corner_velocity).strip() != "":
            corner = _number(square_corner_velocity, "--square-corner-velocity")
            if corner < 0:
                raise ConfigError("--square-corner-velocity cannot be negative")
            defaults_overrides["square_corner_velocity"] = f"{corner:g}"

        resolved_build_x = geometry["x_max"]
        resolved_build_y = geometry["y_max"]
        resolved_build_z = geometry["z_max"]

        return Selection(
            printer=printer,
            revision=revision,
            gantry_style=style,
            bed=bed,
            geometry=geometry,
            board=board,
            variant=variant,
            firmware=firmware,
            pins=pins,
            driver=driver,
            motion_motors=motion_motors,
            hv_driver=hv_driver,
            carriage=carriage,
            connection=resolved_connection,
            can_adapter=resolved_can_adapter,
            probe=probe,
            probe_pin=resolved_probe_pin,
            probe_control_pin=resolved_control,
            probe_x_offset=resolved_probe_x,
            probe_y_offset=resolved_probe_y,
            xy_homing=xy_homing,
            z_homing=z_homing,
            xy_diag_x=xy_diag_x or "REPLACE_WITH_X_DIAG_PIN",
            xy_diag_y=xy_diag_y or "REPLACE_WITH_Y_DIAG_PIN",
            z_endstop_x=resolved_z_x,
            z_endstop_y=resolved_z_y,
            starters=bool(starters),
            bed_soak=resolved_soak,
            bed_power=resolved_bed_power,
            bed_watts=resolved_bed_watts,
            hotend_watts=resolved_hotend_watts,
            psu_voltage=resolved_psu_voltage,
            mains=resolved_mains,
            enclosed=bool(enclosed),
            chamber_temp=resolved_chamber_temp,
            xy_motor_mount=resolved_motor_mount,
            bed_thermistor=resolved_thermistor,
            xy_pulley=resolved_pulley,
            filament=resolved_filament,
            frame_outer_x=resolved_frame["outer_x"],
            frame_outer_y=resolved_frame["outer_y"],
            frame_outer_z=resolved_frame["outer_z"],
            frame_inner_x=resolved_frame["inner_x"],
            frame_inner_y=resolved_frame["inner_y"],
            frame_inner_z=resolved_frame["inner_z"],
            frame_rail_x=resolved_frame["rail_x"],
            frame_rail_y=resolved_frame["rail_y"],
            frame_gantry_x=resolved_frame["gantry_x"],
            frame_gantry_y=resolved_frame["gantry_y"],
            frame_extrusion_width=resolved_frame["extrusion_width"],
            frame_margin=resolved_frame["margin"],
            frame_fit=frame_fit,
            build_x=resolved_build_x,
            build_y=resolved_build_y,
            build_z=resolved_build_z,
            custom_bed=custom_bed,
            build_overridden=build_overridden,
            build_warnings=build_warnings,
            compat_warnings=compat_warnings,
            z_motor_count=requested_z,
            xy_drive=resolved_drive,
            leveling=resolved_leveling,
            bed_mesh=bool(bed_mesh),
            geometry_overrides=geometry_overrides or None,
            defaults_overrides=defaults_overrides or None,
        )
