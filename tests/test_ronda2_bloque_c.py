from datetime import date
import os
import sqlite3


from src.core.backup_service import listar_respaldos
from src.core.literary_analysis import (
    _contar_silabas_palabra,
    buscar_sinonimos,
    calcular_racha_y_franja,
)
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.core.config import obtener_settings


def test_r2_29_selector_idioma_deshabilitado_con_proximamente(qtbot):
    from PySide6.QtWidgets import QLabel

    prefs = PreferencesDialog()
    qtbot.addWidget(prefs)
    assert not hasattr(prefs, "combo_idioma")
    assert prefs.findChild(QLabel, "pref_header_idioma_lbl") is None
    prefs.close()


def test_r2_30_respaldo_automatico_al_cerrar_y_rotacion_de_copias(qtbot, tmp_path):
    db = tmp_path / "auto_resp.tinta"
    crear_nuevo_proyecto(db, "Auto Respaldo")
    carpeta_resp = tmp_path / "Backups"
    carpeta_resp.mkdir()

    for i in range(1, 13):
        z = carpeta_resp / f"auto_resp__2026-01-01_{i:04d}.zip"
        z.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
        os.utime(z, (1700000000 + i * 10, 1700000000 + i * 10))

    settings = obtener_settings()
    prev_modo = settings.value("seguridad/respaldo_auto", "nunca")
    prev_copias = settings.value("seguridad/copias_conservar", 10)
    try:
        settings.setValue("seguridad/respaldo_auto", "cerrar")
        settings.setValue("seguridad/copias_conservar", 10)

        win = MainWindow(ruta_proyecto=str(db))
        qtbot.addWidget(win)
        win.carpeta_respaldos = str(carpeta_resp)
        win.close()

        restantes = listar_respaldos(db, carpeta_resp)
        assert len(restantes) == 10
    finally:
        settings.setValue("seguridad/respaldo_auto", prev_modo)
        settings.setValue("seguridad/copias_conservar", prev_copias)


def test_r2_31_tesauro_ampliado_lematizacion_y_buscar_en_texto(qtbot, tmp_path):
    for palabra in ("ojos", "espejo", "chica", "rostro", "mirada", "dijo"):
        assert len(buscar_sinonimos(palabra)) > 0

    db = tmp_path / "sinonimos.tinta"
    crear_nuevo_proyecto(db, "Sinónimos")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.sidebar_der.actualizar_sinonimos_palabra("ornitorrinco")
    assert win.sidebar_der.btn_buscar_sinonimos.isHidden() is False
    win.close()


def test_r2_32_repeticiones_cercanas_excluyen_personajes_y_navegan(qtbot, tmp_path):
    db = tmp_path / "reps.tinta"
    crear_nuevo_proyecto(db, "Repeticiones")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.vista_personajes.grafo.agregar_personaje(id="pj1", nombre="Jimin", rol="Protagonista")

    texto = (
        "Primer párrafo de introducción.\n"
        "Jimin caminó con Jimin y Jimin hacia Madrid mientras miraba el espejo. "
        "El espejo brillaba ante otro espejo y un cuarto espejo."
    )
    win.editor_canvas.editor_texto.setPlainText(texto)
    win._actualizar_analisis_inspector()

    from PySide6.QtWidgets import QLabel
    botones = [
        win.sidebar_der.layout_repeticiones.itemAt(i).widget()
        for i in range(win.sidebar_der.layout_repeticiones.count())
    ]
    textos_btn = [
        " ".join(lbl.text() for lbl in b.findChildren(QLabel))
        for b in botones
        if b is not None
    ]
    assert not any("jimin" in t.lower() for t in textos_btn)
    assert not any("madrid" in t.lower() for t in textos_btn)
    btn_espejo = next(
        b for b in botones
        if b is not None and any("espejo" in lbl.text() for lbl in b.findChildren(QLabel))
    )
    assert "en 200 palabras · párrafo 2" in btn_espejo.toolTip()

    btn_espejo.click()
    assert win.editor_canvas.editor_texto.textCursor().blockNumber() == 1
    win.close()


def test_r2_33_silabacion_espanola_con_20_palabras():
    casos = {
        "tenía": 3,
        "país": 2,
        "leer": 2,
        "poeta": 3,
        "ciudad": 2,
        "guerra": 2,
        "pingüino": 3,
        "queso": 2,
        "día": 2,
        "río": 2,
        "caos": 2,
        "aire": 2,
        "cuidado": 3,
        "aeroplano": 5,
        "héroe": 3,
        "baúl": 2,
        "maíz": 2,
        "vehículo": 4,
        "limpiáis": 2,
        "sol": 1,
        "mariposa": 4,
        "canción": 2,
    }
    for palabra, esperadas in casos.items():
        assert _contar_silabas_palabra(palabra) == esperadas, palabra


def test_r2_34_diario_registra_palabras_inicio_al_abrir_y_racha_real(qtbot, tmp_path):
    db = tmp_path / "diario_abrir.tinta"
    crear_nuevo_proyecto(db, "Diario")
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE documento SET contenido = '<p>Uno dos tres cuatro cinco seis siete ocho nueve diez.</p>';")
        conn.commit()

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert "hoy +0 palabras" in win.sidebar_der.lbl_porcentaje.text().lower()

    win.editor_canvas.editor_texto.setPlainText(
        "Uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince."
    )
    assert win.guardar_proyecto() is True
    assert "hoy +5 palabras" in win.sidebar_der.lbl_porcentaje.text().lower()
    win.close()

    hoy = date.today().isoformat()
    racha_cero, _ = calcular_racha_y_franja([
        {"fecha": hoy, "palabras_inicio": 100, "palabras_fin": 100, "franja_horaria": "Tarde (12–19 h)"}
    ])
    assert racha_cero == 0
