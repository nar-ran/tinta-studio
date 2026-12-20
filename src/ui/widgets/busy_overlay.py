"""Indicador de ocupado reutilizable y gestor de contexto sin reentradas (R9-06)."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from src.core.theme_manager import ThemeManager


class BusyOverlay(QWidget):
    """Capa semitransparente <bg> al 60 % con indicador giratorio y mensaje."""

    def __init__(self, parent: QWidget, mensaje: str = "Cargando…"):
        super().__init__(parent)
        self.setObjectName("busy_overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self._angulo = 0
        self._mensaje = mensaje

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(10)

        self._spinner = _SpinnerWidget(self)
        lay.addWidget(self._spinner, 0, Qt.AlignmentFlag.AlignCenter)

        self._lbl = QLabel(mensaje, self)
        self._lbl.setObjectName("busy_overlay_msg")
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._lbl, 0, Qt.AlignmentFlag.AlignCenter)

        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._rotar)
        self._actualizar_tema()
        self.hide()

    def _actualizar_tema(self) -> None:
        pal = ThemeManager.instancia().paleta_actual()
        self._bg_col = QColor(pal.get("bg", "#F4EFE6"))
        self._bg_col.setAlpha(153)  # ~60 %
        self._accent = QColor(pal.get("gold", "#8F6B3E"))
        self._lbl.setStyleSheet(
            f"color: {pal.get('text', '#2C2825')}; font-size: 13px; font-weight: 600; background: transparent;"
        )
        self._spinner.set_color(self._accent)

    def _rotar(self) -> None:
        self._angulo = (self._angulo + 18) % 360
        self._spinner.set_angulo(self._angulo)

    def mostrar(self, mensaje: str | None = None) -> None:
        if mensaje:
            self._lbl.setText(mensaje)
        self._actualizar_tema()
        if self.parentWidget() is not None:
            self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self._timer.start()

    def ocultar(self) -> None:
        self._timer.stop()
        self.hide()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), self._bg_col)
        p.end()


class _SpinnerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(32, 32)
        self._angulo = 0
        self._color = QColor("#8F6B3E")

    def set_angulo(self, angulo: int) -> None:
        self._angulo = angulo
        self.update()

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(4, 4, 24, 24)
        base = QColor(self._color)
        base.setAlpha(60)
        p.setPen(QPen(base, 3.0))
        p.drawEllipse(rect)
        p.setPen(QPen(self._color, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, int(-self._angulo * 16), 100 * 16)
        p.end()


def _asegurar_overlay(area: QWidget) -> BusyOverlay:
    ov = getattr(area, "_tinta_busy_overlay", None)
    if ov is None or ov.parentWidget() is not area:
        ov = BusyOverlay(area)
        area._tinta_busy_overlay = ov
    return ov


def mostrar_ocupado(area: QWidget, mensaje: str = "Cargando…") -> BusyOverlay:
    ov = _asegurar_overlay(area)
    ov.mostrar(mensaje)
    return ov


def ocultar_ocupado(area: QWidget) -> None:
    ov = getattr(area, "_tinta_busy_overlay", None)
    if ov is not None:
        ov.ocultar()


@contextmanager
def ocupado(
    area: QWidget | None,
    mensaje: str = "Cargando…",
    control_origen: QWidget | None = None,
    mostrar_inmediato: bool = False,
) -> Iterator[None]:
    """Pone cursor de espera, desactiva control_origen y muestra BusyOverlay si tarda > 300 ms."""
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    if control_origen is not None:
        control_origen.setEnabled(False)

    timer: QTimer | None = None
    if area is not None:
        if mostrar_inmediato:
            mostrar_ocupado(area, mensaje)
            QApplication.processEvents()
        else:
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: mostrar_ocupado(area, mensaje))
            timer.start(300)
    try:
        yield
    finally:
        if timer is not None:
            timer.stop()
            timer.deleteLater()
        if area is not None:
            ocultar_ocupado(area)
        if control_origen is not None:
            control_origen.setEnabled(True)
        QApplication.restoreOverrideCursor()
