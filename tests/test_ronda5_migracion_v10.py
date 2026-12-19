"""Prueba de ida y vuelta de la migración v8 -> v10 (R5-07 / R5-08)."""

import json
import sqlite3

from src.core.menciones_service import alias_por_defecto, lista_alias_personaje
from src.core.modelo import ProyectoService
from src.database.connection import abrir_conexion
from src.database.repository import asegurar_migrado_bd
from src.database.migraciones import APP_ID, VERSION_ACTUAL


def _crear_bd_v8(ruta) -> None:
    with sqlite3.connect(ruta) as conn:
        conn.execute(f"PRAGMA application_id = {APP_ID};")
        conn.execute("PRAGMA user_version = 8;")
        conn.executescript(
            """
            CREATE TABLE proyecto(
                id TEXT PRIMARY KEY, titulo TEXT, autor TEXT, genero TEXT, meta_palabras INTEGER DEFAULT 60000
            );
            CREATE TABLE documento(
                id TEXT PRIMARY KEY, orden INTEGER, tipo TEXT, titulo TEXT,
                contenido TEXT, notas TEXT, palabras INTEGER DEFAULT 0,
                eliminado_en TEXT, estado TEXT DEFAULT 'borrador'
            );
            CREATE TABLE configuracion(clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
            CREATE TABLE personajes(
                id TEXT PRIMARY KEY, nombre TEXT NOT NULL, rol TEXT DEFAULT 'Aliado',
                color TEXT DEFAULT 'green', arquetipo TEXT DEFAULT '', motivacion TEXT DEFAULT '',
                miedo TEXT DEFAULT '', primera_aparicion TEXT DEFAULT 'cap_1',
                estado_vital TEXT DEFAULT 'Vivo', estados_json TEXT DEFAULT '{}',
                notas TEXT DEFAULT '', categoria TEXT NOT NULL DEFAULT 'Personaje',
                pos_x REAL, pos_y REAL
            );
            CREATE TABLE relaciones_personajes(
                id TEXT PRIMARY KEY, origen_id TEXT, destino_id TEXT, tipo TEXT,
                capitulo INTEGER DEFAULT 1, capitulo_id TEXT DEFAULT '', fuerza INTEGER DEFAULT 2, notas TEXT DEFAULT ''
            );
            CREATE TABLE recurso(id TEXT PRIMARY KEY, nombre TEXT, mime TEXT, datos BLOB);
            CREATE TABLE diario(fecha TEXT, palabras_inicio INTEGER, palabras_fin INTEGER, franja_horaria TEXT, PRIMARY KEY(fecha));
            """
        )
        conn.execute("INSERT INTO proyecto VALUES ('p1', 'Libro v8', 'Autora', 'Novela', 60000);")
        conn.execute("INSERT INTO documento VALUES ('cap_1', 0, 'capitulo', 'Cap 1', '<p>Nueva Orleans</p>', '', 2, NULL, 'borrador');")
        conn.execute(
            "INSERT INTO personajes VALUES ('pj_1', 'Lyra', 'Protagonista', 'gold', '', '', '', 'cap_1', 'Vivo', '{}', '', 'Personaje', 10, 20);"
        )
        conn.execute(
            "INSERT INTO personajes VALUES ('lug_1', 'Nueva Orleans', 'Aliado', 'blue', 'Ciudad', 'Puerto', 'Inundación', 'cap_1', 'Vivo', '{}', 'Nota previa', 'Lugar', 30, 40);"
        )
        conn.commit()


def test_r5_migracion_v8_a_v10_ida_y_vuelta(tmp_path):
    db = tmp_path / "copia_v8.tinta"
    _crear_bd_v8(db)
    asegurar_migrado_bd(db)

    with abrir_conexion(db) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == VERSION_ACTUAL
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(personajes);").fetchall()}
        assert {"alias", "atributos", "recurrente", "presencia_manual_json"} <= cols

    svc = ProyectoService()
    proy = svc.cargar(db)
    assert proy.estructura_libro == "continua"

    pjs = {p["id"]: p for p in proy.personajes}
    lug = pjs["lug_1"]
    assert lug["atributos"]["legado_arquetipo"] == "Ciudad"
    assert lug["atributos"]["legado_motivacion"] == "Puerto"
    assert lug["atributos"]["legado_miedo"] == "Inundación"
    assert "Arquetipo: Ciudad" in lug["notas"]
    assert pjs["pj_1"]["recurrente"] is True
    assert lug["recurrente"] is False

    # Alias de "Nueva Orleans" (tanto como Lugar como Personaje) no genera "Nueva"
    assert lista_alias_personaje(lug) == ["Nueva Orleans"]
    assert alias_por_defecto("Nueva Orleans", "", "Personaje") == "Nueva Orleans"

    # Ida y vuelta: modificar atributos, presencia_manual y estructura_libro, guardar y reabrir
    lug["atributos"]["tipo"] = "Ciudad"
    lug["atributos"]["epoca"] = "1879"
    pjs["pj_1"]["presencia_manual"] = {"incluir": ["cap_1"], "excluir": []}
    svc.guardar(
        db,
        proy.capitulos,
        list(pjs.values()),
        proy.relaciones,
        proy.recursos,
        configs_extra={"estructura_libro": "episodica"},
    )

    proy2 = svc.cargar(db)
    assert proy2.estructura_libro == "episodica"
    pjs2 = {p["id"]: p for p in proy2.personajes}
    assert pjs2["lug_1"]["atributos"]["epoca"] == "1879"
    assert pjs2["pj_1"]["presencia_manual"] == {"incluir": ["cap_1"], "excluir": []}
    with sqlite3.connect(db) as conn:
        raw_atr = conn.execute("SELECT atributos FROM personajes WHERE id='lug_1';").fetchone()[0]
        assert json.loads(raw_atr)["tipo"] == "Ciudad"
