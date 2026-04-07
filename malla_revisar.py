import pandas as pd
from sqlalchemy import create_engine, text

# --- CONFIGURACIÓN DE TU BASE DE DATOS ---
# Formato: 'postgresql://usuario:contraseña@localhost:5432/nombre_base_datos'
# Cambia 'tu_usuario', 'tu_contraseña' y 'gestion_universidad' por tus datos reales
DATABASE_URL = 'postgresql://postgres:Lokillo_90@localhost:5432/gestion_universidad'

engine = create_engine(DATABASE_URL)

def cargar_malla_postgres(archivo_csv):
    print(f"Leyendo archivo {archivo_csv}...")
    # Leemos el CSV usando el delimitador ';' que tiene tu archivo
    df = pd.read_csv(archivo_csv, sep=';')

    with engine.connect() as conn:
        # --- PASO 1: CARGAR ÁREAS ÚNICAS ---
        print("1. Cargando áreas...")
        areas_unicas = df['Area'].dropna().unique()
        for area in areas_unicas:
            conn.execute(
                text("INSERT INTO areas_asignatura (nombre_area) VALUES (:n) ON CONFLICT DO NOTHING"),
                {"n": area}
            )
        conn.commit()

        # --- PASO 2: CARGAR ASIGNATURAS ---
        print("2. Cargando asignaturas...")
        for _, row in df.iterrows():
            # Buscamos el ID del área correspondiente
            res_area = conn.execute(
                text("SELECT id_area FROM areas_asignatura WHERE nombre_area = :n"),
                {"n": row['Area']}
            ).fetchone()
            id_area = res_area[0] if res_area else None

            # Insertamos la asignatura
            # Si el código ya existe, actualizamos los datos (por si hubo cambios)
            conn.execute(
                text("""
                    INSERT INTO asignaturas (codigo, nombre, nivel, id_area) 
                    VALUES (:c, :nom, :niv, :id_a)
                    ON CONFLICT (codigo) DO UPDATE SET 
                        nombre = EXCLUDED.nombre, 
                        nivel = EXCLUDED.nivel, 
                        id_area = EXCLUDED.id_area
                """),
                {
                    "c": row['Codigo'], 
                    "nom": row['Nombre'], 
                    "niv": int(row['Nivel']), 
                    "id_a": id_area
                }
            )
        conn.commit()

        # --- PASO 3: CONECTAR LAS FLECHAS (REQUISITOS) ---
        print("3. Conectando requisitos...")
        for _, row in df.iterrows():
            if pd.isna(row['Requisitos']) or str(row['Requisitos']).strip() == '':
                continue
            
            # Separamos los códigos de requisitos (ej: "MAT1, FIS1")
            lista_codigos_requisitos = [r.strip() for r in str(row['Requisitos']).split(',')]
            
            for cod_padre in lista_codigos_requisitos:
                # Buscamos los IDs internos de la BD para hacer la conexión
                # id_hija: es el ramo actual
                # id_padre: es el requisito que "abre" al actual
                id_hija = conn.execute(
                    text("SELECT id_asignatura FROM asignaturas WHERE codigo = :c"),
                    {"c": row['Codigo']}
                ).fetchone()
                
                id_padre = conn.execute(
                    text("SELECT id_asignatura FROM asignaturas WHERE codigo = :c"),
                    {"c": cod_padre}
                ).fetchone()

                if id_hija and id_padre:
                    conn.execute(
                        text("""
                            INSERT INTO requisitos_asignatura (id_asignatura_hija, id_asignatura_padre)
                            VALUES (:h, :p) 
                            ON CONFLICT DO NOTHING
                        """),
                        {"h": id_hija[0], "p": id_padre[0]}
                    )
                else:
                    print(f"   Aviso: No se pudo conectar {row['Codigo']} con requisito {cod_padre}")
        
        conn.commit()
        print("\n¡PROCESO FINALIZADO CON ÉXITO! La malla ha sido cargada.")

if __name__ == "__main__":
    cargar_malla_postgres('malla_final_corregida_final.csv')