import json
import logging
from pathlib import Path
from typing import Optional
from PySide6.QtGui import QGuiApplication

logger = logging.getLogger(__name__)

RUTA_FORMATOS_USUARIO = Path.home() / ".tinta_studio" / "formatos_pagina.json"

FORMATOS_BASE = {
    "A4": {"nombre": "A4 (210 × 297 mm)", "ancho_mm": 210, "alto_mm": 297, "personalizado": False},
    "Carta": {"nombre": "Carta / Letter (216 × 279 mm)", "ancho_mm": 216, "alto_mm": 279, "personalizado": False},
    "Oficio": {"nombre": "Oficio / Legal (216 × 356 mm)", "ancho_mm": 216, "alto_mm": 356, "personalizado": False},
    "A5": {"nombre": "A5 (148 × 210 mm)", "ancho_mm": 148, "alto_mm": 210, "personalizado": False},
    "Media Carta": {"nombre": "Media Carta (140 × 216 mm)", "ancho_mm": 140, "alto_mm": 216, "personalizado": False},
}

MARGENES_BASE = {
    "Estrecho": (10, 10, 10, 10),
    "Normal": (16, 16, 16, 16),
    "Amplio": (25, 25, 25, 25),
}


def px_por_mm(dpi: Optional[float] = None) -> float:
    if dpi is not None and dpi > 0:
        return float(dpi) / 25.4
    app = QGuiApplication.instance()
    if app is not None:
        pantalla = QGuiApplication.primaryScreen()
        if pantalla is not None and pantalla.logicalDotsPerInch() > 0:
            return pantalla.logicalDotsPerInch() / 25.4
    return 96.0 / 25.4


def mm_a_px(mm: float, zoom: float = 1.0, dpi: Optional[float] = None) -> int:
    return max(1, round(mm * px_por_mm(dpi) * zoom))


def cargar_formatos_usuario() -> dict:
    if not RUTA_FORMATOS_USUARIO.exists():
        return {}
    try:
        with open(RUTA_FORMATOS_USUARIO, "r", encoding="utf-8") as f:
            datos = json.load(f)
            if isinstance(datos, dict):
                return datos
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("No se pudieron cargar los formatos de página del usuario: %s", exc)
    return {}


def guardar_formatos_usuario(datos: dict) -> None:
    try:
        RUTA_FORMATOS_USUARIO.parent.mkdir(parents=True, exist_ok=True)
        with open(RUTA_FORMATOS_USUARIO, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
    except OSError:
        logger.exception("No se pudieron guardar los formatos de página del usuario")


def obtener_todos_los_formatos() -> dict:
    todos = dict(FORMATOS_BASE)
    for clave, info in cargar_formatos_usuario().items():
        if clave not in FORMATOS_BASE and isinstance(info, dict):
            w = int(info.get("ancho_mm", 210))
            h = int(info.get("alto_mm", 297))
            todos[clave] = {
                "nombre": f"{clave} ({w} × {h} mm)",
                "ancho_mm": w,
                "alto_mm": h,
                "personalizado": True,
            }
    return todos
