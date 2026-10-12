import sys
from PySide6.QtWidgets import QApplication, QDialog
from src.ui.launcher_dialog import LauncheDialog
from src.ui.main_window import MainWindow

def main():
    app = QApplication(sys.argv)

    # Pantalla 0: Lanzador
    lanzador = LauncheDialog()
    if lanzador.exec() == QDialog.Accepted:
        # Si el usuario creó o abrió un proyecto
        ventana = MainWindow()
        ventana.show()
        sys.exit(app.exec())
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()