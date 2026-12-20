"""Generador de libro largo sintético (99 secciones, ~2.000 pal./cap., 30 personajes) para R9-09."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from src.core.catalogos import catalogos_por_defecto_fabrica
from src.database.connection import crear_nuevo_proyecto
from src.database.db import abrir_conexion, consolidar_y_cerrar_wal

PERSONAJES_SINTETICOS: list[tuple[str, str, str, int]] = [
    ("Park Jimin", "Protagonista", "gold", 1),
    ("Min Yoongi", "Protagonista", "gold", 1),
    ("Kim Taehyung", "Aliado", "green", 2),
    ("Kim Seokjin", "Aliado", "green", 3),
    ("Kim Namjoon", "Aliado", "green", 4),
    ("Jeon Jungkook", "Aliado", "green", 2),
    ("Jung Hoseok", "Aliado", "green", 3),
    ("Jung Eunji", "Secundario", "blue", 5),
    ("Park Yuna", "Secundario", "blue", 4),
    ("Park Soojin", "Secundario", "blue", 6),
    ("Lee Minho", "Antagonista", "red", 5),
    ("Lee Jungsook", "Secundario", "blue", 7),
    ("Lee Taemin", "Aliado", "green", 8),
    ("Choi Beomgyu", "Secundario", "blue", 9),
    ("Choi Soobin", "Secundario", "blue", 10),
    ("Kang Taehyun", "Secundario", "blue", 11),
    ("Kang Doyoon", "Antagonista", "red", 12),
    ("Han Jisung", "Secundario", "blue", 13),
    ("Han Sohee", "Secundario", "blue", 14),
    ("Song Hyejin", "Secundario", "blue", 15),
    ("Song Kang", "Secundario", "blue", 16),
    ("Bae Suzy", "Secundario", "blue", 17),
    ("Bae Irene", "Secundario", "blue", 18),
    ("Shin Ryujin", "Secundario", "blue", 19),
    ("Shin Yuna", "Secundario", "blue", 20),
    ("Hwang Yeji", "Secundario", "blue", 21),
    ("Hwang Hyunjin", "Secundario", "blue", 22),
    ("Seo Changbin", "Secundario", "blue", 23),
    ("Seo Jisoo", "Secundario", "blue", 24),
    ("Yoon Jeonghan", "Secundario", "blue", 25),
]


def crear_libro_largo_sintetico(ruta_destino: Path) -> Path:
    """Crea un proyecto .tinta sintético de 99 secciones (~2.000 pal./cap.) y 30 personajes."""
    ruta = Path(ruta_destino)
    crear_nuevo_proyecto(ruta, "Libro Largo Sintético")

    cats = catalogos_por_defecto_fabrica()
    for sec in cats["seccion"]:
        if sec.get("clave") == "capitulo":
            sec["numeracion"] = "arabiga"

    bloque_texto = (
        "<p>Park Jimin observó el patio mientras Min Yoongi afinaba el piano en silencio. "
        "Kim Taehyung y Jeon Jungkook comentaban el ensayo de la tarde entre notas sueltas.</p>\n"
        + ("<p>" + ("La melodía recorría el pasillo con calma vespertina y pasos medidos. " * 5) + "</p>\n") * 44
    )

    with abrir_conexion(ruta) as conn:
        conn.execute("DELETE FROM catalogo;")
        filas_cat = []
        for tipo, items in cats.items():
            for orden, item in enumerate(items):
                filas_cat.append((tipo, str(item["clave"]), json.dumps(item, ensure_ascii=False), orden))
        conn.executemany(
            "INSERT OR REPLACE INTO catalogo(tipo, clave, datos_json, orden) VALUES (?, ?, ?, ?);",
            filas_cat,
        )

        conn.execute("DELETE FROM documento;")
        caps_ids: list[str] = []
        filas_doc = []
        for idx in range(99):
            cid = str(uuid.uuid4())
            caps_ids.append(cid)
            if idx == 0:
                tipo = "prologo"
                titulo = "Prólogo: Sinopsis"
                cont = "<p>En este prólogo aparecen Park Jimin y Min Yoongi desde el inicio.</p>"
            else:
                tipo = "capitulo"
                if idx in (20, 45, 67, 80):
                    titulo = f"Extra · La reina del drama: Escena {idx}"
                else:
                    titulo = f"Capítulo {idx}"
                cont = bloque_texto
            filas_doc.append((cid, tipo, titulo, cont, idx + 1))

        conn.executemany(
            "INSERT INTO documento(id, tipo, titulo, contenido, orden) VALUES (?, ?, ?, ?, ?);",
            filas_doc,
        )
        conn.execute(
            "INSERT OR REPLACE INTO configuracion(clave, valor) VALUES('ultimo_capitulo_abierto', ?);",
            (caps_ids[0],),
        )

        filas_pj = []
        pj_ids = []
        for idx_p, (nombre, rol, color, pos_ap) in enumerate(PERSONAJES_SINTETICOS):
            pid = f"pj_{idx_p + 1}"
            pj_ids.append(pid)
            cap_ap_id = caps_ids[min(pos_ap - 1, len(caps_ids) - 1)]
            filas_pj.append((
                pid,
                nombre,
                rol,
                color,
                "",
                "",
                "",
                cap_ap_id,
                "Vivo",
                json.dumps({cap_ap_id: "Vivo"}),
                "",
                "Personaje",
                nombre.split()[-1],
                "{}",
                1 if rol == "Protagonista" else 0,
                "{}",
                float((idx_p % 6) * 140),
                float((idx_p // 6) * 120),
            ))
        conn.executemany(
            """
            INSERT INTO personajes(
                id, nombre, rol, color, arquetipo, motivacion, miedo,
                primera_aparicion, estado_vital, estados_json, notas, categoria, alias,
                atributos, recurrente, presencia_manual_json, pos_x, pos_y
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);
            """,
            filas_pj,
        )

        conn.execute(
            "INSERT INTO relaciones_personajes(id, origen_id, destino_id, tipo, capitulo, capitulo_id, fuerza, notas) VALUES(?,?,?,?,?,?,?,?);",
            ("rel_1", pj_ids[0], pj_ids[1], "Alianza", 1, caps_ids[0], 5, ""),
        )
        conn.commit()

    consolidar_y_cerrar_wal(ruta)
    return ruta
