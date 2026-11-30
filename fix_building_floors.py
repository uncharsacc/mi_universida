#!/usr/bin/env python3
"""
Corrige los pisos de los edificios según especificación del usuario:
- Edificio A (Amberes Norte): Solo piso 1 (incluye AS = subterráneo) ✓ YA CORRECTO
- Edificio B (Amberes Sur): SOLO piso 1 (actualmente tiene 2-6 → mover todos a 1)
- Edificio C (Pocuro): Pisos -1, 1, 2, 3, 4 ✓ YA CORRECTO
- Edificio P (Posgrado): SOLO piso 1 (actualmente tiene 1-4 → mover todos a 1)
"""
import django
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestion_universidad.settings')
django.setup()

from salas_app.models import Edificios, Salas

print("=== CORRIGIENDO PISOS DE EDIFICIOS ===\n")

# 1. Edificio B (Amberes Sur) - mover todo a piso 1
edificio_b = Edificios.objects.filter(nombre_edificio__icontains='Amberes Sur').first()
if edificio_b:
    salas_b = Salas.objects.filter(id_edificio=edificio_b)
    count = salas_b.update(piso=1)
    print(f"Edificio B ({edificio_b.nombre_edificio}): {count} salas movidas a piso 1")
else:
    print("Edificio B no encontrado")

# 2. Edificio P (Posgrado) - mover todo a piso 1
edificio_p = Edificios.objects.filter(nombre_edificio__icontains='Posgrado').first()
if edificio_p:
    salas_p = Salas.objects.filter(id_edificio=edificio_p)
    count = salas_p.update(piso=1)
    print(f"Edificio P ({edificio_p.nombre_edificio}): {count} salas movidas a piso 1")
else:
    print("Edificio P no encontrado")

# Verificación final
print("\n=== VERIFICACIÓN FINAL ===\n")
for e in Edificios.objects.select_related('id_sede').all().order_by('id_sede__nombre_sede', 'nombre_edificio'):
    pisos = Salas.objects.filter(id_edificio=e).values_list('piso', flat=True).distinct()
    print(f'{e.id_edificio}: {e.nombre_edificio} (Sede: {e.id_sede.nombre_sede}) - Pisos: {sorted([p for p in pisos if p is not None])}')

print("\n¡Listo!")