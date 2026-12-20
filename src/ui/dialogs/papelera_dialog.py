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
        fuente: str = "Georgia",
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
        self._fuente = fuente or "Georgia"
        self._tamano = int(tamano or 13)
        self._tema = tema or ThemeManager.instancia().tema_actual()
        self._paleta = obtener_paleta(self._tema)
        self._on_restaurar = on_restaurar
        self._on_eliminar = on_eliminar
        self._on_vaciar = on_vaciar

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(18, 16, 18, 16)
        raiz.setSpacing(12)

        lbl_tit = QLabel("PAPELERA DE CAPÍTULOS")
        lbl_tit.setObjectName("dialog_titulo")
        raiz.addWidget(lbl_tit)

        self.lbl_vacio = QLabel(
            "La papelera está vacía. Los capítulos que envíes a la papelera aparecerán aquí "
            "para poder leerlos, restaurarlos a su posición original o eliminarlos definitivamente."
        )
        self.lbl_vacio.setWordWrap(True)
        self.lbl_vacio.setObjectName("dialog_desc")
        raiz.addWidget(self.lbl_vacio)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.lista = QListWidget()
        self.lista.setMinimumWidth(230)
        self.lista.currentRowChanged.connect(self._al_seleccionar)
        self.splitter.addWidget(self.lista)

        panel_der = QWidget()
        lay_der = QVBoxLayout(panel_der)
        lay_der.setContentsMargins(10, 0, 0, 0)
        lay_der.setSpacing(8)

        self.lbl_preview_titulo = QLabel("—")
        self.lbl_preview_titulo.setFont(QFont("Georgia", 14))
        lay_der.addWidget(self.lbl_preview_titulo)

        self.preview_texto = QTextEdit()
        self.preview_texto.setObjectName("papelera_preview_hoja")
        self.preview_texto.setReadOnly(True)
        self.preview_texto.setFont(QFont(self._fuente, self._tamano))
        lay_der.addWidget(self.preview_texto, 1)

        self.btn_notas = QPushButton("▸ Notas de escena")
        self.btn_notas.setFlat(True)
        self.btn_notas.setCheckable(True)
        self.btn_notas.setChecked(False)
        self.btn_notas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_notas.setStyleSheet("text-align: left; padding: 2px 0;")
        self.btn_notas.toggled.connect(self._toggle_notas)
        lay_der.addWidget(self.btn_notas)

        self.frame_notas = QFrame()
        self.frame_notas.setVisible(False)
        lay_n = QVBoxLayout(self.frame_notas)
        lay_n.setContentsMargins(8, 4, 8, 4)
        self.lbl_notas = QLabel("Sin notas de escena.")
        self.lbl_notas.setWordWrap(True)
        lay_n.addWidget(self.lbl_notas)
        lay_der.addWidget(self.frame_notas)

        self.splitter.addWidget(panel_der)
        self.splitter.setSizes([250, 490])
        raiz.addWidget(self.splitter, 1)

        fila_btn = QHBoxLayout()
        self.btn_restaurar = QPushButton("Restaurar")
        self.btn_restaurar.setObjectName("btn_primario")
        self.btn_restaurar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_restaurar.clicked.connect(self._restaurar_actual)
        fila_btn.addWidget(self.btn_restaurar)

        self.btn_eliminar = QPushButton("Eliminar definitivamente")
        self.btn_eliminar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_eliminar.clicked.connect(self._eliminar_actual)
        fila_btn.addWidget(self.btn_eliminar)

        self.btn_vaciar = QPushButton("Vaciar papelera")
        self.btn_vaciar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_vaciar.clicked.connect(self._vaciar_todo)
        fila_btn.addWidget(self.btn_vaciar)

        fila_btn.addStretch(1)
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.accept)
        fila_btn.addWidget(btn_cerrar)
        raiz.addLayout(fila_btn)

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
        line = self._paleta.get("line", "#D3CBBD")
        self.setStyleSheet(obtener_estilo_dialogos(self._tema))
        self.preview_texto.setStyleSheet(
            f"#papelera_preview_hoja {{ background-color: {paper}; color: {paper_ink}; "
            f"border: 1px solid {line}; border-radius: 4px; padding: 14px; }}"
        )

    def _repoblar(self):
        self.lista.clear()
        muted = self._paleta.get("muted", "#73695D")
        for c in reversed(self._papelera):
            fecha = getattr(c, "_fecha_borrado", "") or ""
            etiq_f = f" · {fecha}" if fecha else ""
            it = QListWidgetItem()
            w_item = QWidget()
            v_item = QVBoxLayout(w_item)
            v_item.setContentsMargins(8, 6, 8, 6)
            v_item.setSpacing(2)
            lbl_t = QLabel(c.titulo or "Sin título")
            lbl_t.setWordWrap(True)
            lbl_m = QLabel(f"{c.palabras} pal.{etiq_f}")
            lbl_m.setStyleSheet(f"color: {muted}; font-size: 11px;")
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
            self.lbl_notas.setText("Sin notas de escena.")
            return
        cap = self._papelera[self._idx_real(row)]
        self.lbl_preview_titulo.setText(cap.titulo or "Sin título")
        contenido = cap.contenido or ""
        if "<" in contenido and ">" in contenido:
            self.preview_texto.setHtml(contenido)
        else:
            self.preview_texto.setPlainText(contenido)
        notas = (cap.notas or "").strip()
        self.lbl_notas.setText(notas or "Sin notas de escena.")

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
