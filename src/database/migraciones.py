import json
import logging
from pathlib import Path
import shutil
import sqlite3
from typing import Callable, List, Optional, Tuple
import uuid

logger = logging.getLogger(__name__)

APP_ID = 1414090324  # 'TINT'
VERSION_ACTUAL = 11


def _columnas_tabla(conn: sqlite3.Connection, tabla: str) -> set[str]:
    filas = conn.execute(f"PRAGMA table_info({tabla});").fetchall()
    return {fila["name"] for fila in filas}


def _mig_1_esquema_base(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS proyecto(
            id TEXT PRIMARY KEY,
            titulo TEXT NOT NULL,
            autor TEXT DEFAULT 'Anónimo',
            genero TEXT,
            meta_palabras INTEGER DEFAULT 60000,
            creado_en DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS documento(
            id TEXT PRIMARY KEY,
            parent_id TEXT,
            tipo TEXT DEFAULT 'capitulo',
            titulo TEXT,
            contenido TEXT DEFAULT '',
            orden INTEGER DEFAULT 0,
            FOREIGN KEY (parent_id) REFERENCES documento(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS configuracion(
            clave TEXT PRIMARY KEY,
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
    )


def _mig_2_notas_papelera_recursos(conn: sqlite3.Connection) -> None:
    cols_doc = _columnas_tabla(conn, "documento")
    if "notas" not in cols_doc:
        conn.execute("ALTER TABLE documento ADD COLUMN notas TEXT DEFAULT '';")
    if "eliminado_en" not in cols_doc:
        conn.execute("ALTER TABLE documento ADD COLUMN eliminado_en TEXT DEFAULT NULL;")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recurso(
            id TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            mime TEXT,
            datos BLOB NOT NULL
        );
        """
    )


def _mig_3_idioma_correccion(conn: sqlite3.Connection) -> None:
    existe_nueva = conn.execute(
        "SELECT 1 FROM configuracion WHERE clave = 'idioma_correccion';"
    ).fetchone()
    if existe_nueva:
        conn.execute("DELETE FROM configuracion WHERE clave = 'idioma_correcion';")
    else:
        conn.execute(
            "UPDATE configuracion SET clave = 'idioma_correccion' WHERE clave = 'idioma_correcion';"
        )


def _mig_4_relaciones_multiples(conn: sqlite3.Connection) -> None:
    cols_rel = _columnas_tabla(conn, "relaciones_personajes")
    if "id" in cols_rel:
        return

    filas = conn.execute(
        "SELECT origen_id, destino_id, tipo, capitulo, fuerza, notas FROM relaciones_personajes;"
    ).fetchall()

    conn.execute("DROP TABLE relaciones_personajes;")
    conn.execute(
        """
        CREATE TABLE relaciones_personajes(
            id TEXT PRIMARY KEY,
            origen_id TEXT NOT NULL,
            destino_id TEXT NOT NULL,
            tipo TEXT DEFAULT 'Alianza',
            capitulo INTEGER DEFAULT 1,
            fuerza INTEGER DEFAULT 2,
            notas TEXT DEFAULT '',
            FOREIGN KEY (origen_id) REFERENCES personajes(id) ON DELETE CASCADE,
            FOREIGN KEY (destino_id) REFERENCES personajes(id) ON DELETE CASCADE
        );
        """
    )
    for f in filas:
        conn.execute(
            """
            INSERT INTO relaciones_personajes(id, origen_id, destino_id, tipo, capitulo, fuerza, notas)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                uuid.uuid4().hex,
                f["origen_id"],
                f["destino_id"],
                f["tipo"],
                f["capitulo"],
                f["fuerza"],
                f["notas"],
            ),
        )


def _mig_5_ids_capitulo_en_grafo(conn: sqlite3.Connection) -> None:
    docs = conn.execute(
        "SELECT id FROM documento WHERE eliminado_en IS NULL ORDER BY orden ASC;"
    ).fetchall()
    mapa_pos_a_id = {idx + 1: d["id"] for idx, d in enumerate(docs)}

    cols_rel = _columnas_tabla(conn, "relaciones_personajes")
    if "capitulo_id" not in cols_rel:
        conn.execute("ALTER TABLE relaciones_personajes ADD COLUMN capitulo_id TEXT DEFAULT '';")

    rels = conn.execute("SELECT id, capitulo, capitulo_id FROM relaciones_personajes;").fetchall()
    for r in rels:
        if r["capitulo_id"]:
            continue
        pos = int(r["capitulo"] or 1)
        cap_id = mapa_pos_a_id.get(pos, "")
        if cap_id:
            conn.execute(
                "UPDATE relaciones_personajes SET capitulo_id = ? WHERE id = ?;",
                (cap_id, r["id"]),
            )

    pjs = conn.execute("SELECT id, primera_aparicion, estados_json FROM personajes;").fetchall()
    for pj in pjs:
        primera_raw = pj["primera_aparicion"]
        nueva_primera = primera_raw
        if isinstance(primera_raw, int) or (isinstance(primera_raw, str) and primera_raw.isdigit()):
            nueva_primera = mapa_pos_a_id.get(int(primera_raw), str(primera_raw))

        estados_raw = pj["estados_json"] or "{}"
        try:
            estados = json.loads(estados_raw)
        except json.JSONDecodeError:
            estados = {}

        nuevos_estados = {}
        if isinstance(estados, dict):
            for k, v in estados.items():
                k_str = str(k)
                if k_str.isdigit():
                    nuevos_estados[mapa_pos_a_id.get(int(k_str), k_str)] = v
                else:
                    nuevos_estados[k_str] = v

        conn.execute(
            "UPDATE personajes SET primera_aparicion = ?, estados_json = ? WHERE id = ?;",
            (nueva_primera, json.dumps(nuevos_estados, ensure_ascii=False), pj["id"]),
        )


def _mig_6_application_id(conn: sqlite3.Connection) -> None:
    conn.execute(f"PRAGMA application_id = {APP_ID};")


def _mig_7_tabla_diario(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS diario(
            fecha TEXT PRIMARY KEY,
            palabras_inicio INTEGER DEFAULT 0,
            palabras_fin INTEGER DEFAULT 0,
            franja_horaria TEXT DEFAULT ''
        );
        """
    )


def _mig_8_estado_y_categoria(conn: sqlite3.Connection) -> None:
    if "estado" not in _columnas_tabla(conn, "documento"):
        conn.execute("ALTER TABLE documento ADD COLUMN estado TEXT NOT NULL DEFAULT 'borrador';")
    if "personajes" in {
        r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    } and "categoria" not in _columnas_tabla(conn, "personajes"):
        conn.execute("ALTER TABLE personajes ADD COLUMN categoria TEXT NOT NULL DEFAULT 'Personaje';")


def _mig_9_alias_y_menciones(conn: sqlite3.Connection) -> None:
    if "personajes" in {
        r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    } and "alias" not in _columnas_tabla(conn, "personajes"):
        conn.execute("ALTER TABLE personajes ADD COLUMN alias TEXT NOT NULL DEFAULT '';")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS menciones(
            personaje_id TEXT NOT NULL,
            capitulo_id TEXT NOT NULL,
            hash_texto TEXT NOT NULL DEFAULT '',
            cantidad INTEGER NOT NULL DEFAULT 0,
            primera_pos INTEGER NOT NULL DEFAULT -1,
            PRIMARY KEY (personaje_id, capitulo_id)
        );
        """
    )


def _mig_10_atributos_y_recurrente(conn: sqlite3.Connection) -> None:
    tablas = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()}
    if "personajes" not in tablas:
        return
    cols = _columnas_tabla(conn, "personajes")
    if "atributos" not in cols:
        conn.execute("ALTER TABLE personajes ADD COLUMN atributos TEXT NOT NULL DEFAULT '{}';")
    if "recurrente" not in cols:
        conn.execute("ALTER TABLE personajes ADD COLUMN recurrente INTEGER NOT NULL DEFAULT 1;")
    if "presencia_manual_json" not in cols:
        conn.execute("ALTER TABLE personajes ADD COLUMN presencia_manual_json TEXT NOT NULL DEFAULT '{}';")

    # Migrar datos heredados de nodos no-Personaje a atributos y notas
    filas = conn.execute(
        "SELECT id, categoria, rol, arquetipo, motivacion, miedo, notas, atributos FROM personajes;"
    ).fetchall()
    for f in filas:
        cat = (f["categoria"] or "Personaje").strip()
        rol = (f["rol"] or "").strip()
        es_rec = 1 if (cat == "Personaje" and rol in ("Protagonista", "Antagonista")) else 0
        try:
            atr = json.loads(f["atributos"] or "{}")
            if not isinstance(atr, dict):
                atr = {}
        except (ValueError, TypeError):
            atr = {}

        notas = (f["notas"] or "").strip()
        if cat != "Personaje":
            extras_notas = []
            for campo, clave_leg, etiq in (
                ("arquetipo", "legado_arquetipo", "Arquetipo"),
                ("motivacion", "legado_motivacion", "Motivación"),
                ("miedo", "legado_miedo", "Miedo"),
            ):
                val = (f[campo] or "").strip()
                if val:
                    atr.setdefault(clave_leg, val)
                    linea = f"{etiq}: {val}"
                    if linea not in notas:
                        extras_notas.append(linea)
            if extras_notas:
                notas = (notas + "\n" if notas else "") + "\n".join(extras_notas)

        conn.execute(
            "UPDATE personajes SET atributos = ?, notas = ?, recurrente = ? WHERE id = ?;",
            (json.dumps(atr, ensure_ascii=False), notas, es_rec, f["id"]),
        )


def _mig_11_tabla_catalogo(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS catalogo (
            tipo TEXT NOT NULL,
            clave TEXT NOT NULL,
            datos_json TEXT NOT NULL,
            orden INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (tipo, clave)
        );
        """
    )
    cant = conn.execute("SELECT COUNT(*) FROM catalogo;").fetchone()[0]
    if cant == 0:
        from src.core.catalogos import catalogos_por_defecto_fabrica

        cat_def = catalogos_por_defecto_fabrica()
        filas = []
        for tipo, items in cat_def.items():
            for orden, item in enumerate(items):
                filas.append((tipo, str(item["clave"]), json.dumps(item, ensure_ascii=False), orden))
        conn.executemany(
            "INSERT OR REPLACE INTO catalogo(tipo, clave, datos_json, orden) VALUES (?, ?, ?, ?);",
            filas,
        )


MIGRACIONES: List[Tuple[int, Callable[[sqlite3.Connection], None]]] = [
    (1, _mig_1_esquema_base),
    (2, _mig_2_notas_papelera_recursos),
    (3, _mig_3_idioma_correccion),
    (4, _mig_4_relaciones_multiples),
    (5, _mig_5_ids_capitulo_en_grafo),
    (6, _mig_6_application_id),
    (7, _mig_7_tabla_diario),
    (8, _mig_8_estado_y_categoria),
    (9, _mig_9_alias_y_menciones),
    (10, _mig_10_atributos_y_recurrente),
    (11, _mig_11_tabla_catalogo),
]


def respaldar_antes_de_migrar(ruta: Path) -> Optional[Path]:
    """Crea un respaldo automático si el archivo tiene una versión de esquema anterior."""
    if not ruta.exists():
        return None
    conn = sqlite3.connect(ruta)
    try:
        version = conn.execute("PRAGMA user_version;").fetchone()[0]
    finally:
        conn.close()

    if version >= VERSION_ACTUAL:
        return None

    respaldo = ruta.with_suffix(".tinta.pre_mig.bak")
    shutil.copy2(ruta, respaldo)
    logger.info("Respaldo previo a migración (v%s -> v%s) creado en: %s", version, VERSION_ACTUAL, respaldo)
    return respaldo


def aplicar_migraciones(conn: sqlite3.Connection) -> int:
    """Aplica todas las migraciones pendientes según PRAGMA user_version."""
    version_actual = conn.execute("PRAGMA user_version;").fetchone()[0]
    for version, fn in MIGRACIONES:
        if version > version_actual:
            logger.info("Aplicando migración v%s", version)
            fn(conn)
            conn.execute(f"PRAGMA user_version = {version};")
            conn.commit()
            version_actual = version
    return version_actual
