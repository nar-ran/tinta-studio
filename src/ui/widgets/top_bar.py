from pathlib import Path
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QMenu, QButtonGroup, QToolButton
)
from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtGui import QCursor, QAction
from src.core.icon_manager import obtener_icono
from src.core.theme_manager import obtener_paleta


class TopBar(QFrame):
    toggle_sidebar_izq = Signal()
    toggle_sidebar_der = Signal()
    toggle_zen = Signal()
    modo_cambiado = Signal(str)

    formato_cambiado = Signal(str, bool)
    alineacion_cambiada = Signal(str)
    fuente_cambiada = Signal(str)
    tamano_cambiado = Signal(int)
    interlineado_cambiado = Signal(float)
    estilo_parrafo_cambiado = Signal(str)

    deshacer = Signal()
    rehacer = Signal()
    insertar_imagen = Signal()
    insertar_separador = Signal()
    insertar_raya = Signal()
    insertar_salto_pagina = Signal()
    buscar = Signal()

    digitalizar_ocr = Signal()
    exportar_manuscrito = Signal()
    abrir_temas = Signal()
    configuracion_pagina_solicitada = Signal()
    guardar_solicitado = Signal()
    guardar_como_solicitado = Signal()
    respaldos_solicitado = Signal()
    herramientas_literarias = Signal()
    generador_nombres = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("top_bar")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.fila_superior = self._crear_fila_superior()
        self.fila_herramientas = self._crear_fila_herramientas()

        layout.addWidget(self.fila_superior)
        layout.addWidget(self.fila_herramientas)

    def _crear_fila_superior(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("top_bar_fila_superior")
        frame.setFixedHeight(36)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(8, 0, 10, 0)
        layout.setSpacing(2)

        self.btn_menu_archivo = self._crear_boton_menu("Archivo")
        self._poblar_menu_archivo(self.btn_menu_archivo.menu())
        self.btn_menu_editar = self._crear_boton_menu("Editar")
        self.btn_menu_ver = self._crear_boton_menu("Ver")
        self.btn_menu_insertar = self._crear_boton_menu("Insertar")
        self.btn_menu_formato = self._crear_boton_menu("Formato")

        self.btn_menu_herramientas = self._crear_boton_menu("Herramientas ▾", id_obj="btn_menu_herramientas")
        self._poblar_menu_herramientas(self.btn_menu_herramientas.menu())

        self.btn_menu_ayuda = self._crear_boton_menu("Ayuda")

        layout.addWidget(self.btn_menu_archivo)
        layout.addWidget(self.btn_menu_editar)
        layout.addWidget(self.btn_menu_ver)
        layout.addWidget(self.btn_menu_insertar)
        layout.addWidget(self.btn_menu_formato)
        layout.addWidget(self.btn_menu_herramientas)
        layout.addWidget(self.btn_menu_ayuda)

        layout.addSpacing(36)

        frame_modos = QFrame()
        frame_modos.setObjectName("frame_modos")
        frame_modos.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        frame_modos.setFixedHeight(28)

        layout_modos = QHBoxLayout(frame_modos)
        layout_modos.setContentsMargins(3, 3, 3, 3)
        layout_modos.setSpacing(3)

        self.btn_modo_manuscrito = QPushButton("Manuscrito")
        self.btn_modo_manuscrito.setObjectName("btn_modo_manuscrito")
        self.btn_modo_manuscrito.setCheckable(True)
        self.btn_modo_manuscrito.setChecked(True)
        self.btn_modo_manuscrito.setFixedHeight(22)
        self.btn_modo_manuscrito.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_modo_manuscrito.setIcon(obtener_icono("ph.file-text", color=self.paleta["gold"], tamano=14))
        self.btn_modo_manuscrito.setIconSize(QSize(14, 14))
        self.btn_modo_manuscrito.clicked.connect(lambda: self._cambiar_modo("manuscrito"))

        self.btn_modo_personajes = QPushButton("Personajes")
        self.btn_modo_personajes.setObjectName("btn_modo_personajes")
        self.btn_modo_personajes.setCheckable(True)
        self.btn_modo_personajes.setFixedHeight(22)
        self.btn_modo_personajes.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_modo_personajes.setIcon(obtener_icono("ri.git-branch-line", color=self.paleta["muted"], tamano=14))
        self.btn_modo_personajes.setIconSize(QSize(14, 14))
        self.btn_modo_personajes.clicked.connect(lambda: self._cambiar_modo("personajes"))

        layout_modos.addWidget(self.btn_modo_manuscrito)
        layout_modos.addWidget(self.btn_modo_personajes)
        layout.addWidget(frame_modos, 0, Qt.AlignmentFlag.AlignVCenter)

        layout.addSpacing(24)
        layout.addStretch(1)

        self.btn_zen = QPushButton("Modo Zen  F11")
        self.btn_zen.setObjectName("btn_zen")
        self.btn_zen.setFixedHeight(26)
        self.btn_zen.setCheckable(True)
        self.btn_zen.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_zen.setIcon(obtener_icono("ph.moon-stars", color=self.paleta["text"], tamano=14))
        self.btn_zen.setIconSize(QSize(14, 14))
        self.btn_zen.clicked.connect(self.toggle_zen.emit)
        layout.addWidget(self.btn_zen, 0, Qt.AlignmentFlag.AlignVCenter)

        return frame

    def _crear_boton_menu(self, texto: str, id_obj: str = None) -> QToolButton:
        btn = QToolButton()
        btn.setText(texto)
        btn.setProperty("class", "btn_menu")
        if id_obj:
            btn.setObjectName(id_obj)
        else:
            btn.setObjectName("btn_menu_item")
        btn.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(btn)
        btn.setMenu(menu)
        return btn

    def _poblar_menu_archivo(self, menu: QMenu):
        act_guardar = QAction(obtener_icono("ph.floppy-disk", color=self.paleta["text"], tamano=14), "Guardar", self)
        act_guardar.setShortcut("Ctrl+S")
        act_guardar.triggered.connect(self.guardar_solicitado.emit)
        menu.addAction(act_guardar)

        act_guardar_como = QAction(obtener_icono("ph.file-arrow-down", color=self.paleta["text"], tamano=14), "Guardar como…", self)
        act_guardar_como.setShortcut("Ctrl+Shift+S")
        act_guardar_como.triggered.connect(self.guardar_como_solicitado.emit)
        menu.addAction(act_guardar_como)

        menu.addSeparator()

        act_respaldos = QAction(obtener_icono("ph.shield-check", color=self.paleta["green"], tamano=14), "Respaldos…", self)
        act_respaldos.triggered.connect(self.respaldos_solicitado.emit)
        menu.addAction(act_respaldos)

    def _poblar_menu_herramientas(self, menu: QMenu):
        act_ocr = QAction(obtener_icono("mdi6.line-scan", color=self.paleta["text"], tamano=14), "Digitalizar cuaderno (OCR)…", self)
        act_ocr.triggered.connect(self.digitalizar_ocr.emit)
        menu.addAction(act_ocr)

        act_exportar = QAction(obtener_icono("ph.file-text", color=self.paleta["text"], tamano=14), "Exportar manuscrito…", self)
        act_exportar.setShortcut("Ctrl+Shift+E")
        act_exportar.triggered.connect(self.exportar_manuscrito.emit)
        menu.addAction(act_exportar)

        menu.addSeparator()

        act_temas = QAction(obtener_icono("ph.palette", color=self.paleta["text"], tamano=14), "Temas…", self)
        act_temas.triggered.connect(self.abrir_temas.emit)
        menu.addAction(act_temas)

        act_config_pagina = QAction(obtener_icono("ph.file-dotted", color=self.paleta["text"], tamano=14), "Configuración de página…", self)
        act_config_pagina.triggered.connect(self.configuracion_pagina_solicitada.emit)
        menu.addAction(act_config_pagina)

        act_plugins = QAction(obtener_icono("ri.quill-pen-line", color=self.paleta["text"], tamano=14), "Herramientas literarias…", self)
        act_plugins.triggered.connect(self.herramientas_literarias.emit)
        menu.addAction(act_plugins)

        act_nombres = QAction(obtener_icono("mdi6.card-account-details-outline", color=self.paleta["gold"], tamano=14), "Generador de nombres", self)
        act_nombres.setShortcut("Ctrl+Shift+G")
        act_nombres.triggered.connect(self.generador_nombres.emit)
        menu.addAction(act_nombres)

    def _crear_fila_herramientas(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("top_bar_fila_herramientas")
        frame.setFixedHeight(44)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(6)

        self.btn_toggle_izq = self._crear_boton_icono(
            "ri.side-bar-line", "Panel de capítulos", 30, 30
        )
        self.btn_toggle_izq.clicked.connect(self.toggle_sidebar_izq.emit)
        layout.addWidget(self.btn_toggle_izq)

        self._agregar_separador(layout)

        self.btn_undo = self._crear_boton_icono("ph.arrow-counter-clockwise", "Deshacer (Ctrl+Z)", 30, 30)
        self.btn_undo.clicked.connect(self.deshacer.emit)
        layout.addWidget(self.btn_undo)

        self.btn_redo = self._crear_boton_icono("ph.arrow-clockwise", "Rehacer (Ctrl+Y)", 30, 30, color=self.paleta["dim"])
        self.btn_redo.clicked.connect(self.rehacer.emit)
        layout.addWidget(self.btn_redo)

        self._agregar_separador(layout)

        self.combo_fuente = QComboBox()
        self.combo_fuente.setObjectName("combo_fuente")
        self.combo_fuente.setFixedSize(150, 28)
        self.combo_fuente.addItems(["Georgia", "Times New Roman", "Palatino", "Garamond", "Segoe UI"])
        self.combo_fuente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_fuente.currentTextChanged.connect(self.fuente_cambiada.emit)
        layout.addWidget(self.combo_fuente)

        self.combo_tamano = QComboBox()
        self.combo_tamano.setObjectName("combo_tamano")
        self.combo_tamano.setFixedSize(70, 28)
        self.combo_tamano.addItems(["10 pt", "11 pt", "12 pt", "13 pt", "14 pt", "16 pt", "18 pt"])
        self.combo_tamano.setCurrentText("13 pt")
        self.combo_tamano.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_tamano.currentTextChanged.connect(self._al_cambiar_tamano)
        layout.addWidget(self.combo_tamano)

        self._agregar_separador(layout)

        self.btn_bold = self._crear_boton_formato("ph.text-bolder", "Negrita (Ctrl+B)", "negrita")
        self.btn_italic = self._crear_boton_formato("ph.text-italic", "Cursiva (Ctrl+I)", "cursiva")
        self.btn_underline = self._crear_boton_formato("ph.text-underline", "Subrayado (Ctrl+U)", "subrayado")
        self.btn_strike = self._crear_boton_formato("ph.text-strikethrough", "Tachado", "tachado")

        layout.addWidget(self.btn_bold)
        layout.addWidget(self.btn_italic)
        layout.addWidget(self.btn_underline)
        layout.addWidget(self.btn_strike)

        self._agregar_separador(layout)

        self.grupo_alineacion = QButtonGroup(self)
        self.grupo_alineacion.setExclusive(True)

        self.btn_align_left = self._crear_boton_alineacion("ph.text-align-left", "Izquierda (Ctrl+L)", "left")
        self.btn_align_center = self._crear_boton_alineacion("ph.text-align-center", "Centrado (Ctrl+E)", "center")
        self.btn_align_right = self._crear_boton_alineacion("ph.text-align-right", "Derecha (Ctrl+R)", "right")
        self.btn_align_justify = self._crear_boton_alineacion("ph.text-align-justify", "Justificado (Ctrl+J)", "justify")

        self.btn_align_justify.setChecked(True)
        self.btn_align_justify.setIcon(self.btn_align_justify._icon_checked)

        layout.addWidget(self.btn_align_left)
        layout.addWidget(self.btn_align_center)
        layout.addWidget(self.btn_align_right)
        layout.addWidget(self.btn_align_justify)

        self._agregar_separador(layout)

        lbl_lh = QLabel()
        lbl_lh.setPixmap(obtener_icono("ph.arrows-down-up", color=self.paleta["muted"], tamano=16).pixmap(16, 16))
        lbl_lh.setToolTip("Interlineado")
        layout.addWidget(lbl_lh)

        self.combo_interlineado = QComboBox()
        self.combo_interlineado.setObjectName("combo_interlineado")
        self.combo_interlineado.setFixedSize(76, 28)
        self.combo_interlineado.addItems(["1.0", "1.5", "2.0"])
        self.combo_interlineado.setCurrentText("2.0")
        self.combo_interlineado.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_interlineado.currentTextChanged.connect(self._al_cambiar_interlineado)
        layout.addWidget(self.combo_interlineado)

        self.combo_estilo = QComboBox()
        self.combo_estilo.setObjectName("combo_estilo")
        self.combo_estilo.setFixedSize(150, 28)
        self.combo_estilo.addItems(["Párrafo normal", "Título de capítulo", "Subtítulo / escena", "Cita en bloque"])
        self.combo_estilo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_estilo.currentTextChanged.connect(self.estilo_parrafo_cambiado.emit)
        layout.addWidget(self.combo_estilo)

        self._agregar_separador(layout)

        self.btn_imagen = QPushButton(" Imagen")
        self.btn_imagen.setObjectName("btn_insert_image")
        self.btn_imagen.setFixedHeight(30)
        self.btn_imagen.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_imagen.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_imagen.setToolTip("Insertar imagen (Ctrl+Shift+I)")
        self.btn_imagen.setIcon(obtener_icono("ph.image", color=self.paleta["blue"], tamano=16))
        self.btn_imagen.setIconSize(QSize(16, 16))
        self.btn_imagen.clicked.connect(self.insertar_imagen.emit)
        layout.addWidget(self.btn_imagen)

        self.btn_separador = QPushButton("* * *")
        self.btn_separador.setObjectName("btn_quick_insert")
        self.btn_separador.setFixedHeight(30)
        self.btn_separador.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_separador.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_separador.setStyleSheet("font-family: 'Georgia', serif; font-size: 14px; letter-spacing: 3px;")
        self.btn_separador.setToolTip("Separador de escena (Ctrl+Shift+S)")
        self.btn_separador.clicked.connect(self.insertar_separador.emit)
        layout.addWidget(self.btn_separador)

        self.btn_raya = QPushButton("—")
        self.btn_raya.setObjectName("btn_quick_insert")
        self.btn_raya.setFixedSize(34, 30)
        self.btn_raya.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_raya.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_raya.setStyleSheet("font-family: 'Georgia', serif; font-size: 16px;")
        self.btn_raya.setToolTip("Raya de diálogo (Ctrl+—)")
        self.btn_raya.clicked.connect(self.insertar_raya.emit)
        layout.addWidget(self.btn_raya)

        self.btn_salto = self._crear_boton_icono("ph.file-dotted", "Salto de página (Ctrl+Enter)", 30, 30)
        self.btn_salto.clicked.connect(self.insertar_salto_pagina.emit)
        layout.addWidget(self.btn_salto)

        layout.addStretch(1)

        self.btn_buscar = self._crear_boton_icono("ph.magnifying-glass", "Buscar (Ctrl+F)", 30, 30)
        self.btn_buscar.clicked.connect(self.buscar.emit)
        layout.addWidget(self.btn_buscar)

        self.btn_toggle_der = self._crear_boton_icono("ri.layout-right-line", "Panel de métricas", 30, 30)
        self.btn_toggle_der.clicked.connect(self.toggle_sidebar_der.emit)
        layout.addWidget(self.btn_toggle_der)

        return frame

    def _crear_boton_icono(self, id_icono: str, tip: str, w: int = 30, h: int = 30, color: str = None) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("btn_icon_tool")
        btn.setFixedSize(w, h)
        btn.setToolTip(tip)
        btn.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        col = color if color else self.paleta["muted"]
        btn.setIcon(obtener_icono(id_icono, color=col, tamano=16))
        btn.setIconSize(QSize(16, 16))
        return btn

    def _crear_boton_formato(self, id_icono: str, tip: str, clave_formato: str) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("btn_fmt")
        btn.setFixedSize(30, 30)
        btn.setCheckable(True)
        btn.setToolTip(tip)
        btn.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn._icon_normal = obtener_icono(id_icono, color=self.paleta["text"], tamano=16)
        btn._icon_checked = obtener_icono(id_icono, color=self.paleta["gold"], tamano=16)
        btn.setIcon(btn._icon_normal)
        btn.setIconSize(QSize(16, 16))
        
        def on_toggled(activo: bool):
            btn.setIcon(btn._icon_checked if activo else btn._icon_normal)
            self.formato_cambiado.emit(clave_formato, activo)

        btn.toggled.connect(on_toggled)
        return btn

    def _crear_boton_alineacion(self, id_icono: str, tip: str, alineacion: str) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("btn_align")
        btn.setFixedSize(30, 30)
        btn.setCheckable(True)
        btn.setToolTip(tip)
        btn.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn._icon_normal = obtener_icono(id_icono, color=self.paleta["text"], tamano=16)
        btn._icon_checked = obtener_icono(id_icono, color=self.paleta["gold"], tamano=16)
        btn.setIcon(btn._icon_normal)
        btn.setIconSize(QSize(16, 16))
        self.grupo_alineacion.addButton(btn)

        def on_toggled(activo: bool):
            btn.setIcon(btn._icon_checked if activo else btn._icon_normal)
            if activo:
                self.alineacion_cambiada.emit(alineacion)

        btn.toggled.connect(on_toggled)
        return btn

    def _agregar_separador(self, layout: QHBoxLayout):
        sep = QFrame()
        sep.setObjectName("separador_herramientas")
        sep.setFixedSize(1, 22)
        layout.addWidget(sep)

    def _cambiar_modo(self, modo: str):
        if modo == "manuscrito":
            self.btn_modo_manuscrito.setChecked(True)
            self.btn_modo_personajes.setChecked(False)
            self.btn_modo_manuscrito.setIcon(obtener_icono("ph.file-text", color=self.paleta["gold"], tamano=14))
            self.btn_modo_personajes.setIcon(obtener_icono("ri.git-branch-line", color=self.paleta["muted"], tamano=14))
        else:
            self.btn_modo_manuscrito.setChecked(False)
            self.btn_modo_personajes.setChecked(True)
            self.btn_modo_manuscrito.setIcon(obtener_icono("ph.file-text", color=self.paleta["muted"], tamano=14))
            self.btn_modo_personajes.setIcon(obtener_icono("ri.git-branch-line", color=self.paleta["gold"], tamano=14))
        self.modo_cambiado.emit(modo)

    def set_modo_zen(self, activo: bool):
        self.btn_zen.setChecked(activo)
        color_icono = self.paleta["gold"] if activo else self.paleta["text"]
        self.btn_zen.setIcon(obtener_icono("ph.moon-stars", color=color_icono, tamano=14))
        self.fila_herramientas.setVisible(not activo)

    def _al_cambiar_tamano(self, texto: str):
        try:
            num = int(texto.replace("pt", "").strip())
            self.tamano_cambiado.emit(num)
        except ValueError:
            pass

    def _al_cambiar_interlineado(self, texto: str):
        try:
            val = float(texto.strip())
            self.interlineado_cambiado.emit(val)
        except ValueError:
            pass

    def sincronizar_formato(self, datos: dict):
        self.btn_bold.blockSignals(True)
        self.btn_italic.blockSignals(True)
        self.btn_underline.blockSignals(True)
        self.btn_strike.blockSignals(True)
        self.grupo_alineacion.blockSignals(True)
        self.combo_fuente.blockSignals(True)
        self.combo_tamano.blockSignals(True)

        self.btn_bold.setChecked(datos.get("negrita", False))
        self.btn_bold.setIcon(self.btn_bold._icon_checked if self.btn_bold.isChecked() else self.btn_bold._icon_normal)

        self.btn_italic.setChecked(datos.get("cursiva", False))
        self.btn_italic.setIcon(self.btn_italic._icon_checked if self.btn_italic.isChecked() else self.btn_italic._icon_normal)

        self.btn_underline.setChecked(datos.get("subrayado", False))
        self.btn_underline.setIcon(self.btn_underline._icon_checked if self.btn_underline.isChecked() else self.btn_underline._icon_normal)

        self.btn_strike.setChecked(datos.get("tachado", False))
        self.btn_strike.setIcon(self.btn_strike._icon_checked if self.btn_strike.isChecked() else self.btn_strike._icon_normal)

        alineacion = datos.get("alineacion", "left")
        if alineacion == "center":
            self.btn_align_center.setChecked(True)
        elif alineacion == "right":
            self.btn_align_right.setChecked(True)
        elif alineacion == "justify":
            self.btn_align_justify.setChecked(True)
        else:
            self.btn_align_left.setChecked(True)

        for btn_al in [self.btn_align_left, self.btn_align_center, self.btn_align_right, self.btn_align_justify]:
            btn_al.setIcon(btn_al._icon_checked if btn_al.isChecked() else btn_al._icon_normal)

        alineacion = datos.get("alineacion", "left")
        if alineacion == "center":
            self.btn_align_center.setChecked(True)
        elif alineacion == "right":
            self.btn_align_right.setChecked(True)
        elif alineacion == "justify":
            self.btn_align_justify.setChecked(True)
        else:
            self.btn_align_left.setChecked(True)

        fuente = datos.get("fuente", "Georgia")
        idx_f = self.combo_fuente.findText(fuente, Qt.MatchFlag.MatchContains)
        if idx_f >= 0:
            self.combo_fuente.setCurrentIndex(idx_f)

        tam = f"{datos.get('tamano', 13)} pt"
        idx_t = self.combo_tamano.findText(tam)
        if idx_t >= 0:
            self.combo_tamano.setCurrentIndex(idx_t)

        self.btn_bold.blockSignals(False)
        self.btn_italic.blockSignals(False)
        self.btn_underline.blockSignals(False)
        self.btn_strike.blockSignals(False)
        self.grupo_alineacion.blockSignals(False)
        self.combo_fuente.blockSignals(False)
        self.combo_tamano.blockSignals(False)
