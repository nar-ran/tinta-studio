import re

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
