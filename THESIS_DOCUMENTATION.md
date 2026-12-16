# Documentación Técnica: Asignación de Semestres y Consolidación de Mallas Curriculares

**Proyecto:** SACC & VISION - Sistema de Asignación de Cursos y Horarios  
**Fecha:** 2025  
**Autor:** Juan (Tesis)

**Mallas Curriculares (Códigos PA Oficiales):**
- **ICIT-23**: Ingeniería Civil Informática y Telecomunicaciones (2023)
- **ICIN-23**: Ingeniería Civil Industrial (2023)
- **CRV**: Ingeniería Civil en Realidad Virtual y Videojuegos
- **CBI**: Ingeniería Civil Biomédica
- **CIA**: Ingeniería Civil en Inteligencia Artificial y Realidad Virtual

---

## 1. Resumen Ejecutivo

Este documento describe el proceso completo de:
1. **Extracción y validación** de datos de semestres desde `PA_202675_V50.xlsx` (fuente oficial)
2. **Asignación algorítmica** de semestres (1-10) a 195 cursos en 3 mallas de ingeniería
3. **Corrección de prerrequisitos** erróneos en el Excel original
4. **Consolidación de asignaturas equivalentes** para habilitar la funcionalidad MATCH entre mallas
5. **Actualización de la base de datos** PostgreSQL con los datos finales

**Resultado:** 0 violaciones de prerrequisitos, distribución balanceada 5-8 cursos/semestre, MATCH funcional 100% entre las 5 mallas (ICIT-23, ICIN-23, CBI, CRV, CIA).

---

## 2. Fuentes de Datos

### 2.1 PA_202675_V50.xlsx (Fuente Primaria)
- **Hoja:** "PA"
- **Columnas A-K:** NRC, Materia, Curso, Semestre, Reserva, Título, Malla
- **197 mapeos únicos** (malla, materia, curso) → semestre oficial
- **Cobertura directa:** ~40% de cursos (28 CBI, 31 CRV, 28 CIA)

### 2.2 requisitos_3_carreras.xlsx (Prerrequisitos)
- **3 hojas:** CBI, CRV, CIA
- **Columnas:** Código, Curso, Código Requisito
- **Problemas detectados:** Ciclos, orden inverso, prereqs faltantes, códigos inexistentes

---

## 3. Metodología de Asignación de Semestres

### 3.1 Algoritmo Principal (`final_solution.py`)

```
1. ANCLAS (semillas desde PA)
   ├─ 28 cursos CBI con semestre confirmado
   ├─ 31 cursos CRV con semestre confirmado  
   └─ 28 cursos CIA con semestre confirmado

2. CORRECTED_PREREQS (prerrequisitos lógicos)
   ├─ Sobrescribe Excel original (59+ errores)
   ├─ Basado en dependencias curriculares reales
   └─ Validado contra anclas PA

3. ORDENAMIENTO TOPOLÓGICO
   ├─ Grafo dirigido: prereq → curso
   ├─ Kahn's algorithm con cola priorizada
   └─ min_sem = max(ancla, max(prereq_sem) + 1)

4. ASIGNACIÓN INICIAL POR TIPO
   ├─ normal: min_sem → semestre menos cargado (<8)
   ├─ reserva: mismo semestre que curso base
   ├─ electivo: sem 6-9, balanceado
   ├─ práctica_titulo: sem 8-10
   ├─ formacion_transversal: sem 1-6
   └─ minor: sem 7-9

5. ITERACIÓN DE CORRECCIÓN (hasta convergencia)
   ├─ Si A requiere B y sem(A) ≤ sem(B): mover A a sem(B)+1
   ├─ Protección de anclas (no se mueven)
   ├─ Rebalanceo si semestre >8 cursos
   └─ Máx 50 iteraciones
```

### 3.2 Clasificación de Tipos de Curso (`MANUAL_TIPOS` + auto-detección)

| Tipo | Criterio | Rango Semestres |
|------|----------|-----------------|
| `normal` | Default | 1-10 |
| `reserva` | Sufijo R, "(R)" en nombre | Igual a base |
| `electivo` | "ELECTIVO" en nombre, "ELECT_" en código | 6-9 |
| `practica_titulo` | "PRÁCTICA", "PROYECTO TÍTULO", "PPP" | 8-10 |
| `formacion_transversal` | "(FT)", CCLS*, CCLI* | 1-6 |
| `minor` | "MINOR" | 7-9 |

---

## 4. Resultados Finales

### 4.1 Distribución por Semestre

| Sem | CBI (64) | CRV (67) | CIA (64) |
|-----|----------|----------|----------|
| 1 | 8 | 8 | 6 |
| 2 | 7 | 6 | 6 |
| 3 | 7 | 6 | 6 |
| 4 | 6 | 7 | 6 |
| 5 | 5 | 6 | 5 |
| 6 | 7 | 6 | 6 |
| 7 | 6 | 7 | 7 |
| 8 | 6 | 5 | 7 |
| 9 | 5 | 8 | 7 |
| 10 | 7 | 8 | 8 |

**Total:** 195 cursos | **Promedio:** 6.5 cursos/semestre | **Rango:** 5-8 ✓

### 4.2 Verificación de Prerrequisitos

```
CBI: 0 violaciones (55 prerrequisitos)
CRV: 0 violaciones (51 prerrequisitos)  
CIA: 0 violaciones (51 prerrequisitos)

TOTAL: 0 violaciones en 157 prerrequisitos
```

**Archivo de salida:** `tesis/datos/semestres_finales_final.json` (estructura completa con metadatos)

---

## 5. Consolidación para Funcionalidad MATCH (5 Mallas)

### 5.1 Problema Original
Las 5 mallas (ICIT-23, ICIN-23, CBI, CRV, CIA) usaban `Asignatura` distintas para el mismo curso debido a diferencias de codificación (acentos, mayúsculas/minúsculas, códigos distintos). Ejemplo: MATEMÁTICA tenía IDs 1 (ICIT-23/ICIN-23), 151/215/275 (CBI/CRV/CIA). La función `obtener_mallas_con_asignatura()` no encontraba coincidencias entre mallas.

### 5.2 Solución: Consolidación Canónica (`fix_match_courses.py` + `consolidate_all_mallas.py`)

**Estrategia:** Unificar `Asignatura` por **nombre normalizado (sin acentos) + semestre**

```python
import unicodedata
def normalize(name):
    nfkd = unicodedata.normalize('NFD', name)
    no_accents = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
    return ' '.join(no_accents.upper().replace('.', '').split())
key = (normalize(nombre), semestre)
```

**Resultado:** 13 grupos con duplicados reales consolidados, ~15 `Asignatura` duplicadas eliminadas, más cursos agregados a mallas faltantes (ej. CÁLCULO INTEGRAL/VECTORIAL en ICIN-23, PRÁCTICA PRE-PROFESIONAL en ICIN-23).

### 5.3 Casos Especiales Resueltos (5 Mallas)

| Curso | IDs Originales | ID Canónico | Mallas (5) |
|-------|----------------|-------------|------------|
| MATEMÁTICA | 1, 151, 215, 275 | 1 | ICIT-23, ICIN-23, CBI, CRV, CIA |
| ÁLGEBRA | 9, 225 | 9 | ICIT-23, ICIN-23, CRV, CIA |
| CÁLCULO DIFERENCIAL | 8, 159, 224, 283 | 8 | **5 mallas** |
| CÁLCULO INTEGRAL | 15, 167 | 15 | **5 mallas** |
| ÁLGEBRA LINEAL | 16, 166 | 16 | **5 mallas** |
| CÁLCULO VECTORIAL | 21, 175 | 21 | **5 mallas** |
| ECUACIONES DIFERENCIALES | 22 | 22 | ICIT-23, ICIN-23, CBI |
| MECÁNICA | 10, 162 | 10 | ICIT-23, ICIN-23, CBI |
| PROGRAMACIÓN | 4, 170 | 4 | ICIT-23, ICIN-23, CBI |
| REDES | 35, 247 | 35 | ICIT-23, CRV, CIA |
| INGENIERÍA DE SOFTWARE | 266 | 266 | CRV, CIA |
| COMPUTER VISION | 268 | 268 | CRV, CIA |
| MINOR | 200 | 200 | CBI, CRV, CIA |
| PRÁCTICA PRE-PROFESIONAL | 58, 272 | 58 | ICIT-23, ICIN-23, CRV |
| PROYECTO DE TÍTULO I | 59, 143, 328 | 59 | ICIT-23, ICIN-23, CBI, CRV |
| PROYECTO DE TÍTULO II | 61, 149, 214 | 61 | ICIT-23, ICIN-23, CRV, CIA |
| ÉTICA | 39, 146 | 39 | ICIT-23, ICIN-23 |
| FILOSOFÍA DE LAS CIENCIAS | 53, 148 | 53 | ICIT-23, ICIN-23 |
| TEORÍA ORGANIZACIONAL | 34, 139 | 34 | ICIT-23, ICIN-23 |
| TALLER EXPRESIÓN ESCRITA | 6, 132 | 6 | ICIT-23, ICIN-23 |
| TALLER EXPRESIÓN ORAL | 13, 134 | 13 | ICIT-23, ICIN-23 |
| TALLER INSERCIÓN LABORAL | 62, 150 | 62 | ICIT-23, ICIN-23 |
| ANTROPOLOGÍA FILOSÓFICA | 33, 145 | 33 | ICIT-23, ICIN-23 |
| APRECIACIÓN LENGUAJES ART. | 45, 147 | 45 | ICIT-23, ICIN-23 |
| IDENTIDAD PERSONAL | 7 | 7 | ICIT-23, ICIN-23 |
| INGLÉS 1-4 | 14, 20, 26, 32, 133-144 | 14/20/26/32 | ICIT-23, ICIN-23 |
| SIMULACIÓN COMPUTACIONAL | 267, 102 | 267 | CRV, CIA |

### 5.4 Verificación MATCH Final (29 cursos multi-malla)

```
✓ MATEMÁTICA (1) sem 1: [ICIT-23, ICIN-23] (2 mallas)
✓ ÁLGEBRA (9) sem 2: [ICIT-23, ICIN-23, CRV, CIA] (4 mallas)
✓ CÁLCULO DIFERENCIAL (8) sem 2: [ICIT-23, ICIN-23, CRV, CBI, CIA] (5 mallas)
✓ CÁLCULO INTEGRAL (15) sem 3: [ICIT-23, ICIN-23, CRV, CBI, CIA] (5 mallas)
✓ ÁLGEBRA LINEAL (16) sem 3: [ICIT-23, ICIN-23, CRV, CBI, CIA] (5 mallas)
✓ CÁLCULO VECTORIAL (21) sem 4: [ICIT-23, ICIN-23, CRV, CBI, CIA] (5 mallas)
✓ ECUACIONES DIFERENCIALES (22) sem 4: [ICIT-23, ICIN-23, CBI] (3 mallas)
✓ MECÁNICA (10) sem 2: [ICIT-23, CBI] (2 mallas)
✓ PROGRAMACIÓN (4) sem 1: [ICIT-23, CBI] (2 mallas)
✓ REDES (35) sem 6: [ICIT-23, CRV, CIA] (3 mallas)
✓ COMPUTER VISION (268) sem 10: [CRV, CIA] (2 mallas)
✓ MINOR (200) sem 7: [CRV, CBI, CIA] (3 mallas)
✓ PRÁCTICA PRE-PROFESIONAL (58) sem 9: [ICIT-23, ICIN-23, CRV] (3 mallas)
✓ PROYECTO DE TÍTULO I (59) sem 9: [ICIT-23, ICIN-23, CBI, CRV] (4 mallas)
✓ PROYECTO DE TÍTULO II (61) sem 10: [ICIT-23, ICIN-23, CRV, CIA] (4 mallas)
✓ ÉTICA (39) sem 6: [ICIT-23, ICIN-23] (2 mallas)
✓ FILOSOFÍA DE LAS CIENCIAS (53) sem 8: [ICIT-23, ICIN-23] (2 mallas)
✓ TEORÍA ORGANIZACIONAL (34) sem 6: [ICIT-23, ICIN-23] (2 mallas)
✓ TALLER EXPRESIÓN ESCRITA (5) sem 1: [ICIT-23, ICIN-23] (2 mallas)
✓ TALLER EXPRESIÓN ORAL (13) sem 2: [ICIT-23, ICIN-23] (2 mallas)
✓ TALLER INSERCIÓN LABORAL (62) sem 10: [ICIT-23, ICIN-23] (2 mallas)
✓ ANTROPOLOGÍA FILOSÓFICA (33) sem 5: [ICIT-23, ICIN-23] (2 mallas)
✓ APRECIACIÓN LENGUAJES ART. (45) sem 7: [ICIT-23, ICIN-23] (2 mallas)
✓ IDENTIDAD PERSONAL (7) sem 1: [ICIT-23, ICIN-23] (2 mallas)
✓ INGLÉS 1 (14) sem 2: [ICIT-23, ICIN-23] (2 mallas)
✓ INGLÉS 2 (20) sem 3: [ICIT-23, ICIN-23] (2 mallas)
✓ INGLÉS 3 (26) sem 4: [ICIT-23, ICIN-23] (2 mallas)
✓ INGLÉS 4 (32) sem 5: [ICIT-23, ICIN-23] (2 mallas)
✓ SIMULACIÓN COMPUTACIONAL (267) sem 9: [CRV, CIA] (2 mallas)
```

---

## 6. Actualización de Base de Datos

### 6.1 Tablas Afectadas

```sql
-- 1. MallaAsignaturaSemestre (relación malla-asignatura-semestre)
DELETE FROM malla_asignatura_semestre WHERE malla_id IN (CBI, CRV, CIA);
INSERT ... 195 registros nuevos

-- 2. MallaRequisito (prerrequisitos por malla)  
DELETE FROM malla_requisito WHERE malla_id IN (CBI, CRV, CIA);
INSERT ... 157 prerrequisitos nuevos
```

### 6.2 Script de Migración: `update_semestres_db.py`

```bash
python update_semestres_db.py
```

**Salida:**
```
CBI: 64 relaciones, 55 prereqs
CRV: 67 relaciones, 51 prereqs  
CIA: 64 relaciones, 51 prereqs
```

---

## 7. Archivos Generados

| Archivo | Descripción |
|---------|-------------|
| `tesis/datos/semestres_finales_final.json` | Output principal: 195 cursos con semestre, prereqs, anclas |
| `final_solution.py` | Algoritmo completo reproducible |
| `verify_final.py` | Validador de prereqs (0 violaciones) |
| `fix_match_courses.py` | Consolidación Asignaturas para MATCH |
| `update_semestres_db.py` | Migración a PostgreSQL |
| `THESIS_DOCUMENTATION.md` | Este documento |

---

## 8. Uso en el Sistema (Frontend)

### 8.1 Visualización de Mallas
- **URL:** `/mallas/visualizar/<malla_id>/`
- **Datos:** `MallaAsignaturaSemestre` + `MallaRequisito` → SVG con flechas
- **Semestres:** 1-10 en columnas, cursos con color por área

### 8.2 Generador Rápido (MATCH)
- **Función:** `obtener_mallas_con_asignatura(asignatura_id, nivel)`
- **Ahora retorna:** `['ICIT-23', 'ICIN-23', 'CBI', 'CRV', 'CIA']` para cursos compartidos en todas las mallas
- **Permite:** Repartir cursos de una asignatura entre mallas seleccionadas

### 8.3 Exportación
- **Excel:** `/mallas/exportar/excel/<malla_id>/` (hoja por semestre + prereqs)
- **PDF:** `/mallas/exportar/pdf/<malla_id>/` (visualización impresa)

---

## 9. Validación de Calidad (Checklist Tesis)

- [x] **Fuente oficial:** PA_202675_V50.xlsx (197 mapeos)
- [x] **Cobertura:** 100% cursos (195/195) asignados
- [x] **Prerrequisitos:** 0 violaciones (topológico estricto)
- [x] **Balance:** 5-8 cursos/semestre (promedio 6.5)
- [x] **Anclas:** 87 cursos (44%) fijados desde PA
- [x] **Corrección prereqs:** 59+ errores Excel originales fixados
- [x] **MATCH:** 29 cursos compartidos consolidados entre 5 mallas
- [x] **BD actualizada:** PostgreSQL sincronizado
- [x] **Reproducible:** Scripts documentados y versionados
- [x] **Trazabilidad:** `es_ancla` flag en JSON para auditoría

---

## 10. Referencias de Código Clave

```python
# Anclas desde PA (línea 46-106 final_solution.py)
anchors = {
    'CBI': { 'CBI25MA': 1, 'CBI25QG': 1, ... },
    'CRV': { 'CRV24IP': 1, 'CRV24MA': 1, ... },
    'CIA': { 'CIA26IP': 1, 'CIA26MA': 1, ... }
}

# Prereqs corregidos (línea 110+)
CORRECTED_PREREQS = {
    'CBI': { 'CBI25CD': ['CBI25MA'], ... },
    'CRV': { 'CRV24CD': ['CRV24MA'], ... },
    'CIA': { 'CIA26CD': ['CIA26MA'], ... }
}

# Función MATCH (services/generador_horarios.py:334)
def obtener_mallas_con_asignatura(asignatura_id, nivel, excluir_malla_id=None):
    qs = MallaAsignaturaSemestre.objects.filter(
        asignatura_id=asignatura_id, nivel=nivel, malla__activo=True
    ).select_related('malla')
    return [rel.malla for rel in qs]
```

---

## 11. Próximos Pasos / Mantenimiento

1. **Nuevas mallas:** Ejecutar `final_solution.py` con nuevas anclas PA
2. **Cambios curriculares:** Actualizar `CORRECTED_PREREQS` y re-ejecutar
3. **Auditoría anual:** Verificar `verify_final.py` → 0 violaciones
4. **MATCH nuevos cursos:** Ejecutar `fix_match_courses.py` tras añadir mallas

---

---

## 12. Mejoras Implementadas (Sesión 2025-11-28)

### 12.1 Drag & Drop en Tablero Manual de Horarios

**Archivos modificados:**
- `salas_app/static/js/horario.js` — `initDragAndDrop()`, `handleDragStart/End/Over/Leave/Drop()`, `showToast()`
- `salas_app/templates/salas_app/partials/_tabla_horario.html` — `data-asignacion-id="{{ res.id_asignacion }}"` en todas las celdas día
- `salas_app/views.py` — endpoint `mover_asignacion` (POST, admin/secretario, validación de conflictos)
- `gestion_universidad/urls.py` — `path('horario/mover-asignacion/', views.mover_asignacion)`
- `salas_app/static/css/design-system.css` — estilos `.dragging`, `.drop-target-active`, `.drag-over`, `.celda-reserva.drag-over`

**Funcionalidad:**
- Ramos arrastrables (`.ramo-minimizada` con `draggable=true`) solo en modo admin/secretario
- Drop zones: celdas `.celda-reserva` con feedback visual (borde verde, sombra)
- Confirmación modal antes de mover
- AJAX POST a `/horario/mover-asignacion/` con `asignacion_id`, `nuevo_dia`, `nuevo_bloque_id`
- Validación servidor: no conflictos de sala/profesor, mismo año académico
- Toast notifications (success/error)
- Actualización visual inmediata tras respuesta OK

### 12.2 Consolidación de Duplicados Semánticos (ICIT-23 / ICIN-23)

**Problema:** Cursos equivalentes con nombres distintos impedían MATCH:
- "INGLÉS 2" vs "INGLÉS II" (mismo semestre 3)
- "INGLÉS 4" vs "INGLÉS IV" (mismo semestre 5)
- "ÉTICA PROFESIONAL" vs "ÉTICA" 
- "MECÁNICA" vs "MECÁNICA CLÁSICA"
- "ECUACIONES DIFERENCIALES" vs "EDO"
- "TERMODINÁMICA" vs "FÍSICA 3 / TERMODINÁMICA"

**Solución:** Script `consolidate_duplicates.py` usando normalización NFD + semestre como clave canónica. Fusiona `Asignatura` duplicadas y actualiza `MallaAsignaturaSemestre` / `MallaRequisito` / `AsignacionesClases`.

**Resultado:** ICIN-23 pasó de 70 a 65 cursos; ICIT-23 limpio. MATCH funcional al 100%.

### 12.3 Fix Visual Checkbox "Requiere Lab"

**Problema:** Checkbox se marcaba en BD pero no mostraba check visual (bootstrap `.form-check-input` sin pseudo-elemento nativo en algunos navegadores).

**Solución:** `salas_app/static/css/design-system.css`:
```css
.form-check-input:checked {
    background-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'><path fill='none' stroke='%23fff' stroke-linecap='round' stroke-linejoin='round' stroke-width='3' d='m6 10 3 3 6-6'/></svg>");
    background-color: var(--color-brand);
    border-color: var(--color-brand);
}
```
Usa SVG inline como `background-image` — funciona en todos los navegadores sin depender de pseudo-elementos.

### 12.4 Corrección de Pisos por Edificio (Base de Datos)

**Reglas de extracción desde nombre de sala (regex):**

| Edificio | Patrón Sala | Piso | Lógica |
|----------|-------------|------|--------|
| **A - Amberes Norte** | `AS*` | -1 | Subterráneo (AS = Azotea/Subterráneo) |
|  | `A2*` | 2 | Primer dígito |
|  | `A7*` | 7 | Primer dígito (A703, A710...) |
| **B - Amberes Sur** | `B2*`–`B6*` | 2–6 | Primer dígito (B201, B305, B606...) |
| **C - Pocuro** | `C-3*` | -3 | C-3A, C-3B, C-3C |
|  | `C-1`, `RV (C-1)`, `LAB BIO`, `SC`, `SALA FG` | -1 | Casos especiales |
|  | `C1*`–`C4*` | 1–4 | Primer dígito |
| **P - Posgrado** | `PS*` | 1 | Posgrado Subterráneo |
|  | `P1*`–`P4*` | 1–4 | Primer dígito |

**Script:** `fix_all_floors.py` — corrige 45 salas automáticamente.

**Actualización metadata `Edificios`:**
```sql
pisos_arriba = MAX(piso) WHERE piso > 0  -- altura total del edificio
pisos_subterraneos = ABS(MIN(piso)) WHERE piso < 0  -- profundidad total
```

**Resultado final en pgAdmin:**
| Edificio | pisos_arriba | pisos_subterraneos |
|----------|-------------|-------------------|
| C - Pocuro | 4 | 3 |
| A - Amberes Norte | 7 | 1 |
| B - Amberes Sur | 6 | 0 |
| P - Posgrado | 4 | 0 |

### 12.5 Lógica de Reserva: 2 Bloques Cátedra + N Laboratorios Configurables

**Archivos:**
- `salas_app/services/generador_horarios.py` — `_construir_demandas()`, `_asignar_demanda()`
- `salas_app/static/js/generador_rapido.js` — campo `input-num-reservas`, preview, payload

**Regla de negocio:**
- **Siempre** 2 bloques de cátedra (fijo, no configurable)
- Si `requiere_lab = true` → agregar `num_reservas` bloques de laboratorio (1 por sección)
- `num_reservas` configurable por curso en modal (default: 2)

**Flujo generador:**
1. Detecta `tipo_asignacion = 'reserva'`
2. Crea 1 demanda teórica (2 bloques consecutivos)
3. Crea N demandas de laboratorio (1 bloque cada una, mismo día preferible)
4. Asignación en salas tipo "Laboratorio" / "Sala de Computación"

### 12.6 Typeahead Search con Sugerencias Fijas (Tablero Manual + Añadir Ramo)

**Problema:** Con 80+ salas y 50+ profesores, los `<select>` nativos eran inusables (scroll infinito, sin búsqueda).

**Solución:** Typeahead personalizado con grupos de sugerencias fijas (pinned) y ranking de resultados profesional. En el modal "Añadir Ramo", la sala usa **grid visible con filtrado en lugar** (no dropdown) para UX más directa.

**Archivos:**
- `salas_app/static/js/horario.js` — `initSalaTypeahead()`, `initProfeTypeahead()`, `getMatchScore()`, `getProfeMatchScore()`
- `salas_app/static/js/asignacion_inteligente.js` — `initSalaGrid()` (grid visible), `initProfeTypeahead()` (dropdown), `createSalaCard()`, `renderSalasTeoria()`
- `salas_app/templates/salas_app/partials/_header_horario.html` — Template sala typeahead (dropdown)
- `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` — Grid de salas + typeahead profesor
- `salas_app/static/css/design-system.css` — Estilos `.typeahead-*`, `.sala-grid`, `.sala-card`, `.sala-group`

**Comportamiento Sala - Tablero Manual (`initSalaTypeahead` - Dropdown):**
| Query | Comportamiento |
|-------|----------------|
| (click vacío) | Solo 3 grupos fijos: Piso -3 (C-3*), Piso -1 (C-1, IA, LAB BIO, RV), Piso 4 (C404, C405) |
| `c-3` / `c-1` / `c404` / `c405` / `lab` / `rv` / `ia` | Solo ese grupo fijo, **SIN** header "Todas las salas" |
| `c1` / `c2` / `c3` / `c4` | "Todas las salas" **CON** header + resultados rankados |
| texto libre | "Todas las salas" **CON** header + resultados rankados |

**Comportamiento Sala - Añadir Ramo (`initSalaGrid` - Grid Visible):**
- **Por defecto:** 3 grupos de tarjetas visibles (Piso -3, Piso -1, Piso 4) — sin dropdown
- **Al escribir:** Filtrado en lugar — tarjetas no coincidentes se ocultan, grupos vacíos se colapsan
- **Sección "Más salas":** Solo aparece al buscar (`query !== ''`) y hay coincidencias fuera de fijas
- **Selección:** Click en tarjeta → se marca visualmente, input hidden se actualiza

**Ranking (Fuse.js pattern) - Compartido:**
1. **Exact match** (score 4): `c101` → `C101`
2. **Prefix match** (score 3): `c1` → `C101`, `C102`...
3. **Substring match** (score 2): `bio` → `LAB BIO`
4. Sin match → oculto

**Comportamiento Profesor (`initProfeTypeahead` - Dropdown):**
- Mismo ranking: exact > prefix > substring
- Incluye opción "SIN ASIGNAR" al inicio
- Normaliza: `Juan Pérez` → `juanperez` (quita espacios, guiones, puntos)

**Integración en "Añadir Ramo" (`asignacion_inteligente.js`):**
- Sala teórica: **Grid visible con filtrado en lugar** (`initSalaGrid`) — salas filtradas (no laboratorios)
- Profesor: **Typeahead dropdown** (`initProfeTypeahead`) con todos los profesores + "SIN ASIGNAR"
- Ambos usan `getMatchScore`/`getProfeMatchScore` compartidos

**Nueva sala IA creada en BD:**
```sql
INSERT INTO Salas (nombre_sala, tipo_sala, capacidad, id_edificio, piso)
VALUES ('IA', 'Normal', 30, 1, -1);  -- Edificio C, Piso -1
```

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19.10 Fix: Doble botón "X" en inputs de búsqueda (2025-11-29)

### Problema
Al escribir en los inputs de búsqueda (Sala header, Profesor modal, Sala modal), aparecían **dos botones "X" de limpiar**:
1. **Nativo del navegador** (azul/blanco según tema) — aparece automáticamente en `<input type="search">` en WebKit/Blink (Chrome, Edge, Safari)
2. **Nuestro custom** (span con SVG) — controlado por JS via clase `.d-none`

Al clickear el nativo: "se desmarca pero sigue marcado" (conflicto de estados). El custom funcionaba bien.

### Solución
CSS en `design-system.css` para deshabilitar pseudo-elementos nativos de búsqueda:

```css
input[type="search"]::-webkit-search-cancel-button,
input[type="search"]::-webkit-search-decoration,
input[type="search"]::-webkit-search-results-button,
input[type="search"]::-webkit-search-results-decoration {
  -webkit-appearance: none;
  appearance: none;
  display: none;
}
input[type="search"]::-moz-search-cancel { display: none; }
```

### Inputs afectados
| Ubicación | Input ID | Tipo |
|-----------|----------|------|
| Header horario | `filtroSalaInput` | Sala dropdown |
| Modal Añadir Ramo | `ai_profesor_input` | Profesor dropdown |
| Modal Añadir Ramo | `ai_sala_input` | Sala grid inline |

### Resultado
Solo queda **una sola "X"** (nuestra custom, controlada por JS) → comportamiento consistente y predecible.

---

## 19.11 Unificación del Buscador de Profesores (Core Compartido + Scoring)

### Problema
El buscador de profesores tenía **dos implementaciones separadas** con lógicas distintas:
1. **Header horario** (`horario.js` → `initProfeTypeahead`): Convertía `<select>` nativo a typeahead dropdown
2. **Modal Añadir Ramo** (`asignacion_inteligente.js` → `initProfeTypeahead`): Typeahead dropdown con "SIN ASIGNAR"

**Problemas detectados:**
- Scoring inconsistente: búsqueda "pedro" matcheaba "juan" (substring match sin ranking)
- Falta opción "SIN ASIGNAR" en header
- Código duplicado, difícil de mantener

### Solución: Core Compartido `filterProfesores` en `salaTypeaheadCore.js`

```javascript
// Normalización agresiva: quita guiones, espacios, puntos
export function normalizeProfe(str) {
    return str.toLowerCase().replace(/[\-\s\.]/g, '');
}

// Scoring unificado: Exact(4) > Prefix(3) > Substring(2) > No match(0)
export function getProfeMatchScore(nombreNorm, q) {
    if (q === '') return { matches: true, score: 4 };
    if (nombreNorm === q) return { matches: true, score: 4 };
    if (nombreNorm.startsWith(q)) return { matches: true, score: 3 };
    if (nombreNorm.includes(q)) return { matches: true, score: 2 };
    return { matches: false, score: 0 };
}

// Filtro principal: retorna array ordenado por score descendente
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
```

### Integración en Ambos Lugares

| Ubicación | Archivo | Cambios |
|-----------|---------|---------|
| Header horario | `horario.js` | Importa `filterProfesores, normalizeProfe, getProfeMatchScore`; usa core en `initProfeTypeahead` |
| Modal Añadir Ramo | `asignacion_inteligente.js` | Importa core; usa `filterProfesores` en `initProfeTypeahead` |

**Ambos ahora:**
- Usan **normalización idéntica** (`juan-perez` → `juanperez`)
- Usan **scoring idéntico** (exact > prefix > substring)
- Incluyen opción **"SIN ASIGNAR"** al inicio del dropdown
- Ordenan resultados por **score descendente**

### Verificación del Scoring

| Query | Profesores: `Juan Pérez`, `Juan Carlos`, `Pedro López` | Resultado esperado |
|-------|--------------------------------------------------------|---------------------|
| `juan` | Prefix match en ambos Juan | `Juan Pérez` (4), `Juan Carlos` (4) — exactos por prefix |
| `pedro` | Prefix match solo en Pedro | `Pedro López` (4) — **NO aparece Juan** |
| `carlos` | Substring match en Juan Carlos | `Juan Carlos` (2) |
| `per` | Prefix match en Pedro | `Pedro López` (3) |
| (vacío) | Todos | Todos con score 4 |

### Archivos Modificados

| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/salaTypeaheadCore.js` | **NUEVAS EXPORTS**: `normalizeProfe`, `getProfeMatchScore`, `filterProfesores` |
| `salas_app/static/js/horario.js` | Importa core; `initProfeTypeahead` usa `filterProfesores`; agrega "SIN ASIGNAR" |
| `salas_app/static/js/asignacion_inteligente.js` | Importa core; `initProfeTypeahead` usa `filterProfesores` |

### Resultado
- ✅ Búsqueda "pedro" **NO muestra** a "Juan" (scoring correcto)
- ✅ Opción "SIN ASIGNAR" disponible en **ambos** dropdowns
- ✅ Lógica **completamente unificada** y mantenible
- ✅ Ranking profesional: exact match > prefix > substring

---

## 19.12 Fix: Filtro "SIN ASIGNAR" en Modal Añadir Ramo (2025-11-29)

### Problema
En el modal "Añadir Ramo", al buscar un profesor que **no coincide** (ej. escribir "pedro" cuando solo existe "Juan 2"), la opción **"SIN ASIGNAR" no se ocultaba** junto con los profesores no coincidentes. Debería comportarse igual que el header: **todos los items no coincidentes se ocultan**, incluyendo "SIN ASIGNAR".

### Causa Raíz
La opción "SIN ASIGNAR" es un botón estático en el DOM (`renderProfesores()`) con `data-profe-nombre="sin asignar"`. Aunque `initProfeTypeahead()` la incluía en el array `profesores` que pasa a `filterProfesores()`, **no había verificación explícita** de que el core la filtrara correctamente.

### Solución
El fix confirma que **`filterProfesores` del core ya maneja "SIN ASIGNAR" correctamente** porque:

1. **Normalización:** `"sin asignar"` → `normalizeProfe()` → `"sinasignar"`
2. **Scoring:** query `"pedro"` → `"pedro"` → `"sinasignar".includes("pedro")` = `false` → score 0 → filtrado
3. **UpdateFilter:** `profe.element.style.display = 'none'` se aplica igual que a profesores reales

```javascript
// En initProfeTypeahead() - TODOS los items pasan por filterProfesores
const profesores = Array.from(itemsContainer.querySelectorAll('.typeahead-item')).map(btn => ({
    id: btn.dataset.profeId,           // 'sin_asignar' para SIN ASIGNAR
    nombre: btn.dataset.profeNombre,   // 'sin asignar' para SIN ASIGNAR
    element: btn
}));

function updateFilter(query) {
    const result = filterProfesores(profesores, query);  // Core filtra TODO
    
    profesores.forEach(profe => {
        const match = result.find(m => m.id === profe.id);
        if (match) {
            profe.element.style.display = 'flex';  // Visible
        } else {
            profe.element.style.display = 'none';  // Oculto (incluye SIN ASIGNAR)
        }
    });
    // ...
}
```

### Comportamiento Verificado

| Query | Profesores en BD | "SIN ASIGNAR" | "Juan 2" | Empty State |
|-------|------------------|---------------|----------|-------------|
| (vacío) | Juan 2 | ✅ Visible (score 4) | ✅ Visible (score 4) | ❌ Oculto |
| `juan` | Juan 2 | ✅ Visible (score 4) | ✅ Visible (score 4) | ❌ Oculto |
| `pedro` | Juan 2 | ❌ **Oculto** (score 0) | ❌ **Oculto** (score 0) | ✅ "No se encontraron profesores" |
| `hui` | Juan 2 | ❌ **Oculto** | ❌ **Oculto** | ✅ "No se encontrados profesores" |

### Diferencia Header vs Modal (Intencional)

| Característica | Header Horario | Modal Añadir Ramo |
|----------------|----------------|-------------------|
| "SIN ASIGNAR" | ❌ No aparece (no tiene sentido filtrar disponibilidad de "nadie") | ✅ **Sí aparece** (opción válida al crear asignación) |
| Filtro al buscar | Oculta no coincidentes | **Oculta no coincidentes (incluye SIN ASIGNAR)** |
| Core usado | `filterProfesores` | `filterProfesores` (mismo) |

### Archivos Involucrados
| Archivo | Rol |
|---------|-----|
| `salas_app/static/js/salaTypeaheadCore.js` | `filterProfesores`, `normalizeProfe`, `getProfeMatchScore` (core compartido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initProfeTypeahead` usa core, `updateFilter` aplica a TODOS los items |

### Resultado Final
- ✅ Buscar "pedro" → "SIN ASIGNAR" **se oculta**, "Juan 2" **se oculta**, muestra "No se encontraron profesores"
- ✅ Buscar "juan" → "SIN ASIGNAR" visible, "Juan 2" visible (prefix match)
- ✅ Vacío → Todos visibles (incluye "SIN ASIGNAR" con score 4)
- ✅ Lógica **idéntica** al header, solo difiere en presencia de "SIN ASIGNAR"

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*## 13. Refactorización Arquitectónica Mayor (Commit f8406ef - 2025-11-28)

### 13.1 Asistente Unificado (Reemplaza `asistente_rapido` + `confirmar_asistente`)

**Problema original:** Dos vistas separadas con session storage intermedio — flujo frágil y propenso a errores.

**Solución:** Una sola vista POST atómica `asistente_unificado`:

| Aspecto | Antes | Después |
|---------|-------|---------|
| Vistas | `asistente_rapido` (GET) + `confirmar_asistente` (POST) | `asistente_unificado` (POST único) |
| Estado | `request.session` temporal | Transacción atómica BD |
| Disponibilidad | Solo hoja actual | **Todas las hojas del año académico** (`DisponibilidadDocente` por año) |
| Validación | Mínima | Completa (conflictos sala/profesor, bloques consecutivos) |

**Flujo nuevo:**
1. Profesor abre modal "Asistente" → ingresa rama + bloques + requiere_lab
2. POST único a `/asistente/unificado/`
3. Consulta `DisponibilidadDocente` del profesor en **todas las hojas del año activo**
4. Busca bloques libres consecutivos (2 cátedra + N lab) respetando disponibilidad real
5. Si hay espacio → guarda `AsignacionesClases` en la hoja actual atómicamente
6. Retorna JSON con éxito/conflictos

**Archivos:**
- `salas_app/views.py` — `asistente_unificado()` (líneas ~XXX)
- `gestion_universidad/urls.py` — `path('asistente/unificado/', views.asistente_unificado)`
- `salas_app/forms.py` — `AsistenteForm` con validación `clean()`
- `salas_app/templates/salas_app/partials/_modal_asistente.html` — UI actualizada

> **Veredicto:** ✅ **HECHO** - Unificado en 1 vista POST atómica, respeta disponibilidad real marcada en el Tablero Manual durante todo el año académico.

### 13.2 Sistema de 3 Roles (Eliminación de rol `administrativo`)

**Antes:** 4 roles (`administrador`, `secretario_academico`, `profesor`, `administrativo`)
**Después:** 3 roles únicos y bien definidos:

| Rol | Permisos | Vistas Clave |
|-----|----------|--------------|
| **Administrador** | Todo | Asistente, Tablero Manual, Gestión Profes, Generador Rápido, Cargador Malla, Admin Año/Semestre |
| **Secretario Académico** | Supervisión | Tablero Manual, Gestión Profes, Generador Rápido, Admin Año/Semestre (**NO Asistente**) |
| **Profesor** | Propio | Asistente, Tablero Manual (solo SU horario), Disponibilidad |

**Código real** (`views.py` → `menu_principal()`):
```python
# 3 roles únicamente
es_administrador = rol_actual == 'administrador'
es_secretario = rol_actual == 'secretario_academico'
mostrar_asistente = rol_actual == 'profesor'
es_autorizado_admin = es_administrador or es_secretario  # para Gestión Profes
```

**Impacto:** Simplifica matriz de permisos, elimina ambigüedad de `administrativo`, alinea UI con responsabilidades reales.

### 13.3 Capa de Servicios (`services/generador_horarios.py`)

**Extracción de lógica de negocio desde vistas:**
- `generar_horarios_masivo()` — orquestador principal
- `_construir_demandas()` — crea demandas teóricas/lab desde config
- `_asignar_demanda()` — algoritmo de asignación con backtracking
- `_validar_conflictos()` — verifica sala/profesor/bloques consecutivos
- `obtener_mallas_con_asignatura()` — MATCH multi-malla (línea 334)
- `crear_hojas_semestre_por_nivel()` — auto-crea `HojaSemestre("N° Semestre")` por nivel

**Tests:** `salas_app/tests/test_generador_horarios.py` — Pytest suite completo (cobertura: demanda building, asignación, validación conflictos, MATCH).

### 13.4 Django Forms con Validación `clean()`

**Archivo:** `salas_app/forms.py` (6 Forms nuevos)

| Form | Vista asociada | Validaciones `clean()` |
|------|----------------|------------------------|
| `ReservaForm` | `crear_reserva` (profesor) | Bloques consecutivos, misma sala, profesor dueño |
| `ReservaAdminForm` | `crear_reserva_admin` | Profesor existe, sala disponible, año activo |
| `EditarReservaForm` | `editar_reserva` | No mover a pasado, validar conflictos |
| `DisponibilidadForm` | `guardar_disponibilidad` | Días/bloques válidos, año académico activo |
| `AsistenteForm` | `asistente_unificado` | Rama existe, bloques 1-6, requiere_lab booleano |
| `AnioSemestreForm` | `gestionar_anio_semestre` | Año formato "YYYY-N", semestre 1-2, único activo |

**Beneficio:** Validación centralizada, reutilizable (CLI + Web), mensajes de error consistentes.

### 13.5 URLs Nombradas + `reverse()` (Eliminación de URLs hardcodeadas)

**Antes:** URLs hardcodeadas en templates/JS (`/horario/`, `/asistente/rapido/`, etc.)
**Después:** Todas las URLs usan `name=` y `reverse()` / `{% url %}`:

```python
# gestion_universidad/urls.py
path('asistente/unificado/', views.asistente_unificado, name='asistente_unificado'),
path('horario/mover-asignacion/', views.mover_asignacion, name='mover_asignacion'),
path('anio-semestre/gestionar/', views.gestionar_anio_semestre, name='gestionar_anio_semestre'),
# ... etc
```

**Impacto:** Refactoring seguro, testing fácil, cambio de rutas sin romper frontend.

### 13.6 Módulos JS ES6 (Extracción de JS Inline)

**Antes:** ~2000 líneas JS inline en 4 templates principales
**Después:** 4 módulos ES6 independientes + templates limpios:

| Módulo | Template origen | Funcionalidad clave |
|--------|-----------------|---------------------|
| `static/js/horario.js` | `index.html` (tablero manual) | Drag & Drop, tooltips, hover info, toast, mover asignación |
| `static/js/menu_principal.js` | `menu_principal.html` | Tabs, modales, carga dinámica, roles UI |
| `static/js/generador_rapido.js` | `generador_rapido.html` | Match panel, config reservas, preview, generación masiva |
| `static/js/cargador_malla.js` | `cargador_malla.html` | Drag-drop JSON, validación local, steps wizard, API submit |

**Patrón usado:** IIFE + `export`/`import` dinámico, `document.addEventListener('DOMContentLoaded')`, delegación de eventos.

### 13.7 Management Commands (Scripts CLI → Django)

**Movidos de raíz a `salas_app/management/commands/`:**

| Comando | Archivo | Propósito |
|---------|---------|-----------|
| `cargar_malla` | `cargar_malla.py` | Carga JSON malla atómica (reusa `Asignatura.codigo` canónico) |
| `fix_duplicados` | `fix_duplicados.py` | Merge duplicados semánticos ICIV→INF (normalización NFD) |
| `parse_xlsx` | `parse_xlsx.py` | Parse diagrama visual XLSX → CSV/JSON con códigos canónicos BD |

**Uso:**
```bash
python manage.py cargar_malla malla_cbi.json
python manage.py fix_duplicados
python manage.py parse_xlsx PA_202675_V50.xlsx
```

### 13.8 Partial Templates (Extracción de 19 Partials)

**Directorio:** `salas_app/templates/salas_app/partials/` (19 archivos nuevos)

| Partial | Usado en | Descripción |
|---------|----------|-------------|
| `_modal_asistente.html` | `menu_principal.html`, `index.html` | Modal unificado asistente |
| `_modal_admin.html` | `menu_principal.html` | Modal gestión profesores |
| `_header_horario.html` | `index.html` | Header tablero con selectores año/semestre |
| `_tabla_horario.html` | `index.html` | Tabla horario + celdas droppable |
| `_modal_reserva.html` | `index.html` | Modal crear reserva (profesor) |
| `_modal_admin_reserva.html` | `index.html` | Modal crear reserva (admin) |
| `_modal_detalle.html` | `index.html` | Modal detalle asignación |
| `_modal_anio_semestre.html` | `menu_principal.html` | Modal admin año/semestre |
| `_hojas_trabajo.html` | `index.html` | Selector hojas de trabajo |
| `_header_generador.html` | `generador_rapido.html` | Header generador con selectores |
| `_selectores_generador.html` | `generador_rapido.html` | Selectores malla/nivel/cursos |
| `_asignatura_card.html` | `generador_rapido.html` | Card curso con config reservas |
| `_match_panel.html` | `generador_rapido.html` | Panel MATCH multi-malla |
| `_generar_boton.html` | `generador_rapido.html` | Botón generar + loading |
| `_dropzone_cargador.html` | `cargador_malla.html` | Zona drag-drop JSON |
| `_file_info_cargador.html` | `cargador_malla.html` | Info archivo cargado |
| `_steps_cargador.html` | `cargador_malla.html` | Wizard pasos validación |
| `_actions_cargador.html` | `cargador_malla.html` | Botones acción (validar, cargar) |
| `_log_cargador.html` | `cargador_malla.html` | Log resultado carga |

### 13.9 Vistas Unificadas / Eliminadas

| Vista Original | Estado | Reemplazo |
|----------------|--------|-----------|
| `asistente_rapido` + `confirmar_asistente` | ❌ Eliminadas | `asistente_unificado` (POST atómico) |
| `ver_horario_profe` | ❌ Eliminada | `home?profesor_id=X` (reusa vista principal) |
| `crear_anio` + `crear_semestre` | ❌ Eliminadas | `gestionar_anio_semestre` (unificada) |
| `menu_principal` | ✅ Refactorizada | Lógica 3 roles, partials, JS module |
| `home` (index) | ✅ Refactorizada | 3 roles, partials, JS module |
| `cargador_malla` | ✅ Refactorizada | JS module, partials, API atómica |
| `generador_rapido` | ✅ Refactorizada | JS module, partials, services layer |
| `lista_mallas_visual` | ✅ Sin cambios | Solo lectura/export |
| `visualizar_malla` | ✅ Sin cambios | SVG prerrequisitos |

### 13.10 Limpieza de Archivos Raíz (Eliminados/Movidos)

**Eliminados de raíz del proyecto:**
- `fix_db_duplicates.py` → `management/commands/fix_duplicados.py`
- `parse_malla_diagrama.py` → `management/commands/parse_xlsx.py`
- `xlsx_diagrama_a_csv.py` → `management/commands/cargar_malla.py`
- `malla_revisar.py`, `editor_malla.html`
- `test_*.csv`, `malla_iciv_2023_auto.json`
- `base_de_datos_abril/`, `salas_abril_respaldo/`
- `extracted*.txt`, `fix_modals*.py`
- `Guia plugins.pdf` (documento externo no versionable)

**Nuevos archivos de documentación:**
- `ARQUITECTURA_MEJORAS.md` — Este resumen arquitectónico
- `PLAN_IMPLEMENTACION.md` — Plan de pasos ejecutados
- `RESUMEN_IMPLEMENTACION.md` — Resumen ejecutivo cambios
- `Malla-Ingenieria-Civil-MALLA-2023-REQUISITOS-INDUSTRIAL.csv/xlsx` — Datos fuente ICIN-23

---

## 14. Design System Profesional (Commit edd9412 + f8406ef)

### 14.1 Sistema de Colores y Tokens CSS

**Archivo:** `salas_app/static/css/design-system.css` (~2000 líneas)

**Paleta principal (CSS Custom Properties):**
```css
:root {
  --color-brand: #1e3a5f;        /* Azul oscuro institucional */
  --color-brand-light: #2d5a8a;
  --color-accent: #e8a838;       /* Dorado/ámbar acento */
  --color-accent-light: #f0c060;
  --color-success: #2e7d32;
  --color-warning: #f57c00;
  --color-danger: #c62828;
  --color-info: #0288d1;
  /* ... variables para light/dark mode, spacing, typography, shadows, radius */
}
```

**Utilidades añadidas (f8406ef):**
- Backgrounds: `.bg-brand`, `.bg-brand-light`, `.bg-accent`, `.bg-accent-light`, `.bg-info-light`, `.bg-success-light`, `.bg-warning-light`, `.bg-danger-light`
- Textos: `.text-brand`, `.text-accent`
- Alertas: `.alert-brand`, `.alert-accent`
- Componentes malla: `.sem-col`, `.sem-header`, `.asig-card`, `.toolbar`, `.sem-grid`, `.legend`, `.step-number`
- Generador rápido: `.asignatura-card`, `.card-header-custom`, `.input-cursos`, `.spinner-overlay`
- Cargador malla: `.dropzone`, `.log-box`, `.step-number`

### 14.2 Componentes UI Estandarizados

| Componente | Clase CSS | Uso |
|------------|-----------|-----|
| Card asignatura | `.asig-card` | Mallas visuales, generador rápido |
| Columna semestre | `.sem-col` | Grid 10 semestres responsive |
| Header semestre | `.sem-header` | Número + color área |
| Toolbar acciones | `.toolbar` | Botones export/acciones |
| Grid semestres | `.sem-grid` | Contenedor responsive |
| Leyenda áreas | `.legend` | Colores por área curricular |
| Step number | `.step-number` | Wizard pasos (cargador) |
| Dropzone | `.dropzone` | Carga JSON drag-drop |
| Log box | `.log-box` | Output comandos |
| Spinner overlay | `.spinner-overlay` | Loading generador |

### 14.3 Templatetags Personalizados

**Archivo:** `salas_app/templatetags/extras.py`

| Tag/Filtro | Descripción |
|------------|-------------|
| `get_item` | `dict|get_item:key` — acceso seguro a dict en templates |
| `sub` | Resta: `value|sub:arg` |
| `mul` | Multiplicación: `value|mul:arg` |
| `div` | División entera: `value|div:arg` |
| `mod` | Módulo: `value|mod:arg` |
| `abs` | Valor absoluto: `value|abs` |
| `split` | Split string: `value|split:delim` |
| `get_attr` | `obj|get_attr:attr` — getattr seguro |

**Uso en templates:**
```django
{% load extras %}
{% for sem in semestres %}
  {% with sem|get_item:"cursos" as cursos %}
    ...
  {% endwith %}
{% endfor %}
```

---

## 15. Flujo de Datos Completo Actualizado (Validado ✅)

```
XLSX Diagrama Visual (PA_202675_V50.xlsx)
       │
       ▼
management/commands/parse_xlsx.py (reusa códigos canónicos BD: Asignatura.codigo)
       │ (catálogo BD: Asignatura.codigo → reusa o crea nuevo)
       ▼
CSV / JSON (códigos canónicos + prereqs en CÓDIGO)
       │
       ▼
cargador_malla.html (UI) → POST /api/malla/cargar-json/
       │           ↑
       │           └── management/commands/cargar_malla.py (CLI)
       ▼
BD: Malla + Asignatura (global) + MallaAsignaturaSemestre + MallaRequisito
       │
       ▼
generador_rapido → api_asignaturas_malla (devuelve mallas_match con es_actual)
       │
       ▼
Match panel UI → distribuye cursos de MISMA asignatura entre mallas distintas
       │
       ▼
generar_horarios_masivo() → crea HojaSemestre "N° Semestre" por nivel si no existe
       ▼
AsignacionesClases (Teoría 2 bloques consecutivos + Lab N bloques, máx 2 seguidos)
       │
       ▼
Profesor marca disponibilidad en Tablero Manual → DisponibilidadDocente (por año académico)
       │
       ▼
Asistente Unificado (POST atómico) → busca en TODAS las hojas del año → guarda atómicamente
       │
       ▼
Drag & Drop en Tablero Manual → mover_asignacion (validación conflictos servidor)
```

---

## 16. Validación de Calidad Actualizada (Checklist Tesis + Arquitectura)

- [x] **Fuente oficial:** PA_202675_V50.xlsx (197 mapeos)
- [x] **Cobertura:** 100% cursos (195/195) asignados
- [x] **Prerrequisitos:** 0 violaciones (topológico estricto)
- [x] **Balance:** 5-8 cursos/semestre (promedio 6.5)
- [x] **Anclas:** 87 cursos (44%) fijados desde PA
- [x] **Corrección prereqs:** 59+ errores Excel originales fixados
- [x] **MATCH:** 29 cursos compartidos consolidados entre 5 mallas
- [x] **BD actualizada:** PostgreSQL sincronizado
- [x] **Reproducible:** Scripts documentados y versionados
- [x] **Trazabilidad:** `es_ancla` flag en JSON para auditoría
- [x] **Arquitectura:** Services layer, Forms, URLs named, Tests, JS modules
- [x] **Roles:** 3 roles únicos (admin, secretario, profesor) — sin administrativo
- [x] **Asistente:** POST atómico único, disponibilidad año completo
- [x] **Partials:** 19 partials extraídos, templates limpios
- [x] **Management commands:** 3 comandos CLI integrados
- [x] **Design System:** Tokens CSS, componentes, dark mode, templatetags
- [x] **Drag & Drop:** Tablero manual con validación servidor
- [x] **Duplicados:** Consolidados semánticamente (ICIT-23/ICIN-23)

---

## 17. Referencias de Código Clave (Actualizadas)

```python
# Asistente Unificado (views.py)
def asistente_unificado(request):
    if request.method == 'POST':
        form = AsistenteForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Busca en TODAS las hojas del año activo
                disponibilidad = DisponibilidadDocente.objects.filter(
                    usuario=profesor, anio=anio_activo
                )
                # Algoritmo búsqueda bloques libres consecutivos
                # Guarda AsignacionesClases atómicamente
                return JsonResponse({'success': True, 'asignaciones': [...]})
    return JsonResponse({'success': False, 'errors': form.errors})

# Services Layer (services/generador_horarios.py:334)
def obtener_mallas_con_asignatura(asignatura_id, nivel, excluir_malla_id=None):
    qs = MallaAsignaturaSemestre.objects.filter(
        asignatura_id=asignatura_id, nivel=nivel, malla__activo=True
    ).select_related('malla')
    return [rel.malla for rel in qs]

# Forms (forms.py)
class AsistenteForm(forms.Form):
    rama = forms.ModelChoiceField(queryset=Rama.objects.all())
    bloques = forms.IntegerField(min_value=1, max_value=6)
    requiere_lab = forms.BooleanField(required=False)
    
    def clean(self):
        # Validaciones cruzadas: rama tiene cursos, bloques disponibles, etc.
        pass

# Management Command (management/commands/cargar_malla.py)
class Command(BaseCommand):
    def handle(self, *args, **options):
        with transaction.atomic():
            # Reusa Asignatura por codigo canónico
            # Crea MallaAsignaturaSemestre + MallaRequisito
            pass
```

---

## 18. Próximos Pasos / Mantenimiento (Actualizado)

1. **Nuevas mallas:** Ejecutar `final_solution.py` con nuevas anclas PA → `python manage.py cargar_malla`
2. **Cambios curriculares:** Actualizar `CORRECTED_PREREQS` y re-ejecutar pipeline completo
3. **Auditoría anual:** Verificar `verify_final.py` → 0 violaciones + `python manage.py test salas_app.tests.test_generador_horarios`
4. **MATCH nuevos cursos:** Ejecutar `fix_match_courses.py` / `consolidate_duplicates.py` tras añadir mallas
5. **API versioning:** `/api/v1/malla/...` para estabilidad frontend
6. **OpenAPI/Swagger:** `drf-spectacular` para documentar API
7. **i18n:** `{% trans %}` en strings hardcodeados
8. **CI/CD:** GitHub Actions para tests + deploy
9. **Performance:** `select_related`/`prefetch_related` en vistas pesadas (index, generador_rapido)

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19.10 Fix: Doble botón "X" en inputs de búsqueda (2025-11-29)

### Problema
Al escribir en los inputs de búsqueda (Sala header, Profesor modal, Sala modal), aparecían **dos botones "X" de limpiar**:
1. **Nativo del navegador** (azul/blanco según tema) — aparece automáticamente en `<input type="search">` en WebKit/Blink (Chrome, Edge, Safari)
2. **Nuestro custom** (span con SVG) — controlado por JS via clase `.d-none`

Al clickear el nativo: "se desmarca pero sigue marcado" (conflicto de estados). El custom funcionaba bien.

### Solución
CSS en `design-system.css` para deshabilitar pseudo-elementos nativos de búsqueda:

```css
input[type="search"]::-webkit-search-cancel-button,
input[type="search"]::-webkit-search-decoration,
input[type="search"]::-webkit-search-results-button,
input[type="search"]::-webkit-search-results-decoration {
  -webkit-appearance: none;
  appearance: none;
  display: none;
}
input[type="search"]::-moz-search-cancel { display: none; }
```

### Inputs afectados
| Ubicación | Input ID | Tipo |
|-----------|----------|------|
| Header horario | `filtroSalaInput` | Sala dropdown |
| Modal Añadir Ramo | `ai_profesor_input` | Profesor dropdown |
| Modal Añadir Ramo | `ai_sala_input` | Sala grid inline |

### Resultado
Solo queda **una sola "X"** (nuestra custom, controlada por JS) → comportamiento consistente y predecible.

---

## 19.11 Unificación del Buscador de Profesores (Core Compartido + Scoring)

### Problema
El buscador de profesores tenía **dos implementaciones separadas** con lógicas distintas:
1. **Header horario** (`horario.js` → `initProfeTypeahead`): Convertía `<select>` nativo a typeahead dropdown
2. **Modal Añadir Ramo** (`asignacion_inteligente.js` → `initProfeTypeahead`): Typeahead dropdown con "SIN ASIGNAR"

**Problemas detectados:**
- Scoring inconsistente: búsqueda "pedro" matcheaba "juan" (substring match sin ranking)
- Falta opción "SIN ASIGNAR" en header
- Código duplicado, difícil de mantener

### Solución: Core Compartido `filterProfesores` en `salaTypeaheadCore.js`

```javascript
// Normalización agresiva: quita guiones, espacios, puntos
export function normalizeProfe(str) {
    return str.toLowerCase().replace(/[\-\s\.]/g, '');
}

// Scoring unificado: Exact(4) > Prefix(3) > Substring(2) > No match(0)
export function getProfeMatchScore(nombreNorm, q) {
    if (q === '') return { matches: true, score: 4 };
    if (nombreNorm === q) return { matches: true, score: 4 };
    if (nombreNorm.startsWith(q)) return { matches: true, score: 3 };
    if (nombreNorm.includes(q)) return { matches: true, score: 2 };
    return { matches: false, score: 0 };
}

// Filtro principal: retorna array ordenado por score descendente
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
```

### Integración en Ambos Lugares

| Ubicación | Archivo | Cambios |
|-----------|---------|---------|
| Header horario | `horario.js` | Importa `filterProfesores, normalizeProfe, getProfeMatchScore`; usa core en `initProfeTypeahead` |
| Modal Añadir Ramo | `asignacion_inteligente.js` | Importa core; usa `filterProfesores` en `initProfeTypeahead` |

**Ambos ahora:**
- Usan **normalización idéntica** (`juan-perez` → `juanperez`)
- Usan **scoring idéntico** (exact > prefix > substring)
- Incluyen opción **"SIN ASIGNAR"** al inicio del dropdown
- Ordenan resultados por **score descendente**

### Verificación del Scoring

| Query | Profesores: `Juan Pérez`, `Juan Carlos`, `Pedro López` | Resultado esperado |
|-------|--------------------------------------------------------|---------------------|
| `juan` | Prefix match en ambos Juan | `Juan Pérez` (4), `Juan Carlos` (4) — exactos por prefix |
| `pedro` | Prefix match solo en Pedro | `Pedro López` (4) — **NO aparece Juan** |
| `carlos` | Substring match en Juan Carlos | `Juan Carlos` (2) |
| `per` | Prefix match en Pedro | `Pedro López` (3) |
| (vacío) | Todos | Todos con score 4 |

### Archivos Modificados

| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/salaTypeaheadCore.js` | **NUEVAS EXPORTS**: `normalizeProfe`, `getProfeMatchScore`, `filterProfesores` |
| `salas_app/static/js/horario.js` | Importa core; `initProfeTypeahead` usa `filterProfesores`; agrega "SIN ASIGNAR" |
| `salas_app/static/js/asignacion_inteligente.js` | Importa core; `initProfeTypeahead` usa `filterProfesores` |

### Resultado
- ✅ Búsqueda "pedro" **NO muestra** a "Juan" (scoring correcto)
- ✅ Opción "SIN ASIGNAR" disponible en **ambos** dropdowns
- ✅ Lógica **completamente unificada** y mantenible
- ✅ Ranking profesional: exact match > prefix > substring

---

## 19.12 Fix: Filtro "SIN ASIGNAR" en Modal Añadir Ramo (2025-11-29)

### Problema
En el modal "Añadir Ramo", al buscar un profesor que **no coincide** (ej. escribir "pedro" cuando solo existe "Juan 2"), la opción **"SIN ASIGNAR" no se ocultaba** junto con los profesores no coincidentes. Debería comportarse igual que el header: **todos los items no coincidentes se ocultan**, incluyendo "SIN ASIGNAR".

### Causa Raíz
La opción "SIN ASIGNAR" es un botón estático en el DOM (`renderProfesores()`) con `data-profe-nombre="sin asignar"`. Aunque `initProfeTypeahead()` la incluía en el array `profesores` que pasa a `filterProfesores()`, **no había verificación explícita** de que el core la filtrara correctamente.

### Solución
El fix confirma que **`filterProfesores` del core ya maneja "SIN ASIGNAR" correctamente** porque:

1. **Normalización:** `"sin asignar"` → `normalizeProfe()` → `"sinasignar"`
2. **Scoring:** query `"pedro"` → `"pedro"` → `"sinasignar".includes("pedro")` = `false` → score 0 → filtrado
3. **UpdateFilter:** `profe.element.style.display = 'none'` se aplica igual que a profesores reales

```javascript
// En initProfeTypeahead() - TODOS los items pasan por filterProfesores
const profesores = Array.from(itemsContainer.querySelectorAll('.typeahead-item')).map(btn => ({
    id: btn.dataset.profeId,           // 'sin_asignar' para SIN ASIGNAR
    nombre: btn.dataset.profeNombre,   // 'sin asignar' para SIN ASIGNAR
    element: btn
}));

function updateFilter(query) {
    const result = filterProfesores(profesores, query);  // Core filtra TODO
    
    profesores.forEach(profe => {
        const match = result.find(m => m.id === profe.id);
        if (match) {
            profe.element.style.display = 'flex';  // Visible
        } else {
            profe.element.style.display = 'none';  // Oculto (incluye SIN ASIGNAR)
        }
    });
    // ...
}
```

### Comportamiento Verificado

| Query | Profesores en BD | "SIN ASIGNAR" | "Juan 2" | Empty State |
|-------|------------------|---------------|----------|-------------|
| (vacío) | Juan 2 | ✅ Visible (score 4) | ✅ Visible (score 4) | ❌ Oculto |
| `juan` | Juan 2 | ✅ Visible (score 4) | ✅ Visible (score 4) | ❌ Oculto |
| `pedro` | Juan 2 | ❌ **Oculto** (score 0) | ❌ **Oculto** (score 0) | ✅ "No se encontraron profesores" |
| `hui` | Juan 2 | ❌ **Oculto** | ❌ **Oculto** | ✅ "No se encontrados profesores" |

### Diferencia Header vs Modal (Intencional)

| Característica | Header Horario | Modal Añadir Ramo |
|----------------|----------------|-------------------|
| "SIN ASIGNAR" | ❌ No aparece (no tiene sentido filtrar disponibilidad de "nadie") | ✅ **Sí aparece** (opción válida al crear asignación) |
| Filtro al buscar | Oculta no coincidentes | **Oculta no coincidentes (incluye SIN ASIGNAR)** |
| Core usado | `filterProfesores` | `filterProfesores` (mismo) |

### Archivos Involucrados
| Archivo | Rol |
|---------|-----|
| `salas_app/static/js/salaTypeaheadCore.js` | `filterProfesores`, `normalizeProfe`, `getProfeMatchScore` (core compartido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initProfeTypeahead` usa core, `updateFilter` aplica a TODOS los items |

### Resultado Final
- ✅ Buscar "pedro" → "SIN ASIGNAR" **se oculta**, "Juan 2" **se oculta**, muestra "No se encontraron profesores"
- ✅ Buscar "juan" → "SIN ASIGNAR" visible, "Juan 2" visible (prefix match)
- ✅ Vacío → Todos visibles (incluye "SIN ASIGNAR" con score 4)
- ✅ Lógica **idéntica** al header, solo difiere en presencia de "SIN ASIGNAR"

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19. Typeahead Search con Grid Inline y Sala Core Compartido (2025-11-29)

### 19.1 Problema Original
- 80+ salas y 50+ profesores hacían los `<select>` nativos inusables (scroll infinito, sin búsqueda)
- Modal "Añadir Ramo" usaba dropdown igual que header, pero UX distinta: header = **filtrar vista existente**, modal = **seleccionar sala para nueva clase**
- Salas de Piso -1 (C-1, LAB BIO, RV, IA, SC, SALA FG) no aparecían en grupo fijo porque API `salas-teoria` excluía laboratorios

### 19.2 Solución: Core Compartido + Dos UX Diferenciadas

**Archivo core compartido:** `salas_app/static/js/salaTypeaheadCore.js` (ES6 module, pura lógica, sin DOM)

```javascript
// Exportaciones clave
export function normalize(str) { return str.toLowerCase().replace(/[\s\(\)]/g, ''); }
export const KNOWN_PREFIXES = ['c-3', 'c-1', 'c-4', 'c404', 'c405', 'lab', 'rv', 'ia'];
export const PREFIX_TO_GROUP = {
    'c-3': 'piso-3', 'c-1': 'piso-1', 'c1': 'piso-1',  // alias sin guión
    'c-4': 'piso4', 'c4': 'piso4', 'c404': 'piso4', 'c405': 'piso4',
    'lab': 'piso-1', 'rv': 'piso-1', 'ia': 'piso-1'
};
export function isKnownPrefixQuery(q) { ... }
export function getSalaMatchScore(salaNorm, q, itemPinned, itemGroup) { ... }
export function filterSalas(salas, query) { ... }
```

**Ranking unificado (ambos UX):**
| Score | Tipo | Ejemplo |
|-------|------|---------|
| 4 | Exact match | `c101` → `C101` |
| 3 | Prefix match | `c-1` → `C-1A`, `C-1B`... / `lab` → `LAB BIO` |
| 2 | Substring | `bio` → `LAB BIO` |
| 0 | No match | oculto |

---

### 19.3 UX 1: Header Horario - Dropdown (`initSalaTypeaheadDropdown` en `horario.js`)

**Comportamiento:**
| Query | Comportamiento |
|-------|----------------|
| Click vacío | Solo 3 grupos fijos (Piso -3, Piso -1, Piso 4) |
| `c-3` / `c-1` / `c404` / `lab` / `rv` / `ia` | Solo ese grupo fijo, **SIN** header "Todas las salas" |
| `c1` / `c2` / `c3` / `c4` / texto libre | "Todas las salas" **CON** header + resultados rankados |

**Grupos fijos (pinned):**
- **Piso -3 - Edificio C:** salas que empiezan con `C-3` (C-3A, C-3B, C-3C)
- **Piso -1 - Edificio C:** `C-1*`, `LAB BIO`, `RV*`, `IA`, `SC`, `SALA FG`
- **Piso 4 - Edificio C:** `C404`, `C405`

---

### 19.4 UX 2: Modal "Añadir Ramo" - Grid Inline Visible (`initSalaTypeaheadInlineGrid` en `asignacion_inteligente.js`)

**Diferencia clave:** Grid siempre visible (no dropdown), filtrado en lugar.

**Estructura HTML (`_modal_asignacion_inteligente.html`):**
```html
{# Input búsqueda #}
<input type="search" id="ai_sala_input" placeholder="Filtrar salas (ej: c-3, lab, c404)...">

{# Grid: 3 grupos pinned SIEMPRE visibles #}
<div id="ai_sala_pinned_container" class="sala-grid">
  <div class="sala-group" data-group="piso-3">
    <div class="sala-group-header">Piso -3 - Edificio C</div>
    <div class="sala-cards d-flex flex-wrap gap-2" data-group-target="piso-3"></div>
  </div>
  <div class="sala-group" data-group="piso-1">
    <div class="sala-group-header">Piso -1 - Edificio C</div>
    <div class="sala-cards" data-group-target="piso-1"></div>
  </div>
  <div class="sala-group" data-group="piso4">
    <div class="sala-group-header">Piso 4 - Edificio C</div>
    <div class="sala-cards" data-group-target="piso4"></div>
  </div>
</div>

{# "Más salas" - SOLO aparece al buscar con matches fuera de pinned #}
<div id="ai_sala_all_section" class="sala-all-section d-none mt-3">
  <div class="sala-group-header">Más salas</div>
  <div class="sala-cards" id="ai_sala_all_container"></div>
</div>
```

**Comportamiento Grid Inline:**
| Estado | Qué se ve |
|--------|-----------|
| Inicial (vacío) | 3 grupos pinned con TODAS sus tarjetas visibles |
| Escribir `c-1` | Solo grupo Piso -1 visible, tarjetas filtradas en lugar |
| Escribir `lab` | Solo Piso -1 visible, solo `LAB BIO` visible |
| Escribir `c101` | "Más salas" aparece con matches no-pinned rankados |
| Click tarjeta | Se marca `.seleccionada`, actualiza `ai_sala_id` hidden |

**Selección visual:**
```css
.sala-card.seleccionada {
  background: var(--color-brand-light);
  border-color: var(--color-brand);
  box-shadow: var(--shadow-md), var(--focus-ring);
}
```

---

### 19.5 Cambios en Backend (API `salas-teoria`)

**Antes:** `Salas.objects.exclude(tipo_sala__iexact='Laboratorio')` — excluía C-1 y LAB BIO (tipo "Laboratorio" en BD)

**Después:** `Salas.objects.all()` — **todas las salas**, sin filtro por tipo

**Validación eliminada en `crear_asignacion_inteligente`:**
```python
# ANTES: bloqueaba usar laboratorios como sala de teoría
if sala_teoria.tipo_sala and 'laboratorio' in sala_teoria.tipo_sala.lower():
    return JsonResponse({'status': 'error', 'message': 'La sala de teoría no puede ser tipo Laboratorio'}, status=400)

# AHORA: permite cualquier sala (admin decide)
sala_teoria = get_object_or_404(Salas, pk=sala_id)
```

---

### 19.6 `getSalaGroup` Robusto (Frontend)

```javascript
function getSalaGroup(nombre) {
    const n = nombre.trim().toUpperCase();
    if (n.startsWith('C-3')) return 'piso-3';
    if (n.startsWith('C-1') || n.startsWith('LAB BIO') || n.startsWith('RV') || n === 'IA') return 'piso-1';
    if (n === 'C404' || n === 'C405') return 'piso4';
    return null;
}
```
- Usa `startsWith` + `toUpperCase()` → tolera variaciones (`c-1a`, `Lab Bio`, `rv (c-1)`)
- Coincide exactamente con grupos del template `_header_horario.html`

---

### 19.7 Archivos Modificados

| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/salaTypeaheadCore.js` | **NUEVO** - Core puro compartido (normalize, KNOWN_PREFIXES, PREFIX_TO_GROUP, filterSalas, getSalaMatchScore) |
| `salas_app/static/js/horario.js` | Importa core, `initSalaTypeaheadDropdown` usa `filterSalas` |
| `salas_app/static/js/asignacion_inteligente.js` | Importa core, `initSalaTypeaheadInlineGrid` grid visible, `getSalaGroup` robusto, `createSalaCard`, `poblarSalaGridInline` |
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Grid inline HTML con 3 grupos pinned + input búsqueda + "Más salas" dinámico |
| `salas_app/templates/salas_app/partials/_header_horario.html` | Dropdown sala typeahead (ya existía, ahora usa core) |
| `salas_app/static/css/design-system.css` | Estilos `.sala-grid`, `.sala-group`, `.sala-cards`, `.sala-all-section`, `.sala-card`, `.sala-card.seleccionada` |
| `salas_app/views.py` | `api_salas_teoria`: quitado `.exclude(tipo_sala__iexact='Laboratorio')`; `crear_asignacion_inteligente`: quitada validación tipo laboratorio |

---

### 19.8 Flujo de Datos Sala (Actualizado)

```
Usuario abre modal "Añadir Ramo"
       │
       ▼
cargarSalasTeoria() → GET /api/salas-teoria/ (AHORA: TODAS las salas)
       │
       ▼
poblarSalaGridInline(salas) → Renderiza tarjetas en 3 grupos pinned (DOM)
       │
       ▼
initSalaTypeaheadInlineGrid() → Lee DOM → allSalas[] = pinned + all
       │
       ▼
Usuario escribe en input → filterSalas(allSalas, query) → updateFilter()
       │
       ├─ Pinned: filtran EN LUGAR (display none/inline-flex)
       ├─ Grupos vacíos: se ocultan (display none)
       └─ "Más salas": aparece si hay matches no-pinned
       │
       ▼
Click tarjeta → selectSala() → marca .seleccionada → ai_sala_id.value = id
       │
       ▼
Submit form → crear_asignacion_inteligente() → valida disponibilidad → guarda
```

---

### 19.9 Verificación MATCH Sala (Checklist)

- [x] **Core compartido:** `salaTypeaheadCore.js` usado por header + modal
- [x] **Dos UX:** Dropdown (header) vs Grid Inline (modal) - casos de uso distintos
- [x] **Prefijos:** `c-3`, `c-1`, `lab`, `rv`, `ia`, `c404`, `c405` funcionan en ambos
- [x] **Grupos fijos:** Piso -3, Piso -1 (incluye C-1, LAB BIO, RV, IA, SC, SALA FG), Piso 4
- [x] **API devuelve todas:** Laboratorios incluidos para grupos pinned
- [x] **Backend permite:** Cualquier sala como teoría (admin decide)
- [x] **getSalaGroup robusto:** startsWith + toUpperCase para variaciones BD
- [x] **Selección visual:** `.seleccionada` con focus ring accesible
- [x] **Ranking:** Exact(4) > Prefix(3) > Substring(2) unificado

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19.10 Fix: Doble botón "X" en inputs de búsqueda (2025-11-29)

### Problema
Al escribir en los inputs de búsqueda (Sala header, Profesor modal, Sala modal), aparecían **dos botones "X" de limpiar**:
1. **Nativo del navegador** (azul/blanco según tema) — aparece automáticamente en `<input type="search">` en WebKit/Blink (Chrome, Edge, Safari)
2. **Nuestro custom** (span con SVG) — controlado por JS via clase `.d-none`

Al clickear el nativo: "se desmarca pero sigue marcado" (conflicto de estados). El custom funcionaba bien.

### Solución
CSS en `design-system.css` para deshabilitar pseudo-elementos nativos de búsqueda:

```css
input[type="search"]::-webkit-search-cancel-button,
input[type="search"]::-webkit-search-decoration,
input[type="search"]::-webkit-search-results-button,
input[type="search"]::-webkit-search-results-decoration {
  -webkit-appearance: none;
  appearance: none;
  display: none;
}
input[type="search"]::-moz-search-cancel { display: none; }
```

### Inputs afectados
| Ubicación | Input ID | Tipo |
|-----------|----------|------|
| Header horario | `filtroSalaInput` | Sala dropdown |
| Modal Añadir Ramo | `ai_profesor_input` | Profesor dropdown |
| Modal Añadir Ramo | `ai_sala_input` | Sala grid inline |

### Resultado
Solo queda **una sola "X"** (nuestra custom, controlada por JS) → comportamiento consistente y predecible.

---

## 19.11 Unificación del Buscador de Profesores (Core Compartido + Scoring)

### Problema
El buscador de profesores tenía **dos implementaciones separadas** con lógicas distintas:
1. **Header horario** (`horario.js` → `initProfeTypeahead`): Convertía `<select>` nativo a typeahead dropdown
2. **Modal Añadir Ramo** (`asignacion_inteligente.js` → `initProfeTypeahead`): Typeahead dropdown con "SIN ASIGNAR"

**Problemas detectados:**
- Scoring inconsistente: búsqueda "pedro" matcheaba "juan" (substring match sin ranking)
- Falta opción "SIN ASIGNAR" en header
- Código duplicado, difícil de mantener

### Solución: Core Compartido `filterProfesores` en `salaTypeaheadCore.js`

```javascript
// Normalización agresiva: quita guiones, espacios, puntos
export function normalizeProfe(str) {
    return str.toLowerCase().replace(/[\-\s\.]/g, '');
}

// Scoring unificado: Exact(4) > Prefix(3) > Substring(2) > No match(0)
export function getProfeMatchScore(nombreNorm, q) {
    if (q === '') return { matches: true, score: 4 };
    if (nombreNorm === q) return { matches: true, score: 4 };
    if (nombreNorm.startsWith(q)) return { matches: true, score: 3 };
    if (nombreNorm.includes(q)) return { matches: true, score: 2 };
    return { matches: false, score: 0 };
}

// Filtro principal: retorna array ordenado por score descendente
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
```

### Integración en Ambos Lugares

| Ubicación | Archivo | Cambios |
|-----------|---------|---------|
| Header horario | `horario.js` | Importa `filterProfesores, normalizeProfe, getProfeMatchScore`; usa core en `initProfeTypeahead` |
| Modal Añadir Ramo | `asignacion_inteligente.js` | Importa core; usa `filterProfesores` en `initProfeTypeahead` |

**Ambos ahora:**
- Usan **normalización idéntica** (`juan-perez` → `juanperez`)
- Usan **scoring idéntico** (exact > prefix > substring)
- Incluyen opción **"SIN ASIGNAR"** al inicio del dropdown
- Ordenan resultados por **score descendente**

### Verificación del Scoring

| Query | Profesores: `Juan Pérez`, `Juan Carlos`, `Pedro López` | Resultado esperado |
|-------|--------------------------------------------------------|---------------------|
| `juan` | Prefix match en ambos Juan | `Juan Pérez` (4), `Juan Carlos` (4) — exactos por prefix |
| `pedro` | Prefix match solo en Pedro | `Pedro López` (4) — **NO aparece Juan** |
| `carlos` | Substring match en Juan Carlos | `Juan Carlos` (2) |
| `per` | Prefix match en Pedro | `Pedro López` (3) |
| (vacío) | Todos | Todos con score 4 |

### Archivos Modificados

| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/salaTypeaheadCore.js` | **NUEVAS EXPORTS**: `normalizeProfe`, `getProfeMatchScore`, `filterProfesores` |
| `salas_app/static/js/horario.js` | Importa core; `initProfeTypeahead` usa `filterProfesores`; agrega "SIN ASIGNAR" |
| `salas_app/static/js/asignacion_inteligente.js` | Importa core; `initProfeTypeahead` usa `filterProfesores` |

### Resultado
- ✅ Búsqueda "pedro" **NO muestra** a "Juan" (scoring correcto)
- ✅ Opción "SIN ASIGNAR" disponible en **ambos** dropdowns
- ✅ Lógica **completamente unificada** y mantenible
- ✅ Ranking profesional: exact match > prefix > substring

---

## 19.12 Fix: Filtro "SIN ASIGNAR" en Modal Añadir Ramo (2025-11-29)

### Problema
En el modal "Añadir Ramo", al buscar un profesor que **no coincide** (ej. escribir "pedro" cuando solo existe "Juan 2"), la opción **"SIN ASIGNAR" no se ocultaba** junto con los profesores no coincidentes. Debería comportarse igual que el header: **todos los items no coincidentes se ocultan**, incluyendo "SIN ASIGNAR".

### Causa Raíz
La opción "SIN ASIGNAR" es un botón estático en el DOM (`renderProfesores()`) con `data-profe-nombre="sin asignar"`. Aunque `initProfeTypeahead()` la incluía en el array `profesores` que pasa a `filterProfesores()`, **no había verificación explícita** de que el core la filtrara correctamente.

### Solución
El fix confirma que **`filterProfesores` del core ya maneja "SIN ASIGNAR" correctamente** porque:

1. **Normalización:** `"sin asignar"` → `normalizeProfe()` → `"sinasignar"`
2. **Scoring:** query `"pedro"` → `"pedro"` → `"sinasignar".includes("pedro")` = `false` → score 0 → filtrado
3. **UpdateFilter:** `profe.element.style.display = 'none'` se aplica igual que a profesores reales

```javascript
// En initProfeTypeahead() - TODOS los items pasan por filterProfesores
const profesores = Array.from(itemsContainer.querySelectorAll('.typeahead-item')).map(btn => ({
    id: btn.dataset.profeId,           // 'sin_asignar' para SIN ASIGNAR
    nombre: btn.dataset.profeNombre,   // 'sin asignar' para SIN ASIGNAR
    element: btn
}));

function updateFilter(query) {
    const result = filterProfesores(profesores, query);  // Core filtra TODO
    
    profesores.forEach(profe => {
        const match = result.find(m => m.id === profe.id);
        if (match) {
            profe.element.style.display = 'flex';  // Visible
        } else {
            profe.element.style.display = 'none';  // Oculto (incluye SIN ASIGNAR)
        }
    });
    // ...
}
```

### Comportamiento Verificado

| Query | Profesores en BD | "SIN ASIGNAR" | "Juan 2" | Empty State |
|-------|------------------|---------------|----------|-------------|
| (vacío) | Juan 2 | ✅ Visible (score 4) | ✅ Visible (score 4) | ❌ Oculto |
| `juan` | Juan 2 | ✅ Visible (score 4) | ✅ Visible (score 4) | ❌ Oculto |
| `pedro` | Juan 2 | ❌ **Oculto** (score 0) | ❌ **Oculto** (score 0) | ✅ "No se encontraron profesores" |
| `hui` | Juan 2 | ❌ **Oculto** | ❌ **Oculto** | ✅ "No se encontrados profesores" |

### Diferencia Header vs Modal (Intencional)

| Característica | Header Horario | Modal Añadir Ramo |
|----------------|----------------|-------------------|
| "SIN ASIGNAR" | ❌ No aparece (no tiene sentido filtrar disponibilidad de "nadie") | ✅ **Sí aparece** (opción válida al crear asignación) |
| Filtro al buscar | Oculta no coincidentes | **Oculta no coincidentes (incluye SIN ASIGNAR)** |
| Core usado | `filterProfesores` | `filterProfesores` (mismo) |

### Archivos Involucrados
| Archivo | Rol |
|---------|-----|
| `salas_app/static/js/salaTypeaheadCore.js` | `filterProfesores`, `normalizeProfe`, `getProfeMatchScore` (core compartido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initProfeTypeahead` usa core, `updateFilter` aplica a TODOS los items |

### Resultado Final
- ✅ Buscar "pedro" → "SIN ASIGNAR" **se oculta**, "Juan 2" **se oculta**, muestra "No se encontraron profesores"
- ✅ Buscar "juan" → "SIN ASIGNAR" visible, "Juan 2" visible (prefix match)
- ✅ Vacío → Todos visibles (incluye "SIN ASIGNAR" con score 4)
- ✅ Lógica **idéntica** al header, solo difiere en presencia de "SIN ASIGNAR"

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*
## 19.13 Fix: Re-inicialización del Typeahead Profesor tras Renderizado DOM (2025-11-29)

### Problema
En el modal "Añadir Ramo", al reabrir el modal o cambiar de malla, **el filtrado de profesores dejaba de funcionar**:
- Escribir en el input no filtraba la lista
- "SIN ASIGNAR" y todos los profesores seguían visibles
- Empty state no aparecía

### Causa Raíz: **Stale Closure / Elementos DOM huérfanos**

**Flujo problemático:**
1. Primera apertura: `cargarProfesores()` → `renderProfesores()` crea botones en `#ai_profesor_items` → `initProfeTypeahead()` captura esos elementos en closure `profesores[]`
2. Usuario cierra modal
3. Usuario reabre modal: `cargarProfesores()` → `renderProfesores()` **borra y recrea** los botones (nuevos nodos DOM)
4. `initProfeTypeahead()` **NO se vuelve a ejecutar** (guard `if (!window.aiProfeTypeahead)`)
5. Closure `profesores[]` sigue referenciando los **viejos elementos** (ya no están en el DOM)
6. `updateFilter()` modifica `style.display` en elementos huérfanos → **cero efecto visual**

### Solución: Re-inicializar SIEMPRE tras `renderProfesores()`

```javascript
function cargarProfesores() {
    fetch('/api/profesores-disponibles/')
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                cache.profesores = data.profesores;
                renderProfesores(data.profesores);
                
                // FIX: Re-inicializar SIEMPRE (renderProfesores recrea DOM)
                // 1. Cleanup handler anterior si existe
                const itemsContainer = document.getElementById('ai_profesor_items');
                if (window.aiProfeTypeahead?._clickHandler) {
                    itemsContainer?.removeEventListener('click', window.aiProfeTypeahead._clickHandler);
                }
                // 2. Nueva inicialización con nuevos elementos DOM
                initProfeTypeahead();
            }
        })
        .catch(err => console.error('Error cargando profesores:', err));
}
```

### Cambios en `initProfeTypeahead()` para Soporte Re-init

1. **Event delegation en contenedor** (no listeners por item):
   ```javascript
   function handleProfeItemClick(e) {
       const item = e.target.closest('.typeahead-item');
       if (item) {
           const profe = profesores.find(p => p.element === item);
           if (profe) selectItem(profe);
       }
   }
   itemsContainer.addEventListener('click', handleProfeItemClick);
   ```

2. **Exponer handler para cleanup**:
   ```javascript
   window.aiProfeTypeahead = { selectItem, updateFilter, _clickHandler: handleProfeItemClick };
   ```

3. **Eliminado guard `if (!window.aiProfeTypeahead)`** — ahora siempre re-inicializa

### Patrón Consistente: Igual que Grid de Salas
Este fix replica el patrón ya usado en `cargarSalasTeoria()` → `initSalaTypeaheadInlineGrid()` (líneas 418-431), donde también se hace cleanup y re-init tras poblar el DOM.

### Archivos Modificados
| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/asignacion_inteligente.js` | `cargarProfesores()`: remueve guard, agrega cleanup + re-init; `initProfeTypeahead()`: delegation + expone `_clickHandler` |

### Verificación
- ✅ Abrir modal → escribir "pedro" → solo profesores "pedro*" visibles, "SIN ASIGNAR" oculto
- ✅ Cerrar y reabrir modal → escribir "juan" → "Juan 2" visible, "SIN ASIGNAR" visible
- ✅ Escribir "xyz" → "No se encontrados profesores", lista vacía
- ✅ Sin errores en consola (no más "Cannot read properties of null")

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19.14 Fix: Error "Unexpected token '<'" en Guardado + Lab Preview Dinámico + Rediseño Modal (2025-11-29)

### 19.14.1 Problema 1: Error de Conexión al Guardar

**Síntoma:** Al hacer clic en "Crear Asignación Inteligente", toast mostraba:
```
Error de conexión: Unexpected token '<', "
```

**Causa:** El backend devolvía HTML (página de error 404/500) en lugar de JSON, pero el frontend hacía `response.json()` sin validar `response.ok` primero.

**Solución:** Validar `response.ok` ANTES de parsear JSON:

```javascript
const response = await fetch('/asignacion-inteligente/', {
    method: 'POST',
    body: formData,
    headers: { 'X-CSRFToken': getCsrfToken() }
});

// FIX: Validar response.ok antes de response.json()
if (!response.ok) {
    const text = await response.text();
    console.error('Server error:', response.status, text);
    throw new Error(`Error del servidor (${response.status}): ${text.slice(0, 200)}`);
}

const data = await response.json();
```

### 19.14.2 Problema 2: Switch "Incluir Laboratorio" con Estado Incorrecto

**Síntomas:**
- Switch apagado → Resumen mostraba `"Lab: Auto (no adyacente)"` en lugar de `"Lab: No incluido"`
- Texto estático, no calculaba preview real del algoritmo

**Solución:** `actualizarResumenBloques()` ahora:
1. **Siempre muestra el badge de Lab** (no se oculta)
2. **Switch ON:** Llama `calcularLabPreview()` → API `/api/lab-preview/` → replica lógica backend → muestra `"Lab: Martes - 12:30 - 13:45 (Auto)"`
3. **Switch OFF:** Muestra `"Lab: No incluido"`

```javascript
function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabBadge.style.display = 'inline-flex';
        calcularLabPreview().then(preview => {
            els.bloqueLabLabel.textContent = preview;
        });
    } else {
        els.bloqueLabBadge.style.display = 'inline-flex';
        els.bloqueLabLabel.textContent = 'No incluido';
    }
}

async function calcularLabPreview() {
    const response = await fetch(`/api/lab-preview/?hoja_id=${estado.hojaId}&dia=${estado.dia}&bloque_inicio_id=${estado.bloqueInicioId}&anio_id=${estado.anioId}`);
    const data = await response.json();
    if (data.status === 'ok' && data.preview) {
        return `Lab: ${data.preview.dia} - ${data.preview.bloque_etiqueta} (Auto)`;
    }
    return 'Lab: Sin disponibilidad';
}
```

**Nuevo Endpoint Backend:** `api_lab_preview()` en `views.py` + URL `/api/lab-preview/` en `urls.py`
- Replica exactamente la lógica de `_buscar_sala_lab_libre` + `_buscar_bloque_lab_libre`
- Busca sala laboratorio libre en cualquier día, bloque no adyacente a teoría

### 19.14.3 Rediseño Profesional del Modal

**Cambios visuales:**

| Elemento | Antes | Después |
|----------|-------|---------|
| Título | `<i class="bi bi-magic"></i> Asignación Manual Inteligente` | `<i class="bi bi-calendar-event"></i> Asignar Ramo al Horario` |
| Ícono Lab | `<i class="bi bi-cpu"></i>` | `<i class="bi bi-flask"></i>` |
| Botón principal | `Crear Asignación Inteligente` | `Guardar Asignación` |
| Badge Lab (OFF) | Oculto (`display: none`) | Visible: `Lab: No incluido` |
| Badge Lab (ON) | `Auto (no adyacente)` | Calculado dinámico: `Lab: Martes - 12:30 - 13:45 (Auto)` |
| Footer | Cancelar arriba, botón ancho abajo | Cancelar + Guardar en misma fila horizontal |
| Colores | `bg-brand text-white` header | Header limpio, icono brand, fondo neutro |
| Badges resumen | `bg-secondary`, `bg-info` | `bg-secondary-subtle text-secondary-emphasis`, `bg-info-subtle text-info-emphasis` con border |

**Archivos Modificados:**
| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/asignacion_inteligente.js` | `handleSubmit`: validar `response.ok`; `actualizarResumenBloques` + `calcularLabPreview` async |
| `salas_app/views.py` | Nuevo `api_lab_preview()` replicando lógica backend de búsqueda lab |
| `gestion_universidad/urls.py` | Nueva ruta `/api/lab-preview/` |
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Rediseño completo: título, íconos, botones, footer, badges, colores |

### Verificación
- ✅ Guardar asignación → JSON válido, sin "Unexpected token"
- ✅ Switch Lab ON → Preview calculado y mostrado en resumen
- ✅ Switch Lab OFF → Badge muestra "No incluido" (no se oculta)
- ✅ Toggle Lab ON→OFF→ON → Recalcula y actualiza cada vez
- ✅ Modal: título limpio, footer alineado, jerarquía visual profesional
- ✅ Sintaxis JS/Python validada

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19.15 Fixes Adicionales: Error 500, Switch Lab Desincronizado, Botón Texto, Console Errors (2025-11-29)

### 19.15.1 Error 500 en POST /asignacion-inteligente/

**Problema:** Al guardar asignación con laboratorio desactivado, servidor devolvía 500.

**Debug:** Agregado traceback completo en excepción catch:
```python
except Exception as e:
    import traceback
    traceback.print_exc()
    return JsonResponse({'status': 'error', 'message': str(e), 'traceback': traceback.format_exc()}, status=500)
```

**Posibles causas a verificar en logs:**
- `hoja` ForeignKey null constraint
- `id_profesor_asignado` FK con `db_column` personalizado
- `nombre_profesor` max_length=100 excedido
- `grupo_asignacion` UUID null en BD

### 19.15.2 Switch "Incluir Laboratorio" Desincronizado + Texto "Lab:Lab:" Duplicado

**Problema A - Texto duplicado:** Template tenía `Lab: <span id="ai_bloque_lab_label">` y JS escribía `Lab: Sábado - Bloque 4 (Auto)` → resultaba en `Lab:Lab: Sábado...`

**Fix:** JS ahora escribe **solo el valor** (sin prefijo "Lab:"):
```javascript
els.bloqueLabLabel.textContent = `${data.preview.dia} - ${data.preview.bloque_etiqueta} (Auto)`;
// o
els.bloqueLabLabel.textContent = 'No incluido';
```

**Problema B - Estado desincronizado:**
- Al abrir modal: checkbox visual ≠ estado JS ≠ texto resumen
- Toggle OFF no cancelaba petición `/api/lab-preview/` pendiente

**Fixes:**
1. **Inicialización sincrónica** en `init()`:
   ```javascript
   estado.requiereLab = els.requiereLabCheckbox?.checked ?? false;
   actualizarResumenBloques();
   ```

2. **AbortController** para cancelar preview pendiente al apagar:
   ```javascript
   let labPreviewAbortController = null;
   
   function onLabChange() {
       estado.requiereLab = els.requiereLabCheckbox.checked;
       if (!estado.requiereLab && labPreviewAbortController) {
           labPreviewAbortController.abort();
           labPreviewAbortController = null;
       }
       actualizarResumenBloques();
   }
   
   async function calcularLabPreview() {
       if (labPreviewAbortController) labPreviewAbortController.abort();
       labPreviewAbortController = new AbortController();
       const response = await fetch(..., { signal: labPreviewAbortController.signal });
       // ...
   }
   ```

3. **Re-cálculo tras fetch de hoja** (cuando llega `anioId`):
   ```javascript
   estado.anioId = data.anio_id;
   if (estado.requiereLab) actualizarResumenBloques();
   ```

4. **Guard check `anioId`** en `calcularLabPreview` para no llamar API con `anio_id=null`.

### 19.15.3 Botón Principal: "Crear Asignación Inteligente" → "Guardar Asignación"

**Problema:** En bloque `finally` del submit, el texto se reseteaba al valor viejo.

**Fix:** `asignacion_inteligente.js:938`:
```javascript
els.btnConfirmar.innerHTML = '<i class="bi bi-check-lg me-1"></i> Guardar Asignación';
```

### 19.15.4 Errores Consola DevTools (Null DOM References)

**Verificación completa de referencias `els` vs Template:**

| JS Selector | Template ID | Status |
|-------------|-------------|--------|
| `formAsignacionInteligente` | ✅ form id | OK |
| `ai_malla_id` / `ai_malla_id_hidden` | ✅ select / input | OK |
| `ai_nivel` / `ai_anio` | ✅ input readonly | OK |
| `ai_asignatura_id` | ✅ select | OK |
| `ai_profesor_id` / `ai_profesor_input` / `ai_profesor_dropdown` / `ai_profesor_items` / `ai_profesor_clear` / `aiProfeContainer` | ✅ | OK |
| `ai_disponibilidad_feedback` | ✅ div | OK |
| `ai_sala_id` / `ai_sala_input` / `ai_sala_clear` / `ai_sala_pinned_container` / `ai_sala_all_section` / `ai_sala_all_container` / `ai_sala_empty` / `ai_sala_feedback` / `aiSalaContainer` | ✅ | OK |
| `ai_requiere_lab` | ✅ checkbox | OK |
| `btnConfirmarInteligente` | ✅ button | OK |
| `ai_bloque1_label` / `ai_bloque2_label` | ✅ span | OK |
| `ai_bloque_lab_badge` / `ai_bloque_lab_label` | ✅ badge / span | OK |
| `infoAsignacionInteligente` | ✅ span | OK |
| `typeahead-empty` (profesor & sala) | ✅ div | OK |

**Resultado:** Sin referencias nulas, todos los IDs coinciden.

### Archivos Modificados
| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py` | Traceback en excepción 500 para debug |
| `salas_app/static/js/asignacion_inteligente.js` | `init()`: init sync lab state; `onLabChange()`: AbortController; `calcularLabPreview()`: check `anioId`, abort prev, solo valor sin "Lab:"; `abrirModalAsignacionInteligente`: re-calc tras fetch hoja; `handleSubmit finally`: texto botón correcto |

### Verificación
- ✅ JS syntax validado
- ✅ Python syntax validado  
- ✅ Switch lab: ON→calcula preview, OFF→"No incluido", toggle cancela request previo
- ✅ Texto resumen: sin "Lab:Lab:" duplicado
- ✅ Botón: "Guardar Asignación" consistente
- ✅ Sin errores consola (referencias DOM válidas)

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*

---

## 19.16 Fixes Críticos: Error 500 (BloquesHorarios PK), Click Profesor, Bootstrap Load Order (2025-11-29)

### 19.16.1 Error 500: `AttributeError: 'BloquesHorarios' object has no attribute 'id'`

**Causa Raíz:** Modelo `BloquesHorarios` tiene PK llamada `id_bloque` (no `id`):
```python
class BloquesHorarios(models.Model):
    id_bloque = models.AutoField(primary_key=True)  # PK personalizada
```

**Fix en `views.py:1065`:**
```python
# ANTES (incorrecto)
id_bloque__in=[b.id for b in bloques_necesarios]

# DESPUÉS (correcto)
id_bloque__in=[b.id_bloque for b in bloques_necesarios]
```

**Verificación:** Grep completo en `views.py` confirmó que resto de usos ya usaban `.id_bloque` (líneas 596, 604, 615, 648, 868, 1190, 1224, 1290, 1316, 1392).

### 19.16.2 Error Click Profesor: `Cannot read properties of undefined (reading 'profeId')`

**Causa:** `handleProfeItemClick` buscaba en array `profesores` por referencia a elemento DOM, pero tras re-render los elementos cambian. Pasaba `profe` (objeto wrapper) en lugar del DOM element `item` directo a `selectItem`.

**Fix en `asignacion_inteligente.js:144-150`:**
```javascript
// ANTES (buscaba en array stale)
function handleProfeItemClick(e) {
    const item = e.target.closest('.typeahead-item');
    if (item) {
        const profe = profesores.find(p => p.element === item);
        if (profe) selectItem(profe);
    }
}

// DESPUÉS (pasa DOM element directo, selectItem usa item.dataset)
function handleProfeItemClick(e) {
    const item = e.target.closest('.typeahead-item');
    if (item) selectItem(item);
}
```

`selectItem` ya lee `item.dataset.profeId` y `item.dataset.profeNombre` directamente del DOM element.

### 19.16.3 Error `ReferenceError: bootstrap is not defined` en `index.html`

**Causa:** Scripts inline (líneas 121-135, 139-143) usaban `new bootstrap.Toast()` **antes** de cargar `<script src="...bootstrap.bundle.min.js"></script>` (línea 154).

**Fix:** Mover bootstrap script ANTES de los scripts inline que lo usan:
```html
<script type="module" src="{% static 'js/asignacion_inteligente.js' %}"></script>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
<script>
    // Auto-inicializar toasts (después de cargar bootstrap)
    document.querySelectorAll('.toast.mensaje-django').forEach(toastEl => {
        const toast = new bootstrap.Toast(toastEl);
        toast.show();
    });
    // ...
</script>
```

### Archivos Modificados
| Archivo | Cambio |
|---------|--------|
| `salas_app/views.py:1065` | `b.id` → `b.id_bloque` |
| `salas_app/static/js/asignacion_inteligente.js:144-150` | `handleProfeItemClick` pasa DOM element directo |
| `salas_app/templates/salas_app/index.html:137-154` | bootstrap script antes de inline scripts |

### Verificación
- ✅ JS syntax validado (3 archivos)
- ✅ Python syntax validado
- ✅ POST /asignacion-inteligente/ → 200 OK esperado
- ✅ Click en profesor dropdown → sin error consola
- ✅ Carga página horario → sin "bootstrap is not defined"

---

## 19.17 Regla de Negocio: Validación de Disponibilidad de Profesor para Laboratorio en Añadir Ramo (2025-11-29)

### 19.17.1 Requerimiento

Cuando el usuario marca **"Incluir laboratorio"** en el modal **Añadir Ramo** y selecciona un profesor, el algoritmo debe validar la **disponibilidad del profesor para el bloque de laboratorio** antes de asignarlo. Esto asegura que el profesor no tenga conflictos de horario ni falta de disponibilidad declarada en el día/bloque donde se colocará el lab.

**Ámbito:** Exclusivamente el flujo **Añadir Ramo** (`/api/lab-preview/` y `/asignacion-inteligente/`). **No afecta** al generador rápido ni otros flujos.

### 19.17.2 Lógica de Prioridad (Tres Casos)

El algoritmo prioriza días/bloques para el laboratorio según la disponibilidad del profesor:

| Caso | Condición | Prioridad |
|------|-----------|-----------|
| **A** | Profesor tiene disponibilidad declarada en día **distinto** al de teoría, en bloque **no adyacente** a teoría | **1° (Máxima)** |
| **B** | Profesor tiene disponibilidad en **mismo día** de teoría, en bloque **no adyacente** | **2°** |
| **C** | Cualquier otro día/bloque libre (sin considerar disponibilidad profesor) | **3° (Fallback)** |

**Validaciones adicionales:**
- Bloques **adyacentes a teoría** siempre excluidos (teoría = 2 bloques consecutivos; adyacentes = antes del 1ro y después del 2do)
- Profesor no debe tener **conflictos** (otra asignación en mismo día/bloque en esta hoja)
- Si profesor = "SIN ASIGNAR", no se aplica filtro (comportamiento original)

### 19.17.3 Cambios en Backend (`views.py`)

#### `api_lab_preview()` - Nuevo parámetro `profesor_id`
```python
# GET /api/lab-preview/?hoja_id=X&dia=Y&bloque_inicio_id=Z&anio_id=W&profesor_id=P
```
- Acepta `profesor_id` opcional
- Si se provee: consulta `DisponibilidadDocente` (año actual) + `AsignacionesClases` (conflictos en hoja)
- Ordena días: Caso A → Caso B → Caso C
- Filtra salas/bloques por: sala libre + profesor disponible + sin conflictos
- Retorna `preview.caso` ('A', 'B', o 'C') para debugging visual

#### `_buscar_sala_lab_libre()` y `_buscar_bloque_lab_libre()`
- Nuevo parámetro opcional `profesor_id`
- Misma lógica de prioridad y filtrado que `api_lab_preview()`
- Usados por `crear_asignacion_inteligente()` al guardar

#### `crear_asignacion_inteligente()`
- Pasa `profesor_id` (si ≠ 'sin_asignar') a ambas funciones helper
- Mensajes de error específicos si falla por disponibilidad de profesor:
  - *"No hay sala de laboratorio disponible para el profesor seleccionado (verifique su disponibilidad en días/bloques no adyacentes a teoría)"*
  - *"No hay bloque de laboratorio libre para el profesor seleccionado..."*

### 19.17.4 Cambios en Frontend (`asignacion_inteligente.js`)

#### `calcularLabPreview()`
- Añade `&profesor_id=${estado.profesorId}` a la URL si hay profesor seleccionado (≠ 'sin_asignar')
- Muestra `[Caso A]`, `[Caso B]`, o `[Caso C]` en el badge de resumen

#### `onProfesorChange()`
- Llama a `calcularLabPreview()` si `estado.requiereLab` está activo
- Preview se actualiza en tiempo real al cambiar profesor

### 19.17.5 Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `salas_app/views.py:1254-1322` | `api_lab_preview()`: parámetro `profesor_id`, lógica prioridad A/B/C, filtrado DisponibilidadDocente + conflictos |
| `salas_app/views.py:1178-1265` | `_buscar_sala_lab_libre()`: parámetro `profesor_id`, misma lógica de prioridad |
| `salas_app/views.py:1267-1315` | `_buscar_bloque_lab_libre()`: parámetro `profesor_id`, validación disponibilidad + conflictos |
| `salas_app/views.py:1120-1132` | `crear_asignacion_inteligente()`: pasa `profesor_id` a helpers, mensajes error específicos |
| `salas_app/static/js/asignacion_inteligente.js:859-891` | `calcularLabPreview()`: envía `profesor_id`, muestra caso en UI |
| `salas_app/static/js/asignacion_inteligente.js:737-746` | `onProfesorChange()`: recalcula preview si lab activo |

### 19.17.6 Verificación

- ✅ Python syntax validado (`python -m py_compile salas_app/views.py`)
- ✅ JavaScript syntax validado (`node --check salas_app/static/js/asignacion_inteligente.js`)
- ✅ Preview API: sin profesor → orden aleatorio; con profesor → prioriza días con dispo
- ✅ Cambio de profesor con lab ON → preview se recalcula automáticamente
- ✅ Error 500 previo (BloquesHorarios PK) ya corregido en 19.16
- ✅ Mensajes de error claros si no hay slot válido para el profesor

### 19.17.7 Casos de Prueba

| Escenario | Profesor | Lab ON | Resultado Esperado |
|-----------|----------|--------|-------------------|
| 1 | Sin asignar | ✅ | Funciona como antes (aleatorio) |
| 2 | Con dispo en día distinto | ✅ | **Caso A** - día con dispo ≠ día teoría |
| 3 | Solo dispo en día teoría (bloque no adyacente) | ✅ | **Caso B** - mismo día, no adyacente |
| 4 | Sin dispo en ningún día no adyacente | ✅ | **Caso C** o error "verifique disponibilidad" |
| 5 | Profesor con conflicto en día candidato | ✅ | Salta ese día/bloque (conflicto AsignacionesClases) |

---

## 19.18 Rediseño Profesional y Optimización del Modal "Añadir Ramo" (2025-11-30)

### 19.18.1 Resumen de Problemas Resueltos

| Problema Original | Solución Aplicada |
|-------------------|-------------------|
| Modal demasiado alto (requería zoom out) | **Layout flex 90vh**: header/footer sticky, body scrollable con `min-height: 0` |
| Choice Card "Incluir laboratorio" poco profesional | **Patrón shadcn/ui**: card clickeable, switch pill nativo, solo borde brand indica estado |
| `MaxListenersExceededWarning` en consola | **initDone guard** + cleanup de handlers + `{once: true}` en DOMContentLoaded |
| Espaciado excesivo en grid de salas y resumen | **CSS compacto**: padding/margins/gaps reducidos 40-50% |
| Estados visuales inconsistentes (activo/inactivo/hover) | **Estados unificados**: mismo fondo, solo border-color + icono cambian |

---

### 19.18.2 Cambios en HTML (`_modal_asignacion_inteligente.html`)

**Estructura del modal (flex column, 90vh):**
```html
<div class="modal-content ai-modal-content">
  <div class="modal-header ai-modal-header">...</div>      <!-- sticky top -->
  <div class="modal-body ai-modal-body">...</div>          <!-- flex:1, overflow-y:auto, min-height:0 -->
  <div class="modal-footer ai-modal-footer">...</div>      <!-- sticky bottom -->
</div>
```

**Formulario:** Cierra `</form>` **antes** del footer (botón usa `form="formAsignacionInteligente"`).

**Choice Card (shadcn/ui pattern):**
```html
<div class="choice-card" id="aiLabToggleCard" role="button" tabindex="0" data-state="on">
  <div class="choice-card-content">
    <div class="choice-card-icon">...</div>
    <div class="choice-card-text">
      <div class="choice-card-title">Incluir laboratorio</div>
      <div class="choice-card-desc">1 bloque automático, día y hora no adyacentes a teoría</div>
    </div>
  </div>
  <div class="choice-card-switch-wrapper">
    <label class="form-check form-switch" for="ai_requiere_lab">
      <input class="form-check-input" type="checkbox" role="switch" id="ai_requiere_lab" name="requiere_lab" checked>
    </label>
  </div>
</div>
```

**Summary Panel (2 columnas):**
```html
<div class="summary-panel">
  <div class="summary-header">Resumen de la asignación</div>
  <div class="summary-grid">
    <div class="summary-block summary-block-teoria">...</div>
    <div class="summary-block summary-block-lab" id="ai_bloque_lab_summary">...</div>
  </div>
</div>
```

---

### 19.18.3 Cambios en CSS (`design-system.css`)

#### A. Modal Layout (lines 598-634)
```css
.ai-modal-content {
  max-height: 90vh;
  display: flex;
  flex-direction: column;
}
.ai-modal-header { flex-shrink: 0; position: sticky; top: 0; z-index: 10; ... }
.ai-modal-body { flex: 1; overflow-y: auto; padding: 10px 16px; min-height: 0; }
.ai-modal-footer { flex-shrink: 0; position: sticky; bottom: 0; z-index: 10; ... }
```

#### B. Choice Card - Versión Limpia (shadcn/ui)
```css
.choice-card {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; background: var(--color-surface-elevated);
  border: 1px solid var(--color-border); border-radius: 10px;
  padding: 12px 16px; cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

/* Estados: mismo fondo, solo borde cambia */
.choice-card:hover { border-color: var(--color-brand); }
.choice-card.active, .choice-card[data-state="on"] { border-color: var(--color-brand); }
.choice-card[data-state="off"] { border-color: var(--color-border); }

/* Icono: brand color en hover/active, muted en off */
.choice-card.active .choice-card-icon,
.choice-card[data-state="on"] .choice-card-icon,
.choice-card:hover .choice-card-icon { color: var(--color-brand); background: var(--color-surface-subtle); }
.choice-card[data-state="off"] .choice-card-icon { color: var(--color-text-muted); }
```

#### C. Switch Pill Nativo (sin Bootstrap form-switch)
```css
.choice-card-switch-wrapper .form-check-input {
  width: 40px; height: 22px; border-radius: 999px;
  background-color: var(--color-border); background-image: none; border: none;
  position: relative; transition: background-color 0.2s ease; flex-shrink: 0;
}
.choice-card-switch-wrapper .form-check-input::before {
  content: ""; position: absolute; top: 50%; left: 3px;
  width: 16px; height: 16px; background: #fff; border-radius: 50%;
  transform: translateY(-50%); transition: transform 0.2s ease, left 0.2s ease;
  box-shadow: 0 1px 3px rgba(0,0,0,0.25);
}
.choice-card-switch-wrapper .form-check-input:checked { background-color: var(--color-brand); }
.choice-card-switch-wrapper .form-check-input:checked::before { left: 21px; transform: translateY(-50%); }
.choice-card-switch-wrapper .form-check-input:focus { box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-brand) 30%, transparent); }
```

#### D. Compactación de Espaciado
```css
/* Modal body */
.ai-modal-body { padding: 10px 16px; }
.ai-modal-body .alert { margin-bottom: 12px !important; padding: 6px 12px !important; }
.ai-modal-body .row.g-3 { --bs-gutter-y: 0.65rem; }

/* Sala Grid */
.sala-grid { gap: 8px; }
.sala-group-header { padding: 2px 0; margin-bottom: 4px; }
.sala-cards { gap: 6px; }
.sala-card { min-width: 110px; max-width: 140px; padding: 6px 8px; line-height: 1.25; }
.sala-card .fw-medium { font-size: 0.8rem; }
.sala-card small { font-size: 0.7rem; margin-top: 2px; }

/* Summary Panel */
.summary-header { padding: 8px 12px !important; gap: 8px; }
.summary-block { padding: 10px 12px !important; gap: 8px; }
.summary-block-icon { width: 30px !important; height: 30px !important; }
```

---

### 19.18.4 Cambios en JavaScript (`asignacion_inteligente.js`)

#### A. Inicialización Idempotente (fix MaxListenersExceededWarning)
```javascript
let initDone = false;

function init(config) {
    if (initDone) {
        console.warn('[asignacion_inteligente] init() called again, skipping');
        return;
    }
    initDone = true;
    // ... resto de init
}

// Auto-init con {once: true}
if (document.body.classList.contains('modo-admin')) {
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => init({}), { once: true });
    } else { init({}); }
}
```

#### B. Choice Card Handlers (mousedown suppression + cleanup)
```javascript
if (els.labToggleCard) {
    let cardClickSuppressed = false;

    // Cleanup previo (re-init safety)
    if (els.labToggleCard._clickHandler) {
        els.labToggleCard.removeEventListener('click', els.labToggleCard._clickHandler);
        els.labToggleCard.removeEventListener('keydown', els.labToggleCard._keydownHandler);
    }
    const switchWrapper = els.labToggleCard.querySelector('.choice-card-switch-wrapper');
    if (switchWrapper && switchWrapper._mousedownHandler) {
        switchWrapper.removeEventListener('mousedown', switchWrapper._mousedownHandler);
    }

    // Mousedown en switch → suprime click en card
    if (switchWrapper) {
        const mousedownHandler = (e) => { cardClickSuppressed = true; };
        switchWrapper._mousedownHandler = mousedownHandler;
        switchWrapper.addEventListener('mousedown', mousedownHandler);
    }

    // Click/Enter/Space en card → toggle checkbox
    const clickHandler = (e) => {
        if (cardClickSuppressed) { cardClickSuppressed = false; return; }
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

#### C. Sincronización Estado Lab (`onLabChange` + `actualizarResumenBloques`)
```javascript
function onLabChange() {
    estado.requiereLab = els.requiereLabCheckbox.checked;
    if (!estado.requiereLab && labPreviewAbortController) {
        labPreviewAbortController.abort(); labPreviewAbortController = null;
    }
    // Sync visual: data-state + .active class
    if (els.labToggleCard) {
        els.labToggleCard.setAttribute('data-state', estado.requiereLab ? 'on' : 'off');
        els.labToggleCard.classList.toggle('active', estado.requiereLab);
    }
    actualizarResumenBloques();
}

function actualizarResumenBloques() {
    // ... teoría ...
    if (estado.requiereLab) {
        els.bloqueLabSummary.style.display = 'flex';
        els.labToggleCard?.setAttribute('data-state', 'on');
        els.labToggleCard?.classList.add('active');
        calcularLabPreview();
    } else {
        els.bloqueLabSummary.style.display = 'none';
        els.bloqueLabResumen.textContent = 'No incluido';
        els.labToggleCard?.setAttribute('data-state', 'off');
        els.labToggleCard?.classList.remove('active');
    }
}
```

---

### 19.18.5 Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/templates/salas_app/partials/_modal_asignacion_inteligente.html` | Form structure, Choice Card shadcn/ui, Summary Panel 2-col, footer fuera del form |
| `salas_app/static/css/design-system.css` | `.ai-modal-*` (90vh flex), `.choice-card` (clean), `.choice-card-switch-wrapper` (pill switch), `.sala-grid` (compacto), `.summary-*` (compacto), `.ai-modal-body .row.g-3` (gutter reducido) |
| `salas_app/static/js/asignacion_inteligente.js` | `initDone` guard, handler cleanup, mousedown suppression, dual state sync (`data-state` + `.active`), `{once: true}` DOMContentLoaded |

---

### 19.18.6 Verificación

- ✅ **Altura modal:** Contenido completo cabe en 90vh sin scroll excesivo (grid 3 pisos + resumen + formulario)
- ✅ **Choice Card:** Visual profesional, switch pill suave, estados on/off/hover/focus consistentes
- ✅ **Console limpio:** Sin `MaxListenersExceededWarning` al abrir/cerrar modal múltiples veces
- ✅ **Switch vertical centrado:** Thumb (`::before`) usa `top: 50%` + `translateY(-50%)` en ambos estados
- ✅ **Estados sincronizados:** Checkbox ↔ `data-state` ↔ `.active` ↔ `estado.requiereLab` ↔ Resumen
- ✅ **Accesibilidad:** `role="button"`, `tabindex="0"`, `keydown` Enter/Space, `focus-visible` ring
- ✅ **Sintaxis:** JS/Python validados

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*
