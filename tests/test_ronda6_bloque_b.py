"""Tests de flujo completo y píxeles para Ronda 6 · Bloque B (R6-05: el papel cambia con el tema)."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

import src.core.theme_manager as tm_mod
from src.core.theme_manager import (
    TEMAS,
    TEMAS_USUARIO,
    ThemeManager,
    obtener_color_papel,
    validar_tema_dict,
)
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


RUTA_ROSA = Path(__file__).resolve().parent.parent.parent / "Tinta Rosa.json"


def test_r6_05_papel_por_defecto_auto_y_validacion_json(tmp_path, monkeypatch):
    # 1. Todos los temas incluidos definen paper y paper_ink
    assert TEMAS["pergamino"]["paper"] == "#FDFBF7"
    assert TEMAS["pergamino"]["paper_ink"] == "#2C2825"
    for tid in ("tinta", "pergamino", "bosque", "contraste"):
        assert "paper" in TEMAS[tid] and "paper_ink" in TEMAS[tid]

    # 2. JSON con paper/paper_ink explícitos se conserva; sin ellos se deriva
    base = json.loads(RUTA_ROSA.read_text(encoding="utf-8"))
    con_papel = dict(base)
    con_papel["paper"] = "#FFF9F6"
    con_papel["paper_ink"] = "#3A2830"
    norm1, errs1, _ = validar_tema_dict(con_papel)
    assert not errs1 and norm1 is not None
    assert norm1["paper"] == "#FFF9F6"
    assert norm1["paper_ink"] == "#3A2830"

    sin_papel = dict(base)
    sin_papel.pop("paper", None)
    sin_papel.pop("paper_ink", None)
    norm2, errs2, _ = validar_tema_dict(sin_papel)
    assert not errs2 and norm2 is not None
    assert norm2["paper"].startswith("#")
    assert norm2["paper_ink"] == norm2["ink"]

    # 3. "auto" es la opción por defecto en ThemeManager cuando no hay clave previa
    settings = QSettings("Tinta Studio", "TintaStudio")
    prev_papel = settings.value("papel", None)
    try:
        settings.remove("papel")
        tm_nuevo = ThemeManager()
        assert tm_nuevo.papel_actual() == "auto"
    finally:
        if prev_papel is not None:
            settings.setValue("papel", prev_papel)


def test_r6_05_papel_cambia_con_tema_en_vivo_y_tres_colores_distintos(qtbot, tmp_path, monkeypatch):
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    papel_prev = tm.papel_actual()
    carpeta_temas = tmp_path / "temas_r6_b"
    monkeypatch.setattr(tm_mod, "DIR_TEMAS_USUARIO", carpeta_temas)

    try:
        base = json.loads(RUTA_ROSA.read_text(encoding="utf-8"))
        base["paper"] = "#FFF9F6"
        base["paper_ink"] = "#3A2830"
        ruta_rosa_tmp = tmp_path / "rosa_papel.json"
        ruta_rosa_tmp.write_text(json.dumps(base), encoding="utf-8")
        tm_mod.instalar_tema_archivo(ruta_rosa_tmp)

        tm.establecer_papel("auto")
        tm.establecer_tema("pergamino")

        db = tmp_path / "papel_auto.tinta"
        crear_nuevo_proyecto(db, "Papel Auto")
        win = MainWindow(ruta_proyecto=str(db))
        qtbot.addWidget(win)
        win.resize(1280, 800)
        win.show()
        QApplication.processEvents()

        # Capturar píxel del margen izquierdo del papel en Pergamino
        px_perg = win.editor_canvas.vista_paginada.grab().toImage().pixelColor(20, 100).name().upper()

        # Cambiar a Tinta con el capítulo abierto -> el papel cambia en <= 1 refresco
        tm.establecer_tema("tinta")
        QApplication.processEvents()
        px_tinta = win.editor_canvas.vista_paginada.grab().toImage().pixelColor(20, 100).name().upper()
        assert px_tinta != px_perg
        assert px_tinta == TEMAS["tinta"]["paper"]

        # Cambiar a Rosa -> tercer color distinto (#FFF9F6)
        tm.establecer_tema("rosa")
        QApplication.processEvents()
        px_rosa = win.editor_canvas.vista_paginada.grab().toImage().pixelColor(20, 100).name().upper()
        assert len({px_perg, px_tinta, px_rosa}) == 3
        assert obtener_color_papel("auto", "rosa") == "#FFF9F6"

        win.close()
    finally:
        for tid in list(TEMAS_USUARIO):
            TEMAS.pop(tid, None)
            TEMAS_USUARIO.discard(tid)
        tm.establecer_tema(tema_prev if tema_prev in TEMAS else "pergamino")
        tm.establecer_papel(papel_prev)
