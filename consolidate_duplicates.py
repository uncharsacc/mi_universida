#!/usr/bin/env python3
"""
Consolida duplicados semánticos en ICIT-23 e ICIN-23:
- Inglés 1 / Inglés I
- Inglés 2 / Inglés II
- Inglés 3 / Inglés III
- Inglés 4 / Inglés IV
- Introducción a la Ingeniería (duplicados en ICIN-23)
- Taller Herramientas Computacionales (duplicados en ICIN-23)
- Innovación y Emprendimiento (duplicados en ICIN-23)
- Evaluación de Proyectos (duplicados en ICIN-23)
- Estadística Descriptiva (múltiples entradas en ICIN-23)
- etc.
"""
import django
import os
import unicodedata
import re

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

def normalize_semantic(name):
    """Normalización semántica: convierte números romanos a arábigos"""
    norm = normalize(name)

    # Convertir números romanos a arábigos (con y sin espacio)
    roman_to_arabic = {
        ' I': ' 1', ' II': ' 2', ' III': ' 3', ' IV': ' 4', ' V': ' 5',
        ' VI': ' 6', ' VII': ' 7', ' VIII': ' 8', ' IX': ' 9', ' X': ' 10',
        'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5',
        'VI': '6', 'VII': '7', 'VIII': '8', 'IX': '9', 'X': '10',
    }
    for roman, arabic in roman_to_arabic.items():
        norm = re.sub(rf'{re.escape(roman)}(?=\s|$)', arabic, norm)

    return norm

print("=== CONSOLIDANDO DUPLICADOS SEMÁNTICOS EN ICIT-23 E ICIN-23 ===\n")

mallas_target = ['ICIT-23', 'ICIN-23']

# Paso 1: Encontrar todos los grupos semánticos
semantic_groups = defaultdict(list)

for malla_codigo in mallas_target:
    malla = Malla.objects.filter(codigo=malla_codigo).first()
    if not malla:
        print(f"Malla {malla_codigo} no encontrada")
        continue

    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura')
    for r in rels:
        key = (normalize_semantic(r.asignatura.nombre), r.nivel)
        semantic_groups[key].append({
            'malla': malla_codigo,
            'malla_obj': malla,
            'codigo': r.asignatura.codigo,
            'id': r.asignatura.id_asignatura,
            'nombre': r.asignatura.nombre,
            'nivel': r.nivel,
        })

# Paso 2: Para cada grupo con múltiples IDs, consolidar al ID canónico (menor)
consolidated_count = 0
deleted_count = 0

for key, vals in sorted(semantic_groups.items()):
    ids = set(v['id'] for v in vals)
    if len(ids) <= 1:
        continue  # No hay duplicados

    # Ordenar por ID para mantener consistencia (el menor ID gana)
    vals_sorted = sorted(vals, key=lambda x: x['id'])
    canonical = vals_sorted[0]
    duplicates = vals_sorted[1:]

    print(f"\nGrupo: '{key[0]}' (sem {key[1]})")
    print(f"  Canónico: {canonical['malla']} - {canonical['codigo']} (id={canonical['id']}) -> '{canonical['nombre']}'")

    for dup in duplicates:
        print(f"  Consolidando: {dup['malla']} - {dup['codigo']} (id={dup['id']}) -> '{dup['nombre']}' -> id={canonical['id']}")

        # 1. Actualizar MallaAsignaturaSemestre
        # Verificar si ya existe la relación canónica en esa malla+semestre
        existing = MallaAsignaturaSemestre.objects.filter(
            malla=dup['malla_obj'],
            asignatura_id=canonical['id'],
            nivel=dup['nivel']
        ).exists()

        if existing:
            print(f"    -> Relación canónica YA EXISTE en {dup['malla']} sem {dup['nivel']}, eliminando duplicada")
            MallaAsignaturaSemestre.objects.filter(
                malla=dup['malla_obj'],
                asignatura_id=dup['id']
            ).delete()
        else:
            updated = MallaAsignaturaSemestre.objects.filter(
                malla=dup['malla_obj'],
                asignatura_id=dup['id']
            ).update(asignatura_id=canonical['id'])
            print(f"    -> Actualizadas {updated} relaciones MallaAsignaturaSemestre")

        # 2. Actualizar MallaRequisito (hijas)
        reqs_hija = MallaRequisito.objects.filter(
            malla=dup['malla_obj'],
            asignatura_hija_id=dup['id']
        )
        for req in reqs_hija:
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

        # 3. Actualizar MallaRequisito (padres)
        reqs_padre = MallaRequisito.objects.filter(
            malla=dup['malla_obj'],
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

        # 4. Eliminar la asignatura duplicada si no tiene más referencias
        other_rels = MallaAsignaturaSemestre.objects.filter(asignatura_id=dup['id']).count()
        other_reqs_hija = MallaRequisito.objects.filter(asignatura_hija_id=dup['id']).count()
        other_reqs_padre = MallaRequisito.objects.filter(asignatura_padre_id=dup['id']).count()

        if other_rels == 0 and other_reqs_hija == 0 and other_reqs_padre == 0:
            Asignatura.objects.filter(id_asignatura=dup['id']).delete()
            deleted_count += 1
            print(f"    -> Asignatura {dup['codigo']} ELIMINADA")
        else:
            print(f"    -> Asignatura {dup['codigo']} MANTENIDA (refs: rels={other_rels}, reqs_h={other_reqs_hija}, reqs_p={other_reqs_padre})")

        consolidated_count += 1

print(f"\n=== RESUMEN ===")
print(f"Duplicados consolidados: {consolidated_count}")
print(f"Asignaturas duplicadas eliminadas: {deleted_count}")

# Paso 3: Verificar resultado
print("\n=== VERIFICACIÓN POST-CONSOLIDACIÓN ===\n")
for malla_codigo in mallas_target:
    malla = Malla.objects.filter(codigo=malla_codigo).first()
    if not malla:
        continue
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura').order_by('nivel', 'asignatura__nombre')
    print(f"--- {malla_codigo} ({rels.count()} cursos) ---")
    for r in rels:
        print(f"  Sem {r.nivel}: {r.asignatura.codigo} (id={r.asignatura.id_asignatura}) - {r.asignatura.nombre}")

print("\n¡Listo! Duplicados semánticos consolidados.")