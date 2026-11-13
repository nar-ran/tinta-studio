from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem
)
from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtGui import QCursor
from src.core.icon_manager import obtener_icono


class SidebarManuscript(QFrame):
    capitulo_seleccionado = Signal(dict)
    nuevo_capitulo_solicitado = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("sidebar_manuscript")
        self.setFixedWidth(220)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("sidebar_header")
        header.setFixedHeight(42)

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 0, 10, 0)

        lbl_titulo = QLabel("CAPÍTULOS")
        lbl_titulo.setObjectName("sidebar_header_titulo")
        header_layout.addWidget(lbl_titulo)

        header_layout.addStretch(1)

        self.btn_nuevo = QPushButton("+ Capítulo")
        self.btn_nuevo.setObjectName("btn_nuevo_capitulo")
        self.btn_nuevo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nuevo.clicked.connect(self.nuevo_capitulo_solicitado.emit)
        header_layout.addWidget(self.btn_nuevo)

        layout.addWidget(header)

        self.lista_capitulos = QListWidget()
        self.lista_capitulos.setObjectName("lista_capitulos")
        self.lista_capitulos.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.lista_capitulos)

    def cargar_capitulos(self, capitulos: list):
        self.lista_capitulos.clear()
        for cap in capitulos:
            item = QListWidgetItem(self.lista_capitulos)
            item.setSizeHint(QSize(200, 48))
            item.setData(Qt.ItemDataRole.UserRole, cap)
            
            titulo = cap.get("titulo", "Sin título")
            palabras = cap.get("palabras", 0)
            item.setText(f"{titulo}\n{palabras:,} pal.".replace(",", "."))
