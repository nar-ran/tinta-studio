import sqlite3
from pathlib import Path
import uuid

SCHEMA_INICIAL = """
    PRAGMA foreign_keys = ON;
    PRAGMA journal_mode = OFF;

    CREATE TABLE IF NOT EXISTS proyecto(
        id TEXT primary key,
        titulo TEXT NOT NULL,
        autor TEXT DEFAULT 'Anónimo',
        genero TEXT,
        meta_palabras INTEGER DEFAULT 60000,
        creado_en DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS documento(
        id TEXT primary key,
        parent_id TEXT,
        tipo TEXT DEFAULT 'capitulo',
        titulo TEXT,
        contenido TEXT DEFAULT '',
        orden INTEGER DEFAULT 0,
        FOREIGN KEY (parent_id) REFERENCES documento(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS configuracion(
        clave TEXT primary key,
        valor TEXT NOT NULL
    );
"""

def crear_nuevo_proyecto(ruta_archivo: Path, titulo_novela: str, autor: str = 'Anónimo', genero: str = 'General', meta: int = 60000):
    if not str(ruta_archivo).endswith(".tinta"):
        ruta_archivo = ruta_archivo.with_suffix(".tinta")

    conexion = sqlite3.connect(ruta_archivo)
    cursor = conexion.cursor()

    cursor.executescript(SCHEMA_INICIAL)

    id_proyecto = str(uuid.uuid4())
    cursor.execute('''
        INSERT INTO proyecto(id, titulo, autor, genero, meta_palabras) 
        VALUES(?,?,?,?,?);
    ''', (id_proyecto, titulo_novela, autor, genero, meta))

    id_primer_capitulo = str(uuid.uuid4())
    cursor.execute("""
        INSERT INTO documento(id, tipo, titulo, contenido, orden)
        VALUES(?, 'capitulo', 'Capítulo 1', '<p>Érase una vez...</p>', 1);
    """, (id_primer_capitulo,))

    cursor.executemany("""
        INSERT INTO configuracion(clave, valor) VALUES(?,?)
    """, [
        ('fuente','Georgia'),
        ('tamano_fuente','13'),
        ('interlineado','1.5'),
        ('ultimo_capitulo_abierto', id_primer_capitulo),
        ('idioma_correcion','es_ES')
    ])

    conexion.commit()
    conexion.close()

    print(f"¡Proyecto creado con éxito en: {ruta_archivo}!")
    return ruta_archivo
