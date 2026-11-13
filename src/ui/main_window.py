from PySide6.QtWidgets import QMainWindow, QPushButton
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from src.ui.ui_main_window import Ui_MainWindow
from src.core.icon_manager import obtener_icono_app


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("Tinta Studio")
        self.setWindowIcon(obtener_icono_app())

        for btn in self.findChildren(QPushButton):
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def showEvent(self, event):
        super().showEvent(event)
        import sys
        if sys.platform == "win32":
            try:
                import ctypes
                from src.core.icon_manager import RUTA_ICONO_ICO
                if RUTA_ICONO_ICO.exists():
                    hwnd = int(self.winId())
                    hicon_big = ctypes.windll.user32.LoadImageW(None, str(RUTA_ICONO_ICO), 1, 32, 32, 0x0010)
                    hicon_small = ctypes.windll.user32.LoadImageW(None, str(RUTA_ICONO_ICO), 1, 16, 16, 0x0010)
                    if hicon_big:
                        ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, hicon_big)
                    if hicon_small:
                        ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, hicon_small)
            except Exception:
                pass