"""Tests de flujo completo para Ronda 5 · Bloque C (R5-07 a R5-11)."""

from __future__ import annotations

import sqlite3

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QPushButton

from src.core.menciones_service import alias_por_defecto, calcular_menciones_proyecto
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _PersonajeDialog, _RelacionDialog


@pytest.fixture
def proyecto_c(tmp_path):
    ruta = tmp_path / "prueba_c.tinta"
    crear_nuevo_proyecto(ruta, "Prueba C")
    return ruta


def test_r5_07_lugar_ficha_atributos_relacion_y_alias(qtbot, proyecto_c):
    ruta = proyecto_c
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 800)

    # Crear Lugar "Nueva Orleans" mediante diálogo
    dlg = _PersonajeDialog(
        max_cap=1,
        tema="pergamino",
        parent=win.vista_personajes,
        capitulos_info=win.vista_personajes.capitulos_info,
    )
    dlg.input_nombre.setText("Nueva Orleans")
    dlg.combo_categoria.setCurrentText("Lugar")
    dlg.input_lugar_tipo.setText("Ciudad portuaria")
    dlg.input_lugar_desc.setPlainText("Puerto húmedo de jazz y pantanos.")
    dlg.input_lugar_dentro.setText("Luisiana")
    dlg.input_lugar_epoca.setText("Siglo XIX")
    datos_lugar = dlg.obtener_datos()

    assert datos_lugar["categoria"] == "Lugar"
    assert datos_lugar["atributos"]["tipo"] == "Ciudad portuaria"
    assert datos_lugar["atributos"]["dentro_de"] == "Luisiana"
    assert alias_por_defecto("Nueva Orleans", "", categoria="Lugar") == "Nueva Orleans"

    win.vista_personajes.grafo.agregar_personaje(id="pj_mara", nombre="Mara", categoria="Personaje", rol="Protagonista")
    win.vista_personajes.grafo.agregar_personaje(id="lug_nola", **datos_lugar)
    win.vista_personajes.refrescar_grafo()
    win.vista_personajes._seleccionar_personaje("lug_nola")

    # En ficha de Lugar: oculta campos de persona y muestra atributos de Lugar
    assert not win.vista_personajes.lbl_ficha_rol.isVisible()
    assert not win.vista_personajes.lbl_ficha_arquetipo.isVisible()
    assert not win.vista_personajes.lbl_ficha_motivacion.isVisible()
    assert not win.vista_personajes.lbl_ficha_miedo.isVisible()
    assert not win.vista_personajes.chk_ficha_recurrente.isVisible()
    assert win.vista_personajes.btns_vital["Vivo"].text() == "Existe"

    # Guardar y reabrir
    win._escribir_estado_en_bd(str(ruta))
    win.close()

    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    win2.vista_personajes._seleccionar_personaje("lug_nola")
    pj_reabierto = win2.vista_personajes.grafo.obtener_personaje("lug_nola")
    assert pj_reabierto is not None
    assert pj_reabierto["atributos"]["tipo"] == "Ciudad portuaria"
    assert pj_reabierto["atributos"]["epoca"] == "Siglo XIX"

    # Diálogo de relación Personaje -> Lugar ofrece "Vive en" y no "Mentoría"
    rel_dlg = _RelacionDialog(
        personajes=win2.vista_personajes.grafo.obtener_todos_los_personajes(),
        max_cap=1,
        tema="pergamino",
        parent=win2.vista_personajes,
        capitulos_info=win2.vista_personajes.capitulos_info,
    )
    idx_mara = rel_dlg.combo_origen.findData("pj_mara")
    idx_nola = rel_dlg.combo_destino.findData("lug_nola")
    rel_dlg.combo_origen.setCurrentIndex(idx_mara)
    rel_dlg.combo_destino.setCurrentIndex(idx_nola)
    tipos = [rel_dlg.combo_tipo.itemText(i) for i in range(rel_dlg.combo_tipo.count())]
    assert "Vive en" in tipos
    assert "Mentoría" not in tipos
    win2.close()


def test_r5_08_modo_episodico_olvidados_y_presencia_manual(qtbot, proyecto_c):
    ruta = proyecto_c
    with sqlite3.connect(ruta) as conn:
        conn.execute("DELETE FROM documento;")
        conn.executemany(
            "INSERT INTO documento (id, orden, tipo, titulo, contenido, notas) VALUES (?,?,?,?,?,'');",
            [
                ("c1", 0, "capitulo", "Capítulo 1", "<p>Elena habla con Extra en el muelle.</p>"),
                ("c2", 1, "capitulo", "Capítulo 2", "<p>Elena camina sola.</p>"),
            ],
        )
        conn.commit()

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 800)

    # Cambiar estructura a Episódica
    win._estructura_libro = "episodica"
    win.vista_personajes.establecer_estructura_libro("episodica")
    assert win.vista_personajes._modo_vista == "capitulo"

    win.vista_personajes.grafo.agregar_personaje(
        id="pj_elena", nombre="Elena", categoria="Personaje", rol="Protagonista",
        recurrente=True, primera_aparicion="c1",
    )
    win.vista_personajes.grafo.agregar_personaje(
        id="pj_extra", nombre="Extra", categoria="Personaje", rol="Aliado",
        recurrente=False, primera_aparicion="c1",
    )
    win.vista_personajes.grafo.agregar_personaje(
        id="pj_ausente", nombre="Ausente", categoria="Personaje", rol="Aliado",
        recurrente=True, primera_aparicion="c1",
    )

    caps_actuales = [
        {"id": "c1", "titulo": "Capítulo 1", "contenido": "<p>Elena habla con Extra en el muelle.</p>", "es_prologo": False, "es_epilogo": False},
        {"id": "c2", "titulo": "Capítulo 2", "contenido": "<p>Elena camina sola.</p>", "es_prologo": False, "es_epilogo": False},
    ]
    menciones = calcular_menciones_proyecto(
        caps_actuales, win.vista_personajes.grafo.obtener_todos_los_personajes()
    )["por_personaje"]
    win.vista_personajes.capitulos_info = caps_actuales
    win.vista_personajes.grafo.establecer_orden_capitulos(["c1", "c2"])
    win.vista_personajes.refrescar_grafo()
    win.vista_personajes.establecer_menciones(menciones, umbral_olvido=2)

    # Ir al capítulo 2
    win.vista_personajes.capitulo_activo = 2
    win.vista_personajes._actualizar_por_capitulo()

    # En modo "Este capítulo", solo Elena es visible
    assert win.vista_personajes._items_nodos["pj_elena"].isVisible()
    assert not win.vista_personajes._items_nodos["pj_extra"].isVisible()
    assert not win.vista_personajes._items_nodos["pj_ausente"].isVisible()

    # "Olvidados" ignora a Extra (no recurrente)
    alertas_ids = {a["personaje_id"] for a in win.vista_personajes.obtener_alertas_olvidados()}
    assert "pj_extra" not in alertas_ids

    # Alternar presencia manual de Elena en Cap 2 desde los puntos de la ficha
    win.vista_personajes._seleccionar_personaje("pj_elena")
    botones_puntos = []
    for i in range(win.vista_personajes.layout_apariciones.count()):
        w = win.vista_personajes.layout_apariciones.itemAt(i).widget()
        if isinstance(w, QPushButton):
            botones_puntos.append(w)
    assert len(botones_puntos) == 2
    botones_puntos[1].click()  # Excluir manualmente a Elena del Cap 2

    assert not win.vista_personajes._items_nodos["pj_elena"].isVisible()

    # Guardar y reabrir: la exclusión manual persiste
    win._escribir_estado_en_bd(str(ruta))
    win.close()

    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    pj_e2 = win2.vista_personajes.grafo.obtener_personaje("pj_elena")
    assert pj_e2 is not None
    assert "c2" in pj_e2["presencia_manual"].get("excluir", [])
    assert win2._estructura_libro == "episodica"
    win2.close()


def test_r5_09_lienzo_panoramico_paneo_y_centrar(qtbot, proyecto_c):
    ruta = proyecto_c
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1100, 720)
    win.show()

    g = win.vista_personajes
    g.grafo.agregar_personaje(id="p1", nombre="Uno", x=100.0, y=100.0)
    g.grafo.agregar_personaje(id="p2", nombre="Dos", x=1700.0, y=900.0)
    g.refrescar_grafo()

    # Nodo lejano dentro de sceneRect
    sr = g.scene.sceneRect()
    assert sr.contains(QPointF(1700.0, 900.0))

    # Centrar encuadra ambos nodos en el viewport
    g._centrar_grafo()
    vp_rect = g.view.mapToScene(g.view.viewport().rect()).boundingRect()
    assert vp_rect.contains(QPointF(100.0, 100.0))
    assert vp_rect.contains(QPointF(1700.0, 900.0))

    # Arrastrar fondo desplaza la vista (paneo)
    centro_antes = g.view.mapToScene(g.view.viewport().rect().center())
    p_ini = g.view.viewport().rect().center()
    p_fin = p_ini + QPoint(120, 80)
    ev_press = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress, QPointF(p_ini),
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    )
    ev_move = QMouseEvent(
        QMouseEvent.Type.MouseMove, QPointF(p_fin),
        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
    )
    ev_rel = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease, QPointF(p_fin),
        Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
    )
    g.view.mousePressEvent(ev_press)
    g.view.mouseMoveEvent(ev_move)
    g.view.mouseReleaseEvent(ev_rel)
    centro_despues = g.view.mapToScene(g.view.viewport().rect().center())
    assert (centro_despues - centro_antes).manhattanLength() > 5.0
    win.close()


def test_r5_10_y_r5_11_prologo_y_dialogo_categoria(qtbot, proyecto_c):
    ruta = proyecto_c
    with sqlite3.connect(ruta) as conn:
        conn.execute("UPDATE documento SET titulo = 'Prólogo', tipo = 'prologo';")
        conn.commit()

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    c1_id = win.vista_personajes.capitulos_info[0]["id"]

    g = win.vista_personajes
    g.grafo.agregar_personaje(id="a", nombre="Neil", primera_aparicion=c1_id)
    g.grafo.agregar_personaje(id="b", nombre="Mara", primera_aparicion=c1_id)
    g.grafo.agregar_relacion("a", "b", "Mentoría", capitulo=1, capitulo_id=c1_id, fuerza=3)
    g.refrescar_grafo()
    g._seleccionar_personaje("a")

    # Relación en prólogo muestra "Pról." en la ficha, no "C1"
    texto_rel = ""
    for i in range(g.layout_relaciones.count()):
        w = g.layout_relaciones.itemAt(i).widget()
        if w:
            for lbl in w.findChildren(type(g.lbl_ficha_nombre)):
                texto_rel += " " + lbl.text()
    assert "Pról." in texto_rel
    assert "C1" not in texto_rel

    # Diálogo de nuevo nodo cambia título a "Nuevo lugar" y no elide "Primera aparición:"
    dlg = _PersonajeDialog(
        max_cap=1, tema="pergamino", parent=g, capitulos_info=g.capitulos_info
    )
    dlg.combo_categoria.setCurrentText("Lugar")
    assert dlg.windowTitle() == "Nuevo lugar"
    assert dlg.width() >= 480
    win.close()
