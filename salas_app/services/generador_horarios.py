"""
Generador Rápido de Horarios - Algoritmo masivo para Administrador
- Crea N cursos por asignatura según configuración
- Match: reparte cursos entre mallas seleccionadas
- Regla: 2 bloques teoría consecutivos + 1 lab opcional (mismo día, no pegado haciendo 3 seguidos)
- Rollback total si algún curso no cabe
- Profesor = "SIN ASIGNAR" (null)
"""
import random
from collections import defaultdict
from django.db import transaction
from django.db.models import Q

from salas_app.models import (
    AsignacionesClases, Salas, BloquesHorarios, HojaSemestre,
    Malla, MallaAsignaturaSemestre, Asignatura, AnioAcademico
)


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
    dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sabado']
    bloques_ordenados = list(BloquesHorarios.objects.all().order_by('hora_inicio'))
    salas_teoria = list(Salas.objects.exclude(tipo_sala__icontains='Laboratorio'))
    salas_lab = list(Salas.objects.filter(tipo_sala__icontains='Laboratorio'))

    if not salas_teoria:
        raise GenerationError("No hay salas de teoría disponibles")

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
                        salas_lab=salas_lab,
                        ocupacion=ocupacion,
                        salida=asignaciones_creadas,
                    )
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
    Convierte la config del formulario en lista plana de cursos a crear.
    Cada entrada = un curso individual con todos sus datos.
    """
    demandas = []
    malla_principal = Malla.objects.get(pk=malla_principal_id)

    for item in items_config:
        asignatura = Asignatura.objects.get(pk=item['asignatura_id'])
        total = item['total_cursos']
        requiere_lab = item.get('lab', False)
        descripcion = item.get('descripcion', '')
        match = item.get('match', False)
        distribucion = item.get('distribucion', {})

        if match and distribucion:
            # Repartir según lo que el admin escribió
            cursos_por_malla = distribucion
        else:
            # Solo malla principal
            cursos_por_malla = {malla_principal_id: total}

        # Validar que la suma no exceda total
        suma = sum(cursos_por_malla.values())
        if suma > total:
            raise GenerationError(
                f"Distribución inválida para {asignatura.codigo}: "
                f"suma ({suma}) > total ({total})"
            )

        # Crear una demanda por cada curso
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
                    'curso_num': curso_global,  # número global único
                    'curso_malla': n,           # número dentro de esa malla
                    'requiere_lab': requiere_lab,
                    'descripcion': descripcion,
                    'bloques_teoria': 2,        # siempre 2 teoría
                    'bloques_lab': 1 if requiere_lab else 0,
                })

    return demandas


def _asignar_demanda(demanda, hoja, dias, bloques_ordenados, salas_teoria, salas_lab, ocupacion, salida):
    """
    Intenta ubicar UN curso (demanda) en el horario.
    Regla: 2 teoría consecutivos + 1 lab (mismo día, no haciendo 3 seguidos).
    """
    asignatura = demanda['asignatura']
    malla = demanda['malla']
    curso_num = demanda['curso_num']
    curso_malla = demanda['curso_malla']
    requiere_lab = demanda['requiere_lab']
    descripcion = demanda['descripcion']

    # Nombre base para las asignaciones - usar nombre completo
    nombre_base = f"{asignatura.nombre} C{curso_malla} ({malla.codigo})"

    # Barajar días para no sesgar siempre a Lunes
    dias_shuffled = dias[:]
    random.shuffle(dias_shuffled)

    # Barajar salas
    salas_t_shuffled = salas_teoria[:]
    random.shuffle(salas_t_shuffled)

    salas_l_shuffled = salas_lab[:]
    random.shuffle(salas_l_shuffled)

    for dia in dias_shuffled:
        # --- 1. Buscar 2 bloques consecutivos para TEORÍA ---
        for sala_t in salas_t_shuffled:
            for i in range(len(bloques_ordenados) - 1):  # -1 porque necesitamos 2 consecutivos
                b1 = bloques_ordenados[i]
                b2 = bloques_ordenados[i + 1]

                # Verificar que ambos bloques estén libres en esta sala+día
                key1 = (dia, b1.id_bloque, sala_t.id_sala)
                key2 = (dia, b2.id_bloque, sala_t.id_sala)

                if key1 in ocupacion or key2 in ocupacion:
                    continue

                # --- TEORÍA ENCONTRADA ---
                # Ahora buscar LAB si requiere
                bloques_teoria = [b1, b2]
                bloque_lab = None
                sala_lab = None

                if requiere_lab:
                    # Buscar 1 bloque lab en MISMO DÍA
                    # Regla: NO hacer 3 seguidos (teoría 2 + lab 1 pegado)
                    # Buscar bloques NO adyacentes a la teoría
                    indices_teoria = {i, i + 1}
                    indices_prohibidos = {i - 1, i, i + 1, i + 2}  # adyacentes + teoría

                    for sala_l in salas_l_shuffled:
                        for j, b_lab in enumerate(bloques_ordenados):
                            if j in indices_prohibidos:
                                continue  # haría 3 seguidos o pegado

                            key_lab = (dia, b_lab.id_bloque, sala_l.id_sala)
                            if key_lab in ocupacion:
                                continue

                            # LAB ENCONTRADO en mismo día
                            bloque_lab = b_lab
                            sala_lab = sala_l
                            break
                        if bloque_lab:
                            break

                    # Si no cabe lab en mismo día, buscar en OTRO DÍA
                    if not bloque_lab:
                        for dia_l in dias_shuffled:
                            if dia_l == dia:
                                continue
                            for sala_l in salas_l_shuffled:
                                for b_lab in bloques_ordenados:
                                    key_lab = (dia_l, b_lab.id_bloque, sala_l.id_sala)
                                    if key_lab in ocupacion:
                                        continue
                                    bloque_lab = b_lab
                                    sala_lab = sala_l
                                    dia_lab = dia_l
                                    break
                                if bloque_lab:
                                    break
                            if bloque_lab:
                                break

                    if not bloque_lab:
                        continue  # Probar siguiente sala/día para teoría

                # --- ÉXITO: Crear asignaciones ---
                color = _color_por_asignatura(asignatura.id_asignatura)

                # Teoría (2 bloques)
                for b in bloques_teoria:
                    a = AsignacionesClases.objects.create(
                        id_sala=sala_t,
                        id_bloque=b,
                        dia_semana=dia,
                        nombre_curso=f"{nombre_base} (Teoría)",
                        nombre_profesor="SIN ASIGNAR",
                        id_profesor_asignado=None,
                        hoja=hoja,
                        color_hex=color,
                    )
                    salida.append(a)
                    ocupacion.add((dia, b.id_bloque, sala_t.id_sala))

                # Lab (1 bloque) si requiere
                if requiere_lab:
                    a = AsignacionesClases.objects.create(
                        id_sala=sala_lab,
                        id_bloque=bloque_lab,
                        dia_semana=dia_lab if 'dia_lab' in locals() else dia,
                        nombre_curso=f"{nombre_base} (Lab)",
                        nombre_profesor="SIN ASIGNAR",
                        id_profesor_asignado=None,
                        hoja=hoja,
                        color_hex=color,
                    )
                    salida.append(a)
                    d = dia_lab if 'dia_lab' in locals() else dia
                    ocupacion.add((d, bloque_lab.id_bloque, sala_lab.id_sala))

                return True  # Éxito total para esta demanda

    return False  # No se pudo ubicar


def _color_por_asignatura(asignatura_id):
    """Genera color determinista por ID de asignatura"""
    hash_val = hash(asignatura_id)
    r = (hash_val & 0xFF0000) >> 16
    g = (hash_val & 0x00FF00) >> 8
    b = hash_val & 0x0000FF
    return f'#{r:02x}{g:02x}{b:02x}'


def obtener_mallas_con_asignatura(asignatura_id, nivel, excluir_malla_id=None):
    """
    Retorna mallas que tienen esta asignatura en este nivel (para Match).
    """
    qs = MallaAsignaturaSemestre.objects.filter(
        asignatura_id=asignatura_id,
        nivel=nivel,
        malla__activo=True
    ).select_related('malla')

    if excluir_malla_id:
        qs = qs.exclude(malla_id=excluir_malla_id)

    return [rel.malla for rel in qs]


def obtener_asignaturas_malla_semestre(malla_id, nivel):
    """
    Retorna asignaturas de una malla en un nivel/semestre específico.
    """
    rels = MallaAsignaturaSemestre.objects.filter(
        malla_id=malla_id,
        nivel=nivel
    ).select_related('asignatura').order_by('asignatura__codigo')

    return [r.asignatura for r in rels]