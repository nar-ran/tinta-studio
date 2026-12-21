"""
Tinta Studio — Sistema de Temas y Estilos QSS (ThemeManager)
Centraliza las paletas de color y estilos de la aplicación
"""

import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, Any, Optional
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from src.core.config import obtener_settings

RUTA_CHEVRON = (Path(__file__).resolve().parent.parent.parent / "assets" / "icons" / "chevron-down.svg").as_posix()
_DIR_SVG_CACHE = Path.home() / ".tinta_studio" / "cache_icons"
DIR_TEMAS_USUARIO: Optional[Path] = None


def dir_temas_usuario() -> Path:
    if DIR_TEMAS_USUARIO is not None:
        return DIR_TEMAS_USUARIO
    return Path.home() / ".tinta_studio" / "temas"

CLAVES_COLOR_TEMA = (
    "bg", "panel", "line", "hover", "text", "muted", "dim", "head",
    "gold", "gold_hover", "gold_pressed", "green", "blue", "red", "ink", "on", "canvas",
)
TEMAS_INCLUIDOS = ("tinta", "pergamino", "bosque", "contraste")
TEMAS_USUARIO: set[str] = set()
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:.2f})"


def _rutas_svg_tema(nombre_tema: str) -> Dict[str, str]:
    """Genera SVGs de check, radio y chevron con los colores del tema en tiempo de ejecución."""
    t = obtener_paleta(nombre_tema)
    _DIR_SVG_CACHE.mkdir(parents=True, exist_ok=True)

    check_p = _DIR_SVG_CACHE / f"check_{t['id']}.svg"
    check_p.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14">'
        f'<path d="M3 7.2 L5.8 10 L11 4" fill="none" stroke="{t["on"]}" '
        f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        encoding="utf-8",
    )

    radio_p = _DIR_SVG_CACHE / f"radio_{t['id']}.svg"
    radio_p.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14">'
        f'<circle cx="7" cy="7" r="3.2" fill="{t["on"]}"/></svg>',
        encoding="utf-8",
    )

    chev_p = _DIR_SVG_CACHE / f"chevron_{t['id']}.svg"
    chev_p.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12">'
        f'<path d="M2.5 4.2 L6 7.8 L9.5 4.2" fill="none" stroke="{t["muted"]}" '
        f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        encoding="utf-8",
    )
    return {
        "check": check_p.as_posix(),
        "radio": radio_p.as_posix(),
        "chevron": chev_p.as_posix(),
    }


def construir_qpalette(nombre_tema: str = "pergamino") -> QPalette:
    """Construye una QPalette completa desde los tokens del tema."""
    t = obtener_paleta(nombre_tema)
    pal = QPalette()

    mapeo = [
        (QPalette.ColorRole.Window, t["bg"]),
        (QPalette.ColorRole.WindowText, t["text"]),
        (QPalette.ColorRole.Base, t["panel"]),
        (QPalette.ColorRole.AlternateBase, t["hover"]),
        (QPalette.ColorRole.Text, t["head"]),
        (QPalette.ColorRole.PlaceholderText, t["dim"]),
        (QPalette.ColorRole.Button, t["panel"]),
        (QPalette.ColorRole.ButtonText, t["text"]),
        (QPalette.ColorRole.BrightText, t["head"]),
        (QPalette.ColorRole.Highlight, t["gold"]),
        (QPalette.ColorRole.HighlightedText, t["on"]),
        (QPalette.ColorRole.Link, t["blue"]),
        (QPalette.ColorRole.ToolTipBase, t["panel"]),
        (QPalette.ColorRole.ToolTipText, t["head"]),
        (QPalette.ColorRole.Light, t["hover"]),
        (QPalette.ColorRole.Midlight, t["hover"]),
        (QPalette.ColorRole.Mid, t["line"]),
        (QPalette.ColorRole.Dark, t["line"]),
        (QPalette.ColorRole.Shadow, t["bg"]),
    ]
    for rol, color_hex in mapeo:
        pal.setColor(rol, QColor(color_hex))

    col_dim = QColor(t["dim"])
    for rol_dis in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, rol_dis, col_dim)

    return pal


def _qss_controles_comunes(nombre_tema: str = "pergamino") -> str:
    """Reglas QSS globales compartidas por ventana principal, lanzador y diálogos."""
    t = obtener_paleta(nombre_tema)
    svgs = _rutas_svg_tema(nombre_tema)
    blue_hover = _rgba(t["blue"], 0.90)
    green_hover = _rgba(t["green"], 0.90)
    red_hover = _rgba(t["red"], 0.14)
    return f"""
    QLabel, QCheckBox, QRadioButton {{
        color: {t['text']};
        background: transparent;
    }}

    QCheckBox::indicator, QListWidget::indicator {{
        width: 14px;
        height: 14px;
        border-radius: 3px;
        border: 1px solid {t['dim']};
        background: transparent;
    }}
    QCheckBox::indicator:hover, QListWidget::indicator:hover {{
        border-color: {t['gold']};
    }}
    QCheckBox::indicator:checked, QListWidget::indicator:checked {{
        background: {t['gold']};
        border-color: {t['gold']};
        image: url("{svgs['check']}");
    }}
    QCheckBox::indicator:disabled, QListWidget::indicator:disabled {{
        border-color: {t['line']};
    }}
    QCheckBox::indicator:checked:disabled, QListWidget::indicator:checked:disabled {{
        background: {t['line']};
        border-color: {t['line']};
    }}

    QRadioButton::indicator {{
        width: 14px;
        height: 14px;
        border-radius: 7px;
        border: 1px solid {t['dim']};
        background: transparent;
    }}
    QRadioButton::indicator:hover {{
        border-color: {t['gold']};
    }}
    QRadioButton::indicator:checked {{
        background: {t['gold']};
        border-color: {t['gold']};
        image: url("{svgs['radio']}");
    }}
    QRadioButton::indicator:disabled {{
        border-color: {t['line']};
    }}
    QRadioButton::indicator:checked:disabled {{
        background: {t['line']};
        border-color: {t['line']};
    }}

    QPushButton {{
        background: transparent;
        border: 1px solid {t['line']};
        border-radius: 4px;
        color: {t['text']};
        font-size: 13px;
        padding: 0 16px;
    }}
    QPushButton:hover {{
        background-color: {t['hover']};
    }}
    QPushButton:pressed {{
        background-color: {t['line']};
    }}
    QPushButton:focus {{
        border: 1px solid {t['gold']};
    }}
    QPushButton:disabled {{
        background-color: {t['line']};
        color: {t['dim']};
        border: none;
    }}

    QPushButton[variante="primario"], QPushButton#btn_primario {{
        background-color: {t['gold']};
        border: none;
        border-radius: 4px;
        color: {t['on']};
        font-size: 13px;
        font-weight: 600;
        padding: 0 18px;
    }}
    QPushButton[variante="primario"]:hover, QPushButton#btn_primario:hover {{
        background-color: {t['gold_hover']};
    }}
    QPushButton[variante="primario"]:pressed, QPushButton#btn_primario:pressed {{
        background-color: {t['gold_pressed']};
    }}
    QPushButton[variante="primario"]:disabled, QPushButton#btn_primario:disabled {{
        background-color: {t['line']};
        color: {t['dim']};
        border: none;
    }}

    QPushButton[variante="accion"] {{
        background-color: {t['blue']};
        border: none;
        border-radius: 4px;
        color: {t['on']};
        font-size: 13px;
        font-weight: 600;
        padding: 0 16px;
    }}
    QPushButton[variante="accion"]:hover {{
        background-color: {blue_hover};
    }}
    QPushButton[variante="accion"]:disabled {{
        background-color: {t['line']};
        color: {t['dim']};
        border: none;
    }}

    QPushButton[variante="exito"] {{
        background-color: {t['green']};
        border: none;
        border-radius: 4px;
        color: {t['on']};
        font-size: 13.5px;
        font-weight: 600;
        padding: 0 16px;
    }}
    QPushButton[variante="exito"]:hover {{
        background-color: {green_hover};
    }}
    QPushButton[variante="exito"]:disabled {{
        background-color: {t['line']};
        color: {t['dim']};
        border: none;
    }}

    QPushButton[variante="peligro"], QPushButton#btn_peligro {{
        background: transparent;
        border: 1px solid {t['red']};
        border-radius: 4px;
        color: {t['red']};
        font-size: 13px;
        padding: 0 16px;
    }}
    QPushButton[variante="peligro"]:hover, QPushButton#btn_peligro:hover {{
        background-color: {red_hover};
    }}

    QFrame[segmentado="true"] {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
        padding: 2px;
    }}
    QPushButton[segmento="true"] {{
        min-height: 24px;
        max-height: 24px;
        border: none;
        border-radius: 4px;
        background: transparent;
        color: {t['muted']};
        font-size: 12px;
        padding: 0 10px;
    }}
    QPushButton[segmento="true"]:hover {{
        background-color: {t['hover']};
        color: {t['text']};
    }}
    QPushButton[segmento="true"]:checked {{
        background-color: {t['hover']};
        color: {t['gold']};
        font-weight: 600;
    }}

    QComboBox, QLineEdit, QSpinBox {{
        min-height: 30px;
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        padding: 0 8px;
        color: {t['head']};
        font-size: 13px;
    }}
    QComboBox:focus, QLineEdit:focus, QSpinBox:focus {{
        border: 1px solid {t['gold']};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 24px;
        border-left: 1px solid {t['line']};
    }}
    QComboBox::down-arrow {{
        image: url("{svgs['chevron']}");
        width: 12px;
        height: 12px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        selection-background-color: {t['hover']};
        selection-color: {t['head']};
        color: {t['text']};
    }}

    QSlider::groove:horizontal {{
        height: 4px;
        background: {t['line']};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {t['gold']};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {t['gold']};
        border: 2px solid {t['panel']};
        width: 14px;
        height: 14px;
        margin: -5px 0;
        border-radius: 7px;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {t['line']};
        min-height: 20px;
        border-radius: 3px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t['dim']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        height: 0px;
        background: none;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 7px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: {t['line']};
        min-width: 20px;
        border-radius: 3px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {t['dim']};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        width: 0px;
        background: none;
    }}
    """


def fuente_interfaz() -> str:
    """Devuelve la fuente de interfaz del sistema operativo."""
    try:
        fam = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
        return fam or "sans-serif"
    except RuntimeError:
        return "sans-serif"


def fuente_libro_predeterminada() -> str:
    """Devuelve la fuente predeterminada para libros nuevos (Calibri o la de interfaz)."""
    from src.core.config import obtener_settings

    guardada = str(obtener_settings().value("editor/fuente_libro_nuevo", "") or "").strip()
    if guardada:
        return guardada
    try:
        if "Calibri" in QFontDatabase.families():
            return "Calibri"
    except RuntimeError:
        pass
    return fuente_interfaz()

TEMAS: Dict[str, Dict[str, Any]] = {
    "tinta": {
        "id": "tinta",
        "nombre": "Tinta (oscuro)",
        "bg": "#181A1F",
        "panel": "#21252B",
        "line": "#333842",
        "hover": "#2C313A",
        "text": "#D7DAE0",
        "muted": "#939AA6",
        "dim": "#5C6370",
        "head": "#F0F1F4",
        "gold": "#E5C07B",
        "gold_hover": "#DDA843",
        "gold_pressed": "#C49232",
        "green": "#98C379",
        "blue": "#61AFEF",
        "red": "#E06C75",
        "ink": "#2C2825",
        "on": "#181A1F",
        "canvas": "#121418",
        "paper": "#282C34",
        "paper_ink": "#E2E4EA",
    },
    "pergamino": {
        "id": "pergamino",
        "nombre": "Pergamino (claro)",
        "bg": "#E7E1D6",
        "panel": "#F3EFE7",
        "line": "#D3CBBD",
        "hover": "#EAE4D9",
        "text": "#3A342E",
        "muted": "#685F54",
        "dim": "#A1978A",
        "head": "#1F1B17",
        "gold": "#9A6B1E",
        "gold_hover": "#845B17",
        "gold_pressed": "#6C4A11",
        "green": "#426D25",
        "blue": "#2C66A0",
        "red": "#A83B44",
        "ink": "#2C2825",
        "on": "#FFFFFF",
        "canvas": "#D9D2C5",
        "paper": "#FDFBF7",
        "paper_ink": "#2C2825",
    },
    "bosque": {
        "id": "bosque",
        "nombre": "Bosque nocturno",
        "bg": "#131916",
        "panel": "#1A221E",
        "line": "#2B3731",
        "hover": "#232E29",
        "text": "#D2DCD6",
        "muted": "#8A9991",
        "dim": "#56635C",
        "head": "#EEF3F0",
        "gold": "#D9B870",
        "gold_hover": "#C7A65E",
        "gold_pressed": "#AF914F",
        "green": "#8FC28A",
        "blue": "#6FB3C9",
        "red": "#D9776E",
        "ink": "#262A26",
        "on": "#131916",
        "canvas": "#0E1210",
        "paper": "#1F2823",
        "paper_ink": "#DCE5DF",
    },
    "contraste": {
        "id": "contraste",
        "nombre": "Alto contraste",
        "bg": "#000000",
        "panel": "#0E0E0E",
        "line": "#5A5A5A",
        "hover": "#222222",
        "text": "#FFFFFF",
        "muted": "#D0D0D0",
        "dim": "#9A9A9A",
        "head": "#FFFFFF",
        "gold": "#FFD166",
        "gold_hover": "#FFC533",
        "gold_pressed": "#E5AD20",
        "green": "#7CE38B",
        "blue": "#6CB8FF",
        "red": "#FF6B7A",
        "ink": "#000000",
        "on": "#000000",
        "canvas": "#000000",
        "paper": "#141414",
        "paper_ink": "#FFFFFF",
    }
}

PAPELES_COLORES: Dict[str, str] = {
    "marfil": "#FDFBF7",
    "blanco": "#FFFFFF",
    "sepia": "#F4ECD8",
    "grafito": "#23262B",
    "noche_calida": "#2A2622",
    "auto": "#FDFBF7",
}

PAPELES_TINTAS: Dict[str, str] = {
    "marfil": "#2C2825",
    "blanco": "#221E1A",
    "sepia": "#2C251E",
    "grafito": "#DAD5CB",
    "noche_calida": "#E6DCCB",
}


def _es_tema_oscuro(nombre_tema: Optional[str]) -> bool:
    if not nombre_tema:
        return False
    pal = TEMAS.get(nombre_tema, {})
    return QColor(pal.get("bg", "#E7E1D6")).lightnessF() < 0.4


def _derivar_papel_tema(paleta: Dict[str, Any]) -> tuple[str, str]:
    """Devuelve (paper, paper_ink) propios del tema, o los deriva según R6-05."""
    p_def = str(paleta.get("paper") or "").strip().upper()
    t_def = str(paleta.get("paper_ink") or "").strip().upper()
    if not p_def:
        bg_c = QColor(str(paleta.get("bg", "#E7E1D6")))
        if bg_c.lightnessF() >= 0.4:
            r = round(255 * 0.85 + bg_c.red() * 0.15)
            g = round(255 * 0.85 + bg_c.green() * 0.15)
            b = round(255 * 0.85 + bg_c.blue() * 0.15)
            p_def = QColor(r, g, b).name().upper()
        else:
            pan_c = QColor(str(paleta.get("panel", "#21252B")))
            p_def = pan_c.lighter(106).name().upper()
    if not t_def:
        t_def = str(paleta.get("ink") or paleta.get("text") or "#2C2825").strip().upper()
    return p_def, t_def


def resolver_papel(nombre_papel: str = "auto", nombre_tema: Optional[str] = None) -> str:
    if nombre_papel == "auto":
        return "auto"
    return nombre_papel if nombre_papel in PAPELES_TINTAS else "auto"


def obtener_color_papel(nombre_papel: str = "auto", nombre_tema: Optional[str] = None) -> str:
    clave = resolver_papel(nombre_papel, nombre_tema)
    if clave == "auto":
        pal = TEMAS.get(nombre_tema or "pergamino", TEMAS["pergamino"])
        return _derivar_papel_tema(pal)[0]
    return PAPELES_COLORES.get(clave, PAPELES_COLORES["marfil"])


def obtener_tinta_papel(nombre_papel: str = "auto", nombre_tema: Optional[str] = None) -> str:
    clave = resolver_papel(nombre_papel, nombre_tema)
    if clave == "auto":
        pal = TEMAS.get(nombre_tema or "pergamino", TEMAS["pergamino"])
        return _derivar_papel_tema(pal)[1]
    return PAPELES_TINTAS.get(clave, PAPELES_TINTAS["marfil"])


def obtener_paleta(nombre_tema: str = "pergamino") -> Dict[str, Any]:
    """Retorna una copia del diccionario de colores para el tema solicitado."""
    base = TEMAS.get(nombre_tema, TEMAS["pergamino"])
    return dict(base)


def _slug_id_tema(nombre: str) -> str:
    txt = unicodedata.normalize("NFKD", nombre or "").encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", txt.lower()).strip("-")
    return slug or "tema"


def _luminancia_relativa(hex_color: str) -> float:
    c = QColor(hex_color)
    canales = []
    for v in (c.redF(), c.greenF(), c.blueF()):
        canales.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]


def contraste_wcag(hex1: str, hex2: str) -> float:
    l1 = _luminancia_relativa(hex1)
    l2 = _luminancia_relativa(hex2)
    mayor, menor = max(l1, l2), min(l1, l2)
    return (mayor + 0.05) / (menor + 0.05)


def validar_tema_dict(datos: Any) -> tuple[Optional[Dict[str, Any]], list[str], list[str]]:
    """Valida un diccionario de tema JSON y devuelve (tema_normalizado, errores, advertencias)."""
    if not isinstance(datos, dict):
        return None, ["El archivo no contiene un objeto JSON válido."], []

    errores: list[str] = []
    advertencias: list[str] = []

    nombre = str(datos.get("nombre") or "").strip()
    if not nombre:
        errores.append("Falta la clave obligatoria «nombre».")

    for clave in CLAVES_COLOR_TEMA:
        val = datos.get(clave)
        if val is None or str(val).strip() == "":
            errores.append(f"Falta la clave de color «{clave}».")
        elif not _HEX_RE.match(str(val).strip()):
            errores.append(f"La clave «{clave}» debe tener formato hexadecimal #RRGGBB (recibido: {val!r}).")

    papel_opc = datos.get("papel")
    if papel_opc is not None and str(papel_opc).strip() != "":
        p_norm = str(papel_opc).strip()
        if p_norm not in ("marfil", "blanco", "sepia", "grafito", "noche_calida", "auto"):
            errores.append(f"La clave opcional «papel» tiene un valor no válido: {p_norm!r}.")

    for clave_pap in ("paper", "paper_ink"):
        val_p = datos.get(clave_pap)
        if val_p is not None and str(val_p).strip() != "":
            if not _HEX_RE.match(str(val_p).strip()):
                errores.append(f"La clave opcional «{clave_pap}» debe tener formato #RRGGBB (recibido: {val_p!r}).")

    if errores:
        return None, errores, advertencias

    raw_id = str(datos.get("id") or "").strip()
    tid = _slug_id_tema(raw_id or nombre)
    if tid in TEMAS_INCLUIDOS:
        tid = f"{tid}-2"

    norm: Dict[str, Any] = {"id": tid, "nombre": nombre}
    for clave in CLAVES_COLOR_TEMA:
        norm[clave] = str(datos[clave]).strip().upper()
    if papel_opc is not None and str(papel_opc).strip() != "":
        norm["papel"] = str(papel_opc).strip()
    for clave_pap in ("paper", "paper_ink"):
        val_p = datos.get(clave_pap)
        if val_p is not None and str(val_p).strip() != "":
            norm[clave_pap] = str(val_p).strip().upper()
    paper_der, ink_der = _derivar_papel_tema(norm)
    norm.setdefault("paper", paper_der)
    norm.setdefault("paper_ink", ink_der)

    ratio_text = contraste_wcag(norm["text"], norm["bg"])
    if ratio_text < 4.5:
        advertencias.append(
            f"Contraste bajo entre «text» y «bg» ({ratio_text:.2f}:1, recomendado ≥ 4.5:1)."
        )
    ratio_head = contraste_wcag(norm["head"], norm["panel"])
    if ratio_head < 4.5:
        advertencias.append(
            f"Contraste bajo entre «head» y «panel» ({ratio_head:.2f}:1, recomendado ≥ 4.5:1)."
        )

    return norm, [], advertencias


def cargar_temas_usuario() -> list[str]:
    """Carga los temas .json desde ~/.tinta_studio/temas/ en TEMAS."""
    cargados: list[str] = []
    carpeta = dir_temas_usuario()
    if not carpeta.exists():
        return cargados
    for ruta in sorted(carpeta.glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except Exception:
            continue
        norm, errores, _ = validar_tema_dict(datos)
        if errores or not norm:
            continue
        tid = norm["id"]
        TEMAS[tid] = norm
        TEMAS_USUARIO.add(tid)
        cargados.append(tid)
    return cargados


def instalar_tema_archivo(ruta_json: str | Path) -> tuple[Optional[Dict[str, Any]], list[str], list[str]]:
    """Valida e instala un tema .json en ~/.tinta_studio/temas/<id>.json."""
    try:
        datos = json.loads(Path(ruta_json).read_text(encoding="utf-8"))
    except Exception as exc:
        return None, [f"No se pudo leer el archivo JSON: {exc}"], []

    norm, errores, advertencias = validar_tema_dict(datos)
    if errores or not norm:
        return None, errores, advertencias

    tid = norm["id"]
    carpeta = dir_temas_usuario()
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{tid}.json"
    destino.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding="utf-8")
    TEMAS[tid] = norm
    TEMAS_USUARIO.add(tid)
    return norm, [], advertencias


def eliminar_tema_usuario(tema_id: str) -> bool:
    """Elimina un tema instalado por el usuario y vuelve a Pergamino si estaba activo."""
    if tema_id in TEMAS_INCLUIDOS or tema_id not in TEMAS_USUARIO:
        return False
    archivo = dir_temas_usuario() / f"{tema_id}.json"
    if archivo.exists():
        archivo.unlink()
    TEMAS.pop(tema_id, None)
    TEMAS_USUARIO.discard(tema_id)
    if ThemeManager._instancia is not None and ThemeManager._instancia.tema_actual() == tema_id:
        ThemeManager._instancia.establecer_tema("pergamino")
    return True


def exportar_tema_json(tema_id: str, ruta_destino: str | Path) -> None:
    """Exporta un tema (incluido o propio) a un archivo .json reutilizable como plantilla."""
    t = obtener_paleta(tema_id)
    salida: Dict[str, Any] = {"id": t["id"], "nombre": t["nombre"]}
    for clave in CLAVES_COLOR_TEMA:
        salida[clave] = t[clave]
    if t.get("papel"):
        salida["papel"] = t["papel"]
    if t.get("paper"):
        salida["paper"] = t["paper"]
    if t.get("paper_ink"):
        salida["paper_ink"] = t["paper_ink"]
    Path(ruta_destino).write_text(json.dumps(salida, indent=2, ensure_ascii=False), encoding="utf-8")


class ThemeManager(QObject):
    """Gestor global de temas y papel con persistencia en QSettings y notificación en caliente."""

    tema_cambiado = Signal(dict)
    _instancia: Optional["ThemeManager"] = None

    def __init__(self, parent=None):
        super().__init__(parent)
        cargar_temas_usuario()
        self._settings = obtener_settings()
        # DECISIÓN: R2-45 — Se mantiene "pergamino" como tema por defecto al arrancar en lugar de oscuro (#181A1F).
        guardado = str(self._settings.value("tema", "pergamino"))
        self._tema = guardado if guardado in TEMAS else "pergamino"
        papel_guardado = str(self._settings.value("papel", "auto"))
        self._papel = papel_guardado if papel_guardado in PAPELES_COLORES else "auto"
        self._qss_extra_path = str(self._settings.value("qss_personalizado", ""))
        self._idioma = str(self._settings.value("idioma_ui", "es"))
        self.aplicar_a_aplicacion()

    def aplicar_a_aplicacion(self) -> None:
        app = QApplication.instance()
        if app is not None:
            if app.style().objectName().lower() != "fusion":
                app.setStyle("Fusion")
            app.setPalette(construir_qpalette(self._tema))

    @classmethod
    def instancia(cls) -> "ThemeManager":
        if cls._instancia is None:
            cls._instancia = cls()
        return cls._instancia

    def tema_actual(self) -> str:
        return self._tema

    def papel_actual(self) -> str:
        return self._papel

    def idioma_actual(self) -> str:
        return self._idioma

    def qss_personalizado_path(self) -> str:
        return self._qss_extra_path

    def paleta_actual(self) -> Dict[str, Any]:
        pal = obtener_paleta(self._tema)
        pal["paper"] = obtener_color_papel(self._papel, self._tema)
        pal["ink"] = obtener_tinta_papel(self._papel, self._tema)
        pal["paper_ink"] = pal["ink"]
        return pal

    def _emitir_cambio(self) -> None:
        self.aplicar_a_aplicacion()
        paleta = self.paleta_actual()
        self.tema_cambiado.emit(paleta)

    def establecer_tema(self, nombre_tema: str) -> None:
        if nombre_tema not in TEMAS:
            return
        self._tema = nombre_tema
        self._settings.setValue("tema", nombre_tema)
        self._emitir_cambio()

    def establecer_papel(self, nombre_papel: str) -> None:
        if nombre_papel not in PAPELES_COLORES:
            return
        self._papel = nombre_papel
        self._settings.setValue("papel", nombre_papel)
        self._emitir_cambio()

    def establecer_qss_personalizado(self, ruta: str) -> None:
        self._qss_extra_path = ruta or ""
        self._settings.setValue("qss_personalizado", self._qss_extra_path)
        self._emitir_cambio()

    def establecer_idioma(self, idioma: str) -> None:
        self._idioma = idioma if idioma in ("es", "en") else "es"
        self._settings.setValue("idioma_ui", self._idioma)

    def aplicar_configuracion(
        self,
        tema: str | None = None,
        papel: str | None = None,
        qss_extra: str | None = None,
        idioma: str | None = None,
    ) -> bool:
        """Aplica tema, papel y QSS personalizado en una sola emisión y solo si algo cambió."""
        if idioma is not None:
            self.establecer_idioma(idioma)

        cambio = False
        if tema is not None and tema in TEMAS and tema != self._tema:
            self._tema = tema
            self._settings.setValue("tema", tema)
            cambio = True
        if papel is not None and papel in PAPELES_COLORES and papel != self._papel:
            self._papel = papel
            self._settings.setValue("papel", papel)
            cambio = True
        if qss_extra is not None:
            ruta_norm = qss_extra or ""
            if ruta_norm != self._qss_extra_path:
                self._qss_extra_path = ruta_norm
                self._settings.setValue("qss_personalizado", ruta_norm)
                cambio = True

        if cambio:
            self._emitir_cambio()
        return cambio


def obtener_estilo_lanzador(nombre_tema: str = "pergamino") -> str:
    """Genera la hoja de estilos QSS para el LauncherDialog según el tema."""
    t = obtener_paleta(nombre_tema)
    ui_font = fuente_interfaz()

    return _qss_controles_comunes(nombre_tema) + f"""
    QDialog {{
        background-color: {t['bg']};
        color: {t['text']};
        font-family: '{ui_font}', sans-serif;
    }}

    #frame_header {{
        background-color: {t['bg']};
        border-bottom: 1px solid {t['line']};
    }}

    #label_logo {{
        font-family: '{fuente_interfaz()}';
        font-size: 24px;
        font-weight: 600;
        letter-spacing: 4px;
        color: {t['head']};
    }}

    #label_lema {{
        font-family: '{fuente_interfaz()}';
        font-style: italic;
        font-size: 13px;
        color: {t['muted']};
    }}

    #frame_recientes {{
        background-color: {t['bg']};
        border-right: 1px solid {t['line']};
    }}

    #frame_nuevo {{
        background-color: {t['bg']};
    }}

    #label_header_recientes, #label_header_nuevo {{
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {t['muted']};
    }}

    #label_titulo, #label_genero, #label_ruta {{
        font-size: 12px;
        color: {t['muted']};
    }}

    QLineEdit {{
        height: 36px;
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
        padding: 0 12px;
        color: {t['head']};
        font-size: 13px;
        selection-background-color: {t['gold']};
        selection-color: {t['on']};
    }}

    QLineEdit#input_titulo {{
        font-family: '{fuente_interfaz()}';
        font-size: 14px;
        font-weight: 600;
    }}

    QLineEdit#input_ruta {{
        font-family: 'Consolas', 'Segoe UI Mono', monospace;
        font-size: 11px;
        color: {t['text']};
    }}

    QLineEdit:focus {{
        border: 1px solid {t['gold']};
    }}

    QComboBox {{
        height: 36px;
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
        padding: 0 10px;
        color: {t['head']};
        font-size: 13px;
    }}

    QComboBox:focus {{
        border: 1px solid {t['gold']};
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border-left: 1px solid {t['line']};
    }}

    QComboBox::down-arrow {{
        image: url("{RUTA_CHEVRON}");
        width: 12px;
        height: 12px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
        selection-background-color: {t['hover']};
        selection-color: {t['gold']};
        color: {t['text']};
        padding: 4px;
    }}

    QPushButton#btn_ruta, QPushButton#btn_examinar {{
        height: 36px;
        background-color: transparent;
        border: 1px solid {t['line']};
        border-radius: 6px;
        color: {t['text']};
        font-size: 12px;
        padding: 0 14px;
    }}

    QPushButton#btn_ruta:hover, QPushButton#btn_examinar:hover {{
        background-color: {t['hover']};
        color: {t['head']};
        border-color: {t['dim']};
    }}

    QPushButton#btn_crear {{
        height: 42px;
        background-color: {t['gold']};
        border: none;
        border-radius: 6px;
        color: {t['on']};
        font-size: 13.5px;
        font-weight: 600;
    }}

    QPushButton#btn_crear:hover {{
        background-color: {t['gold_hover']};
    }}

    QPushButton#btn_crear:pressed {{
        background-color: {t['gold_pressed']};
    }}

    #frame_aviso_quitado {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
    }}

    #label_aviso_texto {{
        font-size: 12px;
        color: {t['muted']};
    }}

    QPushButton#btn_deshacer {{
        background-color: transparent;
        border: none;
        color: {t['gold']};
        font-size: 12px;
        font-weight: 600;
        padding: 0 4px;
    }}

    QPushButton#btn_deshacer:hover {{
        color: {t['head']};
        text-decoration: underline;
    }}

    QListWidget#lista_recientes {{
        background-color: transparent;
        border: none;
        outline: none;
    }}

    QListWidget#lista_recientes::item {{
        background-color: transparent;
        border: none;
        margin-bottom: 8px;
    }}

    QListWidget#lista_recientes::item:hover {{
        background-color: transparent;
    }}
    """


def obtener_estilo_tarjeta(nombre_tema: str = "pergamino") -> Dict[str, str]:
    """Retorna estilos CSS para los widgets hijos de una tarjeta reciente."""
    t = obtener_paleta(nombre_tema)
    return {
        "contenedor": f"""
            TarjetaProyectoReciente {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            TarjetaProyectoReciente:hover {{
                background-color: {t['panel']};
                border: 1.5px solid {t['gold']};
            }}
        """,
        "icono": f"font-size: 20px; color: {t['gold']};",
        "titulo": f"font-family: '{fuente_interfaz()}'; font-size: 15px; font-weight: 600; color: {t['head']};",
        "info": f"font-size: 11.5px; color: {t['muted']};",
        "fecha": f"font-size: 11px; color: {t['dim']};",
        "barra_progreso": f"""
            QProgressBar {{
                max-height: 3px;
                min-height: 3px;
                background-color: {t['line']};
                border: none;
                border-radius: 2px;
            }}
            QProgressBar::chunk {{
                background-color: {t['green']};
                border-radius: 2px;
            }}
        """,
        "btn_quitar": f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {t['dim']};
                font-size: 12px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background: {t['line']};
                color: {t['head']};
            }}
        """
    }


def obtener_estilo_ventana_principal(nombre_tema: str = "pergamino", nombre_papel: Optional[str] = None) -> str:
    t = obtener_paleta(nombre_tema)
    papel_key = nombre_papel or ThemeManager.instancia().papel_actual()
    paper = obtener_color_papel(papel_key, nombre_tema)
    ink = obtener_tinta_papel(papel_key, nombre_tema)
    ui_font = fuente_interfaz()
    tab_active_bg = t["hover"]
    gold_checked_bg = _rgba(t["gold"], 0.16)
    qss = _qss_controles_comunes(nombre_tema) + f"""
    QMainWindow {{
        background-color: {t['bg']};
        color: {t['text']};
        font-family: '{ui_font}', sans-serif;
    }}

    #top_bar {{
        background-color: {t['panel']};
        border-bottom: 1px solid {t['line']};
    }}

    #top_bar_fila_superior {{
        background-color: {t['panel']};
        border-bottom: 1px solid {t['line']};
    }}

    #top_bar_fila_superior QToolButton,
    #top_bar_menu_bar {{
        background-color: transparent;
        border: none;
        font-size: 12px;
        color: {t['head']};
    }}

    #top_bar_menu_bar::item {{
        background-color: transparent;
        border-radius: 4px;
        padding: 4px 4px;
        color: {t['head']};
    }}

    #top_bar_menu_bar::item:selected,
    #top_bar_menu_bar::item:pressed {{
        background-color: {t['hover']};
    }}

    #top_bar_fila_superior QToolButton {{
        background-color: transparent;
        border: none;
        border-radius: 4px;
        padding: 4px 8px;
        font-size: 13px;
        color: {t['head']};
    }}

    #top_bar_fila_superior QToolButton:hover {{
        background-color: {t['hover']};
    }}

    #top_bar_fila_superior QToolButton#btn_menu_herramientas {{
        background-color: {t['hover']};
        border-radius: 4px;
        padding: 4px 10px;
        font-size: 13px;
        color: {t['head']};
    }}

    #top_bar_fila_superior QToolButton#btn_menu_herramientas:hover {{
        background-color: {t['line']};
    }}

    #top_bar_fila_superior QToolButton::menu-indicator {{
        image: none;
        width: 0;
    }}

    QMenu {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
        padding: 4px;
    }}

    QMenu::item {{
        padding: 6px 28px 6px 12px;
        border-radius: 4px;
        color: {t['text']};
        font-size: 12.5px;
    }}

    QMenu::item:selected {{
        background-color: {t['hover']};
        color: {t['head']};
    }}

    QMenu::item:disabled {{
        color: {t['dim']};
    }}

    QMenu::separator {{
        height: 1px;
        background-color: {t['line']};
        margin: 4px 8px;
    }}

    #frame_modos {{
        background-color: {t['bg']};
        border: 1px solid {t['line']};
        border-radius: 6px;
    }}

    QPushButton#btn_modo_manuscrito, QPushButton#btn_modo_personajes {{
        background-color: transparent;
        border: none;
        border-radius: 4px;
        padding: 3px 8px;
        font-size: 12px;
        color: {t['muted']};
    }}

    QPushButton#btn_modo_manuscrito:hover, QPushButton#btn_modo_personajes:hover {{
        color: {t['head']};
    }}

    QPushButton#btn_modo_manuscrito:checked, QPushButton#btn_modo_personajes:checked {{
        background-color: {tab_active_bg};
        color: {t['gold']};
        font-weight: 600;
    }}

    QPushButton#btn_zen {{
        background-color: transparent;
        border: 1px solid {t['line']};
        border-radius: 4px;
        padding: 3px 10px;
        font-size: 12px;
        color: {t['text']};
    }}

    QPushButton#btn_zen:hover {{
        background-color: {t['hover']};
    }}

    QPushButton#btn_zen:checked {{
        background-color: {t['hover']};
        border-color: {t['gold']};
        color: {t['gold']};
        font-weight: 500;
    }}

    #top_bar_fila_herramientas {{
        background-color: {t['panel']};
        border-bottom: 1px solid {t['line']};
    }}

    #top_bar_fila_herramientas QPushButton {{
        background-color: transparent;
        border: none;
        border-radius: 4px;
        color: {t['text']};
    }}

    #top_bar_fila_herramientas QPushButton:hover,
    #top_bar_fila_herramientas QPushButton#btn_icon_tool:hover,
    #top_bar_fila_herramientas QPushButton#btn_fmt:hover,
    #top_bar_fila_herramientas QPushButton#btn_align:hover,
    #top_bar_fila_herramientas QPushButton#btn_quick_insert:hover,
    #top_bar_fila_herramientas QPushButton#btn_insert_image:hover {{
        background-color: {t['hover']};
    }}

    #top_bar_fila_herramientas QPushButton:checked,
    #top_bar_fila_herramientas QPushButton#btn_fmt:checked,
    #top_bar_fila_herramientas QPushButton#btn_align:checked {{
        background-color: {gold_checked_bg};
        border: none;
        color: {t['gold']};
    }}

    #top_bar_fila_herramientas QPushButton#btn_insert_image {{
        color: {t['blue']};
        font-size: 12.5px;
        font-weight: 500;
        padding: 0 6px;
    }}

    QToolButton#btn_overflow_mas {{
        background: transparent;
        border: 1px solid {t['line']};
        border-radius: 4px;
        color: {t['text']};
        font-size: 14px;
        padding: 0 4px;
    }}
    QToolButton#btn_overflow_mas:hover {{
        background-color: {t['hover']};
    }}
    QToolButton#btn_overflow_mas::menu-indicator {{
        image: none;
        width: 0px;
    }}

    #top_bar_fila_herramientas QComboBox {{
        background-color: {t['bg']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        padding: 2px 8px;
        font-size: 12.5px;
        color: {t['head']};
    }}

    #top_bar_fila_herramientas QComboBox:hover {{
        border-color: {t['gold']};
    }}

    #top_bar_fila_herramientas QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 16px;
        border-left: none;
    }}

    #top_bar_fila_herramientas QComboBox::down-arrow {{
        image: url("{RUTA_CHEVRON}");
        width: 10px;
        height: 6px;
        margin-right: 6px;
    }}

    #top_bar_fila_herramientas QComboBox QAbstractItemView {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        selection-background-color: {t['hover']};
        selection-color: {t['head']};
        padding: 2px;
    }}

    #separador_herramientas {{
        background-color: {t['line']};
    }}

    #sidebar_manuscript {{
        background-color: {t['panel']};
        border-right: 1px solid {t['line']};
    }}

    #sidebar_header {{
        background: transparent;
        border: none;
    }}

    #sidebar_header_titulo {{
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {t['muted']};
    }}

    #btn_nuevo_capitulo {{
        background-color: transparent;
        border: 1px solid {t['line']};
        border-radius: 4px;
        padding: 0 8px;
        height: 24px;
        font-size: 11.5px;
        color: {t['blue']};
    }}

    #btn_nuevo_capitulo:hover {{
        background-color: {t['hover']};
    }}

    #lista_capitulos {{
        background: transparent;
        border: none;
        outline: none;
        padding: 0 6px;
    }}

    #lista_capitulos::item {{
        background: transparent;
        border: none;
        padding: 0px;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 0px;
    }}

    QScrollBar::handle:vertical {{
        background: {t['line']};
        min-height: 20px;
        border-radius: 3px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {t['dim']};
    }}

    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical,
    QScrollBar::sub-page:vertical {{
        height: 0px;
        background: none;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 7px;
        margin: 0px;
    }}

    QScrollBar::handle:horizontal {{
        background: {t['line']};
        min-width: 20px;
        border-radius: 3px;
    }}

    QScrollBar::handle:horizontal:hover {{
        background: {t['dim']};
    }}

    QScrollBar::add-line:horizontal,
    QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal,
    QScrollBar::sub-page:horizontal {{
        width: 0px;
        background: none;
    }}

    #editor_canvas_container {{
        background-color: {t['bg']};
    }}

    #editor_scroll_area {{
        background-color: {t.get('canvas', t['bg'])};
        border: none;
    }}

    #editor_contenedor_scroll {{
        background-color: transparent;
    }}

    #hoja_papel {{
        background-color: {paper};
        border: 1px solid {t['line']};
        border-radius: 4px;
    }}

    #editor_titulo_capitulo {{
        font-family: '{fuente_libro_predeterminada()}';
        font-size: 20px;
        font-weight: 400;
        color: {ink};
        letter-spacing: 3.2px;
    }}

    #editor_texto, #editor_texto > QWidget {{
        background-color: {paper};
        border: none;
        color: {ink};
    }}

    #sidebar_inspector,
    #inspector_scroll,
    #inspector_viewport,
    #inspector_contenedor {{
        background-color: {t['panel']};
    }}

    #sidebar_inspector {{
        border-left: 1px solid {t['line']};
    }}

    #inspector_bloque {{
        background-color: transparent;
        border-bottom: 1px solid {t['line']};
    }}

    #inspector_btn_repeticion, #inspector_alerta_fila {{
        background: transparent;
        border: none;
        border-radius: 4px;
        text-align: left;
        padding: 4px 6px;
        color: {t['text']};
        font-size: 12.5px;
    }}

    #inspector_btn_repeticion:hover, #inspector_alerta_fila:hover {{
        background-color: {t['hover']};
    }}

    #inspector_subtitulo {{
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {t['muted']};
    }}

    #inspector_conteo_grande {{
        font-family: '{fuente_interfaz()}';
        font-size: 26px;
        font-weight: 600;
        color: {t['head']};
    }}

    #inspector_conteo_meta {{
        font-size: 12px;
        color: {t['muted']};
    }}

    #inspector_barra_progreso {{
        max-height: 6px;
        min-height: 6px;
        background-color: {t['bg']};
        border: none;
        border-radius: 3px;
    }}

    #inspector_barra_progreso::chunk {{
        background-color: {t['green']};
        border-radius: 3px;
    }}

    #inspector_barra_ritmo {{
        max-height: 4px;
        min-height: 4px;
        background-color: {t['bg']};
        border: none;
        border-radius: 2px;
    }}

    #inspector_barra_ritmo[nivel="ok"]::chunk {{
        background-color: {t['green']};
        border-radius: 2px;
    }}

    #inspector_barra_ritmo[nivel="medio"]::chunk {{
        background-color: {t['gold']};
        border-radius: 2px;
    }}

    #inspector_barra_ritmo[nivel="alto"]::chunk {{
        background-color: {t['red']};
        border-radius: 2px;
    }}

    #inspector_texto_principal {{
        font-size: 13px;
        color: {t['text']};
    }}

    #inspector_ritmo_ok {{
        font-size: 13px;
        font-weight: 600;
        color: {t['green']};
    }}

    #inspector_ritmo_medio {{
        font-size: 13px;
        font-weight: 600;
        color: {t['gold']};
    }}

    #inspector_ritmo_alto {{
        font-size: 13px;
        font-weight: 600;
        color: {t['red']};
    }}

    #inspector_texto_secundario {{
        font-size: 11.5px;
        color: {t['muted']};
    }}

    #inspector_texto_dim {{
        font-size: 11px;
        color: {t['dim']};
    }}

    #inspector_btn_detalle {{
        background: transparent;
        border: none;
        text-align: left;
        padding: 2px 0;
        font-size: 11.5px;
        color: {t['muted']};
    }}

    #inspector_btn_detalle:hover {{
        color: {t['head']};
    }}

    #inspector_sinonimo_pill {{
        background-color: transparent;
        border: 1px solid {t['line']};
        border-radius: 12px;
        padding: 3px 9px;
        font-family: '{fuente_interfaz()}';
        font-size: 13px;
        color: {t['text']};
    }}

    #inspector_sinonimo_pill:hover {{
        background-color: {t['hover']};
        border-color: {t['gold']};
    }}

    #inspector_input_notas {{
        background-color: {t['bg']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        font-family: '{fuente_interfaz()}';
        font-style: italic;
        font-size: 13px;
        color: {t['text']};
        padding: 10px 12px;
    }}

    #graph_btn_accion {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        padding: 0 12px;
        color: {t['blue']};
        font-size: 12.5px;
        font-weight: 500;
    }}
    #graph_btn_accion:hover {{
        background-color: {t['hover']};
        border-color: {t['blue']};
    }}

    #status_bar {{
        background-color: {t['panel']};
        border-top: 1px solid {t['line']};
    }}

    #status_bar_zoom_btn, #status_bar_sprint {{
        background: transparent;
        border: none;
        color: {t['muted']};
        font-size: 11px;
        padding: 2px 5px;
        border-radius: 3px;
    }}

    #status_bar_zoom_btn:hover, #status_bar_sprint:hover {{
        background-color: {t['hover']};
        color: {t['text']};
    }}

    #status_bar_texto {{
        font-size: 11.5px;
        color: {t['muted']};
    }}

    #status_bar_separador {{
        color: {t['line']};
        margin: 0 10px;
        font-size: 11px;
    }}

    #status_bar_sprint {{
        background: transparent;
    }}

    #status_bar_sprint_texto {{
        font-size: 11.5px;
        color: {t['gold']};
        font-weight: 500;
    }}

    #status_bar_guardado {{
        background: transparent;
    }}

    #status_bar_guardado_texto {{
        font-size: 11.5px;
        color: {t['green']};
        font-weight: 500;
    }}
    """
    qss_extra = ThemeManager.instancia().qss_personalizado_path()
    if qss_extra:
        p_extra = Path(qss_extra)
        if p_extra.exists() and p_extra.is_file():
            try:
                qss += "\n" + p_extra.read_text(encoding="utf-8")
            except OSError:
                pass
    return qss


def obtener_estilo_dialogos(nombre_tema: str = "pergamino") -> str:
    """Hoja de estilos centralizada para los diálogos modales de la aplicación."""
    t = obtener_paleta(nombre_tema)
    ui_font = fuente_interfaz()
    return _qss_controles_comunes(nombre_tema) + f"""
    QDialog {{
        background-color: {t['bg']};
        color: {t['text']};
        font-family: '{ui_font}', sans-serif;
    }}
    QTextEdit, QListWidget, QTableWidget {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        color: {t['text']};
        gridline-color: {t['line']};
    }}
    QHeaderView::section {{
        background-color: {t['bg']};
        color: {t['muted']};
        border: none;
        border-bottom: 1px solid {t['line']};
        padding: 5px 8px;
        font-weight: 600;
    }}
    QTabWidget::pane {{
        border: 1px solid {t['line']};
        border-radius: 6px;
        background-color: {t['bg']};
        padding: 8px;
    }}
    QTabBar::tab {{
        background-color: {t['panel']};
        color: {t['muted']};
        border: 1px solid {t['line']};
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        padding: 6px 12px;
        margin-right: 3px;
    }}
    QTabBar::tab:selected {{
        background-color: {t['bg']};
        color: {t['gold']};
        font-weight: 600;
    }}
    #pref_header {{
        background-color: {t['panel']};
        border-bottom: 1px solid {t['line']};
    }}
    #pref_header_titulo {{
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {t['head']};
    }}
    #pref_header_idioma_lbl {{
        font-size: 12px;
        color: {t['muted']};
    }}
    #pref_nav {{
        background-color: {t['panel']};
        border-right: 1px solid {t['line']};
    }}
    QPushButton#pref_nav_btn {{
        background: transparent;
        border: none;
        border-left: 2px solid transparent;
        border-radius: 4px;
        padding: 9px 12px;
        text-align: left;
        font-size: 13px;
        color: {t['muted']};
    }}
    QPushButton#pref_nav_btn:hover {{
        background-color: {t['hover']};
        color: {t['text']};
    }}
    QPushButton#pref_nav_btn:checked {{
        background-color: {t['hover']};
        border-left: 2px solid {t['gold']};
        color: {t['head']};
        font-weight: 600;
    }}
    #pref_sec_titulo {{
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 1.1px;
        color: {t['muted']};
    }}
    #pref_subtitulo {{
        font-size: 12.5px;
        color: {t['muted']};
    }}
    #pref_conteo_activas {{
        font-size: 11px;
        font-weight: 600;
        color: {t['green']};
    }}
    QPushButton#pref_btn_importar {{
        background: transparent;
        border: 1px solid {t['line']};
        border-radius: 4px;
        color: {t['blue']};
        font-size: 12px;
        padding: 0 12px;
    }}
    QPushButton#pref_btn_importar:hover {{
        background-color: {t['hover']};
    }}
    QPushButton#pref_btn_papel {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        color: {t['text']};
        font-size: 12.5px;
        padding: 0 12px;
    }}
    QPushButton#pref_btn_papel:hover {{
        background-color: {t['hover']};
    }}
    QPushButton#pref_btn_papel:checked {{
        border: 1.5px solid {t['gold']};
        color: {t['head']};
        font-weight: 600;
    }}
    #pref_lista_herramientas {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 6px;
    }}
    #pref_herr_fila {{
        background-color: {t['panel']};
        border-bottom: 1px solid {t['line']};
    }}
    #pref_herr_icono {{
        background-color: {t['bg']};
        border: 1px solid {t['line']};
        border-radius: 6px;
    }}
    #pref_herr_nombre {{
        font-size: 13.5px;
        font-weight: 600;
        color: {t['head']};
    }}
    #pref_herr_desc {{
        font-size: 12px;
        color: {t['muted']};
    }}
    #pref_herr_pill {{
        font-size: 11px;
        color: {t['muted']};
        border: 1px solid {t['line']};
        border-radius: 10px;
        padding: 2px 8px;
    }}
    #pref_ruta_mono {{
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 12px;
    }}
    #pref_atajo_fila {{
        border-bottom: 1px solid {t['line']};
        padding: 6px 0;
    }}
    #pref_atajo_desc {{
        font-size: 12.5px;
        color: {t['text']};
    }}
    #pref_atajo_seq {{
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 11.5px;
        color: {t['gold']};
    }}
    #pref_footer, #ocr_footer {{
        background-color: {t['panel']};
        border-top: 1px solid {t['line']};
    }}
    #ocr_header {{
        background-color: {t['panel']};
        border-bottom: 1px solid {t['line']};
    }}
    #ocr_header_titulo {{
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {t['head']};
    }}
    #ocr_sec_titulo {{
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {t['muted']};
    }}
    #ocr_sec_meta {{
        font-size: 11.5px;
        color: {t['muted']};
    }}
    #ocr_confianza_ok {{
        font-size: 11.5px;
        font-weight: 600;
        color: {t['green']};
    }}
    #ocr_sep_v {{
        background-color: {t['line']};
        min-width: 1px;
        max-width: 1px;
    }}
    #ocr_preview {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
        color: {t['muted']};
    }}
    #ocr_texto_papel {{
        background-color: {obtener_color_papel(ThemeManager.instancia().papel_actual(), ThemeManager.instancia().tema_actual())};
        border: 1px solid {t['line']};
        border-radius: 4px;
        font-family: '{fuente_libro_predeterminada()}';
        font-size: 15px;
        color: {obtener_paleta('pergamino')['ink']};
        padding: 12px 14px;
    }}
    #ocr_pista_idioma_ok {{
        font-size: 11.5px;
        color: {t['green']};
    }}
    #ocr_pista_idioma_warn {{
        font-size: 11.5px;
        color: {t['red']};
    }}
    #ocr_hint_async {{
        font-size: 11.5px;
        color: {t['green']};
    }}
    #ocr_lista_bajas {{
        background-color: {t['panel']};
        border: 1px solid {t['line']};
        border-radius: 4px;
    }}
    """
