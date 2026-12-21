"""Vista horizontal de Línea de tiempo narrativa (R5-17)."""

from __future__ import annotations

from typing import Dict, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.core.texto import etiqueta_capitulo_en_lista
from src.core.theme_manager import ThemeManager, fuente_interfaz, obtener_paleta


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
        b_lay.setContentsMargins(18, 12, 18, 12)
        b_lay.setSpacing(10)

        lbl_sub = QLabel(
            "Ordena los capítulos según cuándo ocurren en la historia, no según cuándo se leen. "
            "Un <b>hito</b> es un suceso importante (una muerte, un pacto, un viaje) que quieres ubicar en el tiempo."
        )
        lbl_sub.setObjectName("tl_subtitulo")
        lbl_sub.setWordWrap(True)
        b_lay.addWidget(lbl_sub, 1)

        self.lbl_estado_vacio_hitos = QLabel("")
        self.lbl_estado_vacio_hitos.setObjectName("tl_vacio_banner")
        self.lbl_estado_vacio_hitos.setToolTip("Usa «+ Añadir hito aquí» en el capítulo donde ocurre.")
        self.lbl_estado_vacio_hitos.hide()
        b_lay.addWidget(self.lbl_estado_vacio_hitos)

        self.btn_ayuda_tl = QPushButton("?")
        self.btn_ayuda_tl.setObjectName("tl_btn_ayuda")
        self.btn_ayuda_tl.setFixedSize(26, 26)
        self.btn_ayuda_tl.setToolTip("Ayuda sobre la Línea de tiempo")
        self.btn_ayuda_tl.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ayuda_tl.clicked.connect(self._mostrar_ayuda)
        self.btn_ayuda_tl.hide()
        raiz.addWidget(barra)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("tl_scroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.cont_cards = QWidget()
        self.cont_cards.setObjectName("tl_contenedor")
        self.lay_cards = QHBoxLayout(self.cont_cards)
        self.lay_cards.setContentsMargins(18, 18, 18, 18)
        self.lay_cards.setSpacing(14)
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
            card.setFixedWidth(218)
            card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(12, 12, 12, 12)
            c_lay.setSpacing(8)

            hdr = QHBoxLayout()
            hdr.setContentsMargins(0, 0, 0, 0)
            hdr.setSpacing(6)
            etiq = etiqueta_capitulo_en_lista(self._capitulos, idx_lectura, self._catalogos_seccion)
            lbl_cap_num = QLabel(etiq)
            lbl_cap_num.setObjectName("tl_cap_num")
            hdr.addWidget(lbl_cap_num)
            hdr.addStretch(1)

            btn_ord = QPushButton(f"Orden {orden_int}")
            btn_ord.setObjectName("tl_badge_orden")
            btn_ord.setToolTip("Orden en la historia (pulsa para cambiar)")
            btn_ord.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_ord.clicked.connect(
                lambda _=False, c=cid, b=btn_ord, tot=total_caps, act=orden_int: self._elegir_orden_menu(
                    c, b, tot, act
                )
            )
            hdr.addWidget(btn_ord)
            c_lay.addLayout(hdr)

            tit = (cap.get("titulo") or "").strip()
            btn_cap = QPushButton(tit or etiq)
            btn_cap.setObjectName("tl_cap_btn")
            btn_cap.setFlat(True)
            btn_cap.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_cap.setStyleSheet("text-align: left; border: none; padding: 0; background: transparent;")
            btn_cap.clicked.connect(lambda _=False, c=cid: self.ir_a_capitulo_solicitado.emit(c))
            c_lay.addWidget(btn_cap)

            inp_fecha = QLineEdit(fecha_int)
            inp_fecha.setObjectName("tl_fecha_input" if fecha_int else "tl_fecha_vacia")
            inp_fecha.setPlaceholderText("Sin fecha")
            inp_fecha.setToolTip("Fecha o época dentro de la historia (pulsa para editar)")
            inp_fecha.editingFinished.connect(
                lambda c=cid, w=inp_fecha: self._actualizar_fecha(c, w.text())
            )
            c_lay.addWidget(inp_fecha)

            hitos_cap = hitos_por_cap.get(cid, [])
            for h in hitos_cap:
                atr = h.get("atributos") or {}
                h_card = _HitoCardFrame()
                h_card.setObjectName("tl_hito_card")
                h_card.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                hl = QVBoxLayout(h_card)
                hl.setContentsMargins(10, 8, 10, 8)
                hl.setSpacing(3)
                lbl_hn = QLabel(h["nombre"])
                lbl_hn.setObjectName("tl_hito_nombre")
                f_hn = QFont(fuente_interfaz(), 10)
                f_hn.setWeight(QFont.Weight.DemiBold)
                lbl_hn.setFont(f_hn)
                lbl_hn.setWordWrap(True)
                hl.addWidget(lbl_hn)

                part = (atr.get("participantes") or "").strip()
                desc_h = (atr.get("descripcion") or "").strip()
                sub_h = part or desc_h
                if sub_h:
                    lbl_hs = QLabel(sub_h)
                    lbl_hs.setObjectName("tl_hito_sub")
                    lbl_hs.setWordWrap(True)
                    hl.addWidget(lbl_hs)
                h_card.clicked.connect(lambda hid=h["id"]: self.editar_hito_solicitado.emit(hid))
                c_lay.addWidget(h_card)

            btn_add_h = QPushButton("+ Añadir hito aquí")
            btn_add_h.setObjectName("tl_btn_add_hito")
            btn_add_h.setFlat(True)
            btn_add_h.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_add_h.clicked.connect(lambda _=False, c=cid: self.crear_hito_solicitado.emit(c))
            c_lay.addWidget(btn_add_h, 0, Qt.AlignmentFlag.AlignLeft)

            self.lay_cards.addWidget(card, 0, Qt.AlignmentFlag.AlignTop)

    def _elegir_orden_menu(self, cap_id: str, boton: QPushButton, total: int, actual: int):
        menu = QMenu(self)
        for num_o in range(1, max(1, total) + 1):
            act = menu.addAction(f"Orden {num_o}")
            if num_o == actual:
                act.setCheckable(True)
                act.setChecked(True)
            act.triggered.connect(lambda _=False, c=cap_id, n=num_o: self._actualizar_orden(c, n))
        menu.exec(boton.mapToGlobal(boton.rect().bottomLeft()))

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
        canvas = t.get("canvas", t["bg"])
        self.setStyleSheet(f"""
            #timeline_view, #tl_scroll, #tl_contenedor {{
                background-color: {canvas};
            }}
            #tl_toolbar {{
                background-color: {t['panel']};
                border-bottom: 1px solid {t['line']};
            }}
            #tl_subtitulo {{
                font-size: 12.5px;
                color: {t['muted']};
                background: transparent;
            }}
            #tl_card {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #tl_cap_num {{
                font-size: 11px;
                color: {t['muted']};
                background: transparent;
            }}
            #tl_badge_orden {{
                font-size: 11px;
                color: {t['muted']};
                background: transparent;
                border: 1px solid {t['line']};
                border-radius: 10px;
                padding: 1px 7px;
            }}
            #tl_badge_orden:hover {{
                background-color: {t['hover']};
                color: {t['head']};
            }}
            #tl_cap_btn {{
                font-family: '{fuente_interfaz()}';
                font-size: 14px;
                font-weight: 600;
                color: {t['head']};
            }}
            #tl_fecha_input {{
                font-size: 12px;
                color: {t['gold']};
                background: transparent;
                border: none;
                padding: 0;
            }}
            #tl_fecha_vacia {{
                font-size: 12px;
                color: {t['muted']};
                background: transparent;
                border: none;
                padding: 0;
            }}
            #tl_hito_card {{
                background-color: {t['bg']};
                border: 1px solid {t['line']};
                border-left: 3px solid {t['gold']};
                border-radius: 4px;
            }}
            #tl_hito_nombre {{
                font-family: '{fuente_interfaz()}';
                font-size: 13px;
                font-weight: 600;
                color: {t['head']};
                background: transparent;
            }}
            #tl_hito_sub {{
                font-size: 11px;
                color: {t['muted']};
                background: transparent;
            }}
            #tl_btn_add_hito {{
                background: transparent;
                border: none;
                padding: 0;
                color: {t['blue']};
                font-size: 12px;
                text-align: left;
            }}
            #tl_btn_add_hito:hover {{
                text-decoration: underline;
            }}
            #tl_scroll QScrollBar:horizontal {{
                background: transparent;
                height: 8px;
                margin: 0 4px 2px 4px;
            }}
            #tl_scroll QScrollBar::handle:horizontal {{
                background: {t['muted']};
                min-width: 28px;
                border-radius: 4px;
            }}
        """)
