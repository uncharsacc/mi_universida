/**
 * Horario Principal - JavaScript Module
 * Funcionalidad para modales, filtros, disponibilidad y reservas
 */

// ============================================
// DATOS GLOBALES (se inyectan desde template)
// ============================================
let edificiosData = {};
let anioActualId = null;
let csrfToken = '';
let urls = {};

// ============================================
// INICIALIZACIÓN
// ============================================
export function init(config) {
    edificiosData = config.edificiosData || {};
    anioActualId = config.anioActualId;
    csrfToken = config.csrfToken;
    urls = config.urls || {};

    // Auto-ocultar mensajes Django tras 4s
    setTimeout(() => {
        document.querySelectorAll('.alert.mensaje-django').forEach(alert => {
            alert.style.transition = 'opacity 0.5s ease';
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 500);
        });
    }, 4000);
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