import sys
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QFontComboBox, QMenu, QMenuBar, QButtonGroup, QToolButton
)
from PySide6.QtCore import Signal, Qt, QSize, QSignalBlocker
from PySide6.QtGui import QCursor, QAction, QFont
from src.core.icon_manager import obtener_icono
from src.core.theme_manager import obtener_paleta, ThemeManager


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
    preferencias_solicitadas = Signal()
    acerca_de_solicitado = Signal()
    limpiar_formato_solicitado = Signal()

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
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def mostrar_herramientas(self, visible: bool) -> None:
        self.fila_herramientas.setVisible(visible)

    def _al_cambiar_tema(self, paleta: dict) -> None:
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        self.set_modo_zen(self.btn_zen.isChecked())
        self._cambiar_modo("manuscrito" if self.btn_modo_manuscrito.isChecked() else "personajes")

    def _crear_fila_superior(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("top_bar_fila_superior")
        frame.setFixedHeight(36)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(8, 0, 10, 0)
        layout.setSpacing(2)

        self.menu_bar = QMenuBar()
        self.menu_bar.setObjectName("top_bar_menu_bar")
        self.menu_bar.setNativeMenuBar(sys.platform == "darwin")

        self.menu_archivo = self.menu_bar.addMenu("&Archivo")
        self._poblar_menu_archivo(self.menu_archivo)
        self.menu_editar = self.menu_bar.addMenu("&Editar")
        self._poblar_menu_editar(self.menu_editar)
        self.menu_ver = self.menu_bar.addMenu("&Ver")
        self._poblar_menu_ver(self.menu_ver)
        self.menu_insertar = self.menu_bar.addMenu("&Insertar")
        self._poblar_menu_insertar(self.menu_insertar)
        self.menu_formato = self.menu_bar.addMenu("&Formato")
        self._poblar_menu_formato(self.menu_formato)
        self.menu_herramientas = self.menu_bar.addMenu("&Herramientas")
        self._poblar_menu_herramientas(self.menu_herramientas)
        self.menu_ayuda = self.menu_bar.addMenu("A&yuda")
        self._poblar_menu_ayuda(self.menu_ayuda)

        layout.addWidget(self.menu_bar)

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
        act_guardar = QAction(obtener_icono("ph.floppy-disk", color=self.paleta["text"], tamano=14), "Guardar\tCtrl+S", self)
        act_guardar.triggered.connect(self.guardar_solicitado.emit)
        menu.addAction(act_guardar)

        act_guardar_como = QAction(obtener_icono("ph.file-arrow-down", color=self.paleta["text"], tamano=14), "Guardar como…\tCtrl+Shift+S", self)
        act_guardar_como.triggered.connect(self.guardar_como_solicitado.emit)
        menu.addAction(act_guardar_como)

        menu.addSeparator()

        act_respaldos = QAction(obtener_icono("ph.shield-check", color=self.paleta["green"], tamano=14), "Respaldos…", self)
        act_respaldos.triggered.connect(self.respaldos_solicitado.emit)
        menu.addAction(act_respaldos)

    def _poblar_menu_editar(self, menu: QMenu):
        act_deshacer = QAction("Deshacer\tCtrl+Z", self)
        act_deshacer.triggered.connect(self.deshacer.emit)
        menu.addAction(act_deshacer)

        act_rehacer = QAction("Rehacer\tCtrl+Y", self)
        act_rehacer.triggered.connect(self.rehacer.emit)
        menu.addAction(act_rehacer)

        menu.addSeparator()

        act_buscar = QAction("Buscar y reemplazar…\tCtrl+F", self)
        act_buscar.triggered.connect(self.buscar.emit)
        menu.addAction(act_buscar)

    def _poblar_menu_ver(self, menu: QMenu):
        act_izq = QAction("Panel de capítulos", self)
        act_izq.triggered.connect(self.toggle_sidebar_izq.emit)
        menu.addAction(act_izq)

        act_der = QAction("Panel de métricas", self)
        act_der.triggered.connect(self.toggle_sidebar_der.emit)
        menu.addAction(act_der)

        menu.addSeparator()

        act_man = QAction("Modo Manuscrito", self)
        act_man.triggered.connect(lambda: self._cambiar_modo("manuscrito"))
        menu.addAction(act_man)

        act_per = QAction("Modo Personajes", self)
        act_per.triggered.connect(lambda: self._cambiar_modo("personajes"))
        menu.addAction(act_per)

        menu.addSeparator()

        act_zen = QAction("Modo Zen\tF11", self)
        act_zen.triggered.connect(self.toggle_zen.emit)
        menu.addAction(act_zen)

    def _poblar_menu_insertar(self, menu: QMenu):
        act_img = QAction("Imagen…\tCtrl+Shift+I", self)
        act_img.triggered.connect(self.insertar_imagen.emit)
        menu.addAction(act_img)

        act_sep = QAction("Separador de escena (* * *)\tCtrl+Shift+8", self)
        act_sep.triggered.connect(self.insertar_separador.emit)
        menu.addAction(act_sep)

        act_raya = QAction("Raya de diálogo (—)\tAlt+-", self)
        act_raya.triggered.connect(self.insertar_raya.emit)
        menu.addAction(act_raya)

        act_salto = QAction("Salto de página\tCtrl+Enter", self)
        act_salto.triggered.connect(self.insertar_salto_pagina.emit)
        menu.addAction(act_salto)

    def _poblar_menu_formato(self, menu: QMenu):
        act_b = QAction("Negrita\tCtrl+B", self)
        act_b.triggered.connect(lambda: self.btn_bold.toggle())
        menu.addAction(act_b)

        act_i = QAction("Cursiva\tCtrl+I", self)
        act_i.triggered.connect(lambda: self.btn_italic.toggle())
        menu.addAction(act_i)

        act_u = QAction("Subrayado\tCtrl+U", self)
        act_u.triggered.connect(lambda: self.btn_underline.toggle())
        menu.addAction(act_u)

        act_s = QAction("Tachado", self)
        act_s.triggered.connect(lambda: self.btn_strike.toggle())
        menu.addAction(act_s)

        menu.addSeparator()

        act_al_izq = QAction("Alinear a la izquierda\tCtrl+L", self)
        act_al_izq.triggered.connect(lambda: self.btn_align_left.setChecked(True))
        menu.addAction(act_al_izq)

        act_al_cen = QAction("Centrar\tCtrl+E", self)
        act_al_cen.triggered.connect(lambda: self.btn_align_center.setChecked(True))
        menu.addAction(act_al_cen)

        act_al_der = QAction("Alinear a la derecha\tCtrl+R", self)
        act_al_der.triggered.connect(lambda: self.btn_align_right.setChecked(True))
        menu.addAction(act_al_der)

        act_al_jus = QAction("Justificar\tCtrl+J", self)
        act_al_jus.triggered.connect(lambda: self.btn_align_justify.setChecked(True))
        menu.addAction(act_al_jus)

        menu.addSeparator()

        act_limpiar = QAction("Limpiar formato de la selección", self)
        act_limpiar.triggered.connect(self.limpiar_formato_solicitado.emit)
        menu.addAction(act_limpiar)

    def _poblar_menu_herramientas(self, menu: QMenu):
        act_ocr = QAction(obtener_icono("mdi6.line-scan", color=self.paleta["text"], tamano=14), "Digitalizar cuaderno (OCR)…", self)
        act_ocr.triggered.connect(self.digitalizar_ocr.emit)
        menu.addAction(act_ocr)

        act_exportar = QAction(obtener_icono("ph.file-text", color=self.paleta["text"], tamano=14), "Exportar manuscrito…\tCtrl+Shift+E", self)
        act_exportar.triggered.connect(self.exportar_manuscrito.emit)
        menu.addAction(act_exportar)

        menu.addSeparator()

        act_preferencias = QAction(obtener_icono("ph.sliders-horizontal", color=self.paleta["text"], tamano=14), "Preferencias…", self)
        act_preferencias.triggered.connect(self.preferencias_solicitadas.emit)
        menu.addAction(act_preferencias)

        act_temas = QAction(obtener_icono("ph.palette", color=self.paleta["text"], tamano=14), "Temas…", self)
        act_temas.triggered.connect(self.abrir_temas.emit)
        menu.addAction(act_temas)

        act_config_pagina = QAction(obtener_icono("ph.file-dotted", color=self.paleta["text"], tamano=14), "Configuración de página…", self)
        act_config_pagina.triggered.connect(self.configuracion_pagina_solicitada.emit)
        menu.addAction(act_config_pagina)

        act_plugins = QAction(obtener_icono("ri.quill-pen-line", color=self.paleta["muted"], tamano=14), "Herramientas literarias…", self)
        act_plugins.setEnabled(False)
        act_plugins.setToolTip("Próximamente")
        menu.addAction(act_plugins)

        act_nombres = QAction(obtener_icono("mdi6.card-account-details-outline", color=self.paleta["muted"], tamano=14), "Generador de nombres", self)
        act_nombres.setEnabled(False)
        act_nombres.setToolTip("Próximamente")
        menu.addAction(act_nombres)

    def _poblar_menu_ayuda(self, menu: QMenu):
        act_acerca = QAction("Acerca de Tinta Studio…", self)
        act_acerca.triggered.connect(self.acerca_de_solicitado.emit)
        menu.addAction(act_acerca)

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

        self.combo_fuente = QFontComboBox()
        self.combo_fuente.setObjectName("combo_fuente")
        self.combo_fuente.setFixedSize(160, 28)
        self.combo_fuente.setCurrentFont(QFont("Georgia"))
        self.combo_fuente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_fuente.currentTextChanged.connect(self._al_cambiar_fuente)
        layout.addWidget(self.combo_fuente)

        self.combo_tamano = QComboBox()
        self.combo_tamano.setObjectName("combo_tamano")
        self.combo_tamano.setFixedSize(74, 28)
        self.combo_tamano.setEditable(True)
        self.combo_tamano.addItems(["10 pt", "11 pt", "12 pt", "13 pt", "14 pt", "16 pt", "18 pt", "24 pt", "32 pt"])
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
        self.combo_interlineado.setCurrentText("1.5")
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
        self.btn_separador.setToolTip("Separador de escena (Ctrl+Shift+8)")
        self.btn_separador.clicked.connect(self.insertar_separador.emit)
        layout.addWidget(self.btn_separador)

        self.btn_raya = QPushButton("—")
        self.btn_raya.setObjectName("btn_quick_insert")
        self.btn_raya.setFixedSize(34, 30)
        self.btn_raya.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_raya.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_raya.setStyleSheet("font-family: 'Georgia', serif; font-size: 16px;")
        self.btn_raya.setToolTip("Raya de diálogo (Alt+-)")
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

    def _al_cambiar_fuente(self, texto: str):
        if texto and texto.strip():
            self.fuente_cambiada.emit(texto.strip())

    def _al_cambiar_tamano(self, texto: str):
        limpio = texto.replace("pt", "").strip()
        if not limpio:
            return
        try:
            num = int(float(limpio))
            if num > 0:
                self.tamano_cambiado.emit(num)
        except ValueError:
            pass

    def _al_cambiar_interlineado(self, texto: str):
        try:
            val = float(texto.strip())
            self.interlineado_cambiado.emit(val)
        except ValueError:
            pass

    def establecer_tipografia(self, fuente: str, tamano: int, interlineado: float):
        bloqueos = [
            QSignalBlocker(self.combo_fuente),
            QSignalBlocker(self.combo_tamano),
            QSignalBlocker(self.combo_interlineado),
        ]
        try:
            idx_f = self.combo_fuente.findText(fuente or "Georgia", Qt.MatchFlag.MatchContains)
            if idx_f >= 0:
                self.combo_fuente.setCurrentIndex(idx_f)
            idx_t = self.combo_tamano.findText(f"{int(tamano or 13)} pt")
            if idx_t >= 0:
                self.combo_tamano.setCurrentIndex(idx_t)
            idx_l = self.combo_interlineado.findText(f"{float(interlineado or 1.5):.1f}")
            if idx_l >= 0:
                self.combo_interlineado.setCurrentIndex(idx_l)
        finally:
            del bloqueos

    def sincronizar_formato(self, datos: dict):
        bloqueos = [
            QSignalBlocker(self.btn_bold),
            QSignalBlocker(self.btn_italic),
            QSignalBlocker(self.btn_underline),
            QSignalBlocker(self.btn_strike),
            QSignalBlocker(self.grupo_alineacion),
            QSignalBlocker(self.btn_align_left),
            QSignalBlocker(self.btn_align_center),
            QSignalBlocker(self.btn_align_right),
            QSignalBlocker(self.btn_align_justify),
            QSignalBlocker(self.combo_fuente),
            QSignalBlocker(self.combo_tamano),
            QSignalBlocker(self.combo_interlineado),
            QSignalBlocker(self.combo_estilo),
        ]
        try:
            botones_fmt = (
                (self.btn_bold, "negrita"),
                (self.btn_italic, "cursiva"),
                (self.btn_underline, "subrayado"),
                (self.btn_strike, "tachado"),
            )
            for btn, clave in botones_fmt:
                btn.setChecked(datos.get(clave, False))
                btn.setIcon(btn._icon_checked if btn.isChecked() else btn._icon_normal)

            alineacion = datos.get("alineacion", "left")
            mapa_alineacion = {
                "left": self.btn_align_left,
                "center": self.btn_align_center,
                "right": self.btn_align_right,
                "justify": self.btn_align_justify,
            }
            btn_objetivo = mapa_alineacion.get(alineacion, self.btn_align_left)
            btn_objetivo.setChecked(True)
            for btn_al in mapa_alineacion.values():
                btn_al.setIcon(btn_al._icon_checked if btn_al.isChecked() else btn_al._icon_normal)

            fuente = datos.get("fuente", "Georgia")
            if not fuente:
                self.combo_fuente.setCurrentIndex(-1)
                self.combo_fuente.setEditText("")
            else:
                idx_f = self.combo_fuente.findText(fuente, Qt.MatchFlag.MatchExactly)
                if idx_f < 0:
                    idx_f = self.combo_fuente.findText(fuente, Qt.MatchFlag.MatchContains)
                if idx_f >= 0:
                    self.combo_fuente.setCurrentIndex(idx_f)
                else:
                    self.combo_fuente.setEditText(fuente)

            tam_val = datos.get("tamano", 13)
            if not tam_val:
                self.combo_tamano.setCurrentIndex(-1)
                self.combo_tamano.setEditText("")
            else:
                tam = f"{int(tam_val)} pt"
                idx_t = self.combo_tamano.findText(tam)
                if idx_t >= 0:
                    self.combo_tamano.setCurrentIndex(idx_t)
                else:
                    self.combo_tamano.setCurrentText(tam)

            if "interlineado" in datos:
                lh_str = f"{float(datos['interlineado']):.1f}"
                idx_l = self.combo_interlineado.findText(lh_str)
                if idx_l >= 0:
                    self.combo_interlineado.setCurrentIndex(idx_l)

            if "estilo_parrafo" in datos:
                idx_e = self.combo_estilo.findText(datos["estilo_parrafo"])
                if idx_e >= 0:
                    self.combo_estilo.setCurrentIndex(idx_e)
        finally:
            del bloqueos
