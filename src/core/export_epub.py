from datetime import datetime, timezone
import os
import tempfile
import uuid
import zipfile
from html import escape
from pathlib import Path
from typing import Dict, List, Optional

from src.core.export_docx import html_a_parrafos

_EXT_POR_MIME = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/svg+xml": "svg",
}


def _parrafos_a_xhtml(
    parrafos,
    forzar_fuente: bool = False,
    mapa_recursos_href: Optional[Dict[str, str]] = None,
) -> str:
    bloques = []
    mapa_recursos_href = mapa_recursos_href or {}
    lista_abierta = None

    def _cerrar_lista() -> None:
        nonlocal lista_abierta
        if lista_abierta == "ul":
            bloques.append("</ul>")
        elif lista_abierta == "ol":
            bloques.append("</ol>")
        lista_abierta = None

    for parrafo in parrafos:
        if parrafo.tipo_bloque == "imagen":
            _cerrar_lista()
            href = mapa_recursos_href.get(parrafo.recurso_id or "")
            if href:
                bloques.append(f'<p class="img-wrap"><img src="{escape(href)}" alt=""/></p>')
            continue

        if parrafo.tipo_bloque == "separador":
            _cerrar_lista()
            bloques.append('<p class="separador">* * *</p>')
            continue

        partes = []
        for seg in parrafo.segmentos:
            if seg.es_salto_linea:
                partes.append("<br/>")
                continue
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

        contenido = "".join(partes)
        align = parrafo.alineacion if parrafo.alineacion in ("left", "center", "right", "justify") else "left"

        if parrafo.tipo_bloque in ("lista_vineta", "lista_numero"):
            tag_lista = "ol" if parrafo.tipo_bloque == "lista_numero" else "ul"
            if lista_abierta != tag_lista:
                _cerrar_lista()
                bloques.append(f"<{tag_lista}>")
                lista_abierta = tag_lista
            bloques.append(f"  <li>{contenido}</li>")
        else:
            _cerrar_lista()
            if parrafo.tipo_bloque == "h1":
                bloques.append(f'<h2 style="text-align:{align};">{contenido}</h2>')
            elif parrafo.tipo_bloque == "h2":
                bloques.append(f'<h3 style="text-align:{align};">{contenido}</h3>')
            elif parrafo.tipo_bloque == "blockquote":
                bloques.append(f'<blockquote style="text-align:{align};">{contenido}</blockquote>')
            else:
                bloques.append(f'<p style="text-align:{align};">{contenido}</p>')

    _cerrar_lista()
    return "\n    ".join(bloques) if bloques else "<p></p>"


def exportar_a_epub(
    ruta_salida: str | Path,
    titulo_obra: str,
    capitulos: List[dict],
    tipografia: Optional[str] = None,
    interlineado: Optional[float] = None,
    sangria_cm: float = 1.27,
    incluir_portada: bool = True,
    seudonimo: str = "",
    idioma: str = "es",
    recursos: Optional[List[dict]] = None,
    ruta_portada_img: Optional[str | Path] = None,
) -> Path:
    salida = Path(ruta_salida)
    if salida.suffix.lower() != ".epub":
        salida = salida.with_suffix(".epub")
    salida.parent.mkdir(parents=True, exist_ok=True)

    from src.core.theme_manager import fuente_libro_predeterminada

    uid = f"urn:uuid:{uuid.uuid4()}"
    autor = seudonimo.strip() or "Autor"
    lang_code = (idioma or "es").split("_")[0].split("-")[0].lower() or "es"
    fuente_def = fuente_libro_predeterminada()
    fuente_css = f"'{tipografia}', sans-serif" if tipografia else f"'{fuente_def}', sans-serif"
    lh_css = interlineado or 1.5
    modificado_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    css = f"""body {{
  font-family: {fuente_css};
  line-height: {lh_css};
  margin: 1.5em;
  color: #222;
}}
h1, h2, h3 {{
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
p.separador, p.img-wrap {{
  text-indent: 0;
  text-align: center;
  margin: 1em 0;
}}
blockquote {{
  margin: 1em 1.5em;
  font-style: italic;
}}
.portada {{
  text-align: center;
  margin-top: 20%;
}}
.portada p {{
  text-indent: 0;
  text-align: center;
}}
.portada img {{
  max-width: 80%;
  max-height: 70vh;
}}
"""

    manifest_items = ['<item id="style" href="style.css" media-type="text/css"/>']
    spine_items = []
    nav_links = []
    ncx_points = []
    archivos_xhtml: Dict[str, str] = {}
    archivos_binarios: Dict[str, bytes] = {}
    mapa_recursos_href: Dict[str, str] = {}

    for rec in recursos or []:
        rec_id = rec.get("id")
        datos = rec.get("datos")
        if not rec_id or not datos:
            continue
        mime = rec.get("mime") or "image/png"
        ext = _EXT_POR_MIME.get(mime, "png")
        href = f"recursos/{rec_id}.{ext}"
        mapa_recursos_href[rec_id] = href
        archivos_binarios[f"OEBPS/{href}"] = bytes(datos)
        manifest_items.append(
            f'<item id="rec_{escape(rec_id)}" href="{escape(href)}" media-type="{escape(mime)}"/>'
        )

    portada_img_tag = ""
    if ruta_portada_img:
        p_cov = Path(ruta_portada_img)
        if p_cov.exists() and p_cov.is_file():
            ext_cov = p_cov.suffix.lower().lstrip(".") or "jpg"
            mime_cov = "image/png" if ext_cov == "png" else "image/jpeg"
            href_cov = f"cover.{ext_cov}"
            archivos_binarios[f"OEBPS/{href_cov}"] = p_cov.read_bytes()
            manifest_items.append(
                f'<item id="cover-image" href="{href_cov}" media-type="{mime_cov}" properties="cover-image"/>'
            )
            portada_img_tag = f'<div><img src="{href_cov}" alt="{escape(titulo_obra)}"/></div>'

    orden_play = 1
    if incluir_portada:
        portada_xhtml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="{escape(lang_code)}">
<head>
  <title>{escape(titulo_obra)}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
  <div class="portada">
    {portada_img_tag}
    <h1>{escape(titulo_obra.upper())}</h1>
    <p>{escape(autor)}</p>
  </div>
</body>
</html>
"""
        archivos_xhtml["OEBPS/portada.xhtml"] = portada_xhtml
        manifest_items.append('<item id="portada" href="portada.xhtml" media-type="application/xhtml+xml"/>')
        spine_items.append('<itemref idref="portada"/>')
        nav_links.append('<li><a href="portada.xhtml">Portada</a></li>')
        ncx_points.append(
            f'<navPoint id="navPoint-{orden_play}" playOrder="{orden_play}">'
            f'<navLabel><text>Portada</text></navLabel><content src="portada.xhtml"/></navPoint>'
        )
        orden_play += 1

    for idx, cap in enumerate(capitulos):
        nombre_archivo = f"cap_{idx + 1}.xhtml"
        num = cap.get("num", "")
        titulo = cap.get("titulo", "")
        encabezado = cap.get("encabezado_export") or (f"{num}: {titulo}" if num else titulo)
        parrafos = html_a_parrafos(cap.get("contenido", ""))
        cuerpo_html = _parrafos_a_xhtml(
            parrafos,
            forzar_fuente=bool(tipografia),
            mapa_recursos_href=mapa_recursos_href,
        )

        cap_xhtml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="{escape(lang_code)}">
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
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{escape(lang_code)}">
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
    <dc:language>{escape(lang_code)}</dc:language>
    <meta property="dcterms:modified">{modificado_iso}</meta>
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

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=salida.parent, prefix=".export_", suffix=".epub.tmp", delete=False
        ) as f:
            tmp_path = Path(f.name)

        with zipfile.ZipFile(tmp_path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            zf.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("OEBPS/style.css", css, compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("OEBPS/toc.ncx", toc_ncx, compress_type=zipfile.ZIP_DEFLATED)
            for ruta_int, contenido_int in archivos_xhtml.items():
                zf.writestr(ruta_int, contenido_int, compress_type=zipfile.ZIP_DEFLATED)
            for ruta_bin, datos_bin in archivos_binarios.items():
                zf.writestr(ruta_bin, datos_bin, compress_type=zipfile.ZIP_DEFLATED)

        os.replace(tmp_path, salida)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    return salida
