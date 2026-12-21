from pathlib import Path
import sys
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QFontComboBox, QMenu, QMenuBar, QButtonGroup, QToolButton, QSizePolicy
)
from PySide6.QtCore import Signal, Qt, QSize, QSignalBlocker, QTimer
from PySide6.QtGui import QCursor, QAction, QActionGroup, QFont, QKeySequence
from src.core.config import obtener_settings
from src.core.icon_manager import obtener_icono
from src.core.theme_manager import obtener_paleta, ThemeManager
from src.ui.widgets.overflow_bar import BarraConOverflow


class TopBar(QFrame):
    toggle_sidebar_izq = Signal()
    toggle_sidebar_der = Signal()
    toggle_zen = Signal()
    modo_cambiado = Signal(str)
    gramatica_solicitada = Signal()

    formato_cambiado = Signal(str, bool)
    alineacion_cambiada = Signal(str)
    fuente_cambiada = Signal(str)
    tamano_cambiado = Signal(int)
    interlineado_cambiado = Signal(float)
    estilo_parrafo_cambiado = Signal(str)

    deshacer = Signal()
    rehacer = Signal()
    cortar = Signal()
    copiar = Signal()
    pegar = Signal()
    pegar_sin_formato_solicitado = Signal()
    seleccionar_todo = Signal()
    insertar_imagen = Signal()
    insertar_separador = Signal()
    insertar_raya = Signal()
    insertar_salto_pagina = Signal()
    buscar = Signal()
    reemplazar = Signal()

    digitalizar_ocr = Signal()
    exportar_manuscrito = Signal()
    abrir_temas = Signal()
    configuracion_pagina_solicitada = Signal()
    nuevo_manuscrito_solicitado = Signal()
    abrir_manuscrito_solicitado = Signal()
    abrir_reciente_solicitado = Signal(str)
    limpiar_recientes_solicitado = Signal()
    cerrar_manuscrito_solicitado = Signal()
    salir_solicitado = Signal()
    guardar_solicitado = Signal()
    guardar_como_solicitado = Signal()
    propiedades_solicitadas = Signal()
    restaurar_papelera_solicitado = Signal()
    vaciar_papelera_solicitado = Signal()
    enviar_papelera_solicitado = Signal()
    respaldos_solicitado = Signal()
    restaurar_respaldo_solicitado = Signal()
    herramientas_literarias = Signal()
    generador_nombres = Signal()
    preferencias_solicitadas = Signal()
    atajos_solicitados = Signal()
    acerca_de_solicitado = Signal()
    manual_solicitado = Signal()
    limpiar_formato_solicitado = Signal()
    alternar_mayusculas_solicitado = Signal()
    insertar_comillas_solicitado = Signal()
    modo_vista_pagina_cambiado = Signal(str)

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
        self._barra_personajes_externa = None

        layout.addWidget(self.fila_superior)
        layout.addWidget(self.fila_herramientas)
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def alojar_barra_personajes(self, barra) -> None:
        self._barra_personajes_externa = barra
        self.layout().addWidget(barra)
        barra.setVisible(self.btn_modo_personajes.isChecked() and not self.btn_zen.isChecked())

    def mostrar_herramientas(self, visible: bool) -> None:
        self.fila_herramientas.setVisible(visible)
        if self._barra_personajes_externa is not None:
            self._barra_personajes_externa.setVisible((not visible) and not self.btn_zen.isChecked())

    def _al_cambiar_tema(self, paleta: dict) -> None:
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        self._actualizar_iconos_tema()
        self.set_modo_zen(self.btn_zen.isChecked())
        self._cambiar_modo("manuscrito" if self.btn_modo_manuscrito.isChecked() else "personajes")

    def _actualizar_iconos_tema(self) -> None:
        if hasattr(self, "_lbl_lh"):
            self._lbl_lh.setPixmap(obtener_icono("ph.arrows-down-up", color=self.paleta["muted"], tamano=16).pixmap(16, 16))
        if hasattr(self, "btn_imagen"):
            self.btn_imagen.setIcon(obtener_icono("ph.image", color=self.paleta["blue"], tamano=16))
        for btn in (
            getattr(self, "btn_toggle_izq", None),
            getattr(self, "btn_salto", None),
            getattr(self, "btn_buscar", None),
            getattr(self, "btn_toggle_der", None),
        ):
            if btn is not None and hasattr(btn, "_icono_id"):
                btn.setIcon(obtener_icono(btn._icono_id, color=self.paleta["muted"], tamano=16))
        for btn in (getattr(self, "btn_undo", None), getattr(self, "btn_redo", None)):
            if btn is not None and hasattr(btn, "_icono_id"):
                col = self.paleta["muted"] if btn.isEnabled() else self.paleta["dim"]
                btn.setIcon(obtener_icono(btn._icono_id, color=col, tamano=16))
        for btn in (
            getattr(self, "btn_bold", None),
            getattr(self, "btn_italic", None),
            getattr(self, "btn_underline", None),
            getattr(self, "btn_strike", None),
            getattr(self, "btn_align_left", None),
            getattr(self, "btn_align_center", None),
            getattr(self, "btn_align_right", None),
            getattr(self, "btn_align_justify", None),
        ):
            if btn is not None and hasattr(btn, "_icono_id"):
                btn._icon_normal = obtener_icono(btn._icono_id, color=self.paleta["text"], tamano=16)
                btn._icon_checked = obtener_icono(btn._icono_id, color=self.paleta["gold"], tamano=16)
                btn.setIcon(btn._icon_checked if btn.isChecked() else btn._icon_normal)
        for act in self.findChildren(QAction):
            icono_id = act.property("icono_id")
            color_key = act.property("icono_color") or "muted"
            if icono_id:
                act.setIcon(obtener_icono(icono_id, color=self.paleta[color_key], tamano=16))

    def _crear_fila_superior(self) -> QFrame:
        top_bar_ref = self

        class _FilaSuperiorFrame(QFrame):
            def resizeEvent(self, event):
                super().resizeEvent(event)
                top_bar_ref._reposicionar_selector_modo()
                QTimer.singleShot(0, top_bar_ref._reposicionar_selector_modo)

            def showEvent(self, event):
                super().showEvent(event)
                top_bar_ref._reposicionar_selector_modo()
                QTimer.singleShot(0, top_bar_ref._reposicionar_selector_modo)

        frame = _FilaSuperiorFrame()
        frame.setObjectName("top_bar_fila_superior")
        frame.setFixedHeight(36)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(6, 0, 10, 0)
        layout.setSpacing(2)

        self.menu_bar = QMenuBar()
        self.menu_bar.setObjectName("top_bar_menu_bar")
        self.menu_bar.setNativeMenuBar(sys.platform == "darwin")
        self.menu_bar.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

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
        layout.addStretch(1)

        # Selector Manuscrito | Personajes como hijo directo de fila_superior para centrado exacto (R5-06)
        self.frame_modos = QFrame(frame)
        self.frame_modos.setObjectName("frame_modos")
        self.frame_modos.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.frame_modos.setFixedHeight(28)

        layout_modos = QHBoxLayout(self.frame_modos)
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
        self.frame_modos.adjustSize()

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

    def _reposicionar_selector_modo(self) -> None:
        if not hasattr(self, "fila_superior") or not hasattr(self, "frame_modos"):
            return
        if hasattr(self, "btn_zen"):
            compacto = self.width() < 1000
            texto_esperado = "" if compacto else "Modo Zen  F11"
            if self.btn_zen.text() != texto_esperado:
                self.btn_zen.setText(texto_esperado)
                self.btn_zen.setToolTip("Modo Zen (F11)")
                if compacto:
                    self.btn_zen.setFixedWidth(30)
                else:
                    self.btn_zen.setMinimumWidth(0)
                    self.btn_zen.setMaximumWidth(16777215)
                    self.btn_zen.adjustSize()
        self.frame_modos.adjustSize()
        w = self.fila_superior.width()
        wm = self.frame_modos.width()
        if w <= 0 or wm <= 0:
            return
        x_ideal = round((w - wm) / 2)
        ayuda_rect = self.menu_bar.actionGeometry(self.menu_ayuda.menuAction())
        ancho_menus = (ayuda_rect.right() + 1) if ayuda_rect.isValid() else self.menu_bar.sizeHint().width()
        menu_fin = self.menu_bar.x() + ancho_menus + 6
        zen_ini = (self.btn_zen.x() - wm - 8) if self.btn_zen.isVisible() else (w - wm - 8)
        x = max(menu_fin, min(x_ideal, max(menu_fin, zen_ini)))
        y = (self.fila_superior.height() - self.frame_modos.height()) // 2
        self.frame_modos.move(x, y)
        self.frame_modos.raise_()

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

    def _crear_accion(
        self,
        texto: str,
        receptor,
        atajo: str | QKeySequence.StandardKey | None = None,
        icono: str | None = None,
        color_key: str = "muted",
        checkable: bool = False,
        checked: bool = False,
    ) -> QAction:
        if icono:
            act = QAction(obtener_icono(icono, color=self.paleta[color_key], tamano=16), texto, self)
            act.setProperty("icono_id", icono)
            act.setProperty("icono_color", color_key)
        else:
            act = QAction(texto, self)
        if atajo is not None:
            act.setShortcut(QKeySequence(atajo))
            act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        if checkable:
            act.setCheckable(True)
            act.setChecked(checked)
        act.triggered.connect(receptor)
        return act

    def _poblar_menu_archivo(self, menu: QMenu):
        self.act_nuevo_manuscrito = self._crear_accion(
            "Nuevo manuscrito…", self.nuevo_manuscrito_solicitado.emit, "Ctrl+Shift+N", "ph.file-plus"
        )
        menu.addAction(self.act_nuevo_manuscrito)

        self.act_abrir = self._crear_accion(
            "Abrir…", self.abrir_manuscrito_solicitado.emit, QKeySequence.StandardKey.Open, "ph.folder-open"
        )
        menu.addAction(self.act_abrir)

        self.menu_recientes = menu.addMenu(
            obtener_icono("ph.clock-counter-clockwise", color=self.paleta["muted"], tamano=16),
            "Abrir reciente",
        )
        self.actualizar_recientes([])

        self.act_cerrar_manuscrito = self._crear_accion(
            "Cerrar manuscrito", self.cerrar_manuscrito_solicitado.emit, "Ctrl+W", "ph.x-circle"
        )
        menu.addAction(self.act_cerrar_manuscrito)

        menu.addSeparator()

        self.act_guardar = self._crear_accion(
            "Guardar", self.guardar_solicitado.emit, QKeySequence.StandardKey.Save, "ph.floppy-disk"
        )
        menu.addAction(self.act_guardar)

        self.act_guardar_como = self._crear_accion(
            "Guardar como…", self.guardar_como_solicitado.emit, "Ctrl+Shift+S", "ph.file-arrow-down"
        )
        menu.addAction(self.act_guardar_como)

        self.act_exportar = self._crear_accion(
            "Exportar…", self.exportar_manuscrito.emit, "Ctrl+Shift+E", "ph.export"
        )
        menu.addAction(self.act_exportar)

        menu.addSeparator()

        self.act_propiedades = self._crear_accion(
            "Propiedades del proyecto…", self.propiedades_solicitadas.emit, None, "ph.sliders"
        )
        menu.addAction(self.act_propiedades)

        self.menu_papelera = menu.addMenu("Papelera de capítulos")
        self.menu_papelera.setIcon(obtener_icono("ph.trash", color=self.paleta["muted"], tamano=16))
        self.act_restaurar_papelera = self._crear_accion(
            "Restaurar… (0)", self.restaurar_papelera_solicitado.emit, None, "ph.arrow-counter-clockwise"
        )
        self.act_vaciar_papelera = self._crear_accion(
            "Vaciar papelera…", self.vaciar_papelera_solicitado.emit, None, "ph.trash"
        )
        self.menu_papelera.addAction(self.act_restaurar_papelera)
        self.menu_papelera.addAction(self.act_vaciar_papelera)
        self.actualizar_papelera(0)

        self.act_respaldos = self._crear_accion(
            "Respaldos…", self.respaldos_solicitado.emit, None, "ph.shield-check"
        )
        menu.addAction(self.act_respaldos)

        self.act_restaurar_respaldo = self._crear_accion(
            "Restaurar desde respaldo…", self.restaurar_respaldo_solicitado.emit, None, "ph.arrow-u-up-left"
        )
        menu.addAction(self.act_restaurar_respaldo)

        menu.addSeparator()

        self.act_salir = self._crear_accion(
            "Salir", self.salir_solicitado.emit, "Ctrl+Q", "ph.sign-out"
        )
        menu.addAction(self.act_salir)

    def actualizar_recientes(self, recientes: list[dict]) -> None:
        if not hasattr(self, "menu_recientes"):
            return
        self.menu_recientes.clear()
        entradas = list(recientes or [])[:8]
        if not entradas:
            act_vacio = QAction("Sin proyectos recientes", self)
            act_vacio.setEnabled(False)
            self.menu_recientes.addAction(act_vacio)
        else:
            for item in entradas:
                ruta = str(item.get("ruta") or "")
                titulo = str(item.get("titulo") or Path(ruta).stem or "Sin título")
                existe = bool(ruta and Path(ruta).exists())
                etiqueta = titulo if existe else f"{titulo} (no encontrado)"
                act = self._crear_accion(
                    etiqueta,
                    lambda _=False, r=ruta: self.abrir_reciente_solicitado.emit(r),
                    None,
                    "ph.file-text",
                )
                act.setToolTip(f"{titulo}\n{ruta}")
                act.setEnabled(existe)
                self.menu_recientes.addAction(act)
        self.menu_recientes.addSeparator()
        act_limpiar = self._crear_accion("Limpiar lista", self.limpiar_recientes_solicitado.emit, None, "ph.trash")
        act_limpiar.setEnabled(bool(entradas))
        self.menu_recientes.addAction(act_limpiar)

    def actualizar_papelera(self, cantidad: int) -> None:
        if not hasattr(self, "act_restaurar_papelera"):
            return
        n = max(0, int(cantidad))
        self.act_restaurar_papelera.setText(f"Restaurar… ({n})")
        self.act_restaurar_papelera.setEnabled(n > 0)
        self.act_vaciar_papelera.setEnabled(n > 0)

    def _poblar_menu_editar(self, menu: QMenu):
        self.act_deshacer = self._crear_accion(
            "Deshacer", self.deshacer.emit, QKeySequence.StandardKey.Undo, "ph.arrow-counter-clockwise"
        )
        self.act_deshacer.setEnabled(False)
        menu.addAction(self.act_deshacer)

        self.act_rehacer = self._crear_accion(
            "Rehacer", self.rehacer.emit, QKeySequence.StandardKey.Redo, "ph.arrow-clockwise"
        )
        self.act_rehacer.setEnabled(False)
        menu.addAction(self.act_rehacer)

        menu.addSeparator()

        self.act_cortar = self._crear_accion("Cortar", self.cortar.emit, QKeySequence.StandardKey.Cut, "ph.scissors")
        menu.addAction(self.act_cortar)

        self.act_copiar = self._crear_accion("Copiar", self.copiar.emit, QKeySequence.StandardKey.Copy, "ph.copy")
        menu.addAction(self.act_copiar)

        self.act_pegar = self._crear_accion("Pegar", self.pegar.emit, QKeySequence.StandardKey.Paste, "ph.clipboard-text")
        menu.addAction(self.act_pegar)

        self.act_pegar_sin_formato = self._crear_accion(
            "Pegar sin formato", self.pegar_sin_formato_solicitado.emit, "Ctrl+Shift+V", "ph.clipboard"
        )
        menu.addAction(self.act_pegar_sin_formato)

        self.act_seleccionar_todo = self._crear_accion(
            "Seleccionar todo", self.seleccionar_todo.emit, QKeySequence.StandardKey.SelectAll, "ph.selection-all"
        )
        menu.addAction(self.act_seleccionar_todo)

        self.act_enviar_papelera = self._crear_accion(
            "Enviar capítulo a la papelera", self.enviar_papelera_solicitado.emit, "Ctrl+Delete", "ph.trash"
        )
        menu.addAction(self.act_enviar_papelera)

        menu.addSeparator()

        self.act_buscar = self._crear_accion("Buscar…", self.buscar.emit, QKeySequence.StandardKey.Find, "ph.magnifying-glass")
        menu.addAction(self.act_buscar)

        self.act_reemplazar = self._crear_accion("Reemplazar…", self.reemplazar.emit, "Ctrl+H", "ph.swap")
        menu.addAction(self.act_reemplazar)

    def _poblar_menu_ver(self, menu: QMenu):
        self.act_panel_izq = self._crear_accion(
            "Panel de capítulos", self.toggle_sidebar_izq.emit, None, "ri.layout-left-line", checkable=True, checked=True
        )
        menu.addAction(self.act_panel_izq)

        self.act_panel_der = self._crear_accion(
            "Panel de métricas", self.toggle_sidebar_der.emit, None, "ph.chart-bar", checkable=True, checked=True
        )
        menu.addAction(self.act_panel_der)

        menu.addSeparator()

        self._grupo_ver_modo = QActionGroup(self)
        self._grupo_ver_modo.setExclusive(True)
        self.act_manuscrito = self._crear_accion(
            "Modo Manuscrito", lambda: self._cambiar_modo("manuscrito"), None, "ph.file-text", checkable=True, checked=True
        )
        self.act_personajes = self._crear_accion(
            "Modo Personajes", lambda: self._cambiar_modo("personajes"), None, "ri.git-branch-line", checkable=True, checked=False
        )
        self._grupo_ver_modo.addAction(self.act_manuscrito)
        self._grupo_ver_modo.addAction(self.act_personajes)
        menu.addAction(self.act_manuscrito)
        menu.addAction(self.act_personajes)

        menu.addSeparator()

        modo_pag_guardado = str(
            obtener_settings().value("editor/modo_vista_pagina", "paginas") or "paginas"
        )
        self._grupo_vista_pagina = QActionGroup(self)
        self._grupo_vista_pagina.setExclusive(True)
        self.act_vista_paginas = self._crear_accion(
            "Separado por páginas",
            lambda: self.modo_vista_pagina_cambiado.emit("paginas"),
            None,
            "ph.files",
            checkable=True,
            checked=(modo_pag_guardado == "paginas"),
        )
        self.act_vista_infinito = self._crear_accion(
            "Scroll infinito",
            lambda: self.modo_vista_pagina_cambiado.emit("infinito"),
            None,
            "ph.article",
            checkable=True,
            checked=(modo_pag_guardado == "infinito"),
        )
        self._grupo_vista_pagina.addAction(self.act_vista_paginas)
        self._grupo_vista_pagina.addAction(self.act_vista_infinito)
        menu.addAction(self.act_vista_paginas)
        menu.addAction(self.act_vista_infinito)

        menu.addSeparator()

        self.act_zen = self._crear_accion(
            "Modo Zen", self.toggle_zen.emit, "F11", "ph.moon-stars", checkable=True, checked=False
        )
        menu.addAction(self.act_zen)

    def _poblar_menu_insertar(self, menu: QMenu):
        self.act_img = self._crear_accion("Imagen…", self.insertar_imagen.emit, "Ctrl+Shift+I", "ph.image")
        menu.addAction(self.act_img)

        self.act_sep = self._crear_accion("Separador de escena (* * *)", self.insertar_separador.emit, "Ctrl+Shift+8", "ph.asterisk")
        menu.addAction(self.act_sep)

        self.act_raya = self._crear_accion("Raya de diálogo (—)", self.insertar_raya.emit, "Alt+-", "ph.minus")
        menu.addAction(self.act_raya)

        self.act_salto = self._crear_accion("Salto de página", self.insertar_salto_pagina.emit, "Ctrl+Return", "ph.file-dotted")
        menu.addAction(self.act_salto)

        menu.addSeparator()

        self.act_ocr_insertar = self._crear_accion("Digitalizar cuaderno (OCR)…", self.digitalizar_ocr.emit, None, "ph.camera")
        menu.addAction(self.act_ocr_insertar)

    def _poblar_menu_formato(self, menu: QMenu):
        self.act_b = self._crear_accion("Negrita", lambda: self.btn_bold.toggle(), "Ctrl+B", "ph.text-bolder", checkable=True)
        menu.addAction(self.act_b)

        self.act_i = self._crear_accion("Cursiva", lambda: self.btn_italic.toggle(), "Ctrl+I", "ph.text-italic", checkable=True)
        menu.addAction(self.act_i)

        self.act_u = self._crear_accion("Subrayado", lambda: self.btn_underline.toggle(), "Ctrl+U", "ph.text-underline", checkable=True)
        menu.addAction(self.act_u)

        self.act_s = self._crear_accion("Tachado", lambda: self.btn_strike.toggle(), None, "ph.text-strikethrough", checkable=True)
        menu.addAction(self.act_s)

        menu.addSeparator()

        self._grupo_menu_alineacion = QActionGroup(self)
        self._grupo_menu_alineacion.setExclusive(True)
        self.act_al_izq = self._crear_accion(
            "Alinear a la izquierda", lambda: self.btn_align_left.setChecked(True), "Ctrl+L", "ph.text-align-left", checkable=True, checked=True
        )
        self.act_al_cen = self._crear_accion(
            "Centrar", lambda: self.btn_align_center.setChecked(True), "Ctrl+E", "ph.text-align-center", checkable=True
        )
        self.act_al_der = self._crear_accion(
            "Alinear a la derecha", lambda: self.btn_align_right.setChecked(True), "Ctrl+R", "ph.text-align-right", checkable=True
        )
        self.act_al_jus = self._crear_accion(
            "Justificar", lambda: self.btn_align_justify.setChecked(True), "Ctrl+J", "ph.text-align-justify", checkable=True
        )
        for a in (self.act_al_izq, self.act_al_cen, self.act_al_der, self.act_al_jus):
            self._grupo_menu_alineacion.addAction(a)
            menu.addAction(a)

        menu.addSeparator()

        submenu_estilo = menu.addMenu(
            obtener_icono("ph.list-numbers", color=self.paleta["muted"], tamano=16),
            "Estilo de párrafo",
        )
        self._grupo_menu_estilo = QActionGroup(self)
        self._grupo_menu_estilo.setExclusive(True)
        self._acciones_estilo: dict[str, QAction] = {}
        for idx, nombre_estilo in enumerate(("Párrafo normal", "Título de capítulo", "Subtítulo / escena", "Cita en bloque")):
            act_e = self._crear_accion(
                nombre_estilo,
                lambda _=False, est=nombre_estilo: self.estilo_parrafo_cambiado.emit(est),
                checkable=True,
                checked=(idx == 0),
            )
            self._grupo_menu_estilo.addAction(act_e)
            submenu_estilo.addAction(act_e)
            self._acciones_estilo[nombre_estilo] = act_e

        menu.addSeparator()

        self.act_limpiar = self._crear_accion(
            "Limpiar formato de la selección", self.limpiar_formato_solicitado.emit, None, "ph.eraser"
        )
        menu.addAction(self.act_limpiar)

        self.act_mayusculas = self._crear_accion(
            "Alternar mayúsculas/minúsculas", self.alternar_mayusculas_solicitado.emit, "Ctrl+Shift+K", "ph.text-aa"
        )
        menu.addAction(self.act_mayusculas)

        self.act_comillas = self._crear_accion(
            "Comillas latinas (« »)", self.insertar_comillas_solicitado.emit, "Ctrl+Shift+Q", "ph.quotes"
        )
        menu.addAction(self.act_comillas)

        menu.addSeparator()

        self.act_fuente_libro = self._crear_accion(
            "Fuente del libro…", self.propiedades_solicitadas.emit, None, "ph.text-t"
        )
        menu.addAction(self.act_fuente_libro)

        submenu_inter = menu.addMenu(
            obtener_icono("ph.arrows-down-up", color=self.paleta["muted"], tamano=16),
            "Interlineado",
        )
        self._grupo_menu_inter = QActionGroup(self)
        self._grupo_menu_inter.setExclusive(True)
        self._acciones_interlineado: dict[str, QAction] = {}
        for lbl_i, val_i, atajo_i in [("Simple (1.0)", "1.0", "Ctrl+1"), ("1.5 líneas", "1.5", "Ctrl+5"), ("Doble (2.0)", "2.0", "Ctrl+2")]:
            act_i = self._crear_accion(
                lbl_i,
                lambda _=False, v=val_i: self.combo_interlineado.setCurrentText(v),
                atajo_i,
                checkable=True,
                checked=(val_i == "1.5"),
            )
            self._grupo_menu_inter.addAction(act_i)
            submenu_inter.addAction(act_i)
            self._acciones_interlineado[val_i] = act_i

        self.act_config_pagina_fmt = self._crear_accion(
            "Configuración de página…", self.configuracion_pagina_solicitada.emit, None, "ph.file-dotted"
        )
        menu.addAction(self.act_config_pagina_fmt)

    def _poblar_menu_herramientas(self, menu: QMenu):
        self.act_ocr = self._crear_accion("Digitalizar cuaderno (OCR)…", self.digitalizar_ocr.emit, None, "ph.camera")
        menu.addAction(self.act_ocr)

        menu.addSeparator()

        self.act_preferencias = self._crear_accion("Preferencias…", self.preferencias_solicitadas.emit, "Ctrl+,", "ph.sliders-horizontal")
        menu.addAction(self.act_preferencias)

        self.act_herramientas_lit = self._crear_accion(
            "Herramientas literarias…", self.herramientas_literarias.emit, None, "ri.quill-pen-line"
        )
        menu.addAction(self.act_herramientas_lit)

        act_nombres = self._crear_accion("Generador de nombres", lambda: None, None, "mdi6.card-account-details-outline", "dim")
        act_nombres.setEnabled(False)
        act_nombres.setToolTip("Próximamente")
        menu.addAction(act_nombres)

        self.act_gramatica = self._crear_accion(
            "Revisar gramática",
            self.gramatica_solicitada.emit,
            "F7",
            "ph.check-circle",
        )
        self.act_gramatica.setToolTip("Revisión gramatical en línea con LanguageTool (F7)")
        self.act_gramatica.setVisible(bool(obtener_settings().value("herramientas/lt_activo", False, type=bool)))
        menu.addAction(self.act_gramatica)

    def establecer_gramatica_visible(self, visible: bool):
        if hasattr(self, "act_gramatica"):
            self.act_gramatica.setVisible(bool(visible))

    def _poblar_menu_ayuda(self, menu: QMenu):
        self.act_manual = self._crear_accion("Manual de usuario", self.manual_solicitado.emit, None, "ph.book-open")
        menu.addAction(self.act_manual)

        self.act_atajos = self._crear_accion("Atajos de teclado…", self.atajos_solicitados.emit, None, "ph.keyboard")
        menu.addAction(self.act_atajos)

        self.act_acerca = self._crear_accion("Acerca de Tinta Studio…", self.acerca_de_solicitado.emit, None, "ph.info")
        menu.addAction(self.act_acerca)

    def obtener_acciones_con_atajo(self) -> list[QAction]:
        return [act for act in self.findChildren(QAction) if not act.shortcut().isEmpty()]

    def actualizar_deshacer(self, disponible: bool) -> None:
        self.btn_undo.setEnabled(disponible)
        self.act_deshacer.setEnabled(disponible)
        col = self.paleta["muted"] if disponible else self.paleta["dim"]
        self.btn_undo.setIcon(obtener_icono("ph.arrow-counter-clockwise", color=col, tamano=16))

    def actualizar_rehacer(self, disponible: bool) -> None:
        self.btn_redo.setEnabled(disponible)
        self.act_rehacer.setEnabled(disponible)
        col = self.paleta["muted"] if disponible else self.paleta["dim"]
        self.btn_redo.setIcon(obtener_icono("ph.arrow-clockwise", color=col, tamano=16))

    def _crear_separador_frame(self) -> QFrame:
        sep = QFrame()
        sep.setObjectName("separador_herramientas")
        sep.setFixedSize(1, 22)
        return sep

    def _crear_fila_herramientas(self) -> BarraConOverflow:
        frame = BarraConOverflow(spacing=8, margins=(16, 4, 16, 10))
        frame.setObjectName("top_bar_fila_herramientas")
        frame.setFixedHeight(52)

        self.btn_toggle_izq = self._crear_boton_icono(
            "ri.side-bar-line", "Panel de capítulos", 30, 30
        )
        self.btn_toggle_izq.clicked.connect(self.toggle_sidebar_izq.emit)
        frame.agregar_widget(self.btn_toggle_izq, prioridad_ocultar=0)

        frame.agregar_separador(self._crear_separador_frame())

        self.btn_undo = self._crear_boton_icono("ph.arrow-counter-clockwise", "Deshacer (Ctrl+Z)", 30, 30, color=self.paleta["dim"])
        self.btn_undo.setEnabled(False)
        self.btn_undo.clicked.connect(self.deshacer.emit)
        frame.agregar_widget(self.btn_undo, prioridad_ocultar=0)

        self.btn_redo = self._crear_boton_icono("ph.arrow-clockwise", "Rehacer (Ctrl+Y)", 30, 30, color=self.paleta["dim"])
        self.btn_redo.setEnabled(False)
        self.btn_redo.clicked.connect(self.rehacer.emit)
        frame.agregar_widget(self.btn_redo, prioridad_ocultar=0)

        frame.agregar_separador(self._crear_separador_frame())

        from src.core.theme_manager import fuente_libro_predeterminada

        self.combo_fuente = QFontComboBox()
        self.combo_fuente.setObjectName("combo_fuente")
        self.combo_fuente.setFixedSize(180, 28)
        self.combo_fuente.setCurrentFont(QFont(fuente_libro_predeterminada()))
        self.combo_fuente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_fuente.currentTextChanged.connect(self._al_cambiar_fuente)
        frame.agregar_widget(self.combo_fuente, prioridad_ocultar=0)

        self.combo_tamano = QComboBox()
        self.combo_tamano.setObjectName("combo_tamano")
        self.combo_tamano.setFixedSize(74, 28)
        self.combo_tamano.setEditable(True)
        self.combo_tamano.addItems(["10 pt", "11 pt", "12 pt", "13 pt", "14 pt", "16 pt", "18 pt", "24 pt", "32 pt"])
        self.combo_tamano.setCurrentText("13 pt")
        self.combo_tamano.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_tamano.currentTextChanged.connect(self._al_cambiar_tamano)
        frame.agregar_widget(self.combo_tamano, prioridad_ocultar=1, etiqueta_menu="Tamaño")

        frame.agregar_separador(self._crear_separador_frame())

        self.btn_bold = self._crear_boton_formato("ph.text-bolder", "Negrita (Ctrl+B)", "negrita")
        self.btn_italic = self._crear_boton_formato("ph.text-italic", "Cursiva (Ctrl+I)", "cursiva")
        self.btn_underline = self._crear_boton_formato("ph.text-underline", "Subrayado (Ctrl+U)", "subrayado")
        self.btn_strike = self._crear_boton_formato("ph.text-strikethrough", "Tachado", "tachado")

        frame.agregar_widget(self.btn_bold, prioridad_ocultar=0)
        frame.agregar_widget(self.btn_italic, prioridad_ocultar=0)
        frame.agregar_widget(self.btn_underline, prioridad_ocultar=0)
        frame.agregar_widget(self.btn_strike, prioridad_ocultar=1, etiqueta_menu="Tachado")

        self.grupo_alineacion = QButtonGroup(self)
        self.grupo_alineacion.setExclusive(True)

        self.btn_align_left = self._crear_boton_alineacion("ph.text-align-left", "Izquierda (Ctrl+L)", "left")
        self.btn_align_center = self._crear_boton_alineacion("ph.text-align-center", "Centrado (Ctrl+E)", "center")
        self.btn_align_right = self._crear_boton_alineacion("ph.text-align-right", "Derecha (Ctrl+R)", "right")
        self.btn_align_justify = self._crear_boton_alineacion("ph.text-align-justify", "Justificado (Ctrl+J)", "justify")

        self.btn_align_justify.setChecked(True)
        self.btn_align_justify.setIcon(self.btn_align_justify._icon_checked)

        frame.agregar_separador(self._crear_separador_frame(), dep_der=self.btn_align_left)
        frame.agregar_widget(self.btn_align_left, prioridad_ocultar=3, grupo="alineacion", etiqueta_menu="Alinear a la izquierda")
        frame.agregar_widget(self.btn_align_center, prioridad_ocultar=3, grupo="alineacion", etiqueta_menu="Centrar")
        frame.agregar_widget(self.btn_align_right, prioridad_ocultar=3, grupo="alineacion", etiqueta_menu="Alinear a la derecha")
        frame.agregar_widget(self.btn_align_justify, prioridad_ocultar=3, grupo="alineacion", etiqueta_menu="Justificado")

        lbl_lh = QLabel()
        lbl_lh.setPixmap(obtener_icono("ph.arrows-down-up", color=self.paleta["muted"], tamano=16).pixmap(16, 16))
        lbl_lh.setToolTip("Interlineado")
        self._lbl_lh = lbl_lh
        self.combo_interlineado = QComboBox()
        self.combo_interlineado.setObjectName("combo_interlineado")
        self.combo_interlineado.setFixedSize(76, 28)
        self.combo_interlineado.addItems(["1.0", "1.5", "2.0"])
        self.combo_interlineado.setCurrentText("1.5")
        self.combo_interlineado.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_interlineado.currentTextChanged.connect(self._al_cambiar_interlineado)

        frame.agregar_separador(self._crear_separador_frame(), dep_der=self.combo_interlineado)
        frame.agregar_widget(lbl_lh, prioridad_ocultar=4, grupo="interlineado", poblar_menu=lambda _m: None)
        frame.agregar_widget(self.combo_interlineado, prioridad_ocultar=4, grupo="interlineado", etiqueta_menu="Interlineado")

        self.combo_estilo = QComboBox()
        self.combo_estilo.setObjectName("combo_estilo")
        self.combo_estilo.setFixedSize(150, 28)
        self.combo_estilo.addItems(["Párrafo normal", "Título de capítulo", "Subtítulo / escena", "Cita en bloque"])
        self.combo_estilo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.combo_estilo.currentTextChanged.connect(self.estilo_parrafo_cambiado.emit)
        frame.agregar_widget(self.combo_estilo, prioridad_ocultar=2, etiqueta_menu="Estilo de párrafo")

        self.btn_imagen = QPushButton(" Imagen")
        self.btn_imagen.setObjectName("btn_insert_image")
        self.btn_imagen.setFixedHeight(30)
        self.btn_imagen.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_imagen.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_imagen.setToolTip("Insertar imagen (Ctrl+Shift+I)")
        self.btn_imagen.setIcon(obtener_icono("ph.image", color=self.paleta["blue"], tamano=16))
        self.btn_imagen.setIconSize(QSize(16, 16))
        self.btn_imagen.clicked.connect(self.insertar_imagen.emit)
        frame.agregar_separador(self._crear_separador_frame(), dep_der=self.btn_imagen)
        frame.agregar_widget(self.btn_imagen, prioridad_ocultar=6, etiqueta_menu="Insertar imagen")

        self.btn_separador = QPushButton("* * *")
        self.btn_separador.setObjectName("btn_quick_insert")
        self.btn_separador.setFixedHeight(30)
        self.btn_separador.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_separador.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        from src.core.theme_manager import fuente_libro_predeterminada

        self.btn_separador.setStyleSheet(f"font-family: '{fuente_libro_predeterminada()}'; font-size: 14px; letter-spacing: 3px;")
        self.btn_separador.setToolTip("Separador de escena (Ctrl+Shift+8)")
        self.btn_separador.clicked.connect(self.insertar_separador.emit)
        frame.agregar_widget(self.btn_separador, prioridad_ocultar=7, etiqueta_menu="Separador (* * *)")

        self.btn_raya = QPushButton("—")
        self.btn_raya.setObjectName("btn_quick_insert")
        self.btn_raya.setFixedHeight(30)
        self.btn_raya.setMinimumWidth(34)
        self.btn_raya.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.btn_raya.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        from src.core.theme_manager import fuente_libro_predeterminada

        self.btn_raya.setStyleSheet(f"font-family: '{fuente_libro_predeterminada()}'; font-size: 15px; padding: 0 8px;")
        self.btn_raya.setToolTip("Raya de diálogo (Alt+-)")
        self.btn_raya.clicked.connect(self.insertar_raya.emit)
        frame.agregar_widget(self.btn_raya, prioridad_ocultar=5, grupo="pagina_insercion", etiqueta_menu="Raya de diálogo (—)")

        self.btn_salto = self._crear_boton_icono("ph.file-dotted", "Salto de página (Ctrl+Enter)", 30, 30)
        self.btn_salto.clicked.connect(self.insertar_salto_pagina.emit)
        frame.agregar_widget(self.btn_salto, prioridad_ocultar=5, grupo="pagina_insercion", etiqueta_menu="Salto de página")

        frame.agregar_stretch(1)

        self.btn_buscar = self._crear_boton_icono("ph.magnifying-glass", "Buscar (Ctrl+F)", 30, 30)
        self.btn_buscar.clicked.connect(self.buscar.emit)
        frame.agregar_widget(self.btn_buscar, prioridad_ocultar=0, al_final=True)

        self.btn_toggle_der = self._crear_boton_icono("ri.layout-right-line", "Panel de métricas", 30, 30)
        self.btn_toggle_der.clicked.connect(self.toggle_sidebar_der.emit)
        frame.agregar_widget(self.btn_toggle_der, prioridad_ocultar=0, al_final=True)

        return frame

    def _crear_boton_icono(self, id_icono: str, tip: str, w: int = 30, h: int = 30, color: str = None) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("btn_icon_tool")
        btn._icono_id = id_icono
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
        btn._icono_id = id_icono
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
        btn._icono_id = id_icono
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
            if hasattr(self, "act_manuscrito"):
                self.act_manuscrito.setChecked(True)
            self.btn_modo_manuscrito.setIcon(obtener_icono("ph.file-text", color=self.paleta["gold"], tamano=14))
            self.btn_modo_personajes.setIcon(obtener_icono("ri.git-branch-line", color=self.paleta["muted"], tamano=14))
        else:
            self.btn_modo_manuscrito.setChecked(False)
            self.btn_modo_personajes.setChecked(True)
            if hasattr(self, "act_personajes"):
                self.act_personajes.setChecked(True)
            self.btn_modo_manuscrito.setIcon(obtener_icono("ph.file-text", color=self.paleta["muted"], tamano=14))
            self.btn_modo_personajes.setIcon(obtener_icono("ri.git-branch-line", color=self.paleta["gold"], tamano=14))
        self.modo_cambiado.emit(modo)

    def set_modo_zen(self, activo: bool):
        self.btn_zen.setChecked(activo)
        if hasattr(self, "act_zen"):
            with QSignalBlocker(self.act_zen):
                self.act_zen.setChecked(activo)
        color_icono = self.paleta["gold"] if activo else self.paleta["text"]
        self.btn_zen.setIcon(obtener_icono("ph.moon-stars", color=color_icono, tamano=14))
        self.fila_herramientas.setVisible((not activo) and self.btn_modo_manuscrito.isChecked())
        if self._barra_personajes_externa is not None:
            self._barra_personajes_externa.setVisible((not activo) and self.btn_modo_personajes.isChecked())

    def _etiqueta_fuente(self, fuente: str) -> str:
        from PySide6.QtGui import QFontDatabase
        from src.core.theme_manager import fuente_libro_predeterminada

        f = (fuente or fuente_libro_predeterminada()).strip()
        if f and f not in QFontDatabase.families():
            return f"{f} (no instalada)"
        return f

    def _aplicar_texto_fuente(self, fuente: str) -> None:
        from PySide6.QtGui import QFontMetrics
        etiq = self._etiqueta_fuente(fuente)
        self.combo_fuente.setToolTip(etiq)
        fm = QFontMetrics(self.combo_fuente.font())
        elidida = fm.elidedText(etiq, Qt.TextElideMode.ElideRight, 146)
        self.combo_fuente.setEditText(elidida)
        if self.combo_fuente.lineEdit() is not None:
            self.combo_fuente.lineEdit().setCursorPosition(0)

    def _al_cambiar_fuente(self, texto: str):
        limpio = (texto or "").replace(" (no instalada)", "").strip()
        if limpio and not limpio.endswith("…"):
            self.combo_fuente.setToolTip(self._etiqueta_fuente(limpio))
            self.fuente_cambiada.emit(limpio)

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
            from src.core.theme_manager import fuente_libro_predeterminada

            f_def = fuente or fuente_libro_predeterminada()
            idx_f = self.combo_fuente.findText(f_def, Qt.MatchFlag.MatchExactly)
            if idx_f >= 0:
                self.combo_fuente.setCurrentIndex(idx_f)
                self.combo_fuente.setToolTip(f_def)
            else:
                self._aplicar_texto_fuente(f_def)
            idx_t = self.combo_tamano.findText(f"{int(tamano or 13)} pt")
            if idx_t >= 0:
                self.combo_tamano.setCurrentIndex(idx_t)
            lh_str = f"{float(interlineado or 1.5):.1f}"
            idx_l = self.combo_interlineado.findText(lh_str)
            if idx_l >= 0:
                self.combo_interlineado.setCurrentIndex(idx_l)
            if hasattr(self, "_acciones_interlineado") and lh_str in self._acciones_interlineado:
                with QSignalBlocker(self._acciones_interlineado[lh_str]):
                    self._acciones_interlineado[lh_str].setChecked(True)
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
                (self.btn_bold, self.act_b, "negrita"),
                (self.btn_italic, self.act_i, "cursiva"),
                (self.btn_underline, self.act_u, "subrayado"),
                (self.btn_strike, self.act_s, "tachado"),
            )
            for btn, act, clave in botones_fmt:
                activo = bool(datos.get(clave, False))
                btn.setChecked(activo)
                btn.setIcon(btn._icon_checked if btn.isChecked() else btn._icon_normal)
                with QSignalBlocker(act):
                    act.setChecked(activo)

            alineacion = datos.get("alineacion", "left")
            mapa_alineacion = {
                "left": (self.btn_align_left, self.act_al_izq),
                "center": (self.btn_align_center, self.act_al_cen),
                "right": (self.btn_align_right, self.act_al_der),
                "justify": (self.btn_align_justify, self.act_al_jus),
            }
            btn_objetivo, act_objetivo = mapa_alineacion.get(alineacion, (self.btn_align_left, self.act_al_izq))
            btn_objetivo.setChecked(True)
            for btn_al, act_al in mapa_alineacion.values():
                btn_al.setIcon(btn_al._icon_checked if btn_al.isChecked() else btn_al._icon_normal)
                with QSignalBlocker(act_al):
                    act_al.setChecked(act_al is act_objetivo)

            from src.core.theme_manager import fuente_libro_predeterminada

            fuente = datos.get("fuente") or fuente_libro_predeterminada()
            if not fuente:
                self.combo_fuente.setCurrentIndex(-1)
                self.combo_fuente.setEditText("")
            else:
                idx_f = self.combo_fuente.findText(fuente, Qt.MatchFlag.MatchExactly)
                if idx_f >= 0:
                    self.combo_fuente.setCurrentIndex(idx_f)
                    self.combo_fuente.setToolTip(fuente)
                else:
                    self._aplicar_texto_fuente(fuente)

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
                if hasattr(self, "_acciones_interlineado") and lh_str in self._acciones_interlineado:
                    with QSignalBlocker(self._acciones_interlineado[lh_str]):
                        self._acciones_interlineado[lh_str].setChecked(True)

            if "estilo_parrafo" in datos:
                est = datos["estilo_parrafo"]
                idx_e = self.combo_estilo.findText(est)
                if idx_e >= 0:
                    self.combo_estilo.setCurrentIndex(idx_e)
                if hasattr(self, "_acciones_estilo") and est in self._acciones_estilo:
                    with QSignalBlocker(self._acciones_estilo[est]):
                        self._acciones_estilo[est].setChecked(True)
        finally:
            del bloqueos
