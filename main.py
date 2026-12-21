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


def _raiz_recursos() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def ejecutar_autoprueba(ruta_informe: Path | None = None) -> int:
    """Verifica módulos críticos del paquete sin abrir ventanas. Devuelve 0 si todo pasa."""
    import tempfile

    raiz = _raiz_recursos()
    lineas: list[str] = []
    todo_ok = True

    def _registrar(nombre: str, ok: bool, detalle: str = "") -> None:
        nonlocal todo_ok
        estado = "OK" if ok else "ERROR"
        if not ok:
            todo_ok = False
        sufijo = f" ({detalle})" if detalle else ""
        lineas.append(f"[{estado}] {nombre}{sufijo}")

    # 1. OpenCV y RapidOCR
    try:
        import cv2
        from rapidocr_onnxruntime import RapidOCR

        _motor = RapidOCR()
        _registrar("OpenCV + RapidOCR", True, f"cv2 {cv2.__version__}")
    except Exception as exc:
        _registrar("OpenCV + RapidOCR", False, repr(exc))

    # 2. OCR sobre imagen de muestra
    try:
        from src.ui.dialogs.ocr_dialog import _ejecutar_ocr_local

        muestra = raiz / "assets" / "ocr" / "muestra.png"
        res_ocr = _ejecutar_ocr_local(str(muestra), "eng", "auto")
        cajas = res_ocr.get("cajas") or []
        _registrar("OCR muestra", len(cajas) >= 1, f"{len(cajas)} cajas, texto={res_ocr.get('texto', '')!r}")
    except Exception as exc:
        _registrar("OCR muestra", False, repr(exc))

    # 3. Diccionario Hunspell es_ES
    try:
        from src.core.spellcheck import obtener_diccionario_hunspell

        dic = obtener_diccionario_hunspell("es")
        _registrar("Corrector es_ES", dic is not None)
    except Exception as exc:
        _registrar("Corrector es_ES", False, repr(exc))

    # 4. Exportación temporal a .docx y .epub
    try:
        from src.core.export_docx import exportar_a_docx
        from src.core.export_epub import exportar_a_epub
        from src.database.connection import crear_nuevo_proyecto

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            db = tmp_p / "autoprueba.tinta"
            crear_nuevo_proyecto(db, "Autoprueba")
            caps = [{"num": "Cap. I", "titulo": "Prueba", "contenido": "<p>Texto de prueba.</p>"}]
            docx_out = tmp_p / "salida.docx"
            epub_out = tmp_p / "salida.epub"
            exportar_a_docx(docx_out, "Autoprueba", caps)
            exportar_a_epub(epub_out, "Autoprueba", caps)
            ok_exp = docx_out.is_file() and docx_out.stat().st_size > 0 and epub_out.is_file() and epub_out.stat().st_size > 0
            _registrar("Exportar DOCX y EPUB", ok_exp)
    except Exception as exc:
        _registrar("Exportar DOCX y EPUB", False, repr(exc))

    # 5. Manual y licencias
    try:
        idx = raiz / "docs" / "manual" / "index.html"
        lics = raiz / "licenses"
        ok_docs = idx.is_file() and lics.is_dir() and any(lics.iterdir())
        _registrar("Manual y licencias", ok_docs)
    except Exception as exc:
        _registrar("Manual y licencias", False, repr(exc))

    # 6. Soporte TLS/SSL para LanguageTool
    try:
        from PySide6.QtNetwork import QSslSocket

        ok_ssl = bool(QSslSocket.supportsSsl())
        _registrar("Soporte SSL (QSslSocket)", ok_ssl)
    except Exception as exc:
        _registrar("Soporte SSL (QSslSocket)", False, repr(exc))

    informe = "\n".join(lineas) + "\n"
    for linea in lineas:
        print(linea)
    if ruta_informe is not None:
        ruta_informe.parent.mkdir(parents=True, exist_ok=True)
        ruta_informe.write_text(informe, encoding="utf-8")
    return 0 if todo_ok else 1


def ruta_inicial_desde_argv(argv) -> str | None:
    """Devuelve la primera ruta existente en argv que termine en .tinta (sin distinguir mayúsculas)."""
    for arg in list(argv)[1:]:
        texto = str(arg or "").strip().strip('"')
        if not texto or not texto.lower().endswith(".tinta"):
            continue
        p = Path(texto)
        if p.is_file():
            return str(p)
    return None


def main():
    if "--autoprueba" in sys.argv[1:]:
        ruta_inf = Path.cwd() / "dist" / "autoprueba.txt"
        sys.exit(ejecutar_autoprueba(ruta_inf))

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

    ruta_inicial = ruta_inicial_desde_argv(sys.argv)
    if ruta_inicial:
        ventana = MainWindow(ruta_proyecto=ruta_inicial, tema=tema_inicial)
        if ventana.carga_exitosa:
            ventana._registrar_en_historial()
            ventana.show()
            sys.exit(app.exec())
        ventana.close()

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
