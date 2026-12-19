import uuid
from pathlib import Path

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QTextEdit, QMenu,
    QScrollArea, QWidget, QFileDialog, QMessageBox, QInputDialog,
    QGraphicsScene, QGraphicsPixmapItem, QGraphicsBlurEffect
)
from PySide6.QtCore import Signal, Qt, QSizeF, QUrl, QMimeDatabase, QTimer, QSettings, QEvent, QRectF, QRect
from PySide6.QtGui import (
    QFont, QTextCharFormat, QTextBlockFormat, QTextFormat, QTextDocument,
    QPainter, QColor, QPen, QKeySequence, QShortcut, QImage, QTextCursor,
    QTextImageFormat, QPalette, QPixmap
)

from src.core.theme_manager import obtener_paleta, ThemeManager
from src.core.texto import contar_palabras
from src.core.pagina import FORMATOS_BASE, MARGENES_BASE, mm_a_px
from src.core.spellcheck import CorrectorOrtograficoHighlighter
from src.ui.widgets.search_overlay import SearchOverlay

PROP_CITA = QTextFormat.Property.UserProperty + 1
PROP_SEPARADOR = QTextFormat.Property.UserProperty + 2
ANCHO_HOJA_CONTINUA = 680
ALTO_MIN_HOJA_CONTINUA = 1100


def _desenfocar_capa_sombra(
    tamano_lienzo: int,
    rect_recto: QRectF,
    radio_blur: float,
    alfa_01: float,
    offset_y: float,
) -> QImage:
    """Genera una capa de sombra con desenfoque gaussiano real mediante QGraphicsBlurEffect."""
    base = QImage(tamano_lienzo, tamano_lienzo, QImage.Format.Format_ARGB32_Premultiplied)
    base.fill(Qt.GlobalColor.transparent)
    p = QPainter(base)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, int(round(255 * alfa_01))))
    p.drawRoundedRect(rect_recto, 4.0, 4.0)
    p.end()

    escena = QGraphicsScene()
    item = QGraphicsPixmapItem(QPixmap.fromImage(base))
    blur = QGraphicsBlurEffect()
    blur.setBlurRadius(radio_blur)
    blur.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item.setGraphicsEffect(blur)
    escena.addItem(item)

    salida = QImage(tamano_lienzo, tamano_lienzo, QImage.Format.Format_ARGB32_Premultiplied)
    salida.fill(Qt.GlobalColor.transparent)
    p_out = QPainter(salida)
    p_out.translate(0.0, offset_y)
    escena.render(p_out, QRectF(0, 0, tamano_lienzo, tamano_lienzo), QRectF(0, 0, tamano_lienzo, tamano_lienzo))
    p_out.end()
    return salida


class _ContenedorLienzo(QWidget):
    """Contenedor centrado del lienzo continuo que pinta la sombra gaussiana en 9-slice."""

    _MARGEN_SOMBRA = 84
    _TAM_RECT_BASE = 180

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hoja: QWidget | None = None
        self._tema_oscuro = False
        self._pixmap_sombra: QPixmap | None = None

    def set_hoja(self, hoja: QWidget) -> None:
        self._hoja = hoja

    def actualizar_tema(self, es_oscuro: bool) -> None:
        if self._tema_oscuro != es_oscuro or self._pixmap_sombra is None:
            self._tema_oscuro = es_oscuro
            self._pixmap_sombra = None
            self.update()

    def _asegurar_sombra(self) -> QPixmap:
        if self._pixmap_sombra is not None:
            return self._pixmap_sombra

        m = self._MARGEN_SOMBRA
        tam = self._TAM_RECT_BASE + 2 * m
        rect_base = QRectF(m, m, self._TAM_RECT_BASE, self._TAM_RECT_BASE)

        acum = QImage(tam, tam, QImage.Format.Format_ARGB32_Premultiplied)
        acum.fill(Qt.GlobalColor.transparent)
        p = QPainter(acum)

        if self._tema_oscuro:
            capas = [
                (70.0, 0.55, 0.0),
                (50.0, 0.40, 18.0),
                (6.0, 0.25, 2.0),
            ]
        else:
            capas = [
                (50.0, 0.22, 18.0),
                (6.0, 0.10, 2.0),
            ]

        for radio, alfa, dy in capas:
            capa = _desenfocar_capa_sombra(tam, rect_base, radio, alfa, dy)
            p.drawImage(0, 0, capa)
        p.end()

        self._pixmap_sombra = QPixmap.fromImage(acum)
        return self._pixmap_sombra

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._hoja is None or not self._hoja.isVisible():
            return
        rect = self._hoja.geometry()
        if rect.isEmpty():
            return

        pix = self._asegurar_sombra()
        m = self._MARGEN_SOMBRA
        c = 14  # solapamiento interior para esquinas redondeadas
        s_in = m + c
        sw, sh = pix.width(), pix.height()
        mid_sw = sw - 2 * s_in
        mid_sh = sh - 2 * s_in

        dest = rect.adjusted(-m, -m, m, m)
        dx, dy, dw, dh = dest.x(), dest.y(), dest.width(), dest.height()
        mid_dw = max(1, dw - 2 * s_in)
        mid_dh = max(1, dh - 2 * s_in)

        painter = QPainter(self)
        # 4 esquinas fijas
        painter.drawPixmap(QRect(dx, dy, s_in, s_in), pix, QRect(0, 0, s_in, s_in))
        painter.drawPixmap(QRect(dx + dw - s_in, dy, s_in, s_in), pix, QRect(sw - s_in, 0, s_in, s_in))
        painter.drawPixmap(QRect(dx, dy + dh - s_in, s_in, s_in), pix, QRect(0, sh - s_in, s_in, s_in))
        painter.drawPixmap(QRect(dx + dw - s_in, dy + dh - s_in, s_in, s_in), pix, QRect(sw - s_in, sh - s_in, s_in, s_in))
        # 4 bordes estirados
        painter.drawPixmap(QRect(dx + s_in, dy, mid_dw, s_in), pix, QRect(s_in, 0, mid_sw, s_in))
        painter.drawPixmap(QRect(dx + s_in, dy + dh - s_in, mid_dw, s_in), pix, QRect(s_in, sh - s_in, mid_sw, s_in))
        painter.drawPixmap(QRect(dx, dy + s_in, s_in, mid_dh), pix, QRect(0, s_in, s_in, mid_sh))
        painter.drawPixmap(QRect(dx + dw - s_in, dy + s_in, s_in, mid_dh), pix, QRect(sw - s_in, s_in, s_in, mid_sh))
        painter.end()


class PaginatedTextEdit(QTextEdit):
    paginacion_actualizada = Signal(int, int)
    palabra_ignorada = Signal(str)
    palabra_diccionario = Signal(str)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.paleta = ThemeManager.instancia().paleta_actual()
        self._highlighter_ref = None
        self.page_w = 536
        self.page_h = 962
        self.min_alto_editor = 920
        self.margenes_px = (0, 0, 0, 0)
        self._paginas_previas = 1
        self._pagina_actual_previa = 1
        self._ajustando_tamano = False
        self._pegar_sin_formato = False
        self.comillas_automaticas = QSettings("Tinta Studio", "TintaStudio").value(
            "editor/comillas_automaticas", True, type=bool
        )
        self._fuente_proyecto = "Georgia"
        self._tamano_proyecto = 13

        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QTextEdit.LineWrapMode.FixedPixelWidth)
        self.setCursorWidth(2)
        self._aplicar_color_cursor()

        self.document().contentsChanged.connect(self._ajustar_altura)
        self.cursorPositionChanged.connect(self._emitir_paginacion)
        self.configurar_pagina(self.page_w, self.page_h, self.margenes_px)

    def _aplicar_color_cursor(self):
        ink = self.paleta.get("ink", "#221E1A")
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Text, QColor(ink))
        self.setPalette(pal)

    def actualizar_tema(self, tema: str, paleta: dict | None = None):
        self.paleta = dict(paleta) if paleta else ThemeManager.instancia().paleta_actual()
        self._aplicar_color_cursor()
        self.viewport().update()

    def _aplicar_margenes(self):
        sup, inf, izq, der = self.margenes_px
        doc = self.document()
        if doc.documentMargin() != 0:
            doc.setDocumentMargin(0)
        root = doc.rootFrame()
        fmt = root.frameFormat()
        if (fmt.topMargin(), fmt.bottomMargin(), fmt.leftMargin(), fmt.rightMargin()) == (sup, inf, izq, der):
            return
        fmt.setTopMargin(sup)
        fmt.setBottomMargin(inf)
        fmt.setLeftMargin(izq)
        fmt.setRightMargin(der)
        tenia_undo = doc.isUndoAvailable()
        estaba_habilitado = doc.isUndoRedoEnabled()
        if not tenia_undo and estaba_habilitado:
            doc.setUndoRedoEnabled(False)
        try:
            root.setFrameFormat(fmt)
        finally:
            if not tenia_undo and estaba_habilitado:
                doc.setUndoRedoEnabled(True)

    def setDocument(self, doc: QTextDocument):
        doc_anterior = self.document()
        if doc_anterior is not None and doc_anterior is not doc:
            try:
                doc_anterior.contentsChanged.disconnect(self._ajustar_altura)
            except (RuntimeError, TypeError):
                pass
        super().setDocument(doc)
        if doc is not None:
            doc.contentsChanged.connect(self._ajustar_altura)
            self.setLineWrapColumnOrWidth(self.page_w)
            self._aplicar_margenes()
            doc.setPageSize(QSizeF(self.page_w, self.page_h))
            self._ajustar_altura()

    def keyPressEvent(self, event):
        if (
            self.comillas_automaticas
            and event.text() == '"'
            and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        ):
            self.insertar_comillas_latinas()
            return
        es_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        estaba_en_salto = (
            es_enter
            and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            and self.textCursor().blockFormat().pageBreakPolicy() == QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore
        )
        bloque_antes = self.textCursor().blockNumber() if estaba_en_salto else -1
        super().keyPressEvent(event)
        if estaba_en_salto:
            cur = self.textCursor()
            if cur.blockNumber() > bloque_antes:
                fmt = cur.blockFormat()
                if fmt.pageBreakPolicy() == QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore:
                    fmt.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_Auto)
                    cur.setBlockFormat(fmt)
                    self.setTextCursor(cur)

    def insertar_comillas_latinas(self) -> None:
        cur = self.textCursor()
        if cur.hasSelection():
            sel = cur.selectedText()
            cur.insertText(f"«{sel}»")
            return
        pos_en_bloque = cur.positionInBlock()
        texto_antes = cur.block().text()[:pos_en_bloque]
        if texto_antes.count("«") > texto_antes.count("»"):
            cur.insertText("»")
        else:
            cur.insertText("«")

    def pegar_sin_formato(self) -> None:
        self._pegar_sin_formato = True
        try:
            self.paste()
        finally:
            self._pegar_sin_formato = False
        self.comillas_automaticas = QSettings("Tinta Studio", "TintaStudio").value(
            "editor/comillas_automaticas", True, type=bool
        )

    def insertFromMimeData(self, source) -> None:
        if self._pegar_sin_formato or not source.hasHtml():
            cf_cur = self.currentCharFormat()
            cf_cur.clearForeground()
            cf_cur.clearBackground()
            self.setCurrentCharFormat(cf_cur)
            self.insertPlainText(source.text())
            return

        doc_tmp = QTextDocument()
        doc_tmp.setHtml(source.html())
        cur_dest = self.textCursor()
        cur_dest.beginEditBlock()
        try:
            bloque = doc_tmp.begin()
            primero = True
            while bloque.isValid():
                if not primero:
                    cur_dest.insertBlock()
                primero = False
                bf = QTextBlockFormat()
                bf.setAlignment(bloque.blockFormat().alignment())
                cur_dest.mergeBlockFormat(bf)

                it = bloque.begin()
                while not it.atEnd():
                    frag = it.fragment()
                    if frag.isValid():
                        cf_orig = frag.charFormat()
                        cf_limpio = QTextCharFormat()
                        cf_limpio.setFontFamily(self._fuente_proyecto)
                        cf_limpio.setFontPointSize(self._tamano_proyecto)
                        if cf_orig.fontWeight() >= QFont.Weight.Bold:
                            cf_limpio.setFontWeight(QFont.Weight.Bold)
                        cf_limpio.setFontItalic(cf_orig.fontItalic())
                        cf_limpio.setFontUnderline(cf_orig.fontUnderline())
                        cf_limpio.setFontStrikeOut(cf_orig.fontStrikeOut())
                        cf_limpio.clearForeground()
                        cf_limpio.clearBackground()
                        cur_dest.insertText(frag.text(), cf_limpio)
                    it += 1
                bloque = bloque.next()
        finally:
            cur_dest.endEditBlock()

    def ancho_util_px(self) -> int:
        _sup, _inf, izq, der = self.margenes_px
        return max(80, self.page_w - izq - der - 8)

    def construir_menu_contextual(self, pos) -> QMenu:
        menu = self.createStandardContextMenu(pos)
        cur = self.cursorForPosition(pos)

        # Sugerencias ortográficas si el corrector está activo y la palabra está subrayada
        if self._highlighter_ref is not None and self._highlighter_ref.activo():
            cur_pal = QTextCursor(cur)
            cur_pal.select(QTextCursor.SelectionType.WordUnderCursor)
            palabra = cur_pal.selectedText().strip()
            if palabra and not self._highlighter_ref.corrector.es_valida(palabra):
                sugs = self._highlighter_ref.corrector.sugerir(palabra, max_sug=5)
                acciones_ort = []
                for s in sugs:
                    act_s = menu.addAction(s)
                    act_s.triggered.connect(
                        lambda _=False, c=QTextCursor(cur_pal), rep=s: self._reemplazar_palabra_ort(c, rep)
                    )
                    acciones_ort.append(act_s)
                act_ign = menu.addAction("Ignorar en este proyecto")
                act_ign.triggered.connect(lambda _=False, p=palabra: self.palabra_ignorada.emit(p))
                act_dic = menu.addAction("Añadir al diccionario")
                act_dic.triggered.connect(lambda _=False, p=palabra: self.palabra_diccionario.emit(p))
                acciones_ort.extend([act_ign, act_dic])
                primera = menu.actions()[0] if menu.actions() else None
                if primera is not None:
                    for a in acciones_ort:
                        menu.removeAction(a)
                    for a in acciones_ort:
                        menu.insertAction(primera, a)
                    menu.insertSeparator(primera)

        cur_img = QTextCursor(cur)
        fmt = cur_img.charFormat()
        if not fmt.isImageFormat():
            cur_img.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor)
            fmt = cur_img.charFormat()
        else:
            cur_img.movePosition(QTextCursor.MoveOperation.Left)
            cur_img.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor)

        if fmt.isImageFormat():
            img_fmt = fmt.toImageFormat()
            menu.addSeparator()
            sub_tam = menu.addMenu("Tamaño de imagen")
            ancho_util = self.ancho_util_px()
            for etiqueta, pct in [("25 % del ancho", 0.25), ("50 % del ancho", 0.50), ("100 % del ancho", 1.0)]:
                act = sub_tam.addAction(etiqueta)
                act.triggered.connect(
                    lambda _=False, c=QTextCursor(cur_img), f=QTextImageFormat(img_fmt), p=pct, au=ancho_util: self._redimensionar_imagen(c, f, p, au)
                )
            act_pie = menu.addAction("Agregar pie de foto…")
            act_pie.triggered.connect(
                lambda _=False, p_end=cur_img.selectionEnd(): self._agregar_pie_de_foto(p_end)
            )
            act_quitar = menu.addAction("Quitar imagen")
            act_quitar.triggered.connect(lambda _=False, c=QTextCursor(cur_img): c.removeSelectedText())
        return menu

    def _reemplazar_palabra_ort(self, cur: QTextCursor, reemplazo: str) -> None:
        cur.insertText(reemplazo)
        self.setTextCursor(cur)

    def contextMenuEvent(self, event) -> None:
        menu = self.construir_menu_contextual(event.pos())
        menu.exec(event.globalPos())

    def _agregar_pie_de_foto(self, pos_despues_img: int) -> None:
        texto, ok = QInputDialog.getText(self, "Pie de foto", "Texto del pie de foto:")
        if not ok or not texto.strip():
            return
        cur = QTextCursor(self.document())
        cur.setPosition(pos_despues_img)
        cur.beginEditBlock()
        try:
            bf = QTextBlockFormat()
            bf.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            bf.setTextIndent(0)
            bf.setTopMargin(4)
            bf.setBottomMargin(12)
            cur.insertBlock(bf)

            cf = QTextCharFormat()
            cf.setFontFamily(self._fuente_proyecto)
            cf.setFontPointSize(9)
            cf.setFontItalic(True)
            c_pie = QColor(self.paleta.get("ink", "#2C2825"))
            c_pie.setAlpha(165)
            cf.setForeground(c_pie)
            cur.insertText(texto.strip(), cf)
        finally:
            cur.endEditBlock()
        self.setTextCursor(cur)

    def _redimensionar_imagen(self, cur: QTextCursor, img_fmt: QTextImageFormat, pct: float, ancho_util: int) -> None:
        w_orig = img_fmt.width() or ancho_util
        h_orig = img_fmt.height() or w_orig
        ratio = h_orig / max(1.0, w_orig)
        nuevo_w = max(40.0, ancho_util * pct)
        img_fmt.setWidth(nuevo_w)
        img_fmt.setHeight(nuevo_w * ratio)
        cur.setCharFormat(img_fmt)

    def configurar_pagina(self, ancho: int, alto: int, margenes_px: tuple, min_alto: int | None = None):
        self.page_w = ancho
        self.page_h = alto
        self.margenes_px = margenes_px
        if min_alto is not None:
            self.min_alto_editor = max(200, int(min_alto))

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
            alto_doc = round(self.document().size().height()) + 24
            alto_total = max(self.min_alto_editor, alto_doc)
            if self.width() != self.page_w or self.height() != alto_total:
                self.setFixedSize(self.page_w, alto_total)
            self._emitir_paginacion()
            self.viewport().update()
        finally:
            self._ajustando_tamano = False

    def _emitir_paginacion(self):
        total = max(1, self.document().pageCount())
        rect_cursor = self.cursorRect()
        pag_actual = max(1, min(total, int(rect_cursor.top() // max(1, self.page_h)) + 1))
        if total != self._paginas_previas or pag_actual != self._pagina_actual_previa:
            self._paginas_previas = total
            self._pagina_actual_previa = pag_actual
            self.paginacion_actualizada.emit(pag_actual, total)

    def paintEvent(self, event):
        super().paintEvent(event)
        doc = self.document()
        layout = doc.documentLayout()
        dim_color = QColor(self.paleta["dim"])
        pen = QPen(dim_color, 1, Qt.PenStyle.DashLine)

        painter = None
        blk = doc.begin()
        while blk.isValid():
            if blk.blockFormat().pageBreakPolicy() == QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore:
                rect_blk = layout.blockBoundingRect(blk)
                y = round(rect_blk.top()) - 2
                if 0 <= y <= self.height():
                    if painter is None:
                        painter = QPainter(self.viewport())
                    painter.setPen(pen)
                    painter.drawLine(0, y, self.page_w, y)
                    painter.setPen(dim_color)
                    painter.setFont(QFont("Segoe UI", 8))
                    painter.drawText(
                        self.page_w - 110,
                        y - 16,
                        106,
                        14,
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                        "salto de página",
                    )
            blk = blk.next()
        if painter is not None:
            painter.end()


class EditorCanvas(QFrame):
    texto_editado = Signal()
    conteo_palabras_actualizado = Signal(int)
    formato_actual_cambiado = Signal(dict)
    paginacion_cambiada = Signal(int, int)
    imagen_insertada = Signal(str, str, str, bytes)
    busqueda_fuera_limite = Signal(str)
    busqueda_actualizada = Signal()
    zoom_cambiado = Signal(int)
    deshacer_disponible = Signal(bool)
    rehacer_disponible = Signal(bool)
    palabra_ignorada = Signal(str)
    palabra_diccionario = Signal(str)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.fuente_defecto = "Georgia"
        self.tamano_defecto = 13
        self.interlineado_defecto = 1.5
        settings = QSettings("Tinta Studio", "TintaStudio")
        self._zoom_auto = settings.value("editor/zoom_auto", False, type=bool)
        zoom_guardado = max(50, min(200, settings.value("editor/zoom_pct", 100, type=int)))
        self._zoom_factor = zoom_guardado / 100.0
        self._documentos_cache: dict[str, QTextDocument] = {}
        self._recursos_cache: dict[str, tuple[str, str, bytes]] = {}
        self._capitulo_actual_id: str | None = None
        self._timer_conteo = QTimer(self)
        self._timer_conteo.setSingleShot(True)
        self._timer_conteo.setInterval(400)
        self._timer_conteo.timeout.connect(self._emitir_conteo_palabras)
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

        self._contenedor_scroll = _ContenedorLienzo()
        self._contenedor_scroll.setObjectName("editor_contenedor_scroll")
        self._contenedor_scroll.actualizar_tema(QColor(obtener_paleta(self.tema)["bg"]).lightnessF() < 0.4)
        scroll_layout = QVBoxLayout(self._contenedor_scroll)
        scroll_layout.setContentsMargins(20, 32, 20, 32)
        scroll_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

        self.hoja_papel = QFrame()
        self.hoja_papel.setObjectName("hoja_papel")
        self.hoja_papel.setFixedWidth(ANCHO_HOJA_CONTINUA)
        self.hoja_papel.setMinimumHeight(ALTO_MIN_HOJA_CONTINUA)
        self._contenedor_scroll.set_hoja(self.hoja_papel)

        self.hoja_layout = QVBoxLayout(self.hoja_papel)
        self.hoja_layout.setContentsMargins(72, 64, 72, 48)
        self.hoja_layout.setSpacing(34)

        self.lbl_titulo_capitulo = QLabel("Capítulo I: El Comienzo")
        self.lbl_titulo_capitulo.setObjectName("editor_titulo_capitulo")
        self.lbl_titulo_capitulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hoja_layout.addWidget(self.lbl_titulo_capitulo)

        self.editor_texto = PaginatedTextEdit(tema=self.tema)
        self.editor_texto.setObjectName("editor_texto")
        self.editor_texto.setPlaceholderText("Comienza a escribir aquí tu historia...")
        self.editor_texto.setAcceptRichText(True)
        self.editor_texto.setFont(QFont(self.fuente_defecto, self.tamano_defecto))
        self.editor_texto.document().setDefaultFont(QFont(self.fuente_defecto, self.tamano_defecto))
        self._highlighter = CorrectorOrtograficoHighlighter(
            self.editor_texto.document(),
            activo=settings.value("editor/corrector_ortografico", False, type=bool),
            parent=self.editor_texto,
        )
        self.editor_texto._highlighter_ref = self._highlighter
        self.editor_texto.palabra_ignorada.connect(self._al_ignorar_palabra)
        self.editor_texto.palabra_diccionario.connect(self._al_agregar_diccionario)
        self.editor_texto.textChanged.connect(self._on_texto_cambiado)
        self.editor_texto.cursorPositionChanged.connect(self._on_posicion_cursor_cambiada)
        self.editor_texto.paginacion_actualizada.connect(self.paginacion_cambiada.emit)
        self.editor_texto.undoAvailable.connect(self.deshacer_disponible.emit)
        self.editor_texto.redoAvailable.connect(self.rehacer_disponible.emit)
        self.hoja_layout.addWidget(self.editor_texto)

        scroll_layout.addWidget(self.hoja_papel)
        self.scroll_area.setWidget(self._contenedor_scroll)
        layout_principal.addWidget(self.scroll_area)

        QShortcut(
            QKeySequence("Ctrl+Return"), self.editor_texto,
            activated=self.insertar_salto_pagina,
            context=Qt.ShortcutContext.WidgetShortcut,
        )
        QShortcut(
            QKeySequence("Ctrl+Enter"), self.editor_texto,
            activated=self.insertar_salto_pagina,
            context=Qt.ShortcutContext.WidgetShortcut,
        )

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
        self.scroll_area.verticalScrollBar().valueChanged.connect(self._on_scroll_cambiado)
        self.scroll_area.viewport().installEventFilter(self)
        self.editor_texto.viewport().installEventFilter(self)
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Wheel and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            delta = 10 if event.angleDelta().y() > 0 else -10
            self.establecer_zoom(self.zoom_porcentaje() + delta)
            return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._posicionar_busqueda()
        if self._zoom_auto:
            self.ajustar_al_ancho(guardar=False)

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
        if self.search_overlay.isHidden():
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
            self.busqueda_actualizada.emit()
            return

        if not conservar_indice or self._indice_busqueda < 0 or self._indice_busqueda >= total:
            self._indice_busqueda = 0

        self._resaltar_coincidencias()
        self._enfocar_coincidencia_actual()
        self.busqueda_actualizada.emit()

    def _resaltar_coincidencias(self):
        selecciones = []
        paleta = ThemeManager.instancia().paleta_actual()
        c_gold = QColor(paleta["gold"])
        c_on = QColor(paleta["on"])
        es_papel_oscuro = QColor(paleta.get("paper", "#FDFBF7")).lightnessF() < 0.4
        alfa_resalte = 89 if es_papel_oscuro else 140  # 35 % en papel oscuro, 55 % en claro
        for idx, cur in enumerate(self._coincidencias_busqueda):
            extra = QTextEdit.ExtraSelection()
            extra.cursor = cur
            fmt = QTextCharFormat()
            bg = QColor(c_gold)
            bg.setAlpha(alfa_resalte)
            fmt.setBackground(bg)
            if idx == self._indice_busqueda:
                fmt.setForeground(c_on)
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

    def enfocar_ultima_coincidencia(self) -> None:
        total = len(self._coincidencias_busqueda)
        if total > 0:
            self._indice_busqueda = total - 1
            self._resaltar_coincidencias()
            self._enfocar_coincidencia_actual()
            self.busqueda_actualizada.emit()

    def ir_siguiente_coincidencia(self):
        total = len(self._coincidencias_busqueda)
        if self.search_overlay.chk_todo_manuscrito.isChecked() and (total == 0 or self._indice_busqueda >= total - 1):
            self.busqueda_fuera_limite.emit("siguiente")
            return
        if total == 0:
            return
        self._indice_busqueda = (self._indice_busqueda + 1) % total
        self._resaltar_coincidencias()
        self._enfocar_coincidencia_actual()
        self.busqueda_actualizada.emit()

    def ir_anterior_coincidencia(self):
        total = len(self._coincidencias_busqueda)
        if self.search_overlay.chk_todo_manuscrito.isChecked() and (total == 0 or self._indice_busqueda <= 0):
            self.busqueda_fuera_limite.emit("anterior")
            return
        if total == 0:
            return
        self._indice_busqueda = (self._indice_busqueda - 1) % total
        self._resaltar_coincidencias()
        self._enfocar_coincidencia_actual()
        self.busqueda_actualizada.emit()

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

    def zoom_porcentaje(self) -> int:
        return int(round(self._zoom_factor * 100))

    def establecer_zoom(self, zoom_pct: int, auto: bool = False, guardar: bool = True) -> None:
        zoom_pct = max(50, min(200, int(zoom_pct)))
        self._zoom_auto = auto
        self._zoom_factor = zoom_pct / 100.0
        if guardar:
            settings = QSettings("Tinta Studio", "TintaStudio")
            settings.setValue("editor/zoom_pct", zoom_pct)
            settings.setValue("editor/zoom_auto", auto)
        self.configurar_pagina(self.config_pagina)
        self.zoom_cambiado.emit(zoom_pct)

    def ajustar_al_ancho(self, guardar: bool = True) -> None:
        w_base_px = ANCHO_HOJA_CONTINUA
        ancho_disp = max(200, self.scroll_area.viewport().width() - 48)
        if w_base_px <= ancho_disp:
            pct = 100
        else:
            pct = max(50, min(200, int((ancho_disp / w_base_px) * 100)))
        self.establecer_zoom(pct, auto=True, guardar=guardar)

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

        zoom = self._zoom_factor
        w_hoja = max(320, round(ANCHO_HOJA_CONTINUA * zoom))
        pad_x = round(72 * zoom)
        pad_top = round(64 * zoom)
        pad_bot = round(48 * zoom)
        sep_tit = round(34 * zoom)

        self.hoja_papel.setFixedWidth(w_hoja)
        self.hoja_papel.setMinimumHeight(round(ALTO_MIN_HOJA_CONTINUA * zoom))
        self.hoja_layout.setContentsMargins(pad_x, pad_top, pad_x, pad_bot)
        self.hoja_layout.setSpacing(sep_tit)

        w_editor = max(200, w_hoja - 2 * pad_x)
        alto_export_mm = ancho_mm if orientacion == "horizontal" else alto_mm
        h_util_mm = max(80, alto_export_mm - m_sup - m_inf)
        h_export_px = max(200, mm_a_px(h_util_mm, zoom=zoom))
        min_alto_editor = max(280, round(ALTO_MIN_HOJA_CONTINUA * zoom) - pad_top - pad_bot - sep_tit - 40)
        self.editor_texto.configurar_pagina(w_editor, h_export_px, (0, 0, 0, 0), min_alto=min_alto_editor)

    def _on_texto_cambiado(self):
        self.texto_editado.emit()
        self._timer_conteo.start()
        doc = self.editor_texto.document()
        self.deshacer_disponible.emit(doc.isUndoAvailable())
        self.rehacer_disponible.emit(doc.isRedoAvailable())

    def _emitir_conteo_palabras(self):
        texto = self.editor_texto.toPlainText()
        palabras = contar_palabras(texto)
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

        block_fmt = cursor.blockFormat()
        nivel_encabezado = block_fmt.headingLevel()
        if nivel_encabezado == 1:
            estilo_parrafo = "Título de capítulo"
        elif nivel_encabezado == 2:
            estilo_parrafo = "Subtítulo / escena"
        elif block_fmt.boolProperty(PROP_CITA):
            estilo_parrafo = "Cita en bloque"
        else:
            estilo_parrafo = "Párrafo normal"

        if block_fmt.lineHeightType() == QTextBlockFormat.LineHeightTypes.ProportionalHeight.value and block_fmt.lineHeight() > 0:
            interlineado = round(block_fmt.lineHeight() / 100.0, 2)
        else:
            interlineado = self.interlineado_defecto

        fuente_actual: object = fmt.font().family() or self.fuente_defecto
        tamano_actual: object = round(fmt.fontPointSize()) if fmt.fontPointSize() > 0 else self.tamano_defecto

        if cursor.hasSelection():
            inicio_sel = cursor.selectionStart()
            fin_sel = cursor.selectionEnd()
            doc = self.editor_texto.document()
            blk = doc.findBlock(inicio_sel)
            fuentes_vistas = set()
            tamanos_vistos = set()
            while blk.isValid() and blk.position() < fin_sel:
                it = blk.begin()
                while not it.atEnd():
                    frag = it.fragment()
                    if frag.isValid() and frag.position() < fin_sel and (frag.position() + frag.length()) > inicio_sel:
                        cf = frag.charFormat()
                        fuentes_vistas.add(cf.font().family() or self.fuente_defecto)
                        tamanos_vistos.add(round(cf.fontPointSize()) if cf.fontPointSize() > 0 else self.tamano_defecto)
                    it += 1
                blk = blk.next()
            if len(fuentes_vistas) > 1:
                fuente_actual = ""
            elif len(fuentes_vistas) == 1:
                fuente_actual = next(iter(fuentes_vistas))
            if len(tamanos_vistos) > 1:
                tamano_actual = 0
            elif len(tamanos_vistos) == 1:
                tamano_actual = next(iter(tamanos_vistos))

        datos_formato = {
            "negrita": fmt.fontWeight() == QFont.Weight.Bold,
            "cursiva": fmt.fontItalic(),
            "subrayado": fmt.fontUnderline(),
            "tachado": fmt.fontStrikeOut(),
            "fuente": fuente_actual,
            "tamano": tamano_actual,
            "alineacion": alineacion,
            "estilo_parrafo": estilo_parrafo,
            "interlineado": interlineado,
        }
        self.formato_actual_cambiado.emit(datos_formato)

        rect = self.editor_texto.cursorRect()
        vp = self.scroll_area.viewport()
        pos_en_vp = self.editor_texto.mapTo(vp, rect.center())
        if not vp.rect().adjusted(0, 24, 0, -24).contains(pos_en_vp):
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

    def aplicar_tipografia_defecto(self, fuente: str, tamano: int, interlineado: float):
        self.fuente_defecto = fuente or "Georgia"
        self.tamano_defecto = int(tamano) if tamano else 13
        self.interlineado_defecto = float(interlineado) if interlineado else 1.5
        self.editor_texto._fuente_proyecto = self.fuente_defecto
        self.editor_texto._tamano_proyecto = self.tamano_defecto
        qfont = QFont(self.fuente_defecto, self.tamano_defecto)
        self.editor_texto.setFont(qfont)
        self.editor_texto.document().setDefaultFont(qfont)
        for doc in self._documentos_cache.values():
            doc.setDefaultFont(qfont)

    def _sangria_libro_px(self) -> float:
        return round(2.0 * self.tamano_defecto * 1.333)

    def _aplicar_estilo_libro_a_doc(self, doc: QTextDocument) -> None:
        sangria = self._sangria_libro_px()
        cur = QTextCursor(doc)
        cur.beginEditBlock()
        try:
            blk = doc.begin()
            while blk.isValid():
                bf = blk.blockFormat()
                es_especial = (
                    bf.headingLevel() > 0
                    or bf.boolProperty(PROP_SEPARADOR)
                    or "\ufffc" in blk.text()
                    or bf.alignment() in (Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignRight)
                )
                nuevo_bf = QTextBlockFormat(bf)
                if not es_especial:
                    nuevo_bf.setTopMargin(0)
                    nuevo_bf.setBottomMargin(0)
                    nuevo_bf.setTextIndent(sangria)
                else:
                    nuevo_bf.setTextIndent(0)
                cur.setPosition(blk.position())
                cur.setBlockFormat(nuevo_bf)
                blk = blk.next()
        finally:
            cur.endEditBlock()

    def _aplicar_interlineado_a_doc(self, doc: QTextDocument, lh: float, solo_sin_propio: bool = False) -> None:
        cur = QTextCursor(doc)
        cur.beginEditBlock()
        try:
            blk = doc.begin()
            while blk.isValid():
                bf = blk.blockFormat()
                tiene_propio = (
                    bf.lineHeightType() == QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
                    and bf.lineHeight() > 0
                )
                if not solo_sin_propio or not tiene_propio:
                    nuevo_bf = QTextBlockFormat(bf)
                    nuevo_bf.setLineHeight(int(lh * 100), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
                    cur.setPosition(blk.position())
                    cur.setBlockFormat(nuevo_bf)
                blk = blk.next()
        finally:
            cur.endEditBlock()

    def cambiar_interlineado(self, lh: float):
        cursor = self.editor_texto.textCursor()
        if cursor.hasSelection():
            block_fmt = QTextBlockFormat()
            block_fmt.setLineHeight(int(lh * 100), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cursor.mergeBlockFormat(block_fmt)
        else:
            self.interlineado_defecto = lh
            docs = set(self._documentos_cache.values())
            docs.add(self.editor_texto.document())
            for doc in docs:
                self._aplicar_interlineado_a_doc(doc, lh, solo_sin_propio=False)
        self.editor_texto.setFocus()

    def limpiar_formato_seleccion(self) -> None:
        cursor = self.editor_texto.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)
        fmt = QTextCharFormat()
        fmt.setFontFamily(self.fuente_defecto)
        fmt.setFontPointSize(self.tamano_defecto)
        fmt.setFontWeight(QFont.Weight.Normal)
        fmt.setFontItalic(False)
        fmt.setFontUnderline(False)
        fmt.setFontStrikeOut(False)
        fmt.clearForeground()
        fmt.clearBackground()
        cursor.setCharFormat(fmt)
        self.editor_texto.setTextCursor(cursor)
        self._on_posicion_cursor_cambiada()
        self.editor_texto.setFocus()

    def pegar_sin_formato(self) -> None:
        self.editor_texto.pegar_sin_formato()
        self.editor_texto.setFocus()

    def aplicar_estilo_parrafo(self, estilo: str):
        cursor = self.editor_texto.textCursor()
        inicio = cursor.selectionStart()
        fin = cursor.selectionEnd()
        cur = QTextCursor(self.editor_texto.document())
        cur.setPosition(inicio)
        cur.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        cur.setPosition(fin, QTextCursor.MoveMode.KeepAnchor)
        cur.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)

        block_fmt = QTextBlockFormat()
        char_fmt = QTextCharFormat()
        if estilo == "Título de capítulo":
            block_fmt.setHeadingLevel(1)
            block_fmt.setProperty(PROP_CITA, False)
            block_fmt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            char_fmt.setFontPointSize(20)
            char_fmt.setFontWeight(QFont.Weight.Bold)
            char_fmt.setFontItalic(False)
        elif estilo == "Subtítulo / escena":
            block_fmt.setHeadingLevel(2)
            block_fmt.setProperty(PROP_CITA, False)
            block_fmt.setAlignment(Qt.AlignmentFlag.AlignLeft)
            char_fmt.setFontPointSize(14)
            char_fmt.setFontWeight(QFont.Weight.Normal)
            char_fmt.setFontItalic(True)
        elif estilo == "Cita en bloque":
            block_fmt.setHeadingLevel(0)
            block_fmt.setProperty(PROP_CITA, True)
            block_fmt.setAlignment(Qt.AlignmentFlag.AlignJustify)
            char_fmt.setFontPointSize(self.tamano_defecto)
            char_fmt.setFontWeight(QFont.Weight.Normal)
            char_fmt.setFontItalic(True)
        else:
            block_fmt.setHeadingLevel(0)
            block_fmt.setProperty(PROP_CITA, False)
            block_fmt.setAlignment(Qt.AlignmentFlag.AlignLeft)
            char_fmt.setFontPointSize(self.tamano_defecto)
            char_fmt.setFontWeight(QFont.Weight.Normal)
            char_fmt.setFontItalic(False)

        cur.beginEditBlock()
        try:
            cur.mergeBlockFormat(block_fmt)
            cur.mergeCharFormat(char_fmt)
        finally:
            cur.endEditBlock()
        self._on_posicion_cursor_cambiada()
        self.editor_texto.setFocus()

    def deshacer(self):
        self.editor_texto.undo()

    def rehacer(self):
        self.editor_texto.redo()

    def insertar_separador(self):
        cursor = self.editor_texto.textCursor()
        cursor.beginEditBlock()
        try:
            if cursor.block().text().strip():
                cursor.insertBlock()
            sep_fmt = QTextBlockFormat()
            sep_fmt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            sep_fmt.setProperty(PROP_SEPARADOR, True)
            sep_fmt.setTopMargin(14)
            sep_fmt.setBottomMargin(14)
            sep_fmt.setTextIndent(0)
            cursor.setBlockFormat(sep_fmt)

            sep_cf = QTextCharFormat()
            sep_cf.setFontLetterSpacingType(QFont.SpacingType.AbsoluteSpacing)
            sep_cf.setFontLetterSpacing(round(0.6 * self.tamano_defecto, 1))
            cursor.insertText("* * *", sep_cf)

            normal_fmt = QTextBlockFormat()
            normal_fmt.setAlignment(Qt.AlignmentFlag.AlignLeft)
            normal_fmt.setProperty(PROP_SEPARADOR, False)
            normal_fmt.setTopMargin(0)
            normal_fmt.setBottomMargin(0)
            normal_fmt.setTextIndent(self._sangria_libro_px())
            cursor.insertBlock(normal_fmt)
        finally:
            cursor.endEditBlock()
        self.editor_texto.setTextCursor(cursor)
        self.editor_texto.setFocus()

    def insertar_comillas_latinas(self):
        self.editor_texto.insertar_comillas_latinas()
        self.editor_texto.setFocus()

    def alternar_mayusculas_seleccion(self):
        cur = self.editor_texto.textCursor()
        if not cur.hasSelection():
            return
        texto = cur.selectedText()
        if texto.isupper():
            nuevo = texto.lower()
        elif texto.islower():
            nuevo = texto.title()
        else:
            nuevo = texto.upper()
        cur.insertText(nuevo)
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

    def _registrar_recurso_en_doc(self, doc: QTextDocument, rec_id: str, datos: bytes):
        if not datos:
            return
        img = QImage.fromData(datos)
        if not img.isNull():
            doc.addResource(
                QTextDocument.ResourceType.ImageResource,
                QUrl(f"tinta://recurso/{rec_id}"),
                img,
            )

    def registrar_recursos(self, recursos: list):
        for rec in recursos or []:
            rec_id = rec.get("id", "")
            datos = rec.get("datos", b"")
            if rec_id and datos:
                self._recursos_cache[rec_id] = (
                    rec.get("nombre", ""),
                    rec.get("mime", "image/png"),
                    datos,
                )
                self._registrar_recurso_en_doc(self.editor_texto.document(), rec_id, datos)

    def insertar_imagen_dialogo(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar Imagen",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.svg)"
        )
        if not ruta:
            return
        self.insertar_imagen_desde_ruta(ruta)

    def insertar_imagen_desde_ruta(self, ruta: str) -> str | None:
        try:
            datos = Path(ruta).read_bytes()
        except OSError as exc:
            QMessageBox.warning(self, "Error al cargar imagen", f"No se pudo leer la imagen:\n{exc}")
            return None

        img = QImage.fromData(datos)
        if img.isNull():
            QMessageBox.warning(self, "Error al cargar imagen", "El archivo seleccionado no es una imagen válida.")
            return None

        rec_id = uuid.uuid4().hex
        nombre = Path(ruta).name
        mime = QMimeDatabase().mimeTypeForFile(ruta).name() or "image/png"
        self._recursos_cache[rec_id] = (nombre, mime, datos)
        self._registrar_recurso_en_doc(self.editor_texto.document(), rec_id, datos)
        self.imagen_insertada.emit(rec_id, nombre, mime, datos)

        ancho_util = self.editor_texto.ancho_util_px()
        ancho_final = min(max(1, img.width()), ancho_util)
        alto_final = max(1, round(img.height() * (ancho_final / max(1, img.width()))))

        cursor = self.editor_texto.textCursor()
        cursor.beginEditBlock()
        try:
            if cursor.block().text().strip():
                cursor.insertBlock()
            bf = QTextBlockFormat()
            bf.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            cursor.setBlockFormat(bf)

            img_fmt = QTextImageFormat()
            img_fmt.setName(f"tinta://recurso/{rec_id}")
            img_fmt.setWidth(ancho_final)
            img_fmt.setHeight(alto_final)
            cursor.insertImage(img_fmt)

            normal_bf = QTextBlockFormat()
            normal_bf.setAlignment(Qt.AlignmentFlag.AlignLeft)
            cursor.insertBlock(normal_bf)
        finally:
            cursor.endEditBlock()
        self.editor_texto.setTextCursor(cursor)
        self.editor_texto.setFocus()
        return rec_id

    def obtener_contenido_de_documento(self, cap_id: str) -> str | None:
        doc = self._documentos_cache.get(cap_id)
        if doc is None:
            return None
        texto_plano = doc.toPlainText()
        html_actual = doc.toHtml()
        return html_actual if texto_plano.strip() or "<img" in html_actual or "<hr" in html_actual else ""

    def obtener_texto_plano_de_documento(self, cap_id: str, contenido_respaldo: str = "") -> str:
        doc = self._documentos_cache.get(cap_id)
        if doc is not None:
            return doc.toPlainText()
        if not contenido_respaldo:
            return ""
        if Qt.mightBeRichText(contenido_respaldo):
            tmp = QTextDocument()
            tmp.setHtml(contenido_respaldo)
            return tmp.toPlainText()
        return contenido_respaldo

    def _aplicar_contenido_a_doc(self, doc: QTextDocument, contenido: str):
        for rec_id, (_nombre, _mime, datos) in self._recursos_cache.items():
            self._registrar_recurso_en_doc(doc, rec_id, datos)
        doc.setUndoRedoEnabled(False)
        try:
            doc.setDefaultFont(QFont(self.fuente_defecto, self.tamano_defecto))
            if contenido and Qt.mightBeRichText(contenido):
                doc.setHtml(contenido)
            else:
                doc.setPlainText(contenido or "")
            self._aplicar_interlineado_a_doc(doc, self.interlineado_defecto, solo_sin_propio=True)
            self._aplicar_estilo_libro_a_doc(doc)
        finally:
            doc.setUndoRedoEnabled(True)
        doc.clearUndoRedoStacks()

    def limpiar_cache_documentos(self):
        self._documentos_cache.clear()
        self._recursos_cache.clear()
        self._capitulo_actual_id = None

    def cargar_capitulo(self, cap_id: str, titulo: str, contenido: str, recursos: list | None = None):
        from PySide6.QtCore import QSignalBlocker
        if recursos:
            for rec in recursos:
                rec_id = rec.get("id", "")
                datos = rec.get("datos", b"")
                if rec_id and datos:
                    self._recursos_cache[rec_id] = (
                        rec.get("nombre", ""),
                        rec.get("mime", "image/png"),
                        datos,
                    )
        self.lbl_titulo_capitulo.setText(titulo)
        self._capitulo_actual_id = cap_id

        bloqueo = QSignalBlocker(self.editor_texto)
        es_doc_nuevo = False
        try:
            doc = self._documentos_cache.get(cap_id)
            if doc is None:
                es_doc_nuevo = True
                doc = QTextDocument(self.editor_texto)
                self._aplicar_contenido_a_doc(doc, contenido)
                self._documentos_cache[cap_id] = doc
            else:
                for rec_id, (_nombre, _mime, datos) in self._recursos_cache.items():
                    self._registrar_recurso_en_doc(doc, rec_id, datos)
            self.editor_texto.setDocument(doc)
            self._highlighter.setDocument(doc)
            if es_doc_nuevo:
                doc.clearUndoRedoStacks()
        finally:
            del bloqueo

        self.deshacer_disponible.emit(doc.isUndoAvailable())
        self.rehacer_disponible.emit(doc.isRedoAvailable())

        self._on_posicion_cursor_cambiada()
        self.conteo_palabras_actualizado.emit(contar_palabras(self.editor_texto.toPlainText()))
        if self.search_overlay.isVisible():
            self._actualizar_busqueda()

    def establecer_contenido(self, contenido: str):
        from PySide6.QtCore import QSignalBlocker
        bloqueo = QSignalBlocker(self.editor_texto)
        try:
            doc = self.editor_texto.document()
            self._aplicar_contenido_a_doc(doc, contenido)
            self.editor_texto._aplicar_margenes()
            self.editor_texto._ajustar_altura()
        finally:
            del bloqueo
        self._on_posicion_cursor_cambiada()
        self.conteo_palabras_actualizado.emit(contar_palabras(self.editor_texto.toPlainText()))
        if self.search_overlay.isVisible():
            self._actualizar_busqueda()

    def establecer_titulo_capitulo(self, titulo: str) -> None:
        self.lbl_titulo_capitulo.setText(titulo)

    def pagina_cursor(self) -> int:
        return self.editor_texto._pagina_actual_previa

    def pagina_visible(self) -> int:
        sb = self.scroll_area.verticalScrollBar()
        y_top = sb.value() + max(0, self.scroll_area.viewport().height() // 4)
        y_editor = max(0, y_top - self.editor_texto.y())
        pag = int(y_editor // max(1, self.editor_texto.page_h)) + 1
        return max(1, min(self.total_paginas(), pag))

    def pagina_actual(self) -> int:
        return self.pagina_visible()

    def _on_scroll_cambiado(self, _valor: int) -> None:
        self.paginacion_cambiada.emit(self.pagina_visible(), self.total_paginas())

    def capitulo_actual_id(self) -> str | None:
        return self._capitulo_actual_id

    def coincidencias_busqueda(self) -> list:
        return self._coincidencias_busqueda

    def indice_busqueda(self) -> int:
        return self._indice_busqueda

    def recursos_cache(self) -> dict:
        return self._recursos_cache

    def total_paginas(self) -> int:
        return max(1, self.editor_texto.document().pageCount())

    def _al_ignorar_palabra(self, palabra: str) -> None:
        self._highlighter.ignorar_palabra(palabra)
        self.palabra_ignorada.emit(palabra)

    def _al_agregar_diccionario(self, palabra: str) -> None:
        self._highlighter.agregar_al_diccionario(palabra)
        self.palabra_diccionario.emit(palabra)

    def establecer_corrector_activo(self, activo: bool) -> None:
        self._highlighter.establecer_activo(activo)
        QSettings("Tinta Studio", "TintaStudio").setValue("editor/corrector_ortografico", activo)

    def establecer_listas_corrector(self, ignoradas: list[str], diccionario: list[str]) -> None:
        self._highlighter.corrector.establecer_ignoradas_proyecto(ignoradas)
        self._highlighter.corrector.establecer_diccionario_usuario(diccionario)
        if self._highlighter.activo():
            self._highlighter.rehighlight()

    def establecer_nombres_personajes(self, nombres: list[str]) -> None:
        self._highlighter.establecer_nombres_propios(nombres)

    def _al_cambiar_tema(self, paleta: dict) -> None:
        self.tema = paleta.get("id", self.tema)
        self._contenedor_scroll.actualizar_tema(QColor(paleta.get("bg", "#E7E1D6")).lightnessF() < 0.4)
        self.editor_texto.actualizar_tema(self.tema, paleta)
        self._highlighter.rehighlight()
        if self._coincidencias_busqueda:
            self._resaltar_coincidencias()
