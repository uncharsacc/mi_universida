/**
 * Horario Principal - JavaScript Module
 * Funcionalidad para modales, filtros, disponibilidad, reservas y DRAG & DROP
 */

// ============================================
// DATOS GLOBALES (se inyectan desde template)
// ============================================
let edificiosData = {};
let anioActualId = null;
let csrfToken = '';
let urls = {};

// ============================================
// DRAG & DROP - Estado
// ============================================
let draggedElement = null;
let dragGhost = null;

// ============================================
// INICIALIZACIÓN
// ============================================
export function init(config) {
    edificiosData = config.edificiosData || {};
    anioActualId = config.anioActualId;
    csrfToken = config.csrfToken;
    urls = config.urls || {};
    const esVistaSoloSala = config.esVistaSoloSala || false;

    // Auto-ocultar mensajes Django tras 4s
    setTimeout(() => {
        document.querySelectorAll('.alert.mensaje-django').forEach(alert => {
            alert.style.transition = 'opacity 0.5s ease';
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 500);
        });
    }, 4000);

    // Si estamos en modo "solo ver sala", deshabilitar interacciones de reserva
    if (esVistaSoloSala) {
        document.body.classList.add('modo-solo-sala');
        // Ocultar botones de reserva en todas las celdas
        document.querySelectorAll('.btn-reserva, .btn-crear-normal').forEach(btn => {
            btn.style.display = 'none';
        });
    }

    // Inicializar Drag & Drop para administradores y secretarios
    // (también cuando admin ve horario de profesor específico)
    const esAdminOSecretario = document.body.classList.contains('modo-admin');
    if (esAdminOSecretario) {
        // Pequeño delay para asegurar que el DOM esté listo
        setTimeout(initDragAndDrop, 100);
    }

    // Inicializar typeaheads para admin/secretario (con delay para DOM ready)
    setTimeout(() => {
        initSalaTypeaheadDropdown();  // Nueva versión usando core compartido
        initProfeTypeahead();
    }, 150);

    // Aplicar filtro de malla si viene en URL o en sessionStorage (para mantener tras recarga)
    const mallaSelect = document.getElementById('filtroMalla');
    if (mallaSelect) {
        // 1. Prioridad: parámetro URL ?malla_id=
        const urlParams = new URLSearchParams(window.location.search);
        const mallaIdUrl = urlParams.get('malla_id');

        // 2. Fallback: sessionStorage (guardado al cambiar el select)
        const mallaIdSession = sessionStorage.getItem('filtroMallaId');

        // 3. Valor actual del select (si el template lo marcó selected)
        const mallaIdSelect = mallaSelect.value;

        const mallaIdAplicar = mallaIdUrl || mallaIdSelect || mallaIdSession;
        if (mallaIdAplicar) {
            mallaSelect.value = mallaIdAplicar;
            sessionStorage.setItem('filtroMallaId', mallaIdAplicar);
            // Pequeño delay para que el DOM de ramos esté renderizado
            setTimeout(() => filtrarPorMalla(mallaIdAplicar), 50);
        }

        // Guardar en sessionStorage cada vez que cambie el select
        mallaSelect.addEventListener('change', () => {
            if (mallaSelect.value) {
                sessionStorage.setItem('filtroMallaId', mallaSelect.value);
            } else {
                sessionStorage.removeItem('filtroMallaId');
            }
        });
    }
}

// ============================================
// DRAG & DROP - Inicialización
// ============================================
function initDragAndDrop() {
    const ramos = document.querySelectorAll('.ramo-minimizada');
    const celdas = document.querySelectorAll('.celda-reserva');

    // Hacer ramos arrastrables
    ramos.forEach((ramo, idx) => {
        const asignacionId = ramo.dataset.asignacionId;
        if (!asignacionId) {
            console.warn('[DragDrop] Ramo sin data-asignacion-id:', ramo);
        }
        ramo.setAttribute('draggable', 'true');
        ramo.addEventListener('dragstart', handleDragStart);
        ramo.addEventListener('dragend', handleDragEnd);
        // Visual feedback
        ramo.style.cursor = 'grab';
    });

    // Configurar celdas como drop zones
    celdas.forEach(celda => {
        celda.addEventListener('dragover', handleDragOver);
        celda.addEventListener('dragleave', handleDragLeave);
        celda.addEventListener('drop', handleDrop);
    });
}

function handleDragStart(e) {
    draggedElement = e.target;
    e.target.classList.add('dragging');
    e.target.style.opacity = '0.4';
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', e.target.dataset.asignacionId || '');

    // Crear ghost visual
    dragGhost = e.target.cloneNode(true);
    dragGhost.style.position = 'absolute';
    dragGhost.style.top = '-1000px';
    dragGhost.style.opacity = '0.5';
    dragGhost.style.pointerEvents = 'none';
    dragGhost.style.zIndex = '9999';
    document.body.appendChild(dragGhost);
    e.dataTransfer.setDragImage(dragGhost, 50, 20);

    // Resaltar celdas válidas como drop targets
    document.querySelectorAll('.celda-reserva').forEach(c => c.classList.add('drop-target-active'));
}

function handleDragEnd(e) {
    e.target.classList.remove('dragging');
    e.target.style.opacity = '';
    document.querySelectorAll('.celda-reserva.drag-over').forEach(c => c.classList.remove('drag-over'));
    document.querySelectorAll('.celda-reserva.drop-target-active').forEach(c => c.classList.remove('drop-target-active'));
    if (dragGhost && dragGhost.parentNode) {
        dragGhost.parentNode.removeChild(dragGhost);
    }
    draggedElement = null;
    dragGhost = null;
}

function handleDragOver(e) {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';

    const celda = e.currentTarget;
    if (!celda.classList.contains('drag-over')) {
        celda.classList.add('drag-over');
    }
}

function handleDragLeave(e) {
    const celda = e.currentTarget;
    // Solo remover si realmente salimos de la celda (no de un hijo)
    if (!celda.contains(e.relatedTarget)) {
        celda.classList.remove('drag-over');
    }
}

async function handleDrop(e) {
    e.preventDefault();
    const celda = e.currentTarget;
    celda.classList.remove('drag-over');

    if (!draggedElement) return;

    // Guardar referencia ANTES del async (dragEnd la limpia)
    const elementoAMover = draggedElement;
    const asignacionId = elementoAMover.dataset.asignacionId;
    const nuevoDia = celda.dataset.dia;
    const nuevoBloqueId = celda.dataset.bloque;

    if (!asignacionId || !nuevoDia || !nuevoBloqueId) {
        console.error('Datos incompletos para mover:', { asignacionId, nuevoDia, nuevoBloqueId });
        return;
    }

    // Obtener día y bloque actual del elemento arrastrado
    const celdaActual = elementoAMover.closest('.celda-reserva');
    const diaActual = celdaActual?.dataset?.dia;
    const bloqueActual = celdaActual?.dataset?.bloque;

    // Si es la misma posición, no hacer nada
    if (diaActual === nuevoDia && bloqueActual === nuevoBloqueId) {
        return;
    }

    // Confirmar movimiento
    const cursoNombre = elementoAMover.querySelector('strong')?.textContent || 'esta clase';
    if (!confirm(`¿Mover "${cursoNombre}" de ${diaActual} (bloque ${bloqueActual}) a ${nuevoDia} (bloque ${nuevoBloqueId})?`)) {
        return;
    }

    try {
        console.log('[DragDrop] Enviando POST a /horario/mover-asignacion/', { asignacionId, nuevoDia, nuevoBloqueId, csrfToken: csrfToken?.substring(0, 10) });
        const response = await fetch('/horario/mover-asignacion/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                asignacion_id: asignacionId,
                nuevo_dia: nuevoDia,
                nuevo_bloque_id: nuevoBloqueId
            })
        });

        console.log('[DragDrop] Response status:', response.status);
        const data = await response.json();
        console.log('[DragDrop] Response data:', data);

        if (data.status === 'ok') {
            // Mover todos los bloques que movió el servidor (la pieza arrastrada y sus parejas)
            const movidos = data.moved || [];
            if (movidos.length > 0) {
                movidos.forEach(m => {
                    const el = document.querySelector(`.ramo-minimizada[data-asignacion-id="${m.id}"]`);
                    const celdaDestino = document.querySelector(`.celda-reserva[data-dia="${m.dia}"][data-bloque="${m.bloque_id}"] .contenedor-celda-admin`);
                    if (el && celdaDestino) {
                        celdaDestino.appendChild(el);
                    }
                });
            } else {
                // Fallback si el servidor no devolvió lista moved
                const contenedorDestino = celda.querySelector('.contenedor-celda-admin');
                if (contenedorDestino && elementoAMover && elementoAMover.nodeType === Node.ELEMENT_NODE) {
                    contenedorDestino.appendChild(elementoAMover);
                } else {
                    console.warn('[DragDrop] Elemento no válido para mover visualmente');
                }
            }
            showToast('Clase movida correctamente', 'success');
        } else {
            showToast('Error al mover: ' + (data.message || 'Error desconocido'), 'error');
        }
    } catch (error) {
        console.error('Error al mover asignación:', error);
        showToast('Error de conexión: ' + error.message, 'error');
    }
}

// Toast notification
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

// ============================================
// MODAL RESERVA MANUAL (Profesor)
// ============================================
export function prepararReserva(bloqueId, dia, hora) {
    document.getElementById('bloque_id').value = bloqueId;
    document.getElementById('dia_nombre').value = dia;
    const infoEl = document.getElementById('infoReserva');
    if (infoEl) infoEl.innerText = dia + ' - ' + hora;
    document.getElementById('sala_seleccionada_id').value = '';
    const btnConfirmar = document.getElementById('btnConfirmar');
    if (btnConfirmar) btnConfirmar.disabled = true;
    document.querySelectorAll('.item-sala .sala-card').forEach(c => c.classList.remove('seleccionada'));
}

export function seleccionarSala(card, id) {
    const inputSala = document.getElementById('sala_seleccionada_id');
    const btnConfirmar = document.getElementById('btnConfirmar');
    if (card.classList.contains('seleccionada')) {
        card.classList.remove('seleccionada');
        inputSala.value = '';
        btnConfirmar.disabled = true;
    } else {
        document.querySelectorAll('.item-sala .sala-card').forEach(c => c.classList.remove('seleccionada'));
        card.classList.add('seleccionada');
        inputSala.value = id;
        btnConfirmar.disabled = false;
    }
}

// ============================================
// MODAL ASIGNACIÓN GLOBAL (Admin/Secretario)
// ============================================
export function abrirModalAdmin(bloqueId, dia, hora) {
    document.getElementById('admin_bloque_id').value = bloqueId;
    document.getElementById('admin_dia_nombre').value = dia;
    const infoEl = document.getElementById('infoReservaAdmin');
    if (infoEl) infoEl.innerText = 'ASIGNANDO: ' + dia + ' - ' + hora;
    const modalEl = document.getElementById('modalAdminReserva');
    if (modalEl) new bootstrap.Modal(modalEl).show();
}

export function seleccionarSalaAdmin(card, id) {
    const inputSala = document.getElementById('admin_sala_id');
    if (inputSala) inputSala.value = id;

    const todasLasSalas = document.querySelectorAll('#contenedorSalasAdmin .sala-card');
    todasLasSalas.forEach(c => c.classList.remove('seleccionada'));
    card.classList.add('seleccionada');

    const btnConfirmar = document.getElementById('btnConfirmarAdmin');
    if (btnConfirmar) btnConfirmar.disabled = false;
}

// ============================================
// FILTROS DE SALAS (compartido)
// ============================================
export function actualizarFiltros() {
    const sedeId = document.getElementById('filtroCasa')?.value;
    const edificioSelect = document.getElementById('filtroEdificio');
    const salas = document.querySelectorAll('.item-sala, .item-sala-admin');

    if (edificioSelect) {
        edificioSelect.innerHTML = '<option value="">Todos los edificios</option>';
        if (sedeId && edificiosData[sedeId]) {
            edificiosData[sedeId].forEach(ed => {
                edificioSelect.innerHTML += `<option value="${ed.id_edificio}">${ed.nombre_edificio}</option>`;
            });
        }
    }

    salas.forEach(div => {
        const sSede = String(div.getAttribute('data-casa'));
        const sEdif = String(div.getAttribute('data-edificio'));
        const edifId = edificioSelect?.value;
        let visible = true;
        if (sedeId && sSede !== String(sedeId)) visible = false;
        if (edifId && sEdif !== String(edifId)) visible = false;
        div.style.display = visible ? 'block' : 'none';
    });
}

// ============================================
// MODAL DETALLE RESERVA
// ============================================
let reservaSeleccionadaId = null;

export function verDetalleReserva(id, curso, profeNombre, sala, profeId, tipo, capacidad) {
    reservaSeleccionadaId = id;

    document.getElementById('edit_curso').value = curso;
    document.getElementById('edit_info_sala').innerText = sala;
    document.getElementById('edit_tipo_sala').innerText = tipo;
    document.getElementById('edit_capacidad').innerText = capacidad;

    const campoNombreProfe = document.getElementById('edit_profe_nombre');
    if (campoNombreProfe) campoNombreProfe.value = profeNombre;

    const selectProfe = document.getElementById('edit_profesor_select');
    if (selectProfe) {
        selectProfe.value = profeId || '';
        const form = document.getElementById('formEditar');
        if (form && urls.editarReserva) {
            form.action = urls.editarReserva.replace('0', id);
        }
    }

    // Capturar grupo_asignacion del ramo clickeado
    const grupoInput = document.getElementById('edit_grupo_asignacion');
    const ramoEl = document.querySelector(`.ramo-minimizada[data-asignacion-id="${id}"]`);
    const grupoAsignacion = ramoEl?.dataset?.grupoAsignacion || '';
    if (grupoInput) {
        grupoInput.value = grupoAsignacion;
    }

    // Mostrar/ocultar checkbox de actualizar grupo
    const checkboxGrupo = document.getElementById('edit_actualizar_grupo');
    const grupoInfo = document.getElementById('edit_grupo_info');
    if (grupoAsignacion && checkboxGrupo && grupoInfo) {
        // Contar cuántos bloques hay en este grupo
        const bloquesEnGrupo = document.querySelectorAll(`.ramo-minimizada[data-grupo-asignacion="${grupoAsignacion}"]`).length;
        checkboxGrupo.style.display = '';
        checkboxGrupo.checked = false;
        grupoInfo.style.display = '';
        grupoInfo.innerHTML = `<i class="bi bi-info-circle me-1"></i> Este ramo pertenece a un grupo con <strong>${bloquesEnGrupo} bloques</strong> (Teoría + Lab). Al marcar esta casilla, el cambio de profesor se aplicará a todos.`;
    } else if (checkboxGrupo && grupoInfo) {
        checkboxGrupo.style.display = 'none';
        checkboxGrupo.checked = false;
        grupoInfo.style.display = 'none';
        grupoInfo.innerHTML = '';
    }

    const modalEl = document.getElementById('modalDetalleReserva');
    if (modalEl) new bootstrap.Modal(modalEl).show();
}

// ============================================
// ASIGNAR PROFESOR A GRUPO COMPLETO (Teoría + Lab)
// ============================================
export async function asignarProfesorAGrupo() {
    const grupoInput = document.getElementById('edit_grupo_asignacion');
    const selectProfe = document.getElementById('edit_profesor_select');
    const btn = document.getElementById('btnAsignarProfesorGrupo');

    if (!grupoInput?.value) {
        showToast('Este ramo no tiene grupo vinculado (es antiguo)', 'warning');
        return;
    }
    if (!selectProfe?.value) {
        showToast('Selecciona un profesor primero', 'warning');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Asignando...';

    try {
        const response = await fetch('/api/asignar-profesor-grupo/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                grupo_asignacion: grupoInput.value,
                profesor_id: selectProfe.value
            })
        });

        const data = await response.json();

        if (data.status === 'ok') {
            showToast(data.message, 'success');
            // Actualizar visualmente el nombre del profe en el modal
            const profeNombre = selectProfe.value === 'sin_asignar'
                ? 'SIN ASIGNAR'
                : selectProfe.options[selectProfe.selectedIndex].text;
            const editProfeNombre = document.getElementById('edit_profe_nombre');
            if (editProfeNombre) editProfeNombre.value = profeNombre;
            // Recargar página para ver cambios en todos los bloques del grupo
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast(data.message || 'Error asignando profesor', 'error');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Error de conexión: ' + error.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="bi bi-people-fill me-1"></i> Asignar a TODO el grupo (Teoría + Lab)';
    }
}

export function confirmarEliminarDesdeModal() {
    if (reservaSeleccionadaId && urls.eliminarReserva) {
        const mallaSelect = document.getElementById('filtroMalla');
        const mallaId = mallaSelect ? mallaSelect.value : '';
        let url = urls.eliminarReserva.replace('0', reservaSeleccionadaId);
        if (mallaId) {
            url += (url.includes('?') ? '&' : '?') + 'malla_id=' + encodeURIComponent(mallaId);
        }
        window.location.href = url;
    }
}

// ============================================
// DISPONIBILIDAD DOCENTE
// ============================================
export function alternarDisponibilidad(boton, dia, bloqueId, anioId, profesorId = null) {
    const idFinalAnio = anioId || anioActualId;

    const formData = new FormData();
    formData.append('dia', dia);
    formData.append('bloque_id', bloqueId);
    formData.append('anio_id', idFinalAnio);
    if (profesorId) {
        formData.append('profesor_id', profesorId);
    }

    fetch(urls.guardarDisponibilidad, {
        method: 'POST',
        body: formData,
        headers: { 'X-CSRFToken': csrfToken }
    })
    .then(response => response.json())
    .then(data => {
        if (data.status === 'ok') {
            if (data.accion === 'creado') {
                boton.classList.replace('btn-outline-warning', 'btn-success');
                boton.innerHTML = '<i class="bi bi-check-circle-fill"></i> Seleccionado';
            } else {
                boton.classList.replace('btn-success', 'btn-outline-warning');
                boton.innerHTML = '<i class="bi bi-check-circle"></i> Disponible';
            }
        } else {
            console.error('Error del servidor:', data.message);
            alert('No se pudo guardar: ' + data.message);
        }
    })
    .catch(error => {
        console.error('Error en la red:', error);
    });
}

// ============================================
// FILTRO POR MALLA
// ============================================
export function filtrarPorMalla(mallaId) {
    document.querySelectorAll('.ramo-minimizada').forEach(ramo => {
        const mallaDelRamo = ramo.dataset.malla;
        if (mallaDelRamo) {
            if (mallaId && mallaDelRamo != mallaId) {
                ramo.style.display = 'none';
            } else {
                ramo.style.display = '';
            }
        } else if (mallaId) {
            ramo.style.display = 'none';
        } else {
            ramo.style.display = '';
        }
    });
}

// ============================================
// RESALTAR DISPONIBILIDAD PROFE (Admin/Secretario)
// ============================================
export function resaltarDisponibilidad(profesorId) {
    document.querySelectorAll('.celda-reserva').forEach(celda => {
        celda.style.backgroundColor = '';
        celda.style.opacity = '1';
        celda.style.border = '1px solid #dee2e6';
    });

    if (!profesorId) return;

    fetch(`/obtener-disponibilidad-profe/${profesorId}/?anio_id=${anioActualId}`)
        .then(response => response.json())
        .then(data => {
            console.log('Disponibilidad:', data.disponibles);
            document.querySelectorAll('.celda-reserva').forEach(celda => celda.style.opacity = '0.3');

            data.disponibles.forEach(dispo => {
                let selector = `.celda-reserva[data-dia="${dispo.dia}"][data-bloque="${dispo.bloque_id}"]`;
                let celda = document.querySelector(selector);
                if (celda) {
                    celda.style.backgroundColor = 'rgba(40, 167, 69, 0.4)';
                    celda.style.opacity = '1';
                    celda.style.border = '2px solid #28a745';
                }
            });
        });
}

// ============================================
// FILTRO POR SALA (Solo Admin - Vista temporal)
// Funciona igual que filtrarPorMalla: oculta SOLO los ramos que no coinciden
// ============================================
export function filtrarPorSala(salaId) {
    const ramos = document.querySelectorAll('.ramo-minimizada');
    const filtroMalla = document.getElementById('filtroMalla');
    const buscadorProfe = document.getElementById('buscadorProfeDispo');

    console.log('[filtrarPorSala] salaId:', salaId);

    if (!salaId) {
        // Restaurar vista normal - mostrar todos los ramos
        ramos.forEach(ramo => {
            ramo.style.display = '';
        });
        if (filtroMalla) filtroMalla.style.display = '';
        if (buscadorProfe) buscadorProfe.style.display = '';
        const profeSelect = document.getElementById('buscadorProfeDispo');
        if (profeSelect) profeSelect.value = '';
        return;
    }

    // Modo filtro: ocultar SOLO los ramos que NO son de esa sala
    ramos.forEach(ramo => {
        const dataSala = ramo.getAttribute('data-sala') || ramo.dataset.sala;
        if (dataSala && String(dataSala) === String(salaId)) {
            ramo.style.display = '';  // Muestra los de la sala seleccionada
        } else {
            ramo.style.display = 'none';  // Oculta los de otras salas
        }
    });

    // Ocultar otros filtros mientras está activo filtro de sala
    if (filtroMalla) filtroMalla.style.display = 'none';
    if (buscadorProfe) buscadorProfe.style.display = 'none';
    const profeSelect = document.getElementById('buscadorProfeDispo');
    if (profeSelect) profeSelect.value = '';
}

// ============================================
// TYPEAHEAD SALA - BACKUP ORIGINAL (por si acaso)
// ============================================
// export function initSalaTypeahead_BACKUP() { ... código original completo ... }
// El código original completo se mantiene en git history. Ver commit anterior.

// ============================================
// TYPEAHEAD SALA DROPDOWN (Header) - USA CORE COMPARTIDO
// ============================================
import { filterSalas, normalize, isKnownPrefixQuery, PREFIX_TO_GROUP, filterProfesores, normalizeProfe, getProfeMatchScore } from './salaTypeaheadCore.js';

export function initSalaTypeaheadDropdown(config = {}) {
    const {
        inputSelector = '#filtroSalaInput',
        dropdownSelector = '#filtroSalaDropdown',
        clearBtnSelector = '#filtroSalaClear',
        containerSelector = '#filtroSalaContainer',
        onSelect = (salaId) => filtrarPorSala(salaId)
    } = config;

    const input = document.querySelector(inputSelector);
    const dropdown = document.querySelector(dropdownSelector);
    const clearBtn = document.querySelector(clearBtnSelector);
    const container = document.querySelector(containerSelector);

    if (!input || !dropdown || !clearBtn || !container) {
        return; // No está en la vista admin/secretario
    }

    // Leer salas del DOM existente (template las renderizó server-side)
    const items = Array.from(dropdown.querySelectorAll('.typeahead-item')).map(btn => ({
        id: btn.dataset.salaId,
        nombre: btn.dataset.salaNombre,
        tipo: btn.dataset.salaTipo,
        capacidad: btn.dataset.salaCapacidad,
        pinned: btn.dataset.pinned === 'true',
        group: btn.dataset.group,
        element: btn
    }));

    const emptyState = dropdown.querySelector('.typeahead-empty');
    const pinnedSection = dropdown.querySelector('[data-section="pinned"]');
    const allSection = dropdown.querySelector('[data-section="all"]');
    const allItemsContainer = allSection?.querySelector('.typeahead-items') || allSection;
    const groups = pinnedSection?.querySelectorAll('.typeahead-group') || [];

    let selectedIndex = -1;
    let filteredElements = [];

    // ============================================
    // ATTACH CLICK HANDLERS TO PINNED ITEMS (FIX: missing before)
    // ============================================
    items.forEach(item => {
        item.element.addEventListener('click', () => selectItem(item));
        item.element.addEventListener('mousedown', e => e.preventDefault());
    });

    // Debug helper - run in console: debugTypeahead("c1")
    window.debugTypeahead = function(query) {
        input.value = query;
        input.dispatchEvent(new Event('input'));
        const visible = filteredElements.filter(el => el.style.display !== 'none');
        console.log(`Query: "${query}" → ${visible.length} visible:`);
        visible.forEach(v => console.log('  -', v.dataset.salaNombre, '| score:', v.dataset.matchScore));
        return visible.length;
    };

    function updateFilter(query) {
        const result = filterSalas(items.map(i => ({...i})), query); // clone para no mutar

        // Reset filteredElements
        filteredElements = [];

        // 1. Actualizar items pinned (ya existen en DOM)
        items.forEach(item => {
            const match = result.pinned[item.group]?.find(m => m.id === item.id) ||
                          result.all.find(m => m.id === item.id);
            if (match) {
                item.element.style.setProperty('display', 'flex', 'important');
                item.element.dataset.matchScore = match._matchScore;
                filteredElements.push(item.element);
            } else {
                item.element.style.setProperty('display', 'none', 'important');
            }
        });

        // 2. Mostrar/ocultar grupos pinned
        groups.forEach(group => {
            const groupKey = group.dataset.group;
            const hasVisible = result.groupsWithMatches.has(groupKey);
            group.style.display = hasVisible ? 'block' : 'none';
        });

        // 3. Sección "Todas las salas" - re-renderizar dinámicamente
        if (result.hasAnyAll) {
            allSection.classList.remove('d-none');
            allItemsContainer.innerHTML = '';
            result.all.forEach(sala => {
                const btn = sala.element.cloneNode(true);
                btn.style.setProperty('display', 'flex', 'important');
                btn.dataset.matchScore = sala._matchScore;
                // Click handler for dynamically created items
                btn.addEventListener('click', () => selectItem(sala));
                btn.addEventListener('mousedown', e => e.preventDefault());
                allItemsContainer.appendChild(btn);
            });
            // Header "Todas las salas": ocultar si query es prefijo mapeado con matches en ese grupo
            const allHeader = allSection.querySelector('.dropdown-header');
            if (allHeader) {
                const shouldHideHeader = result.queryPrefix && result.mappedGroup && result.groupsWithMatches.has(result.mappedGroup);
                allHeader.style.display = shouldHideHeader ? 'none' : 'block';
            }
        } else {
            allSection.classList.add('d-none');
        }

        // 4. Empty state
        emptyState.classList.toggle('d-none', !(query !== '' && filteredElements.length === 0));

        // 5. Ordenar filteredElements por score
        filteredElements.sort((a, b) => (b.dataset.matchScore || 0) - (a.dataset.matchScore || 0));
        selectedIndex = -1;
    }

    function selectItem(sala) {
        input.value = sala.nombre;
        clearBtn.classList.remove('d-none');
        hideDropdown();
        onSelect(sala.id, sala.nombre);
    }

    function hideDropdown() {
        dropdown.style.display = 'none';
        selectedIndex = -1;
        filteredElements.forEach(el => el.classList.remove('active'));
    }

    function clearSelection() {
        filteredElements.forEach(el => el.classList.remove('active'));
    }

    function navigate(direction) {
        if (filteredElements.length === 0) return;
        clearSelection();
        selectedIndex = direction === 'down'
            ? (selectedIndex + 1) % filteredElements.length
            : (selectedIndex - 1 + filteredElements.length) % filteredElements.length;
        const el = filteredElements[selectedIndex];
        el.classList.add('active');
        el.scrollIntoView({ block: 'nearest' });
    }

    // Event listeners
    input.addEventListener('focus', () => { dropdown.style.display = 'block'; updateFilter(''); });
    input.addEventListener('click', () => { dropdown.style.display = 'block'; updateFilter(''); });
    input.addEventListener('input', e => updateFilter(e.target.value));

    clearBtn.addEventListener('click', e => {
        e.stopPropagation();
        input.value = '';
        clearBtn.classList.add('d-none');
        updateFilter('');
        onSelect('', '');
        input.focus();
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
                    const matchedItem = items.find(i => i.element === filteredElements[selectedIndex]);
                    if (matchedItem) selectItem(matchedItem);
                }
                break;
            case 'Tab': hideDropdown(); break;
        }
    });

    document.addEventListener('click', e => {
        if (!container.contains(e.target)) hideDropdown();
    });
}

// ============================================
// TYPEAHEAD PROFESOR (Admin/Secretario) - USA CORE COMPARTIDO
// ============================================
export function initProfeTypeahead() {
    const select = document.getElementById('buscadorProfeDispo');
    if (!select) return;

    // Convertir el select nativo en un typeahead
    const container = select.parentElement;
    if (!container || container.classList.contains('typeahead-converted')) return;

    // Obtener opciones del select original
    const options = Array.from(select.options).slice(1); // Saltar la primera opción vacía
    if (options.length === 0) return;

    // Crear estructura typeahead
    container.classList.add('typeahead-converted');
    container.style.position = 'relative';

    const input = document.createElement('input');
    input.type = 'search';
    input.id = 'buscadorProfeInput';
    input.className = 'form-control form-control-sm';
    input.placeholder = 'Buscar profesor...';
    input.autocomplete = 'off';
    input.setAttribute('aria-label', 'Buscar profesor');

    const clearBtn = document.createElement('span');
    clearBtn.id = 'buscadorProfeClear';
    clearBtn.className = 'input-group-text bg-transparent border-start-0 d-none';
    clearBtn.style.cursor = 'pointer';
    clearBtn.style.color = 'var(--color-text-muted)';
    clearBtn.innerHTML = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6 6 18"/>
            <path d="m6 6 12 12"/>
        </svg>
    `;

    const searchIcon = document.createElement('span');
    searchIcon.className = 'input-group-text bg-transparent border-end-0';
    searchIcon.style.color = 'var(--color-text-muted)';
    searchIcon.innerHTML = `
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="m21 21-4.34-4.34"/>
            <circle cx="11" cy="11" r="8"/>
        </svg>
    `;

    const inputGroup = document.createElement('div');
    inputGroup.className = 'input-group';
    inputGroup.style.width = '300px';
    inputGroup.appendChild(searchIcon);
    inputGroup.appendChild(input);
    inputGroup.appendChild(clearBtn);

    const dropdown = document.createElement('div');
    dropdown.className = 'dropdown-menu dropdown-menu-end shadow-lg typeahead-dropdown';
    dropdown.id = 'buscadorProfeDropdown';
    dropdown.style.cssText = 'display: none; min-width: 300px; max-height: 360px; overflow-y: auto; border: 1px solid var(--color-border); border-radius: var(--radius-md); margin-top: 4px; z-index: 1050;';

    const header = document.createElement('div');
    header.className = 'dropdown-header px-3 py-2';
    header.style.cssText = 'color: var(--color-text-muted); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; background: var(--color-surface);';
    header.textContent = 'Profesores';

    const itemsContainer = document.createElement('div');
    itemsContainer.className = 'typeahead-items';

    // Solo profesores reales (sin "SIN ASIGNAR" - ese solo tiene lógica en modal Añadir Ramo)
    options.forEach(opt => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'dropdown-item typeahead-item d-flex align-items-center px-3 py-2';
        btn.dataset.profeId = opt.value;
        btn.dataset.profeNombre = opt.textContent;
        btn.textContent = opt.textContent;
        itemsContainer.appendChild(btn);
    });

    const emptyState = document.createElement('div');
    emptyState.className = 'typeahead-empty text-center px-3 py-4 text-muted small d-none';
    emptyState.style.color = 'var(--color-text-muted)';
    emptyState.textContent = 'No se encontraron profesores';

    dropdown.appendChild(header);
    dropdown.appendChild(itemsContainer);
    dropdown.appendChild(emptyState);

    container.innerHTML = '';
    container.appendChild(inputGroup);
    container.appendChild(dropdown);

    // ============================================
    // USAR CORE COMPARTIDO filterProfesores
    // ============================================
    const items = dropdown.querySelectorAll('.typeahead-item');
    let selectedIndex = -1;
    let filteredElements = [];

    // Preparar array de profesores para el core (incluye SIN ASIGNAR)
    const profesores = Array.from(items).map(btn => ({
        id: btn.dataset.profeId,
        nombre: btn.dataset.profeNombre,
        element: btn
    }));

    function updateFilter(query) {
        const result = filterProfesores(profesores, query);

        // Reset filteredElements
        filteredElements = [];

        // Actualizar visibilidad de TODOS los items
        profesores.forEach(profe => {
            const match = result.find(m => m.id === profe.id);
            if (match) {
                profe.element.style.setProperty('display', 'flex', 'important');
                profe.element.dataset.matchScore = match._matchScore;
                filteredElements.push(profe.element);
            } else {
                profe.element.style.setProperty('display', 'none', 'important');
            }
        });

        // Empty state
        emptyState.classList.toggle('d-none', !(query !== '' && filteredElements.length === 0));

        // Ordenar por score
        filteredElements.sort((a, b) => (b.dataset.matchScore || 0) - (a.dataset.matchScore || 0));
        selectedIndex = -1;
    }

    function selectItem(item) {
        const profeId = item.dataset.profeId;
        const profeNombre = item.dataset.profeNombre;

        input.value = profeNombre;
        clearBtn.classList.remove('d-none');
        hideDropdown();

        // Llamar a la función de filtro existente (resaltarDisponibilidad)
        resaltarDisponibilidad(profeId);

        // Actualizar el select oculto para mantener compatibilidad
        select.value = profeId;
    }

    function hideDropdown() {
        dropdown.style.display = 'none';
        selectedIndex = -1;
        filteredElements.forEach(el => el.classList.remove('active'));
    }

    function clearSelection() {
        filteredElements.forEach(el => el.classList.remove('active'));
    }

    function navigate(direction) {
        if (filteredElements.length === 0) return;
        clearSelection();
        selectedIndex = direction === 'down'
            ? (selectedIndex + 1) % filteredElements.length
            : (selectedIndex - 1 + filteredElements.length) % filteredElements.length;
        const el = filteredElements[selectedIndex];
        el.classList.add('active');
        el.scrollIntoView({ block: 'nearest' });
    }

    // Event listeners
    input.addEventListener('focus', () => { dropdown.style.display = 'block'; updateFilter(''); });
    input.addEventListener('click', () => { dropdown.style.display = 'block'; updateFilter(''); });
    input.addEventListener('input', e => updateFilter(e.target.value));

    clearBtn.addEventListener('click', e => {
        e.stopPropagation();
        input.value = '';
        clearBtn.classList.add('d-none');
        updateFilter('');
        resaltarDisponibilidad('');
        select.value = '';
        input.focus();
    });

    // Click handlers en todos los items (solo profesores reales)
    profesores.forEach(profe => {
        profe.element.addEventListener('click', () => selectItem(profe.element));
        profe.element.addEventListener('mousedown', e => e.preventDefault());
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

    document.addEventListener('click', e => {
        if (!container.contains(e.target)) hideDropdown();
    });

    // Mantener el select original oculto pero funcional para compatibilidad
    select.style.display = 'none';
    select.id = 'buscadorProfeDispoHidden';
}