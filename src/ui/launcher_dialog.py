from pathlib import Path
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox
from PySide6.QtCore import Signal

from src.ui.ui_launcher_dialog import Ui_LauncheDialog
from src.database.connection import crear_nuevo_proyecto

class LauncheDialog(QDialog):
    proyecto_seleccionado = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui = Ui_LauncheDialog()
        self.ui.setupUi(self)

        # Llenar géneros si el combo está vacío
        if self.ui.combo_genero.count() == 0:
            self.ui.combo_genero.addItems([
                "Cuento (hasta 10.000 palabras)",
                "Novela corta (20.000 - 40.000 palabras)",
                "Novela (60.000 palabras)",
                "Fantasía épica / Saga (90.000+ palabras)"
            ])

        self.ui.btn_crear.clicked.connect(self.on_crear_proyecto)
        self.ui.btn_ruta.clicked.connect(self.on_examinar_carpeta)


    def on_examinar_carpeta(self):
        carpeta = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta para el proyecto")

        if carpeta:
            self.ui.input_ruta.setText(carpeta)


    def on_crear_proyecto(self):
        titulo = self.ui.input_titulo.text().strip()
        carpeta = self.ui.input_ruta.text().strip()
        genero = self.ui.combo_genero.currentText()

        if not titulo:
            QMessageBox.warning(self, "Campo requerido", "Por favor ingresa un título para la obra.")
            return

        if not carpeta:
            QMessageBox.warning(self, "Campo requerido", "Por favor selecciona una carpeta de destino.")
            return

        ruta_archivo = Path(carpeta) / f"{titulo}.tinta"

        crear_nuevo_proyecto(
            ruta_archivo=ruta_archivo,
            titulo_novela=titulo,
            genero=genero
        )

        self.proyecto_seleccionado.emit(str(ruta_archivo))
        self.accept()


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    dialogo = LauncheDialog()
    dialogo.show()
    sys.exit(app.exec())