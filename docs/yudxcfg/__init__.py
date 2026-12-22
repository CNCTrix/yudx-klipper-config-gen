"""YUDX Klipper Config Gen — machine config generator for YUDX toolchanger builds.

Generates a complete machine printer.cfg for YUDX CoreXY and Monolith printers.
The output is consumed by yudx-klipper's inspect_config.py -> convert_config.py ->
configure.py --from-config flow to add the toolchanger/ files.

YUDX is the default mode: every generated config is a machine-only config. The
extruder, hotend fan, part fans, and LEDs come from yudx-klipper's toolchanger/,
not from this generator.
"""

from .model import Catalog, ConfigError, Selection

__version__ = "1.0.0"

__all__ = ["Catalog", "ConfigError", "Selection", "__version__"]
