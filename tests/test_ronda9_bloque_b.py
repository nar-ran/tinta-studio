"""Tests de regresión Ronda 9 · Bloque B (R9-05)."""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _PersonajeDialog, _RelacionDialog
from src.ui.widgets.combo_capitulo import ComboCapitulo

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_YOONMIN = RAIZ_REPO.parent / "No te gusto - YoonMin.tinta"


def test_r9_05_combo_capitulo_tildes_y_revert(qtbot):
    cb = ComboCapitulo()
    qtbot.addWidget(cb)
    cb.addItem("Cap. 1 · Inicio", 1)
    cb.addItem("Cap. 2 · La última memoria", 2)
    cb.addItem("Cap. 67 · Extra · La reina del drama", 67)
    cb.setCurrentIndex(0)

    # Búsqueda sin tildes ("ultima" -> "La última memoria")
    cb.lineEdit().setText("ultima")
    cb.lineEdit().textEdited.emit("ultima")
    assert cb._proxy.rowCount() == 1
    cb.lineEdit().returnPressed.emit()
    assert cb.currentData() == 2

    # Texto inválido revierte al valor anterior al perder foco
    cb.lineEdit().setText("no existe esto")
    cb._validar_o_revertir()
    assert cb.currentData() == 2
    assert "última memoria" in cb.currentText()
    cb.close()


def test_r9_05_yoonmin_relacion_reina_y_filtro_sidebar(qtbot, tmp_path):
    assert RUTA_YOONMIN.exists(), f"No se encontró {RUTA_YOONMIN}"
    dst = tmp_path / RUTA_YOONMIN.name
    shutil.copy2(RUTA_YOONMIN, dst)

    win = MainWindow(ruta_proyecto=str(dst))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    # Verificar ComboCapitulo en inspector y barra de personajes
    assert all(isinstance(cb, ComboCapitulo) for cb in win.sidebar_der._arcos_combos.values())
    assert isinstance(win.vista_personajes.combo_ir_a_capitulo, ComboCapitulo)

    # Diálogo de relación: escribir "reina" en Surge en capítulo deja solo extras de La reina del drama
    pjs = win.vista_personajes.grafo.obtener_todos_los_personajes()
    dlg_rel = _RelacionDialog(
        pjs,
        capitulos_info=win.vista_personajes.capitulos_info,
        catalogos_seccion=win._catalogos_proyecto.get("seccion"),
    )
    qtbot.addWidget(dlg_rel)
    assert isinstance(dlg_rel.combo_capitulo, ComboCapitulo)
    dlg_rel.combo_capitulo.lineEdit().setText("reina")
    dlg_rel.combo_capitulo.lineEdit().textEdited.emit("reina")
    filtrados = [
        dlg_rel.combo_capitulo._proxy.data(dlg_rel.combo_capitulo._proxy.index(r, 0), Qt.ItemDataRole.DisplayRole)
        for r in range(dlg_rel.combo_capitulo._proxy.rowCount())
    ]
    assert filtrados and all("reina" in t.lower() for t in filtrados)
    dlg_rel.combo_capitulo.lineEdit().returnPressed.emit()
    assert "reina" in dlg_rel.combo_capitulo.currentText().lower()
    dlg_rel.close()

    dlg_pj = _PersonajeDialog(
        capitulos_info=win.vista_personajes.capitulos_info,
        catalogos_seccion=win._catalogos_proyecto.get("seccion"),
    )
    qtbot.addWidget(dlg_pj)
    assert isinstance(dlg_pj.combo_aparicion, ComboCapitulo)
    dlg_pj.close()

    # Filtro de lista de capítulos del Manuscrito: escribir "67" deja visible solo Cap. 67
    sb = win.sidebar_izq
    sb.input_buscar_capitulo.setText("67")
    QApplication.processEvents()
    visibles = [r for r in range(sb.modelo.rowCount()) if not sb.lista_capitulos.isRowHidden(r)]
    assert visibles == [67]
    assert sb.lista_capitulos.dragEnabled() is False
    assert sb.lbl_filtro_nota.isHidden() is False

    sb.limpiar_filtro_capitulos()
    QApplication.processEvents()
    visibles_despues = [r for r in range(sb.modelo.rowCount()) if not sb.lista_capitulos.isRowHidden(r)]
    assert len(visibles_despues) == 99
    assert sb.lista_capitulos.dragEnabled() is True
    assert sb.lbl_filtro_nota.isHidden() is True
    win.close()
