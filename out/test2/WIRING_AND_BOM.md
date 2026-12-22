# Wiring and Bill of Materials

Generated: 2026-12-22 by config gen
Machine: YUDX CoreXY Original 300mm on BigTreeTech Octopus V1.1 (Default)
Mainboard: BigTreeTech Octopus V1.1 / Default
Carriage: None

## Mainboard pinout

| Function | Pin | Section |
|----------|-----|---------|
| X step | PF13 | [stepper_x] |
| X dir | !PF12 | [stepper_x] |
| X enable | !PF14 | [stepper_x] |
| X endstop | PG6 | [stepper_x] |
| X driver | PC4 | [tmc... stepper_x] |
| Y step | PG0 | [stepper_y] |
| Y dir | !PG1 | [stepper_y] |
| Y enable | !PF15 | [stepper_y] |
| Y endstop | PG9 | [stepper_y] |
| Y driver | PD11 | [tmc... stepper_y] |
| Z step | PF11 | [stepper_z0] |
| Z dir | !PG3 | [stepper_z0] |
| Z enable | !PG5 | [stepper_z0] |
| Z endstop | PG10 | [stepper_z0] |
| Z driver | PC6 | [tmc... stepper_z0] |
| Z1 step | PG4 | [stepper_z1] |
| Z1 dir | PC1 | [stepper_z1] |
| Z1 enable | !PA0 | [stepper_z1] |
| Z1 endstop | N/A | [stepper_z1] |
| Z1 driver | PC7 | [tmc... stepper_z1] |
| Z2 step | PF9 | [stepper_z2] |
| Z2 dir | !PF10 | [stepper_z2] |
| Z2 enable | !PG2 | [stepper_z2] |
| Z2 endstop | N/A | [stepper_z2] |
| Z2 driver | PF2 | [tmc... stepper_z2] |
| Z3 step | PC13 | [stepper_z3] |
| Z3 dir | PF0 | [stepper_z3] |
| Z3 enable | !PF1 | [stepper_z3] |
| Z3 endstop | N/A | [stepper_z3] |
| Z3 driver | PE4 | [tmc... stepper_z3] |
| Bed heater | PB13 | [heater_bed] |
| Bed thermistor | PC4 | [heater_bed] |
| Probe | PA0 | [probe] |
| Controller fan | PC5 | [heater_fan controller_fan] |

## Power budget

| Component | Power | Current (24V) |
|-----------|-------|---------------|
| Bed heater | 360 W | ~15 A |
| Hotend heaters | TBD W (per heater) | ~2 A (each) |
| MCU + electronics | ~5-10 W | ~0.2-0.4 A |
| Motors (4 stepper) | ~20-40 W | ~0.8-1.7 A |
| **Total estimated** | **~150-250 W** | **~6-10 A** |

## Fusing recommendations

| Circuit | Fuse | Wire gauge |
|---------|------|------------|
| Bed heater | 10-15 A | 14-16 AWG |
| Hotend heaters (each) | 5 A | 16-18 AWG |
| Motors + electronics | 5 A | 16-18 AWG |
| Main supply | 20 A | 12 AWG |

## Grounding

- Single ground star point at the PSU negative terminal.
- All MCU grounds connect to the star point.
- Do not daisy-chain grounds between boards.
- Cable shields grounded at the host end only.

## Next steps

1. Verify all pin assignments against your board's silkscreen.
2. Verify wire gauges match fuse ratings.
3. Verify ground star point is correct.
4. Power on and verify all MCUs connect.
