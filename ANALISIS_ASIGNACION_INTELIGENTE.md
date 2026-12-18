# Análisis — Flujo B "Asignar Ramo al Horario" vs Flujo A "Generador Rápido"

**Fecha:** 2026-12-18
**Estado:** Solo análisis. **No se modificó ningún archivo de código.**
**Commit base:** `6cf1110` (+ 1 cambio sin commitear en `salas_app/views.py`, ver hallazgo H1)

---

## 1. Resumen ejecutivo

De los 3 bugs reportados del flujo manual (modal "Asignar Ramo al Horario"):

| Bug | Estado | Causa raíz |
|---|---|---|
| Resumen muestra lab "Jueves Bloque 1" pero se guarda el Viernes | ❌ **SIGUE ROTO** | Preview y guardado son dos implementaciones distintas, cada una con `random.shuffle` independiente |
| Pedí 1 bloque de reserva de lab y se crearon 7 | ❌ **SIGUE ROTO** | El bloque de creación de reservas está **copiado 7 veces** en `crear_asignacion_inteligente` (views.py:1248–1413) |
| Filas huérfanas si hay error a mitad | ✅ **YA FIXEADO** | `transaction.atomic()` envuelve toda la creación (views.py:1182) |

De las tareas pedidas (extraer función compartida, preview = guardado, validar 0–3, `bulk_create`):

| Tarea | Estado |
|---|---|
| 1. Leer lógica del Generador Rápido | ✅ Hecho (este documento) |
| 2. Extraer a función única reutilizable en `services/` | ❌ No existe (`salas_app/services/` solo tiene `generador_horarios.py`) |
| 3. Preview y guardado usen la misma función | ❌ No (3 lógicas duplicadas coexisten) |
| 4. Validar `reservas_lab_extra` entre 0 y 3 | ⚠️ Parcial: se **clamp** silenciosamente (`max(0, min(3, …))`, views.py:1106), no devuelve error 400 |
| 5. `transaction.atomic()` + `bulk_create` | ⚠️ Atomic: ✅. `bulk_create`: ❌ (sigue `.objects.create()` en loop) |
| 6. Mantener formato JSON de respuesta | ✅ (el formato actual está documentado más abajo para no romperlo) |

---

## 2. Los 3 bugs en detalle

### Bug 1 — Preview ≠ lo guardado ("Jueves Bloque 1" → se guarda Viernes)

**Ruta del preview:** frontend `calcularLabPreview()` (`asignacion_inteligente.js:1014`) → `GET /api/lab-preview/` → `api_lab_preview` (views.py:1627).

**Ruta del guardado:** `POST /asignacion-inteligente/` → `crear_asignacion_inteligente` (views.py:1084) → `_buscar_sala_lab_libre` (views.py:1447) + `_buscar_bloque_lab_libre` (views.py:1556).

**Causa raíz (tres factores combinados):**

1. **Doble randomización independiente.** El preview hace `random.shuffle` de días (views.py:1720/1734) y de salas (views.py:1736). El guardado vuelve a hacer su propio `random.shuffle` de días (views.py:1512/1526) y de salas (views.py:1528). Dos llamadas con los mismos parámetros pueden devolver días/salas distintos **siempre**. El resumen del modal es una "fotografía" de una corrida aleatoria; el guardado es otra corrida distinta.
2. **Implementaciones duplicadas, no compartidas.** `api_lab_preview` tiene su propio loop de búsqueda inline (~150 líneas) en vez de reutilizar `_buscar_sala_lab_libre`/`_buscar_bloque_lab_libre`. Cualquier mejora en uno no llega al otro.
3. **Estado de la BD entre llamadas.** Entre el preview y el click en "Guardar" pueden crearse otras asignaciones (otra pestaña, otro usuario), cambiando el resultado de la búsqueda. Con randomización esto ya pasaba; sin ella, el preview seguiría siendo válido mientras la BD no cambie.

**Nota:** el frontend SÍ envía `profesor_id` al preview (js:1028–1030), así que el filtro de disponibilidad no es la causa. La causa es la randomización + duplicación.

**Además:** `_buscar_sala_lab_libre` devuelve la sala "colgando" el día elegido en un atributo ad-hoc (`sala._dia_lab_elegido`, views.py:1551) que `_buscar_bloque_lab_libre` lee después (views.py:1573). Es frágil: si alguien llama a `_buscar_bloque_lab_libre` sin pasar por `_buscar_sala_lab_libre`, el lab cae en el día de teoría por defecto.

### Bug 2 — "Pedí 1 reserva de lab y se crearon 7" 🔴 (el más grave)

En `crear_asignacion_inteligente`, el bloque comentado

```python
# Bloques extra de reserva de laboratorio (consecutivos, misma sala y mismo día)
if num_reservas > 0:
    ...
```

está **duplicado 7 veces idéntico**, en views.py líneas **1248, 1272, 1296, 1320, 1344, 1368 y 1392**. Cada copia crea `num_reservas` filas:

- Pediste 1 → 7 copias × 1 = **7 filas** (exactamente el bug reportado).
- Pediste 3 → 7 copias × 3 = **21 filas**.

Se introdujo en el commit `a7ff410` ("M", 17-dic) — error de copy-paste al editar la función. Está presente en HEAD actual.

**Efecto secundario:** las 7 copias iteran `BloquesHorarios` siempre desde el mismo índice, así que las reservas creadas se **solanapan** (mismo día, mismos bloques, misma sala repetida 7 veces), ensuciando el horario además de duplicar filas.

### Bug 3 — Filas huérfanas

**Ya resuelto.** Views.py:1182: `with transaction.atomic():` envuelve teoría + lab + reservas. Si `_buscar_sala_lab_libre` o `_buscar_bloque_lab_libre` lanzan excepción (views.py:1221/1227), todo se revierte. El generador rápido también tiene su `transaction.atomic()` (generador_horarios.py:228).

---

## 3. Otros hallazgos

### H1 — `Max` sin importar en HEAD → el flujo manual crashea 🔴

`crear_asignacion_inteligente` usa `Max('nrc')` en views.py:1195, pero en el commit `6cf1110` (HEAD) **la importación no existe** → `NameError: name 'Max' is not defined` en **toda** creación de asignación inteligente.

El working tree tiene el fix de 1 línea (views.py:13, `from django.db.models import Max`) **pero está sin commitear**. Mientras no se commitee, cualquier despliegue/clone del repo tiene el flujo manual roto.

### H2 — NRC: consistente entre flujos ✅

Ambos flujos calculan el NRC como `Max('nrc') + 1` desde la BD, filtrando por hoja y prefijo del curso:
- Manual: views.py:1192–1196
- Generador rápido: generador_horarios.py:445–449

Ojo: el cálculo **no es atómico** (dos creaciones concurrentes pueden pisar el mismo NRC). Para uso admin de una sola persona es aceptable; si se paraleliza, conviene `select_for_update()` o unique constraint parcial.

### H3 — Regla de negocio divergente: reservas solo con curso "reserva" ⚠️

El Generador Rápido **solo** permite `num_reservas > 0` si la asignatura tiene par normal/reserva en la malla (`_get_reserva_pair`, generador_horarios.py:325–334), además de clamp 0–3 (línea 323).

El flujo manual **no** chequea eso: crea reservas para cualquier ramo con lab. Si la regla de negocio es "las reservas de lab solo aplican a ramos con curso reserva", el flujo manual la está violando. **Decisión pendiente** (ver §6).

### H4 — Validación 0–3: clamp silencioso ⚠️

- Manual: views.py:1106 `num_reservas = max(0, min(3, num_reservas))` — trunca sin avisar.
- Servicio: generador_horarios.py:323 — igual.

La tarea pedía "validar que esté entre 0 y 3". El clamp cumple el rango pero no informa al usuario ("pediste 5, guardé 3" sin aviso). Opción: devolver 400 con mensaje explícito.

### H5 — `bulk_create` nunca se usó ❌

Ninguno de los dos flujos usa `bulk_create`; ambos crean con `.objects.create()` en loop. Dentro de `transaction.atomic()` no hay riesgo de huérfanas, pero `bulk_create` es más rápido y hace que la creación sea un solo statement.

### H6 — `grupo_asignacion` ✅

Ambos flujos generan **un** `uuid4()` por sección (teoría + lab + reservas comparten el grupo): views.py:1188 y generador_horarios.py:491. Correcto y consistente.

---

## 4. Arquitectura actual: 3 lógicas de colocación que se solapan

| # | Dónde | Qué hace | Para qué |
|---|---|---|---|
| 1 | `services/generador_horarios.py` (`generar_horarios_masivo`, `_construir_demandas`, `_buscar_slot_labs`, `_asignar_demanda`) | Modelo de **demandas**: arma todas las secciones, busca rachas de bloques con mapa de ocupación, NRC + grupo + transacción | Generador Rápido (flujo A) |
| 2 | `views.py`: `_buscar_sala_lab_libre` + `_buscar_bloque_lab_libre` + loops inline (incluidas las 7 copias de reservas) | Busca sala lab y bloque con shuffle + atributos ad-hoc (`_dia_lab_elegido`) | Guardado del modal manual (flujo B) |
| 3 | `views.py`: `api_lab_preview` (loop inline propio, ~150 líneas) | Réplica parcial de #2 solo para el resumen | Preview del modal manual |

**Consecuencia:** "lo mostrado es exactamente lo guardado" es imposible con esta arquitectura — son tres códigos distintos que azarosamente se parecen.

---

## 5. Solución propuesta (diffs por archivo — NO aplicados)

### Diseño: un planificador único y determinista

Crear `salas_app/services/asignaciones.py` con **una** función que calcula el plan completo de una sección (2 teoría + 1 lab + N reservas) **sin guardar nada**, y otra que persiste un plan:

```python
# salas_app/services/asignaciones.py  (NUEVO)
from dataclasses import dataclass, field
from django.db import transaction

@dataclass
class FilaAsignacion:
    """Fila de AsignacionesClases ya calculada, sin guardar."""
    id_sala: Salas
    id_bloque: BloquesHorarios
    dia_semana: str
    sufijo: str          # "" (teoría) | " (Lab)" | " (Lab Reserva)" | " (Lab Reserva 2)"…
    nrc: int
    grupo_asignacion: UUID
    color_hex: str
    nombre_profesor: str
    id_profesor_asignado: Usuarios | None

@dataclass
class PlanAsignacion:
    filas: list[FilaAsignacion]
    grupo_asignacion: UUID
    nrc: int

def planificar_asignacion(*, hoja, asignatura, malla, rel_nivel,
                          profesor_id, sala_teoria, dia_teoria,
                          bloque_inicio_id, requiere_lab, num_reservas) -> PlanAsignacion:
    """
    Calcula TODA la sección: 2 bloques teoría consecutivos + lab (no adyacente
    a teoría) + reservas consecutivas al lab. DETERMINISTA: sin random.shuffle.
    Orden fijo de días: [días con disponibilidad del profe] → día de teoría → resto,
    cada grupo en orden Lun→Sáb. Salas en orden por nombre_sala.
    Lanza PlanError con mensaje claro si no hay cupo (lab, sala, disponibilidad).
    """

def crear_desde_plan(plan, hoja) -> list[int]:
    """bulk_create dentro de transaction.atomic(). Devuelve los ids creados."""
    with transaction.atomic():
        objs = [AsignacionesClases(...) for f in plan.filas]
        return AsignacionesClases.objects.bulk_create(objs)
```

Puntos clave del diseño:

1. **Determinismo** (elimina el bug 1 de raíz): el orden de exploración es fijo (días con disponibilidad → día teoría → resto; salas por `nombre_sala`). Con la misma BD y mismos parámetros, preview y guardado devuelven **el mismo** lab y las mismas reservas. La aleatoriedad solo se justifica para repartir carga entre secciones distintas del generador masivo, no para que el resumen mienta.
2. **Una sola fuente de verdad** (elimina el bug 2): las reservas se calculan en un único loop `for k in range(1, num_reservas + 1)` dentro del planificador. Las 7 copias de views.py desaparecen.
3. **Preview = guardado** (tarea 3): `api_lab_preview` llama a `planificar_asignacion` y proyecta las filas de lab/reservas a la respuesta JSON. `crear_asignacion_inteligente` llama al mismo y persiste con `crear_desde_plan`.
4. **Validación 0–3** (tarea 4): dentro de `planificar_asignacion`, `num_reservas` fuera de rango lanza `PlanError` (o se clampea, según decisión §6.2).
5. **`bulk_create`** (tarea 5): en `crear_desde_plan`.
6. **Generador Rápido casi intacto** (tarea 6 / "no cambies el generador rápido salvo para que llame a la función compartida"): `generar_horarios_masivo` mantiene su estrategia de rachas/mapa de ocupación (es más eficiente para lotes), pero `_asignar_demanda` delega la **composición de las filas de una sección** (nombres `…(Teoría)/(Lab)/(Lab Reserva k)`, NRC, grupo, color) al helper compartido `componer_filas_seccion(...)` que usa `planificar_asignacion`. Así el formato de nombres/NRC/grupo es idéntico en los dos flujos sin reescribir el motor masivo.

### Diff propuesto por archivo

**A) `salas_app/services/asignaciones.py` — NUEVO (~200 líneas)**

Contenido: `PlanError`, `FilaAsignacion`, `PlanAsignacion`, `planificar_asignacion()` (mueve y determinista la lógica de `_buscar_sala_lab_libre` + `_buscar_bloque_lab_libre` + reservas + NRC + grupo), `componer_filas_seccion()` (helper compartido con el generador masivo), `crear_desde_plan()` (bulk_create + atomic).

**B) `salas_app/views.py`**

```diff
@@ crear_asignacion_inteligente (views.py:1084-1425)
-    # 4-7: validaciones de disponibilidad, sala, celdas libres… (se mantienen)
+    from .services.asignaciones import planificar_asignacion, crear_desde_plan, PlanError
     ...
-    # 7. Crear en transacción atómica  (views.py:1180-1413, ~230 líneas)
-    try:
-        with transaction.atomic():
-            … teoría ×2 …
-            … lab …
-            … "Bloques extra de reserva" ×7 COPIAS …   ← bug 2
-    …
+    try:
+        plan = planificar_asignacion(
+            hoja=hoja, asignatura=asignatura, malla=rel.malla, rel_nivel=rel.nivel,
+            profesor_id=(None if profesor_id == 'sin_asignar' else profesor),
+            sala_teoria=sala_teoria, dia_teoria=dia,
+            bloque_inicio_id=bloque_inicio_id,
+            requiere_lab=requiere_lab, num_reservas=num_reservas,
+        )
+        creadas = crear_desde_plan(plan, hoja)
+        grupo_uuid = plan.grupo_asignacion
     except PlanError as e:
-        return JsonResponse({'status': 'error', 'message': str(e)}, status=409)
+        return JsonResponse({'status': 'error', 'message': str(e)}, status=409)
```

- Se **eliminan** `_buscar_sala_lab_libre` (views.py:1447–1553) y `_buscar_bloque_lab_libre` (views.py:1556–1615) → viven en el servicio.
- La importación `Max` (views.py:13, cambio sin commitear) pasa al servicio; views.py la puede quitar si nada más la usa.
- `_obtener_bloques_consecutivos` y `_color_por_asignatura` se movemos al servicio (los usa el planificador) o se reexportan.

**C) `salas_app/views.py` — `api_lab_preview` (views.py:1627–1779)**

```diff
 def api_lab_preview(request):
-    # ~150 líneas de loop de búsqueda inline con random.shuffle
+    from .services.asignaciones import planificar_asignacion, PlanError
     ...
     try:
-        ...búsqueda propia...
-        return JsonResponse({'status': 'ok', 'preview': {'dia':…, 'bloque_id':…, 'sala':…}})
+        plan = planificar_asignacion(... mismos parámetros ..., requiere_lab=True,
+                                     num_reservas=num_reservas_preview)
+        filas_lab = [f for f in plan.filas if '(Lab' in f.sufijo]
+        return JsonResponse({'status': 'ok', 'preview': {
+            'dia': filas_lab[0].dia_semana,
+            'bloque_id': filas_lab[0].id_bloque.id_bloque,
+            'bloque_etiqueta': filas_lab[0].id_bloque.etiqueta,
+            'sala': filas_lab[0].id_sala.nombre_sala,
+            'reservas': len(filas_lab) - 1,          # extra, aditivo
+        }})
     except PlanError:
-        return JsonResponse({'status': 'ok', 'preview': None, 'message': 'Sin disponibilidad…'})
+        return JsonResponse({'status': 'ok', 'preview': None, 'message': 'Sin disponibilidad…'})
```

El JSON actual se conserva (claves `dia`, `bloque_id`, `bloque_etiqueta`, `sala`, `caso` → `caso` se puede mantener calculándolo o quitar; el frontend solo usa `dia`, `bloque_etiqueta` y `sala`, js:1040–1043). `reservas` es aditivo y el JS actual lo ignora.

**D) `salas_app/services/generador_horarios.py` — cambio mínimo**

```diff
 def _asignar_demanda(demanda, hoja, dias, bloques_ordenados, salas_teoria,
                      salas_lab_fisica, ocupacion, salida, teoria_bloques_usados):
-    # nombres/etiquetas "(Teoría)", "(Lab)", "(Lab Reserva k)", NRC, grupo inline
+    from .asignaciones import componer_filas_seccion
     ...
+    # componer_filas_seccion genera las mismas filas con el mismo formato
     ...
```

Solo para que el **formato** de `nombre_curso`, NRC y `grupo_asignacion` sea idéntico en ambos flujos (la estrategia de búsqueda masiva por rachas no cambia).

**E) `salas_app/static/js/asignacion_inteligente.js` — sin cambios obligatorios**

El formato de respuesta se mantiene. Opcional (recomendado, 2 líneas): mostrar la cantidad de reservas en el resumen ("Lab: Jueves B3 + 2 reservas") usando el campo nuevo `preview.reservas`.

### Formatos JSON a preservar (tarea 6)

```python
# POST /asignacion-inteligente/  (éxito)
{'status': 'ok', 'message': '✅ Asignación creada: N bloques',
 'creadas': [ids...], 'grupo_asignacion': '<uuid>'}

# GET /api/lab-preview/  (éxito)
{'status': 'ok', 'preview': {'dia': str, 'bloque_id': int,
 'bloque_etiqueta': str, 'sala': str, 'caso': 'A'|'B'|'C'}}
# GET /api/lab-preview/  (sin cupo)
{'status': 'ok', 'preview': None, 'message': str}
# errores: {'status': 'error', 'message': str}  (400/404/409)
```

---

## 6. Decisiones pendientes (necesito que decidas)

1. **Determinismo vs aleatoriedad:** ¿Apruebas eliminar el `random.shuffle` del flujo manual para que preview = guardado siempre? (Recomendado: sí. El shuffle es la causa del bug 1 y no aporta nada al usuario.)
2. **`num_reservas` fuera de rango:** ¿clamp silencioso (comportamiento actual) o error 400 explícito ("máximo 3 reservas")?
3. **Regla del curso reserva (H3):** ¿El flujo manual también debería exigir que la asignatura tenga par normal/reserva para permitir reservas de lab, como el Generador Rápido? ¿O la regla del generador masivo es la que está de más?
4. **H1 (import `Max` sin commitear):** el fix ya está en el working tree. ¿Lo commiteo junto con el refactor, o prefieres commitearlo solo primero? (Mientras no se commitee, HEAD tiene el flujo manual caído con `NameError`.)
5. **NRC concurrente (H2):** ¿me preocupo por el race condition (constraint/`select_for_update`) o lo dejamos como está por ser uso unipersonal?

---

## 7. Archivos y líneas citadas (índice rápido)

| Archivo | Líneas | Qué hay |
|---|---|---|
| `salas_app/views.py` | 13 | `from django.db.models import Max` (sin commitear) |
| `salas_app/views.py` | 1084–1425 | `crear_asignacion_inteligente` (guardado flujo manual) |
| `salas_app/views.py` | 1103–1106 | parse + clamp `num_reservas` 0–3 |
| `salas_app/views.py` | 1182 | `transaction.atomic()` (fix bug 3) |
| `salas_app/views.py` | 1190–1196 | NRC secuencial vía `Max('nrc')` |
| `salas_app/views.py` | 1248, 1272, 1296, 1320, 1344, 1368, 1392 | **7 copias** del bloque de reservas (bug 2) |
| `salas_app/views.py` | 1415–1420 | JSON de respuesta del guardado |
| `salas_app/views.py` | 1447–1553 | `_buscar_sala_lab_libre` (shuffles en 1512, 1526, 1528) |
| `salas_app/views.py` | 1556–1615 | `_buscar_bloque_lab_libre` (`_dia_lab_elegido` ad-hoc) |
| `salas_app/views.py` | 1627–1779 | `api_lab_preview` (loop inline, shuffles en 1720, 1734, 1736) |
| `salas_app/static/js/asignacion_inteligente.js` | 1014–1063 | `calcularLabPreview` (envía `profesor_id`, 1028–1030) |
| `salas_app/services/generador_horarios.py` | 165 | `generar_horarios_masivo` (flujo A) |
| `salas_app/services/generador_horarios.py` | 228 | `transaction.atomic()` del generador |
| `salas_app/services/generador_horarios.py` | 296–385 | `_construir_demandas` (clamp 0–3 en 323; regla par reserva 325–334) |
| `salas_app/services/generador_horarios.py` | 388–424 | `_buscar_slot_labs` (rachas consecutivas) |
| `salas_app/services/generador_horarios.py` | 425–530 | `_asignar_demanda` (NRC 445–449, grupo 491) |