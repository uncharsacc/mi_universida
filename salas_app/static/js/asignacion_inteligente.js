/**
 * Asignación Inteligente Manual (Admin)
 * Modal UX: malla obligatoria desde header → asignaturas filtradas → validación disponibilidad profe en tiempo real
 * Auto-bloques consecutivos (2 teoría + 1 lab opcional)
 * USA GRID INLINE CON BÚSQUEDA (siempre visible) + CORE COMPARTIDO filterSalas
 */

import { filterSalas, normalize, filterProfesores, normalizeProfe, getProfeMatchScore } from './salaTypeaheadCore.js';

// Estado del modal
let estado = {
    mallaId: null,
    nivel: null,
    anioId: null,
    hojaId: null,
    dia: null,
    bloqueInicioId: null,
    bloquesConsecutivos: [],
    salaTeoriaId: null,
    profesorId: null,
    asignaturaId: null,
    requiereLab: false
};

// Cache de datos
let cache = {
    profesores: [],
    salasTeoria: [],
    asignaturas: []
};

// DOM Elements
const els = {};

// ============================================
// TYPEAHEAD PROFESOR (Modal Añadir Ramo) - DROPDOWN USA CORE COMPARTIDO
// ============================================
function initProfeTypeahead() {
    const select = document.getElementById('ai_profesor_id');
    const input = document.getElementById('ai_profesor_input');
    const dropdown = document.getElementById('ai_profesor_dropdown');
    const itemsContainer = document.getElementById('ai_profesor_items');
    const clearBtn = document.getElementById('ai_profesor_clear');
    const container = document.getElementById('aiProfeContainer');
    const emptyState = dropdown.querySelector('.typeahead-empty');

    if (!select || !input || !dropdown || !itemsContainer) return;

    // Preparar array de profesores para el core (desde itemsContainer DOM)
    const profesores = Array.from(itemsContainer.querySelectorAll('.typeahead-item')).map(btn => ({
        id: btn.dataset.profeId,
        nombre: btn.dataset.profeNombre,
        element: btn
    }));

    let selectedIndex = -1;
    let filteredElements = [];

    function showDropdown() {
        dropdown.style.display = 'block';
        updateFilter('');
    }
    function hideDropdown() {
        dropdown.style.display = 'none';
        selectedIndex = -1;
        filteredElements.forEach(el => el.classList.remove('active'));
    }

    function updateFilter(query) {
        const result = filterProfesores(profesores, query);

        // Reset filteredElements
        filteredElements = [];

        // Actualizar visibilidad - TODOS los items (incluye SIN ASIGNAR) pasan por filterProfesores
        profesores.forEach(profe => {
            const match = result.find(m => m.id === profe.id);
            if (match) {
                profe.element.style.display = 'flex';
                profe.element.dataset.matchScore = match._matchScore;
                filteredElements.push(profe.element);
            } else {
                profe.element.style.display = 'none';
            }
        });

        // Empty state: solo si hay query Y cero resultados visibles
        emptyState.classList.toggle('d-none', !(query !== '' && filteredElements.length === 0));

        // Ordenar por score descendente
        filteredElements.sort((a, b) => (b.dataset.matchScore || 0) - (a.dataset.matchScore || 0));
        selectedIndex = -1;
    }

    function selectItem(item) {
        const profeId = item.dataset.profeId;
        const profeNombre = item.dataset.profeNombre;
        input.value = profeNombre;
        clearBtn.classList.remove('d-none');
        hideDropdown();
        select.value = profeId;
        estado.profesorId = profeId;
        if (profeId !== 'sin_asignar' && estado.bloqueInicioId && estado.anioId) {
            validarDisponibilidadProfesor();
        } else {
            els.disponibilidadFeedback.textContent = '';
            els.disponibilidadFeedback.className = 'form-text';
        }
        validarFormulario();
    }

    function navigate(direction) {
        if (filteredElements.length === 0) return;
        filteredElements.forEach(el => el.classList.remove('active'));
        selectedIndex = direction === 'down'
            ? (selectedIndex + 1) % filteredElements.length
            : (selectedIndex - 1 + filteredElements.length) % filteredElements.length;
        const el = filteredElements[selectedIndex];
        if (el) {
            el.classList.add('active');
            el.scrollIntoView({ block: 'nearest' });
        }
    }

    // Event listeners
    input.addEventListener('focus', showDropdown);
    input.addEventListener('click', showDropdown);
    input.addEventListener('input', e => updateFilter(e.target.value));

    clearBtn.addEventListener('click', e => {
        e.stopPropagation();
        input.value = '';
        clearBtn.classList.add('d-none');
        updateFilter('');
        select.value = '';
        estado.profesorId = null;
        els.disponibilidadFeedback.textContent = '';
        els.disponibilidadFeedback.className = 'form-text';
        validarFormulario();
        input.focus();
    });

    // Click handler delegado en contenedor (para poder cleanup en re-init)
    function handleProfeItemClick(e) {
        const item = e.target.closest('.typeahead-item');
        if (item) selectItem(item);  // Pass DOM element directly (has dataset)
    }

    itemsContainer.addEventListener('click', handleProfeItemClick);
    itemsContainer.addEventListener('mousedown', e => {
        if (e.target.closest('.typeahead-item')) e.preventDefault();
    });

    input.addEventListener('keydown', e => {
        if (dropdown.style.display === 'none') return;
        switch (e.key) {
            case 'Escape': hideDropdown(); input.blur(); break;
            case 'ArrowDown': e.preventDefault(); navigate('down'); break;
            case 'ArrowUp': e.preventDefault(); navigate('up'); break;
            case 'Enter':
                e.preventDefault();
                if (selectedIndex >= 0) {
                    const matchedItem = profesores.find(p => p.element === filteredElements[selectedIndex]);
                    if (matchedItem) selectItem(matchedItem);
                }
                break;
            case 'Tab': hideDropdown(); break;
        }
    });

    document.addEventListener('click', e => { if (!container.contains(e.target)) hideDropdown(); });

    // Exponer API con handler para cleanup
    window.aiProfeTypeahead = { selectItem, updateFilter, _clickHandler: handleProfeItemClick };
}

// ============================================
// SALA TYPEAHEAD INLINE GRID (Modal Añadir Ramo) - USA CORE COMPARTIDO
// ============================================

/**
 * Crea una tarjeta de sala para el grid inline
 */
function createSalaCard(sala) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'sala-card d-inline-flex flex-column align-items-start p-2 border rounded';
    btn.style.cssText = 'min-width: 120px; max-width: 150px; flex: 0 0 auto; cursor: pointer; transition: all 0.15s ease; background: var(--color-surface); border-color: var(--color-border);';
    btn.dataset.salaId = sala.id_sala;
    btn.dataset.salaNombre = sala.nombre_sala;
    btn.dataset.salaTipo = sala.tipo_sala;
    btn.dataset.salaCapacidad = sala.capacidad;
    btn.innerHTML = `
        <span class="fw-medium small" style="color: var(--color-text);">${sala.nombre_sala}</span>
        <small class="text-muted mt-1">${sala.tipo_sala}, Cap: ${sala.capacidad}</small>
    `;
    // Hover effect
    btn.addEventListener('mouseenter', () => {
        btn.style.borderColor = 'var(--color-brand)';
        btn.style.boxShadow = '0 2px 8px rgba(0,0,0,0.08)';
    });
    btn.addEventListener('mouseleave', () => {
        if (!btn.classList.contains('seleccionada')) {
            btn.style.borderColor = 'var(--color-border)';
            btn.style.boxShadow = 'none';
        }
    });
    btn.addEventListener('mousedown', (e) => e.preventDefault());
    return btn;
}

/**
 * Determina el grupo pinned de una sala (lógica EXACTA del template _header_horario.html)
 * Más robusto: usa startsWith y normalización para variaciones de nombre
 */
function getSalaGroup(nombre) {
    const n = nombre.trim().toUpperCase();
    // Piso -3: empieza con "C-3"
    if (n.startsWith('C-3')) return 'piso-3';
    // Piso -1: C-1*, LAB BIO*, RV*, IA*
    if (n.startsWith('C-1') ||
        n.startsWith('LAB BIO') ||
        n.startsWith('RV') ||
        n === 'IA') return 'piso-1';
    // Piso 4: C404, C405
    if (n === 'C404' || n === 'C405') return 'piso4';
    return null; // No pinned
}

/**
 * Pobla el grid inline de salas en el modal (se llama desde cargarSalasTeoria)
 */
function poblarSalaGridInline(salas) {
    const pinnedContainer = document.getElementById('ai_sala_pinned_container');
    const allContainer = document.getElementById('ai_sala_all_container');

    if (!pinnedContainer || !allContainer) {
        console.error('[ERROR] poblarSalaGridInline: contenedores no encontrados');
        return;
    }

    // Contenedores de tarjetas por grupo
    const groupCards = {
        'piso-3': pinnedContainer.querySelector('[data-group-target="piso-3"]'),
        'piso-1': pinnedContainer.querySelector('[data-group-target="piso-1"]'),
        'piso4': pinnedContainer.querySelector('[data-group-target="piso4"]')
    };

    // Limpiar contenedores
    Object.values(groupCards).forEach(c => c && (c.innerHTML = ''));
    allContainer.innerHTML = '';

    // Poblar tarjetas
    salas.forEach(sala => {
        const card = createSalaCard(sala);
        const group = getSalaGroup(sala.nombre_sala);

        if (group && groupCards[group]) {
            card.dataset.pinned = 'true';
            card.dataset.group = group;
            groupCards[group].appendChild(card);
        } else {
            card.dataset.pinned = 'false';
            card.dataset.group = '';
            allContainer.appendChild(card);
        }
    });
}

/**
 * Inicializa el typeahead inline grid para salas en el modal
 * USA LA MISMA LÓGICA PURA (filterSalas) QUE EL HEADER
 */
function initSalaTypeaheadInlineGrid() {
    const input = document.getElementById('ai_sala_input');
    const clearBtn = document.getElementById('ai_sala_clear');
    const pinnedContainer = document.getElementById('ai_sala_pinned_container');
    const allSection = document.getElementById('ai_sala_all_section');
    const allContainer = document.getElementById('ai_sala_all_container');
    const emptyState = document.getElementById('ai_sala_empty');

    if (!input || !pinnedContainer) {
        console.error('[ERROR] initSalaTypeaheadInlineGrid: required elements not found');
        return;
    }

    // 1. LEER salas del DOM (renderizadas por poblarSalaGridInline al cargar)
    const pinnedItems = Array.from(pinnedContainer.querySelectorAll('.sala-card')).map(btn => ({
        id: btn.dataset.salaId,
        nombre: btn.dataset.salaNombre,
        tipo: btn.dataset.salaTipo,
        capacidad: btn.dataset.salaCapacidad,
        pinned: btn.dataset.pinned === 'true',
        group: btn.dataset.group || null,
        element: btn
    }));

    const allItems = Array.from(allContainer?.querySelectorAll('.sala-card') || []).map(btn => ({
        id: btn.dataset.salaId,
        nombre: btn.dataset.salaNombre,
        tipo: btn.dataset.salaTipo,
        capacidad: btn.dataset.salaCapacidad,
        pinned: false,
        group: null,
        element: btn
    }));

    const allSalas = [...pinnedItems, ...allItems];

    function updateFilter(query) {
        const result = filterSalas(allSalas, query);

        // 1. PINNED: filtrar EN LUGAR (ya están visibles en el modal)
        allSalas.forEach(sala => {
            const match = (result.pinned[sala.group]?.find(m => m.id === sala.id)) ||
                          result.all.find(m => m.id === sala.id);
            if (match) {
                sala.element.style.display = 'inline-flex';
                sala.element.dataset.matchScore = match._matchScore;
            } else {
                sala.element.style.display = 'none';
            }
        });

        // 2. Mostrar/ocultar headers de grupo pinned
        document.querySelectorAll('#ai_sala_pinned_container .sala-group').forEach(group => {
            const groupKey = group.dataset.group;
            const hasVisible = result.groupsWithMatches.has(groupKey);
            group.style.display = hasVisible ? 'block' : 'none';
        });

        // 3. Sección "Más salas" (debajo de pinned)
        if (result.hasAnyAll) {
            allSection.classList.remove('d-none');
            allContainer.innerHTML = '';
            result.all.forEach(sala => {
                // filterSalas devuelve objetos con {id, nombre, tipo, capacidad, ...} pero createSalaCard espera {id_sala, nombre_sala, tipo_sala, capacidad}
                const btn = createSalaCard({
                    id_sala: sala.id,
                    nombre_sala: sala.nombre,
                    tipo_sala: sala.tipo,
                    capacidad: sala.capacidad
                });
                btn.dataset.matchScore = sala._matchScore;
                btn.dataset.salaId = sala.id;
                btn.dataset.salaNombre = sala.nombre;
                btn.dataset.salaTipo = sala.tipo;
                btn.dataset.salaCapacidad = sala.capacidad;
                btn.dataset.pinned = 'false';
                // NO addEventListener directo - usa delegación en contenedor padre
                allContainer.appendChild(btn);
            });
        } else {
            allSection.classList.add('d-none');
        }

        // 4. Empty state
        emptyState.classList.toggle('d-none', !(query !== '' && !result.hasAnyPinned && !result.hasAnyAll));

        // 5. Clear button
        clearBtn.classList.toggle('d-none', query === '');
    }

    function selectSala(sala) {
        input.value = sala.nombre;
        clearBtn.classList.remove('d-none');
        document.getElementById('ai_sala_id').value = sala.id;
        estado.salaTeoriaId = sala.id;
        els.salaFeedback.textContent = '';

        // Selección visual
        document.querySelectorAll('.sala-card').forEach(c => c.classList.remove('seleccionada'));
        sala.element.classList.add('seleccionada');

        // Actualizar resumen - sala de teoría
        if (els.bloqueTeoriaSala) {
            els.bloqueTeoriaSala.textContent = `Sala: ${sala.nombre}`;
        }

        validarFormulario();
    }

    function clearSelection() {
        input.value = '';
        clearBtn.classList.add('d-none');
        document.getElementById('ai_sala_id').value = '';
        estado.salaTeoriaId = null;
        els.salaFeedback.textContent = 'Seleccione una sala';
        document.querySelectorAll('.sala-card').forEach(c => c.classList.remove('seleccionada'));
        updateFilter('');
        validarFormulario();
        input.focus();
    }

    // Event listeners
    input.addEventListener('input', e => updateFilter(e.target.value));
    clearBtn.addEventListener('click', e => { e.stopPropagation(); clearSelection(); });

    // Click en tarjetas - DELEGADO en contenedores padre (funciona para pinned Y "Más salas" dinámicas)
    // Usamos una función handler compartida para poder removerla si se reinicializa
    function handleSalaCardClick(e) {
        const card = e.target.closest('.sala-card');
        if (card) {
            const sala = allSalas.find(s => s.element === card);
            if (sala) selectSala(sala);
        }
    }

    pinnedContainer.addEventListener('click', handleSalaCardClick);
    allContainer?.addEventListener('click', handleSalaCardClick);

    // Exponer API (incluye handler para cleanup si se reinicializa)
    window.aiSalaInline = { updateFilter, selectSala, clearSelection, _clickHandler: handleSalaCardClick };

    // Aplicar filtro vacío inicial para mostrar todas las salas pinned
    updateFilter('');
}

// ============================================
// CARGAR SALAS TEORÍA (NO laboratorio)
// ============================================
function cargarSalasTeoria() {
    fetch('/api/salas-teoria/')
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                cache.salasTeoria = data.salas;
                poblarSalaGridInline(data.salas);
                // Inicializar typeahead inline grid (solo la primera vez)
                if (!window.aiSalaInline) {
                    initSalaTypeaheadInlineGrid();
                } else {
                    // Cleanup old click handlers antes de reinicializar
                    const pinnedContainer = document.getElementById('ai_sala_pinned_container');
                    const allContainer = document.getElementById('ai_sala_all_container');
                    if (window.aiSalaInline._clickHandler) {
                        pinnedContainer?.removeEventListener('click', window.aiSalaInline._clickHandler);
                        allContainer?.removeEventListener('click', window.aiSalaInline._clickHandler);
                    }
                    // Re-inicializar completamente (re-lee DOM y re-adjunta handlers)
                    initSalaTypeaheadInlineGrid();
                }
            } else {
                console.error('[ERROR] API error:', data.message);
            }
        })
        .catch(err => console.error('[ERROR] cargarSalasTeoria fetch failed:', err));
}

// ============================================
// INICIALIZACIÓN
// ============================================
let initDone = false;

function init(config) {
    // Prevent double initialization (MaxListenersExceededWarning fix)
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;

    // Guardar referencias DOM
    els.form = document.getElementById('formAsignacionInteligente');
    els.mallaSelect = document.getElementById('ai_malla_id');
    els.mallaHidden = document.getElementById('ai_malla_id_hidden');
    els.nivelInput = document.getElementById('ai_nivel');
    els.anioInput = document.getElementById('ai_anio');
    els.asignaturaSelect = document.getElementById('ai_asignatura_id');
    els.profesorSelect = document.getElementById('ai_profesor_id');
    els.salaTeoriaInput = document.getElementById('ai_sala_id');
    els.salaFeedback = document.getElementById('ai_sala_feedback');
    els.requiereLabCheckbox = document.getElementById('ai_requiere_lab');
    els.disponibilidadFeedback = document.getElementById('ai_disponibilidad_feedback');
    els.btnConfirmar = document.getElementById('btnConfirmarInteligente');

    // Nuevos elementos del resumen rediseñado
    els.bloqueTeoriaResumen = document.getElementById('ai_bloque_teoria_resumen');
    els.bloqueTeoriaSala = document.getElementById('ai_bloque_teoria_sala');
    els.bloqueLabResumen = document.getElementById('ai_bloque_lab_resumen');
    els.bloqueLabSala = document.getElementById('ai_bloque_lab_sala');
    els.bloqueLabSummary = document.getElementById('ai_bloque_lab_summary');
    els.labToggleCard = document.getElementById('aiLabToggleCard');

    // Event listeners
    els.form.addEventListener('submit', handleSubmit);
    els.mallaSelect.addEventListener('change', onMallaChange);
    els.asignaturaSelect.addEventListener('change', onAsignaturaChange);
    els.profesorSelect.addEventListener('change', onProfesorChange);
    els.requiereLabCheckbox.addEventListener('change', onLabChange);

    // Choice card click handler (shadcn/ui pattern - sincroniza con checkbox)
    // Usamos mousedown + click para evitar doble disparo al clicar el switch nativo
    if (els.labToggleCard) {
        let cardClickSuppressed = false;

        // Cleanup previous handlers if any (re-init safety)
        if (els.labToggleCard._clickHandler) {
            els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
            els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
        }
        const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
        if (switchWrapper && switchWrapper._mousedownHandler) {
            switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
        }

        // Si el mousedown ocurre dentro del wrapper del switch, suprimimos el click posterior en la card
        if (switchWrapper) {
            const mousedownHandler = (e) => {
                cardClickSuppressed = true;
            };
            switchWrapper._mousedownHandler = mousedownHandler;
            switchWrapper.addEventListener('mousedown', mousedownHandler);
        }

        const clickHandler = (e) => {
            if (cardClickSuppressed) {
                cardClickSuppressed = false;
                return;
            }
            els.requiereLabCheckbox.checked = !els.requiereLabCheckbox.checked;
            els.requiereLabCheckbox.dispatchEvent(new Event('change', { bubbles: true }));
        };
        const keydownHandler = (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                els.requiereLabCheckbox.checked = !els.requiereLabCheckbox.checked;
                els.requiereLabCheckbox.dispatchEvent(new Event('change', { bubbles: true }));
            }
        };
        els.labToggleCard._clickHandler = clickHandler;
        els.labToggleCard._keydownHandler = keydownHandler;
        els.labToggleCard.addEventListener('click', clickHandler);
        els.labToggleCard.addEventListener('keydown', keydownHandler);
    }

    // Inicializar estado profesor VACÍO (usuario elige: buscar profe o dejar sin asignar)
    estado.profesorId = null;
    if (els.profesorSelect) els.profesorSelect.value = '';

    // Inicializar estado laboratorio desde checkbox (sync visual + resumen)
    estado.requiereLab = els.requiereLabCheckbox?.checked ?? false;
    actualizarResumenBloques();

    // Mostrar/ocultar bloques de reserva solo si: Lab ON + asignatura seleccionada + tiene_reserva
    const labSwitch = document.getElementById('ai_requiere_lab');
    const reservasBox = document.getElementById('aiReservasContainer');
    const asigSelect = document.getElementById('ai_asignatura_id');

    const syncReservas = () => {
        if (!reservasBox || !labSwitch || !asigSelect) {
            return;
        }
        const selectedOpt = asigSelect.options[asigSelect.selectedIndex];
        const tieneAsignatura = Boolean(asigSelect.value);
        const tieneReserva = selectedOpt && selectedOpt.dataset && selectedOpt.dataset.tieneReserva === 'true';
        const mostrar = labSwitch.checked && tieneAsignatura && tieneReserva;

        reservasBox.classList.toggle('d-none', !mostrar);
        if (!mostrar) {
            const numRes = document.getElementById('ai_num_reservas');
            if (numRes) {
                numRes.value = 0;
            }
        }
    };

    if (labSwitch) {
        labSwitch.addEventListener('change', syncReservas);
    }
    if (asigSelect) {
        asigSelect.addEventListener('change', syncReservas);
    }
    window.aiSyncReservas = syncReservas;
    syncReservas();

    // Cargar profesores y salas al inicio
    cargarProfesores();
    cargarSalasTeoria();

    // Poblar modal's malla select con las mismas opciones del header
    const filtroMallaHeader = document.getElementById('filtroMalla');
    if (filtroMallaHeader && els.mallaSelect) {
        // Copiar opciones del header al modal (excepto la primera placeholder)
        Array.from(filtroMallaHeader.options).forEach(opt => {
            if (opt.value) { // saltar el placeholder "-- Seleccionar malla --"
                const newOpt = document.createElement('option');
                newOpt.value = opt.value;
                newOpt.textContent = opt.textContent;
                els.mallaSelect.appendChild(newOpt);
            }
        });
    }

    // Escuchar cambios en el filtro de malla del header
    if (filtroMallaHeader) {
        filtroMallaHeader.addEventListener('change', () => {
            const mallaId = filtroMallaHeader.value;
            if (mallaId) {
                sessionStorage.setItem('malla_filtro_activa', mallaId);
            } else {
                sessionStorage.removeItem('malla_filtro_activa');
            }
            sincronizarMallaHeader(mallaId);
        });
    }

    // Sincronizar al cargar - NO auto-seleccionar, dejar vacío
    const mallaActiva = sessionStorage.getItem('malla_filtro_activa');
    if (mallaActiva && filtroMallaHeader) {
        filtroMallaHeader.value = mallaActiva;
        sincronizarMallaHeader(mallaActiva);
    }

    // initProfeTypeahead se llama desde cargarProfesores() tras poblar DOM (async)
    // initSalaTypeaheadInlineGrid se llama desde cargarSalasTeoria después de poblar el grid
}

// ============================================
// ABRIR MODAL (llamado desde botón en celda)
// ============================================
function abrirModalAsignacionInteligente(bloqueId, dia, hora, hojaId) {
    // Guardar datos de la celda
    estado.hojaId = hojaId;
    estado.dia = dia;
    estado.bloqueInicioId = parseInt(bloqueId);

    // Calcular bloques consecutivos
    estado.bloquesConsecutivos = calcularBloquesConsecutivos(estado.bloqueInicioId);

    // Actualizar UI de info
    const infoEl = document.getElementById('infoAsignacionInteligente');
    if (infoEl) {
        const b1 = estado.bloquesConsecutivos[0];
        const b2 = estado.bloquesConsecutivos[1];
        infoEl.innerText = `ASIGNANDO: ${dia} - ${hora} (Teoría: ${b1?.etiqueta || '—'} + ${b2?.etiqueta || '—'})`;
    }

    // Actualizar resumen visual
    actualizarResumenBloques();

    // Sincronizar malla INMEDIATAMENTE si ya hay una en el header (no esperar al fetch)
    const mallaHeader = document.getElementById('filtroMalla');
    if (mallaHeader && mallaHeader.value) {
        sincronizarMallaHeader(mallaHeader.value);
    }

    // Obtener año y nivel desde la hoja (necesita fetch)
    fetch(`/api/hoja-info/?hoja_id=${hojaId}`)
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                estado.anioId = data.anio_id;
                estado.nivel = data.nivel;
                els.anioInput.value = data.anio;
                els.nivelInput.value = `${data.nivel}° Nivel`;

                // Re-sincronizar por si el nivel cambió las asignaturas disponibles
                if (mallaHeader && mallaHeader.value) {
                    sincronizarMallaHeader(mallaHeader.value);
                }
                // Actualizar resumen de lab si está activo (ahora tenemos anioId)
                if (estado.requiereLab) actualizarResumenBloques();
            }
        })
        .catch(err => console.error('Error cargando info hoja:', err));

    // Mostrar modal
    const modalEl = document.getElementById('modalAsignacionInteligente');
    if (modalEl) {
        const modal = new bootstrap.Modal(modalEl);
        modal.show();
    } else {
        console.error('[ERROR] modalAsignacionInteligente NOT FOUND in DOM!');
    }

    // Validar estado del botón (después de sincronizar malla)
    validarFormulario();
}

// ============================================
// SINCRONIZAR MALLA DESDE HEADER
// ============================================
function sincronizarMallaHeader(mallaId) {
    estado.mallaId = mallaId ? parseInt(mallaId) : null;

    if (els.mallaSelect) {
        els.mallaSelect.value = mallaId || '';
        els.mallaSelect.disabled = !mallaId;
    }

    // Actualizar hidden input para envío al backend
    if (els.mallaHidden) {
        els.mallaHidden.value = mallaId || '';
    }

    // Habilitar/deshabilitar asignaturas
    els.asignaturaSelect.disabled = !estado.mallaId;
    if (!estado.mallaId) {
        els.asignaturaSelect.innerHTML = '<option value="">Primero seleccione malla en el header</option>';
        els.asignaturaSelect.value = '';
        estado.asignaturaId = null;
    } else {
        cargarAsignaturasMallaNivel(estado.mallaId, estado.nivel);
    }

    validarFormulario();
}

// ============================================
// CARGAR ASIGNATURAS DE MALLA + NIVEL
// ============================================
function cargarAsignaturasMallaNivel(mallaId, nivel) {
    if (!mallaId || !nivel) return;

    fetch(`/api/asignaturas-malla/?malla_id=${mallaId}&nivel=${nivel}`)
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                cache.asignaturas = data.asignaturas;
                renderAsignaturas(data.asignaturas);
            }
        })
        .catch(err => console.error('Error cargando asignaturas:', err));
}

function renderAsignaturas(asignaturas) {
    els.asignaturaSelect.innerHTML = '<option value="">Seleccione asignatura...</option>';
    asignaturas.forEach(a => {
        const nombreUpper = (a.nombre || '').toUpperCase();
        // Ocultar asignaturas de reserva (Reserva) / (R) para que queden ligadas al curso principal
        if (nombreUpper.includes('(RESERVA)') || nombreUpper.endsWith('(R)')) {
            return;
        }
        const opt = document.createElement('option');
        opt.value = a.id;
        opt.textContent = `${a.codigo} - ${a.nombre}`;
        opt.dataset.tieneReserva = a.tiene_reserva ? 'true' : 'false';
        els.asignaturaSelect.appendChild(opt);
    });
    els.asignaturaSelect.disabled = false;
}

// ============================================
// CARGAR PROFESORES
// ============================================
function cargarProfesores() {
    fetch('/api/profesores-disponibles/')
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                cache.profesores = data.profesores;
                renderProfesores(data.profesores);
                // Re-inicializar typeahead SIEMPRE tras renderizar DOM (fix: renderProfesores recrea elementos)
                // Cleanup old click handlers si existen
                const itemsContainer = document.getElementById('ai_profesor_items');
                if (window.aiProfeTypeahead?._clickHandler) {
                    itemsContainer?.removeEventListener('click', window.aiProfeTypeahead._clickHandler);
                }
                initProfeTypeahead();
            }
        })
        .catch(err => console.error('Error cargando profesores:', err));
}

function renderProfesores(profesores) {
    // Select oculto: opción vacía por defecto + SIN ASIGNAR + profesores
    els.profesorSelect.innerHTML = '<option value="">-- Seleccionar --</option><option value="sin_asignar">SIN ASIGNAR</option>';
    profesores.forEach(p => {
        const opt = document.createElement('option');
        opt.value = p.id_usuario;
        opt.textContent = p.nombre_completo;
        opt.dataset.email = p.email || '';
        els.profesorSelect.appendChild(opt);
    });

    // Poblar typeahead dropdown
    const itemsContainer = document.getElementById('ai_profesor_items');
    if (itemsContainer) {
        itemsContainer.innerHTML = '';
        // Opción SIN ASIGNAR al principio
        const sinAsignar = document.createElement('button');
        sinAsignar.type = 'button';
        sinAsignar.className = 'dropdown-item typeahead-item align-items-center px-3 py-2';
        sinAsignar.style.display = 'flex';
        sinAsignar.dataset.profeId = 'sin_asignar';
        sinAsignar.dataset.profeNombre = 'sin asignar';
        sinAsignar.innerHTML = '<i class="bi bi-dash-circle me-2"></i> SIN ASIGNAR';
        sinAsignar.addEventListener('click', () => window.aiProfeTypeahead.selectItem(sinAsignar));
        sinAsignar.addEventListener('mousedown', (e) => e.preventDefault());
        itemsContainer.appendChild(sinAsignar);

        profesores.forEach(p => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'dropdown-item typeahead-item align-items-center px-3 py-2';
            btn.style.display = 'flex'; // controlado por JS, sin d-flex (evita !important conflict)
            btn.dataset.profeId = p.id_usuario;
            btn.dataset.profeNombre = p.nombre_completo;
            btn.textContent = p.nombre_completo;
            btn.addEventListener('click', () => window.aiProfeTypeahead.selectItem(btn));
            btn.addEventListener('mousedown', (e) => e.preventDefault());
            itemsContainer.appendChild(btn);
        });
    }
}

// Exponer API global
window.asignacionInteligente = {
    init: init,
    sincronizarMalla: sincronizarMallaHeader
};

// ============================================
// EVENT HANDLERS
// ============================================
function onMallaChange() {
    estado.mallaId = els.mallaSelect.value ? parseInt(els.mallaSelect.value) : null;
    // Actualizar hidden input para envío al backend
    if (els.mallaHidden) {
        els.mallaHidden.value = els.mallaSelect.value || '';
    }
    if (estado.mallaId && estado.nivel) {
        cargarAsignaturasMallaNivel(estado.mallaId, estado.nivel);
    } else {
        els.asignaturaSelect.innerHTML = '<option value="">Primero seleccione malla en el header</option>';
        els.asignaturaSelect.disabled = true;
    }
    estado.asignaturaId = null;
    validarFormulario();
}

function onAsignaturaChange() {
    estado.asignaturaId = els.asignaturaSelect.value ? parseInt(els.asignaturaSelect.value) : null;
    validarFormulario();
}

function onProfesorChange() {
    estado.profesorId = els.profesorSelect.value;
    if (estado.profesorId !== 'sin_asignar' && estado.bloqueInicioId && estado.anioId) {
        validarDisponibilidadProfesor();
    } else {
        els.disponibilidadFeedback.textContent = '';
        els.disponibilidadFeedback.className = 'form-text';
    }
    // Actualizar preview de lab si está activo (el profesor afecta disponibilidad)
    if (estado.requiereLab) {
        calcularLabPreview();
    }
    validarFormulario();
}

let labPreviewAbortController = null;

function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;

    // Cancelar preview pendiente si se apaga
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort();
        labPreviewAbortController = null;
    }

    // Sync toggle card visual state (shadcn/ui pattern: data-state + .active class)
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        if (estado.requiereLab) {
            els.labToggleCard.classList.add('active');
        } else {
            els.labToggleCard.classList.remove('active');
        }
    }

    actualizarResumenBloques();
}

// ============================================
// VALIDAR DISPONIBILIDAD PROFESOR (TIEMPO REAL)
// ============================================
function validarDisponibilidadProfesor() {
    const profesorId = estado.profesorId;
    if (!profesorId || profesorId === 'sin_asignar') {
        els.disponibilidadFeedback.textContent = '';
        els.disponibilidadFeedback.className = 'form-text';
        return;
    }

    fetch('/api/validar-disponibilidad/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify({
            profesor_id: profesorId,
            dia: estado.dia,
            bloque_inicio_id: estado.bloqueInicioId,
            anio_id: estado.anioId
        })
    })
    .then(r => r.json())
    .then(data => {
        if (data.status === 'ok') {
            if (data.disponible) {
                els.disponibilidadFeedback.innerHTML = `<i class="bi bi-check-circle-fill text-success me-1"></i> <strong>Disponible</strong> en ${data.bloques_requeridos.join(' y ')}`;
                els.disponibilidadFeedback.className = 'form-text text-success';
            } else {
                els.disponibilidadFeedback.innerHTML = `<i class="bi bi-x-circle-fill text-danger me-1"></i> <strong>No disponible</strong> en ${data.bloques_requeridos.join(' o ')}`;
                els.disponibilidadFeedback.className = 'form-text text-danger';
            }
        }
    })
    .catch(err => {
        console.error('Error validando disponibilidad:', err);
        els.disponibilidadFeedback.textContent = 'Error validando disponibilidad';
        els.disponibilidadFeedback.className = 'form-text text-warning';
    });
}

// ============================================
// CALCULAR BLOQUES CONSECUTIVOS
// ============================================
function calcularBloquesConsecutivos(bloqueInicioId) {
    // Intentar primero con variable global (si existe)
    let bloques = window.bloquesHorarios || [];

    // Si no existe, leerlos del DOM de la tabla del horario (primera columna del tbody)
    if (bloques.length === 0) {
        // Las celdas de la primera columna tienen data-bloque en el td padre
        const filas = document.querySelectorAll('tbody tr');
        bloques = Array.from(filas).map((tr, i) => {
            const primeraTd = tr.querySelector('td:first-child');
            const texto = primeraTd ? primeraTd.textContent.trim() : '';
            // Extraer hora de "08:30 - 09:15"
            const horaMatch = texto.match(/(\d{2}:\d{2})/);
            // El id_bloque está en data-bloque de las celdas de esa fila
            const celdaConBloque = tr.querySelector('[data-bloque]');
            const idBloque = celdaConBloque ? parseInt(celdaConBloque.dataset.bloque) : i + 1;
            return {
                id_bloque: idBloque,
                etiqueta: texto || `Bloque ${idBloque}`,
                hora_inicio: horaMatch ? horaMatch[1] : ''
            };
        });
    }

    const idx = bloques.findIndex(b => b.id_bloque === parseInt(bloqueInicioId));
    if (idx >= 0 && idx + 1 < bloques.length) {
        return [bloques[idx], bloques[idx + 1]];
    }
    return [];
}

// ============================================
// ACTUALIZAR RESUMEN VISUAL (con preview dinámico de laboratorio)
// ============================================
function actualizarResumenBloques() {
    const b1 = estado.bloquesConsecutivos[0];
    const b2 = estado.bloquesConsecutivos[1];

    // Actualizar bloque Teoría (nuevo panel)
    if (els.bloqueTeoriaResumen) {
        if (b1 && b2) {
            els.bloqueTeoriaResumen.textContent = `${b1.etiqueta} + ${b2.etiqueta}`;
        } else if (b1) {
            els.bloqueTeoriaResumen.textContent = b1.etiqueta;
        } else {
            els.bloqueTeoriaResumen.textContent = '—';
        }
    }
    if (els.bloqueTeoriaSala) {
        els.bloqueTeoriaSala.textContent = estado.salaTeoriaId ? `Sala: ${document.getElementById('ai_sala_input')?.value || '—'}` : '';
    }

    // Actualizar bloque Laboratorio (nuevo panel)
    if (estado.requiereLab) {
        if (els.bloqueLabSummary) {
            els.bloqueLabSummary.style.display = 'flex';
        }
        if (els.bloqueLabResumen) {
            els.bloqueLabResumen.textContent = 'Calculando...';
        }
        if (els.bloqueLabSala) {
            els.bloqueLabSala.textContent = '';
        }
        // Actualizar toggle card visual state (shadcn/ui pattern)
        if (els.labToggleCard) {
            els.labToggleCard.setAttribute('data-state', 'on');
            els.labToggleCard.classList.add('active');
        }
        calcularLabPreview();
    } else {
        if (els.bloqueLabSummary) {
            els.bloqueLabSummary.style.display = 'none';
        }
        if (els.bloqueLabResumen) {
            els.bloqueLabResumen.textContent = 'No incluido';
        }
        if (els.bloqueLabSala) {
            els.bloqueLabSala.textContent = '';
        }
        // Actualizar toggle card visual state
        if (els.labToggleCard) {
            els.labToggleCard.setAttribute('data-state', 'off');
            els.labToggleCard.classList.remove('active');
        }
    }
}

/**
 * Calcula qué día y bloque usaría el algoritmo para el laboratorio
 * Replica la lógica de _buscar_sala_lab_libre y _buscar_bloque_lab_libre del backend
 */
async function calcularLabPreview() {
    if (!estado.hojaId || !estado.dia || !estado.anioId || !estado.bloquesConsecutivos.length) {
        if (els.bloqueLabResumen) els.bloqueLabResumen.textContent = 'Pendiente';
        return;
    }

    // Cancelar request anterior si existe
    if (labPreviewAbortController) {
        labPreviewAbortController.abort();
    }
    labPreviewAbortController = new AbortController();

    // Construir URL con profesor_id si hay uno seleccionado (y no es "sin_asignar")
    let url = `/api/lab-preview/?hoja_id=${estado.hojaId}&dia=${estado.dia}&bloque_inicio_id=${estado.bloqueInicioId}&anio_id=${estado.anioId}`;
    if (estado.profesorId && estado.profesorId !== 'sin_asignar') {
        url += `&profesor_id=${estado.profesorId}`;
    }

    try {
        const response = await fetch(url, {
            signal: labPreviewAbortController.signal
        });
        const data = await response.json();
        if (data.status === 'ok' && data.preview) {
            // Actualizar nuevos elementos del resumen - SIN debug "[Caso C]"
            if (els.bloqueLabResumen) {
                els.bloqueLabResumen.textContent = `${data.preview.dia} - ${data.preview.bloque_etiqueta} (Auto)`;
            }
            if (els.bloqueLabSala && data.preview.sala) {
                els.bloqueLabSala.textContent = `Sala: ${data.preview.sala}`;
            }
        } else {
            if (els.bloqueLabResumen) {
                els.bloqueLabResumen.textContent = data.message || 'Sin disponibilidad';
            }
            if (els.bloqueLabSala) {
                els.bloqueLabSala.textContent = '';
            }
        }
    } catch (err) {
        if (err.name === 'AbortError') return; // Ignorar abortados
        console.warn('Lab preview failed:', err);
        if (els.bloqueLabResumen) {
            els.bloqueLabResumen.textContent = 'Error al calcular';
        }
        if (els.bloqueLabSala) {
            els.bloqueLabSala.textContent = '';
        }
    }
}

// ============================================
// VALIDAR FORMULARIO COMPLETO
// ============================================
function validarFormulario() {
    // profesorId es OPCIONAL (null = sin asignar, válido)
    const valido = estado.mallaId &&
                   estado.asignaturaId &&
                   estado.salaTeoriaId &&
                   estado.bloquesConsecutivos.length === 2;

    els.btnConfirmar.disabled = !valido;
}

// ============================================
// HANDLE SUBMIT
// ============================================
async function handleSubmit(e) {
    e.preventDefault();

    if (els.btnConfirmar.disabled) return;

    els.btnConfirmar.disabled = true;
    els.btnConfirmar.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Creando...';

    // Usar FormData del formulario para incluir automáticamente todos los campos (incluyendo malla_id hidden)
    const formData = new FormData(els.form);
    // Asegurar que los campos de estado también vayan (por si no están en el form)
    formData.set('hoja_id', estado.hojaId);
    formData.set('bloque_inicio_id', estado.bloqueInicioId);
    formData.set('dia', estado.dia);
    formData.set('asignatura_id', estado.asignaturaId);
    formData.set('profesor_id', estado.profesorId);
    formData.set('sala_id', estado.salaTeoriaId);
    formData.set('requiere_lab', estado.requiereLab);
    formData.set('num_reservas', estado.requiereLab ? (document.getElementById('ai_num_reservas')?.value || '0') : '0');
    formData.set('malla_id', estado.mallaId);

    try {
        const response = await fetch('/asignacion-inteligente/', {
            method: 'POST',
            body: formData,
            headers: { 'X-CSRFToken': getCsrfToken() }
        });

        // Validar response.ok ANTES de parsear JSON (evita "Unexpected token '<'" si server devuelve HTML error)
        if (!response.ok) {
            const text = await response.text();
            console.error('Server error:', response.status, text);
            throw new Error(`Error del servidor (${response.status}): ${text.slice(0, 200)}`);
        }

        const data = await response.json();

        if (data.status === 'ok') {
            showToast(data.message, 'success');
            // Cerrar modal
            const modalEl = document.getElementById('modalAsignacionInteligente');
            if (modalEl) bootstrap.Modal.getInstance(modalEl).hide();
            // Recargar página para ver cambios
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast(data.message || 'Error creando asignación', 'error');
        }
    } catch (err) {
        console.error('Error:', err);
        showToast('Error de conexión: ' + err.message, 'error');
    } finally {
        els.btnConfirmar.disabled = false;
        els.btnConfirmar.innerHTML = '<i class="bi bi-check-lg me-1"></i> Guardar Asignación';
    }
}

// ============================================
// UTILIDADES
// ============================================
function getCsrfToken() {
    return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
}

function showToast(message, type = 'info') {
    const bg = { success: 'bg-success', error: 'bg-danger', warning: 'bg-warning', info: 'bg-info' }[type] || 'bg-info';
    const icon = { success: 'bi-check-circle-fill', error: 'bi-x-circle-fill', warning: 'bi-exclamation-triangle-fill', info: 'bi-info-circle-fill' }[type] || 'bi-info-circle-fill';

    const container = document.getElementById('contenedor-mensajes') || document.body;
    const toast = document.createElement('div');
    toast.className = `toast ${bg} text-white align-items-center border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body"><i class="bi ${icon} me-2"></i>${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
    container.appendChild(toast);
    new bootstrap.Toast(toast, { delay: 3000 }).show();
    toast.addEventListener('hidden.bs.toast', () => toast.remove());
}

// Exponer funciones globalmente para onclick inline
window.abrirModalAsignacionInteligente = abrirModalAsignacionInteligente;
window.asignacionInteligente = window.asignacionInteligente || {};
window.asignacionInteligente.init = init;
window.asignacionInteligente.sincronizarMalla = sincronizarMallaHeader;

// Auto-inicializar al cargar el módulo (solo admin) — SINGLE INIT
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else {
        init({});
    }
}