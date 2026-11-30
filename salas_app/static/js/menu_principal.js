/**
 * Menu Principal - JavaScript Module
 * Funcionalidad para modales de asistente y administración
 */

// ============================================
// MODAL ADMIN: Redirección a horario de profesor
// ============================================
export function irAHorarioProfe(homeUrl) {
    const select = document.getElementById('selectProfe');
    if (!select) return;

    const id = select.value;
    if (id) {
        // Usar URL named 'home' con query param
        const baseUrl = homeUrl || select.dataset.homeUrl || '/';
        window.location.href = `${baseUrl}?profesor_id=${id}`;
    }
}

// ============================================
// MODAL ASISTENTE UNIFICADO: Submit AJAX
// ============================================
export function initAsistenteUnificado(csrfToken, asistenteUrl) {
    const form = document.getElementById('formAsistente');
    if (!form) return;

    const btn = document.getElementById('btnBuscarAsistente');
    const boxSugerencia = document.getElementById('resultadoSugerencia');
    const textoSugerencia = document.getElementById('textoSugerencia');

    form.addEventListener('submit', async function(e) {
        e.preventDefault();

        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Buscando...';
        boxSugerencia.classList.add('d-none');

        try {
            const formData = new FormData(this);
            const resp = await fetch(asistenteUrl, {
                method: 'POST',
                body: formData,
                headers: {'X-CSRFToken': csrfToken}
            });
            const data = await resp.json();

            if (data.status === 'ok' && data.guardado) {
                const s = data.sugerencia;
                let msg = `<b class="text-dark">Teoría (${s.cant_t} bloque${s.cant_t > 1 ? 's' : ''}):</b><br>`;
                s.horas_txt.forEach((hora, index) => {
                    msg += `<i class="bi bi-${index + 1}-circle"></i> Bloque ${index + 1}: ${hora} en sala ${s.sala_t_nom}<br>`;
                });
                msg += `<span class="badge bg-primary mt-1">${s.dia_t}</span><br>`;

                if (s.dia_l) {
                    msg += `<hr class="my-1"><b class="text-dark">Laboratorio:</b><br>`;
                    msg += `<i class="bi bi-flask"></i> Bloque Lab: ${s.hora_l} en sala ${s.sala_l_nom}<br>`;
                    msg += `<span class="badge bg-info text-dark">${s.dia_l}</span>`;
                }

                textoSugerencia.innerHTML = msg;
                boxSugerencia.classList.remove('d-none');
                btn.innerHTML = '<i class="bi bi-check-circle-fill me-1"></i> ¡Guardado!';
                btn.classList.remove('btn-success');
                btn.classList.add('btn-outline-success');

                // Recargar página tras 2 seg para ver el horario
                setTimeout(() => window.location.reload(), 2000);
            } else {
                alert("Aviso: " + (data.message || 'Error desconocido'));
                btn.disabled = false;
                btn.innerHTML = '<i class="bi bi-search me-1"></i> Buscar y Guardar Horario';
            }
        } catch (err) {
            console.error(err);
            alert("Error de conexión con el servidor.");
            btn.disabled = false;
            btn.innerHTML = '<i class="bi bi-search me-1"></i> Buscar y Guardar Horario';
        }
    });
}

// ============================================
// INICIALIZACIÓN AUTOMÁTICA
// ============================================
export function init() {
    // El modal admin usa onclick inline, no necesita init
    // El asistente necesita URLs de Django - se inicializa desde template
}