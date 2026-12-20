"""Tests de Ronda 12 Bloque B (R12-04..R12-11): revisión gramatical comprensible."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import urllib.request

from PySide6.QtCore import QByteArray, QPoint, QTimer, Signal, QObject
from PySide6.QtNetwork import QNetworkReply
from PySide6.QtWidgets import QApplication, QDialog

from src.core.config import obtener_settings
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import guardar_proyecto_bd
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow


class _LocalHTTPReply(QObject):
    finished = Signal()

    def __init__(self, status: int, body: bytes, parent=None):
        super().__init__(parent)
        self._status = status
        self._body = body
        QTimer.singleShot(0, self.finished.emit)

    def attribute(self, _attr):
        return self._status

    def error(self):
        return QNetworkReply.NetworkError.NoError

    def readAll(self):
        return QByteArray(self._body)

    def abort(self):
        pass

    def deleteLater(self):
        pass


def test_r12_07_servidor_local_conteo_barra_y_f8(qtbot, tmp_path, monkeypatch):
    respuestas = [
        {
            "matches": [
                {
                    "offset": 0,
                    "length": 4,
                    "message": "Posible error de tiempo verbal en la primera palabra",
                    "replacements": [{"value": "Hola"}],
                    "rule": {"id": "R1"},
                },
                {
                    "offset": 10,
                    "length": 5,
                    "message": "Segundo aviso gramatical de prueba",
                    "replacements": [{"value": "mundo"}],
                    "rule": {"id": "R2"},
                },
            ]
        },
        {"matches": []},
    ]
    idx_resp = [0]

    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            payload = respuestas[min(idx_resp[0], len(respuestas) - 1)]
            idx_resp[0] += 1
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()

    try:
        puerto = srv.server_address[1]
        settings = obtener_settings()
        settings.setValue("herramientas/lt_activo", True)
        settings.setValue("herramientas/lt_consentimiento_fecha", "2026-12-20T12:00:00")
        settings.setValue("herramientas/lt_servidor", f"http://127.0.0.1:{puerto}")

        def _post_solo_localhost(_self, req, data):
            url = req.url().toString()
            assert url.startswith("http://127.0.0.1:")
            r = urllib.request.Request(url, data=bytes(data), method="POST")
            with urllib.request.urlopen(r, timeout=3) as resp:
                return _LocalHTTPReply(resp.status, resp.read())

        monkeypatch.setattr("PySide6.QtNetwork.QNetworkAccessManager.post", _post_solo_localhost)

        ruta = tmp_path / "lt_local.tinta"
        crear_nuevo_proyecto(ruta, "LT Local")
        guardar_proyecto_bd(
            str(ruta),
            [
                {
                    "id": "c1",
                    "tipo": "capitulo",
                    "titulo": "Cap 1",
                    "contenido": "<p>Hloa gran mndoo de prueba.</p>",
                    "notas": "",
                    "palabras": 5,
                    "orden": 0,
                }
            ],
        )

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.show()
        QApplication.processEvents()

        # 1) 2 avisos -> barra muestra "2 avisos de gramática" y F8 navega
        win._revisar_gramatica_online()
        qtbot.waitUntil(lambda: "2 avisos de gramática" in win.barra_estado.lbl_lt_atribucion.text(), timeout=2000)

        assert win.editor_canvas.navegar_aviso_gramatica(1) is True
        sel1 = win.editor_canvas.editor_texto.textCursor().selectedText()
        assert sel1 == "mndoo"
        assert win.editor_canvas.navegar_aviso_gramatica(1) is True
        sel2 = win.editor_canvas.editor_texto.textCursor().selectedText()
        assert sel2 == "Hloa"

        # Menú contextual incluye el mensaje como primera acción deshabilitada y opción de selección
        menu = win.editor_canvas.editor_texto.construir_menu_contextual(QPoint(10, 10))
        acciones = menu.actions()
        assert len(acciones) >= 2
        assert any("Revisar gramática de la selección (F7)" in a.text() for a in acciones)

        # Menú sobre el primer aviso incluye el mensaje deshabilitado en negrita
        r_aviso = win.editor_canvas.editor_texto.cursorRect(
            win.editor_canvas.editor_texto._marcas_gramatica[0]["cursor"]
        )
        menu_av = win.editor_canvas.editor_texto.construir_menu_contextual(r_aviso.center())
        primera = menu_av.actions()[0]
        if "Revisar gramática de la selección" in primera.text():
            # Saltar la acción de selección y su separador
            primera = menu_av.actions()[2]
        assert primera.isEnabled() is False
        assert "Posible error de tiempo verbal" in primera.text()

        # 2) 0 avisos -> "Sin avisos de gramática"
        cur_limp = win.editor_canvas.editor_texto.textCursor()
        cur_limp.clearSelection()
        win.editor_canvas.editor_texto.setTextCursor(cur_limp)
        win._revisar_gramatica_online()
        qtbot.waitUntil(lambda: "Sin avisos de gramática" in win.barra_estado.lbl_lt_atribucion.text(), timeout=2000)
        win.close()
    finally:
        srv.shutdown()


def test_r12_04_y_05_pie_preferencias_y_orden_herramientas(qtbot, monkeypatch):
    settings = obtener_settings()
    settings.remove("herramientas/lt_activo")
    settings.remove("herramientas/lt_consentimiento_fecha")

    monkeypatch.setattr(QDialog, "exec", lambda self: int(QDialog.DialogCode.Accepted))
    dlg = PreferencesDialog()
    qtbot.addWidget(dlg)

    assert "tu manuscrito nunca sale del archivo .tinta" in dlg.lbl_pie_privacidad.text()
    assert dlg.lbl_lt_listo.isHidden() is True

    dlg.chk_lt_online.setChecked(True)
    assert "salvo la revisión gramatical en línea" in dlg.lbl_pie_privacidad.text()
    assert dlg.lbl_lt_listo.isHidden() is False
    dlg.close()
