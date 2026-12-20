from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFrame

from src.core.history_manager import obtener_info_archivo_tinta
from src.core.theme_manager import ThemeManager, obtener_paleta
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.ocr_dialog import OCRDialog
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _PersonajeDialog


def test_r2_11_y_12_tema_en_caliente_inspector_grafo_y_topbar(qtbot, tmp_path):
    db = tmp_path / "temas.tinta"
    crear_nuevo_proyecto(db, "Temas en Vivo")
    tm = ThemeManager.instancia()
    tm.establecer_tema("tinta")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert win.sidebar_der.lbl_meta_titulo.objectName() == "inspector_subtitulo"

    tm.establecer_tema("contraste")
    pal_c = obtener_paleta("contraste")
    assert win.vista_personajes.paleta["bg"] == pal_c["bg"]
    assert win.vista_personajes.scene.backgroundBrush().color().name().lower() == pal_c["bg"].lower()
    assert not win.top_bar.btn_bold.icon().isNull()

    tm.establecer_tema("pergamino")
    win.close()


def test_r2_13_zoom_ajustar_al_ancho_y_persistencia(qtbot, tmp_path):
    db = tmp_path / "zoom.tinta"
    crear_nuevo_proyecto(db, "Zoom 1280x800")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.barra_estado.btn_zoom_ajustar.click()
    ancho_visual = win.editor_canvas.hoja_papel.width() * (win.editor_canvas.zoom_porcentaje() / 100.0)
    assert ancho_visual <= win.editor_canvas.scroll_area.viewport().width()

    win.barra_estado.btn_zoom_menos.click()
    zoom_guardado = win.editor_canvas.zoom_porcentaje()
    assert f"{zoom_guardado} %" == win.barra_estado.lbl_zoom.text()
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.editor_canvas.zoom_porcentaje() == zoom_guardado
    win2.close()


def test_r2_14_buscador_no_recorta_etiquetas(qtbot, tmp_path):
    db = tmp_path / "buscador_ui.tinta"
    crear_nuevo_proyecto(db, "Buscador UI")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.abrir_busqueda(False)
    so = win.editor_canvas.search_overlay
    so.ensurePolished()
    for chk in (so.chk_mayusculas, so.chk_palabras_completas, so.chk_todo_manuscrito):
        assert chk.sizeHint().width() <= so.width() - 30
    win.close()


def test_r2_16_y_17_encabezado_y_etiquetas_grafo(qtbot, tmp_path):
    db = tmp_path / "etiquetas.tinta"
    crear_nuevo_proyecto(db, "Prólogo y Capítulos")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.sidebar_izq.modelo.capitulo_en(0).tipo = "prologo"
    win.sidebar_izq.modelo.capitulo_en(0).titulo = "Prólogo"
    win.sidebar_izq.modelo.notificar_cambio(0)
    win.sidebar_izq.seleccionar_fila(0)
    win._cargar_capitulo_inmediato(win.sidebar_izq.obtener_capitulo_actual())
    assert win.editor_canvas.lbl_titulo_capitulo.text() == "PRÓLOGO"

    win.sidebar_izq.agregar_nuevo_capitulo()
    win.sidebar_izq.modelo.capitulo_en(1).titulo = ""
    win._cargar_capitulo_inmediato(win.sidebar_izq.obtener_capitulo_actual())
    assert win.editor_canvas.lbl_titulo_capitulo.text() == "CAPÍTULO I"

    win.vista_personajes.actualizar_capitulos_info(win.sidebar_izq.obtener_todos_los_capitulos())
    win.vista_personajes.slider_capitulo.setValue(1)
    assert win.vista_personajes.lbl_cap_activo.text() == "Prólogo"

    dlg = _PersonajeDialog(
        max_cap=2,
        capitulos_info=win.sidebar_izq.obtener_todos_los_capitulos(),
        parent=win,
    )
    assert dlg.combo_aparicion.count() >= 12
    assert dlg.combo_aparicion.itemText(0) == "Prólogo"
    dlg.close()
    win.close()


def test_r2_18_y_19_dialogos_ocr_y_preferencias(qtbot, tmp_path):
    img_path = tmp_path / "cuaderno.png"
    img = QImage(160, 120, QImage.Format.Format_RGB888)
    img.fill(Qt.GlobalColor.white)
    assert img.save(str(img_path), "PNG")

    ocr = OCRDialog()
    qtbot.addWidget(ocr)
    ocr._establecer_imagen(str(img_path))
    ocr.slider_umbral.setValue(100)
    assert ocr.lbl_umbral_val.text() == "100"
    assert ocr.lbl_preview.pixmap() is not None
    ocr.close()

    prefs = PreferencesDialog(atajos_info=[("Guardar", "Ctrl+S")], tab_inicial=3)
    qtbot.addWidget(prefs)
    assert len(prefs._tarjetas_tema) == 4
    assert len(prefs._botones_papel) >= 3
    filas_atajo = [
        f for f in prefs.findChildren(QFrame) if f.objectName() == "pref_atajo_fila"
    ]
    assert len(filas_atajo) == 1
    assert prefs.grid_atajos.count() == 1
    prefs.close()


def test_r2_20_a_22_undo_redo_y_acciones_ver(qtbot, tmp_path):
    db = tmp_path / "undo.tinta"
    crear_nuevo_proyecto(db, "Undo y Menús")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert win.top_bar.btn_undo.isEnabled() is False
    assert win.top_bar.btn_redo.isEnabled() is False

    win.editor_canvas.editor_texto.insertPlainText("Primera línea")
    assert win.top_bar.btn_undo.isEnabled() is True
    assert win.top_bar.act_deshacer.isEnabled() is True

    win.top_bar.act_zen.trigger()
    assert win.es_modo_zen is True
    assert win.top_bar.act_zen.isChecked() is True
    win.top_bar.act_zen.trigger()
    assert win.es_modo_zen is False
    win.close()


def test_r2_23_24_28_conteo_genero_y_capitulo_vacio(qtbot, tmp_path):
    db = tmp_path / "cuento.tinta"
    crear_nuevo_proyecto(db, "Mi Cuento", genero="Cuento")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert win.editor_canvas.editor_texto.toPlainText() == ""
    assert win.sidebar_der.lbl_meta_titulo.text() == "META · CUENTO"

    win.editor_canvas.editor_texto.setPlainText("Uno dos tres cuatro cinco.")
    assert win.guardar_proyecto() is True
    total_ui = win.sidebar_izq.obtener_total_palabras()
    win.close()

    info = obtener_info_archivo_tinta(db)
    assert info["palabras"] == total_ui == 5
