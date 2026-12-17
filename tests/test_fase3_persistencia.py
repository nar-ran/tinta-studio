import json
import sqlite3
from pathlib import Path
from PySide6.QtCore import QStandardPaths

from src.core import history_manager
from src.core.narrative_graph import NarrativeGraph
from src.database.connection import crear_nuevo_proyecto
from src.database.db import abrir_conexion
from src.database.migraciones import VERSION_ACTUAL
from src.database.repository import (
    cargar_grafo_bd,
    cargar_metadatos_proyecto_bd,
    cargar_proyecto_bd,
    guardar_grafo_bd,
    guardar_proyecto_bd,
)
from src.ui.launcher_dialog import LauncherDialog


def test_3_1_abrir_conexion_foreign_keys_y_cierre_en_excepcion(tmp_path):
    db = tmp_path / "fk.tinta"
    crear_nuevo_proyecto(db, "FK Test")

    try:
        with abrir_conexion(db) as conn:
            fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
            jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            assert fk == 1
            assert jm.lower() == "wal"
            assert conn.row_factory is sqlite3.Row
            raise RuntimeError("Fallo simulado")
    except RuntimeError:
        pass

    # La conexión debe haber quedado cerrada
    try:
        conn.execute("SELECT 1;")
        assert False, "La conexión no se cerró tras excepción"
    except sqlite3.ProgrammingError:
        pass


def test_3_2_migracion_proyecto_antiguo_sin_perder_datos(tmp_path):
    db = tmp_path / "antiguo.tinta"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        PRAGMA user_version = 0;
        CREATE TABLE proyecto(
            id TEXT PRIMARY KEY,
            titulo TEXT NOT NULL,
            autor TEXT DEFAULT 'Anónimo',
            genero TEXT,
            meta_palabras INTEGER DEFAULT 60000,
            creado_en DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE documento(
            id TEXT PRIMARY KEY,
            parent_id TEXT,
            tipo TEXT DEFAULT 'capitulo',
            titulo TEXT,
            contenido TEXT DEFAULT '',
            orden INTEGER DEFAULT 0
        );
        CREATE TABLE configuracion(clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
        CREATE TABLE personajes(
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
        CREATE TABLE relaciones_personajes(
            origen_id TEXT NOT NULL,
            destino_id TEXT NOT NULL,
            tipo TEXT DEFAULT 'Alianza',
            capitulo INTEGER DEFAULT 1,
            fuerza INTEGER DEFAULT 2,
            notas TEXT DEFAULT '',
            PRIMARY KEY (origen_id, destino_id)
        );
        INSERT INTO proyecto(id, titulo, autor, genero) VALUES('p1', 'Vieja Obra', 'Ana', 'Fantasía');
        INSERT INTO documento(id, tipo, titulo, contenido, orden) VALUES('doc1', 'capitulo', 'Cap 1', '<p>Texto</p>', 1);
        INSERT INTO documento(id, tipo, titulo, contenido, orden) VALUES('doc2', 'capitulo', 'Cap 2', '<p>Más</p>', 2);
        INSERT INTO configuracion(clave, valor) VALUES('idioma_correcion', 'es_ES');
        INSERT INTO personajes(id, nombre, primera_aparicion, estados_json) VALUES('pj1', 'Hero', 2, '{"2": "Vivo"}');
        INSERT INTO personajes(id, nombre, primera_aparicion, estados_json) VALUES('pj2', 'Villain', 1, '{"1": "Vivo"}');
        INSERT INTO relaciones_personajes(origen_id, destino_id, tipo, capitulo) VALUES('pj1', 'pj2', 'Rivalidad', 2);
        """
    )
    conn.commit()
    conn.close()

    docs, configs = cargar_proyecto_bd(db)
    pjs, rels = cargar_grafo_bd(db)

    assert len(docs) == 2
    assert docs[0]["titulo"] == "Cap 1"
    assert "idioma_correccion" in configs
    assert "idioma_correcion" not in configs
    assert db.with_suffix(".tinta.pre_mig.bak").exists()

    with abrir_conexion(db, solo_lectura=True) as c_ver:
        assert c_ver.execute("PRAGMA user_version;").fetchone()[0] == VERSION_ACTUAL

    pj1 = next(p for p in pjs if p["id"] == "pj1")
    assert pj1["primera_aparicion"] == "doc2"
    assert rels[0]["capitulo_id"] == "doc2"


def test_3_3_guardado_incremental_y_borrado_logico(tmp_path):
    db = tmp_path / "inc.tinta"
    crear_nuevo_proyecto(db, "Incremental")
    docs, _ = cargar_proyecto_bd(db)
    docs.append({
        "id": "doc_2",
        "tipo": "capitulo",
        "titulo": "Cap 2",
        "contenido": "<p>Dos</p>",
        "notas": "",
        "orden": 2,
        "_sucio": True,
    })
    guardar_proyecto_bd(db, docs)

    # Eliminar doc_2 de la lista y guardar: debe hacer borrado lógico
    guardar_proyecto_bd(db, [docs[0]])
    docs_activos, _ = cargar_proyecto_bd(db)
    assert len(docs_activos) == 1
    with abrir_conexion(db, solo_lectura=True) as conn:
        fila = conn.execute("SELECT eliminado_en FROM documento WHERE id = 'doc_2';").fetchone()
        assert fila["eliminado_en"] is not None


def test_3_4_y_3_5_relaciones_multiples_y_reordenamiento_por_id(tmp_path):
    db = tmp_path / "multi.tinta"
    crear_nuevo_proyecto(db, "Multi")

    grafo = NarrativeGraph()
    grafo.establecer_orden_capitulos(["c1", "c2", "c3"])
    grafo.agregar_personaje(id="a", nombre="Ana", primera_aparicion="c1")
    grafo.agregar_personaje(id="b", nombre="Beto", primera_aparicion="c1")
    grafo.agregar_relacion(origen="a", destino="b", tipo="Alianza", capitulo=1, capitulo_id="c1")
    grafo.agregar_relacion(origen="a", destino="b", tipo="Traición", capitulo=3, capitulo_id="c3")

    guardar_grafo_bd(db, grafo.obtener_todos_los_personajes(), grafo.obtener_todas_las_relaciones())
    pjs, rels = cargar_grafo_bd(db)
    assert len(rels) == 2

    grafo2 = NarrativeGraph()
    grafo2.establecer_orden_capitulos(["c1", "c2", "c3"])
    for p in pjs:
        grafo2.agregar_personaje(**p)
    for r in rels:
        grafo2.agregar_relacion(**r)

    _, act_1, _ = grafo2.filtrar_por_capitulo(1)
    _, act_3, _ = grafo2.filtrar_por_capitulo(3)
    assert act_1[0]["tipo"] == "Alianza"
    assert act_3[0]["tipo"] == "Traición"

    # Reordenar capítulos: c3 pasa a posición 2
    grafo2.establecer_orden_capitulos(["c1", "c3", "c2"])
    _, act_2, _ = grafo2.filtrar_por_capitulo(2)
    assert act_2[0]["tipo"] == "Traición"


def test_3_6_estado_vital_antes_de_aparecer_y_cronologico():
    grafo = NarrativeGraph()
    grafo.establecer_orden_capitulos(["c1", "c2", "c3"])
    grafo.agregar_personaje(id="a", nombre="Ana", primera_aparicion="c2")

    est_1, cap_1 = grafo.obtener_estado_en_capitulo("a", 1)
    assert est_1 is None and cap_1 is None

    # Editar primero cap 3 (Fallecido) y luego cap 2 (Vivo): cronológicamente último es Fallecido
    grafo.establecer_estado_en_capitulo("a", "c3", "Fallecido")
    grafo.establecer_estado_en_capitulo("a", "c2", "Vivo")
    assert grafo.obtener_personaje("a")["estado_vital"] == "Fallecido"


def test_3_7_y_3_9_autor_y_documentos_en_lanzador(qtbot, tmp_path):
    launcher = LauncherDialog()
    qtbot.addWidget(launcher)
    doc_std = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    if doc_std:
        assert str(Path(doc_std) / "Tinta Studio") == launcher.ui.input_ruta.text()

    db = tmp_path / "autor.tinta"
    crear_nuevo_proyecto(db, "Mi Libro", autor="N. Valdemora")
    meta = cargar_metadatos_proyecto_bd(db)
    assert meta["autor"] == "N. Valdemora"


def test_3_8_historial_iso_ordenado_y_atomico(tmp_path, monkeypatch):
    hist_file = tmp_path / "recientes.json"
    monkeypatch.setattr(history_manager, "RUTA_HISTORIAL", hist_file)

    f1 = tmp_path / "uno.tinta"
    f2 = tmp_path / "dos.tinta"
    f1.write_text("", encoding="utf-8")
    f2.write_text("", encoding="utf-8")

    history_manager.guardar_lista_completa([
        {"titulo": "Viejo", "ruta": str(f1.resolve()), "fecha": "2025-01-01T10:00:00"},
        {"titulo": "Nuevo", "ruta": str(f2.resolve()), "fecha": "2026-05-01T12:00:00"},
    ])
    leido = history_manager.cargar_historial()
    assert [x["titulo"] for x in leido] == ["Nuevo", "Viejo"]
    assert history_manager.formatear_fecha_corta("2026-05-01T12:30:00") == "01 may, 12:30"
