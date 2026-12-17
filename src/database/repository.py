import json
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


def _asegurar_tablas_grafo(cursor):
    cursor.executescript("""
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
    """)
    try:
        cursor.execute("ALTER TABLE personajes ADD COLUMN estados_json TEXT DEFAULT '{}';")
    except sqlite3.OperationalError:
        pass


def cargar_grafo_bd(ruta_bd: str | Path) -> Tuple[List[dict], List[dict]]:
    conn = sqlite3.connect(str(ruta_bd))
    cursor = conn.cursor()
    _asegurar_tablas_grafo(cursor)

    cursor.execute("""
        SELECT id, nombre, rol, color, arquetipo, motivacion, miedo,
               primera_aparicion, estado_vital, estados_json, notas, pos_x, pos_y
        FROM personajes;
    """)
    personajes = []
    for fila in cursor.fetchall():
        estados_dict = {}
        try:
            raw = json.loads(fila[9] or "{}")
            if isinstance(raw, dict):
                estados_dict = {int(k): v for k, v in raw.items()}
        except Exception:
            pass
        personajes.append({
            "id": fila[0],
            "nombre": fila[1],
            "rol": fila[2] or "Aliado",
            "color": fila[3] or "green",
            "arquetipo": fila[4] or "",
            "motivacion": fila[5] or "",
            "miedo": fila[6] or "",
            "primera_aparicion": int(fila[7] or 1),
            "estado_vital": fila[8] or "Vivo",
            "estados_por_capitulo": estados_dict,
            "notas": fila[10] or "",
            "x": fila[11],
            "y": fila[12],
        })

    cursor.execute("""
        SELECT origen_id, destino_id, tipo, capitulo, fuerza, notas
        FROM relaciones_personajes;
    """)
    relaciones = []
    for fila in cursor.fetchall():
        relaciones.append({
            "origen": fila[0],
            "destino": fila[1],
            "tipo": fila[2] or "Alianza",
            "capitulo": int(fila[3] or 1),
            "fuerza": int(fila[4] or 2),
            "notas": fila[5] or "",
        })

    conn.close()
    return personajes, relaciones


def guardar_grafo_bd(ruta_bd: str | Path, personajes: List[dict], relaciones: List[dict]) -> None:
    conn = sqlite3.connect(str(ruta_bd))
    conn.execute("PRAGMA foreign_keys = ON;")
    cursor = conn.cursor()
    _asegurar_tablas_grafo(cursor)

    cursor.execute("DELETE FROM relaciones_personajes;")
    cursor.execute("DELETE FROM personajes;")

    for p in personajes:
        estados_json = json.dumps({str(k): v for k, v in (p.get("estados_por_capitulo") or {}).items()})
        cursor.execute("""
            INSERT INTO personajes(
                id, nombre, rol, color, arquetipo, motivacion, miedo,
                primera_aparicion, estado_vital, estados_json, notas, pos_x, pos_y
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?);
        """, (
            p["id"],
            p["nombre"],
            p.get("rol", "Aliado"),
            p.get("color", "green"),
            p.get("arquetipo", ""),
            p.get("motivacion", ""),
            p.get("miedo", ""),
            int(p.get("primera_aparicion", 1)),
            p.get("estado_vital", "Vivo"),
            estados_json,
            p.get("notas", ""),
            p.get("x"),
            p.get("y"),
        ))

    for r in relaciones:
        cursor.execute("""
            INSERT INTO relaciones_personajes(origen_id, destino_id, tipo, capitulo, fuerza, notas)
            VALUES(?,?,?,?,?,?);
        """, (
            r["origen"],
            r["destino"],
            r.get("tipo", "Alianza"),
            int(r.get("capitulo", 1)),
            int(r.get("fuerza", 2)),
            r.get("notas", ""),
        ))

    conn.commit()
    conn.close()
