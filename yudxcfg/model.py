"""Load and resolve YUDX hardware data into a concrete configuration selection.

YUDX is the default mode: every Selection is a machine-only config for
yudx-klipper's configure.py --from-config. The extruder, hotend fan, part fans,
and LEDs come from yudx-klipper's toolchanger/, not from this generator.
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
    """A resolved YUDX hardware selection.

    YUDX mode is the default: extruder, hotend fan, part fans, and LEDs are
    suppressed. They come from yudx-klipper's toolchanger/ via
    configure.py --from-config.
    """

    printer: dict[str, Any]
    revision: dict[str, Any]
    bed: str
    geometry: dict[str, Any]
    board: dict[str, Any]
    variant: dict[str, Any]
    firmware: dict[str, Any]
    pins: dict[str, Any]
    driver: dict[str, Any]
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
        """YUDX kinematics: corexy or monolith."""
        return self.printer["kinematics"]

    @property
    def name(self) -> str:
        return (
            f"{self.printer['name']} {self.revision['label']} "
            f"{self.bed}mm on {self.board['name']} ({self.variant['label']})"
        )

    @property
    def slug(self) -> str:
        parts = [
            self.printer["id"],
            self.revision["id"],
            f"{self.bed}mm",
            self.board["id"],
            self.variant["id"],
            self.firmware["id"],
        ]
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

        if bed not in printer["sizes"]:
            raise ConfigError(
                f"unknown bed size {bed!r} for printer {printer_id!r}; "
                f"choose from {', '.join(self.bed_options(printer_id))}",
                reason="unknown-bed",
                field="bed",
                details={"printer": printer_id, "bed": bed},
            )
        size = printer["sizes"][bed]
        # Default build dimensions to bed size
        resolved_build_x = str(build_x) if build_x else size["x_max"]
        resolved_build_y = str(build_y) if build_y else size["y_max"]
        resolved_build_z = str(build_z) if build_z else size["z_max"]
        custom_bed = bed == "custom" or bool(build_x or build_y or build_z)
        build_overridden = bool(build_x or build_y or build_z)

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

        if firmware_id is None:
            firmware = board["firmware_options"][0]
        else:
            firmwares = {f["id"]: f for f in board["firmware_options"]}
            if firmware_id not in firmwares:
                raise ConfigError(
                    f"unknown firmware {firmware_id!r} for board {board_id!r}",
                    reason="unknown-firmware",
                    field="firmware",
                    details={"board": board_id, "firmware": firmware_id},
                )
            firmware = firmwares[firmware_id]

        pins = board["pins"]
        driver = board["driver"]

        # Validate Z motor count
        requested_z = z_motors if z_motors is not None else printer["z_motors"]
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
                "--z-endstop-x and --z-endstop-y must be given together (the switch XY)"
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

        supply = board.get("supply") or {}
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

        # Motion motors
        motion_motors: dict[str, dict[str, Any]] = {}
        motion_ratings: dict[str, str] = {}
        compat_warnings: list[str] = []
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

        # Build geometry from printer size
        geometry = {
            "x_max": size["x_max"],
            "y_max": size["y_max"],
            "z_max": size["z_max"],
            "xy_max": size["xy_max"],
            "gantry_corners": size.get("gantry_corners", []),
            "points": size.get("points", []),
            "park": size.get("park", []),
        }
        if z_motors is not None and printer["id"] == "yudx_monolith":
            # Monolith Z positions from size
            geometry["z_positions"] = size.get("z_positions", [])
        else:
            geometry["z_positions"] = size.get("z_positions", [])

        resolved_frame = {
            "outer_x": frame_outer_x or "",
            "outer_y": frame_outer_y or "",
            "outer_z": frame_outer_z or "",
            "inner_x": frame_inner_x or "",
            "inner_y": frame_inner_y or "",
            "inner_z": frame_inner_z or "",
            "rail_x": frame_rail_x or "",
            "rail_y": frame_rail_y or "",
            "gantry_x": frame_gantry_x or "",
            "gantry_y": frame_gantry_y or "",
            "extrusion_width": frame_extrusion_width or "",
            "margin": frame_margin or "",
        }

        resolved_probe_x = str(
            probe_x_offset if probe_x_offset is not None else probe["x_offset"]
        )
        resolved_probe_y = str(
            probe_y_offset if probe_y_offset is not None else probe["y_offset"]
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

        return Selection(
            printer=printer,
            revision=revision,
            bed=bed,
            geometry=geometry,
            board=board,
            variant=variant,
            firmware=firmware,
            pins=pins,
            driver=driver,
            hv_driver=None,
            carriage=carriage,
            connection=connection,
            can_adapter=None,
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
            bed_soak=resolved_soak,
            bed_power=resolved_bed_power,
            bed_watts=resolved_bed_watts,
            hotend_watts="",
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
            build_x=resolved_build_x,
            build_y=resolved_build_y,
            build_z=resolved_build_z,
            custom_bed=custom_bed,
            build_overridden=build_overridden,
            z_motor_count=requested_z,
            geometry_overrides=None,
            defaults_overrides=None,
        )
