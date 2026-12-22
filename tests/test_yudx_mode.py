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
        self.assertIn("kinematics: monolith", cfg)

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

        missing = self.select(carriage="tool-lite")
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


if __name__ == "__main__":
    unittest.main()
