"""Tests de regresión Ronda 9 · Bloque C (R9-06)."""

from __future__ import annotations

import gc
import time

from PySide6.QtCore import Qt, QThreadPool, QTimer
from PySide6.QtWidgets import QApplication

from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.busy_overlay import BusyOverlay
from tests.fixtures.libro_largo import crear_libro_largo_sintetico


def test_r9_06_veinte_clics_seguidos_gana_ultimo_y_sin_bloqueo(qtbot, tmp_path):
    dst = crear_libro_largo_sintetico(tmp_path / "largo_c1.tinta")

    win = MainWindow(ruta_proyecto=str(dst))
    qtbot.addWidget(win)
    win.show()
    QThreadPool.globalInstance().waitForDone(3000)
    QApplication.processEvents()
    gc.collect()

    ticks: list[float] = [time.perf_counter()]
    timer = QTimer()
    timer.setInterval(50)
    timer.timeout.connect(lambda: ticks.append(time.perf_counter()))
    timer.start()

    ultimo_idx = 20
    caps = win.sidebar_izq.obtener_todos_los_capitulos()
    for i in range(1, ultimo_idx + 1):
        win.sidebar_izq.seleccionar_fila(i)
        QApplication.processEvents()

    qtbot.wait(280)
    timer.stop()

    assert win.editor_canvas.capitulo_actual_id() == caps[ultimo_idx]["id"]
    gaps = [b - a for a, b in zip(ticks, ticks[1:])]
    assert gaps and max(gaps) <= 0.85, f"Bloqueo detectado en bucle de eventos: max gap={max(gaps):.3f}s"
    win.close()


def test_r9_06_lanzador_muestra_indicador_ocupado_al_abrir(qtbot, tmp_path):
    dst = crear_libro_largo_sintetico(tmp_path / "largo_c2.tinta")

    dlg = LauncherDialog()
    qtbot.addWidget(dlg)
    dlg.show()
    QApplication.processEvents()

    observado = {"cursor_espera": False, "overlay_visible": False}
    orig_mostrar = BusyOverlay.mostrar

    def _spy_mostrar(self_ov, mensaje=None):
        orig_mostrar(self_ov, mensaje)
        cur = QApplication.overrideCursor()
        if cur is not None and cur.shape() == Qt.CursorShape.WaitCursor:
            observado["cursor_espera"] = True
        if self_ov.isVisible():
            observado["overlay_visible"] = True

    BusyOverlay.mostrar = _spy_mostrar
    try:
        assert dlg._abrir_ruta_validada(str(dst)) is True
    finally:
        BusyOverlay.mostrar = orig_mostrar

    assert observado["cursor_espera"] is True
    assert observado["overlay_visible"] is True
    assert QApplication.overrideCursor() is None
    dlg.close()
