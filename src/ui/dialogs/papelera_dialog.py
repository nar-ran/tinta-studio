"""Diálogo de Papelera de capítulos con vista previa de solo lectura (R7-08)."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.theme_manager import (
    ThemeManager,
    fuente_interfaz,
    fuente_libro_predeterminada,
    obtener_color_papel,
    obtener_estilo_dialogos,
    obtener_paleta,
    obtener_tinta_papel,
)


class PapeleraDialog(QDialog):
    """Muestra capítulos en la papelera con vista previa y acciones de restauración."""

    def __init__(
        self,
        papelera: list,
        fuente: str = "",
        tamano: int = 13,
        tema: str | None = None,
        on_restaurar: Callable[[int], None] | None = None,
        on_eliminar: Callable[[int], None] | None = None,
        on_vaciar: Callable[[], None] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("PapeleraDialog")
        self.setWindowTitle("Papelera de capítulos")
        self.setMinimumSize(760, 480)
        self.setModal(True)

        self._papelera = papelera
        self._fuente = fuente or fuente_libro_predeterminada()
        self._tamano = int(tamano or 13)
        self._tema = tema or ThemeManager.instancia().tema_actual()
        self._paleta = obtener_paleta(self._tema)
        self._on_restaurar = on_restaurar
        self._on_eliminar = on_eliminar
        self._on_vaciar = on_vaciar

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        self.cabecera = QFrame()
        self.cabecera.setObjectName("papelera_cabecera")
        self.cabecera.setFixedHeight(40)
        lay_cab = QHBoxLayout(self.cabecera)
        lay_cab.setContentsMargins(16, 0, 8, 0)
        lbl_tit = QLabel("Papelera de capítulos")
        lbl_tit.setObjectName("papelera_titulo_cab")
        lay_cab.addWidget(lbl_tit)
        lay_cab.addStretch(1)
        self.btn_cerrar_x = QPushButton("×")
        self.btn_cerrar_x.setObjectName("papelera_btn_x")
        self.btn_cerrar_x.setFixedSize(30, 30)
        self.btn_cerrar_x.setFlat(True)
        self.btn_cerrar_x.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cerrar_x.clicked.connect(self.accept)
        lay_cab.addWidget(self.btn_cerrar_x)
        raiz.addWidget(self.cabecera)

        self.lbl_vacio = QLabel(
            "La papelera está vacía. Los capítulos que envíes a la papelera aparecerán aquí "
            "para poder leerlos, restaurarlos a su posición original o eliminarlos definitivamente."
        )
        self.lbl_vacio.setWordWrap(True)
        self.lbl_vacio.setObjectName("dialog_desc")
        self.lbl_vacio.setContentsMargins(18, 18, 18, 18)
        raiz.addWidget(self.lbl_vacio)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setHandleWidth(1)

        self.panel_izq = QFrame()
        self.panel_izq.setObjectName("papelera_panel_izq")
        self.panel_izq.setMinimumWidth(230)
        self.panel_izq.setMaximumWidth(280)
        lay_izq = QVBoxLayout(self.panel_izq)
        lay_izq.setContentsMargins(6, 6, 6, 6)
        lay_izq.setSpacing(0)

        self.lista = QListWidget()
        self.lista.setObjectName("papelera_lista")
        self.lista.setFrameShape(QFrame.Shape.NoFrame)
        self.lista.setSpacing(3)
        self.lista.currentRowChanged.connect(self._al_seleccionar)
        lay_izq.addWidget(self.lista)
        self.splitter.addWidget(self.panel_izq)

        self.panel_der = QFrame()
        self.panel_der.setObjectName("papelera_panel_der")
        lay_der = QVBoxLayout(self.panel_der)
        lay_der.setContentsMargins(16, 16, 16, 16)
        lay_der.setSpacing(10)

        self.lbl_preview_titulo = QLabel("—")
        self.lbl_preview_titulo.setObjectName("papelera_preview_titulo")
        f_prev_t = QFont(fuente_interfaz(), 15)
        f_prev_t.setWeight(QFont.Weight.DemiBold)
        self.lbl_preview_titulo.setFont(f_prev_t)
        lay_der.addWidget(self.lbl_preview_titulo)

        self.preview_texto = QTextEdit()
        self.preview_texto.setObjectName("papelera_preview_hoja")
        self.preview_texto.setReadOnly(True)
        self.preview_texto.setFrameShape(QFrame.Shape.NoFrame)
        self.preview_texto.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.preview_texto.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.preview_texto.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.preview_texto.setViewportMargins(6, 2, 6, 2)
        f_prev = QFont(self._fuente, self._tamano)
        self.preview_texto.setFont(f_prev)
        self.preview_texto.document().setDefaultFont(f_prev)
        self.preview_texto.document().setDocumentMargin(18)
        lay_der.addWidget(self.preview_texto, 1)

        self.btn_notas = QPushButton("▸ Notas de escena")
        self.btn_notas.setObjectName("papelera_btn_notas")
        self.btn_notas.setFlat(True)
        self.btn_notas.setCheckable(True)
        self.btn_notas.setChecked(False)
        self.btn_notas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_notas.toggled.connect(self._toggle_notas)
        lay_der.addWidget(self.btn_notas)

        self.frame_notas = QFrame()
        self.frame_notas.setObjectName("papelera_frame_notas")
        self.frame_notas.setVisible(False)
        lay_n = QVBoxLayout(self.frame_notas)
        lay_n.setContentsMargins(4, 2, 4, 2)
        self.lbl_notas = QLabel("Sin notas.")
        self.lbl_notas.setObjectName("papelera_lbl_notas")
        self.lbl_notas.setWordWrap(True)
        lay_n.addWidget(self.lbl_notas)
        lay_der.addWidget(self.frame_notas)

        self.splitter.addWidget(self.panel_der)
        self.splitter.setSizes([240, 480])
        raiz.addWidget(self.splitter, 1)

        self.pie = QFrame()
        self.pie.setObjectName("papelera_pie")
        fila_btn = QHBoxLayout(self.pie)
        fila_btn.setContentsMargins(16, 12, 16, 12)
        fila_btn.setSpacing(8)

        self.btn_restaurar = QPushButton("Restaurar")
        self.btn_restaurar.setObjectName("papelera_btn_restaurar")
        self.btn_restaurar.setFixedHeight(32)
        self.btn_restaurar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_restaurar.clicked.connect(self._restaurar_actual)
        fila_btn.addWidget(self.btn_restaurar)

        self.btn_eliminar = QPushButton("Eliminar definitivamente")
        self.btn_eliminar.setObjectName("papelera_btn_sec")
        self.btn_eliminar.setFixedHeight(32)
        self.btn_eliminar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_eliminar.clicked.connect(self._eliminar_actual)
        fila_btn.addWidget(self.btn_eliminar)

        self.btn_vaciar = QPushButton("Vaciar papelera")
        self.btn_vaciar.setObjectName("papelera_btn_sec")
        self.btn_vaciar.setFixedHeight(32)
        self.btn_vaciar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_vaciar.clicked.connect(self._vaciar_todo)
        fila_btn.addWidget(self.btn_vaciar)

        fila_btn.addStretch(1)
        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setObjectName("papelera_btn_sec")
        self.btn_cerrar.setFixedHeight(32)
        self.btn_cerrar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cerrar.clicked.connect(self.accept)
        fila_btn.addWidget(self.btn_cerrar)
        raiz.addWidget(self.pie)

        self._aplicar_estilo()
        self._repoblar()
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self._tema = paleta.get("id", ThemeManager.instancia().tema_actual())
        self._paleta = dict(paleta)
        self._aplicar_estilo()

    def _aplicar_estilo(self):
        papel_key = ThemeManager.instancia().papel_actual()
        paper = obtener_color_papel(papel_key, self._tema)
        paper_ink = obtener_tinta_papel(papel_key, self._tema)
        p = self._paleta
        bg = p.get("bg", "#E7E1D6")
        panel = p.get("panel", "#F3EFE7")
        hover = p.get("hover", "#EDE7DC")
        line = p.get("line", "#D3CBBD")
        head = p.get("head", "#221E1A")
        text = p.get("text", "#2C2825")
        muted = p.get("muted", "#73695D")
        gold = p.get("gold", "#9A6B1E")
        on_col = p.get("on", "#FFFFFF")

        self.setStyleSheet(
            obtener_estilo_dialogos(self._tema)
            + f"""
            #PapeleraDialog {{ background-color: {bg}; }}
            #papelera_cabecera {{
                background-color: {panel};
                border-bottom: 1px solid {line};
            }}
            #papelera_titulo_cab {{
                font-size: 13px;
                font-weight: 600;
                color: {head};
                background: transparent;
            }}
            #papelera_btn_x {{
                background: transparent;
                border: none;
                color: {muted};
                font-size: 17px;
                border-radius: 4px;
            }}
            #papelera_btn_x:hover {{
                background-color: {hover};
                color: {head};
            }}
            #papelera_panel_izq {{
                background-color: {panel};
                border-right: 1px solid {line};
            }}
            #papelera_panel_der {{
                background-color: {bg};
            }}
            #papelera_lista {{
                background: transparent;
                border: none;
                outline: none;
            }}
            #papelera_lista::item {{
                background: transparent;
                border: none;
                border-left: 2px solid transparent;
                border-radius: 4px;
                padding: 2px;
            }}
            #papelera_lista::item:selected {{
                background-color: {hover};
                border-left: 2px solid {gold};
            }}
            #papelera_lista::item:hover:!selected {{
                background-color: {hover};
            }}
            #papelera_preview_titulo {{
                color: {head};
                background: transparent;
            }}
            #papelera_preview_hoja {{
                background-color: {paper};
                color: {paper_ink};
                border: 1px solid {line};
                border-radius: 4px;
            }}
            #papelera_preview_hoja QScrollBar:vertical {{
                background: transparent;
                width: 9px;
                margin: 4px 2px 4px 0px;
            }}
            #papelera_preview_hoja QScrollBar::handle:vertical {{
                background: {muted};
                min-height: 24px;
                border-radius: 4px;
            }}
            #papelera_preview_hoja QScrollBar::handle:vertical:hover {{
                background: {gold};
            }}
            #papelera_btn_notas {{
                text-align: left;
                padding: 2px 0;
                font-size: 12.5px;
                color: {text};
                background: transparent;
                border: none;
            }}
            #papelera_lbl_notas {{
                color: {muted};
                font-size: 12.5px;
                font-style: italic;
                background: transparent;
            }}
            #papelera_pie {{
                background-color: {panel};
                border-top: 1px solid {line};
            }}
            #papelera_btn_restaurar {{
                background-color: {gold};
                color: {on_col};
                border: none;
                border-radius: 4px;
                padding: 0 14px;
                font-size: 13px;
                font-weight: 600;
            }}
            #papelera_btn_restaurar:disabled {{
                opacity: 0.5;
            }}
            #papelera_btn_sec {{
                background: transparent;
                border: 1px solid {line};
                border-radius: 4px;
                color: {text};
                padding: 0 14px;
                font-size: 13px;
            }}
            #papelera_btn_sec:hover {{
                background-color: {hover};
            }}
            #papelera_btn_sec:disabled {{
                color: {muted};
            }}
            """
        )

    def _repoblar(self):
        self.lista.clear()
        head = self._paleta.get("head", "#221E1A")
        muted = self._paleta.get("muted", "#73695D")
        for c in reversed(self._papelera):
            fecha = getattr(c, "_fecha_borrado", "") or ""
            etiq_f = f" · {fecha}" if fecha else ""
            it = QListWidgetItem()
            w_item = QWidget()
            w_item.setStyleSheet("background: transparent;")
            v_item = QVBoxLayout(w_item)
            v_item.setContentsMargins(10, 7, 10, 7)
            v_item.setSpacing(3)
            lbl_t = QLabel(c.titulo or "Sin título")
            lbl_t.setWordWrap(True)
            f_item_t = QFont(fuente_interfaz(), 10)
            f_item_t.setWeight(QFont.Weight.DemiBold)
            lbl_t.setFont(f_item_t)
            lbl_t.setStyleSheet(f"color: {head}; background: transparent;")
            lbl_m = QLabel(f"{c.palabras} pal.{etiq_f}")
            lbl_m.setStyleSheet(f"color: {muted}; font-size: 11px; background: transparent;")
            v_item.addWidget(lbl_t)
            v_item.addWidget(lbl_m)
            it.setSizeHint(w_item.sizeHint())
            self.lista.addItem(it)
            self.lista.setItemWidget(it, w_item)

        hay = bool(self._papelera)
        self.lbl_vacio.setVisible(not hay)
        self.splitter.setVisible(hay)
        self.btn_restaurar.setEnabled(hay)
        self.btn_eliminar.setEnabled(hay)
        self.btn_vaciar.setEnabled(hay)
        if hay:
            self.lista.setCurrentRow(0)

    def _idx_real(self, row: int) -> int:
        return len(self._papelera) - 1 - row

    def _al_seleccionar(self, row: int):
        if row < 0 or row >= len(self._papelera):
            self.lbl_preview_titulo.setText("—")
            self.preview_texto.clear()
            self.lbl_notas.setText("Sin notas.")
            return
        cap = self._papelera[self._idx_real(row)]
        self.lbl_preview_titulo.setText(cap.titulo or "Sin título")
        contenido = cap.contenido or ""
        if "<" in contenido and ">" in contenido:
            self.preview_texto.setHtml(contenido)
        else:
            self.preview_texto.setPlainText(contenido)
        self.preview_texto.document().setDocumentMargin(18)
        cur = self.preview_texto.textCursor()
        cur.select(cur.SelectionType.Document)
        bf = cur.blockFormat()
        bf.setAlignment(Qt.AlignmentFlag.AlignJustify)
        bf.setTextIndent(28.0)
        bf.setLineHeight(170.0, 1)  # ProportionalHeight = 1
        cur.mergeBlockFormat(bf)
        notas = (cap.notas or "").strip()
        self.lbl_notas.setText(notas or "Sin notas.")

    def _toggle_notas(self, abierto: bool):
        self.frame_notas.setVisible(abierto)
        self.btn_notas.setText("▾ Notas de escena" if abierto else "▸ Notas de escena")

    def _restaurar_actual(self):
        row = self.lista.currentRow()
        if row < 0 or row >= len(self._papelera):
            return
        idx_real = self._idx_real(row)
        if self._on_restaurar is not None:
            self._on_restaurar(idx_real)
        self._repoblar()

    def _eliminar_actual(self):
        row = self.lista.currentRow()
        if row < 0 or row >= len(self._papelera):
            return
        idx_real = self._idx_real(row)
        cap = self._papelera[idx_real]
        resp = QMessageBox.question(
            self,
            "Eliminar definitivamente",
            f"¿Eliminar definitivamente «{cap.titulo}»? Esta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return
        if self._on_eliminar is not None:
            self._on_eliminar(idx_real)
        self._repoblar()

    def _vaciar_todo(self):
        if not self._papelera:
            return
        resp = QMessageBox.question(
            self,
            "Vaciar papelera",
            "¿Eliminar definitivamente todos los capítulos de la papelera?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return
        if self._on_vaciar is not None:
            self._on_vaciar()
        self._repoblar()
