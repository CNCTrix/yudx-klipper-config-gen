// YUDX Klipper Config Gen - Browser-based generator using Pyodide
let pyodideReady = false;
let pyodide = null;

const FORM_STEPS = ['step1', 'step2', 'step3', 'step4', 'step5', 'step6'];
let currentStep = 0;
let formData = {};
let catalogData = {};

// Initialize
async function init() {
    // Load Pyodide
    pyodide = await loadPyodide();
    await pyodide.loadPackage('micropip');
    await pyodide.runPythonAsync(`
import sys
sys.path.insert(0, '/docs/yudxcfg')
sys.path.insert(0, '/docs/data')
`);
    pyodideReady = true;

    // Load data files into Python
    const dataFiles = ['printers.json', 'boards.json', 'toolheads.json', 'toolhead_designs.json',
                       'toolhead_components.json', 'motion_motors.json', 'probes.json',
                       'can_adapters.json', 'thermistors.json', 'mains.json', 'flags.json'];
    for (const file of dataFiles) {
        const response = await fetch(`data/${file}`);
        const content = await response.text();
        await pyodide.runPythonAsync(`
import json
with open('/docs/data/${file}', 'w') as f:
    f.write(${JSON.stringify(content)})
`);
    }

    // Copy yudxcfg package files
    const pyFiles = ['__init__.py', 'flags.py', 'model.py', 'render.py', 'validate.py'];
    for (const file of pyFiles) {
        const response = await fetch(`yudxcfg/${file}`);
        const content = await response.text();
        await pyodide.runPythonAsync(`
with open('/docs/yudxcfg/${file}', 'w') as f:
    f.write(${JSON.stringify(content)})
`);
    }

    // Load catalog into Python
    await pyodide.runPythonAsync(`
from yudxcfg.model import Catalog
catalog = Catalog()
printers = list(catalog.printers.keys())
`);
    const printers = pyodide.globals.get('printers').toJs();
    const printerSelect = document.getElementById('printer');
    printers.forEach(p => {
        const opt = document.createElement('option');
        opt.value = p;
        opt.textContent = catalogData.printers[p].name || p;
        printerSelect.appendChild(opt);
    });

    document.getElementById('printer').addEventListener('change', onPrinterChange);
    document.getElementById('revision').addEventListener('change', onRevisionChange);
    document.getElementById('bed').addEventListener('change', onBedChange);
    document.getElementById('board').addEventListener('change', onBoardChange);
    document.getElementById('carriage').addEventListener('change', onCarriageChange);

    // Navigation
    document.getElementById('next1').onclick = () => goToStep(1);
    document.getElementById('next2').onclick = () => goToStep(2);
    document.getElementById('next3').onclick = () => goToStep(3);
    document.getElementById('next4').onclick = () => goToStep(4);
    document.getElementById('next5').onclick = () => goToStep(5);
    document.getElementById('prev2').onclick = () => goToStep(0);
    document.getElementById('prev3').onclick = () => goToStep(1);
    document.getElementById('prev4').onclick = () => goToStep(2);
    document.getElementById('prev5').onclick = () => goToStep(3);
    document.getElementById('prev6').onclick = () => goToStep(4);
    document.getElementById('generateBtn').onclick = generateBundle;
    document.getElementById('downloadAllBtn').onclick = downloadAll;
    document.getElementById('restartBtn').onclick = restart;

    showStep(0);
}

async function loadPyodide() {
    const pyodide = await loadPyodideFromCDN();
    return pyodide;
}

async function loadPyodideFromCDN() {
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/pyodide/v0.25.0/full/pyodide.mjs';
    document.head.appendChild(script);
    await new Promise(resolve => script.onload = resolve);
    return await loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v0.25.0/' });
}

function showStep(index) {
    FORM_STEPS.forEach((id, i) => {
        const el = document.getElementById(id);
        if (i === index) {
            el.classList.remove('hidden');
        } else {
            el.classList.add('hidden');
        }
    });
    currentStep = index;
}

function goToStep(index) {
    if (index < 0 || index >= FORM_STEPS.length) return;
    if (!validateStep(currentStep)) return;
    showStep(index);
}

function validateStep(step) {
    const section = document.getElementById(FORM_STEPS[step]);
    const inputs = section.querySelectorAll('select[required], input[required]');
    for (const input of inputs) {
        if (!input.value) {
            input.focus();
            return false;
        }
    }
    return true;
}

async function onPrinterChange() {
    const printer = document.getElementById('printer').value;
    if (!printer) return;

    // Load revisions
    await pyodide.runPythonAsync(`
revs = catalog.revision_options('${printer}')
`);
    const revs = pyodide.globals.get('revs').toJs();
    const revSelect = document.getElementById('revision');
    revSelect.innerHTML = '<option value="">Select a revision</option>';
    revs.forEach(r => {
        const opt = document.createElement('option');
        opt.value = r;
        opt.textContent = r;
        revSelect.appendChild(opt);
    });

    // Load beds
    await pyodide.runPythonAsync(`
beds = catalog.bed_options('${printer}')
`);
    const beds = pyodide.globals.get('beds').toJs();
    const bedSelect = document.getElementById('bed');
    bedSelect.innerHTML = '<option value="">Select a bed size</option>';
    beds.forEach(b => {
        const opt = document.createElement('option');
        opt.value = b;
        opt.textContent = b + ' mm';
        bedSelect.appendChild(opt);
    });

    document.getElementById('revision').disabled = false;
    document.getElementById('bed').disabled = false;
}

async function onRevisionChange() {
    const printer = document.getElementById('printer').value;
    const revision = document.getElementById('revision').value;
    document.getElementById('board').disabled = false;
}

async function onBedChange() {
    const printer = document.getElementById('printer').value;
    const bed = document.getElementById('bed').value;

    // Load boards
    await pyodide.runPythonAsync(`
boards = catalog.board_options()
`);
    const boards = pyodide.globals.get('boards').toJs();
    const boardSelect = document.getElementById('board');
    boardSelect.innerHTML = '<option value="">Select a mainboard</option>';
    boards.forEach(b => {
        const opt = document.createElement('option');
        opt.value = b;
        opt.textContent = catalogData.boards[b].name || b;
        boardSelect.appendChild(opt);
    });

    document.getElementById('board').disabled = false;
}

async function onBoardChange() {
    const board = document.getElementById('board').value;
    document.getElementById('carriage').disabled = false;

    // Load variant and firmware options
    await pyodide.runPythonAsync(`
variants = catalog.variant_options('${board}')
firmwares = catalog.firmware_options('${board}')
`);
    const variants = pyodide.globals.get('variants').toJs();
    const firmwares = pyodide.globals.get('firmwares').toJs();

    const variantSelect = document.getElementById('variant');
    variantSelect.innerHTML = '<option value="">Default</option>';
    variants.forEach(v => {
        const opt = document.createElement('option');
        opt.value = v;
        opt.textContent = v;
        variantSelect.appendChild(opt);
    });

    const firmwareSelect = document.getElementById('firmware');
    firmwareSelect.innerHTML = '<option value="">Default</option>';
    firmwares.forEach(f => {
        const opt = document.createElement('option');
        opt.value = f;
        opt.textContent = f;
        firmwareSelect.appendChild(opt);
    });
}

async function onCarriageChange() {
    const carriage = document.getElementById('carriage').value;
    const connectionGroup = document.getElementById('connectionGroup');
    const canAdapterGroup = document.getElementById('canAdapterGroup');

    if (carriage === 'tool-lite') {
        connectionGroup.style.display = 'block';
        canAdapterGroup.style.display = 'block';
    } else {
        connectionGroup.style.display = 'none';
        canAdapterGroup.style.display = 'none';
    }
}

async function generateBundle() {
    const generateBtn = document.getElementById('generateBtn');
    generateBtn.disabled = true;
    generateBtn.textContent = 'Generating...';

    const printer = document.getElementById('printer').value;
    const revision = document.getElementById('revision').value || undefined;
    const bed = document.getElementById('bed').value;
    const board = document.getElementById('board').value;
    const variant = document.getElementById('variant').value || undefined;
    const firmware = document.getElementById('firmware').value || undefined;
    const carriage = document.getElementById('carriage').value;
    const connection = document.getElementById('connection').value || undefined;
    const canAdapter = document.getElementById('canAdapter').value || undefined;
    const probe = document.getElementById('probe').value;
    const probePin = document.getElementById('probePin').value || undefined;
    const probeControlPin = document.getElementById('probeControlPin').value || undefined;
    const probeXOffset = document.getElementById('probeXOffset').value || undefined;
    const probeYOffset = document.getElementById('probeYOffset').value || undefined;
    const xyHoming = document.getElementById('xyHoming').value;
    const zHoming = document.getElementById('zHoming').value;
    const xyDiagX = document.getElementById('xyDiagX').value || undefined;
    const xyDiagY = document.getElementById('xyDiagY').value || undefined;
    const bedSoak = document.getElementById('bedSoak').value || '120';

    try {
        await pyodide.runPythonAsync(`
from yudxcfg.model import Catalog
from yudxcfg.render import render_printer_cfg, render_macros_cfg
from yudxcfg.validate import validate_config
from datetime import date

catalog = Catalog()
sel = catalog.resolve(
    printer_id='${printer}',
    revision_id=${revision ? `'${revision}'` : 'None'},
    bed='${bed}',
    board_id='${board}',
    variant_id=${variant ? `'${variant}'` : 'None'},
    firmware_id=${firmware ? `'${firmware}'` : 'None'},
    carriage='${carriage}',
    connection=${connection ? `'${connection}'` : 'None'},
    can_adapter_id=${canAdapter ? `'${canAdapter}'` : 'None'},
    probe_id='${probe}',
    probe_pin=${probePin ? `'${probePin}'` : 'None'},
    probe_control_pin=${probeControlPin ? `'${probeControlPin}'` : 'None'},
    probe_x_offset=${probeXOffset ? `'${probeXOffset}'` : 'None'},
    probe_y_offset=${probeYOffset ? `'${probeYOffset}'` : 'None'},
    xy_homing='${xyHoming}',
    z_homing='${zHoming}',
    xy_diag_x=${xyDiagX ? `'${xyDiagX}'` : 'None'},
    xy_diag_y=${xyDiagY ? `'${xyDiagY}'` : 'None'},
    bed_soak='${bedSoak}',
)

cfg = render_printer_cfg(sel)
macros = render_macros_cfg(sel)
report = validate_config(cfg + ("\n" + macros if macros else ""), sel)
`);
        const errors = pyodide.globals.get('report').errors.toJs();
        const warnings = pyodide.globals.get('report').warnings.toJs();
        const config = pyodide.globals.get('cfg').toJs();
        const macrosText = pyodide.globals.get('macros').toJs();

        const resultDiv = document.getElementById('result');
        resultDiv.classList.remove('hidden');

        const messagesDiv = document.getElementById('resultMessages');
        messagesDiv.innerHTML = '';

        if (errors.length > 0) {
            messagesDiv.innerHTML += '<h3 style="color: red;">Errors</h3><ul>';
            errors.forEach(e => messagesDiv.innerHTML += `<li>${e}</li>`);
            messagesDiv.innerHTML += '</ul>';
        }

        if (warnings.length > 0) {
            messagesDiv.innerHTML += '<h3 style="color: orange;">Warnings</h3><ul>';
            warnings.forEach(w => messagesDiv.innerHTML += `<li>${w}</li>`);
            messagesDiv.innerHTML += '</ul>';
        }

        const fileList = document.getElementById('fileList');
        fileList.innerHTML = '';

        // Create blob URLs for download
        const cfgBlob = new Blob([config], { type: 'text/plain' });
        const cfgUrl = URL.createObjectURL(cfgBlob);
        const cfgLink = document.createElement('a');
        cfgLink.href = cfgUrl;
        cfgLink.download = 'printer.cfg';
        cfgLink.textContent = 'printer.cfg';
        fileList.appendChild(cfgLink);
        fileList.appendChild(document.createTextNode(' '));

        if (macrosText) {
            const macrosBlob = new Blob([macrosText], { type: 'text/plain' });
            const macrosUrl = URL.createObjectURL(macrosBlob);
            const macrosLink = document.createElement('a');
            macrosLink.href = macrosUrl;
            macrosLink.download = 'essential_macros.cfg';
            macrosLink.textContent = 'essential_macros.cfg';
            fileList.appendChild(macrosLink);
            fileList.appendChild(document.createTextNode(' '));
        }

        // Store for download all
        window.generatedFiles = {
            'printer.cfg': config,
            'essential_macros.cfg': macrosText || ''
        };

    } catch (e) {
        console.error(e);
        alert('Error generating bundle: ' + e.message);
    } finally {
        generateBtn.disabled = false;
        generateBtn.textContent = 'Generate Bundle';
    }
}

async function downloadAll() {
    const zip = new JSZip();
    for (const [name, content] of Object.entries(window.generatedFiles)) {
        zip.file(name, content);
    }
    const blob = await zip.generateAsync({ type: 'blob' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'yudx-config-bundle.zip';
    a.click();
}

function restart() {
    document.getElementById('result').classList.add('hidden');
    document.getElementById('configForm').reset();
    showStep(0);
}

// Load JSZip for ZIP downloads
const zipScript = document.createElement('script');
zipScript.src = 'https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js';
document.head.appendChild(zipScript);

init();