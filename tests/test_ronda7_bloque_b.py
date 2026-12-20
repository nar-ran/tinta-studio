"""Tests de regresión Ronda 7 · Bloque B (R7-02: fondo uniforme <canvas> sin franja/marco alrededor de la hoja)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow

DIR_CAPTURAS_R7_B = Path(__file__).resolve().parent.parent / "captures" / "r7" / "bloque_b"


def _dist_color(c1: QColor, c2: QColor) -> int:
    return max(abs(c1.red() - c2.red()), abs(c1.green() - c2.green()), abs(c1.blue() - c2.blue()))


def test_r7_02_fondo_unico_canvas_sin_marco_alrededor_de_hoja(qtbot, tmp_path):
    settings = QSettings("Tinta Studio", "TintaStudio")
    prev_modo = settings.value("editor/modo_vista_pagina", "paginas")
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        settings.setValue("editor/modo_vista_pagina", "paginas")
        ruta = tmp_path / "r7_b.tinta"
        crear_nuevo_proyecto(ruta, "Novela R7B", "Autor Test")

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.resize(1600, 820)
        win.show()
        win.editor_canvas.editor_texto.setPlainText("Texto de prueba para verificar el fondo del lienzo.")
        QApplication.processEvents()

        ec = win.editor_canvas
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            QApplication.processEvents()
            pal = tm.paleta_actual()
            canvas_col = QColor(pal.get("canvas", pal["bg"]))

            for modo in ("paginas", "infinito"):
                ec.establecer_modo_vista_pagina(modo)
                QApplication.processEvents()

                vp = ec.scroll_area.viewport()
                img = vp.grab().toImage()
                pt_hoja_vp = ec.scroll_area.mapFromScene(ec.hoja_papel.pos())
                x_hoja = pt_hoja_vp.x()
                y_muestra = max(120, min(img.height() - 40, pt_hoja_vp.y() + 120))

                assert x_hoja > 30, f"Espacio insuficiente a la izquierda en {tema}/{modo}: x_hoja={x_hoja}"
                px_borde = img.pixelColor(10, y_muestra)
                px_cerca = img.pixelColor(x_hoja - 20, y_muestra)
                px_10_hoja = img.pixelColor(x_hoja - 10, y_muestra)

                assert _dist_color(px_borde, canvas_col) <= 2, f"{tema}/{modo}: borde={px_borde.name()} != canvas={canvas_col.name()}"
                assert _dist_color(px_cerca, canvas_col) <= 2, f"{tema}/{modo}: cerca={px_cerca.name()} != canvas={canvas_col.name()}"
                assert _dist_color(px_borde, px_10_hoja) <= 8, f"{tema}/{modo}: salto de color en franja {px_borde.name()} vs {px_10_hoja.name()}"

        ec.establecer_modo_vista_pagina("paginas")
        DIR_CAPTURAS_R7_B.mkdir(parents=True, exist_ok=True)
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            for ancho in (1600, 1280, 1024, 900):
                win.resize(ancho, 820)
                QApplication.processEvents()
                win.grab().save(str(DIR_CAPTURAS_R7_B / f"{tema}_{ancho}.png"))

        win.close()
    finally:
        settings.setValue("editor/modo_vista_pagina", prev_modo)
        tm.establecer_tema(prev_tema)
