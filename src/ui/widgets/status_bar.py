from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton
from PySide6.QtCore import Qt, Signal, QSize, QUrl
from PySide6.QtGui import QCursor, QDesktopServices
from src.core.icon_manager import obtener_icono
from src.core.theme_manager import ThemeManager, obtener_paleta, fuente_libro_predeterminada


class StatusBar(QFrame):
    sprint_clickeado = Signal()
    zoom_menos = Signal()
    zoom_mas = Signal()
    zoom_ajustar = Signal()
    siguiente_aviso_gramatica = Signal()
    fuente_clickeada = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self._ultimo_guardado = (True, None, None)
        self._ultimo_lt = None
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("status_bar")
        self.setFixedHeight(28)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(0)

        self.capitulo_nombre = "Cap. I"
        self.fuente_actual = fuente_libro_predeterminada()
        self.tamano_actual = 13
        self.lh_actual = 1.5

        self.lbl_capitulo = QLabel("Cap. I · 0 palabras")
        self.lbl_capitulo.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_capitulo)

        self._sep_total = self._crear_separador()
        layout.addWidget(self._sep_total)

        self.lbl_total = QLabel("Total: 0 palabras")
        self.lbl_total.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_total)

        self._sep_fuente = self._crear_separador()
        layout.addWidget(self._sep_fuente)

        self.lbl_fuente = QToolButton()
        self.lbl_fuente.setObjectName("status_bar_zoom_btn")
        self.lbl_fuente.setText(f"Fuente: {self.fuente_actual} {self.tamano_actual} pt")
        self.lbl_fuente.setToolTip("Cambiar fuente del libro (Propiedades)")
        self.lbl_fuente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.lbl_fuente.clicked.connect(self.fuente_clickeada.emit)
        layout.addWidget(self.lbl_fuente)

        self._sep_interlineado = self._crear_separador()
        layout.addWidget(self._sep_interlineado)

        self.lbl_interlineado = QLabel("Interlineado: 2")
        self.lbl_interlineado.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_interlineado)

        self._sep_paginas = self._crear_separador()
        layout.addWidget(self._sep_paginas)

        self.lbl_paginas = QLabel("Pág. ≈ 1 de 1")
        self.lbl_paginas.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_paginas)

        layout.addStretch(1)

        self.btn_sprint = QToolButton()
        self.btn_sprint.setObjectName("status_bar_sprint")
        self.btn_sprint.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_sprint.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_sprint.setIcon(obtener_icono("ph.timer", color=self.paleta["gold"], tamano=13))
        self.btn_sprint.setIconSize(QSize(13, 13))
        self.btn_sprint.setText("Sprint")
        self.btn_sprint.clicked.connect(self.sprint_clickeado.emit)
        self.btn_sprint.hide()
        layout.addWidget(self.btn_sprint)

        self.btn_zoom_menos = QToolButton()
        self.btn_zoom_menos.setObjectName("status_bar_zoom_btn")
        self.btn_zoom_menos.setText("–")
        self.btn_zoom_menos.setToolTip("Alejar (Ctrl+Rueda)")
        self.btn_zoom_menos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_zoom_menos.clicked.connect(self.zoom_menos.emit)
        layout.addWidget(self.btn_zoom_menos)

        self.lbl_zoom = QLabel("100 %")
        self.lbl_zoom.setObjectName("status_bar_texto")
        self.lbl_zoom.setMinimumWidth(42)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_zoom)

        self.btn_zoom_mas = QToolButton()
        self.btn_zoom_mas.setObjectName("status_bar_zoom_btn")
        self.btn_zoom_mas.setText("+")
        self.btn_zoom_mas.setToolTip("Acercar (Ctrl+Rueda)")
        self.btn_zoom_mas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_zoom_mas.clicked.connect(self.zoom_mas.emit)
        layout.addWidget(self.btn_zoom_mas)

        self.btn_zoom_ajustar = QToolButton()
        self.btn_zoom_ajustar.setObjectName("status_bar_zoom_btn")
        self.btn_zoom_ajustar.setText("Ajustar")
        self.btn_zoom_ajustar.setToolTip("Ajustar papel al ancho disponible")
        self.btn_zoom_ajustar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_zoom_ajustar.clicked.connect(self.zoom_ajustar.emit)
        layout.addWidget(self.btn_zoom_ajustar)

        layout.addWidget(self._crear_separador())

        self.lbl_aviso = QLabel("")
        self.lbl_aviso.setObjectName("status_bar_aviso")
        self.lbl_aviso.hide()
        layout.addWidget(self.lbl_aviso)

        self.lbl_lt_atribucion = QLabel("")
        self.lbl_lt_atribucion.setObjectName("status_bar_texto")
        self.lbl_lt_atribucion.setOpenExternalLinks(False)
        self.lbl_lt_atribucion.linkActivated.connect(self._on_lt_link_activado)
        self.lbl_lt_atribucion.hide()
        layout.addWidget(self.lbl_lt_atribucion)

        self.frame_guardado = QFrame()
        self.frame_guardado.setObjectName("status_bar_guardado")
        layout_guardado = QHBoxLayout(self.frame_guardado)
        layout_guardado.setContentsMargins(0, 0, 0, 0)
        layout_guardado.setSpacing(5)

        self.icon_guardado = QLabel()
        self.icon_guardado.setPixmap(obtener_icono("ph.check-circle", color=self.paleta["green"], tamano=13).pixmap(13, 13))
        self.lbl_guardado_texto = QLabel("Guardado OK")
        self.lbl_guardado_texto.setObjectName("status_bar_guardado_texto")
        layout_guardado.addWidget(self.icon_guardado)
        layout_guardado.addWidget(self.lbl_guardado_texto)
        layout.addWidget(self.frame_guardado)
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        self.btn_sprint.setIcon(obtener_icono("ph.timer", color=self.paleta["gold"], tamano=13))
        guardado, hora, error = self._ultimo_guardado
        self.actualizar_estado_guardado(guardado, hora=hora, error=error)

    def _crear_separador(self) -> QLabel:
        lbl = QLabel("|")
        lbl.setObjectName("status_bar_separador")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return lbl

    def actualizar_conteo(self, capitulo_palabras: int, total_palabras: int, capitulo_nombre: str = None):
        if capitulo_nombre:
            self.capitulo_nombre = capitulo_nombre

        str_cap = f"{capitulo_palabras:,}".replace(",", ".")
        str_tot = f"{total_palabras:,}".replace(",", ".")

        self.lbl_capitulo.setText(f"{self.capitulo_nombre} · {str_cap} palabras")
        self.lbl_total.setText(f"Total: {str_tot} palabras")

    def actualizar_paginacion(self, pag_actual: int, total_paginas: int, formato: str = None, pag_cursor: int = None):
        total = max(1, int(total_paginas))
        pag_cur = max(1, min(total, int(pag_cursor if pag_cursor is not None else pag_actual)))
        unidad = "pág." if total == 1 else "págs."
        texto = f"≈ {total} {unidad}"
        if formato:
            texto += f" en {formato}"
        texto += f" · pág. {pag_cur} de {total}"
        self.lbl_paginas.setText(texto)

    def actualizar_tipografia(self, fuente: str = None, tamano: int = None):
        if fuente:
            self.fuente_actual = fuente
        if tamano is not None:
            self.tamano_actual = tamano
        self.lbl_fuente.setText(f"Fuente: {self.fuente_actual} {self.tamano_actual} pt")

    def actualizar_interlineado(self, lh: float):
        self.lh_actual = lh
        val_str = str(int(lh)) if lh.is_integer() else str(lh)
        self.lbl_interlineado.setText(f"Interlineado: {val_str}")

    def actualizar_sprint(self, tiempo_str: str, palabras: int, meta: int):
        self.btn_sprint.setText(f"Sprint {tiempo_str} · {palabras}/{meta}")
        self.btn_sprint.show()

    def actualizar_zoom(self, zoom_pct: int):
        self.lbl_zoom.setText(f"{zoom_pct} %")

    def mostrar_aviso(self, texto: str, timeout_ms: int = 6000):
        from PySide6.QtCore import QTimer
        self.lbl_aviso.setStyleSheet(f"color: {self.paleta['gold']}; font-size: 11px;")
        self.lbl_aviso.setText(texto)
        self.lbl_aviso.show()
        if timeout_ms > 0:
            QTimer.singleShot(timeout_ms, self.lbl_aviso.hide)

    def actualizar_estado_guardado(self, guardado: bool, hora: str = None, error: str = None):
        self._ultimo_guardado = (guardado, hora, error)
        if error:
            self.icon_guardado.setPixmap(obtener_icono("ph.warning-circle", color=self.paleta["red"], tamano=13).pixmap(13, 13))
            self.lbl_guardado_texto.setStyleSheet(f"color: {self.paleta['red']};")
            self.lbl_guardado_texto.setText("Error al guardar")
            self.frame_guardado.setToolTip(error)
        elif guardado:
            self.icon_guardado.setPixmap(obtener_icono("ph.check-circle", color=self.paleta["green"], tamano=13).pixmap(13, 13))
            self.lbl_guardado_texto.setStyleSheet(f"color: {self.paleta['green']};")
            texto = f"Guardado OK · {hora}" if hora else "Guardado OK"
            self.lbl_guardado_texto.setText(texto)
            self.frame_guardado.setToolTip("")
        else:
            self.icon_guardado.setPixmap(obtener_icono("ph.circle", color=self.paleta["muted"], tamano=13).pixmap(13, 13))
            self.lbl_guardado_texto.setStyleSheet(f"color: {self.paleta['muted']};")
            self.lbl_guardado_texto.setText("Sin guardar")
            self.frame_guardado.setToolTip("")
        self._ajustar_elementos_visibles()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._ajustar_elementos_visibles()

    def _ajustar_elementos_visibles(self):
        ancho_disp = self.width()
        if ancho_disp <= 0:
            return
        lay = self.layout()
        m = lay.contentsMargins()
        util = ancho_disp - m.left() - m.right()

        grupos = [
            (self.lbl_interlineado, self._sep_interlineado),
            (self.lbl_fuente, self._sep_fuente),
            (self.lbl_total, self._sep_total),
            (self.lbl_capitulo, self._sep_paginas),
        ]
        for w, sep in grupos:
            w.setVisible(True)
            sep.setVisible(True)
        for z in (self.btn_zoom_ajustar, self.btn_zoom_menos, self.lbl_zoom, self.btn_zoom_mas):
            z.setVisible(True)

        def _ancho_total() -> int:
            total = 0
            for i in range(lay.count()):
                w = lay.itemAt(i).widget()
                if w is not None and w.isVisibleTo(self):
                    total += max(w.minimumWidth(), w.sizeHint().width())
            return total

        if self._ultimo_lt is not None and not self.lbl_lt_atribucion.isHidden():
            self.lbl_lt_atribucion.setText(self._formatear_lt(*self._ultimo_lt, corto=False))

        for w, sep in grupos:
            if _ancho_total() <= util:
                break
            w.setVisible(False)
            sep.setVisible(False)

        if _ancho_total() > util:
            self.btn_zoom_ajustar.setVisible(False)

        if _ancho_total() > util and self._ultimo_lt is not None and not self.lbl_lt_atribucion.isHidden():
            self.lbl_lt_atribucion.setText(self._formatear_lt(*self._ultimo_lt, corto=True))

    def _on_lt_link_activado(self, url: str) -> None:
        if url == "#siguiente_aviso":
            self.siguiente_aviso_gramatica.emit()
        elif url:
            QDesktopServices.openUrl(QUrl(url))

    @staticmethod
    def _formatear_lt(total_avisos: int | None, es_seleccion: bool, corto: bool = False) -> str:
        lt_link = '<a href="https://languagetool.org">LanguageTool</a>'
        prefijo = "" if corto else "Revisión por "
        if total_avisos is None:
            return f"{prefijo}{lt_link}" if not corto else lt_link
        if es_seleccion:
            if total_avisos == 0:
                head = "<b>Fragmento revisado: sin avisos</b>"
            elif total_avisos == 1:
                head = '<a href="#siguiente_aviso"><b>Fragmento revisado: 1 aviso</b></a>'
            else:
                head = f'<a href="#siguiente_aviso"><b>Fragmento revisado: {total_avisos} avisos</b></a>'
            return f"{head} · {prefijo}{lt_link}"
        if total_avisos == 0:
            head = "<b>Sin avisos</b>" if corto else "<b>Sin avisos de gramática</b>"
        elif total_avisos == 1:
            txt_n = "1 aviso" if corto else "1 aviso de gramática"
            head = f'<a href="#siguiente_aviso"><b>{txt_n}</b></a>'
        else:
            txt_n = f"{total_avisos} avisos" if corto else f"{total_avisos} avisos de gramática"
            head = f'<a href="#siguiente_aviso"><b>{txt_n}</b></a>'
        return f"{head} · {prefijo}{lt_link}"

    def mostrar_aviso_gramatica(
        self,
        mensaje: str = "",
        es_atribucion: bool = False,
        total_avisos: int | None = None,
        es_seleccion: bool = False,
    ):
        if es_atribucion:
            self.lbl_aviso.hide()
            self._ultimo_lt = (total_avisos, es_seleccion)
            self.lbl_lt_atribucion.setText(self._formatear_lt(total_avisos, es_seleccion, corto=False))
            self.lbl_lt_atribucion.show()
            self._ajustar_elementos_visibles()
        elif mensaje:
            self._ultimo_lt = None
            self.lbl_lt_atribucion.hide()
            self.lbl_aviso.setText(mensaje)
            self.lbl_aviso.show()
            self._ajustar_elementos_visibles()
        else:
            self.limpiar_aviso_gramatica()

    def limpiar_aviso_gramatica(self):
        self._ultimo_lt = None
        self.lbl_aviso.clear()
        self.lbl_aviso.hide()
        self.lbl_lt_atribucion.clear()
        self.lbl_lt_atribucion.hide()
        self._ajustar_elementos_visibles()
