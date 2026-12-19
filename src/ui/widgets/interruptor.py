from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, QSize
from PySide6.QtGui import QColor, QCursor, QPainter
from PySide6.QtWidgets import QAbstractButton, QApplication

from src.core.theme_manager import ThemeManager


class Interruptor(QAbstractButton):
    """Interruptor (switch) animado de 36×20 px pintado con los colores del tema."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(36, 20)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._progreso = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"progreso", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._iniciar_animacion)

    def sizeHint(self) -> QSize:
        return QSize(36, 20)

    def _get_progreso(self) -> float:
        return self._progreso

    def _set_progreso(self, valor: float) -> None:
        self._progreso = float(valor)
        self.update()

    progreso = Property(float, _get_progreso, _set_progreso)

    def _reducir_movimiento(self) -> bool:
        app = QApplication.instance()
        if app is not None:
            hints = app.styleHints()
            if hasattr(hints, "useAnimations"):
                return not hints.useAnimations()
        return False

    def _iniciar_animacion(self, activo: bool) -> None:
        destino = 1.0 if activo else 0.0
        if self._reducir_movimiento() or not self.isVisible():
            self._anim.stop()
            self._set_progreso(destino)
            return
        self._anim.stop()
        self._anim.setStartValue(self._progreso)
        self._anim.setEndValue(destino)
        self._anim.start()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = ThemeManager.instancia().paleta_actual()

        pista_color = QColor(t["green"] if self.isChecked() else t["line"])
        if not self.isEnabled():
            pista_color.setAlpha(120)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(pista_color)
        painter.drawRoundedRect(QRectF(0, 0, 36, 20), 10, 10)

        x_perilla = 2.0 + self._progreso * 16.0
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(x_perilla, 2.0, 16.0, 16.0))
