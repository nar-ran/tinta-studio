import re
import unicodedata

_CARACTERES_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_NOMBRES_RESERVADOS_WINDOWS = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def nombre_archivo_seguro(titulo: str, respaldo: str = "Sin_titulo") -> str:
    """Convierte un título arbitrario en un nombre de archivo seguro multiplataforma."""
    limpio = _CARACTERES_INVALIDOS.sub("_", (titulo or "").strip())
    limpio = re.sub(r"\s+", " ", limpio).strip(" .")
    if not limpio:
        return respaldo
    if limpio.upper() in _NOMBRES_RESERVADOS_WINDOWS:
        limpio = f"_{limpio}"
    return limpio


_RE_PALABRA_REAL = re.compile(r"[^\W_]+", re.UNICODE)
_RE_LINEA_SEPARADOR = re.compile(r"^\s*(\*\s*\*[\s\*]*|#{1,3}|-{3,}|—{2,})\s*$")


def contar_palabras(texto: str) -> int:
    """Cuenta palabras reales ignorando separadores de escena y signos/rayas sueltas."""
    if not texto or not texto.strip():
        return 0
    total = 0
    for linea in texto.splitlines():
        if _RE_LINEA_SEPARADOR.match(linea):
            continue
        for token in linea.split():
            if _RE_PALABRA_REAL.search(token):
                total += 1
    return total


def a_romano(num: int) -> str:
    """Convierte un entero positivo a numeración romana."""
    if num <= 0:
        return str(num)
    valores = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    res = ""
    for val, sim in valores:
        while num >= val:
            res += sim
            num -= val
    return res


def _normalizar_comparacion(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (texto or "").strip())
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def formatear_encabezado_capitulo(etiqueta: str, titulo: str) -> str:
    """Formatea el encabezado de capítulo evitando repeticiones tipo 'PRÓLOGO: PROLOGO'."""
    etiq = (etiqueta or "").strip()
    tit = (titulo or "").strip()
    if not tit:
        if etiq.startswith("Cap. "):
            return f"CAPÍTULO {etiq[5:].strip()}".upper()
        return (etiq or "CAPÍTULO").upper()
    if etiq and _normalizar_comparacion(tit) == _normalizar_comparacion(etiq):
        return etiq.upper()
    if etiq:
        return f"{etiq}: {tit}".upper()
    return tit.upper()


def etiqueta_capitulo_en_lista(capitulos: list, idx: int) -> str:
    """Devuelve la etiqueta canónica (Prólogo, Epílogo, Cap. I...) igual que la lista de capítulos."""
    if not capitulos or idx < 0 or idx >= len(capitulos):
        return f"Cap. {a_romano(max(1, idx + 1))}"
    cap = capitulos[idx]
    tipo = cap.get("tipo", "capitulo") if isinstance(cap, dict) else getattr(cap, "tipo", "capitulo")
    if tipo == "prologo":
        return "Prólogo"
    if tipo == "epilogo":
        return "Epílogo"
    num_cap = 0
    for i in range(idx + 1):
        c = capitulos[i]
        t = c.get("tipo", "capitulo") if isinstance(c, dict) else getattr(c, "tipo", "capitulo")
        if t == "capitulo":
            num_cap += 1
    return f"Cap. {a_romano(max(1, num_cap))}"
