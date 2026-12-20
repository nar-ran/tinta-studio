import json
from pathlib import Path
import zipfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QTextCursor

from src.core.backup_service import crear_respaldo, restaurar_respaldo
from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.export_dialog import ExportDialog
from src.ui.dialogs.project_properties_dialog import ProjectPropertiesDialog
from src.ui.main_window import MainWindow


def test_r2_36_atajos_mayusculas_comillas_e_interlineado(qtbot, tmp_path):
    db = tmp_path / "atajos.tinta"
    crear_nuevo_proyecto(db, "Atajos")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    editor = win.editor_canvas.editor_texto
    editor.setPlainText("hola mundo")

    cur = editor.textCursor()
    cur.setPosition(0)
    cur.setPosition(4, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(cur)
    win.editor_canvas.alternar_mayusculas_seleccion()
    assert editor.toPlainText().startswith("Hola")
    cur.setPosition(0)
    cur.setPosition(4, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(cur)
    win.editor_canvas.alternar_mayusculas_seleccion()
    assert editor.toPlainText().startswith("HOLA")

    cur.setPosition(len(editor.toPlainText()))
    editor.setTextCursor(cur)
    win.editor_canvas.insertar_comillas_latinas()
    editor.insertPlainText("cita")
    win.editor_canvas.insertar_comillas_latinas()
    assert "«cita»" in editor.toPlainText()

    win.top_bar.combo_interlineado.setCurrentText("2.0")
    assert win.editor_canvas.interlineado_defecto == 2.0
    win.close()


def test_r2_37_propiedades_proyecto_y_rango_genero(qtbot, tmp_path):
    db = tmp_path / "props.tinta"
    crear_nuevo_proyecto(db, "Obra Original", genero="Novela")

    dlg = ProjectPropertiesDialog({
        "titulo": "Obra Original",
        "autor": "Anónimo",
        "genero": "Novela",
        "meta": 60000,
    })
    qtbot.addWidget(dlg)
    dlg.input_titulo.setText("Cuento Nuevo")
    dlg.input_autor.setText("Elena")
    dlg.combo_genero.setCurrentText("Cuento")
    assert dlg.spin_meta.value() == 5000
    datos = dlg.obtener_datos()
    dlg.close()

    from src.database.repository import actualizar_metadatos_proyecto_bd
    actualizar_metadatos_proyecto_bd(db, datos["titulo"], datos["autor"], datos["genero"], datos["meta"])

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert "Cuento Nuevo" in win.windowTitle()
    assert win.sidebar_der.lbl_meta_titulo.text() == "META · CUENTO"
    assert "Por debajo del rango" in win.sidebar_der.lbl_rango_genero.text()
    win.close()


def test_r2_38_respaldo_enriquecido_y_restauracion(qtbot, tmp_path):
    db = tmp_path / "ocr_bak.tinta"
    crear_nuevo_proyecto(db, "Respaldo Rico")

    img_ocr = tmp_path / "pagina_cuaderno.png"
    img = QImage(100, 80, QImage.Format.Format_RGB888)
    img.fill(Qt.GlobalColor.white)
    assert img.save(str(img_ocr), "PNG")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win._insertar_texto_ocr("Texto OCR.", "cursor", ruta_imagen_ocr=str(img_ocr))
    assert win.guardar_proyecto() is True
    win.close()

    carpeta_bak = tmp_path / "Backups"
    info = crear_respaldo(db, carpeta_bak)
    with zipfile.ZipFile(info["ruta_zip"], "r") as zf:
        nombres = zf.namelist()
        assert "metadata.json" in nombres
        assert any(n.startswith("imagenes_ocr/") for n in nombres)
        meta = json.loads(zf.read("metadata.json").decode("utf-8"))
        assert meta["titulo"] == "Respaldo Rico"

    restaurado = tmp_path / "restaurado.tinta"
    res = restaurar_respaldo(info["ruta_zip"], restaurado)
    assert res.exists()


def test_r2_39_y_43_estado_capitulo_y_presets_exportar(qtbot, tmp_path):
    db = tmp_path / "estados.tinta"
    crear_nuevo_proyecto(db, "Estados")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.sidebar_izq.agregar_nuevo_capitulo()
    win.sidebar_izq._cambiar_estado_fila(0, "final")
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    caps = win2.sidebar_izq.obtener_todos_los_capitulos()
    assert caps[0]["estado"] == "final"
    assert caps[1]["estado"] == "borrador"

    exp = ExportDialog("Estados", caps, parent=win2)
    qtbot.addWidget(exp)
    assert exp.combo_tipografia.currentData() == "Times New Roman"
    assert exp.combo_interlineado.currentData() == 2.0
    assert exp.combo_margenes.currentData() == 2.54
    assert exp.combo_sangria.currentData() == 1.27

    exp.chk_solo_final.setChecked(True)
    assert len(exp.obtener_capitulos_seleccionados()) == 1
    exp.close()
    win2.close()


def test_r2_40_y_41_categorias_grafo_y_ritmo_sobrecargado(qtbot, tmp_path):
    db = tmp_path / "grafo_cat.tinta"
    crear_nuevo_proyecto(db, "Mundo y Ritmo")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.vista_personajes.grafo.agregar_personaje(id="pj1", nombre="Ana", categoria="Personaje")
    win.vista_personajes.grafo.agregar_personaje(id="lug1", nombre="Bosque", categoria="Lugar")
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    idx_lugar = win2.vista_personajes.combo_filtro_categoria.findData("Lugar")
    win2.vista_personajes.combo_filtro_categoria.setCurrentIndex(idx_lugar)
    assert win2.vista_personajes._items_nodos["lug1"].isVisible() is True
    assert win2.vista_personajes._items_nodos["pj1"].isVisible() is False

    par_largo = " ".join(["palabra"] * 130) + "."
    win2.editor_canvas.editor_texto.setPlainText(par_largo)
    win2._actualizar_analisis_inspector()
    assert len(win2.sidebar_der.grafico_ritmo._longitudes) == 1
    assert win2.sidebar_der.layout_parrafos_sobrecargados.count() == 1
    win2.close()


def test_r2_42_44_45_licencia_gramatica_y_tema_defecto(qtbot, tmp_path):
    lic = Path(__file__).resolve().parent.parent / "LICENSE"
    assert lic.exists()
    assert "MIT License" in lic.read_text(encoding="utf-8")
    assert ThemeManager.instancia().tema_actual() == "pergamino"

    db = tmp_path / "menu_gram.tinta"
    crear_nuevo_proyecto(db, "Gramática")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    acciones_herr = [a.text() for a in win.top_bar.menu_herramientas.actions()]
    assert any("Revisar gramática" in t for t in acciones_herr)
    assert win.top_bar.act_gramatica.isVisible() is False
    win.close()
