"""Tests de regresión Ronda 11 · Bloque B (R11-02 y R11-03: apertura y tema en Personajes)."""

from __future__ import annotations

import time
from PySide6.QtWidgets import QApplication

import src.core.spellcheck as sc_mod
from src.core.menciones_service import _es_palabra_comun, contar_menciones_texto
from src.core.theme_manager import ThemeManager
from src.ui.main_window import MainWindow
from tests.fixtures.libro_largo import crear_libro_largo_sintetico


def test_r11_02_es_palabra_comun_no_usa_hunspell(monkeypatch):
    def _prohibido(*_a, **_k):
        raise AssertionError("No debe cargar Hunspell desde _es_palabra_comun")

    monkeypatch.setattr(sc_mod, "obtener_diccionario_hunspell", _prohibido)
    assert _es_palabra_comun("rosa") is True
    assert _es_palabra_comun("príncipe") is True
    assert _es_palabra_comun("xzqwertyy") is False

    res = contar_menciones_texto(
        "Tengo rosa roja para Rosa en el jardín.",
        [{"id": "p_rosa", "nombre": "Rosa", "alias": ""}],
    )
    assert res["p_rosa"][0] == 1


def test_r11_02_y_03_apertura_diferida_y_tema_en_personajes_rapido(qtbot, tmp_path):
    dst = crear_libro_largo_sintetico(tmp_path / "largo_r11_b.tinta")
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    try:
        tm.aplicar_configuracion(tema="pergamino", papel="auto")
        win = MainWindow(ruta_proyecto=str(dst))
        qtbot.addWidget(win)
        win.show()
        QApplication.processEvents()

        # Grafo diferido hasta entrar a Personajes
        assert win.vista_personajes._render_pendiente is True
        assert win.vista_personajes._items_nodos == {}

        win.top_bar.act_personajes.trigger()
        qtbot.waitUntil(
            lambda: not win._menciones_en_curso and not win.vista_personajes._render_pendiente,
            timeout=5000,
        )
        qtbot.wait(150)
        QApplication.processEvents()
        assert win.vista_personajes._render_pendiente is False
        nodos_antes = dict(win.vista_personajes._items_nodos)
        assert len(nodos_antes) == 30

        # R11-03: cambiar tema con Personajes abierto (< 800 ms y sin recrear nodos)
        t0 = time.perf_counter()
        tm.aplicar_configuracion(tema="tinta")
        QApplication.processEvents()
        dt = time.perf_counter() - t0
        assert dt < 0.80, f"Cambio de tema con Personajes abierto tardó {dt:.3f}s"
        for pid, item in nodos_antes.items():
            assert win.vista_personajes._items_nodos[pid] is item
        win.close()
    finally:
        tm.aplicar_configuracion(tema=tema_prev, papel="auto")
