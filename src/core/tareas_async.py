import contextlib
import itertools
from typing import Any, Callable
from PySide6.QtCore import QObject, QRunnable, Signal

_CONTADOR_TAREAS = itertools.count(1)


class _WorkerSignals(QObject):
    terminado = Signal(object)
    error = Signal(str)


class TareaRunnable(QRunnable):
    """Ejecuta una función en QThreadPool y notifica resultado o error al hilo principal."""

    def __init__(self, fn: Callable[..., Any], *args, **kwargs):
        super().__init__()
        self.setAutoDelete(False)
        self.id = next(_CONTADOR_TAREAS)
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = _WorkerSignals()
        self.cancelada = False

    def cancelar(self) -> None:
        # Solo marca cancelada sin desconectar señales desde otro hilo (evita segfaults).
        self.cancelada = True

    def run(self) -> None:
        if self.cancelada:
            return
        try:
            resultado = self.fn(*self.args, **self.kwargs)
            if not self.cancelada:
                with contextlib.suppress(RuntimeError):
                    self.signals.terminado.emit(resultado)
        except Exception as exc:
            if not self.cancelada:
                with contextlib.suppress(RuntimeError):
                    self.signals.error.emit(str(exc))
