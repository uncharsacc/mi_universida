#!/usr/bin/env python
"""
RESTAURAR BASE DE DATOS - EJECUTAR EN OTRO PC (DESTINO)
Crea la BD, usuario, tablas e importa todos los datos desde backup_completo.sql
REQUISITOS: Python 3.10+, PostgreSQL instalado y corriendo.
"""

import os
import subprocess
import sys
import venv
from pathlib import Path

# CONFIGURACIÓN - MODIFICA SI ES NECESARIO
DB_CONFIG = {
    'name': 'gestion_universidad',
    'user': 'postgres',
    'password': 'Lokillo_90',
    'host': 'localhost',
    'port': '5432',
}

BACKUP_FILE = Path(__file__).parent / 'backup_completo.sql'
PROJECT_ROOT = Path(__file__).parent
VENV_PATH = PROJECT_ROOT / 'env'
REQUIREMENTS = PROJECT_ROOT / 'requirements.txt'

def run_cmd(cmd, env=None, cwd=None, description=""):
    """Ejecuta comando mostrando output."""
    if description:
        print(f"\n{description}")
    print(f"  $ {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    result = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, shell=isinstance(cmd, str))
    if result.stdout:
        for line in result.stdout.strip().split('\n'):
            print(f"    {line}")
    if result.stderr and result.returncode != 0:
        for line in result.stderr.strip().split('\n'):
            print(f"    ERROR: {line}")
    return result.returncode == 0, result.stdout, result.stderr

def check_postgres():
    """Verifica PostgreSQL corriendo."""
    print("Verificando PostgreSQL...")
    result = subprocess.run(
        ['pg_isready', '-h', DB_CONFIG['host'], '-p', DB_CONFIG['port']],
        capture_output=True
    )
    if result.returncode == 0:
        print("  PostgreSQL: OK (puerto 5432 accesible)")
        return True
    print("  ERROR: PostgreSQL no responde en puerto 5432")
    print("  Inicia el servicio: services.msc -> postgresql -> Iniciar")
    return False

def check_backup_file():
    """Verifica que existe el backup."""
    if BACKUP_FILE.exists():
        size = BACKUP_FILE.stat().st_size / 1024
        print(f"Backup encontrado: {BACKUP_FILE.name} ({size:.1f} KB)")
        return True
    print(f"ERROR: No existe {BACKUP_FILE}")
    print("  Copia backup_completo.sql desde el PC origen a esta carpeta")
    return False

def create_venv():
    """Crea entorno virtual."""
    if VENV_PATH.exists():
        print(f"Entorno virtual ya existe en {VENV_PATH}")
        return True
    print("Creando entorno virtual...")
    try:
        venv.create(VENV_PATH, with_pip=True)
        print("  OK")
        return True
    except Exception as e:
        print(f"  ERROR: {e}")
        return False

def get_python_exe():
    """Ruta al python del venv."""
    if sys.platform == 'win32':
        return str(VENV_PATH / 'Scripts' / 'python.exe')
    return str(VENV_PATH / 'bin' / 'python')

def install_deps(python_exe):
    """Instala requirements.txt."""
    if not REQUIREMENTS.exists():
        print("ERROR: No existe requirements.txt")
        return False
    ok, _, _ = run_cmd([python_exe, '-m', 'pip', 'install', '--upgrade', 'pip'],
                       description="Actualizando pip")
    if not ok: return False
    ok, _, _ = run_cmd([python_exe, '-m', 'pip', 'install', '-r', str(REQUIREMENTS)],
                       description="Instalando dependencias")
    return ok

def setup_database():
    """Crea BD y usuario en PostgreSQL."""
    print("\nConfigurando base de datos...")
    env = os.environ.copy()
    env['PGPASSWORD'] = DB_CONFIG['password']

    # 1. Verificar si la BD ya existe
    check_sql = f"SELECT 1 FROM pg_database WHERE datname = '{DB_CONFIG['name']}';"
    ok, out, _ = run_cmd(
        ['psql', '-U', DB_CONFIG['user'], '-h', DB_CONFIG['host'], '-p', DB_CONFIG['port'], '-tAc', check_sql],
        env=env,
        description="Verificando si existe la base de datos"
    )
    if not ok:
        print("  ERROR: No se pudo conectar a PostgreSQL.")
        return False

    # 2. Crear BD si no existe (sin \gexec)
    if '1' not in out.strip():
        create_sql = f"CREATE DATABASE {DB_CONFIG['name']};"
        ok, _, _ = run_cmd(
            ['psql', '-U', DB_CONFIG['user'], '-h', DB_CONFIG['host'], '-p', DB_CONFIG['port'], '-c', create_sql],
            env=env,
            description=f"Creando base de datos {DB_CONFIG['name']}"
        )
        if not ok:
            return False
    else:
        print(f"  La base de datos '{DB_CONFIG['name']}' ya existe.")

    # 3. Configurar usuario y permisos
    role_sql = f"""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{DB_CONFIG['user']}') THEN
            CREATE ROLE {DB_CONFIG['user']} WITH LOGIN PASSWORD '{DB_CONFIG['password']}';
        ELSE
            ALTER ROLE {DB_CONFIG['user']} WITH PASSWORD '{DB_CONFIG['password']}';
        END IF;
    END
    $$;
    GRANT ALL PRIVILEGES ON DATABASE {DB_CONFIG['name']} TO {DB_CONFIG['user']};
    """
    ok, _, _ = run_cmd(
        ['psql', '-U', DB_CONFIG['user'], '-h', DB_CONFIG['host'], '-p', DB_CONFIG['port'], '-c', role_sql],
        env=env,
        description="Configurando usuario y permisos"
    )
    return ok

def restore_backup():
    """Restaura el backup SQL (estructura + datos)."""
    print(f"\nRestaurando backup desde {BACKUP_FILE.name}...")
    env = os.environ.copy()
    env['PGPASSWORD'] = DB_CONFIG['password']

    ok, _, _ = run_cmd([
        'psql',
        '-U', DB_CONFIG['user'],
        '-h', DB_CONFIG['host'],
        '-p', DB_CONFIG['port'],
        '-d', DB_CONFIG['name'],
        '-f', str(BACKUP_FILE)
    ], env=env, description="Ejecutando restore (esto tarda un momento...)")
    return ok

def run_django_migrate(python_exe):
    """Ejecuta migraciones Django (por si el backup no las trae)."""
    print("\nVerificando migraciones Django...")
    env = os.environ.copy()
    env['DJANGO_SETTINGS_MODULE'] = 'gestion_universidad.settings'
    ok, _, _ = run_cmd([python_exe, 'manage.py', 'migrate', '--fake-initial'],
                       env=env, cwd=PROJECT_ROOT, description="Aplicando migraciones")
    return ok

def collect_static(python_exe):
    """Recopila archivos estáticos."""
    env = os.environ.copy()
    env['DJANGO_SETTINGS_MODULE'] = 'gestion_universidad.settings'
    ok, _, _ = run_cmd([python_exe, 'manage.py', 'collectstatic', '--noinput'],
                       env=env, cwd=PROJECT_ROOT, description="Recopilando estáticos")
    return ok

def create_superuser(python_exe):
    """Crea superusuario admin/admin123."""
    env = os.environ.copy()
    env['DJANGO_SETTINGS_MODULE'] = 'gestion_universidad.settings'
    env['DJANGO_SUPERUSER_PASSWORD'] = 'admin123'
    ok, _, _ = run_cmd([python_exe, 'manage.py', 'createsuperuser', '--noinput', '--username', 'admin', '--email', 'admin@universidad.cl'],
                       env=env, cwd=PROJECT_ROOT, description="Creando superusuario (admin/admin123)")
    return ok

def verify_install(python_exe):
    """Verifica que todo funciona."""
    print("\nVerificando instalación...")
    env = os.environ.copy()
    env['DJANGO_SETTINGS_MODULE'] = 'gestion_universidad.settings'

    ok, out, _ = run_cmd([python_exe, 'manage.py', 'check'],
                         env=env, cwd=PROJECT_ROOT, description="Django check")
    if not ok: return False

    ok, out, _ = run_cmd([python_exe, 'manage.py', 'showmigrations', '--plan'],
                         env=env, cwd=PROJECT_ROOT)
    applied = out.count('[X]') if ok else 0
    print(f"  Migraciones aplicadas: {applied}")

    # Verificar tablas y datos
    import psycopg2
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM salas_app_malla")
        mallas = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM salas_app_asignatura")
        asignaturas = cur.fetchone()[0]
        cur.close()
        conn.close()
        print(f"  Datos: {mallas} mallas, {asignaturas} asignaturas")
        return mallas > 0
    except Exception as e:
        print(f"  ERROR verificando datos: {e}")
        return False

def main():
    print("=" * 60)
    print("RESTAURAR PROYECTO COMPLETO - PC DESTINO")
    print("=" * 60)
    print(f"Proyecto: {PROJECT_ROOT}")
    print(f"BD: {DB_CONFIG['name']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
    print(f"Usuario BD: {DB_CONFIG['user']} / {DB_CONFIG['password']}")
    print()

    # Verificaciones previas
    if not check_postgres():
        sys.exit(1)
    if not check_backup_file():
        sys.exit(1)

    # 1. Entorno virtual
    if not create_venv():
        sys.exit(1)

    python_exe = get_python_exe()

    # 2. Dependencias
    if not install_deps(python_exe):
        sys.exit(1)

    # 3. Base de datos + usuario
    if not setup_database():
        sys.exit(1)

    # 4. Restaurar backup (CREA TABLAS + INSERTA DATOS)
    if not restore_backup():
        sys.exit(1)

    # 5. Migraciones Django (fake-initial por si el backup no trae django_migrations)
    run_django_migrate(python_exe)

    # 6. Estáticos
    collect_static(python_exe)

    # 7. Superusuario
    create_superuser(python_exe)

    # 8. Verificar
    if not verify_install(python_exe):
        print("\nADVERTENCIA: Verificación falló, revisa manualmente")

    print("\n" + "=" * 60)
    print("LISTO!")
    print("=" * 60)
    print(f"\nPara iniciar el servidor:")
    if sys.platform == 'win32':
        print(f"  .\\env\\Scripts\\Activate.ps1")
    else:
        print(f"  source env/bin/activate")
    print(f"  python manage.py runserver")
    print(f"\nAbrir: http://127.0.0.1:8000/")
    print(f"Admin: http://127.0.0.1:8000/admin/  (admin / admin123)")

if __name__ == '__main__':
    main()
