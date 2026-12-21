"""Cliente opcional para revisión gramatical en línea con LanguageTool (R11-04..07)."""

from __future__ import annotations

import importlib
import json
import time
from typing import Callable
from urllib.parse import urlencode

import shiboken6
from PySide6.QtCore import QByteArray, QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from src.core.config import obtener_settings

LT_SERVIDOR_DEFECTO = "https://api.languagetool.org"
LT_WEB_URL = "https://languagetool.org"
LT_PRIVACIDAD_URL = "https://languagetool.org/legal/privacy"
LT_MAX_BYTES_BLOQUE = 18 * 1024
LT_MAX_PETICIONES_MIN = 20
LT_MAX_BYTES_MIN = 75 * 1024
LT_VENTANA_SEG = 60.0

_KEYRING_SERVICIO = "TintaStudio_LanguageTool"


def utf16_a_py_index(texto: str, utf16_offset: int) -> int:
    """Convierte un desplazamiento en unidades UTF-16 (Java/LanguageTool) a índice Python."""
    if utf16_offset <= 0 or not texto:
        return 0
    raw = texto.encode("utf-16-le")
    max_units = len(raw) // 2
    u = min(int(utf16_offset), max_units)
    return len(raw[: u * 2].decode("utf-16-le", errors="ignore"))


def utf16_span_a_py(texto: str, utf16_offset: int, utf16_length: int) -> tuple[int, int]:
    """Convierte (offset, length) UTF-16 a tupla (start, end) en índices Python."""
    inicio = utf16_a_py_index(texto, utf16_offset)
    fin = utf16_a_py_index(texto, max(0, utf16_offset) + max(0, utf16_length))
    return inicio, max(inicio, fin)


def dividir_en_bloques_utf8(texto: str, max_bytes: int = LT_MAX_BYTES_BLOQUE) -> list[tuple[int, str]]:
    """Divide texto en bloques <= max_bytes UTF-8 cortando entre párrafos (sin partir párrafos)."""
    if not texto:
        return []
    limite = max(256, int(max_bytes))
    lineas = texto.splitlines(keepends=True)
    bloques: list[tuple[int, str]] = []
    actual: list[str] = []
    bytes_actual = 0
    offset_actual = 0
    offset_bloque = 0

    for ln in lineas:
        b_ln = len(ln.encode("utf-8"))
        if actual and (bytes_actual + b_ln) > limite:
            bloques.append((offset_bloque, "".join(actual)))
            actual = []
            bytes_actual = 0
            offset_bloque = offset_actual

        if b_ln > limite:
            # Párrafo excepcional mayor que el límite: partir por palabras/caracteres sin pasarse
            pos_ln = 0
            while pos_ln < len(ln):
                trozo = ln[pos_ln:]
                while len(trozo.encode("utf-8")) > limite and len(trozo) > 1:
                    trozo = trozo[: max(1, len(trozo) // 2)]
                bloques.append((offset_actual + pos_ln, trozo))
                pos_ln += len(trozo)
            offset_actual += len(ln)
            offset_bloque = offset_actual
            continue

        actual.append(ln)
        bytes_actual += b_ln
        offset_actual += len(ln)

    if actual:
        bloques.append((offset_bloque, "".join(actual)))
    return bloques


def _obtener_modulo_keyring():
    try:
        return importlib.import_module("keyring")
    except Exception:
        return None


def keyring_disponible() -> bool:
    return _obtener_modulo_keyring() is not None


def guardar_api_key_lt(usuario: str, api_key: str) -> bool:
    """Guarda la clave API en keyring si está disponible; si no, en QSettings. Devuelve True si usó keyring."""
    settings = obtener_settings()
    clave = (api_key or "").strip()
    kr = _obtener_modulo_keyring()
    if kr is not None:
        try:
            cuenta = (usuario or "default").strip() or "default"
            if clave:
                kr.set_password(_KEYRING_SERVICIO, cuenta, clave)
            else:
                try:
                    kr.delete_password(_KEYRING_SERVICIO, cuenta)
                except Exception:
                    pass
            settings.remove("herramientas/lt_api_key")
            return True
        except Exception:
            pass
    if clave:
        settings.setValue("herramientas/lt_api_key", clave)
    else:
        settings.remove("herramientas/lt_api_key")
    return False


def cargar_api_key_lt(usuario: str = "") -> str:
    kr = _obtener_modulo_keyring()
    if kr is not None:
        try:
            cuenta = (usuario or "default").strip() or "default"
            val = kr.get_password(_KEYRING_SERVICIO, cuenta)
            if val:
                return str(val)
        except Exception:
            pass
    return str(obtener_settings().value("herramientas/lt_api_key", "") or "")


class LanguageToolClient(QObject):
    """Cliente asíncrono con cola de límites (20 req/min y 75 KB/min) sobre QNetworkAccessManager."""

    progreso = Signal(int, int)
    terminado = Signal(list)
    error = Signal(str)
    cancelado = Signal()

    def __init__(
        self,
        servidor: str = LT_SERVIDOR_DEFECTO,
        usuario: str = "",
        api_key: str = "",
        nam: QNetworkAccessManager | None = None,
        reloj_fn: Callable[[], float] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        base = (servidor or LT_SERVIDOR_DEFECTO).strip().rstrip("/")
        self.endpoint = f"{base}/v2/check"
        self.usuario = (usuario or "").strip()
        self.api_key = (api_key or "").strip()
        self._nam = nam or QNetworkAccessManager(self)
        self._reloj = reloj_fn or time.monotonic

        self._historial_envios: list[tuple[float, int]] = []
        self._cola: list[tuple[int, str, bool]] = []  # (offset_py, texto_bloque, ya_reintentado_413)
        self._total_bloques = 0
        self._completados = 0
        self._resultados: list[dict] = []
        self._reglas_desactivadas: set[str] = set()
        self._reply_actual: QNetworkReply | None = None
        self._bloque_actual: tuple[int, str, bool] | None = None
        self._cancelado = False
        self._activo = False
        self._timer_cola = QTimer(self)
        self._timer_cola.setSingleShot(True)
        self._timer_cola.timeout.connect(self._procesar_siguiente)

    def revisar_texto(self, texto: str, reglas_desactivadas: set[str] | None = None) -> None:
        if self._activo:
            self.cancelar()
        self._cancelado = False
        self._resultados = []
        self._reglas_desactivadas = set(reglas_desactivadas or set())
        bloques = dividir_en_bloques_utf8(texto, LT_MAX_BYTES_BLOQUE)
        if not bloques:
            self.terminado.emit([])
            return
        self._cola = [(off, blk, False) for off, blk in bloques]
        self._total_bloques = len(self._cola)
        self._completados = 0
        self._activo = True
        self._procesar_siguiente()

    def cancelar(self) -> None:
        self._cancelado = True
        self._activo = False
        self._timer_cola.stop()
        self._cola.clear()
        if self._reply_actual is not None:
            rep = self._reply_actual
            self._reply_actual = None
            rep.abort()
        self.cancelado.emit()

    def _espera_necesaria_seg(self, bytes_sig: int) -> float:
        ahora = self._reloj()
        corte = ahora - LT_VENTANA_SEG
        self._historial_envios = [(t, b) for t, b in self._historial_envios if t > corte]

        espera_req = 0.0
        if len(self._historial_envios) >= LT_MAX_PETICIONES_MIN:
            t_mas_viejo = self._historial_envios[0][0]
            espera_req = max(0.0, (t_mas_viejo + LT_VENTANA_SEG) - ahora)

        espera_bytes = 0.0
        total_b = sum(b for _, b in self._historial_envios)
        if self._historial_envios and (total_b + bytes_sig) > LT_MAX_BYTES_MIN:
            acum = total_b
            for t, b in self._historial_envios:
                acum -= b
                if (acum + bytes_sig) <= LT_MAX_BYTES_MIN:
                    espera_bytes = max(0.0, (t + LT_VENTANA_SEG) - ahora)
                    break
            else:
                espera_bytes = max(0.0, (self._historial_envios[-1][0] + LT_VENTANA_SEG) - ahora)
        return max(espera_req, espera_bytes)

    def _procesar_siguiente(self) -> None:
        if self._cancelado or not self._activo:
            return
        if not self._cola:
            self._activo = False
            self.terminado.emit(list(self._resultados))
            return

        offset_py, bloque, reintentado = self._cola[0]
        n_bytes = len(bloque.encode("utf-8"))
        espera = self._espera_necesaria_seg(n_bytes)
        if espera > 0.0:
            self._timer_cola.start(max(10, int(espera * 1000) + 5))
            return

        self._cola.pop(0)
        self._bloque_actual = (offset_py, bloque, reintentado)
        self._historial_envios.append((self._reloj(), n_bytes))
        self.progreso.emit(self._completados + 1, self._total_bloques)

        params = {
            "language": "es",
            "text": bloque,
            "disabledCategories": "TYPOS",
        }
        if self.usuario and self.api_key:
            params["username"] = self.usuario
            params["apiKey"] = self.api_key

        cuerpo = QByteArray(urlencode(params).encode("utf-8"))
        req = QNetworkRequest(QUrl(self.endpoint))
        req.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/x-www-form-urlencoded")
        reply = self._nam.post(req, cuerpo)
        self._reply_actual = reply
        reply.finished.connect(self._al_terminar_reply)

    def _al_terminar_reply(self) -> None:
        reply = self._reply_actual
        self._reply_actual = None
        bloque_info = self._bloque_actual
        self._bloque_actual = None
        if reply is None:
            return
        try:
            if self._cancelado:
                return

            status = int(reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) or 0)
            net_err = reply.error()

            if status == 413 and bloque_info is not None and not bloque_info[2]:
                off_py, txt_blk, _ = bloque_info
                mitad = max(256, len(txt_blk.encode("utf-8")) // 2)
                sub = dividir_en_bloques_utf8(txt_blk, mitad)
                if len(sub) >= 2:
                    self._total_bloques += len(sub) - 1
                    for rel_off, sub_txt in reversed(sub):
                        self._cola.insert(0, (off_py + rel_off, sub_txt, True))
                    self._procesar_siguiente()
                    return

            if status == 429:
                self._activo = False
                self._cola.clear()
                self.error.emit("Límite gratuito de LanguageTool alcanzado; inténtalo en un minuto")
                return

            if net_err != QNetworkReply.NetworkError.NoError:
                if status == 0 or net_err in (
                    QNetworkReply.NetworkError.ConnectionRefusedError,
                    QNetworkReply.NetworkError.HostNotFoundError,
                    QNetworkReply.NetworkError.TimeoutError,
                    QNetworkReply.NetworkError.NetworkSessionFailedError,
                    QNetworkReply.NetworkError.UnknownNetworkError,
                ):
                    msg = "Sin conexión: la revisión gramatical necesita internet"
                else:
                    msg = f"LanguageTool no respondió (código {status or int(net_err)})"
                self._activo = False
                self._cola.clear()
                self.error.emit(msg)
                return

            if status >= 400:
                self._activo = False
                self._cola.clear()
                self.error.emit(f"LanguageTool no respondió (código {status})")
                return

            raw = bytes(reply.readAll()).decode("utf-8", errors="replace")
            datos = json.loads(raw) if raw.strip() else {}
            if bloque_info is not None:
                off_py, txt_blk, _ = bloque_info
                for m in datos.get("matches", []):
                    rule_id = str(((m.get("rule") or {}).get("id")) or "").strip()
                    if rule_id and rule_id in self._reglas_desactivadas:
                        continue
                    s_rel, e_rel = utf16_span_a_py(
                        txt_blk,
                        int(m.get("offset", 0)),
                        int(m.get("length", 0)),
                    )
                    if e_rel <= s_rel:
                        continue
                    reps = [
                        str(r.get("value", ""))
                        for r in (m.get("replacements") or [])[:5]
                        if r.get("value") is not None
                    ]
                    self._resultados.append({
                        "start": off_py + s_rel,
                        "end": off_py + e_rel,
                        "message": str(m.get("message") or m.get("shortMessage") or "Sugerencia gramatical"),
                        "rule_id": rule_id,
                        "replacements": reps,
                    })

            self._completados += 1
            self._procesar_siguiente()
        except Exception:
            self._activo = False
            self._cola.clear()
            self.error.emit("LanguageTool no respondió (respuesta inválida)")
        finally:
            if isinstance(reply, QNetworkReply) and shiboken6.isValid(reply):
                reply.deleteLater()
