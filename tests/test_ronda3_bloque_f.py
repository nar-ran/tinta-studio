"""Pruebas de regresión Ronda 3 Bloque F (R3-24..R3-25): repeticiones y pegado sin color #000000."""

import shutil
import sqlite3
from pathlib import Path

from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import QPalette, QTextDocument

from src.core.literary_analysis import detectar_repeticiones_cercanas
from src.core.theme_manager import obtener_paleta
from src.ui.widgets.editor_canvas import EditorCanvas


def test_r3_24_repeticiones_excluyen_nombres_propios_en_todas_sus_apariciones(tmp_path):
    texto = (
        "—Jimin, ven aquí —dijo en voz baja.\n"
        "Jimin dudó un instante. Yoongi esperaba junto a la puerta.\n"
        "Jimin miró a Yoongi antes de hablar.\n"
        "—Jimin siempre llega tarde.\n"
        "Yoongi sonrió; Jimin también sonrió."
    )
    reps = detectar_repeticiones_cercanas(texto, top_n=10)
    palabras = {r["palabra"] for r in reps}
    assert "jimin" not in palabras
    assert "yoongi" not in palabras

    # Si existe el libro del usuario, probar sobre una copia del prólogo sin modificar el original
    libro_usuario = Path(__file__).resolve().parent.parent.parent / "No te gusto - YoonMin (Extras).tinta"
    if libro_usuario.exists():
        copia = tmp_path / "copia_prologo.tinta"
        shutil.copy2(libro_usuario, copia)
        conn = sqlite3.connect(copia)
        try:
            row = conn.execute(
                "SELECT contenido FROM capitulos WHERE borrado = 0 ORDER BY orden LIMIT 1"
            ).fetchone()
            nodos = [r[0] for r in conn.execute("SELECT nombre FROM personajes").fetchall()]
        finally:
            conn.close()
        assert row is not None
        doc = QTextDocument()
        doc.setHtml(row[0] or "")
        reps_libro = detectar_repeticiones_cercanas(
            doc.toPlainText(), top_n=10, nombres_personajes=set(nodos)
        )
        pals_libro = {r["palabra"] for r in reps_libro}
        assert "jimin" not in pals_libro
        assert "yoongi" not in pals_libro


def test_r3_25_texto_pegado_hereda_color_ink_y_no_fija_negro(qtbot):
    canvas = EditorCanvas(tema="pergamino")
    qtbot.addWidget(canvas)
    canvas.show()
    ed = canvas.editor_texto

    mime = QMimeData()
    mime.setHtml('<p><span style="color:#000000; background-color:#ffff00;">Texto pegado</span></p>')
    ed.insertFromMimeData(mime)

    blk = ed.document().begin()
    it = blk.begin()
    assert not it.atEnd()
    cf = it.fragment().charFormat()
    # No debe fijar #000000 ni color de fondo; hereda el ink del documento
    assert cf.foreground().style() == Qt.BrushStyle.NoBrush
    assert cf.background().style() == Qt.BrushStyle.NoBrush
    ink = obtener_paleta("pergamino")["ink"].lower()
    assert ed.palette().color(QPalette.ColorRole.Text).name().lower() == ink
    canvas.close()
