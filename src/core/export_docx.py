import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Optional

from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls


@dataclass
class SegmentoTexto:
    texto: str
    negrita: bool = False
    cursiva: bool = False
    subrayado: bool = False
    tachado: bool = False
    fuente: Optional[str] = None
    tamano_pt: Optional[float] = None


@dataclass
class ParrafoExtraido:
    alineacion: str  # "left", "center", "right", "justify"
    segmentos: List[SegmentoTexto]


@dataclass
class _EstadoEstilo:
    tag: str
    negrita: bool = False
    cursiva: bool = False
    subrayado: bool = False
    tachado: bool = False
    fuente: Optional[str] = None
    tamano_pt: Optional[float] = None


class _SegmentoHTMLParser(HTMLParser):
    """Extrae párrafos con alineación y estilos reales desde HTML generado por QTextEdit."""

    def __init__(self):
        super().__init__()
        self.parrafos: List[ParrafoExtraido] = []
        self._segmentos_actuales: List[SegmentoTexto] = []
        self._alineacion_actual: str = "left"
        self._en_ignorado = False
        self._pila: List[_EstadoEstilo] = [_EstadoEstilo(tag="root")]

    def _estado_actual(self) -> _EstadoEstilo:
        return self._pila[-1]

    def _extraer_alineacion(self, attrs_dict: dict) -> str:
        align = attrs_dict.get("align", "").lower()
        if align in ("left", "center", "right", "justify"):
            return align
        style = attrs_dict.get("style", "").lower()
        m = re.search(r"text-align\s*:\s*(left|center|right|justify)", style)
        if m:
            return m.group(1)
        return "left"

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("head", "style", "script"):
            self._en_ignorado = True
            return
        if self._en_ignorado:
            return

        attrs_dict = dict(attrs)
        style = attrs_dict.get("style", "")
        style_low = style.lower()

        if t in ("p", "div", "h1", "h2", "h3", "blockquote"):
            self._alineacion_actual = self._extraer_alineacion(attrs_dict)
            if t in ("h1", "h2") and self._alineacion_actual == "left":
                self._alineacion_actual = "left"

        if t == "br":
            self.parrafos.append(ParrafoExtraido(self._alineacion_actual, self._segmentos_actuales))
            self._segmentos_actuales = []
            return

        prev = self._estado_actual()
        nuevo = _EstadoEstilo(
            tag=t,
            negrita=prev.negrita,
            cursiva=prev.cursiva,
            subrayado=prev.subrayado,
            tachado=prev.tachado,
            fuente=prev.fuente,
            tamano_pt=prev.tamano_pt,
        )

        if t in ("b", "strong"):
            nuevo.negrita = True
        elif t in ("i", "em"):
            nuevo.cursiva = True
        elif t == "u":
            nuevo.subrayado = True
        elif t in ("s", "strike", "del"):
            nuevo.tachado = True

        if "font-weight" in style_low:
            if any(k in style_low for k in ("font-weight:600", "font-weight: 600", "font-weight:700", "font-weight: 700", "font-weight:bold", "font-weight: bold")):
                nuevo.negrita = True
            elif any(k in style_low for k in ("font-weight:400", "font-weight: 400", "font-weight:normal", "font-weight: normal")):
                nuevo.negrita = False

        if "font-style" in style_low:
            if "font-style:italic" in style_low or "font-style: italic" in style_low:
                nuevo.cursiva = True
            elif "font-style:normal" in style_low or "font-style: normal" in style_low:
                nuevo.cursiva = False

        if "text-decoration" in style_low:
            if "underline" in style_low:
                nuevo.subrayado = True
            if "line-through" in style_low:
                nuevo.tachado = True

        m_font = re.search(r"font-family\s*:\s*['\"]?([^;'\"\\,]+)", style, flags=re.IGNORECASE)
        if m_font:
            nuevo.fuente = m_font.group(1).strip()

        m_size = re.search(r"font-size\s*:\s*(\d+(?:\.\d+)?)\s*pt", style_low)
        if m_size:
            nuevo.tamano_pt = float(m_size.group(1))

        self._pila.append(nuevo)

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("head", "style", "script"):
            self._en_ignorado = False
            return
        if self._en_ignorado:
            return

        for idx in range(len(self._pila) - 1, 0, -1):
            if self._pila[idx].tag == t:
                del self._pila[idx:]
                break

        if t in ("p", "div", "h1", "h2", "h3", "li", "blockquote"):
            if self._segmentos_actuales or not self.parrafos:
                self.parrafos.append(ParrafoExtraido(self._alineacion_actual, self._segmentos_actuales))
                self._segmentos_actuales = []
                self._alineacion_actual = "left"

    def handle_data(self, data):
        if self._en_ignorado or not data:
            return
        if data in ("\n", "\r\n", "\r"):
            return
        est = self._estado_actual()
        self._segmentos_actuales.append(
            SegmentoTexto(
                texto=data,
                negrita=est.negrita,
                cursiva=est.cursiva,
                subrayado=est.subrayado,
                tachado=est.tachado,
                fuente=est.fuente,
                tamano_pt=est.tamano_pt,
            )
        )

    def obtener_parrafos(self) -> List[ParrafoExtraido]:
        if self._segmentos_actuales:
            self.parrafos.append(ParrafoExtraido(self._alineacion_actual, self._segmentos_actuales))
            self._segmentos_actuales = []
        return self.parrafos


def html_a_parrafos(contenido: str) -> List[ParrafoExtraido]:
    if not contenido:
        return []
    if "<" in contenido and ">" in contenido:
        parser = _SegmentoHTMLParser()
        parser.feed(contenido)
        parser.close()
        return [
            p for p in parser.obtener_parrafos()
            if any(seg.texto.strip() for seg in p.segmentos)
        ]

    resultado = []
    for linea in contenido.splitlines():
        if linea.strip():
            resultado.append(ParrafoExtraido("left", [SegmentoTexto(texto=linea)]))
    return resultado


def _agregar_numero_pagina(run):
    fld_char_begin = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr_text = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fld_char_separate = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld_char_end = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fld_char_begin)
    run._r.append(instr_text)
    run._r.append(fld_char_separate)
    run._r.append(fld_char_end)


_MAP_ALIGN = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def exportar_a_docx(
    ruta_salida: str | Path,
    titulo_obra: str,
    capitulos: List[dict],
    tipografia: Optional[str] = None,
    interlineado: Optional[float] = None,
    margen_cm: float = 2.54,
    sangria_cm: float = 1.27,
    incluir_portada: bool = True,
    seudonimo: str = "",
    numerar_paginas: bool = True,
) -> Path:
    doc = Document()
    fuente_base = tipografia or "Georgia"
    lh_base = interlineado or 1.6

    for seccion in doc.sections:
        seccion.top_margin = Cm(margen_cm)
        seccion.bottom_margin = Cm(margen_cm)
        seccion.left_margin = Cm(margen_cm)
        seccion.right_margin = Cm(margen_cm)

        if numerar_paginas:
            seccion.different_first_page_header_footer = incluir_portada
            header = seccion.header
            hp = header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            hrun = hp.add_run(f"{titulo_obra}  ·  ")
            hrun.font.name = fuente_base
            hrun.font.size = Pt(10)
            num_run = hp.add_run()
            num_run.font.name = fuente_base
            num_run.font.size = Pt(10)
            _agregar_numero_pagina(num_run)

    estilo_normal = doc.styles["Normal"]
    estilo_normal.font.name = fuente_base
    estilo_normal.font.size = Pt(12)
    estilo_normal.paragraph_format.line_spacing = lh_base
    estilo_normal.paragraph_format.space_after = Pt(4)
    estilo_normal.paragraph_format.space_before = Pt(0)

    if incluir_portada:
        total_palabras = sum(c.get("palabras", 0) for c in capitulos)
        if seudonimo.strip():
            p_autor = doc.add_paragraph()
            p_autor.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r_aut = p_autor.add_run(f"Autor / Seudónimo: {seudonimo.strip()}")
            r_aut.font.name = fuente_base
            r_aut.font.size = Pt(12)

        p_pal = doc.add_paragraph()
        p_pal.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_pal = p_pal.add_run(f"Aprox. {total_palabras:,} palabras".replace(",", "."))
        r_pal.font.name = fuente_base
        r_pal.font.size = Pt(11)

        for _ in range(6):
            doc.add_paragraph()

        p_tit = doc.add_paragraph()
        p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_tit = p_tit.add_run(titulo_obra.upper())
        r_tit.bold = True
        r_tit.font.name = fuente_base
        r_tit.font.size = Pt(18)

        if seudonimo.strip():
            p_by = doc.add_paragraph()
            p_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_by = p_by.add_run(f"\npor {seudonimo.strip()}")
            r_by.font.name = fuente_base
            r_by.font.size = Pt(13)

        doc.add_page_break()

    for idx, cap in enumerate(capitulos):
        if idx > 0:
            doc.add_page_break()

        num = cap.get("num", "")
        titulo = cap.get("titulo", "")
        encabezado = f"{num}: {titulo}".upper() if num else titulo.upper()

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(24)
        p_cap.paragraph_format.space_after = Pt(18)
        p_cap.paragraph_format.first_line_indent = Cm(0)
        r_cap = p_cap.add_run(encabezado)
        r_cap.bold = True
        r_cap.font.name = fuente_base
        r_cap.font.size = Pt(14)

        parrafos = html_a_parrafos(cap.get("contenido", ""))
        for parrafo in parrafos:
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = lh_base
            p.paragraph_format.first_line_indent = Cm(sangria_cm)
            p.alignment = _MAP_ALIGN.get(parrafo.alineacion, WD_ALIGN_PARAGRAPH.LEFT)
            for seg in parrafo.segmentos:
                run = p.add_run(seg.texto)
                run.font.name = tipografia if tipografia else (seg.fuente or fuente_base)
                run.font.size = Pt(12 if tipografia else (seg.tamano_pt or 12))
                run.bold = seg.negrita
                run.italic = seg.cursiva
                run.underline = seg.subrayado
                run.font.strike = seg.tachado

    salida = Path(ruta_salida)
    if salida.suffix.lower() != ".docx":
        salida = salida.with_suffix(".docx")
    doc.save(str(salida))
    return salida
