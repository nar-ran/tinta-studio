"""Diálogos «Acerca de Tinta Studio» y «Licencias de terceros»."""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from src.core.icon_manager import obtener_pixmap_app
from src.core.theme_manager import ThemeManager, obtener_estilo_dialogos

_RAIZ_REPO = (
    Path(sys._MEIPASS)
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parent.parent.parent.parent
)
_DIR_DICCIONARIOS = _RAIZ_REPO / "assets" / "dictionaries"

APP_NOMBRE = "Tinta Studio"
APP_AUTORA = "nar-ran (Nikol)"
APP_DESCRIPCION = "Entorno de escritura literaria y mapeo narrativo."
APP_LICENCIA = "MIT License"
APP_COPYRIGHT = "Copyright (c) 2026 nar-ran (Nikol)"


def obtener_version_app() -> str:
    """Devuelve la versión oficial de la aplicación."""
    from src.version import __version__

    if __version__:
        return __version__
    pyproject = _RAIZ_REPO / "pyproject.toml"
    if pyproject.exists():
        try:
            datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            ver = str((datos.get("project") or {}).get("version") or "").strip()
            if ver:
                return ver
        except (OSError, tomllib.TOMLDecodeError):
            pass
    return "1.0.0"


COMPONENTES_TERCEROS: tuple[dict[str, str], ...] = (
    {
        "categoria": "Interfaz gráfica",
        "nombre": "PySide6 / Qt for Python (y shiboken6)",
        "detalle": "6.11.2 · https://pyside.org",
        "licencia": "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only",
        "archivo": "",
    },
    {
        "categoria": "Interfaz gráfica",
        "nombre": "QtAwesome y QtPy",
        "detalle": "QtAwesome 1.4.2 / QtPy 2.4.3 · https://github.com/spyder-ide/qtawesome",
        "licencia": "MIT License",
        "archivo": "",
    },
    {
        "categoria": "Iconos",
        "nombre": "Phosphor Icons (ph.* vía QtAwesome)",
        "detalle": "https://phosphoricons.com",
        "licencia": "MIT License",
        "archivo": "",
    },
    {
        "categoria": "Iconos",
        "nombre": "RemixIcon (ri.* vía QtAwesome)",
        "detalle": "RemixIcon 2.5.0 (incluido en QtAwesome 1.4.2) · https://remixicon.com",
        "licencia": "Apache-2.0",
        "archivo": "licenses/Apache-2.0_y_NOTICE.txt",
    },
    {
        "categoria": "Iconos",
        "nombre": "Material Design Icons (mdi6.*, Pictogrammers vía QtAwesome)",
        "detalle": "https://pictogrammers.com",
        "licencia": "Apache-2.0 (iconos/fuentes) / MIT (código)",
        "archivo": "",
    },
    {
        "categoria": "Iconos",
        "nombre": "Font Awesome 6 Free (fa6s.* vía QtAwesome)",
        "detalle": "https://fontawesome.com",
        "licencia": "SIL OFL 1.1 (fuentes), CC BY 4.0 (iconos), MIT (código)",
        "archivo": "",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "RapidOCR (rapidocr-onnxruntime)",
        "detalle": "1.2.3 · https://github.com/RapidAI/RapidOCR",
        "licencia": "Apache-2.0",
        "archivo": "",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "ONNX Runtime (onnxruntime)",
        "detalle": "1.32.0 · https://onnxruntime.ai",
        "licencia": "MIT License",
        "archivo": "",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "Modelos PaddleOCR PP-OCRv3 y PP-OCRv5 (latino ONNX)",
        "detalle": "assets/ocr/latin_PP-OCRv3_rec_infer.onnx y latin_PP-OCRv5_rec_infer.onnx · https://github.com/PaddlePaddle/PaddleOCR",
        "licencia": "Apache-2.0",
        "archivo": "",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "OpenCV Python Headless (opencv-python-headless)",
        "detalle": "5.1.0.95 (sin Qt5/FFmpeg) · https://github.com/opencv/opencv-python",
        "licencia": "Apache-2.0",
        "archivo": "licenses/opencv-python-headless_LICENSE-3RD-PARTY.txt",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "Pillow (PIL)",
        "detalle": "13.0.0 · https://python-pillow.org",
        "licencia": "MIT-CMU License",
        "archivo": "",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "Tesseract OCR (solo si está instalado en el equipo; no se incluye)",
        "detalle": "Motor de respaldo opcional · https://github.com/tesseract-ocr/tesseract",
        "licencia": "Apache-2.0",
        "archivo": "",
    },
    {
        "categoria": "OCR y modelos",
        "nombre": "NumPy, Shapely, PyClipper y PyYAML",
        "detalle": "Dependencias numéricas y geométricas de RapidOCR",
        "licencia": "NumPy: BSD-3-Clause/0BSD/MIT/Zlib/CC0-1.0 · Shapely: BSD-3-Clause · PyClipper/PyYAML: MIT",
        "archivo": "",
    },
    {
        "categoria": "Corrector y diccionarios",
        "nombre": "spylls (motor Hunspell en Python)",
        "detalle": "0.1.7 · https://github.com/zverok/spylls",
        "licencia": "Mozilla Public License 2.0 (MPL-2.0)",
        "archivo": "licenses/MPL-2.0_spylls.txt",
    },
    {
        "categoria": "Corrector y diccionarios",
        "nombre": "Diccionario Español (es_ES) — RLA-ES v2.9",
        "detalle": "assets/dictionaries/es_ES.dic / .aff · https://github.com/sbosio/rla-es",
        "licencia": "Triple licencia disjunta: GPL-3.0-or-later OR LGPL-3.0-or-later OR MPL-1.1-or-later",
        "archivo": "assets/dictionaries/LICENSE_es_ES.md",
    },
    {
        "categoria": "Corrector y diccionarios",
        "nombre": "Diccionario Inglés (en_US) — SCOWL / LibreOffice",
        "detalle": "assets/dictionaries/en_US.dic / .aff · http://wordlist.sourceforge.net",
        "licencia": "SCOWL (tipo MIT) / Ispell BSD / Dominio Público",
        "archivo": "assets/dictionaries/LICENSE_en_US.txt",
    },
    {
        "categoria": "Exportación a Word y XML",
        "nombre": "python-docx",
        "detalle": "1.2.0 · https://github.com/python-openxml/python-docx",
        "licencia": "MIT License",
        "archivo": "",
    },
    {
        "categoria": "Exportación a Word y XML",
        "nombre": "lxml",
        "detalle": "6.1.3 · https://lxml.de/",
        "licencia": "BSD-3-Clause",
        "archivo": "",
    },
    {
        "categoria": "Grafo narrativo",
        "nombre": "NetworkX",
        "detalle": "3.7 · https://networkx.org/",
        "licencia": "BSD-3-Clause",
        "archivo": "",
    },
    {
        "categoria": "Revisión gramatical (opcional)",
        "nombre": "LanguageTool (servicio en línea opcional)",
        "detalle": "Desactivado por defecto · https://languagetool.org",
        "licencia": "LGPL-2.1-or-later (API pública bajo condiciones de uso de LanguageTool)",
        "archivo": "",
    },
)


class ThirdPartyLicensesDialog(QDialog):
    """Muestra la lista completa de librerías, iconos, modelos OCR y diccionarios."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ThirdPartyLicensesDialog")
        self.setWindowTitle("Licencias de terceros — Tinta Studio")
        self.resize(860, 580)
        self.setMinimumSize(700, 460)
        self.setModal(True)

        tema = ThemeManager.instancia().tema_actual()
        self.setStyleSheet(obtener_estilo_dialogos(tema))
        self._construir_ui()

    def _construir_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(18, 16, 18, 16)
        raiz.setSpacing(10)

        lbl_intro = QLabel(
            "Componentes de terceros, iconos, modelos OCR y diccionarios utilizados por Tinta Studio "
            "(licencias verificadas en sus fuentes oficiales):"
        )
        lbl_intro.setWordWrap(True)
        raiz.addWidget(lbl_intro)

        self.tabla = QTableWidget(len(COMPONENTES_TERCEROS), 4, self)
        self.tabla.setHorizontalHeaderLabels(["Componente", "Categoría", "Licencia", "Origen / Versión"])
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)

        header = self.tabla.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        for fila, comp in enumerate(COMPONENTES_TERCEROS):
            self.tabla.setItem(fila, 0, QTableWidgetItem(comp["nombre"]))
            self.tabla.setItem(fila, 1, QTableWidgetItem(comp["categoria"]))
            self.tabla.setItem(fila, 2, QTableWidgetItem(comp["licencia"]))
            self.tabla.setItem(fila, 3, QTableWidgetItem(comp["detalle"]))

        self.tabla.currentCellChanged.connect(self._on_fila_cambiada)
        raiz.addWidget(self.tabla, 3)

        self.visor_detalle = QPlainTextEdit(self)
        self.visor_detalle.setReadOnly(True)
        self.visor_detalle.setMinimumHeight(140)
        raiz.addWidget(self.visor_detalle, 2)

        fila_btn = QHBoxLayout()
        fila_btn.addStretch(1)
        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.clicked.connect(self.accept)
        fila_btn.addWidget(self.btn_cerrar)
        raiz.addLayout(fila_btn)

        if len(COMPONENTES_TERCEROS) > 0:
            self.tabla.selectRow(0)
            self._mostrar_detalle(0)

    def _on_fila_cambiada(self, fila: int, *_args):
        if 0 <= fila < len(COMPONENTES_TERCEROS):
            self._mostrar_detalle(fila)

    def _mostrar_detalle(self, fila: int):
        comp = COMPONENTES_TERCEROS[fila]
        lineas = [
            f"Componente: {comp['nombre']}",
            f"Categoría: {comp['categoria']}",
            f"Licencia: {comp['licencia']}",
            f"Origen / Versión: {comp['detalle']}",
        ]
        rel = comp.get("archivo", "")
        if rel:
            ruta = _RAIZ_REPO / rel
            if ruta.exists():
                texto_lic = ruta.read_text(encoding="utf-8", errors="replace").strip()
                lineas.append(f"\n--- {rel} ---\n{texto_lic}")
        self.visor_detalle.setPlainText("\n".join(lineas))


class AboutDialog(QDialog):
    """Diálogo «Acerca de Tinta Studio» con autoría, versión, licencia y terceros."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AboutDialog")
        self.setWindowTitle(f"Acerca de {APP_NOMBRE}")
        self.setFixedWidth(500)
        self.setModal(True)

        tema = ThemeManager.instancia().tema_actual()
        self.setStyleSheet(obtener_estilo_dialogos(tema))
        self._construir_ui()

    def _construir_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 22, 24, 20)
        raiz.setSpacing(14)

        cab = QHBoxLayout()
        cab.setSpacing(16)

        lbl_icono = QLabel()
        lbl_icono.setPixmap(obtener_pixmap_app(64))
        lbl_icono.setFixedSize(64, 64)
        lbl_icono.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cab.addWidget(lbl_icono)

        col_info = QVBoxLayout()
        col_info.setSpacing(4)

        self.lbl_nombre = QLabel(APP_NOMBRE)
        from src.core.theme_manager import fuente_interfaz

        self.lbl_nombre.setStyleSheet(f"font-family: '{fuente_interfaz()}'; font-size: 20px; font-weight: 700;")
        col_info.addWidget(self.lbl_nombre)

        self.lbl_version = QLabel(f"Versión {obtener_version_app()}")
        self.lbl_version.setStyleSheet("font-size: 12.5px; font-weight: 600;")
        col_info.addWidget(self.lbl_version)

        self.lbl_descripcion = QLabel(APP_DESCRIPCION)
        self.lbl_descripcion.setWordWrap(True)
        col_info.addWidget(self.lbl_descripcion)

        cab.addLayout(col_info, 1)
        raiz.addLayout(cab)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        raiz.addWidget(sep)

        self.lbl_autora = QLabel(f"<b>Autora:</b> {APP_AUTORA}")
        self.lbl_autora.setTextFormat(Qt.TextFormat.RichText)
        raiz.addWidget(self.lbl_autora)

        self.lbl_licencia = QLabel(f"<b>Licencia de la aplicación:</b> {APP_LICENCIA} — {APP_COPYRIGHT}")
        self.lbl_licencia.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_licencia.setWordWrap(True)
        raiz.addWidget(self.lbl_licencia)

        ruta_lic = _RAIZ_REPO / "LICENSE"
        if ruta_lic.exists():
            txt_lic = QPlainTextEdit()
            txt_lic.setReadOnly(True)
            txt_lic.setFixedHeight(115)
            txt_lic.setPlainText(ruta_lic.read_text(encoding="utf-8", errors="replace").strip())
            raiz.addWidget(txt_lic)

        fila_btn = QHBoxLayout()
        fila_btn.setSpacing(10)

        self.btn_licencias_terceros = QPushButton("Licencias de terceros…")
        self.btn_licencias_terceros.clicked.connect(self._abrir_licencias_terceros)
        fila_btn.addWidget(self.btn_licencias_terceros)

        fila_btn.addStretch(1)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setObjectName("btn_primario")
        self.btn_cerrar.clicked.connect(self.accept)
        fila_btn.addWidget(self.btn_cerrar)

        raiz.addLayout(fila_btn)

    def _abrir_licencias_terceros(self):
        dlg = ThirdPartyLicensesDialog(parent=self)
        dlg.exec()
