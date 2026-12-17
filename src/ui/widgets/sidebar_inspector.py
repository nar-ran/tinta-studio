from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QProgressBar, QTextEdit
)
from PySide6.QtCore import Qt, Signal, QSignalBlocker


class SidebarInspector(QFrame):
    notas_cambiadas = Signal(str)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("sidebar_inspector")
        self.setFixedWidth(250)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        bloque_meta = self._crear_bloque_meta()
        bloque_notas = self._crear_bloque_notas()

        layout.addWidget(bloque_meta)
        layout.addWidget(bloque_notas)
        layout.addStretch(1)

    def _crear_bloque_meta(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        lbl_seccion = QLabel("META · NOVELA")
        lbl_seccion.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_seccion)

        self.lbl_conteo_meta = QLabel("0 / 60.000")
        self.lbl_conteo_meta.setObjectName("inspector_conteo_grande")
        layout.addWidget(self.lbl_conteo_meta)

        self.barra_meta = QProgressBar()
        self.barra_meta.setObjectName("inspector_barra_progreso")
        self.barra_meta.setFixedHeight(6)
        self.barra_meta.setTextVisible(False)
        self.barra_meta.setRange(0, 60000)
        self.barra_meta.setValue(0)
        layout.addWidget(self.barra_meta)

        self.lbl_porcentaje = QLabel("0 % · Hoy +0 palabras")
        self.lbl_porcentaje.setObjectName("inspector_texto_secundario")
        layout.addWidget(self.lbl_porcentaje)

        return frame

    def _crear_bloque_notas(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        lbl_seccion = QLabel("NOTAS DE ESCENA")
        lbl_seccion.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_seccion)

        self.input_notas = QTextEdit()
        self.input_notas.setObjectName("inspector_input_notas")
        self.input_notas.setPlaceholderText("Anotaciones, ideas o recordatorios para este capítulo...")
        self.input_notas.setFixedHeight(120)
        self.input_notas.textChanged.connect(lambda: self.notas_cambiadas.emit(self.input_notas.toPlainText()))
        layout.addWidget(self.input_notas)

        return frame

    def establecer_notas(self, texto: str):
        with QSignalBlocker(self.input_notas):
            self.input_notas.setPlainText(texto or "")

    def actualizar_metricas(self, palabras_actuales: int, meta: int):
        self.lbl_conteo_meta.setText(f"{palabras_actuales:,} / {meta:,}".replace(",", "."))
        self.barra_meta.setRange(0, max(meta, 1))
        self.barra_meta.setValue(min(palabras_actuales, meta))
        pct = int((palabras_actuales / max(meta, 1)) * 100)
        self.lbl_porcentaje.setText(f"{pct} % · Meta del manuscrito")
