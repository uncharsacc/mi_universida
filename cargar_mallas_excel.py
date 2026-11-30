#!/usr/bin/env python
"""
Script para cargar las 3 mallas (CBI, CRV, CIA) desde requisitos_3_carreras.xlsx
a la base de datos PostgreSQL usando los modelos Django existentes.

Estrategia:
1. Crear/obtener 3 objetos Malla (CBI, CRV, CIA)
2. Extraer TODAS las asignaturas únicas de las 3 hojas → crear en Asignatura (get_or_create por codigo)
3. Para cada malla: calcular nivel/semestre topológicamente y crear MallaAsignaturaSemestre
4. Parsear prerequisites y crear MallaRequisito (split por ', ' para múltiples prereqs)

Regla de MATCH: Las asignaturas se matchean por CÓDIGO exacto.
- Mismo código = misma asignatura (aunque cambie nombre ligeramente entre mallas)
- Ej: CCLI251 (Inglés I) aparece en las 3 mallas → una sola Asignatura, 3 relaciones en MallaAsignaturaSemestre
"""

import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')

import django
django.setup()

from django.db import transaction
import openpyxl

from salas_app.models import (
    Malla, Asignatura, MallaAsignaturaSemestre, MallaRequisito
)

# ============================================================
# CONFIGURACIÓN DE LAS 3 MALLAS
# ============================================================

MALLAS_CONFIG = [
    {
        'codigo': 'CBI',
        'nombre': 'Ingeniería Biomédica',
        'descripcion': 'Plan de estudios Ingeniería Biomédica 2025',
        'sheet_name': 'CBI',
    },
    {
        'codigo': 'CRV',
        'nombre': 'Realidad Virtual y Videojuegos',
        'descripcion': 'Plan de estudios Realidad Virtual / Computación Gráfica 2024',
        'sheet_name': 'CRV',
    },
    {
        'codigo': 'CIA',
        'nombre': 'Inteligencia Artificial e Interacción Humano-Máquina',
        'descripcion': 'Plan de estudios IA / Interacción Humano-Máquina 2026',
        'sheet_name': 'CIA',
    },
]

EXCEL_PATH = 'requisitos_3_carreras.xlsx'


def topological_sort(cursos_dict):
    """
    Kahn's algorithm para asignar nivel/semestre basado en prerequisitos.
    cursos_dict: {codigo: {'nombre': ..., 'prereqs': [cod1, cod2, ...]}}
    Retorna: {codigo: nivel} donde nivel 1 = sin prereqs, 2 = depende de nivel 1, etc.
    """
    from collections import deque, defaultdict

    # Build graph
    in_degree = defaultdict(int)
    adj = defaultdict(list)
    all_nodes = set(cursos_dict.keys())

    for codigo, data in cursos_dict.items():
        prereqs = data.get('prereqs', [])
        for p in prereqs:
            if p in all_nodes:  # solo prereqs que están en esta malla
                adj[p].append(codigo)
                in_degree[codigo] += 1
            # prereqs externos (de otras mallas o no en lista) se ignoran para el sort

    # Nodos con in_degree 0 = nivel 1
    queue = deque([c for c in all_nodes if in_degree[c] == 0])
    niveles = {}
    nivel_actual = 1

    while queue:
        # Procesar todo el nivel actual
        next_queue = deque()
        for _ in range(len(queue)):
            nodo = queue.popleft()
            niveles[nodo] = nivel_actual
            for vecino in adj[nodo]:
                in_degree[vecino] -= 1
                if in_degree[vecino] == 0:
                    next_queue.append(vecino)
        queue = next_queue
        nivel_actual += 1

    # Nodos que quedaron sin procesar (ciclos o prereqs externos) → asignar nivel alto
    for nodo in all_nodes:
        if nodo not in niveles:
            niveles[nodo] = 99  # nivel "desconocido/avanzado"

    return niveles


def parse_prereqs(prereq_str):
    """Parsea 'CBI25ME, CBI25CD' → ['CBI25ME', 'CBI25CD']"""
    if not prereq_str or str(prereq_str).strip().lower() in ('none', 'nan', ''):
        return []
    return [p.strip() for p in str(prereq_str).split(',')]


@transaction.atomic
def main():
    print("=" * 60)
    print("CARGA DE MALLAS CBI, CRV, CIA DESDE EXCEL")
    print("=" * 60)

    # 1. Leer Excel
    print(f"\n[LECTURA] Leyendo {EXCEL_PATH}...")
    wb = openpyxl.load_workbook(EXCEL_PATH)

    # Estructura para recolectar todo: {malla_codigo: {curso_codigo: {nombre, prereqs}}}
    todas_las_asignaturas = {}  # Global: codigo -> nombre (para Asignatura)
    mallas_data = {}  # Por malla: {malla_codigo: {curso_codigo: {nombre, prereqs}}}

    for malla_cfg in MALLAS_CONFIG:
        sheet_name = malla_cfg['sheet_name']
        ws = wb[sheet_name]
        malla_codigo = malla_cfg['codigo']

        print(f"\n  Procesando hoja: {sheet_name} ({malla_codigo})...")
        mallas_data[malla_codigo] = {}

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
            codigo, nombre, prereq = row
            if not codigo:
                continue

            codigo = str(codigo).strip()
            nombre = str(nombre).strip() if nombre else ''
            prereqs = parse_prereqs(prereq)

            # Guardar globalmente (para Asignatura) - si ya existe, mantener el primer nombre
            if codigo not in todas_las_asignaturas:
                todas_las_asignaturas[codigo] = nombre

            # Guardar por malla
            mallas_data[malla_codigo][codigo] = {
                'nombre': nombre,
                'prereqs': prereqs,
            }

    print(f"\n[TOTAL] Total asignaturas únicas (globales): {len(todas_las_asignaturas)}")
    for m_codigo, data in mallas_data.items():
        print(f"   {m_codigo}: {len(data)} cursos")

    # 2. Crear/obtener Mallas
    print("\n[CREAR] Creando/obteniendo Mallas...")
    mallas_objs = {}
    for malla_cfg in MALLAS_CONFIG:
        malla, created = Malla.objects.get_or_create(
            codigo=malla_cfg['codigo'],
            defaults={
                'nombre': malla_cfg['nombre'],
                'descripcion': malla_cfg['descripcion'],
                'activo': True,
            }
        )
        if created:
            print(f"   [OK] Creada: {malla.codigo} - {malla.nombre}")
        else:
            print(f"   [INFO] Ya existe: {malla.codigo} - {malla.nombre}")
            # Actualizar nombre/descripcion por si cambió
            malla.nombre = malla_cfg['nombre']
            malla.descripcion = malla_cfg['descripcion']
            malla.activo = True
            malla.save()
        mallas_objs[malla_cfg['codigo']] = malla

    # 3. Crear Asignaturas globales (get_or_create por codigo)
    print("\n[CREAR] Creando Asignaturas globales...")
    asignaturas_objs = {}
    creadas = 0
    existentes = 0

    for codigo, nombre in todas_las_asignaturas.items():
        asignatura, created = Asignatura.objects.get_or_create(
            codigo=codigo,
            defaults={
                'nombre': nombre,
                'nivel': 0,  # se actualizará después por malla
                'id_area': None,
            }
        )
        if created:
            creadas += 1
        else:
            existentes += 1
            # Opcional: actualizar nombre si está vacío o es genérico
            if not asignatura.nombre or asignatura.nombre.strip() == '':
                asignatura.nombre = nombre
                asignatura.save()
        asignaturas_objs[codigo] = asignatura

    print(f"   [OK] Creadas nuevas: {creadas}")
    print(f"   [INFO] Ya existían: {existentes}")

    # 4. Para cada malla: calcular niveles topológicos y crear MallaAsignaturaSemestre + MallaRequisito
    print("\n[CREAR] Creando relaciones Malla-Asignatura-Semestre y Prerrequisitos...")

    total_mas = 0
    total_mr = 0

    for malla_cfg in MALLAS_CONFIG:
        malla_codigo = malla_cfg['codigo']
        malla_obj = mallas_objs[malla_codigo]
        cursos = mallas_data[malla_codigo]

        print(f"\n  [PROC] Procesando {malla_codigo} ({len(cursos)} cursos)...")

        # Calcular niveles topológicos
        niveles = topological_sort(cursos)

        # Crear MallaAsignaturaSemestre
        mas_creadas = 0
        for codigo, data in cursos.items():
            asignatura = asignaturas_objs[codigo]
            nivel = niveles.get(codigo, 1)

            mas, created = MallaAsignaturaSemestre.objects.get_or_create(
                malla=malla_obj,
                asignatura=asignatura,
                nivel=nivel,
                defaults={'obligatoria': True}
            )
            if created:
                mas_creadas += 1
                total_mas += 1
            else:
                # Actualizar nivel si cambió
                if mas.nivel != nivel:
                    mas.nivel = nivel
                    mas.save()

        print(f"     MallaAsignaturaSemestre: {mas_creadas} nuevas")

        # Crear MallaRequisito
        mr_creadas = 0
        for codigo, data in cursos.items():
            asignatura_hija = asignaturas_objs[codigo]
            prereqs = data['prereqs']

            for prereq_codigo in prereqs:
                # El prereq puede no estar en esta malla (ej: CCLI251 está en las 3)
                # Buscar en asignaturas_objs global
                if prereq_codigo in asignaturas_objs:
                    asignatura_padre = asignaturas_objs[prereq_codigo]

                    mr, created = MallaRequisito.objects.get_or_create(
                        malla=malla_obj,
                        asignatura_hija=asignatura_hija,
                        asignatura_padre=asignatura_padre,
                        defaults={'tipo': 'pre'}
                    )
                    if created:
                        mr_creadas += 1
                        total_mr += 1
                else:
                    print(f"     [WARN] Prereq no encontrado en BD: {prereq_codigo} (requerido por {codigo})")

        print(f"     MallaRequisito: {mr_creadas} nuevas")

    # Resumen final
    print("\n" + "=" * 60)
    print("[OK] CARGA COMPLETADA")
    print("=" * 60)
    print(f"Mallas totales: {Malla.objects.count()}")
    print(f"Asignaturas totales: {Asignatura.objects.count()}")
    print(f"MallaAsignaturaSemestre totales: {MallaAsignaturaSemestre.objects.count()}")
    print(f"MallaRequisito totales: {MallaRequisito.objects.count()}")
    print(f"\nNuevas relaciones creadas en esta corrida:")
    print(f"  MallaAsignaturaSemestre: {total_mas}")
    print(f"  MallaRequisito: {total_mr}")

    # Verificación: mostrar algunas stats por malla
    print("\n[VERIF] Verificación por malla:")
    for malla_cfg in MALLAS_CONFIG:
        m = mallas_objs[malla_cfg['codigo']]
        mas_count = MallaAsignaturaSemestre.objects.filter(malla=m).count()
        mr_count = MallaRequisito.objects.filter(malla=m).count()
        niveles = MallaAsignaturaSemestre.objects.filter(malla=m).values_list('nivel', flat=True).distinct()
        print(f"  {m.codigo}: {mas_count} asignaturas, {mr_count} prereqs, niveles: {sorted(niveles)}")


if __name__ == '__main__':
    main()