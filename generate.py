#!/usr/bin/env python3
"""Generate Klipper configuration bundles for machine builds.

Examples:
    python generate.py --list
    python generate.py --printer yudx_corexy --bed 300 --board octopus_v1_1 --out out/my-machine
    python generate.py --printer yudx_monolith --bed 300 --board octopus_v1_1 --carriage tool-lite --out out/my-machine-tl
    python generate.py --matrix --out out/matrix
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

from yudxcfg import __version__
from yudxcfg.flags import FLAGS
from yudxcfg.model import Catalog, ConfigError

# Bump only when the manifest layout changes in a way that can break a reader.
MANIFEST_SCHEMA_VERSION = 1

from yudxcfg.render import (
    render_firmware_md,
    render_macros_cfg,
    render_printer_cfg,
    render_verify_md,
    render_wiring_md,
    render_frame_fit_md,
)
from yudxcfg.validate import validate_config


class CorexyArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that accepts coordinate pairs starting with a minus sign."""

    def _parse_optional(self, arg_string):
        if arg_string.startswith("-") and not arg_string.startswith("--") and "," in arg_string:
            return None
        return super()._parse_optional(arg_string)


def build_parser() -> argparse.ArgumentParser:
    parser = CorexyArgumentParser(
        description="Generate Klipper machine config bundles from verified board and geometry data.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--version", action="version", version=f"yudx-klipper-config-gen {__version__}")
    _add_flag_arguments(parser)
    return parser


def _add_flag_arguments(parser: argparse.ArgumentParser) -> None:
    """Add every non-meta flag from data/flags.json to the argument parser."""
    for flag_id, spec in FLAGS.items():
        if flag_id == "version":
            continue
        flag = f"--{flag_id}"
        dest = spec["dest"]
        kwargs: dict = {"dest": dest, "help": spec["help"], "default": spec["default"]}
        if spec.get("append"):
            kwargs["action"] = "append"
        elif spec["type"] == "flag":
            kwargs["action"] = "store_true"
        elif spec["choices"] and flag_id != "bed":
            # --bed also accepts any custom size in millimetres; the catalog
            # validates the value after parsing.
            kwargs["choices"] = spec["choices"]
        parser.add_argument(flag, **kwargs)


def show_catalog(catalog: Catalog) -> None:
    print("Printers:")
    for printer_id, printer in catalog.printers.items():
        styles = ", ".join(s["id"] for s in printer.get("gantry_styles", []))
        beds = ", ".join(catalog.bed_options(printer_id))
        print(f"  {printer_id:16} {printer['name']:20} gantry styles: {styles} | beds: {beds}")
    print("\nBoards:")
    for board_id, board in catalog.boards.items():
        print(f"  {board_id:24} {board['name']} [{board['confidence']}]")
    print("\nProbes: " + ", ".join(catalog.probe_options()))
    print("\nCAN adapters:")
    for adapter_id, adapter in catalog.can_adapters.items():
        print(f"  {adapter_id:22} {adapter['manufacturer']} {adapter['name']} ({adapter['mcu']})")


def _manifest_assumptions(selection) -> dict:
    return {
        "carriage": selection.carriage,
        "connection": selection.connection,
        "can_adapter": selection.can_adapter["id"] if selection.can_adapter else None,
    }


ROOT = Path(__file__).resolve().parent


def data_digest() -> str:
    digest = hashlib.sha256()
    for path in sorted((ROOT / "data").glob("*.json")):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\x00")
        digest.update(path.read_bytes())
        digest.update(b"\x00")
    return digest.hexdigest()


def write_bundle(selection, out_dir: Path, generated_on: str) -> dict:
    config = render_printer_cfg(selection, generated_on)
    macros = render_macros_cfg(selection, generated_on)
    report = validate_config(config + ("\n" + macros if macros else ""), selection)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "printer.cfg").write_text(config, encoding="utf-8")
    macros_path = out_dir / "essential_macros.cfg"
    if macros:
        macros_path.write_text(macros, encoding="utf-8")
    elif macros_path.exists():
        macros_path.unlink()
    firmware_path = out_dir / "FIRMWARE.md"
    firmware_path.write_text(render_firmware_md(selection, generated_on), encoding="utf-8")
    verify_path = out_dir / "VERIFY.md"
    verify_path.write_text(render_verify_md(selection, generated_on), encoding="utf-8")
    wiring_path = out_dir / "WIRING_AND_BOM.md"
    wiring_path.write_text(render_wiring_md(selection, generated_on), encoding="utf-8")
    frame_fit = render_frame_fit_md(selection, generated_on)
    frame_fit_path = out_dir / "FRAME_FIT.md"
    if frame_fit:
        frame_fit_path.write_text(frame_fit, encoding="utf-8")
    elif frame_fit_path.exists():
        frame_fit_path.unlink()
    manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "generator_version": __version__,
        "provenance": {"data_sha256": data_digest()},
        "generated_on": generated_on,
        "selection": {
            "printer": selection.printer["id"],
            "revision": selection.revision["id"],
            "gantry_style": selection.gantry_style["id"],
            "bed_mm": selection.bed,
            "z_motors": selection.z_motors,
            "kinematics": selection.kinematics,
            "xy_drive": selection.xy_drive,
            "leveling": selection.leveling_method,
            "bed_mesh": selection.bed_mesh,
            "build_area_mm": {
                "x": selection.build_x,
                "y": selection.build_y,
                "z": selection.build_z,
            },
            "custom_bed": selection.custom_bed,
            "build_overridden": selection.build_overridden,
            "board": selection.board["id"],
            "variant": selection.variant["id"],
            "firmware": selection.firmware["id"],
            "carriage": selection.carriage,
            "connection": selection.connection,
            "can_adapter": selection.can_adapter["id"] if selection.can_adapter else None,
            "starters": selection.starters,
            "bed_thermistor": (
                selection.bed_thermistor["id"] if selection.bed_thermistor else None
            ),
            "motion_motors": {
                axis: (
                    {"id": "custom", "rated_current": selection.motion_motors[axis]["rated_current"]}
                    if selection.motion_motors.get(axis, {}).get("id", "").startswith("custom_")
                    else {"id": selection.motion_motors.get(axis, {}).get("id")}
                )
                for axis in ("x", "y", "z")
            },
            "homing": {
                "xy": selection.xy_homing,
                "z": selection.z_homing,
            },
            "probe": selection.probe["id"] if selection.probe else None,
            "probe_pins": {
                "sensor": selection.probe_pin,
                "control": selection.probe_control_pin,
            },
            "probe_offsets": {
                "x": selection.probe_x_offset,
                "y": selection.probe_y_offset,
            },
            "diag_pins": {"x": selection.xy_diag_x, "y": selection.xy_diag_y},
            "z_endstop": {"x": selection.z_endstop_x, "y": selection.z_endstop_y},
            "bed_soak": selection.bed_soak,
            "power": {
                "bed": {"type": selection.bed_power, "watts": selection.bed_watts},
                "hotend_watts": selection.hotend_watts,
                "psu_voltage": selection.psu_voltage,
                "mains": (selection.mains or {}).get("id"),
                "enclosed": selection.enclosed,
                "chamber_temp": selection.chamber_temp,
                "xy_motor_mount": selection.xy_motor_mount,
            },
            "filament": selection.filament,
            "xy_pulley": selection.xy_pulley,
            "frame": {
                "outer_x": selection.frame_outer_x,
                "outer_y": selection.frame_outer_y,
                "outer_z": selection.frame_outer_z,
                "inner_x": selection.frame_inner_x,
                "inner_y": selection.frame_inner_y,
                "inner_z": selection.frame_inner_z,
                "rail_x": selection.frame_rail_x,
                "rail_y": selection.frame_rail_y,
                "gantry_x": selection.frame_gantry_x,
                "gantry_y": selection.frame_gantry_y,
                "extrusion_width": selection.frame_extrusion_width,
                "margin": selection.frame_margin,
            },
            "geometry": selection.geometry_overrides,
            "defaults": selection.defaults_overrides,
        },
        "assumptions": _manifest_assumptions(selection),
        "pin_data_confidence": selection.board["confidence"],
        "sources": selection.board["sources"],
        "validation": {
            "errors": report.errors,
            "warnings": report.warnings,
            "required_input": report.required_input,
        },
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def resolve_args(catalog: Catalog, args: argparse.Namespace):
    if not args.printer or not args.board or not args.bed:
        raise ConfigError("--printer, --bed and --board are required (or use --list / --matrix)")
    return catalog.resolve(
        args.printer,
        None,
        args.bed,
        args.board,
        args.variant,
        args.firmware,
        args.carriage,
        args.connection,
        args.can_adapter,
        args.build_x,
        args.build_y,
        args.build_z,
        not args.no_starters,
        args.probe,
        args.probe_pin,
        args.probe_control_pin,
        args.probe_x_offset,
        args.probe_y_offset,
        args.xy_homing,
        args.z_homing,
        args.xy_diag_x,
        args.xy_diag_y,
        args.z_endstop_x,
        args.z_endstop_y,
        args.bed_soak,
        z_motors=args.z_motors,
        motor_x=args.x_motor,
        motor_y=args.y_motor,
        motor_z=args.z_motor,
        rated_x=args.x_rated_current,
        rated_y=args.y_rated_current,
        rated_z=args.z_rated_current,
        bed_power=args.bed_power,
        bed_watts=args.bed_watts,
        hotend_watts=args.hotend_watts,
        psu_voltage=args.psu_voltage,
        mains=args.mains,
        enclosed=args.enclosed,
        chamber_temp=args.chamber_temp,
        xy_motor_mount=args.xy_motor_mount,
        bed_thermistor=args.bed_thermistor,
        xy_pulley=args.xy_pulley,
        filament=args.filament,
        frame_outer_x=args.frame_outer_x,
        frame_outer_y=args.frame_outer_y,
        frame_outer_z=args.frame_outer_z,
        frame_inner_x=args.frame_inner_x,
        frame_inner_y=args.frame_inner_y,
        frame_inner_z=args.frame_inner_z,
        frame_rail_x=args.frame_rail_x,
        frame_rail_y=args.frame_rail_y,
        frame_gantry_x=args.frame_gantry_x,
        frame_gantry_y=args.frame_gantry_y,
        frame_extrusion_width=args.frame_extrusion_width,
        frame_margin=args.frame_margin,
        xy_drive=args.xy_drive,
        gantry_style=args.gantry_style,
        leveling=args.leveling,
        bed_mesh=(getattr(args, "bed_mesh", "on") or "on") != "off",
        gantry_corners=args.gantry_corners,
        z_positions=args.z_positions,
        level_points=args.level_points,
        z_rotation_distance=args.z_rotation_distance,
        z_gear_ratio=args.z_gear_ratio,
        max_velocity=args.max_velocity,
        max_accel=args.max_accel,
        max_z_velocity=args.max_z_velocity,
        max_z_accel=args.max_z_accel,
        square_corner_velocity=args.square_corner_velocity,
    )


DIAG_PLACEHOLDS = {"REPLACE_WITH_X_DIAG_PIN", "REPLACE_WITH_Y_DIAG_PIN"}


def _manifest_override(value, default):
    if value is None or value == "":
        return None
    if default is not None and str(value) == str(default):
        return None
    return value


def _manifest_present(block: dict, key: str):
    return block[key] if key in block else None


def read_manifest(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"could not read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} is not valid JSON: {exc}") from exc


def _motion_choice(block: dict, axis: str) -> tuple[str | None, str | None]:
    entry = block.get(axis) or {}
    if entry.get("id") == "custom":
        return None, entry.get("rated_current")
    return entry.get("id"), None


def selection_from_manifest(
    catalog: Catalog,
    manifest: dict,
    gantry_corners: str | None = None,
    z_positions: str | None = None,
    level_points: str | None = None,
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
):
    version = manifest.get("schema_version")
    if version != MANIFEST_SCHEMA_VERSION:
        raise ConfigError(
            f"manifest schema_version {version!r} is not supported by this generator "
            f"(expected {MANIFEST_SCHEMA_VERSION}); regenerate the bundle from the form or CLI"
        )
    selection = manifest.get("selection")
    if not isinstance(selection, dict):
        raise ConfigError("manifest has no selection block; regenerate the bundle")
    build = selection.get("build_area_mm") or {}
    overridden = bool(selection.get("build_overridden"))
    homing = selection.get("homing") or {}
    pins = selection.get("probe_pins") or {}
    offsets = selection.get("probe_offsets") or {}
    diag = selection.get("diag_pins") or {}
    switch = selection.get("z_endstop") or {}
    geometry = selection.get("geometry") or {}
    saved_defaults = selection.get("defaults") or {}
    machine = selection.get("machine") or {}
    components = selection.get("components") or {}
    motion = selection.get("motion_motors") or {}
    motor_x, rated_x = _motion_choice(motion, "x")
    motor_y, rated_y = _motion_choice(motion, "y")
    motor_z, rated_z = _motion_choice(motion, "z")
    power = selection.get("power") or {}
    bed_power = (power.get("bed") or {}).get("type")
    bed_watts = (power.get("bed") or {}).get("watts")
    hotend_watts = power.get("hotend_watts")
    psu_voltage = power.get("psu_voltage")
    mains = power.get("mains")
    enclosed = bool(power.get("enclosed"))
    chamber_temp = power.get("chamber_temp")
    xy_motor_mount = power.get("xy_motor_mount")
    bed_thermistor = selection.get("bed_thermistor") or components.get("bed_thermistor")
    can_adapter_id = selection.get("can_adapter") or components.get("can_adapter")
    xy_pulley = selection.get("xy_pulley")
    filament = selection.get("filament")
    frame = selection.get("frame") or {}
    probe = catalog.probes.get(selection.get("probe")) or {}
    return catalog.resolve(
        selection.get("printer"),
        selection.get("revision"),
        selection.get("bed_mm"),
        selection.get("board"),
        selection.get("variant"),
        selection.get("firmware"),
        selection.get("carriage"),
        selection.get("connection"),
        can_adapter_id,
        build.get("x") if overridden else None,
        build.get("y") if overridden else None,
        build.get("z") if overridden else None,
        selection.get("starters", True),
        selection.get("probe"),
        pins.get("sensor"),
        pins.get("control"),
        _manifest_override(offsets.get("x"), probe.get("x_offset")),
        _manifest_override(offsets.get("y"), probe.get("y_offset")),
        homing.get("xy") or "endstop",
        homing.get("z") or "probe",
        None if diag.get("x") in (None, "") or diag.get("x") in DIAG_PLACEHOLDS else diag["x"],
        None if diag.get("y") in (None, "") or diag.get("y") in DIAG_PLACEHOLDS else diag["y"],
        switch.get("x") or None,
        switch.get("y") or None,
        selection.get("bed_soak"),
        z_motors=selection.get("z_motors"),
        motor_x=motor_x,
        motor_y=motor_y,
        motor_z=motor_z,
        rated_x=rated_x,
        rated_y=rated_y,
        rated_z=rated_z,
        bed_power=bed_power,
        bed_watts=bed_watts,
        hotend_watts=hotend_watts,
        psu_voltage=psu_voltage,
        mains=mains,
        enclosed=enclosed,
        chamber_temp=chamber_temp,
        xy_motor_mount=xy_motor_mount,
        bed_thermistor=bed_thermistor,
        xy_pulley=xy_pulley,
        filament=filament,
        frame_outer_x=(
            frame_outer_x if frame_outer_x is not None else frame.get("outer_x")
        ),
        frame_outer_y=(
            frame_outer_y if frame_outer_y is not None else frame.get("outer_y")
        ),
        frame_outer_z=(
            frame_outer_z if frame_outer_z is not None else frame.get("outer_z")
        ),
        frame_inner_x=(
            frame_inner_x if frame_inner_x is not None else frame.get("inner_x")
        ),
        frame_inner_y=(
            frame_inner_y if frame_inner_y is not None else frame.get("inner_y")
        ),
        frame_inner_z=(
            frame_inner_z if frame_inner_z is not None else frame.get("inner_z")
        ),
        frame_rail_x=(
            frame_rail_x if frame_rail_x is not None else frame.get("rail_x")
        ),
        frame_rail_y=(
            frame_rail_y if frame_rail_y is not None else frame.get("rail_y")
        ),
        frame_gantry_x=(
            frame_gantry_x if frame_gantry_x is not None else frame.get("gantry_x")
        ),
        frame_gantry_y=(
            frame_gantry_y if frame_gantry_y is not None else frame.get("gantry_y")
        ),
        frame_extrusion_width=(
            frame_extrusion_width
            if frame_extrusion_width is not None
            else frame.get("extrusion_width")
        ),
        frame_margin=(
            frame_margin if frame_margin is not None else frame.get("margin")
        ),
        xy_drive=selection.get("xy_drive"),
        gantry_style=selection.get("gantry_style") or {
            "quad_gantry_level": "flying_gantry",
            "z_tilt": "fixed_gantry",
        }.get(selection.get("leveling")),
        leveling=selection.get("leveling"),
        bed_mesh=selection.get("bed_mesh", True),
        gantry_corners=gantry_corners or (
            ";".join(geometry["gantry_corners"])
            if geometry.get("gantry_corners") else None
        ),
        z_positions=z_positions or (
            ";".join(geometry["z_positions"])
            if geometry.get("z_positions") else None
        ),
        level_points=level_points or (
            ";".join(geometry["points"])
            if geometry.get("points") else None
        ),
        z_rotation_distance=saved_defaults.get("z_rotation_distance"),
        z_gear_ratio=saved_defaults.get("z_gear_ratio"),
        max_velocity=saved_defaults.get("max_velocity"),
        max_accel=saved_defaults.get("max_accel"),
        max_z_velocity=saved_defaults.get("max_z_velocity"),
        max_z_accel=saved_defaults.get("max_z_accel"),
        square_corner_velocity=saved_defaults.get("square_corner_velocity"),
    )


def matrix_selections(catalog: Catalog):
    for printer_id, printer in catalog.printers.items():
        drives = [entry["id"] for entry in printer.get("xy_drives", [{"id": "ab"}])]
        styles = printer.get("gantry_styles") or [{
            "id": printer.get("gantry_style", "flying_gantry"),
            "z_motor_options": printer.get("z_motor_options", [printer["z_motors"]]),
        }]
        for style in styles:
            z_options = [int(v) for v in style.get("z_motor_options", [printer["z_motors"]])]
            for revision in printer["revisions"]:
                for bed in printer["sizes"]:
                    for board_id in catalog.boards:
                        board = catalog.boards[board_id]
                        for firmware in board["firmware_options"]:
                            for carriage in ("none", "tool-lite"):
                                for drive in drives:
                                    if drive == "awd" and "x1" not in board["pins"]:
                                        continue
                                    for z_count in z_options:
                                        yield (
                                            printer_id,
                                            revision["id"],
                                            bed,
                                            board_id,
                                            board["variants"][0]["id"],
                                            firmware["id"],
                                            carriage,
                                            None,
                                            None,
                                            z_count,
                                            drive,
                                            style["id"],
                                        )


def rejected_with_manifest(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[str]:
    ignored = []
    for dest, flag in SELECTION_FLAGS:
        if getattr(args, dest) != parser.get_default(dest):
            ignored.append(flag)
    return ignored


SELECTION_FLAGS = (
    ("printer", "--printer"),
    ("gantry_style", "--gantry-style"),
    ("bed", "--bed"),
    ("board", "--board"),
    ("variant", "--variant"),
    ("firmware", "--firmware"),
    ("carriage", "--carriage"),
    ("connection", "--connection"),
    ("can_adapter", "--can-adapter"),
    ("build_x", "--build-x"),
    ("build_y", "--build-y"),
    ("build_z", "--build-z"),
    ("no_starters", "--no-starters"),
    ("probe", "--probe"),
    ("probe_pin", "--probe-pin"),
    ("probe_control_pin", "--probe-control-pin"),
    ("probe_x_offset", "--probe-x-offset"),
    ("probe_y_offset", "--probe-y-offset"),
    ("xy_homing", "--xy-homing"),
    ("z_homing", "--z-homing"),
    ("xy_diag_x", "--xy-diag-x"),
    ("xy_diag_y", "--xy-diag-y"),
    ("z_endstop_x", "--z-endstop-x"),
    ("z_endstop_y", "--z-endstop-y"),
    ("bed_soak", "--bed-soak"),
    ("z_motors", "--z-motors"),
    ("xy_drive", "--xy-drive"),
    ("leveling", "--leveling"),
    ("bed_mesh", "--bed-mesh"),
    ("gantry_corners", "--gantry-corners"),
    ("z_positions", "--z-positions"),
    ("level_points", "--level-points"),
    ("z_rotation_distance", "--z-rotation-distance"),
    ("z_gear_ratio", "--z-gear-ratio"),
    ("max_velocity", "--max-velocity"),
    ("max_accel", "--max-accel"),
    ("max_z_velocity", "--max-z-velocity"),
    ("max_z_accel", "--max-z-accel"),
    ("square_corner_velocity", "--square-corner-velocity"),
    ("x_motor", "--x-motor"),
    ("y_motor", "--y-motor"),
    ("z_motor", "--z-motor"),
    ("x_rated_current", "--x-rated-current"),
    ("y_rated_current", "--y-rated-current"),
    ("z_rated_current", "--z-rated-current"),
    ("bed_power", "--bed-power"),
    ("bed_watts", "--bed-watts"),
    ("hotend_watts", "--hotend-watts"),
    ("psu_voltage", "--psu-voltage"),
    ("mains", "--mains"),
    ("enclosed", "--enclosed"),
    ("chamber_temp", "--chamber-temp"),
    ("xy_motor_mount", "--xy-motor-mount"),
    ("bed_thermistor", "--bed-thermistor"),
    ("xy_pulley", "--xy-pulley"),
    ("filament", "--filament"),
    ("frame_outer_x", "--frame-outer-x"),
    ("frame_outer_y", "--frame-outer-y"),
    ("frame_outer_z", "--frame-outer-z"),
    ("frame_inner_x", "--frame-inner-x"),
    ("frame_inner_y", "--frame-inner-y"),
    ("frame_inner_z", "--frame-inner-z"),
    ("frame_rail_x", "--frame-rail-x"),
    ("frame_rail_y", "--frame-rail-y"),
    ("frame_gantry_x", "--frame-gantry-x"),
    ("frame_gantry_y", "--frame-gantry-y"),
    ("frame_extrusion_width", "--frame-extrusion-width"),
    ("frame_margin", "--frame-margin"),
)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    catalog = Catalog()
    generated_on = date.today().isoformat()

    try:
        if args.list:
            show_catalog(catalog)
            return 0

        if args.matrix and args.from_manifest:
            raise ConfigError(
                "--matrix and --from-manifest cannot be combined"
            )
        if args.matrix and args.import_config:
            raise ConfigError(
                "--matrix and --import-config cannot be combined"
            )

        if args.matrix:
            out_dir = Path(args.out)
            failures = 0
            for selection_args in matrix_selections(catalog):
                try:
                    if len(selection_args) > 9:
                        selection = catalog.resolve(
                            *selection_args[:9],
                            z_motors=selection_args[9],
                            xy_drive=selection_args[10],
                            gantry_style=selection_args[11] if len(selection_args) > 11 else None,
                        )
                    else:
                        selection = catalog.resolve(*selection_args)
                    write_bundle(
                        selection,
                        out_dir / selection.slug,
                        generated_on,
                    )
                except ConfigError as exc:
                    failures += 1
                    print(f"REJECTED {selection_args[0]}/{selection_args[3]}/{selection_args[2]}: {exc}", file=sys.stderr)
            if failures:
                print(f"{failures} matrix combinations rejected", file=sys.stderr)
                return 1
            print(f"Matrix bundles written to {out_dir}")
            return 0

        if args.from_manifest:
            selection = selection_from_manifest(catalog, read_manifest(Path(args.from_manifest)))
            ignored = rejected_with_manifest(args, parser)
            if ignored:
                print(
                    "Ignoring flags with --from-manifest: "
                    + ", ".join(sorted(ignored)),
                    file=sys.stderr,
                )
        elif args.import_config:
            raise ConfigError("--import-config not yet implemented")
        else:
            selection = resolve_args(catalog, args)

        report = validate_config(
            render_printer_cfg(selection, generated_on)
            + "\n"
            + render_macros_cfg(selection, generated_on),
            selection,
        )
        out_dir = Path(args.out)
        manifest = write_bundle(selection, out_dir, generated_on)

        print(f"Wrote bundle for {selection.name}")
        print(f"  output: {out_dir}")
        print(f"  errors: {len(report.errors)}  warnings: {len(report.warnings)}")
        if report.required_input:
            print("  user input still required: " + ", ".join(report.required_input))
        if report.errors:
            for error in report.errors:
                print(f"  ERROR: {error}", file=sys.stderr)
            return 1
        if args.strict and report.required_input:
            print("  STRICT: unresolved placeholders remain", file=sys.stderr)
            return 1
        if report.warnings:
            for warning in report.warnings:
                print(f"  warning: {warning}")
        return 0

    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        if args.explain:
            print(json.dumps(exc.as_dict(), indent=2, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
