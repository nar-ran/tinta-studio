from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QTextEdit,
    QScrollArea, QWidget, QFileDialog
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont, QTextCharFormat, QTextBlockFormat, QTextCursor


class EditorCanvas(QFrame):
    texto_cambiado = Signal(str)
    conteo_palabras_actualizado = Signal(int)
    formato_actual_cambiado = Signal(dict)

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
        self.editor_texto.setFont(QFont("Georgia", 12))
        self.editor_texto.textChanged.connect(self._on_texto_cambiado)
        self.editor_texto.cursorPositionChanged.connect(self._on_posicion_cursor_cambiada)
        hoja_layout.addWidget(self.editor_texto)

        scroll_layout.addWidget(self.hoja_papel)
        self.scroll_area.setWidget(contenedor_scroll)
        layout_principal.addWidget(self.scroll_area)

    def _on_texto_cambiado(self):
        texto = self.editor_texto.toPlainText()
        palabras = len(texto.split()) if texto.strip() else 0
        self.texto_cambiado.emit(texto)
        self.conteo_palabras_actualizado.emit(palabras)

    def _on_posicion_cursor_cambiada(self):
        cursor = self.editor_texto.textCursor()
        fmt = cursor.charFormat()
        alineacion_flag = self.editor_texto.alignment()

        alineacion = "left"
        if alineacion_flag == Qt.AlignmentFlag.AlignHCenter:
            alineacion = "center"
        elif alineacion_flag == Qt.AlignmentFlag.AlignRight:
            alineacion = "right"
        elif alineacion_flag == Qt.AlignmentFlag.AlignJustify:
            alineacion = "justify"

        datos_formato = {
            "negrita": fmt.fontWeight() == QFont.Weight.Bold,
            "cursiva": fmt.fontItalic(),
            "subrayado": fmt.fontUnderline(),
            "tachado": fmt.fontStrikeOut(),
            "fuente": fmt.font().family() or "Georgia",
            "tamano": int(fmt.fontPointSize()) if fmt.fontPointSize() > 0 else 12,
            "alineacion": alineacion
        }
        self.formato_actual_cambiado.emit(datos_formato)

    def aplicar_formato(self, tipo: str, activo: bool):
        cursor = self.editor_texto.textCursor()
        fmt = QTextCharFormat()

        if tipo == "negrita":
            fmt.setFontWeight(QFont.Weight.Bold if activo else QFont.Weight.Normal)
        elif tipo == "cursiva":
            fmt.setFontItalic(activo)
        elif tipo == "subrayado":
            fmt.setFontUnderline(activo)
        elif tipo == "tachado":
            fmt.setFontStrikeOut(activo)

        cursor.mergeCharFormat(fmt)
        self.editor_texto.mergeCurrentCharFormat(fmt)
        self.editor_texto.setFocus()

    def aplicar_alineacion(self, alineacion: str):
        if alineacion == "left":
            self.editor_texto.setAlignment(Qt.AlignmentFlag.AlignLeft)
        elif alineacion == "center":
            self.editor_texto.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        elif alineacion == "right":
            self.editor_texto.setAlignment(Qt.AlignmentFlag.AlignRight)
        elif alineacion == "justify":
            self.editor_texto.setAlignment(Qt.AlignmentFlag.AlignJustify)
        self.editor_texto.setFocus()

    def aplicar_fuente(self, familia: str):
        self.editor_texto.setFontFamily(familia)
        self.editor_texto.setFocus()

    def aplicar_tamano(self, puntos: int):
        self.editor_texto.setFontPointSize(puntos)
        self.editor_texto.setFocus()

    def cambiar_interlineado(self, lh: float):
        cursor = self.editor_texto.textCursor()
        block_fmt = cursor.blockFormat()
        block_fmt.setLineHeight(int(lh * 100), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor.setBlockFormat(block_fmt)
        self.editor_texto.setFocus()

    def aplicar_estilo_parrafo(self, estilo: str):
        cursor = self.editor_texto.textCursor()
        if estilo == "Título de capítulo":
            self.aplicar_tamano(20)
            self.aplicar_formato("negrita", True)
            self.aplicar_alineacion("center")
        elif estilo == "Subtítulo / escena":
            self.aplicar_tamano(14)
            self.aplicar_formato("cursiva", True)
            self.aplicar_alineacion("left")
        elif estilo == "Cita en bloque":
            self.aplicar_tamano(12)
            self.aplicar_formato("cursiva", True)
            self.aplicar_alineacion("justify")
        else:
            self.aplicar_tamano(12)
            self.aplicar_formato("negrita", False)
            self.aplicar_formato("cursiva", False)
            self.aplicar_alineacion("left")
        self.editor_texto.setFocus()

    def deshacer(self):
        self.editor_texto.undo()

    def rehacer(self):
        self.editor_texto.redo()

    def insertar_separador(self):
        self.editor_texto.insertPlainText("\n\n* * *\n\n")
        self.editor_texto.setFocus()

    def insertar_raya(self):
        self.editor_texto.insertPlainText("—")
        self.editor_texto.setFocus()

    def insertar_salto_pagina(self):
        self.editor_texto.insertHtml("<hr style='border:none; border-top:1px dashed #D3CBBD; margin:24px 0;'><br/>")
        self.editor_texto.setFocus()

    def insertar_imagen_dialogo(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar Imagen",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.svg)"
        )
        if ruta:
            self.editor_texto.insertHtml(f'<img src="{ruta}" style="max-width:100%;" /><br/>')
            self.editor_texto.setFocus()

    def establecer_contenido(self, contenido: str):
        if contenido and Qt.mightBeRichText(contenido):
            self.editor_texto.setHtml(contenido)
        else:
            self.editor_texto.setPlainText(contenido or "")

    def cargar_documento(self, titulo: str, contenido: str):
        self.lbl_titulo_capitulo.setText(titulo)
        self.establecer_contenido(contenido)
