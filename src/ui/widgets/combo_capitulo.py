"""Selector de capítulos reutilizable con búsqueda sin tildes y autocompletado (R9-05)."""

from __future__ import annotations

import unicodedata

from PySide6.QtCore import QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QCompleter


def normalizar_busqueda_capitulo(texto: str) -> str:
    """Normaliza texto a minúsculas sin tildes para búsqueda insensible a acentos."""
    nfd = unicodedata.normalize("NFD", str(texto or ""))
    sin_tildes = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return sin_tildes.lower().strip()


class _FiltroSinTildesProxyModel(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._filtro = ""

    def establecer_filtro(self, texto: str) -> None:
        nuevo = normalizar_busqueda_capitulo(texto)
        if nuevo == self._filtro:
            return
        self._filtro = nuevo
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        if not self._filtro:
            return True
        modelo = self.sourceModel()
        if modelo is None:
            return True
        idx = modelo.index(source_row, 0, source_parent)
        texto_item = normalizar_busqueda_capitulo(modelo.data(idx, Qt.ItemDataRole.DisplayRole) or "")
        return self._filtro in texto_item


class ComboCapitulo(QComboBox):
    """QComboBox editable con QCompleter insensible a mayúsculas/tildes y salto al seleccionado."""

    capitulo_elegido = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setMaxVisibleItems(14)
        self._ultimo_idx_valido = -1
        self._sincronizando = False

        self._proxy = _FiltroSinTildesProxyModel(self)
        self._proxy.setSourceModel(self.model())

        self._completer = QCompleter(self._proxy, self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.activated[QModelIndex].connect(self._al_activar_completer)
        self.setCompleter(self._completer)

        le = self.lineEdit()
        if le is not None:
            le.textEdited.connect(self._al_editar_texto)
            le.returnPressed.connect(self._al_pulsar_enter)
            le.editingFinished.connect(self._validar_o_revertir)

        self.currentIndexChanged.connect(self._registrar_indice_valido)

    def _fijar_cursor_inicio(self) -> None:
        le = self.lineEdit()
        if le is not None:
            le.setCursorPosition(0)

    def _registrar_indice_valido(self, idx: int) -> None:
        if idx >= 0:
            self._ultimo_idx_valido = idx
            self._fijar_cursor_inicio()

    def _al_editar_texto(self, texto: str) -> None:
        if self._sincronizando:
            return
        self._proxy.establecer_filtro(texto)
        if texto.strip():
            self._completer.complete()

    def _al_activar_completer(self, proxy_idx: QModelIndex) -> None:
        if not proxy_idx.isValid():
            return
        src_idx = self._proxy.mapToSource(proxy_idx)
        if src_idx.isValid():
            self.setCurrentIndex(src_idx.row())
            self._ultimo_idx_valido = src_idx.row()
            self.capitulo_elegido.emit(src_idx.row())

    def _al_pulsar_enter(self) -> None:
        le = self.lineEdit()
        if le is None:
            return
        texto = le.text().strip()
        if not texto:
            return
        self._proxy.establecer_filtro(texto)
        if self._proxy.rowCount() <= 0:
            self._validar_o_revertir()
            return
        fila_src = -1
        if texto.isdigit():
            for r in range(self._proxy.rowCount()):
                s_idx = self._proxy.mapToSource(self._proxy.index(r, 0))
                txt_item = normalizar_busqueda_capitulo(self.itemText(s_idx.row()))
                if f" {texto}" in txt_item or txt_item.startswith(f"{texto} ") or txt_item.endswith(texto):
                    fila_src = s_idx.row()
                    break
        if fila_src < 0:
            fila_src = self._proxy.mapToSource(self._proxy.index(0, 0)).row()
        if fila_src >= 0:
            self._sincronizando = True
            try:
                self.setCurrentIndex(fila_src)
                self._ultimo_idx_valido = fila_src
                self._proxy.establecer_filtro("")
            finally:
                self._sincronizando = False
            self._fijar_cursor_inicio()
            self.capitulo_elegido.emit(fila_src)

    def _validar_o_revertir(self) -> None:
        if self._sincronizando:
            return
        le = self.lineEdit()
        if le is None:
            return
        txt = normalizar_busqueda_capitulo(le.text())
        for i in range(self.count()):
            if normalizar_busqueda_capitulo(self.itemText(i)) == txt:
                if self.currentIndex() != i:
                    self.setCurrentIndex(i)
                self._ultimo_idx_valido = i
                self._proxy.establecer_filtro("")
                return
        # No coincide exactamente con ningún capítulo: vuelve al último válido
        if 0 <= self._ultimo_idx_valido < self.count():
            self._sincronizando = True
            try:
                self.setCurrentIndex(self._ultimo_idx_valido)
                le.setText(self.itemText(self._ultimo_idx_valido))
                self._proxy.establecer_filtro("")
            finally:
                self._sincronizando = False
        self._fijar_cursor_inicio()

    def showPopup(self) -> None:
        self._proxy.establecer_filtro("")
        super().showPopup()
        idx_cur = self.currentIndex()
        if 0 <= idx_cur < self.count():
            v = self.view()
            if v is not None:
                v.scrollTo(
                    self.model().index(idx_cur, 0),
                    QAbstractItemView.ScrollHint.PositionAtCenter,
                )

    def focusOutEvent(self, event) -> None:
        self._validar_o_revertir()
        self._fijar_cursor_inicio()
        super().focusOutEvent(event)
