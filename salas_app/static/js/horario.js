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
            // Mover visualmente el elemento (usar referencia guardada)
            const contenedorDestino = celda.querySelector('.contenedor-celda-admin');
            if (contenedorDestino && elementoAMover && elementoAMover.nodeType === Node.ELEMENT_NODE) {
                contenedorDestino.appendChild(elementoAMover);
            } else {
                console.warn('[DragDrop] Elemento no válido para mover visualmente');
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
        selectProfe.value = profeId;
        const form = document.getElementById('formEditar');
        if (form && urls.editarReserva) {
            form.action = urls.editarReserva.replace('0', id);
        }
    }

    const modalEl = document.getElementById('modalDetalleReserva');
    if (modalEl) new bootstrap.Modal(modalEl).show();
}

export function confirmarEliminarDesdeModal() {
    if (reservaSeleccionadaId && urls.eliminarReserva) {
        window.location.href = urls.eliminarReserva.replace('0', reservaSeleccionadaId);
    }
}

// ============================================
// DISPONIBILIDAD DOCENTE
// ============================================
export function alternarDisponibilidad(boton, dia, bloqueId, anioId) {
    const idFinalAnio = anioId || anioActualId;

    const formData = new FormData();
    formData.append('dia', dia);
    formData.append('bloque_id', bloqueId);
    formData.append('anio_id', idFinalAnio);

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