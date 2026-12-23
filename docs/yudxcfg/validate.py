"""Structural validation of generated Klipper configuration text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from .model import Selection
from .render import SERIAL_PLACEHOLDER, THERMISTOR_PLACEHOLDER

SECTION_RE = re.compile(r"^\[([^\]]+)\]\s*$")

REQUIRED_SECTIONS = {
    "mcu",
    "printer",
    "heater_bed",
    "gcode_macro G32",
}


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    required_input: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _coordinate(value: str) -> tuple[float, float] | None:
    try:
        x_text, y_text = value.split(",", 1)
        return float(x_text), float(y_text)
    except (AttributeError, ValueError):
        return None


def _cross(origin: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - origin[0]) * (b[1] - origin[1]) - (a[1] - origin[1]) * (b[0] - origin[0])


def _merge_entries(
    base: list[tuple[str, str, bool]], incoming: list[tuple[str, str, bool]]
) -> list[tuple[str, str]]:
    """Merge two occurrences of one section the way Klipper does."""

    def groups(entries: list[tuple[str, str, bool]]) -> list[list]:
        built: list[list] = []
        for key, value, continuation in entries:
            if built and built[-1][0] == key and continuation:
                built[-1][1].append(value)
            else:
                built.append([key, [value]])
        return built

    merged = groups(base)
    for key, values in groups(incoming):
        for index, (existing, _values) in enumerate(merged):
            if existing == key:
                merged[index] = [key, list(values)]
                break
        else:
            merged.append([key, list(values)])
    return [(key, value) for key, values in merged for value in values]


def _parse_sections(
    text: str,
    *,
    strict: bool = True,
    duplicates: list[str] | None = None,
) -> tuple[dict[str, list[tuple[str, str]]], list[str]]:
    """Parse a Klipper config into sections and their entries."""

    sections: dict[str, list[tuple[str, str]]] = {}
    errors: list[str] = []
    current: str | None = None
    current_entries: list | None = None
    last_key: str | None = None
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = SECTION_RE.match(line)
        if match:
            current = match.group(1)
            last_key = None
            if current in sections:
                message = f"line {number}: duplicate section [{current}]"
                if strict:
                    errors.append(message)
                else:
                    if duplicates is not None:
                        duplicates.append(message)
                    current_entries = []
                    continue
            else:
                sections[current] = []
            current_entries = sections[current]
            continue
        if current is None or current_entries is None:
            errors.append(f"line {number}: key/value outside any section: {line!r}")
            continue
        if ":" in line and not line.startswith(("G0 ", "G1 ", "M")):
            key, value = line.split(":", 1)
            last_key = key.strip()
            entry = (last_key, value.strip().split("#", 1)[0].strip())
            current_entries.append(entry)
        elif last_key is not None:
            entry = (last_key, line.split("#", 1)[0].strip())
            current_entries.append(entry)
        else:
            errors.append(f"line {number}: malformed entry in [{current}]: {line!r}")
    return sections, errors


def _check_firmware_metadata(report: ValidationReport, label: str, firmware: dict) -> None:
    """The prose fields and the numbers they describe must agree."""
    offset = firmware.get("bootloader_offset_kib")
    bootloader = str(firmware.get("bootloader") or "")
    match = re.search(r"(\d+)\s*KiB", bootloader, re.I)
    if offset is not None and match and int(match.group(1)) != offset:
        report.errors.append(
            f"{label}: bootloader says {match.group(0)} but the offset is {offset}KiB"
        )
    if offset and not match:
        report.errors.append(
            f"{label}: bootloader offset is {offset}KiB but the text does not name it"
        )
    clock = firmware.get("clock_mhz")
    match = re.search(r"(\d+(?:\.\d+)?)\s*MHz", str(firmware.get("clock") or ""), re.I)
    if clock is not None and match and abs(float(match.group(1)) - float(clock)) > 1e-9:
        report.errors.append(
            f"{label}: clock says {match.group(0)} but the value is {clock}MHz"
        )
    if clock and not match:
        report.errors.append(f"{label}: clock value is {clock}MHz but the text does not name it")


def validate_config(text: str, selection: Selection | None = None) -> ValidationReport:
    report = ValidationReport()
    sections, errors = _parse_sections(text)
    report.errors.extend(errors)

    required = set(REQUIRED_SECTIONS)
    awd = selection is not None and selection.xy_drive == "awd"
    if awd:
        required.update({
            "carriage carriage_x",
            "carriage carriage_y",
            "carriage carriage_z",
            "stepper a0",
            "stepper a1",
            "stepper b0",
            "stepper b1",
            "stepper z",
        })
        required.update(
            f"stepper z{index}" for index in range(1, selection.z_motors)
        )
    else:
        required.update({"stepper_x", "stepper_y", "stepper_z"})
    missing = required - set(sections)
    if selection is not None:
        if (
            selection.probe
            and selection.probe["section"] not in ("none", "sensorless")
            and selection.probe["section"] not in sections
            and selection.carriage != "tool-lite"
        ):
            # With a Tool-Lite carriage, the probe lives on the Tool-Lite MCU;
            # your toolchanger's config generator adds it.
            missing.add(selection.probe["section"])
        if selection.z_homing == "probe" and "safe_z_home" not in sections:
            missing.add("safe_z_home")
        leveling_section = (
            "quad_gantry_level"
            if selection.leveling_method == "quad_gantry_level"
            else "z_tilt"
        )
        if leveling_section not in sections:
            missing.add(leveling_section)
    for name in sorted(missing):
        report.errors.append(f"missing required section [{name}]")

    used_pins: dict[str, list[str]] = {}
    for section_name, entries in sections.items():
        for key, value in entries:
            if value == "" and key not in (
                "gantry_corners",
                "points",
                "z_positions",
                "aliases",
            ):
                if not any(v for k, v in entries if k == key):
                    report.errors.append(f"[{section_name}] {key} has no value")
            if "None" == value or value.lower() == "none":
                report.errors.append(f"[{section_name}] {key} resolved to None")
            if "REPLACE_WITH" in value or "REPLACE_WITH" in key:
                report.required_input.append(f"[{section_name}] {key}: {value}")
            if key.startswith("spi_software_"):
                continue
            if (key.endswith("_pin") or key == "pin") and value and "REPLACE" not in value:
                used_pins.setdefault(value, []).append(f"[{section_name}] {key}")

    for pin, owners in sorted(used_pins.items()):
        if len(owners) > 1:
            report.warnings.append(f"pin {pin} is used by multiple entries: {', '.join(owners)}")

    for section_name, entries in sections.items():
        for key, value in entries:
            if key != "endstop_pin" or not value.endswith(":virtual_endstop"):
                continue
            provider = value[: -len(":virtual_endstop")]
            if provider == "probe":
                if not any(
                    name in sections
                    for name in ("probe", "bltouch", "beacon", "cartographer")
                ):
                    report.errors.append(
                        f"[{section_name}] {key} uses probe:z_virtual_endstop but no "
                        "[probe]/[bltouch]/[beacon]/[cartographer] section provides it"
                    )
            elif provider.startswith("tmc") and "_stepper_" in provider:
                driver, _, stepper = provider.partition("_")
                expected = f"{driver} {stepper}"
                if expected not in sections:
                    report.errors.append(
                        f"[{section_name}] {key} uses {value} but section [{expected}] "
                        "is missing"
                    )

    if selection is not None:
        report.warnings.extend(selection.build_warnings or [])
        report.warnings.extend(selection.compat_warnings or [])
        if selection.probe:
            probe = selection.probe
            if probe.get("serial_placeholder"):
                report.required_input.append(
                    f"[{probe['section']}] serial: {probe['serial_placeholder']}"
                )
                report.warnings.append(
                    f"{probe['name']} serial/UUID is a placeholder; fill it from your hardware"
                )
            if probe.get("needs_control_pin") and "REPLACE_WITH" in (
                selection.probe_control_pin or ""
            ):
                report.warnings.append("BLTouch control pin is a placeholder")
            if probe.get("id") == "sensorless":
                report.warnings.append(
                    "Sensorless homing requires real diag pins and SGTHRS tuning"
                )
        if selection.xy_homing == "sensorless":
            if "REPLACE_WITH" in selection.xy_diag_x or "REPLACE_WITH" in selection.xy_diag_y:
                report.warnings.append(
                    "XY sensorless homing uses placeholder DIAG pins; supply --xy-diag-x/y"
                )
        if (
            selection.z_homing == "endstop"
            and selection.probe
            and selection.probe.get("virtual_endstop")
        ):
            report.warnings.append(
                "Selected probe normally needs Z virtual-endstop homing; verify the physical Z endstop"
            )
        if selection.board["confidence"] != "verified":
            report.warnings.append(
                f"pin data for {selection.board['name']} is "
                f"{selection.board['confidence']}, not verified against an official upstream template"
            )
        if selection.board["id"] == "octopus_pro_v1_0":
            report.warnings.append(
                "Octopus Pro V1.0 MCU variant must be confirmed against the chip marking"
            )
        _check_firmware_metadata(report, f"board {selection.board['id']}", selection.firmware)

        # Bed-size consistency checks.
        if selection.xy_drive == "awd":
            x_name, y_name, z_name = (
                "carriage carriage_x",
                "carriage carriage_y",
                "carriage carriage_z",
            )
        else:
            x_name, y_name, z_name = "stepper_x", "stepper_y", "stepper_z"
        x_section = dict(sections.get(x_name, []))
        y_section = dict(sections.get(y_name, []))
        z_section = dict(sections.get(z_name, []))
        expected_x = selection.geometry.get("x_max", selection.geometry["xy_max"])
        expected_y = selection.geometry.get("y_max", selection.geometry["xy_max"])
        expected_z = selection.geometry["z_max"]
        for name, section, expected in (
            (x_name, x_section, expected_x),
            (y_name, y_section, expected_y),
            (z_name, z_section, expected_z),
        ):
            actual = section.get("position_max")
            try:
                matches = actual is not None and abs(float(actual) - float(expected)) < 1e-9
            except ValueError:
                matches = False
            if not matches:
                report.errors.append(
                    f"[{name}] position_max is {actual!r}, expected {expected!r} "
                    f"for a {selection.bed}mm {selection.printer['name']}"
                )

        bed_limit = float(selection.bed)
        for level_name in ("quad_gantry_level", "z_tilt"):
            if level_name not in sections:
                continue
            coordinates: dict[str, list[tuple[float, float]]] = {}
            for key, value in sections.get(level_name, []):
                if key not in ("gantry_corners", "z_positions", "points") or not value:
                    continue
                point = _coordinate(value)
                if point is None:
                    report.errors.append(
                        f"[{level_name}] {key} {value!r} is not an X,Y pair"
                    )
                    continue
                coordinates.setdefault(key, []).append(point)

            points = coordinates.get("points", [])
            for x, y in points:
                if not (0 <= x <= bed_limit and 0 <= y <= bed_limit):
                    report.errors.append(
                        f"[{level_name}] point {x:g},{y:g} is outside the bed "
                        f"0..{bed_limit:g} x 0..{bed_limit:g}"
                    )

            if level_name == "quad_gantry_level":
                corners = coordinates.get("gantry_corners", [])
                if len(corners) != 2:
                    report.errors.append(
                        f"[{level_name}] needs two gantry corners, got {len(corners)}"
                    )
                else:
                    (x1, y1), (x2, y2) = corners
                    if x1 == x2 or y1 == y2:
                        report.errors.append(
                            f"[{level_name}] gantry corners {x1:g},{y1:g} and "
                            f"{x2:g},{y2:g} have zero area"
                        )
                    elif points:
                        inside = all(
                            min(x1, x2) <= x <= max(x1, x2)
                            and min(y1, y2) <= y <= max(y1, y2)
                            for x, y in points
                        )
                        if not inside:
                            report.warnings.append(
                                f"[{level_name}] some probe points are outside the "
                                "gantry corner rectangle; check the measured corners"
                            )
            else:
                positions = coordinates.get("z_positions", [])
                if len(positions) != selection.z_motors:
                    report.errors.append(
                        f"[{level_name}] needs {selection.z_motors} Z positions, "
                        f"got {len(positions)}"
                    )
                elif len(set(positions)) != len(positions):
                    report.errors.append(f"[{level_name}] Z positions must be distinct")
                elif len(positions) >= 3:
                    origin = positions[0]
                    anchor = next((point for point in positions[1:] if point != origin), None)
                    if anchor is not None and all(
                        _cross(origin, anchor, point) == 0
                        for point in positions[1:]
                        if point != anchor
                    ):
                        report.errors.append(
                            f"[{level_name}] Z positions are collinear; "
                            "z_tilt cannot correct tilt in both axes"
                        )

        mesh = dict(sections.get("bed_mesh", []))
        if mesh:
            if selection.probe and selection.probe["id"] in ("none", "sensorless"):
                report.errors.append(
                    "no Z probe is fitted but a [bed_mesh] section is present"
                )
            low = _coordinate(mesh.get("mesh_min", ""))
            high = _coordinate(mesh.get("mesh_max", ""))
            if low is None or high is None:
                report.errors.append("[bed_mesh] mesh_min and mesh_max must be X,Y pairs")
            else:
                if low[0] >= high[0] or low[1] >= high[1]:
                    report.errors.append(
                        "[bed_mesh] mesh_min must be smaller than mesh_max on both axes"
                    )
                for label, (x, y) in (("mesh_min", low), ("mesh_max", high)):
                    if not (0 <= x <= bed_limit and 0 <= y <= bed_limit):
                        report.errors.append(
                            f"[bed_mesh] {label} {x:g},{y:g} is outside the "
                            f"{bed_limit:g}mm bed"
                        )
            counts = [part.strip() for part in str(mesh.get("probe_count", "")).split(",")]
            try:
                if any(int(count) < 2 for count in counts if count):
                    report.errors.append("[bed_mesh] probe_count must be at least 2 per axis")
            except ValueError:
                report.errors.append("[bed_mesh] probe_count must be whole numbers")

        safe_home = dict(sections.get("safe_z_home", []))
        home_xy = safe_home.get("home_xy_position")
        if home_xy and "REPLACE" not in home_xy:
            point = _coordinate(home_xy)
            if point is None:
                report.errors.append(
                    f"[safe_z_home] home_xy_position {home_xy!r} is not an X,Y pair"
                )
            else:
                x, y = point
                if not (0 <= x <= bed_limit and 0 <= y <= bed_limit):
                    report.errors.append(
                        f"[safe_z_home] home_xy_position {home_xy} is outside the "
                        f"bed 0..{bed_limit:g} x 0..{bed_limit:g}"
                    )

    # Generic placeholder detection that does not depend on exact strings.
    for token, description in (
        (SERIAL_PLACEHOLDER, "MCU serial"),
        (THERMISTOR_PLACEHOLDER, "thermistor type"),
    ):
        if token in text and not any(token in entry for entry in report.required_input):
            report.required_input.append(description)

    return report


def all_errors(reports: Iterable[ValidationReport]) -> list[str]:
    return [error for report in reports for error in report.errors]
