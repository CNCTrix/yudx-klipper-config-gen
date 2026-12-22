# Verification - Commissioning Checklist

Generated: 2026-12-22 by config gen
Machine: YUDX CoreXY Original 300mm on BigTreeTech Octopus V1.1 (Default)

## Before powering on

- [ ] All pin assignments verified against board silkscreen
- [ ] All `REPLACE_WITH_*` placeholders replaced with real values
- [ ] Heater fuses installed and rated correctly
- [ ] Ground star point established (single ground reference)
- [ ] All heater and thermistor pairs verified with multimeter
- [ ] Emergency stop functional

## Initial power-up

1. Power on the host (Pi/CB/CM5) and verify it boots.
2. Start Klipper: `sudo systemctl start klipper`
3. Connect to Mainsail/Fluidd and verify the web interface loads.
4. In the Machine panel, verify all MCUs connect (no `Unable to connect` errors).
5. Check `HEAT_STATUS` shows all heaters with correct sensor readings.

## Axis movement tests

6. Home X axis: `G28 X` - verify it moves toward the endstop and stops.
7. Home Y axis: `G28 Y` - verify it moves toward the endstop and stops.
8. Home Z axis: `G28 Z` - verify it moves toward the probe/endstop and stops.
9. Jog X +10 mm: `G0 X10` - verify movement in correct direction.
10. Jog Y +10 mm: `G0 Y10` - verify movement in correct direction.
11. Jog Z +5 mm: `G0 Z5` - verify movement in correct direction.
12. Verify motor directions are correct (no axis moves opposite to expected).

## Probe calibration

13. Run `PROBE_CALIBRATE` and follow the on-screen prompts.
14. Record the Z offset: `Z offset = <value>` mm.
15. Run `PROBE_CALIBRATE` again to confirm consistency.

## Bed mesh calibration

16. Home all axes: `G28`.
17. Run `BED_MESH_CALIBRATE`.
18. Review the mesh map in Mainsail/Fluids for anomalies.

## Toolchanger integration

19. Run your toolchanger's config generator (`configure.py --from-config`)
    to add toolchanger files (`tool_0.cfg`...`tool_7.cfg`, `00_config.cfg`, etc.).
20. Copy toolchanger/ next to printer.cfg on the Klipper host.
21. Run `FIRMWARE_RESTART` and verify all MCUs connect.
22. Run `TOOLCHANGER_STATUS` and verify all 8 tools are detected.

## First tool change

23. Cold tool change: `CHANGE_TOOL TOOL=1` - verify the tool changes successfully.
24. Verify the new tool's heater and thermistor are active.
25. Repeat for all 8 tools (T0 through T7).

## Print readiness

26. Run a calibration print (cold, no filament) to verify all systems.
27. Run a test print with filament to verify extrusion and cooling.

## Sign-off

- [ ] All axes home correctly
- [ ] All axes move in correct directions
- [ ] Probe calibrates consistently
- [ ] All 8 tools change successfully
- [ ] All heaters heat and hold temperature
- [ ] All fans spin and cool correctly
- [ ] Bed mesh calibrates (if probe fitted)
- [ ] First print completes successfully
