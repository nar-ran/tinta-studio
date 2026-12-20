"""Vista horizontal de Línea de tiempo narrativa (R5-17)."""

from __future__ import annotations

from typing import Dict, List

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.core.icon_manager import obtener_icono
from src.core.texto import etiqueta_capitulo_en_lista
from src.core.theme_manager import ThemeManager, obtener_paleta
from src.ui.widgets.combo_capitulo import ComboCapitulo


class _HitoCardFrame(QFrame):
    clicked = Signal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class TimelineView(QWidget):
    """Línea de tiempo horizontal ordenada por cronología interna, con Hitos narrativos."""

    cronologia_cambiada = Signal(dict)
    crear_hito_solicitado = Signal(str)
    editar_hito_solicitado = Signal(str)
    ir_a_capitulo_solicitado = Signal(str)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self._capitulos: List[dict] = []
        self._hitos: List[dict] = []
        self._cronologia: Dict[str, dict] = {}
        self._catalogos_seccion: List[dict] | None = None

        self.setObjectName("timeline_view")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._inicializar_ui()
        self._aplicar_estilo()
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _inicializar_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        barra = QFrame()
        barra.setObjectName("tl_toolbar")
        b_lay = QHBoxLayout(barra)
        b_lay.setContentsMargins(16, 8, 16, 8)
        b_lay.setSpacing(10)

        col_tit = QVBoxLayout()
        col_tit.setSpacing(2)
        lbl_tit = QLabel("Línea de tiempo")
        lbl_tit.setObjectName("tl_titulo")
        col_tit.addWidget(lbl_tit)

        lbl_sub = QLabel(
            "Ordena los capítulos según cuándo ocurren en la historia, no según cuándo se leen. "
            "Un hito es un suceso importante (una muerte, un pacto, un viaje) que quieres ubicar en el tiempo."
        )
        lbl_sub.setObjectName("tl_subtitulo")
        lbl_sub.setWordWrap(True)
        col_tit.addWidget(lbl_sub)
        b_lay.addLayout(col_tit, 1)

        self.btn_nuevo_hito = QPushButton("Nuevo hito")
        self.btn_nuevo_hito.setObjectName("tl_btn_hito")
        self.btn_nuevo_hito.setFixedHeight(28)
        self.btn_nuevo_hito.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nuevo_hito.setIcon(obtener_icono("ph.flag", color=self.paleta["gold"], tamano=14))
        self.btn_nuevo_hito.clicked.connect(
            lambda: self.crear_hito_solicitado.emit(self._capitulos[0]["id"] if self._capitulos else "")
        )
        b_lay.addWidget(self.btn_nuevo_hito)

        self.btn_ayuda_tl = QPushButton("?")
        self.btn_ayuda_tl.setObjectName("tl_btn_ayuda")
        self.btn_ayuda_tl.setFixedSize(26, 26)
        self.btn_ayuda_tl.setToolTip("Ayuda sobre la Línea de tiempo")
        self.btn_ayuda_tl.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ayuda_tl.clicked.connect(self._mostrar_ayuda)
        b_lay.addWidget(self.btn_ayuda_tl)
        raiz.addWidget(barra)

        self.lbl_estado_vacio_hitos = QLabel(
            "Aún no hay hitos. Usa «+ Añadir hito aquí» en el capítulo donde ocurre."
        )
        self.lbl_estado_vacio_hitos.setObjectName("tl_vacio_banner")
        self.lbl_estado_vacio_hitos.setWordWrap(True)
        self.lbl_estado_vacio_hitos.setContentsMargins(20, 8, 20, 0)
        self.lbl_estado_vacio_hitos.hide()
        raiz.addWidget(self.lbl_estado_vacio_hitos)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("tl_scroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.cont_cards = QWidget()
        self.cont_cards.setObjectName("tl_contenedor")
        self.lay_cards = QHBoxLayout(self.cont_cards)
        self.lay_cards.setContentsMargins(20, 20, 20, 20)
        self.lay_cards.setSpacing(16)
        self.lay_cards.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        self.scroll.setWidget(self.cont_cards)
        raiz.addWidget(self.scroll, 1)

    def cargar_datos(
        self,
        capitulos: List[dict],
        hitos: List[dict],
        cronologia: Dict[str, dict] | None = None,
        catalogos_seccion: List[dict] | None = None,
    ) -> None:
        self._capitulos = list(capitulos or [])
        self._hitos = [h for h in (hitos or []) if (h.get("categoria") or "") == "Hito"]
        self._cronologia = {str(k): dict(v) for k, v in (cronologia or {}).items()}
        if catalogos_seccion is not None:
            self._catalogos_seccion = catalogos_seccion
        self._reconstruir()

    def _reconstruir(self):
        while self.lay_cards.count():
            it = self.lay_cards.takeAt(0)
            if it.widget():
                w = it.widget()
                w.hide()
                w.deleteLater()

        if not self._capitulos:
            self.lbl_estado_vacio_hitos.hide()
            lbl = QLabel("No hay capítulos en el proyecto.")
            lbl.setObjectName("tl_subtitulo")
            self.lay_cards.addWidget(lbl)
            return

        self.lbl_estado_vacio_hitos.setVisible(len(self._hitos) == 0)

        total_caps = len(self._capitulos)
        elementos = []
        for idx_lectura, cap in enumerate(self._capitulos):
            cid = str(cap.get("id") or "")
            meta = self._cronologia.get(cid, {})
            orden_int = int(meta.get("orden_interno") or (idx_lectura + 1))
            fecha_int = str(meta.get("fecha_interna") or "")
            elementos.append((orden_int, idx_lectura, cap, cid, fecha_int))

        elementos.sort(key=lambda x: (x[0], x[1]))

        hitos_por_cap: Dict[str, List[dict]] = {}
        for h in self._hitos:
            ref = str(h.get("primera_aparicion") or "")
            hitos_por_cap.setdefault(ref, []).append(h)

        for pos_int, (orden_int, idx_lectura, cap, cid, fecha_int) in enumerate(elementos):
            card = QFrame()
            card.setObjectName("tl_card")
            card.setFixedWidth(260)
            card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(14, 12, 14, 12)
            c_lay.setSpacing(8)

            hdr = QHBoxLayout()
            lbl_ord = QLabel(f"Lectura #{idx_lectura + 1}")
            lbl_ord.setObjectName("tl_badge_lectura")
            hdr.addWidget(lbl_ord)
            if orden_int != idx_lectura + 1:
                lbl_salto = QLabel("Salto temporal")
                lbl_salto.setObjectName("tl_badge_salto")
                hdr.addWidget(lbl_salto)
            hdr.addStretch(1)
            c_lay.addLayout(hdr)

            etiq = etiqueta_capitulo_en_lista(self._capitulos, idx_lectura, self._catalogos_seccion)
            tit = (cap.get("titulo") or "").strip()
            btn_cap = QPushButton(f"{etiq}: {tit}" if tit else etiq)
            btn_cap.setObjectName("tl_cap_btn")
            btn_cap.setFlat(True)
            btn_cap.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_cap.setStyleSheet("text-align: left; border: none; padding: 0;")
            btn_cap.clicked.connect(lambda _=False, c=cid: self.ir_a_capitulo_solicitado.emit(c))
            c_lay.addWidget(btn_cap)

            fila_fecha = QHBoxLayout()
            fila_fecha.setSpacing(6)
            inp_fecha = QLineEdit(fecha_int)
            inp_fecha.setPlaceholderText("Fecha / época (ej. Año 680)…")
            inp_fecha.editingFinished.connect(
                lambda c=cid, w=inp_fecha: self._actualizar_fecha(c, w.text())
            )
            fila_fecha.addWidget(inp_fecha, 1)
            c_lay.addLayout(fila_fecha)

            lbl_ord_hist = QLabel("Orden en la historia:")
            lbl_ord_hist.setObjectName("tl_subtitulo")
            lbl_ord_hist.setToolTip("Posición cronológica en la historia (1 = primero en ocurrir).")
            combo_ord = ComboCapitulo()
            combo_ord.setToolTip("Orden en la historia")
            for num_o in range(1, max(1, total_caps) + 1):
                combo_ord.addItem(str(num_o), num_o)
            with QSignalBlocker(combo_ord):
                idx_o = combo_ord.findData(max(1, min(total_caps, orden_int)))
                if idx_o >= 0:
                    combo_ord.setCurrentIndex(idx_o)
            combo_ord.currentIndexChanged.connect(
                lambda _i, c=cid, cb=combo_ord: self._actualizar_orden(c, int(cb.currentData() or 1))
            )
            fila_ord = QHBoxLayout()
            fila_ord.setSpacing(6)
            fila_ord.addWidget(lbl_ord_hist)
            fila_ord.addWidget(combo_ord, 1)
            c_lay.addLayout(fila_ord)

            hitos_cap = hitos_por_cap.get(cid, [])
            if hitos_cap:
                lbl_h_tit = QLabel("HITOS")
                lbl_h_tit.setObjectName("tl_subtitulo")
                c_lay.addWidget(lbl_h_tit)
                for h in hitos_cap:
                    atr = h.get("atributos") or {}
                    h_card = _HitoCardFrame()
                    h_card.setObjectName("tl_hito_card")
                    h_card.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                    hl = QVBoxLayout(h_card)
                    hl.setContentsMargins(8, 6, 8, 6)
                    part = (atr.get("participantes") or "").strip()
                    fec_h = (atr.get("fecha") or "").strip()
                    desc_h = (atr.get("descripcion") or "").strip()
                    partes_txt = [h["nombre"]]
                    if fec_h:
                        partes_txt.append(f"Fecha: {fec_h}")
                    if part:
                        partes_txt.append(f"Participantes: {part}")
                    if desc_h:
                        partes_txt.append(desc_h)
                    lbl_h = QLabel("\n".join(partes_txt))
                    lbl_h.setWordWrap(True)
                    hl.addWidget(lbl_h)
                    h_card.clicked.connect(lambda hid=h["id"]: self.editar_hito_solicitado.emit(hid))
                    c_lay.addWidget(h_card)

            btn_add_h = QPushButton("+ Añadir hito aquí")
            btn_add_h.setObjectName("tl_btn_add_hito")
            btn_add_h.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_add_h.clicked.connect(lambda _=False, c=cid: self.crear_hito_solicitado.emit(c))
            c_lay.addWidget(btn_add_h)

            self.lay_cards.addWidget(card, 0, Qt.AlignmentFlag.AlignTop)

            if pos_int < len(elementos) - 1:
                flecha = QLabel("→")
                flecha.setObjectName("tl_flecha")
                self.lay_cards.addWidget(flecha, 0, Qt.AlignmentFlag.AlignVCenter)

    def _actualizar_fecha(self, cap_id: str, fecha: str):
        meta = dict(self._cronologia.get(cap_id) or {})
        meta["fecha_interna"] = fecha.strip()
        self._cronologia[cap_id] = meta
        self.cronologia_cambiada.emit(dict(self._cronologia))

    def _actualizar_orden(self, cap_id: str, orden: int):
        meta = dict(self._cronologia.get(cap_id) or {})
        meta["orden_interno"] = int(orden)
        self._cronologia[cap_id] = meta
        self._reconstruir()
        self.cronologia_cambiada.emit(dict(self._cronologia))

    def _mostrar_ayuda(self):
        QMessageBox.information(
            self,
            "Ayuda · Línea de tiempo",
            "La Línea de tiempo ordena los capítulos según cuándo ocurren en la historia "
            "(«Orden en la historia»), independientemente del orden de lectura.\n\n"
            "Un hito es un suceso clave (una muerte, un pacto, un viaje) que puedes añadir en cualquier "
            "capítulo con «+ Añadir hito aquí» y editarlo haciendo clic sobre su tarjeta.",
        )

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        if not self.isVisible():
            self._estilo_pendiente = True
            return
        self._estilo_pendiente = False
        self._aplicar_estilo()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if getattr(self, "_estilo_pendiente", False):
            self._estilo_pendiente = False
            self._aplicar_estilo()

    def _aplicar_estilo(self):
        t = self.paleta
        self.setStyleSheet(f"""
            #timeline_view, #tl_scroll, #tl_contenedor {{
                background-color: {t['bg']};
            }}
            #tl_toolbar {{
                background-color: {t['panel']};
                border-bottom: 1px solid {t['line']};
            }}
            #tl_titulo {{
                font-size: 13px;
                font-weight: 600;
                color: {t['head']};
            }}
            #tl_subtitulo {{
                font-size: 11px;
                color: {t['muted']};
            }}
            #tl_card {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 8px;
            }}
            #tl_badge_lectura {{
                font-size: 10.5px;
                color: {t['muted']};
                background-color: {t['hover']};
                border-radius: 4px;
                padding: 2px 6px;
            }}
            #tl_badge_salto {{
                font-size: 10.5px;
                font-weight: 600;
                color: {t['gold']};
                background-color: {t['hover']};
                border: 1px solid {t['gold']};
                border-radius: 4px;
                padding: 1px 6px;
            }}
            #tl_cap_btn {{
                font-family: 'Georgia', serif;
                font-size: 14px;
                font-weight: 600;
                color: {t['head']};
            }}
            #tl_hito_card {{
                text-align: left;
                background-color: {t['hover']};
                border: 1px solid {t['gold']};
                border-radius: 6px;
                padding: 6px 8px;
                color: {t['text']};
                font-size: 11.5px;
            }}
            #tl_btn_hito, #tl_btn_add_hito {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 4px 10px;
                color: {t['blue']};
                font-size: 11.5px;
            }}
            #tl_btn_hito:hover, #tl_btn_add_hito:hover {{
                background-color: {t['hover']};
            }}
            #tl_flecha {{
                font-size: 18px;
                color: {t['dim']};
            }}
        """)
