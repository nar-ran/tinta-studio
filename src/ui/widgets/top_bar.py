from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QMenuBar, QMenu
)
from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtGui import QCursor
from src.core.icon_manager import obtener_icono
from src.core.theme_manager import obtener_paleta


class TopBar(QFrame):
    toggle_sidebar_izq = Signal()
    toggle_sidebar_der = Signal()
    toggle_zen = Signal()
    modo_cambiado = Signal(str)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("top_bar")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        fila_superior = self._crear_fila_superior()
        fila_herramientas = self._crear_fila_herramientas()

        layout.addWidget(fila_superior)
        layout.addWidget(fila_herramientas)

    def _crear_fila_superior(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("top_bar_fila_superior")
        frame.setFixedHeight(34)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(8, 0, 10, 0)
        layout.setSpacing(6)

        self.menubar = QMenuBar(frame)
        self.menu_archivo = self.menubar.addMenu("Archivo")
        self.menu_editar = self.menubar.addMenu("Editar")
        self.menu_ver = self.menubar.addMenu("Ver")
        self.menu_insertar = self.menubar.addMenu("Insertar")
        self.menu_formato = self.menubar.addMenu("Formato")
        self.menu_herramientas = self.menubar.addMenu("Herramientas")
        self.menu_ayuda = self.menubar.addMenu("Ayuda")
        layout.addWidget(self.menubar)

        frame_modos = QFrame()
        frame_modos.setObjectName("frame_modos")
        layout_modos = QHBoxLayout(frame_modos)
        layout_modos.setContentsMargins(2, 2, 2, 2)
        layout_modos.setSpacing(4)

        self.btn_modo_manuscrito = QPushButton("Manuscrito")
        self.btn_modo_manuscrito.setObjectName("btn_modo_manuscrito")
        self.btn_modo_manuscrito.setCheckable(True)
        self.btn_modo_manuscrito.setChecked(True)
        self.btn_modo_manuscrito.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_modo_manuscrito.setIcon(obtener_icono("book-open-text", tamano=14))
        self.btn_modo_manuscrito.clicked.connect(lambda: self._cambiar_modo("manuscrito"))

        self.btn_modo_personajes = QPushButton("Personajes")
        self.btn_modo_personajes.setObjectName("btn_modo_personajes")
        self.btn_modo_personajes.setCheckable(True)
        self.btn_modo_personajes.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_modo_personajes.setIcon(obtener_icono("feather", tamano=14))
        self.btn_modo_personajes.clicked.connect(lambda: self._cambiar_modo("personajes"))

        layout_modos.addWidget(self.btn_modo_manuscrito)
        layout_modos.addWidget(self.btn_modo_personajes)
        layout.addWidget(frame_modos)

        layout.addStretch(1)

        self.btn_zen = QPushButton("Modo Zen  F11")
        self.btn_zen.setObjectName("btn_zen")
        self.btn_zen.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_zen.setIcon(obtener_icono("feather", tamano=13))
        self.btn_zen.clicked.connect(self.toggle_zen.emit)
        layout.addWidget(self.btn_zen)

        return frame

    def _crear_fila_herramientas(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("top_bar_fila_herramientas")
        frame.setFixedHeight(40)

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(4)

        self.btn_toggle_izq = QPushButton()
        self.btn_toggle_izq.setObjectName("btn_icon_tool")
        self.btn_toggle_izq.setFixedSize(28, 28)
        self.btn_toggle_izq.setToolTip("Mostrar/Ocultar panel de capítulos")
        self.btn_toggle_izq.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_toggle_izq.setIcon(obtener_icono("folder-open", tamano=15))
        self.btn_toggle_izq.clicked.connect(self.toggle_sidebar_izq.emit)
        layout.addWidget(self.btn_toggle_izq)

        self._agregar_separador(layout)

        self.btn_undo = QPushButton()
        self.btn_undo.setObjectName("btn_icon_tool")
        self.btn_undo.setFixedSize(28, 28)
        self.btn_undo.setToolTip("Deshacer (Ctrl+Z)")
        self.btn_undo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_undo.setIcon(obtener_icono("scroll", tamano=15))
        layout.addWidget(self.btn_undo)

        self.btn_redo = QPushButton()
        self.btn_redo.setObjectName("btn_icon_tool")
        self.btn_redo.setFixedSize(28, 28)
        self.btn_redo.setToolTip("Rehacer (Ctrl+Y)")
        self.btn_redo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_redo.setIcon(obtener_icono("scroll", tamano=15))
        layout.addWidget(self.btn_redo)

        self._agregar_separador(layout)

        self.combo_fuente = QComboBox()
        self.combo_fuente.setObjectName("combo_fuente")
        self.combo_fuente.setFixedWidth(130)
        self.combo_fuente.addItems(["Georgia", "Times New Roman", "Palatino", "Garamond", "Segoe UI"])
        self.combo_fuente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.combo_fuente)

        self.combo_tamano = QComboBox()
        self.combo_tamano.setObjectName("combo_tamano")
        self.combo_tamano.setFixedWidth(70)
        self.combo_tamano.addItems(["10 pt", "11 pt", "12 pt", "13 pt", "14 pt", "16 pt", "18 pt"])
        self.combo_tamano.setCurrentText("12 pt")
        self.combo_tamano.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.combo_tamano)

        self._agregar_separador(layout)

        self.btn_bold = QPushButton("B")
        self.btn_bold.setObjectName("btn_fmt")
        self.btn_bold.setFixedSize(26, 26)
        self.btn_bold.setCheckable(True)
        self.btn_bold.setStyleSheet("font-weight: bold;")
        self.btn_bold.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.btn_bold)

        self.btn_italic = QPushButton("I")
        self.btn_italic.setObjectName("btn_fmt")
        self.btn_italic.setFixedSize(26, 26)
        self.btn_italic.setCheckable(True)
        self.btn_italic.setStyleSheet("font-style: italic; font-family: 'Georgia', serif;")
        self.btn_italic.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.btn_italic)

        self.btn_underline = QPushButton("U")
        self.btn_underline.setObjectName("btn_fmt")
        self.btn_underline.setFixedSize(26, 26)
        self.btn_underline.setCheckable(True)
        self.btn_underline.setStyleSheet("text-decoration: underline;")
        self.btn_underline.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.btn_underline)

        self._agregar_separador(layout)

        self.combo_estilo = QComboBox()
        self.combo_estilo.setObjectName("combo_estilo")
        self.combo_estilo.setFixedWidth(135)
        self.combo_estilo.addItems(["Párrafo normal", "Título de capítulo", "Subtítulo / escena", "Cita en bloque"])
        self.combo_estilo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.combo_estilo)

        self.btn_separador = QPushButton("* * *")
        self.btn_separador.setObjectName("btn_quick_insert")
        self.btn_separador.setToolTip("Insertar separador de escena (* * *)")
        self.btn_separador.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.btn_separador)

        self.btn_raya = QPushButton("—")
        self.btn_raya.setObjectName("btn_quick_insert")
        self.btn_raya.setFixedWidth(28)
        self.btn_raya.setToolTip("Insertar raya de diálogo (—)")
        self.btn_raya.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout.addWidget(self.btn_raya)

        layout.addStretch(1)

        self.btn_buscar = QPushButton()
        self.btn_buscar.setObjectName("btn_icon_tool")
        self.btn_buscar.setFixedSize(28, 28)
        self.btn_buscar.setToolTip("Buscar y reemplazar (Ctrl+F)")
        self.btn_buscar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_buscar.setIcon(obtener_icono("scroll", tamano=14))
        layout.addWidget(self.btn_buscar)

        self.btn_toggle_der = QPushButton()
        self.btn_toggle_der.setObjectName("btn_icon_tool")
        self.btn_toggle_der.setFixedSize(28, 28)
        self.btn_toggle_der.setToolTip("Mostrar/Ocultar panel de métricas e inspector")
        self.btn_toggle_der.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_toggle_der.setIcon(obtener_icono("info", tamano=15))
        self.btn_toggle_der.clicked.connect(self.toggle_sidebar_der.emit)
        layout.addWidget(self.btn_toggle_der)

        return frame

    def _agregar_separador(self, layout: QHBoxLayout):
        sep = QFrame()
        sep.setObjectName("separador_herramientas")
        sep.setFixedSize(1, 18)
        layout.addWidget(sep)

    def _cambiar_modo(self, modo: str):
        if modo == "manuscrito":
            self.btn_modo_manuscrito.setChecked(True)
            self.btn_modo_personajes.setChecked(False)
        else:
            self.btn_modo_manuscrito.setChecked(False)
            self.btn_modo_personajes.setChecked(True)
        self.modo_cambiado.emit(modo)
