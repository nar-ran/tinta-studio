import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple

TINTA_APPLICATION_ID = 0x54494E54  # "TINT" = 1414090324


def validar_archivo_tinta(ruta_bd: str | Path) -> None:
    """Valida en modo solo lectura que el archivo sea un proyecto .tinta válido."""
    ruta = Path(ruta_bd).resolve()
    if not ruta.exists():
        raise FileNotFoundError(f"El archivo no existe: {ruta}")

    conn = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    try:
        cursor = conn.cursor()
        app_id = cursor.execute("PRAGMA application_id;").fetchone()[0]
        if app_id == TINTA_APPLICATION_ID:
            return
        if app_id == 0:
            tablas = {
                row[0]
                for row in cursor.execute(
                    "SELECT name FROM sqlite_master WHERE type='table';"
                ).fetchall()
            }
            if {"proyecto", "documento"}.issubset(tablas):
                return
        raise ValueError("Este archivo no es un proyecto de Tinta Studio.")
    finally:
        conn.close()


def cargar_proyecto_bd(ruta_bd: str | Path) -> Tuple[List[dict], Dict[str, str]]:
    validar_archivo_tinta(ruta_bd)
    ruta = Path(ruta_bd).resolve()
    conn = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    try:
        cursor = conn.cursor()
        cols = {row[1] for row in cursor.execute("PRAGMA table_info(documento);").fetchall()}
        tiene_notas = "notas" in cols
        select_sql = (
            "SELECT id, tipo, titulo, contenido, "
            + ("notas, " if tiene_notas else "'', ")
            + "orden FROM documento ORDER BY orden ASC, rowid ASC;"
        )
        cursor.execute(select_sql)
        filas_doc = cursor.fetchall()

        cursor.execute("SELECT clave, valor FROM configuracion;")
        configs = dict(cursor.fetchall())
    finally:
        conn.close()

    documentos = []
    for idx, (doc_id, tipo, titulo, contenido, notas, orden) in enumerate(filas_doc):
        documentos.append({
            "id": doc_id,
            "tipo": tipo or "capitulo",
            "titulo": titulo,
            "contenido": contenido or "",
            "notas": notas or "",
            "orden": orden if orden is not None else idx,
        })

    return documentos, configs


def _asegurar_columnas_documento(cursor):
    cols = {row[1] for row in cursor.execute("PRAGMA table_info(documento);").fetchall()}
    if "notas" not in cols:
        cursor.execute("ALTER TABLE documento ADD COLUMN notas TEXT DEFAULT '';")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recurso(
            id TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            mime TEXT,
            datos BLOB NOT NULL
        );
    """)


def guardar_proyecto_bd(
    ruta_bd: str | Path,
    capitulos: List[dict],
    ultimo_capitulo_id: str | None = None,
    configs_extra: Dict[str, str] | None = None,
) -> None:
    conn = sqlite3.connect(str(ruta_bd))
    cursor = conn.cursor()
    _asegurar_columnas_documento(cursor)

    ids_actuales = [cap["id"] for cap in capitulos]
    if ids_actuales:
        placeholders = ",".join("?" for _ in ids_actuales)
        cursor.execute(
            f"DELETE FROM documento WHERE tipo IN ('capitulo', 'prologo', 'epilogo') AND id NOT IN ({placeholders});",
            ids_actuales
        )
    else:
        cursor.execute("DELETE FROM documento WHERE tipo IN ('capitulo', 'prologo', 'epilogo');")

    for cap in capitulos:
        cursor.execute("""
            INSERT INTO documento(id, tipo, titulo, contenido, notas, orden)
            VALUES(?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                tipo = excluded.tipo,
                titulo = excluded.titulo,
                contenido = excluded.contenido,
                notas = excluded.notas,
                orden = excluded.orden;
        """, (
            cap["id"],
            cap.get("tipo", "capitulo"),
            cap["titulo"],
            cap.get("contenido", ""),
            cap.get("notas", ""),
            cap.get("orden", 0),
        ))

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


def guardar_recurso_bd(ruta_bd: str | Path, recurso_id: str, nombre: str, mime: str, datos: bytes) -> None:
    conn = sqlite3.connect(str(ruta_bd))
    cursor = conn.cursor()
    _asegurar_columnas_documento(cursor)
    cursor.execute("""
        INSERT INTO recurso(id, nombre, mime, datos) VALUES(?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET nombre = excluded.nombre, mime = excluded.mime, datos = excluded.datos;
    """, (recurso_id, nombre, mime, sqlite3.Binary(datos)))
    conn.commit()
    conn.close()


def cargar_recursos_bd(ruta_bd: str | Path) -> List[dict]:
    validar_archivo_tinta(ruta_bd)
    ruta = Path(ruta_bd).resolve()
    conn = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    try:
        cursor = conn.cursor()
        tablas = {
            row[0]
            for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        if "recurso" not in tablas:
            return []
        filas = cursor.execute("SELECT id, nombre, mime, datos FROM recurso;").fetchall()
        return [
            {"id": f[0], "nombre": f[1], "mime": f[2] or "", "datos": bytes(f[3])}
            for f in filas
        ]
    finally:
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
    validar_archivo_tinta(ruta_bd)
    ruta = Path(ruta_bd).resolve()
    conn = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    try:
        cursor = conn.cursor()
        tablas = {
            row[0]
            for row in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        if "personajes" not in tablas:
            return [], []

        cols_pj = {
            row[1]
            for row in cursor.execute("PRAGMA table_info(personajes);").fetchall()
        }
        tiene_estados_json = "estados_json" in cols_pj
        select_cols = (
            "id, nombre, rol, color, arquetipo, motivacion, miedo, "
            "primera_aparicion, estado_vital, "
            + ("estados_json, " if tiene_estados_json else "'{}', ")
            + "notas, pos_x, pos_y"
        )
        cursor.execute(f"SELECT {select_cols} FROM personajes;")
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

        relaciones = []
        if "relaciones_personajes" in tablas:
            cursor.execute("""
                SELECT origen_id, destino_id, tipo, capitulo, fuerza, notas
                FROM relaciones_personajes;
            """)
            for fila in cursor.fetchall():
                relaciones.append({
                    "origen": fila[0],
                    "destino": fila[1],
                    "tipo": fila[2] or "Alianza",
                    "capitulo": int(fila[3] or 1),
                    "fuerza": int(fila[4] or 2),
                    "notas": fila[5] or "",
                })
    finally:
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
