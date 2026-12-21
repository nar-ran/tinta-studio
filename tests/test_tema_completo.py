"""Recorrido completo de temas (R6-06 a R6-08): Rosa y Tinta en toda la interfaz."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication

import src.core.theme_manager as tm_mod
from src.core.theme_manager import TEMAS, TEMAS_USUARIO, ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs import BackupDialog, ExportDialog, PageSetupDialog, ProjectPropertiesDialog
from src.ui.dialogs.ocr_dialog import OCRDialog
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _PersonajeDialog, _RelacionDialog
from src.core.config import obtener_settings


RUTA_ROSA = Path(__file__).resolve().parent / "fixtures" / "temas" / "Tinta Rosa.json"
COLORES_PERGAMINO = {"#9A6B1E", "#E7E1D6", "#F3EFE7", "#D3CBBD", "#FDFBF7"}


def _verificar_widget_sin_pergamino(widget, nombre: str, salida_dir: Path, excluir: set[str]):
    widget.ensurePolished()
    widget.show()
    widget.raise_()
    for _ in range(5):
        QApplication.sendPostedEvents(widget, 0)
        QApplication.processEvents()
    widget.repaint()
    QApplication.processEvents()
    img = widget.grab().toImage()
    img.save(str(salida_dir / f"{nombre}.png"))
    w, h = img.width(), img.height()
    muestras = [
        (8, 8),
        (max(1, w - 8), 8),
        (8, max(1, h - 8)),
        (w // 2, 12),
        (12, h // 2),
    ]
    for x, y in muestras:
        if 0 <= x < w and 0 <= y < h:
            col = img.pixelColor(x, y).name().upper()
            assert col not in excluir, f"Color de Pergamino {col} detectado en {nombre} ({x},{y})"


def test_r6_06_a_08_recorrido_completo_rosa_y_tinta(qtbot, tmp_path, monkeypatch):
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    papel_prev = tm.papel_actual()
    carpeta_temas = tmp_path / "temas_completo"
    monkeypatch.setattr(tm_mod, "DIR_TEMAS_USUARIO", carpeta_temas)

    try:
        if RUTA_ROSA.exists():
            tm_mod.instalar_tema_archivo(RUTA_ROSA)

        db = tmp_path / "recorrido.tinta"
        crear_nuevo_proyecto(db, "Recorrido Temas")

        for tema_id in ("rosa", "tinta"):
            if tema_id not in TEMAS:
                continue
            tm.establecer_papel("auto")
            tm.establecer_tema(tema_id)
            pal = tm.paleta_actual()
            excluir = COLORES_PERGAMINO - {pal.get("paper", "").upper()}

            out_dir = tmp_path / f"cap_{tema_id}"
            out_dir.mkdir(parents=True, exist_ok=True)

            # 1. Lanzador sin pasar tema por parámetro (R6-06)
            lanzador = LauncherDialog()
            qtbot.addWidget(lanzador)
            assert lanzador.tema == tema_id
            _verificar_widget_sin_pergamino(lanzador, "01_lanzador", out_dir, excluir)
            lanzador.close()

            # 2. Ventana principal: Manuscrito + Personajes (Mapa y Línea de tiempo)
            win = MainWindow(ruta_proyecto=str(db))
            qtbot.addWidget(win)
            win.resize(1280, 800)
            win.vista_personajes.grafo.agregar_personaje(id="p1", nombre="Elena", rol="Protagonista")
            win.vista_personajes.grafo.agregar_personaje(id="p2", nombre="Mateo", rol="Aliado")
            win.vista_personajes.grafo.agregar_relacion("p1", "p2", "Alianza", capitulo=1)
            win.vista_personajes.refrescar_grafo()

            _verificar_widget_sin_pergamino(win, "02_manuscrito", out_dir, excluir)
            win.top_bar._cambiar_modo("personajes")
            _verificar_widget_sin_pergamino(win, "03_personajes_mapa", out_dir, excluir)
            win.vista_personajes._cambiar_subvista(1)
            _verificar_widget_sin_pergamino(win, "04_personajes_timeline", out_dir, excluir)
            win.top_bar._cambiar_modo("manuscrito")

            # 3. Menús desplegados
            for idx_m, m in enumerate((
                win.top_bar.menu_archivo,
                win.top_bar.menu_editar,
                win.top_bar.menu_ver,
                win.top_bar.menu_insertar,
                win.top_bar.menu_formato,
                win.top_bar.menu_herramientas,
                win.top_bar.menu_ayuda,
            )):
                m.ensurePolished()
                m.adjustSize()
                m.popup(win.mapToGlobal(win.top_bar.pos()))
                _verificar_widget_sin_pergamino(m, f"menu_{idx_m}", out_dir, excluir)
                m.close()

            # 4. Todos los diálogos (sin pasar tema explícito)
            pref = PreferencesDialog(ruta_proyecto=str(db), atajos_info=win._atajos_info, parent=win)
            qtbot.addWidget(pref)
            for tab_i in range(4):
                pref._seleccionar_seccion(tab_i)
                _verificar_widget_sin_pergamino(pref, f"05_pref_tab_{tab_i}", out_dir, excluir)
            pref.close()

            for nombre_d, dlg in [
                ("06_exportar", ExportDialog("Recorrido", win.sidebar_izq.obtener_todos_los_capitulos(), parent=win)),
                ("07_ocr", OCRDialog(parent=win)),
                ("08_pagina", PageSetupDialog(win.editor_canvas.config_pagina, parent=win)),
                ("09_propiedades", ProjectPropertiesDialog({"titulo": "Recorrido", "genero": "Novela", "meta_palabras": 60000}, parent=win)),
                ("10_respaldo", BackupDialog(str(db), parent=win)),
                ("11_personaje", _PersonajeDialog(parent=win.vista_personajes)),
                ("12_relacion", _RelacionDialog(win.vista_personajes.grafo.obtener_todos_los_personajes(), parent=win.vista_personajes)),
            ]:
                qtbot.addWidget(dlg)
                _verificar_widget_sin_pergamino(dlg, nombre_d, out_dir, excluir)
                dlg.close()

            # 5. R6-08: Cambio en caliente desde Preferencias actualiza ventana y diálogo abierto
            dlg_abierto = ProjectPropertiesDialog({"titulo": "Test", "genero": "Novela", "meta_palabras": 60000}, parent=win)
            qtbot.addWidget(dlg_abierto)
            dlg_abierto.show()
            otro = "tinta" if tema_id == "rosa" else "rosa"
            if otro in TEMAS:
                pref2 = PreferencesDialog(ruta_proyecto=str(db), parent=win)
                qtbot.addWidget(pref2)
                pref2._seleccionar_tema_tarjeta(otro)
                pref2._aplicar()
                QApplication.processEvents()
                assert win.tema == otro
                assert otro in dlg_abierto.styleSheet() or TEMAS[otro]["bg"].lower() in dlg_abierto.styleSheet().lower()
                pref2.close()
            dlg_abierto.close()
            win.close()
    finally:
        for tid in list(TEMAS_USUARIO):
            TEMAS.pop(tid, None)
            TEMAS_USUARIO.discard(tid)
        tm.establecer_tema(tema_prev if tema_prev in TEMAS else "pergamino")
        tm.establecer_papel(papel_prev)
        obtener_settings().setValue("papel", papel_prev)
