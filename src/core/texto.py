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
