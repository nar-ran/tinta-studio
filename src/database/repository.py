import json
import logging
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import uuid

from src.database.db import abrir_conexion
from src.database.migraciones import (
    APP_ID,
    VERSION_ACTUAL,
    aplicar_migraciones,
    respaldar_antes_de_migrar,
)

logger = logging.getLogger(__name__)

TINTA_APPLICATION_ID = APP_ID


_VALIDADOS_TINTA: dict[str, tuple[int, int]] = {}


def validar_archivo_tinta(ruta_bd: str | Path) -> None:
    """Valida en modo solo lectura que el archivo sea un proyecto .tinta válido."""
    ruta = Path(ruta_bd).absolute()
    if not ruta.exists():
        raise FileNotFoundError(f"El archivo no existe: {ruta}")

    try:
        st = ruta.stat()
        clave_ruta = str(ruta)
        firma = (int(st.st_mtime_ns), int(st.st_size))
        if _VALIDADOS_TINTA.get(clave_ruta) == firma:
            return
    except OSError:
        clave_ruta = str(ruta)
        firma = (0, 0)

    with abrir_conexion(ruta, solo_lectura=True) as conn:
        app_id = conn.execute("PRAGMA application_id;").fetchone()[0]
        if app_id == TINTA_APPLICATION_ID:
            if firma[1] > 0:
                _VALIDADOS_TINTA[clave_ruta] = firma
            return
        if app_id == 0:
            tablas = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table';"
                ).fetchall()
            }
            if {"proyecto", "documento"}.issubset(tablas):
                return
        raise ValueError("Este archivo no es un proyecto de Tinta Studio.")


def asegurar_migrado_bd(ruta_bd: str | Path) -> None:
    """Respalda y migra el archivo .tinta si su user_version es menor a VERSION_ACTUAL."""
    ruta = Path(ruta_bd).resolve()
    with abrir_conexion(ruta, solo_lectura=True) as conn:
        version = conn.execute("PRAGMA user_version;").fetchone()[0]
    if version >= VERSION_ACTUAL:
        return

    try:
        respaldar_antes_de_migrar(ruta)
        with abrir_conexion(ruta) as conn:
            aplicar_migraciones(conn)
    except (sqlite3.OperationalError, PermissionError, OSError) as exc:
        logger.warning("No se pudo migrar %s (posiblemente solo lectura): %s", ruta, exc)


def cargar_metadatos_proyecto_bd(ruta_bd: str | Path) -> Dict[str, object]:
    validar_archivo_tinta(ruta_bd)
    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        fila = conn.execute(
            "SELECT id, titulo, autor, genero, meta_palabras FROM proyecto LIMIT 1;"
        ).fetchone()
    if not fila:
        return {"id": "", "titulo": Path(ruta_bd).stem, "autor": "Anónimo", "genero": "Novela", "meta_palabras": 60000}
    return {
        "id": fila["id"],
        "titulo": fila["titulo"] or Path(ruta_bd).stem,
        "autor": fila["autor"] or "Anónimo",
        "genero": fila["genero"] or "Novela",
        "meta_palabras": fila["meta_palabras"] or 60000,
    }


def cargar_proyecto_bd(ruta_bd: str | Path) -> Tuple[List[dict], Dict[str, str]]:
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)

    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(documento);").fetchall()}
        tiene_notas = "notas" in cols
        tiene_eliminado = "eliminado_en" in cols
        tiene_estado = "estado" in cols

        filtro = "WHERE eliminado_en IS NULL " if tiene_eliminado else ""
        select_sql = (
            "SELECT id, tipo, titulo, contenido, "
            + ("notas, " if tiene_notas else "'' AS notas, ")
            + ("estado, " if tiene_estado else "'borrador' AS estado, ")
            + f"orden FROM documento {filtro}ORDER BY orden ASC, rowid ASC;"
        )
        filas_doc = conn.execute(select_sql).fetchall()
        configs = {
            row["clave"]: row["valor"]
            for row in conn.execute("SELECT clave, valor FROM configuracion;").fetchall()
        }

    documentos = []
    for idx, fila in enumerate(filas_doc):
        documentos.append({
            "id": fila["id"],
            "tipo": fila["tipo"] or "capitulo",
            "titulo": fila["titulo"],
            "contenido": fila["contenido"] or "",
            "notas": fila["notas"] or "",
            "estado": fila["estado"] or "borrador",
            "orden": fila["orden"] if fila["orden"] is not None else idx,
            "_sucio": False,
        })

    return documentos, configs


def actualizar_metadatos_proyecto_bd(
    ruta_bd: str | Path,
    titulo: str,
    autor: str,
    genero: str,
    meta_palabras: int,
) -> None:
    """Actualiza título, autor, género y meta de palabras en la tabla proyecto."""
    with abrir_conexion(ruta_bd) as conn:
        conn.execute(
            """
            UPDATE proyecto
            SET titulo = ?, autor = ?, genero = ?, meta_palabras = ?
            WHERE id = (SELECT id FROM proyecto LIMIT 1);
            """,
            (titulo, autor, genero, int(meta_palabras)),
        )
        conn.commit()


def cargar_papelera_bd(ruta_bd: str | Path) -> List[dict]:
    """Carga los capítulos enviados a la papelera (eliminado_en IS NOT NULL)."""
    validar_archivo_tinta(ruta_bd)
    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(documento);").fetchall()}
        if "eliminado_en" not in cols:
            return []
        tiene_notas = "notas" in cols
        filas = conn.execute(
            "SELECT id, tipo, titulo, contenido, "
            + ("notas, " if tiene_notas else "'' AS notas, ")
            + "orden FROM documento WHERE eliminado_en IS NOT NULL ORDER BY eliminado_en DESC, orden ASC;"
        ).fetchall()
    return [
        {
            "id": f["id"],
            "tipo": f["tipo"] or "capitulo",
            "titulo": f["titulo"],
            "contenido": f["contenido"] or "",
            "notas": f["notas"] or "",
            "orden": f["orden"] if f["orden"] is not None else 0,
            "_sucio": False,
        }
        for f in filas
    ]


def _guardar_proyecto_en_conn(
    conn: sqlite3.Connection,
    capitulos: List[dict],
    ultimo_capitulo_id: str | None = None,
    configs_extra: Dict[str, str] | None = None,
    vaciar_papelera: bool = False,
    papelera: List[dict] | None = None,
) -> List[dict]:
    cursor = conn.cursor()
    ids_actuales = [cap["id"] for cap in capitulos]

    if vaciar_papelera:
        if ids_actuales:
            placeholders = ",".join("?" for _ in ids_actuales)
            cursor.execute(
                f"DELETE FROM documento WHERE id NOT IN ({placeholders}) AND eliminado_en IS NOT NULL;",
                ids_actuales,
            )
        else:
            cursor.execute("DELETE FROM documento WHERE eliminado_en IS NOT NULL;")

    if ids_actuales:
        placeholders = ",".join("?" for _ in ids_actuales)
        cursor.execute(
            f"""
            UPDATE documento
            SET eliminado_en = CURRENT_TIMESTAMP
            WHERE tipo IN ('capitulo', 'prologo', 'epilogo')
              AND id NOT IN ({placeholders})
              AND eliminado_en IS NULL;
            """,
            ids_actuales,
        )
    else:
        cursor.execute(
            """
            UPDATE documento
            SET eliminado_en = CURRENT_TIMESTAMP
            WHERE tipo IN ('capitulo', 'prologo', 'epilogo')
              AND eliminado_en IS NULL;
            """
        )

    existentes = {row["id"] for row in cursor.execute("SELECT id FROM documento;").fetchall()}
    limpiados: List[dict] = []
    for cap in capitulos:
        if cap["id"] in existentes and not cap.get("_sucio", True):
            continue
        cursor.execute(
            """
            INSERT INTO documento(id, tipo, titulo, contenido, notas, orden, estado, eliminado_en)
            VALUES(?, ?, ?, ?, ?, ?, ?, NULL)
            ON CONFLICT(id) DO UPDATE SET
                tipo = excluded.tipo,
                titulo = excluded.titulo,
                contenido = excluded.contenido,
                notas = excluded.notas,
                orden = excluded.orden,
                estado = excluded.estado,
                eliminado_en = NULL;
            """,
            (
                cap["id"],
                cap.get("tipo", "capitulo"),
                cap["titulo"],
                cap.get("contenido", ""),
                cap.get("notas", ""),
                cap.get("orden", 0),
                cap.get("estado", "borrador") or "borrador",
            ),
        )
        limpiados.append(cap)

    if papelera and not vaciar_papelera:
        for cap in papelera:
            cursor.execute(
                """
                INSERT INTO documento(id, tipo, titulo, contenido, notas, orden, eliminado_en)
                VALUES(?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    tipo = excluded.tipo,
                    titulo = excluded.titulo,
                    contenido = excluded.contenido,
                    notas = excluded.notas,
                    orden = excluded.orden,
                    eliminado_en = COALESCE(documento.eliminado_en, CURRENT_TIMESTAMP);
                """,
                (
                    cap["id"],
                    cap.get("tipo", "capitulo"),
                    cap["titulo"],
                    cap.get("contenido", ""),
                    cap.get("notas", ""),
                    cap.get("orden", 0),
                ),
            )

    pares_config: Dict[str, str] = {}
    if ultimo_capitulo_id:
        pares_config["ultimo_capitulo_abierto"] = ultimo_capitulo_id
    if configs_extra:
        pares_config.update(configs_extra)

    for clave, valor in pares_config.items():
        cursor.execute(
            """
            INSERT INTO configuracion(clave, valor) VALUES(?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor;
            """,
            (clave, str(valor)),
        )
    cursor.execute("DELETE FROM configuracion WHERE clave = 'pagina_margenes';")
    return limpiados


def _guardar_recursos_en_conn(conn: sqlite3.Connection, recursos: List[dict] | None) -> None:
    cursor = conn.cursor()
    docs_html = [row["contenido"] or "" for row in cursor.execute("SELECT contenido FROM documento;").fetchall()]
    todo_html = "\n".join(docs_html)

    for rec in recursos or []:
        rec_id = rec.get("id")
        datos = rec.get("datos")
        if not rec_id or not datos:
            continue
        es_ocr = str(rec.get("nombre", "")).startswith("ocr_")
        if not es_ocr and f"tinta://recurso/{rec_id}" not in todo_html:
            continue
        cursor.execute(
            """
            INSERT INTO recurso(id, nombre, mime, datos) VALUES(?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET nombre = excluded.nombre, mime = excluded.mime, datos = excluded.datos;
            """,
            (rec_id, rec.get("nombre", ""), rec.get("mime", "image/png"), sqlite3.Binary(datos)),
        )

    existentes = [(row["id"], row["nombre"] or "") for row in cursor.execute("SELECT id, nombre FROM recurso;").fetchall()]
    no_usados = [
        rid for rid, nom in existentes
        if not nom.startswith("ocr_") and f"tinta://recurso/{rid}" not in todo_html
    ]
    if no_usados:
        placeholders = ",".join("?" for _ in no_usados)
        cursor.execute(f"DELETE FROM recurso WHERE id IN ({placeholders});", no_usados)


def _guardar_grafo_en_conn(conn: sqlite3.Connection, personajes: List[dict], relaciones: List[dict]) -> None:
    cursor = conn.cursor()
    ids_pj = [p["id"] for p in personajes]
    if ids_pj:
        placeholders = ",".join("?" for _ in ids_pj)
        cursor.execute(f"DELETE FROM personajes WHERE id NOT IN ({placeholders});", ids_pj)
    else:
        cursor.execute("DELETE FROM personajes;")

    for p in personajes:
        estados_json = json.dumps(
            {str(k): v for k, v in (p.get("estados_por_capitulo") or {}).items()},
            ensure_ascii=False,
        )
        cursor.execute(
            """
            INSERT INTO personajes(
                id, nombre, rol, color, arquetipo, motivacion, miedo,
                primera_aparicion, estado_vital, estados_json, notas, categoria, alias,
                atributos, recurrente, presencia_manual_json, pos_x, pos_y
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                nombre = excluded.nombre,
                rol = excluded.rol,
                color = excluded.color,
                arquetipo = excluded.arquetipo,
                motivacion = excluded.motivacion,
                miedo = excluded.miedo,
                primera_aparicion = excluded.primera_aparicion,
                estado_vital = excluded.estado_vital,
                estados_json = excluded.estados_json,
                notas = excluded.notas,
                categoria = excluded.categoria,
                alias = excluded.alias,
                atributos = excluded.atributos,
                recurrente = excluded.recurrente,
                presencia_manual_json = excluded.presencia_manual_json,
                pos_x = excluded.pos_x,
                pos_y = excluded.pos_y;
            """,
            (
                p["id"],
                p["nombre"],
                p.get("rol", "Aliado"),
                p.get("color", "green"),
                p.get("arquetipo", ""),
                p.get("motivacion", ""),
                p.get("miedo", ""),
                str(p.get("primera_aparicion", 1)),
                p.get("estado_vital", "Vivo"),
                estados_json,
                p.get("notas", ""),
                p.get("categoria", "Personaje"),
                p.get("alias", ""),
                json.dumps(p.get("atributos") or {}, ensure_ascii=False),
                1 if p.get("recurrente", True) else 0,
                json.dumps(p.get("presencia_manual") or {}, ensure_ascii=False),
                p.get("x"),
                p.get("y"),
            ),
        )

    ids_rel = [r.get("id") for r in relaciones if r.get("id")]
    if ids_rel:
        placeholders = ",".join("?" for _ in ids_rel)
        cursor.execute(f"DELETE FROM relaciones_personajes WHERE id NOT IN ({placeholders});", ids_rel)
    else:
        cursor.execute("DELETE FROM relaciones_personajes;")

    for r in relaciones:
        rel_id = r.get("id") or uuid.uuid4().hex
        r["id"] = rel_id
        cursor.execute(
            """
            INSERT INTO relaciones_personajes(
                id, origen_id, destino_id, tipo, capitulo, capitulo_id, fuerza, notas
            ) VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                origen_id = excluded.origen_id,
                destino_id = excluded.destino_id,
                tipo = excluded.tipo,
                capitulo = excluded.capitulo,
                capitulo_id = excluded.capitulo_id,
                fuerza = excluded.fuerza,
                notas = excluded.notas;
            """,
            (
                rel_id,
                r["origen"],
                r["destino"],
                r.get("tipo", "Alianza"),
                int(r.get("capitulo", 1)),
                r.get("capitulo_id", ""),
                int(r.get("fuerza", 2)),
                r.get("notas", ""),
            ),
        )


def _registrar_diario_en_conn(
    conn: sqlite3.Connection,
    fecha_iso: str,
    palabras_actuales: int,
    franja_horaria: str = "",
) -> None:
    fila = conn.execute(
        "SELECT palabras_inicio, franja_horaria FROM diario WHERE fecha = ?;",
        (fecha_iso,),
    ).fetchone()
    if fila is None:
        conn.execute(
            "INSERT INTO diario(fecha, palabras_inicio, palabras_fin, franja_horaria) VALUES(?, ?, ?, ?);",
            (fecha_iso, palabras_actuales, palabras_actuales, franja_horaria),
        )
    else:
        conn.execute(
            """
            UPDATE diario
            SET palabras_fin = ?,
                franja_horaria = CASE WHEN ? != '' THEN ? ELSE franja_horaria END
            WHERE fecha = ?;
            """,
            (palabras_actuales, franja_horaria, franja_horaria, fecha_iso),
        )


def guardar_todo_atomico_bd(
    ruta_bd: str | Path,
    capitulos: List[dict],
    personajes: List[dict],
    relaciones: List[dict],
    recursos: List[dict] | None = None,
    ultimo_capitulo_id: str | None = None,
    configs_extra: Dict[str, str] | None = None,
    diario_hoy: Tuple[str, int, str] | None = None,
    vaciar_papelera: bool = False,
    papelera: List[dict] | None = None,
) -> None:
    """Guarda capítulos, recursos, grafo, configuración y diario en una única transacción atómica."""
    with abrir_conexion(ruta_bd) as conn:
        conn.execute("BEGIN IMMEDIATE;")
        try:
            limpiados = _guardar_proyecto_en_conn(
                conn,
                capitulos=capitulos,
                ultimo_capitulo_id=ultimo_capitulo_id,
                configs_extra=configs_extra,
                vaciar_papelera=vaciar_papelera,
                papelera=papelera,
            )
            _guardar_recursos_en_conn(conn, recursos)
            _guardar_grafo_en_conn(conn, personajes, relaciones)
            if diario_hoy is not None:
                _registrar_diario_en_conn(conn, diario_hoy[0], diario_hoy[1], diario_hoy[2])
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    for cap in limpiados:
        cap["_sucio"] = False


def guardar_proyecto_bd(
    ruta_bd: str | Path,
    capitulos: List[dict],
    ultimo_capitulo_id: str | None = None,
    configs_extra: Dict[str, str] | None = None,
) -> None:
    with abrir_conexion(ruta_bd) as conn:
        conn.execute("BEGIN IMMEDIATE;")
        try:
            limpiados = _guardar_proyecto_en_conn(conn, capitulos, ultimo_capitulo_id, configs_extra)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    for cap in limpiados:
        cap["_sucio"] = False


def guardar_recurso_bd(ruta_bd: str | Path, recurso_id: str, nombre: str, mime: str, datos: bytes) -> None:
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd) as conn:
        conn.execute(
            """
            INSERT INTO recurso(id, nombre, mime, datos) VALUES(?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET nombre = excluded.nombre, mime = excluded.mime, datos = excluded.datos;
            """,
            (recurso_id, nombre, mime, sqlite3.Binary(datos)),
        )
        conn.commit()


def cargar_recursos_bd(ruta_bd: str | Path) -> List[dict]:
    validar_archivo_tinta(ruta_bd)
    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        tablas = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        if "recurso" not in tablas:
            return []
        filas = conn.execute("SELECT id, nombre, mime, datos FROM recurso;").fetchall()
        return [
            {
                "id": f["id"],
                "nombre": f["nombre"],
                "mime": f["mime"] or "",
                "datos": bytes(f["datos"]),
            }
            for f in filas
        ]


def cargar_grafo_bd(ruta_bd: str | Path) -> Tuple[List[dict], List[dict]]:
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)

    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        tablas = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        if "personajes" not in tablas:
            return [], []

        cols_pj = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(personajes);").fetchall()
        }
        tiene_estados_json = "estados_json" in cols_pj
        tiene_categoria = "categoria" in cols_pj
        tiene_alias = "alias" in cols_pj
        tiene_atributos = "atributos" in cols_pj
        tiene_recurrente = "recurrente" in cols_pj
        tiene_presencia = "presencia_manual_json" in cols_pj
        select_cols = (
            "id, nombre, rol, color, arquetipo, motivacion, miedo, "
            "primera_aparicion, estado_vital, "
            + ("estados_json, " if tiene_estados_json else "'{}' AS estados_json, ")
            + ("categoria, " if tiene_categoria else "'Personaje' AS categoria, ")
            + ("alias, " if tiene_alias else "'' AS alias, ")
            + ("atributos, " if tiene_atributos else "'{}' AS atributos, ")
            + ("recurrente, " if tiene_recurrente else "1 AS recurrente, ")
            + ("presencia_manual_json, " if tiene_presencia else "'{}' AS presencia_manual_json, ")
            + "notas, pos_x, pos_y"
        )
        personajes = []
        for fila in conn.execute(f"SELECT {select_cols} FROM personajes;").fetchall():
            estados_dict = {}
            try:
                raw = json.loads(fila["estados_json"] or "{}")
                if isinstance(raw, dict):
                    estados_dict = {str(k): v for k, v in raw.items()}
            except (json.JSONDecodeError, TypeError):
                logger.warning("estados_json inválido para personaje %s", fila["id"])

            try:
                atr_dict = json.loads(fila["atributos"] or "{}")
                if not isinstance(atr_dict, dict):
                    atr_dict = {}
            except (json.JSONDecodeError, TypeError):
                atr_dict = {}
            try:
                pres_dict = json.loads(fila["presencia_manual_json"] or "{}")
                if not isinstance(pres_dict, dict):
                    pres_dict = {}
            except (json.JSONDecodeError, TypeError):
                pres_dict = {}

            primera = fila["primera_aparicion"]
            if primera is None or primera == "":
                primera = 1
            personajes.append({
                "id": fila["id"],
                "nombre": fila["nombre"],
                "rol": fila["rol"] or "Aliado",
                "color": fila["color"] or "green",
                "arquetipo": fila["arquetipo"] or "",
                "motivacion": fila["motivacion"] or "",
                "miedo": fila["miedo"] or "",
                "primera_aparicion": primera,
                "estado_vital": fila["estado_vital"] or "Vivo",
                "estados_por_capitulo": estados_dict,
                "notas": fila["notas"] or "",
                "categoria": fila["categoria"] or "Personaje",
                "alias": fila["alias"] or "",
                "atributos": atr_dict,
                "recurrente": bool(fila["recurrente"]),
                "presencia_manual": pres_dict,
                "x": fila["pos_x"],
                "y": fila["pos_y"],
            })

        relaciones = []
        if "relaciones_personajes" in tablas:
            cols_rel = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(relaciones_personajes);").fetchall()
            }
            tiene_id = "id" in cols_rel
            tiene_cap_id = "capitulo_id" in cols_rel
            sql_rel = (
                "SELECT "
                + ("id, " if tiene_id else "'' AS id, ")
                + "origen_id, destino_id, tipo, capitulo, "
                + ("capitulo_id, " if tiene_cap_id else "'' AS capitulo_id, ")
                + "fuerza, notas FROM relaciones_personajes;"
            )
            for fila in conn.execute(sql_rel).fetchall():
                relaciones.append({
                    "id": fila["id"] or uuid.uuid4().hex,
                    "origen": fila["origen_id"],
                    "destino": fila["destino_id"],
                    "tipo": fila["tipo"] or "Alianza",
                    "capitulo": int(fila["capitulo"] or 1),
                    "capitulo_id": fila["capitulo_id"] or "",
                    "fuerza": int(fila["fuerza"] or 2),
                    "notas": fila["notas"] or "",
                })

    return personajes, relaciones


def guardar_grafo_bd(ruta_bd: str | Path, personajes: List[dict], relaciones: List[dict]) -> None:
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd) as conn:
        cursor = conn.cursor()

        ids_pj = [p["id"] for p in personajes]
        if ids_pj:
            placeholders = ",".join("?" for _ in ids_pj)
            cursor.execute(f"DELETE FROM personajes WHERE id NOT IN ({placeholders});", ids_pj)
        else:
            cursor.execute("DELETE FROM personajes;")

        for p in personajes:
            estados_json = json.dumps(
                {str(k): v for k, v in (p.get("estados_por_capitulo") or {}).items()},
                ensure_ascii=False,
            )
            cursor.execute(
                """
                INSERT INTO personajes(
                    id, nombre, rol, color, arquetipo, motivacion, miedo,
                    primera_aparicion, estado_vital, estados_json, notas, categoria, alias,
                    atributos, recurrente, presencia_manual_json, pos_x, pos_y
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    nombre = excluded.nombre,
                    rol = excluded.rol,
                    color = excluded.color,
                    arquetipo = excluded.arquetipo,
                    motivacion = excluded.motivacion,
                    miedo = excluded.miedo,
                    primera_aparicion = excluded.primera_aparicion,
                    estado_vital = excluded.estado_vital,
                    estados_json = excluded.estados_json,
                    notas = excluded.notas,
                    categoria = excluded.categoria,
                    alias = excluded.alias,
                    atributos = excluded.atributos,
                    recurrente = excluded.recurrente,
                    presencia_manual_json = excluded.presencia_manual_json,
                    pos_x = excluded.pos_x,
                    pos_y = excluded.pos_y;
                """,
                (
                    p["id"],
                    p["nombre"],
                    p.get("rol", "Aliado"),
                    p.get("color", "green"),
                    p.get("arquetipo", ""),
                    p.get("motivacion", ""),
                    p.get("miedo", ""),
                    str(p.get("primera_aparicion", 1)),
                    p.get("estado_vital", "Vivo"),
                    estados_json,
                    p.get("notas", ""),
                    p.get("categoria", "Personaje"),
                    p.get("alias", ""),
                    json.dumps(p.get("atributos") or {}, ensure_ascii=False),
                    1 if p.get("recurrente", True) else 0,
                    json.dumps(p.get("presencia_manual") or {}, ensure_ascii=False),
                    p.get("x"),
                    p.get("y"),
                ),
            )

        ids_rel = [r.get("id") for r in relaciones if r.get("id")]
        if ids_rel:
            placeholders = ",".join("?" for _ in ids_rel)
            cursor.execute(
                f"DELETE FROM relaciones_personajes WHERE id NOT IN ({placeholders});",
                ids_rel,
            )
        else:
            cursor.execute("DELETE FROM relaciones_personajes;")

        for r in relaciones:
            rel_id = r.get("id") or uuid.uuid4().hex
            r["id"] = rel_id
            cursor.execute(
                """
                INSERT INTO relaciones_personajes(
                    id, origen_id, destino_id, tipo, capitulo, capitulo_id, fuerza, notas
                ) VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    origen_id = excluded.origen_id,
                    destino_id = excluded.destino_id,
                    tipo = excluded.tipo,
                    capitulo = excluded.capitulo,
                    capitulo_id = excluded.capitulo_id,
                    fuerza = excluded.fuerza,
                    notas = excluded.notas;
                """,
                (
                    rel_id,
                    r["origen"],
                    r["destino"],
                    r.get("tipo", "Alianza"),
                    int(r.get("capitulo", 1)),
                    r.get("capitulo_id", ""),
                    int(r.get("fuerza", 2)),
                    r.get("notas", ""),
                ),
            )

        conn.commit()


def registrar_diario_bd(
    ruta_bd: str | Path,
    fecha_iso: str,
    palabras_actuales: int,
    franja_horaria: str = "",
) -> None:
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd) as conn:
        fila = conn.execute(
            "SELECT palabras_inicio, franja_horaria FROM diario WHERE fecha = ?;",
            (fecha_iso,),
        ).fetchone()
        if fila is None:
            conn.execute(
                """
                INSERT INTO diario(fecha, palabras_inicio, palabras_fin, franja_horaria)
                VALUES(?, ?, ?, ?);
                """,
                (fecha_iso, palabras_actuales, palabras_actuales, franja_horaria),
            )
        else:
            conn.execute(
                """
                UPDATE diario
                SET palabras_fin = ?,
                    franja_horaria = CASE WHEN ? != '' THEN ? ELSE franja_horaria END
                WHERE fecha = ?;
                """,
                (palabras_actuales, franja_horaria, franja_horaria, fecha_iso),
            )
        conn.commit()


def cargar_diario_bd(ruta_bd: str | Path) -> List[dict]:
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        tablas = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        if "diario" not in tablas:
            return []
        filas = conn.execute(
            "SELECT fecha, palabras_inicio, palabras_fin, franja_horaria FROM diario ORDER BY fecha ASC;"
        ).fetchall()
        return [
            {
                "fecha": f["fecha"],
                "palabras_inicio": int(f["palabras_inicio"] or 0),
                "palabras_fin": int(f["palabras_fin"] or 0),
                "franja_horaria": f["franja_horaria"] or "",
            }
            for f in filas
        ]


def guardar_clave_config_bd(ruta_bd: str | Path, clave: str, valor: str) -> None:
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO configuracion (clave, valor) VALUES (?, ?);",
            (clave, valor),
        )
        conn.commit()


def cargar_clave_config_bd(ruta_bd: str | Path, clave: str, defecto: str = "") -> str:
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        row = conn.execute("SELECT valor FROM configuracion WHERE clave = ?;", (clave,)).fetchone()
        return str(row["valor"]) if row and row["valor"] is not None else defecto


def cargar_menciones_bd(ruta_bd: str | Path) -> list[dict]:
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd, solo_lectura=True) as conn:
        tablas = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()}
        if "menciones" not in tablas:
            return []
        filas = conn.execute(
            "SELECT personaje_id, capitulo_id, hash_texto, cantidad, primera_pos FROM menciones;"
        ).fetchall()
        return [
            {
                "personaje_id": f["personaje_id"],
                "capitulo_id": f["capitulo_id"],
                "hash_texto": f["hash_texto"] or "",
                "cantidad": int(f["cantidad"] or 0),
                "primera_pos": int(f["primera_pos"] if f["primera_pos"] is not None else -1),
            }
            for f in filas
        ]


def guardar_menciones_bd(ruta_bd: str | Path, filas: list[dict]) -> None:
    if not filas:
        return
    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO menciones(personaje_id, capitulo_id, hash_texto, cantidad, primera_pos)
            VALUES (?, ?, ?, ?, ?);
            """,
            [
                (
                    str(f["personaje_id"]),
                    str(f["capitulo_id"]),
                    str(f.get("hash_texto", "")),
                    int(f.get("cantidad", 0)),
                    int(f.get("primera_pos", -1)),
                )
                for f in filas
            ],
        )
        conn.commit()


def cargar_catalogos_bd(ruta_bd: str | Path) -> dict[str, list[dict]]:
    from src.core.catalogos import catalogos_por_defecto_fabrica, normalizar_catalogos

    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    with abrir_conexion(ruta_bd) as conn:
        filas = conn.execute(
            "SELECT tipo, clave, datos_json, orden FROM catalogo ORDER BY tipo, orden ASC;"
        ).fetchall()
    if not filas:
        return catalogos_por_defecto_fabrica()
    agrupado: dict[str, list[dict]] = {"rol": [], "vinculo": [], "seccion": []}
    for f in filas:
        tipo = str(f["tipo"])
        if tipo not in agrupado:
            continue
        try:
            dato = json.loads(f["datos_json"])
            if isinstance(dato, dict):
                dato.setdefault("clave", f["clave"])
                agrupado[tipo].append(dato)
        except (ValueError, TypeError):
            pass
    return normalizar_catalogos(agrupado)


def guardar_catalogos_bd(ruta_bd: str | Path, catalogos: dict[str, list[dict]]) -> None:
    from src.core.catalogos import normalizar_catalogos

    validar_archivo_tinta(ruta_bd)
    asegurar_migrado_bd(ruta_bd)
    norm = normalizar_catalogos(catalogos)
    filas = []
    for tipo in ("rol", "vinculo", "seccion"):
        for orden, item in enumerate(norm[tipo]):
            filas.append((tipo, str(item["clave"]), json.dumps(item, ensure_ascii=False), orden))
    with abrir_conexion(ruta_bd) as conn:
        conn.execute("DELETE FROM catalogo;")
        conn.executemany(
            "INSERT OR REPLACE INTO catalogo(tipo, clave, datos_json, orden) VALUES (?, ?, ?, ?);",
            filas,
        )
        conn.commit()
