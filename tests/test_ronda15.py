"""Tests de Ronda 15 (R15-02..R15-04): leyenda responsiva, zoom_box tras toggle Detalle y estilo :checked."""

from __future__ import annotations

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_r15_02_leyenda_responsiva_1600_y_1280(qtbot, tmp_path):
    ruta = tmp_path / "r15_02.tinta"
    crear_nuevo_proyecto(ruta, "R15 02")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1600, 800)
    win.show()
    QApplication.processEvents()
    win.top_bar.btn_modo_personajes.click()
    QTest.qWait(50)
    QApplication.processEvents()

    vp = win.vista_personajes
    vis_1600 = {
        w.text()
        for w in vp.barra_toolbar_grafo.findChildren(QLabel, "graph_leyenda")
        if w.isVisible()
    }
    for esperado in ("Protagonista", "Aliado", "Antagonista", "Secundario", "Lugar", "Facción", "Objeto"):
        assert esperado in vis_1600

    # A 1280x800: al menos los roles siguen visibles
    win.resize(1280, 800)
    QTest.qWait(50)
    QApplication.processEvents()
    vis_1280 = {
        w.text()
        for w in vp.barra_toolbar_grafo.findChildren(QLabel, "graph_leyenda")
        if w.isVisible()
    }
    for rol in ("Protagonista", "Aliado", "Antagonista", "Secundario"):
        assert rol in vis_1280
    win.close()


def test_r15_03_y_04_toggle_detalle_recoloca_zoom_y_estilo_checked(qtbot, tmp_path):
    ruta = tmp_path / "r15_03.tinta"
    crear_nuevo_proyecto(ruta, "R15 03")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    win.top_bar.btn_modo_personajes.click()
    QTest.qWait(50)
    QApplication.processEvents()

    vp = win.vista_personajes
    assert "#graph_btn_accion:checked" in vp.barra_toolbar_grafo.styleSheet()
    assert vp.btn_toggle_ficha.isChecked() is True

    x_antes = vp.zoom_box.x()
    vp.btn_toggle_ficha.click()
    QApplication.processEvents()
    QApplication.processEvents()

    assert vp.panel_ficha.isVisible() is False
    assert vp.btn_toggle_ficha.isChecked() is False
    assert vp.zoom_box.x() > x_antes + 100
    win.close()
