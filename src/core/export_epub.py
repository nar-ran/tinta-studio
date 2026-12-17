import uuid
import zipfile
from html import escape
from pathlib import Path
from typing import List

from src.core.export_docx import html_a_parrafos


def _parrafos_a_xhtml(parrafos, forzar_fuente: bool = False) -> str:
    bloques = []
    for parrafo in parrafos:
        partes = []
        for seg in parrafo.segmentos:
            frag = escape(seg.texto)
            if seg.tachado:
                frag = f"<del>{frag}</del>"
            if seg.subrayado:
                frag = f"<u>{frag}</u>"
            if seg.cursiva:
                frag = f"<em>{frag}</em>"
            if seg.negrita:
                frag = f"<strong>{frag}</strong>"
            estilos_span = []
            if not forzar_fuente:
                if seg.fuente:
                    estilos_span.append(f"font-family:'{escape(seg.fuente)}',serif")
                if seg.tamano_pt:
                    estilos_span.append(f"font-size:{seg.tamano_pt}pt")
            if estilos_span:
                frag = f'<span style="{";".join(estilos_span)}">{frag}</span>'
            partes.append(frag)
        align = parrafo.alineacion if parrafo.alineacion in ("left", "center", "right", "justify") else "left"
        bloques.append(f'<p style="text-align:{align};">{"".join(partes)}</p>')
    return "\n    ".join(bloques) if bloques else "<p></p>"


def exportar_a_epub(
    ruta_salida: str | Path,
    titulo_obra: str,
    capitulos: List[dict],
    tipografia: str | None = None,
    interlineado: float | None = None,
    sangria_cm: float = 1.27,
    incluir_portada: bool = True,
    seudonimo: str = "",
) -> Path:
    salida = Path(ruta_salida)
    if salida.suffix.lower() != ".epub":
        salida = salida.with_suffix(".epub")

    uid = f"urn:uuid:{uuid.uuid4()}"
    autor = seudonimo.strip() or "Autor"
    fuente_css = f"'{tipografia}', serif" if tipografia else "'Georgia', serif"
    lh_css = interlineado or 1.6

    css = f"""body {{
  font-family: {fuente_css};
  line-height: {lh_css};
  margin: 1.5em;
  color: #222;
}}
h1, h2 {{
  text-align: center;
  font-weight: normal;
  letter-spacing: 0.08em;
  margin: 1.8em 0 1.4em;
}}
p {{
  text-indent: {sangria_cm}cm;
  margin: 0 0 0.4em;
  text-align: justify;
}}
.portada {{
  text-align: center;
  margin-top: 30%;
}}
.portada p {{
  text-indent: 0;
  text-align: center;
}}
"""

    manifest_items = ['<item id="style" href="style.css" media-type="text/css"/>']
    spine_items = []
    nav_links = []
    ncx_points = []
    archivos_xhtml = {}

    orden_play = 1
    if incluir_portada:
        portada_xhtml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="es">
<head>
  <title>{escape(titulo_obra)}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
  <div class="portada">
    <h1>{escape(titulo_obra.upper())}</h1>
    <p>{escape(autor)}</p>
  </div>
</body>
</html>
"""
        archivos_xhtml["OEBPS/portada.xhtml"] = portada_xhtml
        manifest_items.append('<item id="portada" href="portada.xhtml" media-type="application/xhtml+xml"/>')
        spine_items.append('<itemref idref="portada"/>')
        nav_links.append(f'<li><a href="portada.xhtml">Portada</a></li>')
        ncx_points.append(
            f'<navPoint id="navPoint-{orden_play}" playOrder="{orden_play}">'
            f'<navLabel><text>Portada</text></navLabel><content src="portada.xhtml"/></navPoint>'
        )
        orden_play += 1

    for idx, cap in enumerate(capitulos):
        nombre_archivo = f"cap_{idx + 1}.xhtml"
        num = cap.get("num", "")
        titulo = cap.get("titulo", "")
        encabezado = f"{num}: {titulo}" if num else titulo
        parrafos = html_a_parrafos(cap.get("contenido", ""))
        cuerpo_html = _parrafos_a_xhtml(parrafos, forzar_fuente=bool(tipografia))

        cap_xhtml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="es">
<head>
  <title>{escape(encabezado)}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
  <h2>{escape(encabezado.upper())}</h2>
  {cuerpo_html}
</body>
</html>
"""
        archivos_xhtml[f"OEBPS/{nombre_archivo}"] = cap_xhtml
        item_id = f"cap_{idx + 1}"
        manifest_items.append(f'<item id="{item_id}" href="{nombre_archivo}" media-type="application/xhtml+xml"/>')
        spine_items.append(f'<itemref idref="{item_id}"/>')
        nav_links.append(f'<li><a href="{nombre_archivo}">{escape(encabezado)}</a></li>')
        ncx_points.append(
            f'<navPoint id="navPoint-{orden_play}" playOrder="{orden_play}">'
            f'<navLabel><text>{escape(encabezado)}</text></navLabel><content src="{nombre_archivo}"/></navPoint>'
        )
        orden_play += 1

    nav_xhtml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="es">
<head>
  <title>Índice</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
  <nav epub:type="toc" id="toc">
    <h2>Índice</h2>
    <ol>
      {''.join(nav_links)}
    </ol>
  </nav>
</body>
</html>
"""

    toc_ncx = f"""<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head>
    <meta name="dtb:uid" content="{uid}"/>
  </head>
  <docTitle><text>{escape(titulo_obra)}</text></docTitle>
  <navMap>
    {''.join(ncx_points)}
  </navMap>
</ncx>
"""

    content_opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="bookid">{uid}</dc:identifier>
    <dc:title>{escape(titulo_obra)}</dc:title>
    <dc:creator>{escape(autor)}</dc:creator>
    <dc:language>es</dc:language>
  </metadata>
  <manifest>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
    {''.join(manifest_items)}
  </manifest>
  <spine toc="ncx">
    {''.join(spine_items)}
  </spine>
</package>
"""

    container_xml = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
"""

    with zipfile.ZipFile(salida, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/style.css", css, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/toc.ncx", toc_ncx, compress_type=zipfile.ZIP_DEFLATED)
        for ruta_int, contenido_int in archivos_xhtml.items():
            zf.writestr(ruta_int, contenido_int, compress_type=zipfile.ZIP_DEFLATED)

    return salida
