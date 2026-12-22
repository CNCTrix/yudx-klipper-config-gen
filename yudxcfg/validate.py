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


def validate_config(text: str, selection: Selection | None = None) -> ValidationReport:
    report = ValidationReport()
    sections, errors = _parse_sections(text)
    report.errors.extend(errors)

    required = set(REQUIRED_SECTIONS)
    if selection is not None and selection.kinematics == "monolith":
        # Monolith uses corexy kinematics, same stepper structure as CoreXY
        required.update({"stepper_x", "stepper_y", "stepper_z"})
    else:
        required.update({"stepper_x", "stepper_y", "stepper_z"})
    missing = required - set(sections)
    if selection is not None:
        if (
            selection.probe
            and selection.probe["section"] not in ("none", "sensorless")
            and selection.probe["section"] not in sections
            and sel.carriage != "tool-lite"
        ):
            # With a Tool-Lite carriage, the probe lives on the Tool-Lite MCU;
            # yudx-klipper's configure.py adds it in Step 6.
            missing.add(selection.probe["section"])
        if selection.z_homing == "probe" and "safe_z_home" not in sections:
            missing.add("safe_z_home")
        leveling_section = (
            "quad_gantry_level"
            if selection.printer["leveling"] == "quad_gantry_level"
            else "z_tilt"
        )
        if leveling_section not in sections:
            missing.add(leveling_section)
    if missing:
        report.errors.extend(f"missing required section [{name}]" for name in sorted(missing))
    return report
