"""Tests de Ronda 11 Bloque C (R11-04..R11-07): LanguageTool en línea opcional."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs

from PySide6.QtCore import QByteArray, QObject, QTimer, Signal
from PySide6.QtNetwork import QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QApplication, QDialog

from src.core.config import obtener_settings
from src.core.languagetool_service import (
    LT_MAX_BYTES_BLOQUE,
    LT_MAX_BYTES_MIN,
    LT_MAX_PETICIONES_MIN,
    LanguageToolClient,
    dividir_en_bloques_utf8,
    utf16_span_a_py,
)
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import cargar_clave_config_bd
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow


class _FakeReply(QObject):
    finished = Signal()

    def __init__(
        self,
        status: int = 200,
        body: bytes = b"{}",
        net_error: QNetworkReply.NetworkError = QNetworkReply.NetworkError.NoError,
        parent=None,
    ):
        super().__init__(parent)
        self._status = status
        self._body = body
        self._net_error = net_error
        self._aborted = False
        QTimer.singleShot(0, self._emitir_fin)

    def _emitir_fin(self):
        if not self._aborted:
            self.finished.emit()

    def attribute(self, attr):
        if attr == QNetworkRequest.Attribute.HttpStatusCodeAttribute:
            return self._status
        return None

    def error(self):
        return self._net_error

    def readAll(self):
        return QByteArray(self._body)

    def abort(self):
        self._aborted = True

    def deleteLater(self):
        pass


class _FakeNAM(QObject):
    def __init__(self, handler, parent=None):
        super().__init__(parent)
        self._handler = handler
        self.llamadas: list[dict] = []

    def post(self, req: QNetworkRequest, data: QByteArray):
        raw = bytes(data).decode("utf-8")
        params = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(raw).items()}
        self.llamadas.append({"url": req.url().toString(), "params": params, "bytes": len(bytes(data))})
        status, body, net_err = self._handler(len(self.llamadas), params)
        return _FakeReply(status=status, body=body, net_error=net_err, parent=self)


def _crear_proyecto_prueba(tmp_path: Path) -> Path:
    ruta = tmp_path / "prueba_lt.tinta"
    crear_nuevo_proyecto(ruta, "Libro Prueba")
    return ruta


def test_r11_07_desactivado_por_defecto_y_cero_red(qapp, tmp_path, monkeypatch):
    ruta = _crear_proyecto_prueba(tmp_path)
    peticiones = []
    monkeypatch.setattr(
        "PySide6.QtNetwork.QNetworkAccessManager.post",
        lambda *a, **kw: peticiones.append((a, kw)),
    )

    win = MainWindow(ruta_proyecto=str(ruta))
    try:
        assert win.top_bar.act_gramatica.isVisible() is False
        assert obtener_settings().value("herramientas/lt_activo", False, type=bool) is False
        win._revisar_gramatica_online()
        QApplication.processEvents()
        assert peticiones == []
        assert win.editor_canvas.editor_texto._marcas_gramatica == []
    finally:
        win.close()


def test_r11_07_consentimiento_cancelado_no_activa(qapp, monkeypatch):
    settings = obtener_settings()
    settings.remove("herramientas/lt_activo")
    settings.remove("herramientas/lt_consentimiento_fecha")

    monkeypatch.setattr(QDialog, "exec", lambda self: int(QDialog.DialogCode.Rejected))
    dlg = PreferencesDialog()
    try:
        dlg.chk_lt_online.setChecked(True)
        assert dlg.chk_lt_online.isChecked() is False
        assert str(settings.value("herramientas/lt_consentimiento_fecha", "") or "") == ""
    finally:
        dlg.close()


def test_r11_07_division_60kb_y_cola_rate_limit(qapp):
    parrafo = ("Esto es un párrafo literario de prueba suficientemente largo para medir bytes. " * 6).strip() + "\n"
    texto = parrafo * 140  # > 60 KB
    assert len(texto.encode("utf-8")) > 60 * 1024

    bloques = dividir_en_bloques_utf8(texto, LT_MAX_BYTES_BLOQUE)
    assert len(bloques) >= 4
    reconstruido = ""
    for off, blk in bloques:
        assert off == len(reconstruido)
        assert len(blk.encode("utf-8")) <= LT_MAX_BYTES_BLOQUE
        assert blk.endswith("\n")
        reconstruido += blk
    assert reconstruido == texto

    # Cola con reloj mockeado: 21 bloques rápidos -> al llegar al 21 o superar 75 KB espera ventana
    tiempo = [100.0]
    nam = _FakeNAM(lambda idx, p: (200, json.dumps({"matches": []}).encode("utf-8"), QNetworkReply.NetworkError.NoError))
    client = LanguageToolClient(nam=nam, reloj_fn=lambda: tiempo[0])
    # Simular 20 envíos recientes en t=100.0
    client._historial_envios = [(100.0, 1024) for _ in range(LT_MAX_PETICIONES_MIN)]
    espera_req = client._espera_necesaria_seg(1024)
    assert espera_req >= 59.0

    # Simular límite de 75 KB/min
    client._historial_envios = [(100.0, LT_MAX_BYTES_MIN - 500)]
    espera_bytes = client._espera_necesaria_seg(1024)
    assert espera_bytes >= 59.0


def test_r11_07_emoji_utf16_offset(qapp, tmp_path, monkeypatch):
    texto = "😀 hola mundo"
    # En UTF-16: "😀" ocupa 2 unidades, " hola " = 6 -> "mundo" empieza en UTF-16 offset 8, length 5
    ini, fin = utf16_span_a_py(texto, 8, 5)
    assert texto[ini:fin] == "mundo"

    settings = obtener_settings()
    settings.setValue("herramientas/lt_activo", True)
    settings.setValue("herramientas/lt_consentimiento_fecha", "2026-12-20T12:00:00")

    ruta = _crear_proyecto_prueba(tmp_path)
    win = MainWindow(ruta_proyecto=str(ruta))
    win.editor_canvas.editor_texto.setPlainText(texto)
    try:
        assert win.top_bar.act_gramatica.isVisible() is True

        respuesta = {
            "matches": [
                {
                    "offset": 8,
                    "length": 5,
                    "message": "Sugerencia de prueba",
                    "replacements": [{"value": "tierra"}],
                    "rule": {"id": "REGLA_EMOJI"},
                }
            ]
        }

        def fake_post(_self, req, data):
            return _FakeReply(200, json.dumps(respuesta).encode("utf-8"), QNetworkReply.NetworkError.NoError, parent=_self)

        monkeypatch.setattr("PySide6.QtNetwork.QNetworkAccessManager.post", fake_post)
        win._revisar_gramatica_online()
        for _ in range(5):
            QApplication.processEvents()

        marcas = win.editor_canvas.editor_texto._marcas_gramatica
        assert len(marcas) == 1
        assert marcas[0]["cursor"].selectedText() == "mundo"
        assert not win.barra_estado.lbl_lt_atribucion.isHidden()
        assert "LanguageTool" in win.barra_estado.lbl_lt_atribucion.text()
    finally:
        win.close()


def test_r11_07_errores_429_413_y_sin_conexion_en_barra_estado(qapp, tmp_path, monkeypatch):
    settings = obtener_settings()
    settings.setValue("herramientas/lt_activo", True)
    settings.setValue("herramientas/lt_consentimiento_fecha", "2026-12-20T12:00:00")

    texto_orig = "Primer párrafo suficientemente largo.\nSegundo párrafo suficientemente largo." * 12
    ruta = _crear_proyecto_prueba(tmp_path)
    win = MainWindow(ruta_proyecto=str(ruta))
    win.editor_canvas.editor_texto.setPlainText(texto_orig)
    try:
        # 1) 429 -> mensaje en barra_estado, texto intacto
        monkeypatch.setattr(
            "PySide6.QtNetwork.QNetworkAccessManager.post",
            lambda _self, req, data: _FakeReply(429, b"", QNetworkReply.NetworkError.ProtocolFailure, parent=_self),
        )
        win._revisar_gramatica_online()
        for _ in range(5):
            QApplication.processEvents()
        assert "Límite gratuito" in win.barra_estado.lbl_aviso.text()
        assert win.editor_canvas.editor_texto.toPlainText() == texto_orig

        # 2) Sin conexión -> mensaje en barra_estado, texto intacto
        monkeypatch.setattr(
            "PySide6.QtNetwork.QNetworkAccessManager.post",
            lambda _self, req, data: _FakeReply(0, b"", QNetworkReply.NetworkError.HostNotFoundError, parent=_self),
        )
        win._revisar_gramatica_online()
        for _ in range(5):
            QApplication.processEvents()
        assert "Sin conexión" in win.barra_estado.lbl_aviso.text()
        assert win.editor_canvas.editor_texto.toPlainText() == texto_orig

        # 3) 413 -> divide y reintenta con éxito
        intentos = [0]

        def fake_post_413(_self, req, data):
            intentos[0] += 1
            if intentos[0] == 1:
                return _FakeReply(413, b"", QNetworkReply.NetworkError.ContentOperationNotPermittedError, parent=_self)
            return _FakeReply(200, json.dumps({"matches": []}).encode("utf-8"), QNetworkReply.NetworkError.NoError, parent=_self)

        monkeypatch.setattr("PySide6.QtNetwork.QNetworkAccessManager.post", fake_post_413)
        win._revisar_gramatica_online()
        for _ in range(10):
            QApplication.processEvents()
        assert intentos[0] >= 3
        assert "LanguageTool" in win.barra_estado.lbl_lt_atribucion.text()
    finally:
        win.close()


def test_r11_07_persistencia_regla_desactivada_en_tinta(qapp, tmp_path, monkeypatch):
    settings = obtener_settings()
    settings.setValue("herramientas/lt_activo", True)
    settings.setValue("herramientas/lt_consentimiento_fecha", "2026-12-20T12:00:00")

    ruta = _crear_proyecto_prueba(tmp_path)
    win = MainWindow(ruta_proyecto=str(ruta))
    win.editor_canvas.editor_texto.setPlainText("Texto con regla repetida.")
    try:
        win.editor_canvas.editor_texto.establecer_marcas_gramatica([
            {
                "offset": 0,
                "length": 5,
                "message": "Regla",
                "replacements": [],
                "rule_id": "REGLA_PERSISTENTE",
            }
        ])
        assert len(win.editor_canvas.editor_texto._marcas_gramatica) == 1
        win.editor_canvas.editor_texto._desactivar_regla_gramatica("REGLA_PERSISTENTE")
        assert win.editor_canvas.editor_texto._marcas_gramatica == []
    finally:
        win.close()

    guardadas = json.loads(cargar_clave_config_bd(str(ruta), "lt_reglas_desactivadas", "[]"))
    assert "REGLA_PERSISTENTE" in guardadas

    # Reabrir y verificar que al recibir la misma regla desde LT se filtra
    win2 = MainWindow(ruta_proyecto=str(ruta))
    win2.editor_canvas.editor_texto.setPlainText("Texto con regla repetida.")
    try:
        respuesta = {
            "matches": [
                {
                    "offset": 0,
                    "length": 5,
                    "message": "Regla filtrada",
                    "replacements": [],
                    "rule": {"id": "REGLA_PERSISTENTE"},
                },
                {
                    "offset": 6,
                    "length": 3,
                    "message": "Otra regla",
                    "replacements": [],
                    "rule": {"id": "OTRA_REGLA"},
                },
            ]
        }
        monkeypatch.setattr(
            "PySide6.QtNetwork.QNetworkAccessManager.post",
            lambda _self, req, data: _FakeReply(200, json.dumps(respuesta).encode("utf-8"), QNetworkReply.NetworkError.NoError, parent=_self),
        )
        win2._revisar_gramatica_online()
        for _ in range(5):
            QApplication.processEvents()
        marcas2 = win2.editor_canvas.editor_texto._marcas_gramatica
        assert len(marcas2) == 1
        assert marcas2[0]["rule_id"] == "OTRA_REGLA"
    finally:
        win2.close()
