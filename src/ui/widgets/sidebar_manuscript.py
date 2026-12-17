import uuid
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QStyledItemDelegate, QStyle,
    QAbstractItemView, QMenu, QInputDialog, QMessageBox
)
from PySide6.QtCore import Signal, Qt, QSize, QRect, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QFont, QFontMetrics, QCursor, QKeySequence, QShortcut, QAction
)

from src.core.theme_manager import obtener_paleta
from src.core.icon_manager import obtener_icono


def a_romano(n: int) -> str:
    if n <= 0:
        return ""
    val = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1]
    syb = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"]
    res = ""
    i = 0
    while n > 0:
        for _ in range(n // val[i]):
            res += syb[i]
            n -= val[i]
        i += 1
    return res


class ChapterDelegate(QStyledItemDelegate):
    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.icon_drag = obtener_icono("ph.dots-six-vertical", color=self.paleta["dim"], tamano=13)

    def actualizar_tema(self, tema: str):
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.icon_drag = obtener_icono("ph.dots-six-vertical", color=self.paleta["dim"], tamano=13)

    def _etiqueta_para_index(self, index) -> str:
        data = index.data(Qt.ItemDataRole.UserRole) or {}
        tipo = data.get("tipo", "capitulo")
        if tipo == "prologo":
            return "Prólogo"
        if tipo == "epilogo":
            return "Epílogo"
        modelo = index.model()
        num_cap = 0
        for row in range(index.row() + 1):
            d = modelo.index(row, 0).data(Qt.ItemDataRole.UserRole) or {}
            if d.get("tipo", "capitulo") == "capitulo":
                num_cap += 1
        return f"Cap. {a_romano(max(1, num_cap))}"

    def sizeHint(self, option, index):
        return QSize(206, 48)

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

        str_words = f"{words:,} pal.".replace(",", ".")
        font_words = QFont("Segoe UI", 9)
        painter.setFont(font_words)
        fm_words = QFontMetrics(font_words)
        words_w = fm_words.horizontalAdvance(str_words)
        words_rect = QRect(card_rect.right() - words_w - 8, card_rect.top(), words_w, card_rect.height())
        painter.setPen(QColor(self.paleta["dim"]))
        painter.drawText(words_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, str_words)

        text_left = card_rect.left() + 25
        text_right = words_rect.left() - 6
        text_w = max(10, text_right - text_left)

        font_num = QFont("Segoe UI", 8)
        font_num.setWeight(QFont.Weight.Medium)
        painter.setFont(font_num)
        painter.setPen(QColor(self.paleta["muted"]))
        painter.drawText(QRect(text_left, card_rect.top() + 6, text_w, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, num)

        font_title = QFont("Georgia", 10)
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
    nuevo_capitulo_solicitado = Signal()

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("sidebar_manuscript")
        self.setFixedWidth(220)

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

        self.lista_capitulos = QListWidget()
        self.lista_capitulos.setObjectName("lista_capitulos")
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

        self.lista_capitulos.currentRowChanged.connect(self._on_fila_cambiada)
        self.lista_capitulos.itemDoubleClicked.connect(lambda item: self.renombrar_capitulo_item(item))
        self.lista_capitulos.model().rowsMoved.connect(self._on_filas_reordenadas)

        self.lista_capitulos.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista_capitulos.customContextMenuRequested.connect(self._mostrar_menu_contextual)

        layout.addWidget(self.lista_capitulos, 1)

        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.agregar_nuevo_capitulo)
        QShortcut(QKeySequence("F2"), self, activated=self.renombrar_capitulo_seleccionado)
        QShortcut(QKeySequence.StandardKey.Delete, self, activated=self.eliminar_capitulo_seleccionado)

        self._papelera: list = []

    def cargar_capitulos(self, capitulos: list, seleccionar_indice: int = 0):
        self._bloquear_senal_seleccion = True
        self.lista_capitulos.clear()
        lista = capitulos or []

        for cap in lista:
            item = QListWidgetItem(self.lista_capitulos)
            item.setData(Qt.ItemDataRole.UserRole, cap)

        self._bloquear_senal_seleccion = False

        if self.lista_capitulos.count() > 0:
            idx = max(0, min(seleccionar_indice, self.lista_capitulos.count() - 1))
            self.lista_capitulos.setCurrentRow(idx)

    def obtener_capitulo_actual(self) -> dict:
        item = self.lista_capitulos.currentItem()
        if item:
            return item.data(Qt.ItemDataRole.UserRole) or {}
        return {}

    def obtener_todos_los_capitulos(self) -> list:
        capitulos = []
        for i in range(self.lista_capitulos.count()):
            item = self.lista_capitulos.item(i)
            data = item.data(Qt.ItemDataRole.UserRole)
            if data:
                data["orden"] = i
                capitulos.append(data)
        return capitulos

    def obtener_total_palabras(self) -> int:
        total = 0
        for i in range(self.lista_capitulos.count()):
            item = self.lista_capitulos.item(i)
            data = item.data(Qt.ItemDataRole.UserRole) or {}
            total += data.get("palabras", 0)
        return total

    def actualizar_palabras_capitulo_actual(self, palabras: int):
        item = self.lista_capitulos.currentItem()
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole) or {}
        if data.get("palabras") != palabras:
            data["palabras"] = palabras
            item.setData(Qt.ItemDataRole.UserRole, data)
            idx = self.lista_capitulos.row(item)
            self.lista_capitulos.update(self.lista_capitulos.model().index(idx, 0))

    def obtener_etiqueta_capitulo(self, row: int) -> str:
        if row < 0 or row >= self.lista_capitulos.count():
            return "Cap. I"
        idx = self.lista_capitulos.model().index(row, 0)
        return self.delegate._etiqueta_para_index(idx)

    def obtener_etiqueta_actual(self) -> str:
        return self.obtener_etiqueta_capitulo(self.lista_capitulos.currentRow())

    def actualizar_notas_capitulo_actual(self, notas: str):
        item = self.lista_capitulos.currentItem()
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole) or {}
        if data.get("notas") != notas:
            data["notas"] = notas
            data["_sucio"] = True
            item.setData(Qt.ItemDataRole.UserRole, data)

    def actualizar_contenido_capitulo_actual(self, contenido: str):
        item = self.lista_capitulos.currentItem()
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole) or {}
        if data.get("contenido") != contenido:
            data["contenido"] = contenido
            data["_sucio"] = True
            item.setData(Qt.ItemDataRole.UserRole, data)

    def agregar_nuevo_capitulo(self):
        count = self.lista_capitulos.count()
        nuevo_cap = {
            "id": str(uuid.uuid4()),
            "tipo": "capitulo",
            "titulo": "Nuevo capítulo",
            "contenido": "",
            "notas": "",
            "palabras": 0,
            "orden": count
        }

        item = QListWidgetItem(self.lista_capitulos)
        item.setData(Qt.ItemDataRole.UserRole, nuevo_cap)
        self.lista_capitulos.setCurrentItem(item)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def renombrar_capitulo_item(self, item: QListWidgetItem):
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole) or {}
        titulo_actual = data.get("titulo", "")
        nuevo_titulo, ok = QInputDialog.getText(
            self, "Renombrar capítulo", "Título del capítulo:", text=titulo_actual
        )
        if ok and nuevo_titulo.strip():
            data["titulo"] = nuevo_titulo.strip()
            data["_sucio"] = True
            item.setData(Qt.ItemDataRole.UserRole, data)
            idx = self.lista_capitulos.row(item)
            self.lista_capitulos.update(self.lista_capitulos.model().index(idx, 0))
            if item == self.lista_capitulos.currentItem():
                self.capitulo_seleccionado.emit(data)
            self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def renombrar_capitulo_seleccionado(self):
        self.renombrar_capitulo_item(self.lista_capitulos.currentItem())

    def duplicar_capitulo_seleccionado(self):
        item = self.lista_capitulos.currentItem()
        if not item:
            return
        data = dict(item.data(Qt.ItemDataRole.UserRole) or {})
        row = self.lista_capitulos.row(item)
        data["id"] = str(uuid.uuid4())
        data["titulo"] = f"{data.get('titulo', '')} (copia)"
        
        nuevo_item = QListWidgetItem()
        nuevo_item.setData(Qt.ItemDataRole.UserRole, data)
        self.lista_capitulos.insertItem(row + 1, nuevo_item)
        self.lista_capitulos.setCurrentItem(nuevo_item)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def eliminar_capitulo_seleccionado(self):
        item = self.lista_capitulos.currentItem()
        if not item:
            return
        if self.lista_capitulos.count() <= 1:
            QMessageBox.information(self, "Capítulos", "El manuscrito debe tener al menos un capítulo.")
            return

        data = dict(item.data(Qt.ItemDataRole.UserRole) or {})
        palabras = data.get("palabras", 0)
        titulo = data.get("titulo", "este capítulo")

        detalle = (
            f"¿Deseas enviar «{titulo}» a la papelera?\nTiene {palabras:,} palabras.".replace(",", ".")
            if palabras > 0
            else f"¿Deseas enviar «{titulo}» a la papelera?"
        )
        res = QMessageBox.question(
            self,
            "Eliminar capítulo",
            detalle,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if res != QMessageBox.StandardButton.Yes:
            return

        self._papelera.append(data)
        row = self.lista_capitulos.row(item)
        self.lista_capitulos.takeItem(row)
        nuevo_row = max(0, row - 1)
        self.lista_capitulos.setCurrentRow(nuevo_row)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def abrir_papelera(self):
        if not self._papelera:
            QMessageBox.information(self, "Papelera", "La papelera está vacía.")
            return
        opciones = [
            f"{c.get('titulo', 'Sin título')} ({c.get('palabras', 0)} pal.)"
            for c in reversed(self._papelera)
        ]
        elegido, ok = QInputDialog.getItem(
            self, "Papelera de capítulos", "Selecciona un capítulo para restaurar:", opciones, 0, False
        )
        if ok and elegido:
            idx_rev = opciones.index(elegido)
            idx_real = len(self._papelera) - 1 - idx_rev
            cap = self._papelera.pop(idx_real)
            item = QListWidgetItem(self.lista_capitulos)
            item.setData(Qt.ItemDataRole.UserRole, cap)
            self.lista_capitulos.setCurrentItem(item)
            self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def _on_fila_cambiada(self, row: int):
        if self._bloquear_senal_seleccion or row < 0:
            return
        item = self.lista_capitulos.item(row)
        if item:
            data = item.data(Qt.ItemDataRole.UserRole) or {}
            self.capitulo_seleccionado.emit(data)

    def _cambiar_tipo_item(self, item: QListWidgetItem, tipo: str):
        if not item:
            return
        data = dict(item.data(Qt.ItemDataRole.UserRole) or {})
        data["tipo"] = tipo
        data["_sucio"] = True
        item.setData(Qt.ItemDataRole.UserRole, data)
        self.lista_capitulos.viewport().update()
        if item == self.lista_capitulos.currentItem():
            self.capitulo_seleccionado.emit(data)
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def _on_filas_reordenadas(self, *args):
        for i in range(self.lista_capitulos.count()):
            it = self.lista_capitulos.item(i)
            d = dict(it.data(Qt.ItemDataRole.UserRole) or {})
            if d.get("orden") != i:
                d["orden"] = i
                d["_sucio"] = True
                it.setData(Qt.ItemDataRole.UserRole, d)
        self.lista_capitulos.viewport().update()
        self.capitulos_actualizados.emit(self.obtener_todos_los_capitulos())

    def _mostrar_menu_contextual(self, pos):
        item = self.lista_capitulos.itemAt(pos)
        menu = QMenu(self)

        accion_nuevo = menu.addAction("Nuevo capítulo (Ctrl+N)")
        accion_nuevo.triggered.connect(self.agregar_nuevo_capitulo)

        if item:
            menu.addSeparator()
            accion_renombrar = menu.addAction("Renombrar capítulo (F2)")
            accion_renombrar.triggered.connect(lambda: self.renombrar_capitulo_item(item))

            accion_duplicar = menu.addAction("Duplicar capítulo")
            accion_duplicar.triggered.connect(self.duplicar_capitulo_seleccionado)

            menu_tipo = menu.addMenu("Tipo de sección")
            for etiqueta, tipo_val in [("Prólogo", "prologo"), ("Capítulo", "capitulo"), ("Epílogo", "epilogo")]:
                act_tipo = menu_tipo.addAction(f"Marcar como {etiqueta.lower()}")
                act_tipo.triggered.connect(lambda _=False, it=item, tv=tipo_val: self._cambiar_tipo_item(it, tv))

            menu.addSeparator()
            accion_eliminar = menu.addAction("Eliminar capítulo")
            accion_eliminar.triggered.connect(self.eliminar_capitulo_seleccionado)

        menu.addSeparator()
        accion_papelera = menu.addAction(f"Papelera… ({len(self._papelera)})")
        accion_papelera.setEnabled(len(self._papelera) > 0)
        accion_papelera.triggered.connect(self.abrir_papelera)

        menu.exec(self.lista_capitulos.mapToGlobal(pos))
