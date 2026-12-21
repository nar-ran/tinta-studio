import re
import uuid
from pathlib import Path

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QTextEdit, QMenu,
    QWidget, QFileDialog, QMessageBox, QInputDialog,
    QGraphicsView, QGraphicsScene, QToolTip
)
from PySide6.QtCore import Signal, Qt, QSizeF, QUrl, QMimeDatabase, QTimer, QEvent, QRect, QRectF, QPointF
from PySide6.QtGui import (
    QFont, QFontInfo, QFontMetrics, QTextCharFormat, QTextBlockFormat, QTextFormat, QTextDocument,
    QPainter, QPainterPath, QColor, QPen, QKeySequence, QShortcut, QImage, QTextCursor,
    QTextImageFormat, QPalette, QTransform
)

from src.core.config import obtener_settings
from src.core.theme_manager import obtener_paleta, ThemeManager, fuente_libro_predeterminada
from src.core.texto import contar_palabras
from src.core.pagina import FORMATOS_BASE, MARGENES_BASE, mm_a_px
from src.core.spellcheck import CorrectorOrtograficoHighlighter
from src.ui.widgets.search_overlay import SearchOverlay

PROP_CITA = QTextFormat.Property.UserProperty + 1
PROP_SEPARADOR = QTextFormat.Property.UserProperty + 2
ANCHO_HOJA_CONTINUA = 680
ALTO_MIN_HOJA_CONTINUA = 1100
GAP_PAGINAS_PX = 24


def _fuente_titulo_capitulo(fuente: str = "") -> QFont:
    f = QFont(fuente or fuente_libro_predeterminada())
    f.setPixelSize(20)
    f.setWeight(QFont.Weight.Normal)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.2)
    return f


def _dibujar_sombra_pagina(painter: QPainter, rect: QRectF) -> None:
    """Dibuja una sombra sutil y difuminada suavemente alrededor de la página."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    pasos = (
        (14.0, 5.0, 2),
        (11.5, 4.2, 3),
        (9.5, 3.5, 4),
        (7.5, 2.8, 5),
        (6.0, 2.2, 6),
        (4.5, 1.8, 7),
        (3.2, 1.4, 8),
        (2.0, 1.0, 9),
        (1.0, 0.5, 10),
    )
    for expand, dy, alfa in pasos:
        r = rect.adjusted(-expand, -expand * 0.5 + dy, expand, expand * 0.75 + dy)
        painter.setBrush(QColor(0, 0, 0, alfa))
        radio = 4.0 + expand * 0.55
        painter.drawRoundedRect(r, radio, radio)
    painter.restore()


class _ContenedorLienzo(QWidget):
    """Contenedor centrado del lienzo con sombra suave alrededor de cada hoja."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hoja: QWidget | None = None
        self._editor: "PaginatedTextEdit | None" = None
        self._tema_oscuro = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAutoFillBackground(False)

    def set_hoja(self, hoja: QWidget, editor: "PaginatedTextEdit | None" = None) -> None:
        self._hoja = hoja
        self._editor = editor

    def actualizar_tema(self, es_oscuro: bool) -> None:
        self._tema_oscuro = es_oscuro
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._hoja is None or not self._hoja.isVisible():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._editor is not None and self._editor._modo_vista_pagina == "paginas":
            total = max(1, self._editor.document().pageCount())
            h_pag = self._editor._alto_pagina_px
            paso = h_pag + GAP_PAGINAS_PX
            x0 = float(self._hoja.x())
            y0 = float(self._hoja.y())
            for k in range(total):
                rect_pag = QRectF(x0, y0 + k * paso, float(ANCHO_HOJA_CONTINUA), float(h_pag))
                if event.rect().intersects(rect_pag.adjusted(-18, -18, 18, 18).toRect()):
                    _dibujar_sombra_pagina(painter, rect_pag)
        else:
            rect_h = QRectF(self._hoja.geometry())
            if event.rect().intersects(rect_h.adjusted(-18, -18, 18, 18).toRect()):
                _dibujar_sombra_pagina(painter, rect_h)
        painter.end()


class _LienzoGraphicsView(QGraphicsView):
    """Vista gráfica escalable para la hoja continua (zoom visual 100 % fiel sin alterar cortes de línea)."""

    def __init__(self, scene: QGraphicsScene, contenedor: _ContenedorLienzo, on_zoom_delta=None, parent=None):
        super().__init__(scene, parent)
        self._contenedor = contenedor
        self._on_zoom_delta = on_zoom_delta
        self.setObjectName("editor_scroll_area")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def widget(self) -> _ContenedorLienzo:
        return self._contenedor

    def ensureVisible(self, x, y, xmargin=20, ymargin=60):  # type: ignore[override]
        if isinstance(x, QRectF):
            super().ensureVisible(x, int(y), int(xmargin))
            return
        super().ensureVisible(QRectF(x - xmargin, y - ymargin, xmargin * 2, ymargin * 2), 0, 0)

    def drawBackground(self, painter: QPainter, rect: QRectF):
        pal = ThemeManager.instancia().paleta_actual()
        painter.fillRect(rect, QColor(pal.get("canvas", pal.get("bg", "#E7E1D6"))))

    def wheelEvent(self, event):
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and self._on_zoom_delta is not None:
            delta = 10 if event.angleDelta().y() > 0 else -10
            self._on_zoom_delta(delta)
            event.accept()
            return
        super().wheelEvent(event)


_RE_TABLA_RAIZ_QT = re.compile(
    r"<table\b[^>]*-qt-table-type\s*:\s*root[^>]*>\s*(?:<tbody[^>]*>\s*)?"
    r"<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*</tr>\s*(?:</tbody>\s*)?</table>",
    re.IGNORECASE | re.DOTALL,
)


def _limpiar_tabla_raiz_html(html: str) -> str:
    """Elimina la tabla raíz de márgenes de vista que Qt inserta al serializar rootFrame."""
    if not html or "-qt-table-type" not in html:
        return html
    return _RE_TABLA_RAIZ_QT.sub(r"\1", html)


def _serializar_doc_sin_margenes(doc: QTextDocument) -> str:
    """Serializa el documento a HTML con márgenes de rootFrame en 0 para no guardar márgenes de vista."""
    clon = doc.clone()
    clon.setDocumentMargin(0)
    fmt = clon.rootFrame().frameFormat()
    fmt.setTopMargin(0.0)
    fmt.setBottomMargin(0.0)
    fmt.setLeftMargin(0.0)
    fmt.setRightMargin(0.0)
    clon.rootFrame().setFrameFormat(fmt)
    if doc.property("_tinta_top_offset"):
        blk = clon.firstBlock()
        if blk.isValid():
            cur = QTextCursor(blk)
            bfmt = blk.blockFormat()
            bfmt.setTopMargin(0.0)
            cur.setBlockFormat(bfmt)
    html = _limpiar_tabla_raiz_html(clon.toHtml())
    df = doc.defaultFont()
    fam = df.family().strip()
    pt_f = df.pointSizeF() if df.pointSizeF() > 0 else float(df.pointSize())
    pt_int = int(round(pt_f)) if pt_f > 0 else 0
    if fam:
        html = re.sub(
            rf"\s*font-family\s*:\s*['\"]?{re.escape(fam)}['\"]?\s*;?",
            "",
            html,
            flags=re.IGNORECASE,
        )
    if pt_int > 0:
        html = re.sub(
            rf"\s*font-size\s*:\s*{pt_int}(?:\.0+)?pt\s*;?",
            "",
            html,
            flags=re.IGNORECASE,
        )
    return re.sub(r'\s+style="\s*"', "", html)


def limpiar_html_capitulo_para_guardar(doc: QTextDocument) -> str:
    return _serializar_doc_sin_margenes(doc)


class PaginatedTextEdit(QTextEdit):
    paginacion_actualizada = Signal(int, int)
    palabra_ignorada = Signal(str)
    palabra_diccionario = Signal(str)
    regla_gramatica_desactivada = Signal(str)
    revisar_seleccion_gramatica_solicitada = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.paleta = ThemeManager.instancia().paleta_actual()
        self._highlighter_ref = None
        self.page_w = 536
        self.page_h = 962
        self._alto_pagina_px = 962
        self._titulo_capitulo = ""
        self.min_alto_editor = 920
        self.margenes_px = (0, 0, 0, 0)
        self._paginas_previas = 1
        self._pagina_actual_previa = 1
        self._ajustando_tamano = False
        self._pegar_sin_formato = False
        self._on_altura_cambiada = None
        self._marcadores_pagina: list[tuple[int, int]] = []
        self._modo_vista_pagina: str = str(
            obtener_settings().value("editor/modo_vista_pagina", "paginas") or "paginas"
        )
        self.comillas_automaticas = obtener_settings().value(
            "editor/comillas_automaticas", True, type=bool
        )
        self._fuente_proyecto = fuente_libro_predeterminada()
        self._tamano_proyecto = 13
        self._marcas_gramatica: list[dict] = []
        self._indice_marca_gramatica: int = -1
        self._selecciones_busqueda: list[QTextEdit.ExtraSelection] = []

        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QTextEdit.LineWrapMode.FixedPixelWidth)
        self.setCursorWidth(2)
        self._aplicar_color_cursor()

        self.document().contentsChanged.connect(self._ajustar_altura)
        self.cursorPositionChanged.connect(self._emitir_paginacion)
        self.textChanged.connect(self._podar_marcas_gramatica_editadas)
        self.configurar_pagina(self.page_w, self.page_h, self.margenes_px)

    def _aplicar_color_cursor(self):
        ink = self.paleta.get("paper_ink", self.paleta.get("ink", "#221E1A"))
        paper = self.paleta.get("paper", "#FDFBF7")
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Text, QColor(ink))
        pal.setColor(QPalette.ColorRole.Base, QColor(paper))
        self.setPalette(pal)
        es_infinito = (self._modo_vista_pagina == "infinito")
        self.viewport().setAutoFillBackground(es_infinito)
        self.viewport().setPalette(pal)

    def actualizar_tema(self, tema: str, paleta: dict | None = None):
        self.paleta = dict(paleta) if paleta else ThemeManager.instancia().paleta_actual()
        self._aplicar_color_cursor()
        self.viewport().update()

    def _aplicar_margenes(self):
        sup, inf, izq, der = self.margenes_px
        if self._modo_vista_pagina == "paginas" and self._titulo_capitulo:
            sup = max(float(sup), 40.0 + float(self._altura_titulo_paginas()) + 34.0)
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

    def _altura_titulo_paginas(self) -> int:
        if not self._titulo_capitulo:
            return 0
        fm = QFontMetrics(_fuente_titulo_capitulo(self._fuente_proyecto))
        rect = fm.boundingRect(
            QRect(0, 0, int(ANCHO_HOJA_CONTINUA - 144), 2000),
            Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter,
            self._titulo_capitulo,
        )
        return max(26, rect.height())

    def _aplicar_desplazamiento_titulo(self) -> None:
        self._aplicar_margenes()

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
        self.comillas_automaticas = obtener_settings().value(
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

    def establecer_selecciones_busqueda(self, selecciones: list[QTextEdit.ExtraSelection]) -> None:
        self._selecciones_busqueda = list(selecciones)
        self._actualizar_extra_selections()

    def establecer_marcas_gramatica(
        self,
        matches: list[dict],
        base_utf16: int = 0,
        texto_revisado: str | None = None,
        doc: QTextDocument | None = None,
    ) -> None:
        self._marcas_gramatica = self.construir_marcas_gramatica(
            matches,
            doc=doc or self.document(),
            base_utf16=base_utf16,
            texto_revisado=texto_revisado,
        )
        self._actualizar_extra_selections()

    @staticmethod
    def construir_marcas_gramatica(
        matches: list[dict],
        doc: QTextDocument,
        base_utf16: int = 0,
        texto_revisado: str | None = None,
    ) -> list[dict]:
        max_pos = max(0, doc.characterCount() - 1)
        txt_ref = texto_revisado if texto_revisado is not None else doc.toPlainText()
        nuevas: list[dict] = []
        for m in matches:
            if "start" in m and "end" in m:
                s_py = max(0, min(len(txt_ref), int(m["start"])))
                e_py = max(s_py, min(len(txt_ref), int(m["end"])))
                ini_u16 = base_utf16 + (len(txt_ref[:s_py].encode("utf-16-le")) // 2)
                fin_u16 = base_utf16 + (len(txt_ref[:e_py].encode("utf-16-le")) // 2)
            else:
                ini_u16 = base_utf16 + int(m.get("offset", 0))
                fin_u16 = ini_u16 + max(1, int(m.get("length", 1)))
            ini = max(0, min(max_pos, ini_u16))
            fin = max(ini, min(max_pos, fin_u16))
            if fin <= ini:
                continue
            cur = QTextCursor(doc)
            cur.setPosition(ini, QTextCursor.MoveMode.MoveAnchor)
            cur.setPosition(fin, QTextCursor.MoveMode.KeepAnchor)
            orig = cur.selectedText()
            if not orig:
                continue
            nuevas.append({
                "cursor": cur,
                "orig_text": orig,
                "message": str(m.get("message") or ""),
                "replacements": [str(r) for r in (m.get("replacements") or [])[:5]],
                "rule_id": str(m.get("rule_id") or ""),
            })
        return nuevas

    def limpiar_marcas_gramatica(self) -> None:
        if not self._marcas_gramatica:
            return
        self._marcas_gramatica = []
        self._actualizar_extra_selections()

    def _podar_marcas_gramatica_editadas(self) -> None:
        if not self._marcas_gramatica:
            return
        doc = self.document()
        restantes = [
            m for m in self._marcas_gramatica
            if m["cursor"].document() is doc
            and m["cursor"].hasSelection()
            and m["cursor"].selectedText() == m["orig_text"]
        ]
        if len(restantes) != len(self._marcas_gramatica):
            self._marcas_gramatica = restantes
            self._actualizar_extra_selections()

    def _actualizar_extra_selections(self) -> None:
        doc = self.document()
        self._marcas_gramatica = [m for m in self._marcas_gramatica if m["cursor"].document() is doc]
        selecciones = list(self._selecciones_busqueda)
        color_azul = QColor(self.paleta.get("blue", "#2B5B84"))
        for m in self._marcas_gramatica:
            extra = QTextEdit.ExtraSelection()
            extra.cursor = m["cursor"]
            fmt = QTextCharFormat()
            fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
            fmt.setUnderlineColor(color_azul)
            extra.format = fmt
            selecciones.append(extra)
        self.setExtraSelections(selecciones)

    def _marca_gramatica_en_pos(self, pos) -> dict | None:
        if not self._marcas_gramatica:
            return None
        doc = self.document()
        self._marcas_gramatica = [m for m in self._marcas_gramatica if m["cursor"].document() is doc]
        pos_doc = self.cursorForPosition(pos).position()
        for m in self._marcas_gramatica:
            c = m["cursor"]
            if c.selectionStart() <= pos_doc <= c.selectionEnd():
                return m
        return None

    def _aplicar_reemplazo_gramatica(self, marca: dict, reemplazo: str) -> None:
        cur = QTextCursor(marca["cursor"])
        if cur.document() is not self.document() or cur.selectedText() != marca.get("orig_text", ""):
            self._ignorar_marca_gramatica(marca)
            return
        cur.insertText(reemplazo)
        self._ignorar_marca_gramatica(marca)

    def _ignorar_marca_gramatica(self, marca: dict) -> None:
        self._marcas_gramatica = [m for m in self._marcas_gramatica if m is not marca]
        self._actualizar_extra_selections()

    def _desactivar_regla_gramatica(self, rule_id: str) -> None:
        self._marcas_gramatica = [m for m in self._marcas_gramatica if m.get("rule_id") != rule_id]
        self._actualizar_extra_selections()
        self.regla_gramatica_desactivada.emit(rule_id)

    def event(self, ev):
        if ev.type() == QEvent.Type.ToolTip:
            marca = self._marca_gramatica_en_pos(ev.pos())
            if marca and marca.get("message"):
                QToolTip.showText(ev.globalPos(), marca["message"], self)
                return True
        return super().event(ev)

    def construir_menu_contextual(self, pos) -> QMenu:
        menu = self.createStandardContextMenu(pos)
        cur = self.cursorForPosition(pos)

        marca = self._marca_gramatica_en_pos(pos)
        if marca is not None:
            acciones_gm = []
            msg_full = (marca.get("message") or "Sugerencia gramatical").strip()
            msg_corto = (msg_full[:57] + "…") if len(msg_full) > 60 else msg_full
            act_tit_g = menu.addAction(msg_corto)
            f_tit_g = act_tit_g.font()
            f_tit_g.setBold(True)
            act_tit_g.setFont(f_tit_g)
            act_tit_g.setEnabled(False)
            acciones_gm.append(act_tit_g)

            reemplazos = marca.get("replacements") or []
            if reemplazos:
                for sug in reemplazos[:5]:
                    act_g = menu.addAction(sug)
                    act_g.triggered.connect(
                        lambda _=False, mk=marca, txt=sug: self._aplicar_reemplazo_gramatica(mk, txt)
                    )
                    acciones_gm.append(act_g)
            else:
                act_vacio = menu.addAction("(Sin sugerencias)")
                act_vacio.setEnabled(False)
                acciones_gm.append(act_vacio)

            sep_gm_mid = menu.addSeparator()
            acciones_gm.append(sep_gm_mid)

            act_ign_g = menu.addAction("Ignorar")
            act_ign_g.triggered.connect(lambda _=False, mk=marca: self._ignorar_marca_gramatica(mk))
            acciones_gm.append(act_ign_g)
            rid = marca.get("rule_id") or ""
            if rid:
                act_reg = menu.addAction("No volver a mostrar esta regla en este libro")
                act_reg.triggered.connect(lambda _=False, r=rid: self._desactivar_regla_gramatica(r))
                acciones_gm.append(act_reg)
            primera_gm = menu.actions()[0] if menu.actions() else None
            if primera_gm is not None:
                for a in acciones_gm:
                    menu.removeAction(a)
                for a in acciones_gm:
                    menu.insertAction(primera_gm, a)
                menu.insertSeparator(primera_gm)

        if (
            self.textCursor().hasSelection()
            and obtener_settings().value("herramientas/lt_activo", False, type=bool)
        ):
            act_rev_sel = menu.addAction("Revisar gramática de la selección (F7)")
            act_rev_sel.triggered.connect(self.revisar_seleccion_gramatica_solicitada.emit)
            primera_sel = menu.actions()[0] if menu.actions() else None
            if primera_sel is not None and primera_sel is not act_rev_sel:
                menu.removeAction(act_rev_sel)
                menu.insertAction(primera_sel, act_rev_sel)
                menu.insertSeparator(primera_sel)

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

    def configurar_pagina(
        self,
        ancho: int,
        alto: int,
        margenes_px: tuple,
        min_alto: int | None = None,
        alto_pagina_px: int | None = None,
    ):
        if alto_pagina_px is not None:
            self._alto_pagina_px = max(320, int(alto_pagina_px))
        if self._modo_vista_pagina == "paginas":
            self.page_w = ANCHO_HOJA_CONTINUA
            self.page_h = self._alto_pagina_px + GAP_PAGINAS_PX
            self.margenes_px = (64, 48 + GAP_PAGINAS_PX, 72, 72)
        else:
            self.page_w = ancho
            self.page_h = alto
            self.margenes_px = margenes_px
        if min_alto is not None:
            self.min_alto_editor = max(200, int(min_alto))

        self.setLineWrapColumnOrWidth(self.page_w)
        self._aplicar_margenes()
        self.document().setPageSize(QSizeF(self.page_w, self.page_h))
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
            self._aplicar_margenes()
            if self.document().pageSize() != QSizeF(self.page_w, self.page_h):
                self.document().setPageSize(QSizeF(self.page_w, self.page_h))
            if self._modo_vista_pagina == "paginas":
                total_pags = max(1, self.document().pageCount())
                alto_total = total_pags * self._alto_pagina_px + max(0, total_pags - 1) * GAP_PAGINAS_PX
            else:
                alto_doc = round(self.document().size().height()) + 24
                alto_total = max(self.min_alto_editor, alto_doc)
            if self.width() != self.page_w or self.height() != alto_total:
                self.setFixedSize(self.page_w, alto_total)
                hoja = self.parentWidget()
                if hoja is not None:
                    if hoja.layout() is not None:
                        hoja.layout().activate()
                    hoja.updateGeometry()
                    hoja.adjustSize()
                if self._on_altura_cambiada is not None:
                    self._on_altura_cambiada()
            self._emitir_paginacion()
            self.viewport().update()
            if self.parentWidget() is not None and self.parentWidget().parentWidget() is not None:
                self.parentWidget().parentWidget().update()
        finally:
            self._ajustando_tamano = False

    def establecer_titulo_capitulo(self, titulo: str) -> None:
        self._titulo_capitulo = str(titulo or "")
        self._aplicar_desplazamiento_titulo()
        self.viewport().update()

    def establecer_marcadores_pagina(self, marcadores: list[tuple[int, int]]) -> None:
        self._marcadores_pagina = list(marcadores or [])
        self.viewport().update()

    def establecer_modo_vista_pagina(self, modo: str) -> None:
        self._modo_vista_pagina = "infinito" if str(modo or "").lower() == "infinito" else "paginas"
        self._aplicar_color_cursor()
        self._aplicar_desplazamiento_titulo()
        self.viewport().update()

    def _emitir_paginacion(self):
        total = max(1, self.document().pageCount())
        rect_cursor = self.cursorRect()
        pag_actual = max(1, min(total, int(rect_cursor.top() // max(1, self.page_h)) + 1))
        if total != self._paginas_previas or pag_actual != self._pagina_actual_previa:
            self._paginas_previas = total
            self._pagina_actual_previa = pag_actual
            self.paginacion_actualizada.emit(pag_actual, total)

    def paintEvent(self, event):
        if self._modo_vista_pagina == "paginas":
            vp_painter = QPainter(self.viewport())
            vp_painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            canvas_col = QColor(self.paleta.get("canvas", self.paleta.get("bg", "#E7E1D6")))
            paper_col = QColor(self.paleta.get("paper", "#FDFBF7"))
            ink_col = QColor(self.paleta.get("paper_ink", self.paleta.get("ink", "#2C2825")))
            line_col = QColor(self.paleta.get("line", "#D3CBBD"))
            dim_col = QColor(self.paleta.get("dim", "#A1978A"))

            vp_painter.fillRect(event.rect(), canvas_col)

            total_pags = max(1, self.document().pageCount())
            h_pag = self._alto_pagina_px
            paso = h_pag + GAP_PAGINAS_PX
            f_tit = _fuente_titulo_capitulo(self._fuente_proyecto)
            f_num = QFont("Segoe UI")
            f_num.setPixelSize(10)

            for k in range(total_pags):
                y_pag = k * paso
                rect_pag = QRectF(0.0, float(y_pag), float(ANCHO_HOJA_CONTINUA), float(h_pag))
                if not event.rect().intersects(rect_pag.adjusted(-4, -4, 4, 4).toRect()):
                    continue
                path = QPainterPath()
                path.addRoundedRect(rect_pag, 4.0, 4.0)
                vp_painter.fillPath(path, paper_col)
                vp_painter.setPen(QPen(line_col, 1.0))
                vp_painter.drawPath(path)

                if k == 0 and self._titulo_capitulo:
                    h_tit = float(self._altura_titulo_paginas())
                    vp_painter.save()
                    vp_painter.setPen(ink_col)
                    vp_painter.setFont(f_tit)
                    vp_painter.drawText(
                        QRectF(72.0, 40.0, float(ANCHO_HOJA_CONTINUA - 144), h_tit),
                        Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                        self._titulo_capitulo,
                    )
                    vp_painter.restore()

                vp_painter.save()
                vp_painter.setPen(dim_col)
                vp_painter.setFont(f_num)
                vp_painter.drawText(
                    QRectF(0.0, float(y_pag + h_pag - 32), float(ANCHO_HOJA_CONTINUA), 16.0),
                    Qt.AlignmentFlag.AlignCenter,
                    f"— {k + 1} —",
                )
                vp_painter.restore()
            vp_painter.end()

        super().paintEvent(event)
        if self.document().isEmpty():
            r_cur = self.cursorRect()
            p_ph = QPainter(self.viewport())
            f_ph = QFont(self._fuente_proyecto, self._tamano_proyecto)
            f_ph.setItalic(True)
            p_ph.setFont(f_ph)
            dim_c = QColor(self.paleta.get("dim", "#A1978A"))
            paper_c = QColor(self.paleta.get("paper", "#FDFBF7"))
            ph_c = QColor(
                round(dim_c.red() * 0.7 + paper_c.red() * 0.3),
                round(dim_c.green() * 0.7 + paper_c.green() * 0.3),
                round(dim_c.blue() * 0.7 + paper_c.blue() * 0.3),
            )
            p_ph.setPen(ph_c)
            x_ph = max(72 if self._modo_vista_pagina == "paginas" else 0, r_cur.left())
            y_ph = r_cur.top()
            p_ph.drawText(
                QRectF(float(x_ph), float(y_ph), float(max(200, self.page_w - x_ph - 24)), float(max(24, r_cur.height() + 8))),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Comienza a escribir aquí tu historia...",
            )
            p_ph.end()

        if self.document().isEmpty():
            r_cur = self.cursorRect()
            p_ph = QPainter(self.viewport())
            f_ph = QFont(self._fuente_proyecto, self._tamano_proyecto)
            f_ph.setItalic(True)
            p_ph.setFont(f_ph)
            dim_c = QColor(self.paleta.get("dim", "#A1978A"))
            paper_c = QColor(self.paleta.get("paper", "#FDFBF7"))
            ph_c = QColor(
                round(dim_c.red() * 0.7 + paper_c.red() * 0.3),
                round(dim_c.green() * 0.7 + paper_c.green() * 0.3),
                round(dim_c.blue() * 0.7 + paper_c.blue() * 0.3),
            )
            p_ph.setPen(ph_c)
            x_ph = max(72 if self._modo_vista_pagina == "paginas" else 0, r_cur.left())
            y_ph = r_cur.top()
            p_ph.drawText(
                QRectF(float(x_ph), float(y_ph), float(max(200, self.page_w - x_ph - 24)), float(max(24, r_cur.height() + 8))),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Comienza a escribir aquí tu historia...",
            )
            p_ph.end()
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

        if self._marcas_gramatica:
            doc_g = self.document()
            color_azul = QColor(self.paleta.get("blue", "#2B5B84"))
            pen_azul = QPen(color_azul, 2.0)
            p_gm = QPainter(self.viewport())
            p_gm.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p_gm.setPen(pen_azul)
            for m in self._marcas_gramatica:
                c = m["cursor"]
                if c.document() is not doc_g or not c.hasSelection():
                    continue
                c_ini = QTextCursor(doc_g)
                c_ini.setPosition(c.selectionStart())
                c_fin = QTextCursor(doc_g)
                c_fin.setPosition(c.selectionEnd())
                r_ini = self.cursorRect(c_ini)
                r_fin = self.cursorRect(c_fin)
                if r_ini.top() != r_fin.top():
                    continue
                y_base = float(r_ini.bottom())
                x0 = float(r_ini.left())
                x1 = float(max(x0 + 4.0, r_fin.left()))
                if y_base < 0 or y_base > self.height():
                    continue
                path_onda = QPainterPath()
                path_onda.moveTo(x0, y_base)
                paso = 4.0
                x_cur = x0
                arriba = True
                while x_cur < x1:
                    x_sig = min(x1, x_cur + paso)
                    y_sig = y_base - (2.0 if arriba else 0.0)
                    path_onda.lineTo(x_sig, y_sig)
                    x_cur = x_sig
                    arriba = not arriba
                p_gm.drawPath(path_onda)
            p_gm.end()

        if painter is not None:
            painter.end()


class EditorCanvas(QFrame):
    texto_editado = Signal()
    conteo_palabras_actualizado = Signal(str, int)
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
    regla_gramatica_desactivada = Signal(str)
    revisar_seleccion_gramatica_solicitada = Signal()
    revisar_seleccion_gramatica_solicitada = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.fuente_defecto = fuente_libro_predeterminada()
        self.tamano_defecto = 13
        self.interlineado_defecto = 1.5
        settings = obtener_settings()
        self._zoom_auto = settings.value("editor/zoom_auto", False, type=bool)
        zoom_guardado = max(50, min(200, settings.value("editor/zoom_pct", 100, type=int)))
        self._zoom_elegido_pct = zoom_guardado
        self._zoom_auto_por_estrechez = False
        self._zoom_factor = zoom_guardado / 100.0
        self._documentos_cache: dict[str, QTextDocument] = {}
        self._recursos_cache: dict[str, tuple[str, str, bytes]] = {}
        self._marcas_gramatica_por_cap: dict[str, list[dict]] = {}
        self._capitulo_actual_id: str | None = None
        self._export_pag_cache_key = None
        self._export_doc_cache: QTextDocument | None = None
        self._export_h_util_px: float = 960.0
        self._export_total_pags: int = 1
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

        # Qt QGraphicsProxyWidget exige parent=None para embeber en QGraphicsScene
        self._contenedor_scroll = _ContenedorLienzo()
        self._contenedor_scroll.setObjectName("editor_contenedor_scroll")
        self._contenedor_scroll.actualizar_tema(QColor(obtener_paleta(self.tema)["bg"]).lightnessF() < 0.4)
        scroll_layout = QVBoxLayout(self._contenedor_scroll)
        scroll_layout.setContentsMargins(24, 32, 24, 32)
        scroll_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

        self.hoja_papel = QFrame()
        self.hoja_papel.setObjectName("hoja_papel")
        self.hoja_papel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.hoja_papel.setFixedWidth(ANCHO_HOJA_CONTINUA)

        self.hoja_layout = QVBoxLayout(self.hoja_papel)
        self.hoja_layout.setContentsMargins(72, 64, 72, 48)
        self.hoja_layout.setSpacing(34)

        self.lbl_titulo_capitulo = QLabel("Capítulo I: El Comienzo")
        self.lbl_titulo_capitulo.setObjectName("editor_titulo_capitulo")
        self.lbl_titulo_capitulo.setFont(_fuente_titulo_capitulo())
        self.lbl_titulo_capitulo.setWordWrap(True)
        self.lbl_titulo_capitulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hoja_layout.addWidget(self.lbl_titulo_capitulo)

        self.editor_texto = PaginatedTextEdit(tema=self.tema)
        self.editor_texto._on_altura_cambiada = self._sincronizar_tamano_escena
        self.editor_texto.establecer_titulo_capitulo(self.lbl_titulo_capitulo.text())
        self._contenedor_scroll.set_hoja(self.hoja_papel, self.editor_texto)
        self.editor_texto.setObjectName("editor_texto")
        self.editor_texto.setAcceptRichText(True)
        self.editor_texto.setFont(QFont(self.fuente_defecto, self.tamano_defecto))
        self.editor_texto.document().setDefaultFont(QFont(self.fuente_defecto, self.tamano_defecto))
        from src.core.config import CORRECTOR_ACTIVO_DEFECTO

        self._highlighter = CorrectorOrtograficoHighlighter(
            self.editor_texto.document(),
            activo=settings.value("editor/corrector_ortografico", CORRECTOR_ACTIVO_DEFECTO, type=bool),
            parent=self.editor_texto,
        )
        self._highlighter.actualizar_color_papel(ThemeManager.instancia().paleta_actual().get("paper", "#FDFBF7"))
        self.editor_texto._highlighter_ref = self._highlighter
        self.editor_texto.palabra_ignorada.connect(self._al_ignorar_palabra)
        self.editor_texto.palabra_diccionario.connect(self._al_agregar_diccionario)
        self.editor_texto.regla_gramatica_desactivada.connect(self.regla_gramatica_desactivada.emit)
        self.editor_texto.revisar_seleccion_gramatica_solicitada.connect(
            self.revisar_seleccion_gramatica_solicitada.emit
        )
        self.editor_texto.textChanged.connect(self._on_texto_cambiado)
        self.editor_texto.cursorPositionChanged.connect(self._on_posicion_cursor_cambiada)
        self.editor_texto.paginacion_actualizada.connect(lambda _a, _t: self._emitir_paginacion_export())
        self.editor_texto.undoAvailable.connect(self.deshacer_disponible.emit)
        self.editor_texto.redoAvailable.connect(self.rehacer_disponible.emit)
        self.hoja_layout.addWidget(self.editor_texto)

        scroll_layout.addWidget(self.hoja_papel)

        self._scene_lienzo = QGraphicsScene(self)
        self._proxy_lienzo = self._scene_lienzo.addWidget(self._contenedor_scroll)
        self.scroll_area = _LienzoGraphicsView(
            self._scene_lienzo,
            self._contenedor_scroll,
            on_zoom_delta=lambda d: self.establecer_zoom(self.zoom_porcentaje() + d),
        )
        self.scroll_area.verticalScrollBar().valueChanged.connect(lambda _v: self._emitir_paginacion_export())
        layout_principal.addWidget(self.scroll_area)
        self._aplicar_estilo_lienzo()
        self._actualizar_modo_vista_widgets()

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
        if self._zoom_auto and not self._zoom_auto_por_estrechez:
            self.ajustar_al_ancho(guardar=False)
        else:
            self._ajustar_zoom_si_estrecho()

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
        self.editor_texto.establecer_selecciones_busqueda(selecciones)

    def establecer_marcas_gramatica(
        self,
        matches: list[dict],
        base_utf16: int = 0,
        texto_revisado: str | None = None,
    ) -> None:
        self.editor_texto.establecer_marcas_gramatica(
            matches,
            base_utf16=base_utf16,
            texto_revisado=texto_revisado,
        )
        if self._capitulo_actual_id:
            self._marcas_gramatica_por_cap[self._capitulo_actual_id] = list(
                self.editor_texto._marcas_gramatica
            )

    def establecer_marcas_gramatica_en_capitulo(
        self,
        cap_id: str,
        matches: list[dict],
        base_utf16: int = 0,
        texto_revisado: str | None = None,
    ) -> int:
        if not cap_id or cap_id == self._capitulo_actual_id:
            self.establecer_marcas_gramatica(
                matches,
                base_utf16=base_utf16,
                texto_revisado=texto_revisado,
            )
            return len(self.editor_texto._marcas_gramatica)
        doc = self._documentos_cache.get(cap_id)
        if doc is None:
            return 0
        marcas = PaginatedTextEdit.construir_marcas_gramatica(
            matches,
            doc=doc,
            base_utf16=base_utf16,
            texto_revisado=texto_revisado,
        )
        self._marcas_gramatica_por_cap[cap_id] = marcas
        return len(marcas)

    def limpiar_marcas_gramatica(self) -> None:
        self._marcas_gramatica_por_cap.clear()
        self.editor_texto.limpiar_marcas_gramatica()

    def navegar_aviso_gramatica(self, delta: int = 1, solo_si_fuera_de_vista: bool = False) -> bool:
        doc = self.editor_texto.document()
        marcas = [
            m for m in self.editor_texto._marcas_gramatica
            if m["cursor"].document() is doc and m["cursor"].hasSelection()
        ]
        if not marcas:
            return False
        if delta == 0:
            idx = 0
        else:
            actual = self.editor_texto._indice_marca_gramatica
            if actual < 0 or actual >= len(marcas):
                idx = 0 if delta > 0 else len(marcas) - 1
            else:
                idx = (actual + delta) % len(marcas)
        self.editor_texto._indice_marca_gramatica = idx
        cur = QTextCursor(marcas[idx]["cursor"])

        if solo_si_fuera_de_vista and hasattr(self, "scroll_area"):
            sb = self.scroll_area.verticalScrollBar()
            r_cur = self.editor_texto.cursorRect(cur)
            y_hoja = self.editor_texto.mapTo(self.hoja_papel, r_cur.topLeft()).y() if hasattr(self, "hoja_papel") else r_cur.top()
            if sb.value() <= y_hoja <= sb.value() + self.scroll_area.viewport().height() - 40:
                return True

        self.editor_texto.setTextCursor(cur)
        self.editor_texto.ensureCursorVisible()
        if hasattr(self, "scroll_area"):
            r_cur = self.editor_texto.cursorRect(cur)
            y_en_scroll = self.editor_texto.mapTo(self.scroll_area.widget(), r_cur.center()).y()
            sb = self.scroll_area.verticalScrollBar()
            sb.setValue(max(0, y_en_scroll - self.scroll_area.viewport().height() // 3))
        return True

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

    def _sincronizar_tamano_escena(self) -> None:
        if hasattr(self, "hoja_papel") and hasattr(self, "_contenedor_scroll") and hasattr(self, "_scene_lienzo"):
            if self.hoja_papel.isVisible():
                if self.hoja_papel.layout() is not None:
                    self.hoja_papel.layout().activate()
                self.hoja_papel.updateGeometry()
                self.hoja_papel.adjustSize()
            if self._contenedor_scroll.layout() is not None:
                self._contenedor_scroll.layout().activate()
            self._contenedor_scroll.adjustSize()
            w = max(ANCHO_HOJA_CONTINUA + 48, self._contenedor_scroll.width())
            h = max(ALTO_MIN_HOJA_CONTINUA + 64, self._contenedor_scroll.height())
            self._scene_lienzo.setSceneRect(0, 0, w, h)

    def _actualizar_modo_vista_widgets(self) -> None:
        es_pag = (self.modo_vista_pagina() == "paginas")
        if hasattr(self, "hoja_papel"):
            self.hoja_papel.setVisible(True)
        if hasattr(self, "hoja_layout"):
            if es_pag:
                self.hoja_layout.setContentsMargins(0, 0, 0, 0)
                self.hoja_layout.setSpacing(0)
            else:
                self.hoja_layout.setContentsMargins(72, 64, 72, 48)
                self.hoja_layout.setSpacing(34)
        if hasattr(self, "lbl_titulo_capitulo"):
            self.lbl_titulo_capitulo.setVisible(not es_pag)
        if hasattr(self, "config_pagina"):
            self.configurar_pagina(self.config_pagina)
        self._aplicar_estilo_lienzo()
        self._sincronizar_tamano_escena()

    def establecer_zoom(self, zoom_pct: int, auto: bool = False, guardar: bool = True) -> None:
        zoom_pct = max(50, min(200, int(zoom_pct)))
        self._zoom_auto = auto
        if not auto:
            self._zoom_elegido_pct = zoom_pct
            self._zoom_auto_por_estrechez = False
        self._zoom_factor = zoom_pct / 100.0
        if guardar:
            settings = obtener_settings()
            settings.setValue("editor/zoom_pct", zoom_pct)
            settings.setValue("editor/zoom_auto", auto)
        self.scroll_area.setTransform(QTransform.fromScale(self._zoom_factor, self._zoom_factor))
        self._sincronizar_tamano_escena()
        self.zoom_cambiado.emit(zoom_pct)

    def _ajustar_zoom_si_estrecho(self) -> None:
        vp_w = self.width()
        if vp_w <= 0:
            return
        umbral = ANCHO_HOJA_CONTINUA + 48
        if vp_w < umbral:
            pct_fit = max(50, min(150, int(((vp_w - 48) / ANCHO_HOJA_CONTINUA) * 100)))
            if pct_fit < self._zoom_elegido_pct:
                self._zoom_auto_por_estrechez = True
                if self.zoom_porcentaje() != pct_fit:
                    self.establecer_zoom(pct_fit, auto=True, guardar=False)
                return
        if self._zoom_auto_por_estrechez and vp_w >= umbral:
            self._zoom_auto_por_estrechez = False
            if self.zoom_porcentaje() != self._zoom_elegido_pct:
                self.establecer_zoom(self._zoom_elegido_pct, auto=False, guardar=False)

    def ajustar_al_ancho(self, guardar: bool = True) -> None:
        # 48 px de aire a cada lado (96 px en total)
        ancho_disp = max(200, self.scroll_area.viewport().width() - 96)
        pct = max(50, min(150, int((ancho_disp / ANCHO_HOJA_CONTINUA) * 100)))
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

        # La hoja se maqueta siempre al 100 % (680 px) y el zoom escala visualmente la vista (R5-01, R5-02)
        w_hoja = ANCHO_HOJA_CONTINUA
        pad_x = 72
        pad_top = 64
        pad_bot = 48
        sep_tit = 34

        self.hoja_papel.setFixedWidth(w_hoja)
        es_pag = (self.modo_vista_pagina() == "paginas")
        if es_pag:
            self.hoja_layout.setContentsMargins(0, 0, 0, 0)
            self.hoja_layout.setSpacing(0)
        else:
            self.hoja_layout.setContentsMargins(pad_x, pad_top, pad_x, pad_bot)
            self.hoja_layout.setSpacing(sep_tit)

        w_editor = w_hoja - 2 * pad_x
        alto_export_mm = ancho_mm if orientacion == "horizontal" else alto_mm
        ancho_real_mm = alto_mm if orientacion == "horizontal" else ancho_mm
        h_pagina_px = max(360, round(ANCHO_HOJA_CONTINUA * alto_export_mm / max(40, ancho_real_mm)))
        self._alto_pagina_actual = h_pagina_px
        h_util_mm = max(80, alto_export_mm - m_sup - m_inf)
        h_export_px = max(200, mm_a_px(h_util_mm, zoom=1.0))
        min_alto_editor = max(280, ALTO_MIN_HOJA_CONTINUA - pad_top - pad_bot - sep_tit - 40)
        self.editor_texto.configurar_pagina(
            w_editor,
            h_export_px,
            (0, 0, 0, 0),
            min_alto=min_alto_editor,
            alto_pagina_px=h_pagina_px,
        )
        self.scroll_area.setTransform(QTransform.fromScale(self._zoom_factor, self._zoom_factor))
        self._export_pag_cache_key = None
        self._sincronizar_tamano_escena()
        self._emitir_paginacion_export()

    def _on_texto_cambiado(self):
        doc = self.editor_texto.document()
        if not doc.isModified():
            return
        self.texto_editado.emit()
        self._timer_conteo.start()
        self.deshacer_disponible.emit(doc.isUndoAvailable())
        self.rehacer_disponible.emit(doc.isRedoAvailable())

    def _emitir_conteo_palabras(self):
        texto = self.editor_texto.toPlainText()
        palabras = contar_palabras(texto)
        self.conteo_palabras_actualizado.emit(self._capitulo_actual_id or "", palabras)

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
        pos_en_scroll = self.editor_texto.mapTo(self.scroll_area.widget(), rect.center())
        pos_en_vp = self.scroll_area.mapFromScene(self._proxy_lienzo.mapToScene(QPointF(pos_en_scroll)))
        if not vp.rect().adjusted(0, 24, 0, -24).contains(pos_en_vp):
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
        self.fuente_defecto = fuente or fuente_libro_predeterminada()
        self.tamano_defecto = int(tamano) if tamano else 13
        self.interlineado_defecto = float(interlineado) if interlineado else 1.5
        self.editor_texto._fuente_proyecto = self.fuente_defecto
        self.editor_texto._tamano_proyecto = self.tamano_defecto
        qfont = QFont(self.fuente_defecto, self.tamano_defecto)
        self.editor_texto.setFont(qfont)
        self.editor_texto.document().setDefaultFont(qfont)
        for doc in self._documentos_cache.values():
            doc.setDefaultFont(qfont)
        if hasattr(self, "lbl_titulo_capitulo"):
            self.lbl_titulo_capitulo.setFont(_fuente_titulo_capitulo(self.fuente_defecto))
        self._aplicar_estilo_lienzo()

    @staticmethod
    def doc_tiene_fuentes_fijas(doc: QTextDocument, fuente_libro: str = "") -> bool:
        blk = doc.begin()
        while blk.isValid():
            it = blk.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid() and frag.text().strip():
                    cf = frag.charFormat()
                    if cf.hasProperty(QTextFormat.Property.FontFamilies) or cf.hasProperty(
                        QTextFormat.Property.FontFamily
                    ):
                        fam = cf.fontFamilies()[0] if cf.fontFamilies() else cf.fontFamily()
                        if fam and (not fuente_libro or str(fam) != fuente_libro):
                            return True
                it += 1
            blk = blk.next()
        return False

    @staticmethod
    def limpiar_fuentes_fijas_en_doc(doc: QTextDocument, solo_familia: str | None = None) -> bool:
        modificado = False
        objetivo = solo_familia.strip().casefold() if solo_familia else ""
        cur = QTextCursor(doc)
        cur.beginEditBlock()
        try:
            blk = doc.begin()
            while blk.isValid():
                it = blk.begin()
                while not it.atEnd():
                    frag = it.fragment()
                    if frag.isValid():
                        cf = frag.charFormat()
                        if cf.hasProperty(QTextFormat.Property.FontFamilies) or cf.hasProperty(
                            QTextFormat.Property.FontFamily
                        ):
                            if objetivo:
                                fams = [str(f).strip().casefold() for f in (cf.fontFamilies() or [])]
                                f1 = str(cf.fontFamily() or "").strip().casefold()
                                if objetivo not in fams and f1 != objetivo:
                                    it += 1
                                    continue
                            cf_limpio = QTextCharFormat(cf)
                            cf_limpio.clearProperty(QTextFormat.Property.FontFamilies)
                            cf_limpio.clearProperty(QTextFormat.Property.FontFamily)
                            c_frag = QTextCursor(doc)
                            c_frag.setPosition(frag.position())
                            c_frag.setPosition(frag.position() + frag.length(), QTextCursor.MoveMode.KeepAnchor)
                            c_frag.setCharFormat(cf_limpio)
                            modificado = True
                    it += 1
                blk = blk.next()
        finally:
            cur.endEditBlock()
        return modificado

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
        html_actual = _serializar_doc_sin_margenes(doc)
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
                contenido_limpio = _limpiar_tabla_raiz_html(contenido)
                contenido_limpio = re.sub(
                    r"(?<![a-zA-Z-])color\s*:\s*#[0-9a-fA-F]{3,8}\s*;?",
                    "",
                    contenido_limpio,
                )
                doc.setHtml(contenido_limpio)
                fmt_r = doc.rootFrame().frameFormat()
                fmt_r.setTopMargin(0.0)
                fmt_r.setBottomMargin(0.0)
                fmt_r.setLeftMargin(0.0)
                fmt_r.setRightMargin(0.0)
                doc.rootFrame().setFrameFormat(fmt_r)
                self.limpiar_fuentes_fijas_en_doc(doc, solo_familia=self.fuente_defecto)
            else:
                doc.setPlainText(contenido or "")
            self._aplicar_interlineado_a_doc(doc, self.interlineado_defecto, solo_sin_propio=True)
            self._aplicar_estilo_libro_a_doc(doc)
        finally:
            doc.setUndoRedoEnabled(True)
        doc.clearUndoRedoStacks()
        doc.setModified(False)

    def limpiar_cache_documentos(self):
        self._documentos_cache.clear()
        self._recursos_cache.clear()
        self._capitulo_actual_id = None

    def cargar_capitulo(self, cap_id: str, titulo: str, contenido: str, recursos: list | None = None):
        from PySide6.QtCore import QSignalBlocker
        self._timer_conteo.stop()
        if self._capitulo_actual_id:
            self._marcas_gramatica_por_cap[self._capitulo_actual_id] = list(
                self.editor_texto._marcas_gramatica
            )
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
        self.editor_texto.establecer_titulo_capitulo(titulo)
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
                doc.setModified(False)
        finally:
            del bloqueo

        self.deshacer_disponible.emit(doc.isUndoAvailable())
        self.rehacer_disponible.emit(doc.isRedoAvailable())

        marcas_cap = [
            m for m in self._marcas_gramatica_por_cap.get(cap_id, [])
            if m["cursor"].document() is doc
        ]
        self.editor_texto._marcas_gramatica = marcas_cap
        self.editor_texto._actualizar_extra_selections()

        self._on_posicion_cursor_cambiada()
        self.conteo_palabras_actualizado.emit(cap_id, contar_palabras(self.editor_texto.toPlainText()))
        if self.search_overlay.isVisible():
            self._actualizar_busqueda()
        if hasattr(self, "scroll_area") and self.scroll_area.verticalScrollBar():
            self.scroll_area.verticalScrollBar().setValue(0)
            QTimer.singleShot(0, lambda: self.scroll_area.verticalScrollBar().setValue(0))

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
        self.conteo_palabras_actualizado.emit(
            self._capitulo_actual_id or "",
            contar_palabras(self.editor_texto.toPlainText()),
        )
        if self.search_overlay.isVisible():
            self._actualizar_busqueda()
        if hasattr(self, "scroll_area") and self.scroll_area.verticalScrollBar():
            self.scroll_area.verticalScrollBar().setValue(0)
            QTimer.singleShot(0, lambda: self.scroll_area.verticalScrollBar().setValue(0))

    def establecer_titulo_capitulo(self, titulo: str) -> None:
        self.lbl_titulo_capitulo.setText(titulo)
        self.editor_texto.establecer_titulo_capitulo(titulo)
        self._export_pag_cache_key = None
        self._emitir_paginacion_export()

    def _asegurar_doc_exportacion(self) -> tuple[QTextDocument, int, float]:
        doc_scr = self.editor_texto.document()
        titulo_txt = self.lbl_titulo_capitulo.text() if hasattr(self, "lbl_titulo_capitulo") else ""
        cfg_key = (
            self._capitulo_actual_id,
            doc_scr.revision(),
            titulo_txt,
            self.fuente_defecto,
            self.tamano_defecto,
            self.interlineado_defecto,
            tuple(sorted(self.config_pagina.items())),
        )
        if self._export_pag_cache_key == cfg_key and self._export_doc_cache is not None:
            return self._export_doc_cache, self._export_total_pags, self._export_h_util_px

        orient = self.config_pagina.get("orientacion", "vertical")
        ancho_mm = int(self.config_pagina.get("ancho_mm", 210))
        alto_mm = int(self.config_pagina.get("alto_mm", 297))
        if orient == "horizontal":
            ancho_mm, alto_mm = alto_mm, ancho_mm
        h_pagina = max(360, round(ANCHO_HOJA_CONTINUA * alto_mm / max(40, ancho_mm)))
        w_util = float(ANCHO_HOJA_CONTINUA - 144)
        h_util = float(max(180, h_pagina - 64 - 48))

        h_titulo = 28
        if hasattr(self, "lbl_titulo_capitulo"):
            h_titulo = max(26, self.lbl_titulo_capitulo.heightForWidth(int(w_util)))

        doc_exp = doc_scr.clone()
        doc_exp.setDocumentMargin(0)
        fuente_scr = doc_scr.defaultFont()
        tam_scr = fuente_scr.pointSize() if fuente_scr.pointSize() > 0 else self.tamano_defecto
        doc_exp.setDefaultFont(QFont(QFontInfo(fuente_scr).family(), tam_scr))
        fmt_root = doc_exp.rootFrame().frameFormat()
        fmt_root.setTopMargin(h_titulo + 34)
        fmt_root.setBottomMargin(0)
        fmt_root.setLeftMargin(0)
        fmt_root.setRightMargin(0)
        doc_exp.rootFrame().setFrameFormat(fmt_root)
        doc_exp.setTextWidth(w_util)
        doc_exp.setPageSize(QSizeF(w_util, h_util))
        total = max(1, doc_exp.pageCount())

        self._alto_pagina_actual = h_pagina
        self.editor_texto.establecer_marcadores_pagina(
            [(p, round((p - 1) * h_util)) for p in range(2, total + 1)]
        )

        self._export_pag_cache_key = cfg_key
        self._export_doc_cache = doc_exp
        self._export_h_util_px = h_util
        self._export_total_pags = total
        return doc_exp, total, h_util

    def _emitir_paginacion_export(self) -> None:
        try:
            self.paginacion_cambiada.emit(self.pagina_visible(), self.total_paginas())
        except RuntimeError:
            pass

    def pagina_cursor(self) -> int:
        if self.modo_vista_pagina() == "paginas":
            total = self.total_paginas()
            paso = max(1, self.editor_texto._alto_pagina_px + GAP_PAGINAS_PX)
            pag = int(self.editor_texto.cursorRect().top() // paso) + 1
            return max(1, min(total, pag))
        doc_exp, total, h_exp = self._asegurar_doc_exportacion()
        pos = self.editor_texto.textCursor().position()
        max_pos = max(0, doc_exp.characterCount() - 1)
        cur_exp = QTextCursor(doc_exp)
        cur_exp.setPosition(min(pos, max_pos))
        y_top = doc_exp.documentLayout().blockBoundingRect(cur_exp.block()).top()
        pag = int(y_top // max(1.0, h_exp)) + 1
        return max(1, min(total, pag))

    def pagina_visible(self) -> int:
        total = self.total_paginas()
        if hasattr(self, "scroll_area") and self.scroll_area.viewport():
            sb = self.scroll_area.verticalScrollBar()
            if sb.maximum() > 0:
                if sb.value() <= 4:
                    return 1
                if sb.value() >= sb.maximum() - 4:
                    return total
            centro_vp = self.scroll_area.viewport().rect().center()
            y_escena = self.scroll_area.mapToScene(centro_vp).y()
            if self.modo_vista_pagina() == "paginas":
                y_rel = max(0.0, y_escena - self.hoja_papel.y() - self.editor_texto.y())
                paso = max(1, self.editor_texto._alto_pagina_px + GAP_PAGINAS_PX)
                return max(1, min(total, int(y_rel // paso) + 1))
            if hasattr(self, "hoja_papel"):
                _doc, total_exp, h_util = self._asegurar_doc_exportacion()
                y_rel = max(0.0, y_escena - self.hoja_papel.y() - self.editor_texto.y())
                return max(1, min(total_exp, int(y_rel // max(1.0, h_util)) + 1))
        return self.pagina_cursor()

    def pagina_actual(self) -> int:
        return self.pagina_visible()

    def _on_scroll_cambiado(self, _valor: int) -> None:
        self._emitir_paginacion_export()

    def capitulo_actual_id(self) -> str | None:
        return self._capitulo_actual_id

    def coincidencias_busqueda(self) -> list:
        return self._coincidencias_busqueda

    def indice_busqueda(self) -> int:
        return self._indice_busqueda

    def recursos_cache(self) -> dict:
        return self._recursos_cache

    def modo_vista_pagina(self) -> str:
        return self.editor_texto._modo_vista_pagina

    def establecer_modo_vista_pagina(self, modo: str) -> None:
        m = "infinito" if str(modo or "").lower() == "infinito" else "paginas"
        obtener_settings().setValue("editor/modo_vista_pagina", m)
        self._export_pag_cache_key = None
        self.editor_texto.establecer_modo_vista_pagina(m)
        self._actualizar_modo_vista_widgets()
        self._emitir_paginacion_export()

    def total_paginas(self) -> int:
        _, total, _ = self._asegurar_doc_exportacion()
        return total

    def _al_ignorar_palabra(self, palabra: str) -> None:
        self._highlighter.ignorar_palabra(palabra)
        self.palabra_ignorada.emit(palabra)

    def _al_agregar_diccionario(self, palabra: str) -> None:
        self._highlighter.agregar_al_diccionario(palabra)
        self.palabra_diccionario.emit(palabra)

    def establecer_corrector_activo(self, activo: bool) -> None:
        self._highlighter.establecer_activo(activo)
        obtener_settings().setValue("editor/corrector_ortografico", activo)

    def establecer_listas_corrector(self, ignoradas: list[str], diccionario: list[str]) -> None:
        self._highlighter.corrector.establecer_ignoradas_proyecto(ignoradas)
        self._highlighter.corrector.establecer_diccionario_usuario(diccionario)
        if self._highlighter.activo():
            self._highlighter.rehighlight()

    def establecer_nombres_personajes(self, nombres: list[str]) -> None:
        self._highlighter.establecer_nombres_propios(nombres)

    def _aplicar_estilo_lienzo(self, paleta: dict | None = None) -> None:
        pal = dict(paleta) if paleta else ThemeManager.instancia().paleta_actual()
        paper = pal.get("paper", "#FDFBF7")
        ink = pal.get("paper_ink", pal.get("ink", "#2C2825"))
        line_c = pal.get("line", "#D3CBBD")
        es_pag = (self.modo_vista_pagina() == "paginas")
        hoja_css = (
            "background-color: transparent; border: none;"
            if es_pag
            else f"background-color: {paper}; border: 1px solid {line_c}; border-radius: 4px;"
        )
        ed_bg = "transparent" if es_pag else paper
        self._contenedor_scroll.setStyleSheet(f"""
            #editor_contenedor_scroll {{
                background-color: transparent;
            }}
            #hoja_papel {{
                {hoja_css}
            }}
            #editor_titulo_capitulo {{
                font-family: '{self.fuente_defecto}';
                font-size: 20px;
                font-weight: 400;
                color: {ink};
                letter-spacing: 3.2px;
            }}
            #editor_texto, #editor_texto > QWidget {{
                background-color: {ed_bg};
                border: none;
                color: {ink};
            }}
        """)

    def _al_cambiar_tema(self, paleta: dict) -> None:
        self.tema = paleta.get("id", self.tema)
        self._contenedor_scroll.actualizar_tema(QColor(paleta.get("bg", "#E7E1D6")).lightnessF() < 0.4)
        self._aplicar_estilo_lienzo(paleta)
        self.editor_texto.actualizar_tema(self.tema, paleta)
        self._export_pag_cache_key = None
        self._emitir_paginacion_export()
        self._highlighter.actualizar_color_papel(paleta.get("paper", "#FDFBF7"))
        if self.isVisible():
            self._rehighlight_pendiente = False
            self._highlighter.rehighlight()
        else:
            self._rehighlight_pendiente = True

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if getattr(self, "_rehighlight_pendiente", False):
            self._rehighlight_pendiente = False
            self._highlighter.rehighlight()
        if self._coincidencias_busqueda:
            self._resaltar_coincidencias()
