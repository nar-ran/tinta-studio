from collections import Counter
from datetime import date, datetime, timedelta
import json
import logging
from pathlib import Path
import re
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

_RUTA_SINONIMOS = Path(__file__).resolve().parent.parent.parent / "assets" / "sinonimos_es.json"
_CACHE_SINONIMOS: Dict[str, List[str]] | None = None

_STOPWORDS_ES = {
    "para", "como", "pero", "este", "esta", "esto", "estos", "estas",
    "entre", "sobre", "desde", "hasta", "donde", "cuando", "quien",
    "cual", "porque", "aunque", "sino", "tras", "bajo", "ante",
    "hacia", "contra", "durante", "mediante", "según", "todo", "toda",
    "todos", "todas", "algo", "nada", "mucho", "mucha", "muy", "poco",
    "solo", "sólo", "más", "menos", "bien", "tiene", "tenía", "había",
    "estaba", "fueron", "puede", "pueden", "hacer", "hizo", "dijo",
    "ella", "ellos", "ellas", "nosotros", "ustedes", "eres", "somos",
    "siempre", "nunca", "luego", "entonces", "ahora", "antes", "después",
    "aquí", "allí", "cada", "otro", "otra", "otros", "otras", "mismo",
    "misma", "unas", "unos", "esos", "esas", "aquel", "aquella", "también",
}

_RE_PALABRA = re.compile(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]+")
_RE_ORACIONES = re.compile(r"[.!?…]+")
_RE_SILABAS_GRUPO = re.compile(r"[aeiouáéíóúü]+", re.IGNORECASE)


def _contar_silabas_palabra(palabra: str) -> int:
    grupos = _RE_SILABAS_GRUPO.findall(palabra)
    return max(1, len(grupos))


def calcular_fernandez_huerta(texto: str) -> Tuple[float, str]:
    """Calcula el índice de legibilidad de Fernández-Huerta (206.84 - 0.60*P - 1.02*F)."""
    palabras = _RE_PALABRA.findall(texto or "")
    if len(palabras) < 5:
        return 0.0, "Sin datos suficientes"

    oraciones = [o for o in _RE_ORACIONES.split(texto) if _RE_PALABRA.search(o)]
    num_oraciones = max(1, len(oraciones))
    total_silabas = sum(_contar_silabas_palabra(p) for p in palabras)

    p_sil_por_100 = (total_silabas / len(palabras)) * 100.0
    f_frases_por_100 = (num_oraciones / len(palabras)) * 100.0
    indice = round(206.84 - 0.60 * p_sil_por_100 - 1.02 * f_frases_por_100, 1)
    indice = max(0.0, min(100.0, indice))

    if indice >= 80:
        etiqueta = "Muy fácil"
    elif indice >= 70:
        etiqueta = "Fácil"
    elif indice >= 60:
        etiqueta = "Fluido"
    elif indice >= 50:
        etiqueta = "Normal"
    elif indice >= 30:
        etiqueta = "Árido"
    else:
        etiqueta = "Muy difícil"

    return indice, etiqueta


def detectar_repeticiones(texto: str, top_n: int = 5) -> List[Tuple[str, int]]:
    """Devuelve las palabras > 3 letras más repetidas (excluyendo palabras vacías)."""
    tokens = [
        p.lower()
        for p in _RE_PALABRA.findall(texto or "")
        if len(p) > 3 and p.lower() not in _STOPWORDS_ES
    ]
    conteo = Counter(tokens)
    repetidas = [(pal, cnt) for pal, cnt in conteo.most_common(top_n * 2) if cnt >= 2]
    return repetidas[:top_n]


def buscar_sinonimos(palabra: str) -> List[str]:
    """Busca sinónimos locales en assets/sinonimos_es.json sin conexión."""
    global _CACHE_SINONIMOS
    if _CACHE_SINONIMOS is None:
        try:
            _CACHE_SINONIMOS = json.loads(_RUTA_SINONIMOS.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("No se pudo cargar diccionario de sinónimos: %s", exc)
            _CACHE_SINONIMOS = {}

    clave = (palabra or "").strip().lower()
    if not clave:
        return []
    if clave in _CACHE_SINONIMOS:
        return list(_CACHE_SINONIMOS[clave])
    for base, lista in _CACHE_SINONIMOS.items():
        if clave in lista:
            return [base] + [s for s in lista if s != clave]
    return []


def calcular_racha_y_franja(registros_diario: List[dict]) -> Tuple[int, str]:
    """Calcula la racha de días consecutivos escribiendo y la mejor franja horaria."""
    fechas_activas = set()
    franjas: Counter[str] = Counter()

    for r in registros_diario or []:
        dif = int(r.get("palabras_fin", 0)) - int(r.get("palabras_inicio", 0))
        if dif > 0 or int(r.get("palabras_fin", 0)) > 0:
            try:
                fechas_activas.add(date.fromisoformat(r["fecha"]))
            except (ValueError, KeyError):
                continue
        fr = (r.get("franja_horaria") or "").strip()
        if fr:
            franjas[fr] += max(1, dif)

    if not fechas_activas:
        return 0, "—"

    hoy = date.today()
    cursor = hoy if hoy in fechas_activas else (hoy - timedelta(days=1))
    racha = 0
    while cursor in fechas_activas:
        racha += 1
        cursor -= timedelta(days=1)

    mejor_franja = franjas.most_common(1)[0][0] if franjas else "—"
    return racha, mejor_franja


def franja_horaria_actual() -> str:
    hora = datetime.now().hour
    if 5 <= hora < 12:
        return "Mañana (05–12 h)"
    if 12 <= hora < 19:
        return "Tarde (12–19 h)"
    return "Noche (19–05 h)"
