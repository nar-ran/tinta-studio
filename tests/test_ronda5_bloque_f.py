"""Tests de flujo completo para Ronda 5 · Bloque F (R5-21, R5-22 y capturas)."""

from __future__ import annotations

from pathlib import Path

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


def test_r5_21_spylls_en_requirements_y_aviso_unico_si_falta(qtbot, tmp_path, monkeypatch):
    req_txt = (RAIZ_PROYECTO / "requirements.txt").read_text(encoding="utf-8")
    assert "spylls" in req_txt

    import src.ui.main_window as mw_mod
    monkeypatch.setattr(mw_mod, "diccionario_hunspell_disponible", lambda: False)

    ruta = tmp_path / "aviso_corr.tinta"
    crear_nuevo_proyecto(ruta, "Aviso Corrector")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()

    mensajes: list[str] = []
    orig_show = win.barra_estado.mostrar_aviso

    def _cap(msg, timeout=0):
        mensajes.append(msg)
        return orig_show(msg, timeout)

    monkeypatch.setattr(win.barra_estado, "mostrar_aviso", _cap)
    win._aviso_corrector_limitado_mostrado = False

    win._verificar_diccionario_corrector()
    win._verificar_diccionario_corrector()
    avisos = [m for m in mensajes if "Corrector limitado: falta el diccionario completo" in m]
    assert len(avisos) == 1
    win.close()


def test_r5_22_captures_en_gitignore_y_capturas_resoluciones(qtbot, tmp_path):
    gitignore = (RAIZ_PROYECTO / ".gitignore").read_text(encoding="utf-8")
    assert "captures/" in gitignore

    from tools.capturas import capturar_todo
    generadas = capturar_todo(salida_base=tmp_path)
    nombres = {p.name for p in generadas}
    assert "01_ventana_principal_1000.png" in nombres
    assert "01_ventana_principal_1280.png" in nombres
    assert "01_ventana_principal_1700.png" in nombres
    assert "01_editor_zoom_50.png" in nombres
    assert "01_editor_zoom_100.png" in nombres
    assert "01_editor_zoom_150.png" in nombres
