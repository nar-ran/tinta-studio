"""Tests de regresión Ronda 11 · Bloque A (R11-01: estabilidad y concurrencia)."""

from __future__ import annotations

import threading
from PySide6.QtWidgets import QApplication

import src.core.spellcheck as sc_mod
from src.core.tareas_async import TareaRunnable
from src.ui.main_window import MainWindow
from tests.fixtures.libro_largo import crear_libro_largo_sintetico


def test_r11_01_cancelar_tarea_no_desconecta_y_hunspell_lock(monkeypatch):
    def _dummy():
        return 42

    tarea = TareaRunnable(_dummy)
    recibidos = []
    tarea.signals.terminado.connect(recibidos.append)
    tarea.cancelar()
    assert tarea.cancelada is True
    # No debe lanzar RuntimeWarning ni excepción al emitir si se llamara run()
    tarea.run()
    assert recibidos == []

    # Dos hilos llamando obtener_diccionario_hunspell("es") en paralelo -> una sola carga
    llamadas = []

    class _FakeDict:
        @classmethod
        def from_files(cls, _ruta):
            llamadas.append(1)
            return object()

    sc_mod._HUNSPELL_CACHE.pop("es", None)
    try:
        monkeypatch.setattr("spylls.hunspell.Dictionary", _FakeDict, raising=False)
        resultados = []
        barrera = threading.Barrier(2)

        def _worker():
            barrera.wait(timeout=2)
            resultados.append(sc_mod.obtener_diccionario_hunspell("es"))

        h1 = threading.Thread(target=_worker)
        h2 = threading.Thread(target=_worker)
        h1.start()
        h2.start()
        h1.join(timeout=5)
        h2.join(timeout=5)
        assert len(llamadas) == 1
        assert len(resultados) == 2 and resultados[0] is resultados[1]
    finally:
        sc_mod._HUNSPELL_CACHE.pop("es", None)


def test_r11_01_abrir_y_cerrar_a_los_50ms_veinte_veces_sin_segfault(qtbot, tmp_path):
    dst = crear_libro_largo_sintetico(tmp_path / "largo_stress.tinta")
    for _ in range(20):
        win = MainWindow(ruta_proyecto=str(dst))
        qtbot.addWidget(win)
        win.show()
        win._recalcular_menciones_async()
        qtbot.wait(50)
        win.close()
        QApplication.processEvents()
