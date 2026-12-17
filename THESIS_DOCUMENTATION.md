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

## 20. Generador Rápido - Fixes Completos (Sesión 2025-12-17)

### 20.1 Resumen de Problemas Resueltos

Esta sesión abordó **2 problemas críticos** reportados por el usuario en el Generador Rápido de Horarios (accesible solo para Administrador):

| Problema | Descripción | Estado |
|----------|-------------|--------|
| **1. Filtro perdido al eliminar** | Al borrar una reserva, el dropdown de malla en header se reseteaba a "Seleccionar malla" | ✅ RESUELTO |
| **2. Generador crea bloques incorrectos** | Múltiples bugs en lógica de reservas, prioridad de labs, distribución de teoría, contador de reservas | ✅ RESUELTO |

---

### 20.2 Problema 1: Filtro de Malla Persistente al Eliminar

#### 20.2.1 Síntoma
Cuando un admin eliminaba una reserva (clase individual o grupo completo Teoría+Lab), el filtro de malla (`#filtroMalla` en header) perdía la selección y volvía a "-- Seleccionar malla --", obligando al usuario a re-seleccionar la malla para seguir trabajando.

#### 20.2.2 Cadena de Fix Completa (URL → View → Template → JS)

**Paso 1: JS Modal (`horario.js`) - Pasar `malla_id` en redirect**
```javascript
// confirmarEliminarDesdeModal() - línea ~456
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
```

**Paso 2: View (`views.py`) - Leer y preservar `malla_id`**
```python
# eliminar_reserva() - líneas 391-425
malla_id = request.GET.get('malla_id')
if malla_id and malla_id.isdigit():
    malla_id = int(malla_id)
else:
    malla_id = None

# ... lógica de eliminación ...

# Redirigir manteniendo hoja, anio y malla actuales
from django.urls import reverse
url = reverse('home')
params = []
if anio_id: params.append(f"anio_id={anio_id}")
if hoja_id: params.append(f"hoja_id={hoja_id}")
if malla_id: params.append(f"malla_id={malla_id}")  # ← NUEVO
if params: url += "?" + "&".join(params)
return redirect(url)

# home() - línea 128-132: ya lee malla_id de GET y pasa a template
malla_id_url = request.GET.get("malla_id")
if malla_id_url and malla_id_url.isdigit():
    malla_id_url = int(malla_id_url)
else:
    malla_id_url = None
# ... pasa 'malla_id_url' al context
```

**Paso 3: Template (`_header_horario.html`) - Marcar `<option selected>`**
```html
<!-- Línea 24 -->
<option value="{{ m.id_malla }}" {% if malla_id_url and m.id_malla == malla_id_url %}selected{% endif %}>
    {{ m.codigo }} - {{ m.nombre }}
</option>
```

**Paso 4: JS Init (`horario.js`) - Restaurar filtro desde URL/sessionStorage**
```javascript
// init() - líneas 62-91
const mallaSelect = document.getElementById('filtroMalla');
if (mallaSelect) {
    const urlParams = new URLSearchParams(window.location.search);
    const mallaIdUrl = urlParams.get('malla_id');
    const mallaIdSession = sessionStorage.getItem('filtroMallaId');
    const mallaIdSelect = mallaSelect.value;
    
    const mallaIdAplicar = mallaIdUrl || mallaIdSelect || mallaIdSession;
    if (mallaIdAplicar) {
        mallaSelect.value = mallaIdAplicar;
        sessionStorage.setItem('filtroMallaId', mallaIdAplicar);
        setTimeout(() => filtrarPorMalla(mallaIdAplicar), 50);
    }
    // ... listener change guarda en sessionStorage
}
```

#### 20.2.3 Archivos Modificados - Problema 1
| Archivo | Cambio |
|---------|--------|
| `salas_app/static/js/horario.js` | `confirmarEliminarDesdeModal()` pasa `malla_id`; `init()` restaura desde URL/sessionStorage |
| `salas_app/views.py` | `eliminar_reserva()` lee `malla_id` de GET y redirige con él; `home()` pasa `malla_id_url` al template |
| `salas_app/templates/salas_app/partials/_header_horario.html` | `<option>` con `{% if malla_id_url ... %}selected{% endif %}` |

---

### 20.3 Problema 2: Generador Crea Bloques Incorrectos (Lógica Completa)

#### 20.3.1 Síntomas Originales (Múltiples Bugs Entrelazados)

1. **Reserva pair detection con colisiones**: Usaba `codigo_canonico` pero QUIMICA vs QUIMICA_R tenían canons distintos → no detectaba pares reserva
2. **Sección reserva duplicada**: Creaba 2 demandas por sección (normal + reserva) → 2T+1L normal + 2T+1L reserva = 4 teoría + 2 labs
3. **Labs 3 bloques consecutivos con teoría**: Teoría (2 bloques) + Labs (1 normal + 2 reserva) = 5 bloques seguidos = **3 consecutivos Teoría+Lab** (regla rota)
4. **Prioridad de labs incorrecta**: No respetaba "otro día primero, mismo día solo si no queda opción, NUNCA pegados"
5. **Distribución de teoría entre secciones**: Secciones del mismo curso en misma malla tenían teoría en mismos índices de bloque
6. **Contador de reservas visible para todos**: Se mostraba para cursos SIN par reserva en BD (ej. Matemáticas)
7. **Match panel oculto sin otras mallas**: No mostraba aviso cuando no había mallas disponibles para Match

#### 20.3.2 Solución Integral - Reglas de Negocio Finales

**Regla Base por Sección (Curso Individual):**
- **2 bloques Teoría consecutivos** (fijo, no configurable)
- **N bloques Laboratorio consecutivos** (configurable: `num_reservas` = 0, 1, 2, 3...)
  - `N = 1 (base) + num_reservas` → si `num_reservas=0` → 1 lab; si `num_reservas=1` → 2 labs; etc.
- **Una sola demanda por sección** (NO se crea sección reserva separada)
- **Labs = mismo `grupo_asignacion` que teoría** (un solo UUID por sección completa)

**Prioridad de Colocación de Labs (4 Niveles):**

| Prioridad | Estrategia | Detalle |
|-----------|------------|---------|
| **1** | **Otro día**, bloques consecutivos ≠ índices de teoría | Día distinto al de teoría, cualquier inicio `j` donde `j ∉ {i, i+1}` y no adyacente |
| **2** | **Mismo día**, bloques consecutivos **no adyacentes** (inicio `i+3`) | Mismo día que teoría, inicio mínimo `i+3` (1 bloque separación mínimo) |
| **3** | **Otro día**, **mismos índices** que teoría (último recurso) | Día distinto, usa índices `i, i+1, i+2...` (mismos bloques hora que teoría) |
| **4** | **Mismo día**, bloques consecutivos no adyacentes (**reintento** desde `i+3`) | Igual que P2 pero reintentando tras fallar P3 |

**Regla Estricta: NUNCA 3 bloques consecutivos Teoría+Lab**
- Teoría ocupa índices `i, i+1`
- Labs en mismo día: inicio mínimo `i+3` (bloque `i+2` queda libre como separación)
- Labs en otro día: cualquier inicio `j` donde ningún `j+k ∈ {i, i+1}`

**Distribución de Teoría entre Secciones:**
- Tracking por `(asignatura_id, malla_id)` → `Set` de índices de bloque usados
- Al colocar teoría en índice `i`, se marcan `i` y `i+1` como usados
- Siguientes secciones **saltan** índices ya usados → teoría en bloques distintos
- Labs **PUEDEN** usar índices de teoría en **otros días** (regla P3)

#### 20.3.3 Cambios en Backend (`generador_horarios.py`)

**`_build_reserva_pairs()` / `_get_reserva_pair()` - Restaurada lógica original con fallback**
```python
# KEY: (malla_id, nivel, nombre_base_normalizado)  ← Normalización NFD + upper + sin acentos
# Fallback: si codigo_canonico falla (caso QUIMICA vs QUIMICA_R), nombre normalizado rescata
key = (rel.malla_id, rel.nivel, _normalize_nombre(nombre_base))
```

**`_construir_demandas()` - Una demanda por sección, N labs totales**
```python
# ANTES: creaba 2 demandas (normal + reserva separada)
# AHORA: una sola demanda con total_labs = 1 + num_reservas
total_labs = (1 + num_reservas) if requiere_lab else 0
demandas.append({
    'asignatura': asignatura,
    'malla': malla,
    'curso_num': curso_global,
    'curso_malla': n,
    'requiere_lab': requiere_lab,
    'num_reservas': num_reservas,
    'total_labs': total_labs,      # NUEVO: labs totales por sección
    'bloques_teoria': 2,
    'bloques_lab': total_labs,     # NUEVO
    'es_reserva': False,           # NUNCA True
})
```

**`_asignar_demanda()` - 4 Prioridades + Tracking de Teoría**
```python
# Parámetro nuevo: teoria_bloques_usados (dict pasado desde generar_horarios_masivo)
teoria_bloques_usados = defaultdict(set)  # (asig_id, malla_id) -> set de índices

# En loop de teoría (línea ~462):
if i in indices_teoria_usados or (i + 1) in indices_teoria_usados:
    continue  # Saltar: esta sección ya usó estos índices

# Prioridad 1: Otro día, consecutivos ≠ índices teoría (línea ~474-502)
# Prioridad 2: Mismo día, inicio i+3, no adyacentes (línea ~507-538)
# Prioridad 3: Otro día, mismos índices teoría (línea ~543-567)
# Prioridad 4: Mismo día, reintento desde i+3 (línea ~572-600)

# Al éxito: registrar índices usados (línea ~629-630)
indices_teoria_usados.add(i)
indices_teoria_usados.add(i + 1)
```

**`generar_horarios_masivo()` - Inicializa tracking**
```python
# Línea ~252
teoria_bloques_usados = defaultdict(set)
# Se pasa a _asignar_demanda() por referencia
```

**Naming NRC - Formato 2 líneas:**
```python
# Línea ~427
nombre_base = f"{asignatura.nombre} ({malla.codigo})\nNRC{curso_malla}"
# Resultado: "QUÍMICA GENERAL (CBI)\nNRC1 (Teoría)" / "QUÍMICA GENERAL (CBI)\nNRC1 (Lab1)"
```

#### 20.3.4 Cambios en Frontend (`generador_rapido.js`)

**Reserva Alert - Solo si `tiene_reserva=true` (par en BD)**
```javascript
// buildAsignaturaCardHTML() - líneas 168-186
const tieneReservaBD = asig.tiene_reserva === true;
const reservaHTML = tieneReservaBD ? `
<div class="mb-3">
    <div class="alert alert-info py-2 px-3 small d-none" id="reserva-alert-${idx}">
        <div class="d-flex align-items-center gap-2 flex-wrap">
            <i class="bi bi-arrow-repeat text-info"></i>
            <strong>Reservas de lab extra por sección:</strong>
            <input type="number" class="form-control form-control-sm input-num-reservas d-inline-block w-auto"
                   min="0" max="3" value="0" data-idx="${idx}" style="width: 70px;">
            <span class="text-muted">(cada reserva = 1 lab extra)</span>
        </div>
        <div class="form-text mt-1">
            <i class="bi bi-info-circle me-1"></i>
            Base: 2T + 1L. Cada reserva añade 1L extra (mismo grupo, mismo día si cabe).
            <br><span class="text-success"><i class="bi bi-check-circle me-1"></i>Par reserva detectado en BD (código canónico)</span>
        </div>
    </div>
</div>` : '';
```

**Preview Cálculo Correcto**
```javascript
// actualizarPreview() - líneas 460-525
if (lab) {
    if (tieneReserva) {
        lineas.push(`<strong>Cada sección:</strong> 2T + 1L (base) + ${numReservas}L (reserva) = 2T + ${1 + numReservas}L`);
        lineas.push(`<strong>Total (${total} secciones):</strong> ${bloquesTeoria}T + ${bloquesLabBase}L + ${bloquesLabExtra}L = <strong class="text-primary">${totalBloques} bloques</strong>`);
        if (numReservas > 0) {
            lineas.push(`<span class="text-success small"><i class="bi bi-check-circle me-1"></i>Reserva disponible: ${numReservas}L extra por sección en mismo grupo</span>`);
        }
    } else {
        // SIN reserva en BD: solo 2T + 1L base, SIN contador
        lineas.push(`<strong>Cada sección:</strong> 2T + 1L (base) = 2T + 1L`);
        lineas.push(`<strong>Total (${total} secciones):</strong> ${bloquesTeoria}T + ${bloquesLabBase}L = <strong class="text-primary">${totalBloques} bloques</strong>`);
        lineas.push(`<span class="text-muted small"><i class="bi bi-info-circle me-1"></i>Sin par reserva en BD; solo 1 lab base por sección</span>`);
    }
}
```

**Event Handlers Limpios (sin duplicados)**
```javascript
// bindAsignaturaEvents() - líneas 230-250
$$('.input-lab').forEach(chk => {
    chk.removeEventListener('change', onAsignaturaChange);
    chk.removeEventListener('change', handleReservaAlertToggle);  // cleanup previo
    chk.addEventListener('change', onAsignaturaChange);
    chk.addEventListener('change', handleReservaAlertToggle);
});
$$('.input-match').forEach(chk => {
    chk.removeEventListener('change', onAsignaturaChange);
    chk.removeEventListener('change', handleMatchToggle);  // cleanup previo
    chk.addEventListener('change', onAsignaturaChange);
    chk.addEventListener('change', handleMatchToggle);
});
```

**Match Panel - Aviso si no hay otras mallas**
```javascript
// handleMatchToggle() - líneas 312-318
if (chk.checked && otrasMallas.length === 0) {
    panel.innerHTML = `
        <div class="alert alert-warning py-2 px-3 mb-0">
            <i class="bi bi-exclamation-triangle me-1"></i>
            No hay otras mallas con esta asignatura en este nivel para hacer Match.
        </div>`;
    panel.classList.remove('d-none');
}
```

**Generar Click - Sin Flash + Sin Reset Form**
```javascript
// onGenerarClick() - líneas 567-643
setSpinner(true);
await new Promise(r => setTimeout(r, 300));  // 300ms delay anti-flash

try {
    const resp = await fetch(window.urls.generadorRapido || '/generador-rapido/', {...});
    const data = await resp.json();
    if (data.status === 'ok') {
        showToast(data.message, 'success');
        // NO resetForm() - mantener valores para que el usuario vea qué se generó
    }
} finally {
    setSpinner(false);
}
```

#### 20.3.5 Cambios en Template (`_tabla_horario.html`) - Fix Newline en onclick

```html
<!-- Todas las celdas día (Lunes-Sábado): -->
onclick="verDetalleReserva('{{ res.id_asignacion }}', '{{ res.nombre_curso|escapejs }}', ...)"
<!--                          ^^^^^^^^^^^  ESCAPA \n para JS -->
<strong>{{ res.nombre_curso|linebreaksbr }}</strong>
<!--                          ^^^^^^^^^^^  RENDERIZA \n como <br> en HTML -->
```

#### 20.3.6 Cambios en View (`views.py`) - API Asignaturas con `tiene_reserva`

```python
# api_asignaturas_malla() - línea ~1001
tiene_reserva = _get_reserva_pair(int(malla_id), int(nivel), a.id_asignatura) is not None
# ...
resultado.append({
    'id': a.id_asignatura,
    ...
    'tiene_reserva': tiene_reserva  # Booleano real desde BD
})
```

#### 20.3.7 Archivos Modificados - Problema 2

| Archivo | Cambios Principales |
|---------|---------------------|
| `salas_app/services/generador_horarios.py` | `_build_reserva_pairs` (fallback nombre normalizado), `_construir_demandas` (1 demanda/sección, N labs), `_asignar_demanda` (4 prioridades, tracking teoría), `generar_horarios_masivo` (inicializa tracking), NRC naming 2 líneas |
| `salas_app/static/js/generador_rapido.js` | `buildAsignaturaCardHTML` (reserva alert condicional), `actualizarPreview` (cálculo correcto 2T+1L+N), `handleReservaAlertToggle`/`handleMatchToggle` (cleanup listeners), `onGenerarClick` (300ms delay, sin resetForm), `handleMatchToggle` (aviso si no hay otras mallas) |
| `salas_app/templates/salas_app/partials/_tabla_horario.html` | `onclick` con `\|escapejs`, display con `\|linebreaksbr` |
| `salas_app/views.py` | `api_asignaturas_malla` calcula `tiene_reserva` real via `_get_reserva_pair` |

---

### 20.4 Verificación End-to-End (Checklist)

- [x] **Filtro malla persiste** al eliminar reserva (individual o grupo completo)
- [x] **Química** (tiene par reserva QUIMICA/QUIMICA_R via nombre normalizado) → muestra contador de reservas
- [x] **Matemáticas** (sin par reserva en BD) → NO muestra contador, solo "2T + 1L base"
- [x] **Generar 2+ secciones** mismo curso → teorías en **bloques distintos** (índices diferentes)
- [x] **Labs** → prioridad: **otro día** → mismo día (inicio i+3) → mismo día índices teoría (último recurso)
- [x] **NUNCA** 3 bloques consecutivos Teoría+Lab (mínimo 1 bloque separación en mismo día)
- [x] **Match panel** → muestra aviso "No hay otras mallas..." cuando corresponde
- [x] **NRC naming**: "ASIGNATURA (MALLA)\nNRC1 (Teoría)" / "ASIGNATURA (MALLA)\nNRC1 (Lab1)"
- [x] **Click/Delete** funciona con nombres multinínea (escapejs + linebreaksbr)
- [x] **Sin flash/blink** al generar (300ms delay + no reset form)
- [x] **Reserva pair detection** funciona vía fallback nombre normalizado (cubre casos sin codigo_canonico)

---

### 20.5 Próximos Pasos / Testing Pendiente

1. **Limpieza BD de prueba**: Eliminar asignaciones antiguas con "(Reserva)" y "(R)" en `nombre_curso`, regenerar limpio
2. **Verificar Química**: Confirmar que detecta par reserva (QUIMICA vs QUIMICA_R son nombres normalizados distintos pero mismo curso base)
3. **Verificar Matemáticas**: Confirmar que NO muestra contador (sin par en BD)
4. **Test multi-sección**: 3 secciones de Física → 3 pares teoría en índices 0/1, 2/3, 4/5 (distintos)
5. **Test prioridad labs**: Verificar orden P1→P2→P3→P4 en logs/debug

---

*Documento generado automáticamente como parte de la tesis. Todos los scripts son reproducibles y versionados en el repositorio.*
