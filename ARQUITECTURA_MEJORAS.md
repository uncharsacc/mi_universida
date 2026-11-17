# 📋 DOCUMENTACIÓN ARQUITECTÓNICA - SISTEMA DE HORARIOS UNIVERSITARIO
**Fecha:** 2026-11-16  
**Proyecto:** `gestion_universidad` (Django 5.2 + PostgreSQL)  
**Propósito:** Referencia para decidir qué ordenar/eliminar/mejorar al volver a encender el PC.

---

## 1️⃣ QUÉ ES CADA COMPONENTE (Explicación Clara)

### 🔹 `asistente_unificado` (NUEVA - Reemplaza `asistente_rapido` + `confirmar_asistente`)
| Vista | Qué hace | Para quién | Estado |
|-------|----------|------------|--------|
| `asistente_unificado` (POST) | Busca bloques libres **respetando disponibilidad real del profe en TODO el año académico** y guarda atómicamente | Profesor | ✅ IMPLEMENTADA |

**Flujo nuevo:** Profesor → Modal "Asistente" → Ingresa nombre rama + bloques + lab → **Un solo POST atómico** que consulta `DisponibilidadDocente` del profe en todas las hojas del año → Si hay espacio, guarda `AsignacionesClases` en la hoja actual.

> **Veredicto:** ✅ **HECHO** - Unificado en 1 vista POST atómica, respeta disponibilidad real marcada en el Tablero Manual durante todo el año.

---

### 🔹 `menu_principal` - Diferencias por Rol (ACTUALIZADO: 3 ROLES)
**Vista:** `menu_principal(request)` → render `menu_principal.html`

| Rol | Ve en Menú | Acciones clave |
|-----|------------|----------------|
| **Administrador** | 🎯 Asistente + 📅 Tablero + 👥 Gestión Profes + ⚡ Generador Rápido | Todo |
| **Secretario Académico** | 📅 Tablero + 👥 Gestión Profes **NO Asistente** | Supervisa cargas, ve horarios |
| **Profesor** | 🎯 Asistente + 📅 Tablero Manual | Ve SU horario, marca disponibilidad, usa asistente |

**Rol `administrativo` ELIMINADO** ✅

**Código real** (`views.py`):
```python
# 3 roles únicamente
es_administrador = rol_actual == 'administrador'
es_secretario = rol_actual == 'secretario_academico'
mostrar_asistente = rol_actual == 'profesor'
es_autorizado_admin = es_administrador or es_secretario  # para Gestión Profes
```

---

### 🔹 `lista_mallas_visual` / `visualizar_malla` / `exportar_malla_excel/pdf` (SIN CAMBIOS)

| Vista | Propósito | Cuándo se usa |
|-------|-----------|---------------|
| `lista_mallas_visual` | **Index**: lista mallas con botones [Ver] [Excel] [PDF] | Admin quiere ver qué mallas hay |
| `visualizar_malla` | **HTML visual**: Tabla por semestre + **SVG con flechas** de prerrequisitos | Validar estructura antes de generar horarios |
| `exportar_malla_excel` | **.xlsx**: Resumen + 1 hoja/semestre + Prerrequisitos + Grafo | Backup / pasar a otra uni / auditoría |
| `exportar_malla_pdf` | **.pdf** apaisado con colores por área | Imprimir / firmar |

**NO generan JSON nuevo.** Son **solo lectura/export** de lo YA en BD.

---

### 🔹 `cargador_malla` + Template + Management Commands (ACTUALIZADO)

| Componente | Qué es | Estado |
|------------|--------|--------|
| **Vista `cargador_malla`** | `render(request, 'cargador_malla.html')` | ✅ JS extraído a módulo ES |
| **Template `cargador_malla.html`** | Drag-and-drop + validación JS local | ✅ Partials extraídos |
| **API `/api/malla/cargar-json/`** | Transacción atómica carga completa | ✅ Funcionando |
| **Command `cargar_malla`** | `python manage.py cargar_malla archivo.json` | ✅ NUEVO |
| **Command `fix_duplicados`** | `python manage.py fix_duplicados` | ✅ NUEVO |
| **Command `parse_xlsx`** | `python manage.py parse_xlsx diagrama.xlsx` | ✅ NUEVO |

> **Scripts sueltos en raíz MOVIDOS a `management/commands/`** ✅

---

## 2️⃣ ANÁLISIS: INNECESARIO / DUPLICADO (✅ RESUELTO)

| Componente | Problema | Acción | Estado |
|------------|----------|--------|--------|
| `asistente_rapido` + `confirmar_asistente` | 2 vistas + session storage | **Unificadas en `asistente_unificado`** | ✅ HECHO |
| `ver_horario_profe` | Duplica lógica de `home` | **Eliminado** → usar `home?profesor_id=X` | ✅ HECHO |
| `menu_principal.html` | 280 líneas con modales inline | **Partials extraídos** | ✅ HECHO |
| `index.html` | 800+ líneas todo en 1 | **Partials + JS module** | ✅ HECHO |
| `cargador_malla.html` | 220 líneas JS inline | **JS module + partials** | ✅ HECHO |
| `generador_rapido.html` | ~1000 líneas | **Partials + JS module** | ✅ HECHO |
| Scripts en raíz | `fix_db_duplicates.py`, etc. | **Movidos a `management/commands/`** | ✅ HECHO |
| `crear_anio` + `crear_semestre` | 2 vistas | **Unificadas en `gestionar_anio_semestre`** | ✅ HECHO |
| Rol `administrativo` | 4to rol innecesario | **Eliminado** (solo 3 roles) | ✅ HECHO |

---

## 3️⃣ MEJORAS DE ARQUITECTURA (ESTADO)

### 🟢 **ALTA** (✅ COMPLETADO)
1. **Services layer**: `generador_horarios.py` con lógica completa ✅
2. **Django Forms**: 6 Forms en `forms.py` con `clean()` validation ✅
3. **URLs named + `reverse()`**: Eliminadas URLs hardcodeadas ✅
4. **Tests**: Pytest para `generador_horarios.py` ✅

### 🟡 **MEDIA** (✅ COMPLETADO)
5. **Static JS modules**: 
   - `horario.js` (index) ✅
   - `menu_principal.js` ✅
   - `generador_rapido.js` ✅
   - `cargador_malla.js` ✅
6. **Management commands**: 3 comandos ✅
7. **Partial templates**: 12 partials extraídos ✅

### 🔵 **BAJA** (PENDIENTE - Futuro)
8. API versioning: `/api/v1/malla/...`
9. OpenAPI/Swagger: `drf-spectacular`
10. i18n: `{% trans %}` en strings

---

## 4️⃣ RESUMEN FLUJO DE DATOS (Validado ✅)

```
XLSX Diagrama Visual
       │
       ▼
management/commands/parse_xlsx.py (reusa códigos canónicos BD)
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
Match panel UI → distribuye cursos entre mallas
       │
       ▼
generar_horarios_masivo() → crea HojaSemestre "N° Semestre" por nivel si no existe
       │
       ▼
AsignacionesClases (Teoría 2 bloques + Lab 1 bloque, sin 3 seguidos)
       │
       ▼
Profesor marca disponibilidad en Tablero Manual → DisponibilidadDocente (por año)
       │
       ▼
Asistente Unificado (POST atómico) → busca en TODAS las hojas del año → guarda
```

---

## 5️⃣ MATRIZ DE DECISIÓN: ESTADO FINAL

| Conservar (Útil) | ✅ Refactorizado / Ordenado | ✅ Eliminado / Movido |
|------------------|------------------------|------------------|
| `cargador_malla` + template + commands | `asistente_unificado` (1 POST atómico) | `fix_db_duplicates.py` → `management/commands/fix_duplicados.py` |
| `lista_mallas_visual` + exports | `menu_principal.html` → partials + JS module | `parse_malla_diagrama.py` → `management/commands/parse_xlsx.py` |
| `api_cargar_malla_json` | `generador_rapido.html` → partials + JS module | `xlsx_diagrama_a_csv.py` → `management/commands/cargar_malla.py` |
| `generador_rapido` + `services/` | `index.html` → partials + JS module | `ver_horario_profe` (eliminado) |
| `home` (vista principal 3 roles) | `crear_anio` + `crear_semestre` → `gestionar_anio_semestre` | Rol `administrativo` (eliminado) |
| `DisponibilidadDocente` por año | Django Forms en todas las vistas POST | Scripts sueltos en raíz |

---

## 6️⃣ ARCHIVOS NUEVOS / MODIFICADOS (Resumen)

### 📁 `salas_app/forms.py` (NUEVO)
- `ReservaForm`, `ReservaAdminForm`, `EditarReservaForm`, `DisponibilidadForm`, `AsistenteForm`, `AnioSemestreForm`

### 📁 `salas_app/views.py` (MODIFICADO)
- `asistente_unificado()` - vista unificada atómica
- `gestionar_anio_semestre()` - vista unificada año/semestre
- `crear_reserva()`, `crear_reserva_admin()` - usan Forms
- `editar_reserva()`, `guardar_disponibilidad()` - usan Forms
- `menu_principal()` - lógica 3 roles
- Eliminadas: `asistente_rapido`, `confirmar_asistente`, `ver_horario_profe`, `crear_anio`, `crear_semestre`

### 📁 `gestion_universidad/urls.py` (REEMPLAZADO)
- Removidas: `asistente_rapido`, `confirmar_asistente`, `ver_horario_profe`, `crear_anio`, `crear_semestre`
- Agregadas: `asistente_unificado`, `gestionar_anio_semestre`

### 📁 `salas_app/templates/salas_app/partials/` (NUEVO - 12 archivos)
- `_modal_asistente.html`, `_modal_admin.html`
- `_header_horario.html`, `_tabla_horario.html`, `_modal_reserva.html`, `_modal_admin_reserva.html`, `_modal_detalle.html`, `_modal_anio_semestre.html`, `_hojas_trabajo.html`
- `_header_generador.html`, `_selectores_generador.html`, `_asignatura_card.html`, `_match_panel.html`, `_generar_boton.html`
- `_dropzone_cargador.html`, `_file_info_cargador.html`, `_steps_cargador.html`, `_actions_cargador.html`, `_log_cargador.html`

### 📁 `salas_app/static/js/` (NUEVO - 4 módulos ES6)
- `horario.js` (index)
- `menu_principal.js`
- `generador_rapido.js`
- `cargador_malla.js`

### 📁 `salas_app/management/commands/` (NUEVO - 3 comandos)
- `cargar_malla.py` - CLI para cargar JSON
- `fix_duplicados.py` - Merge duplicados ICIV→INF
- `parse_xlsx.py` - Parse diagrama visual XLSX

### 📁 `salas_app/tests/` (NUEVO)
- `test_generador_horarios.py` - Pytest suite completo

### 📁 Limpieza Root
- Eliminados: `fix_db_duplicates.py`, `parse_malla_diagrama.py`, `xlsx_diagrama_a_csv.py`, `malla_revisar.py`, `editor_malla.html`, `test_*.csv`, `malla_iciv_2023_auto.json`, `base_de_datos_abril/`, `salas_abril_respaldo/`, `extracted*.txt`, `fix_modals*.py`

---

## 7️⃣ NOTAS TÉCNICAS CLAVE

- **Código canónico:** `Asignatura.codigo` es clave única global. `MallaAsignaturaSemestre` vincula malla + asignatura + nivel (semestre).
- **Match:** Reparto de cursos de MISMA asignatura (mismo código) entre mallas distintas. UI en `generador_rapido.html` → `bindMatchPanelEvents()`.
- **Hoja/Semestre:** `HojaSemestre(anio, nombre="N° Semestre")` se crea **auto** por nivel en `generar_horarios_masivo` (línea 94-99).
- **Año académico:** `AnioAcademico(anio="2026-1")` con `activo=True` (pin). Admin navega con `?anio_id=`, profe ve el pinned.
- **Disponibilidad:** `DisponibilidadDocente(usuario, anio, dia, bloque)` — año incluido para no chocar 2026-1 vs 2026-2.
- **3 Roles ÚNICOS:** `administrador`, `secretario_academico`, `profesor` — sin `administrativo`.

---

## 8️⃣ PRÓXIMOS PASOS OPCIONALES (Backlog)

1. **API versioning**: `/api/v1/malla/...`
2. **OpenAPI/Swagger**: `drf-spectacular` para documentar API
3. **i18n**: `{% trans %}` en strings hardcodeados
4. **CI/CD**: GitHub Actions para tests + deploy
5. **Performance**: `select_related`/`prefetch_related` en vistas pesadas

---

**Fin del documento — Estado: ✅ TODAS LAS MEJORAS IMPLEMENTADAS**  
Al volver: `cat ARQUITECTURA_MEJORAS.md` y verás el estado final.