"""Tests de regresión Ronda 7 · Bloque A (R7-01: selección, doble/triple clic, menú contextual en modo páginas)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import src.ui.widgets.editor_canvas as ec_mod
from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.core.config import obtener_settings

DIR_CAPTURAS_R7_A = Path(__file__).resolve().parent.parent / "captures" / "r7" / "bloque_a"


def _texto_multipagina() -> str:
    lineas = [
        "Primera linea con palabraclave y errrorortografico para probar.",
        "Segunda linea del primer parrafo en la primera hoja.",
        "Tercera linea de texto para seleccionar arrastrando.",
    ]
    for i in range(4, 52):
        lineas.append(
            f"Parrafo {i}. El viento nocturno recorria los tejados antiguos mientras las sombras crecían."
        )
    return "\n".join(lineas)


def test_r7_01_seleccion_raton_y_menu_en_modo_paginas(qtbot, tmp_path):
    assert not hasattr(ec_mod, "_VistaPaginadaWidget")

    settings = obtener_settings()
    prev_modo = settings.value("editor/modo_vista_pagina", "paginas")
    prev_corr = settings.value("editor/corrector_ortografico", False, type=bool)
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        settings.setValue("editor/modo_vista_pagina", "paginas")
        ruta = tmp_path / "r7_a.tinta"
        crear_nuevo_proyecto(ruta, "Novela R7A", "Autor Test")

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.resize(1280, 820)
        win.show()
        QApplication.processEvents()

        ec = win.editor_canvas
        assert ec.modo_vista_pagina() == "paginas"
        # Verificar que cambiar de capítulo actualiza el título en la hoja
        win.sidebar_izq.agregar_nuevo_capitulo()
        QApplication.processEvents()
        assert "CAP. II" in ec.editor_texto._titulo_capitulo
        win.sidebar_izq.seleccionar_fila(0)
        QApplication.processEvents()
        assert "CAP. I" in ec.editor_texto._titulo_capitulo

        ec.establecer_corrector_activo(True)
        ec.editor_texto.setPlainText(_texto_multipagina())
        QApplication.processEvents()

        assert ec.total_paginas() >= 2
        ed = ec.editor_texto
        vp = ed.viewport()

        # 1. Arrastrar de línea 1 a línea 3
        b1 = ed.document().findBlockByNumber(0)
        b3 = ed.document().findBlockByNumber(2)
        c1 = ed.textCursor()
        c1.setPosition(b1.position() + 2)
        r1 = ed.cursorRect(c1)
        c3 = ed.textCursor()
        c3.setPosition(b3.position() + 20)
        r3 = ed.cursorRect(c3)

        QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, r1.center())
        QTest.mouseMove(vp, r3.center())
        QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, r3.center())
        QApplication.processEvents()
        sel_arrastre = ed.textCursor().selectedText()
        assert len(sel_arrastre) > 20
        assert "Primera" in sel_arrastre or "palabraclave" in sel_arrastre

        # 2. Doble clic sobre "palabraclave"
        pos_pal = b1.text().index("palabraclave") + 4
        c_pal = ed.textCursor()
        c_pal.setPosition(b1.position() + pos_pal)
        pt_pal = ed.cursorRect(c_pal).center()
        QTest.mouseDClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt_pal)
        QApplication.processEvents()
        assert ed.textCursor().selectedText() == "palabraclave"

        # 3. Triple clic selecciona el párrafo completo
        QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt_pal)
        QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt_pal)
        QApplication.processEvents()
        assert "Primera linea" in ed.textCursor().selectedText()

        # 4. Arrastrar a través de un corte de página (pág 1 -> pág 2)
        h_pag = ec._alto_pagina_actual
        pt_p1 = QPoint(100, 80)
        pt_p2 = QPoint(260, h_pag + ec_mod.GAP_PAGINAS_PX + 100)
        QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt_p1)
        QTest.mouseMove(vp, pt_p2)
        QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt_p2)
        QApplication.processEvents()
        sel_cruce = ed.textCursor().selectedText()
        assert len(sel_cruce) > 200
        assert "\u2029" in sel_cruce

        # 5. Clic derecho sobre palabra mal escrita muestra sugerencias
        pos_err = b1.text().index("errrorortografico") + 4
        c_err = ed.textCursor()
        c_err.setPosition(b1.position() + pos_err)
        pt_err = ed.cursorRect(c_err).center()
        menu = ed.construir_menu_contextual(pt_err)
        textos_menu = [a.text() for a in menu.actions() if a.text()]
        assert "Ignorar en este proyecto" in textos_menu
        assert "Añadir al diccionario" in textos_menu

        # 6. Capturas obligatorias a 1600, 1280, 1024 y 900 px en dos temas
        DIR_CAPTURAS_R7_A.mkdir(parents=True, exist_ok=True)
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            for ancho in (1600, 1280, 1024, 900):
                win.resize(ancho, 820)
                QApplication.processEvents()
                win.grab().save(str(DIR_CAPTURAS_R7_A / f"{tema}_{ancho}.png"))

        win.close()
    finally:
        settings.setValue("editor/modo_vista_pagina", prev_modo)
        settings.setValue("editor/corrector_ortografico", prev_corr)
        tm.establecer_tema(prev_tema)
