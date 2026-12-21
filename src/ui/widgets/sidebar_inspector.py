"""Panel lateral derecho (Inspector) de 250 px acorde a la pantalla 01 (R4-03)."""

from datetime import date

from PySide6.QtCore import QPoint, QRect, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QTextBlockFormat, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLayoutItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.config import obtener_settings
from src.ui.widgets.combo_capitulo import ComboCapitulo
from src.core.literary_analysis import (
    MULETILLAS_DEFECTO,
    analizar_ritmo_detallado,
    buscar_sinonimos,
    calcular_fernandez_huerta,
    calcular_racha_y_franja,
    calcular_tiempo_lectura_minutos,
    detectar_muletillas,
    detectar_repeticiones_cercanas,
)
from src.core.texto import etiqueta_capitulo_en_lista
from src.core.theme_manager import obtener_paleta


class _FlowLayout(QLayout):
    """Layout envolvente para pastillas de sinónimos (sin desbordar el ancho)."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6):
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._spacing = spacing

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize(0, 0)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = eff.x()
        y = eff.y()
        line_h = 0
        for item in self._items:
            sz = item.sizeHint()
            next_x = x + sz.width() + self._spacing
            if next_x - self._spacing > eff.right() and line_h > 0:
                x = eff.x()
                y += line_h + self._spacing
                next_x = x + sz.width() + self._spacing
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), sz))
            x = next_x
            line_h = max(line_h, sz.height())
        return y + line_h - rect.y() + m.bottom()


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


HITOS_ARCO = (
    ("incidente", "Incidente incitador"),
    ("giro_1", "Primer punto de giro"),
    ("punto_medio", "Punto medio"),
    ("crisis", "Crisis"),
    ("climax", "Clímax"),
    ("resolucion", "Resolución"),
)


class SidebarInspector(QFrame):
    notas_cambiadas = Signal(str)
    buscar_palabra = Signal(str)
    buscar_repeticion = Signal(str, int)
    ir_a_parrafo = Signal(int)
    reemplazar_sinonimo = Signal(str)
    personaje_olvidado_clicado = Signal(str)
    arcos_cambiados = Signal(dict)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self._genero_actual = "Novela"
        self._catalogos_seccion: list[dict] | None = None
        self._arcos_data: dict = {}
        self._arcos_estructura: str = "continua"
        self._arcos_cap_id: str = ""
        self._arcos_combos: dict[str, ComboCapitulo] = {}
        self._arcos_checks: dict[str, QCheckBox] = {}
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("sidebar_inspector")
        self.setMinimumWidth(190)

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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.bloque_meta = self._crear_bloque_meta()
        self.bloque_ritmo = self._crear_bloque_ritmo()
        self.bloque_repeticiones = self._crear_bloque_repeticiones()
        self.bloque_sinonimos = self._crear_bloque_sinonimos()
        self.bloque_arcos = self._crear_bloque_arcos()
        self.bloque_diario = self._crear_bloque_diario()
        self.bloque_notas = self._crear_bloque_notas()

        for b in (
            self.bloque_meta,
            self.bloque_ritmo,
            self.bloque_repeticiones,
            self.bloque_sinonimos,
            self.bloque_arcos,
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
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.lbl_meta_titulo = QLabel("META · NOVELA")
        self.lbl_meta_titulo.setObjectName("inspector_subtitulo")
        self.lbl_meta_titulo.setWordWrap(True)
        layout.addWidget(self.lbl_meta_titulo)

        fila_num = QHBoxLayout()
        fila_num.setContentsMargins(0, 0, 0, 0)
        fila_num.setSpacing(4)
        self.lbl_conteo_num = QLabel("0")
        self.lbl_conteo_num.setObjectName("inspector_conteo_grande")
        self.lbl_conteo_meta = QLabel("/ 60.000")
        self.lbl_conteo_meta.setObjectName("inspector_conteo_meta")
        fila_num.addWidget(self.lbl_conteo_num, 0, Qt.AlignmentFlag.AlignBaseline)
        fila_num.addWidget(self.lbl_conteo_meta, 0, Qt.AlignmentFlag.AlignBaseline)
        fila_num.addStretch(1)
        layout.addLayout(fila_num)

        self.barra_meta = QProgressBar()
        self.barra_meta.setObjectName("inspector_barra_progreso")
        self.barra_meta.setFixedHeight(6)
        self.barra_meta.setTextVisible(False)
        self.barra_meta.setRange(0, 60000)
        self.barra_meta.setValue(0)
        layout.addWidget(self.barra_meta)

        self.lbl_porcentaje = QLabel("0 % · hoy +0 palabras")
        self.lbl_porcentaje.setObjectName("inspector_texto_secundario")
        self.lbl_porcentaje.setWordWrap(True)
        layout.addWidget(self.lbl_porcentaje)

        self.lbl_rango_genero = QLabel("")
        self.lbl_rango_genero.setObjectName("inspector_texto_dim")
        self.lbl_rango_genero.setWordWrap(True)
        self.lbl_rango_genero.hide()
        layout.addWidget(self.lbl_rango_genero)
        return frame

    def _crear_bloque_ritmo(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        lbl_sec = QLabel("RITMO")
        lbl_sec.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_sec)

        fila_leg = QHBoxLayout()
        fila_leg.setContentsMargins(0, 0, 0, 0)
        lbl_leg_izq = QLabel("Legibilidad")
        lbl_leg_izq.setObjectName("inspector_texto_principal")
        self.lbl_ritmo_valor = QLabel("— · Sin datos")
        self.lbl_ritmo_valor.setObjectName("inspector_ritmo_ok")
        self.lbl_ritmo_valor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        fila_leg.addWidget(lbl_leg_izq)
        fila_leg.addStretch(1)
        fila_leg.addWidget(self.lbl_ritmo_valor)
        layout.addLayout(fila_leg)

        self.barra_ritmo = QProgressBar()
        self.barra_ritmo.setObjectName("inspector_barra_ritmo")
        self.barra_ritmo.setProperty("nivel", "ok")
        self.barra_ritmo.setFixedHeight(4)
        self.barra_ritmo.setTextVisible(False)
        self.barra_ritmo.setRange(0, 100)
        self.barra_ritmo.setValue(0)
        layout.addWidget(self.barra_ritmo)

        self.lbl_tiempo_lectura = QLabel("Lectura: —")
        self.lbl_tiempo_lectura.setObjectName("inspector_texto_secundario")
        layout.addWidget(self.lbl_tiempo_lectura)

        self.btn_ritmo_detalle = QPushButton("Ver detalle ▸")
        self.btn_ritmo_detalle.setObjectName("inspector_btn_detalle")
        self.btn_ritmo_detalle.setCheckable(True)
        self.btn_ritmo_detalle.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ritmo_detalle.toggled.connect(self._toggle_ritmo_detalle)
        layout.addWidget(self.btn_ritmo_detalle)

        self.grafico_ritmo = _MiniRitmoBarChart(tema=self.tema)
        self.grafico_ritmo.hide()
        layout.addWidget(self.grafico_ritmo)

        self.layout_parrafos_sobrecargados = QVBoxLayout()
        self.layout_parrafos_sobrecargados.setSpacing(2)
        layout.addLayout(self.layout_parrafos_sobrecargados)
        return frame

    def _toggle_ritmo_detalle(self, abierto: bool):
        self.grafico_ritmo.setVisible(abierto)
        self.btn_ritmo_detalle.setText("Ocultar detalle ▾" if abierto else "Ver detalle ▸")

    def _crear_bloque_repeticiones(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        lbl_sec = QLabel("ALERTAS · REPETICIONES")
        lbl_sec.setObjectName("inspector_subtitulo")
        lbl_sec.setWordWrap(True)
        layout.addWidget(lbl_sec)

        self.layout_olvidados = QVBoxLayout()
        self.layout_olvidados.setSpacing(4)
        layout.addLayout(self.layout_olvidados)

        self.layout_repeticiones = QVBoxLayout()
        self.layout_repeticiones.setSpacing(4)
        self.lbl_rep_vacio = QLabel("Sin repeticiones destacadas.")
        self.lbl_rep_vacio.setObjectName("inspector_texto_secundario")
        self.lbl_rep_vacio.setWordWrap(True)
        self.layout_repeticiones.addWidget(self.lbl_rep_vacio)
        layout.addLayout(self.layout_repeticiones)
        return frame

    def _crear_bloque_sinonimos(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.lbl_sin_titulo = QLabel("SINÓNIMOS")
        self.lbl_sin_titulo.setObjectName("inspector_subtitulo")
        self.lbl_sin_titulo.setWordWrap(True)
        layout.addWidget(self.lbl_sin_titulo)

        self.contenedor_pills = QWidget()
        self.flow_sinonimos = _FlowLayout(self.contenedor_pills, spacing=6)
        layout.addWidget(self.contenedor_pills)

        self.lbl_sinonimos = QLabel("")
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
        frame.hide()
        return frame

    def _crear_bloque_arcos(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.btn_arcos_toggle = QPushButton("ARCOS NARRATIVOS ▾")
        self.btn_arcos_toggle.setObjectName("inspector_subtitulo")
        self.btn_arcos_toggle.setCheckable(True)
        self.btn_arcos_toggle.setChecked(True)
        self.btn_arcos_toggle.setFlat(True)
        self.btn_arcos_toggle.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_arcos_toggle.setStyleSheet("text-align: left; padding: 0; border: none;")
        self.btn_arcos_toggle.toggled.connect(self._toggle_arcos)
        layout.addWidget(self.btn_arcos_toggle)

        self.panel_arcos_contenido = QWidget()
        ac_lay = QVBoxLayout(self.panel_arcos_contenido)
        ac_lay.setContentsMargins(0, 2, 0, 0)
        ac_lay.setSpacing(6)

        for clave, titulo in HITOS_ARCO:
            lbl = QLabel(titulo)
            lbl.setObjectName("inspector_texto_secundario")
            ac_lay.addWidget(lbl)

            combo = ComboCapitulo()
            combo.setFixedHeight(26)
            combo.currentIndexChanged.connect(lambda _idx, c=clave: self._on_arco_combo_cambiado(c))
            ac_lay.addWidget(combo)
            self._arcos_combos[clave] = combo

            chk = QCheckBox("Completado en este capítulo")
            chk.toggled.connect(lambda checked, c=clave: self._on_arco_check_cambiado(c, checked))
            chk.hide()
            ac_lay.addWidget(chk)
            self._arcos_checks[clave] = chk

        self.lbl_arcos_sugerencia = QLabel("")
        self.lbl_arcos_sugerencia.setObjectName("inspector_texto_secundario")
        self.lbl_arcos_sugerencia.setWordWrap(True)
        self.lbl_arcos_sugerencia.hide()
        ac_lay.addWidget(self.lbl_arcos_sugerencia)

        layout.addWidget(self.panel_arcos_contenido)
        return frame

    def _toggle_arcos(self, abierto: bool):
        self.panel_arcos_contenido.setVisible(abierto)
        self.btn_arcos_toggle.setText("ARCOS NARRATIVOS ▾" if abierto else "ARCOS NARRATIVOS ▸")

    def _on_arco_combo_cambiado(self, clave: str):
        combo = self._arcos_combos.get(clave)
        if not combo:
            return
        cap_id = combo.currentData() or ""
        libro_map = dict(self._arcos_data.get("libro") or {})
        if cap_id:
            libro_map[clave] = cap_id
        else:
            libro_map.pop(clave, None)
        self._arcos_data["libro"] = libro_map
        self.arcos_cambiados.emit(dict(self._arcos_data))

    def _on_arco_check_cambiado(self, clave: str, checked: bool):
        if not self._arcos_cap_id:
            return
        por_cap = dict(self._arcos_data.get("por_capitulo") or {})
        cap_map = dict(por_cap.get(self._arcos_cap_id) or {})
        cap_map[clave] = bool(checked)
        por_cap[self._arcos_cap_id] = cap_map
        self._arcos_data["por_capitulo"] = por_cap
        self.arcos_cambiados.emit(dict(self._arcos_data))

    def actualizar_arcos(
        self,
        capitulos: list[dict],
        estructura_libro: str = "continua",
        cap_activo_id: str = "",
        arcos_data: dict | None = None,
        pct_avance: float = 0.0,
    ):
        self._arcos_estructura = "episodica" if str(estructura_libro).lower() == "episodica" else "continua"
        self._arcos_cap_id = cap_activo_id or ""
        if arcos_data is not None:
            self._arcos_data = dict(arcos_data)

        es_ep = (self._arcos_estructura == "episodica")
        libro_map = dict(self._arcos_data.get("libro") or {})
        cap_map = dict((self._arcos_data.get("por_capitulo") or {}).get(self._arcos_cap_id) or {})
        firma_caps = (
            tuple((c.get("id", ""), c.get("tipo", ""), c.get("titulo", "")) for c in capitulos),
            len(self._catalogos_seccion or []),
        )
        reconstruir_combos = (not es_ep) and (firma_caps != getattr(self, "_arcos_firma_caps", None))
        if not es_ep:
            self._arcos_firma_caps = firma_caps

        for clave, _ in HITOS_ARCO:
            combo = self._arcos_combos[clave]
            chk = self._arcos_checks[clave]
            combo.setVisible(not es_ep)
            chk.setVisible(es_ep)
            if not es_ep:
                with QSignalBlocker(combo):
                    if reconstruir_combos:
                        combo.clear()
                        combo.addItem("— Sin asignar —", "")
                        for idx, cap in enumerate(capitulos):
                            etiq = etiqueta_capitulo_en_lista(capitulos, idx, self._catalogos_seccion)
                            tit = (cap.get("titulo") or "").strip()
                            combo.addItem(f"{etiq}: {tit}" if tit else etiq, cap.get("id", ""))
                    sel_id = libro_map.get(clave, "")
                    idx_sel = combo.findData(sel_id)
                    combo.setCurrentIndex(idx_sel if idx_sel >= 0 else 0)
            else:
                with QSignalBlocker(chk):
                    chk.setChecked(bool(cap_map.get(clave, False)))

        # Sugerencia discreta (sin ventanas emergentes)
        sugerencia = ""
        if not es_ep:
            if pct_avance >= 0.25 and not libro_map.get("incidente"):
                sugerencia = f"Llevas el {int(round(pct_avance * 100))} % del manuscrito y no has marcado el incidente incitador."
            elif pct_avance >= 0.55 and not libro_map.get("punto_medio"):
                sugerencia = f"Llevas el {int(round(pct_avance * 100))} % del manuscrito y falta el punto medio."
            elif pct_avance >= 0.85 and not libro_map.get("climax"):
                sugerencia = f"Llevas el {int(round(pct_avance * 100))} % del manuscrito y falta el clímax."
        self.lbl_arcos_sugerencia.setText(sugerencia)
        self.lbl_arcos_sugerencia.setVisible(bool(sugerencia))

    def _crear_bloque_diario(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(4)

        lbl_sec = QLabel("DIARIO")
        lbl_sec.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_sec)

        self.lbl_diario = QLabel("Empieza tu racha hoy")
        self.lbl_diario.setObjectName("inspector_texto_principal")
        self.lbl_diario.setWordWrap(True)
        layout.addWidget(self.lbl_diario)

        self.lbl_franja = QLabel("Mejor franja: —")
        self.lbl_franja.setObjectName("inspector_texto_secundario")
        self.lbl_franja.setWordWrap(True)
        layout.addWidget(self.lbl_franja)
        return frame

    def _crear_bloque_notas(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_bloque")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        lbl_seccion = QLabel("NOTAS DE ESCENA")
        lbl_seccion.setObjectName("inspector_subtitulo")
        layout.addWidget(lbl_seccion)

        self.input_notas = QTextEdit()
        self.input_notas.setObjectName("inspector_input_notas")
        self.input_notas.setPlaceholderText("Anotaciones, ideas o recordatorios para este capítulo...")
        self.input_notas.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.input_notas.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.input_notas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.input_notas.setFixedHeight(88)
        self.input_notas.textChanged.connect(self._on_notas_editadas)
        layout.addWidget(self.input_notas)
        return frame

    def _on_notas_editadas(self):
        self._ajustar_altura_notas()
        self.notas_cambiadas.emit(self.input_notas.toPlainText())

    def _ajustar_altura_notas(self):
        doc_h = round(self.input_notas.document().size().height()) + 24
        self.input_notas.setFixedHeight(max(88, min(220, doc_h)))

    def cargar_visibilidad_desde_settings(self):
        from src.core.config import ARCOS_ACTIVO_DEFECTO

        settings = obtener_settings()
        self._sinonimos_habilitados = settings.value("inspector/sinonimos", True, type=bool)
        self.aplicar_visibilidad_secciones({
            "ritmo": settings.value("inspector/ritmo", True, type=bool),
            "repeticiones": settings.value("inspector/repeticiones", True, type=bool),
            "sinonimos": self._sinonimos_habilitados,
            "arcos": settings.value("inspector/arcos", ARCOS_ACTIVO_DEFECTO, type=bool),
            "diario": settings.value("inspector/diario", True, type=bool),
            "notas": settings.value("inspector/notas", True, type=bool),
        })

    def aplicar_visibilidad_secciones(self, vis: dict):
        self._sinonimos_habilitados = bool(vis.get("sinonimos", True))
        self.bloque_ritmo.setVisible(bool(vis.get("ritmo", True)))
        self.bloque_repeticiones.setVisible(bool(vis.get("repeticiones", True)))
        if not self._sinonimos_habilitados:
            self.bloque_sinonimos.hide()
        else:
            self.bloque_sinonimos.setVisible(bool(self._ultima_palabra_sinonimos))
        self.bloque_arcos.setVisible(bool(vis.get("arcos", False)))
        self.bloque_diario.setVisible(bool(vis.get("diario", True)))
        self.bloque_notas.setVisible(bool(vis.get("notas", True)))

    def establecer_catalogos_seccion(self, catalogos_seccion: list[dict] | None) -> None:
        self._catalogos_seccion = catalogos_seccion

    def establecer_genero(self, genero: str):
        self._genero_actual = (genero or "Novela").strip()
        self.lbl_meta_titulo.setText(f"META · {self._genero_actual.upper()}")

    def establecer_notas(self, texto: str):
        with QSignalBlocker(self.input_notas):
            self.input_notas.setPlainText(texto or "")
            cur = QTextCursor(self.input_notas.document())
            cur.select(QTextCursor.SelectionType.Document)
            bf = QTextBlockFormat()
            bf.setLineHeight(155, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cur.mergeBlockFormat(bf)
        self._ajustar_altura_notas()

    def actualizar_metricas(self, palabras_actuales: int, meta: int, hoy_palabras: int = 0):
        pal_str = f"{palabras_actuales:,}".replace(",", ".")
        meta_str = f"{meta:,}".replace(",", ".")
        self.lbl_conteo_num.setText(pal_str)
        self.lbl_conteo_meta.setText(f"/ {meta_str}")

        self.barra_meta.setRange(0, max(meta, 1))
        self.barra_meta.setValue(min(palabras_actuales, meta))

        pct = int((palabras_actuales / meta) * 100) if meta > 0 else 0
        hoy_pos = max(0, hoy_palabras)
        self.lbl_porcentaje.setText(f"{pct} % · hoy +{hoy_pos} palabras")
        from src.ui.dialogs.project_properties_dialog import evaluar_rango_genero
        rango_txt = evaluar_rango_genero(self._genero_actual, palabras_actuales)
        self.lbl_rango_genero.setText(rango_txt)
        self.lbl_rango_genero.setVisible(bool(rango_txt))

    def _limpiar_flow_sinonimos(self):
        while self.flow_sinonimos.count():
            item = self.flow_sinonimos.takeAt(0)
            if item and item.widget():
                w = item.widget()
                w.hide()
                w.deleteLater()

    def actualizar_sinonimos_palabra(self, palabra: str):
        self._limpiar_flow_sinonimos()
        if not palabra or not palabra.strip():
            self._ultima_palabra_sinonimos = ""
            self.lbl_sin_titulo.setText("SINÓNIMOS")
            self.lbl_sinonimos.setText("")
            self.btn_buscar_sinonimos.hide()
            self.bloque_sinonimos.hide()
            return

        pal = palabra.strip()
        self._ultima_palabra_sinonimos = pal
        self.lbl_sin_titulo.setText(f"SINÓNIMOS · “{pal}”")
        sins = buscar_sinonimos(pal)
        if sins:
            self.lbl_sinonimos.hide()
            self.contenedor_pills.show()
            for s in sins[:6]:
                pill = QPushButton(s)
                pill.setObjectName("inspector_sinonimo_pill")
                pill.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                pill.clicked.connect(lambda _=False, rep=s: self.reemplazar_sinonimo.emit(rep))
                self.flow_sinonimos.addWidget(pill)
            self.btn_buscar_sinonimos.hide()
        else:
            self.contenedor_pills.hide()
            self.lbl_sinonimos.show()
            self.lbl_sinonimos.setText(f"«{pal}» sin sinónimos en el tesauro local.")
            self.btn_buscar_sinonimos.show()

        if getattr(self, "_sinonimos_habilitados", True):
            self.bloque_sinonimos.show()

    def _crear_fila_alerta(
        self,
        color_hex: str,
        texto_izq: str,
        texto_der: str,
        tooltip: str,
        on_click,
    ) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("inspector_alerta_fila")
        btn.setFlat(True)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setToolTip(tooltip)

        lay = QHBoxLayout(btn)
        lay.setContentsMargins(4, 3, 4, 3)
        lay.setSpacing(6)

        punto = QLabel()
        punto.setFixedSize(6, 6)
        punto.setStyleSheet(f"background-color: {color_hex}; border-radius: 3px;")
        lay.addWidget(punto)

        from src.core.theme_manager import fuente_interfaz

        lbl_izq = QLabel(texto_izq)
        lbl_izq.setStyleSheet(f"font-family: '{fuente_interfaz()}'; font-size: 13px; background: transparent;")
        lay.addWidget(lbl_izq, 1)

        if texto_der:
            lbl_der = QLabel(texto_der)
            lbl_der.setStyleSheet(f"font-size: 12px; color: {color_hex}; background: transparent;")
            lay.addWidget(lbl_der)

        btn.setMinimumHeight(26)
        btn.clicked.connect(on_click)
        return btn

    def marcar_analizando(self):
        """Limpia datos de análisis previos y muestra 'Analizando…' mientras se recalcula."""
        if not self.bloque_ritmo.isHidden():
            self.lbl_tiempo_lectura.setText("Analizando…")
            self.lbl_ritmo_valor.setText("Analizando…")
            self.lbl_ritmo_valor.setObjectName("inspector_texto_secundario")
            self.lbl_ritmo_valor.style().unpolish(self.lbl_ritmo_valor)
            self.lbl_ritmo_valor.style().polish(self.lbl_ritmo_valor)
            self.barra_ritmo.setValue(0)
            self.grafico_ritmo.actualizar([], tema=self.tema)
            while self.layout_parrafos_sobrecargados.count():
                item = self.layout_parrafos_sobrecargados.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.hide()
                    w.deleteLater()

        if not self.bloque_repeticiones.isHidden():
            while self.layout_repeticiones.count():
                item = self.layout_repeticiones.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.hide()
                    w.deleteLater()
            lbl = QLabel("Analizando…")
            lbl.setObjectName("inspector_texto_secundario")
            self.layout_repeticiones.addWidget(lbl)

    def actualizar_analisis(
        self,
        texto: str,
        registros_diario: list | None = None,
        nombres_personajes: set[str] | None = None,
        palabras_manuscrito: int = 0,
    ):
        pal_tema = obtener_paleta(self.tema)
        if not self.bloque_ritmo.isHidden():
            pal_cap = len([p for p in (texto or "").split() if p.strip()])
            min_cap = calcular_tiempo_lectura_minutos(pal_cap)
            if palabras_manuscrito > 0:
                min_lib = calcular_tiempo_lectura_minutos(palabras_manuscrito)
                self.lbl_tiempo_lectura.setText(f"Lectura: {min_cap} min · Libro: {min_lib} min")
            elif pal_cap > 0:
                self.lbl_tiempo_lectura.setText(f"Lectura: {min_cap} min")
            else:
                self.lbl_tiempo_lectura.setText("Lectura: —")

            idx, etiq = calcular_fernandez_huerta(texto)
            if idx > 0:
                self.lbl_ritmo_valor.setText(f"{int(round(idx))}/100 · {etiq}")
                self.barra_ritmo.setValue(max(0, min(100, int(round(idx)))))
            else:
                self.lbl_ritmo_valor.setText("— · Sin datos")
                self.barra_ritmo.setValue(0)

            etiq_l = etiq.lower()
            if "muy difícil" in etiq_l:
                nivel, obj_r = "alto", "inspector_ritmo_alto"
            elif "difícil" in etiq_l:
                nivel, obj_r = "medio", "inspector_ritmo_medio"
            else:
                nivel, obj_r = "ok", "inspector_ritmo_ok"
            self.lbl_ritmo_valor.setObjectName(obj_r)
            self.lbl_ritmo_valor.style().unpolish(self.lbl_ritmo_valor)
            self.lbl_ritmo_valor.style().polish(self.lbl_ritmo_valor)
            self.barra_ritmo.setProperty("nivel", nivel)
            self.barra_ritmo.style().unpolish(self.barra_ritmo)
            self.barra_ritmo.style().polish(self.barra_ritmo)

            det = analizar_ritmo_detallado(texto)
            self.grafico_ritmo.actualizar(det["longitudes_oraciones"], tema=self.tema)
            while self.layout_parrafos_sobrecargados.count():
                item = self.layout_parrafos_sobrecargados.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.hide()
                    w.deleteLater()
            for ov in det["parrafos_sobrecargados"]:
                par_n = ov["parrafo"]
                btn_ov = self._crear_fila_alerta(
                    pal_tema["gold"],
                    f"Párrafo {par_n} · {ov['palabras']} pal.",
                    "",
                    f"Párrafo {par_n} sobrecargado ({ov['palabras']} palabras)",
                    lambda _=False, n=par_n: self.ir_a_parrafo.emit(n),
                )
                self.layout_parrafos_sobrecargados.addWidget(btn_ov)

        if not self.bloque_repeticiones.isHidden():
            while self.layout_repeticiones.count():
                item = self.layout_repeticiones.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.hide()
                    w.deleteLater()

            reps = detectar_repeticiones_cercanas(texto, top_n=12, nombres_personajes=nombres_personajes)
            settings = obtener_settings()
            raw_mul = str(settings.value("herramientas/muletillas", "") or "").strip()
            lista_mul = [m.strip() for m in raw_mul.split(",") if m.strip()] if raw_mul else MULETILLAS_DEFECTO
            muls = detectar_muletillas(texto, lista_muletillas=lista_mul, top_n=6)

            if not reps and not muls:
                lbl = QLabel("Sin repeticiones ni muletillas.")
                lbl.setObjectName("inspector_texto_secundario")
                lbl.setWordWrap(True)
                self.layout_repeticiones.addWidget(lbl)
            else:
                for item in reps[:6]:
                    pal = item["palabra"]
                    cnt = item["cantidad"]
                    par = item["parrafo"]
                    color_a = pal_tema["red"] if cnt >= 6 else pal_tema["gold"]
                    fila = self._crear_fila_alerta(
                        color_a,
                        f"“{pal}”",
                        f"×{cnt}",
                        f"{cnt} veces en 200 palabras · párrafo {par}",
                        lambda _=False, p=pal, n=par: self._emitir_repeticion(p, n),
                    )
                    self.layout_repeticiones.addWidget(fila)
                if len(reps) > 6:
                    lbl_mas = QLabel(f"y {len(reps) - 6} más…")
                    lbl_mas.setObjectName("inspector_texto_secundario")
                    self.layout_repeticiones.addWidget(lbl_mas)
                for mul in muls:
                    m_txt = mul["palabra"]
                    cnt = mul["cantidad"]
                    par = mul["parrafo"]
                    fila_m = self._crear_fila_alerta(
                        pal_tema["gold"],
                        f"“{m_txt}”",
                        f"×{cnt}",
                        f"Muletilla (> 1/300 pal.) · párrafo {par}",
                        lambda _=False, p=m_txt, n=par: self._emitir_repeticion(p, n),
                    )
                    self.layout_repeticiones.addWidget(fila_m)

        if not self.bloque_diario.isHidden():
            racha, franja = calcular_racha_y_franja(registros_diario or [])
            if racha <= 0:
                self.lbl_diario.setText("Empieza tu racha hoy")
            else:
                suf = "día seguido" if racha == 1 else "días seguidos"
                self.lbl_diario.setText(f"Racha: {racha} {suf}")
            self.lbl_franja.setText(f"Mejor franja: {franja}")

    def _emitir_repeticion(self, palabra: str, parrafo: int):
        self.buscar_repeticion.emit(palabra, parrafo)
        self.buscar_palabra.emit(palabra)

    def actualizar_alertas_olvidados(self, alertas: list[dict], habilitado: bool = True) -> None:
        while self.layout_olvidados.count():
            item = self.layout_olvidados.takeAt(0)
            if item.widget():
                w = item.widget()
                w.hide()
                w.deleteLater()
        if not habilitado or not alertas:
            return
        pal_tema = obtener_paleta(self.tema)
        for al in alertas[:6]:
            if al.get("solo_info"):
                color = pal_tema["dim"]
            elif al.get("es_rojo"):
                color = pal_tema["red"]
            else:
                color = pal_tema["gold"]
            nom = al.get("nombre", "")
            ult = al.get("ultima_etiqueta", "—")
            hace = int(al.get("hace_capitulos", 0))
            pid = str(al.get("personaje_id", ""))
            fila = self._crear_fila_alerta(
                color,
                f"{nom} — desde {ult}",
                f"{hace} caps.",
                f"{nom} sin aparecer desde {ult} ({hace} capítulos)",
                lambda _=False, p=pid: self.personaje_olvidado_clicado.emit(p),
            )
            self.layout_olvidados.addWidget(fila)

    @staticmethod
    def calcular_palabras_hoy(registros_diario: list) -> int:
        hoy_str = date.today().isoformat()
        for r in registros_diario or []:
            if r.get("fecha") == hoy_str:
                return max(0, int(r.get("palabras_fin", 0)) - int(r.get("palabras_inicio", 0)))
        return 0
