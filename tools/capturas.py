"""Genera capturas de todas las pantallas en los 4 temas a 1280×800 usando widget.grab()."""

from pathlib import Path
import sys
import tempfile

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.core.theme_manager import TEMAS, ThemeManager  # noqa: E402
from src.database.connection import crear_nuevo_proyecto  # noqa: E402
from src.ui.dialogs import BackupDialog, ExportDialog, PageSetupDialog  # noqa: E402
from src.ui.dialogs.ocr_dialog import OCRDialog  # noqa: E402
from src.ui.dialogs.preferences_dialog import PreferencesDialog  # noqa: E402
from src.ui.launcher_dialog import LauncherDialog  # noqa: E402
from src.ui.main_window import MainWindow  # noqa: E402


def capturar_todo(salida_base: Path | None = None) -> list[Path]:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    tm = ThemeManager.instancia()
    tema_original = tm.tema_actual()

    destino = salida_base or (RAIZ / "captures")
    generadas: list[Path] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        db = Path(tmpdir) / "demo_capturas.tinta"
        crear_nuevo_proyecto(db, "Las Sombras de Neil")

        for tema in TEMAS:
            tm.establecer_tema(tema)
            carpeta = destino / tema
            carpeta.mkdir(parents=True, exist_ok=True)

            lanzador = LauncherDialog(tema=tema)
            lanzador.resize(960, 620)
            lanzador.show()
            app.processEvents()
            p_lanz = carpeta / "00_lanzador.png"
            lanzador.grab().save(str(p_lanz))
            generadas.append(p_lanz)
            lanzador.close()

            win = MainWindow(ruta_proyecto=str(db), tema=tema)
            win.resize(1280, 800)
            win.editor_canvas.editor_texto.setPlainText(
                "El viento soplaba sobre los tejados antiguos.\n"
                "«¿Sigues ahí?» preguntó en voz baja."
            )
            win.vista_personajes.grafo.agregar_personaje(id="p1", nombre="Neil", rol="Protagonista")
            win.vista_personajes.grafo.agregar_personaje(id="p2", nombre="Mara", rol="Aliado")
            win.vista_personajes.grafo.agregar_relacion(origen="p1", destino="p2", tipo="Alianza", capitulo=1)
            win.show()
            app.processEvents()

            for ancho, alto in ((1000, 720), (1280, 800), (1700, 900)):
                win.resize(ancho, alto)
                app.processEvents()
                p_main = carpeta / f"01_ventana_principal_{ancho}.png"
                win.grab().save(str(p_main))
                generadas.append(p_main)

            win.resize(1280, 800)
            for zoom_pct in (50, 100, 150):
                win.editor_canvas.establecer_zoom(zoom_pct)
                app.processEvents()
                p_zoom = carpeta / f"01_editor_zoom_{zoom_pct}.png"
                win.grab().save(str(p_zoom))
                generadas.append(p_zoom)
            win.editor_canvas.establecer_zoom(100)

            win.top_bar._cambiar_modo("personajes")
            app.processEvents()
            p_grafo = carpeta / "02_grafo.png"
            win.grab().save(str(p_grafo))
            generadas.append(p_grafo)
            win.top_bar._cambiar_modo("manuscrito")
            app.processEvents()

            menus = [
                ("menu_01_archivo.png", win.top_bar.menu_archivo),
                ("menu_02_editar.png", win.top_bar.menu_editar),
                ("menu_03_ver.png", win.top_bar.menu_ver),
                ("menu_04_insertar.png", win.top_bar.menu_insertar),
                ("menu_05_formato.png", win.top_bar.menu_formato),
                ("menu_06_herramientas.png", win.top_bar.menu_herramientas),
                ("menu_07_ayuda.png", win.top_bar.menu_ayuda),
            ]
            for nombre_menu, m in menus:
                m.ensurePolished()
                m.adjustSize()
                m.popup(win.mapToGlobal(win.top_bar.pos()))
                app.processEvents()
                p_menu = carpeta / nombre_menu
                m.grab().save(str(p_menu))
                generadas.append(p_menu)
                m.close()

            dialogos = [
                ("03_ocr.png", OCRDialog(parent=win)),
                ("04_exportar.png", ExportDialog("Las Sombras de Neil", win.sidebar_izq.obtener_todos_los_capitulos(), tema=tema, parent=win)),
                ("05_preferencias.png", PreferencesDialog(ruta_proyecto=str(db), atajos_info=win._atajos_info, parent=win)),
                ("06_respaldo.png", BackupDialog(str(db), tema=tema, parent=win)),
                ("07_pagina.png", PageSetupDialog(win.editor_canvas.config_pagina, tema=tema, parent=win)),
            ]
            for nombre_png, dlg in dialogos:
                dlg.show()
                app.processEvents()
                p_dlg = carpeta / nombre_png
                dlg.grab().save(str(p_dlg))
                generadas.append(p_dlg)
                dlg.close()

            win.close()

    tm.establecer_tema(tema_original)
    return generadas


if __name__ == "__main__":
    rutas = capturar_todo()
    print(f"Capturas generadas: {len(rutas)}")
    for r in rutas:
        print(f" - {r}")
