"""Barra horizontal con ocultación por prioridad y menú de desbordamiento «⋯»."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QToolButton,
    QWidget,
)


class BarraConOverflow(QFrame):
    """Contenedor horizontal que oculta grupos por prioridad y los ofrece en un menú «⋯»."""

    def __init__(self, parent=None, spacing: int = 6, margins: tuple[int, int, int, int] = (0, 0, 0, 0)):
        super().__init__(parent)
        self._items: list[dict] = []
        self._separadores: list[tuple[QWidget, QWidget | None, QWidget | None]] = []
        self._antes_recalcular = None
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(*margins)
        self._layout.setSpacing(spacing)

        self.btn_mas = QToolButton(self)
        self.btn_mas.setObjectName("btn_overflow_mas")
        self.btn_mas.setText("⋯")
        self.btn_mas.setToolTip("Más herramientas")
        self.btn_mas.setFixedSize(28, 28)
        self.btn_mas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mas.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._menu_mas = QMenu(self.btn_mas)
        self._menu_mas.aboutToShow.connect(self._poblar_menu_mas)
        self.btn_mas.setMenu(self._menu_mas)
        self.btn_mas.hide()
        self._layout.addWidget(self.btn_mas)

    def agregar_widget(
        self,
        widget: QWidget,
        prioridad_ocultar: int = 0,
        etiqueta_menu: str = "",
        grupo: str | None = None,
        poblar_menu: Callable[[QMenu], None] | None = None,
        stretch: int = 0,
        al_final: bool = False,
    ) -> None:
        """Registra un widget. prioridad_ocultar == 0 nunca se oculta; mayor número se oculta primero."""
        idx = self._layout.count() if al_final else max(0, self._layout.indexOf(self.btn_mas))
        self._layout.insertWidget(idx, widget, stretch)
        if prioridad_ocultar >= 0:
            self._items.append({
                "widget": widget,
                "prioridad": int(prioridad_ocultar),
                "etiqueta": etiqueta_menu or getattr(widget, "toolTip", lambda: "")() or "",
                "grupo": grupo,
                "poblar_menu": poblar_menu,
                "oculto": False,
            })

    def agregar_separador(self, widget_sep: QWidget, dep_izq: QWidget | None = None, dep_der: QWidget | None = None) -> None:
        idx = max(0, self._layout.indexOf(self.btn_mas))
        self._layout.insertWidget(idx, widget_sep)
        self._separadores.append((widget_sep, dep_izq, dep_der))

    def agregar_stretch(self, stretch: int = 1) -> None:
        idx = max(0, self._layout.indexOf(self.btn_mas) + 1)
        self._layout.insertStretch(idx, stretch)

    def agregar_espaciado(self, px: int) -> None:
        idx = max(0, self._layout.indexOf(self.btn_mas))
        self._layout.insertSpacing(idx, px)

    def actualizar_distribucion(self) -> None:
        if getattr(self, "_recalculando", False):
            return
        ancho_disp = self.width()
        if ancho_disp <= 0:
            return
        self._recalculando = True
        try:
            self._actualizar_distribucion_interno(ancho_disp)
        finally:
            self._recalculando = False

    def _actualizar_distribucion_interno(self, ancho_disp: int) -> None:
        m = self._layout.contentsMargins()
        esp = max(0, self._layout.spacing())
        util = ancho_disp - m.left() - m.right()
        if self._antes_recalcular is not None:
            self._antes_recalcular(util)

        # Restablecer todos como visibles para medir su sizeHint real
        for it in self._items:
            it["oculto"] = False
            it["widget"].setVisible(True)
        for sep, _, _ in self._separadores:
            sep.setVisible(True)
        self.btn_mas.hide()

        def _ancho_requerido() -> int:
            total = 0
            vis = 0
            for i in range(self._layout.count()):
                item = self._layout.itemAt(i)
                w = item.widget() if item else None
                if w is not None and w.isVisibleTo(self):
                    sh = max(w.minimumWidth(), w.sizeHint().width())
                    total += sh
                    vis += 1
            if vis > 1:
                total += (vis - 1) * esp
            return total

        # Ordenar prioridades de mayor a menor (se ocultan primero los de mayor prioridad)
        prioridades = sorted({it["prioridad"] for it in self._items if it["prioridad"] > 0}, reverse=True)
        for prio in prioridades:
            if _ancho_requerido() <= util:
                break
            # Si todavía no mostramos btn_mas, reservamos espacio para él
            if not self.btn_mas.isVisibleTo(self):
                self.btn_mas.show()
            if _ancho_requerido() <= util:
                break

            grupos_en_prio = []
            vistos_g = set()
            for it in self._items:
                if it["prioridad"] != prio:
                    continue
                g = it["grupo"] or id(it["widget"])
                if g not in vistos_g:
                    vistos_g.add(g)
                    grupos_en_prio.append(g)

            for g in reversed(grupos_en_prio):
                if _ancho_requerido() <= util:
                    break
                for it in self._items:
                    if it["prioridad"] == prio and (it["grupo"] or id(it["widget"])) == g:
                        it["oculto"] = True
                        it["widget"].setVisible(False)
                # Ocultar separadores que quedaron al lado de un grupo oculto
                for sep, dep_izq, dep_der in self._separadores:
                    if dep_der is not None and not dep_der.isVisibleTo(self):
                        sep.setVisible(False)
                    elif dep_izq is not None and not dep_izq.isVisibleTo(self):
                        sep.setVisible(False)

        ocultos = [it for it in self._items if it["oculto"]]
        self.btn_mas.setVisible(bool(ocultos))
        self._layout.activate()

    def _poblar_menu_mas(self) -> None:
        self._menu_mas.clear()
        ocultos = [it for it in self._items if it["oculto"]]
        for it in ocultos:
            w = it["widget"]
            if it["poblar_menu"] is not None:
                it["poblar_menu"](self._menu_mas)
                continue
            if isinstance(w, QComboBox):
                sub = self._menu_mas.addMenu(it["etiqueta"] or "Opciones")
                for i in range(w.count()):
                    act = sub.addAction(w.itemText(i))
                    act.setCheckable(True)
                    act.setChecked(i == w.currentIndex())
                    act.triggered.connect(lambda _=False, cb=w, idx=i: cb.setCurrentIndex(idx))
            elif isinstance(w, QCheckBox):
                act = self._menu_mas.addAction(w.text() or it["etiqueta"])
                act.setCheckable(True)
                act.setChecked(w.isChecked())
                act.triggered.connect(w.toggle)
            elif isinstance(w, QPushButton):
                txt = (w.text() or "").strip() or it["etiqueta"] or w.toolTip()
                act = self._menu_mas.addAction(txt)
                if w.isCheckable():
                    act.setCheckable(True)
                    act.setChecked(w.isChecked())
                act.setEnabled(w.isEnabled())
                act.triggered.connect(w.click)
            else:
                # Contenedor de grupo (ej. botones segmentados)
                btns = w.findChildren(QPushButton)
                if btns:
                    for b in btns:
                        txt = (b.text() or "").strip() or b.toolTip()
                        act = self._menu_mas.addAction(txt)
                        if b.isCheckable():
                            act.setCheckable(True)
                            act.setChecked(b.isChecked())
                        act.triggered.connect(b.click)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.actualizar_distribucion()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self.actualizar_distribucion)

    def sizeHint(self) -> QSize:
        return QSize(max(200, super().sizeHint().width()), super().sizeHint().height())
