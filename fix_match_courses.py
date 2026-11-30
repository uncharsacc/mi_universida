#!/usr/bin/env python3
"""
Consolida Asignaturas equivalentes entre CBI, CRV, CIA para que el MATCH funcione.
Las asignaturas con mismo nombre y mismo semestre deben compartir el MISMO id_asignatura.
"""
import django
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Asignatura, MallaAsignaturaSemestre, MallaRequisito, Malla
from collections import defaultdict

print("=== CONSOLIDANDO ASIGNATURAS EQUIVALENTES PARA MATCH ===\n")

# 1. Encontrar grupos de asignaturas equivalentes (mismo nombre normalizado, mismo semestre)
equiv_groups = defaultdict(list)

for malla_cod in ['CBI', 'CRV', 'CIA']:
    rels = MallaAsignaturaSemestre.objects.filter(malla__codigo=malla_cod).select_related('asignatura')
    for r in rels:
        # Normalizar nombre para comparación
        nombre_norm = ' '.join(r.asignatura.nombre.upper().replace('.', '').split())
        key = (nombre_norm, r.nivel)
        equiv_groups[key].append({
            'malla': malla_cod,
            'codigo': r.asignatura.codigo,
            'id': r.asignatura.id_asignatura,
            'nombre': r.asignatura.nombre,
            'nivel': r.nivel,
            'rel': r
        })

# 2. Para cada grupo con múltiples mallas, consolidar al primer ID (canónico)
consolidated = 0
deleted_asignaturas = 0

for key, vals in equiv_groups.items():
    mallas = set(v['malla'] for v in vals)
    if len(mallas) > 1:
        # Ordenar por ID para mantener consistencia (el menor ID gana)
        vals_sorted = sorted(vals, key=lambda x: x['id'])
        canonical = vals_sorted[0]
        duplicates = vals_sorted[1:]

        print(f"Grupo: {key[0]} (sem {key[1]})")
        print(f"  Canónico: {canonical['malla']} - {canonical['codigo']} (id={canonical['id']})")

        for dup in duplicates:
            print(f"  Consolidando: {dup['malla']} - {dup['codigo']} (id={dup['id']}) -> id={canonical['id']}")

            # 2a. Actualizar MallaAsignaturaSemestre para apuntar al canónico
            MallaAsignaturaSemestre.objects.filter(
                malla__codigo=dup['malla'],
                asignatura_id=dup['id']
            ).update(asignatura_id=canonical['id'])

            # 2b. Actualizar MallaRequisito (padre e hija)
            MallaRequisito.objects.filter(
                malla__codigo=dup['malla'],
                asignatura_hija_id=dup['id']
            ).update(asignatura_hija_id=canonical['id'])
            MallaRequisito.objects.filter(
                malla__codigo=dup['malla'],
                asignatura_padre_id=dup['id']
            ).update(asignatura_padre_id=canonical['id'])

            # 2c. Eliminar la asignatura duplicada (si no se usa en otra parte)
            # Solo eliminar si no tiene otras relaciones
            other_rels = MallaAsignaturaSemestre.objects.filter(asignatura_id=dup['id']).count()
            other_reqs_hija = MallaRequisito.objects.filter(asignatura_hija_id=dup['id']).count()
            other_reqs_padre = MallaRequisito.objects.filter(asignatura_padre_id=dup['id']).count()

            if other_rels == 0 and other_reqs_hija == 0 and other_reqs_padre == 0:
                Asignatura.objects.filter(id_asignatura=dup['id']).delete()
                deleted_asignaturas += 1
                print(f"    -> Asignatura {dup['codigo']} ELIMINADA")
            else:
                print(f"    -> Asignatura {dup['codigo']} MANTENIDA (tiene otras refs: rels={other_rels}, reqs_h={other_reqs_hija}, reqs_p={other_reqs_padre})")

            consolidated += 1
        print()

print(f"\n=== RESUMEN ===")
print(f"Grupos consolidados: {consolidated}")
print(f"Asignaturas duplicadas eliminadas: {deleted_asignaturas}")

# 3. Verificar que el match ahora funciona
print("\n=== VERIFICACIÓN MATCH ===")
from salas_app.services.generador_horarios import obtener_mallas_con_asignatura

# Test MATEMÁTICA sem 1
a = Asignatura.objects.filter(nombre__icontains='MATEM').first()
if a:
    mallas = obtener_mallas_con_asignatura(a.id_asignatura, 1)
    print(f"MATEMÁTICA (id={a.id_asignatura}) sem 1 -> {[m.codigo for m in mallas]}")

# Test PROGRAMACIÓN sem 1
a = Asignatura.objects.filter(nombre__icontains='PROGRAMACI').first()
if a:
    mallas = obtener_mallas_con_asignatura(a.id_asignatura, 1)
    print(f"PROGRAMACIÓN (id={a.id_asignatura}) sem 1 -> {[m.codigo for m in mallas]}")

# Test CÁLCULO DIFERENCIAL sem 2
a = Asignatura.objects.filter(nombre__icontains='CALCULO DIFERENCIAL').first()
if a:
    mallas = obtener_mallas_con_asignatura(a.id_asignatura, 2)
    print(f"CÁLCULO DIFERENCIAL (id={a.id_asignatura}) sem 2 -> {[m.codigo for m in mallas]}")

print("\n¡Listo! Ahora el MATCH debería funcionar entre las 3 carreras.")