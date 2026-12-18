# Comparación: Generador Rápido (Flujo A) vs Asignación Manual (Flujo B)

Análisis estático (solo lectura). Todas las referencias son `archivo:línea` del código actual en `main`.
Ningún archivo de código fue modificado para producir este documento.

- **Flujo A**: `salas_app/services/generador_horarios.py` (Generador Rápido masivo)
- **Flujo B**: `salas_app/views.py` (`crear_asignacion_inteligente`, `api_lab_preview`,
  `_buscar_sala_lab_libre`, `_buscar_bloque_lab_libre`) + `salas_app/static/js/asignacion_inteligente.js`

---

## 1. Flujo A, paso a paso

### 1.1 Entrada y demandas

`generar_horarios_masivo(malla_id, semestre_id, items_config, nivel, hoja_semestre)`
(`generador_horarios.py:165`) recibe una config de formulario y:

1. Valida el año académico (`generador_horarios.py:190-192`).
2. Construye la lista de **demandas** con `_construir_demandas(items_config, malla_principal_id)`
   (`generador_horarios.py:195`, definida en `:296`). Cada demanda es **una sección completa**:
   `2 bloques de teoría + 1 lab (opcional) + N reservas`.

### 1.2 Regla del curso reserva y validación 0–3 (dentro de `_construir_demandas`)

El número de reservas se limita a 0–3 **y además** solo aplica si la asignatura *tiene* un par
normal/reserva detectado por sufijos `(R)`, `(RESERVA)`, ` RESERVA` (vía `_get_reserva_pair`,
`generador_horarios.py:112-157`):

```python
# generador_horarios.py:319-334
try:
    pedido = int(item.get('num_reservas', 0))
except (TypeError, ValueError):
    pedido = 0
pedido = max(0, min(3, pedido))
...
if requiere_lab:
    rel = MallaAsignaturaSemestre.objects.filter(...)
    if rel:
        tiene_reserva = _get_reserva_pair(...) is not None
num_reservas = pedido if (requiere_lab and tiene_reserva) else 0
```

También valida el reparto Match: la suma no puede superar el total y la malla principal debe
conservar al menos 1 sección (`generador_horarios.py:344-362`).

### 1.3 Orden de días y bloques, salas

`generar_horarios_masivo:209-217`:

```python
dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
salas_teoria = list(Salas.objects.exclude(tipo_sala__iexact='Laboratorio'))
salas_lab_fisica = list(Salas.objects.filter(tipo_sala__iexact='Laboratorio'))
```

- Salas de teoría: **todas menos** tipo Laboratorio; salas de lab: **solo** tipo Laboratorio.
- Las demandas de cada malla se ordenan por dificultad: primero las que llevan lab, luego las de
  más bloques (`generador_horarios.py:261-264`).
- La **aleatoriedad** vive en `_asignar_demanda`: se barajan días, salas de teoría y salas de lab
  *por cada intento de asignación* (`generador_horarios.py:456-461`):

```python
dias_shuffled = dias[:]; random.shuffle(dias_shuffled)
salas_t_shuffled = salas_teoria[:]; random.shuffle(salas_t_shuffled)
salas_lab_shuffled = salas_lab_fisica[:]; random.shuffle(salas_lab_shuffled)
```

### 1.4 Mapa de ocupación

Antes de procesar una hoja, se carga **una sola vez** un set en memoria con lo ya ocupado, y se
va actualizando con cada fila creada (`generador_horarios.py:249-254` y `:502`, `:522`):

```python
ocupacion = set()
existentes = AsignacionesClases.objects.filter(hoja=hoja).values_list(
    'dia_semana', 'id_bloque_id', 'id_sala_id')
for dia, bloque_id, sala_id in existentes:
    ocupacion.add((dia, bloque_id, sala_id))
```

Todas las comprobaciones de conflicto son pertenencia a este set; no hay queries por candidato.
**No hay chequeo de conflictos de profesor**, porque el Flujo A siempre asigna
`nombre_profesor="SIN ASIGNAR", id_profesor_asignado=None` (`generador_horarios.py:498`, `:518`).

### 1.5 Colocación de teoría (`_asignar_demanda`, `generador_horarios.py:425-535`)

Bucle doble `for evitar_repetidos in (True, False)` → días barajados → salas barajadas →
índice `i` de bloque (`generador_horarios.py:466-478`). La primera pasada evita repetir el mismo
bloque de teoría entre secciones de la misma asignatura+malla (`teoria_bloques_usados`,
`generador_horarios.py:258`, `:453-454`, `:477`); si no cabe, la segunda pasada relaja esa regla.
Chequea ocupación de los 2 bloques consecutivos `(i, i+1)` **por posición en la lista ordenada por
`hora_inicio`** (`generador_horarios.py:469-476`).

### 1.6 Colocación de lab + reservas: `_buscar_slot_labs` (`generador_horarios.py:388-422`)

Lab y reservas se buscan **juntos, como una racha de `total_labs = 1 + N` bloques consecutivos en
UNA misma sala y UN mismo día** (`generador_horarios.py:442`). Tres fases (`:406-415`):

1. Otro día, bloques **distintos** a los de teoría.
2. Mismo día, racha que **no queda pegada** a la teoría (`prohibidos_mismo_dia = {i-1, i, i+1, i+2}`,
   `:400`) — regla de **no adyacencia teoría/lab en el mismo día**.
3. Otro día, cualquier racha (último recurso).

La racha entera se valida contra `ocupacion` (`:419-421`): o cabe completa o se descarta.

### 1.7 Creación, NRC, grupo, color, nombres

Todo se crea en un único hallazgo (`generador_horarios.py:489-533`):

- **NRC**: `Max('nrc')` de filas con `nombre_curso__startswith=f"{nombre} ({malla.codigo})"` en la
  hoja, +1 (`generador_horarios.py:444-451`).
- **Color**: `_color_por_asignatura(id_asignatura)` determinista (`:490`, `:538-544`).
- **grupo_asignacion**: un `uuid.uuid4()` compartido por todos los bloques de la sección (`:491`).
- **Nombres**: base `"NOMBRE (MALLA)\nNRCx"`; el sufijo `(Teoría)`, `(Lab)`, `(Lab Reserva)` o
  `(Lab Reserva k)` se inserta **antes del salto de línea** (`:497`, `:509-517`):

```python
# generador_horarios.py:509-517 (recorte)
for k, b_lab in enumerate(bloques_lab):
    if k == 0:            sufijo = "(Lab)"
    elif num_reservas == 1: sufijo = "(Lab Reserva)"
    else:                 sufijo = f"(Lab Reserva {k})"
    nuevas.append(AsignacionesClases.objects.create(... nombre_curso=f"...{sufijo}\nNRC{nrc_real}" ...))
```

- **Verificación de integridad**: si la sección no creó exactamente `2 + total_labs` filas, lanza
  `GenerationError` (`generador_horarios.py:524-530`).

### 1.8 Transacción y errores

Un solo `with transaction.atomic():` para **todo el lote** (`generador_horarios.py:228`). El chequeo
`if not exito: raise GenerationError(...)` está **dentro** del bucle (`:281-286`), así que si
cualquier curso no cabe, el `atomic` hace rollback total: nunca quedan secciones a medias
(`:291-293`). Cada fila usa `objects.create` individual (no hay `bulk_create` en el archivo —
verificado con grep).

---

## 2. Flujo B, paso a paso

### 2.a Preview (`api_lab_preview`, views.py:1627-1779)

GET `/api/lab-preview/` con `hoja_id, dia, bloque_inicio_id, anio_id, profesor_id?`.

1. Carga la hoja y los 2 bloques de teoría consecutivos (`views.py:1652-1661`).
2. Bloques prohibidos: **aritmética sobre `id_bloque`** (no sobre posición en la lista)
   (`views.py:1665-1668`):
   ```python
   indices_prohibidos_teoria = {
       bloques_teoria[0].id_bloque - 1, bloques_teoria[0].id_bloque,
       bloques_teoria[1].id_bloque, bloques_teoria[1].id_bloque + 1
   }
   ```
3. Salas lab: solo `tipo_sala__iexact='Laboratorio'` (`views.py:1672`).
4. Si hay profesor: carga su `DisponibilidadDocente` (año) y sus conflictos
   (`AsignacionesClases` del profesor en la hoja) (`views.py:1677-1697`).
5. **Orden de días**: días con disponibilidad del profesor (barajados) → día de teoría → resto;
   sin profesor, barajado completo (`views.py:1704-1734`).
6. `random.shuffle(dias...)` en `:1720`/`:1734` y `random.shuffle(salas_lab)` en `views.py:1736`.
7. Triple bucle sala→día→bloque con `.exists()` por celda, saltando celdas ocupadas y validando
   disponibilidad/conflictos del profesor (`views.py:1738-1758`); devuelve el **primer** hallazgo
   `{dia, bloque_id, bloque_etiqueta, sala, caso}` (`views.py:1768-1777`).

**Importante**: el preview busca **solo 1 bloque de lab**. No recibe ni considera `num_reservas`,
ni la sala de teoría, ni el `grupo` que se va a crear. No guarda ningún estado reutilizable.

### 2.b Guardado (`crear_asignacion_inteligente`, views.py:1084-1425)

POST `/asignacion-inteligente/`:

1. Parsea y valida parámetros; `num_reservas` se clampea 0–3 (`views.py:1097-1111`):
   ```python
   num_reservas = max(0, min(3, num_reservas))
   ```
   **No** se verifica que la asignatura tenga par reserva (eso solo lo hace el frontend para
   *mostrar* el campo: `asignacion_inteligente.js:550-566` con `tiene_reserva` de
   `views.py:1063`).
2. Valida malla obligatoria y que la asignatura pertenezca a malla+nivel (`views.py:1117-1132`).
3. **Disponibilidad del profesor para teoría**: existe en `DisponibilidadDocente` en **ambos**
   bloques (`views.py:1146-1157`). **No** se comparan sus asignaciones existentes del día/bloque
   de teoría contra `AsignacionesClases` (el conflicto de profesor solo se chequea en la búsqueda
   del lab); a nivel BD lo frena `unique_together` (`models.py:119`) lanzando `IntegrityError`.
4. Sala de teoría: **cualquier tipo**, incluida Laboratorio (`views.py:1165-1166`;
   `/api/salas-teoria/` devuelve todas, `views.py:1958-1971`). Chequeo de celdas libres con
   `.exists()` (`views.py:1173-1178`).
5. `with transaction.atomic():` por request (`views.py:1182`). NRC = `Max + 1` con la misma
   fórmula que A (`views.py:1190-1196`). Color y `grupo_asignacion=uuid4` (`views.py:1184-1188`).
6. Crea 2 filas de teoría con `objects.create`, nombre
   `f"{nombre} ({malla}) (Teoría)\nNRC{nrc_real}"` (`views.py:1199-1212`).
7. Si `requiere_lab`: llama a `_buscar_sala_lab_libre` (`views.py:1218`) y luego
   `_buscar_bloque_lab_libre` (`views.py:1224`); el día se transmite de una función a otra vía el
   atributo ad-hoc `sala._dia_lab_elegido` (`views.py:1551`, leído en `:1231` y `:1573`). Crea 1
   fila `(Lab)` (`views.py:1233-1245`).
8. **Reservas**: bloque `for k in range(1, num_reservas + 1)` que crea bloques consecutivos
   `idx_lab + k` en la misma sala y día **sin ningún chequeo de ocupación** (`views.py:1252-1255`),
   pero ese bloque de código está **duplicado 7 veces** (ver §4).
9. Respuesta JSON con `len(creadas)`; en error, `except Exception` → 500 con `traceback` incluido
   en la respuesta (`views.py:1415-1425`).

### 2.c Frontend (`asignacion_inteligente.js`)

- `calcularLabPreview()` (`:1014-1063`) arma la URL del preview
  (`:1027-1029`) y pinta el resumen "Lab: \<día\> - \<bloque\> (Auto)" (`:1039-1044`). Se invoca al
  abrir el modal / togglear lab (`actualizarResumenBloques`, `:991`) y al cambiar profesor
  (`onProfesorChange`, `:847-849`). **El resultado solo se muestra; nunca se envía al guardar.**
- `handleSubmit()` (`:1081-1135`) arma `FormData` con `hoja_id, bloque_inicio_id, dia,
  asignatura_id, profesor_id, sala_id, requiere_lab, num_reservas, malla_id` (`:1090-1100`) y hace
  POST a `/asignacion-inteligente/` (`:1103-1107`). El `dia` enviado es el **día de teoría** de la
  celda clicada (`:1094`); no hay campo para el día/bloque/sala del lab.
- El input `ai_num_reservas` existe en el modal
  (`templates/salas_app/partials/_modal_asignacion_inteligente.html:177`) y se oculta/resetea a 0
  si no aplica (`js:550-566`).

---

## 3. Tabla comparativa regla por regla

| Regla | Flujo A | Flujo B | ¿Coinciden? | Qué hay que copiar |
|---|---|---|---|---|
| **Aleatoriedad** | Shuffle días/salas por intento, dentro de la MISMA llamada que crea las filas (`generador:456-461`) | Shuffle en cada función de búsqueda; preview y guardado son llamadas **independientes** (`views.py:1512,1526,1528` vs `:1720,1734,1736`) | ❌ | Que la búsqueda y la creación sean **una sola** operación (ver §4, bug 1) |
| **Orden de días** | Barajado completo (`generador:456-457`) | Prioridad profesor: días con dispo → día teoría → resto (`views.py:1704-1730`, `:1496-1522`) | ❌ (B es más rico) | Nada de A; la prioridad por disponibilidad de B es válida y no existe en A |
| **Orden de salas** | Barajado (`generador:458-461`) | Barajado (`views.py:1528`, `:1736`) | ✔️ | Nada |
| **Adyacencia teoría/lab** | Por **posición** en lista ordenada por `hora_inicio`: `{i-1,i,i+1,i+2}` prohibidos mismo día (`generador:400`) | Por **aritmética de `id_bloque` ±1** (`views.py:1466-1469`, `:1566-1569`, `:1665-1668`) | ⚠️ Equivalente *solo si* los `id_bloque` son consecutivos en orden horario (no confirmable desde el código) | Copiar la lógica posicional de A (más robusta) o confirmar los IDs en BD |
| **Reservas: cantidad** | Un único bucle `k in 1..num_reservas` vía racha `total_labs=1+N` (`generador:442`, `:506-522`) | El mismo bucle **duplicado 7 veces** (`views.py:1247-1413`) | ❌ | Estructura única de A |
| **Reservas: consecutividad** | La racha completa se busca y valida de una vez (`generador:388-422`) | Se crea `idx_lab + k` sin verificar que estén libres (`views.py:1252-1255`) | ❌ | Validar la racha contra ocupación antes de crear (A: `:419-421`) |
| **Reservas: misma sala y día** | Sí, por construcción (`generador:388-395`) | Sí (`views.py:1258-1260`) | ✔️ | Nada |
| **Regla del curso reserva** | `num_reservas` solo aplica si `requiere_lab` y `_get_reserva_pair(...) is not None` (`generador:325-334`) | Solo en frontend (mostrar/ocultar campo, `js:550-566` + `views.py:1063`); el backend acepta cualquier `num_reservas` (`views.py:1102-1106`) | ❌ | Copiar el guard del backend de A |
| **Validación 0–3** | `max(0, min(3, pedido))` (`generador:323`) | `max(0, min(3, num_reservas))` (`views.py:1106`) | ✔️ | Nada |
| **Disponibilidad del profesor** | No existe: siempre "SIN ASIGNAR"/None (`generador:498,518`) | Teoría: `DisponibilidadDocente` en ambos bloques (`views.py:1146-1157`); lab: dispo + conflictos (`views.py:1544-1548`, `:1604-1609`) | ❌ (solo B) | Nada que copiar de A; en A no hay regla que importar |
| **Choques de sala** | Set `ocupacion` en memoria, actualizado al crear (`generador:249-254`, `:502`) | `.exists()` por candidato contra BD (`views.py:1174-1178`, `:1538-1541`); reservas **sin chequeo** (`views.py:1252-1269`) | ⚠️ Parcial | El set de ocupación de A (y extenderlo a las reservas) |
| **Choques de profesor** | No aplica (null) | Solo en búsqueda de lab (`views.py:1487-1491`, `:1547`); teoría solo vía `unique_together` en BD (`models.py:119`) → `IntegrityError` 500 | ⚠️ Parcial | Chequeo explícito también para teoría (no hay nada en A que copiar) |
| **NRC** | `Max(nrc)` con prefijo `nombre (malla)` en la hoja, +1 (`generador:444-451`) | Idéntico (`views.py:1190-1196`) | ✔️ | Nada |
| **grupo_asignacion** | `uuid4` compartido por la sección (`generador:491`) | `uuid4` compartido (`views.py:1188`) | ✔️ | Nada |
| **bulk_create vs create** | `objects.create` por fila (no hay `bulk_create` en `generador_horarios.py`) | `objects.create` por fila (no hay `bulk_create` en `views.py`) | ✔️ (ninguno usa bulk) | Nada — ambos son `create` |
| **Transacción** | Un `atomic()` para todo el lote; `GenerationError` dentro del bucle → rollback total (`generador:228`, `:281-293`) | `atomic()` por request (`views.py:1182`); errores como `Exception` genérica → 500 **con traceback en la respuesta** (`views.py:1422-1425`) | ⚠️ | Patrón de error de A: excepción de dominio + mensaje limpio, sin traceback |
| **Formato de nombres** | Sufijo insertado antes de `\n`: `"NOMBRE (MALLA) (Teoría)\nNRCx"` (`generador:497`, `:517`) | `f"... (Teoría)\nNRC{x}"` directo (`views.py:1204`, `:1237`, `:1261`) | ✔️ (resultado equivalente) | Nada |
| **Colores** | `_color_por_asignatura` (`generador:538-544`) | Copia duplicada idéntica (`views.py:1618-1624`) | ✔️ (código duplicado) | Importar la de A en vez de duplicar |

---

## 4. Diferencias que explican cada bug

### Bug 1 — El resumen muestra lab "Jueves" y se guarda "Viernes"

**Causa exacta**: el día del lab se decide en **dos búsquedas aleatorias independientes**.

1. Al abrir el modal (o al cambiar profesor), el JS llama a `api_lab_preview`
   (`js:1027-1035`). Esa vista baraja días y salas (`views.py:1720`, `:1733-1734`, `:1736`) y
   devuelve el día que *le tocó* en ese sorteo (p. ej. Jueves).
2. Al guardar, `crear_asignacion_inteligente` **no recibe ni reutiliza** ese resultado: llama de
   nuevo a `_buscar_sala_lab_libre` (`views.py:1218`), que vuelve a barajar
   (`views.py:1512` o `:1526`, y `:1528`) y devuelve el primer hallazgo de **otro** sorteo
   (p. ej. Viernes).

El `FormData` del guardado solo envía `dia` = día de teoría (`js:1092-1100`); no hay campo para el
día del lab del preview. Por tanto, cualquier par (preview ≠ guardado) es posible por diseño.

**Qué parte del Flujo A lo evita**: en A no hay preview porque no hay divergencia posible — la
búsqueda y la creación son la misma operación: `_buscar_slot_labs` elige racha+sala+día dentro de
`_asignar_demanda` y las filas se crean con ese mismo resultado (`generador:480-487` →
`:506-522`). Copiar ese principio al B significa: **una sola búsqueda, usada para crear** (o bien,
que el preview devuelva el resultado y el guardado lo reciba y use, en vez de re-buscar).

Nota adicional: ni el preview ni la búsqueda del guardado consideran `num_reservas`; el preview
siempre muestra un solo bloque de lab aunque pidas 3 reservas.

### Bug 2 — Pido 1 reserva y se crean 7

**Causa exacta**: en `crear_asignacion_inteligente` el bloque

```python
if num_reservas > 0:
    ...
    for k in range(1, num_reservas + 1):
        ... AsignacionesClases.objects.create(...)
```

está **copiado 7 veces seguidas**, en `views.py:1247-1269`, `:1271-1293`, `:1295-1317`,
`:1319-1341`, `:1343-1365`, `:1367-1389` y `:1391-1413`. Cada copia itera `k in 1..num_reservas`
y crea una fila. Con `num_reservas=1` se ejecuta 7 veces → **7 filas** `(Lab Reserva 1)`
(mismo nombre, misma sala, mismo día, mismo bloque — columnas idénticas).

**Qué parte del Flujo A lo evita**: A tiene un único bucle sobre la racha
`total_labs = 1 + num_reservas` (`generador:442`, `:506-522`) y además una verificación de
integridad que habría detectado el exceso/defecto (`generador:524-530`). La corrección mínima es
dejar **una** copia del bloque; la corrección "del Flujos A" es crear lab+reservas como una racha
única validada contra ocupación.

---

## 5. Código del Flujo A reutilizable

### Llamable tal cual desde el Flujo B

| Función | Firma actual | Parámetros que necesita | Notas |
|---|---|---|---|
| `_buscar_slot_labs` (`generador:388`) | `_buscar_slot_labs(dia, i, dias_shuffled, bloques_ordenados, salas_lab, ocupacion, total_labs)` | `dia`/`i` = posición de teoría en la lista; `dias_shuffled` (lista de nombres); `bloques_ordenados` (QS ordenada por `hora_inicio`); `salas_lab` (lista de `Salas`); `ocupacion` (set de `(dia, bloque_id, sala_id)`); `total_labs = 1 + N` | **La joya para el Flujo B**: devuelve `([bloques], sala, dia)` o `None`. Independiente del modo masivo. Ojo: `i` es **posición**, no `id_bloque`, y trabaja con `dias_shuffled`/`bloques_ordenados` completos, no con los "prohibidos por id" que usa B |
| `_get_reserva_pair` (`generador:112`) | `_get_reserva_pair(malla_id, nivel, asignatura_id)` | IDs simples | Ya se importa en `views.py:1026`; sirve para el guard de backend del bug "regla del curso reserva" |
| `_color_por_asignatura` (`generador:538`) | `_color_por_asignatura(asignatura_id)` | ID | Ya duplicada en `views.py:1618`; B puede importar la de A y borrar su copia |
| `GenerationError` (`generador:160`) | clase de excepción | — | Para reemplazar `raise Exception(...)` en `views.py:1221-1228` y el handler genérico `:1422` |
| `_normalize_nombre` (`generador:38`) | `_normalize_nombre(nombre)` | string | Solo si B necesita normalizar (hoy no lo hace) |

### Acopladas al modo masivo (requieren adaptación)

| Función | Por qué | Adaptación necesaria |
|---|---|---|
| `generar_horarios_masivo` (`generador:165`) | Asume `items_config` (N cursos, match, distribución entre mallas), crea/obtiene `HojaSemestre` y procesa varias mallas en un `atomic` | No es invocable para 1 asignatura sin construir una config sintética; mejor extraer el núcleo |
| `_asignar_demanda` (`generador:425`) | Depende del dict `demanda` (curso_num, es_reserva…), de `teoria_bloques_usados`, del set `ocupacion` y de crear teoría+lab juntos | El bucle de teoría (día/sala del usuario) ya no aplica en B; la parte de lab (`:480-487`, `:506-530`) sí: extraer a helper `crear_seccion_lab(...)` |
| `_construir_demandas` (`generador:296`) | Lógica de Match/reparto entre mallas | No aplica al Flujo B (1 asignatura, malla fija) |
| `_build_reserva_pairs` / caché (`generador:55`, `:52`) | Se usa a través de `_get_reserva_pair` | Ninguna; se usa indirecta |

---

## 6. Plan de copia propuesto (sin implementar)

Ordenado de menor a mayor riesgo. Cada paso es pequeño e independently testeable.

| # | Paso | Archivo / función | Riesgo | Cómo probarlo |
|---|---|---|---|---|
| 1 | **Eliminar 6 de las 7 copias** del bloque de reservas, dejando una | `views.py` `crear_asignacion_inteligente` (borrar `:1271-1413`, conservar `:1247-1269`) | Muy bajo | Modal → lab ON → num_reservas=1 → guardar → verificar exactamente 2 filas nuevas `(Lab)` + `(Lab Reserva)` con el mismo `grupo_asignacion`; mensaje "✅ Asignación creada: 4 bloques" |
| 2 | **Unificar preview y guardado**: opción mínima — que `api_lab_preview` y `_buscar_sala_lab_libre` compartan **una** función que devuelva `(dia, bloque, sala)` y que `crear_asignacion_inteligente` reciba `lab_dia/lab_bloque/lab_sala` del preview (el JS ya los tiene en `data.preview`, `js:1768-1777` → guardarlos en `estado` y enviarlos en el FormData) | `views.py` (`api_lab_preview`, `_buscar_sala_lab_libre`, `crear_asignacion_inteligente`) + `js` (`calcularLabPreview`, `handleSubmit`) | Medio (toca contrato JS↔PY) | Abrir modal con lab ON → anotar día del resumen → guardar → la fila `(Lab)` debe quedar en ese día/bloque/sala. Re-probar 10 veces seguidas (antes divergía por sorteo) |
| 3 | **Reemplazar la creación de reservas por la racha validada de A**: usar `_buscar_slot_labs` (o replicar su validación) para lab+reservas como bloque único de `1+N` consecutivos libres, en vez de `idx_lab + k` sin chequeo (`views.py:1252-1255`) | `views.py` `crear_asignacion_inteligente` | Medio (cambia el algoritmo de colocación de B; hay que decidir si se mantiene la prioridad por disponibilidad del profesor de B) | Pedir 3 reservas con la sala de lab casi llena → debe fallar limpiamente (no crear) en vez de pisar celdas ocupadas; con espacio libre → 4 bloques consecutivos |
| 4 | **Guard de backend para la regla del curso reserva**: `num_reservas = pedido if (requiere_lab and _get_reserva_pair(...)) else 0`, copiando `generador:318-334` | `views.py` `crear_asignacion_inteligente` (tras `:1132`) | Bajo | POST manual con `num_reservas=2` para asignatura sin par reserva → se guardan 0 reservas (hoy se guardarían 2×7) |
| 5 | **Errores de dominio en vez de `Exception` genérica**: usar `GenerationError` y responder `{status:'error', message}` sin `traceback` (hoy `views.py:1422-1425` filtra el stack al cliente) | `views.py` `crear_asignacion_inteligente` | Bajo | Forzar "no hay sala de lab" → respuesta 4xx/500 con mensaje legible y sin traceback |
| 6 | **Adyacencia posicional**: cambiar `{id_bloque ± 1}` (`views.py:1466-1469`, `:1566-1569`, `:1665-1668`) por posición en `BloquesHorarios` ordenada por `hora_inicio`, como `generador:400` | `views.py` (`_buscar_sala_lab_libre`, `_buscar_bloque_lab_libre`, `api_lab_preview`) | Medio (si los IDs ya son posicionales, es cosmético; si no, corrige un bug latente) | Ver §7 primero. Luego: teoría en bloque X → lab nunca en X-1..X+2 el mismo día |
| 7 | **Dedup de `_color_por_asignatura`**: importar la de `generador_horarios` y borrar la copia de `views.py:1618-1624` | `views.py` | Muy bajo | Mismo color que antes para una asignatura dada |

Orden sugerido: 1 → 4 → 5 → 2 → 3 → 6 → 7. (Los pasos 1, 4, 5 son correcciones puras; 2 y 3 son el
cambio estructural que alinea B con A.)

---

## 7. Riesgos y dudas (no confirmado / decisión de negocio)

1. **¿Los `id_bloque` son consecutivos y en orden horario?** La lógica de adyacencia de B
   (`views.py:1466-1469`) asume que `id_bloque - 1` es el bloque anterior en el tiempo. `BloquesHorarios`
   usa `AutoField` (`models.py:39`), pero el orden real depende de los datos de la BD, que no pude
   inspeccionar desde el código. **Verificar en PostgreSQL** antes del paso 6 del plan.
2. **El preview no conoce `num_reservas`**: siempre muestra 1 bloque de lab
   (`api_lab_preview` no recibe el parámetro, `views.py:1636-1640`). Si se copian las rachas de A
   (paso 3), el preview debería pedir la racha completa. Decidir si el resumen del modal debe
   mostrar "Lab + 3 reservas".
3. **Conflicto de profesor en teoría**: B solo valida `DisponibilidadDocente`; si el profesor ya
   tiene una clase en ese día/bloque, el `unique_together` (`models.py:119`) dispara
   `IntegrityError` → 500 con traceback. No es un bug nuevo del comparativo, pero conviene
   convertirlo en validación explícita (no hay nada en A que copiar: A no maneja profesores).
4. **La prioridad de días por disponibilidad del profesor (B) no existe en A**. Al copiar
   `_buscar_slot_labs` hay que decidir si se conserva ese orden (recomendable) o se usa el barajado
   puro de A. Es decisión de negocio tuya.
5. **Sala de teoría de cualquier tipo en B** (`views.py:1165-1166`) vs **exclusión de laboratorios
   en A** (`generador:216`). B lo documenta como decisión deliberada ("si el admin lo decide");
   confirmar que sigue siendo así.
6. **Divergencia residual tras el paso 2**: si el usuario no abre nunca el preview (p. ej. lab ON
   antes de que cargue `anioId`), el guardado igual debe buscar; asegurar que la búsqueda única
   (paso 2/3) sirva también para la creación directa sin preview previo.
7. **Los 7 bloques duplicados de reservas**: no pude confirmar en git (sin consultar historial por
   instrucción) si provienen de una fusión o pegado manual; el commit `f0d4cd5` menciona
   "Backup before fixing Problems 1 and 2", lo que sugiere que este código ya tocó esa zona.
   No afecta el análisis, pero sí la estrategia de merge si hay ramas abiertas.
8. **`_buscar_sala_lab_libre` devuelve la sala, no el hallazgo** y comunica el día por un atributo
   ad-hoc (`sala._dia_lab_elegido`, `views.py:1551` → `:1231`, `:1573`). Funciona pero es frágil;
   al refactorizar conviene devolver la terna `(dia, bloque, sala)` completa, como hace
   `_buscar_slot_labs` en A (`generador:421`).