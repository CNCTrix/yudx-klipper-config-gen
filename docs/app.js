// YUDX Klipper Config Gen - Browser-based generator (pure JavaScript, works offline)
// Embedded data — no server required.

// ============================================================================
// DATA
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
        revisions: [{id: 'original', label: 'Original'}],
        sizes: {
          '250': { xy_max: '250', z_max: '210', gantry_corners: ['-60,-10', '310,320'], points: ['50,25', '50,175', '200,175', '200,25'], park: ['125','245'], x_max: '250', y_max: '250', bed_heaters: {ac_watts: '300', dc_watts: '250'} },
          '300': { xy_max: '300', z_max: '260', gantry_corners: ['-60,-10', '360,370'], points: ['50,25', '50,225', '250,225', '250,25'], park: ['150','295'], x_max: '300', y_max: '300', bed_heaters: {ac_watts: '500', dc_watts: '360'} },
          '350': { xy_max: '350', z_max: '310', gantry_corners: ['-60,-10', '410,420'], points: ['50,25', '50,275', '300,275', '300,25'], park: ['175','345'], x_max: '350', y_max: '350', bed_heaters: {ac_watts: '750', dc_watts: '490'} }
        },
        defaults: {
          max_velocity: '350', max_accel: '3000', max_z_velocity: '50', max_z_accel: '350', square_corner_velocity: '10.0',
          xy_rotation_distance: '40', z_rotation_distance: '40', z_gear_ratio: '80:16', microsteps: '32', full_steps_per_rotation: '200',
          xy_homing_speed: '25', homing_retract_dist: '5', homing_positive_dir: 'true', z_endstop_position: '-0.5', z_position_min: '-5',
          z_homing_speed: '8', z_second_homing_speed: '3', z_homing_retract_dist: '3',
          extruder_rotation_distance: '22.6789511', extruder_gear_ratio: '50:10',
          qgl_speed: '100', qgl_horizontal_move_z: '10', qgl_retries: '5', qgl_retry_tolerance: '0.0075', qgl_max_adjust: '10',
          safe_z_speed: '100', safe_z_hop: '10'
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
        revisions: [{id: 'original', label: 'Original'}],
        sizes: {
          '250': { xy_max: '250', z_max: '210', gantry_corners: ['-60,-10', '310,320'], points: ['50,25', '50,175', '200,175', '200,25'], park: ['125','245'], x_max: '250', y_max: '250', bed_heaters: {ac_watts: '300', dc_watts: '250'} },
          '300': { xy_max: '300', z_max: '260', gantry_corners: ['-60,-10', '360,370'], points: ['50,25', '50,225', '250,225', '250,25'], park: ['150','295'], x_max: '300', y_max: '300', bed_heaters: {ac_watts: '500', dc_watts: '360'} },
          '350': { xy_max: '350', z_max: '310', gantry_corners: ['-60,-10', '410,420'], points: ['50,25', '50,275', '300,275', '300,25'], park: ['175','345'], x_max: '350', y_max: '350', bed_heaters: {ac_watts: '750', dc_watts: '490'} }
        },
        defaults: {
          max_velocity: '300', max_accel: '3000', max_z_velocity: '50', max_z_accel: '350', square_corner_velocity: '10.0',
          xy_rotation_distance: '40', z_rotation_distance: '40', z_gear_ratio: '80:16', microsteps: '32', full_steps_per_rotation: '200',
          xy_homing_speed: '25', homing_retract_dist: '5', homing_positive_dir: 'true', z_endstop_position: '-0.5', z_position_min: '-5',
          z_homing_speed: '8', z_second_homing_speed: '3', z_homing_retract_dist: '3',
          extruder_rotation_distance: '22.6789511', extruder_gear_ratio: '50:10',
          qgl_speed: '100', qgl_horizontal_move_z: '10', qgl_retries: '5', qgl_retry_tolerance: '0.0075', qgl_max_adjust: '10',
          safe_z_speed: '100', safe_z_hop: '10'
        },
        xy_drives: [{id: 'ab', label: 'AB motors (2 XY drivers)'}],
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
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 },
          { id: 'f446_8mhz', label: 'STM32F446, 32KiB bootloader, 8MHz', mcu: 'STM32F446', bootloader: '32KiB', clock: '8MHz', bootloader_offset_kib: 32, clock_mhz: 8 }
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
          controller_fan_pin: 'PC5',
          can: {native: false},
          supply: {driver_hv: false}
        }
      },
      {
        id: 'octopus_pro_v1_0',
        name: 'BigTreeTech Octopus Pro V1.0',
        confidence: 'verified',
        sources: ['reference/klipper-octopus-pro-v1.0.cfg', 'reference/yudx-corexy-octopus.cfg', 'reference/yudx-monolith-octopus.cfg'],
        firmware_options: [
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 },
          { id: 'f446_8mhz', label: 'STM32F446, 32KiB bootloader, 8MHz', mcu: 'STM32F446', bootloader: '32KiB', clock: '8MHz', bootloader_offset_kib: 32, clock_mhz: 8 },
          { id: 'f765_12mhz', label: 'STM32F765, 32KiB bootloader, 12MHz', mcu: 'STM32F765', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 }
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
          controller_fan_pin: 'PC5',
          can: {native: false},
          supply: {driver_hv: false}
        }
      },
      {
        id: 'spider_v2_2',
        name: 'Fysetc Spider v2.2',
        confidence: 'verified',
        sources: ['reference/klipper-spider-v2.2.cfg', 'reference/yudx-corexy-spider.cfg', 'reference/yudx-monolith-spider.cfg'],
        firmware_options: [
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 }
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
          controller_fan_pin: 'PC5',
          can: {native: false},
          supply: {driver_hv: false}
        }
      },
      {
        id: 'manta_m8p_v1_1',
        name: 'BigTreeTech Manta M8P V1.1',
        confidence: 'verified',
        sources: ['reference/klipper-manta-m8p-v1.1.cfg', 'reference/yudx-corexy-manta.cfg', 'reference/yudx-monolith-manta.cfg'],
        firmware_options: [
          { id: 'f446_12mhz', label: 'STM32F446, 32KiB bootloader, 12MHz', mcu: 'STM32F446', bootloader: '32KiB', clock: '12MHz', bootloader_offset_kib: 32, clock_mhz: 12 }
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
          controller_fan_pin: 'PC5',
          can: {native: false},
          supply: {driver_hv: false}
        }
      }
    ]
  },
  probes: {
    probes: [
      {id: 'inductive', name: 'Inductive / proximity switch', section: 'probe', uses_pin: true, virtual_endstop: false, x_offset: '0', y_offset: '25.0'},
      {id: 'klicky', name: 'Klicky mechanical probe', section: 'probe', uses_pin: true, virtual_endstop: false, x_offset: '0', y_offset: '25.0'},
      {id: 'tap', name: 'TAP nozzle-contact probe', section: 'probe', uses_pin: true, virtual_endstop: false, x_offset: '0', y_offset: '0'},
      {id: 'bltouch', name: 'BLTouch / CR Touch', section: 'bltouch', uses_pin: true, needs_control_pin: true, virtual_endstop: true, x_offset: '0', y_offset: '25.0'},
      {id: 'beacon', name: 'Beacon eddy-current probe', section: 'beacon', uses_pin: false, virtual_endstop: true, x_offset: '0', y_offset: '0'},
      {id: 'cartographer', name: 'Cartographer eddy-current probe', section: 'cartographer', uses_pin: false, virtual_endstop: true, x_offset: '0', y_offset: '21.1'},
      {id: 'none', name: 'No probe fitted', section: 'none', uses_pin: false, virtual_endstop: false, x_offset: '0', y_offset: '0'},
      {id: 'sensorless', name: 'TMC StallGuard homing', section: 'sensorless', uses_pin: false, virtual_endstop: false, x_offset: '0', y_offset: '25.0'}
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
  const revision = printer.revisions.find(r => r.id === 'original');
  const g = printer.sizes[fd.bed];
  const firmware = board.firmware_options.find(f => f.id === fd.firmware);

  const d = printer.defaults;
  const p = board.pins;

  const today = new Date().toISOString().split('T')[0];

  let out = [];
  out.push('# ===========================================================================');
  out.push('# DRAFT CONFIGURATION - REVIEW EVERY SECTION BEFORE POWERING THE PRINTER');
  out.push('# ===========================================================================');
  out.push('# Generated: ' + today + ' by YUDX Klipper Config Gen');
  out.push('# Machine: ' + printer.name + ' ' + revision.label + ' ' + fd.bed + 'mm on ' + board.name);
  out.push('# Bed: ' + fd.bed + 'mm | Build area: ' + g.x_max + ' x ' + g.y_max + ' x ' + g.z_max + ' mm');
  out.push('# Leveling: ' + printer.leveling + ' | Z motors: ' + printer.z_motors);
  out.push('# Homing: XY=' + fd.xyHoming + ' | Z=' + fd.zHoming + ' via ' + probeCfg.name);
  out.push('# Mainboard: ' + board.name);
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
  out.push('# ===========================================================================');
  out.push('');

  out.push('[mcu]');
  out.push('serial: /dev/serial/by-id/REPLACE_WITH_YOUR_MCU_ID');
  out.push('');

  out.push('[printer]');
  out.push('kinematics: ' + printer.kinematics);
  out.push('max_velocity: ' + d.max_velocity);
  out.push('max_accel: ' + d.max_accel);
  out.push('max_z_velocity: ' + d.max_z_velocity);
  out.push('max_z_accel: ' + d.max_z_accel);
  out.push('square_corner_velocity: ' + d.square_corner_velocity);
  out.push('');

  // Stepper X
  out.push('[stepper_x]');
  out.push('step_pin: ' + p.x.step_pin);
  out.push('dir_pin: ' + p.x.dir_pin);
  out.push('enable_pin: ' + p.x.enable_pin);
  out.push('microsteps: ' + d.microsteps);
  out.push('full_steps_per_rotation: ' + d.full_steps_per_rotation);
  out.push('rotation_distance: ' + d.xy_rotation_distance);
  out.push('endstop_pin: ' + p.x.endstop_pin);
  out.push('position_min: 0');
  out.push('position_endstop: ' + g.x_max);
  out.push('position_max: ' + g.x_max);
  out.push('homing_speed: ' + d.xy_homing_speed);
  out.push('homing_retract_dist: ' + d.homing_retract_dist);
  out.push('homing_positive_dir: ' + d.homing_positive_dir);
  out.push('');

  // Stepper Y
  out.push('[stepper_y]');
  out.push('step_pin: ' + p.y.step_pin);
  out.push('dir_pin: ' + p.y.dir_pin);
  out.push('enable_pin: ' + p.y.enable_pin);
  out.push('microsteps: ' + d.microsteps);
  out.push('full_steps_per_rotation: ' + d.full_steps_per_rotation);
  out.push('rotation_distance: ' + d.xy_rotation_distance);
  out.push('endstop_pin: ' + p.y.endstop_pin);
  out.push('position_min: 0');
  out.push('position_endstop: ' + g.y_max);
  out.push('position_max: ' + g.y_max);
  out.push('homing_speed: ' + d.xy_homing_speed);
  out.push('homing_retract_dist: ' + d.homing_retract_dist);
  out.push('homing_positive_dir: ' + d.homing_positive_dir);
  out.push('');

  // Z steppers
  for (let i = 0; i < printer.z_motors; i++) {
    const zname = i === 0 ? 'z0' : 'z' + i;
    const z = p[zname];
    out.push('[stepper_' + zname + ']');
    out.push('step_pin: ' + z.step_pin);
    out.push('dir_pin: ' + z.dir_pin);
    out.push('enable_pin: ' + z.enable_pin);
    out.push('microsteps: ' + d.microsteps);
    out.push('full_steps_per_rotation: ' + d.full_steps_per_rotation);
    out.push('rotation_distance: ' + d.z_rotation_distance);
    if (d.z_gear_ratio) out.push('gear_ratio: ' + d.z_gear_ratio);
    if (i === 0) {
      out.push('endstop_pin: probe:z_virtual_endstop');
      out.push('position_min: ' + d.z_position_min);
    } else {
      if (z.endstop_pin) out.push('endstop_pin: ' + z.endstop_pin);
      out.push('position_endstop: ' + d.z_endstop_position);
    }
    out.push('position_max: ' + g.z_max);
    out.push('homing_speed: ' + d.z_homing_speed);
    out.push('second_homing_speed: ' + d.z_second_homing_speed);
    out.push('homing_retract_dist: ' + d.z_homing_retract_dist);
    out.push('');
  }

  out.push('[heater_bed]');
  out.push('heater_pin: ' + p.bed.heater_pin);
  out.push('sensor_type: REPLACE_WITH_YOUR_THERMISTOR');
  out.push('sensor_pin: ' + p.bed.sensor_pin);
  out.push('max_power: 0.6');
  out.push('min_temp: 0');
  out.push('max_temp: 120');
  out.push('control: pid');
  out.push('');

  // Probe
  const probeId = fd.probe;
  if (probeId === 'bltouch') {
    out.push('[bltouch]');
    out.push('sensor_pin: ^REPLACE_WITH_YOUR_BLTOUCH_SENSOR_PIN');
    out.push('control_pin: REPLACE_WITH_YOUR_BLTOUCH_CONTROL_PIN');
    out.push('x_offset: ' + probeCfg.x_offset);
    out.push('y_offset: ' + probeCfg.y_offset);
    out.push('z_offset: 0');
    out.push('speed: 10.0');
    out.push('samples: 3');
    out.push('sample_retract_dist: 3.0');
    out.push('');
  } else if (probeId === 'beacon') {
    out.push('[beacon]');
    out.push('serial: REPLACE_WITH_YOUR_BEACON_ID');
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
  } else if (probeId !== 'none' && probeId !== 'sensorless') {
    out.push('[probe]');
    out.push('pin: REPLACE_WITH_YOUR_PROBE_PIN');
    out.push('x_offset: ' + probeCfg.x_offset);
    out.push('y_offset: ' + probeCfg.y_offset);
    out.push('z_offset: 0');
    out.push('speed: 10.0');
    out.push('samples: 3');
    out.push('sample_retract_dist: 3.0');
    out.push('samples_tolerance: 0.006');
    out.push('samples_tolerance_retries: 3');
    out.push('');
  }

  // Controller fan
  if (p.controller_fan_pin) {
    out.push('[heater_fan controller_fan]');
    out.push('pin: ' + p.controller_fan_pin);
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
  out.push('speed: ' + d.qgl_speed);
  out.push('horizontal_move_z: ' + d.qgl_horizontal_move_z);
  out.push('retries: ' + d.qgl_retries);
  out.push('retry_tolerance: ' + d.qgl_retry_tolerance);
  out.push('max_adjust: ' + d.qgl_max_adjust);
  out.push('');

  // Safe Z home
  const safeX = (parseFloat(g.x_max) / 2).toFixed(2);
  const safeY = (parseFloat(g.y_max) / 2).toFixed(2);
  out.push('[safe_z_home]');
  out.push('# Safe Z home position: ' + safeX + ', ' + safeY);
  out.push('home_xy_position: ' + safeX + ',' + safeY);
  out.push('speed: ' + d.safe_z_speed);
  out.push('z_hop: ' + d.safe_z_hop);
  out.push('');

  // G32 macro
  const homeCommand = fd.xyHoming === 'sensorless' ? 'HOME_SEQ' : 'G28';
  const levelCommand = printer.leveling === 'quad_gantry_level' ? 'QUAD_GANTRY_LEVEL' : 'G28 Z';
  out.push('[gcode_macro G32]');
  out.push('# Final Z home after leveling');
  out.push('gcode:');
  out.push('    ' + homeCommand);
  out.push('    ' + levelCommand);
  out.push('    G28 Z0');
  out.push('    G0 X' + g.park[0] + ' Y' + g.park[1] + ' Z20 F6000');
  out.push('');

  // PARK macro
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

function generateBundle() {
  const generateBtn = document.getElementById('generateBtn');
  generateBtn.disabled = true;
  generateBtn.textContent = 'Generating...';

  try {
    const fd = {
      printer: document.getElementById('printer').value,
      bed: document.getElementById('bed').value,
      board: document.getElementById('board').value,
      firmware: document.getElementById('firmware').value,
      carriage: document.getElementById('carriage').value,
      probe: document.getElementById('probe').value,
      xyHoming: document.getElementById('xyHoming').value,
      zHoming: document.getElementById('zHoming').value
    };

    const config = generateConfig(fd);

    const resultDiv = document.getElementById('result');
    resultDiv.style.display = 'block';

    const configContent = document.getElementById('configContent');
    configContent.textContent = config;

    const downloadBtn = document.getElementById('downloadBtn');
    downloadBtn.disabled = false;
    downloadBtn.onclick = function() {
      const blob = new Blob([config], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'printer.cfg';
      a.click();
      URL.revokeObjectURL(url);
    };

  } catch (e) {
    console.error(e);
    alert('Error generating config: ' + e.message);
  } finally {
    generateBtn.disabled = false;
    generateBtn.textContent = 'Generate Config';
  }
}

document.getElementById('generateBtn').addEventListener('click', generateBundle);
