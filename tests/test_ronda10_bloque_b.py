"""Tests de regresión Ronda 10 · Bloque B (R10-03 a R10-06)."""

from __future__ import annotations

from docx import Document
from PySide6.QtGui import QFont, QFontInfo

from src.core.export_docx import exportar_a_docx
from src.ui.widgets.character_graph_view import _RelacionDialog
from src.ui.widgets.editor_canvas import EditorCanvas


def test_r10_03_y_06_fuente_resuelta_y_contenedor_con_padre(qtbot):
    canvas = EditorCanvas()
    qtbot.addWidget(canvas)

    # R10-06: _ContenedorLienzo embebido vía QGraphicsProxyWidget (Qt exige parent=None en addWidget)
    proxy = canvas._contenedor_scroll.graphicsProxyWidget()
    assert proxy is not None
    assert proxy.scene() is canvas._scene_lienzo

    # R10-03: documento de exportación usa la misma fuente resuelta que pantalla
    canvas.aplicar_tipografia_defecto("FuenteInexistenteXYZ_123", 13, 1.5)
    doc_scr = canvas.editor_texto.document()
    doc_exp, _, _ = canvas._asegurar_doc_exportacion()
    assert QFontInfo(doc_exp.defaultFont()).family() == QFontInfo(doc_scr.defaultFont()).family()
    assert isinstance(doc_exp.defaultFont(), QFont)


def test_r10_04_combo_surge_en_capitulo_activo_etiqueta_y_cursor(qtbot):
    pjs = [
        {"id": "p1", "nombre": "Ana", "rol": "Protagonista", "categoria": "Personaje"},
        {"id": "p2", "nombre": "Beto", "rol": "Aliado", "categoria": "Personaje"},
    ]
    caps = [
        {"id": "c1", "tipo": "prologo", "titulo": "Sinopsis y nota de adaptación muy larga"},
        {"id": "c2", "tipo": "capitulo", "titulo": "El Encuentro"},
        {"id": "c3", "tipo": "capitulo", "titulo": "La Partida"},
    ]
    dlg = _RelacionDialog(
        personajes=pjs,
        capitulo_actual=3,
        max_cap=3,
        capitulos_info=caps,
    )
    qtbot.addWidget(dlg)

    assert dlg.combo_capitulo.currentData() == 3
    assert "·" in dlg.combo_capitulo.itemText(0)
    assert "Sinopsis y nota de adaptación muy larga" in dlg.combo_capitulo.itemText(0)
    assert dlg.combo_capitulo.lineEdit().cursorPosition() == 0
    dlg.close()


def test_r10_05_docx_usa_estilos_title_y_heading_1(tmp_path):
    ruta = tmp_path / "estilos.docx"
    caps = [
        {"num": "CAP. I", "titulo": "Inicio", "contenido": "<p>Primer párrafo del capítulo.</p>"},
        {"num": "CAP. II", "titulo": "Nudo", "contenido": "<p>Segundo párrafo del capítulo.</p>"},
    ]
    exportar_a_docx(
        ruta,
        titulo_obra="Obra con Estilos",
        capitulos=caps,
        incluir_portada=True,
        seudonimo="Nikol",
    )
    doc = Document(str(ruta))
    estilos = [p.style.name for p in doc.paragraphs]
    assert "Title" in estilos
    assert estilos.count("Heading 1") >= 2
