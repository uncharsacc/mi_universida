#!/usr/bin/env python3
"""
Consolida Asignaturas equivalentes entre TODAS las 5 mallas (INF-2023, ICIV-2023, CBI, CRV, CIA)
para que el MATCH funcione completamente.
Las asignaturas con mismo nombre normalizado (sin acentos) y mismo semestre deben compartir el MISMO id_asignatura.
"""
import django
import os
import unicodedata

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Asignatura, MallaAsignaturaSemestre, MallaRequisito, Malla
from collections import defaultdict

def normalize(name):
    """Normaliza nombre: quita acentos, pasa a mayúsculas, colapsa espacios"""
    if not name:
        return ''
    nfkd = unicodedata.normalize('NFD', name)
    no_accents = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
    return ' '.join(no_accents.upper().replace('.', '').split())

print("=== CONSOLIDANDO ASIGNATURAS EQUIVALENTES ENTRE 5 MALLAS ===\n")

# 1. Encontrar grupos de asignaturas equivalentes (mismo nombre normalizado, mismo semestre)
equiv_groups = defaultdict(list)

for r in MallaAsignaturaSemestre.objects.select_related('asignatura', 'malla').all():
    key = (normalize(r.asignatura.nombre), r.nivel)
    equiv_groups[key].append({
        'malla': r.malla.codigo,
        'codigo': r.asignatura.codigo,
        'id': r.asignatura.id_asignatura,
        'nombre': r.asignatura.nombre,
        'nivel': r.nivel,
    })

# 2. Filtrar grupos con múltiples mallas Y múltiples IDs (duplicados reales)
multi_malla_multi_id = {}
for key, vals in equiv_groups.items():
    mallas = set(v['malla'] for v in vals)
    ids = set(v['id'] for v in vals)
    if len(mallas) > 1 and len(ids) > 1:
        multi_malla_multi_id[key] = vals

print(f'Grupos con multiples mallas Y multiples IDs: {len(multi_malla_multi_id)}')

# 3. Para cada grupo, consolidar al ID canónico (el menor ID)
consolidated = 0
deleted_asignaturas = 0

for key, vals in sorted(multi_malla_multi_id.items()):
    mallas = sorted(set(v['malla'] for v in vals))
    ids = sorted(set(v['id'] for v in vals))

    # Ordenar por ID para mantener consistencia (el menor ID gana)
    vals_sorted = sorted(vals, key=lambda x: x['id'])
    canonical = vals_sorted[0]
    duplicates = vals_sorted[1:]

    print(f"\nGrupo: {key[0]} (sem {key[1]})")
    print(f"  Mallas: {mallas}")
    print(f"  IDs: {ids}")
    print(f"  Canónico: {canonical['malla']} - {canonical['codigo']} (id={canonical['id']})")

    for dup in duplicates:
        print(f"  Consolidando: {dup['malla']} - {dup['codigo']} (id={dup['id']}) -> id={canonical['id']}")

        # 3a. Actualizar MallaAsignaturaSemestre para apuntar al canónico
        # Primero verificar si ya existe la relación canónica en esa malla
        existing = MallaAsignaturaSemestre.objects.filter(
            malla__codigo=dup['malla'],
            asignatura_id=canonical['id'],
            nivel=dup['nivel']
        ).exists()

        if existing:
            print(f"    -> Relación canónica YA EXISTE en {dup['malla']}, eliminando duplicada")
            MallaAsignaturaSemestre.objects.filter(
                malla__codigo=dup['malla'],
                asignatura_id=dup['id']
            ).delete()
        else:
            MallaAsignaturaSemestre.objects.filter(
                malla__codigo=dup['malla'],
                asignatura_id=dup['id']
            ).update(asignatura_id=canonical['id'])

        # 3b. Actualizar MallaRequisito (padre e hija) - primero eliminar duplicados que se crearían
        # Hijas
        reqs_hija = MallaRequisito.objects.filter(
            malla__codigo=dup['malla'],
            asignatura_hija_id=dup['id']
        )
        for req in reqs_hija:
            # Verificar si ya existe con el canónico
            exists = MallaRequisito.objects.filter(
                malla=req.malla,
                asignatura_hija_id=canonical['id'],
                asignatura_padre=req.asignatura_padre
            ).exists()
            if exists:
                req.delete()
            else:
                req.asignatura_hija_id = canonical['id']
                req.save()

        # Padres
        reqs_padre = MallaRequisito.objects.filter(
            malla__codigo=dup['malla'],
            asignatura_padre_id=dup['id']
        )
        for req in reqs_padre:
            exists = MallaRequisito.objects.filter(
                malla=req.malla,
                asignatura_hija=req.asignatura_hija,
                asignatura_padre_id=canonical['id']
            ).exists()
            if exists:
                req.delete()
            else:
                req.asignatura_padre_id = canonical['id']
                req.save()

        # 3c. Eliminar la asignatura duplicada (si no se usa en otra parte)
        other_rels = MallaAsignaturaSemestre.objects.filter(asignatura_id=dup['id']).count()
        other_reqs_hija = MallaRequisito.objects.filter(asignatura_hija_id=dup['id']).count()
        other_reqs_padre = MallaRequisito.objects.filter(asignatura_padre_id=dup['id']).count()

        if other_rels == 0 and other_reqs_hija == 0 and other_reqs_padre == 0:
            Asignatura.objects.filter(id_asignatura=dup['id']).delete()
            deleted_asignaturas += 1
            print(f"    -> Asignatura {dup['codigo']} ELIMINADA")
        else:
            print(f"    -> Asignatura {dup['codigo']} MANTENIDA (refs: rels={other_rels}, reqs_h={other_reqs_hija}, reqs_p={other_reqs_padre})")

        consolidated += 1

print(f"\n=== RESUMEN ===")
print(f"Grupos consolidados: {consolidated}")
print(f"Asignaturas duplicadas eliminadas: {deleted_asignaturas}")

# 4. Verificar que el match ahora funciona
print("\n=== VERIFICACIÓN MATCH (5 MALLAS) ===")
from salas_app.services.generador_horarios import obtener_mallas_con_asignatura

test_cases = [
    ('MATEMATICA', 1),
    ('ALGEBRA', 2),
    ('CALCULO DIFERENCIAL', 2),
    ('CALCULO INTEGRAL', 3),
    ('ALGEBRA LINEAL', 3),
    ('CALCULO VECTORIAL', 4),
    ('ECUACIONES DIFERENCIALES', 4),
    ('MECANICA', 2),
    ('PROGRAMACION', 1),
    ('INTRODUCCION A LA PROGRAMACION', 1),
    ('REDES DE COMUNICACION PARA COMPUTACION', 6),
    ('INGENIERIA DE SOFTWARE', 9),
    ('COMPUTER VISION', 10),
    ('MINOR DESARROLLO PROFESIONAL', 7),
    ('PRACTICA PRE-PROFESIONAL', 9),
    ('PROYECTO DE TITULO I', 9),
    ('PROYECTO DE TITULO II', 10),
    ('ETICA', 6),
    ('FILOSOFIA DE LAS CIENCIAS', 8),
    ('TEORIA ORGANIZACIONAL', 6),
    ('TALLER DE EXPRESION ESCRITA', 1),
    ('TALLER DE EXPRESION ORAL', 2),
    ('TALLER DE INSERCION LABORAL', 10),
    ('ANTROPOLOGIA FILOSOFICA', 5),
    ('APRECIACION DE LOS LENGUAJES ARTISTICOS', 7),
    ('IDENTIDAD PERSONAL', 1),
    ('INGLES 1', 2),
    ('INGLES 2', 3),
    ('INGLES 3', 4),
    ('INGLES 4', 5),
]

for name, sem in test_cases:
    a = Asignatura.objects.filter(nombre__icontains=name.split()[0]).first()
    if a:
        mallas = obtener_mallas_con_asignatura(a.id_asignatura, sem)
        codes = [m.codigo for m in mallas]
        if len(codes) > 1:
            print(f"✓ {name} (id={a.id_asignatura}) sem {sem}: {codes} ({len(codes)} mallas)")
        else:
            print(f"  {name} (id={a.id_asignatura}) sem {sem}: {codes} (1 malla)")
    else:
        print(f"  {name}: NO ENCONTRADO")

print("\n¡Listo! Ahora el MATCH debería funcionar entre las 5 carreras.")