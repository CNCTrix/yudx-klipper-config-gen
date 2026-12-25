import { test, expect } from './fixtures.js';

// Generation runs the real generator through Pyodide, so it is checked on one
// Chromium and one WebKit project; android-chromium repeats desktop's engine.
const GENERATION_PROJECTS = ['desktop-chromium', 'iphone-webkit'];

function generationOnly() {
  test.skip(
    !GENERATION_PROJECTS.includes(test.info().project.name),
    'generation runs on desktop Chromium and iPhone WebKit'
  );
}

// Stubbed generator tests must not race the offline service worker: a worker's
// own fetch handler is invisible to page.route, so it can serve the real
// generate.py instead of the stub.
async function withoutServiceWorker(page) {
  await page.addInitScript(() => {
    navigator.serviceWorker.register = () => Promise.reject(new Error('disabled'));
  });
}

async function downloadText(page, name) {
  const link = page.locator(`#downloads a[download="${name}"]`);
  const href = await link.getAttribute('href');
  return page.evaluate(async (url) => (await fetch(url)).text(), href);
}

async function toReview(page) {
  while (await page.locator('#next').isVisible()) await page.locator('#next').click();
}

async function toStep(page, stepNumber) {
  for (let i = 1; i < stepNumber; i += 1) await page.locator('#next').click();
}

async function pickToolLite(page) {
  await page.locator('#advanced-mode').check();
  await toStep(page, 2);
  await page.selectOption('#board', 'spider');
  await page.locator('#next').click();
  await page.selectOption('#carriage', 'tool-lite');
  await page.selectOption('#can_adapter', 'btt_u2c_v2_1');
}

test('the form loads with the YUDX printer catalog', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await expect(page.locator('#progress')).toContainText('1 / 5 - Machine and size');
  const printers = await page.locator('#printer option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(printers).toEqual(['yudx_corexy', 'yudx_monolith']);
  await expect(page.locator('#printer')).toHaveValue('yudx_corexy');
  await expect(page.locator('#gantry_style')).toHaveValue('flying_gantry');
  await expect(page.locator('label[for="gantry_style"]')).toContainText('Gantry Style');
  const gantryStyles = await page.locator('#gantry_style option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(gantryStyles).toEqual(['flying_gantry', 'fixed_gantry']);
  const beds = await page.locator('#bed option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(beds).toEqual(['250', '300', '350', 'custom']);
  const zMotors = await page.locator('#z_motors option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(zMotors).toEqual(['4']);
  const drives = await page.locator('#xy_drive option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(drives).toEqual(['ab', 'awd']);
});

test('help buttons explain each choice', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  const button = page.locator('.help[data-field="gantry_style"]');
  await expect(button).toBeVisible();
  await button.click();
  const box = page.locator('#help-gantry_style');
  await expect(box).toBeVisible();
  await expect(box).toContainText('Gantry style');
  await expect(box.locator('a')).toHaveAttribute('href', /yudx-klipper-config-gen/);
  await button.click();
  await expect(box).toBeHidden();
});

test('step 1 switches gantry style, printer style, AWD and Z motor counts', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.selectOption('#xy_drive', 'awd');
  await page.selectOption('#gantry_style', 'fixed_gantry');
  const fixedCorexyZ = await page.locator('#z_motors option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(fixedCorexyZ).toEqual(['4', '3', '2']);
  await page.selectOption('#gantry_style', 'flying_gantry');
  const flyingZ = await page.locator('#z_motors option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(flyingZ).toEqual(['4']);
  await page.selectOption('#printer', 'yudx_monolith');
  await expect(page.locator('#gantry_style')).toHaveValue('fixed_gantry');
  const zMotors = await page.locator('#z_motors option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(zMotors).toEqual(['4', '3', '2']);
  await expect(page.locator('#z_motors')).toHaveValue('3');
  await page.selectOption('#z_motors', '2');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('XY drive: AWD (4 motors)');
  await expect(page.locator('#step')).toContainText('Kinematics: generic_cartesian (AWD)');
  await expect(page.locator('#step')).toContainText('Gantry style: Fixed gantry');
  await expect(page.locator('#step')).toContainText('Z motors: 2');
  await expect(page.locator('#step')).toContainText('Leveling: z_tilt');
});

test('step 2 lists all board choices with versions and firmware options', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await toStep(page, 2);
  await expect(page.locator('#board option[value="spider"]')).toHaveCount(1);
  await expect(page.locator('#board option[value="kraken"]')).toHaveCount(1);
  await page.selectOption('#board', 'spider');
  const variants = await page.locator('#variant option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(variants).toEqual(['', 'v1_1', 'v2_2']);
  await page.selectOption('#variant', 'v2_2');
  const firmware = await page.locator('#firmware option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(firmware).toContain('f446_12mhz');
  await page.selectOption('#board', 'octopus_pro_v1_0');
  const proFirmware = await page.locator('#firmware option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(proFirmware).toEqual(['', 'f446_12mhz', 'f429_8mhz', 'h723_25mhz']);
  await expect(page.locator('#psu_voltage')).toBeVisible();
  await page.selectOption('#psu_voltage', '48');
});

test('advanced mode reveals extra options', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await expect(page.locator('#build_x')).toHaveCount(0);
  await expect(page.locator('#frame_outer_x')).toHaveCount(0);
  await page.locator('#advanced-mode').check();
  await expect(page.locator('#build_x')).toBeVisible();
  await expect(page.locator('#build_z')).toBeVisible();
  await expect(page.locator('#frame_outer_x')).toBeVisible();
  await expect(page.locator('#frame_inner_x')).toBeVisible();
  await expect(page.locator('#frame_extrusion_width')).toBeVisible();
});

test('all five steps can be navigated', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await expect(page.locator('#back')).toBeDisabled();
  await toStep(page, 5);
  await expect(page.locator('#progress')).toContainText('5 / 5 - Review and download');
  await expect(page.locator('#generate')).toBeVisible();
  await page.locator('#back').click();
  await expect(page.locator('#progress')).toContainText('4 / 5');
});

test('step 4 shows QGL for CoreXY, Z tilt for Monolith and the bed mesh choice', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await toStep(page, 4);
  const corexyLeveling = await page.locator('#leveling option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(corexyLeveling).toEqual(['quad_gantry_level']);
  await expect(page.locator('#bed_mesh')).toHaveValue('on');
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.selectOption('#printer', 'yudx_monolith');
  await toStep(page, 4);
  const monoLeveling = await page.locator('#leveling option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(monoLeveling).toEqual(['z_tilt']);
  await page.selectOption('#bed_mesh', 'off');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Leveling: z_tilt');
  await expect(page.locator('#step')).toContainText('Bed mesh: Off');
});

test('a custom bed size is validated and shown in review', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.selectOption('#bed', 'custom');
  await expect(page.locator('#custom_bed_size')).toBeVisible();
  await expect(page.locator('#error-custom_bed_size')).toContainText('Enter the bed size');
  await expect(page.locator('#next')).toBeDisabled();

  await page.fill('#custom_bed_size', '-5');
  await expect(page.locator('#error-custom_bed_size')).toContainText('greater than zero');
  await expect(page.locator('#custom_bed_size')).toHaveClass(/invalid/);
  await expect(page.locator('#next')).toBeDisabled();

  await page.fill('#custom_bed_size', '320');
  await expect(page.locator('#error-custom_bed_size')).toBeHidden();
  await expect(page.locator('#next')).toBeEnabled();
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Bed: 320 mm (custom)');
});

test('a bad build size is caught before generating', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await page.fill('#build_x', '0');
  await page.locator('#build_x').blur();
  await expect(page.locator('#error-build_x')).toContainText('greater than zero');
  await expect(page.locator('#next')).toBeDisabled();

  await page.fill('#build_x', '280');
  await expect(page.locator('#error-build_x')).toBeHidden();
  await expect(page.locator('#next')).toBeEnabled();
});

test('no-probe option defaults to a physical Z endstop', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await toStep(page, 4);
  await page.selectOption('#probe', 'none');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Z homing: endstop');
});

test('a sensorless probe switches XY homing to motor stall', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await toStep(page, 4);
  await page.selectOption('#probe', 'sensorless');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('XY homing: sensorless');
  await expect(page.locator('#step')).toContainText('Z homing: endstop');
});

test('Tool-Lite is CAN only and asks for an adapter on a non-native board', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await toStep(page, 2);
  await page.selectOption('#board', 'spider');
  await page.locator('#next').click();
  await page.selectOption('#carriage', 'tool-lite');
  await expect(page.locator('#connection')).toBeVisible();
  const links = await page.locator('#connection option')
    .evaluateAll((options) => options.map((option) => option.value));
  expect(links).toEqual(['auto', 'can']);
  await expect(page.locator('#can_adapter')).toBeVisible();
  await expect(page.locator('#can_adapter option[value="btt_u2c_v2_1"]')).toHaveCount(1);
  await page.selectOption('#can_adapter', 'btt_u2c_v2_1');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Fly Tool-Lite CAN');
  await expect(page.locator('#step')).toContainText('Connection: can');
  await expect(page.locator('#step')).toContainText('CAN adapter:');
});

test('choosing direct wiring hides the CAN adapter', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await toStep(page, 2);
  await page.selectOption('#board', 'spider');
  await page.locator('#next').click();
  await page.selectOption('#carriage', 'tool-lite');
  await page.selectOption('#can_adapter', 'btt_u2c_v2_1');
  await page.selectOption('#carriage', 'none');
  await expect(page.locator('#connection')).toHaveCount(0);
  await expect(page.locator('#can_adapter')).toHaveCount(0);
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Carriage: Direct wiring');
});

test('the physical Z switch offers a custom X/Y position only in advanced mode', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await toStep(page, 4);
  await page.selectOption('#z_homing', 'endstop');
  await expect(page.locator('#z_endstop_position')).toHaveValue('center');
  await expect(page.locator('#z_endstop_x')).toHaveCount(0);
  await page.selectOption('#z_endstop_position', 'custom');
  await expect(page.locator('#z_endstop_x')).toBeVisible();
  await expect(page.locator('#error-z_endstop_x')).toContainText('both X and Y');
  await expect(page.locator('#next')).toBeDisabled();
  await page.fill('#z_endstop_x', '150');
  await page.fill('#z_endstop_y', '150');
  await expect(page.locator('#next')).toBeEnabled();
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Z switch: 150,150');
});

test('Monolith AWD, Z tilt and bed mesh off reach the generated bundle', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.selectOption('#printer', 'yudx_monolith');
  await page.selectOption('#xy_drive', 'awd');
  await page.locator('#next').click();
  await page.selectOption('#board', 'mellow_flyboard_407zg');
  await page.locator('#next').click();
  await page.locator('#next').click();
  await page.selectOption('#bed_mesh', 'off');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Leveling: z_tilt');
  await expect(page.locator('#step')).toContainText('Bed mesh: Off');
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(6, { timeout: 120000 });

  const manifest = JSON.parse(await downloadText(page, 'manifest.json'));
  expect(manifest.selection.printer).toBe('yudx_monolith');
  expect(manifest.selection.xy_drive).toBe('awd');
  expect(manifest.selection.z_motors).toBe(3);
  expect(manifest.selection.leveling).toBe('z_tilt');
  expect(manifest.selection.bed_mesh).toBe(false);

  const printerCfg = await downloadText(page, 'printer.cfg');
  expect(printerCfg).toContain('kinematics: generic_cartesian');
  expect(printerCfg).toContain('[carriage carriage_x]');
  expect(printerCfg).toContain('[stepper a0]');
  expect(printerCfg).not.toContain('[stepper_x]');
  expect(printerCfg).toContain('[z_tilt]');
  expect(printerCfg).not.toContain('[quad_gantry_level]');
  expect(printerCfg).not.toContain('[extruder]');
  const macros = await downloadText(page, 'essential_macros.cfg');
  expect(macros).toContain('Z_TILT_ADJUST');
  expect(macros).not.toContain('\n[bed_mesh]');

  const wiring = await downloadText(page, 'WIRING_AND_BOM.md');
  expect(wiring).toContain(
    '| 4 | Generic NEMA 17 — 40 mm body, 1.8°, 1.5 A/phase | ' +
    '1.5 A/phase, 200 full steps/rev | X: a0 and a1; Y: b0 and b1 |'
  );
  expect(wiring).toContain('| X carriage endstop | PC3 | [carriage carriage_x] |');
  expect(wiring).toContain('| a0 (X) driver | PG13 | [tmc2209 stepper a0] |');
  expect(wiring).toContain('To [carriage carriage_x] and [carriage carriage_y]');
});

test('a reload restores the selection from the URL', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await pickToolLite(page);
  await expect(page).toHaveURL(/#s=/);

  await page.reload();
  await expect(page.locator('#advanced-mode')).toBeChecked();
  await toStep(page, 3);
  await expect(page.locator('#carriage')).toHaveValue('tool-lite');
  await expect(page.locator('#can_adapter')).toHaveValue('btt_u2c_v2_1');
});

test('the last selection is restored without the URL fragment', async ({ page }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await pickToolLite(page);

  await page.goto('/index.html');
  await expect(page).toHaveURL(/#s=/);
  await expect(page.locator('#advanced-mode')).toBeChecked();
  await toStep(page, 3);
  await expect(page.locator('#can_adapter')).toHaveValue('btt_u2c_v2_1');
});

test('a shared link restores the selection in a fresh browser', async ({ page, browser }) => {
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await pickToolLite(page);
  const shared = page.url();

  const context = await browser.newContext();
  const fresh = await context.newPage();
  await fresh.goto(shared);
  await expect(fresh.locator('#advanced-mode')).toBeChecked();
  for (let i = 1; i < 3; i += 1) await fresh.locator('#next').click();
  await expect(fresh.locator('#can_adapter')).toHaveValue('btt_u2c_v2_1');
  await context.close();
});

test('an unknown id in a link falls back to the default', async ({ page }) => {
  const payload = encodeURIComponent(JSON.stringify({
    v: 1,
    s: {
      advanced: true,
      printer: 'yudx_monolith',
      board: 'retired_board',
      bed: 'custom',
      custom_bed_size: '320',
    },
  }));
  await page.goto(`/index.html#s=${payload}`);
  await expect(page.locator('#advanced-mode')).toBeChecked();
  await expect(page.locator('#printer')).toHaveValue('yudx_monolith');
  await expect(page.locator('#bed')).toHaveValue('custom');
  await page.locator('#next').click();
  await expect(page.locator('#board')).toHaveValue('octopus_v1_1');
});

test('custom bed and build overrides reach the generated config', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await page.selectOption('#bed', 'custom');
  await page.fill('#custom_bed_size', '320');
  await page.fill('#build_z', '280');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Bed: 320 mm (custom)');
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(6, { timeout: 120000 });
  await expect(page.locator('#downloads a[download="FRAME_FIT.md"]')).toHaveCount(0);

  const manifest = JSON.parse(await downloadText(page, 'manifest.json'));
  expect(manifest.selection.printer).toBe('yudx_corexy');
  expect(manifest.selection.bed_mm).toBe('320');
  expect(manifest.selection.custom_bed).toBe(true);
  expect(manifest.selection.build_overridden).toBe(true);
  expect(manifest.selection.build_area_mm).toEqual({ x: '320', y: '320', z: '280' });

  const printerCfg = await downloadText(page, 'printer.cfg');
  expect(printerCfg).toContain('position_max: 320');
  expect(printerCfg).toContain('position_max: 280');
  expect(printerCfg).toContain('kinematics: corexy');
  expect(printerCfg).not.toContain('[extruder]');
  expect(printerCfg).not.toContain('[heater_fan hotend_fan]');
});

test('a measured frame produces a fit report', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await page.fill('#frame_outer_x', '480');
  await page.fill('#frame_outer_y', '520');
  await page.fill('#frame_outer_z', '520');
  await page.fill('#frame_extrusion_width', '20');
  await page.fill('#frame_rail_x', '380');
  await page.fill('#frame_rail_y', '380');
  await page.fill('#frame_margin', '5');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Frame fit:');
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(7, { timeout: 120000 });

  const report = await downloadText(page, 'FRAME_FIT.md');
  expect(report).toContain('| Frame clear opening | 440 mm | 480 mm | 480 mm |');
  expect(report).toContain('| Frame clear opening X | 440 mm | 310 mm | PASS |');
  expect(report).toContain('All supplied measurements pass');
  expect(report).not.toContain('Toolhead width');

  const manifest = JSON.parse(await downloadText(page, 'manifest.json'));
  expect(manifest.selection.frame).toEqual({
    outer_x: '480', outer_y: '520', outer_z: '520',
    inner_x: '', inner_y: '', inner_z: '',
    rail_x: '380', rail_y: '380', gantry_x: '', gantry_y: '',
    extrusion_width: '20', margin: '5',
  });
});

test('a CAN adapter is written to the generated bundle', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await pickToolLite(page);
  await toReview(page);
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(6, { timeout: 120000 });

  const printerCfg = await downloadText(page, 'printer.cfg');
  expect(printerCfg).toContain('# Carriage: tool-lite | Connection: can');
  expect(printerCfg).toContain('# CAN adapter: BigTreeTech U2C V2.1');
  expect(await downloadText(page, 'FIRMWARE.md')).toContain('CAN');
  const wiring = await downloadText(page, 'WIRING_AND_BOM.md');
  expect(wiring).toContain('## Carriage and CAN');
  expect(wiring).toContain('## Bill of materials');
  expect(wiring).toContain('| 1 | Mellow Fly Tool-Lite CAN board (RP2040) |');
  expect(wiring).toContain('| 2 | 120 ohm CAN terminator |');
  expect(wiring).toContain('| 1 | BigTreeTech U2C V2.1 |');
  expect(wiring).toContain('## Wiring connections');
  expect(wiring).toContain('### Toolhead and extruder');

  const manifest = JSON.parse(await downloadText(page, 'manifest.json'));
  expect(manifest.selection.carriage).toBe('tool-lite');
  expect(manifest.selection.connection).toBe('can');
  expect(manifest.selection.can_adapter).toBe('btt_u2c_v2_1');
});

test('motors, thermistor and pulley choices reach the generated bundle', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.selectOption('#motor_x', 'nema17_2_0');
  await page.selectOption('#motor_z', 'custom');
  await page.fill('#rated_z', '0.5');
  await page.selectOption('#bed_thermistor', 'generic_3950');
  await page.selectOption('#xy_pulley', '16');
  await toReview(page);
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(6, { timeout: 120000 });
  await expect(page.locator('#result-summary')).toContainText('warnings');

  const manifest = JSON.parse(await downloadText(page, 'manifest.json'));
  expect(manifest.selection.motion_motors.x).toEqual({ id: 'nema17_2_0' });
  expect(manifest.selection.motion_motors.z).toEqual({ id: 'custom', rated_current: '0.5' });
  expect(manifest.selection.bed_thermistor).toBe('generic_3950');
  expect(manifest.selection.xy_pulley).toBe('16');

  const printerCfg = await downloadText(page, 'printer.cfg');
  expect(printerCfg).toContain('sensor_type: generic_3950');
  expect(printerCfg).toContain('rotation_distance: 32');

  const wiring = await downloadText(page, 'WIRING_AND_BOM.md');
  expect(wiring).toContain(
    '| 1 | NEMA 17 2.0A | 2.0 A/phase, 200 full steps/rev | X driver output |'
  );
  expect(wiring).toContain(
    '| 4 | Custom Z motor | 0.5 A/phase, 200 full steps/rev | 4 Z motors |'
  );
  expect(wiring).toContain('| 1 set | XY pulley, 16T GT2 | 32 mm per motor turn |');
  expect(wiring).toContain('| 1 | Bed thermistor (generic_3950) |');
  expect(wiring).toContain('## Wiring connections');
});

test('no starters writes a bundle without macros', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await toStep(page, 4);
  await page.selectOption('#starters', 'no');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Start macros: None');
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(5, { timeout: 120000 });
  await expect(page.locator('#downloads a[download="essential_macros.cfg"]')).toHaveCount(0);

  const printerCfg = await downloadText(page, 'printer.cfg');
  expect(printerCfg).not.toContain('[include essential_macros.cfg]');
  const manifest = JSON.parse(await downloadText(page, 'manifest.json'));
  expect(manifest.selection.starters).toBe(false);
});

test('advanced mode sets the bed heat soak in the generated config', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.locator('#advanced-mode').check();
  await toStep(page, 4);
  await page.fill('#bed_soak', '45');
  await toReview(page);
  await expect(page.locator('#step')).toContainText('Bed soak: 45 s');
  await page.locator('#generate').click();
  await expect(page.locator('#downloads a')).toHaveCount(6, { timeout: 120000 });

  const macros = await downloadText(page, 'essential_macros.cfg');
  expect(macros).toContain('variable_soak: 45');
  expect(macros).toContain('G4 P{SOAK * 1000}');
});

test('generator errors are readable and point at the field', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  // Replace the generator with a stub so this exercises the error path without
  // depending on which inputs the real validator happens to reject.
  await withoutServiceWorker(page);
  await page.route('**/generate.py', (route) => route.fulfill({
    contentType: 'text/plain',
    body: 'import sys\n\n\n'
      + 'def main(argv=None):\n'
      + '    print("error: bed size must be greater than zero", file=sys.stderr)\n'
      + '    return 2\n',
  }));

  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await page.selectOption('#bed', 'custom');
  await page.fill('#custom_bed_size', '320');
  await toReview(page);
  await page.locator('#generate').click();

  await expect(page.locator('#error')).toBeVisible({ timeout: 120000 });
  await expect(page.locator('#error')).toContainText('bed size must be greater than zero');
  await expect(page.locator('#error')).not.toContainText('[object Object]');
  // The failure sends the user back to the field it belongs to.
  await expect(page.locator('#custom_bed_size')).toBeVisible();
  await expect(page.locator('#custom_bed_size')).toHaveClass(/invalid/);
  await expect(page.locator('#custom_bed_size')).toBeFocused();
});

test('a rejection reason opens the step that owns it', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  // The stub answers like the real CLI with --explain, printing the JSON reason
  // on stdout, so this checks the form's reason parsing and step focus.
  await withoutServiceWorker(page);
  await page.route('**/generate.py', (route) => route.fulfill({
    contentType: 'text/plain',
    body: 'import json, sys\n\n\n'
      + 'def main(argv=None):\n'
      + '    print("error: board test_board exposes 3 Z driver(s); printer needs 4", file=sys.stderr)\n'
      + '    print(json.dumps({"reason": "z-drivers", "field": "board", "details": {"board": "test_board"}}))\n'
      + '    return 2\n',
  }));

  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await toReview(page);
  await page.locator('#generate').click();

  await expect(page.locator('#error')).toBeVisible({ timeout: 120000 });
  await expect(page.locator('#error')).toContainText('fewer Z drivers than the printer needs');
  await expect(page.locator('#error')).toContainText('needs 4');
  // The reason code sends the user to the mainboard step, not the review page.
  await expect(page.locator('#step')).toContainText('Mainboard');
});

test('a Tool-Lite connection rejection opens the carriage step', async ({ page }) => {
  generationOnly();
  test.setTimeout(180000);
  await withoutServiceWorker(page);
  await page.route('**/generate.py', (route) => route.fulfill({
    contentType: 'text/plain',
    body: 'import json, sys\n\n\n'
      + 'def main(argv=None):\n'
      + '    print("Configuration error: Tool-Lite is a CAN carriage board", file=sys.stderr)\n'
      + '    print(json.dumps({"reason": "toolhead-connection", "field": "carriage"}))\n'
      + '    return 2\n',
  }));

  await page.goto('/index.html');
  await expect(page.locator('#wizard')).toBeVisible();
  await toReview(page);
  await page.locator('#generate').click();

  await expect(page.locator('#error')).toBeVisible({ timeout: 120000 });
  await expect(page.locator('#error')).toContainText('Tool-Lite is a CAN carriage board');
  await expect(page.locator('#step')).toContainText('Carriage and CAN');
});
