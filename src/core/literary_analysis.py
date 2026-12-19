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
_VOCALES_FUERTES = set("aeoáéó")
_VOCALES_DEBILES_TONICAS = set("íú")


def _contar_silabas_palabra(palabra: str) -> int:
    """Cuenta sílabas en español aplicando reglas de diptongo, triptongo, hiato y u muda."""
    limpia = (palabra or "").strip().lower()
    if not limpia:
        return 1
    # Eliminar 'u' muda en qu+e/i y gu+e/i (conservando 'ü')
    limpia = re.sub(r"([qg])u(?=[eiéí])", r"\1", limpia)
    grupos = _RE_SILABAS_GRUPO.findall(limpia)
    if not grupos:
        return 1

    total = 0
    for g in grupos:
        sil = 1
        for prev, curr in zip(g, g[1:]):
            if (
                (prev in _VOCALES_FUERTES and curr in _VOCALES_FUERTES)
                or prev in _VOCALES_DEBILES_TONICAS
                or curr in _VOCALES_DEBILES_TONICAS
                or prev == curr
            ):
                sil += 1
        total += sil
    return max(1, total)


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


def analizar_ritmo_detallado(
    texto: str,
    max_palabras_parrafo: int = 120,
    max_oraciones_largas: int = 3,
) -> dict:
    """Calcula longitudes de oración (para gráfico de ritmo) y detecta párrafos sobrecargados."""
    if not texto or not texto.strip():
        return {"longitudes_oraciones": [], "parrafos_sobrecargados": []}

    longitudes: List[int] = []
    for oracion in _RE_ORACIONES.split(texto):
        n = len(_RE_PALABRA.findall(oracion))
        if n > 0:
            longitudes.append(n)

    sobrecargados: List[dict] = []
    for idx_p, par in enumerate(texto.splitlines(), start=1):
        pals_par = len(_RE_PALABRA.findall(par))
        if pals_par == 0:
            continue
        largas_seguidas = 0
        max_seguidas = 0
        for orac in _RE_ORACIONES.split(par):
            n_o = len(_RE_PALABRA.findall(orac))
            if n_o >= 25:
                largas_seguidas += 1
                max_seguidas = max(max_seguidas, largas_seguidas)
            elif n_o > 0:
                largas_seguidas = 0

        if pals_par > max_palabras_parrafo:
            sobrecargados.append({"parrafo": idx_p, "palabras": pals_par, "motivo": "extenso"})
        elif max_seguidas >= max_oraciones_largas:
            sobrecargados.append({"parrafo": idx_p, "palabras": pals_par, "motivo": "oraciones largas"})

    return {
        "longitudes_oraciones": longitudes[:40],
        "parrafos_sobrecargados": sobrecargados[:5],
    }


def _es_inicio_oracion(texto: str, pos: int) -> bool:
    i = pos - 1
    while i >= 0 and texto[i] in " \t\"'«»“”()":
        i -= 1
    if i < 0:
        return True
    return texto[i] in ".!?…\n—¿¡"


def detectar_repeticiones_cercanas(
    texto: str,
    top_n: int = 5,
    nombres_personajes: set[str] | None = None,
    ventana: int = 200,
) -> List[dict]:
    """Detecta palabras repetidas en una ventana cercana (200 palabras), excluyendo nombres propios."""
    if not texto or not texto.strip():
        return []

    excluir = set()
    for nombre in nombres_personajes or ():
        for parte in _RE_PALABRA.findall(nombre):
            if parte:
                excluir.add(parte.lower())

    # Primera pasada: detectar nombres propios (mayúscula a mitad de oración al menos una vez)
    # y recopilar tokens candidatos para excluirlos en todas sus apariciones.
    tokens_brutos: List[Tuple[str, int]] = []
    offset_base = 0
    for idx_p, parrafo in enumerate(texto.splitlines(), start=1):
        for m in _RE_PALABRA.finditer(parrafo):
            pal = m.group(0)
            low = pal.lower()
            if len(low) <= 3 or low in _STOPWORDS_ES or low in excluir:
                continue
            if pal[0].isupper() and not _es_inicio_oracion(texto, offset_base + m.start()):
                excluir.add(low)
                continue
            tokens_brutos.append((low, idx_p))
        offset_base += len(parrafo) + 1

    ocurrencias: List[Tuple[str, int]] = [
        (low, idx_p) for low, idx_p in tokens_brutos if low not in excluir
    ]

    if not ocurrencias:
        return []

    mejores: Dict[str, Tuple[int, int]] = {}  # palabra -> (max_cnt, parrafo_inicio)
    conteo_win: Counter[str] = Counter()
    izq = 0
    for der, (pal_der, _par_der) in enumerate(ocurrencias):
        conteo_win[pal_der] += 1
        while der - izq >= ventana:
            pal_izq, _ = ocurrencias[izq]
            conteo_win[pal_izq] -= 1
            if conteo_win[pal_izq] <= 0:
                del conteo_win[pal_izq]
            izq += 1
        cnt = conteo_win[pal_der]
        if cnt >= 2:
            prev_cnt, _ = mejores.get(pal_der, (0, 0))
            if cnt > prev_cnt:
                # Ubicar el primer párrafo dentro de la ventana donde aparece pal_der
                primer_par = next(
                    (ocurrencias[k][1] for k in range(izq, der + 1) if ocurrencias[k][0] == pal_der),
                    _par_der,
                )
                mejores[pal_der] = (cnt, primer_par)

    ordenados = sorted(mejores.items(), key=lambda item: (-item[1][0], item[1][1], item[0]))
    return [
        {"palabra": pal, "cantidad": cnt, "parrafo": par}
        for pal, (cnt, par) in ordenados[:top_n]
    ]


def detectar_repeticiones(
    texto: str,
    top_n: int = 5,
    nombres_personajes: set[str] | None = None,
    ventana: int = 200,
) -> List[Tuple[str, int]]:
    """Devuelve las palabras > 3 letras más repetidas en ventana cercana (compatibilidad)."""
    return [
        (item["palabra"], item["cantidad"])
        for item in detectar_repeticiones_cercanas(
            texto, top_n=top_n, nombres_personajes=nombres_personajes, ventana=ventana
        )
    ]


MULETILLAS_DEFECTO: List[str] = [
    "entonces",
    "bueno",
    "de repente",
    "así que",
    "la verdad",
    "de alguna forma",
    "sin embargo",
    "en ese momento",
    "un poco",
    "pues",
    "o sea",
    "es decir",
    "al final",
    "de hecho",
]


def calcular_tiempo_lectura_minutos(total_palabras: int, ppm: int = 200) -> int:
    """Estima el tiempo de lectura en minutos a 200 palabras por minuto."""
    if total_palabras <= 0 or ppm <= 0:
        return 0
    return max(1, round(total_palabras / ppm))


def detectar_muletillas(
    texto: str,
    lista_muletillas: List[str] | None = None,
    top_n: int = 5,
) -> List[dict]:
    """Detecta muletillas (n-gramas de 1 a 3 palabras) que superan 1 cada 300 palabras."""
    if not texto or not texto.strip():
        return []

    objetivos: List[tuple[tuple[str, ...], str]] = []
    for raw in (lista_muletillas if lista_muletillas is not None else MULETILLAS_DEFECTO):
        limpia = " ".join(_RE_PALABRA.findall((raw or "").lower()))
        if not limpia:
            continue
        tokens_m = tuple(limpia.split())
        if 1 <= len(tokens_m) <= 3:
            objetivos.append((tokens_m, limpia))
    if not objetivos:
        return []

    tokens_doc: List[tuple[str, int]] = []
    for idx_par, linea in enumerate(texto.splitlines(), start=1):
        for pal in _RE_PALABRA.findall(linea):
            tokens_doc.append((pal.lower(), idx_par))

    total_palabras = len(tokens_doc)
    if total_palabras == 0:
        return []

    umbral = max(1.0, total_palabras / 300.0)
    solo_palabras = [t[0] for t in tokens_doc]
    resultados: List[dict] = []

    for ngram, etiqueta in objetivos:
        k = len(ngram)
        if k > total_palabras:
            continue
        conteo = 0
        primer_par = 1
        for i in range(total_palabras - k + 1):
            if tuple(solo_palabras[i : i + k]) == ngram:
                if conteo == 0:
                    primer_par = tokens_doc[i][1]
                conteo += 1
        if conteo > umbral:
            resultados.append({"palabra": etiqueta, "cantidad": conteo, "parrafo": primer_par})

    resultados.sort(key=lambda d: (-d["cantidad"], d["parrafo"], d["palabra"]))
    return resultados[:top_n]


_FORMAS_IRREGULARES = {
    "dijo": "decir", "decía": "decir", "dicho": "decir", "digo": "decir", "dicen": "decir",
    "vio": "ver", "veía": "ver", "visto": "ver", "ven": "ver",
    "oyó": "oír", "oía": "oír", "oído": "oír",
    "fue": "ir", "iban": "ir", "ido": "ir",
    "vino": "venir", "venía": "venir", "venido": "venir",
    "hizo": "hacer", "hacía": "hacer", "hecho": "hacer",
    "tuvo": "tener", "tenía": "tener", "tenido": "tener",
    "supo": "saber", "sabía": "saber", "sabido": "saber",
    "quiso": "querer", "quería": "querer", "querido": "querer",
    "sintió": "sentir", "sentía": "sentir", "sentido": "sentir",
    "durmió": "dormir", "dormía": "dormir", "dormido": "dormir",
    "murió": "morir", "moría": "morir", "muerto": "morir",
    "leyó": "leer", "leía": "leer", "leído": "leer",
    "escribió": "escribir", "escribía": "escribir", "escrito": "escribir",
}


def _candidatos_lema(clave: str) -> List[str]:
    cands = [clave]
    if clave in _FORMAS_IRREGULARES:
        cands.append(_FORMAS_IRREGULARES[clave])
    if len(clave) > 4 and clave.endswith("ces"):
        cands.append(clave[:-3] + "z")
    if len(clave) > 4 and clave.endswith("es"):
        cands.append(clave[:-2])
    if len(clave) > 3 and clave.endswith("s"):
        cands.append(clave[:-1])
    if len(clave) > 3 and clave.endswith("a"):
        cands.append(clave[:-1] + "o")
    for suf in ("ando", "ado", "aba", "aban", "aron", "ó", "é"):
        if len(clave) > len(suf) + 2 and clave.endswith(suf):
            cands.append(clave[: -len(suf)] + "ar")
    for suf in ("iendo", "ido", "ía", "ían", "ieron", "ió"):
        if len(clave) > len(suf) + 2 and clave.endswith(suf):
            raiz = clave[: -len(suf)]
            cands.append(raiz + "er")
            cands.append(raiz + "ir")
    return cands


def buscar_sinonimos(palabra: str) -> List[str]:
    """Busca sinónimos locales en assets/sinonimos_es.json con lematización básica."""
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
    for cand in _candidatos_lema(clave):
        if cand in _CACHE_SINONIMOS:
            return list(_CACHE_SINONIMOS[cand])
        for base, lista in _CACHE_SINONIMOS.items():
            if cand in lista:
                return [base] + [s for s in lista if s != cand]
    return []


def calcular_racha_y_franja(registros_diario: List[dict]) -> Tuple[int, str]:
    """Calcula la racha de días consecutivos escribiendo y la mejor franja horaria."""
    fechas_activas = set()
    franjas: Counter[str] = Counter()

    for r in registros_diario or []:
        dif = int(r.get("palabras_fin", 0)) - int(r.get("palabras_inicio", 0))
        if dif > 0:
            try:
                fechas_activas.add(date.fromisoformat(r["fecha"]))
            except (ValueError, KeyError):
                continue
            fr = (r.get("franja_horaria") or "").strip()
            if fr:
                franjas[fr] += dif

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
