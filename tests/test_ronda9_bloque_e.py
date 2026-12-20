"""Tests de regresión Ronda 9 · Bloque E (R9-09)."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import NodoPersonajeItem
from tests.fixtures.libro_largo import crear_libro_largo_sintetico


def test_r9_09_generador_libro_largo_sintetico(qtbot, tmp_path):
    ruta = crear_libro_largo_sintetico(tmp_path / "sintetico.tinta")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    caps = win.sidebar_izq.obtener_todos_los_capitulos()
    assert len(caps) == 99
    assert sum(int(c.get("palabras", 0)) for c in caps) >= 190000

    win.top_bar.act_personajes.trigger()
    QApplication.processEvents()
    win.vista_personajes._seleccionar_modo_vista("todos")
    QApplication.processEvents()

    nodos = [it for it in win.vista_personajes.scene.items() if isinstance(it, NodoPersonajeItem)]
    assert len(nodos) == 30
    etiquetas = [it.datos.get("nombre") for it in nodos]
    assert len(etiquetas) == len(set(etiquetas))
    win.close()


def test_r9_09_guardia_dialogos_modales_sin_mock(qtbot):
    dlg = QDialog()
    qtbot.addWidget(dlg)
    with pytest.raises(AssertionError, match="Diálogo modal real invocado sin mock"):
        dlg.exec()
    with pytest.raises(AssertionError, match="Diálogo modal real invocado sin mock"):
        QMessageBox.question(None, "T", "M")
    with pytest.raises(AssertionError, match="Diálogo modal real invocado sin mock"):
        QFileDialog.getOpenFileName(None, "Abrir")
