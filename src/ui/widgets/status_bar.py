from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel
from PySide6.QtCore import Qt
from src.core.icon_manager import obtener_icono


class StatusBar(QFrame):
    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("status_bar")
        self.setFixedHeight(26)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(10)

        self.lbl_capitulo = QLabel("Capítulo activo · 0 palabras")
        self.lbl_capitulo.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_capitulo)

        layout.addWidget(self._crear_separador())

        self.lbl_total = QLabel("Total: 0 palabras")
        self.lbl_total.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_total)

        layout.addWidget(self._crear_separador())

        self.lbl_fuente = QLabel("Fuente: Georgia 12 pt")
        self.lbl_fuente.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_fuente)

        layout.addStretch(1)

        self.lbl_guardado = QLabel("Guardado OK")
        self.lbl_guardado.setObjectName("status_bar_guardado")
        layout.addWidget(self.lbl_guardado)

    def _crear_separador(self) -> QLabel:
        lbl = QLabel("|")
        lbl.setObjectName("status_bar_separador")
        return lbl

    def actualizar_conteo(self, capitulo_palabras: int, total_palabras: int):
        self.lbl_capitulo.setText(f"Capítulo activo · {capitulo_palabras:,} palabras".replace(",", "."))
        self.lbl_total.setText(f"Total: {total_palabras:,} palabras".replace(",", "."))
