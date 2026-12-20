"""Tests de regresión Ronda 10 · Bloque A (R10-01 y R10-02)."""

from __future__ import annotations

import time
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication

import src.core.menciones_service as ms_mod
from src.core.menciones_service import calcular_menciones_proyecto
from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import cargar_menciones_bd, guardar_menciones_bd
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from tests.fixtures.libro_largo import crear_libro_largo_sintetico


def test_r10_01_preferencias_aplicar_sin_cambios_y_una_emision(qtbot, tmp_path):
    ruta = tmp_path / "r10_01.tinta"
    crear_nuevo_proyecto(ruta, "R10-01")
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    papel_prev = tm.papel_actual()
    qss_prev = tm.qss_personalizado_path()
    try:
        tm.aplicar_configuracion(tema="pergamino", papel="auto", qss_extra="")
        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        QThreadPool.globalInstance().waitForDone(2000)

        prefs = PreferencesDialog(ruta_proyecto=str(ruta), parent=win)
        qtbot.addWidget(prefs)
        prefs.preferencias_aplicadas.connect(win._aplicar_preferencias)

        emisiones = []
        tm.tema_cambiado.connect(emisiones.append)
        try:
            t0 = time.perf_counter()
            prefs._aplicar()
            dt = time.perf_counter() - t0
            assert emisiones == [], "No debe emitirse tema_cambiado si no hubo cambios"
            assert dt < 0.25, f"Aplicar sin cambios tardó demasiado: {dt:.3f}s"

            # Cambiar solo el tema -> exactamente 1 emisión
            prefs._seleccionar_tema_tarjeta("tinta")
            prefs._aplicar()
            assert len(emisiones) == 1
        finally:
            try:
                tm.tema_cambiado.disconnect(emisiones.append)
            except RuntimeError:
                pass
        prefs.close()
        win.close()
    finally:
        tm.aplicar_configuracion(tema=tema_prev, papel=papel_prev, qss_extra=qss_prev)


def test_r10_01_cache_barata_cero_normalizaciones_en_segunda_apertura(tmp_path, monkeypatch):
    dst = crear_libro_largo_sintetico(tmp_path / "largo_cache.tinta")
    from src.database.repository import cargar_grafo_bd, cargar_proyecto_bd

    caps, _ = cargar_proyecto_bd(dst)
    pjs, _ = cargar_grafo_bd(dst)
    res1 = calcular_menciones_proyecto(caps, pjs, [])
    assert res1["nuevas_filas"]
    guardar_menciones_bd(dst, res1["nuevas_filas"])

    llamadas_norm = []
    orig_norm = ms_mod._normalizar_1a1

    def _espia_norm(txt: str) -> str:
        llamadas_norm.append(len(txt))
        return orig_norm(txt)

    monkeypatch.setattr(ms_mod, "_normalizar_1a1", _espia_norm)
    cache = cargar_menciones_bd(dst)
    res2 = calcular_menciones_proyecto(caps, pjs, cache)
    assert res2["nuevas_filas"] == []
    assert llamadas_norm == [], f"No debe normalizar capítulos con caché válida: {len(llamadas_norm)} llamadas"


def test_r10_02_inspector_muestra_analizando_al_cambiar_capitulo(qtbot, tmp_path):
    ruta = tmp_path / "r10_02.tinta"
    crear_nuevo_proyecto(ruta, "R10-02")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()

    win.editor_canvas.editor_texto.setPlainText("Texto largo " * 30)
    win._actualizar_analisis_inspector()
    assert "Lectura:" in win.sidebar_der.lbl_tiempo_lectura.text()

    win.sidebar_izq.agregar_nuevo_capitulo()
    qtbot.wait(200)
    # Inmediatamente después de cargar el nuevo capítulo, antes de que venza _timer_analisis:
    assert win.sidebar_der.lbl_tiempo_lectura.text() == "Analizando…"
    assert win.sidebar_der.lbl_ritmo_valor.text() == "Analizando…"

    qtbot.waitUntil(
        lambda: win.sidebar_der.lbl_tiempo_lectura.text() != "Analizando…",
        timeout=2500,
    )
    assert win.sidebar_der.lbl_tiempo_lectura.text() != "Analizando…"
    win.close()
