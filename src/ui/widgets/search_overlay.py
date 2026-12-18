from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLineEdit, QPushButton,
    QLabel, QCheckBox, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtGui import QCursor, QColor, QKeySequence, QShortcut

from src.core.icon_manager import obtener_icono
from src.core.theme_manager import obtener_paleta


class SearchOverlay(QFrame):
    buscar_cambiado = Signal()
    siguiente_solicitado = Signal()
    anterior_solicitado = Signal()
    reemplazar_solicitado = Signal(str)
    reemplazar_todo_solicitado = Signal(str)
    cerrar_solicitado = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self._modo_reemplazo = False

        self.setObjectName("SearchOverlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(470)

        sombra = QGraphicsDropShadowEffect(self)
        sombra.setBlurRadius(24)
        sombra.setOffset(0, 6)
        sombra.setColor(QColor(0, 0, 0, 55))
        self.setGraphicsEffect(sombra)

        self._inicializar_ui()
        self._aplicar_estilo()

        QShortcut(QKeySequence("Escape"), self, activated=self.cerrar_solicitado.emit)

    def _inicializar_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        # Fila 1: Búsqueda
        fila_buscar = QHBoxLayout()
        fila_buscar.setSpacing(6)

        self.btn_expandir = QPushButton()
        self.btn_expandir.setObjectName("search_btn_icon")
        self.btn_expandir.setFixedSize(22, 26)
        self.btn_expandir.setToolTip("Mostrar u ocultar reemplazar (Ctrl+H)")
        self.btn_expandir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_expandir.setIcon(obtener_icono("ph.caret-right", color=self.paleta["muted"], tamano=13))
        self.btn_expandir.setIconSize(QSize(13, 13))
        self.btn_expandir.clicked.connect(self.alternar_reemplazo)
        fila_buscar.addWidget(self.btn_expandir)

        lbl_lupa = QLabel()
        lbl_lupa.setPixmap(obtener_icono("ph.magnifying-glass", color=self.paleta["muted"], tamano=15).pixmap(15, 15))
        fila_buscar.addWidget(lbl_lupa)

        self.input_buscar = QLineEdit()
        self.input_buscar.setObjectName("input_buscar")
        self.input_buscar.setPlaceholderText("Buscar en el texto…")
        self.input_buscar.setFixedHeight(26)
        self.input_buscar.textChanged.connect(lambda _: self.buscar_cambiado.emit())
        self.input_buscar.returnPressed.connect(self._on_enter_buscar)
        fila_buscar.addWidget(self.input_buscar, 1)

        self.btn_anterior = QPushButton()
        self.btn_anterior.setObjectName("search_btn_nav")
        self.btn_anterior.setFixedSize(26, 26)
        self.btn_anterior.setToolTip("Coincidencia anterior (Shift+Enter)")
        self.btn_anterior.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_anterior.setIcon(obtener_icono("ph.caret-left", color=self.paleta["text"], tamano=13))
        self.btn_anterior.setIconSize(QSize(13, 13))
        self.btn_anterior.clicked.connect(self.anterior_solicitado.emit)
        fila_buscar.addWidget(self.btn_anterior)

        self.btn_siguiente = QPushButton()
        self.btn_siguiente.setObjectName("search_btn_nav")
        self.btn_siguiente.setFixedSize(26, 26)
        self.btn_siguiente.setToolTip("Siguiente coincidencia (Enter)")
        self.btn_siguiente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_siguiente.setIcon(obtener_icono("ph.caret-right", color=self.paleta["text"], tamano=13))
        self.btn_siguiente.setIconSize(QSize(13, 13))
        self.btn_siguiente.clicked.connect(self.siguiente_solicitado.emit)
        fila_buscar.addWidget(self.btn_siguiente)

        self.lbl_contador = QLabel("0 de 0")
        self.lbl_contador.setObjectName("lbl_contador")
        self.lbl_contador.setMinimumWidth(46)
        self.lbl_contador.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fila_buscar.addWidget(self.lbl_contador)

        self.btn_cerrar = QPushButton()
        self.btn_cerrar.setObjectName("search_btn_icon")
        self.btn_cerrar.setFixedSize(26, 26)
        self.btn_cerrar.setToolTip("Cerrar (Esc)")
        self.btn_cerrar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cerrar.setIcon(obtener_icono("ph.x", color=self.paleta["muted"], tamano=14))
        self.btn_cerrar.setIconSize(QSize(14, 14))
        self.btn_cerrar.clicked.connect(self.cerrar_solicitado.emit)
        fila_buscar.addWidget(self.btn_cerrar)

        layout.addLayout(fila_buscar)

        # Panel colapsable de reemplazo y opciones
        self.panel_reemplazo = QFrame()
        self.panel_reemplazo.setObjectName("panel_reemplazo")
        rep_layout = QVBoxLayout(self.panel_reemplazo)
        rep_layout.setContentsMargins(0, 0, 0, 0)
        rep_layout.setSpacing(8)

        fila_reemplazar = QHBoxLayout()
        fila_reemplazar.setContentsMargins(28, 0, 0, 0)
        fila_reemplazar.setSpacing(6)

        lbl_rep = QLabel()
        lbl_rep.setPixmap(obtener_icono("ph.arrows-clockwise", color=self.paleta["muted"], tamano=15).pixmap(15, 15))
        fila_reemplazar.addWidget(lbl_rep)

        self.input_reemplazar = QLineEdit()
        self.input_reemplazar.setObjectName("input_reemplazar")
        self.input_reemplazar.setPlaceholderText("Reemplazar con…")
        self.input_reemplazar.setFixedHeight(26)
        fila_reemplazar.addWidget(self.input_reemplazar, 1)

        self.btn_reemplazar = QPushButton("Reemplazar")
        self.btn_reemplazar.setObjectName("search_btn_reemplazar")
        self.btn_reemplazar.setFixedHeight(26)
        self.btn_reemplazar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_reemplazar.clicked.connect(
            lambda: self.reemplazar_solicitado.emit(self.input_reemplazar.text())
        )
        fila_reemplazar.addWidget(self.btn_reemplazar)

        self.btn_reemplazar_todo = QPushButton("Reemplazar todo")
        self.btn_reemplazar_todo.setObjectName("search_btn_reemplazar_todo")
        self.btn_reemplazar_todo.setFixedHeight(26)
        self.btn_reemplazar_todo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_reemplazar_todo.clicked.connect(
            lambda: self.reemplazar_todo_solicitado.emit(self.input_reemplazar.text())
        )
        fila_reemplazar.addWidget(self.btn_reemplazar_todo)

        rep_layout.addLayout(fila_reemplazar)

        self.panel_reemplazo.hide()
        layout.addWidget(self.panel_reemplazo)

        fila_opciones = QGridLayout()
        fila_opciones.setContentsMargins(28, 0, 0, 0)
        fila_opciones.setHorizontalSpacing(14)
        fila_opciones.setVerticalSpacing(4)

        self.chk_mayusculas = QCheckBox("Coincidir mayúsculas")
        self.chk_mayusculas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.chk_mayusculas.toggled.connect(lambda _: self.buscar_cambiado.emit())
        fila_opciones.addWidget(self.chk_mayusculas, 0, 0)

        self.chk_palabras_completas = QCheckBox("Solo palabras completas")
        self.chk_palabras_completas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.chk_palabras_completas.toggled.connect(lambda _: self.buscar_cambiado.emit())
        fila_opciones.addWidget(self.chk_palabras_completas, 0, 1)

        self.chk_todo_manuscrito = QCheckBox("Todo el manuscrito")
        self.chk_todo_manuscrito.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.chk_todo_manuscrito.toggled.connect(lambda _: self.buscar_cambiado.emit())
        fila_opciones.addWidget(self.chk_todo_manuscrito, 1, 0, 1, 2)

        layout.addLayout(fila_opciones)

        self.adjustSize()

    def _on_enter_buscar(self):
        from PySide6.QtWidgets import QApplication
        if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.anterior_solicitado.emit()
        else:
            self.siguiente_solicitado.emit()

    def modo_reemplazo(self) -> bool:
        return self._modo_reemplazo

    def alternar_reemplazo(self):
        self.set_modo_reemplazo(not self._modo_reemplazo)

    def set_modo_reemplazo(self, activo: bool):
        self._modo_reemplazo = activo
        self.panel_reemplazo.setVisible(activo)
        icono = "ph.caret-down" if activo else "ph.caret-right"
        self.btn_expandir.setIcon(obtener_icono(icono, color=self.paleta["muted"], tamano=13))
        self.adjustSize()

    def actualizar_contador(self, actual: int, total: int, sufijo: str = ""):
        if total == 0:
            self.lbl_contador.setText("0 de 0")
        elif sufijo:
            self.lbl_contador.setText(f"{actual} de {total} · {sufijo}")
        else:
            self.lbl_contador.setText(f"{actual} de {total}")

    def obtener_texto_busqueda(self) -> str:
        return self.input_buscar.text()

    def obtener_opciones(self) -> tuple[bool, bool]:
        return self.chk_mayusculas.isChecked(), self.chk_palabras_completas.isChecked()

    def _aplicar_estilo(self):
        t = self.paleta
        self.setStyleSheet(f"""
            #SearchOverlay {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #input_buscar {{
                background-color: {t['bg']};
                border: 1px solid {t['gold']};
                border-radius: 4px;
                padding: 0 8px;
                color: {t['head']};
                font-size: 12.5px;
            }}
            #input_reemplazar {{
                background-color: {t['bg']};
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 8px;
                color: {t['head']};
                font-size: 12.5px;
            }}
            #input_reemplazar:focus {{
                border-color: {t['gold']};
            }}
            #search_btn_nav {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
            }}
            #search_btn_nav:hover {{
                background-color: {t['hover']};
            }}
            #search_btn_icon {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }}
            #search_btn_icon:hover {{
                background-color: {t['hover']};
            }}
            #lbl_contador {{
                color: {t['muted']};
                font-size: 12px;
            }}
            #search_btn_reemplazar {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 8px;
                color: {t['text']};
                font-size: 12px;
            }}
            #search_btn_reemplazar:hover {{
                background-color: {t['hover']};
            }}
            #search_btn_reemplazar_todo {{
                background-color: {t['blue']};
                border: none;
                border-radius: 4px;
                padding: 0 8px;
                color: {t['on']};
                font-size: 12px;
                font-weight: 500;
            }}
            #search_btn_reemplazar_todo:hover {{
                opacity: 0.9;
            }}
            QCheckBox {{
                color: {t['muted']};
                font-size: 12px;
                spacing: 6px;
            }}
        """)
