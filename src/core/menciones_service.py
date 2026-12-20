"""Detección y caché de menciones de personajes por capítulo (R4-09)."""

from __future__ import annotations

import hashlib
import html as _html
from pathlib import Path
import re
import unicodedata

from src.core.texto import etiqueta_capitulo_en_lista

_RE_TAGS = re.compile(r"<[^>]+>")
_RE_ESPACIOS = re.compile(r"[ \t]+")


def html_a_texto_plano(contenido: str) -> str:
    """Convierte HTML del editor a texto plano conservando saltos de párrafo."""
    if not contenido:
        return ""
    if "<" not in contenido and ">" not in contenido:
        return contenido
    txt = re.sub(r"</?(?:p|div|br|h[1-6]|hr|li)[^>]*>", "\n", contenido, flags=re.IGNORECASE)
    txt = _RE_TAGS.sub("", txt)
    txt = _html.unescape(txt)
    return _RE_ESPACIOS.sub(" ", txt).strip()


_TABLA_TILDES_1A1 = str.maketrans(
    "áéíóúüñÁÉÍÓÚÜÑàèìòùÀÈÌÒÙâêîôûÂÊÎÔÛ",
    "aeiouunAEIOUUNaeiouAEIOUaeiouAEIOU",
)


def _normalizar_1a1(texto: str) -> str:
    """Elimina tildes carácter a carácter manteniendo longitud 1:1 con el texto original."""
    if not texto or texto.isascii():
        return texto
    trad = texto.translate(_TABLA_TILDES_1A1)
    if trad.isascii():
        return trad
    out = []
    for ch in trad:
        if ord(ch) < 128:
            out.append(ch)
            continue
        descomp = unicodedata.normalize("NFD", ch)
        base = "".join(c for c in descomp if unicodedata.category(c) != "Mn")
        out.append(base[0] if base else ch)
    return "".join(out)


_PREFIJOS_COMUNES_ALIAS: frozenset[str] = frozenset({
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del",
    "nueva", "nuevo", "nuevas", "nuevos", "vieja", "viejo", "gran", "grande",
    "san", "santa", "santo", "monte", "puerto", "villa", "ciudad", "reino",
})


def alias_por_defecto(nombre: str, alias_actual: str = "", categoria: str = "Personaje") -> str:
    """Devuelve los alias del nodo; para no-personajes o inicios comunes usa solo el nombre completo."""
    actual = str(alias_actual or "").strip()
    if actual:
        return actual
    nom = str(nombre or "").strip()
    if not nom:
        return ""
    if (categoria or "Personaje") != "Personaje":
        return nom
    partes = [p for p in nom.split() if p]
    if len(partes) > 1:
        primero = partes[0]
        if _normalizar_1a1(primero).lower() not in _PREFIJOS_COMUNES_ALIAS and not _es_palabra_comun(primero):
            return f"{nom}, {primero}"
    return nom


def lista_alias_personaje(pj: dict) -> list[str]:
    """Extrae la lista ordenada de alias no vacíos (incluyendo el nombre si faltara)."""
    raw = alias_por_defecto(
        pj.get("nombre", ""),
        pj.get("alias", ""),
        pj.get("categoria", "Personaje"),
    )
    items = [a.strip() for a in raw.split(",") if a.strip()]
    nombre = str(pj.get("nombre", "")).strip()
    if nombre and nombre.lower() not in {x.lower() for x in items}:
        items.insert(0, nombre)
    return sorted(set(items), key=len, reverse=True)


_RUTA_PALABRAS_FRECUENTES = (
    Path(__file__).resolve().parent.parent.parent / "assets" / "palabras_frecuentes_es.txt"
)
_PALABRAS_COMUNES_CACHE: frozenset[str] | None = None


def _cargar_palabras_comunes() -> frozenset[str]:
    global _PALABRAS_COMUNES_CACHE
    if _PALABRAS_COMUNES_CACHE is not None:
        return _PALABRAS_COMUNES_CACHE
    palabras: set[str] = set()
    if _RUTA_PALABRAS_FRECUENTES.exists():
        for linea in _RUTA_PALABRAS_FRECUENTES.read_text(encoding="utf-8", errors="replace").splitlines():
            w = linea.strip().lower()
            if len(w) >= 2:
                palabras.add(w)
    _PALABRAS_COMUNES_CACHE = frozenset(palabras)
    return _PALABRAS_COMUNES_CACHE


def _es_palabra_comun(alias: str) -> bool:
    """Indica si un alias de una sola palabra coincide con una palabra frecuente (sin Hunspell)."""
    limpio = alias.strip()
    if not limpio or " " in limpio or len(limpio) < 2:
        return False
    low = limpio.lower()
    norm = _normalizar_1a1(low)
    comunes = _cargar_palabras_comunes()
    return (low in comunes) or (norm in comunes)


_RE_ARTICULO_PRECEDENTE = re.compile(
    r"(?:^|(?<!\w))(?:el|la|los|las|un|una|unos|unas|al|del)\s+$",
    re.IGNORECASE,
)


def contar_menciones_texto(texto_plano: str, personajes: list[dict]) -> dict[str, tuple[int, int]]:
    """Cuenta menciones por personaje en texto plano (palabra completa, sin tildes)."""
    if not texto_plano or not personajes:
        return {str(p.get("id", "")): (0, -1) for p in personajes if p.get("id")}

    norm = _normalizar_1a1(texto_plano)
    resultados: dict[str, tuple[int, int]] = {}
    spans_por_pj: dict[str, list[tuple[int, int]]] = {}
    alias_a_pjs: dict[str, list[tuple[str, bool]]] = {}

    for pj in personajes:
        pid = str(pj.get("id", "") or "")
        if not pid:
            continue
        aliases = lista_alias_personaje(pj)
        if not aliases:
            resultados[pid] = (0, -1)
            continue
        spans_por_pj[pid] = []
        manuales = {
            _normalizar_1a1(a).strip().lower()
            for a in str(pj.get("alias", "") or "").split(",")
            if a.strip()
        }
        for al in aliases:
            al_norm = _normalizar_1a1(al).strip()
            if not al_norm:
                continue
            al_low = al_norm.lower()
            es_manual = al_low in manuales
            es_comun = (not es_manual) and _es_palabra_comun(al)
            alias_a_pjs.setdefault(al_low, []).append((pid, es_comun))

    if alias_a_pjs:
        alts = sorted(alias_a_pjs.keys(), key=len, reverse=True)
        patron = re.compile(rf"(?<!\w)(?:{'|'.join(re.escape(a) for a in alts)})(?!\w)", re.IGNORECASE)
        for m in patron.finditer(norm):
            s, e = m.start(), m.end()
            frag = texto_plano[s:e]
            capitalizado = bool(frag and frag[0].isupper())
            con_articulo: bool | None = None
            for pid, es_comun in alias_a_pjs.get(m.group(0).lower(), ()):
                if es_comun:
                    if con_articulo is None:
                        con_articulo = bool(_RE_ARTICULO_PRECEDENTE.search(norm, max(0, s - 12), s))
                    if not (capitalizado or con_articulo):
                        continue
                spans_vistos = spans_por_pj[pid]
                if any(not (e <= vs or s >= ve) for vs, ve in spans_vistos):
                    continue
                spans_vistos.append((s, e))

    for pid, spans_vistos in spans_por_pj.items():
        spans_vistos.sort(key=lambda t: t[0])
        primera = spans_vistos[0][0] if spans_vistos else -1
        resultados[pid] = (len(spans_vistos), primera)

    return resultados


def hash_capitulo_alias(texto_plano: str, aliases: list[str]) -> str:
    base = texto_plano + "\x00" + "|".join(sorted(aliases))
    return hashlib.sha1(base.encode("utf-8", errors="ignore")).hexdigest()[:16]


def calcular_menciones_proyecto(
    capitulos: list[dict],
    personajes: list[dict],
    cache_bd: list[dict] | None = None,
) -> dict:
    """Calcula menciones por capítulo reutilizando caché por hash cuando no hay cambios."""
    cache_map: dict[tuple[str, str], dict] = {}
    for fila in (cache_bd or []):
        cache_map[(str(fila["personaje_id"]), str(fila["capitulo_id"]))] = fila

    por_pj: dict[str, dict[str, dict]] = {str(p["id"]): {} for p in personajes if p.get("id")}
    nuevas_filas: list[dict] = []

    aliases_por_pj = {
        str(p["id"]): lista_alias_personaje(p) for p in personajes if p.get("id")
    }
    hashes_alias = {
        pid: hashlib.sha1("|".join(sorted(als)).encode("utf-8", errors="ignore")).hexdigest()[:16]
        for pid, als in aliases_por_pj.items()
    }

    for cap in capitulos:
        cid = str(cap.get("id", "") or "")
        if not cid:
            continue
        contenido_raw = str(cap.get("contenido", "") or "")
        h_cap = hashlib.sha1(contenido_raw.encode("utf-8", errors="ignore")).hexdigest()[:16]

        pendientes_pj: list[dict] = []
        hashes_pj: dict[str, str] = {}
        for pj in personajes:
            pid = str(pj.get("id", "") or "")
            if not pid:
                continue
            h = hashlib.sha1(f"{h_cap}:{hashes_alias.get(pid, '')}".encode("ascii")).hexdigest()[:16]
            hashes_pj[pid] = h
            cached = cache_map.get((pid, cid))
            if cached and cached.get("hash_texto") == h:
                por_pj[pid][cid] = {
                    "cantidad": int(cached["cantidad"]),
                    "primera_pos": int(cached["primera_pos"]),
                }
            else:
                pendientes_pj.append(pj)

        if pendientes_pj:
            texto_plano = cap.get("_texto_plano")
            if texto_plano is None:
                texto_plano = html_a_texto_plano(contenido_raw)
            contados = contar_menciones_texto(texto_plano, pendientes_pj)
            for pj in pendientes_pj:
                pid = str(pj["id"])
                cant, pos = contados.get(pid, (0, -1))
                por_pj[pid][cid] = {"cantidad": cant, "primera_pos": pos}
                nuevas_filas.append({
                    "personaje_id": pid,
                    "capitulo_id": cid,
                    "hash_texto": hashes_pj[pid],
                    "cantidad": cant,
                    "primera_pos": pos,
                })

    return {"por_personaje": por_pj, "nuevas_filas": nuevas_filas}


def resumir_apariciones_personaje(
    pj: dict,
    capitulos: list[dict],
    menciones_pj: dict[str, dict],
    cap_activo_idx: int,
    estado_vital_activo: str = "Vivo",
    umbral_olvido: int = 3,
    estructura_libro: str = "continua",
    catalogos_seccion: list[dict] | None = None,
) -> dict:
    """Genera resumen de primera/última aparición, presencia manual/detectada y puntos por capítulo."""
    pres_manual = pj.get("presencia_manual") or {}
    incluir = {str(x) for x in (pres_manual.get("incluir") or [])}
    excluir = {str(x) for x in (pres_manual.get("excluir") or [])}

    puntos: list[dict] = []
    primera_idx: int | None = None
    ultima_hasta_activo_idx: int | None = None
    ultima_global_idx: int | None = None

    for idx, cap in enumerate(capitulos):
        cid = str(cap.get("id", "") or "")
        info = menciones_pj.get(cid, {})
        cant = int(info.get("cantidad", 0))
        pos = int(info.get("primera_pos", -1))
        presente = (cant > 0 or cid in incluir) and (cid not in excluir)
        marca_manual = "incluir" if cid in incluir else ("excluir" if cid in excluir else "")
        if presente:
            if primera_idx is None:
                primera_idx = idx
            ultima_global_idx = idx
            if idx <= cap_activo_idx:
                ultima_hasta_activo_idx = idx
        puntos.append({
            "indice": idx,
            "cap_id": cid,
            "titulo": cap.get("titulo", f"Capítulo {idx + 1}"),
            "etiqueta": cap.get("etiqueta") or etiqueta_capitulo_en_lista(capitulos, idx, catalogos_seccion),
            "cantidad": cant,
            "presente": presente,
            "marca_manual": marca_manual,
            "primera_pos": pos,
        })

    ultima_idx = ultima_hasta_activo_idx if ultima_hasta_activo_idx is not None else ultima_global_idx
    hace_caps = (cap_activo_idx - ultima_idx) if (ultima_idx is not None and cap_activo_idx >= ultima_idx) else 0
    estado = (estado_vital_activo or pj.get("estado_vital") or "Vivo").strip()
    cat = (pj.get("categoria") or "Personaje").strip()
    es_recurrente = bool(pj.get("recurrente", True)) if estructura_libro == "episodica" else True
    olvidado = (
        cat == "Personaje"
        and es_recurrente
        and estado == "Vivo"
        and ultima_idx is not None
        and hace_caps >= max(2, int(umbral_olvido or 3))
    )
    info_desaparecido = (
        cat == "Personaje"
        and es_recurrente
        and estado == "Desaparecido"
        and ultima_idx is not None
        and hace_caps >= max(2, int(umbral_olvido or 3))
    )

    return {
        "primera_idx": primera_idx,
        "ultima_idx": ultima_idx,
        "hace_capitulos": hace_caps,
        "olvidado": olvidado,
        "info_desaparecido": info_desaparecido,
        "estado_vital": estado,
        "puntos": puntos,
    }
