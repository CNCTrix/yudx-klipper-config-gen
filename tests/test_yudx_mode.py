"""Tests for YUDX mode: machine-only config generation."""

import json
import tempfile
import unittest
from pathlib import Path

from generate import selection_from_manifest, write_bundle
from yudxcfg.model import Catalog, ConfigError
from yudxcfg.render import (
    render_firmware_md,
    render_frame_fit_md,
    render_macros_cfg,
    render_printer_cfg,
    render_wiring_md,
)
from yudxcfg.validate import validate_config


class YudxModeTests(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog()

    def select(self, **kwargs):
        defaults = {
            "printer_id": "yudx_corexy",
            "revision_id": None,
            "gantry_style": None,
            "bed": "300",
            "board_id": "octopus_v1_1",
            "variant_id": None,
            "firmware_id": None,
        }
        defaults.update(kwargs)
        return self.catalog.resolve(**defaults)

    def test_yudx_corexy_resolves(self):
        sel = self.select()
        self.assertEqual(sel.kinematics, "corexy")
        self.assertEqual(sel.printer["id"], "yudx_corexy")
        self.assertEqual(sel.board["id"], "octopus_v1_1")
        self.assertEqual(sel.carriage, "none")

    def test_yudx_monolith_resolves(self):
        sel = self.select(printer_id="yudx_monolith")
        self.assertEqual(sel.kinematics, "monolith")
        self.assertEqual(sel.printer["id"], "yudx_monolith")

    def test_yudx_tool_lite_carriage(self):
        sel = self.select(carriage="tool-lite")
        self.assertEqual(sel.carriage, "tool-lite")

    def test_yudx_renders_no_extruder(self):
        sel = self.select()
        cfg = render_printer_cfg(sel)
        self.assertNotIn("[extruder]", cfg)
        self.assertIn("[mcu]", cfg)
        self.assertIn("[printer]", cfg)
        self.assertIn("[heater_bed]", cfg)
        self.assertIn("kinematics: corexy", cfg)

    def test_yudx_monolith_kinematics(self):
        sel = self.select(printer_id="yudx_monolith")
        cfg = render_printer_cfg(sel)
        self.assertIn("kinematics: corexy", cfg)
        self.assertNotIn("kinematics: monolith", cfg)

    def test_yudx_validates(self):
        sel = self.select()
        cfg = render_printer_cfg(sel)
        macros = render_macros_cfg(sel)
        report = validate_config(cfg + ("\n" + macros if macros else ""), sel)
        self.assertTrue(report.ok, report.errors)

    def test_yudx_invalid_printer_rejected(self):
        with self.assertRaises(ConfigError):
            self.catalog.resolve(
                "not_a_printer", None, "300", "octopus_v1_1", None, None, "none"
            )

    def test_yudx_invalid_carriages_rejected(self):
        with self.assertRaises(ConfigError):
            self.catalog.resolve(
                "yudx_corexy", None, "300", "octopus_v1_1", None, None, "bad-carriage"
            )

    def test_yudx_manifest_has_yudx_flags(self):
        sel = self.select(carriage="tool-lite")
        cfg = render_printer_cfg(sel)
        macros = render_macros_cfg(sel)
        report = validate_config(cfg + ("\n" + macros if macros else ""), sel)
        manifest = {
            "selection": {
                "carriage": sel.carriage,
                "kinematics": sel.kinematics,
            }
        }
        self.assertEqual(manifest["selection"]["carriage"], "tool-lite")
        self.assertEqual(manifest["selection"]["kinematics"], "corexy")

    def test_machine_only_has_no_extruder_or_part_fans(self):
        sel = self.select()
        cfg = render_printer_cfg(sel)
        self.assertNotIn("[extruder]", cfg)
        self.assertNotIn("[heater_fan hotend_fan]", cfg)
        self.assertNotIn("[fan]", cfg)
        self.assertIn("[heater_fan controller_fan]", cfg)

    def test_no_starters_omits_macros(self):
        sel = self.select(starters=False)
        self.assertFalse(sel.starters)
        self.assertEqual(render_macros_cfg(sel), "")
        self.assertNotIn("[include essential_macros.cfg]", render_printer_cfg(sel))

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_bundle(sel, out, "2026-01-01")
            self.assertFalse((out / "essential_macros.cfg").exists())
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertFalse(manifest["selection"]["starters"])

    def test_tool_lite_is_can_only(self):
        sel = self.select(carriage="tool-lite")
        self.assertEqual(sel.connection, "can")
        with self.assertRaises(ConfigError) as caught:
            self.select(carriage="tool-lite", connection="usb")
        self.assertEqual(caught.exception.reason, "toolhead-connection")

    def test_connection_and_adapter_require_tool_lite(self):
        with self.assertRaises(ConfigError) as caught:
            self.select(connection="can")
        self.assertEqual(caught.exception.reason, "connection-without-toolhead")
        with self.assertRaises(ConfigError) as caught:
            self.select(can_adapter_id="btt_u2c_v2_1")
        self.assertEqual(caught.exception.reason, "can-adapter-connection")

    def test_unknown_can_adapter_rejected(self):
        with self.assertRaises(ConfigError) as caught:
            self.select(carriage="tool-lite", can_adapter_id="not_an_adapter")
        self.assertEqual(caught.exception.reason, "can-adapter")

    def test_tool_lite_adapter_resolved_and_warned(self):
        sel = self.select(carriage="tool-lite", can_adapter_id="btt_u2c_v2_1")
        self.assertEqual(sel.can_adapter["id"], "btt_u2c_v2_1")
        self.assertFalse(
            any("USB-to-CAN adapter" in warning for warning in sel.compat_warnings)
        )
        cfg = render_printer_cfg(sel)
        self.assertIn("CAN adapter:", cfg)
        self.assertIn("CAN", render_firmware_md(sel))
        wiring = render_wiring_md(sel)
        self.assertIn("Carriage and CAN", wiring)
        self.assertNotIn("Hotend fan", wiring)

        missing = self.select(carriage="tool-lite", board_id="spider")
        self.assertTrue(
            any("no native CAN bus" in warning for warning in missing.compat_warnings)
        )

    def test_custom_bed_geometry_and_validation(self):
        sel = self.select(bed="320")
        self.assertTrue(sel.custom_bed)
        self.assertEqual(sel.bed, "320")
        self.assertEqual(float(sel.build_x), 320.0)
        self.assertEqual(float(sel.geometry["x_max"]), 320.0)
        self.assertTrue(any("Custom bed 320mm" in w for w in sel.build_warnings))
        cfg = render_printer_cfg(sel)
        macros = render_macros_cfg(sel)
        report = validate_config(cfg + ("\n" + macros if macros else ""), sel)
        self.assertTrue(report.ok, report.errors)

    def test_non_numeric_custom_bed_rejected(self):
        with self.assertRaises(ConfigError):
            self.select(bed="not-a-number")

    def test_build_overrides_rebuild_geometry(self):
        sel = self.select(build_x="280", build_y="290", build_z="310")
        self.assertTrue(sel.build_overridden)
        self.assertEqual(float(sel.build_x), 280.0)
        self.assertEqual(float(sel.build_y), 290.0)
        self.assertEqual(float(sel.build_z), 310.0)
        self.assertTrue(any("derived" in w for w in sel.build_warnings))
        cfg = render_printer_cfg(sel)
        macros = render_macros_cfg(sel)
        report = validate_config(cfg + ("\n" + macros if macros else ""), sel)
        self.assertTrue(report.ok, report.errors)

    def test_z_motor_option_rejected(self):
        with self.assertRaises(ConfigError) as caught:
            self.select(z_motors=3)
        self.assertEqual(caught.exception.reason, "z-motor-option")

    def test_motion_motor_custom_and_rating_warning(self):
        sel = self.select(rated_x="0.5")
        self.assertEqual(sel.motion_motors["x"]["id"], "custom_x")
        self.assertEqual(sel.motion_motors["x"]["rated_current"], "0.5")
        self.assertTrue(
            any("run_current 0.8 A" in warning for warning in sel.compat_warnings)
        )
        with self.assertRaises(ConfigError) as caught:
            self.select(motor_x="not_a_motor")
        self.assertEqual(caught.exception.reason, "motion-motor")

    def test_frame_fit_absent_without_measurements(self):
        sel = self.select()
        self.assertIsNone(sel.frame_fit)
        self.assertEqual(render_frame_fit_md(sel), "")

    def test_frame_fit_measured_pass_and_fail(self):
        good = self.select(
            frame_inner_x="450",
            frame_inner_y="450",
            frame_inner_z="450",
            frame_rail_x="400",
            frame_rail_y="400",
        )
        self.assertIsNotNone(good.frame_fit)
        self.assertTrue(all(check["ok"] for check in good.frame_fit["checks"]))
        report = render_frame_fit_md(good, "2026-01-01")
        self.assertIn("Frame clear opening X", report)
        self.assertIn("PASS", report)
        self.assertNotIn("Toolhead width", report)

        tight = self.select(frame_inner_x="250", frame_extrusion_width="20")
        self.assertIsNotNone(tight.frame_fit)
        self.assertTrue(
            any(not check["ok"] for check in tight.frame_fit["checks"])
        )
        self.assertIn("**CHECK**", render_frame_fit_md(tight))

    def test_frame_fit_derives_inner_from_outer(self):
        sel = self.select(
            frame_outer_x="460",
            frame_outer_y="460",
            frame_outer_z="460",
            frame_extrusion_width="20",
        )
        self.assertIsNotNone(sel.frame_fit)
        self.assertAlmostEqual(sel.frame_fit["inner_mm"]["x"], 420.0)
        self.assertAlmostEqual(sel.frame_fit["inner_mm"]["y"], 420.0)
        self.assertAlmostEqual(sel.frame_fit["inner_mm"]["z"], 420.0)

    def test_bundle_writes_and_removes_frame_fit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            measured = self.select(frame_inner_x="450", frame_inner_y="450")
            write_bundle(measured, out, "2026-01-01")
            self.assertTrue((out / "FRAME_FIT.md").exists())
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["selection"]["can_adapter"], None)
            self.assertEqual(
                manifest["selection"]["motion_motors"]["x"]["id"],
                "nema17_1_5",
            )
            restored = selection_from_manifest(self.catalog, manifest)
            self.assertEqual(restored.bed, measured.bed)

            plain = self.select()
            write_bundle(plain, out, "2026-01-01")
            self.assertFalse((out / "FRAME_FIT.md").exists())

    def test_board_catalog_matches_reference_and_keeps_spider_v2_2(self):
        reference = json.loads(
            (Path(__file__).resolve().parent.parent / "data" / "boards.json").read_text(
                encoding="utf-8"
            )
        )["boards"]
        ids = {board["id"] for board in reference}
        for expected in (
            "octopus_v1_1", "octopus_pro_v1_0", "octopus_pro_v1_1",
            "leviathan_v1_2", "manta_m8p_v1_0", "manta_m8p_v1_1",
            "manta_m8p_v2_0", "kraken", "spider", "spider_king",
            "octopus_max_ez", "monster8_v1_0", "mellow_super8_hv",
            "mellow_flyboard_407zg", "mellow_super8", "mellow_super8_pro",
            "spider_v3_0", "monster8_v2_0", "spider_v2_2",
        ):
            self.assertIn(expected, self.catalog.boards)
        for board in reference:
            self.assertTrue(board["variants"], board["id"])
            self.assertTrue(board["firmware_options"], board["id"])

    def test_printer_options_have_drives_z_motors_and_leveling(self):
        corexy = self.catalog.printers["yudx_corexy"]
        monolith = self.catalog.printers["yudx_monolith"]
        self.assertEqual({d["id"] for d in corexy["xy_drives"]}, {"ab", "awd"})
        self.assertEqual({d["id"] for d in monolith["xy_drives"]}, {"ab", "awd"})
        self.assertEqual(corexy["z_motor_options"], [4])
        self.assertEqual(monolith["z_motor_options"], [4, 3, 2])
        self.assertEqual(corexy["leveling"], "quad_gantry_level")
        self.assertEqual(monolith["leveling"], "z_tilt")
        for printer in (corexy, monolith):
            styles = {style["id"]: style for style in printer["gantry_styles"]}
            self.assertEqual(set(styles), {"flying_gantry", "fixed_gantry"})
            self.assertEqual(styles["flying_gantry"]["leveling"], "quad_gantry_level")
            self.assertEqual(styles["flying_gantry"]["z_motor_options"], [4])
            self.assertEqual(styles["fixed_gantry"]["leveling"], "z_tilt")
            self.assertEqual(styles["fixed_gantry"]["z_motor_options"], [4, 3, 2])

    def test_awd_uses_generic_cartesian_with_four_xy_steppers(self):
        sel = self.select(board_id="mellow_flyboard_407zg", xy_drive="awd")
        cfg = render_printer_cfg(sel)
        self.assertIn("kinematics: generic_cartesian", cfg)
        for stepper in ("a0", "a1", "b0", "b1"):
            self.assertIn(f"[stepper {stepper}]", cfg)
            self.assertIn(f"[tmc2209 stepper {stepper}]", cfg)
        self.assertIn("carriages: carriage_x-carriage_y", cfg)
        self.assertIn("carriages: carriage_x+carriage_y", cfg)
        self.assertNotIn("[stepper_x]", cfg)
        for axis in ("x", "y", "z"):
            self.assertIn(f"[carriage carriage_{axis}]", cfg)
        self.assertIn("[quad_gantry_level]", cfg)
        report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
        self.assertTrue(report.ok, report.errors)

    def test_awd_on_eight_driver_board_reuses_e_sockets_and_warns(self):
        sel = self.select(xy_drive="awd")
        cfg = render_printer_cfg(sel)
        self.assertIn("[stepper a1]", cfg)
        self.assertIn("[stepper b1]", cfg)
        self.assertNotIn("[extruder]", cfg)
        self.assertTrue(any("E sockets" in w for w in sel.compat_warnings))
        report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
        self.assertTrue(report.ok, report.errors)

    def test_awd_rejects_missing_slots_and_sensorless_homing(self):
        with self.assertRaises(ConfigError) as caught:
            self.select(board_id="leviathan_v1_2", xy_drive="awd")
        self.assertEqual(caught.exception.reason, "awd-slots")
        with self.assertRaises(ConfigError) as caught:
            self.select(xy_drive="awd", xy_homing="sensorless")
        self.assertEqual(caught.exception.reason, "awd-endstops")

    def test_monolith_uses_z_tilt_and_two_three_or_four_z_motors(self):
        for count in (2, 3, 4):
            sel = self.select(printer_id="yudx_monolith", z_motors=count)
            cfg = render_printer_cfg(sel)
            macros = render_macros_cfg(sel)
            self.assertIn("[z_tilt]", cfg)
            self.assertNotIn("[quad_gantry_level]", cfg)
            self.assertIn("Z_TILT_ADJUST", macros)
            self.assertIn(f"[stepper_z{count - 1}]", cfg)
            self.assertNotIn(f"[stepper_z{count}]", cfg)
            report = validate_config(cfg + "\n" + macros, sel)
            self.assertTrue(report.ok, (count, report.errors))
            positions = sel.geometry["z_positions"]
            points = sel.geometry["points"]
            self.assertEqual(len(positions), count)
            self.assertEqual(len(points), count)
        two = self.select(printer_id="yudx_monolith", z_motors=2)
        self.assertIn("-66,150", render_printer_cfg(two))
        self.assertIn("366,150", render_printer_cfg(two))

    def test_monolith_custom_bed_derives_z_tilt_geometry(self):
        sel = self.select(printer_id="yudx_monolith", bed="320", z_motors=2)
        cfg = render_printer_cfg(sel)
        report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
        self.assertTrue(report.ok, report.errors)
        self.assertIn("[z_tilt]", cfg)
        self.assertEqual(len(sel.geometry["z_positions"]), 2)

    def test_leveling_method_must_match_gantry_style(self):
        with self.assertRaises(ConfigError) as caught:
            self.select(leveling="z_tilt")
        self.assertEqual(caught.exception.reason, "leveling")
        with self.assertRaises(ConfigError) as caught:
            self.select(printer_id="yudx_monolith", leveling="quad_gantry_level")
        self.assertEqual(caught.exception.reason, "leveling")
        with self.assertRaises(ConfigError) as caught:
            self.select(gantry_style="fixed_gantry", leveling="quad_gantry_level")
        self.assertEqual(caught.exception.reason, "leveling")
        mono = self.select(printer_id="yudx_monolith", leveling="z_tilt")
        self.assertEqual(mono.leveling_method, "z_tilt")
        fixed = self.select(gantry_style="fixed_gantry")
        self.assertEqual(fixed.leveling_method, "z_tilt")
        flying = self.select(printer_id="yudx_monolith", gantry_style="flying_gantry")
        self.assertEqual(flying.leveling_method, "quad_gantry_level")

    def test_gantry_style_selects_leveling_z_motors_and_defaults(self):
        for count in (4, 3, 2):
            sel = self.select(gantry_style="fixed_gantry", z_motors=count)
            self.assertEqual(sel.gantry_style["id"], "fixed_gantry")
            self.assertEqual(sel.leveling_method, "z_tilt")
            self.assertEqual(sel.defaults["z_rotation_distance"], "8")
            self.assertIsNone(sel.defaults["z_gear_ratio"])
            cfg = render_printer_cfg(sel)
            self.assertIn("[z_tilt]", cfg)
            self.assertNotIn("[quad_gantry_level]", cfg)
            self.assertEqual(len(sel.geometry["z_positions"]), count)
            report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
            self.assertTrue(report.ok, (count, report.errors))
        with self.assertRaises(ConfigError) as caught:
            self.select(gantry_style="fixed_gantry", z_motors=5)
        self.assertEqual(caught.exception.reason, "z-motor-option")

        flying = self.select(printer_id="yudx_monolith", gantry_style="flying_gantry")
        self.assertEqual(flying.gantry_style["id"], "flying_gantry")
        self.assertEqual(flying.leveling_method, "quad_gantry_level")
        self.assertEqual(flying.z_motors, 4)
        self.assertEqual(flying.defaults["z_rotation_distance"], "40")
        self.assertEqual(flying.defaults["z_gear_ratio"], "80:16")
        cfg = render_printer_cfg(flying)
        self.assertIn("[quad_gantry_level]", cfg)
        self.assertNotIn("[z_tilt]", cfg)
        report = validate_config(cfg + "\n" + render_macros_cfg(flying), flying)
        self.assertTrue(report.ok, report.errors)
        with self.assertRaises(ConfigError) as caught:
            self.select(
                printer_id="yudx_monolith", gantry_style="flying_gantry", z_motors=3
            )
        self.assertEqual(caught.exception.reason, "z-motor-option")
        with self.assertRaises(ConfigError) as caught:
            self.select(gantry_style="not-a-style")
        self.assertEqual(caught.exception.reason, "gantry-style")

    def test_stock_yudx_omron_probe_option(self):
        sel = self.select(probe_id="yudx_omron")
        self.assertEqual(sel.probe["id"], "yudx_omron")
        self.assertTrue(sel.probe["virtual_endstop"])
        cfg = render_printer_cfg(sel)
        self.assertIn("[probe]", cfg)
        self.assertIn("pin: ^PB7", cfg)
        self.assertIn("x_offset: 3.0", cfg)
        self.assertIn("y_offset: 12.0", cfg)
        self.assertIn("endstop_pin: probe:z_virtual_endstop", cfg)
        self.assertIn("stock YUDX Omron D2F-01 probe".lower(), cfg.lower())
        self.assertIn("never home Z", cfg)
        report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
        self.assertTrue(report.ok, report.errors)
        with tempfile.TemporaryDirectory() as tmp:
            manifest = write_bundle(sel, Path(tmp), "2026-01-01")
        self.assertEqual(manifest["selection"]["probe"], "yudx_omron")
        restored = selection_from_manifest(self.catalog, manifest)
        self.assertEqual(restored.probe["id"], "yudx_omron")
        self.assertIn("pin: ^PB7", render_printer_cfg(restored))
        tool_lite = self.select(probe_id="yudx_omron", carriage="tool-lite")
        tool_cfg = render_printer_cfg(tool_lite)
        self.assertIn("toolhead (Tool-Lite) board", tool_cfg)
        self.assertTrue(
            validate_config(
                tool_cfg + "\n" + render_macros_cfg(tool_lite), tool_lite
            ).ok
        )

    def test_bed_mesh_toggle(self):
        off = self.select(bed_mesh=False)
        cfg = render_printer_cfg(off)
        macros = render_macros_cfg(off)
        self.assertNotIn("\n[bed_mesh]", macros)
        self.assertNotIn("BED_MESH_CALIBRATE", macros)
        self.assertIn("bed mesh is disabled", macros)
        self.assertIn("# Bed mesh: off", cfg)
        report = validate_config(cfg + "\n" + macros, off)
        self.assertTrue(report.ok, report.errors)
        on = self.select(bed_mesh=True)
        self.assertIn("BED_MESH_CALIBRATE", render_macros_cfg(on))
        self.assertIn("# Bed mesh: on", render_printer_cfg(on))

    def test_variants_and_firmware_options_resolve(self):
        spider = self.select(board_id="spider", variant_id="v2_2")
        self.assertEqual(spider.variant["id"], "v2_2")
        self.assertEqual(spider.firmware["id"], spider.variant["firmware"])
        self.assertEqual(spider.pins["bed"]["sensor_pin"], "PB0")
        v11 = self.select(board_id="spider", variant_id="v1_1", firmware_id="f446_12mhz")
        self.assertEqual(v11.variant["id"], "v1_1")
        self.assertEqual(v11.firmware["id"], "f446_12mhz")
        pro = self.select(board_id="octopus_pro_v1_0", firmware_id="h723_25mhz")
        self.assertEqual(pro.firmware["mcu"], "STM32H723")
        old = self.select(board_id="spider_v2_2")
        self.assertEqual(old.board["id"], "spider_v2_2")
        self.assertEqual(old.pins["bed"]["sensor_pin"], "PB0")
        with self.assertRaises(ConfigError) as caught:
            self.select(board_id="spider", firmware_id="not_a_firmware")
        self.assertEqual(caught.exception.reason, "unknown-firmware")

    def test_hv_48v_uses_board_hv_driver_data(self):
        sel = self.select(
            board_id="spider", variant_id="v2_2", psu_voltage="48"
        )
        cfg = render_printer_cfg(sel)
        self.assertIn("[tmc5160 stepper_x]", cfg)
        self.assertIn("sense_resistor: 0.075", cfg)
        self.assertIn("[tmc2209 stepper_z]", cfg)
        report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
        self.assertTrue(report.ok, report.errors)
        with self.assertRaises(ConfigError) as caught:
            self.select(board_id="spider", variant_id="v1_1", psu_voltage="48")
        self.assertEqual(caught.exception.reason, "psu-voltage")
        with self.assertRaises(ConfigError) as caught:
            self.select(board_id="octopus_v1_1", psu_voltage="48")
        self.assertEqual(caught.exception.reason, "psu-voltage")

    def test_geometry_and_motion_overrides_roundtrip(self):
        sel = self.select(
            gantry_corners="-50,-10;350,360",
            level_points="50,25;50,275;250,275;250,25",
            z_rotation_distance="4",
            z_gear_ratio="80:16",
            max_velocity="300",
            max_accel="4000",
            square_corner_velocity="8.0",
            xy_drive="awd",
            board_id="mellow_flyboard_407zg",
            bed_mesh=True,
        )
        cfg = render_printer_cfg(sel)
        self.assertIn("-50,-10", cfg)
        self.assertIn("max_velocity: 300", cfg)
        self.assertIn("rotation_distance: 4", cfg)
        self.assertIn("gear_ratio: 80:16", cfg)
        report = validate_config(cfg + "\n" + render_macros_cfg(sel), sel)
        self.assertTrue(report.ok, report.errors)
        with tempfile.TemporaryDirectory() as tmp:
            manifest = write_bundle(sel, Path(tmp), "2026-01-01")
        self.assertEqual(manifest["selection"]["xy_drive"], "awd")
        self.assertEqual(manifest["selection"]["gantry_style"], "flying_gantry")
        self.assertEqual(manifest["selection"]["leveling"], "quad_gantry_level")
        self.assertTrue(manifest["selection"]["bed_mesh"])
        restored = selection_from_manifest(self.catalog, manifest)
        self.assertEqual(restored.xy_drive, "awd")
        self.assertEqual(restored.leveling_method, "quad_gantry_level")
        self.assertEqual(restored.defaults["max_velocity"], "300")
        self.assertIn("-50,-10", render_printer_cfg(restored))
        with self.assertRaises(ConfigError) as caught:
            self.select(gantry_corners="bad")
        self.assertEqual(caught.exception.reason, "geometry")

    def test_tool_lite_manifest_roundtrip(self):
        sel = self.select(
            carriage="tool-lite",
            can_adapter_id="btt_u2c_v2_1",
            bed="320",
            xy_pulley="16",
            rated_z="1.2",
        )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_bundle(sel, out, "2026-01-01")
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["selection"]["can_adapter"], "btt_u2c_v2_1")
            self.assertEqual(manifest["assumptions"]["can_adapter"], "btt_u2c_v2_1")
            restored = selection_from_manifest(self.catalog, manifest)
            self.assertEqual(restored.carriage, "tool-lite")
            self.assertEqual(restored.connection, "can")
            self.assertEqual(restored.can_adapter["id"], "btt_u2c_v2_1")
            self.assertEqual(restored.bed, "320")
            self.assertEqual(restored.xy_pulley, "16")
            self.assertEqual(restored.motion_motors["z"]["id"], "custom_z")

    def test_gt15_xy_pulley_rotation_distance(self):
        sel = self.select(xy_pulley="gt15_27")
        self.assertIn("rotation_distance: 40.5", render_printer_cfg(sel))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_bundle(sel, out, "2026-01-01")
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["selection"]["xy_pulley"], "gt15_27")
            restored = selection_from_manifest(self.catalog, manifest)
            self.assertEqual(restored.xy_pulley, "gt15_27")

    def test_bed_output_limit_and_mosfet_warning(self):
        high = self.select(bed_watts="300")
        wiring = render_wiring_md(high)
        self.assertIn("240 W (10 A at 24 V)", wiring)
        self.assertIn("| Bed MOSFET | Required:", wiring)
        self.assertIn("external MOSFET or SSR rated for at least", wiring)

        low = self.select(bed_watts="200")
        self.assertIn("| Bed MOSFET | Not needed:", render_wiring_md(low))

        fly = self.select(board_id="mellow_flyboard_407zg", bed_watts="200")
        self.assertIn("144 W (6 A at 24 V)", render_wiring_md(fly))
        self.assertIn("| Bed MOSFET | Required:", render_wiring_md(fly))

        unrated = self.select(board_id="spider", bed_watts="300")
        self.assertIn("planning threshold", render_wiring_md(unrated))

    def test_power_budget_and_fusing(self):
        sel = self.select()
        wiring = render_wiring_md(sel)
        # 360 W bed + 7 motors (49 W) + 15 W fans + 20 W electronics = 444 W.
        self.assertIn("| **Total** | **444** | |", wiring)
        self.assertIn("| **600 W at 24 V (25.0 A)** |", wiring)
        self.assertIn("Use a 24 V supply rated for at least 600 W", wiring)
        self.assertIn("| Bed heater (DC) | 20 A | 12 AWG |", wiring)
        self.assertIn("| Mainboard branch | 10 A | 16 AWG |", wiring)
        self.assertIn("| 24 V PSU feed | 30 A | 10 AWG |", wiring)
        self.assertIn("| Mains inlet | 10 A |", wiring)
        self.assertNotIn("Hotend heaters |", wiring)
        self.assertIn("## Hotend heater boards (YUDX)", wiring)
        self.assertIn("getting-started-step-02-wire-the-boards.md", wiring)
        self.assertIn("wiring/README.md", wiring)

        firmware = render_firmware_md(sel)
        self.assertIn("Printer 24 V supply: 600 W or more", firmware)
        self.assertIn("Hotend heaters and heater boards: not in this budget", firmware)

        ac = self.select(bed_power="ac", bed_watts="500")
        ac_wiring = render_wiring_md(ac)
        self.assertIn("| Bed heater | 0 | on mains", ac_wiring)
        self.assertIn("| AC bed heater | 6 A |", ac_wiring)
        self.assertIn("SSR at least 25 A", ac_wiring)
        self.assertIn("Printer 24 V supply: 250 W or more", render_firmware_md(ac))

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_bundle(sel, out, "2026-01-01")
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("hotend_watts", manifest["selection"]["power"])


    def test_wiring_bom_follows_selections(self):
        wiring = render_wiring_md(self.select())
        self.assertIn("## Bill of materials", wiring)
        self.assertIn("| 1 | BigTreeTech Octopus V1.1 | MCU STM32F446;", wiring)
        self.assertIn("| Onboard drivers: TMC2209 (UART) |", wiring)
        self.assertIn("| 2 | Generic NEMA 17", wiring)
        self.assertIn("| X and Y |", wiring)
        self.assertIn("| 4 | Generic NEMA 17", wiring)
        self.assertIn("| 4 Z motors |", wiring)
        self.assertIn("| 1 | Inductive / proximity switch | Probe pin ~!PB7 |", wiring)
        self.assertIn("| 1 | Bed thermistor | Type not chosen |", wiring)
        self.assertIn("| 1 | Bed heater, 360 W | 24 V DC |", wiring)
        self.assertIn(
            "| 1 | External bed MOSFET or SSR | At least 20 A, 24 V load |", wiring
        )
        self.assertIn("| 1 | Thermal fuse for the bed |", wiring)
        self.assertIn(
            "| 1 | 24 V DC power supply | At least 600 W (25.0 A) |", wiring
        )
        self.assertIn("| 1 | Fuse, 20 A | 24 V bed heater |", wiring)
        self.assertIn("| 1 | Fuse, 10 A | Mainboard 24 V branch |", wiring)
        self.assertIn("| 1 | Fuse or breaker, 30 A | Main 24 V PSU feed |", wiring)
        self.assertIn("| 1 | Mains inlet fuse or breaker, 10 A |", wiring)
        self.assertIn("| 1 | 24 V distribution block or busbar |", wiring)
        self.assertNotIn("Mains distribution block", wiring)
        self.assertIn("| 2 | X/Y endstop switch or sensor | X PG6, Y PG9 |", wiring)
        self.assertIn("| 1 | 24 V controller fan | Pin PD12 |", wiring)
        self.assertIn("**Not in this bill of materials**", wiring)
        self.assertIn("writes one combined WIRING_AND_BOM.md", wiring)
        self.assertNotIn("Hotend fan", wiring)
        self.assertNotIn("| Hotend heater", wiring)

    def test_wiring_bom_pulley_thermistor_tool_lite(self):
        sel = self.select(
            carriage="tool-lite",
            can_adapter_id="btt_u2c_v2_1",
            xy_pulley="gt15_27",
            bed_thermistor="generic_3950",
        )
        wiring = render_wiring_md(sel)
        self.assertIn(
            "| 1 set | XY pulley set | 27T GT1.5, 40.5 mm per motor turn |", wiring
        )
        self.assertIn("| 1 | Bed thermistor (generic_3950) |", wiring)
        self.assertIn("| 1 | Mellow Fly Tool-Lite CAN board (RP2040) |", wiring)
        self.assertIn("| 2 | 120 ohm CAN terminator |", wiring)
        self.assertIn("| 1 | BigTreeTech U2C V2.1 |", wiring)
        self.assertIn("Mainboard has native CAN, so this adapter is optional", wiring)
        self.assertIn("| 1 | Fuse, 5 A | Tool-Lite 24 V branch |", wiring)
        self.assertIn(
            "| As needed | Wire, 18 AWG | Tool-Lite branch, 5 A fuse |", wiring
        )

    def test_wiring_awd_bom_pinout_and_connections(self):
        wiring = render_wiring_md(self.select(xy_drive="awd"))
        self.assertIn("| 4 | Generic NEMA 17", wiring)
        self.assertIn("| X: a0 and a1; Y: b0 and b1 |", wiring)
        self.assertIn("| X carriage endstop | PG6 | [carriage carriage_x] |", wiring)
        self.assertIn(
            "| Z carriage endstop | probe:z_virtual_endstop | [carriage carriage_z] |",
            wiring,
        )
        self.assertIn("| a0 (X) step | PF13 | [stepper a0] |", wiring)
        self.assertIn("| a0 (X) driver | PC4 | [tmc2209 stepper a0] |", wiring)
        self.assertIn("| a1 (X) | [stepper a1] | [tmc2209 stepper a1] |", wiring)
        self.assertIn("E socket on this board", wiring)
        self.assertIn("To [carriage carriage_x] and [carriage carriage_y]", wiring)
        self.assertNotIn("[stepper_x]", wiring)
        self.assertNotIn("[stepper_y]", wiring)

    def test_wiring_sensorless_pinout_and_bom(self):
        sel = self.select(
            xy_homing="sensorless",
            probe_id="sensorless",
            xy_diag_x="PA1",
            xy_diag_y="PA2",
        )
        wiring = render_wiring_md(sel)
        self.assertIn("| X DIAG (stall homing) | PA1 | [tmc2209 stepper_x] |", wiring)
        self.assertIn("| Y DIAG (stall homing) | PA2 | [tmc2209 stepper_y] |", wiring)
        self.assertNotIn("| X endstop |", wiring)
        self.assertNotIn("| Probe |", wiring)
        self.assertNotIn("X/Y endstop switch or sensor", wiring)
        self.assertIn("| 1 | Z endstop switch or sensor | Pin PG10 |", wiring)
        self.assertIn("No Z probe is fitted", wiring)

    def test_wiring_z_section_names_and_ac_bom(self):
        wiring = render_wiring_md(self.select(xy_homing="endstop", z_homing="endstop"))
        self.assertIn("| Z endstop | PG10 | [stepper_z] |", wiring)
        self.assertIn("| Z driver | PC6 | [tmc2209 stepper_z] |", wiring)
        self.assertNotIn("[stepper_z0]", wiring)
        self.assertIn("no Z endstop switch is wired", render_wiring_md(self.select()))

        ac = render_wiring_md(
            self.select(bed_power="ac", bed_watts="500", mains="eu_230_50")
        )
        self.assertIn("| 1 | Bed heater, 500 W | Mains AC, 230 V / 50 Hz |", ac)
        self.assertIn("| 1 | SSR for the AC bed | At least 25 A at 230 V", ac)
        self.assertNotIn("Bed power connector", ac)
        self.assertNotIn("External bed MOSFET", ac)

    def test_wiring_mains_inlet_fuse_covers_bed_and_supplies(self):
        wiring = render_wiring_md(
            self.select(
                board_id="mellow_super8_hv",
                psu_voltage="48",
                bed_power="ac",
                bed_watts="750",
                mains="na_120_60",
            )
        )
        # 250 W at 24 V and 200 W at 48 V draw about 4.4 A; the 750 W AC bed
        # adds 6.2 A. The inlet fuse covers the whole machine: 15 A, 14 AWG.
        self.assertIn("| 1 | 24 V DC power supply | At least 250 W (10.4 A) |", wiring)
        self.assertIn("| 1 | 48 V DC power supply | At least 200 W (4.2 A) |", wiring)
        self.assertIn("| 1 | Fuse or breaker, 10 A | AC bed mains branch |", wiring)
        self.assertIn(
            "| 1 | Fuse or breaker, 5 A | 24 V PSU mains input | 18 AWG wire "
            "minimum; from the mains distribution block |",
            wiring,
        )
        self.assertIn(
            "| 1 | Fuse or breaker, 5 A | 48 V PSU mains input | 18 AWG wire "
            "minimum; from the mains distribution block |",
            wiring,
        )
        self.assertIn(
            "| 1 | Mains inlet fuse or breaker, 15 A | 120 V / 60 Hz input | "
            "14 AWG wire minimum; whole machine, matched to the mains cable |",
            wiring,
        )
        self.assertIn(
            "| 1 | Mains distribution block or busbar (AC) | Rated at least 15 A "
            "at 120 V |",
            wiring,
        )
        self.assertIn("| AC bed heater | 10 A | 16 AWG |", wiring)
        self.assertIn("| 24 V PSU mains input | 5 A | 18 AWG |", wiring)
        self.assertIn("| 48 V PSU mains input | 5 A | 18 AWG |", wiring)
        self.assertIn("| Mains inlet | 15 A | 14 AWG |", wiring)
        self.assertIn("| Mains wire | 16 AWG minimum", wiring)
        self.assertIn("### Mains AC distribution", wiring)
        self.assertIn("| 24 V PSU | 250 W | 2.5 A | 5 A | 18 AWG |", wiring)
        self.assertIn("| 48 V PSU | 200 W | 2.0 A | 5 A | 18 AWG |", wiring)
        self.assertIn("| AC bed heater | 750 W | 6.2 A | 10 A | 16 AWG |", wiring)
        self.assertIn("| YUDX heater-board 24 V PSU (if fitted) |", wiring)
        self.assertIn(
            "Fused branches at the mains distribution block: 5 A on the 24 V PSU "
            "branch, 5 A on the 48 V PSU branch, 10 A on the AC bed branch.",
            wiring,
        )
        self.assertIn(
            "fit a 15 A inlet fuse or breaker and 14 AWG or larger mains wire to "
            "the block",
            wiring,
        )
        self.assertIn(
            "The AC bed adds 6.2 A. The whole machine draws about 11.8 A",
            wiring,
        )

        dc = render_wiring_md(self.select(bed_power="dc", bed_watts="360"))
        self.assertIn("| 1 | Mains inlet fuse or breaker, 10 A |", dc)
        self.assertNotIn("PSU mains input", dc)
        self.assertNotIn("Mains distribution block", dc)

        hv = render_wiring_md(
            self.select(board_id="mellow_super8_hv", psu_voltage="48")
        )
        self.assertIn("| 1 | Mains distribution block or busbar (AC) |", hv)
        self.assertIn("| 1 | Fuse or breaker, 5 A | 48 V PSU mains input |", hv)
        self.assertIn("48 V PSU |", hv)

    def test_wiring_hv_bom_lists_48v_rail(self):
        wiring = render_wiring_md(
            self.select(board_id="mellow_super8_hv", psu_voltage="48")
        )
        self.assertIn("TMC5160 on the 48 V input for x, y, z0", wiring)
        self.assertIn("Use a 48 V supply rated for at least 200 W (4.2 A)", wiring)
        self.assertIn("| 1 | 48 V DC power supply |", wiring)
        self.assertIn("| 1 | Fuse, 5 A | 48 V rail |", wiring)
        self.assertIn("| As needed | Wire, 18 AWG | 48 V rail, 5 A fuse |", wiring)


if __name__ == "__main__":
    unittest.main()
