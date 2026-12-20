import sqlite3

from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtGui import QImage, QTextBlockFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import QMessageBox

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_r2_01_insertar_imagen_y_persistencia_tras_reabrir(qtbot, tmp_path):
    db = tmp_path / "imagenes.tinta"
    crear_nuevo_proyecto(db, "Novela con Imagen")

    img_path = tmp_path / "ilustracion.png"
    img = QImage(320, 180, QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.darkBlue)
    assert img.save(str(img_path), "PNG")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    rec_id = win.editor_canvas.insertar_imagen_desde_ruta(str(img_path))
    assert rec_id is not None
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    doc = win2.editor_canvas.editor_texto.document()
    recurso = doc.resource(
        QTextDocument.ResourceType.ImageResource,
        QUrl(f"tinta://recurso/{rec_id}"),
    )
    assert recurso is not None
    assert not recurso.isNull()
    win2.close()


def test_r2_02_duplicar_capitulo_incluye_ediciones_sin_guardar(qtbot, tmp_path):
    db = tmp_path / "duplicar.tinta"
    crear_nuevo_proyecto(db, "Duplicar Vivo")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.setPlainText("Texto recién escrito sin guardar")
    win.sidebar_izq.duplicar_capitulo_seleccionado()

    assert win.sidebar_izq.lista_capitulos.count() == 2
    win.sidebar_izq._seleccionar_fila(1)
    assert "Texto recién escrito sin guardar" in win.editor_canvas.editor_texto.toPlainText()
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.sidebar_izq.lista_capitulos.count() == 2
    win2.sidebar_izq._seleccionar_fila(1)
    assert "Texto recién escrito sin guardar" in win2.editor_canvas.editor_texto.toPlainText()
    win2.close()


def test_r2_03_papelera_persiste_restaura_y_vacia(qtbot, tmp_path, monkeypatch):
    db = tmp_path / "papelera.tinta"
    crear_nuevo_proyecto(db, "Papelera Persistente")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.sidebar_izq.agregar_nuevo_capitulo()
    assert win.sidebar_izq.lista_capitulos.count() == 2

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    win.sidebar_izq._seleccionar_fila(1)
    win.sidebar_izq.eliminar_capitulo_seleccionado()
    assert win.sidebar_izq.lista_capitulos.count() == 1
    assert len(win.sidebar_izq._papelera) == 1
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.sidebar_izq.lista_capitulos.count() == 1
    assert len(win2.sidebar_izq._papelera) == 1

    from src.ui.dialogs.papelera_dialog import PapeleraDialog

    def _mock_papelera_exec(dlg_self):
        dlg_self.lista.setCurrentRow(0)
        dlg_self._restaurar_actual()
        return PapeleraDialog.DialogCode.Accepted

    monkeypatch.setattr(PapeleraDialog, "exec", _mock_papelera_exec)
    win2.sidebar_izq.abrir_papelera()
    assert win2.sidebar_izq.lista_capitulos.count() == 2
    assert len(win2.sidebar_izq._papelera) == 0

    win2.sidebar_izq._seleccionar_fila(1)
    win2.sidebar_izq.eliminar_capitulo_seleccionado()
    assert len(win2.sidebar_izq._papelera) == 1
    win2.sidebar_izq.vaciar_papelera()
    assert len(win2.sidebar_izq._papelera) == 0
    assert win2.guardar_proyecto() is True
    win2.close()

    win3 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win3)
    assert win3.sidebar_izq.lista_capitulos.count() == 1
    assert len(win3.sidebar_izq._papelera) == 0
    win3.close()


def test_r2_04_guardado_atomico_hace_rollback_si_falla_a_mitad(qtbot, tmp_path, monkeypatch):
    db = tmp_path / "atomico.tinta"
    crear_nuevo_proyecto(db, "Atomicidad")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.setPlainText("Texto inicial guardado")
    assert win.guardar_proyecto() is True

    win.editor_canvas.editor_texto.setPlainText("Texto que no debe quedar a medias")

    def _fallar(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("src.database.repository._guardar_grafo_en_conn", _fallar)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: QMessageBox.StandardButton.Ok)
    assert win.guardar_proyecto() is False
    win._cambios_pendientes = False
    win.close()

    with sqlite3.connect(db) as conn:
        row = conn.execute("SELECT contenido FROM documento LIMIT 1").fetchone()
    assert row is not None
    assert "Texto inicial guardado" in row[0]
    assert "no debe quedar a medias" not in row[0]


def test_r2_05_interlineado_proyecto_aplicado_a_todos_los_capitulos_al_abrir(qtbot, tmp_path):
    db = tmp_path / "interlineado.tinta"
    crear_nuevo_proyecto(db, "Interlineado Global")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.setPlainText("Párrafo uno\nPárrafo dos")
    win.sidebar_izq.agregar_nuevo_capitulo()
    win.sidebar_izq._seleccionar_fila(1)
    win.editor_canvas.editor_texto.setPlainText("Otro párrafo en capítulo dos")
    win.top_bar.combo_interlineado.setCurrentText("2.0")
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    for row in (0, 1):
        win2.sidebar_izq._seleccionar_fila(row)
        doc = win2.editor_canvas.editor_texto.document()
        blk = doc.begin()
        while blk.isValid():
            fmt = blk.blockFormat()
            assert fmt.lineHeightType() == QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
            assert int(round(fmt.lineHeight())) == 200
            blk = blk.next()
    win2.close()


def test_r2_06_busqueda_todo_manuscrito_ignora_html_y_salta_de_capitulo(qtbot, tmp_path):
    db = tmp_path / "busqueda.tinta"
    crear_nuevo_proyecto(db, "Búsqueda Global")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.setPlainText("En el primer capítulo no está.")
    win.sidebar_izq.agregar_nuevo_capitulo()
    win.sidebar_izq._seleccionar_fila(1)
    qtbot.wait(200)
    win.editor_canvas.editor_texto.setPlainText("Aquí brilla un farol antiguo.")
    win.sidebar_izq._seleccionar_fila(0)
    qtbot.wait(200)
    assert win.guardar_proyecto() is True

    win.editor_canvas.abrir_busqueda(con_reemplazo=False)
    so = win.editor_canvas.search_overlay
    so.chk_todo_manuscrito.setChecked(True)
    so.input_buscar.setText("Georgia")
    assert so.lbl_contador.text().startswith("0 de 0")

    so.input_buscar.setText("farol")
    so.btn_siguiente.click()
    qtbot.wait(200)
    so.input_buscar.textChanged.emit("farol")
    assert win.sidebar_izq._fila_actual() == 1
    assert "Cap. II" in so.lbl_contador.text()
    win.close()


def test_r2_07_pegado_limpio_y_limpiar_formato_seleccion(qtbot, tmp_path):
    db = tmp_path / "pegado.tinta"
    crear_nuevo_proyecto(db, "Pegado Limpio")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    mime = QMimeData()
    mime.setHtml('<p style="font-family:Arial;font-size:28pt;color:red">Hola <b>mundo</b></p>')
    win.editor_canvas.editor_texto.insertFromMimeData(mime)

    fuente_esp = win.editor_canvas.fuente_defecto
    cursor = win.editor_canvas.editor_texto.textCursor()
    cursor.setPosition(1)
    fmt_hola = cursor.charFormat()
    assert fmt_hola.font().family() == fuente_esp
    assert fmt_hola.font().pointSize() == 13

    cursor.setPosition(6)
    fmt_mundo = cursor.charFormat()
    assert fmt_mundo.fontWeight() >= 700
    assert fmt_mundo.font().family() == fuente_esp

    cursor.setPosition(5)
    cursor.setPosition(10, QTextCursor.MoveMode.KeepAnchor)
    win.editor_canvas.editor_texto.setTextCursor(cursor)
    win.editor_canvas.limpiar_formato_seleccion()
    cursor_check = win.editor_canvas.editor_texto.textCursor()
    cursor_check.setPosition(7)
    assert cursor_check.charFormat().fontWeight() < 700
    win.close()


def test_r2_08_y_r2_09_fuente_y_tamano_seleccion_no_alteran_defecto_y_sincronizan(qtbot, tmp_path):
    db = tmp_path / "fuente_sel.tinta"
    crear_nuevo_proyecto(db, "Tipografía Local")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.setPlainText("Palabra normal")
    cursor = win.editor_canvas.editor_texto.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.Start)
    cursor.movePosition(QTextCursor.MoveOperation.NextWord, QTextCursor.MoveMode.KeepAnchor)
    win.editor_canvas.editor_texto.setTextCursor(cursor)

    win.top_bar.combo_fuente.setCurrentText("Times New Roman")
    win.top_bar.combo_tamano.setCurrentText("28 pt")
    assert win.guardar_proyecto() is True
    fuente_esp = win.editor_canvas.fuente_defecto
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.editor_canvas.fuente_defecto == fuente_esp
    assert win2.editor_canvas.tamano_defecto == 13

    cursor2 = win2.editor_canvas.editor_texto.textCursor()
    cursor2.setPosition(2)
    win2.editor_canvas.editor_texto.setTextCursor(cursor2)
    assert win2.top_bar.combo_tamano.currentText() == "28 pt"
    win2.close()


def test_r2_10_imagen_ancha_se_ajusta_al_ancho_util_y_centra(qtbot, tmp_path):
    db = tmp_path / "img_ancha.tinta"
    crear_nuevo_proyecto(db, "Imagen Ancha")

    img_path = tmp_path / "panoramica.png"
    img = QImage(2400, 1200, QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.darkGreen)
    assert img.save(str(img_path), "PNG")

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.editor_canvas.insertar_imagen_desde_ruta(str(img_path))

    cursor = win.editor_canvas.editor_texto.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.PreviousCharacter)
    img_fmt = cursor.charFormat().toImageFormat()
    assert img_fmt.isValid()
    assert img_fmt.width() <= win.editor_canvas.editor_texto.ancho_util_px()
    assert cursor.blockFormat().alignment() == Qt.AlignmentFlag.AlignHCenter
    win.close()
