import uuid
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QTextBlockFormat, QTextFormat, QImage, QColor, QKeyEvent
from PySide6.QtWidgets import QApplication

from src.core.texto import contar_palabras
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import (
    cargar_proyecto_bd,
    guardar_proyecto_bd,
    guardar_recurso_bd,
    cargar_recursos_bd,
)
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import CharacterGraphView
from src.ui.widgets.editor_canvas import EditorCanvas, PROP_CITA, PROP_SEPARADOR
from src.ui.widgets.sidebar_manuscript import SidebarManuscript


def test_2_1_salto_pagina_no_se_propaga_al_dar_enter(qtbot):
    canvas = EditorCanvas()
    qtbot.addWidget(canvas)
    canvas.show()
    ed = canvas.editor_texto

    ed.insertPlainText("Párrafo uno")
    canvas.insertar_salto_pagina()
    assert ed.textCursor().blockFormat().pageBreakPolicy() == QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore

    qtbot.keyClick(ed, Qt.Key.Key_Return)
    assert ed.textCursor().blockFormat().pageBreakPolicy() == QTextFormat.PageBreakFlag.PageBreak_Auto


def test_2_2_numeracion_dinamica_prologo_y_reordenamiento(qtbot, tmp_path):
    db = tmp_path / "num.tinta"
    crear_nuevo_proyecto(db, "Novela")
    sidebar = SidebarManuscript()
    qtbot.addWidget(sidebar)

    caps = [
        {"id": "p1", "tipo": "prologo", "titulo": "Antes", "contenido": "", "notas": "", "palabras": 0, "orden": 0},
        {"id": "c1", "tipo": "capitulo", "titulo": "Uno", "contenido": "", "notas": "", "palabras": 0, "orden": 1},
        {"id": "c2", "tipo": "capitulo", "titulo": "Dos", "contenido": "", "notas": "", "palabras": 0, "orden": 2},
        {"id": "e1", "tipo": "epilogo", "titulo": "Después", "contenido": "", "notas": "", "palabras": 0, "orden": 3},
    ]
    sidebar.cargar_capitulos(caps, seleccionar_indice=0)
    assert sidebar.obtener_etiqueta_capitulo(0) == "Prólogo"
    assert sidebar.obtener_etiqueta_capitulo(1) == "Cap. I"
    assert sidebar.obtener_etiqueta_capitulo(2) == "Cap. II"
    assert sidebar.obtener_etiqueta_capitulo(3) == "Epílogo"

    # Al cambiar el segundo capítulo a prólogo, el tercero pasa a ser Cap. I
    sidebar._cambiar_tipo_item(sidebar.lista_capitulos.item(1), "prologo")
    assert sidebar.obtener_etiqueta_capitulo(1) == "Prólogo"
    assert sidebar.obtener_etiqueta_capitulo(2) == "Cap. I"


def test_2_3_recursos_imagen_embebidos_en_bd(qtbot, tmp_path):
    db = tmp_path / "recursos.tinta"
    crear_nuevo_proyecto(db, "Con Imagen")

    img = QImage(4, 4, QImage.Format.Format_ARGB32)
    img.fill(QColor("#C89B3C"))
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    datos_png = bytes(buf.data())

    guardar_recurso_bd(db, "img123", "mapa.png", "image/png", datos_png)
    recursos = cargar_recursos_bd(db)
    assert len(recursos) == 1
    assert recursos[0]["id"] == "img123"
    assert recursos[0]["datos"] == datos_png

    canvas = EditorCanvas()
    qtbot.addWidget(canvas)
    canvas.cargar_capitulo("cap1", "Cap. I", '<img src="tinta://recurso/img123" />', recursos)
    assert "tinta://recurso/img123" in canvas.editor_texto.toHtml()


def test_2_4_notas_escena_persisten_por_capitulo(qtbot, tmp_path):
    db = tmp_path / "notas.tinta"
    crear_nuevo_proyecto(db, "Notas")
    docs, _ = cargar_proyecto_bd(db)
    cap_id = docs[0]["id"]

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.sidebar_der.input_notas.setPlainText("Nota secreta del capítulo 1")
    assert win.guardar_proyecto() is True
    win.close()

    docs_re, _ = cargar_proyecto_bd(db)
    assert docs_re[0]["id"] == cap_id
    assert docs_re[0]["notas"] == "Nota secreta del capítulo 1"


def test_2_5_historial_undo_redo_por_capitulo(qtbot):
    canvas = EditorCanvas()
    qtbot.addWidget(canvas)
    canvas.cargar_capitulo("c1", "Cap. I", "Inicio 1")
    canvas.editor_texto.insertPlainText(" + cambio 1")
    canvas.cargar_capitulo("c2", "Cap. II", "Inicio 2")
    canvas.cargar_capitulo("c1", "Cap. I", "Inicio 1")

    assert "cambio 1" in canvas.editor_texto.toPlainText()
    canvas.deshacer()
    assert "cambio 1" not in canvas.editor_texto.toPlainText()


def test_2_6_tipografia_unica_fuente_de_verdad(qtbot, tmp_path):
    db = tmp_path / "tipo.tinta"
    crear_nuevo_proyecto(db, "Tipografía")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert win.top_bar.combo_tamano.currentText() == "13 pt"
    assert win.top_bar.combo_interlineado.currentText() == "1.5"
    assert win.editor_canvas.tamano_defecto == 13
    assert win.editor_canvas.interlineado_defecto == 1.5

    win.top_bar.combo_fuente.setCurrentText("Garamond")
    win.top_bar.combo_tamano.setCurrentText("14 pt")
    win.top_bar.combo_interlineado.setCurrentText("2.0")
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.top_bar.combo_fuente.currentText() == "Garamond"
    assert win2.top_bar.combo_tamano.currentText() == "14 pt"
    assert win2.top_bar.combo_interlineado.currentText() == "2.0"
    win2.close()


def test_2_8_y_2_15_estilos_parrafo_y_separador(qtbot):
    canvas = EditorCanvas()
    qtbot.addWidget(canvas)
    canvas.editor_texto.setPlainText("Capítulo inicial")
    canvas.aplicar_estilo_parrafo("Título de capítulo")
    assert canvas.editor_texto.textCursor().blockFormat().headingLevel() == 1

    canvas.aplicar_estilo_parrafo("Cita en bloque")
    assert canvas.editor_texto.textCursor().blockFormat().boolProperty(PROP_CITA) is True

    canvas.insertar_separador()
    texto = canvas.editor_texto.toPlainText()
    assert "* * *" in texto
    assert contar_palabras(texto) == 2


def test_2_13_grafo_slider_dinamico_y_edicion_relacion(qtbot):
    view = CharacterGraphView()
    qtbot.addWidget(view)
    pjs = [
        {"id": "a", "nombre": "Ana Silva", "rol": "Protagonista", "color": "gold", "primera_aparicion": 1, "x": 150.0, "y": 200.0},
        {"id": "b", "nombre": "Bruno Paz", "rol": "Aliado", "color": "green", "primera_aparicion": 1, "x": 400.0, "y": 200.0},
    ]
    rels = [{"origen": "a", "destino": "b", "tipo": "Alianza", "capitulo": 1, "fuerza": 3}]
    caps = [
        {"id": "1", "titulo": "Uno"},
        {"id": "2", "titulo": "Dos"},
        {"id": "3", "titulo": "Tres"},
    ]
    view.cargar_datos(pjs, rels, caps)
    assert view.slider_capitulo.maximum() == 3

    view.grafo.eliminar_relacion("a", "b")
    assert len(view.grafo.obtener_todas_las_relaciones()) == 0


def test_2_14_contar_palabras_ignora_separadores():
    texto = "Hola mundo.\n\n* * *\n\nAdiós — dijo él.\n---\n***\n#"
    assert contar_palabras(texto) == 5
