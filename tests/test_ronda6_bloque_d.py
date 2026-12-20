"""Tests de regresión Ronda 6 · Bloque D (R6-09, R6-10, R6-11)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea

from src.core.menciones_service import contar_menciones_texto
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_r6_09_menciones_palabras_comunes_y_alias_manuales():
    personajes = [
        {"id": "p1", "nombre": "Príncipe", "alias": "", "categoria": "Personaje"},
        {"id": "p2", "nombre": "Prometida", "alias": "", "categoria": "Personaje"},
        {"id": "p3", "nombre": "Hechicero", "alias": "", "categoria": "Personaje"},
        {"id": "p4", "nombre": "Empleado", "alias": "", "categoria": "Personaje"},
        {"id": "p5", "nombre": "Aldric", "alias": "sombra", "categoria": "Personaje"},
    ]
    texto = (
        "En la sala, el príncipe habló con la prometida del hechicero "
        "y un empleado mientras la sombra observaba en silencio."
    )
    res = contar_menciones_texto(texto, personajes)
    for pid in ("p1", "p2", "p3", "p4", "p5"):
        assert res[pid][0] >= 1, f"{pid} debió detectarse en el texto"

    # Sin artículo y en minúscula: el nombre común no se cuenta, pero el alias manual sí
    res_sin_art = contar_menciones_texto("actuaba como príncipe bajo una sombra", personajes)
    assert res_sin_art["p1"][0] == 0
    assert res_sin_art["p5"][0] == 1


def test_r6_09_este_capitulo_incluye_relaciones_y_fallecidos(qtbot, tmp_path):
    ruta = tmp_path / "r6_09_vis.tinta"
    crear_nuevo_proyecto(ruta, "Novela R6D", "Autor Test")

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    qtbot.wait(50)

    # Cap 1 texto con Aldric y "el príncipe"
    win.editor_canvas.editor_texto.setPlainText(
        "Aldric conversó largamente con el príncipe en el patio."
    )
    win.sidebar_izq.agregar_nuevo_capitulo()
    qtbot.wait(200)
    win.editor_canvas.editor_texto.setPlainText("Rhos apareció en el segundo capítulo.")
    win.sidebar_izq.lista_capitulos.setCurrentIndex(
        win.sidebar_izq.lista_capitulos.model().index(0, 0)
    )
    qtbot.wait(200)

    caps = win.sidebar_izq.obtener_todos_los_capitulos()
    c1_id = caps[0]["id"]
    c2_id = caps[1]["id"]

    g = win.vista_personajes.grafo
    g.agregar_personaje("p1", "Aldric", rol="Protagonista", estado_vital="Vivo", primera_aparicion=1, x=100.0, y=100.0)
    g.agregar_personaje("p2", "Príncipe", rol="Aliado", estado_vital="Vivo", primera_aparicion=1, x=200.0, y=100.0)
    g.agregar_personaje("p3", "Elena", rol="Secundario", estado_vital="Fallecido", primera_aparicion=1, x=300.0, y=100.0)
    g.agregar_personaje("p4", "Rhos", rol="Antagonista", estado_vital="Vivo", primera_aparicion=2, x=400.0, y=100.0)
    # Elena (Fallecido, 0 menciones en C1) participa en relación del Cap 1
    g.agregar_relacion("p1", "p3", "Duelo", capitulo=1, capitulo_id=c1_id, fuerza=2)
    g.agregar_relacion("p1", "p4", "Rivalidad", capitulo=2, capitulo_id=c2_id, fuerza=2)

    assert win.guardar_proyecto()
    win.close()

    # Reabrir proyecto y verificar en modo "Este capítulo"
    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    win2.show()
    qtbot.wait(50)

    from PySide6.QtCore import QThreadPool
    from PySide6.QtWidgets import QApplication

    QThreadPool.globalInstance().waitForDone(2000)
    for _ in range(4):
        QApplication.processEvents()
    win2.top_bar._cambiar_modo("personajes")
    for _ in range(4):
        QApplication.processEvents()
    win2.vista_personajes._seleccionar_modo_vista("capitulo")
    for _ in range(4):
        QApplication.processEvents()

    nodos = win2.vista_personajes._items_nodos
    assert nodos["p1"].isVisible() is True
    assert nodos["p2"].isVisible() is True
    assert nodos["p3"].isVisible() is True  # Fallecido con relación en C1 sigue visible
    assert nodos["p4"].isVisible() is False

    # Exclusión manual saca a p2 de "Este capítulo"
    pj2 = win2.vista_personajes.grafo.obtener_personaje("p2")
    pj2["presencia_manual"] = {"incluir": [], "excluir": [c1_id]}
    win2.vista_personajes.grafo.actualizar_personaje("p2", presencia_manual=pj2["presencia_manual"])
    win2.vista_personajes.refrescar_grafo()
    assert win2.vista_personajes._items_nodos["p2"].isVisible() is False
    win2.close()


def test_r6_10_coordenada_cero_no_salta_a_200(qtbot, tmp_path):
    ruta = tmp_path / "r6_10_zero.tinta"
    crear_nuevo_proyecto(ruta, "Novela Zero", "Autor Test")

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.vista_personajes.grafo.agregar_personaje(
        "p0", "Cero", rol="Protagonista", estado_vital="Vivo", primera_aparicion=1, x=0.0, y=0.0
    )
    assert win.guardar_proyecto()
    win.close()

    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    win2.top_bar._cambiar_modo("personajes")
    qtbot.wait(30)

    item = win2.vista_personajes._items_nodos["p0"]
    assert item.pos().x() == 0.0
    assert item.pos().y() == 0.0
    win2.close()


def test_r6_11_botones_vitales_sin_recorte_ni_scroll_horizontal(qtbot, tmp_path):
    ruta = tmp_path / "r6_11_ficha.tinta"
    crear_nuevo_proyecto(ruta, "Novela Ficha", "Autor Test")

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1200, 760)
    win.show()
    win.vista_personajes.grafo.agregar_personaje(
        "p1", "Mara Kael", rol="Aliado", estado_vital="Vivo", primera_aparicion=1, x=150.0, y=150.0
    )
    win.vista_personajes.personaje_seleccionado_id = "p1"
    win.vista_personajes.refrescar_grafo()
    win.top_bar._cambiar_modo("personajes")
    qtbot.wait(50)

    scroll_ficha = win.vista_personajes.findChild(QScrollArea, "graph_ficha_scroll")
    assert scroll_ficha is not None
    assert scroll_ficha.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert scroll_ficha.horizontalScrollBar().maximum() == 0

    cont = scroll_ficha.widget()
    for est, btn in win.vista_personajes.btns_vital.items():
        assert btn.width() > 0, f"Botón {est} sin ancho"
        assert btn.x() + btn.width() <= cont.width(), f"Botón {est} desborda el contenedor"
    win.close()
