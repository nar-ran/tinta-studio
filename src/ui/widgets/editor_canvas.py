from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QTextEdit,
    QScrollArea, QWidget, QFileDialog
)
from PySide6.QtCore import Signal, Qt, QSizeF
from PySide6.QtGui import (
    QFont, QTextCharFormat, QTextBlockFormat, QTextFormat, QTextDocument,
    QPainter, QColor, QPen, QKeySequence, QShortcut
)

from src.core.theme_manager import obtener_paleta
from src.ui.dialogs.page_setup_dialog import FORMATOS_BASE, MARGENES_BASE, mm_a_px
from src.ui.widgets.search_overlay import SearchOverlay


class PaginatedTextEdit(QTextEdit):
    paginacion_actualizada = Signal(int, int)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.paleta = obtener_paleta(tema)
        self.page_w = 680
        self.page_h = 962
        self.margenes_px = (52, 52, 52, 52)
        self._paginas_previas = 1
        self._pagina_actual_previa = 1
        self._ajustando_tamano = False

        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QTextEdit.LineWrapMode.FixedPixelWidth)

        self.document().contentsChanged.connect(self._ajustar_altura)
        self.cursorPositionChanged.connect(self._emitir_paginacion)
        self.configurar_pagina(self.page_w, self.page_h, self.margenes_px)

    def actualizar_tema(self, tema: str):
        self.paleta = obtener_paleta(tema)
        self.viewport().update()

    def _aplicar_margenes(self):
        sup, inf, izq, der = self.margenes_px
        self.document().setDocumentMargin(0)
        root = self.document().rootFrame()
        fmt = root.frameFormat()
        fmt.setTopMargin(sup)
        fmt.setBottomMargin(inf)
        fmt.setLeftMargin(izq)
        fmt.setRightMargin(der)
        root.setFrameFormat(fmt)

    def configurar_pagina(self, ancho: int, alto: int, margenes_px: tuple):
        self.page_w = ancho
        self.page_h = alto
        self.margenes_px = margenes_px

        self.setLineWrapColumnOrWidth(ancho)
        self._aplicar_margenes()
        self.document().setPageSize(QSizeF(ancho, alto))
        self._ajustar_altura()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.document().pageSize().height() != self.page_h:
            self.document().setPageSize(QSizeF(self.page_w, self.page_h))

    def _ajustar_altura(self):
        if self._ajustando_tamano:
            return
        self._ajustando_tamano = True
        try:
            if self.document().pageSize().height() != self.page_h:
                self.document().setPageSize(QSizeF(self.page_w, self.page_h))
            paginas = max(1, self.document().pageCount())
            alto_total = paginas * self.page_h
            if self.width() != self.page_w or self.height() != alto_total:
                self.setFixedSize(self.page_w, alto_total)
            self._emitir_paginacion()
            self.viewport().update()
        finally:
            self._ajustando_tamano = False

    def _emitir_paginacion(self):
        total = max(1, self.document().pageCount())
        rect_cursor = self.cursorRect()
        pag_actual = max(1, min(total, int(rect_cursor.top() // self.page_h) + 1))
        if total != self._paginas_previas or pag_actual != self._pagina_actual_previa:
            self._paginas_previas = total
            self._pagina_actual_previa = pag_actual
            self.paginacion_actualizada.emit(pag_actual, total)

    def paintEvent(self, event):
        paginas = max(1, self.document().pageCount())
        if paginas > 1:
            painter = QPainter(self.viewport())
            bg_color = QColor(self.paleta["bg"])
            line_color = QColor(self.paleta["line"])
            muted_color = QColor(self.paleta["dim"])
            sep_h = 20

            for i in range(paginas - 1):
                sep_y = (i + 1) * self.page_h - (sep_h // 2)
                painter.fillRect(0, sep_y, self.page_w, sep_h, bg_color)
                painter.setPen(QPen(line_color, 1))
                painter.drawLine(0, sep_y, self.page_w, sep_y)
                painter.drawLine(0, sep_y + sep_h, self.page_w, sep_y + sep_h)

                painter.setPen(muted_color)
                painter.setFont(QFont("Segoe UI", 8))
                painter.drawText(
                    self.page_w - 80,
                    sep_y + sep_h + 6,
                    66,
                    16,
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    f"Pág. {i + 2}"
                )
            painter.end()
        super().paintEvent(event)


class EditorCanvas(QFrame):
    texto_cambiado = Signal(str)
    conteo_palabras_actualizado = Signal(int)
    formato_actual_cambiado = Signal(dict)
    paginacion_cambiada = Signal(int, int)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.config_pagina = {
            "tamano": "A4",
            "ancho_mm": 210,
            "alto_mm": 297,
            "orientacion": "vertical",
            "margen_preset": "Normal",
            "margen_sup_mm": 16,
            "margen_inf_mm": 16,
            "margen_izq_mm": 16,
            "margen_der_mm": 16,
        }
        self.pagina_tamano = "A4"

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

        self.hoja_layout = QVBoxLayout(self.hoja_papel)
        self.hoja_layout.setContentsMargins(0, 44, 0, 0)
        self.hoja_layout.setSpacing(8)

        self.lbl_titulo_capitulo = QLabel("Capítulo I: El Comienzo")
        self.lbl_titulo_capitulo.setObjectName("editor_titulo_capitulo")
        self.lbl_titulo_capitulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hoja_layout.addWidget(self.lbl_titulo_capitulo)

        self.editor_texto = PaginatedTextEdit(tema=self.tema)
        self.editor_texto.setObjectName("editor_texto")
        self.editor_texto.setPlaceholderText("Comienza a escribir aquí tu historia...")
        self.editor_texto.setAcceptRichText(True)
        self.editor_texto.setFont(QFont("Georgia", 12))
        self.editor_texto.textChanged.connect(self._on_texto_cambiado)
        self.editor_texto.cursorPositionChanged.connect(self._on_posicion_cursor_cambiada)
        self.editor_texto.paginacion_actualizada.connect(self.paginacion_cambiada.emit)
        self.hoja_layout.addWidget(self.editor_texto)

        scroll_layout.addWidget(self.hoja_papel)
        self.scroll_area.setWidget(contenedor_scroll)
        layout_principal.addWidget(self.scroll_area)

        QShortcut(QKeySequence("Ctrl+Return"), self.editor_texto, activated=self.insertar_salto_pagina)
        QShortcut(QKeySequence("Ctrl+Enter"), self.editor_texto, activated=self.insertar_salto_pagina)

        self._coincidencias_busqueda = []
        self._indice_busqueda = -1
        self.search_overlay = SearchOverlay(tema=self.tema, parent=self)
        self.search_overlay.hide()
        self.search_overlay.buscar_cambiado.connect(self._actualizar_busqueda)
        self.search_overlay.siguiente_solicitado.connect(self.ir_siguiente_coincidencia)
        self.search_overlay.anterior_solicitado.connect(self.ir_anterior_coincidencia)
        self.search_overlay.reemplazar_solicitado.connect(self.reemplazar_actual)
        self.search_overlay.reemplazar_todo_solicitado.connect(self.reemplazar_todo)
        self.search_overlay.cerrar_solicitado.connect(self.cerrar_busqueda)

        self.configurar_pagina(self.config_pagina)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._posicionar_busqueda()

    def _posicionar_busqueda(self):
        if hasattr(self, "search_overlay"):
            x = max(12, self.width() - self.search_overlay.width() - 18)
            self.search_overlay.move(x, 14)
            self.search_overlay.raise_()

    def abrir_busqueda(self, con_reemplazo: bool = False):
        texto_sel = self.editor_texto.textCursor().selectedText()
        if texto_sel and "\u2029" not in texto_sel and "\n" not in texto_sel:
            self.search_overlay.input_buscar.setText(texto_sel)

        self.search_overlay.set_modo_reemplazo(con_reemplazo)
        self._posicionar_busqueda()
        self.search_overlay.show()
        self.search_overlay.raise_()

        if con_reemplazo and self.search_overlay.obtener_texto_busqueda():
            self.search_overlay.input_reemplazar.setFocus()
            self.search_overlay.input_reemplazar.selectAll()
        else:
            self.search_overlay.input_buscar.setFocus()
            self.search_overlay.input_buscar.selectAll()

        self._actualizar_busqueda()

    def cerrar_busqueda(self):
        self.search_overlay.hide()
        self._coincidencias_busqueda = []
        self._indice_busqueda = -1
        self.editor_texto.setExtraSelections([])
        self.editor_texto.setFocus()

    def _obtener_flags_busqueda(self) -> QTextDocument.FindFlag:
        mayus, completas = self.search_overlay.obtener_opciones()
        flags = QTextDocument.FindFlag(0)
        if mayus:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if completas:
            flags |= QTextDocument.FindFlag.FindWholeWords
        return flags

    def _actualizar_busqueda(self, conservar_indice: bool = False):
        if not self.search_overlay.isVisible():
            return

        termino = self.search_overlay.obtener_texto_busqueda()
        self._coincidencias_busqueda = []

        if not termino:
            self._indice_busqueda = -1
            self.editor_texto.setExtraSelections([])
            self.search_overlay.actualizar_contador(0, 0)
            return

        doc = self.editor_texto.document()
        flags = self._obtener_flags_busqueda()
        cursor = doc.find(termino, 0, flags)
        while not cursor.isNull():
            self._coincidencias_busqueda.append(cursor)
            cursor = doc.find(termino, cursor, flags)

        total = len(self._coincidencias_busqueda)
        if total == 0:
            self._indice_busqueda = -1
            self.editor_texto.setExtraSelections([])
            self.search_overlay.actualizar_contador(0, 0)
            return

        if not conservar_indice or self._indice_busqueda < 0 or self._indice_busqueda >= total:
            self._indice_busqueda = 0

        self._resaltar_coincidencias()
        self._enfocar_coincidencia_actual()

    def _resaltar_coincidencias(self):
        selecciones = []
        for idx, cur in enumerate(self._coincidencias_busqueda):
            extra = QTextEdit.ExtraSelection()
            extra.cursor = cur
            fmt = QTextCharFormat()
            if idx == self._indice_busqueda:
                fmt.setBackground(QColor(229, 192, 123, 215))
                fmt.setForeground(QColor(31, 27, 23))
            else:
                fmt.setBackground(QColor(229, 192, 123, 95))
            extra.format = fmt
            selecciones.append(extra)
        self.editor_texto.setExtraSelections(selecciones)

    def _enfocar_coincidencia_actual(self):
        total = len(self._coincidencias_busqueda)
        if total == 0 or self._indice_busqueda < 0:
            self.search_overlay.actualizar_contador(0, 0)
            return

        self.search_overlay.actualizar_contador(self._indice_busqueda + 1, total)
        cur = self._coincidencias_busqueda[self._indice_busqueda]
        rect = self.editor_texto.cursorRect(cur)
        pos_en_scroll = self.editor_texto.mapTo(self.scroll_area.widget(), rect.center())
        self.scroll_area.ensureVisible(pos_en_scroll.x(), pos_en_scroll.y(), 20, 90)

    def ir_siguiente_coincidencia(self):
        total = len(self._coincidencias_busqueda)
        if total == 0:
            return
        self._indice_busqueda = (self._indice_busqueda + 1) % total
        self._resaltar_coincidencias()
        self._enfocar_coincidencia_actual()

    def ir_anterior_coincidencia(self):
        total = len(self._coincidencias_busqueda)
        if total == 0:
            return
        self._indice_busqueda = (self._indice_busqueda - 1) % total
        self._resaltar_coincidencias()
        self._enfocar_coincidencia_actual()

    def reemplazar_actual(self, reemplazo: str):
        total = len(self._coincidencias_busqueda)
        if total == 0 or self._indice_busqueda < 0:
            return
        cur = self._coincidencias_busqueda[self._indice_busqueda]
        cur.insertText(reemplazo)
        self._actualizar_busqueda(conservar_indice=True)

    def reemplazar_todo(self, reemplazo: str):
        if not self._coincidencias_busqueda:
            return
        edit_cur = self.editor_texto.textCursor()
        edit_cur.beginEditBlock()
        try:
            for cur in reversed(self._coincidencias_busqueda):
                cur.insertText(reemplazo)
        finally:
            edit_cur.endEditBlock()
        self._actualizar_busqueda(conservar_indice=False)

    def configurar_pagina(self, config: dict):
        tamano = config.get("tamano", "A4")
        if tamano in FORMATOS_BASE and "ancho_mm" not in config:
            ancho_mm = FORMATOS_BASE[tamano]["ancho_mm"]
            alto_mm = FORMATOS_BASE[tamano]["alto_mm"]
        else:
            ancho_mm = int(config.get("ancho_mm", 210))
            alto_mm = int(config.get("alto_mm", 297))

        orientacion = config.get("orientacion", "vertical")
        if orientacion not in ("vertical", "horizontal"):
            orientacion = "vertical"

        margen_preset = config.get("margen_preset", "Normal")
        if margen_preset in MARGENES_BASE and "margen_sup_mm" not in config:
            m_sup, m_inf, m_izq, m_der = MARGENES_BASE[margen_preset]
        else:
            m_sup = int(config.get("margen_sup_mm", 16))
            m_inf = int(config.get("margen_inf_mm", 16))
            m_izq = int(config.get("margen_izq_mm", 16))
            m_der = int(config.get("margen_der_mm", 16))

        self.config_pagina = {
            "tamano": tamano,
            "ancho_mm": ancho_mm,
            "alto_mm": alto_mm,
            "orientacion": orientacion,
            "margen_preset": margen_preset,
            "margen_sup_mm": m_sup,
            "margen_inf_mm": m_inf,
            "margen_izq_mm": m_izq,
            "margen_der_mm": m_der,
        }
        self.pagina_tamano = tamano

        w_px = mm_a_px(ancho_mm)
        h_px = mm_a_px(alto_mm)
        if orientacion == "horizontal":
            w_px, h_px = h_px, w_px

        margenes_px = (mm_a_px(m_sup), mm_a_px(m_inf), mm_a_px(m_izq), mm_a_px(m_der))
        self.hoja_papel.setFixedWidth(w_px)
        self.editor_texto.configurar_pagina(w_px, h_px, margenes_px)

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

        rect = self.editor_texto.cursorRect()
        pos_en_scroll = self.editor_texto.mapTo(self.scroll_area.widget(), rect.center())
        self.scroll_area.ensureVisible(pos_en_scroll.x(), pos_en_scroll.y(), 20, 60)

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
        cursor = self.editor_texto.textCursor()
        block_fmt = QTextBlockFormat()
        block_fmt.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
        cursor.insertBlock(block_fmt)

        # Dejar el nuevo bloque sin política de salto repetido al dar Enter después
        normal_fmt = QTextBlockFormat()
        normal_fmt.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_Auto)
        self.editor_texto.setTextCursor(cursor)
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
        self.editor_texto._aplicar_margenes()
        self.editor_texto._ajustar_altura()
        if self.search_overlay.isVisible():
            self._actualizar_busqueda()

    def cargar_documento(self, titulo: str, contenido: str):
        self.lbl_titulo_capitulo.setText(titulo)
        self.establecer_contenido(contenido)
