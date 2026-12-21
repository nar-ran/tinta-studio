"""Tests de regresión Ronda 8 · Bloque D (R8-10 a R8-14) con el libro YoonMin."""

from __future__ import annotations

import re
import shutil
import time
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from src.core.theme_manager import TEMAS, ThemeManager, eliminar_tema_usuario, instalar_tema_archivo
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import NodoPersonajeItem, _TiraAparicionesWidget

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_YOONMIN = RAIZ_REPO.parent / "No te gusto - YoonMin.tinta"
RUTA_ROSA_NOCHE = RAIZ_REPO / "tests" / "fixtures" / "temas" / "Tinta Rosa noche.json"
DIR_CAPTURAS_R8_D = RAIZ_REPO / "captures" / "r8" / "bloque_d"

_RE_CAP_ROMANO = re.compile(r"\bCap\.\s+[IVXLCDM]+\b")


def _copiar_yoonmin(tmp_path: Path) -> Path:
    dst = tmp_path / RUTA_YOONMIN.name
    shutil.copy2(RUTA_YOONMIN, dst)
    return dst


@pytest.mark.libro_usuario
def test_r8_10_y_11_y_12_y_13_y_14_yoonmin_completo(qtbot, tmp_path):
    if not RUTA_YOONMIN.exists():
        pytest.skip("Libro privado de la usuaria no disponible")
    dst = _copiar_yoonmin(tmp_path)

    t0 = time.perf_counter()
    win = MainWindow(ruta_proyecto=str(dst))
    qtbot.addWidget(win)
    win.resize(1280, 820)
    win.show()
    QApplication.processEvents()
    t_carga = time.perf_counter() - t0
    assert t_carga <= 3.0, f"Carga demasiado lenta: {t_carga:.2f}s"

    # Cambiar a vista Personajes
    win.top_bar.act_personajes.trigger()
    QApplication.processEvents()
    vp = win.vista_personajes

    # R8-10: Ir a "67" y pulsar Enter -> Cap. 67 activo
    vp.input_ir_a_capitulo.setText("67")
    vp.input_ir_a_capitulo.returnPressed.emit()
    QApplication.processEvents()
    assert "Cap. 67" in vp.lbl_cap_activo.text()

    # R8-10: Teclado PageUp desde capítulo 1 lleva al 11
    vp.slider_capitulo.setValue(1)
    vp.slider_capitulo.setFocus()
    QApplication.processEvents()
    QTest.keyClick(vp.slider_capitulo, Qt.Key.Key_PageUp)
    QApplication.processEvents()
    assert vp.slider_capitulo.value() == 11

    # R8-11: Ningún número romano en etiquetas de capítulo (catálogo arábigo)
    assert not _RE_CAP_ROMANO.search(vp.lbl_cap_activo.text())
    for b in vp.findChildren(QPushButton, "graph_tl_romano"):
        assert not re.fullmatch(r"[IVXLCDM]+", b.text().strip()), f"Romano en barra: {b.text()}"
    for lbl in vp.panel_ficha.findChildren(QLabel):
        assert not _RE_CAP_ROMANO.search(lbl.text()), f"Romano en ficha: {lbl.text()}"
    for cb in win.sidebar_der._arcos_combos.values():
        for i in range(cb.count()):
            assert not _RE_CAP_ROMANO.search(cb.itemText(i)), f"Romano en inspector: {cb.itemText(i)}"

    # R8-12: Tira de apariciones compacta (> 30 capítulos)
    tiras = vp.panel_ficha.findChildren(_TiraAparicionesWidget)
    assert len(tiras) == 1
    assert any("de 99 capítulos" in lbl.text() for lbl in vp.panel_ficha.findChildren(QLabel))

    # R8-13: Nodos sin nombres repetidos
    vp._seleccionar_modo_vista("todos")
    QApplication.processEvents()
    nodos = [it for it in vp.scene.items() if isinstance(it, NodoPersonajeItem)]
    assert len(nodos) >= 10
    etiquetas_nodos = [str(it.datos.get("nombre_corto") or (it.datos.get("atributos") or {}).get("nombre_corto") or it.datos.get("nombre") or "") for it in nodos]
    assert len(etiquetas_nodos) == len(set(etiquetas_nodos)), f"Etiquetas duplicadas: {etiquetas_nodos}"

    # R8-14: Cerrar con tareas en segundo plano sin RuntimeError
    win.close()
    QApplication.processEvents()


@pytest.mark.libro_usuario
def test_r8_capturas_bloque_d(qtbot, tmp_path):
    if not RUTA_YOONMIN.exists():
        pytest.skip("Libro privado de la usuaria no disponible")
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    tid_rn = None
    try:
        norm, errores, _ = instalar_tema_archivo(RUTA_ROSA_NOCHE)
        assert not errores and norm
        tid_rn = norm["id"]
        dst = _copiar_yoonmin(tmp_path)
        win = MainWindow(ruta_proyecto=str(dst))
        qtbot.addWidget(win)
        win.resize(1280, 820)
        win.show()
        win.top_bar.act_personajes.trigger()
        QApplication.processEvents()
        DIR_CAPTURAS_R8_D.mkdir(parents=True, exist_ok=True)
        for tid, nombre in (("pergamino", "yoonmin_pergamino"), (tid_rn, "yoonmin_rosa_noche")):
            tm.establecer_tema(tid)
            QApplication.processEvents()
            win.grab().save(str(DIR_CAPTURAS_R8_D / f"{nombre}.png"))
        win.close()
    finally:
        if tid_rn:
            eliminar_tema_usuario(tid_rn)
        tm.establecer_tema(prev_tema if prev_tema in TEMAS else "pergamino")
