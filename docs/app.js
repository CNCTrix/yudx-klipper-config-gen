// YUDX Klipper Config Gen - Browser-based generator (pure JavaScript, works offline)
// All hardware data embedded — no server, no Pyodide, no installation required.

// ============================================================================
// DATA (embedded from data/*.json)
// ============================================================================
const pages = {
  printers: {
    printers: [
      {
        id: 'yudx_corexy',
        name: 'YUDX CoreXY',
        kinematics: 'corexy',
        leveling: 'quad_gantry_level',
        z_motors: 4,
        short_label: 'YUDX CoreXY',
        revisions: [
          { id: 'original', label: 'Original', notes: 'YUDX flying-gantry CoreXY: four Z motors, QUAD_GANTRY_LEVEL, two XY drivers.' }
        ],
        defaults: {
          max_velocity: '350', max_accel: '3000', max_z_velocity: '50', max_z_accel: '350', square_corner_velocity: '10.0',
          xy_rotation_distance: '40', z_rotation_distance: '40', z_gear_ratio: '80:16', microsteps: '32', full_steps_per_rotation: '200',
          xy_homing_speed: '25', homing_retract_dist: '5', homing_positive_dir: 'true', z_endstop_position: '-0.5', z_position_min: '-5',
          z_homing_speed: '8', z_second_homing_speed: '3', z_homing_retract_dist: '3',
          extruder_rotation_distance: '22.6789511', extruder_gear_ratio: '50:10',
          qgl_speed: '100', qgl_horizontal_move_z: '10', qgl_retries: '5', qgl_retry_tolerance: '0.0075', qgl_max_adjust: '10',
          safe_z_speed: '100', safe_z_hop: '10'
        },
        sizes: {
          '250': { xy_max: '250', z_max: '210', gantry_corners: ['-60,-10', '310,320'], points: ['50,25', '50,175', '200,175', '200,25'], park: ['125','245'], x_max: '250', y_max: '250', bed_heaters: {ac_watts: '300', dc_watts: '250'} },
          '300': { xy_max: '300', z_max: '260', gantry_corners: ['-60,-10', '360,370'], points: ['50,25', '50,225', '250,225', '250,25'], park: ['150','295'], x_max: '300', y_max: '300', bed_heaters: {ac_watts: '500', dc_watts: '360'} },
          '350': { xy_max: '350', z_max: '310', gantry_corners: ['-60,-10', '410,420'], points: ['50,25', '50,275', '300,275', '300,25'], park: ['175','345'], x_max: '350', y_max: '350', bed_heaters: {ac_watts: '750', dc_watts: '490'} }
        },
        xy_drives: [{id: 'ab', label: 'AB motors (2 XY drivers)'}],
        z_motor_options: [4]
      },
      {
        id: 'yudx_monolith',
        name: 'YUDX Monolith',
        kinematics: 'monolith',
        leveling: 'quad_gantry_level',
        z_motors: 4,
        short_label: 'YUDX Monolith',
        revisions: [
          { id: 'original', label: 'Original', notes: 'YUDX Monolith: single belt drives X and Y together, four Z motors, QUAD_GANTRY_LEVEL.' }
        ],
        defaults: {
          max_velocity: '300', max_accel: '3000', max_z_velocity: '50', max_z_accel: '350', square_corner_velocity: '10.0',
          xy_rotation_distance: '40', z_rotation_distance: '40', z_gear_ratio: '80:16', microsteps: '32', full_steps_per_rotation: '200',
          xy_homing_speed: '25', homing_retract_dist: '5', homing_positive_dir: 'true', z_endstop_position: '-0.5', z_position_min: '-5',
          z_homing_speed: '8', z_second_homing_speed: '3', z_homing_retract_dist: '3',
          extruder_rotation_distance: '22.6789511', extruder_gear_ratio: '50:10',
          qgl_speed: '100', qgl_horizontal_move_z: '10', qgl_retries: '5', qgl_retry_tolerance: '0.0075', qgl_max_adjust: '10',
          safe_z_speed: '100', safe_z_hop: '10'
        },
        sizes: {
          '250': { xy_max: '250', z_max: '210', gantry_corners: ['-60,-10', '310,320'], points: ['50,25', '50,175', '200,175', '200,25'], park: ['125','245'], x_max: '250', y_max: '250', bed_heaters: {ac_watts: '300', dc_watts: '250'} },
          '300': { xy_max: '300', z_max: '260', gantry_corners: ['-60,-10', '360,370'], points: ['50,25', '50,225', '250,225', '250,25'], park: ['150','295'], x_max: '300', y_max: '300', bed_heaters: {ac_watts: '500', dc_watts: '360'} },
          '350': { xy_max: '350', z_max: '310', gantry_corners: ['-60,-10', '410,420'], points: ['50,25', '50,275', '300,275', '300,25'], park: ['175','345'], x_max: '350', y_max: '350', bed_heaters: {ac_watts: '750', dc_watts: '490'} }
        },
        xy_drives: [{id: 'ab', label: 'AB motors (2 XY drivers, single belt)'}],
        z_motor_options: [4]
      }
    ]
  },
  boards: {
    boards: [
      {
        id: 'octopus_v1_1',
        name: 'BigTreeTech Octopus V1.1',
        confidence: 'verified',
        sources: ['reference/klipper-octopus-v1.1.cfg', 'reference/yudx-corexy-octopus.cfg', 'reference/yudx-monolith-octopus.cfg'],
        firmware_options: [
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz crystal', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', note: 'Some Octopus V1.1 boards ship an STM32F429 instead. Check the chip marking; F429 needs an 8MHz clock reference.', bootloader_offset_kib: 32, clock_mhz: 12 },
          { id: 'f429_8mhz', label: 'STM32F429, 32KiB bootloader, 8MHz crystal', mcu: 'STM32F429', bootloader: '32KiB', clock: '8MHz', note: 'Only if the MCU marking actually says STM32F429.', bootloader_offset_kib: 32, clock_mhz: 8 }
        ],
        driver: {
          type: 'tmc2209', mode: 'uart', sense_resistor: {default: '0.110'}, run_current: {xy: '0.8', z: '0.8', e: '0.5'},
          extra: {interpolate: 'false', stealthchop_threshold: '0'}
        },
        pins: {
          x: {step_pin: 'PF13', dir_pin: '!PF12', enable_pin: '!PF14', endstop_pin: 'PG6', driver_pin: 'PC4'},
          y: {step_pin: 'PG0', dir_pin: '!PG1', enable_pin: '!PF15', endstop_pin: 'PG9', driver_pin: 'PD11'},
          z0: {step_pin: 'PF11', dir_pin: '!PG3', enable_pin: '!PG5', endstop_pin: 'PG10', driver_pin: 'PC6'},
          z1: {step_pin: 'PG4', dir_pin: 'PC1', enable_pin: '!PA0', driver_pin: 'PC7'},
          z2: {step_pin: 'PF9', dir_pin: '!PF10', enable_pin: '!PG2', driver_pin: 'PF2'},
          z3: {step_pin: 'PC13', dir_pin: 'PF0', enable_pin: '!PF1', driver_pin: 'PE4'},
          e: {step_pin: 'PE2', dir_pin: 'PE3', enable_pin: '!PD4', driver_pin: 'PE1', heater_pin: 'PA2', sensor_pin: 'PF4'},
          bed: {heater_pin: 'PB13', sensor_pin: 'PC4'},
          controller_fan_pin: 'PC5', caselight_pin: null, fan_pin: null, hotend_fan_pin: null, probe_pin: 'PA0',
          can: {native: false}, supply: {driver_hv: false}
        },
        variants: [{id: 'default', label: 'Default'}]
      },
      {
        id: 'octopus_pro_v1_0',
        name: 'BigTreeTech Octopus Pro V1.0',
        confidence: 'verified',
        sources: ['reference/klipper-octopus-pro-v1.0.cfg', 'reference/yudx-corexy-octopus-pro.cfg', 'reference/yudx-monolith-octopus-pro.cfg'],
        firmware_options: [
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz crystal', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 },
          { id: 'f429_8mhz', label: 'STM32F429, 32KiB bootloader, 8MHz crystal', mcu: 'STM32F429', bootloader: '32KiB', clock: '8MHz', note: 'Only if the MCU marking actually says STM32F429.', bootloader_offset_kib: 32, clock_mhz: 8 },
          { id: 'f765_25mhz', label: 'STM32F765, 32KiB bootloader, 25MHz crystal', mcu: 'STM32F765', bootloader: '32KiB', clock: '25MHz', bootloader_offset_kib: 32, clock_mhz: 25 }
        ],
        driver: {
          type: 'tmc2209', mode: 'uart', sense_resistor: {default: '0.110'}, run_current: {xy: '0.8', z: '0.8', e: '0.5'},
          extra: {interpolate: 'false', stealthchop_threshold: '0'}
        },
        pins: {
          x: {step_pin: 'PF13', dir_pin: '!PF12', enable_pin: '!PF14', endstop_pin: 'PG6', driver_pin: 'PC4'},
          y: {step_pin: 'PG0', dir_pin: '!PG1', enable_pin: '!PF15', endstop_pin: 'PG9', driver_pin: 'PD11'},
          z0: {step_pin: 'PF11', dir_pin: '!PG3', enable_pin: '!PG5', endstop_pin: 'PG10', driver_pin: 'PC6'},
          z1: {step_pin: 'PG4', dir_pin: 'PC1', enable_pin: '!PA0', driver_pin: 'PC7'},
          z2: {step_pin: 'PF9', dir_pin: '!PF10', enable_pin: '!PG2', driver_pin: 'PF2'},
          z3: {step_pin: 'PC13', dir_pin: 'PF0', enable_pin: '!PF1', driver_pin: 'PE4'},
          e: {step_pin: 'PE2', dir_pin: 'PE3', enable_pin: '!PD4', driver_pin: 'PE1', heater_pin: 'PA2', sensor_pin: 'PF4'},
          bed: {heater_pin: 'PB13', sensor_pin: 'PC4'},
          controller_fan_pin: 'PC5', caselight_pin: null, fan_pin: null, hotend_fan_pin: null, probe_pin: 'PA0',
          can: {native: false}, supply: {driver_hv: false}
        },
        variants: [{id: 'default', label: 'Default'}]
      },
      {
        id: 'spider_v2_2',
        name: 'Fysetc Spider v2.2',
        confidence: 'verified',
        sources: ['reference/klipper-spider-v2.2.cfg', 'reference/yudx-corexy-spider.cfg', 'reference/yudx-monolith-spider.cfg'],
        firmware_options: [
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz crystal', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 }
        ],
        driver: {
          type: 'tmc2209', mode: 'uart', sense_resistor: {default: '0.110'}, run_current: {xy: '0.8', z: '0.8', e: '0.5'},
          extra: {interpolate: 'false', stealthchop_threshold: '0'}
        },
        pins: {
          x: {step_pin: 'PF13', dir_pin: '!PF12', enable_pin: '!PF14', endstop_pin: 'PG6', driver_pin: 'PC4'},
          y: {step_pin: 'PG0', dir_pin: '!PG1', enable_pin: '!PF15', endstop_pin: 'PG9', driver_pin: 'PD11'},
          z0: {step_pin: 'PF11', dir_pin: '!PG3', enable_pin: '!PG5', endstop_pin: 'PG10', driver_pin: 'PC6'},
          z1: {step_pin: 'PG4', dir_pin: 'PC1', enable_pin: '!PA0', driver_pin: 'PC7'},
          z2: {step_pin: 'PF9', dir_pin: '!PF10', enable_pin: '!PG2', driver_pin: 'PF2'},
          z3: {step_pin: 'PC13', dir_pin: 'PF0', enable_pin: '!PF1', driver_pin: 'PE4'},
          e: {step_pin: 'PE2', dir_pin: 'PE3', enable_pin: '!PD4', driver_pin: 'PE1', heater_pin: 'PA2', sensor_pin: 'PF4'},
          bed: {heater_pin: 'PB13', sensor_pin: 'PC4'},
          controller_fan_pin: 'PC5', caselight_pin: null, fan_pin: null, hotend_fan_pin: null, probe_pin: 'PA0',
          can: {native: false}, supply: {driver_hv: false}
        },
        variants: [{id: 'default', label: 'Default'}]
      },
      {
        id: 'manta_m8p_v1_1',
        name: 'BigTreeTech Manta M8P V1.1',
        confidence: 'verified',
        sources: ['reference/klipper-manta-m8p-v1.1.cfg', 'reference/yudx-corexy-manta.cfg', 'reference/yudx-monolith-manta.cfg'],
        firmware_options: [
          { id: 'f446_32mhz', label: 'STM32F446, 32KiB bootloader, 32MHz crystal', mcu: 'STM32F446', bootloader: '32KiB', clock: '32MHz', bootloader_offset_kib: 32, clock_mhz: 32 }
        ],
        driver: {
          type: 'tmc2240', mode: 'spi_bus', sense_resistor: '0.075', run_current: {xy: '0.8', z: '0.8', e: '0.5'},
          spi_bus: 'spi2', extra: {interpolate: 'false', stealthchop_threshold: '0'}
        },
        pins: {
          x: {step_pin: 'PF13', dir_pin: '!PF12', enable_pin: '!PF14', endstop_pin: 'PG6', driver_pin: 'PC4'},
          y: {step_pin: 'PG0', dir_pin: '!PG1', enable_pin: '!PF15', endstop_pin: 'PG9', driver_pin: 'PD11'},
          z0: {step_pin: 'PF11', dir_pin: '!PG3', enable_pin: '!PG5', endstop_pin: 'PG10', driver_pin: 'PC6'},
          z1: {step_pin: 'PG4', dir_pin: 'PC1', enable_pin: '!PA0', driver_pin: 'PC7'},
          z2: {step_pin: 'PF9', dir_pin: '!PF10', enable_pin: '!PG2', driver_pin: 'PF2'},
          z3: {step_pin: 'PC13', dir_pin: 'PF0', enable_pin: '!PF1', driver_pin: 'PE4'},
          e: {step_pin: 'PE2', dir_pin: 'PE3', enable_pin: '!PD4', driver_pin: 'PE1', heater_pin: 'PA2', sensor_pin: 'PF4'},
          bed: {heater_pin: 'PB13', sensor_pin: 'PC4'},
          controller_fan_pin: 'PC5', caselight_pin: null, fan_pin: null, hotend_fan_pin: null, probe_pin: 'PA0',
          can: {native: false}, supply: {driver_hv: false}
        },
        variants: [{id: 'default', label: 'Default'}]
      }
    ]
  },
  probes: {
    probes: [
      {id: 'inductive', name: 'Inductive / proximity switch', section: 'probe', uses_pin: true, virtual_endstop: false, x_offset: '0', y_offset: '25.0', source: 'https://www.klipper3d.org/Config_Reference.html#probe', notes: ['Digital switch probe on a mainboard or toolhead-board pin.']},
      {id: 'klicky', name: 'Klicky mechanical probe', section: 'probe', uses_pin: true, virtual_endstop: false, x_offset: '0', y_offset: '25.0', source: 'https://github.com/jlas1/Klicky-Probe', notes: ['Same Klipper section as an inductive probe; offsets depend on the mount.']},
      {id: 'tap', name: 'TAP nozzle-contact probe', section: 'probe', uses_pin: true, virtual_endstop: false, x_offset: '0', y_offset: '0', source: 'https://github.com/VoronDesign/Voron-Tap', notes: ['Nozzle-contact switch; offsets are usually near zero but must be measured.']},
      {id: 'bltouch', name: 'BLTouch / CR Touch', section: 'bltouch', uses_pin: true, needs_control_pin: true, virtual_endstop: true, x_offset: '0', y_offset: '25.0', source: 'https://www.klipper3d.org/BLTouch.html', notes: ['Requires a sensor pin (with pull-up) and a control pin.']},
      {id: 'beacon', name: 'Beacon eddy-current probe', section: 'beacon', uses_pin: false, virtual_endstop: true, x_offset: '0', y_offset: '0', serial_placeholder: '/dev/serial/by-id/REPLACE_WITH_YOUR_BEACON_ID', source: 'https://docs.beacon3d.com/config', notes: ['Connects by USB serial; no MCU pin. Measure offsets and trigger distance.']},
      {id: 'cartographer', name: 'Cartographer eddy-current probe', section: 'cartographer', uses_pin: false, virtual_endstop: true, x_offset: '0', y_offset: '21.1', serial_placeholder: '/dev/serial/by-id/REPLACE_WITH_YOUR_CARTOGRAPHER_ID', source: 'https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/', notes: ['Connects by USB serial or CAN. Set homing_retract_dist to 0 on Z.']},
      {id: 'none', name: 'No Z probe fitted', section: 'none', uses_pin: false, virtual_endstop: false, x_offset: '0', y_offset: '0', source: 'https://www.klipper3d.org/Config_Reference.html#probe', notes: ['Z homes on a physical endstop; X/Y use their endstops unless sensorless homing is selected.']},
      {id: 'sensorless', name: 'TMC sensorless homing (X/Y virtual endstops)', section: 'sensorless', uses_pin: false, virtual_endstop: false, x_offset: '0', y_offset: '25.0', source: 'https://www.klipper3d.org/TMC_Drivers.html#sensorless-homing', notes: ['Uses TMC StallGuard diag pins. Requires real diag pin values and SGTHRS tuning.']}
    ]
  },
  can_adapters: {
    adapters: [
      {id: 'btt_u2c_v2_1', manufacturer: 'BigTreeTech', name: 'U2C V2.1', mcu: 'STM32F072'},
      {id: 'fly_utoc_1', manufacturer: 'Mellow (FLY)', name: 'FLY-UTOC 1', mcu: 'RP2040'},
      {id: 'fly_utoc_3', manufacturer: 'Mellow (FLY)', name: 'FLY-UTOC 3', mcu: 'RP2040'},
      {id: 'fysetc_ucan', manufacturer: 'FYSETC', name: 'UCAN', mcu: 'RP2040'},
      {id: 'isik_pican', manufacturer: "Isik's Tech", name: 'PiCAN', mcu: 'STM32F072'},
      {id: 'isik_toquecan', manufacturer: "Isik's Tech", name: 'ToqueCAN', mcu: 'STM32F072'}
    ]
  },
  thermistors: {
    thermistors: [
      {id: 'generic_3950', sensor_type: 'generic_3950', max_temp_c: 300},
      {id: 'epcos_104gt2', sensor_type: 'epcos_104gt-2', max_temp_c: 300},
      {id: 'tiny_mfy_28', sensor_type: 'tiny_mfy_28', max_temp_c: 300}
    ]
  },
  mains: {
    mains: [
      {id: 'na_120_60', label: 'North America 120V 60Hz', voltage: 120, frequency: 60},
      {id: 'na_240_60', label: 'North America 240V 60Hz', voltage: 240, frequency: 60},
      {id: 'eu_230_50', label: 'Europe 230V 50Hz', voltage: 230, frequency: 50},
      {id: 'jp_100_50', label: 'Japan 100V 50Hz', voltage: 100, frequency: 50},
      {id: 'jp_100_60', label: 'Japan 100V 60Hz', voltage: 100, frequency: 60},
      {id: 'tw_110_60', label: 'Taiwan 110V 60Hz', voltage: 110, frequency: 60},
      {id: 'kr_220_60', label: 'Korea 220V 60Hz', voltage: 220, frequency: 60},
      {id: 'br_127_60', label: 'Brazil 127V 60Hz', voltage: 127, frequency: 60}
    ]
  },
  motion_motors: {
    motors: [
      {id: 'nema17_1_5', name: 'NEMA 17 1.5A', rated_current: '1.5', full_steps_per_rotation: '200'},
      {id: 'nema17_2_0', name: 'NEMA 17 2.0A', rated_current: '2.0', full_steps_per_rotation: '200'},
      {id: 'nema14_pancake_20', name: 'NEMA 14 pancake 20mm', rated_current: '1.0', full_steps_per_rotation: '200'}
    ]
  }
};

// ============================================================================
// CONFIG GENERATION (every variable is defined before use)
// ============================================================================

function generateConfig(fd) {
  const printer = pages.printers.printers.find(p => p.id === fd.printer);
  const board = pages.boards.boards.find(b => b.id === fd.board);
  const probeCfg = pages.probes.probes.find(p => p.id === fd.probe);
  const revision = printer.revisions.find(r => r.id === fd.revision) || printer.revisions[0];
  const g = printer.sizes[fd.bed];
  const firmware = board.firmware_options.find(f => f.id === fd.firmware) || board.firmware_options[0];
  const variant = board.variants.find(v => v.id === fd.variant) || board.variants[0];
  const bedThermistor = fd.bed_thermistor ? pages.thermistors.thermistors.find(t => t.id === fd.bed_thermistor) : null;

  const defaults = printer.defaults;
  const pins = board.pins;
  const driver = board.driver;

  const today = new Date().toISOString().split('T')[0];

  const probeId = fd.probe;
  const noProbe = probeId === 'none' || probeId === 'sensorless';
  const virtualProbe = fd.z_homing === 'probe';
  const zeroHomingRetract = probeId === 'cartographer' || probeId === 'beacon';

  let out = [];
  out.push('# ===========================================================================');
  out.push('# DRAFT CONFIGURATION - REVIEW EVERY SECTION BEFORE POWERING THE PRINTER');
  out.push('# ===========================================================================');
  out.push('# Generated: ' + today + ' by YUDX Klipper Config Gen');
  out.push('# Machine: ' + printer.name + ' ' + revision.label + ' ' + fd.bed + 'mm on ' + board.name + ' (' + variant.label + ')');
  out.push('# Bed: ' + fd.bed + 'mm | Build area: ' + g.x_max + ' x ' + g.y_max + ' x ' + g.z_max + ' mm');
  out.push('# Leveling: ' + printer.leveling + ' | Z motors: ' + printer.z_motors);
  out.push('# Homing: XY=' + fd.xy_homing + ' | Z=' + fd.z_homing + ' via ' + probeCfg.name);
  out.push('# Mainboard: ' + board.name + ' / ' + variant.label);
  out.push('# Firmware: ' + firmware.label);
  out.push('# Pin data confidence: ' + board.confidence);
  out.push('# Sources: ' + board.sources.join(', '));
  out.push('#');
  out.push('# Machine config: extruder, hotend fan, part fans, and LEDs come from');
  out.push('# your toolchanger config generator, not from this generator.');
  out.push('# Do not add them here.');
  out.push('#');
  out.push('# REQUIRED USER INPUT:');
  out.push('#   1. [mcu] serial -> actual /dev/serial/by-id/... entry');
  out.push('#   2. Run your toolchanger config generator (e.g., configure.py --from-config)');
  out.push('#      to build the toolchanger/ folder (extruder, hotend fan, part fans, LEDs).');
  out.push('#   3. Copy toolchanger/ next to printer.cfg on the Klipper host.');
  out.push('#   4. Thermistor types, safe Z home XY, probe offset, PID and rotation distances');

  // Warnings
  if (board.confidence !== 'verified') {
    out.push('# WARNING: BOARD DATA IS ' + board.confidence.toUpperCase() + ': ' + board.name + ' has no official upstream template. Verify every pin on hardware.');
  }
  if (board.id === 'octopus_pro_v1_0') {
    out.push('# WARNING: Octopus Pro V1.0 was sold with several MCUs. Confirm the chip marking before flashing.');
  }
  if (fd.carriage === 'tool-lite') {
    out.push('# Tool-Lite carriage: your toolchanger\'s config generator adds the [mcu toolhead] section with the CAN UUID.');
  }
  if (probeId === 'bltouch' && (fd.probe_control_pin || '').includes('REPLACE_WITH')) {
    out.push('# WARNING: BLTouch control pin is a placeholder; supply it before flashing.');
  }
  if (probeId === 'beacon' || probeId === 'cartographer') {
    out.push('# WARNING: ' + probeCfg.name + ' serial/UUID is a placeholder; fill it from ls /dev/serial/by-id/ or canbus_query.py can0.');
  }
  if (probeId === 'sensorless') {
    out.push('# WARNING: Sensorless homing requires real diag pins and SGTHRS tuning before use.');
  }
  if (fd.z_homing === 'endstop' && probeCfg.virtual_endstop) {
    out.push('# WARNING: ' + probeCfg.name + ' normally requires Z virtual-endstop homing; confirm a physical Z endstop is wired.');
  }
  if (fd.xy_homing === 'sensorless') {
    if ((fd.xy_diag_x || '').includes('REPLACE_WITH') || (fd.xy_diag_y || '').includes('REPLACE_WITH')) {
      out.push('# WARNING: XY uses TMC stall homing with placeholder diag pins; supply real --xy-diag-x/--xy-diag-y before homing.');
    }
    out.push('# Tune driver_SGTHRS / driver_SGT with SET_TMC_FIELD before relying on XY stall homing.');
  }
  if (noProbe) {
    out.push('# Bed mesh omitted: no Z probe is fitted.');
  }
  out.push('# ===========================================================================');
  out.push('');

  // [mcu]
  out.push('[mcu]');
  out.push('serial: /dev/serial/by-id/REPLACE_WITH_YOUR_MCU_ID');
  if (board.host) out.push('# Host note: ' + board.host);
  out.push('');

  // [printer]
  out.push('[printer]');
  out.push('kinematics: ' + printer.kinematics);
  out.push('max_velocity: ' + defaults.max_velocity);
  out.push('max_accel: ' + defaults.max_accel);
  out.push('max_z_velocity: ' + defaults.max_z_velocity);
  out.push('max_z_accel: ' + defaults.max_z_accel);
  out.push('square_corner_velocity: ' + defaults.square_corner_velocity);
  out.push('');

  // Stepper sections: X, Y, Z motors
  for (let i = 0; i < 2 + printer.z_motors; i++) {
    const name = i === 0 ? 'x' : (i === 1 ? 'y' : 'z' + (i - 2));
    const p = pins[name];
    const klipperName = name === 'z0' ? 'z' : name;
    out.push('[stepper_' + klipperName + ']');
    out.push('step_pin: ' + p.step_pin);
    out.push('dir_pin: ' + p.dir_pin);
    out.push('enable_pin: ' + p.enable_pin);
    out.push('microsteps: ' + defaults.microsteps);
    if (defaults.full_steps_per_rotation !== '200') out.push('full_steps_per_rotation: ' + defaults.full_steps_per_rotation);

    if (name === 'x' || name === 'y') {
      out.push('rotation_distance: ' + defaults.xy_rotation_distance);
      if (fd.xy_homing === 'sensorless' && (name === 'x' || name === 'y')) {
        const diag = name === 'x' ? fd.xy_diag_x : fd.xy_diag_y;
        out.push('endstop_pin: ' + (diag ? ('^' + diag) : 'REPLACE_WITH_XY_DIAG_PIN') + ':virtual_endstop');
      } else {
        out.push('endstop_pin: ' + p.endstop_pin);
      }
      out.push('position_min: 0');
      out.push('position_endstop: ' + g[name + '_max']);
      out.push('position_max: ' + g[name + '_max']);
      out.push('homing_speed: ' + (fd.xy_homing === 'sensorless' ? 20 : defaults.xy_homing_speed));
      out.push('homing_retract_dist: ' + (fd.xy_homing === 'sensorless' ? 0 : defaults.homing_retract_dist));
      out.push('homing_positive_dir: ' + defaults.homing_positive_dir);
    } else if (name.startsWith('z')) {
      out.push('rotation_distance: ' + defaults.z_rotation_distance);
      if (defaults.z_gear_ratio) out.push('gear_ratio: ' + defaults.z_gear_ratio);
      const isZ0 = name === 'z0';
      if (isZ0) {
        if (virtualProbe) {
          out.push('endstop_pin: probe:z_virtual_endstop');
          if (!zeroHomingRetract) out.push('homing_retract_dist: ' + defaults.z_homing_retract_dist);
        } else {
          out.push('endstop_pin: ' + p.endstop_pin);
          out.push('position_endstop: ' + defaults.z_endstop_position);
        }
        out.push('position_max: ' + g.z_max);
        out.push('position_min: ' + defaults.z_position_min);
        out.push('homing_speed: ' + defaults.z_homing_speed);
        out.push('second_homing_speed: ' + defaults.z_second_homing_speed);
      } else {
        if (p.endstop_pin) out.push('endstop_pin: ' + p.endstop_pin);
        out.push('position_endstop: ' + defaults.z_endstop_position);
        out.push('position_max: ' + g.z_max);
        out.push('homing_speed: ' + defaults.z_homing_speed);
        out.push('second_homing_speed: ' + defaults.z_second_homing_speed);
        out.push('homing_retract_dist: ' + defaults.z_homing_retract_dist);
      }
    }
    out.push('');
  }

  // Driver sections for X, Y, Z motors
  for (let i = 0; i < 2 + printer.z_motors; i++) {
    const name = i === 0 ? 'x' : (i === 1 ? 'y' : 'z' + (i - 2));
    const p = pins[name];
    const klipperName = name === 'z0' ? 'z' : name;
    const sensorless = fd.xy_homing === 'sensorless' && (name === 'x' || name === 'y');
    const diagPin = sensorless ? (name === 'x' ? fd.xy_diag_x : fd.xy_diag_y) : null;

    const driverType = driver.type;
    const mode = driver.mode;
    const runCurrent = driver.run_current[(name === 'x' || name === 'y') ? 'xy' : (name.startsWith('z') ? 'z' : 'e')];
    const sense = driver.sense_resistor.default || driver.sense_resistor;

    out.push('[tmc' + driverType.replace('tmc', '') + ' ' + klipperName + ']');
    if (mode === 'uart') {
      out.push('uart_pin: ' + p.driver_pin);
    } else if (mode === 'spi_bus') {
      out.push('spi_bus: ' + driver.spi_bus);
      out.push('cs_pin: ' + p.driver_pin);
    }
    for (const key in (driver.extra || {})) {
      out.push(key + ': ' + driver.extra[key]);
    }
    out.push('run_current: ' + runCurrent);
    if (driverType !== 'tmc2240') out.push('sense_resistor: ' + sense);
    if (sensorless) {
      const diag = diagPin ? ('^' + diagPin) : '^REPLACE_WITH_DIAG_PIN';
      if (driverType === 'tmc5160') {
        out.push('diag1_pin: ' + diag);
        out.push('driver_SGT: -64  # tune with SET_TMC_FIELD');
      } else {
        out.push('diag_pin: ' + diag);
        out.push('driver_SGTHRS: 255  # 255 = most sensitive; tune with SET_TMC_FIELD');
      }
    }
    out.push('');
  }

  // [heater_bed]
  out.push('[heater_bed]');
  out.push('heater_pin: ' + pins.bed.heater_pin);
  out.push('sensor_type: ' + (bedThermistor ? bedThermistor.sensor_type : 'REPLACE_WITH_YOUR_THERMISTOR'));
  out.push('sensor_pin: ' + pins.bed.sensor_pin);
  out.push('max_power: 0.6');
  out.push('min_temp: 0');
  out.push('max_temp: 120');
  out.push('control: pid');
  out.push('');

  // Probe section
  if (probeId === 'bltouch') {
    const sensor = (fd.probe_pin || 'REPLACE_WITH_YOUR_BLTOUCH_SENSOR_PIN');
    const sensorPin = sensor.startsWith('^') ? sensor : '^' + sensor;
    out.push('[bltouch]');
    out.push('sensor_pin: ' + sensorPin);
    out.push('control_pin: ' + (fd.probe_control_pin || 'REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN'));
    out.push('x_offset: ' + probeCfg.x_offset);
    out.push('y_offset: ' + probeCfg.y_offset);
    out.push('z_offset: 0');
    out.push('speed: 10.0');
    out.push('samples: 3');
    out.push('sample_retract_dist: 3.0');
    out.push('');
  } else if (probeId === 'beacon') {
    out.push('[beacon]');
    out.push('serial: ' + (probeCfg.serial_placeholder || 'REPLACE_WITH_YOUR_BEACON_ID'));
    out.push('x_offset: ' + probeCfg.x_offset);
    out.push('y_offset: ' + probeCfg.y_offset);
    out.push('trigger_distance: 2');
    out.push('# Calibrate with BEACON_CALIBRATE; set home_xy_position in [safe_z_home].');
    out.push('');
  } else if (probeId === 'cartographer') {
    out.push('[cartographer]');
    out.push('mcu: cartographer');
    out.push('x_offset: ' + probeCfg.x_offset);
    out.push('y_offset: ' + probeCfg.y_offset);
    out.push('verbose: no');
    out.push('# Calibrate with CARTOGRAPHER_CALIBRATE.');
    out.push('');
  } else if (noProbe) {
    out.push('# No Z probe is fitted: [stepper_z] uses the mainboard Z endstop.');
    if (probeId === 'sensorless') {
      out.push('# XY stall homing is available with xy_homing=sensorless; fill in the real DIAG');
      out.push('# pins and tune driver_SGTHRS (TMC2209/2240) or driver_SGT (TMC5160) first.');
    } else {
      out.push('# X/Y home on their endstops; choose sensorless XY homing to use TMC stall guard.');
    }
    out.push('');
  } else {
    out.push('[probe]');
    out.push('pin: ' + (fd.probe_pin || 'REPLACE_WITH_YOUR_PROBE_PIN'));
    out.push('x_offset: ' + probeCfg.x_offset);
    out.push('y_offset: ' + probeCfg.y_offset);
    out.push('z_offset: 0');
    out.push('speed: 10.0');
    out.push('samples: 3');
    out.push('samples_result: median');
    out.push('sample_retract_dist: 3.0');
    out.push('samples_tolerance: 0.006');
    out.push('samples_tolerance_retries: 3');
    out.push('');
  }

  // Fans
  if (pins.fan_pin) {
    out.push('[fan]');
    out.push('pin: ' + pins.fan_pin);
    out.push('kick_start_time: 0.5');
    out.push('');
  }
  if (pins.hotend_fan_pin && fd.carriage !== 'tool-lite') {
    out.push('# Hotend fan: size not specified; check the design\'s shroud');
    out.push('[heater_fan hotend_fan]');
    out.push('pin: ' + pins.hotend_fan_pin);
    out.push('kick_start_time: 0.5');
    out.push('heater: extruder');
    out.push('heater_temp: 50.0');
    out.push('');
  }
  if (fd.carriage !== 'tool-lite' && pins.controller_fan_pin) {
    out.push('[heater_fan controller_fan]');
    out.push('pin: ' + pins.controller_fan_pin);
    out.push('kick_start_time: 0.5');
    out.push('heater: heater_bed');
    out.push('heater_temp: 45.0');
    out.push('');
  }

  out.push('[idle_timeout]');
  out.push('timeout: 1800');
  out.push('');

  // Leveling
  out.push('[quad_gantry_level]');
  out.push('gantry_corners:');
  g.gantry_corners.forEach(c => out.push('  ' + c));
  out.push('points:');
  g.points.forEach(pt => out.push('  ' + pt));
  out.push('speed: ' + defaults.qgl_speed);
  out.push('horizontal_move_z: ' + defaults.qgl_horizontal_move_z);
  out.push('retries: ' + defaults.qgl_retries);
  out.push('retry_tolerance: ' + defaults.qgl_retry_tolerance);
  out.push('max_adjust: ' + defaults.qgl_max_adjust);
  out.push('');

  const levelCommand = 'QUAD_GANTRY_LEVEL';
  const homeCommand = fd.xy_homing === 'sensorless' ? 'HOME_SEQ' : 'G28';

  // Sensorless homing macro
  if (fd.xy_homing === 'sensorless') {
    const safeX = (parseFloat(g.x_max) / 2);
    const safeY = (parseFloat(g.y_max) / 2);
    out.push('[gcode_macro HOME_SEQ]');
    out.push('gcode:');
    out.push('    G90');
    out.push('    G28 Y0');
    out.push('    G0 Y5 F1200');
    out.push('    G4 P2000');
    out.push('    G28 X0');
    out.push('    G0 X5 F1200');
    if (virtualProbe) out.push('    G0 X' + safeX + ' Y' + safeY + ' F6000');
    out.push('    G28 Z0');
    out.push('');
  }

  // Safe Z home
  const safeX = (Math.min(parseFloat(fd.bed), parseFloat(g.x_max)) / 2);
  const safeY = (Math.min(parseFloat(fd.bed), parseFloat(g.y_max)) / 2);
  let homeXy, homeNote;
  if (virtualProbe) {
    homeXy = [safeX, safeY];
    homeNote = '# Probe homing: usable-area centre; refine after PROBE_CALIBRATE if the probe is far from the nozzle.';
  } else if (fd.z_endstop_x && fd.z_endstop_y) {
    homeXy = [parseFloat(fd.z_endstop_x), parseFloat(fd.z_endstop_y)];
    homeNote = '# Physical Z switch: Z homes at the measured switch position.';
  } else {
    homeXy = [safeX, safeY];
    homeNote = '# Physical Z endstop: bed centre by default. Enter a custom switch position only if yours is elsewhere.';
  }
  out.push('[safe_z_home]');
  out.push(homeNote);
  out.push('home_xy_position: ' + homeXy[0] + ',' + homeXy[1]);
  out.push('speed: ' + defaults.safe_z_speed);
  out.push('z_hop: ' + defaults.safe_z_hop);
  out.push('');

  const destination = virtualProbe ? 'the probe position' : (fd.z_endstop_x && fd.z_endstop_y ? 'the switch position' : 'the bed centre');
  out.push('[gcode_macro G32]');
  out.push('# Final Z home after leveling: the safe Z home returns to ' + destination + '.');
  out.push('gcode:');
  out.push('    ' + homeCommand);
  out.push('    ' + levelCommand);
  out.push('    G28 Z0');
  out.push('    G0 X' + g.park[0] + ' Y' + g.park[1] + ' Z20 F6000');
  out.push('');

  out.push('[gcode_macro PARK]');
  out.push('gcode:');
  out.push('    G90');
  out.push('    G0 X' + g.park[0] + ' Y' + g.park[1] + ' Z20 F6000');
  out.push('');

  out.push('# Essential start macros, bed mesh and input-shaper starter live in their');
  out.push('# own file so they can be edited or replaced without touching this one.');
  out.push('[include essential_macros.cfg]');
  out.push('');

  return out.join('\n');
}

function generateMacros(fd) {
  const printer = pages.printers.printers.find(p => p.id === fd.printer);
  const g = printer.sizes[fd.bed];
  const defaults = printer.defaults;
  const probeCfg = pages.probes.probes.find(p => p.id === fd.probe);
  const probeId = fd.probe;
  const noProbe = probeId === 'none' || probeId === 'sensorless';
  const virtualProbe = fd.z_homing === 'probe';
  const levelCommand = 'QUAD_GANTRY_LEVEL';
  const homeCommand = fd.xy_homing === 'sensorless' ? 'HOME_SEQ' : 'G28';
  const parkX = g.park[0];
  const parkY = g.park[1];
  const today = new Date().toISOString().split('T')[0];

  let out = [];
  out.push('# ===== Essential start macros and calibration starters - review and tune =====');
  out.push('# Generated: ' + today + ' by YUDX Klipper Config Gen');
  out.push('# Machine: ' + printer.name + ' ' + fd.bed + 'mm');
  out.push('#');

  // PRINT_START
  out.push('[gcode_macro PRINT_START]');
  out.push('gcode:');
  out.push('    M117 Printing...');
  out.push('    ' + homeCommand);
  out.push('    ' + levelCommand);
  if (!noProbe) {
    out.push('    BED_MESH_CALIBRATE');
  }
  out.push('    G0 X' + parkX + ' Y' + parkY + ' Z20 F6000');
  out.push('    M117 Ready');
  out.push('');

  // PRINT_END
  out.push('[gcode_macro PRINT_END]');
  out.push('gcode:');
  out.push('    M140 S0');
  out.push('    M104 S0');
  out.push('    G0 X' + parkX + ' Y' + parkY + ' Z20 F6000');
  out.push('    M117 Job complete');
  out.push('');

  // BED_MESH_CALIBRATE starter (if probe)
  if (!noProbe) {
    out.push('[gcode_macro BED_MESH_CALIBRATE]');
    out.push('gcode:');
    out.push('    BED_MESH_CALIBRATE');
    out.push('    BED_MESH_OUTPUT');
    out.push('');
  }

  return out.join('\n');
}

// ============================================================================
// FORM BUILDING
// ============================================================================

function option(value, label, selected) {
  const o = document.createElement('option');
  o.value = value;
  o.textContent = label;
  if (selected) o.selected = true;
  return o;
}

function populateSelect(id, items, valueKey, labelKey, selectedId) {
  const sel = document.getElementById(id);
  if (!sel) return;
  items.forEach(it => {
    const label = typeof labelKey === 'function' ? labelKey(it) : it[labelKey];
    sel.appendChild(option(it[valueKey], label, it[valueKey] === selectedId));
  });
}

function showStep(index) {
  document.querySelectorAll('.form-step').forEach((el, i) => {
    el.classList.toggle('hidden', i !== index);
  });
}

function onPrinterChange() {
  const printerId = document.getElementById('printer').value;
  const printer = pages.printers.printers.find(p => p.id === printerId);
  if (!printer) return;

  // Revisions
  const revSel = document.getElementById('revision');
  revSel.innerHTML = '';
  printer.revisions.forEach(r => revSel.appendChild(option(r.id, r.label)));

  // Beds
  const bedSel = document.getElementById('bed');
  bedSel.innerHTML = '';
  Object.keys(printer.sizes).forEach(b => bedSel.appendChild(option(b, b + ' mm')));

  // Z motors
  const zmSel = document.getElementById('z_motors');
  zmSel.innerHTML = '';
  printer.z_motor_options.forEach(z => zmSel.appendChild(option(z, z + ' Z motors')));
}

function onBoardChange() {
  const boardId = document.getElementById('board').value;
  const board = pages.boards.boards.find(b => b.id === boardId);
  if (!board) return;

  const variantSel = document.getElementById('variant');
  variantSel.innerHTML = '<option value="">Default</option>';
  board.variants.forEach(v => variantSel.appendChild(option(v.id, v.label, v.id === 'default')));

  const fwSel = document.getElementById('firmware');
  fwSel.innerHTML = '<option value="">Default</option>';
  board.firmware_options.forEach(f => fwSel.appendChild(option(f.id, f.label)));

  const canNative = board.can && board.can.native;
  const tlSel = document.getElementById('carriage');
  const connGroup = document.getElementById('connectionGroup');
  const canGroup = document.getElementById('canAdapterGroup');
  if (tlSel.value === 'tool-lite') {
    connGroup.style.display = canNative ? 'none' : 'block';
    canGroup.style.display = 'block';
  } else {
    connGroup.style.display = 'none';
    canGroup.style.display = 'none';
  }
}

function onCarriageChange() {
  const val = document.getElementById('carriage').value;
  const board = pages.boards.boards.find(b => b.id === document.getElementById('board').value);
  const canNative = board && board.can && board.can.native;
  document.getElementById('connectionGroup').style.display = val === 'tool-lite' && !canNative ? 'block' : 'none';
  document.getElementById('canAdapterGroup').style.display = val === 'tool-lite' ? 'block' : 'none';
}

function onProbeChange() {
  const val = document.getElementById('probe').value;
  const probeCfg = pages.probes.probes.find(p => p.id === val);
  const pinGroup = document.getElementById('probePinGroup');
  const ctrlGroup = document.getElementById('probeControlPinGroup');
  if (probeCfg && probeCfg.uses_pin) {
    pinGroup.style.display = 'block';
  } else {
    pinGroup.style.display = 'none';
  }
  if (probeCfg && probeCfg.needs_control_pin) {
    ctrlGroup.style.display = 'block';
  } else {
    ctrlGroup.style.display = 'none';
  }
}

// ============================================================================
// INIT
// ============================================================================

function init() {
  // Populate static selects
  populateSelect('printer', pages.printers.printers, 'id', 'name');
  populateSelect('bed', Object.keys(pages.printers.printers[0].sizes).map(b => ({id: b, label: b + ' mm'})), 'id', 'label', '300');
  populateSelect('probe', pages.probes.probes, 'id', 'name', 'inductive');
  populateSelect('can_adapter', pages.can_adapters.adapters, 'id', function(a) { return a.manufacturer + ' ' + a.name + ' (' + a.mcu + ')'; });
  populateSelect('thermistor', pages.thermistors.thermistors, 'id', 'id');
  populateSelect('mains', pages.mains.mains, 'id', 'label');
  populateSelect('x_motor', pages.motion_motors.motors, 'id', 'name', 'nema17_1_5');
  populateSelect('y_motor', pages.motion_motors.motors, 'id', 'name', 'nema17_1_5');
  populateSelect('z_motor', pages.motion_motors.motors, 'id', 'name', 'nema17_1_5');

  // Dynamic selects populated on change
  onPrinterChange();

  // Boards
  const boardSel = document.getElementById('board');
  boardSel.innerHTML = '';
  pages.boards.boards.forEach(b => boardSel.appendChild(option(b.id, b.name)));
  onBoardChange();

  // Event listeners
  document.getElementById('printer').addEventListener('change', onPrinterChange);
  document.getElementById('board').addEventListener('change', onBoardChange);
  document.getElementById('carriage').addEventListener('change', onCarriageChange);
  document.getElementById('probe').addEventListener('change', onProbeChange);
  document.getElementById('generateBtn').addEventListener('click', generateBundle);
  document.getElementById('downloadMacrosBtn').addEventListener('click', downloadMacros);
  document.getElementById('restartBtn').addEventListener('click', function() {
    document.getElementById('result').classList.add('hidden');
    document.getElementById('configForm').reset();
    showStep(0);
  });

  showStep(0);
  onProbeChange();
  onCarriageChange();
}

// ============================================================================
// GENERATE BUNDLE
// ============================================================================

function generateBundle() {
  const generateBtn = document.getElementById('generateBtn');
  generateBtn.disabled = true;
  generateBtn.textContent = 'Generating...';

  try {
    const fd = {
      printer: document.getElementById('printer').value,
      revision: document.getElementById('revision').value,
      bed: document.getElementById('bed').value,
      board: document.getElementById('board').value,
      variant: document.getElementById('variant').value || 'default',
      firmware: document.getElementById('firmware').value || '',
      carriage: document.getElementById('carriage').value,
      connection: document.getElementById('connection').value || 'auto',
      can_adapter: document.getElementById('can_adapter').value || '',
      probe: document.getElementById('probe').value,
      probe_pin: document.getElementById('probe_pin').value || '',
      probe_control_pin: document.getElementById('probe_control_pin').value || '',
      probe_x_offset: document.getElementById('probe_x_offset').value || '0',
      probe_y_offset: document.getElementById('probe_y_offset').value || '25.0',
      xy_homing: document.getElementById('xy_homing').value,
      z_homing: document.getElementById('z_homing').value,
      xy_diag_x: document.getElementById('xy_diag_x').value || 'REPLACE_WITH_X_DIAG_PIN',
      xy_diag_y: document.getElementById('xy_diag_y').value || 'REPLACE_WITH_Y_DIAG_PIN',
      z_endstop_x: document.getElementById('z_endstop_x').value || '',
      z_endstop_y: document.getElementById('z_endstop_y').value || '',
      bed_soak: document.getElementById('bed_soak').value || '120',
      z_motors: parseInt(document.getElementById('z_motors').value) || 4,
      bed_power: document.getElementById('bed_power').value || 'dc',
      bed_watts: document.getElementById('bed_watts').value || '',
      psu_voltage: document.getElementById('psu_voltage').value || '24',
      mains: document.getElementById('mains').value || '',
      enclosed: document.getElementById('enclosed').checked,
      chamber_temp: document.getElementById('chamber_temp').value || '',
      xy_motor_mount: document.getElementById('xy_motor_mount').value || 'chamber',
      bed_thermistor: document.getElementById('bed_thermistor').value || '',
      xy_pulley: document.getElementById('xy_pulley').value || '',
      filament: document.getElementById('filament').value || '1.75',
      starters: document.getElementById('no_starters').checked === false
    };

    const config = generateConfig(fd);
    const macros = generateMacros(fd);

    const resultDiv = document.getElementById('result');
    resultDiv.classList.remove('hidden');

    document.getElementById('configContent').textContent = config;

    const dlCfg = document.getElementById('downloadBtn');
    dlCfg.disabled = false;
    dlCfg.onclick = function() {
      const blob = new Blob([config], {type: 'text/plain'});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'printer.cfg';
      a.click();
      URL.revokeObjectURL(url);
    };

    const dlMacros = document.getElementById('downloadMacrosBtn');
    dlMacros.disabled = false;
    dlMacros.onclick = function() {
      const blob = new Blob([macros], {type: 'text/plain'});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'essential_macros.cfg';
      a.click();
      URL.revokeObjectURL(url);
    };

  } catch (e) {
    console.error(e);
    alert('Error generating config: ' + e.message);
  } finally {
    generateBtn.disabled = false;
    generateBtn.textContent = 'Generate Bundle';
  }
}

function downloadMacros() {
  const fd = {
    printer: document.getElementById('printer').value,
    bed: document.getElementById('bed').value,
    probe: document.getElementById('probe').value,
    xy_homing: document.getElementById('xy_homing').value,
    z_homing: document.getElementById('z_homing').value,
  };
  const macros = generateMacros(fd);
  const blob = new Blob([macros], {type: 'text/plain'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'essential_macros.cfg';
  a.click();
  URL.revokeObjectURL(url);
}

init();
