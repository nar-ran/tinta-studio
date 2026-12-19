"""Tests de flujo completo para Ronda 5 · Bloque E (R5-16 a R5-20)."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QLabel

from src.core.literary_analysis import calcular_tiempo_lectura_minutos, detectar_muletillas
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _PersonajeDialog


def test_r5_16_muletillas_y_tiempo_lectura_capitulo_largo(qtbot, tmp_path):
    # Capítulo > 2000 palabras (2200 palabras) con 9 apariciones de "de repente" (> 2200/300 = 7.3)
    bloque = "El viento soplaba sobre los tejados antiguos mientras la lluvia caía sin tregua en la noche. "
    # 16 palabras * 135 = 2160 palabras + 9 * 4 = 2196 palabras
    texto = (bloque * 135) + ("De repente sonó una campana. " * 9)

    assert calcular_tiempo_lectura_minutos(2200) == 11
    muls = detectar_muletillas(texto)
    assert any(m["palabra"] == "de repente" and m["cantidad"] == 9 for m in muls)

    ruta = tmp_path / "muletillas.tinta"
    crear_nuevo_proyecto(ruta, "Muletillas")
    with sqlite3.connect(ruta) as conn:
        conn.execute("UPDATE documento SET contenido = ?;", (f"<p>{texto}</p>",))
        conn.commit()

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    win._actualizar_analisis_inspector()

    assert "11 min" in win.sidebar_der.lbl_tiempo_lectura.text()
    # Verificar que "de repente" aparece en el layout de alertas del inspector
    encontrado = False
    for i in range(win.sidebar_der.layout_repeticiones.count()):
        w = win.sidebar_der.layout_repeticiones.itemAt(i).widget()
        if w and any("de repente" in lbl.text().lower() for lbl in w.findChildren(QLabel)):
            encontrado = True
            break
    assert encontrado

    # Editar lista de muletillas desde Preferencias
    settings = QSettings("Tinta Studio", "TintaStudio")
    prev = settings.value("herramientas/muletillas", "")
    try:
        dlg = PreferencesDialog()
        qtbot.addWidget(dlg)
        dlg.input_muletillas.setText("por así decirlo")
        dlg._aplicar()
        assert settings.value("herramientas/muletillas") == "por así decirlo"
    finally:
        settings.setValue("herramientas/muletillas", prev)
    win.close()


def test_r5_17_linea_de_tiempo_orden_interno_y_hitos(qtbot, tmp_path):
    ruta = tmp_path / "timeline.tinta"
    crear_nuevo_proyecto(ruta, "Timeline")
    with sqlite3.connect(ruta) as conn:
        conn.execute("DELETE FROM documento;")
        conn.executemany(
            "INSERT INTO documento (id, orden, tipo, titulo, contenido, notas) VALUES (?,?,?,?,?,'');",
            [
                ("c1", 0, "capitulo", "Presente", "<p>Texto uno.</p>"),
                ("c2", 1, "capitulo", "Pasado", "<p>Texto dos.</p>"),
            ],
        )
        conn.commit()

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()

    # Crear Hito desde _PersonajeDialog en c2
    dlg = _PersonajeDialog(
        max_cap=2,
        tema="pergamino",
        parent=win.vista_personajes,
        capitulos_info=win.vista_personajes.capitulos_info,
    )
    dlg.input_nombre.setText("Batalla del puente")
    dlg.combo_categoria.setCurrentText("Hito")
    dlg.combo_aparicion.setCurrentIndex(1)
    dlg.input_hito_fecha.setText("Año 680")
    dlg.input_hito_participantes.setText("Mara, Neil")
    dlg.input_hito_desc.setPlainText("Inicio del éxodo.")
    datos_h = dlg.obtener_datos()
    datos_h["primera_aparicion"] = "c2"
    win.vista_personajes.grafo.agregar_personaje(id="h_1", **datos_h)
    win.vista_personajes.refrescar_grafo()

    # Hito NO se renderiza en el grafo de personajes
    assert not win.vista_personajes._items_nodos["h_1"].isVisible()

    # Cambiar orden interno de c2 a 1 y fecha a "Año 680"
    tl = win.vista_personajes.timeline_view
    tl._actualizar_fecha("c2", "Año 680")
    tl._actualizar_orden("c2", 1)

    # Guardar y reabrir
    win._escribir_estado_en_bd(str(ruta))
    win.close()

    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    assert win2._cronologia_capitulos["c2"]["fecha_interna"] == "Año 680"
    assert win2._cronologia_capitulos["c2"]["orden_interno"] == 1
    h_reabierto = win2.vista_personajes.grafo.obtener_personaje("h_1")
    assert h_reabierto is not None
    assert h_reabierto["atributos"]["fecha"] == "Año 680"
    assert h_reabierto["atributos"]["participantes"] == "Mara, Neil"
    win2.close()


def test_r5_18_checklist_arcos_libro_y_episodica(qtbot, tmp_path):
    settings = QSettings("Tinta Studio", "TintaStudio")
    prev_arcos = settings.value("inspector/arcos", False, type=bool)
    try:
        settings.setValue("inspector/arcos", False)
        ruta = tmp_path / "arcos.tinta"
        crear_nuevo_proyecto(ruta, "Arcos")
        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.show()

        # Oculto por defecto
        assert not win.sidebar_der.bloque_arcos.isVisible()

        # Activar en Preferencias
        dlg = PreferencesDialog()
        qtbot.addWidget(dlg)
        dlg.chk_arcos.setChecked(True)
        dlg._aplicar()
        win.sidebar_der.cargar_visibilidad_desde_settings()
        assert win.sidebar_der.bloque_arcos.isVisible()

        # Sugerencia discreta al llevar >= 25% sin incidente incitador
        caps = win.sidebar_izq.obtener_todos_los_capitulos()
        win.sidebar_der.actualizar_arcos(caps, "continua", caps[0]["id"], {}, pct_avance=0.30)
        assert win.sidebar_der.lbl_arcos_sugerencia.isVisible()
        assert "incidente incitador" in win.sidebar_der.lbl_arcos_sugerencia.text()

        # Asignar Incidente incitador al capítulo 1 y persistir
        combo_inc = win.sidebar_der._arcos_combos["incidente"]
        combo_inc.setCurrentIndex(1)
        win._escribir_estado_en_bd(str(ruta))
        win.close()

        win2 = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win2)
        win2.show()
        assert win2._arcos_narrativos.get("libro", {}).get("incidente") == caps[0]["id"]

        # En estructura Episódica usa checkboxes por capítulo
        win2.sidebar_der.actualizar_arcos(caps, "episodica", caps[0]["id"], win2._arcos_narrativos, 0.30)
        assert win2.sidebar_der._arcos_checks["incidente"].isVisible()
        assert not win2.sidebar_der._arcos_combos["incidente"].isVisible()
        win2.close()
    finally:
        settings.setValue("inspector/arcos", prev_arcos)


def test_r5_19_deseo_defecto_y_rasgos_en_personaje(qtbot, tmp_path):
    ruta = tmp_path / "ficha_rasgos.tinta"
    crear_nuevo_proyecto(ruta, "Rasgos")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()

    dlg = _PersonajeDialog(
        max_cap=1,
        tema="pergamino",
        parent=win.vista_personajes,
        capitulos_info=win.vista_personajes.capitulos_info,
    )
    dlg.input_nombre.setText("Mara")
    dlg.input_deseo.setText("Encontrar el archivo perdido")
    dlg.input_defecto.setText("Desconfía de todos")
    dlg.input_rasgos.setText("Valiente, impulsivo, leal")
    datos = dlg.obtener_datos()

    win.vista_personajes.grafo.agregar_personaje(id="pj_m", **datos)
    win.vista_personajes.refrescar_grafo()
    win.vista_personajes._seleccionar_personaje("pj_m")

    assert win.vista_personajes.lbl_ficha_deseo.text() == "Encontrar el archivo perdido"
    assert win.vista_personajes.lbl_ficha_defecto.text() == "Desconfía de todos"
    chips = [
        win.vista_personajes.layout_rasgos.itemAt(i).widget()
        for i in range(win.vista_personajes.layout_rasgos.count())
        if isinstance(win.vista_personajes.layout_rasgos.itemAt(i).widget(), QLabel)
    ]
    assert [c.text() for c in chips] == ["Valiente", "impulsivo", "leal"]

    win._escribir_estado_en_bd(str(ruta))
    win.close()

    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    pj2 = win2.vista_personajes.grafo.obtener_personaje("pj_m")
    assert pj2 is not None
    assert pj2["atributos"]["deseo"] == "Encontrar el archivo perdido"
    assert pj2["atributos"]["defecto"] == "Desconfía de todos"
    assert pj2["atributos"]["rasgos"] == "Valiente, impulsivo, leal"
    win2.close()
