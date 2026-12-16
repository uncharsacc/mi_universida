# Read the file
with open("salas_app/static/js/asignacion_inteligente.js", "r", encoding="utf-8") as f:
    content = f.read()

# Find the section to replace - from the import line to before "INICIALIZACIÓN"
# We'll replace everything between the import and "INICIALIZACIÓN" comment
import_marker = "import { filterSalas, normalize, KNOWN_PREFIXES, PREFIX_TO_GROUP, isKnownPrefixQuery, getSalaMatchScore } from './salaTypeaheadCore.js';"
init_marker = "// ============================================\n// INICIALIZACIÓN"

start = content.find(import_marker)
end = content.find(init_marker)

if start == -1 or end == -1:
    print("ERROR: No se encontraron marcadores")
    print(f"start={start}, end={end}")
else:
    # Find the end of the import line
    start = content.find('\n', start) + 1

    new_js = '''

// Normalize para profesores (distinto: quita guiones también)
function normalizeProfe(str) {
    return str.toLowerCase().replace(/[\\-\\s\\.]/g, '');
}

// Calcula score de coincidencia para profesores
function getProfeMatchScore(nombre, q) {
    if (q === '') return { matches: true, score: 4 };
    if (nombre === q) return { matches: true, score: 4 };
    if (nombre.startsWith(q)) return { matches: true, score: 3 };
    if (nombre.includes(q)) return { matches: true, score: 2 };
    return { matches: false, score: 0 };
}

// ============================================
// TYPEAHEAD PROFESOR (Modal Añadir Ramo)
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

    let selectedIndex = -1;
    let filteredItems = [];

    function showDropdown() {
        dropdown.style.display = 'block';
        updateFilter('');
    }
    function hideDropdown() {
        dropdown.style.display = 'none';
        selectedIndex = -1;
        clearSelection();
    }
    function clearSelection() {
        itemsContainer.querySelectorAll('.typeahead-item').forEach(item => item.classList.remove('active'));
    }
    function updateFilter(query) {
        const q = normalizeProfe(query);
        filteredItems = [];
        itemsContainer.querySelectorAll('.typeahead-item').forEach(item => {
            const nombre = normalizeProfe(item.dataset.profeNombre);
            const result = getProfeMatchScore(nombre, q);
            item.style.setProperty('display', result.matches ? 'flex' : 'none', 'important');
            if (result.matches) {
                item.dataset.matchScore = result.score;
                filteredItems.push(item);
            }
        });
        filteredItems.sort((a, b) => (b.dataset.matchScore || 0) - (a.dataset.matchScore || 0));
        emptyState.classList.toggle('d-none', !(q !== '' && filteredItems.length === 0));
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
        if (filteredItems.length === 0) return;
        clearSelection();
        if (direction === 'down') selectedIndex = (selectedIndex + 1) % filteredItems.length;
        else if (direction === 'up') selectedIndex = (selectedIndex - 1 + filteredItems.length) % filteredItems.length;
        const selectedItem = filteredItems[selectedIndex];
        if (selectedItem) {
            selectedItem.classList.add('active');
            selectedItem.scrollIntoView({ block: 'nearest' });
        }
    }
    input.addEventListener('focus', showDropdown);
    input.addEventListener('click', showDropdown);
    input.addEventListener('input', (e) => updateFilter(e.target.value));
    clearBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        input.value = '';
        clearBtn.classList.add('d-none');
        updateFilter('');
        select.value = 'sin_asignar';
        estado.profesorId = 'sin_asignar';
        els.disponibilidadFeedback.textContent = '';
        els.disponibilidadFeedback.className = 'form-text';
        validarFormulario();
        input.focus();
    });
    input.addEventListener('keydown', (e) => {
        if (dropdown.style.display === 'none') return;
        switch (e.key) {
            case 'Escape': hideDropdown(); input.blur(); break;
            case 'ArrowDown': e.preventDefault(); navigate('down'); break;
            case 'ArrowUp': e.preventDefault(); navigate('up'); break;
            case 'Enter':
                e.preventDefault();
                if (selectedIndex >= 0 && filteredItems[selectedIndex]) selectItem(filteredItems[selectedIndex]);
                break;
            case 'Tab': hideDropdown(); break;
        }
    });
    document.addEventListener('click', (e) => { if (!container.contains(e.target)) hideDropdown(); });
    window.aiProfeTypeahead = { selectItem, updateFilter };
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
 */
function getSalaGroup(nombre) {
    // Piso -3: primeros 3 chars == "C-3"
    if (nombre.length >= 3 && nombre.substring(0, 3) === 'C-3') return 'piso-3';
    // Piso -1: C-1, LAB BIO, RV (C-1), IA
    if ((nombre.length >= 3 && nombre.substring(0, 3) === 'C-1') ||
        nombre === 'LAB BIO' ||
        nombre === 'RV (C-1)' ||
        nombre === 'IA') return 'piso-1';
    // Piso 4: C404, C405
    if (nombre === 'C404' || nombre === 'C405') return 'piso4';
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
                const btn = createSalaCard(sala);
                btn.dataset.matchScore = sala._matchScore;
                btn.dataset.salaId = sala.id;
                btn.dataset.salaNombre = sala.nombre;
                btn.dataset.salaTipo = sala.tipo;
                btn.dataset.salaCapacidad = sala.capacidad;
                btn.dataset.pinned = 'false';
                btn.addEventListener('click', () => selectSala(sala));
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

    // Click en tarjetas (delegado en contenedor padre)
    [pinnedContainer, allContainer].forEach(c => c?.addEventListener('click', e => {
        const card = e.target.closest('.sala-card');
        if (card) {
            const sala = allSalas.find(s => s.element === card);
            if (sala) selectSala(sala);
        }
    }));

    // Exponer API
    window.aiSalaInline = { updateFilter, selectSala, clearSelection };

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
                    // Re-aplicar filtro vacío para mostrar todas las fijas por defecto
                    window.aiSalaInline.updateFilter('');
                }
            } else {
                console.error('[ERROR] API error:', data.message);
            }
        })
        .catch(err => console.error('[ERROR] cargarSalasTeoria fetch failed:', err));
}

'''

    new_content = content[:start] + new_js + content[end:]

    with open("salas_app/static/js/asignacion_inteligente.js", "w", encoding="utf-8") as f:
        f.write(new_content)

    print("✅ JS actualizado correctamente")
