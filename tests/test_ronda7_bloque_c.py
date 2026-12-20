"""Tests de regresión Ronda 7 · Bloque C (R7-03: ventanas pequeñas, overflow «⋯», paneles flotantes y auto-zoom)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.core.config import obtener_settings

DIR_CAPTURAS_R7_C = Path(__file__).resolve().parent.parent / "captures" / "r7" / "bloque_c"


def _hijos_visibles_directos(barra: QWidget) -> list[QWidget]:
    lay = barra.layout()
    vis = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        if w is not None and w.isVisible():
            vis.append(w)
    return vis


def _verificar_sin_solapes(barra: QWidget, contexto: str) -> None:
    vis = _hijos_visibles_directos(barra)
    for i in range(len(vis)):
        for j in range(i + 1, len(vis)):
            g1 = vis[i].geometry()
            g2 = vis[j].geometry()
            assert not g1.intersects(g2), (
                f"Solape en {contexto}: {vis[i].objectName() or type(vis[i]).__name__} {g1} "
                f"con {vis[j].objectName() or type(vis[j]).__name__} {g2}"
            )


def test_r7_03_ventanas_pequenas_overflow_paneles_y_autozoom(qtbot, tmp_path):
    settings = obtener_settings()
    prev_zoom = settings.value("editor/zoom_pct", 100, type=int)
    prev_auto = settings.value("editor/zoom_auto", False, type=bool)
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        settings.setValue("editor/zoom_pct", 100)
        settings.setValue("editor/zoom_auto", False)

        ruta = tmp_path / "r7_c.tinta"
        crear_nuevo_proyecto(ruta, "Novela R7C", "Autor Test")

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        assert win.minimumWidth() == 860
        assert win.minimumHeight() == 560

        win.resize(1600, 820)
        win.show()
        win.editor_canvas.establecer_zoom(100, auto=False, guardar=True)
        QApplication.processEvents()

        # Verificar a 1280, 1024 y 900 px en Manuscrito
        for ancho in (1280, 1024, 900):
            win.resize(ancho, 760)
            QApplication.processEvents()
            _verificar_sin_solapes(win.top_bar.fila_herramientas, f"top_bar@{ancho}")

        # A 900 px: Modo Zen solo icono, paneles ocultos automáticamente, «⋯» visible y funcional
        assert win.top_bar.btn_zen.text() == ""
        assert not win.sidebar_der.isVisible()
        assert not win.sidebar_izq.isVisible()
        assert win.top_bar.fila_herramientas.btn_mas.isVisible()

        # Controles críticos nunca se ocultan
        for w in (
            win.top_bar.combo_fuente,
            win.top_bar.btn_bold,
            win.top_bar.btn_italic,
            win.top_bar.btn_underline,
            win.top_bar.btn_undo,
            win.top_bar.btn_redo,
        ):
            assert w.isVisible()

        # Abrir menú «⋯» y ejecutar "* * *" desde ahí
        win.top_bar.fila_herramientas._poblar_menu_mas()
        acciones = {a.text(): a for a in win.top_bar.fila_herramientas._menu_mas.actions() if a.text()}
        assert "* * *" in acciones
        acciones["* * *"].trigger()
        QApplication.processEvents()
        assert "* * *" in win.editor_canvas.editor_texto.toPlainText()

        # Toggle de panel derecho a 900 px lo abre como flotante sobre el lienzo
        QTest.mouseClick(win.top_bar.btn_toggle_der, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        assert win.sidebar_der.isVisible()
        assert win._der_flotante is True
        QTest.mouseClick(win.top_bar.btn_toggle_der, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        assert not win.sidebar_der.isVisible()

        # Barra de estado: pág. y Guardado nunca se cortan
        assert win.barra_estado.lbl_paginas.isVisible()
        assert win.barra_estado.frame_guardado.isVisible()
        assert win.barra_estado.lbl_paginas.width() >= win.barra_estado.lbl_paginas.sizeHint().width()

        # Auto-zoom si el área central es menor que 680 + 48 px y restauración al ensanchar
        win.resize(1600, 820)
        QApplication.processEvents()
        if not win.sidebar_der.isVisible():
            QTest.mouseClick(win.top_bar.btn_toggle_der, Qt.MouseButton.LeftButton)
            QApplication.processEvents()
        assert win.editor_canvas.zoom_porcentaje() == 100
        win.resize(1200, 820)
        QApplication.processEvents()
        win.splitter_cuerpo.setSizes([280, 620, 300])
        QApplication.processEvents()
        assert win.editor_canvas.width() < 728
        assert win.editor_canvas.zoom_porcentaje() < 100
        win.resize(1600, 820)
        win.splitter_cuerpo.setSizes([220, 1130, 250])
        QApplication.processEvents()
        assert win.editor_canvas.zoom_porcentaje() == 100
        assert win.top_bar.btn_zen.text() != ""
        assert win.sidebar_izq.isVisible()
        assert win.sidebar_der.isVisible()

        # Barra de Personajes sin solapes a 900, 1024, 1280 px
        win.top_bar._cambiar_modo("personajes")
        for ancho in (1280, 1024, 900):
            win.resize(ancho, 760)
            QApplication.processEvents()
            _verificar_sin_solapes(win.vista_personajes.barra_principal_grafo, f"graph_row1@{ancho}")
            _verificar_sin_solapes(win.vista_personajes.barra_filtros_grafo, f"graph_row2@{ancho}")

        # Capturas en 1600, 1280, 1024 y 900 px en dos temas
        win.top_bar._cambiar_modo("manuscrito")
        DIR_CAPTURAS_R7_C.mkdir(parents=True, exist_ok=True)
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            for ancho in (1600, 1280, 1024, 900):
                win.resize(ancho, 820)
                QApplication.processEvents()
                win.grab().save(str(DIR_CAPTURAS_R7_C / f"{tema}_{ancho}.png"))

        win.close()
    finally:
        settings.setValue("editor/zoom_pct", prev_zoom)
        settings.setValue("editor/zoom_auto", prev_auto)
        tm.establecer_tema(prev_tema)
