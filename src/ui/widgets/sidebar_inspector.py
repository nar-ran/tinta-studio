from datetime import date
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QProgressBar, QTextEdit,
    QScrollArea, QWidget, QPushButton
)
from PySide6.QtCore import Qt, Signal, QSignalBlocker, QSettings
from PySide6.QtGui import QColor, QCursor, QPainter

from src.core.literary_analysis import (
    analizar_ritmo_detallado,
    buscar_sinonimos,
    calcular_fernandez_huerta,
    calcular_racha_y_franja,
    detectar_repeticiones_cercanas,
)
from src.core.theme_manager import obtener_paleta


class _MiniRitmoBarChart(QWidget):
    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self._longitudes: list[int] = []
        self._tema = tema
        self.setFixedHeight(34)

    def actualizar(self, longitudes: list[int], tema: str | None = None):
        self._longitudes = list(longitudes or [])
        if tema:
            self._tema = tema
        self.update()

    def paintEvent(self, event):
        if not self._longitudes:
            return
        painter = QPainter(self)
        pal = obtener_paleta(self._tema)
        w = self.width()
        h = self.height()
        n = len(self._longitudes)
        max_len = max(self._longitudes) or 1
        paso = max(2.0, w / max(1, n))
        bar_w = max(1.0, paso - 1.5)
        for i, val in enumerate(self._longitudes):
            bh = max(3, int((val / max_len) * (h - 4)))
            col = QColor(pal["gold"] if val >= 25 else pal["blue"])
            painter.fillRect(int(i * paso), h - bh, int(bar_w), bh, col)


class SidebarInspector(QFrame):
    notas_cambiadas = Signal(str)
    buscar_palabra = Signal(str)
    buscar_repeticion = Signal(str, int)
    ir_a_parrafo = Signal(int)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("sidebar_inspector")
        self.setMinimumWidth(220)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("inspector_scroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setObjectName("inspector_viewport")

        contenedor = QWidget()
        contenedor.setObjectName("inspector_contenedor")
        layout = QVBoxLayout(contenedor)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        self.bloque_meta = self._crear_bloque_meta()
        self.bloque_ritmo = self._crear_bloque_ritmo()
        self.bloque_repeticiones = self._crear_bloque_repeticiones()
        self.bloque_sinonimos = self._crear_bloque_sinonimos()
        self.bloque_diario = self._crear_bloque_diario()
        self.bloque_notas = self._crear_bloque_notas()

        for b in (
            self.bloque_meta,
            self.bloque_ritmo,
            self.bloque_repeticiones,
            self.bloque_sinonimos,
            self.bloque_diario,
            self.bloque_notas,
        ):
            layout.addWidget(b)

        layout.addStretch(1)
        scroll.setWidget(contenedor)
        raiz.addWidget(scroll)

        self.cargar_visibilidad_desde_settings()

    def _crear_bloque_meta(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.lbl_meta_titulo = QLabel("META · NOVELA")
        self.lbl_meta_titulo.setObjectName("inspector_subtitulo")
        layout.addWidget(self.lbl_meta_titulo)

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

        self.lbl_rango_genero = QLabel("")
        self.lbl_rango_genero.setObjectName("inspector_texto_secundario")
        self.lbl_rango_genero.setWordWrap(True)
        layout.addWidget(self.lbl_rango_genero)
        return frame

    def _crear_bloque_ritmo(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        lbl_sec = QLabel("RITMO")
        lbl_sec.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_sec)

        self.lbl_ritmo_valor = QLabel("— · Sin datos suficientes")
        self.lbl_ritmo_valor.setObjectName("inspector_texto_secundario")
        self.lbl_ritmo_valor.setWordWrap(True)
        layout.addWidget(self.lbl_ritmo_valor)

        self.grafico_ritmo = _MiniRitmoBarChart(tema=self.tema)
        layout.addWidget(self.grafico_ritmo)

        self.layout_parrafos_sobrecargados = QVBoxLayout()
        self.layout_parrafos_sobrecargados.setSpacing(2)
        layout.addLayout(self.layout_parrafos_sobrecargados)
        return frame

    def _crear_bloque_repeticiones(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        lbl_sec = QLabel("ALERTAS · REPETICIONES")
        lbl_sec.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_sec)

        self.layout_repeticiones = QVBoxLayout()
        self.layout_repeticiones.setSpacing(2)
        self.lbl_rep_vacio = QLabel("Sin repeticiones destacadas.")
        self.lbl_rep_vacio.setObjectName("inspector_texto_secundario")
        self.layout_repeticiones.addWidget(self.lbl_rep_vacio)
        layout.addLayout(self.layout_repeticiones)
        return frame

    def _crear_bloque_sinonimos(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        lbl_sec = QLabel("SINÓNIMOS")
        lbl_sec.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_sec)

        self.lbl_sinonimos = QLabel("Selecciona una palabra en el texto.")
        self.lbl_sinonimos.setObjectName("inspector_texto_secundario")
        self.lbl_sinonimos.setWordWrap(True)
        layout.addWidget(self.lbl_sinonimos)

        self._ultima_palabra_sinonimos = ""
        self.btn_buscar_sinonimos = QPushButton("Buscar en el texto")
        self.btn_buscar_sinonimos.setObjectName("inspector_btn_repeticion")
        self.btn_buscar_sinonimos.setFlat(True)
        self.btn_buscar_sinonimos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_buscar_sinonimos.clicked.connect(
            lambda: self.buscar_palabra.emit(self._ultima_palabra_sinonimos)
            if self._ultima_palabra_sinonimos
            else None
        )
        self.btn_buscar_sinonimos.hide()
        layout.addWidget(self.btn_buscar_sinonimos)
        return frame

    def _crear_bloque_diario(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        lbl_sec = QLabel("DIARIO")
        lbl_sec.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_sec)

        self.lbl_diario = QLabel("Racha: 0 días · Franja: —")
        self.lbl_diario.setObjectName("inspector_texto_secundario")
        self.lbl_diario.setWordWrap(True)
        layout.addWidget(self.lbl_diario)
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

    def cargar_visibilidad_desde_settings(self):
        settings = QSettings("Tinta Studio", "TintaStudio")
        self.aplicar_visibilidad_secciones({
            "ritmo": settings.value("inspector/ritmo", True, type=bool),
            "repeticiones": settings.value("inspector/repeticiones", True, type=bool),
            "sinonimos": settings.value("inspector/sinonimos", True, type=bool),
            "diario": settings.value("inspector/diario", True, type=bool),
            "notas": settings.value("inspector/notas", True, type=bool),
        })

    def aplicar_visibilidad_secciones(self, vis: dict):
        self.bloque_ritmo.setVisible(bool(vis.get("ritmo", True)))
        self.bloque_repeticiones.setVisible(bool(vis.get("repeticiones", True)))
        self.bloque_sinonimos.setVisible(bool(vis.get("sinonimos", True)))
        self.bloque_diario.setVisible(bool(vis.get("diario", True)))
        self.bloque_notas.setVisible(bool(vis.get("notas", True)))

    def establecer_genero(self, genero: str):
        self._genero_actual = (genero or "Novela").strip()
        self.lbl_meta_titulo.setText(f"META · {self._genero_actual.upper()}")

    def establecer_notas(self, texto: str):
        with QSignalBlocker(self.input_notas):
            self.input_notas.setPlainText(texto or "")

    def actualizar_metricas(self, palabras_actuales: int, meta: int, hoy_palabras: int = 0):
        pal_str = f"{palabras_actuales:,}".replace(",", ".")
        meta_str = f"{meta:,}".replace(",", ".")
        self.lbl_conteo_meta.setText(f"{pal_str} / {meta_str}")

        self.barra_meta.setRange(0, max(meta, 1))
        self.barra_meta.setValue(min(palabras_actuales, meta))

        pct = int((palabras_actuales / meta) * 100) if meta > 0 else 0
        hoy_pos = max(0, hoy_palabras)
        self.lbl_porcentaje.setText(f"{pct} % · Hoy +{hoy_pos} palabras")
        from src.ui.dialogs.project_properties_dialog import evaluar_rango_genero
        rango_txt = evaluar_rango_genero(getattr(self, "_genero_actual", "Novela"), palabras_actuales)
        self.lbl_rango_genero.setText(rango_txt)
        self.lbl_rango_genero.setVisible(bool(rango_txt))

    def actualizar_sinonimos_palabra(self, palabra: str):
        if not palabra or not palabra.strip():
            self._ultima_palabra_sinonimos = ""
            self.lbl_sinonimos.setText("Selecciona una palabra en el texto.")
            self.btn_buscar_sinonimos.hide()
            return
        self._ultima_palabra_sinonimos = palabra.strip()
        sins = buscar_sinonimos(palabra)
        if sins:
            self.lbl_sinonimos.setText(f"{palabra}: {', '.join(sins[:5])}")
            self.btn_buscar_sinonimos.hide()
        else:
            self.lbl_sinonimos.setText(f"«{palabra.strip()}» sin sinónimos en el tesauro local.")
            self.btn_buscar_sinonimos.show()

    def actualizar_analisis(
        self,
        texto: str,
        registros_diario: list | None = None,
        nombres_personajes: set[str] | None = None,
    ):
        if not self.bloque_ritmo.isHidden():
            idx, etiq = calcular_fernandez_huerta(texto)
            self.lbl_ritmo_valor.setText(f"{idx} · {etiq}" if idx > 0 else etiq)
            det = analizar_ritmo_detallado(texto)
            self.grafico_ritmo.actualizar(det["longitudes_oraciones"], tema=self.tema)
            while self.layout_parrafos_sobrecargados.count():
                item = self.layout_parrafos_sobrecargados.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.setParent(None)
                    w.deleteLater()
            for ov in det["parrafos_sobrecargados"]:
                par_n = ov["parrafo"]
                btn_ov = QPushButton(f"Párrafo {par_n} sobrecargado ({ov['palabras']} pal.)")
                btn_ov.setObjectName("inspector_btn_repeticion")
                btn_ov.setFlat(True)
                btn_ov.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                btn_ov.clicked.connect(lambda _=False, n=par_n: self.ir_a_parrafo.emit(n))
                self.layout_parrafos_sobrecargados.addWidget(btn_ov)

        if not self.bloque_repeticiones.isHidden():
            while self.layout_repeticiones.count():
                item = self.layout_repeticiones.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.setParent(None)
                    w.deleteLater()

            reps = detectar_repeticiones_cercanas(texto, top_n=5, nombres_personajes=nombres_personajes)
            if not reps:
                lbl = QLabel("Sin repeticiones cercanas.")
                lbl.setObjectName("inspector_texto_secundario")
                self.layout_repeticiones.addWidget(lbl)
            else:
                for item in reps:
                    pal = item["palabra"]
                    cnt = item["cantidad"]
                    par = item["parrafo"]
                    btn = QPushButton(f"«{pal}» ×{cnt} en 200 pal. · párrafo {par}")
                    btn.setObjectName("inspector_btn_repeticion")
                    btn.setFlat(True)
                    btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                    btn.clicked.connect(lambda _=False, p=pal, n=par: self._emitir_repeticion(p, n))
                    self.layout_repeticiones.addWidget(btn)

        if not self.bloque_diario.isHidden():
            racha, franja = calcular_racha_y_franja(registros_diario or [])
            suf = "día" if racha == 1 else "días"
            self.lbl_diario.setText(f"Racha: {racha} {suf} · Franja: {franja}")

    def _emitir_repeticion(self, palabra: str, parrafo: int):
        self.buscar_repeticion.emit(palabra, parrafo)
        self.buscar_palabra.emit(palabra)

    @staticmethod
    def calcular_palabras_hoy(registros_diario: list) -> int:
        hoy_str = date.today().isoformat()
        for r in registros_diario or []:
            if r.get("fecha") == hoy_str:
                return max(0, int(r.get("palabras_fin", 0)) - int(r.get("palabras_inicio", 0)))
        return 0
