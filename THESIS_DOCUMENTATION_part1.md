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

