from io import BytesIO
import os
import re
import tempfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional

from docx import Document
from docx.shared import Cm, Mm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


@dataclass
class SegmentoTexto:
    texto: str
    negrita: bool = False
    cursiva: bool = False
    subrayado: bool = False
    tachado: bool = False
    fuente: Optional[str] = None
    tamano_pt: Optional[float] = None
    es_salto_linea: bool = False


@dataclass
class ParrafoExtraido:
    alineacion: str  # "left", "center", "right", "justify"
    segmentos: List[SegmentoTexto]
    tipo_bloque: str = "normal"  # "normal", "h1", "h2", "blockquote", "lista_vineta", "lista_numero", "separador", "imagen"
    recurso_id: Optional[str] = None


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
    """Extrae párrafos con alineación, estructura y estilos reales desde HTML de QTextEdit."""

    def __init__(self):
        super().__init__()
        self.parrafos: List[ParrafoExtraido] = []
        self._segmentos_actuales: List[SegmentoTexto] = []
        self._alineacion_actual: str = "left"
        self._tipo_bloque_actual: str = "normal"
        self._lista_pila: List[str] = []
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

    def _cerrar_parrafo_actual(self) -> None:
        if self._segmentos_actuales:
            texto_unido = "".join(s.texto for s in self._segmentos_actuales).strip()
            tipo = self._tipo_bloque_actual
            if texto_unido in ("* * *", "***", "---"):
                tipo = "separador"
            self.parrafos.append(
                ParrafoExtraido(
                    alineacion=self._alineacion_actual,
                    segmentos=self._segmentos_actuales,
                    tipo_bloque=tipo,
                )
            )
            self._segmentos_actuales = []
        self._alineacion_actual = "left"
        self._tipo_bloque_actual = "normal"

    def handle_starttag(self, tag: str, attrs: list) -> None:
        t = tag.lower()
        if t in ("head", "style", "script"):
            self._en_ignorado = True
            return
        if self._en_ignorado:
            return

        attrs_dict = dict(attrs)
        style = attrs_dict.get("style", "")
        style_low = style.lower()

        if t in ("ul", "ol"):
            self._cerrar_parrafo_actual()
            self._lista_pila.append(t)
            return

        if t == "img":
            self._cerrar_parrafo_actual()
            src = attrs_dict.get("src", "")
            rec_id = None
            if src.startswith("tinta://recurso/"):
                rec_id = src.split("tinta://recurso/", 1)[1].strip()
            elif src:
                rec_id = src
            if rec_id:
                self.parrafos.append(
                    ParrafoExtraido(
                        alineacion="center",
                        segmentos=[],
                        tipo_bloque="imagen",
                        recurso_id=rec_id,
                    )
                )
            return

        if t in ("p", "div", "h1", "h2", "h3", "blockquote", "li"):
            self._alineacion_actual = self._extraer_alineacion(attrs_dict)
            if t == "h1":
                self._tipo_bloque_actual = "h1"
            elif t in ("h2", "h3"):
                self._tipo_bloque_actual = "h2"
            elif t == "blockquote":
                self._tipo_bloque_actual = "blockquote"
            elif t == "li":
                tipo_lista = self._lista_pila[-1] if self._lista_pila else "ul"
                self._tipo_bloque_actual = "lista_numero" if tipo_lista == "ol" else "lista_vineta"

        if t == "br":
            self._segmentos_actuales.append(SegmentoTexto(texto="", es_salto_linea=True))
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

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("head", "style", "script"):
            self._en_ignorado = False
            return
        if self._en_ignorado:
            return

        if t in ("ul", "ol"):
            if self._lista_pila:
                self._lista_pila.pop()
            self._cerrar_parrafo_actual()
            return

        for idx in range(len(self._pila) - 1, 0, -1):
            if self._pila[idx].tag == t:
                del self._pila[idx:]
                break

        if t in ("p", "div", "h1", "h2", "h3", "li", "blockquote"):
            self._cerrar_parrafo_actual()

    def handle_data(self, data: str) -> None:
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
        self._cerrar_parrafo_actual()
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
            if p.tipo_bloque == "imagen" or any(seg.texto.strip() or seg.es_salto_linea for seg in p.segmentos)
        ]

    resultado = []
    for linea in contenido.splitlines():
        limpia = linea.strip()
        if limpia:
            tipo = "separador" if limpia in ("* * *", "***", "---") else "normal"
            resultado.append(ParrafoExtraido("center" if tipo == "separador" else "left", [SegmentoTexto(texto=linea)], tipo_bloque=tipo))
    return resultado


def _fijar_fuente_run(run, fuente: str) -> None:
    run.font.name = fuente
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), fuente)
    rFonts.set(qn("w:hAnsi"), fuente)
    rFonts.set(qn("w:eastAsia"), fuente)
    rFonts.set(qn("w:cs"), fuente)


def _agregar_numero_pagina(run) -> None:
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
    recursos: Optional[List[dict]] = None,
    ancho_mm: Optional[float] = None,
    alto_mm: Optional[float] = None,
    margen_sup_cm: Optional[float] = None,
    margen_inf_cm: Optional[float] = None,
    margen_izq_cm: Optional[float] = None,
    margen_der_cm: Optional[float] = None,
) -> Path:
    from src.core.theme_manager import fuente_libro_predeterminada

    doc = Document()
    fuente_base = tipografia or fuente_libro_predeterminada()
    lh_base = interlineado or 1.5
    mapa_recursos: Dict[str, bytes] = {
        r["id"]: bytes(r["datos"])
        for r in (recursos or [])
        if r.get("id") and r.get("datos")
    }

    for seccion in doc.sections:
        if ancho_mm and alto_mm:
            seccion.page_width = Mm(ancho_mm)
            seccion.page_height = Mm(alto_mm)
        seccion.top_margin = Cm(margen_sup_cm if margen_sup_cm is not None else margen_cm)
        seccion.bottom_margin = Cm(margen_inf_cm if margen_inf_cm is not None else margen_cm)
        seccion.left_margin = Cm(margen_izq_cm if margen_izq_cm is not None else margen_cm)
        seccion.right_margin = Cm(margen_der_cm if margen_der_cm is not None else margen_cm)

        if numerar_paginas:
            seccion.different_first_page_header_footer = incluir_portada
            header = seccion.header
            hp = header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            hrun = hp.add_run(f"{titulo_obra}  ·  ")
            _fijar_fuente_run(hrun, fuente_base)
            hrun.font.size = Pt(10)
            num_run = hp.add_run()
            _fijar_fuente_run(num_run, fuente_base)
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
            _fijar_fuente_run(r_aut, fuente_base)
            r_aut.font.size = Pt(12)

        p_pal = doc.add_paragraph()
        p_pal.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_pal = p_pal.add_run(f"Aprox. {total_palabras:,} palabras".replace(",", "."))
        _fijar_fuente_run(r_pal, fuente_base)
        r_pal.font.size = Pt(11)

        for _ in range(6):
            doc.add_paragraph()

        p_tit = doc.add_paragraph(style="Title")
        p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_tit = p_tit.add_run(titulo_obra.upper())
        r_tit.bold = True
        _fijar_fuente_run(r_tit, fuente_base)
        r_tit.font.size = Pt(18)

        if seudonimo.strip():
            p_by = doc.add_paragraph()
            p_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_by = p_by.add_run(f"\npor {seudonimo.strip()}")
            _fijar_fuente_run(r_by, fuente_base)
            r_by.font.size = Pt(13)

        doc.add_page_break()

    if "Heading 1" in doc.styles:
        st_h1 = doc.styles["Heading 1"]
        st_h1.font.name = fuente_base
        st_h1.font.size = Pt(14)
        st_h1.font.bold = True

    for idx, cap in enumerate(capitulos):
        if idx > 0:
            doc.add_page_break()

        num = cap.get("num", "")
        titulo = cap.get("titulo", "")
        encabezado = cap.get("encabezado_export") or (f"{num}: {titulo}".upper() if num else titulo.upper())

        p_cap = doc.add_paragraph(style="Heading 1")
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(24)
        p_cap.paragraph_format.space_after = Pt(18)
        p_cap.paragraph_format.first_line_indent = Cm(0)
        r_cap = p_cap.add_run(encabezado)
        r_cap.bold = True
        _fijar_fuente_run(r_cap, fuente_base)
        r_cap.font.size = Pt(14)

        parrafos = html_a_parrafos(cap.get("contenido", ""))
        sin_sangria_siguiente = True  # No sangrar el primer párrafo tras título de capítulo

        for parrafo in parrafos:
            if parrafo.tipo_bloque == "imagen":
                rec_id = parrafo.recurso_id or ""
                datos_img = mapa_recursos.get(rec_id)
                if datos_img:
                    p_img = doc.add_paragraph()
                    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_img.paragraph_format.first_line_indent = Cm(0)
                    p_img.add_run().add_picture(BytesIO(datos_img), width=Cm(12))
                elif rec_id and Path(rec_id).exists():
                    p_img = doc.add_paragraph()
                    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_img.paragraph_format.first_line_indent = Cm(0)
                    p_img.add_run().add_picture(str(rec_id), width=Cm(12))
                sin_sangria_siguiente = True
                continue

            if parrafo.tipo_bloque == "separador":
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.space_before = Pt(12)
                p.paragraph_format.space_after = Pt(12)
                run = p.add_run("* * *")
                _fijar_fuente_run(run, fuente_base)
                run.font.size = Pt(12)
                sin_sangria_siguiente = True
                continue

            if parrafo.tipo_bloque == "h1":
                p = doc.add_paragraph(style="Heading 1")
                p.paragraph_format.first_line_indent = Cm(0)
                sin_sangria_siguiente = True
            elif parrafo.tipo_bloque == "h2":
                p = doc.add_paragraph(style="Heading 2")
                p.paragraph_format.first_line_indent = Cm(0)
                sin_sangria_siguiente = True
            elif parrafo.tipo_bloque == "lista_vineta":
                p = doc.add_paragraph(style="List Bullet")
                sin_sangria_siguiente = True
            elif parrafo.tipo_bloque == "lista_numero":
                p = doc.add_paragraph(style="List Number")
                sin_sangria_siguiente = True
            elif parrafo.tipo_bloque == "blockquote":
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(1.5)
                p.paragraph_format.right_indent = Cm(1.5)
                p.paragraph_format.first_line_indent = Cm(0)
                sin_sangria_siguiente = False
            else:
                p = doc.add_paragraph()
                p.paragraph_format.first_line_indent = Cm(0 if sin_sangria_siguiente else sangria_cm)
                sin_sangria_siguiente = False

            p.paragraph_format.line_spacing = lh_base
            p.alignment = _MAP_ALIGN.get(parrafo.alineacion, WD_ALIGN_PARAGRAPH.LEFT)
            for seg in parrafo.segmentos:
                if seg.es_salto_linea:
                    p.add_run().add_break()
                    continue
                run = p.add_run(seg.texto)
                fuente_seg = tipografia if tipografia else (seg.fuente or fuente_base)
                _fijar_fuente_run(run, fuente_seg)
                run.font.size = Pt(12 if tipografia else (seg.tamano_pt or 12))
                run.bold = seg.negrita
                run.italic = seg.cursiva
                run.underline = seg.subrayado
                run.font.strike = seg.tachado

    salida = Path(ruta_salida)
    if salida.suffix.lower() != ".docx":
        salida = salida.with_suffix(".docx")
    salida.parent.mkdir(parents=True, exist_ok=True)

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=salida.parent, prefix=".export_", suffix=".docx.tmp", delete=False
        ) as f:
            tmp_path = Path(f.name)
        doc.save(str(tmp_path))
        os.replace(tmp_path, salida)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise
    return salida
