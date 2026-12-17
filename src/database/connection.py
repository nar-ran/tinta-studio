import logging
import sqlite3
from pathlib import Path
import uuid

logger = logging.getLogger(__name__)

SCHEMA_INICIAL = """
    PRAGMA application_id = 1414090324;
    PRAGMA user_version = 1;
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
        notas TEXT DEFAULT '',
        orden INTEGER DEFAULT 0,
        FOREIGN KEY (parent_id) REFERENCES documento(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS recurso(
        id TEXT PRIMARY KEY,
        nombre TEXT NOT NULL,
        mime TEXT,
        datos BLOB NOT NULL
    );

    CREATE TABLE IF NOT EXISTS configuracion(
        clave TEXT primary key,
        valor TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS personajes(
        id TEXT PRIMARY KEY,
        nombre TEXT NOT NULL,
        rol TEXT DEFAULT 'Aliado',
        color TEXT DEFAULT 'green',
        arquetipo TEXT DEFAULT '',
        motivacion TEXT DEFAULT '',
        miedo TEXT DEFAULT '',
        primera_aparicion INTEGER DEFAULT 1,
        estado_vital TEXT DEFAULT 'Vivo',
        estados_json TEXT DEFAULT '{}',
        notas TEXT DEFAULT '',
        pos_x REAL,
        pos_y REAL
    );

    CREATE TABLE IF NOT EXISTS relaciones_personajes(
        origen_id TEXT NOT NULL,
        destino_id TEXT NOT NULL,
        tipo TEXT DEFAULT 'Alianza',
        capitulo INTEGER DEFAULT 1,
        fuerza INTEGER DEFAULT 2,
        notas TEXT DEFAULT '',
        PRIMARY KEY (origen_id, destino_id),
        FOREIGN KEY (origen_id) REFERENCES personajes(id) ON DELETE CASCADE,
        FOREIGN KEY (destino_id) REFERENCES personajes(id) ON DELETE CASCADE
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

    logger.info("Proyecto creado con éxito en: %s", ruta_archivo)
    return ruta_archivo
