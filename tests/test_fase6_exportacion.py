import shutil
import subprocess
import zipfile
from docx import Document
from docx.oxml.ns import qn
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QImage

from src.core.export_docx import exportar_a_docx
from src.core.export_epub import exportar_a_epub
from src.core.pagina import mm_a_px, px_por_mm
from src.ui.dialogs.export_dialog import ExportDialog


def _png_bytes() -> bytes:
    img = QImage(8, 8, QImage.Format.Format_ARGB32)
    img.fill(QColor("#C89B3C"))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def test_6_1_epub3_valido_dcterms_idioma_recursos_y_portada(tmp_path):
    datos_png = _png_bytes()
    portada_png = tmp_path / "portada.png"
    portada_png.write_bytes(datos_png)

    caps = [{
        "num": "Cap. I",
        "titulo": "Inicio",
        "contenido": '<p>Texto inicial.</p><img src="tinta://recurso/img1" />',
        "palabras": 2,
    }]
    recursos = [{"id": "img1", "nombre": "mapa.png", "mime": "image/png", "datos": datos_png}]
    salida = tmp_path / "libro.epub"

    exportar_a_epub(
        ruta_salida=salida,
        titulo_obra="Crónicas",
        capitulos=caps,
        seudonimo="N. Autor",
        idioma="en_US",
        recursos=recursos,
        ruta_portada_img=portada_png,
    )
    assert salida.exists()

    with zipfile.ZipFile(salida, "r") as zf:
        nombres = set(zf.namelist())
        assert "OEBPS/recursos/img1.png" in nombres
        assert "OEBPS/cover.png" in nombres
        opf = zf.read("OEBPS/content.opf").decode("utf-8")
        assert 'property="dcterms:modified"' in opf
        assert "<dc:language>en</dc:language>" in opf
        assert "cover-image" in opf
        assert "recursos/img1.png" in opf

    epubcheck = shutil.which("epubcheck")
    if epubcheck:
        res = subprocess.run([epubcheck, str(salida)], capture_output=True, text=True)
        assert res.returncode == 0, res.stdout + res.stderr


def test_6_2_docx_estructura_completa_y_eastasia(tmp_path):
    datos_png = _png_bytes()
    contenido = (
        "<h1>Sección Uno</h1>"
        "<p>Primer párrafo tras título.</p>"
        "<p>Línea uno<br/>Línea dos</p>"
        "<ul><li>Elemento A</li><li>Elemento B</li></ul>"
        "<p align=\"center\">* * *</p>"
        "<p>Tras separador.</p>"
        "<img src=\"tinta://recurso/img1\" />"
    )
    caps = [{"num": "Cap. I", "titulo": "Prueba", "contenido": contenido, "palabras": 10}]
    recursos = [{"id": "img1", "nombre": "mapa.png", "mime": "image/png", "datos": datos_png}]
    salida = tmp_path / "estructura.docx"

    exportar_a_docx(
        ruta_salida=salida,
        titulo_obra="Obra DOCX",
        capitulos=caps,
        tipografia="Georgia",
        incluir_portada=False,
        recursos=recursos,
    )

    doc = Document(str(salida))
    estilos = [p.style.name for p in doc.paragraphs]
    textos = [p.text for p in doc.paragraphs]

    assert "Heading 1" in estilos
    assert "List Bullet" in estilos
    assert "* * *" in textos

    # Primer párrafo tras título y tras separador no tienen sangría de primera línea
    p_tras_titulo = next(p for p in doc.paragraphs if p.text == "Primer párrafo tras título.")
    p_tras_sep = next(p for p in doc.paragraphs if p.text == "Tras separador.")
    assert (p_tras_titulo.paragraph_format.first_line_indent or 0) == 0
    assert (p_tras_sep.paragraph_format.first_line_indent or 0) == 0

    # <br/> debe estar como salto dentro del mismo párrafo (w:br)
    p_br = next(p for p in doc.paragraphs if "Línea uno" in p.text and "Línea dos" in p.text)
    assert p_br._element.xpath(".//w:br")

    # w:eastAsia presente en rFonts
    r_fonts = p_tras_titulo.runs[0]._r.rPr.find(qn("w:rFonts"))
    assert r_fonts is not None
    assert r_fonts.get(qn("w:eastAsia")) == "Georgia"

    # Imagen embebida
    assert len(doc.inline_shapes) == 1


def test_6_3_a_6_6_export_dialog_y_dpi(qtbot):
    texto_largo = "<b>" + ("palabra " * 50) + "</b>"
    caps = [{"num": "Cap. I", "titulo": "Vacío", "contenido": texto_largo, "palabras": 0}]
    dlg = ExportDialog(
        titulo_obra="Test",
        capitulos=caps,
        interlineado_proyecto=1.5,
        config_pagina={"tamano": "A4", "margen_preset": "Normal", "margen_izq_mm": 16},
    )
    qtbot.addWidget(dlg)

    # 6.4: capítulos con 0 palabras marcados por defecto
    assert dlg.lista_capitulos.item(0).checkState() == Qt.CheckState.Checked
    # 6.5: interlineado real en etiqueta
    assert "1.5" in dlg.combo_interlineado.itemText(0)
    # 6.3: etiqueta </b> balanceada en vista previa
    prev_html = dlg.lbl_prev_cuerpo.text()
    assert prev_html.count("<b>") == prev_html.count("</b>")
    # 6.6: px_por_mm y zoom
    assert px_por_mm(96.0) > 3.7
    assert mm_a_px(210, zoom=1.5, dpi=96.0) > mm_a_px(210, zoom=1.0, dpi=96.0)
