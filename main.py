import ctypes
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication, QDialog

from src.core.config import obtener_settings
from src.version import __version__
from src.core.icon_manager import obtener_icono_app
from src.core.modelo import CursorManoFilter
from src.core.theme_manager import ThemeManager
from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow


def configurar_logging() -> None:
    ruta_logs = Path.home() / ".tinta_studio" / "logs"
    ruta_logs.mkdir(parents=True, exist_ok=True)
    archivo_log = ruta_logs / "tinta.log"

    formato = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    raiz = logging.getLogger()
    if raiz.handlers:
        return

    raiz.setLevel(logging.INFO)

    archivo_handler = RotatingFileHandler(
        archivo_log, maxBytes=1_048_576, backupCount=3, encoding="utf-8"
    )
    archivo_handler.setFormatter(formato)
    raiz.addHandler(archivo_handler)

    consola_handler = logging.StreamHandler()
    consola_handler.setFormatter(formato)
    raiz.addHandler(consola_handler)


def main():
    configurar_logging()
    logging.getLogger(__name__).info("Iniciando Tinta Studio")

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("tinta.studio.desktop.1.0")
    except (AttributeError, OSError):
        pass

    app = QApplication(sys.argv)
    app.setApplicationName("Tinta Studio")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    idioma = str(obtener_settings().value("ui/idioma", "es") or "es").strip()
    traductor_qt = QTranslator(app)
    ruta_trad = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor_qt.load(f"qtbase_{idioma}", ruta_trad) or traductor_qt.load("qtbase_es", ruta_trad):
        app.installTranslator(traductor_qt)
    app.setWindowIcon(obtener_icono_app())
    filtro_cursor = CursorManoFilter(app)
    app.installEventFilter(filtro_cursor)
    tm = ThemeManager.instancia()
    tm.aplicar_a_aplicacion()
    tema_inicial = tm.tema_actual()

    while True:
        lanzador = LauncherDialog(tema=tema_inicial)
        if lanzador.exec() != QDialog.Accepted:
            sys.exit(0)

        ventana = MainWindow(ruta_proyecto=lanzador.ruta_proyecto, tema=lanzador.tema)
        if ventana.carga_exitosa:
            ventana.show()
            sys.exit(app.exec())
        ventana.close()


if __name__ == "__main__":
    main()
