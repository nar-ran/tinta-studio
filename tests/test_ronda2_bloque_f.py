import logging
import shutil
import sqlite3
from pathlib import Path

import pytest

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_r2_46_y_47_repara_referencias_rotas_y_formato_inconsistente(qtbot, tmp_path, caplog):
    db = tmp_path / "roto.tinta"
    crear_nuevo_proyecto(db, "Proyecto con Datos Rotos")

    with sqlite3.connect(db) as conn:
        cap_id = conn.execute("SELECT id FROM documento LIMIT 1").fetchone()[0]
        conn.execute(
            "INSERT INTO personajes(id, nombre, primera_aparicion) VALUES('p1', 'Vane', 'id_inexistente')"
        )
        conn.execute(
            "INSERT INTO personajes(id, nombre, primera_aparicion) VALUES('p2', 'Lyra', '1')"
        )
        conn.execute(
            "INSERT INTO relaciones_personajes(id, origen_id, destino_id, tipo, capitulo, capitulo_id) "
            "VALUES('r1', 'p1', 'p2', 'Rivalidad', 99, '4')"
        )
        conn.execute("INSERT OR REPLACE INTO configuracion(clave, valor) VALUES('pagina_tamano', 'Carta')")
        conn.execute("INSERT OR REPLACE INTO configuracion(clave, valor) VALUES('pagina_ancho_mm', '210')")
        conn.execute("INSERT OR REPLACE INTO configuracion(clave, valor) VALUES('pagina_alto_mm', '297')")
        conn.execute("INSERT OR REPLACE INTO configuracion(clave, valor) VALUES('pagina_margenes', 'Normal')")
        conn.commit()

    with caplog.at_level(logging.WARNING):
        win = MainWindow(ruta_proyecto=str(db))
        qtbot.addWidget(win)

    assert win.editor_canvas.pagina_tamano == "Personalizado"
    pj1 = win.vista_personajes.grafo.obtener_personaje("p1")
    assert pj1["primera_aparicion"] == cap_id
    rels = win.vista_personajes.grafo.obtener_todas_las_relaciones()
    assert rels[0]["capitulo_id"] == cap_id
    assert rels[0]["capitulo"] == 1
    assert any("Referencia rota" in rec.message for rec in caplog.records)

    assert win.guardar_proyecto() is True
    win.close()

    with sqlite3.connect(db) as conn:
        fila_dup = conn.execute("SELECT 1 FROM configuracion WHERE clave = 'pagina_margenes'").fetchone()
    assert fila_dup is None


@pytest.mark.libro_usuario
def test_r2_46_y_47_copia_libro_usuario_si_existe(qtbot, tmp_path):
    origen = Path(__file__).resolve().parent.parent.parent / "No te gusto - YoonMin (Extras).tinta"
    if not origen.exists():
        pytest.skip("Libro privado de la usuaria no disponible")
    copia = tmp_path / "copia_libro.tinta"
    shutil.copy2(origen, copia)

    win = MainWindow(ruta_proyecto=str(copia))
    qtbot.addWidget(win)
    assert win.carga_exitosa is True
    assert win.editor_canvas.pagina_tamano == "Personalizado"
    caps_ids = {c["id"] for c in win.sidebar_izq.obtener_todos_los_capitulos()}
    for rel in win.vista_personajes.grafo.obtener_todas_las_relaciones():
        assert rel["capitulo_id"] in caps_ids
    win.close()
