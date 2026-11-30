#!/usr/bin/env python3
"""
Corrige TODOS los pisos según numeración de salas:
- A: AS→-1, A2xx→2, A7xx→7
- B: B2xx→2, B3xx→3, B4xx→4, B5xx→5, B6xx→6
- C: C-3A/B/C→-3, C-1/RV/Lab/SC/FG→-1, C1xx→1, C2xx→2, C3xx→3, C4xx→4
- P: P1xx→1, P2xx→2, P3xx→3, P4xx→4, PS→1
"""
import django
import os
import re

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Edificios, Salas

def extraer_piso(nombre_sala, edificio_nombre):
    """Extrae piso del nombre de sala según convención"""
    nombre = nombre_sala.upper().strip()

    if 'AMBERES NORTE' in edificio_nombre.upper() or 'EDIFICIO A' in edificio_nombre.upper():
        # Edificio A
        if nombre.startswith('AS'):
            return -1  # Subterráneo
        # A202, A203... -> piso 2
        m = re.match(r'A(\d)\d+', nombre)
        if m:
            return int(m.group(1))
        # A703, A710... -> piso 7
        m = re.match(r'A(\d{2,})', nombre)  # 2+ dígitos
        if m:
            return int(str(m.group(1))[0])
        return 1

    elif 'AMBERES SUR' in edificio_nombre.upper() or 'EDIFICIO B' in edificio_nombre.upper():
        # Edificio B: B201->2, B301->3, B401->4, B501->5, B601->6
        m = re.match(r'B(\d)\d+', nombre)
        if m:
            return int(m.group(1))
        return 1

    elif 'POCURO' in edificio_nombre.upper() or 'EDIFICIO C' in edificio_nombre.upper():
        # Edificio C
        if nombre.startswith('C-3'):
            return -3  # C-3A, C-3B, C-3C
        if nombre in ['C-1', 'RV (C-1)', 'LAB BIO', 'SC', 'SALA FG']:
            return -1
        # C101->1, C201->2, C302->3, C404->4
        m = re.match(r'C(\d)\d+', nombre)
        if m:
            return int(m.group(1))
        return 1

    elif 'POSGRADO' in edificio_nombre.upper() or 'EDIFICIO P' in edificio_nombre.upper():
        # Edificio P: P101->1, P201->2, P301->3, P401->4
        if nombre.startswith('PS'):
            return 1
        m = re.match(r'P(\d)\d+', nombre)
        if m:
            return int(m.group(1))
        return 1

    return 1

print("=== CORRIGIENDO PISOS SEGÚN NUMERACIÓN DE SALAS ===\n")

total_corregidas = 0
for e in Edificios.objects.all().order_by('id_edificio'):
    salas = Salas.objects.filter(id_edificio=e)
    corregidas_edif = 0
    for s in salas:
        piso_correcto = extraer_piso(s.nombre_sala, e.nombre_edificio)
        if s.piso != piso_correcto:
            print(f'  {e.nombre_edificio}: {s.nombre_sala} piso {s.piso} -> {piso_correcto}')
            s.piso = piso_correcto
            s.save()
            corregidas_edif += 1
            total_corregidas += 1
    if corregidas_edif == 0:
        print(f'  {e.nombre_edificio}: OK (sin cambios)')

print(f"\n=== TOTAL SALAS CORREGIDAS: {total_corregidas} ===\n")

# Verificación final
print("=== VERIFICACIÓN FINAL ===\n")
for e in Edificios.objects.all().order_by('id_edificio'):
    pisos = Salas.objects.filter(id_edificio=e).values_list('piso', flat=True).distinct()
    pisos_ordenados = sorted([p for p in pisos if p is not None])
    print(f'{e.id_edificio}: {e.nombre_edificio} - Pisos: {pisos_ordenados}')
    # Detalle por piso
    for p in pisos_ordenados:
        count = Salas.objects.filter(id_edificio=e, piso=p).count()
        print(f'    Piso {p}: {count} salas')

print("\n¡Listo!")