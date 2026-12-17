"""
Generador Rápido de Horarios - Algoritmo masivo para Administrador
- Crea N cursos por asignatura según configuración
- Match: reparte cursos entre mallas seleccionadas
- Regla: 2 bloques teoría consecutivos + 1 lab opcional (mismo día, no pegado haciendo 3 seguidos)
- Rollback total si algún curso no cabe
- Profesor = "SIN ASIGNAR" (null)
- Reserva: si curso normal requiere lab, auto-agregar su reserva (máx 2 cátedras total: 1 normal + 1 reserva)

CAMBIOS:
- obtener_mallas_con_asignatura: ahora busca primero por codigo_canonico y
  usa el nombre normalizado como respaldo.
- generar_horarios_masivo: el chequeo "if not exito" ahora está DENTRO del bucle
  (antes solo se revisaba la última demanda y el rollback no se activaba).
- _asignar_demanda: dia_lab se inicializa en cada intento (antes podía quedar
  con un valor de un intento anterior).
- _construir_demandas (Match): lo no repartido a otras mallas queda en la malla
  principal, que debe conservar al menos 1 sección.

CAMBIOS (versión actual):
- Día 'Sábado' con tilde (antes 'Sabado': esos bloques no se veían en la tabla).
- Reserva = lab extra PEGADO al lab (misma sala, mismo día, bloque consecutivo); N puede ser 0.
- Verificación de integridad por sección (si queda incompleta, rollback total).
"""
import random
import unicodedata
from collections import defaultdict
from django.db import transaction
from django.db.models import Q
from django.db.models import Max

from salas_app.models import (
    AsignacionesClases, Salas, BloquesHorarios, HojaSemestre,
    Malla, MallaAsignaturaSemestre, Asignatura, AnioAcademico
)


def _normalize_nombre(nombre):
    """Normaliza nombre: quita acentos, pasa a mayúsculas, colapsa espacios"""
    if not nombre:
        return ''
    nfkd = unicodedata.normalize('NFD', nombre)
    no_accents = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
    return ' '.join(no_accents.upper().replace('.', '').split())


# ============================================
# MAPEO DE CURSOS NORMALES -> RESERVA
# Se construye dinámicamente desde la BD al iniciar el módulo
# Clave: (malla_id, semestre, nombre_base_normalizado) -> {normal_id, reserva_id}
# ============================================
_RESERVA_PAIRS_CACHE = None


def _build_reserva_pairs():
    """
    Construye el mapa de pares normal-reserva desde la BD.
    Detecta cursos reserva por sufijos: (R), (RESERVA), RESERVA al final del nombre.
    """
    global _RESERVA_PAIRS_CACHE
    if _RESERVA_PAIRS_CACHE is not None:
        return _RESERVA_PAIRS_CACHE

    pairs = {}  # (malla_id, nivel, nombre_base_normalizado) -> {'normal': id, 'reserva': id}

    # Obtener todas las relaciones malla-asignatura-semestre
    rels = MallaAsignaturaSemestre.objects.select_related('asignatura', 'malla').all()

    for rel in rels:
        nombre = rel.asignatura.nombre.strip()
        nombre_upper = nombre.upper()

        # Detectar si es curso reserva
        es_reserva = False
        nombre_base = nombre

        # Patrones de reserva: (R), (RESERVA), RESERVA al final
        if nombre_upper.endswith('(R)') or nombre_upper.endswith('(RESERVA)') or nombre_upper.endswith(' RESERVA'):
            es_reserva = True
            # Quitar el sufijo para obtener nombre base
            if nombre_upper.endswith('(RESERVA)'):
                # "(RESERVA)" = 9 chars, but usually preceded by space = " (RESERVA)" = 10 chars
                if nombre_upper.endswith(' (RESERVA)'):
                    nombre_base = nombre[:-10].strip()
                else:
                    nombre_base = nombre[:-9].strip()
                nombre_base = nombre_base.rstrip('() ').strip()
            elif nombre_upper.endswith('(R)'):
                if nombre_upper.endswith(' (R)'):
                    nombre_base = nombre[:-4].strip()
                else:
                    nombre_base = nombre[:-3].strip()
                nombre_base = nombre_base.rstrip('() ').strip()
            elif nombre_upper.endswith(' RESERVA'):
                nombre_base = nombre[:-8].strip()  # quitar " RESERVA"

        # Usar normalización con quita-acentos para la key
        key = (rel.malla_id, rel.nivel, _normalize_nombre(nombre_base))

        if key not in pairs:
            pairs[key] = {'normal': None, 'reserva': None}

        if es_reserva:
            pairs[key]['reserva'] = rel.asignatura_id
        else:
            pairs[key]['normal'] = rel.asignatura_id

    _RESERVA_PAIRS_CACHE = pairs
    return pairs


def _get_reserva_pair(malla_id, nivel, asignatura_id):
    """
    Retorna el ID de la reserva si existe para esta asignatura normal,
    o el ID del normal si la asignatura dada es la reserva.
    """
    pairs = _build_reserva_pairs()

    # Buscar la asignatura para obtener su nombre
    try:
        asig = Asignatura.objects.get(pk=asignatura_id)
    except Asignatura.DoesNotExist:
        return None

    nombre = asig.nombre.strip()
    nombre_upper = nombre.upper()

    # Si ya es reserva, buscar su normal
    es_reserva = False
    nombre_base = nombre

    if nombre_upper.endswith('(R)') or nombre_upper.endswith('(RESERVA)') or nombre_upper.endswith(' RESERVA'):
        es_reserva = True
        if nombre_upper.endswith('(RESERVA)'):
            if nombre_upper.endswith(' (RESERVA)'):
                nombre_base = nombre[:-10].strip()
            else:
                nombre_base = nombre[:-9].strip()
            nombre_base = nombre_base.rstrip('() ').strip()
        elif nombre_upper.endswith('(R)'):
            if nombre_upper.endswith(' (R)'):
                nombre_base = nombre[:-4].strip()
            else:
                nombre_base = nombre[:-3].strip()
            nombre_base = nombre_base.rstrip('() ').strip()
        elif nombre_upper.endswith(' RESERVA'):
            nombre_base = nombre[:-8].strip()

    key = (malla_id, nivel, _normalize_nombre(nombre_base))

    if key in pairs:
        if es_reserva:
            return pairs[key]['normal']  # retorna el normal
        else:
            return pairs[key]['reserva']  # retorna la reserva

    return None


class GenerationError(Exception):
    """Excepción cuando no se puede ubicar un curso"""
    pass


def generar_horarios_masivo(malla_id, semestre_id, items_config, nivel=None, hoja_semestre=None):
    """
    items_config = [
        {
            'asignatura_id': 1,
            'total_cursos': 3,
            'lab': True,
            'descripcion': 'Sala con proyector',
            'match': True,
            'distribucion': {  # solo si match=True
                malla_id_1: 1,
                malla_id_2: 1,
                malla_id_3: 1,
            }
        },
        ...
    ]

    nivel: nivel/semestre (1-10) - se usa como fallback si no se da hoja_semestre
    hoja_semestre: 1 o 2 (explícito: 1° Semestre o 2° Semestre)

    Retorna: lista de AsignacionesClases creadas
    """

    # 1. Validar año académico
    anio = AnioAcademico.objects.filter(pk=semestre_id).first()
    if not anio:
        raise GenerationError("Año académico no encontrado")

    # 2. Construir lista completa de "demandas" (cada curso individual a crear)
    demandas = _construir_demandas(items_config, malla_id)

    if not demandas:
        raise GenerationError("No hay cursos para generar (total_cursos = 0 en todos)")

    # 3. Agrupar demandas por malla (cada malla va a su hoja correspondiente)
    demandas_por_malla = {}
    for d in demandas:
        malla_id_key = d['malla'].id_malla
        if malla_id_key not in demandas_por_malla:
            demandas_por_malla[malla_id_key] = []
        demandas_por_malla[malla_id_key].append(d)

    # 4. Preparar datos comunes para algoritmo
    dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))

    # REGLAS ESTRICTAS DE SALAS:
    # - Salas de TEORÍA: TODAS menos tipo "Laboratorio" (piso -1: C-1 Física)
    # - Salas de LAB FÍSICO/QUÍMICA: SOLO tipo "Laboratorio" (exclusivo para cursos con requiere_lab=True)
    # - Laboratorios de computadores: NO los usa el generador masivo (son para informática)
    salas_teoria = list(Salas.objects.exclude(tipo_sala__iexact='Laboratorio'))
    salas_lab_fisica = list(Salas.objects.filter(tipo_sala__iexact='Laboratorio'))  # C-1 en piso -1

    if not salas_teoria:
        raise GenerationError("No hay salas de teoría disponibles")
    if not salas_lab_fisica:
        raise GenerationError("No hay sala de Laboratorio de Física/Química (piso -1, ej: C-1). Cree la sala con tipo_sala='Laboratorio'.")

    # 5. Para cada malla, obtener/crear hoja correcta y procesar sus demandas
    asignaciones_creadas = []

    try:
        with transaction.atomic():
            for malla_id_key, demandas_malla in demandas_por_malla.items():
                # Determinar hoja: usar el nivel directamente como número de semestre
                # Nivel 1 -> "1° Semestre", Nivel 5 -> "5° Semestre", etc.
                if nivel is not None:
                    hoja_nombre = f"{nivel}° Semestre"
                elif hoja_semestre is not None:
                    # Fallback legacy: hoja_semestre 1 o 2
                    hoja_nombre = f"{hoja_semestre}° Semestre"
                else:
                    hoja_nombre = "1° Semestre"  # fallback

                # Obtener o crear hoja para este año (se crea automáticamente si no existe)
                hoja, created = HojaSemestre.objects.get_or_create(
                    anio=anio,
                    nombre=hoja_nombre
                )
                if created:
                    print(f"Hoja creada automaticamente: {hoja_nombre} para {anio.anio}")

                # Cargar ocupación EXISTENTE en esta hoja
                ocupacion = set()
                existentes = AsignacionesClases.objects.filter(hoja=hoja).values_list(
                    'dia_semana', 'id_bloque_id', 'id_sala_id'
                )
                for dia, bloque_id, sala_id in existentes:
                    ocupacion.add((dia, bloque_id, sala_id))

                # Tracking de bloques de teoría usados por (asignatura_id, malla_id)
                # Para distribuir secciones de la misma asignatura en bloques distintos
                teoria_bloques_usados = defaultdict(set)

                # Ordenar demandas de esta malla por dificultad
                demandas_malla.sort(key=lambda d: (
                    0 if d['requiere_lab'] else 1,
                    -d['bloques_teoria'],
                ))

                # Procesar cada demanda de esta malla
                for demanda in demandas_malla:
                    exito = _asignar_demanda(
                        demanda=demanda,
                        hoja=hoja,
                        dias=dias,
                        bloques_ordenados=bloques_ordenados,
                        salas_teoria=salas_teoria,
                        salas_lab_fisica=salas_lab_fisica,
                        ocupacion=ocupacion,
                        salida=asignaciones_creadas,
                        teoria_bloques_usados=teoria_bloques_usados,
                    )
                    # CORREGIDO: el chequeo va DENTRO del bucle, para que el
                    # rollback se active si CUALQUIER curso no cabe.
                    if not exito:
                        raise GenerationError(
                            f"No se pudo ubicar: {demanda['asignatura'].codigo} "
                            f"Curso {demanda['curso_num']} (Malla: {demanda['malla'].codigo}) "
                            f"{'con Lab' if demanda['requiere_lab'] else 'solo Teoría'}"
                        )

            # Si todo OK, commit automático
            return asignaciones_creadas

    except GenerationError:
        # Rollback automático por transaction.atomic()
        raise


def _construir_demandas(items_config, malla_principal_id):
    """
    Convierte la config del formulario en lista plana de secciones a crear.

    MODELO:
    - Sección sin lab    = 2T
    - Sección con lab    = 2T + 1L + N reservas
    - Cada reserva es un lab EXTRA pegado al lab (misma sala, mismo día, bloque consecutivo).
    - N puede ser 0, 1, 2 o 3. Solo aplica si requiere lab Y la asignatura tiene reserva.
    """
    demandas = []
    malla_principal = Malla.objects.get(pk=malla_principal_id)
    malla_principal_int = int(malla_principal_id)

    for item in items_config:
        asignatura = Asignatura.objects.get(pk=item['asignatura_id'])
        total = int(item['total_cursos'])
        requiere_lab = bool(item.get('lab', False))
        descripcion = item.get('descripcion', '')
        match = item.get('match', False)
        distribucion = item.get('distribucion', {})

        # --- Reservas: respetar 0; limitar a 0..3 ---
        try:
            pedido = int(item.get('num_reservas', 0))
        except (TypeError, ValueError):
            pedido = 0
        pedido = max(0, min(3, pedido))

        tiene_reserva = False
        if requiere_lab:
            rel = MallaAsignaturaSemestre.objects.filter(
                malla=malla_principal, asignatura=asignatura
            ).first()
            if rel:
                tiene_reserva = _get_reserva_pair(
                    malla_principal_int, rel.nivel, asignatura.id_asignatura
                ) is not None
        num_reservas = pedido if (requiere_lab and tiene_reserva) else 0

        # --- Reparto entre mallas (Match) ---
        if match and distribucion:
            cursos_por_malla = {}
            for k, v in distribucion.items():
                cursos_por_malla[int(k)] = cursos_por_malla.get(int(k), 0) + int(v)
        else:
            cursos_por_malla = {malla_principal_int: total}

        suma = sum(cursos_por_malla.values())
        if suma > total:
            raise GenerationError(
                f"Distribución inválida para {asignatura.codigo}: "
                f"suma ({suma}) > total ({total})"
            )

        # La malla principal debe conservar al menos 1 sección
        otras = sum(v for k, v in cursos_por_malla.items() if k != malla_principal_int)
        if match and otras > 0 and otras >= total:
            raise GenerationError(
                f"Distribución inválida para {asignatura.codigo}: "
                f"la malla principal debe quedar con al menos 1 sección"
            )

        # Lo no repartido queda en la malla principal
        resto = total - suma
        if resto > 0:
            cursos_por_malla[malla_principal_int] = cursos_por_malla.get(malla_principal_int, 0) + resto

        # --- Una demanda por sección ---
        curso_global = 0
        for malla_id, cant in cursos_por_malla.items():
            if cant <= 0:
                continue
            malla = Malla.objects.get(pk=malla_id)
            for n in range(1, cant + 1):
                curso_global += 1
                demandas.append({
                    'asignatura': asignatura,
                    'malla': malla,
                    'curso_num': curso_global,
                    'curso_malla': n,
                    'requiere_lab': requiere_lab,
                    'num_reservas': num_reservas,
                    'descripcion': descripcion,
                    'bloques_teoria': 2,
                    'bloques_lab': 1 if requiere_lab else 0,
                    'es_reserva': False,
                })

    return demandas


def _buscar_slot_labs(dia, i, dias_shuffled, bloques_ordenados, salas_lab, ocupacion, total_labs):
    """
    Busca una racha de `total_labs` bloques CONSECUTIVOS libres en UNA misma sala de
    laboratorio y en UN mismo día: el primero es el lab y los siguientes son sus reservas.
    Reglas respecto a la teoría (bloques i e i+1 del día `dia`):
    - Otro día: cualquier racha libre (se prefieren bloques distintos a los de teoría).
    - Mismo día: la racha NO puede quedar pegada a la teoría (no 3+ bloques seguidos).
    Retorna ([bloques], sala, dia) o None.
    """
    n = len(bloques_ordenados)
    if total_labs > n:
        return None
    prohibidos_mismo_dia = {i - 1, i, i + 1, i + 2}
    inicios = range(n - total_labs + 1)

    def racha(j):
        return [j + k for k in range(total_labs)]

    fases = [
        # 1) otro día, bloques distintos a los de teoría
        [(d, j) for d in dias_shuffled if d != dia for j in inicios
         if not any(x in (i, i + 1) for x in racha(j))],
        # 2) mismo día, sin quedar pegada a la teoría
        [(dia, j) for j in inicios
         if not any(x in prohibidos_mismo_dia for x in racha(j))],
        # 3) otro día, cualquier racha (último recurso)
        [(d, j) for d in dias_shuffled if d != dia for j in inicios],
    ]
    for fase in fases:
        for d, j in fase:
            for sala in salas_lab:
                if all((d, bloques_ordenados[x].id_bloque, sala.id_sala) not in ocupacion
                       for x in racha(j)):
                    return ([bloques_ordenados[x] for x in racha(j)], sala, d)
    return None


def _asignar_demanda(demanda, hoja, dias, bloques_ordenados, salas_teoria, salas_lab_fisica, ocupacion, salida, teoria_bloques_usados):
    """
    Ubica UNA sección completa: 2T consecutivos + 1L (si requiere) + N reservas.
    - Teoría  -> salas que NO son Laboratorio (misma sala para los 2 bloques)
    - Lab     -> solo salas tipo Laboratorio
    - Reservas-> PEGADAS al lab: misma sala, mismo día y bloques consecutivos
                 (lab, reserva 1, reserva 2, ...)
    Todo comparte grupo_asignacion. Si la sección no queda completa, lanza
    GenerationError (rollback total): nunca quedan secciones a medias.
    """
    import uuid

    asignatura = demanda['asignatura']
    malla = demanda['malla']
    curso_malla = demanda['curso_malla']
    requiere_lab = demanda['requiere_lab']
    num_reservas = demanda.get('num_reservas', 0) if requiere_lab else 0
    total_labs = (1 + num_reservas) if requiere_lab else 0

    prefijo = f"{asignatura.nombre} ({malla.codigo})"
    ultimo_nrc = AsignacionesClases.objects.filter(
        hoja=hoja,
        nombre_curso__startswith=prefijo
    ).aggregate(Max('nrc'))['nrc__max'] or 0
    nrc_real = ultimo_nrc + 1

    nombre_base = f"{asignatura.nombre} ({malla.codigo})\nNRC{nrc_real}"

    teoria_key = (asignatura.id_asignatura, malla.id_malla)
    indices_usados = teoria_bloques_usados[teoria_key]

    dias_shuffled = dias[:]
    random.shuffle(dias_shuffled)
    salas_t_shuffled = salas_teoria[:]
    random.shuffle(salas_t_shuffled)
    salas_lab_shuffled = salas_lab_fisica[:]
    random.shuffle(salas_lab_shuffled)

    n_bloques = len(bloques_ordenados)

    # Primero intenta repartir las secciones en bloques distintos; si no cabe, relaja
    for evitar_repetidos in (True, False):
        for dia in dias_shuffled:
            for sala_t in salas_t_shuffled:
                for i in range(n_bloques - 1):
                    b1 = bloques_ordenados[i]
                    b2 = bloques_ordenados[i + 1]

                    if (dia, b1.id_bloque, sala_t.id_sala) in ocupacion:
                        continue
                    if (dia, b2.id_bloque, sala_t.id_sala) in ocupacion:
                        continue
                    if evitar_repetidos and (i in indices_usados or (i + 1) in indices_usados):
                        continue

                    lab_slot = None
                    if requiere_lab:
                        lab_slot = _buscar_slot_labs(
                            dia, i, dias_shuffled, bloques_ordenados,
                            salas_lab_shuffled, ocupacion, total_labs
                        )
                        if lab_slot is None:
                            continue

                    # ---- Crear la sección completa ----
                    color = _color_por_asignatura(asignatura.id_asignatura)
                    grupo_uuid = uuid.uuid4()
                    nuevas = []

                    for b in (b1, b2):
                        nuevas.append(AsignacionesClases.objects.create(
                            id_sala=sala_t, id_bloque=b, dia_semana=dia,
                            nombre_curso=f"{nombre_base.replace(chr(10), ' (Teoría)' + chr(10), 1)}" if '\n' in nombre_base else f"{nombre_base} (Teoría)",
                            nombre_profesor="SIN ASIGNAR", id_profesor_asignado=None,
                            hoja=hoja, color_hex=color, grupo_asignacion=grupo_uuid,
                            nrc=nrc_real,
                        ))
                        ocupacion.add((dia, b.id_bloque, sala_t.id_sala))
                    indices_usados.add(i)
                    indices_usados.add(i + 1)

                    if requiere_lab:
                        bloques_lab, sala_lab, dia_lab = lab_slot
                        for k, b_lab in enumerate(bloques_lab):
                            if k == 0:
                                sufijo = "(Lab)"
                            elif num_reservas == 1:
                                sufijo = "(Lab Reserva)"
                            else:
                                sufijo = f"(Lab Reserva {k})"
                            nuevas.append(AsignacionesClases.objects.create(
                                id_sala=sala_lab, id_bloque=b_lab, dia_semana=dia_lab,
                                nombre_curso=f"{nombre_base.replace(chr(10), f' {sufijo}' + chr(10), 1)}" if '\n' in nombre_base else f"{nombre_base} {sufijo}",
                                nombre_profesor="SIN ASIGNAR", id_profesor_asignado=None,
                                hoja=hoja, color_hex=color, grupo_asignacion=grupo_uuid,
                                nrc=nrc_real,
                            ))
                            ocupacion.add((dia_lab, b_lab.id_bloque, sala_lab.id_sala))

                    # ---- Verificación de integridad ----
                    esperados = 2 + total_labs
                    if len(nuevas) != esperados:
                        raise GenerationError(
                            f"Sección incompleta: {asignatura.codigo} NRC{curso_malla} "
                            f"({malla.codigo}) creó {len(nuevas)} de {esperados} bloques"
                        )

                    salida.extend(nuevas)
                    return True

    return False


def _color_por_asignatura(asignatura_id):
    """Genera color determinista por ID de asignatura"""
    hash_val = hash(asignatura_id)
    r = (hash_val & 0xFF0000) >> 16
    g = (hash_val & 0x00FF00) >> 8
    b = hash_val & 0x0000FF
    return f'#{r:02x}{g:02x}{b:02x}'


def obtener_mallas_con_asignatura(asignatura_id, nivel, excluir_malla_id=None, mismo_nivel=True):
    """
    Retorna mallas que tienen esta asignatura (para Match).
    1) Primero por codigo_canonico (equivalencia entre mallas).
    2) Además, por nombre normalizado (respaldo para filas sin canónico).
    No usa el ID, porque la misma asignatura tiene IDs distintos en cada malla.

    Args:
        asignatura_id: ID de la asignatura de referencia
        nivel: Nivel/semestre de referencia (se usa si mismo_nivel=True)
        excluir_malla_id: Malla a excluir de los resultados
        mismo_nivel: Si True, busca solo en el mismo nivel. Si False, busca en todos los niveles.
    """
    try:
        asig_ref = Asignatura.objects.get(pk=asignatura_id)
    except Asignatura.DoesNotExist:
        return []

    base_qs = MallaAsignaturaSemestre.objects.filter(
        malla__activo=True
    ).select_related('malla', 'asignatura')

    if mismo_nivel:
        base_qs = base_qs.filter(nivel=nivel)
    if excluir_malla_id:
        base_qs = base_qs.exclude(malla_id=excluir_malla_id)

    mallas_match = []
    mallas_vistas = set()

    def _agregar(malla):
        if malla.id_malla not in mallas_vistas:
            mallas_match.append(malla)
            mallas_vistas.add(malla.id_malla)

    # 1) Por código canónico (consulta directa en BD)
    canon = (getattr(asig_ref, 'codigo_canonico', None) or '').strip()
    if canon:
        for rel in base_qs.filter(asignatura__codigo_canonico=canon).order_by('malla__id_malla'):
            _agregar(rel.malla)

    # 2) Respaldo: por nombre normalizado
    nombre_ref = _normalize_nombre(asig_ref.nombre)
    for rel in base_qs:
        if _normalize_nombre(rel.asignatura.nombre) == nombre_ref:
            _agregar(rel.malla)

    return mallas_match


def obtener_asignaturas_malla_semestre(malla_id, nivel):
    """
    Retorna asignaturas de una malla en un nivel/semestre específico.
    """
    rels = MallaAsignaturaSemestre.objects.filter(
        malla_id=malla_id,
        nivel=nivel
    ).select_related('asignatura').order_by('asignatura__codigo')

    return [r.asignatura for r in rels]