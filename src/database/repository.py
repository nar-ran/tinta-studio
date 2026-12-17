import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple


def cargar_proyecto_bd(ruta_bd: str | Path) -> Tuple[List[dict], Dict[str, str]]:
    conn = sqlite3.connect(str(ruta_bd))
    cursor = conn.cursor()

    cursor.execute("SELECT id, titulo, contenido, orden FROM documento ORDER BY orden ASC, rowid ASC;")
    filas_doc = cursor.fetchall()

    cursor.execute("SELECT clave, valor FROM configuracion;")
    configs = dict(cursor.fetchall())

    conn.close()

    documentos = []
    for idx, (doc_id, titulo, contenido, orden) in enumerate(filas_doc):
        documentos.append({
            "id": doc_id,
            "titulo": titulo,
            "contenido": contenido or "",
            "orden": orden if orden is not None else idx,
        })

    return documentos, configs


def guardar_proyecto_bd(
    ruta_bd: str | Path,
    capitulos: List[dict],
    ultimo_capitulo_id: str | None = None,
    configs_extra: Dict[str, str] | None = None,
) -> None:
    conn = sqlite3.connect(str(ruta_bd))
    cursor = conn.cursor()

    ids_actuales = [cap["id"] for cap in capitulos]
    if ids_actuales:
        placeholders = ",".join("?" for _ in ids_actuales)
        cursor.execute(
            f"DELETE FROM documento WHERE tipo = 'capitulo' AND id NOT IN ({placeholders});",
            ids_actuales
        )
    else:
        cursor.execute("DELETE FROM documento WHERE tipo = 'capitulo';")

    for cap in capitulos:
        cursor.execute("""
            INSERT INTO documento(id, tipo, titulo, contenido, orden)
            VALUES(?, 'capitulo', ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                titulo = excluded.titulo,
                contenido = excluded.contenido,
                orden = excluded.orden;
        """, (cap["id"], cap["titulo"], cap.get("contenido", ""), cap.get("orden", 0)))

    pares_config = {}
    if ultimo_capitulo_id:
        pares_config["ultimo_capitulo_abierto"] = ultimo_capitulo_id
    if configs_extra:
        pares_config.update(configs_extra)

    for clave, valor in pares_config.items():
        cursor.execute("""
            INSERT INTO configuracion(clave, valor) VALUES(?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor;
        """, (clave, str(valor)))

    conn.commit()
    conn.close()
