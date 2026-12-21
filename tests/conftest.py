import os
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings, QThreadPool
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

os.environ["QT_QPA_PLATFORM"] = "offscreen"

_GUARDIA_VALOR_ORIGINAL: object = None


def pytest_sessionstart(session):
    """Lee la configuración real de la usuaria antes de correr la suite (R9-04 guardia)."""
    global _GUARDIA_VALOR_ORIGINAL
    nativo = QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, "Tinta Studio", "TintaStudio")
    _GUARDIA_VALOR_ORIGINAL = nativo.value("tema", None)


def pytest_sessionfinish(session, exitstatus):
    """Verifica que ningún test haya alterado la configuración real de la usuaria."""
    nativo = QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, "Tinta Studio", "TintaStudio")
    actual = nativo.value("tema", None)
    assert actual == _GUARDIA_VALOR_ORIGINAL, (
        f"La suite modificó el tema real en el registro: {_GUARDIA_VALOR_ORIGINAL!r} -> {actual!r}"
    )


@pytest.fixture(autouse=True)
def aislar_home_usuario(tmp_path, monkeypatch):
    """Redirige Path.home(), TINTA_CONFIG_DIR y ThemeManager a carpetas temporales."""
    home_falso = tmp_path / "home"
    home_falso.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home_falso))

    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("TINTA_CONFIG_DIR", str(cfg_dir))

    import src.core.history_manager as hm
    monkeypatch.setattr(hm, "RUTA_HISTORIAL", home_falso / ".tinta_studio" / "recientes.json")

    import src.core.pagina as pg
    monkeypatch.setattr(pg, "RUTA_FORMATOS_USUARIO", home_falso / ".tinta_studio" / "formatos_pagina.json")

    import src.core.theme_manager as tm_mod
    tm_mod.ThemeManager._instancia = None
    yield home_falso
    tm_mod.ThemeManager._instancia = None


@pytest.fixture(autouse=True)
def bloquear_dialogos_modales_sin_mock(monkeypatch):
    """Falla de inmediato si un test intenta abrir un diálogo modal real sin mock (R9-09)."""
    def _prohibido(nombre: str):
        def _fn(*_args, **_kwargs):
            raise AssertionError(f"Diálogo modal real invocado sin mock en test: {nombre}")
        return _fn

    monkeypatch.setattr(QDialog, "exec", _prohibido("QDialog.exec"))
    monkeypatch.setattr(QMessageBox, "exec", _prohibido("QMessageBox.exec"))
    for metodo in ("question", "information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, metodo, staticmethod(_prohibido(f"QMessageBox.{metodo}")))
    for metodo_fd in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        monkeypatch.setattr(QFileDialog, metodo_fd, staticmethod(_prohibido(f"QFileDialog.{metodo_fd}")))


@pytest.fixture(autouse=True)
def esperar_tareas_segundo_plano():
    """Espera a que terminen las tareas de QThreadPool tras cada test (R11-01)."""
    yield
    import gc
    from PySide6.QtCore import QEvent

    QThreadPool.globalInstance().waitForDone(5000)
    app = QApplication.instance()
    if app is not None:
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
    gc.collect()
    if app is not None:
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


@pytest.fixture(autouse=True)
def bloquear_red_real(monkeypatch):
    """Bloquea peticiones HTTP reales de QtNetwork en toda la suite (R11-07)."""
    from PySide6.QtNetwork import QNetworkAccessManager

    def _prohibido_red(*_args, **_kwargs):
        raise AssertionError("Petición de red real bloqueada en tests (R11-07)")

    monkeypatch.setattr(QNetworkAccessManager, "post", _prohibido_red)
    monkeypatch.setattr(QNetworkAccessManager, "get", _prohibido_red)
    monkeypatch.setattr(QNetworkAccessManager, "sendCustomRequest", _prohibido_red)
