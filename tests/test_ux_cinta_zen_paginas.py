"""Tests de regresión para cinta de formato, Modo Zen en Personajes y vista Separado por páginas / Scroll infinito."""

from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtGui import QPalette

from src.core.theme_manager import PAPELES_COLORES, ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_cinta_margen_inferior_zen_en_personajes_y_modo_paginas(qtbot, tmp_path):
    settings = QSettings("Tinta Studio", "TintaStudio")
    prev_modo = settings.value("editor/modo_vista_pagina", "paginas")
    try:
        settings.setValue("editor/modo_vista_pagina", "paginas")
        db = tmp_path / "ux_paginas.tinta"
        crear_nuevo_proyecto(db, "UX Páginas")

        win = MainWindow(ruta_proyecto=str(db))
        qtbot.addWidget(win)
        win.resize(1280, 800)
        win.show()

        # 1. Margen inferior de la cinta de formato en Manuscrito
        lay_h = win.top_bar.fila_herramientas.layout()
        assert lay_h.contentsMargins().bottom() >= 10
        assert win.top_bar.fila_herramientas.height() >= 52

        # 2. Modo Zen en Personajes no vuelve a mostrar la cinta de escritura al salir
        win.top_bar._cambiar_modo("personajes")
        assert not win.top_bar.fila_herramientas.isVisible()
        win._toggle_zen()
        assert win.es_modo_zen
        assert not win.top_bar.fila_herramientas.isVisible()
        win._toggle_zen()
        assert not win.es_modo_zen
        assert not win.top_bar.fila_herramientas.isVisible()

        # Volver a Manuscrito sí muestra la cinta
        win.top_bar._cambiar_modo("manuscrito")
        assert win.top_bar.fila_herramientas.isVisible()

        # 3. Separado por páginas vs Scroll infinito + color uniforme de página
        tm = ThemeManager.instancia()
        papel_prev = tm.papel_actual()
        try:
            tm.establecer_papel("sepia")
            base_col = win.editor_canvas.editor_texto.viewport().palette().color(QPalette.ColorRole.Base).name().upper()
            assert base_col == PAPELES_COLORES["sepia"].upper()
        finally:
            tm.establecer_papel(papel_prev)

        texto_largo = "\n\n".join(
            f"Párrafo {i}: " + ("La lluvia caía sobre los tejados antiguos del puerto. " * 14)
            for i in range(1, 35)
        )
        win.editor_canvas.editor_texto.setPlainText(texto_largo)
        assert win.editor_canvas.total_paginas() >= 2
        assert win.editor_canvas.modo_vista_pagina() == "paginas"
        assert not hasattr(win.editor_canvas, "vista_paginada")
        assert win.editor_canvas.editor_texto.isVisible()
        assert not win.editor_canvas.lbl_titulo_capitulo.isVisible()

        # Ningún bloque tiene márgenes artificiales
        blk = win.editor_canvas.editor_texto.document().begin()
        while blk.isValid():
            assert blk.blockFormat().topMargin() == 0
            blk = blk.next()

        win.top_bar.act_vista_infinito.trigger()
        assert win.editor_canvas.modo_vista_pagina() == "infinito"
        assert settings.value("editor/modo_vista_pagina") == "infinito"
        assert win.editor_canvas.hoja_papel.isVisible()
        assert win.editor_canvas.lbl_titulo_capitulo.isVisible()

        win.top_bar.act_vista_paginas.trigger()
        assert win.editor_canvas.modo_vista_pagina() == "paginas"
        assert settings.value("editor/modo_vista_pagina") == "paginas"
        win.close()
    finally:
        settings.setValue("editor/modo_vista_pagina", prev_modo)
