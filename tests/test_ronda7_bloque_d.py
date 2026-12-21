"""Tests de regresión Ronda 7 · Bloque D (R7-04, R7-05, R7-06)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow

DIR_CAPTURAS_R7_D = Path(__file__).resolve().parent.parent / "captures" / "r7" / "bloque_d"


def test_r7_04_05_06_personajes_slider_zen_y_rasgos(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        ruta = tmp_path / "r7_d.tinta"
        crear_nuevo_proyecto(ruta, "Novela R7D", "Autor Test")

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.resize(1280, 820)
        win.show()
        QApplication.processEvents()

        # Crear 7 capítulos en total
        for _ in range(6):
            win.sidebar_izq.agregar_nuevo_capitulo()
        QApplication.processEvents()

        vg = win.vista_personajes
        vg.grafo.agregar_personaje(
            "p1",
            "Neil Arden",
            rol="Protagonista",
            estado_vital="Vivo",
            primera_aparicion=1,
            atributos={"rasgos": "gatos, gorra, ojos verdes, inmortal, telepatía"},
            x=180.0,
            y=160.0,
        )
        vg.personaje_seleccionado_id = "p1"
        vg.refrescar_grafo()
        win.top_bar._cambiar_modo("personajes")
        QApplication.processEvents()

        # R7-04: Clic al 35 % de la barra con 7 capítulos deja el valor en 3
        sl = vg.slider_capitulo
        assert sl.maximum() == 7
        pt_35 = QPoint(int(sl.width() * 0.35), sl.height() // 2)
        QTest.mouseClick(sl, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt_35)
        QApplication.processEvents()
        assert sl.value() == 3

        # Clic sobre etiqueta "IV" lleva al capítulo IV
        btns_romanos = [
            b for b in vg.findChildren(QPushButton, "graph_tl_romano")
            if b.text().strip() == "IV"
        ]
        assert btns_romanos
        QTest.mouseClick(btns_romanos[0], Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        assert sl.value() == 4

        # R7-06: Rasgos en FlowLayout sin recorte y en varias líneas
        chips = [c for c in vg.cont_rasgos.findChildren(QLabel, "graph_ficha_chip") if c.isVisible()]
        assert len(chips) == 5
        for c in chips:
            assert c.width() >= c.sizeHint().width(), f"Chip recortado: {c.text()}"
        ys = {c.y() for c in chips}
        assert len(ys) >= 2, "Los rasgos deberían envolverse en varias líneas dentro de la ficha"

        # R7-05: Modo Zen en Personajes
        QTest.mouseClick(win.top_bar.btn_zen, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        assert win.es_modo_zen is True
        assert not vg.barra_toolbar_grafo.isVisible()
        assert not vg.panel_ficha.isVisible()
        assert vg.slider_capitulo.isVisible()
        assert vg.zoom_box.isVisible()

        # Pasar el ratón por el borde superior muestra la barra mínima flotante
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QMouseEvent

        vp_view = vg.view.viewport()
        pt_top = QPointF(vp_view.width() / 2.0, 12.0)
        ev_move = QMouseEvent(
            QEvent.Type.MouseMove,
            pt_top,
            QPointF(vp_view.mapToGlobal(pt_top.toPoint())),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(vp_view, ev_move)
        QApplication.processEvents()
        assert vg._zen_barra_flotante.isVisible()
        textos_zen = [b.text() for b in vg._zen_barra_flotante.findChildren(QPushButton)]
        assert "Este capítulo" in textos_zen
        assert "Acumulado" in textos_zen
        assert "Reparto completo" in textos_zen
        assert "Salir del Modo Zen" in textos_zen

        # Seleccionar un nodo en Zen abre la ficha flotante y Esc la cierra
        vg._seleccionar_personaje("p1")
        QApplication.processEvents()
        assert vg.panel_ficha.isVisible()
        assert vg._ficha_flotante_zen is True

        QTest.keyClick(win, Qt.Key.Key_Escape)
        QApplication.processEvents()
        assert not vg.panel_ficha.isVisible()
        assert win.es_modo_zen is True

        # Segundo Esc sale del Modo Zen
        QTest.keyClick(win, Qt.Key.Key_Escape)
        QApplication.processEvents()
        assert win.es_modo_zen is False
        assert vg.barra_toolbar_grafo.isVisible()
        assert vg.panel_ficha.isVisible()

        # Capturas a 1600, 1280, 1024 y 900 px en dos temas
        DIR_CAPTURAS_R7_D.mkdir(parents=True, exist_ok=True)
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            for ancho in (1600, 1280, 1024, 900):
                win.resize(ancho, 820)
                QApplication.processEvents()
                win.grab().save(str(DIR_CAPTURAS_R7_D / f"{tema}_{ancho}.png"))

        win.close()
    finally:
        tm.establecer_tema(prev_tema)
