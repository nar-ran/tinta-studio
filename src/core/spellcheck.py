"""Corrector ortográfico local en español y resaltador visual para el lienzo."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat, QTextDocument

_RUTA_TESAURO = Path(__file__).resolve().parent.parent.parent / "assets" / "sinonimos_es.json"

_PALABRAS_BASE_ES: frozenset[str] = frozenset({
    # Artículos, pronombres, preposiciones, conjunciones, adverbios frecuentes
    "el", "la", "los", "las", "un", "una", "unos", "unas", "lo", "al", "del",
    "yo", "tú", "tu", "él", "ella", "ello", "nosotros", "nosotras", "vosotros",
    "ellos", "ellas", "usted", "ustedes", "me", "te", "se", "nos", "os", "le", "les",
    "mi", "mis", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras",
    "mío", "mía", "tuyo", "tuya", "suyo", "suya", "este", "esta", "estos", "estas",
    "ese", "esa", "esos", "esas", "aquel", "aquella", "aquellos", "aquellas",
    "esto", "eso", "aquello", "que", "qué", "quien", "quién", "quienes", "cual", "cuál",
    "cuyo", "cuya", "donde", "dónde", "cuando", "cuándo", "como", "cómo", "cuanto", "cuánto",
    "a", "ante", "bajo", "cabe", "con", "contra", "de", "desde", "durante", "en",
    "entre", "hacia", "hasta", "mediante", "para", "por", "según", "sin", "so",
    "sobre", "tras", "versus", "vía",
    "y", "e", "ni", "o", "u", "pero", "mas", "sino", "aunque", "porque", "pues",
    "si", "sí", "no", "ya", "aún", "aun", "todavía", "siempre", "nunca", "jamás",
    "también", "tampoco", "muy", "más", "menos", "tan", "tanto", "algo", "nada",
    "alguien", "nadie", "todo", "toda", "todos", "todas", "otro", "otra", "otros", "otras",
    "mismo", "misma", "mismos", "mismas", "cada", "varios", "varias", "poco", "poca",
    "mucho", "mucha", "muchos", "muchas", "demasiado", "bastante", "casi", "apenas",
    "aquí", "ahí", "allí", "acá", "allá", "cerca", "lejos", "arriba", "abajo",
    "dentro", "fuera", "delante", "detrás", "encima", "debajo", "antes", "después",
    "luego", "entonces", "ahora", "hoy", "ayer", "mañana", "pronto", "tarde", "temprano",
    "bien", "mal", "así", "mejor", "peor", "solo", "sólo", "quizá", "quizás", "acaso",
    # Verbos auxiliares y muy comunes (formas principales)
    "ser", "soy", "eres", "es", "somos", "son", "era", "eras", "éramos", "eran",
    "fue", "fui", "fuiste", "fuimos", "fueron", "será", "serán", "sería", "sea", "sean",
    "estar", "estoy", "estás", "está", "estamos", "están", "estaba", "estaban",
    "estuvo", "estuvieron", "estará", "estaría", "esté", "estén",
    "haber", "he", "has", "ha", "hay", "hemos", "han", "había", "habían", "hubo",
    "habrá", "habría", "haya", "hayan",
    "tener", "tengo", "tienes", "tiene", "tenemos", "tienen", "tenía", "tenían",
    "tuvo", "tuvieron", "tendrá", "tendría", "tenga",
    "hacer", "hago", "haces", "hace", "hacemos", "hacen", "hacía", "hizo", "hicieron",
    "hará", "haría", "haga", "hecho",
    "poder", "puedo", "puedes", "puede", "podemos", "pueden", "podía", "pudo", "pudieron",
    "podrá", "podría", "pueda",
    "decir", "digo", "dices", "dice", "decimos", "dicen", "decía", "dijo", "dijeron",
    "dirá", "dicho", "preguntó", "respondió", "susurró", "gritó", "murmuró",
    "ir", "voy", "vas", "va", "vamos", "van", "iba", "iban", "fue", "fueron", "irá", "vaya",
    "ver", "veo", "ves", "ve", "vemos", "ven", "veía", "vio", "vieron", "verá", "visto",
    "dar", "doy", "das", "da", "damos", "dan", "daba", "dio", "dieron", "dado",
    "saber", "sé", "sabes", "sabe", "sabemos", "saben", "sabía", "supo", "sabrá",
    "querer", "quiero", "quieres", "quiere", "queremos", "quieren", "quería", "quiso",
    "llegar", "llegó", "llegaron", "pasar", "pasó", "quedar", "quedó", "seguir", "sigues", "sigue",
    "parecer", "parece", "parecía", "dejar", "dejó", "sentir", "sentía", "sintió",
    "mirar", "miró", "miraba", "soplar", "soplaba", "caminar", "caminaba", "correr", "corría",
    "abrir", "abrió", "abierto", "cerrar", "cerró", "cerrado", "volver", "volvió", "vuelto",
    # Sustantivos y adjetivos cotidianos / literarios frecuentes
    "vez", "veces", "día", "días", "noche", "noches", "tiempo", "año", "años", "hora", "horas",
    "momento", "vida", "muerte", "mundo", "casa", "puerta", "ventana", "calle", "ciudad",
    "pueblo", "camino", "tierra", "cielo", "sol", "luna", "mar", "agua", "fuego", "aire", "viento",
    "sombra", "sombras", "luz", "luces", "oscuridad", "silencio", "voz", "voces", "palabra", "palabras",
    "nombre", "historia", "libro", "página", "capítulo", "prólogo", "epílogo", "texto",
    "hombre", "mujer", "niño", "niña", "persona", "gente", "amigo", "amiga", "familia",
    "ojo", "ojos", "mano", "manos", "cara", "rostro", "cabeza", "corazón", "cuerpo", "paso", "pasos",
    "tejado", "tejados", "antiguo", "antigua", "antiguos", "antiguas", "nuevo", "nueva", "nuevos", "nuevas",
    "grande", "grandes", "pequeño", "pequeña", "largo", "larga", "alto", "alta", "bajo", "baja",
    "bueno", "buena", "malo", "mala", "primer", "primero", "primera", "último", "última",
    "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "cien", "mil",
    "pruebas", "prueba", "ejemplo", "ejemplos", "manuscrito", "tinta",
})

_RE_PALABRA = re.compile(r"\b[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2,}\b")
_RE_ROMANO = re.compile(r"^[IVXLCDM]+$")


def _cargar_vocabulario_es() -> frozenset[str]:
    palabras: set[str] = set(_PALABRAS_BASE_ES)
    if _RUTA_TESAURO.exists():
        try:
            datos = json.loads(_RUTA_TESAURO.read_text(encoding="utf-8"))
            if isinstance(datos, dict):
                for clave, lista in datos.items():
                    c = str(clave).strip().lower()
                    if c and " " not in c:
                        palabras.add(c)
                    if isinstance(lista, list):
                        for item in lista:
                            w = str(item).strip().lower()
                            if w and " " not in w:
                                palabras.add(w)
        except (OSError, ValueError):
            pass
    return frozenset(palabras)


class CorrectorOrtograficoES:
    """Corrector ortográfico ligero en español basado en diccionario local."""

    def __init__(self):
        self._vocab: frozenset[str] = _cargar_vocabulario_es()
        self._ignoradas: set[str] = set()

    def establecer_ignoradas(self, palabras: set[str] | list[str]) -> None:
        self._ignoradas = {str(p).strip().lower() for p in palabras if str(p).strip()}

    def es_valida(self, palabra: str) -> bool:
        if not palabra or len(palabra) < 2:
            return True
        if _RE_ROMANO.match(palabra):
            return True
        # Nombres propios (inicial mayúscula) se omiten para no marcar personajes o lugares
        if palabra[0].isupper():
            return True

        p = unicodedata.normalize("NFC", palabra.lower())
        if p in self._vocab or p in self._ignoradas:
            return True

        # Flexiones simples de plural / adverbio / participio / gerundio
        if p.endswith("s") and p[:-1] in self._vocab:
            return True
        if p.endswith("es") and len(p) > 4 and p[:-2] in self._vocab:
            return True
        if p.endswith("mente") and len(p) > 7:
            raiz = p[:-5]
            if raiz in self._vocab or (raiz.endswith("a") and (raiz[:-1] + "o") in self._vocab):
                return True
        for suf_v in ("ando", "iendo", "ado", "ido", "aba", "aban", "aron", "ieron"):
            if p.endswith(suf_v) and len(p) > len(suf_v) + 2:
                base = p[: -len(suf_v)]
                if (base + "ar") in self._vocab or (base + "er") in self._vocab or (base + "ir") in self._vocab:
                    return True
        return False


class CorrectorOrtograficoHighlighter(QSyntaxHighlighter):
    """Subraya con línea ondulada #E06C75 palabras fuera del vocabulario español."""

    def __init__(self, document: QTextDocument | None = None, activo: bool = True, parent=None):
        super().__init__(parent if parent is not None else document)
        self.corrector = CorrectorOrtograficoES()
        self._activo = activo
        self._fmt_error = QTextCharFormat()
        self._fmt_error.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
        self._fmt_error.setUnderlineColor(QColor("#E06C75"))
        self._re_palabra = QRegularExpression(
            r"\b[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2,}\b",
            QRegularExpression.PatternOption.UseUnicodePropertiesOption,
        )
        if parent is not None and document is not None:
            self.setDocument(document)

    def activo(self) -> bool:
        return self._activo

    def establecer_activo(self, activo: bool) -> None:
        if self._activo == activo:
            return
        self._activo = activo
        self.rehighlight()

    def establecer_nombres_propios(self, nombres: list[str] | set[str]) -> None:
        tokens: set[str] = set()
        for n in nombres or []:
            for part in str(n).split():
                if len(part) >= 2:
                    tokens.add(part.lower())
        self.corrector.establecer_ignoradas(tokens)
        if self._activo:
            self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        if not self._activo or not text:
            return
        # Ignorar el separador "* * *" o encabezados en mayúsculas sostenidas
        if text.strip() == "* * *" or text.isupper():
            return
        it = self._re_palabra.globalMatch(text)
        while it.hasNext():
            m = it.next()
            palabra = m.captured(0)
            if not self.corrector.es_valida(palabra):
                self.setFormat(m.capturedStart(0), m.capturedLength(0), self._fmt_error)
