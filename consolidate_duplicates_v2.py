#!/usr/bin/env python3
"""
Segunda pasada: consolida duplicados restantes en ICIN-23:
- Introducción a la Ingeniería (INTROD1 vs INTA)
- Taller Herramientas Computacionales (TALDE vs THC vs TALLER1)
- Estadística Descriptiva (EDP vs ESTDES)
- Introducción a la Electricidad (INTROD vs INTA1)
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
    if not name:
        return ''
    nfkd = unicodedata.normalize('NFD', name)
    no_accents = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
    return ' '.join(no_accents.upper().replace('.', '').split())

# Mapeo manual de duplicados conocidos en ICIN-23
# (nombre_normalizado, nivel) -> id_canonico
manual_consolidation = {
    # Sem 1: Introducción a la Ingeniería
    ('INTRODUCCION A LA INGENIERIA', 1): 3,  # INTA (id=3) es el canónico
    # Sem 1: Taller Herramientas Computacionales
    ('TALLER DE HERRAMIENTAS COMPUTACIONALES', 1): 5,  # TALDE (id=5)
    # Sem 9: Taller Herramientas (otra entrada)
    ('TALLER HERRAMIENTAS', 9): 5,  # TALDE (id=5)
    # Sem 4: Estadística Descriptiva
    ('ESTADISTICA DESCRIPTIVA Y PROB', 4): 27,  # ESTDES (id=27)
    # Sem 2: Introducción a la Electricidad
    ('INTRODUCCION A LA ELECTRICIDAD', 2): 11,  # INTA1 (id=11)
    # Sem 6: Estadística Descriptiva (repetida en sem 6)
    ('ESTADISTICA DESCRIPTIVA Y PROBABILIDAD', 6): 27,  # ESTDES (id=27)
}

print("=== CONSOLIDACIÓN MANUAL DE DUPLICADOS RESTANTES EN ICIN-23 ===\n")

malla_icin = Malla.objects.filter(codigo='ICIN-23').first()
if not malla_icin:
    print("Malla ICIN-23 no encontrada")
    exit()

consolidated_count = 0
deleted_count = 0

for (nombre_norm, nivel), canonical_id in manual_consolidation.items():
    # Buscar todas las asignaturas en ICIN-23 en ese nivel con ese nombre normalizado
    rels = MallaAsignaturaSemestre.objects.filter(
        malla=malla_icin,
        nivel=nivel
    ).select_related('asignatura')

    for r in rels:
        if normalize(r.asignatura.nombre) == nombre_norm and r.asignatura.id_asignatura != canonical_id:
            print(f"\nGrupo: '{nombre_norm}' (sem {nivel})")
            print(f"  Canónico: {r.asignatura.codigo} (id={canonical_id})")
            print(f"  Consolidando: {r.asignatura.codigo} (id={r.asignatura.id_asignatura}) -> '{r.asignatura.nombre}' -> id={canonical_id}")

            # 1. Actualizar MallaAsignaturaSemestre
            existing = MallaAsignaturaSemestre.objects.filter(
                malla=malla_icin,
                asignatura_id=canonical_id,
                nivel=nivel
            ).exists()

            if existing:
                print(f"    -> Relación canónica YA EXISTE, eliminando duplicada")
                MallaAsignaturaSemestre.objects.filter(
                    malla=malla_icin,
                    asignatura_id=r.asignatura.id_asignatura
                ).delete()
            else:
                updated = MallaAsignaturaSemestre.objects.filter(
                    malla=malla_icin,
                    asignatura_id=r.asignatura.id_asignatura
                ).update(asignatura_id=canonical_id)
                print(f"    -> Actualizadas {updated} relaciones")

            # 2. Actualizar MallaRequisito (hijas)
            reqs_hija = MallaRequisito.objects.filter(
                malla=malla_icin,
                asignatura_hija_id=r.asignatura.id_asignatura
            )
            for req in reqs_hija:
                exists = MallaRequisito.objects.filter(
                    malla=req.malla,
                    asignatura_hija_id=canonical_id,
                    asignatura_padre=req.asignatura_padre
                ).exists()
                if exists:
                    req.delete()
                else:
                    req.asignatura_hija_id = canonical_id
                    req.save()

            # 3. Actualizar MallaRequisito (padres)
            reqs_padre = MallaRequisito.objects.filter(
                malla=malla_icin,
                asignatura_padre_id=r.asignatura.id_asignatura
            )
            for req in reqs_padre:
                exists = MallaRequisito.objects.filter(
                    malla=req.malla,
                    asignatura_hija=req.asignatura_hija,
                    asignatura_padre_id=canonical_id
                ).exists()
                if exists:
                    req.delete()
                else:
                    req.asignatura_padre_id = canonical_id
                    req.save()

            # 4. Eliminar asignatura si no tiene referencias
            other_rels = MallaAsignaturaSemestre.objects.filter(asignatura_id=r.asignatura.id_asignatura).count()
            other_reqs_hija = MallaRequisito.objects.filter(asignatura_hija_id=r.asignatura.id_asignatura).count()
            other_reqs_padre = MallaRequisito.objects.filter(asignatura_padre_id=r.asignatura.id_asignatura).count()

            if other_rels == 0 and other_reqs_hija == 0 and other_reqs_padre == 0:
                Asignatura.objects.filter(id_asignatura=r.asignatura.id_asignatura).delete()
                deleted_count += 1
                print(f"    -> Asignatura {r.asignatura.codigo} ELIMINADA")
            else:
                print(f"    -> Asignatura {r.asignatura.codigo} MANTENIDA (refs: rels={other_rels}, reqs_h={other_reqs_hija}, reqs_p={other_reqs_padre})")

            consolidated_count += 1

print(f"\n=== RESUMEN ===")
print(f"Duplicados consolidados: {consolidated_count}")
print(f"Asignaturas duplicadas eliminadas: {deleted_count}")

# Verificación final
print("\n=== VERIFICACIÓN FINAL ICIN-23 ===\n")
rels = MallaAsignaturaSemestre.objects.filter(malla=malla_icin).select_related('asignatura').order_by('nivel', 'asignatura__nombre')
print(f"Total cursos: {rels.count()}")
for r in rels:
    print(f"  Sem {r.nivel}: {r.asignatura.codigo} (id={r.asignatura.id_asignatura}) - {r.asignatura.nombre}")

print("\n¡Listo!")