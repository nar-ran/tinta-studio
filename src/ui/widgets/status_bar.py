from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor
from src.core.icon_manager import obtener_icono
from src.core.theme_manager import obtener_paleta


class StatusBar(QFrame):
    sprint_clickeado = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("status_bar")
        self.setFixedHeight(28)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(0)

        self.capitulo_nombre = "Cap. I"
        self.fuente_actual = "Georgia"
        self.tamano_actual = 13
        self.lh_actual = 2.0

        self.lbl_capitulo = QLabel("Cap. I · 0 palabras")
        self.lbl_capitulo.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_capitulo)

        layout.addWidget(self._crear_separador())

        self.lbl_total = QLabel("Total: 0 palabras")
        self.lbl_total.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_total)

        layout.addWidget(self._crear_separador())

        self.lbl_fuente = QLabel("Fuente: Georgia 13 pt")
        self.lbl_fuente.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_fuente)

        layout.addWidget(self._crear_separador())

        self.lbl_interlineado = QLabel("Interlineado: 2")
        self.lbl_interlineado.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_interlineado)

        layout.addWidget(self._crear_separador())

        self.lbl_paginas = QLabel("Pág. ≈ 1 de 1")
        self.lbl_paginas.setObjectName("status_bar_texto")
        layout.addWidget(self.lbl_paginas)

        layout.addStretch(1)

        self.frame_sprint = QFrame()
        self.frame_sprint.setObjectName("status_bar_sprint")
        self.frame_sprint.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout_sprint = QHBoxLayout(self.frame_sprint)
        layout_sprint.setContentsMargins(0, 0, 16, 0)
        layout_sprint.setSpacing(5)

        self.icon_sprint = QLabel()
        self.icon_sprint.setPixmap(obtener_icono("ph.timer", color=self.paleta["gold"], tamano=13).pixmap(13, 13))
        self.lbl_sprint_texto = QLabel("Sprint 18:42 · 312/500")
        self.lbl_sprint_texto.setObjectName("status_bar_sprint_texto")
        layout_sprint.addWidget(self.icon_sprint)
        layout_sprint.addWidget(self.lbl_sprint_texto)
        layout.addWidget(self.frame_sprint)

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

    def _crear_separador(self) -> QLabel:
        lbl = QLabel("|")
        lbl.setObjectName("status_bar_separador")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return lbl

    def mousePressEvent(self, event):
        child = self.childAt(event.pos())
        if child and (child == self.frame_sprint or child == self.lbl_sprint_texto or child == self.icon_sprint):
            self.sprint_clickeado.emit()
        super().mousePressEvent(event)

    def actualizar_conteo(self, capitulo_palabras: int, total_palabras: int, capitulo_nombre: str = None):
        if capitulo_nombre:
            self.capitulo_nombre = capitulo_nombre
        
        str_cap = f"{capitulo_palabras:,}".replace(",", ".")
        str_tot = f"{total_palabras:,}".replace(",", ".")
        
        self.lbl_capitulo.setText(f"{self.capitulo_nombre} · {str_cap} palabras")
        self.lbl_total.setText(f"Total: {str_tot} palabras")

    def actualizar_paginacion(self, pag_actual: int, total_paginas: int, formato: str = None):
        texto = f"Pág. {pag_actual} de {total_paginas}"
        if formato:
            texto += f" ({formato})"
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
        self.lbl_sprint_texto.setText(f"Sprint {tiempo_str} · {palabras}/{meta}")

    def actualizar_estado_guardado(self, guardado: bool, hora: str = None, error: str = None):
        if error:
            self.icon_guardado.setPixmap(obtener_icono("ph.warning-circle", color=self.paleta["red"], tamano=13).pixmap(13, 13))
            self.lbl_guardado_texto.setStyleSheet(f"color: {self.paleta['red']};")
            self.lbl_guardado_texto.setText("Error al guardar")
            self.frame_guardado.setToolTip(error)
        elif guardado:
            self.icon_guardado.setPixmap(obtener_icono("ph.check-circle", color=self.paleta["green"], tamano=13).pixmap(13, 13))
            self.lbl_guardado_texto.setStyleSheet("")
            texto = f"Guardado OK · {hora}" if hora else "Guardado OK"
            self.lbl_guardado_texto.setText(texto)
            self.frame_guardado.setToolTip("")
        else:
            self.icon_guardado.setPixmap(obtener_icono("ph.circle", color=self.paleta["muted"], tamano=13).pixmap(13, 13))
            self.lbl_guardado_texto.setStyleSheet("")
            self.lbl_guardado_texto.setText("Sin guardar")
            self.frame_guardado.setToolTip("")
