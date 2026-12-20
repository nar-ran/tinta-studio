"""Pruebas de regresión Ronda 5 Bloque A (R5-01..R5-04): Hoja continua, zoom visual y paginación."""

import sqlite3
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QTextCursor

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.core.config import obtener_settings


def _generar_capitulo_largo(palabras_objetivo: int = 2250) -> str:
    oracion = "El gato inmortal caminaba despacio bajo la lluvia dorada de la ciudad antigua."
    # 12 palabras por oración -> ~7 oraciones por párrafo
    parrafo = " ".join([oracion] * 7)
    num_parrafos = max(1, palabras_objetivo // 84 + 1)
    partes = [f"<p>Párrafo {i + 1}: {parrafo}</p>" for i in range(num_parrafos)]
    partes.append("<p>Última línea del capítulo largo para verificar desplazamiento completo.</p>")
    return "".join(partes)


def test_r5_01_a_04_hoja_zoom_lineas_y_paginacion_capitulo_largo(qtbot, tmp_path):
    settings = obtener_settings()
    settings.remove("editor/zoom_pct")
    settings.remove("editor/zoom_auto")

    db = tmp_path / "gato_largo.tinta"
    crear_nuevo_proyecto(db, "Aventuras De Un Gato Inmortal")
    html_largo = _generar_capitulo_largo(2250)
    with sqlite3.connect(db) as conn:
        conn.execute(
            "UPDATE documento SET titulo = ?, contenido = ?;",
            ("P. III: JAZZ SURGIENI", html_largo),
        )
        conn.commit()

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()

    canvas = win.editor_canvas
    canvas.establecer_modo_vista_pagina("infinito")
    doc = canvas.editor_texto.document()

    def _conteos_linea():
        res = []
        blk = doc.begin()
        while blk.isValid():
            lay = blk.layout()
            res.append(lay.lineCount() if lay is not None else 0)
            blk = blk.next()
        return res

    lineas_100 = _conteos_linea()
    html_100 = doc.toHtml()
    pags_100 = canvas.total_paginas()
    assert pags_100 >= 4
    assert len(canvas.editor_texto._marcadores_pagina) == pags_100 - 1

    # R5-01, R5-02, R5-03 a 50 %, 100 % y 150 %
    for z in (50, 100, 150):
        canvas.establecer_zoom(z, guardar=False)
        qtbot.wait(30)

        m = canvas.hoja_layout.contentsMargins()
        assert canvas.hoja_papel.height() >= canvas.editor_texto.height() + m.top() + m.bottom()
        assert _conteos_linea() == lineas_100
        assert doc.toHtml() == html_100
        assert canvas.total_paginas() == pags_100

        # A 50 % el título no se envuelve en múltiples líneas
        assert canvas.lbl_titulo_capitulo.height() < 55

        # Bajar el scroll al final y comprobar que la última línea queda visible en el viewport
        sb = canvas.scroll_area.verticalScrollBar()
        sb.setValue(sb.maximum())
        qtbot.wait(20)
        cur_fin = QTextCursor(doc)
        cur_fin.movePosition(QTextCursor.MoveOperation.End)
        rect_fin = canvas.editor_texto.cursorRect(cur_fin)
        pos_cont = canvas.editor_texto.mapTo(canvas._contenedor_scroll, rect_fin.center())
        pos_vp = canvas.scroll_area.mapFromScene(canvas._proxy_lienzo.mapToScene(QPointF(pos_cont)))
        assert canvas.scroll_area.viewport().rect().adjusted(0, -10, 0, 20).contains(pos_vp)

    # R5-02: Ajustar en ventana de 1280 px sin barra horizontal incluso tras venir de 150 %
    canvas.establecer_zoom(150, guardar=False)
    canvas.ajustar_al_ancho(guardar=False)
    qtbot.wait(20)
    assert canvas.scroll_area.horizontalScrollBar().maximum() == 0

    # R5-04: Indicador "pág. X de N" al mover el scroll al inicio y al final
    sb = canvas.scroll_area.verticalScrollBar()
    sb.setValue(0)
    cur = canvas.editor_texto.textCursor()
    cur.movePosition(QTextCursor.MoveOperation.Start)
    canvas.editor_texto.setTextCursor(cur)
    qtbot.wait(20)
    assert f"pág. 1 de {pags_100}" in win.barra_estado.lbl_paginas.text()

    sb.setValue(sb.maximum())
    cur.movePosition(QTextCursor.MoveOperation.End)
    canvas.editor_texto.setTextCursor(cur)
    qtbot.wait(20)
    assert f"pág. {pags_100} de {pags_100}" in win.barra_estado.lbl_paginas.text()
    assert Qt.ScrollBarPolicy.ScrollBarAsNeeded == canvas.scroll_area.horizontalScrollBarPolicy()
