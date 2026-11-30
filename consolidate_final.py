#!/usr/bin/env python3
"""
Última pasada: consolida THC vs TALDE y corrige typo en INTA1
"""
import django
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Asignatura, MallaAsignaturaSemestre, MallaRequisito, Malla

print("=== CONSOLIDACIÓN FINAL ===\n")

malla_icin = Malla.objects.filter(codigo='ICIN-23').first()
if not malla_icin:
    print("Malla ICIN-23 no encontrada")
    exit()

# 1. Consolidar THC (id=131) 'TALLER HERRAMIENTAS COMPUTACIONALES' sem 1 -> TALDE (id=5)
thc = Asignatura.objects.filter(id_asignatura=131).first()
talde = Asignatura.objects.filter(id_asignatura=5).first()

if thc and talde:
    print(f"Consolidando THC (id=131) '{thc.nombre}' -> TALDE (id=5) '{talde.nombre}'")

    # Actualizar MallaAsignaturaSemestre
    existing = MallaAsignaturaSemestre.objects.filter(
        malla=malla_icin,
        asignatura_id=talde.id_asignatura,
        nivel=1
    ).exists()

    if existing:
        print("  -> Relación canónica YA EXISTE, eliminando duplicada")
        MallaAsignaturaSemestre.objects.filter(
            malla=malla_icin,
            asignatura_id=thc.id_asignatura
        ).delete()
    else:
        updated = MallaAsignaturaSemestre.objects.filter(
            malla=malla_icin,
            asignatura_id=thc.id_asignatura
        ).update(asignatura_id=talde.id_asignatura)
        print(f"  -> Actualizadas {updated} relaciones")

    # Actualizar MallaRequisito
    for req in MallaRequisito.objects.filter(malla=malla_icin, asignatura_hija_id=thc.id_asignatura):
        exists = MallaRequisito.objects.filter(malla=req.malla, asignatura_hija_id=talde.id_asignatura, asignatura_padre=req.asignatura_padre).exists()
        if exists:
            req.delete()
        else:
            req.asignatura_hija_id = talde.id_asignatura
            req.save()

    for req in MallaRequisito.objects.filter(malla=malla_icin, asignatura_padre_id=thc.id_asignatura):
        exists = MallaRequisito.objects.filter(malla=req.malla, asignatura_hija=req.asignatura_hija, asignatura_padre_id=talde.id_asignatura).exists()
        if exists:
            req.delete()
        else:
            req.asignatura_padre_id = talde.id_asignatura
            req.save()

    # Eliminar THC si no tiene refs
    other_rels = MallaAsignaturaSemestre.objects.filter(asignatura_id=thc.id_asignatura).count()
    other_reqs_h = MallaRequisito.objects.filter(asignatura_hija_id=thc.id_asignatura).count()
    other_reqs_p = MallaRequisito.objects.filter(asignatura_padre_id=thc.id_asignatura).count()

    if other_rels == 0 and other_reqs_h == 0 and other_reqs_p == 0:
        thc.delete()
        print("  -> THC ELIMINADA")
    else:
        print(f"  -> THC MANTENIDA (refs: rels={other_rels}, reqs_h={other_reqs_h}, reqs_p={other_reqs_p})")

# 2. Corregir typo en INTA1 (id=11): "Introducion a la Elctricida" -> "Introducción a la Electricidad"
inta1 = Asignatura.objects.filter(id_asignatura=11).first()
if inta1:
    old_name = inta1.nombre
    new_name = "Introducción a la Electricidad"
    if old_name != new_name:
        inta1.nombre = new_name
        inta1.save()
        print(f"\nCorregido typo en INTA1 (id=11): '{old_name}' -> '{new_name}'")
    else:
        print(f"\nINTA1 ya tiene nombre correcto: '{inta1.nombre}'")

# 3. Verificar ESTDES en sem 4 y sem 6 - ¿es intencional?
print("\n--- Verificación ESTDES (id=27) ---")
rels_estdes = MallaAsignaturaSemestre.objects.filter(asignatura_id=27).select_related('malla')
for r in rels_estdes:
    print(f"  {r.malla.codigo} sem {r.nivel}: {r.asignatura.nombre}")

print("\n=== VERIFICACIÓN FINAL ICIN-23 ===\n")
rels = MallaAsignaturaSemestre.objects.filter(malla=malla_icin).select_related('asignatura').order_by('nivel', 'asignatura__nombre')
print(f"Total cursos: {rels.count()}")
for r in rels:
    print(f"  Sem {r.nivel}: {r.asignatura.codigo} (id={r.asignatura.id_asignatura}) - {r.asignatura.nombre}")

print("\n¡Listo!")