# Firmware - Klipper MCU Configuration

Generated: 2026-12-22 by config gen
Machine: YUDX CoreXY Original 300mm on BigTreeTech Octopus V1.1 (Default)
Board: BigTreeTech Octopus V1.1 / Default
MCU: STM32F446
Bootloader: 32KiB
Clock: 12MHz MHz
Pin data confidence: verified

## Source files:
- reference/klipper-octopus-v1.1.cfg
- reference/yudx-corexy-octopus.cfg
- reference/yudx-monolith-octopus.cfg

## Kconfig settings (make menuconfig)

### Micro-controller
- Architecture: STMicroelectronics STM32
- Processor model: STM32F446
- Bootloader offset: 32KiB
- Clock reference: 12MHz

### Communication interface
- Communication interface: USB (serial)

### Stepper settings
- Optimize stepper code for 'step on both edges': enable
- GPIO pins to set at micro-controller startup: Not set

## Driver configuration
- Driver type: tmc2209
- Driver mode: uart
- Sense resistor: {'default': '0.110'}

### Per-axis run current
- X: 0.8 A
- Y: 0.8 A
- Z0: 0.8 A
- Z1: 0.8 A
- Z2: 0.8 A
- Z3: 0.8 A

## Flash command
```bash
make flash FLASH_DEVICE=0483:df11
```

# For STM32F446 in DFU mode (hold BOOT, press RESET, release BOOT)

## Communication setup
### USB
- Device path: /dev/serial/by-id/REPLACE_WITH_YOUR_MCU_ID
- Baud rate: 250000

## Power budget
- Bed heater: 360 W
- Hotend heater: TBD W (per heater)
- PSU voltage: 24 V

## Compatibility warnings

- Verify all pin assignments against your board's silkscreen before powering on.
- Replace all `REPLACE_WITH_*` placeholders with actual values from your hardware.
- Klipper will not start until all placeholders are replaced.

## Next steps

1. Flash the firmware to your mainboard (and Tool-Lite if applicable).
2. Copy printer.cfg to your Klipper host and replace placeholders with real values.
3. Run `FIRMWARE_RESTART` and verify MCUs connect.
4. Follow docs/VERIFY.md for commissioning checks.
5. Run your toolchanger's configure.py --from-config to add toolchanger files.
