#!/usr/bin/env python3
"""
Encuentra duplicados semánticos entre ICIT-23 e ICIN-23:
- Inglés 2 vs Inglés II
- Inglés 3 vs Inglés III
- etc.
Usa normalización avanzada: convierte números romanos <-> arábigos
"""
import django
import os
import unicodedata
import re

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Asignatura, MallaAsignaturaSemestre, Malla

def normalize(name):
    """Normaliza nombre: quita acentos, pasa a mayúsculas, colapsa espacios"""
    if not name:
        return ''
    nfkd = unicodedata.normalize('NFD', name)
    no_accents = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
    return ' '.join(no_accents.upper().replace('.', '').split())

def normalize_semantic(name):
    """Normalización semántica: convierte números romanos a arábigos y viceversa"""
    norm = normalize(name)

    # Convertir números romanos a arábigos
    roman_to_arabic = {
        ' I': ' 1', ' II': ' 2', ' III': ' 3', ' IV': ' 4', ' V': ' 5',
        ' VI': ' 6', ' VII': ' 7', ' VIII': ' 8', ' IX': ' 9', ' X': ' 10',
    }
    for roman, arabic in roman_to_arabic.items():
        norm = norm.replace(roman, arabic)

    # También manejar casos sin espacio (ej: INGLESII -> INGLES 2)
    roman_to_arabic_nospace = {
        'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5',
        'VI': '6', 'VII': '7', 'VIII': '8', 'IX': '9', 'X': '10',
    }
    for roman, arabic in roman_to_arabic_nospace.items():
        # Solo reemplazar al final de palabra o seguido de espacio/puntuación
        norm = re.sub(rf'{roman}(?=\s|$)', arabic, norm)

    return norm

print("=== BUSCANDO DUPLICADOS SEMÁNTICOS ICIT-23 vs ICIN-23 ===\n")

# Obtener todas las asignaturas de ICIT-23 e ICIN-23
mallas_target = ['ICIT-23', 'ICIN-23']

# Diccionario: (nombre_semantico_normalizado, nivel) -> lista de {malla, codigo, id, nombre_original}
semantic_groups = {}

for malla_codigo in mallas_target:
    malla = Malla.objects.filter(codigo=malla_codigo).first()
    if not malla:
        print(f"Malla {malla_codigo} no encontrada")
        continue

    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura')
    for r in rels:
        key = (normalize_semantic(r.asignatura.nombre), r.nivel)
        if key not in semantic_groups:
            semantic_groups[key] = []
        semantic_groups[key].append({
            'malla': malla_codigo,
            'codigo': r.asignatura.codigo,
            'id': r.asignatura.id_asignatura,
            'nombre': r.asignatura.nombre,
            'nivel': r.nivel,
            'nombre_norm': normalize(r.asignatura.nombre),
            'nombre_semantico': normalize_semantic(r.asignatura.nombre),
        })

# Filtrar grupos con duplicados en AMBAS mallas
print("DUPLICADOS SEMÁNTICOS ENCONTRADOS (ambas mallas, distinto nombre original):\n")
duplicates_found = 0

for key, vals in sorted(semantic_groups.items()):
    mallas = set(v['malla'] for v in vals)
    if len(mallas) == 2:  # Está en ambas mallas
        # Verificar si tienen nombres originales diferentes
        nombres_originales = set(v['nombre'] for v in vals)
        if len(nombres_originales) > 1:
            duplicates_found += 1
            print(f"Grupo: '{key[0]}' (sem {key[1]})")
            for v in vals:
                print(f"  {v['malla']}: {v['codigo']} (id={v['id']}) -> '{v['nombre']}'")
                print(f"    norm: '{v['nombre_norm']}' | semantic: '{v['nombre_semantico']}'")
            print()

if duplicates_found == 0:
    print("No se encontraron duplicados semánticos entre ICIT-23 e ICIN-23")
else:
    print(f"Total grupos con duplicados semánticos: {duplicates_found}")

# También buscar TODOS los cursos en ICIT-23 e ICIN-23 para revisión manual
print("\n=== TODOS LOS CURSOS EN ICIT-23 E ICIN-23 (para revisión) ===\n")
for malla_codigo in mallas_target:
    malla = Malla.objects.filter(codigo=malla_codigo).first()
    if not malla:
        continue
    rels = MallaAsignaturaSemestre.objects.filter(malla=malla).select_related('asignatura').order_by('nivel', 'asignatura__nombre')
    print(f"\n--- {malla_codigo} ---")
    for r in rels:
        print(f"  Sem {r.nivel}: {r.asignatura.codigo} (id={r.asignatura.id_asignatura}) - {r.asignatura.nombre}")