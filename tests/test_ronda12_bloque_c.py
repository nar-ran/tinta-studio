"""Tests de Ronda 12 Bloque C (R12-12..R12-16): sistema unificado de fuentes."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from PySide6.QtCore import QMimeData
from PySide6.QtGui import QFontInfo, QTextDocument, QTextFormat
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

from src.core.export_docx import exportar_a_docx
from src.core.theme_manager import fuente_interfaz
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import guardar_proyecto_bd
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.editor_canvas import EditorCanvas


def test_r12_12_cero_georgia_en_src():
    raiz_src = Path(__file__).resolve().parent.parent / "src"
    hallazgos = []
    for p in raiz_src.rglob("*.py"):
        txt = p.read_text(encoding="utf-8", errors="replace")
        if "Georgia" in txt:
            hallazgos.append(str(p.relative_to(raiz_src)))
    assert hallazgos == [], f"Aún queda 'Georgia' en: {hallazgos}"


def test_r12_13_cambiar_fuente_libro_limpia_fijas_titulo_y_docx(qtbot, tmp_path, monkeypatch):
    ruta = tmp_path / "fuentes_r12.tinta"
    crear_nuevo_proyecto(ruta, "Fuentes R12")
    guardar_proyecto_bd(
        str(ruta),
        [
            {
                "id": "c1",
                "tipo": "capitulo",
                "titulo": "Primero",
                "contenido": '<p><span style="font-family: Arial;">Texto con fuente fija.</span></p>',
                "notas": "",
                "palabras": 4,
                "orden": 0,
            },
            {
                "id": "c2",
                "tipo": "capitulo",
                "titulo": "Segundo",
                "contenido": '<p><span style="font-family: Courier New;">Otro capítulo fijo.</span></p>',
                "notas": "",
                "palabras": 3,
                "orden": 1,
            },
        ],
    )

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    # Simular "Aplicar a todo el libro" sin bloquear con QMessageBox.exec
    class _FakeBox:
        def __init__(self, *_a, **_kw):
            self._btn_ok = object()
            self._clicked = self._btn_ok

        def setWindowTitle(self, *_a):
            pass

        def setText(self, *_a):
            pass

        def addButton(self, txt, role):
            if "Aplicar" in txt or "Todo" in txt:
                return self._btn_ok
            return object()

        def setDefaultButton(self, *_a):
            pass

        def exec(self):
            return 0

        def clickedButton(self):
            return self._btn_ok

    monkeypatch.setattr(QMessageBox, "__new__", lambda cls, *a, **kw: _FakeBox())
    win._fuente_defecto = "DejaVu Sans"
    win._limpiar_fuentes_fijas_libro("DejaVu Sans", preguntar=True)
    win._aplicar_tipografia_proyecto("DejaVu Sans", 13, 1.5)

    for cap in win.sidebar_izq.capitulos_modelo():
        doc = win.editor_canvas._documentos_cache.get(cap.id)
        if doc is None:
            doc = QTextDocument()
            doc.setHtml(cap.contenido)
        assert EditorCanvas.doc_tiene_fuentes_fijas(doc, "DejaVu Sans") is False

    assert win.editor_canvas.lbl_titulo_capitulo.font().family() == "DejaVu Sans"

    out_docx = tmp_path / "export_dejavu.docx"
    caps_exp = win.sidebar_izq.obtener_todos_los_capitulos()
    exportar_a_docx(
        ruta_salida=out_docx,
        titulo_obra="Fuentes R12",
        seudonimo="",
        capitulos=caps_exp,
        incluir_portada=False,
        tipografia="DejaVu Sans",
    )
    doc_w = Document(str(out_docx))
    assert doc_w.styles["Normal"].font.name == "DejaVu Sans"
    assert doc_w.styles["Heading 1"].font.name == "DejaVu Sans"
    win.close()


def test_r12_14_pegar_html_no_congela_familia_de_fuente(qtbot, tmp_path):
    ruta = tmp_path / "pegar_r12.tinta"
    crear_nuevo_proyecto(ruta, "Pegar R12")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    mime = QMimeData()
    mime.setHtml('<p><span style="font-family: Arial; font-weight: bold;">Texto pegado</span></p>')
    win.editor_canvas.editor_texto.insertFromMimeData(mime)

    doc = win.editor_canvas.editor_texto.document()
    blk = doc.begin()
    it = blk.begin()
    frag = it.fragment()
    assert frag.isValid()
    cf = frag.charFormat()
    assert not cf.hasProperty(QTextFormat.Property.FontFamilies)
    assert not cf.hasProperty(QTextFormat.Property.FontFamily)
    win.close()


def test_r12_12_widgets_interfaz_usan_fuente_del_sistema(qtbot, tmp_path):
    f_ui = QFontInfo(QApplication.font()).family() or fuente_interfaz()
    ruta = tmp_path / "ui_font_r12.tinta"
    crear_nuevo_proyecto(ruta, "UI Font")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    # Etiquetas de interfaz (excluyendo título de capítulo y editor)
    lbls_der = [lbl for lbl in win.sidebar_der.findChildren(QLabel) if lbl.text().strip()]
    assert lbls_der
    assert all(QFontInfo(lbl.font()).family() == f_ui for lbl in lbls_der[:10])

    prefs = PreferencesDialog(ruta_proyecto=str(ruta), parent=win)
    qtbot.addWidget(prefs)
    lbls = [lbl for lbl in prefs.findChildren(QLabel) if lbl.text().strip()]
    assert lbls
    assert all(QFontInfo(lbl.font()).family() == f_ui for lbl in lbls[:10])
    prefs.close()
    win.close()
