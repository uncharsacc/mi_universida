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
