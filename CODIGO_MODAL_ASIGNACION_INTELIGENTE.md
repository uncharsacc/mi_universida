# Código Completo - Modal "Asignar Ramo al Horario"

Este archivo contiene el código completo y actual de las 3 partes solicitadas para el modal de Asignación Inteligente.

---

## 1. HTML COMPLETO - `_modal_asignacion_inteligente.html`

```html
{# Modal Asignación Inteligente (Admin) - 2 teoría consecutivos + 1 lab opcional #}
<div class="modal fade" id="modalAsignacionInteligente" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-xl modal-dialog-centered">
        <div class="modal-content ai-modal-content">
            <div class="modal-header ai-modal-header">
                <h5 class="modal-title fw-semibold">
                    <i class="bi bi-calendar-event me-2" style="color: var(--color-brand);"></i>
                    Asignar Ramo al Horario
                </h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Cerrar"></button>
            </div>
            <div class="modal-body ai-modal-body">
                <form id="formAsignacionInteligente" novalidate>
                    {% csrf_token %}
                    <div class="alert alert-light border py-2 text-center mb-4" role="status">
                        <i class="bi bi-info-circle me-1" style="color: var(--color-brand);"></i>
                        <span id="infoAsignacionInteligente" class="fw-medium"></span>
                    </div>

                    {# Campos ocultos para la celda seleccionada #}
                    <input type="hidden" id="ai_hoja_id" name="hoja_id">
                    <input type="hidden" id="ai_dia" name="dia">
                    <input type="hidden" id="ai_bloque_inicio_id" name="bloque_inicio_id">
                    <input type="hidden" id="ai_malla_id_hidden" name="malla_id">

                    <div class="row g-3">
                        {# 1. MALLA (obligatoria, viene del header) #}
                        <div class="col-md-4">
                            <label for="ai_malla_id" class="form-label fw-semibold">1. Malla <span class="text-danger">*</span></label>
                            <select id="ai_malla_id" class="form-select" required disabled>
                                <option value="">Seleccione malla en el header...</option>
                            </select>
                            <div class="form-text text-muted">La malla se selecciona en el filtro superior del horario</div>
                        </div>

                        {# 2. NIVEL (auto-calculado desde hoja) #}
                        <div class="col-md-4">
                            <label for="ai_nivel" class="form-label fw-semibold">2. Nivel</label>
                            <input type="text" id="ai_nivel" class="form-control" readonly style="background: var(--color-surface-subtle);">
                        </div>

                        {# 3. AÑO (desde hoja) #}
                        <div class="col-md-4">
                            <label for="ai_anio" class="form-label fw-semibold">3. Año</label>
                            <input type="text" id="ai_anio" class="form-control" readonly style="background: var(--color-surface-subtle);">
                        </div>

                        {# 4. ASIGNATURA (solo de la malla+nivel seleccionados) #}
                        <div class="col-md-6">
                            <label for="ai_asignatura_id" class="form-label fw-semibold">4. Asignatura <span class="text-danger">*</span></label>
                            <select id="ai_asignatura_id" name="asignatura_id" class="form-select" required disabled>
                                <option value="">Primero seleccione malla en el header</option>
                            </select>
                        </div>

                        {# 5. PROFESOR - TYPEAHEAD con búsqueda #}
                        <div class="col-md-6">
                            <label for="ai_profesor_id" class="form-label fw-semibold">5. Profesor <span class="text-danger">*</span></label>
                            <div class="position-relative" id="aiProfeContainer">
                                <select id="ai_profesor_id" name="profesor_id" class="form-select" required style="display: none;">
                                    <option value="sin_asignar">SIN ASIGNAR</option>
                                </select>
                                <div class="input-group" style="width: 100%;">
                                    <span class="input-group-text bg-transparent border-end-0" style="color: var(--color-text-muted);">
                                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21 21-4.34-4.34"/><circle cx="11" cy="11" r="8"/></svg>
                                    </span>
                                    <input type="search" id="ai_profesor_input" class="form-control form-control-sm border-start-0 bg-transparent" placeholder="Buscar profesor..." autocomplete="off" aria-label="Buscar profesor">
                                    <span class="input-group-text bg-transparent border-start-0 d-none" id="ai_profesor_clear" style="cursor: pointer; color: var(--color-text-muted);">
                                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
                                    </span>
                                </div>
                                <div class="dropdown-menu dropdown-menu-end shadow-lg typeahead-dropdown" id="ai_profesor_dropdown" style="display: none; min-width: 300px; max-height: 300px; overflow-y: auto; border: 1px solid var(--color-border); border-radius: var(--radius-md); margin-top: 4px; z-index: 1050;">
                                    <div class="dropdown-header px-3 py-2" style="color: var(--color-text-muted); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; background: var(--color-surface);">Profesores</div>
                                    <div class="typeahead-items" id="ai_profesor_items"></div>
                                    <div class="typeahead-empty text-center px-3 py-4 text-muted small d-none" style="color: var(--color-text-muted);">No se encontraron profesores</div>
                                </div>
                            </div>
                            <div id="ai_disponibilidad_feedback" class="form-text"></div>
                        </div>

                        {# 6. SALA TEORÍA - GRID INLINE CON BÚSQUEDA (SIEMPRE VISIBLE, PARA AÑADIR RAMO) #}
                        <div class="col-12">
                            <label class="form-label fw-semibold">6. Sala de Teoría <span class="text-danger">*</span></label>
                            <div id="aiSalaContainer">
                                <input type="hidden" id="ai_sala_id" name="sala_id" required>

                                {# INPUT DE BÚSQUEDA #}
                                <div class="input-group mb-3" style="max-width: 480px;">
                                    <span class="input-group-text bg-transparent border-end-0" style="color: var(--color-text-muted);">
                                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21 21-4.34-4.34"/><circle cx="11" cy="11" r="8"/></svg>
                                    </span>
                                    <input type="search" id="ai_sala_input" class="form-control form-control-sm border-start-0 bg-transparent" placeholder="Filtrar salas (ej: c-3, lab, c404)..." autocomplete="off" aria-label="Filtrar salas de teoría">
                                    <span class="input-group-text bg-transparent border-start-0 d-none" id="ai_sala_clear" style="cursor: pointer; color: var(--color-text-muted);">
                                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
                                    </span>
                                </div>

                                {# GRID INLINE: PINNED SIEMPRE VISIBLES + FILTRADO EN LUGAR #}
                                <div id="ai_sala_pinned_container" class="sala-grid">
                                    {# Piso -3 - Edificio C #}
                                    <div class="sala-group" data-group="piso-3">
                                        <div class="sala-group-header d-flex align-items-center gap-2 mb-2">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: var(--color-brand);"><path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>
                                            <span class="fw-medium text-uppercase small" style="color: var(--color-brand); letter-spacing: 0.05em;">Piso -3 - Edificio C</span>
                                        </div>
                                        <div class="sala-cards d-flex flex-wrap gap-2" data-group-target="piso-3"></div>
                                    </div>

                                    {# Piso -1 - Edificio C: C-1, LAB BIO, RV (C-1), IA #}
                                    <div class="sala-group" data-group="piso-1">
                                        <div class="sala-group-header d-flex align-items-center gap-2 mb-2">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: var(--color-brand);"><path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>
                                            <span class="fw-medium text-uppercase small" style="color: var(--color-brand); letter-spacing: 0.05em;">Piso -1 - Edificio C</span>
                                        </div>
                                        <div class="sala-cards d-flex flex-wrap gap-2" data-group-target="piso-1"></div>
                                    </div>

                                    {# Piso 4 - Edificio C: C404, C405 #}
                                    <div class="sala-group" data-group="piso4">
                                        <div class="sala-group-header d-flex align-items-center gap-2 mb-2">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: var(--color-brand);"><path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>
                                            <span class="fw-medium text-uppercase small" style="color: var(--color-brand); letter-spacing: 0.05em;">Piso 4 - Edificio C</span>
                                        </div>
                                        <div class="sala-cards d-flex flex-wrap gap-2" data-group-target="piso4"></div>
                                    </div>
                                </div>

                                {# MÁS SALAS: se muestra SOLO al buscar y hay coincidencias fuera de pinned #}
                                <div id="ai_sala_all_section" class="sala-all-section d-none mt-3">
                                    <div class="sala-group-header d-flex align-items-center gap-2 mb-2">
                                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: var(--color-text-muted);"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.34-4.34"/></svg>
                                        <span class="fw-medium text-uppercase small" style="color: var(--color-text-muted); letter-spacing: 0.05em;">Más salas</span>
                                    </div>
                                    <div class="sala-cards d-flex flex-wrap gap-2" id="ai_sala_all_container"></div>
                                </div>

                                <div id="ai_sala_empty" class="text-center py-4 text-muted small d-none" style="color: var(--color-text-muted);">No se encontraron salas</div>
                            </div>
                            <div id="ai_sala_feedback" class="form-text text-danger"></div>
                        </div>

{# 7. LABORATORIO OPCIONAL — Choice Card (shadcn/ui pattern) #}
                        <div class="col-12">
                            <div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
                                <div class="choice-card-content">
                                    <div class="choice-card-icon" aria-hidden="true">
                                        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v7"/><path d="M5 10h14"/><path d="M8 14v7"/><path d="M16 14v7"/><path d="M6 21h12"/></svg>
                                    </div>
                                    <div class="choice-card-text">
                                        <div class="choice-card-title fw-medium">Incluir laboratorio</div>
                                        <div class="choice-card-desc text-muted small">1 bloque automático, día y hora no adyacentes a teoría</div>
                                    </div>
                                </div>
                                <div class="choice-card-switch-wrapper">
                                    <label class="form-check form-switch" for="ai_requiere_lab">
                                        <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
                                    </label>
                                </div>
                            </div>
                        </div>

                        {# RESUMEN VISUAL DE BLOQUES — Panel Estructurado 2 Columnas #}
                        <div class="col-12">
                            <div class="summary-panel" id="aiSummaryPanel">
                                <div class="summary-header">
                                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
                                    <span class="fw-semibold">Resumen de la asignación</span>
                                </div>
                                <div class="summary-grid">
                                    {# Bloque Teoría #}
                                    <div class="summary-block summary-block-teoria">
                                        <div class="summary-block-icon" aria-hidden="true">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
                                        </div>
                                        <div class="summary-block-content">
                                            <div class="summary-block-label text-uppercase text-muted small fw-semibold">Teoría</div>
                                            <div class="summary-block-value fw-medium" id="ai_bloque_teoria_resumen">—</div>
                                            <div class="summary-block-sala text-muted small" id="ai_bloque_teoria_sala"></div>
                                        </div>
                                    </div>

                                    {# Bloque Laboratorio #}
                                    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">
                                        <div class="summary-block-icon" aria-hidden="true">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v7"/><path d="M5 10h14"/><path d="M8 14v7"/><path d="M16 14v7"/><path d="M6 21h12"/></svg>
                                        </div>
                                        <div class="summary-block-content">
                                            <div class="summary-block-label text-uppercase text-muted small fw-semibold">Laboratorio</div>
                                            <div class="summary-block-value fw-medium" id="ai_bloque_lab_resumen">No incluido</div>
                                            <div class="summary-block-sala text-muted small" id="ai_bloque_lab_sala"></div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
                </form>
            <div class="modal-footer ai-modal-footer">
                <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">
                    <i class="bi bi-x-lg me-1"></i> Cancelar
                </button>
                <button type="submit" form="formAsignacionInteligente" class="btn btn-brand fw-medium px-4 py-2" id="btnConfirmarInteligente" disabled>
                    <i class="bi bi-check-lg me-1"></i> Guardar Asignación
                </button>
            </div>
        </div>
    </div>
</div>
```

---

## 2. CSS COMPLETO - Estilos relacionados del `design-system.css`

### 2.1 Estructura del Modal (`.ai-modal-content`, `.ai-modal-header`, `.ai-modal-body`, `.ai-modal-footer`)

```css
/* ========================================================================
   COMPONENTES — Asignación Inteligente Modal (Professional)
   Fixed header/footer, scrollable content, max-height 90vh
   ======================================================================== */

.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}

.ai-modal-header {
  flex-shrink: 0;
  position: sticky;
  top: 0;
  z-index: 10;
  background: var(--color-surface-elevated);
  border-bottom: 1px solid var(--color-border);
}

.ai-modal-body {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-5);
  min-height: 0; /* critical for flex child scrolling */
}

.ai-modal-footer {
  flex-shrink: 0;
  position: sticky;
  bottom: 0;
  z-index: 10;
  background: var(--color-surface-subtle);
  border-top: 1px solid var(--color-border);
  padding: var(--space-4) var(--space-5);
}

/* Scrollbar styling for modal body */
.ai-modal-body::-webkit-scrollbar { width: 8px; }
.ai-modal-body::-webkit-scrollbar-track { background: var(--color-surface-subtle); border-radius: 4px; }
.ai-modal-body::-webkit-scrollbar-thumb { background: var(--color-border-strong); border-radius: 4px; }
.ai-modal-body::-webkit-scrollbar-thumb:hover { background: var(--color-text-muted); }
```

### 2.2 Choice Card - Patrón shadcn/ui (`.choice-card`, `.choice-card-switch`, `.choice-card-switch-wrapper`)

```css
/* ========================================================================
   COMPONENTES — Choice Card (shadcn/ui pattern)
   Used for: Incluir laboratorio toggle, fully clickable card
   ======================================================================== */

.choice-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  background: var(--color-surface-elevated);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: var(--space-4) var(--space-5);
  cursor: pointer;
  user-select: none;
  transition: border-color var(--transition-fast), background-color var(--transition-fast), box-shadow var(--transition-fast);
  position: relative;
}

.choice-card:hover {
  border-color: var(--color-brand);
  background: var(--color-brand-light);
  box-shadow: var(--shadow-sm);
}

.choice-card:focus-visible {
  outline: none;
  box-shadow: var(--focus-ring);
  border-color: var(--color-brand);
}

.choice-card.active {
  border-color: var(--color-brand);
  background: var(--color-brand-light);
}

.choice-card-content {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex: 1;
  min-width: 0;
}

.choice-card-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  background: var(--color-surface-subtle);
  color: var(--color-text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: color var(--transition-fast), background-color var(--transition-fast);
}

.choice-card.active .choice-card-icon {
  color: var(--color-brand);
  background: var(--color-brand-lighter);
}

.choice-card:hover .choice-card-icon {
  color: var(--color-brand);
  background: var(--color-brand-lighter);
}

.choice-card-text {
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 2px;
}

.choice-card-title {
  font-size: var(--text-base);
  font-weight: 500;
  color: var(--color-text-primary);
  line-height: 1.3;
  margin: 0;
}

.choice-card-desc {
  font-size: var(--text-sm);
  color: var(--color-text-muted);
  line-height: 1.3;
  margin: 0;
}

.choice-card-switch-wrapper {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  margin-left: var(--space-3);
}

/* Clean form-switch - pill slider, no check icons */
.choice-card-switch-wrapper .form-check.form-switch .form-check-input {
  --bs-form-switch-width: 2.5rem;      /* 40px track */
  --bs-form-switch-height: 1.25rem;    /* 20px track height */
  --bs-form-switch-bg: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='%237A7A6E'/%3e%3c/svg%3e");
  --bs-form-switch-bg-position: left center;
  --bs-form-switch-border-radius: 1.25rem;
  --bs-form-switch-transition: background-position 0.2s ease-in-out;
  width: var(--bs-form-switch-width);
  height: var(--bs-form-switch-height);
  padding: 0;
  margin: 0;
  background-color: var(--color-border);
  background-image: var(--bs-form-switch-bg);
  background-repeat: no-repeat;
  background-position: var(--bs-form-switch-bg-position);
  background-size: var(--bs-form-switch-height) var(--bs-form-switch-height);
  border: none;
  border-radius: var(--bs-form-switch-border-radius);
  appearance: none;
  -webkit-appearance: none;
  cursor: pointer;
  vertical-align: middle;
}

.choice-card-switch-wrapper .form-check.form-switch .form-check-input:focus {
  outline: none;
  box-shadow: var(--focus-ring);
}

.choice-card-switch-wrapper .form-check.form-switch .form-check-input:checked {
  background-color: var(--color-brand);
  background-image: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='%23fff'/%3e%3c/svg%3e");
  background-position: right center;
}

.choice-card-switch-wrapper .form-check.form-switch .form-check-input:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Dark mode adjustments for switch */
@media (prefers-color-scheme: dark) {
  .choice-card-switch-wrapper .form-check.form-switch .form-check-input {
    --bs-form-switch-bg: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='%238A8A7E'/%3e%3c/svg%3e");
  }
  .choice-card-switch-wrapper .form-check.form-switch .form-check-input:checked {
    background-color: var(--color-brand);
    background-image: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='%23fff'/%3e%3c/svg%3e");
  }
}
```

---

## 3. JAVASCRIPT COMPLETO - Toggle de Laboratorio (`asignacion_inteligente.js`)

### 3.1 Inicialización y Event Listeners del Choice Card (líneas ~492-535)

```javascript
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
```

### 3.2 Función `onLabChange` - Sincroniza estado visual (líneas ~817-837)

```javascript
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
```

### 3.3 Función `actualizarResumenBloques` - Actualiza visual de la card y resumen (líneas ~937-970)

```javascript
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
```

---

## Resumen de Claves de Integración

| Elemento | HTML | CSS | JS |
|----------|------|-----|-----|
| **Modal Structure** | `.ai-modal-content` > header/body/footer directos | Flex column, `max-height: 90vh`, sticky header/footer | - |
| **Choice Card** | `<div class="choice-card" id="aiLabToggleCard" data-state="on">` | `.choice-card`, `.active`, `:hover`, `:focus-visible` | `els.labToggleCard` reference |
| **Switch Wrapper** | `<div class="choice-card-switch-wrapper"><label class="form-check form-switch">` | `.choice-card-switch-wrapper .form-check.form-switch .form-check-input` | `switchWrapper` para mousedown suppression |
| **Checkbox** | `<input id="ai_requiere_lab" name="requiere_lab" checked>` | Custom pill via CSS vars (`--bs-form-switch-*`) | `els.requiereLabCheckbox` - source of truth |
| **State Sync** | `data-state="on/off"` + `.active` class | `.choice-card.active` styles | `onLabChange()` + `actualizarResumenBloques()` |
| **MaxListeners Fix** | - | - | `initDone` guard, handler cleanup, `{once: true}` |

---

## Flujo de Interacción

1. **Usuario clica en la card** → `clickHandler` detecta si no fue en el switch → toggla checkbox → dispara `change`
2. **Usuario clica directo en el switch** → `mousedownHandler` pone `cardClickSuppressed = true` → checkbox maneja su cambio nativo → `clickHandler` ve flag y retorna sin hacer nada
3. **Checkbox cambia** → `onLabChange()` → actualiza `estado.requiereLab` → sincroniza `data-state` + `.active` en card → llama `actualizarResumenBloques()`
4. **actualizarResumenBloques()** → muestra/oculta panel lab, actualiza textos, mantiene `data-state` + `.active` consistente