"""Corrector ortográfico local en español (Hunspell RLA-ES vía spylls) y resaltador para el lienzo."""

from __future__ import annotations

import importlib.util
import json
import re
import threading
import unicodedata
from pathlib import Path

import shiboken6
from PySide6.QtCore import QRegularExpression, Qt
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat, QTextDocument

_RUTA_TESAURO = Path(__file__).resolve().parent.parent.parent / "assets" / "sinonimos_es.json"
_DIR_DICTS = Path(__file__).resolve().parent.parent.parent / "assets" / "dictionaries"
_RUTA_DICC_ES = _DIR_DICTS / "es_ES"
_RUTA_DICC_EN = _DIR_DICTS / "en_US"

_PALABRAS_BASE_ES: frozenset[str] = frozenset({
    "el", "la", "los", "las", "un", "una", "unos", "unas", "lo", "al", "del",
    "yo", "tú", "tu", "él", "ella", "ello", "nosotros", "nosotras", "vosotros",
    "ellos", "ellas", "usted", "ustedes", "me", "te", "se", "nos", "os", "le", "les",
    "mi", "mis", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras",
    "este", "esta", "estos", "estas", "ese", "esa", "esos", "esas", "aquel", "aquella",
    "que", "qué", "quien", "quién", "donde", "dónde", "cuando", "cuándo", "como", "cómo",
    "a", "ante", "bajo", "con", "contra", "de", "desde", "durante", "en", "entre",
    "hacia", "hasta", "para", "por", "según", "sin", "sobre", "tras",
    "y", "e", "ni", "o", "u", "pero", "sino", "aunque", "porque", "si", "sí", "no",
    "ya", "aún", "aun", "todavía", "siempre", "nunca", "también", "tampoco",
    "muy", "más", "menos", "tan", "tanto", "algo", "nada", "todo", "toda", "todos", "todas",
})

_RE_ROMANO = re.compile(r"^[IVXLCDM]+$")
_RE_URL = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
_HUNSPELL_CACHE: dict[str, object | None] = {}
_HUNSPELL_LOCKS: dict[str, threading.Lock] = {
    "es": threading.Lock(),
    "en": threading.Lock(),
}


def obtener_diccionario_hunspell(idioma: str = "es"):
    clave = "en" if str(idioma or "").lower().startswith("en") else "es"
    if clave in _HUNSPELL_CACHE:
        return _HUNSPELL_CACHE[clave]
    with _HUNSPELL_LOCKS[clave]:
        if clave not in _HUNSPELL_CACHE:
            ruta = _RUTA_DICC_EN if clave == "en" else _RUTA_DICC_ES
            dicc = None
            if ruta.with_suffix(".dic").exists() and ruta.with_suffix(".aff").exists():
                try:
                    from spylls.hunspell import Dictionary
                    dicc = Dictionary.from_files(str(ruta))
                except Exception:
                    dicc = None
            _HUNSPELL_CACHE[clave] = dicc
    return _HUNSPELL_CACHE[clave]


def _obtener_diccionario_hunspell():
    return obtener_diccionario_hunspell("es")


def diccionario_hunspell_disponible() -> bool:
    """Indica si el diccionario Hunspell completo (spylls + .dic/.aff) está disponible."""
    if "es" in _HUNSPELL_CACHE:
        return _HUNSPELL_CACHE["es"] is not None
    return (
        importlib.util.find_spec("spylls") is not None
        and _RUTA_DICC_ES.with_suffix(".dic").exists()
        and _RUTA_DICC_ES.with_suffix(".aff").exists()
    )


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
    """Corrector ortográfico en español respaldado por Hunspell RLA-ES (spylls)."""

    def __init__(self, cargar_ahora: bool = True):
        self._hunspell = _obtener_diccionario_hunspell() if cargar_ahora else _HUNSPELL_CACHE.get("es")
        self._vocab: frozenset[str] = _cargar_vocabulario_es()
        self._nombres_propios: set[str] = set()
        self._ignoradas_proyecto: set[str] = set()
        self._diccionario_usuario: set[str] = set()

    def asegurar_hunspell(self) -> None:
        if self._hunspell is None:
            self._hunspell = _obtener_diccionario_hunspell()

    def establecer_ignoradas(self, palabras: set[str] | list[str]) -> None:
        self._nombres_propios = {str(p).strip().lower() for p in palabras if str(p).strip()}

    def establecer_ignoradas_proyecto(self, palabras: set[str] | list[str]) -> None:
        self._ignoradas_proyecto = {str(p).strip().lower() for p in palabras if str(p).strip()}

    def establecer_diccionario_usuario(self, palabras: set[str] | list[str]) -> None:
        self._diccionario_usuario = {str(p).strip().lower() for p in palabras if str(p).strip()}

    def ignorar_palabra(self, palabra: str) -> None:
        p = unicodedata.normalize("NFC", str(palabra or "").strip().lower())
        if p:
            self._ignoradas_proyecto.add(p)

    def agregar_al_diccionario(self, palabra: str) -> None:
        p = unicodedata.normalize("NFC", str(palabra or "").strip().lower())
        if p:
            self._diccionario_usuario.add(p)

    def es_valida(self, palabra: str) -> bool:
        if not palabra or len(palabra) < 2:
            return True
        if _RE_ROMANO.match(palabra):
            return True
        # Nombres propios (inicial mayúscula) se omiten para no marcar personajes o lugares
        if palabra[0].isupper():
            return True

        p = unicodedata.normalize("NFC", palabra.lower())
        if p in self._nombres_propios or p in self._ignoradas_proyecto or p in self._diccionario_usuario:
            return True

        if self._hunspell is not None:
            if self._hunspell.lookup(p) or self._hunspell.lookup(palabra):
                return True
            return False

        return p in self._vocab

    def sugerir(self, palabra: str, max_sug: int = 5) -> list[str]:
        if not palabra or self._hunspell is None:
            return []
        try:
            sugs = list(self._hunspell.suggest(palabra))
            return sugs[:max_sug]
        except Exception:
            return []


class CorrectorOrtograficoHighlighter(QSyntaxHighlighter):
    """Subraya con línea ondulada #E06C75 palabras fuera del diccionario español."""

    def __init__(self, document: QTextDocument | None = None, activo: bool = False, parent=None):
        super().__init__(parent if parent is not None else document)
        self.corrector = CorrectorOrtograficoES(cargar_ahora=False)
        self._activo = activo
        self._tarea_dicc = None
        self._fmt_error = QTextCharFormat()
        self._fmt_error.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
        self._fmt_error.setUnderlineColor(QColor("#D94A56"))
        self._re_palabra = QRegularExpression(
            r"\b[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2,}\b",
            QRegularExpression.PatternOption.UseUnicodePropertiesOption,
        )
        if parent is not None and document is not None:
            self.setDocument(document)
        self.destroyed.connect(self._cancelar_carga_dicc)
        if activo:
            self._cargar_hunspell_async()

    def _cancelar_carga_dicc(self, *_args) -> None:
        if self._tarea_dicc is not None:
            self._tarea_dicc.cancelar()
            self._tarea_dicc = None

    def _al_terminar_hunspell(self, dicc) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = self._tarea_dicc
        self._tarea_dicc = None
        if tarea is not None and tarea.cancelada:
            return
        self.corrector._hunspell = dicc
        if self._activo:
            from PySide6.QtCore import QSignalBlocker

            editor = self.parent()
            bloqueo = QSignalBlocker(editor) if editor is not None else None
            try:
                self.rehighlight()
            finally:
                del bloqueo

    def _cargar_hunspell_async(self) -> None:
        if self.corrector._hunspell is not None or self._tarea_dicc is not None:
            return
        if "es" in _HUNSPELL_CACHE:
            self.corrector._hunspell = _HUNSPELL_CACHE["es"]
            return
        from PySide6.QtCore import QThreadPool
        from src.core.tareas_async import TareaRunnable

        tarea = TareaRunnable(_obtener_diccionario_hunspell)
        tarea.signals.terminado.connect(self._al_terminar_hunspell, Qt.ConnectionType.QueuedConnection)
        self._tarea_dicc = tarea
        QThreadPool.globalInstance().start(tarea)

    def actualizar_color_papel(self, paper_hex: str) -> None:
        es_oscuro = QColor(paper_hex).lightnessF() < 0.4
        self._fmt_error.setUnderlineColor(QColor("#FF7A85" if es_oscuro else "#D94A56"))

    def activo(self) -> bool:
        return self._activo

    def establecer_activo(self, activo: bool) -> None:
        if activo:
            self._cargar_hunspell_async()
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
            from PySide6.QtCore import QSignalBlocker

            editor = self.parent()
            bloqueo = QSignalBlocker(editor) if editor is not None else None
            try:
                self.rehighlight()
            finally:
                del bloqueo

    def ignorar_palabra(self, palabra: str) -> None:
        self.corrector.ignorar_palabra(palabra)
        if self._activo:
            from PySide6.QtCore import QSignalBlocker

            editor = self.parent()
            bloqueo = QSignalBlocker(editor) if editor is not None else None
            try:
                self.rehighlight()
            finally:
                del bloqueo

    def agregar_al_diccionario(self, palabra: str) -> None:
        self.corrector.agregar_al_diccionario(palabra)
        if self._activo:
            from PySide6.QtCore import QSignalBlocker

            editor = self.parent()
            bloqueo = QSignalBlocker(editor) if editor is not None else None
            try:
                self.rehighlight()
            finally:
                del bloqueo

    def highlightBlock(self, text: str) -> None:
        if not self._activo or not text:
            return
        if text.strip() == "* * *" or text.isupper():
            return

        rangos_url = [m.span() for m in _RE_URL.finditer(text)]
        it = self._re_palabra.globalMatch(text)
        while it.hasNext():
            m = it.next()
            inicio = m.capturedStart(0)
            largo = m.capturedLength(0)
            if any(u_ini <= inicio < u_fin for u_ini, u_fin in rangos_url):
                continue
            palabra = m.captured(0)
            if not self.corrector.es_valida(palabra):
                self.setFormat(inicio, largo, self._fmt_error)
