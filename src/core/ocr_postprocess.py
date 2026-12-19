"""Corrección posterior en español y análisis de confianza para salida OCR (R3-21)."""

from __future__ import annotations

import re
from typing import Iterable

from src.core.spellcheck import _cargar_vocabulario_es, obtener_diccionario_hunspell

# Palabras españolas frecuentes adicionales para desambiguación OCR (verbos, tiempos, etc.)
_VOCAB_OCR_EXTRA: frozenset[str] = frozenset({
    "niño", "niña", "niños", "niñas", "extraño", "extraña", "extraños", "extrañas",
    "mañana", "señalándolo", "señalándola", "señalando", "miró", "sonrió", "pasó",
    "preguntó", "espejo", "día", "días", "será", "otro", "otra", "qué", "quién",
    "dijo", "murmuró", "susurró", "gritó", "respondió", "añadió", "exclamó",
    "pensó", "continuó", "jimin", "yoongi",
})

_VERBOS_HABLA = (
    "dijo", "preguntó", "murmuró", "susurró", "gritó", "respondió",
    "añadió", "exclamó", "pensó", "continuó", "contestó", "replicó",
)

_SUST_ACENTOS: dict[str, tuple[str, ...]] = {
    "a": ("a", "á"),
    "e": ("e", "é"),
    "i": ("i", "í"),
    "o": ("o", "ó"),
    "u": ("u", "ú", "ü"),
    "n": ("n", "ñ"),
    "6": ("ó", "o"),
    "0": ("o", "ó"),
}

_RE_TOKEN = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ06]+")


def _vocabulario_ocr() -> frozenset[str]:
    return _cargar_vocabulario_es() | _VOCAB_OCR_EXTRA


def _generar_candidatas_es(palabra: str, vocab: frozenset[str]) -> list[str]:
    """Genera candidatas válidas en el diccionario español para una palabra con posibles fallos OCR."""
    base = palabra.lower()
    if len(base) < 2 or len(base) > 28:
        return []

    posiciones = [i for i, ch in enumerate(base) if ch in _SUST_ACENTOS]
    if not posiciones or len(posiciones) > 10:
        # Limitar búsqueda combinatoria en palabras muy largas: priorizar n, 6, 0 y últimas vocales
        posiciones = [i for i, ch in enumerate(base) if ch in ("n", "6", "0")][:4] + [
            i for i, ch in enumerate(base) if ch in ("a", "e", "i", "o", "u")
        ][-4:]
        posiciones = sorted(set(posiciones))

    candidatas: set[str] = set()
    chars = list(base)

    def _bt(idx_p: int, cambios: int) -> None:
        if cambios > 3:
            return
        if idx_p >= len(posiciones):
            if cambios > 0:
                cand = "".join(chars)
                if cand in vocab:
                    candidatas.add(cand)
            return
        pos = posiciones[idx_p]
        orig = chars[pos]
        for rep in _SUST_ACENTOS.get(orig, (orig,)):
            chars[pos] = rep
            _bt(idx_p + 1, cambios + (0 if rep == orig else 1))
        chars[pos] = orig

    _bt(0, 0)
    return sorted(candidatas)


def _preservar_mayusculas(original: str, reemplazo: str) -> str:
    if original.isupper():
        return reemplazo.upper()
    if original and original[0].isupper():
        return reemplazo[0].upper() + reemplazo[1:]
    return reemplazo


def corregir_signos_espanol(texto: str) -> str:
    """Repara signos iniciales ¿/¡ y rayas de diálogo — en texto OCR español."""
    if not texto:
        return texto

    lineas_corregidas: list[str] = []
    re_verbo = re.compile(
        r"(?:^|\s)(?:-{1,2})\s*(?=(?:" + "|".join(_VERBOS_HABLA) + r")\b)",
        re.IGNORECASE,
    )

    for linea in texto.splitlines():
        l_strip = linea.lstrip()
        prefijo = linea[: len(linea) - len(l_strip)]

        # Raya al inicio de párrafo: - o -- (seguido o no de espacio)
        if l_strip.startswith("--"):
            l_strip = "—" + l_strip[2:].lstrip()
        elif re.match(r"^-\s*\S", l_strip):
            l_strip = "—" + l_strip[1:].lstrip()

        # Raya antes de verbo de habla (ej. "-preguntó Jimin" o " - dijo")
        l_strip = re_verbo.sub(lambda m: (" " if m.group(0).startswith(" ") else "") + "—", l_strip)

        # Signos iniciales :, &, 2, i al inicio de pregunta o exclamación que termina en ? o !
        l_strip = re.sub(
            r"(^|[\s—«\"\(])[:&2i](?=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][^\n?!]*\?)",
            r"\1¿",
            l_strip,
        )
        l_strip = re.sub(
            r"(^|[\s—«\"\(])[:&2i](?=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][^\n?!]*!)",
            r"\1¡",
            l_strip,
        )

        lineas_corregidas.append(prefijo + l_strip)

    return "\n".join(lineas_corregidas)


def postprocesar_ocr_espanol(
    texto: str,
    palabras_conf: Iterable[tuple[str, float]] | None = None,
) -> dict:
    """Aplica corrección posterior en español y devuelve texto + detalle de palabras dudosas.

    Retorna dict con:
      - texto: texto corregido
      - bajas: lista de strings legibles
      - bajas_detalle: lista de {"palabra": str, "conf": float, "alternativas": list[str]}
    """
    vocab = _vocabulario_ocr()
    conf_map: dict[str, float] = {}
    for pal, c in (palabras_conf or []):
        k = str(pal or "").strip()
        if k:
            conf_map[k] = min(conf_map.get(k, 100.0), float(c))

    bajas_detalle: list[dict] = []
    bajas_vistas: set[str] = set()

    def _reemplazar_token(match: re.Match[str]) -> str:
        tok = match.group(0)
        low = tok.lower()
        conf = conf_map.get(tok, conf_map.get(low, 85.0))

        # Si ya es palabra válida y sin dígitos incrustados, solo revisar confianza baja
        if low in vocab and not any(ch in low for ch in ("0", "6")):
            if conf < 75.0 and tok not in bajas_vistas:
                bajas_vistas.add(tok)
                bajas_detalle.append({"palabra": tok, "conf": conf, "alternativas": []})
            return tok

        # No tocar nombres propios válidos si no tienen dígitos incrustados y tienen alta conf
        cands = _generar_candidatas_es(tok, vocab)
        if len(cands) == 1:
            corregida = _preservar_mayusculas(tok, cands[0])
            if corregida not in bajas_vistas:
                bajas_vistas.add(corregida)
                bajas_detalle.append({
                    "palabra": corregida,
                    "conf": min(conf, 72.0),
                    "alternativas": [tok] if tok != corregida else [],
                })
            return corregida

        if len(cands) > 1:
            if tok not in bajas_vistas:
                bajas_vistas.add(tok)
                bajas_detalle.append({
                    "palabra": tok,
                    "conf": min(conf, 65.0),
                    "alternativas": [_preservar_mayusculas(tok, c) for c in cands[:4]],
                })
            return tok

        if conf < 60.0 and tok not in bajas_vistas:
            bajas_vistas.add(tok)
            bajas_detalle.append({"palabra": tok, "conf": conf, "alternativas": []})
        elif conf < 75.0 and tok not in bajas_vistas:
            bajas_vistas.add(tok)
            bajas_detalle.append({"palabra": tok, "conf": conf, "alternativas": []})
        else:
            dicc_es = obtener_diccionario_hunspell("es")
            if dicc_es is not None and not dicc_es.lookup(tok) and not dicc_es.lookup(low) and tok not in bajas_vistas:
                bajas_vistas.add(tok)
                bajas_detalle.append({"palabra": tok, "conf": min(conf, 68.0), "alternativas": []})
        return tok

    texto_palabras = _RE_TOKEN.sub(_reemplazar_token, texto)
    texto_final = corregir_signos_espanol(texto_palabras)
    bajas_str = []
    for item in bajas_detalle:
        alts = f" → {', '.join(item['alternativas'])}" if item["alternativas"] else ""
        bajas_str.append(f"{item['palabra']}{alts} ({int(round(item['conf']))}%)")

    return {
        "texto": texto_final,
        "bajas": bajas_str[:100],
        "bajas_detalle": bajas_detalle[:100],
    }


_CONFUSIONES_OCR_EN: dict[str, tuple[str, ...]] = {
    "e": ("r", "c", "a"),
    "i": ("r", "l", "t", "n"),
    "u": ("r", "n", "v", "o"),
    "o": ("a", "r", "e", "o"),
    "a": ("o", "e", "s"),
    "n": ("h", "m", "r"),
    "m": ("n", "rn"),
    "c": ("e", "o"),
    "t": ("l", "f", "r"),
    "l": ("i", "t", "k"),
    "h": ("k", "b", "n", "t"),
    "p": ("b", "g"),
    "g": ("q", "y"),
    "s": ("r", "f", "t"),
    "f": ("t", "s"),
    "d": ("o", "a", "b"),
    "v": ("u", "y"),
    "r": ("n", "i"),
    "0": ("o",),
    "1": ("l", "i"),
}

_RE_PAR_CONF_EN: tuple[tuple[str, str], ...] = (
    ("ei", "ri"),
    ("ii", "ri"),
    ("ou", "or"),
    ("rn", "m"),
    ("vv", "w"),
    ("cl", "d"),
    ("io", "ib"),
    ("ae", "as"),
    ("aa", "as"),
    ("ie", "is"),
    ("wi", "wri"),
    ("ro", "no"),
    ("oa", "or"),
)

_COMUNES_EN: frozenset[str] = frozenset({
    "the", "be", "to", "of", "and", "a", "in", "that", "have", "i", "it", "for", "not", "on", "with",
    "he", "as", "you", "do", "at", "this", "but", "his", "by", "from", "they", "we", "say", "her",
    "she", "or", "an", "will", "my", "one", "all", "would", "there", "their", "what", "so", "up",
    "out", "if", "about", "who", "get", "which", "go", "me", "when", "make", "can", "like", "time",
    "no", "just", "him", "know", "take", "people", "into", "year", "your", "good", "some", "could",
    "them", "see", "other", "than", "then", "now", "look", "only", "come", "its", "over", "think",
    "also", "back", "after", "use", "two", "how", "our", "work", "first", "well", "way", "even",
    "new", "want", "because", "any", "these", "give", "day", "most", "us", "normal", "writing",
    "improve", "more", "fast", "slow", "pace", "pencil", "pen", "handwriting", "currently",
    "requirement", "subjects", "school", "legible", "fancy", "cursive", "honest", "mainly",
    "bad", "full", "speed", "many", "tips", "too", "though", "maybe", "same", "doing", "guys", "hey",
})

_RE_TOKEN_EN = re.compile(r"[A-Za-z01]+(?:'[A-Za-z]+)?")


def _candidatas_ocr_en(tok: str, dicc_en) -> list[str]:
    base = tok.lower()
    if len(base) < 2 or len(base) > 28 or "'" in base:
        return []
    cands: dict[str, int] = {}

    def _registrar(cand: str, costo: int) -> None:
        if dicc_en.lookup(cand) or cand in _COMUNES_EN:
            prev = cands.get(cand)
            if prev is None or costo < prev:
                cands[cand] = costo

    # Reemplazos de bigramas visuales frecuentes (costo 1)
    for src, dst in _RE_PAR_CONF_EN:
        idx = base.find(src)
        while idx != -1:
            cand = base[:idx] + dst + base[idx + len(src):]
            _registrar(cand, 1)
            idx = base.find(src, idx + 1)

    # 1 o 2 sustituciones por confusión visual
    chars = list(base)
    for i, ch in enumerate(chars):
        for rep in _CONFUSIONES_OCR_EN.get(ch, ()):
            chars[i] = rep
            cand1 = "".join(chars)
            _registrar(cand1, 1)
            for j in range(i + 1, len(chars)):
                ch2 = chars[j]
                for rep2 in _CONFUSIONES_OCR_EN.get(ch2, ()):
                    chars[j] = rep2
                    _registrar("".join(chars), 2)
                chars[j] = ch2
        chars[i] = ch

    # Respaldo Hunspell suggest()
    if not cands:
        for sug in list(dicc_en.suggest(tok))[:5]:
            s_low = sug.lower()
            if " " not in s_low and "-" not in s_low and abs(len(s_low) - len(base)) <= 1:
                _registrar(s_low, 3)

    return sorted(
        cands.keys(),
        key=lambda c: (cands[c], 0 if c in _COMUNES_EN else 1, abs(len(c) - len(base))),
    )


def postprocesar_ocr_ingles(
    texto: str,
    palabras_conf: Iterable[tuple[str, float]] | None = None,
) -> dict:
    """Corrige errores OCR típicos en inglés usando Hunspell en_US y marca dudosas reales."""
    dicc_en = obtener_diccionario_hunspell("en")
    conf_map: dict[str, float] = {}
    for pal, c in (palabras_conf or []):
        k = str(pal or "").strip()
        if k:
            conf_map[k] = min(conf_map.get(k, 100.0), float(c))

    bajas_detalle: list[dict] = []
    bajas_vistas: set[str] = set()

    def _en_diccionario(w: str) -> bool:
        if dicc_en is None:
            return w.lower() in _COMUNES_EN
        return bool(dicc_en.lookup(w) or dicc_en.lookup(w.lower()) or w.lower() in _COMUNES_EN)

    def _reemplazar(match: re.Match[str]) -> str:
        tok = match.group(0)
        low = tok.lower()
        conf = conf_map.get(tok, conf_map.get(low, 85.0))

        # Contracciones OCR frecuentes con l/I mal leída (l'm -> I'm, l'Il / I'Il -> I'll)
        if low in ("l'm", "l've", "l'd", "l'll", "l'il", "i'il"):
            mapa_contr = {
                "l'm": "I'm", "l've": "I've", "l'd": "I'd",
                "l'll": "I'll", "l'il": "I'll", "i'il": "I'll",
            }
            corregida = mapa_contr[low]
            if corregida not in bajas_vistas:
                bajas_vistas.add(corregida)
                bajas_detalle.append({"palabra": corregida, "conf": min(conf, 72.0), "alternativas": [tok]})
            return corregida

        if len(low) == 1 and low not in ("a", "i"):
            if tok not in bajas_vistas:
                bajas_vistas.add(tok)
                bajas_detalle.append({"palabra": tok, "conf": min(conf, 55.0), "alternativas": []})
            return tok

        if _en_diccionario(tok):
            if conf < 60.0 and tok not in bajas_vistas:
                bajas_vistas.add(tok)
                bajas_detalle.append({"palabra": tok, "conf": conf, "alternativas": []})
            return tok

        cands = _candidatas_ocr_en(tok, dicc_en) if dicc_en is not None else []
        if cands:
            mejor = cands[0]
            # Auto-corregir si es única candidata o si la primera es palabra común con costo <= 1
            if len(cands) == 1 or mejor in _COMUNES_EN:
                corregida = _preservar_mayusculas(tok, mejor)
                if corregida not in bajas_vistas:
                    bajas_vistas.add(corregida)
                    bajas_detalle.append({
                        "palabra": corregida,
                        "conf": min(conf, 72.0),
                        "alternativas": [tok] + [_preservar_mayusculas(tok, c) for c in cands[1:3]],
                    })
                return corregida

        if tok not in bajas_vistas:
            bajas_vistas.add(tok)
            bajas_detalle.append({
                "palabra": tok,
                "conf": min(conf, 58.0),
                "alternativas": [_preservar_mayusculas(tok, c) for c in cands[:3]],
            })
        return tok

    texto_final = _RE_TOKEN_EN.sub(_reemplazar, texto)
    bajas_str = []
    for item in bajas_detalle:
        alts = f" → {', '.join(item['alternativas'])}" if item["alternativas"] else ""
        bajas_str.append(f"{item['palabra']}{alts} ({int(round(item['conf']))}%)")

    return {
        "texto": texto_final,
        "bajas": bajas_str[:100],
        "bajas_detalle": bajas_detalle[:100],
    }


def postprocesar_ocr(
    texto: str,
    palabras_conf: Iterable[tuple[str, float]] | None = None,
    idioma: str = "spa",
) -> dict:
    """Despacha el postprocesado OCR según el idioma ('spa' o 'eng')."""
    if str(idioma or "").lower().startswith("en"):
        return postprocesar_ocr_ingles(texto, palabras_conf)
    return postprocesar_ocr_espanol(texto, palabras_conf)
