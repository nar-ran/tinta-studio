"""Pruebas de regresión Ronda 3 Bloque C (R3-13..R3-14): lienzo continuo y corrector."""

from PySide6.QtGui import QPalette, QTextCharFormat, QTextFormat

from src.core.theme_manager import obtener_paleta
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.ui.widgets.editor_canvas import EditorCanvas
from src.core.config import obtener_settings


def test_r3_13_lienzo_continuo_680px_100pct_sangria_y_estimacion_paginas(qtbot, tmp_path):
    settings = obtener_settings()
    settings.remove("editor/zoom_pct")
    settings.remove("editor/zoom_auto")

    db = tmp_path / "lienzo.tinta"
    crear_nuevo_proyecto(db, "Lienzo Continuo")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()

    canvas = win.editor_canvas
    canvas.establecer_modo_vista_pagina("infinito")
    assert canvas.zoom_porcentaje() == 100
    assert canvas.hoja_papel.width() == 680
    assert canvas.hoja_papel.height() >= 960

    m = canvas.hoja_layout.contentsMargins()
    assert (m.left(), m.top(), m.right(), m.bottom()) == (72, 64, 72, 48)
    assert canvas.hoja_layout.spacing() == 34

    # Párrafo estilo libro: sangría 2em y 0 px de separación
    canvas.establecer_contenido("Primer párrafo de prueba.\nSegundo párrafo de prueba.")
    blk = canvas.editor_texto.document().begin()
    bf = blk.blockFormat()
    assert bf.textIndent() > 20
    assert bf.topMargin() == 0
    assert bf.bottomMargin() == 0

    # Separador "* * *" con 14 px arriba y abajo
    canvas.insertar_separador()
    blk_sep = canvas.editor_texto.document().begin()
    encontrado_sep = False
    while blk_sep.isValid():
        if blk_sep.text().strip() == "* * *":
            encontrado_sep = True
            assert blk_sep.blockFormat().topMargin() == 14
            assert blk_sep.blockFormat().bottomMargin() == 14
            assert blk_sep.blockFormat().textIndent() == 0
        blk_sep = blk_sep.next()
    assert encontrado_sep

    # Barra de estado muestra estimación "≈ ... en A4"
    txt_pags = win.barra_estado.lbl_paginas.text()
    assert txt_pags.startswith("≈ ")
    assert "en A4" in txt_pags

    # Salto de página marca PageBreak_AlwaysBefore y no falla al repintar
    canvas.insertar_salto_pagina()
    assert (
        canvas.editor_texto.textCursor().blockFormat().pageBreakPolicy()
        == QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore
    )
    canvas.editor_texto.repaint()
    win.close()


def test_r3_14_cursor_ink_resaltado_55pct_y_corrector_ortografico(qtbot):
    canvas = EditorCanvas(tema="pergamino")
    qtbot.addWidget(canvas)
    canvas.establecer_corrector_activo(True)
    canvas.show()
    ed = canvas.editor_texto

    pal_tema = obtener_paleta("pergamino")
    assert ed.cursorWidth() == 2
    assert ed.palette().color(QPalette.ColorRole.Text).name().lower() == pal_tema["ink"].lower()

    canvas.establecer_contenido("El viento soplaba sobre xzqwertyy en Madrid.")
    # Resaltado de búsqueda: gold al 55 % (alpha ~ 140)
    canvas.abrir_busqueda(False)
    canvas.search_overlay.input_buscar.setText("viento")
    qtbot.wait(30)
    extras = ed.extraSelections()
    assert len(extras) >= 1
    bg = extras[0].format.background().color()
    assert bg.alpha() == 140

    # Corrector ortográfico: subraya palabra inexistente con #E06C75 y omite válidas / nombres propios
    hl = canvas._highlighter
    assert hl.corrector.es_valida("viento") is True
    assert hl.corrector.es_valida("Madrid") is True
    assert hl.corrector.es_valida("xzqwertyy") is False

    blk = ed.document().begin()
    rangos = blk.layout().formats()
    subrayados = [
        r for r in rangos
        if r.format.underlineStyle() == QTextCharFormat.UnderlineStyle.SpellCheckUnderline
    ]
    assert len(subrayados) == 1
    assert subrayados[0].format.underlineColor().name().upper() == "#D94A56"

    canvas.establecer_corrector_activo(False)
    assert hl.activo() is False
    rangos_off = ed.document().begin().layout().formats()
    assert not [
        r for r in rangos_off
        if r.format.underlineStyle() == QTextCharFormat.UnderlineStyle.SpellCheckUnderline
    ]
    canvas.establecer_corrector_activo(True)
    canvas.close()
