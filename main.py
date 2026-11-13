import sys
import ctypes
from PySide6.QtWidgets import QApplication, QDialog
from src.core.icon_manager import obtener_icono_app
from src.ui.launcher_dialog import LauncheDialog
from src.ui.main_window import MainWindow


def main():
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("tinta.studio.desktop.1.0")
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setWindowIcon(obtener_icono_app())

    lanzador = LauncheDialog()
    if lanzador.exec() == QDialog.Accepted:
        ventana = MainWindow(ruta_proyecto=lanzador.ruta_proyecto, tema=lanzador.tema)
        ventana.show()
        sys.exit(app.exec())
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()