"""Tests for YUDX mode: machine-only config generation."""

import unittest

from yudxcfg.model import Catalog, ConfigError
from yudxcfg.render import render_printer_cfg, render_macros_cfg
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


if __name__ == "__main__":
    unittest.main()
