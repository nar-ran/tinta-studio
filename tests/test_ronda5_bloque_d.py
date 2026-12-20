"""Tests de flujo completo para Ronda 5 · Bloque D (R5-12 a R5-15)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

import src.core.theme_manager as tm_mod
from src.core.theme_manager import (
    TEMAS,
    TEMAS_USUARIO,
    ThemeManager,
    cargar_temas_usuario,
    validar_tema_dict,
)
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow


RUTA_ROSA_REPO = Path(__file__).resolve().parent / "fixtures" / "temas" / "Tinta Rosa.json"


@pytest.fixture
def dir_temas_aislado(tmp_path, monkeypatch):
    carpeta = tmp_path / "temas_usuario"
    monkeypatch.setattr(tm_mod, "DIR_TEMAS_USUARIO", carpeta)
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    yield carpeta
    for tid in list(TEMAS_USUARIO):
        TEMAS.pop(tid, None)
        TEMAS_USUARIO.discard(tid)
    tm.establecer_tema(tema_prev if tema_prev in TEMAS else "pergamino")


def test_r5_13_validacion_colision_y_contraste():
    base = json.loads(RUTA_ROSA_REPO.read_text(encoding="utf-8"))

    # Falta clave obligatoria -> rechazada nombrando la clave
    sin_bg = dict(base)
    del sin_bg["bg"]
    norm, errs, _ = validar_tema_dict(sin_bg)
    assert norm is None
    assert any("bg" in e for e in errs)

    # Color inválido -> rechazado nombrando la clave
    mal_gold = dict(base)
    mal_gold["gold"] = "rojo"
    norm2, errs2, _ = validar_tema_dict(mal_gold)
    assert norm2 is None
    assert any("gold" in e for e in errs2)

    # Sin id -> generado desde nombre sin tildes
    sin_id = dict(base)
    del sin_id["id"]
    sin_id["nombre"] = "Mi Tema Cálido"
    norm3, errs3, _ = validar_tema_dict(sin_id)
    assert not errs3 and norm3 is not None
    assert norm3["id"] == "mi-tema-calido"

    # Colisión con tema incluido -> sufijo -2
    colision = dict(base)
    colision["id"] = "pergamino"
    norm4, errs4, _ = validar_tema_dict(colision)
    assert not errs4 and norm4 is not None
    assert norm4["id"] == "pergamino-2"

    # Contraste < 4.5:1 -> avisa pero permite importar
    bajo_contraste = dict(base)
    bajo_contraste["text"] = "#FFFFFF"
    bajo_contraste["bg"] = "#F7EEE5"
    norm5, errs5, adv5 = validar_tema_dict(bajo_contraste)
    assert not errs5 and norm5 is not None
    assert any("text" in a and "bg" in a for a in adv5)


def test_r5_14_importar_tarjeta_menu_eliminar_y_qss_plegado(qtbot, tmp_path, monkeypatch, dir_temas_aislado):
    copia_rosa = tmp_path / "origen_rosa.json"
    shutil.copy2(RUTA_ROSA_REPO, copia_rosa)

    dlg = PreferencesDialog()
    qtbot.addWidget(dlg)
    dlg.show()

    # Sección QSS adicional plegada por defecto
    assert not dlg.panel_avanzado_qss.isVisible()
    dlg.btn_toggle_qss.click()
    assert dlg.panel_avanzado_qss.isVisible()

    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(copia_rosa), "")))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))

    dlg._importar_tema_json()
    assert "rosa" in TEMAS
    assert "rosa" in TEMAS_USUARIO
    assert (dir_temas_aislado / "rosa.json").exists()

    # Borrar el archivo original no afecta al tema instalado
    copia_rosa.unlink()
    TEMAS.pop("rosa", None)
    TEMAS_USUARIO.discard("rosa")
    cargados = cargar_temas_usuario()
    assert "rosa" in cargados
    assert "rosa" in dlg._tarjetas_tema
    assert dlg._tarjetas_tema["rosa"]._btn_menu is not None

    # Aplicar tema Rosa
    dlg._seleccionar_tema_tarjeta("rosa")
    dlg._aplicar()
    assert ThemeManager.instancia().tema_actual() == "rosa"

    # Eliminar tema activo vuelve a Pergamino
    dlg2 = PreferencesDialog()
    qtbot.addWidget(dlg2)
    dlg2._eliminar_tema_por_id("rosa")
    assert "rosa" not in TEMAS
    assert not (dir_temas_aislado / "rosa.json").exists()
    assert ThemeManager.instancia().tema_actual() == "pergamino"


def test_r5_15_tinta_rosa_sin_colores_pergamino(qtbot, tmp_path, dir_temas_aislado):
    norm, errs, _ = tm_mod.instalar_tema_archivo(RUTA_ROSA_REPO)
    assert not errs and norm is not None

    tm = ThemeManager.instancia()
    tm.establecer_tema("rosa")

    ruta = tmp_path / "rosa_test.tinta"
    crear_nuevo_proyecto(ruta, "Prueba Rosa")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.vista_personajes.grafo.agregar_personaje(id="p1", nombre="Elena", rol="Protagonista")
    win.vista_personajes.refrescar_grafo()

    colores_pergamino = {"#9A6B1E", "#E7E1D6", "#F3EFE7", "#D3CBBD"}

    # Revisar QPalette de la aplicación
    qpal = QApplication.palette()
    for role in (
        qpal.ColorRole.Window,
        qpal.ColorRole.Base,
        qpal.ColorRole.WindowText,
        qpal.ColorRole.Highlight,
    ):
        assert qpal.color(role).name().upper() not in colores_pergamino

    # Revisar QSS en Manuscrito y Personajes
    win.show()
    for idx in (0, 1):
        win.top_bar.act_manuscrito.trigger() if idx == 0 else win.top_bar.act_personajes.trigger()
        for w in [win] + win.findChildren(QWidget):
            qss = w.styleSheet().upper()
            for hex_p in colores_pergamino:
                assert hex_p not in qss, f"Color de Pergamino {hex_p} encontrado en {w.objectName()}"

    win.close()
