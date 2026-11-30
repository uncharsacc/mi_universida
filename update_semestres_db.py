#!/usr/bin/env python3
"""
Actualiza la tabla MallaAsignaturaSemestre en la BD con los semestres correctos
del archivo semestres_finales_final.json
"""
import json
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Malla, MallaAsignaturaSemestre, Asignatura

# Cargar datos finales
with open('semestres_finales_final.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print("=== ACTUALIZANDO SEMESTRES EN BD ===\n")

for malla_codigo in ['CBI', 'CRV', 'CIA']:
    malla = Malla.objects.get(codigo=malla_codigo)
    cursos = data[malla_codigo]

    print(f"--- {malla_codigo} ({malla.nombre}) ---")

    # Eliminar relaciones existentes
    deleted, _ = MallaAsignaturaSemestre.objects.filter(malla=malla).delete()
    print(f"  Eliminadas {deleted} relaciones anteriores")

    # Crear nuevas relaciones
    created = 0
    for c in cursos:
        try:
            asignatura = Asignatura.objects.get(codigo=c['codigo'])
            MallaAsignaturaSemestre.objects.create(
                malla=malla,
                asignatura=asignatura,
                nivel=c['semestre_final'],
                obligatoria=True
            )
            created += 1
        except Asignatura.DoesNotExist:
            print(f"  WARNING: Asignatura {c['codigo']} no existe en BD")
        except Exception as e:
            print(f"  ERROR con {c['codigo']}: {e}")

    print(f"  Creadas {created} relaciones nuevas")

    # Verificar distribución
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).order_by('nivel')
    sem_count = {}
    for r in rels:
        sem_count[r.nivel] = sem_count.get(r.nivel, 0) + 1
    print(f"  Distribución: {sem_count}")

print("\n=== ACTUALIZANDO PRERREQUISITOS MallaRequisito ===\n")

from salas_app.models import MallaRequisito

for malla_codigo in ['CBI', 'CRV', 'CIA']:
    malla = Malla.objects.get(codigo=malla_codigo)
    cursos = data[malla_codigo]

    print(f"--- {malla_codigo} ---")

    # Eliminar prereqs existentes
    deleted, _ = MallaRequisito.objects.filter(malla=malla).delete()
    print(f"  Eliminados {deleted} prereqs anteriores")

    # Crear nuevos prereqs
    created = 0
    for c in cursos:
        if c['prereq']:
            prereqs = [p.strip() for p in c['prereq'].split(',') if p.strip()]
            for p_codigo in prereqs:
                try:
                    hija = Asignatura.objects.get(codigo=c['codigo'])
                    padre = Asignatura.objects.get(codigo=p_codigo)
                    MallaRequisito.objects.create(
                        malla=malla,
                        asignatura_hija=hija,
                        asignatura_padre=padre,
                        tipo='pre'
                    )
                    created += 1
                except Asignatura.DoesNotExist:
                    pass  # silencioso
                except Exception as e:
                    print(f"  ERROR prereq {p_codigo} -> {c['codigo']}: {e}")

    print(f"  Creados {created} prereqs nuevos")

print("\n=== VERIFICACIÓN FINAL ===")
for malla_codigo in ['CBI', 'CRV', 'CIA']:
    malla = Malla.objects.get(codigo=malla_codigo)
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).order_by('nivel')
    sem_count = {}
    for r in rels:
        sem_count[r.nivel] = sem_count.get(r.nivel, 0) + 1
    print(f"{malla_codigo}: {sem_count}")

print("\n¡Listo! La BD ahora tiene los semestres correctos.")