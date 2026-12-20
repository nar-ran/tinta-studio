import logging
from pathlib import Path
import uuid

from src.database.db import abrir_conexion
from src.database.migraciones import aplicar_migraciones

logger = logging.getLogger(__name__)


def crear_nuevo_proyecto(ruta_archivo: Path, titulo_novela: str, autor: str = 'Anónimo', genero: str = 'General', meta: int = 60000) -> Path:
    if not str(ruta_archivo).endswith(".tinta"):
        ruta_archivo = ruta_archivo.with_suffix(".tinta")

    with abrir_conexion(ruta_archivo) as conexion:
        aplicar_migraciones(conexion)
        from src.core.catalogos import obtener_catalogos_predeterminados
        import json

        cat_pred = obtener_catalogos_predeterminados()
        conexion.execute("DELETE FROM catalogo;")
        filas_cat = []
        for tipo, items in cat_pred.items():
            for orden, item in enumerate(items):
                filas_cat.append((tipo, str(item["clave"]), json.dumps(item, ensure_ascii=False), orden))
        conexion.executemany(
            "INSERT OR REPLACE INTO catalogo(tipo, clave, datos_json, orden) VALUES (?, ?, ?, ?);",
            filas_cat,
        )
        cursor = conexion.cursor()

        id_proyecto = str(uuid.uuid4())
        cursor.execute(
            """
            INSERT INTO proyecto(id, titulo, autor, genero, meta_palabras)
            VALUES(?,?,?,?,?);
            """,
            (id_proyecto, titulo_novela, autor or 'Anónimo', genero, meta),
        )

        id_primer_capitulo = str(uuid.uuid4())
        cursor.execute(
            """
            INSERT INTO documento(id, tipo, titulo, contenido, orden)
            VALUES(?, 'capitulo', 'Capítulo 1', '', 1);
            """,
            (id_primer_capitulo,),
        )

        from src.core.theme_manager import fuente_libro_predeterminada

        cursor.executemany(
            """
            INSERT INTO configuracion(clave, valor) VALUES(?,?)
            """,
            [
                ('fuente', fuente_libro_predeterminada()),
                ('tamano_fuente', '13'),
                ('interlineado', '1.5'),
                ('ultimo_capitulo_abierto', id_primer_capitulo),
                ('idioma_correccion', 'es_ES'),
            ],
        )
        conexion.commit()

    logger.info("Proyecto creado con éxito en: %s", ruta_archivo)
    return ruta_archivo
