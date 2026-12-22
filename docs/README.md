# YUDX Klipper Config Gen

**[Open the setup wizard](https://cnctrix.github.io/yudx-klipper-config-gen/)** —
a five-step guided form that runs the real generator in your browser with Pyodide.
It works on iPhone, Android, Windows, Mac and Linux, needs no installation, keeps
every option available in Advanced mode, and works offline after the first visit.

The wizard covers:

1. Machine and size — YUDX CoreXY or Monolith, revision, bed preset 250/300/350 mm
   or custom numeric size, motors, enclosure and power
2. Mainboard — Octopus V1.1, Octopus Pro V1.0, Spider v2.2 or Manta M8P V1.1
3. Carriage and CAN — direct wiring or CAN-only Fly Tool-Lite with a USB-to-CAN adapter
4. Probe and homing — probe type, offsets, homing, start macros and download name
5. Review and download

The output is a machine-only config: the extruder, hotend fan, part fans and LEDs
come from your toolchanger's config generator, not from this one. The form
downloads `printer.cfg`, `essential_macros.cfg`, `FIRMWARE.md`, `VERIFY.md`,
`WIRING_AND_BOM.md`, `manifest.json`, and `FRAME_FIT.md` when frame measurements
are supplied.

See the [project README](https://github.com/CNCTrix/yudx-klipper-config-gen/blob/main/README.md)
for the command-line usage, supported boards, bundle contents and how to combine
the machine config with your toolchanger's configuration.
