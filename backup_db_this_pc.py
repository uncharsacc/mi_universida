#!/usr/bin/env python
"""
BACKUP DE BASE DE DATOS - EJECUTAR EN ESTE PC (ORIGEN)
Genera backup_completo.sql con estructura + datos para restaurar en otro PC.
"""

import os
import subprocess
import sys
from pathlib import Path

DB_CONFIG = {
    'name': 'gestion_universidad',
    'user': 'postgres',
    'password': 'Lokillo_90',
    'host': 'localhost',
    'port': '5432',
}

OUTPUT_FILE = Path(__file__).parent / 'backup_completo.sql'

def main():
    print("=" * 60)
    print("BACKUP BASE DE DATOS - PC ORIGEN")
    print("=" * 60)
    print(f"BD: {DB_CONFIG['name']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print(f"Salida: {OUTPUT_FILE}")
    print()

    # Verificar pg_dump
    result = subprocess.run(['pg_dump', '--version'], capture_output=True)
    if result.returncode != 0:
        print("ERROR: pg_dump no encontrado. Instala PostgreSQL client tools.")
        sys.exit(1)
    print(f"pg_dump: {result.stdout.decode().strip()}")

    # Ejecutar backup completo (estructura + datos, sin owner/privilegios)
    cmd = [
        'pg_dump',
        '-U', DB_CONFIG['user'],
        '-h', DB_CONFIG['host'],
        '-p', DB_CONFIG['port'],
        '--no-owner',
        '--no-privileges',
        '--clean',           # Incluye DROP TABLE IF EXISTS
        '--if-exists',       # Evita errores si no existe
        DB_CONFIG['name'],
    ]

    env = os.environ.copy()
    env['PGPASSWORD'] = DB_CONFIG['password']

    print("\nEjecutando backup...")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        result = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.PIPE, text=True)

    if result.returncode == 0:
        size = OUTPUT_FILE.stat().st_size / 1024
        print(f"\nEXITO: Backup creado ({size:.1f} KB)")
        print(f"Archivo: {OUTPUT_FILE.absolute()}")
        print("\nCOPIA este archivo al otro PC (USB, red, cloud, etc.)")
    else:
        print(f"\nERROR: {result.stderr}")
        sys.exit(1)

if __name__ == '__main__':
    main()