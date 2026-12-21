from datetime import datetime
import uuid
from typing import List
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListView, QStyledItemDelegate, QStyle,
    QAbstractItemView, QMenu, QMessageBox, QLineEdit
)
from PySide6.QtCore import (
    Signal, Qt, QSize, QRect, QRectF, QAbstractListModel,
    QModelIndex, QMimeData, QByteArray
)
from PySide6.QtGui import (
    QPainter, QColor, QFont, QFontMetrics, QCursor, QKeySequence, QShortcut
)

from src.core.modelo import Capitulo
from src.core.texto import etiqueta_capitulo_en_lista
from src.core.theme_manager import obtener_paleta, fuente_interfaz, ThemeManager
from src.core.icon_manager import obtener_icono
from src.ui.widgets.combo_capitulo import normalizar_busqueda_capitulo


class CapituloListModel(QAbstractListModel):
    """Modelo Qt sobre la lista de Capitulo para QListView con soporte de reordenamiento."""

    MIME_TIPO = "application/x-tinta-capitulo-row"

    def __init__(self, capitulos: List[Capitulo] | None = None, parent=None):
        super().__init__(parent)
        self._capitulos: List[Capitulo] = list(capitulos or [])

    def rowCount(self, parent=QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._capitulos)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._capitulos)):
            return None
        cap = self._capitulos[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return cap.titulo
        if role == Qt.ItemDataRole.ToolTipRole:
            etiquetas_estado = {
                "borrador": "Borrador",
                "revisado": "Revisado",
                "final": "Final",
            }
            est = etiquetas_estado.get((cap.estado or "borrador").lower(), "Borrador")
            return f"Estado: {est}"
        if role == Qt.ItemDataRole.UserRole:
            return cap.a_dict()
        return None

    def capitulo_en(self, row: int) -> Capitulo | None:
        if 0 <= row < len(self._capitulos):
            return self._capitulos[row]
        return None

    def todos(self) -> List[Capitulo]:
        for idx, cap in enumerate(self._capitulos):
            cap.orden = idx
        return self._capitulos

    def establecer_capitulos(self, capitulos: List[Capitulo]):
        self.beginResetModel()
        self._capitulos = list(capitulos)
        self.endResetModel()

    def insertar_capitulo(self, row: int, cap: Capitulo):
        row = max(0, min(row, len(self._capitulos)))
        self.beginInsertRows(QModelIndex(), row, row)
        self._capitulos.insert(row, cap)
        self.endInsertRows()

    def remover_capitulo(self, row: int) -> Capitulo | None:
        if not (0 <= row < len(self._capitulos)):
            return None
        self.beginRemoveRows(QModelIndex(), row, row)
        cap = self._capitulos.pop(row)
        self.endRemoveRows()
        return cap

    def notificar_cambio(self, row: int):
        if 0 <= row < len(self._capitulos):
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx)

    def setData(self, index: QModelIndex, value, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if not index.isValid() or role != Qt.ItemDataRole.EditRole:
            return False
        titulo = str(value).strip()
        if not titulo:
            return False
        cap = self._capitulos[index.row()]
        if cap.titulo != titulo:
            cap.titulo = titulo
            cap._sucio = True
            self.dataChanged.emit(index, index, [Qt.ItemDataRole.EditRole])
        return True

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        base = super().flags(index)
        if index.isValid():
            return base | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsEditable
        return base | Qt.ItemFlag.ItemIsDropEnabled

    def supportedDropActions(self) -> Qt.DropAction:
        return Qt.DropAction.MoveAction

    def mimeTypes(self) -> List[str]:
        return [self.MIME_TIPO]

    def mimeData(self, indexes: List[QModelIndex]) -> QMimeData:
        mime = QMimeData()
        if indexes:
            mime.setData(self.MIME_TIPO, QByteArray(str(indexes[0].row()).encode("utf-8")))
        return mime

    def dropMimeData(self, data: QMimeData, action: Qt.DropAction, row: int, column: int, parent: QModelIndex) -> bool:
        if action != Qt.DropAction.MoveAction or not data.hasFormat(self.MIME_TIPO):
            return False
        try:
            origen = int(bytes(data.data(self.MIME_TIPO)).decode("utf-8"))
        except ValueError:
            return False
        if row == -1:
            destino = parent.row() if parent.isValid() else len(self._capitulos)
        else:
            destino = row
        if origen == destino or origen + 1 == destino:
            return False
        if not (0 <= origen < len(self._capitulos)):
            return False

        self.beginMoveRows(QModelIndex(), origen, origen, QModelIndex(), destino)
        cap = self._capitulos.pop(origen)
        if destino > origen:
            destino -= 1
        self._capitulos.insert(destino, cap)
        self.endMoveRows()

        for i, c in enumerate(self._capitulos):
            if c.orden != i:
                c.orden = i
                c._sucio = True
        return True


class _CapituloListView(QListView):
    def count(self) -> int:
        m = self.model()
        return m.rowCount() if m is not None else 0


class ChapterDelegate(QStyledItemDelegate):
    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.icon_drag = obtener_icono("ph.dots-six-vertical", color=self.paleta["dim"], tamano=13)
        self._catalogos_seccion: list[dict] | None = None
        self._cache_etiquetas_key = None
        self._cache_etiquetas: list[str] = []

    def actualizar_tema(self, tema: str):
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.icon_drag = obtener_icono("ph.dots-six-vertical", color=self.paleta["dim"], tamano=13)

    def _etiqueta_para_index(self, index) -> str:
        modelo = index.model()
        if modelo is None or not index.isValid():
            return ""
        n = modelo.rowCount()
        caps = getattr(modelo, "_capitulos", None)
        if caps is None:
            caps = [modelo.index(row, 0).data(Qt.ItemDataRole.UserRole) or {} for row in range(n)]
        tipos_key = tuple(
            (c.tipo if hasattr(c, "tipo") else (c.get("tipo") if isinstance(c, dict) else "capitulo"))
            for c in caps
        )
        cat_key = tuple(
            (s.get("clave"), s.get("etiqueta_corta"), s.get("numeracion"))
            for s in (self._catalogos_seccion or [])
        )
        key = (id(modelo), n, tipos_key, cat_key)
        if key != self._cache_etiquetas_key or len(self._cache_etiquetas) != n:
            self._cache_etiquetas = [
                etiqueta_capitulo_en_lista(caps, r, self._catalogos_seccion) for r in range(n)
            ]
            self._cache_etiquetas_key = key
        row = index.row()
        return self._cache_etiquetas[row] if 0 <= row < n else ""

    def sizeHint(self, option, index):
        return QSize(206, 48)

    def createEditor(self, parent, option, index):
        editor = QLineEdit(parent)
        editor.setFrame(False)
        return editor

    def setEditorData(self, editor, index):
        data = index.data(Qt.ItemDataRole.UserRole) or {}
        editor.setText(data.get("titulo", ""))
        editor.selectAll()

    def setModelData(self, editor, model, index):
        model.setData(index, editor.text(), Qt.ItemDataRole.EditRole)

    def paint(self, painter: QPainter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        data = index.data(Qt.ItemDataRole.UserRole) or {}
        num = self._etiqueta_para_index(index)
        title = data.get("titulo", "")
        words = data.get("palabras", 0)

        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        card_rect = option.rect.adjusted(2, 1, -2, -1)

        if is_selected:
            painter.setBrush(QColor(self.paleta["hover"]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(card_rect, 4, 4)
            painter.setBrush(QColor(self.paleta["gold"]))
            painter.drawRoundedRect(QRectF(card_rect.left(), card_rect.top() + 5, 2, card_rect.height() - 10), 1, 1)
        elif is_hovered:
            painter.setBrush(QColor(self.paleta["hover"]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(card_rect, 4, 4)

        icon_rect = QRect(card_rect.left() + 7, card_rect.top() + (card_rect.height() - 14) // 2, 14, 14)
        self.icon_drag.paint(painter, icon_rect)

        ui_fam = fuente_interfaz()
        str_words = f"{words:,} pal.".replace(",", ".")
        font_words = QFont(ui_fam, 9)
        painter.setFont(font_words)
        fm_words = QFontMetrics(font_words)
        words_w = fm_words.horizontalAdvance(str_words)
        words_rect = QRect(card_rect.right() - words_w - 8, card_rect.top(), words_w, card_rect.height())
        painter.setPen(QColor(self.paleta["dim"]))
        painter.drawText(words_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, str_words)

        text_left = card_rect.left() + 25
        text_right = words_rect.left() - 6
        text_w = max(10, text_right - text_left)

        font_num = QFont(ui_fam, 8)
        font_num.setWeight(QFont.Weight.Medium)
        painter.setFont(font_num)
        painter.setPen(QColor(self.paleta["muted"]))
        painter.drawText(QRect(text_left, card_rect.top() + 6, text_w, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, num)

        estado = data.get("estado", "borrador") or "borrador"
        color_est = {"final": self.paleta["green"], "revisado": self.paleta["gold"]}.get(estado, self.paleta["dim"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color_est))
        painter.drawEllipse(card_rect.right() - 15, card_rect.top() + 9, 7, 7)

        font_title = QFont(fuente_interfaz(), 10)
        font_title.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font_title)
        color_title = self.paleta["head"] if is_selected else self.paleta["text"]
        painter.setPen(QColor(color_title))
        fm_title = QFontMetrics(font_title)
        elided_title = fm_title.elidedText(title, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRect(text_left, card_rect.top() + 22, text_w, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided_title)

        painter.restore()


class SidebarManuscript(QFrame):
    capitulo_seleccionado = Signal(dict)
    capitulos_actualizados = Signal(list)
    antes_de_duplicar = Signal()
    papelera_cambiada = Signal(int)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("sidebar_manuscript")
        self.setMinimumWidth(180)

        self._bloquear_senal_seleccion = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("sidebar_header")
        header.setFixedHeight(48)

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 14, 14, 10)
        header_layout.setSpacing(6)

        lbl_titulo = QLabel("CAPÍTULOS")
        lbl_titulo.setObjectName("sidebar_header_titulo")
        header_layout.addWidget(lbl_titulo)

        header_layout.addStretch(1)

        self.btn_nuevo = QPushButton("Capítulo")
        self.btn_nuevo.setObjectName("btn_nuevo_capitulo")
        self.btn_nuevo.setToolTip("Nuevo capítulo (Ctrl+N)")
        self.btn_nuevo.setFixedHeight(24)
        self.btn_nuevo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nuevo.setIcon(obtener_icono("ph.plus", color=self.paleta["blue"], tamano=12))
        self.btn_nuevo.setIconSize(QSize(12, 12))
        self.btn_nuevo.clicked.connect(self.agregar_nuevo_capitulo)
        header_layout.addWidget(self.btn_nuevo)

        layout.addWidget(header)

        busq_wrap = QFrame()
        busq_lay = QVBoxLayout(busq_wrap)
        busq_lay.setContentsMargins(10, 4, 10, 4)
        busq_lay.setSpacing(2)

        self.input_buscar_capitulo = QLineEdit()
        self.input_buscar_capitulo.setObjectName("sidebar_buscar_capitulo")
        self.input_buscar_capitulo.setPlaceholderText("Buscar capítulo… (Ctrl+G)")
        self.input_buscar_capitulo.setClearButtonEnabled(True)
        self.input_buscar_capitulo.textChanged.connect(self._aplicar_filtro_capitulos)
        busq_lay.addWidget(self.input_buscar_capitulo)

        self.lbl_filtro_nota = QLabel("Quita el filtro para reordenar")
        self.lbl_filtro_nota.setObjectName("sidebar_filtro_nota")
        self.lbl_filtro_nota.setStyleSheet(f"color: {self.paleta['dim']}; font-size: 10px;")
        self.lbl_filtro_nota.hide()
        busq_lay.addWidget(self.lbl_filtro_nota)

        QShortcut(
            QKeySequence(Qt.Key.Key_Escape),
            self.input_buscar_capitulo,
            activated=self.limpiar_filtro_capitulos,
            context=Qt.ShortcutContext.WidgetWithChildrenShortcut,
        )

        layout.addWidget(busq_wrap)

        self.modelo = CapituloListModel(parent=self)
        self.lista_capitulos = _CapituloListView()
        self.lista_capitulos.setObjectName("lista_capitulos")
        self.lista_capitulos.setModel(self.modelo)
        self.lista_capitulos.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.lista_capitulos.setMouseTracking(True)
        self.lista_capitulos.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lista_capitulos.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.lista_capitulos.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.lista_capitulos.setAcceptDrops(True)
        self.lista_capitulos.setDragEnabled(True)
        self.lista_capitulos.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        self.delegate = ChapterDelegate(tema=self.tema, parent=self.lista_capitulos)
        self.lista_capitulos.setItemDelegate(self.delegate)

        self.lista_capitulos.selectionModel().currentRowChanged.connect(self._on_indice_cambiado)
        self.lista_capitulos.doubleClicked.connect(lambda idx: self.renombrar_capitulo_fila(idx.row()))
        self.modelo.rowsMoved.connect(self._on_filas_reordenadas)
        self.modelo.dataChanged.connect(self._on_modelo_editado)

        self.lista_capitulos.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista_capitulos.customContextMenuRequested.connect(self._mostrar_menu_contextual)

        layout.addWidget(self.lista_capitulos, 1)

        QShortcut(
            QKeySequence.StandardKey.Delete,
            self.lista_capitulos,
            activated=self.eliminar_capitulo_seleccionado,
            context=Qt.ShortcutContext.WidgetWithChildrenShortcut,
        )

        self._papelera: List[Capitulo] = []
        self._vaciar_papelera_pendiente = False
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        self.btn_nuevo.setIcon(obtener_icono("ph.plus", color=self.paleta["blue"], tamano=12))
        if hasattr(self, "lbl_filtro_nota"):
            self.lbl_filtro_nota.setStyleSheet(f"color: {self.paleta['dim']}; font-size: 10px;")
        self.delegate.actualizar_tema(self.tema)
        self.lista_capitulos.viewport().update()

    def enfocar_buscador_capitulos(self) -> None:
        self.input_buscar_capitulo.setFocus()
        self.input_buscar_capitulo.selectAll()

    def limpiar_filtro_capitulos(self) -> None:
        self.input_buscar_capitulo.clear()

    def _aplicar_filtro_capitulos(self, texto: str) -> None:
        filtro = normalizar_busqueda_capitulo(texto)
        hay_filtro = bool(filtro)
        self.lista_capitulos.setDragEnabled(not hay_filtro)
        self.lista_capitulos.setAcceptDrops(not hay_filtro)
        self.lbl_filtro_nota.setVisible(hay_filtro)

        for row in range(self.modelo.rowCount()):
            if not hay_filtro:
                self.lista_capitulos.setRowHidden(row, False)
                continue
            idx = self.modelo.index(row, 0)
            cap = idx.data(Qt.ItemDataRole.UserRole) or {}
            tit = cap.titulo if hasattr(cap, "titulo") else str(cap.get("titulo", "") if isinstance(cap, dict) else "")
            etiq = self.delegate._etiqueta_para_index(idx)
            texto_fila = normalizar_busqueda_capitulo(f"{etiq} {tit}")
            self.lista_capitulos.setRowHidden(row, filtro not in texto_fila)

    def fila_actual(self) -> int:
        return self._fila_actual()

    def seleccionar_fila(self, row: int) -> None:
        self._seleccionar_fila(row)

    def capitulos_modelo(self) -> list:
        return self.modelo._capitulos

    def papelera(self) -> list:
        return list(self._papelera)

    def vaciar_papelera_pendiente(self) -> bool:
        return self._vaciar_papelera_pendiente

    def limpiar_vaciar_papelera_pendiente(self) -> None:
        self._vaciar_papelera_pendiente = False

    def _fila_actual(self) -> int:
        idx = self.lista_capitulos.currentIndex()
        return idx.row() if idx.isValid() else -1

    def _seleccionar_fila(self, row: int):
        if 0 <= row < self.modelo.rowCount():
            self.lista_capitulos.setCurrentIndex(self.modelo.index(row, 0))

    def cargar_capitulos(self, capitulos: list, seleccionar_indice: int = 0):
        self._bloquear_senal_seleccion = True
        lista_objs = [
            c if isinstance(c, Capitulo) else Capitulo.desde_dict(c)
            for c in (capitulos or [])
        ]
        self.modelo.establecer_capitulos(lista_objs)
        self._bloquear_senal_seleccion = False

        if self.modelo.rowCount() > 0:
            idx = max(0, min(seleccionar_indice, self.modelo.rowCount() - 1))
            self._seleccionar_fila(idx)

    def cargar_papelera(self, papelera: list):
        self._papelera = [
            c if isinstance(c, Capitulo) else Capitulo.desde_dict(c)
            for c in (papelera or [])
        ]
        self._vaciar_papelera_pendiente = False
        self.papelera_cambiada.emit(len(self._papelera))

    def obtener_capitulo_actual(self) -> dict:
        cap = self.modelo.capitulo_en(self._fila_actual())
        return cap.a_dict() if cap else {}

    def obtener_todos_los_capitulos(self) -> list:
        return [c.a_dict() for c in self.modelo.todos()]

    def obtener_total_palabras(self) -> int:
        return sum(c.palabras for c in self.modelo._capitulos)

    def actualizar_palabras_capitulo(self, cap_id: str, palabras: int):
        if not cap_id:
            self.actualizar_palabras_capitulo_actual(palabras)
            return
        for row, cap in enumerate(self.modelo._capitulos):
            if cap.id == cap_id:
                if cap.palabras != palabras:
                    cap.palabras = palabras
                    self.modelo.notificar_cambio(row)
                return

    def actualizar_palabras_capitulo_actual(self, palabras: int):
        row = self._fila_actual()
        cap = self.modelo.capitulo_en(row)
        if cap and cap.palabras != palabras:
            cap.palabras = palabras
            self.modelo.notificar_cambio(row)

    def obtener_etiqueta_capitulo(self, row: int) -> str:
        if row < 0 or row >= self.modelo.rowCount():
            return "Cap. I"
        return self.delegate._etiqueta_para_index(self.modelo.index(row, 0))

    def obtener_etiqueta_actual(self) -> str:
        return self.obtener_etiqueta_capitulo(self._fila_actual())

    def marcar_capitulo_actual_sucio(self):
        cap = self.modelo.capitulo_en(self._fila_actual())
        if cap:
            cap._sucio = True

    def actualizar_notas_capitulo_actual(self, notas: str):
        row = self._fila_actual()
        cap = self.modelo.capitulo_en(row)
        if cap and cap.notas != notas:
            cap.notas = notas
            cap._sucio = True

    def actualizar_contenido_capitulo_actual(self, contenido: str):
        row = self._fila_actual()
        cap = self.modelo.capitulo_en(row)
        if cap and cap.contenido != contenido:
            cap.contenido = contenido
            cap._sucio = True

    def actualizar_contenido_capitulo(self, cap_id: str, contenido: str):
        for cap in self.modelo._capitulos:
            if cap.id == cap_id:
                if cap.contenido != contenido:
                    cap.contenido = contenido
                    cap._sucio = True
                break

    def agregar_nuevo_capitulo(self):
        count = self.modelo.rowCount()
        nuevo_cap = Capitulo(
            id=str(uuid.uuid4()),
            tipo="capitulo",
            titulo="Nuevo capítulo",
            contenido="",
            notas="",
            palabras=0,
            orden=count,
            _sucio=True,
        )
        self.modelo.insertar_capitulo(count, nuevo_cap)
        self._seleccionar_fila(count)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def renombrar_capitulo_fila(self, row: int):
        if 0 <= row < self.modelo.rowCount():
            self.lista_capitulos.edit(self.modelo.index(row, 0))

    def _on_modelo_editado(self, top_left: QModelIndex, bottom_right: QModelIndex, roles=None):
        if not roles or Qt.ItemDataRole.EditRole not in roles:
            return
        row = top_left.row()
        if row == self._fila_actual():
            cap = self.modelo.capitulo_en(row)
            if cap:
                self.capitulo_seleccionado.emit(cap.a_dict())
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def renombrar_capitulo_seleccionado(self):
        self.renombrar_capitulo_fila(self._fila_actual())

    def duplicar_capitulo_seleccionado(self):
        self.antes_de_duplicar.emit()
        row = self._fila_actual()
        cap = self.modelo.capitulo_en(row)
        if not cap:
            return
        copia = Capitulo(
            id=str(uuid.uuid4()),
            tipo=cap.tipo,
            titulo=f"{cap.titulo} (copia)",
            contenido=cap.contenido,
            notas=cap.notas,
            palabras=cap.palabras,
            orden=row + 1,
            _sucio=True,
        )
        self.modelo.insertar_capitulo(row + 1, copia)
        self._seleccionar_fila(row + 1)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def eliminar_capitulo_seleccionado(self):
        row = self._fila_actual()
        cap = self.modelo.capitulo_en(row)
        if not cap:
            return
        if self.modelo.rowCount() <= 1:
            QMessageBox.information(self, "Capítulos", "El manuscrito debe tener al menos un capítulo.")
            return

        detalle = (
            f"¿Deseas enviar «{cap.titulo}» a la papelera?\nTiene {cap.palabras:,} palabras.".replace(",", ".")
            if cap.palabras > 0
            else f"¿Deseas enviar «{cap.titulo}» a la papelera?"
        )
        res = QMessageBox.question(
            self,
            "Eliminar capítulo",
            detalle,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if res != QMessageBox.StandardButton.Yes:
            return

        eliminado = self.modelo.remover_capitulo(row)
        if eliminado:
            eliminado._orden_original = row
            eliminado._fecha_borrado = datetime.now().strftime("%d/%m/%Y %H:%M")
            self._papelera.append(eliminado)
        nuevo_row = max(0, min(row, self.modelo.rowCount() - 1))
        self._seleccionar_fila(nuevo_row)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())
        self.papelera_cambiada.emit(len(self._papelera))

    def abrir_papelera(self):
        from src.ui.dialogs.papelera_dialog import PapeleraDialog

        def _restaurar(idx_real: int):
            cap = self._papelera.pop(idx_real)
            cap._sucio = True
            pos_orig = getattr(cap, "_orden_original", getattr(cap, "orden", self.modelo.rowCount()))
            pos = max(0, min(int(pos_orig), self.modelo.rowCount()))
            self.modelo.insertar_capitulo(pos, cap)
            self._seleccionar_fila(pos)
            self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())
            self.papelera_cambiada.emit(len(self._papelera))

        def _eliminar(idx_real: int):
            self._papelera.pop(idx_real)
            self._vaciar_papelera_pendiente = True
            self.papelera_cambiada.emit(len(self._papelera))

        def _vaciar():
            self._papelera.clear()
            self._vaciar_papelera_pendiente = True
            self.papelera_cambiada.emit(0)

        dlg = PapeleraDialog(
            self._papelera,
            tema=self.tema,
            on_restaurar=_restaurar,
            on_eliminar=_eliminar,
            on_vaciar=_vaciar,
            parent=self,
        )
        dlg.exec()

    def _on_indice_cambiado(self, current: QModelIndex, _previous: QModelIndex):
        if self._bloquear_senal_seleccion or not current.isValid():
            return
        cap = self.modelo.capitulo_en(current.row())
        if cap:
            self.capitulo_seleccionado.emit(cap.a_dict())

    def establecer_catalogos_seccion(self, secciones: list[dict] | None):
        self._catalogos_seccion = list(secciones) if secciones else None
        self.delegate._catalogos_seccion = self._catalogos_seccion
        self.lista_capitulos.viewport().update()

    def _cambiar_tipo_fila(self, row: int, tipo: str):
        cap = self.modelo.capitulo_en(row)
        if not cap:
            return
        cap.tipo = tipo
        cap._sucio = True
        self.modelo.notificar_cambio(row)
        self.lista_capitulos.viewport().update()
        if row == self._fila_actual():
            self.capitulo_seleccionado.emit(cap.a_dict())
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def _cambiar_estado_fila(self, row: int, estado: str):
        cap = self.modelo.capitulo_en(row)
        if not cap:
            return
        cap.estado = estado
        cap._sucio = True
        self.modelo.notificar_cambio(row)
        self.lista_capitulos.viewport().update()
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def _on_filas_reordenadas(self, *args):
        self.lista_capitulos.viewport().update()
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def _mostrar_menu_contextual(self, pos):
        idx = self.lista_capitulos.indexAt(pos)
        row = idx.row() if idx.isValid() else -1
        menu = QMenu(self)

        accion_nuevo = menu.addAction("Nuevo capítulo (Ctrl+N)")
        accion_nuevo.triggered.connect(self.agregar_nuevo_capitulo)

        if row >= 0:
            menu.addSeparator()
            accion_renombrar = menu.addAction("Renombrar capítulo (F2)")
            accion_renombrar.triggered.connect(lambda: self.renombrar_capitulo_fila(row))

            accion_duplicar = menu.addAction("Duplicar capítulo")
            accion_duplicar.triggered.connect(self.duplicar_capitulo_seleccionado)

            menu_tipo = menu.addMenu("Tipo de sección")
            secciones = getattr(self, "_catalogos_seccion", None) or [
                {"clave": "prologo", "nombre": "Prólogo"},
                {"clave": "capitulo", "nombre": "Capítulo"},
                {"clave": "epilogo", "nombre": "Epílogo"},
            ]
            for sec in secciones:
                etiqueta = str(sec.get("nombre", ""))
                tipo_val = str(sec.get("clave", "capitulo"))
                act_tipo = menu_tipo.addAction(f"Marcar como {etiqueta.lower()}")
                act_tipo.triggered.connect(lambda _=False, r=row, tv=tipo_val: self._cambiar_tipo_fila(r, tv))

            menu_estado = menu.addMenu("Estado del capítulo")
            for etiq_est, val_est in [("Borrador", "borrador"), ("Revisado", "revisado"), ("Final", "final")]:
                act_est = menu_estado.addAction(etiq_est)
                act_est.triggered.connect(lambda _=False, r=row, ve=val_est: self._cambiar_estado_fila(r, ve))

            menu.addSeparator()
            accion_eliminar = menu.addAction("Eliminar capítulo")
            accion_eliminar.triggered.connect(self.eliminar_capitulo_seleccionado)

        menu.addSeparator()
        accion_papelera = menu.addAction(f"Papelera… ({len(self._papelera)})")
        accion_papelera.setEnabled(len(self._papelera) > 0)
        accion_papelera.triggered.connect(self.abrir_papelera)

        accion_vaciar = menu.addAction("Vaciar papelera…")
        accion_vaciar.setEnabled(len(self._papelera) > 0)
        accion_vaciar.triggered.connect(self.vaciar_papelera)

        menu.exec(self.lista_capitulos.mapToGlobal(pos))

    def vaciar_papelera(self):
        if not self._papelera:
            return
        res = QMessageBox.question(
            self,
            "Vaciar papelera",
            f"¿Eliminar definitivamente los {len(self._papelera)} capítulos de la papelera?\nEsta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if res == QMessageBox.StandardButton.Yes:
            self._papelera.clear()
            self._vaciar_papelera_pendiente = True
            self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())
            self.papelera_cambiada.emit(0)
