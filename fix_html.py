# Read the file
with open("salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html", "r", encoding="utf-8") as f:
    content = f.read()

# The old section marker
old_marker = '{# 6. SALA TEOR'
new_marker = '{# 7. LABORATORIO OPCIONAL #}'

# Find positions
start = content.find(old_marker)
end = content.find(new_marker)

if start == -1 or end == -1:
    print("ERROR: No se encontraron marcadores")
    print(f"start={start}, end={end}")
else:
    # Keep everything before start and after end
    before = content[:start]
    after = content[end:]

    new_section = '''                        {# 6. SALA TEORÍA - GRID INLINE CON BÚSQUEDA (SIEMPRE VISIBLE, PARA AÑADIR RAMO) #}
                        <div class="col-12">
                            <label class="form-label fw-bold">6. SALA DE TEORÍA <span class="text-danger">*</span></label>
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
'''

    new_content = before + new_section + "\n" + after

    with open("salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html", "w", encoding="utf-8") as f:
        f.write(new_content)

    print("✅ HTML actualizado correctamente")