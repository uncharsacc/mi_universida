/**
 * Cargador de Malla - JavaScript Module
 * Drag & drop, validación local y carga a BD via Django API
 */

const $ = s => document.querySelector(s);
const $$ = s => document.querySelectorAll(s);

let currentJSON = null;
let csrfToken = '';
let apiUrl = '';

// ============================================
// INICIALIZACIÓN
// ============================================
export function init(config) {
    csrfToken = config.csrfToken || '{{ csrf_token }}';
    apiUrl = config.apiUrl || '/api/malla/cargar-json/';

    bindDropzoneEvents();
    bindFileInput();
}

function bindDropzoneEvents() {
    const dz = $('#dropzone');
    dz.addEventListener('click', () => $('#jsonFile').click());
    dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('drag-over'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('drag-over'));
    dz.addEventListener('drop', e => {
        e.preventDefault();
        dz.classList.remove('drag-over');
        const f = e.dataTransfer.files[0];
        if (f) loadFile(f);
    });
}

function bindFileInput() {
    $('#jsonFile').addEventListener('change', e => {
        if (e.target.files[0]) loadFile(e.target.files[0]);
    });
}

// ============================================
// LOG HELPER
// ============================================
function log(msg, type = 'info') {
    const colors = { info: '#9cdcfe', ok: '#4ec9b0', warn: '#dcdcaa', err: '#f44747', step: '#6a9955' };
    const el = $('#log');
    el.textContent += `[${new Date().toLocaleTimeString()}] ${msg}\n`;
    el.scrollTop = el.scrollHeight;
}

function step(id, status) {
    const el = $(`#${id}`);
    if (!el) return;
    el.classList.remove('active', 'done', 'error');
    if (status) el.classList.add(status);
}

function resetSteps() {
    ['s1', 's2', 's3', 's4', 's5', 's6'].forEach(id => step(id, ''));
}

// ============================================
// CARGA DE ARCHIVO
// ============================================
function loadFile(file) {
    if (!file.name.endsWith('.json')) {
        log('Solo archivos .json', 'err');
        return;
    }

    const reader = new FileReader();
    reader.onload = ev => {
        try {
            currentJSON = JSON.parse(ev.target.result);
            $('#fname').textContent = file.name;
            const m = currentJSON.malla || {};
            const a = currentJSON.asignaturas || [];
            const p = currentJSON.prerrequisitos || [];
            $('#fmeta').textContent = `Malla: ${m.codigo || '-'} | ${a.length} asignaturas | ${p.length} prereqs`;
            $('#fileInfo').classList.remove('d-none');
            $('#actions').classList.remove('d-none');
            $('#log').textContent = '[Listo] Arrastra un JSON para empezar...\n';
            log(`Archivo cargado: ${file.name}`);
            log(`Malla: ${m.codigo} - ${m.nombre}`);
            log(`Asignaturas: ${a.length} | Prereqs: ${p.length}`);
            resetSteps();
            $('#btnCargar').disabled = true;
        } catch (e) {
            log('JSON inválido: ' + e.message, 'err');
        }
    };
    reader.readAsText(file);
}

export function resetFile() {
    currentJSON = null;
    $('#fileInfo').classList.add('d-none');
    $('#actions').classList.add('d-none');
    $('#jsonFile').value = '';
    $('#log').textContent = '[Listo] Arrastra un JSON para empezar...\n';
    resetSteps();
}

// ============================================
// VALIDACIÓN LOCAL
// ============================================
export async function validarLocal() {
    if (!currentJSON) {
        log('No hay JSON', 'err');
        return;
    }

    step('s1', 'active');
    log('--- VALIDACIÓN LOCAL ---');
    const { malla, areas, asignaturas, prerrequisitos } = currentJSON;
    let ok = true, warns = 0;

    if (!malla?.codigo || !malla?.nombre) {
        log('❌ Falta malla.codigo o malla.nombre', 'err');
        ok = false;
    } else {
        log(`✅ Malla: ${malla.codigo} - ${malla.nombre}`);
    }

    if (!asignaturas?.length) {
        log('❌ Sin asignaturas', 'err');
        ok = false;
    } else {
        log(`✅ ${asignaturas.length} asignaturas`);
    }

    const sinSem = asignaturas?.filter(a => !a.semestre) || [];
    if (sinSem.length) {
        log(`⚠️ ${sinSem.length} sin semestre: ${sinSem.map(a => a.codigo).join(', ')}`);
        warns++;
    }

    const codigos = new Set((asignaturas || []).map(a => a.codigo));
    (prerrequisitos || []).forEach(p => {
        if (!codigos.has(p.hija)) { log(`❌ Prereq hija inexistente: ${p.hija}`); ok = false; }
        if (!codigos.has(p.padre)) { log(`❌ Prereq padre inexistente: ${p.padre}`); ok = false; }
    });
    if (prerrequisitos?.length) log(`✅ ${prerrequisitos.length} prerrequisitos`);

    // Detección básica de ciclos (directos)
    const edges = new Map();
    (prerrequisitos || []).forEach(p => {
        if (!edges.has(p.padre)) edges.set(p.padre, []);
        edges.get(p.padre).push(p.hija);
    });
    for (const [padre, hijas] of edges) {
        if (hijas.includes(padre)) {
            log(`❌ Ciclo directo: ${padre} ↔ ${padre}`);
            ok = false;
        }
    }

    step('s1', ok ? 'done' : 'error');
    $('#btnCargar').disabled = !ok;
    log(ok ? '✅ Validación OK - Listo para cargar' : '❌ Hay errores - Corrige el JSON', ok ? 'ok' : 'err');
}

// ============================================
// CARGA A BD
// ============================================
export async function cargarABD() {
    if (!currentJSON) return;

    $('#btnCargar').disabled = true;
    $('#btnValidar').disabled = true;

    log('\n--- CARGA A BD ---');
    step('s2', 'active');

    try {
        const resp = await fetch(apiUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify(currentJSON)
        });

        step('s2', 'done');
        step('s3', 'active');
        log('Conectado a API Django');

        const data = await resp.json();
        if (data.status === 'ok') {
            step('s3', 'done');
            step('s4', 'done');
            step('s5', 'done');
            step('s6', 'done');
            log(`\n✅ ${data.message}`, 'ok');
            log(`Malla ID: ${data.malla_id}`, 'ok');
        } else {
            step('s3', 'error');
            log(`\n❌ Error del servidor: ${data.message}`, 'err');
        }
    } catch (e) {
        step('s2', 'error');
        log(`\n❌ Error de conexión: ${e.message}`, 'err');
        log('¿Django corriendo?', 'warn');
    } finally {
        $('#btnValidar').disabled = false;
        $('#btnCargar').disabled = false;
    }
}