import os
from pathlib import Path
import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"


@pytest.fixture(autouse=True)
def aislar_home_usuario(tmp_path, monkeypatch):
    """Redirige Path.home() y rutas de configuración a una carpeta temporal en todos los tests."""
    home_falso = tmp_path / "home"
    home_falso.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home_falso))

    import src.core.history_manager as hm
    monkeypatch.setattr(hm, "RUTA_HISTORIAL", home_falso / ".tinta_studio" / "recientes.json")

    import src.ui.dialogs.page_setup_dialog as psd
    monkeypatch.setattr(psd, "RUTA_FORMATOS_USUARIO", home_falso / ".tinta_studio" / "formatos_pagina.json")

    return home_falso
