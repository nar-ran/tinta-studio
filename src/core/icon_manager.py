from pathlib import Path
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtCore import QSize
import qtawesome as qta

CARPETA_ASSETS = Path(__file__).resolve().parent.parent.parent / "assets" / "icons"
RUTA_ICONO_ICO = CARPETA_ASSETS / "app.ico"
RUTA_ICONO_SVG = CARPETA_ASSETS / "icon-app-fondo.svg"

MAPA_ICONOS = {
    "feather": "ri.quill-pen-line",
    "scroll": "fa6s.scroll",
    "book-open-text": "mdi6.book-open-outline",
    "book-open": "mdi6.book-open-outline",
    "folder-open": "mdi6.folder-open-outline",
    "x": "ri.close-line",
    "info": "mdi6.information-outline",
    "pen-nib": "ri.quill-pen-line",
}


def obtener_icono_app() -> QIcon:
    icono = QIcon()
    for nombre in ["icon-app-fondo.svg", "app.ico", "app.png"]:
        ruta = CARPETA_ASSETS / nombre
        if ruta.exists():
            icono.addFile(str(ruta))
    return icono


def obtener_pixmap_app(tamano: int = 64) -> QPixmap:
    icono = obtener_icono_app()
    return icono.pixmap(QSize(tamano, tamano))


def obtener_icono(nombre: str, color: str = None, tamano: int = 20) -> QIcon:
    nombre_limpio = nombre.replace(".svg", "")
    if "." in nombre_limpio:
        id_libreria = nombre_limpio
    else:
        id_libreria = MAPA_ICONOS.get(nombre_limpio, f"fa6s.{nombre_limpio}")
    
    opciones = {}
    if color:
        opciones["color"] = color
    
    try:
        return qta.icon(id_libreria, **opciones)
    except (KeyError, ValueError, RuntimeError):
        return qta.icon("fa6s.circle-question", **opciones)


def obtener_pixmap(nombre: str, color: str = None, ancho: int = 24, alto: int = 24) -> QPixmap:
    icono = obtener_icono(nombre, color=color, tamano=max(ancho, alto))
    return icono.pixmap(QSize(ancho, alto))

