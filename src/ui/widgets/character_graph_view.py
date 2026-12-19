import math
import uuid
from typing import Dict, List, Optional
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGraphicsView, QGraphicsScene, QGraphicsItem, QSlider,
    QScrollArea, QWidget, QDialog, QFormLayout, QLineEdit,
    QComboBox, QSpinBox, QTextEdit, QMessageBox, QSplitter
)
from PySide6.QtCore import Signal, Qt, QRectF, QPointF, QSize, QSettings
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QFontMetrics,
    QCursor, QPolygonF, QPainterPath
)

from src.core.icon_manager import obtener_icono
from src.core.menciones_service import alias_por_defecto, resumir_apariciones_personaje
from src.core.narrative_graph import CATEGORIAS_NODO, NarrativeGraph, ROLES_COLOR, TIPOS_RELACION
from src.core.texto import a_romano, etiqueta_capitulo_en_lista, _normalizar_comparacion
from src.core.theme_manager import ThemeManager, obtener_paleta, obtener_estilo_dialogos


def _poblar_combo_capitulos(
    combo: QComboBox,
    capitulos_info: Optional[List[dict]],
    max_cap: int,
    valor_actual: int = 1,
) -> None:
    caps = capitulos_info or []
    total = max(len(caps), max_cap, 1)
    for pos in range(1, total + 1):
        idx = pos - 1
        if idx < len(caps):
            etiq = etiqueta_capitulo_en_lista(caps, idx)
            tit = (caps[idx].get("titulo") or "").strip()
            texto = (
                f"{etiq}: {tit}"
                if tit and _normalizar_comparacion(tit) != _normalizar_comparacion(etiq)
                else etiq
            )
        else:
            texto = f"Cap. {a_romano(pos)}"
        combo.addItem(texto, pos)
    idx_sel = combo.findData(max(1, int(valor_actual)))
    if idx_sel >= 0:
        combo.setCurrentIndex(idx_sel)


class _PersonajeDialog(QDialog):
    def __init__(
        self,
        personaje: Optional[dict] = None,
        max_cap: int = 8,
        tema: str = "pergamino",
        parent=None,
        capitulos_info: Optional[List[dict]] = None,
    ):
        super().__init__(parent)
        self.personaje = personaje
        self.paleta = obtener_paleta(tema)
        self.eliminar_solicitado = False

        self.setWindowTitle("Editar personaje" if personaje else "Nuevo personaje")
        self.setFixedWidth(400)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(8)

        self.input_nombre = QLineEdit(personaje.get("nombre", "") if personaje else "")
        self.input_nombre.setPlaceholderText("Nombre completo…")
        form.addRow("Nombre:", self.input_nombre)

        self.input_alias = QLineEdit(personaje.get("alias", "") if personaje else "")
        self.input_alias.setPlaceholderText("Ej. Yoongi, Min Yoongi, Suga (separados por comas)")
        form.addRow("Alias:", self.input_alias)

        self.combo_categoria = QComboBox()
        self.combo_categoria.addItems(list(CATEGORIAS_NODO))
        if personaje and personaje.get("categoria") in CATEGORIAS_NODO:
            self.combo_categoria.setCurrentText(personaje["categoria"])
        form.addRow("Categoría:", self.combo_categoria)

        self.combo_rol = QComboBox()
        self.combo_rol.addItems(list(ROLES_COLOR.keys()))
        if personaje and personaje.get("rol") in ROLES_COLOR:
            self.combo_rol.setCurrentText(personaje["rol"])
        form.addRow("Rol:", self.combo_rol)

        self.combo_aparicion = QComboBox()
        val_ap = int(personaje.get("primera_aparicion", 1)) if personaje else 1
        _poblar_combo_capitulos(self.combo_aparicion, capitulos_info, max(12, max_cap), val_ap)
        form.addRow("Primera aparición:", self.combo_aparicion)

        self.input_arquetipo = QLineEdit(personaje.get("arquetipo", "") if personaje else "")
        self.input_arquetipo.setPlaceholderText("Ej. El Errante, La Mentora…")
        form.addRow("Arquetipo:", self.input_arquetipo)

        self.input_motivacion = QTextEdit(personaje.get("motivacion", "") if personaje else "")
        self.input_motivacion.setFixedHeight(58)
        form.addRow("Motivación:", self.input_motivacion)

        self.input_miedo = QTextEdit(personaje.get("miedo", "") if personaje else "")
        self.input_miedo.setFixedHeight(52)
        form.addRow("Miedo:", self.input_miedo)

        self.input_notas = QTextEdit(personaje.get("notas", "") if personaje else "")
        self.input_notas.setFixedHeight(58)
        form.addRow("Notas:", self.input_notas)

        layout.addLayout(form)

        fila_btns = QHBoxLayout()
        if personaje:
            btn_elim = QPushButton("Eliminar")
            btn_elim.setObjectName("btn_peligro")
            btn_elim.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_elim.clicked.connect(self._on_eliminar)
            fila_btns.addWidget(btn_elim)

        fila_btns.addStretch(1)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cancel.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cancel)

        btn_ok = QPushButton("Guardar")
        btn_ok.setObjectName("btn_primario")
        btn_ok.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_ok.clicked.connect(self._on_guardar)
        fila_btns.addWidget(btn_ok)

        layout.addLayout(fila_btns)

        self.setStyleSheet(obtener_estilo_dialogos(tema))

    def _on_eliminar(self):
        self.eliminar_solicitado = True
        self.accept()

    def _on_guardar(self):
        if not self.input_nombre.text().strip():
            QMessageBox.warning(self, "Personaje", "Ingresa el nombre del personaje.")
            return
        self.accept()

    def obtener_datos(self) -> dict:
        rol = self.combo_rol.currentText()
        nombre = self.input_nombre.text().strip()
        alias_txt = alias_por_defecto(nombre, self.input_alias.text().strip())
        return {
            "nombre": nombre,
            "alias": alias_txt,
            "categoria": self.combo_categoria.currentText(),
            "rol": rol,
            "color": ROLES_COLOR.get(rol, "green"),
            "primera_aparicion": int(self.combo_aparicion.currentData() or 1),
            "arquetipo": self.input_arquetipo.text().strip(),
            "motivacion": self.input_motivacion.toPlainText().strip(),
            "miedo": self.input_miedo.toPlainText().strip(),
            "notas": self.input_notas.toPlainText().strip(),
        }


class _RelacionDialog(QDialog):
    def __init__(
        self,
        personajes: List[dict],
        capitulo_actual: int = 1,
        max_cap: int = 8,
        relacion: Optional[dict] = None,
        tema: str = "pergamino",
        parent=None,
        capitulos_info: Optional[List[dict]] = None,
    ):
        super().__init__(parent)
        self.paleta = obtener_paleta(tema)
        self.relacion = relacion
        self.eliminar_solicitado = False
        self.setWindowTitle("Editar relación" if relacion else "Nueva relación")
        self.setFixedWidth(360)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(8)

        self.combo_origen = QComboBox()
        self.combo_destino = QComboBox()
        for p in personajes:
            self.combo_origen.addItem(p["nombre"], p["id"])
            self.combo_destino.addItem(p["nombre"], p["id"])
        if relacion:
            idx_o = self.combo_origen.findData(relacion.get("origen"))
            idx_d = self.combo_destino.findData(relacion.get("destino"))
            if idx_o >= 0:
                self.combo_origen.setCurrentIndex(idx_o)
            if idx_d >= 0:
                self.combo_destino.setCurrentIndex(idx_d)
            self.combo_origen.setEnabled(False)
            self.combo_destino.setEnabled(False)
        elif len(personajes) > 1:
            self.combo_destino.setCurrentIndex(1)

        form.addRow("Desde:", self.combo_origen)
        form.addRow("Hacia:", self.combo_destino)

        self.combo_tipo = QComboBox()
        self.combo_tipo.setEditable(True)
        self.combo_tipo.addItems(TIPOS_RELACION)
        if relacion and relacion.get("tipo"):
            self.combo_tipo.setCurrentText(relacion["tipo"])
        form.addRow("Tipo de vínculo:", self.combo_tipo)

        limite_cap = max(1, max_cap)
        self.combo_capitulo = QComboBox()
        val_cap = int(relacion.get("capitulo", capitulo_actual)) if relacion else int(capitulo_actual)
        _poblar_combo_capitulos(self.combo_capitulo, capitulos_info, limite_cap, val_cap)
        form.addRow("Surge en capítulo:", self.combo_capitulo)

        self.spin_fuerza = QSpinBox()
        self.spin_fuerza.setRange(1, 5)
        self.spin_fuerza.setValue(int(relacion.get("fuerza", 3)) if relacion else 3)
        form.addRow("Fuerza (1–5):", self.spin_fuerza)

        layout.addLayout(form)

        fila_btns = QHBoxLayout()
        if relacion:
            btn_elim = QPushButton("Eliminar")
            btn_elim.setObjectName("btn_peligro")
            btn_elim.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_elim.clicked.connect(self._on_eliminar)
            fila_btns.addWidget(btn_elim)

        fila_btns.addStretch(1)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cancel)

        btn_ok = QPushButton("Guardar" if relacion else "Conectar")
        btn_ok.setObjectName("btn_primario")
        btn_ok.clicked.connect(self._on_conectar)
        fila_btns.addWidget(btn_ok)
        layout.addLayout(fila_btns)

        self.setStyleSheet(obtener_estilo_dialogos(tema))

    def _on_eliminar(self):
        self.eliminar_solicitado = True
        self.accept()

    def _on_conectar(self):
        if self.combo_origen.currentData() == self.combo_destino.currentData():
            QMessageBox.warning(self, "Relación", "Selecciona dos personajes distintos.")
            return
        if not self.combo_tipo.currentText().strip():
            QMessageBox.warning(self, "Relación", "Ingresa un tipo de vínculo.")
            return
        self.accept()

    def obtener_datos(self) -> dict:
        return {
            "origen": self.combo_origen.currentData(),
            "destino": self.combo_destino.currentData(),
            "tipo": self.combo_tipo.currentText().strip(),
            "capitulo": int(self.combo_capitulo.currentData() or 1),
            "fuerza": self.spin_fuerza.value(),
        }


RADIO_NODO = 38


class AristaRelacionItem(QGraphicsItem):
    def __init__(
        self,
        origen_item,
        destino_item,
        datos: dict,
        futura: bool,
        destacada: bool,
        paleta: dict,
        curvatura: float = 0.0,
        on_click=None,
    ):
        super().__init__()
        self.origen_item = origen_item
        self.destino_item = destino_item
        self.datos = datos
        self.futura = futura
        self.destacada = destacada
        self.paleta = paleta
        self.curvatura = curvatura
        self.on_click = on_click
        self.setZValue(1)
        if on_click is not None:
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def boundingRect(self) -> QRectF:
        p1 = self.origen_item.pos()
        p2 = self.destino_item.pos()
        extra = 64 + abs(self.curvatura)
        return QRectF(p1, p2).normalized().adjusted(-extra, -extra, extra, extra)

    def actualizar_geometria(self):
        self.prepareGeometryChange()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.on_click is not None:
            self.on_click(self.datos)
            event.accept()
            return
        super().mousePressEvent(event)

    def paint(self, painter: QPainter, option, widget=None):
        p1 = self.origen_item.pos()
        p2 = self.destino_item.pos()
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        dist = math.hypot(dx, dy)
        if dist <= (RADIO_NODO * 2 + 8):
            return

        ux, uy = dx / dist, dy / dist
        nx_p, ny_p = -uy, ux
        margen_borde = RADIO_NODO + 4
        inicio = QPointF(p1.x() + ux * margen_borde, p1.y() + uy * margen_borde)
        fin = QPointF(p2.x() - ux * margen_borde, p2.y() - uy * margen_borde)
        ctrl = QPointF(
            (inicio.x() + fin.x()) / 2 + nx_p * self.curvatura,
            (inicio.y() + fin.y()) / 2 + ny_p * self.curvatura,
        )

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self.futura:
            color_linea = QColor(self.paleta["dim"])
            color_linea.setAlpha(150)
            pen = QPen(color_linea, 1.3, Qt.PenStyle.DashLine)
        elif self.destacada:
            pen = QPen(QColor(self.paleta["gold"]), 1.8, Qt.PenStyle.SolidLine)
        else:
            pen = QPen(QColor(self.paleta["muted"]), 1.4, Qt.PenStyle.SolidLine)

        painter.setPen(pen)
        if abs(self.curvatura) > 0.5:
            path = QPainterPath(inicio)
            path.quadTo(ctrl, fin)
            painter.drawPath(path)
            angulo = math.atan2(fin.y() - ctrl.y(), fin.x() - ctrl.x())
            medio = QPointF(
                0.25 * inicio.x() + 0.5 * ctrl.x() + 0.25 * fin.x(),
                0.25 * inicio.y() + 0.5 * ctrl.y() + 0.25 * fin.y(),
            )
        else:
            painter.drawLine(inicio, fin)
            angulo = math.atan2(dy, dx)
            medio = QPointF((inicio.x() + fin.x()) / 2, (inicio.y() + fin.y()) / 2)

        # Punta de flecha en el borde del círculo destino
        tam_flecha = 8.5
        p_a = QPointF(fin.x() - tam_flecha * math.cos(angulo - math.pi / 6), fin.y() - tam_flecha * math.sin(angulo - math.pi / 6))
        p_b = QPointF(fin.x() - tam_flecha * math.cos(angulo + math.pi / 6), fin.y() - tam_flecha * math.sin(angulo + math.pi / 6))
        painter.setBrush(QBrush(pen.color()))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(QPolygonF([fin, p_a, p_b]))

        # Etiqueta central en pastilla
        etiqueta = self.datos.get("tipo", "")
        if etiqueta:
            font = QFont("Segoe UI", 8)
            painter.setFont(font)
            fm = QFontMetrics(font)
            w_txt = fm.horizontalAdvance(etiqueta) + 12
            rect_lbl = QRectF(medio.x() - w_txt / 2, medio.y() - 9, w_txt, 18)

            bg_lbl = QColor(self.paleta["panel"])
            bg_lbl.setAlpha(235 if not self.futura else 170)
            painter.setBrush(bg_lbl)
            borde_lbl = QColor(self.paleta["line"])
            if self.futura:
                borde_lbl.setAlpha(130)
            painter.setPen(QPen(borde_lbl, 1))
            painter.drawRoundedRect(rect_lbl, 4, 4)

            txt_color = QColor(self.paleta["dim"] if self.futura else self.paleta["muted"])
            painter.setPen(txt_color)
            painter.drawText(rect_lbl, Qt.AlignmentFlag.AlignCenter, etiqueta)

        painter.restore()


class NodoPersonajeItem(QGraphicsItem):
    def __init__(self, datos: dict, paleta: dict, on_seleccionado, on_movido):
        super().__init__()
        self.datos = datos
        self.paleta = paleta
        self.on_seleccionado = on_seleccionado
        self.on_movido = on_movido
        self.seleccionado = False
        self.aristas: List[AristaRelacionItem] = []
        self._pos_inicial: Optional[tuple] = None

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setZValue(2)
        self.setPos(float(datos.get("x") or 200.0), float(datos.get("y") or 200.0))

    def boundingRect(self) -> QRectF:
        r = RADIO_NODO + 8
        return QRectF(-r, -r, r * 2, r * 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for arista in self.aristas:
                arista.actualizar_geometria()
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        pos = self.pos()
        self._pos_inicial = (round(pos.x(), 1), round(pos.y(), 1))
        self.on_seleccionado(self.datos["id"])
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        pos = self.pos()
        pos_final = (round(pos.x(), 1), round(pos.y(), 1))
        if self._pos_inicial is None or pos_final != self._pos_inicial:
            self.on_movido(self.datos["id"], pos_final[0], pos_final[1])
        self._pos_inicial = None

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        estado_cap = self.datos.get("_estado_cap", "Vivo")
        if self.datos.get("_atenuado_olvido"):
            painter.setOpacity(0.30)
        elif estado_cap == "Fallecido":
            painter.setOpacity(0.55)
        elif estado_cap == "Desaparecido":
            painter.setOpacity(0.75)

        r = RADIO_NODO
        circ_rect = QRectF(-r, -r, r * 2, r * 2)
        color_clave = self.datos.get("color", "green")
        color_rol = QColor(self.paleta.get(color_clave, self.paleta["green"]))

        # Forma según categoría (círculo, rombo, hexágono, cuadrado)
        categoria = self.datos.get("categoria", "Personaje") or "Personaje"
        forma = None
        if categoria == "Lugar":
            forma = QPolygonF([QPointF(0, -r), QPointF(r, 0), QPointF(0, r), QPointF(-r, 0)])
        elif categoria == "Facción":
            forma = QPolygonF([
                QPointF(r * math.cos(math.radians(60 * k)), r * math.sin(math.radians(60 * k)))
                for k in range(6)
            ])

        def _dibujar_forma(rect_f: QRectF, poly: QPolygonF | None = None):
            if poly is not None:
                painter.drawPolygon(poly)
            elif categoria in ("Objeto", "Hito"):
                painter.drawRoundedRect(rect_f, 10, 10)
            else:
                painter.drawEllipse(rect_f)

        # Sombra sutil bajo el nodo
        sombra_rect = circ_rect.translated(0, 3)
        painter.setBrush(QColor(0, 0, 0, 28))
        painter.setPen(Qt.PenStyle.NoPen)
        _dibujar_forma(sombra_rect, forma.translated(0, 3) if forma is not None else None)

        # Halo dorado si está seleccionado
        if self.seleccionado:
            halo_color = QColor(self.paleta["gold"])
            halo_color.setAlpha(75)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(halo_color, 6.0))
            _dibujar_forma(circ_rect.adjusted(-2, -2, 2, 2), forma)

        # Fondo del nodo (<panel> siempre) y borde de rol (discontinuo si está olvidado)
        fondo_nodo = QColor(self.paleta["panel"])
        painter.setBrush(fondo_nodo)
        grosor_borde = 3.0 if self.seleccionado else 2.0
        pen_borde = QPen(color_rol, grosor_borde)
        es_olvidado = bool(self.datos.get("_olvidado")) and estado_cap == "Vivo"
        if es_olvidado:
            pen_borde.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen_borde)
        _dibujar_forma(circ_rect, forma)

        # Círculo interior de 28 px con fondo <bg> para la inicial (Georgia 13 px, peso 500)
        nombre = self.datos.get("nombre", "?")
        inicial = nombre[0].upper() if nombre else "?"
        rect_in = QRectF(-14, -27, 28, 28)
        painter.setBrush(QColor(self.paleta["bg"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(rect_in)

        painter.setPen(color_rol)
        font_in = QFont("Georgia")
        font_in.setPixelSize(13)
        font_in.setWeight(QFont.Weight.Medium)
        painter.setFont(font_in)
        painter.drawText(rect_in, Qt.AlignmentFlag.AlignCenter, inicial)

        # Nombre corto centrado debajo en Georgia 12.5 px con color <head>
        nombre_corto = nombre.split()[0] if nombre.strip() else "?"
        painter.setPen(QColor(self.paleta["head"]))
        font_nom = QFont("Georgia")
        font_nom.setPixelSize(13)
        painter.setFont(font_nom)
        fm = QFontMetrics(font_nom)
        elided = fm.elidedText(nombre_corto, Qt.TextElideMode.ElideRight, r * 2 - 12)
        painter.drawText(QRectF(-r + 6, 4, r * 2 - 12, 22), Qt.AlignmentFlag.AlignCenter, elided)

        # Indicador de reloj arriba a la derecha si el personaje vivo lleva muchos capítulos olvidado
        if es_olvidado:
            hace_caps = int(self.datos.get("_hace_capitulos", 0))
            c_reloj = QColor(self.paleta["red"] if hace_caps > 5 else self.paleta["gold"])
            reloj_r = QRectF(r - 15, -r - 1, 16, 16)
            painter.setBrush(QColor(self.paleta["panel"]))
            painter.setPen(QPen(c_reloj, 1.6))
            painter.drawEllipse(reloj_r)
            cx_r, cy_r = reloj_r.center().x(), reloj_r.center().y()
            painter.drawLine(QPointF(cx_r, cy_r), QPointF(cx_r, cy_r - 4))
            painter.drawLine(QPointF(cx_r, cy_r), QPointF(cx_r + 3.5, cy_r + 1))

        painter.restore()


class GraphCanvasView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene, paleta: dict, on_zoom_delta=None, parent=None):
        super().__init__(scene, parent)
        self.paleta = paleta
        self.on_zoom_delta = on_zoom_delta
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def wheelEvent(self, event):
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and self.on_zoom_delta is not None:
            delta = 10 if event.angleDelta().y() > 0 else -10
            self.on_zoom_delta(delta)
            event.accept()
            return
        super().wheelEvent(event)

    def drawBackground(self, painter: QPainter, rect: QRectF):
        painter.fillRect(rect, QColor(self.paleta["bg"]))
        paso = 24
        left = int(rect.left()) - (int(rect.left()) % paso)
        top = int(rect.top()) - (int(rect.top()) % paso)

        painter.setPen(QPen(QColor(self.paleta["line"]), 1.2))
        puntos = []
        x = left
        while x < rect.right():
            y = top
            while y < rect.bottom():
                puntos.append(QPointF(x, y))
                y += paso
            x += paso
        if puntos:
            painter.drawPoints(puntos)


class CharacterGraphView(QFrame):
    grafo_modificado = Signal()
    ir_a_mencion_capitulo = Signal(str, int)  # (cap_id, primera_pos)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self.grafo = NarrativeGraph()

        self.capitulo_activo = 1
        self.capitulos_info: List[dict] = []
        self.personaje_seleccionado_id: Optional[str] = None
        self.zoom_pct = 100
        self._items_nodos: Dict[str, NodoPersonajeItem] = {}
        self._items_aristas: List[AristaRelacionItem] = []
        self._aros_leyenda: list[tuple[QLabel, str]] = []
        self._menciones_por_pj: dict[str, dict[str, dict]] = {}
        self._umbral_olvido: int = 3

        self.setObjectName("character_graph_view")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._inicializar_ui()
        self._aplicar_estilo()
        self.refrescar_grafo()
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def establecer_menciones(self, por_personaje: dict[str, dict[str, dict]], umbral_olvido: int = 3) -> None:
        self._menciones_por_pj = dict(por_personaje or {})
        self._umbral_olvido = max(2, int(umbral_olvido or 3))
        self._actualizar_por_capitulo()

    def _resumen_personaje(self, pj: dict, estado_cap: str) -> dict:
        m_pj = self._menciones_por_pj.get(pj["id"], {})
        return resumir_apariciones_personaje(
            pj=pj,
            capitulos=self.capitulos_info,
            menciones_pj=m_pj,
            cap_activo_idx=max(0, self.capitulo_activo - 1),
            estado_vital_activo=estado_cap or "Vivo",
            umbral_olvido=self._umbral_olvido,
        )

    def obtener_alertas_olvidados(self) -> list[dict]:
        """Devuelve alertas de personajes vivos olvidados (y desaparecidos informativos) en el capítulo activo."""
        alertas: list[dict] = []
        for pj in self.grafo.obtener_todos_los_personajes():
            estado_cap, _ = self.grafo.obtener_estado_en_capitulo(pj["id"], self.capitulo_activo)
            estado = estado_cap or pj.get("estado_vital") or "Vivo"
            if estado == "Fallecido":
                continue
            res = self._resumen_personaje(pj, estado)
            if not (res["olvidado"] or res["info_desaparecido"]):
                continue
            u_idx = res["ultima_idx"]
            etiq_u = etiqueta_capitulo_en_lista(self.capitulos_info, u_idx) if u_idx is not None else "—"
            alertas.append({
                "personaje_id": pj["id"],
                "nombre": pj["nombre"],
                "estado_vital": estado,
                "ultima_etiqueta": etiq_u,
                "hace_capitulos": res["hace_capitulos"],
                "es_rojo": estado == "Vivo" and res["hace_capitulos"] > 5,
                "solo_info": estado == "Desaparecido",
            })
        return alertas
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _inicializar_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # Barra superior del grafo (44 px)
        barra = QFrame()
        barra.setObjectName("graph_toolbar")
        barra.setFixedHeight(44)
        b_layout = QHBoxLayout(barra)
        b_layout.setContentsMargins(14, 0, 14, 0)
        b_layout.setSpacing(8)

        lbl_tit = QLabel("Vínculos de personajes")
        lbl_tit.setObjectName("graph_titulo")
        b_layout.addWidget(lbl_tit)

        self.btn_nuevo_pj = QPushButton("Personaje")
        self.btn_nuevo_pj.setObjectName("graph_btn_accion")
        self.btn_nuevo_pj.setFixedHeight(28)
        self.btn_nuevo_pj.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nuevo_pj.setIcon(obtener_icono("ph.user-plus", color=self.paleta["blue"], tamano=14))
        self.btn_nuevo_pj.setIconSize(QSize(14, 14))
        self.btn_nuevo_pj.clicked.connect(self._agregar_personaje_dialogo)
        b_layout.addWidget(self.btn_nuevo_pj)

        self.btn_nueva_rel = QPushButton("Relación")
        self.btn_nueva_rel.setObjectName("graph_btn_accion")
        self.btn_nueva_rel.setFixedHeight(28)
        self.btn_nueva_rel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nueva_rel.setIcon(obtener_icono("ph.arrow-right", color=self.paleta["blue"], tamano=14))
        self.btn_nueva_rel.setIconSize(QSize(14, 14))
        self.btn_nueva_rel.clicked.connect(self._agregar_relacion_dialogo)
        b_layout.addWidget(self.btn_nueva_rel)

        self.combo_filtro_categoria = QComboBox()
        self.combo_filtro_categoria.setFixedHeight(28)
        self.combo_filtro_categoria.addItem("Todas las categorías", "")
        for cat in CATEGORIAS_NODO:
            self.combo_filtro_categoria.addItem(cat, cat)
        self.combo_filtro_categoria.currentIndexChanged.connect(lambda _: self.refrescar_grafo())
        b_layout.addWidget(self.combo_filtro_categoria)

        self.btn_filtro_olvidados = QPushButton("Olvidados (0)")
        self.btn_filtro_olvidados.setObjectName("graph_btn_accion")
        self.btn_filtro_olvidados.setCheckable(True)
        self.btn_filtro_olvidados.setFixedHeight(28)
        self.btn_filtro_olvidados.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_filtro_olvidados.setIcon(obtener_icono("ph.clock", color=self.paleta["gold"], tamano=14))
        self.btn_filtro_olvidados.setIconSize(QSize(14, 14))
        self.btn_filtro_olvidados.toggled.connect(lambda _: self._actualizar_por_capitulo())
        b_layout.addWidget(self.btn_filtro_olvidados)

        b_layout.addStretch(1)

        for texto_leg, color_key in [
            ("Protagonista", "gold"),
            ("Aliado", "green"),
            ("Antagonista", "red"),
            ("Secundario", "blue"),
        ]:
            aro = QLabel()
            aro.setFixedSize(10, 10)
            aro.setStyleSheet(
                f"background: transparent; border: 2px solid {self.paleta[color_key]}; border-radius: 5px;"
            )
            self._aros_leyenda.append((aro, color_key))
            lbl = QLabel(texto_leg)
            lbl.setObjectName("graph_leyenda")
            b_layout.addWidget(aro)
            b_layout.addWidget(lbl)
            b_layout.addSpacing(8)

        lbl_fut = QLabel("--- Aún no ocurre")
        lbl_fut.setObjectName("graph_leyenda")
        b_layout.addWidget(lbl_fut)

        raiz.addWidget(barra)

        # Cuerpo: Lienzo + Línea de tiempo a la izquierda, Ficha a la derecha en QSplitter
        self.splitter_grafo = QSplitter(Qt.Orientation.Horizontal)
        self.splitter_grafo.setChildrenCollapsible(False)

        panel_izq = QWidget()
        col_izq = QVBoxLayout(panel_izq)
        col_izq.setContentsMargins(0, 0, 0, 0)
        col_izq.setSpacing(0)

        # Contenedor del canvas + controles de zoom flotantes
        canvas_wrap = QFrame()
        canvas_wrap_layout = QVBoxLayout(canvas_wrap)
        canvas_wrap_layout.setContentsMargins(0, 0, 0, 0)

        self.scene = QGraphicsScene(0, 0, 900, 560)
        self.view = GraphCanvasView(self.scene, self.paleta, on_zoom_delta=self._cambiar_zoom)
        canvas_wrap_layout.addWidget(self.view)

        self.zoom_box = QFrame(canvas_wrap)
        self.zoom_box.setObjectName("graph_zoom_box")
        z_layout = QHBoxLayout(self.zoom_box)
        z_layout.setContentsMargins(4, 4, 4, 4)
        z_layout.setSpacing(4)

        btn_z_out = QPushButton("-")
        btn_z_out.setFixedSize(24, 24)
        btn_z_out.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_z_out.clicked.connect(lambda: self._cambiar_zoom(-15))
        z_layout.addWidget(btn_z_out)

        self.lbl_zoom = QLabel("100 %")
        self.lbl_zoom.setObjectName("graph_zoom_lbl")
        self.lbl_zoom.setMinimumWidth(42)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        z_layout.addWidget(self.lbl_zoom)

        btn_z_in = QPushButton("+")
        btn_z_in.setFixedSize(24, 24)
        btn_z_in.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_z_in.clicked.connect(lambda: self._cambiar_zoom(15))
        z_layout.addWidget(btn_z_in)

        btn_centrar = QPushButton("Centrar")
        btn_centrar.setFixedHeight(24)
        btn_centrar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_centrar.clicked.connect(self._centrar_grafo)
        z_layout.addWidget(btn_centrar)

        self.zoom_box.adjustSize()

        col_izq.addWidget(canvas_wrap, 1)

        # Línea de tiempo inferior (60 px)
        timeline = QFrame()
        timeline.setObjectName("graph_timeline")
        timeline.setFixedHeight(60)
        t_layout = QHBoxLayout(timeline)
        t_layout.setContentsMargins(18, 0, 18, 0)
        t_layout.setSpacing(14)

        self.btn_cap_prev = QPushButton()
        self.btn_cap_prev.setObjectName("graph_btn_tl")
        self.btn_cap_prev.setFixedSize(28, 28)
        self.btn_cap_prev.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cap_prev.setIcon(obtener_icono("ph.caret-left", color=self.paleta["text"], tamano=13))
        self.btn_cap_prev.clicked.connect(lambda: self._mover_capitulo(-1))
        t_layout.addWidget(self.btn_cap_prev)

        cap_info_col = QVBoxLayout()
        cap_info_col.setSpacing(2)
        lbl_cap_sub = QLabel("Capítulo activo")
        lbl_cap_sub.setObjectName("graph_tl_sub")
        cap_info_col.addWidget(lbl_cap_sub)
        self.lbl_cap_activo = QLabel("Cap. I")
        self.lbl_cap_activo.setObjectName("graph_tl_titulo")
        self.lbl_cap_activo.setFixedWidth(200)
        cap_info_col.addWidget(self.lbl_cap_activo)
        t_layout.addLayout(cap_info_col)

        slider_col = QVBoxLayout()
        slider_col.setSpacing(2)

        self.slider_capitulo = QSlider(Qt.Orientation.Horizontal)
        self.slider_capitulo.setObjectName("graph_slider")
        self.slider_capitulo.setRange(1, 1)
        self.slider_capitulo.setValue(1)
        self.slider_capitulo.valueChanged.connect(self._on_slider_capitulo_cambiado)
        slider_col.addWidget(self.slider_capitulo)

        self.fila_romanos = QHBoxLayout()
        self.fila_romanos.setContentsMargins(4, 0, 4, 0)
        self._reconstruir_etiquetas_romanos(1)
        slider_col.addLayout(self.fila_romanos)

        t_layout.addLayout(slider_col, 1)

        self.btn_cap_next = QPushButton()
        self.btn_cap_next.setObjectName("graph_btn_tl")
        self.btn_cap_next.setFixedSize(28, 28)
        self.btn_cap_next.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cap_next.setIcon(obtener_icono("ph.caret-right", color=self.paleta["text"], tamano=13))
        self.btn_cap_next.clicked.connect(lambda: self._mover_capitulo(1))
        t_layout.addWidget(self.btn_cap_next)

        col_izq.addWidget(timeline)
        self.splitter_grafo.addWidget(panel_izq)

        # Panel derecho: FICHA (ancho mínimo 220 px, inicial ~268 px)
        self.panel_ficha = QFrame()
        self.panel_ficha.setObjectName("graph_ficha")
        self.panel_ficha.setMinimumWidth(220)
        ficha_raiz = QVBoxLayout(self.panel_ficha)
        ficha_raiz.setContentsMargins(0, 0, 0, 0)
        ficha_raiz.setSpacing(0)

        ficha_hdr = QFrame()
        ficha_hdr.setObjectName("graph_ficha_hdr")
        hdr_layout = QVBoxLayout(ficha_hdr)
        hdr_layout.setContentsMargins(18, 16, 18, 14)
        hdr_layout.setSpacing(6)

        lbl_ficha = QLabel("FICHA")
        lbl_ficha.setObjectName("graph_ficha_sub")
        hdr_layout.addWidget(lbl_ficha)

        self.lbl_ficha_nombre = QLabel("—")
        self.lbl_ficha_nombre.setObjectName("graph_ficha_nombre")
        self.lbl_ficha_nombre.setWordWrap(True)
        hdr_layout.addWidget(self.lbl_ficha_nombre)

        self.lbl_ficha_rol = QLabel("Rol")
        self.lbl_ficha_rol.setObjectName("graph_ficha_rol")
        self.lbl_ficha_rol.setSizePolicy(self.lbl_ficha_rol.sizePolicy().horizontalPolicy(), self.lbl_ficha_rol.sizePolicy().verticalPolicy())
        hdr_layout.addWidget(self.lbl_ficha_rol, 0, Qt.AlignmentFlag.AlignLeft)
        ficha_raiz.addWidget(ficha_hdr)

        scroll_ficha = QScrollArea()
        scroll_ficha.setWidgetResizable(True)
        scroll_ficha.setFrameShape(QFrame.Shape.NoFrame)
        scroll_ficha.setObjectName("graph_ficha_scroll")

        cont_ficha = QWidget()
        cont_ficha.setObjectName("graph_ficha_contenido")
        cont_layout = QVBoxLayout(cont_ficha)
        cont_layout.setContentsMargins(18, 14, 18, 14)
        cont_layout.setSpacing(12)

        self.lbl_estado_titulo = QLabel("Estado vital en Cap. I")
        self.lbl_estado_titulo.setObjectName("graph_ficha_campo")
        cont_layout.addWidget(self.lbl_estado_titulo)

        fila_vital = QHBoxLayout()
        fila_vital.setSpacing(4)
        self.btns_vital: Dict[str, QPushButton] = {}
        for estado in ("Vivo", "Fallecido", "Desaparecido"):
            b = QPushButton(estado)
            b.setObjectName(f"graph_btn_vital_{estado.lower()}")
            b.setProperty("class", "graph_btn_vital")
            b.setCheckable(True)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda checked, est=estado: self._cambiar_estado_vital(est))
            fila_vital.addWidget(b)
            self.btns_vital[estado] = b
        cont_layout.addLayout(fila_vital)

        self.lbl_vital_nota = QLabel("")
        self.lbl_vital_nota.setObjectName("graph_ficha_campo")
        self.lbl_vital_nota.hide()
        cont_layout.addWidget(self.lbl_vital_nota)

        self.lbl_ficha_aparicion = self._agregar_campo_ficha(cont_layout, "Primera aparición")
        self.lbl_ficha_ultima = self._agregar_campo_ficha(cont_layout, "Última aparición")
        self.lbl_ficha_ultima.setWordWrap(True)

        lbl_ap_tira = QLabel("Apariciones")
        lbl_ap_tira.setObjectName("graph_ficha_campo")
        cont_layout.addWidget(lbl_ap_tira)
        self.layout_apariciones = QHBoxLayout()
        self.layout_apariciones.setContentsMargins(0, 0, 0, 4)
        self.layout_apariciones.setSpacing(4)
        cont_layout.addLayout(self.layout_apariciones)

        self.lbl_ficha_alias = self._agregar_campo_ficha(cont_layout, "Alias")
        self.lbl_ficha_arquetipo = self._agregar_campo_ficha(cont_layout, "Arquetipo")
        self.lbl_ficha_motivacion = self._agregar_campo_ficha(cont_layout, "Motivación", serif=True)
        self.lbl_ficha_miedo = self._agregar_campo_ficha(cont_layout, "Miedo", serif=True)

        lbl_rels = QLabel("Relaciones hasta Cap. I")
        lbl_rels.setObjectName("graph_ficha_campo")
        self.lbl_rels_titulo = lbl_rels
        cont_layout.addWidget(lbl_rels)

        self.layout_relaciones = QVBoxLayout()
        self.layout_relaciones.setSpacing(6)
        cont_layout.addLayout(self.layout_relaciones)

        self.lbl_ficha_notas = self._agregar_campo_ficha(cont_layout, "Notas de evolución", serif=True)
        cont_layout.addStretch(1)

        scroll_ficha.setWidget(cont_ficha)
        ficha_raiz.addWidget(scroll_ficha, 1)

        ficha_footer = QFrame()
        ficha_footer.setObjectName("graph_ficha_footer")
        ff_layout = QHBoxLayout(ficha_footer)
        ff_layout.setContentsMargins(18, 12, 18, 12)
        self.btn_editar_ficha = QPushButton("Editar ficha")
        self.btn_editar_ficha.setObjectName("graph_btn_editar")
        self.btn_editar_ficha.setFixedHeight(32)
        self.btn_editar_ficha.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_editar_ficha.setIcon(obtener_icono("ph.pencil-simple", color=self.paleta["gold"], tamano=14))
        self.btn_editar_ficha.clicked.connect(self._editar_personaje_actual)
        ff_layout.addWidget(self.btn_editar_ficha)
        ficha_raiz.addWidget(ficha_footer)

        self.splitter_grafo.addWidget(self.panel_ficha)
        self.splitter_grafo.setStretchFactor(0, 1)
        self.splitter_grafo.setStretchFactor(1, 0)
        settings = QSettings("Tinta Studio", "TintaStudio")
        tam_grafo = settings.value("ui/splitter_grafo")
        if isinstance(tam_grafo, list) and len(tam_grafo) == 2:
            self.splitter_grafo.setSizes([int(x) for x in tam_grafo])
        else:
            self.splitter_grafo.setSizes([820, 268])
        self.splitter_grafo.splitterMoved.connect(
            lambda: QSettings("Tinta Studio", "TintaStudio").setValue("ui/splitter_grafo", self.splitter_grafo.sizes())
        )
        raiz.addWidget(self.splitter_grafo, 1)

    def _agregar_campo_ficha(self, parent_layout: QVBoxLayout, titulo: str, serif: bool = False) -> QLabel:
        lbl_tit = QLabel(titulo)
        lbl_tit.setObjectName("graph_ficha_campo")
        parent_layout.addWidget(lbl_tit)

        lbl_val = QLabel("—")
        lbl_val.setObjectName("graph_ficha_valor_serif" if serif else "graph_ficha_valor")
        lbl_val.setWordWrap(True)
        parent_layout.addWidget(lbl_val)
        return lbl_val

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._posicionar_zoom_box()

    def _posicionar_zoom_box(self):
        if hasattr(self, "zoom_box") and self.view.viewport():
            parent_w = self.view.width()
            parent_h = self.view.height()
            self.zoom_box.move(
                max(10, parent_w - self.zoom_box.width() - 14),
                max(10, parent_h - self.zoom_box.height() - 14),
            )
            self.zoom_box.raise_()

    def _reconstruir_etiquetas_romanos(self, max_cap: int):
        while self.fila_romanos.count():
            item = self.fila_romanos.takeAt(0)
            if item.widget():
                w = item.widget()
                w.setParent(None)
                w.deleteLater()
        max_cap = max(1, max_cap)
        if max_cap <= 15:
            indices = list(range(1, max_cap + 1))
        else:
            paso = max(1, (max_cap - 1) // 11)
            indices = list(range(1, max_cap, paso))
            if indices[-1] != max_cap:
                indices.append(max_cap)
        for pos, idx_r in enumerate(indices):
            etiq_r = etiqueta_capitulo_en_lista(self.capitulos_info, idx_r - 1)
            corto = "Pról." if etiq_r == "Prólogo" else ("Epíl." if etiq_r == "Epílogo" else etiq_r.replace("Cap. ", ""))
            lbl_r = QLabel(corto)
            lbl_r.setObjectName("graph_tl_romano")
            lbl_r.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.fila_romanos.addWidget(lbl_r)
            if pos < len(indices) - 1:
                self.fila_romanos.addStretch(1)

    def cargar_datos(self, personajes: List[dict], relaciones: List[dict], capitulos: List[dict]):
        self.capitulos_info = capitulos or []
        self.grafo.establecer_orden_capitulos([c["id"] for c in self.capitulos_info if c.get("id")])
        max_cap = max(1, len(self.capitulos_info))
        self.slider_capitulo.blockSignals(True)
        self.slider_capitulo.setRange(1, max_cap)
        self.capitulo_activo = min(self.capitulo_activo, max_cap)
        self.slider_capitulo.setValue(self.capitulo_activo)
        self.slider_capitulo.blockSignals(False)
        self._reconstruir_etiquetas_romanos(max_cap)

        self.grafo.limpiar()
        if personajes:
            for p in personajes:
                self.grafo.agregar_personaje(**p)
            for r in relaciones:
                self.grafo.agregar_relacion(**r)
            self.grafo.calcular_layout()

        todos = self.grafo.obtener_todos_los_personajes()
        if todos and (not self.personaje_seleccionado_id or not self.grafo.obtener_personaje(self.personaje_seleccionado_id)):
            self.personaje_seleccionado_id = todos[0]["id"]
        elif not todos:
            self.personaje_seleccionado_id = None

        self.refrescar_grafo()

    def actualizar_capitulos_info(self, capitulos: List[dict]):
        self.capitulos_info = capitulos or []
        self.grafo.establecer_orden_capitulos([c["id"] for c in self.capitulos_info if c.get("id")])
        max_cap = max(1, len(self.capitulos_info))
        self.slider_capitulo.blockSignals(True)
        self.slider_capitulo.setRange(1, max_cap)
        self.capitulo_activo = min(self.capitulo_activo, max_cap)
        self.slider_capitulo.setValue(self.capitulo_activo)
        self.slider_capitulo.blockSignals(False)
        self._reconstruir_etiquetas_romanos(max_cap)
        self._actualizar_etiqueta_capitulo()

    def _actualizar_etiqueta_capitulo(self):
        cap_idx = self.capitulo_activo - 1
        etiq = etiqueta_capitulo_en_lista(self.capitulos_info, cap_idx)
        if 0 <= cap_idx < len(self.capitulos_info):
            tit = (self.capitulos_info[cap_idx].get("titulo") or "").strip()
            if tit and _normalizar_comparacion(tit) != _normalizar_comparacion(etiq):
                self.lbl_cap_activo.setText(f"{etiq}: {tit}")
            else:
                self.lbl_cap_activo.setText(etiq)
        else:
            self.lbl_cap_activo.setText(etiq)

    def _mover_capitulo(self, delta: int):
        nuevo = max(1, min(self.slider_capitulo.maximum(), self.capitulo_activo + delta))
        self.slider_capitulo.setValue(nuevo)

    def _on_slider_capitulo_cambiado(self, valor: int):
        self.capitulo_activo = valor
        if self._items_nodos:
            self._actualizar_por_capitulo()
        else:
            self.refrescar_grafo()

    def _cambiar_zoom(self, delta: int):
        nuevo = max(50, min(200, self.zoom_pct + delta))
        factor = nuevo / self.zoom_pct
        self.zoom_pct = nuevo
        self.view.scale(factor, factor)
        self.lbl_zoom.setText(f"{self.zoom_pct} %")

    def _centrar_grafo(self):
        self.view.resetTransform()
        self.zoom_pct = 100
        self.lbl_zoom.setText("100 %")
        self.view.centerOn(self.scene.itemsBoundingRect().center())

    def refrescar_grafo(self):
        self._actualizar_etiqueta_capitulo()
        self.scene.clear()
        self._items_nodos.clear()
        self._items_aristas.clear()

        todos_pjs = self.grafo.obtener_todos_los_personajes()
        if not todos_pjs:
            vacio_item = self.scene.addText(
                "Aún no hay personajes. Crea el primero con «Personaje»",
                QFont("Georgia", 11),
            )
            vacio_item.setDefaultTextColor(QColor(self.paleta["muted"]))
            rect_txt = vacio_item.boundingRect()
            vacio_item.setPos((900 - rect_txt.width()) / 2, (560 - rect_txt.height()) / 2)

        cat_filtro = self.combo_filtro_categoria.currentData() if hasattr(self, "combo_filtro_categoria") else ""
        solo_olv = self.btn_filtro_olvidados.isChecked() if hasattr(self, "btn_filtro_olvidados") else False
        cont_olvidados = 0
        for n in todos_pjs:
            estado_cap, _ = self.grafo.obtener_estado_en_capitulo(n["id"], self.capitulo_activo)
            est = estado_cap or "Vivo"
            n["_estado_cap"] = est
            res_m = self._resumen_personaje(n, est)
            n["_olvidado"] = res_m["olvidado"]
            n["_hace_capitulos"] = res_m["hace_capitulos"]
            if res_m["olvidado"]:
                cont_olvidados += 1
            n["_atenuado_olvido"] = bool(solo_olv and not res_m["olvidado"])
            item = NodoPersonajeItem(
                datos=n,
                paleta=self.paleta,
                on_seleccionado=self._seleccionar_personaje,
                on_movido=self._on_nodo_movido,
            )
            item.seleccionado = (n["id"] == self.personaje_seleccionado_id)
            visible_cap = self.grafo.pos_capitulo(n.get("primera_aparicion", 1)) <= self.capitulo_activo
            visible_cat = (not cat_filtro) or ((n.get("categoria") or "Personaje") == cat_filtro)
            item.setVisible(visible_cap and visible_cat)
            self.scene.addItem(item)
            self._items_nodos[n["id"]] = item
        if hasattr(self, "btn_filtro_olvidados"):
            self.btn_filtro_olvidados.setText(f"Olvidados ({cont_olvidados})")

        self._reconstruir_aristas_activas()
        self._actualizar_ficha()
        self._posicionar_zoom_box()

    def _reconstruir_aristas_activas(self):
        for arista in self._items_aristas:
            self.scene.removeItem(arista)
        self._items_aristas.clear()
        for item in self._items_nodos.values():
            item.aristas.clear()

        _, aristas_activas, aristas_futuras = self.grafo.filtrar_por_capitulo(self.capitulo_activo)
        todas_aristas = [(a, False) for a in aristas_activas] + [(a, True) for a in aristas_futuras]
        pares_aristas = {(a["origen"], a["destino"]) for a, _ in todas_aristas}
        for arista_datos, es_futura in todas_aristas:
            u_item = self._items_nodos.get(arista_datos["origen"])
            v_item = self._items_nodos.get(arista_datos["destino"])
            if u_item and v_item and u_item.isVisible() and v_item.isVisible():
                destacada = (
                    not es_futura
                    and (arista_datos["origen"] == self.personaje_seleccionado_id or arista_datos["destino"] == self.personaje_seleccionado_id)
                )
                es_bidireccional = (arista_datos["destino"], arista_datos["origen"]) in pares_aristas
                curvatura = 26.0 if es_bidireccional else 0.0
                arista_item = AristaRelacionItem(
                    u_item, v_item, arista_datos, es_futura, destacada, self.paleta,
                    curvatura=curvatura, on_click=self._editar_relacion_dialogo,
                )
                u_item.aristas.append(arista_item)
                v_item.aristas.append(arista_item)
                self.scene.addItem(arista_item)
                self._items_aristas.append(arista_item)

    def _actualizar_por_capitulo(self):
        self._actualizar_etiqueta_capitulo()
        solo_olv = self.btn_filtro_olvidados.isChecked() if hasattr(self, "btn_filtro_olvidados") else False
        cont_olvidados = 0
        for nid, item in self._items_nodos.items():
            pj = self.grafo.obtener_personaje(nid)
            if not pj:
                continue
            visible = self.grafo.pos_capitulo(pj.get("primera_aparicion", 1)) <= self.capitulo_activo
            estado_cap, _ = self.grafo.obtener_estado_en_capitulo(nid, self.capitulo_activo)
            est = estado_cap or "Vivo"
            item.datos["_estado_cap"] = est
            res_m = self._resumen_personaje(pj, est)
            item.datos["_olvidado"] = res_m["olvidado"]
            item.datos["_hace_capitulos"] = res_m["hace_capitulos"]
            if res_m["olvidado"] and visible:
                cont_olvidados += 1
            item.datos["_atenuado_olvido"] = bool(solo_olv and not res_m["olvidado"])
            item.setVisible(visible)
            item.update()
        if hasattr(self, "btn_filtro_olvidados"):
            self.btn_filtro_olvidados.setText(f"Olvidados ({cont_olvidados})")
        self._reconstruir_aristas_activas()
        self._actualizar_ficha()

    def _seleccionar_personaje(self, id_personaje: str):
        self.personaje_seleccionado_id = id_personaje
        for nid, item in self._items_nodos.items():
            item.seleccionado = (nid == id_personaje)
            item.update()
            for arista in item.aristas:
                if not arista.futura:
                    arista.destacada = (
                        arista.datos["origen"] == id_personaje or arista.datos["destino"] == id_personaje
                    )
                    arista.update()
        self._actualizar_ficha()

    def _on_nodo_movido(self, id_personaje: str, x: float, y: float):
        self.grafo.actualizar_personaje(id_personaje, x=x, y=y)
        self.grafo_modificado.emit()

    def _actualizar_ficha(self):
        etiq_cap = etiqueta_capitulo_en_lista(self.capitulos_info, self.capitulo_activo - 1)
        self.lbl_estado_titulo.setText(f"Estado vital en {etiq_cap}")
        self.lbl_rels_titulo.setText(f"Relaciones hasta {etiq_cap}")

        while self.layout_relaciones.count():
            child = self.layout_relaciones.takeAt(0)
            if child.widget():
                w = child.widget()
                w.setParent(None)
                w.deleteLater()

        pj = self.grafo.obtener_personaje(self.personaje_seleccionado_id) if self.personaje_seleccionado_id else None
        if not pj:
            self.lbl_ficha_nombre.setText("Sin selección")
            self.lbl_ficha_rol.setText("—")
            self.btn_editar_ficha.setEnabled(False)
            return

        self.btn_editar_ficha.setEnabled(True)
        self.lbl_ficha_nombre.setText(pj["nombre"])
        color_hex = self.paleta.get(pj.get("color", "green"), self.paleta["green"])
        self.lbl_ficha_rol.setText(pj.get("rol", "Aliado"))
        self.lbl_ficha_rol.setStyleSheet(
            f"border: 1px solid {color_hex}; color: {color_hex}; border-radius: 9px; padding: 2px 8px; font-size: 11px;"
        )

        estado_vital, cap_cambio = self.grafo.obtener_estado_en_capitulo(pj["id"], self.capitulo_activo)
        if estado_vital is None:
            for btn in self.btns_vital.values():
                btn.setAutoExclusive(False)
                btn.setChecked(False)
                btn.setAutoExclusive(True)
            self.lbl_vital_nota.setText("No ha aparecido")
            self.lbl_vital_nota.show()
        else:
            for est, btn in self.btns_vital.items():
                btn.setChecked(est == estado_vital)

            if estado_vital != "Vivo" and cap_cambio:
                etiq_cambio = etiqueta_capitulo_en_lista(self.capitulos_info, cap_cambio - 1)
                self.lbl_vital_nota.setText(f"{estado_vital} desde {etiq_cambio}")
                self.lbl_vital_nota.show()
            else:
                self.lbl_vital_nota.hide()

        while self.layout_apariciones.count():
            child = self.layout_apariciones.takeAt(0)
            if child.widget():
                w = child.widget()
                w.setParent(None)
                w.deleteLater()

        res_m = self._resumen_personaje(pj, estado_vital or pj.get("estado_vital") or "Vivo")
        if res_m["primera_idx"] is not None:
            self.lbl_ficha_aparicion.setText(etiqueta_capitulo_en_lista(self.capitulos_info, res_m["primera_idx"]))
        else:
            cap_ap = self.grafo.pos_capitulo(pj.get("primera_aparicion", 1))
            self.lbl_ficha_aparicion.setText(etiqueta_capitulo_en_lista(self.capitulos_info, cap_ap - 1))

        u_idx = res_m["ultima_idx"]
        if u_idx is None:
            self.lbl_ficha_ultima.setText("Aún no aparece en el texto")
            self.lbl_ficha_ultima.setStyleSheet(f"color: {self.paleta['dim']};")
        else:
            etiq_u = etiqueta_capitulo_en_lista(self.capitulos_info, u_idx)
            tit_u = (self.capitulos_info[u_idx].get("titulo") or "").strip() if 0 <= u_idx < len(self.capitulos_info) else ""
            nombre_cap_u = f"{etiq_u} · {tit_u}" if tit_u and _normalizar_comparacion(tit_u) != _normalizar_comparacion(etiq_u) else etiq_u
            hace = res_m["hace_capitulos"]
            if hace == 0:
                suf = "en este capítulo"
            elif hace == 1:
                suf = "hace 1 capítulo"
            else:
                suf = f"hace {hace} capítulos"
            self.lbl_ficha_ultima.setText(f"{nombre_cap_u} — {suf}")
            if hace <= 1:
                c_ult = self.paleta["green"]
            elif hace <= 5:
                c_ult = self.paleta["gold"]
            elif (estado_vital or "Vivo") == "Vivo":
                c_ult = self.paleta["red"]
            else:
                c_ult = self.paleta["dim"]
            self.lbl_ficha_ultima.setStyleSheet(f"color: {c_ult};")

        # Tira de apariciones por capítulo (puntos de 8-10 px, 4 px de separación)
        for pt in res_m["puntos"]:
            cant = pt["cantidad"]
            tam = 10 if cant >= 6 else (9 if cant >= 3 else 8)
            dot_btn = QPushButton()
            dot_btn.setFixedSize(tam, tam)
            dot_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            dot_btn.setToolTip(f"{pt['etiqueta']} · {cant} menciones")
            if cant > 0:
                dot_btn.setStyleSheet(
                    f"background: {self.paleta['gold']}; border: none; border-radius: {tam // 2}px; padding: 0;"
                )
            else:
                dot_btn.setStyleSheet(
                    f"background: transparent; border: 1px solid {self.paleta['line']}; border-radius: {tam // 2}px; padding: 0;"
                )
            dot_btn.clicked.connect(
                lambda _=False, cid=pt["cap_id"], pos=pt["primera_pos"]: self.ir_a_mencion_capitulo.emit(cid, pos)
            )
            self.layout_apariciones.addWidget(dot_btn)
        self.layout_apariciones.addStretch(1)

        self.lbl_ficha_alias.setText(alias_por_defecto(pj.get("nombre", ""), pj.get("alias", "")) or "—")
        self.lbl_ficha_arquetipo.setText(pj.get("arquetipo") or "—")
        self.lbl_ficha_motivacion.setText(pj.get("motivacion") or "—")
        self.lbl_ficha_miedo.setText(pj.get("miedo") or "—")
        self.lbl_ficha_notas.setText(pj.get("notas") or "—")

        conexiones = self.grafo.obtener_conexiones_personaje(pj["id"], self.capitulo_activo)
        if not conexiones:
            lbl_vacio = QLabel("Sin vínculos todavía en este punto.")
            lbl_vacio.setObjectName("graph_ficha_vacio")
            self.layout_relaciones.addWidget(lbl_vacio)
        else:
            for c in conexiones:
                fila = QPushButton()
                fila.setFlat(True)
                fila.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                fila.setToolTip("Haz clic para editar o eliminar este vínculo")
                fila.setStyleSheet("text-align: left; border: none; padding: 2px 0; background: transparent;")
                fl = QHBoxLayout(fila)
                fl.setContentsMargins(0, 0, 0, 0)
                fl.setSpacing(6)
                dot = QLabel("●")
                dot_c = self.paleta.get(c["otro_color"], self.paleta["green"])
                dot.setStyleSheet(f"color: {dot_c}; font-size: 9px;")
                fl.addWidget(dot)
                nom = QLabel(c["otro_nombre"])
                nom.setObjectName("graph_ficha_valor")
                fl.addWidget(nom, 1)
                det = QLabel(f"{c['tipo']} · C{c['capitulo']}")
                det.setObjectName("graph_ficha_campo")
                fl.addWidget(det)
                if c.get("direccion") == "saliente":
                    rel_data = {
                        "id": c.get("id"),
                        "origen": pj["id"],
                        "destino": c["otro_id"],
                        "tipo": c["tipo"],
                        "capitulo": c["capitulo"],
                        "capitulo_id": c.get("capitulo_id", ""),
                        "fuerza": c.get("fuerza", 3),
                    }
                else:
                    rel_data = {
                        "id": c.get("id"),
                        "origen": c["otro_id"],
                        "destino": pj["id"],
                        "tipo": c["tipo"],
                        "capitulo": c["capitulo"],
                        "capitulo_id": c.get("capitulo_id", ""),
                        "fuerza": c.get("fuerza", 3),
                    }
                fila.clicked.connect(lambda _checked=False, d=rel_data: self._editar_relacion_dialogo(d))
                self.layout_relaciones.addWidget(fila)

    def _cambiar_estado_vital(self, estado: str):
        if not self.personaje_seleccionado_id:
            return
        self.grafo.establecer_estado_en_capitulo(self.personaje_seleccionado_id, self.capitulo_activo, estado)
        item = self._items_nodos.get(self.personaje_seleccionado_id)
        if item is not None:
            item.datos["_estado_cap"] = estado
            item.update()
            self._actualizar_ficha()
        else:
            self.refrescar_grafo()
        self.grafo_modificado.emit()

    def _agregar_personaje_dialogo(self):
        dlg = _PersonajeDialog(
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
        )
        if dlg.exec():
            datos = dlg.obtener_datos()
            pos_ap = int(datos["primera_aparicion"])
            datos["primera_aparicion"] = self.grafo.id_capitulo_en_pos(pos_ap)
            nuevo_id = f"pj_{uuid.uuid4().hex[:8]}"
            self.grafo.agregar_personaje(id=nuevo_id, **datos)
            self.grafo.calcular_layout()
            self.personaje_seleccionado_id = nuevo_id
            if pos_ap > self.capitulo_activo:
                self.slider_capitulo.setValue(pos_ap)
            else:
                self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _editar_personaje_actual(self):
        if not self.personaje_seleccionado_id:
            return
        pj = self.grafo.obtener_personaje(self.personaje_seleccionado_id)
        if not pj:
            return
        pj_dlg = dict(pj)
        pj_dlg["primera_aparicion"] = self.grafo.pos_capitulo(pj.get("primera_aparicion", 1))
        dlg = _PersonajeDialog(
            personaje=pj_dlg,
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
        )
        if dlg.exec():
            if dlg.eliminar_solicitado:
                resp = QMessageBox.question(
                    self,
                    "Eliminar personaje",
                    f"¿Eliminar a «{pj.get('nombre', 'este personaje')}» y todas sus relaciones?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if resp != QMessageBox.StandardButton.Yes:
                    return
                self.grafo.eliminar_personaje(pj["id"])
                todos = self.grafo.obtener_todos_los_personajes()
                self.personaje_seleccionado_id = todos[0]["id"] if todos else None
            else:
                datos = dlg.obtener_datos()
                datos["primera_aparicion"] = self.grafo.id_capitulo_en_pos(int(datos["primera_aparicion"]))
                self.grafo.actualizar_personaje(pj["id"], **datos)
            self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _agregar_relacion_dialogo(self):
        todos = self.grafo.obtener_todos_los_personajes()
        if len(todos) < 2:
            QMessageBox.information(self, "Relación", "Necesitas al menos dos personajes para crear un vínculo.")
            return
        dlg = _RelacionDialog(
            todos,
            capitulo_actual=self.capitulo_activo,
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
        )
        if dlg.exec():
            d = dlg.obtener_datos()
            d["capitulo_id"] = self.grafo.id_capitulo_en_pos(d["capitulo"])
            self.grafo.agregar_relacion(**d)
            self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _editar_relacion_dialogo(self, relacion: dict):
        todos = self.grafo.obtener_todos_los_personajes()
        if len(todos) < 2:
            return
        dlg = _RelacionDialog(
            todos,
            capitulo_actual=self.capitulo_activo,
            max_cap=self.slider_capitulo.maximum(),
            relacion=relacion,
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
        )
        if dlg.exec():
            rel_id = relacion.get("id")
            if dlg.eliminar_solicitado:
                self.grafo.eliminar_relacion(relacion["origen"], relacion["destino"], rel_id=rel_id)
            else:
                d = dlg.obtener_datos()
                d["id"] = rel_id
                d["capitulo_id"] = self.grafo.id_capitulo_en_pos(d["capitulo"])
                self.grafo.agregar_relacion(**d)
            self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        self.view.paleta = dict(paleta)
        self.scene.setBackgroundBrush(QBrush(QColor(self.paleta["bg"])))
        self.btn_nuevo_pj.setIcon(obtener_icono("ph.user-plus", color=self.paleta["blue"], tamano=14))
        self.btn_nueva_rel.setIcon(obtener_icono("ph.arrow-right", color=self.paleta["blue"], tamano=14))
        self.btn_cap_prev.setIcon(obtener_icono("ph.caret-left", color=self.paleta["text"], tamano=13))
        self.btn_cap_next.setIcon(obtener_icono("ph.caret-right", color=self.paleta["text"], tamano=13))
        self.btn_editar_ficha.setIcon(obtener_icono("ph.pencil-simple", color=self.paleta["gold"], tamano=14))
        for aro, color_key in self._aros_leyenda:
            aro.setStyleSheet(
                f"background: transparent; border: 2px solid {self.paleta[color_key]}; border-radius: 5px;"
            )
        self._aplicar_estilo()
        self.refrescar_grafo()
        self.view.viewport().update()

    def _aplicar_estilo(self):
        t = self.paleta
        self.setStyleSheet(f"""
            #character_graph_view {{
                background-color: {t['bg']};
            }}
            #graph_toolbar, #graph_timeline, #graph_ficha {{
                background-color: {t['panel']};
            }}
            #graph_toolbar {{
                border-bottom: 1px solid {t['line']};
            }}
            #graph_timeline {{
                border-top: 1px solid {t['line']};
            }}
            #graph_ficha {{
                border-left: 1px solid {t['line']};
            }}
            #graph_ficha_hdr {{
                border-bottom: 1px solid {t['line']};
            }}
            #graph_ficha_footer {{
                border-top: 1px solid {t['line']};
            }}
            #graph_ficha_scroll, #graph_ficha_contenido {{
                background-color: {t['panel']};
            }}
            #graph_titulo {{
                font-size: 13px;
                font-weight: 600;
                color: {t['head']};
                margin-right: 6px;
            }}
            #graph_btn_accion, #graph_btn_tl {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 10px;
                color: {t['blue']};
                font-size: 12px;
            }}
            #graph_btn_tl {{
                padding: 0px;
                color: {t['text']};
            }}
            #graph_btn_accion:hover, #graph_btn_tl:hover {{
                background-color: {t['hover']};
            }}
            #graph_leyenda {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            #graph_zoom_box {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #graph_zoom_box QPushButton {{
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0 6px;
                color: {t['text']};
                font-size: 12px;
            }}
            #graph_zoom_box QPushButton:hover {{
                background-color: {t['hover']};
            }}
            #graph_zoom_lbl {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            #graph_tl_sub, #graph_ficha_sub, #graph_ficha_campo {{
                font-size: 11px;
                color: {t['muted']};
            }}
            #graph_tl_romano {{
                font-size: 10.5px;
                color: {t['dim']};
            }}
            #graph_slider::groove:horizontal {{
                height: 4px;
                background: {t['line']};
                border-radius: 2px;
            }}
            #graph_slider::sub-page:horizontal {{
                background: {t['gold']};
                border-radius: 2px;
            }}
            #graph_slider::handle:horizontal {{
                background: {t['gold']};
                border: none;
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }}
            #graph_ficha_sub {{
                font-weight: 600;
                letter-spacing: 1px;
            }}
            #graph_tl_titulo {{
                font-family: 'Georgia', serif;
                font-size: 13.5px;
                color: {t['head']};
            }}
            #graph_ficha_nombre {{
                font-family: 'Georgia', serif;
                font-size: 20px;
                color: {t['head']};
            }}
            #graph_ficha_valor {{
                font-size: 13px;
                color: {t['text']};
            }}
            #graph_ficha_valor_serif {{
                font-family: 'Georgia', serif;
                font-size: 13px;
                color: {t['text']};
            }}
            #graph_ficha_vacio {{
                font-size: 12px;
                font-style: italic;
                color: {t['dim']};
            }}
            QPushButton[class="graph_btn_vital"] {{
                background: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 4px 2px;
                font-size: 11px;
                color: {t['muted']};
            }}
            #graph_btn_vital_vivo:checked {{
                background-color: {"#D7E0C1" if t.get("id") == "pergamino" else t["hover"]};
                border-color: {t['green']};
                color: {t['green']};
                font-weight: 600;
            }}
            #graph_btn_vital_fallecido:checked {{
                background-color: {"#EED2D4" if t.get("id") == "pergamino" else t["hover"]};
                border-color: {t['red']};
                color: {t['red']};
                font-weight: 600;
            }}
            #graph_btn_vital_desaparecido:checked {{
                background-color: {"#EFE2CC" if t.get("id") == "pergamino" else t["hover"]};
                border-color: {t['gold']};
                color: {t['gold']};
                font-weight: 600;
            }}
            #graph_btn_editar {{
                background: transparent;
                border: 1px solid {t['gold']};
                border-radius: 4px;
                color: {t['gold']};
                font-size: 12.5px;
            }}
            #graph_btn_editar:hover {{
                background-color: {t['hover']};
            }}
        """)
