"""
Tinta Studio — Sistema de Temas y Estilos QSS (ThemeManager)
Centraliza las paletas de color y estilos de la aplicación
"""

from typing import Dict, Any

TEMAS: Dict[str, Dict[str, Any]] = {
    "tinta": {
        "id": "tinta",
        "nombre": "Tinta (oscuro)",
        "bg": "#181A1F",
        "panel": "#21252B",
        "line": "#333842",
        "hover": "#2C313A",
        "text": "#D7DAE0",
        "muted": "#8B929E",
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
        "canvas": "#121418"
    },
    "pergamino": {
        "id": "pergamino",
        "nombre": "Pergamino (claro)",
        "bg": "#E7E1D6",
        "panel": "#F3EFE7",
        "line": "#D3CBBD",
        "hover": "#EAE4D9",
        "text": "#3A342E",
        "muted": "#6F665B",
        "dim": "#A1978A",
        "head": "#1F1B17",
        "gold": "#9A6B1E",
        "gold_hover": "#845B17",
        "gold_pressed": "#6C4A11",
        "green": "#4F7F2E",
        "blue": "#2C66A0",
        "red": "#AE3F48",
        "ink": "#2C2825",
        "on": "#FFFFFF",
        "canvas": "#D9D2C5"
    },
    "bosque": {
        "id": "bosque",
        "nombre": "Bosque nocturno",
        "bg": "#131916",
        "panel": "#1A221E",
        "line": "#2B3731",
        "hover": "#232E29",
        "text": "#D2DCD6",
        "muted": "#86958D",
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
        "canvas": "#0E1210"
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
        "canvas": "#000000"
    }
}

PAPELES = {
    "marfil": "#FDFBF7",
    "blanco": "#FFFFFF",
    "sepia": "#F4ECD8"
}


def obtener_paleta(nombre_tema: str = "pergamino") -> Dict[str, Any]:
    """Retorna el diccionario de colores para el tema solicitado."""
    return TEMAS.get(nombre_tema, TEMAS["pergamino"])


def obtener_estilo_lanzador(nombre_tema: str = "pergamino") -> str:
    """Genera la hoja de estilos QSS para el LauncherDialog según el tema."""
    t = obtener_paleta(nombre_tema)
    
    return f"""
    QDialog {{
        background-color: {t['bg']};
        color: {t['text']};
        font-family: 'Segoe UI', system-ui, sans-serif;
    }}

    #frame_header {{
        background-color: {t['bg']};
        border-bottom: 1px solid {t['line']};
    }}

    #label_logo {{
        font-family: 'Georgia', serif;
        font-size: 24px;
        font-weight: 400;
        letter-spacing: 4px;
        color: {t['head']};
    }}

    #label_lema {{
        font-family: 'Georgia', serif;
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
        text-transform: uppercase;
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
        font-family: 'Georgia', serif;
        font-size: 14px;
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
        "titulo": f"font-family: 'Georgia', serif; font-size: 15px; font-weight: 400; color: {t['head']};",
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
