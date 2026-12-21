"""Tests de Ronda 13 Bloque A (R13-02..R13-06): menú fuente, persistencia sin congelar, versión, About y barra 1280px."""

from __future__ import annotations

from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QApplication

from src.core.theme_manager import fuente_interfaz
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import guardar_proyecto_bd
from src.ui.dialogs.about_dialog import COMPONENTES_TERCEROS, obtener_version_app
from src.ui.main_window import MainWindow
from src.ui.widgets.editor_canvas import EditorCanvas


def test_r13_02_formato_tiene_fuente_del_libro_y_combo_no_la_pierde(qtbot, tmp_path):
    ruta = tmp_path / "r13_02.tinta"
    crear_nuevo_proyecto(ruta, "R13 02")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    assert win.top_bar.combo_fuente.findText("Fuente del libro…") == -1
    acciones = [a.text() for a in win.top_bar.menu_formato.actions() if not a.isSeparator()]
    assert "Fuente del libro…" in acciones
    win.close()


def test_r13_03_guardar_y_reabrir_no_congela_fuente_del_libro(qtbot, tmp_path):
    ruta = tmp_path / "r13_03.tinta"
    crear_nuevo_proyecto(ruta, "R13 03")
    guardar_proyecto_bd(
        str(ruta),
        [
            {
                "id": "c1",
                "tipo": "capitulo",
                "titulo": "Primero",
                "contenido": "<p>Texto inicial de prueba.</p>",
                "notas": "",
                "palabras": 4,
                "orden": 0,
            },
            {
                "id": "c2",
                "tipo": "capitulo",
                "titulo": "Segundo",
                "contenido": "<p>Segundo capítulo sin fuente fija.</p>",
                "notas": "",
                "palabras": 5,
                "orden": 1,
            },
        ],
    )

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    otra_fuente = fuente_interfaz()
    win._fuente_defecto = otra_fuente
    win._aplicar_tipografia_proyecto(otra_fuente, 13, 1.5)
    assert win._guardar_en_bd(interactivo=False) is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    win2.show()
    QApplication.processEvents()

    for cap in win2.sidebar_izq.capitulos_modelo():
        doc = win2.editor_canvas._documentos_cache.get(cap.id)
        if doc is None:
            doc = QTextDocument()
            doc.setHtml(cap.contenido)
        assert EditorCanvas.doc_tiene_fuentes_fijas(doc, "OtraInexistente") is False
    win2.close()


def test_r13_04_y_05_version_y_acerca_de_sin_pytesseract():
    assert obtener_version_app() == "1.0.0"
    nombres = [c["nombre"] for c in COMPONENTES_TERCEROS]
    assert not any("pytesseract" in n.lower() for n in nombres)


def test_r13_06_barra_estado_1280px_no_tapa_aviso_gramatica(qtbot, tmp_path):
    ruta = tmp_path / "r13_06.tinta"
    crear_nuevo_proyecto(ruta, "R13 06")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 720)
    win.show()
    QApplication.processEvents()

    win.barra_estado.mostrar_aviso_gramatica(es_atribucion=True, total_avisos=2)
    QApplication.processEvents()
    assert not win.barra_estado.lbl_lt_atribucion.isHidden()
    assert "LanguageTool" in win.barra_estado.lbl_lt_atribucion.text()
    win.close()
