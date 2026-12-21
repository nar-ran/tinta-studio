"""Tests para el diálogo «Acerca de», licencias de terceros y diccionarios."""

from __future__ import annotations

from pathlib import Path

from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.about_dialog import (
    COMPONENTES_TERCEROS,
    AboutDialog,
    ThirdPartyLicensesDialog,
    obtener_version_app,
)
from src.ui.main_window import MainWindow


def test_archivos_licencia_diccionarios_presentes():
    carpeta = Path(__file__).resolve().parent.parent / "assets" / "dictionaries"
    esperados = (
        "LICENSE_es_ES.md",
        "README_es_ES.txt",
        "GPLv3.txt",
        "LGPLv3.txt",
        "MPL-1.1.txt",
        "LICENSE_en_US.txt",
    )
    for nombre in esperados:
        ruta = carpeta / nombre
        assert ruta.exists(), f"Falta archivo de licencia de diccionario: {ruta}"
        assert ruta.stat().st_size > 100


def test_about_dialog_y_licencias_terceros(qtbot, monkeypatch):
    dlg = AboutDialog()
    qtbot.addWidget(dlg)

    assert "Tinta Studio" in dlg.lbl_nombre.text()
    assert obtener_version_app() in dlg.lbl_version.text()
    assert "nar-ran (Nikol)" in dlg.lbl_autora.text()
    assert "MIT License" in dlg.lbl_licencia.text()
    assert dlg.btn_licencias_terceros.text()

    abierto = []
    monkeypatch.setattr(
        ThirdPartyLicensesDialog,
        "exec",
        lambda self_lic: abierto.append(self_lic.tabla.rowCount()) or 0,
    )
    dlg.btn_licencias_terceros.click()
    assert abierto == [len(COMPONENTES_TERCEROS)]

    dlg_lic = ThirdPartyLicensesDialog(parent=dlg)
    qtbot.addWidget(dlg_lic)
    nombres = [dlg_lic.tabla.item(i, 0).text() for i in range(dlg_lic.tabla.rowCount())]
    licencias = [dlg_lic.tabla.item(i, 2).text() for i in range(dlg_lic.tabla.rowCount())]
    todo = " | ".join(nombres)
    assert "PySide6" in todo
    assert "Phosphor" in todo
    assert "RapidOCR" in todo
    assert "PaddleOCR" in todo
    assert "es_ES" in todo
    assert "en_US" in todo
    assert "python-docx" in todo
    assert any("LGPL-3.0" in lic for lic in licencias)
    assert any("MPL-1.1" in lic for lic in licencias)
    dlg_lic.close()
    dlg.close()


def test_main_window_muestra_about_dialog(qtbot, tmp_path, monkeypatch):
    db = tmp_path / "about.tinta"
    crear_nuevo_proyecto(db, "Acerca")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)

    llamado = []
    monkeypatch.setattr(AboutDialog, "exec", lambda self_dlg: llamado.append(self_dlg.windowTitle()) or 0)
    win.top_bar.act_acerca.trigger()
    assert llamado == ["Acerca de Tinta Studio"]
    win.close()
