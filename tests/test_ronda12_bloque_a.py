"""Tests de Ronda 12 Bloque A (R12-01..R12-03)."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtNetwork import QNetworkReply
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.core.config import obtener_settings
from src.core.texto import contar_palabras
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import guardar_proyecto_bd
from src.ui.main_window import MainWindow
from tests.test_ronda11_bloque_c import _FakeReply


def _crear_libro_tres_caps(tmp_path: Path) -> Path:
    ruta = tmp_path / "libro_r12_a.tinta"
    crear_nuevo_proyecto(ruta, "Libro R12 A")
    caps = [
        {
            "id": "cap_0",
            "tipo": "capitulo",
            "titulo": "Prólogo",
            "contenido": "<p>" + " ".join(["prologo"] * 12) + ".</p>",
            "notas": "",
            "palabras": 12,
            "orden": 0,
        },
        {
            "id": "cap_1",
            "tipo": "capitulo",
            "titulo": "Cap I",
            "contenido": "<p>" + " ".join(["uno"] * 25) + ".</p>",
            "notas": "",
            "palabras": 25,
            "orden": 1,
        },
        {
            "id": "cap_2",
            "tipo": "capitulo",
            "titulo": "Cap II",
            "contenido": "<p>" + " ".join(["eventualmente"] * 40) + ".</p>",
            "notas": "",
            "palabras": 40,
            "orden": 2,
        },
    ]
    guardar_proyecto_bd(str(ruta), caps)
    return ruta


def test_r12_01_marcas_gramatica_aisladas_por_capitulo(qtbot, tmp_path, monkeypatch):
    settings = obtener_settings()
    settings.setValue("herramientas/lt_activo", True)
    settings.setValue("herramientas/lt_consentimiento_fecha", "2026-12-20T12:00:00")

    ruta = _crear_libro_tres_caps(tmp_path)
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    respuesta = {
        "matches": [
            {
                "offset": 0,
                "length": 7,
                "message": "Sugerencia de prueba",
                "replacements": [{"value": "sé que"}],
                "rule": {"id": "REGLA_R12_01"},
            }
        ]
    }
    monkeypatch.setattr(
        "PySide6.QtNetwork.QNetworkAccessManager.post",
        lambda _self, req, data: _FakeReply(200, json.dumps(respuesta).encode("utf-8"), QNetworkReply.NetworkError.NoError, parent=_self),
    )

    # Revisar Prólogo (cap_0)
    win._revisar_gramatica_online()
    for _ in range(5):
        QApplication.processEvents()
    assert len(win.editor_canvas.editor_texto._marcas_gramatica) == 1
    assert len(win.editor_canvas.editor_texto.extraSelections()) == 1
    marca_prologo = win.editor_canvas.editor_texto._marcas_gramatica[0]

    # Cambiar a Cap. II (cap_2) sin aceptar
    win.sidebar_izq.seleccionar_fila(2)
    qtbot.waitUntil(lambda: win.editor_canvas.capitulo_actual_id() == "cap_2", timeout=2000)
    assert win.editor_canvas.editor_texto.extraSelections() == []

    menu = win.editor_canvas.editor_texto.construir_menu_contextual(QPoint(10, 10))
    assert all("sé que" not in a.text() for a in menu.actions())

    # Intentar aplicar la marca vieja del Prólogo mientras estamos en Cap. II no modifica ningún documento
    win.editor_canvas.editor_texto._aplicar_reemplazo_gramatica(marca_prologo, "sé que")
    assert "sé que" not in win.editor_canvas._documentos_cache["cap_0"].toPlainText()
    assert "sé que" not in win.editor_canvas.editor_texto.toPlainText()

    # Volver al Prólogo: la marca del Prólogo sigue ahí
    win.sidebar_izq.seleccionar_fila(0)
    qtbot.waitUntil(lambda: win.editor_canvas.capitulo_actual_id() == "cap_0", timeout=2000)
    assert len(win.editor_canvas.editor_texto.extraSelections()) == 1
    win.close()


def test_r12_02_conteo_palabras_estable_al_navegar_rapido(qtbot, tmp_path):
    ruta = _crear_libro_tres_caps(tmp_path)
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    esperados = {
        c["id"]: contar_palabras(win.editor_canvas._documentos_cache[c["id"]].toPlainText())
        if c["id"] in win.editor_canvas._documentos_cache
        else c["palabras"]
        for c in win.sidebar_izq.obtener_todos_los_capitulos()
    }
    total_inicial = sum(esperados.values())

    for fila in (2, 1, 2, 0, 1, 2):
        win.sidebar_izq.seleccionar_fila(fila)
        QTest.qWait(100)

    QTest.qWait(500)
    actuales = {c["id"]: c["palabras"] for c in win.sidebar_izq.obtener_todos_los_capitulos()}
    assert actuales == esperados
    assert win.sidebar_izq.obtener_total_palabras() == total_inicial
    win.close()


def test_r12_03_sin_cambios_pendientes_al_abrir_con_corrector(qtbot, tmp_path):
    settings = obtener_settings()
    settings.setValue("editor/corrector_ortografico", True)
    ruta = _crear_libro_tres_caps(tmp_path)

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    qtbot.waitUntil(
        lambda: win.editor_canvas._highlighter.corrector._hunspell is not None,
        timeout=4000,
    )
    QApplication.processEvents()
    assert win._cambios_pendientes is False
    win.close()
