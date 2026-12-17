/**
 * Generador Rápido - JavaScript Module
 * Lógica completa para el generador masivo de horarios
 *
 * REGLA MATCH: lo que no se reparte a otras mallas queda en la malla principal,
 * y la malla principal debe conservar AL MENOS 1 sección
 * (repartido a otras mallas < total).
 */

// ============================================
// ESTADO GLOBAL
// ============================================
let estado = {
    mallaId: null,
    nivel: null,
    anioId: null,
    asignaturas: [],
    hayCambios: false
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// ============================================
// INICIALIZACIÓN
// ============================================
export function init(config) {
    // URLs from Django
    window.urls = config.urls || {};

    // Año académico fijo (el activo en planificación) y sin selector de hoja
    configurarAnioAutomatico(config);

    // Bind eventos estáticos
    bindStaticEvents();

    // Inicializar niveles (1-10) - se habilitan al seleccionar malla
    // No hay endpoint dedicado, asumimos 1-10
}

function bindStaticEvents() {
    $('#select-malla').addEventListener('change', onMallaChange);
    $('#select-nivel').addEventListener('change', onNivelChange);
    $('#select-anio')?.addEventListener('change', onAnioChange);
    $('#btn-cargar').addEventListener('click', onCargarClick);
    $('#btn-generar').addEventListener('click', onGenerarClick);
}

// ============================================
// EVENTOS SELECTORES
// ============================================
async function onMallaChange() {
    estado.mallaId = this.value ? parseInt(this.value) : null;
    const nivelSelect = $('#select-nivel');

    if (!estado.mallaId) {
        nivelSelect.disabled = true;
        nivelSelect.innerHTML = '<option value="">-- Primero seleccione malla --</option>';
        $('#btn-cargar').disabled = true;
        return;
    }

    // Niveles 1 a 10 (semestres típicos)
    nivelSelect.innerHTML = '<option value="">-- Seleccionar semestre/nivel --</option>';
    for (let i = 1; i <= 10; i++) {
        const opt = document.createElement('option');
        opt.value = i;
        opt.textContent = `${i}° Semestre (Nivel ${i})`;
        nivelSelect.appendChild(opt);
    }
    nivelSelect.disabled = false;
    actualizarBotonCargar();
}

function onNivelChange() {
    estado.nivel = this.value ? parseInt(this.value) : null;
    // La hoja ("N° Semestre") la decide el servidor a partir del nivel; no hay selector.
    actualizarBotonCargar();
}

function ocultarContenedor(el) {
    if (!el) return;
    const c = el.closest('[class*="col-"]') || el.parentElement;
    if (c) c.classList.add('d-none');
}

function configurarAnioAutomatico(config) {
    // La hoja ("N° Semestre") la calcula el servidor a partir del nivel: se oculta el selector.
    ocultarContenedor($('#select-hoja-semestre'));

    // El año académico se ve, pero queda FIJO: es el que está marcado (pin) en la base de datos.
    const sel = $('#select-anio');
    const id = config.anioActivoId ? parseInt(config.anioActivoId) : null;

    if (id && sel) {
        estado.anioId = id;
        sel.value = String(id);
        sel.disabled = true;
        sel.title = 'Año fijado en planificación administrativa (no se puede cambiar aquí)';

        const label = document.querySelector('label[for="select-anio"]');
        if (label && !label.querySelector('.anio-fijo')) {
            label.insertAdjacentHTML('beforeend',
                ' <span class="anio-fijo badge bg-secondary ms-1"><i class="bi bi-pin-fill"></i> fijado</span>');
        }
    }
    actualizarBotonCargar();
}

function onAnioChange() {
    estado.anioId = this.value ? parseInt(this.value) : null;
    actualizarBotonCargar();
}

function actualizarBotonCargar() {
    $('#btn-cargar').disabled = !(estado.mallaId && estado.nivel && estado.anioId);
}

// ============================================
// CARGAR ASIGNATURAS (AJAX)
// ============================================
async function onCargarClick() {
    if (!estado.mallaId || !estado.nivel) return;

    const btn = $('#btn-cargar');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Cargando...';

    try {
        const url = `/api/asignaturas-malla/?malla_id=${estado.mallaId}&nivel=${estado.nivel}&semestre_id=${estado.anioId || ''}`;
        const resp = await fetch(url);
        const data = await resp.json();

        if (data.status !== 'ok') throw new Error(data.message);

        estado.asignaturas = data.asignaturas;
        renderAsignaturas();
        $('#seccion-asignaturas').classList.remove('d-none');
        $('#badge-info').textContent = `${estado.asignaturas.length} asignaturas`;
        $('#badge-info').className = 'badge bg-primary';

        $('#seccion-asignaturas').scrollIntoView({ behavior: 'smooth' });
    } catch (e) {
        showToast('Error al cargar: ' + e.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="bi bi-list-ul me-1"></i> Cargar Asignaturas';
    }
}

// ============================================
// RENDER LISTA DE ASIGNATURAS
// ============================================
function renderAsignaturas() {
    const container = $('#lista-asignaturas');
    container.innerHTML = '';

    estado.asignaturas.forEach((asig, idx) => {
        const card = document.createElement('div');
        card.className = 'col-12 col-md-6 col-lg-4';
        card.innerHTML = buildAsignaturaCardHTML(asig, idx);
        container.appendChild(card);
    });

    bindAsignaturaEvents();
    actualizarBotonGenerar();
}

function buildAsignaturaCardHTML(asig, idx) {
    const hasMatch = asig.mallas_match?.filter(m => !m.es_actual).length > 0;
    let matchHTML = '';
    if (hasMatch) {
        const otrasMallas = asig.mallas_match.filter(m => !m.es_actual).length;
        matchHTML = `
        <div class="mb-3">
            <div class="form-check">
                <input class="form-check-input input-match" type="checkbox" value="1" data-idx="${idx}" id="match-${idx}">
                <label class="form-check-label fw-medium" for="match-${idx}">
                    <i class="bi bi-diagram-3-fill me-1 text-primary"></i>Match con otras mallas (${otrasMallas} mallas disponibles)
                </label>
            </div>
            <div id="match-panel-${idx}" class="match-panel mt-2 d-none"></div>
            <div id="match-summary-${idx}" class="match-summary mt-1 small d-none"></div>
        </div>`;
    }

    // Reserva indicator - SOLO si tiene_reserva=true (par en BD) Y requiere_lab
    // Si no tiene reserva en BD, NO se muestra el contador (base siempre 2T+1L)
    const tieneReservaBD = asig.tiene_reserva === true;
    const reservaHTML = tieneReservaBD ? `
    <div class="mb-3">
        <div class="alert alert-info py-2 px-3 small d-none" id="reserva-alert-${idx}" role="alert">
            <div class="d-flex align-items-center gap-2 flex-wrap">
                <i class="bi bi-arrow-repeat text-info"></i>
                <strong>Reservas de lab extra por sección:</strong>
                <span class="text-muted ms-auto me-2">N reservas:</span>
                <input type="number" class="form-control form-control-sm input-num-reservas d-inline-block w-auto"
                       min="0" max="3" value="0" data-idx="${idx}" style="width: 70px;" aria-label="Número de reservas de lab extra">
                <span class="text-muted">(cada reserva = 1 lab extra)</span>
            </div>
            <div class="form-text mt-1">
                <i class="bi bi-info-circle me-1"></i>
                Base: 2T + 1L. Cada reserva añade 1L extra (pegada al lab: misma sala, mismo día, bloque consecutivo).
                <br><span class="text-success"><i class="bi bi-check-circle me-1"></i>Par reserva detectado en BD (código canónico)</span>
            </div>
        </div>
    </div>` : '';

    return `
        <div class="card asignatura-card h-100" data-idx="${idx}" data-asig-id="${asig.id}" data-tiene-reserva="${asig.tiene_reserva ? 'true' : 'false'}">
            <div class="card-header card-header-custom d-flex justify-content-between align-items-center">
                <div>
                    <strong class="text-primary">${asig.codigo}</strong>
                    <span class="badge bg-secondary ms-2">Nivel ${asig.nivel}</span>
                </div>
                <small class="text-muted">${asig.nombre}</small>
            </div>
            <div class="card-body">
                <div class="row g-3 mb-3">
                    <div class="col-12 col-md-6">
                        <label class="form-label fw-medium mb-1">Total secciones</label>
                        <input type="number" class="form-control form-control-sm input-cursos input-total"
                               min="0" max="20" value="0" data-idx="${idx}" placeholder="0">
                    </div>
                    <div class="col-12 col-md-6 d-flex align-items-end">
                        <div class="form-check w-100">
                            <input class="form-check-input input-lab" type="checkbox" value="1" data-idx="${idx}" id="lab-${idx}">
                            <label class="form-check-label fw-medium" for="lab-${idx}">
                                <i class="bi bi-cpu-fill me-1"></i>Requiere Lab
                            </label>
                        </div>
                    </div>
                </div>
                ${matchHTML}
                ${reservaHTML}
                <div class="mb-3">
                    <label class="form-label fw-medium mb-1">Nota / Requerimiento</label>
                    <input type="text" class="form-control form-control-sm input-desc"
                           placeholder="Ej: Sala con proyector, 40+ alumnos..." data-idx="${idx}">
                </div>
                <div class="preview-bloques bg-light p-3 rounded small text-muted preview-bloques fw-medium" id="preview-${idx}" style="min-height: 2.5rem;">
                    Sin cursos configurados
                </div>
            </div>
        </div>`;
}

// ============================================
// EVENTOS EN CADA ASIGNATURA
// ============================================
function bindAsignaturaEvents() {
    // Inputs de texto/numero: solo onAsignaturaChange
    $$('.input-total, .input-desc, .input-num-reservas').forEach(el => {
        el.removeEventListener('input', onAsignaturaChange);
        el.addEventListener('input', onAsignaturaChange);
    });
    // Checkboxes: change -> onAsignaturaChange + lógica específica
    $$('.input-lab').forEach(chk => {
        chk.removeEventListener('change', onAsignaturaChange);
        chk.removeEventListener('change', handleReservaAlertToggle);
        chk.addEventListener('change', onAsignaturaChange);
        chk.addEventListener('change', handleReservaAlertToggle);
    });
    $$('.input-match').forEach(chk => {
        chk.removeEventListener('change', onAsignaturaChange);
        chk.removeEventListener('change', handleMatchToggle);
        chk.addEventListener('change', onAsignaturaChange);
        chk.addEventListener('change', handleMatchToggle);
    });
    bindMatchPanelEvents();
}

function onAsignaturaChange(e) {
    const idx = parseInt(e.target.dataset.idx);
    actualizarPreview(idx);
    actualizarBotonGenerar();
    estado.hayCambios = true;
}

function handleReservaAlertToggle(e) {
    const chk = e.target;
    const idx = parseInt(chk.dataset.idx);
    const alertEl = $(`#reserva-alert-${idx}`);
    console.log('[ReservaToggle] idx:', idx, 'checked:', chk.checked);
    if (alertEl) {
        alertEl.classList.toggle('d-none', !chk.checked);
    }
    // Also trigger preview update
    actualizarPreview(idx);
    actualizarBotonGenerar();
    estado.hayCambios = true;
}

// Export functions for testing/debugging
window.generadorRapidoDebug = {
    getEstado: () => estado,
    actualizarPreview,
    actualizarMatchSummary
};

// ============================================
// MATCH PANEL EVENTS
// ============================================
function bindMatchPanelEvents() {
    $$('.input-match').forEach(chk => {
        chk.removeEventListener('change', handleMatchToggle);
        chk.addEventListener('change', handleMatchToggle);
    });
}

function handleMatchToggle(e) {
    const chk = e.target;
    const idx = parseInt(chk.dataset.idx);
    const panel = $(`#match-panel-${idx}`);
    const summary = $(`#match-summary-${idx}`);
    const asig = estado.asignaturas[idx];

    // Filtrar otras mallas (no la actual)
    const otrasMallas = (asig.mallas_match || []).filter(m => !m.es_actual);

    console.log('[MatchToggle] idx:', idx, 'checked:', chk.checked, 'otrasMallas:', otrasMallas);

    if (chk.checked && otrasMallas.length > 0) {
        renderMatchPanel(idx, asig);
        panel.classList.remove('d-none');
        summary.classList.add('d-none');
        bindMatchPanelInputs(idx);
        // Update when total changes - use a named function to avoid duplicate listeners
        const totalInput = $(`.input-total[data-idx="${idx}"]`);
        totalInput.removeEventListener('input', onTotalChangeMatch);
        totalInput.addEventListener('input', onTotalChangeMatch);
    } else {
        if (chk.checked && otrasMallas.length === 0) {
            // No hay otras mallas para hacer match - mostrar aviso
            panel.innerHTML = `
                <div class="alert alert-warning py-2 px-3 mb-0">
                    <i class="bi bi-exclamation-triangle me-1"></i>
                    No hay otras mallas con esta asignatura en este nivel para hacer Match.
                </div>`;
            panel.classList.remove('d-none');
        } else {
            panel.classList.add('d-none');
            panel.innerHTML = '';
        }
        summary.classList.add('d-none');
        summary.innerHTML = '';
        actualizarPreview(idx);
        actualizarBotonGenerar();
    }

    const card = document.querySelector(`.asignatura-card[data-idx="${idx}"]`);
    card.classList.toggle('match-activo', chk.checked);
}

function onTotalChangeMatch(e) {
    const idx = parseInt(e.target.dataset.idx);
    actualizarMatchSummary(idx);
}

function renderMatchPanel(idx, asig) {
    const panel = $(`#match-panel-${idx}`);
    const totalValue = parseInt($(`.input-total[data-idx="${idx}"]`)?.value) || 0;

    // Filtrar SOLO otras mallas (no la actual)
    const otrasMallas = (asig.mallas_match || []).filter(m => !m.es_actual);

    if (otrasMallas.length === 0) {
        panel.innerHTML = `
            <div class="alert alert-warning py-2 px-3 mb-0">
                <i class="bi bi-exclamation-triangle me-1"></i>
                No hay otras mallas con esta asignatura en este nivel para hacer Match.
            </div>`;
        return;
    }

    let html = `
        <div class="alert alert-info py-2 px-3 mb-3">
            <i class="bi bi-info-circle me-1"></i>
            Total secciones: <strong id="match-total-${idx}" class="text-primary">${totalValue}</strong>.
            <br class="d-md-none">
            <span class="text-muted">Marque las mallas y asigne cuántas secciones va a cada una:</span>
        </div>
        <div class="row g-3">`;

    otrasMallas.forEach(m => {
        const checked = '';
        const numDisabled = '';
        const numValue = 0;
        const bgClass = 'bg-white border-secondary';
        const labelExtra = '';

        html += `
            <div class="col-12 col-md-6 col-lg-4">
                <div class="d-flex flex-column gap-2 p-3 ${bgClass} rounded border h-100">
                    <div class="d-flex align-items-center gap-2">
                        <input class="form-check-input match-malla-chk" type="checkbox"
                               value="${m.id}" data-idx="${idx}" id="match-m-${idx}-${m.id}" ${checked}>
                        <label class="form-check-label fw-medium mb-0 flex-grow-1" for="match-m-${idx}-${m.id}">
                            <strong class="text-primary">${m.codigo}</strong> ${m.nombre} ${labelExtra}
                        </label>
                    </div>
                    <div class="d-flex align-items-center gap-2 mt-1">
                        <label class="form-label fw-small mb-0 text-muted" style="min-width: 65px;">Secciones:</label>
                        <input type="number" class="form-control form-control-sm match-malla-num"
                               min="0" max="20" value="${numValue}" style="width: 80px;"
                               data-idx="${idx}" data-malla="${m.id}" ${numDisabled}
                               aria-label="Secciones para ${m.codigo}">
                    </div>
                </div>
            </div>`;
    });

    html += '</div>';
    panel.innerHTML = html;
}

function bindMatchPanelInputs(idx) {
    const panel = $(`#match-panel-${idx}`);
    const updateMatch = () => actualizarMatchSummary(idx);

    panel.querySelectorAll('.match-malla-chk').forEach(c => {
        c.removeEventListener('change', handleMatchMallaToggle);
        c.addEventListener('change', handleMatchMallaToggle);
    });
    panel.querySelectorAll('.match-malla-num').forEach(i => {
        i.removeEventListener('input', updateMatch);
        i.addEventListener('input', updateMatch);
    });

    function handleMatchMallaToggle(e) {
        const chk = e.target;
        const numInput = panel.querySelector(`.match-malla-num[data-malla="${chk.value}"]`);
        numInput.disabled = !chk.checked;
        if (!chk.checked) numInput.value = 0;
        updateMatch();
    }
}

function actualizarMatchSummary(idx) {
    const total = parseInt($(`.input-total[data-idx="${idx}"]`)?.value) || 0;
    const panel = $(`#match-panel-${idx}`);
    const summary = $(`#match-summary-${idx}`);
    const totalEl = $(`#match-total-${idx}`);

    if (totalEl) totalEl.textContent = total;

    let sumMatch = 0;
    let detalles = [];
    panel.querySelectorAll('.match-malla-chk:checked').forEach(chk => {
        const num = parseInt(panel.querySelector(`.match-malla-num[data-malla="${chk.value}"]`)?.value) || 0;
        if (num > 0) {
            sumMatch += num;
            const label = panel.querySelector(`label[for="match-m-${idx}-${chk.value}"]`);
            const mallaName = label ? label.textContent.trim().split(' ')[0] : chk.value;
            detalles.push(`${num} en ${mallaName}`);
        }
    });

    if (sumMatch > 0) {
        summary.classList.remove('d-none');
        const resto = total - sumMatch;
        let txt = `<strong>Repartidos:</strong> ${sumMatch} en otras mallas `;
        if (detalles.length) txt += `(${detalles.join(', ')})`;
        if (sumMatch >= total) {
            txt += ' <span class="text-danger fw-bold">⚠️ EXCEDE: la malla principal debe quedar con al menos 1 sección</span>';
        } else {
            txt += ` · <span class="text-success">${resto} quedan en la malla principal ✓</span>`;
        }
        summary.innerHTML = txt;
    } else {
        summary.classList.add('d-none');
    }

    actualizarPreview(idx);
    actualizarBotonGenerar();
}

// ============================================
// PREVIEW CÁLCULO
// ============================================
function actualizarPreview(idx) {
    const asig = estado.asignaturas[idx];
    const total = parseInt($(`.input-total[data-idx="${idx}"]`)?.value) || 0;
    const lab = $(`.input-lab[data-idx="${idx}"]`)?.checked || false;
    const match = $(`.input-match[data-idx="${idx}"]`)?.checked || false;
    const tieneReserva = asig.tiene_reserva === true;
    const numReservas = parseInt($(`.input-num-reservas[data-idx="${idx}"]`)?.value) || 0;

    let texto = '';
    if (total === 0) {
        texto = 'Sin cursos configurados';
    } else {
        // Cada sección = 2 teoría (fijo) + 1L base (si lab) + N labs extra (reservas)
        const bloquesTeoria = total * 2;
        const bloquesLabBase = lab ? total * 1 : 0;  // 1 lab base por sección
        const bloquesLabExtra = lab ? total * numReservas : 0;  // labs extra (reservas)
        const bloquesLabTotal = bloquesLabBase + bloquesLabExtra;
        const totalBloques = bloquesTeoria + bloquesLabTotal;

        let lineas = [];
        if (lab) {
            if (tieneReserva) {
                lineas.push(`<strong>Cada sección:</strong> 2T + 1L (base) + ${numReservas}L (reserva) = 2T + ${1 + numReservas}L`);
                lineas.push(`<strong>Total (${total} secciones):</strong> ${bloquesTeoria}T + ${bloquesLabBase}L + ${bloquesLabExtra}L = <strong class="text-primary">${totalBloques} bloques</strong>`);
                if (numReservas > 0) {
                    lineas.push(`<span class="text-success small"><i class="bi bi-check-circle me-1"></i>Reserva: ${numReservas} lab(s) pegado(s) al lab de cada sección</span>`);
                }
            } else {
                // Sin reserva en BD: solo 2T + 1L base, sin contador de reservas
                lineas.push(`<strong>Cada sección:</strong> 2T + 1L (base) = 2T + 1L`);
                lineas.push(`<strong>Total (${total} secciones):</strong> ${bloquesTeoria}T + ${bloquesLabBase}L = <strong class="text-primary">${totalBloques} bloques</strong>`);
                lineas.push(`<span class="text-muted small"><i class="bi bi-info-circle me-1"></i>Sin par reserva en BD; solo 1 lab base por sección</span>`);
            }
        } else {
            lineas.push(`${total} sección${total > 1 ? 'es' : ''} = ${bloquesTeoria}T = <strong>${totalBloques} bloques</strong>`);
        }
        texto = lineas.join('<br>');

        if (match) {
            const panel = $(`#match-panel-${idx}`);
            let sumMatch = 0;
            panel.querySelectorAll('.match-malla-chk:checked').forEach(chk => {
                const num = parseInt(panel.querySelector(`.match-malla-num[data-malla="${chk.value}"]`)?.value) || 0;
                sumMatch += num;
            });
            if (sumMatch > 0) {
                const resto = total - sumMatch;
                texto += `<br><span class="text-info">Match: ${sumMatch} en otras mallas`;
                if (sumMatch >= total) texto += ' ⚠️ EXCEDE (la malla principal debe quedar con al menos 1)';
                else texto += ` · ${resto} en la malla principal ✓`;
                texto += '</span>';
            } else {
                texto += '<br><span class="text-muted">Match: sin repartir</span>';
            }
        }
    }

    const el = $(`#preview-${idx}`);
    el.innerHTML = texto;
    el.classList.toggle('text-danger', texto.includes('EXCEDE'));
    el.classList.toggle('text-warning', texto.includes('FALTAN') && !texto.includes('EXCEDE'));
    el.classList.toggle('text-success', total > 0 && !texto.includes('EXCEDE') && !texto.includes('FALTAN'));

    const card = document.querySelector(`.asignatura-card[data-idx="${idx}"]`);
    card.classList.toggle('lab-activo', lab && total > 0);
}

// ============================================
// BOTÓN GENERAR
// ============================================
function actualizarBotonGenerar() {
    const btn = $('#btn-generar');
    let hayCursos = false;
    let valido = true;

    estado.asignaturas.forEach((_, idx) => {
        const total = parseInt($(`.input-total[data-idx="${idx}"]`)?.value) || 0;
        if (total > 0) hayCursos = true;

        const match = $(`.input-match[data-idx="${idx}"]`)?.checked || false;
        if (match) {
            const panel = $(`#match-panel-${idx}`);
            let sumMatch = 0;
            panel.querySelectorAll('.match-malla-chk:checked').forEach(chk => {
                const num = parseInt(panel.querySelector(`.match-malla-num[data-malla="${chk.value}"]`)?.value) || 0;
                sumMatch += num;
            });
            // La malla principal debe conservar al menos 1 sección
            if (sumMatch > 0 && sumMatch >= total) valido = false;
        }
    });

    btn.disabled = !hayCursos || !valido || !estado.anioId;
    if (!estado.anioId) {
        btn.title = 'Seleccione un Año Académico';
    } else if (!valido) {
        btn.title = 'Match: la malla principal debe quedar con al menos 1 sección';
    } else if (!hayCursos) {
        btn.title = 'Configure al menos 1 curso en alguna asignatura';
    } else {
        btn.title = '';
    }
}

// ============================================
// GENERAR (POST)
// ============================================
async function onGenerarClick() {
    const btn = $('#btn-generar');
    if (btn.disabled) return;

    const items = [];

    estado.asignaturas.forEach((asig, idx) => {
        const total = parseInt($(`.input-total[data-idx="${idx}"]`)?.value) || 0;
        if (total === 0) return;

        const lab = $(`.input-lab[data-idx="${idx}"]`)?.checked || false;
        const desc = $(`.input-desc[data-idx="${idx}"]`)?.value || '';
        const match = $(`.input-match[data-idx="${idx}"]`)?.checked || false;

        let distribucion = {};
        if (match) {
            const panel = $(`#match-panel-${idx}`);
            panel.querySelectorAll('.match-malla-chk:checked').forEach(chk => {
                const num = parseInt(panel.querySelector(`.match-malla-num[data-malla="${chk.value}"]`)?.value) || 0;
                if (num > 0) distribucion[parseInt(chk.value)] = num;
            });
        }

        const nRaw = parseInt($(`.input-num-reservas[data-idx="${idx}"]`)?.value);
        const numReservas = (lab && asig.tiene_reserva === true && !Number.isNaN(nRaw)) ? Math.max(0, Math.min(3, nRaw)) : 0;

        items.push({
            asignatura_id: asig.id,
            total_cursos: total,
            lab: lab,
            num_reservas: numReservas,
            descripcion: desc,
            match: match,
            distribucion: distribucion
        });
    });

    if (items.length === 0) {
        showToast('No hay cursos para generar', 'warning');
        return;
    }

    const payload = {
        malla_id: estado.mallaId,
        semestre_id: estado.anioId,
        nivel: estado.nivel,
        items: items
    };

    const btnOriginalHTML = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Generando...';

    try {
        const resp = await fetch(window.urls.generadorRapido || '/generador-rapido/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify(payload)
        });

        const data = await resp.json();

        if (data.status === 'ok') {
            showToast(data.message, 'success');
            // NO resetForm() - mantener valores para que el usuario vea qué se generó
            // El usuario puede hacer "Cargar Asignaturas" de nuevo si quiere regenerar
        } else {
            showToast(data.message, 'error');
        }
    } catch (e) {
        showToast('Error de conexión: ' + e.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = btnOriginalHTML;
        actualizarBotonGenerar();
    }
}

function resetForm() {
    $$('.input-total').forEach(i => i.value = 0);
    $$('.input-lab').forEach(i => i.checked = false);
    $$('.input-match').forEach(i => i.checked = false);
    $$('.input-desc').forEach(i => i.value = '');
    $$('.match-panel').forEach(p => { p.classList.add('d-none'); p.innerHTML = ''; });
    $$('.match-summary').forEach(s => { s.classList.add('d-none'); s.innerHTML = ''; });
    estado.asignaturas.forEach((_, idx) => actualizarPreview(idx));
    actualizarBotonGenerar();
}

// ============================================
// UTILIDADES
// ============================================
function showToast(message, type = 'info') {
    const bg = { success: 'bg-success', error: 'bg-danger', warning: 'bg-warning', info: 'bg-info' }[type] || 'bg-info';
    const icon = { success: 'bi-check-circle-fill', error: 'bi-x-circle-fill', warning: 'bi-exclamation-triangle-fill', info: 'bi-info-circle-fill' }[type] || 'bi-info-circle-fill';
    const toast = document.createElement('div');
    toast.className = `toast ${bg} text-white align-items-center border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body"><i class="bi ${icon} me-2"></i>${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
    $('#toast-container').appendChild(toast);
    new bootstrap.Toast(toast, { delay: 4000 }).show();
    toast.addEventListener('hidden.bs.toast', () => toast.remove());
}

function setSpinner(show, text = 'Generando horarios...') {
    $('#spinner').classList.toggle('active', show);
    $('#spinner-text').textContent = text;
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}