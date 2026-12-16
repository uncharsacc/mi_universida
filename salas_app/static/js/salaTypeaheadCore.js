/**
 * salaTypeaheadCore.js - Lógica PURA de matching/filtrado de salas
 *
 * SIN DOM, SIN UI - Solo funciones puras reutilizables.
 * Usado por:
 *   - horario.js: initSalaTypeaheadDropdown (dropdown en header)
 *   - asignacion_inteligente.js: initSalaTypeaheadInline (inline en modal)
 *
 * BACKUP: La lógica original está respaldada en horario.js como initSalaTypeahead_BACKUP
 */

// ============================================
// NORMALIZACIÓN
// ============================================

/**
 * Normaliza string para matching: minúsculas, quita espacios y paréntesis,
 * PERO MANTIENE GUIONES (significativos: c-1 ≠ c1)
 */
export function normalize(str) {
    return str.toLowerCase().replace(/[\s\(\)]/g, '');
}

// ============================================
// PREFIJOS CONOCIDOS Y MAPEO A GRUPOS PINNED
// ============================================

/**
 * Prefijos que el usuario usa para buscar pisos/salas específicas.
 * Solo prefijos CON guión + códigos exactos + aliases especiales.
 * NO incluir c1/c2/c3/c4 sin guión (matchean todo por substring).
 */
export const KNOWN_PREFIXES = [
    'c-3', 'c-1', 'c-4',      // subsuelos/pisos: C-3*, C-1*, C-4*
    'c404', 'c405',           // salas específicas piso 4
    'lab', 'rv', 'ia'         // LAB*, RV, IA
];

/**
 * Mapea cada prefijo conocido a su grupo pinned correspondiente.
 * Los aliases sin guión (c1, c4) apuntan al grupo real (piso-1, piso4).
 */
export const PREFIX_TO_GROUP = {
    'c-3': 'piso-3',
    'c-1': 'piso-1',
    'c1': 'piso-1',           // alias sin guión → grupo real
    'c-4': 'piso4',
    'c4': 'piso4',            // alias sin guión → grupo real
    'c404': 'piso4',
    'c405': 'piso4',
    'lab': 'piso-1',
    'rv': 'piso-1',
    'ia': 'piso-1',
};

/**
 * Verifica si el query es un prefijo conocido (exacto o empieza con uno).
 * Retorna el prefijo encontrado o null.
 */
export function isKnownPrefixQuery(q) {
    for (const p of KNOWN_PREFIXES) {
        if (q === p || q.startsWith(p)) return p;
    }
    return null;
}

// ============================================
// SCORING DE COINCIDENCIA
// ============================================

/**
 * Calcula score de coincidencia para una sala.
 *
 * @param {string} salaNorm - Nombre de sala normalizado
 * @param {string} q - Query normalizado
 * @param {boolean} itemPinned - Si la sala está en grupo pinned
 * @param {string|null} itemGroup - Grupo de la sala (piso-3, piso-1, piso4, null)
 *
 * @returns {Object} { matches: boolean, score: number, group: string|null }
 *   score: 4 = exacto, 3 = prefijo, 2 = substring, 0 = no match
 */
export function getSalaMatchScore(salaNorm, q, itemPinned, itemGroup) {
    // Query vacío: SOLO items pinned (score 4), items no-pinned no matchean
    if (q === '') return { matches: itemPinned, score: itemPinned ? 4 : 0, group: itemGroup };

    const knownPrefix = isKnownPrefixQuery(q);
    const realPrefix = PREFIX_TO_GROUP[knownPrefix] || knownPrefix;

    if (knownPrefix) {
        const mappedGroup = PREFIX_TO_GROUP[knownPrefix];
        const isMappedPrefix = mappedGroup !== undefined;

        if (isMappedPrefix) {
            // Prefijo mapeado a grupo pinned: solo matchea si pertenece a ESE grupo
            if (itemGroup !== mappedGroup) return { matches: false, score: 0, group: itemGroup };
            if (salaNorm === q) return { matches: true, score: 4, group: itemGroup };
            if (salaNorm.startsWith(realPrefix)) return { matches: true, score: 3, group: itemGroup };
            return { matches: false, score: 0, group: itemGroup };
        } else {
            // Prefijo no mapeado (ej: c1, c2, c3, c4 sin guión): búsqueda libre normal
            if (salaNorm === q) return { matches: true, score: 4, group: itemGroup };
            if (salaNorm.startsWith(q)) return { matches: true, score: 3, group: itemGroup };
            if (salaNorm.includes(q)) return { matches: true, score: 2, group: itemGroup };
            return { matches: false, score: 0, group: itemGroup };
        }
    }

    // Query libre (no es prefijo conocido): exact > prefix > substring
    if (salaNorm === q) return { matches: true, score: 4, group: itemGroup };           // Exact match
    if (salaNorm.startsWith(q)) return { matches: true, score: 3, group: itemGroup };   // Prefix match
    if (salaNorm.includes(q)) return { matches: true, score: 2, group: itemGroup };     // Substring match
    return { matches: false, score: 0, group: itemGroup };
}

// ============================================
// FILTRADO PRINCIPAL - FUNCIÓN CENTRAL
// ============================================

/**
 * Filtra y agrupa salas para UI.
 *
 * @param {Array} salas - Array de objetos sala: [{id, nombre, tipo, capacidad, pinned, group, element}, ...]
 * @param {string} query - Texto de búsqueda (se normaliza internamente)
 *
 * @returns {Object} {
 *   pinned: {group: [salas...]},     // Salas pinned agrupadas por grupo
 *   all: [salas...],                 // Salas no-pinned que matchean (puede ser [])
 *   hasAnyPinned: boolean,           // Hay al menos una pinned visible
 *   hasAnyAll: boolean,              // Hay "todas" visibles (respeta lógica de prefijos)
 *   groupsWithMatches: Set,          // Grupos pinned que tienen matches
 *   queryPrefix: string|null,        // Prefijo detectado en query
 *   mappedGroup: string|null         // Grupo al que mapea el prefijo
 * }
 */
export function filterSalas(salas, query) {
    const q = normalize(query);
    const pinnedByGroup = {};
    const all = [];
    let hasAnyPinned = false;
    let hasAnyAll = false;

    salas.forEach(sala => {
        const nombreNorm = normalize(sala.nombre);
        const result = getSalaMatchScore(nombreNorm, q, sala.pinned, sala.group);

        if (result.matches) {
            const enriched = { ...sala, _matchScore: result.score };
            if (sala.pinned) {
                if (!pinnedByGroup[sala.group]) pinnedByGroup[sala.group] = [];
                pinnedByGroup[sala.group].push(enriched);
                hasAnyPinned = true;
            } else {
                all.push(enriched);
                hasAnyAll = true;
            }
        }
    });

    // Ordenar cada grupo por score descendente
    Object.values(pinnedByGroup).forEach(arr => arr.sort((a, b) => b._matchScore - a._matchScore));
    all.sort((a, b) => b._matchScore - a._matchScore);

    // Grupos pinned que tienen matches visibles
    const groupsWithMatches = new Set(Object.keys(pinnedByGroup));

    // Lógica "Todas las salas": mostrar si hay matches Y
    // (query NO es prefijo mapeado O el grupo mapeado no tiene matches)
    const knownPrefix = isKnownPrefixQuery(q);
    const mappedGroup = PREFIX_TO_GROUP[knownPrefix];
    const shouldShowAll = hasAnyAll && (!mappedGroup || !groupsWithMatches.has(mappedGroup));

    return {
        pinned: pinnedByGroup,
        all: shouldShowAll ? all : [],
        hasAnyPinned,
        hasAnyAll: shouldShowAll,
        groupsWithMatches,
        queryPrefix: knownPrefix,
        mappedGroup
    };
}

// ============================================
// FILTRO PROFESORES - Lógica simple sin grupos
// Misma normalización y scoring que salas, pero plano
// ============================================

/**
 * Normaliza para profesores: minúsculas, quita guiones, espacios, puntos
 * (Más agresivo que salas porque nombres de personas pueden tener más variaciones)
 */
export function normalizeProfe(str) {
    return str.toLowerCase().replace(/[\-\s\.]/g, '');
}

/**
 * Score de coincidencia para profesores
 * 4 = exacto, 3 = prefijo, 2 = substring, 0 = no match
 */
export function getProfeMatchScore(nombreNorm, q) {
    if (q === '') return { matches: true, score: 4 };        // Vacío: todos
    if (nombreNorm === q) return { matches: true, score: 4 };  // Exacto
    if (nombreNorm.startsWith(q)) return { matches: true, score: 3 }; // Prefijo
    if (nombreNorm.includes(q)) return { matches: true, score: 2 };   // Substring
    return { matches: false, score: 0 };
}

/**
 * Filtra profesores con scoring consistente
 *
 * @param {Array} profesores - [{id, nombre, element, ...}, ...]
 * @param {string} query - Texto de búsqueda
 *
 * @returns {Array} Profesores filtrados y ordenados por score descendente
 */
export function filterProfesores(profesores, query) {
    const q = normalizeProfe(query);
    return profesores
        .map(p => {
            const nombreNorm = normalizeProfe(p.nombre);
            const result = getProfeMatchScore(nombreNorm, q);
            return result.matches ? { ...p, _matchScore: result.score } : null;
        })
        .filter(Boolean)
        .sort((a, b) => b._matchScore - a._matchScore);
}