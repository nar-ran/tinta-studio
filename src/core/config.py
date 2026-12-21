"""Punto único de configuración de la aplicación (R9-04)."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings

_MIGRACION_HECHA = False
CORRECTOR_ACTIVO_DEFECTO = True
ARCOS_ACTIVO_DEFECTO = True


def _migrar_desde_registro_una_vez(ini_settings: QSettings) -> None:
    """Migra por única vez preferencias previas del registro nativo al formato INI."""
    global _MIGRACION_HECHA
    if _MIGRACION_HECHA:
        return
    _MIGRACION_HECHA = True
    if ini_settings.value("_migrado_registro", False, type=bool):
        return
    try:
        nativo = QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, "Tinta Studio", "TintaStudio")
        claves = nativo.allKeys()
        for clave in claves:
            if not ini_settings.contains(clave):
                ini_settings.setValue(clave, nativo.value(clave))
    except Exception:
        pass
    ini_settings.setValue("_migrado_registro", True)
    ini_settings.sync()


def obtener_settings() -> QSettings:
    """Devuelve el QSettings en formato INI; respeta TINTA_CONFIG_DIR para aislamiento en tests."""
    cfg_dir = os.environ.get("TINTA_CONFIG_DIR", "").strip()
    if cfg_dir:
        ruta_dir = Path(cfg_dir)
        ruta_dir.mkdir(parents=True, exist_ok=True)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(ruta_dir))
        return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "Tinta Studio", "TintaStudio")

    settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "Tinta Studio", "TintaStudio")
    _migrar_desde_registro_una_vez(settings)
    return settings
