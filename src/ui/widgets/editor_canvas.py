from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QScrollArea, QWidget
)
from PySide6.QtCore import Signal, Qt


class EditorCanvas(QFrame):
    texto_cambiado = Signal(str)
    conteo_palabras_actualizado = Signal(int)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("editor_canvas_container")

        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(0, 0, 0, 0)
        layout_principal.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("editor_scroll_area")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        contenedor_scroll = QWidget()
        contenedor_scroll.setObjectName("editor_contenedor_scroll")
        scroll_layout = QVBoxLayout(contenedor_scroll)
        scroll_layout.setContentsMargins(20, 24, 20, 24)
        scroll_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.hoja_papel = QFrame()
        self.hoja_papel.setObjectName("hoja_papel")
        self.hoja_papel.setFixedWidth(680)

        hoja_layout = QVBoxLayout(self.hoja_papel)
        hoja_layout.setContentsMargins(56, 52, 56, 48)
        hoja_layout.setSpacing(20)

        self.lbl_titulo_capitulo = QLabel("Capítulo I: El Comienzo")
        self.lbl_titulo_capitulo.setObjectName("editor_titulo_capitulo")
        self.lbl_titulo_capitulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hoja_layout.addWidget(self.lbl_titulo_capitulo)

        self.editor_texto = QTextEdit()
        self.editor_texto.setObjectName("editor_texto")
        self.editor_texto.setPlaceholderText("Comienza a escribir aquí tu historia...")
        self.editor_texto.setAcceptRichText(True)
        self.editor_texto.textChanged.connect(self._on_texto_cambiado)
        hoja_layout.addWidget(self.editor_texto)

        scroll_layout.addWidget(self.hoja_papel)
        self.scroll_area.setWidget(contenedor_scroll)
        layout_principal.addWidget(self.scroll_area)

    def _on_texto_cambiado(self):
        texto = self.editor_texto.toPlainText()
        palabras = len(texto.split()) if texto.strip() else 0
        self.texto_cambiado.emit(texto)
        self.conteo_palabras_actualizado.emit(palabras)

    def cargar_documento(self, titulo: str, contenido: str):
        self.lbl_titulo_capitulo.setText(titulo)
        self.editor_texto.setPlainText(contenido)
