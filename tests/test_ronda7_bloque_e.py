"""Tests de regresión Ronda 7 · Bloque E (R7-07: catálogos propios por proyecto y predeterminados)."""

from __future__ import annotations

from pathlib import Path
import sqlite3

from docx import Document
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from src.core.catalogos import catalogos_por_defecto_fabrica
from src.core.export_docx import exportar_a_docx
from src.core.texto import etiqueta_capitulo_en_lista, formatear_encabezado_capitulo
from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.database.migraciones import VERSION_ACTUAL
from src.database.repository import asegurar_migrado_bd, cargar_catalogos_bd, guardar_catalogos_bd
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.dialogs.project_properties_dialog import ProjectPropertiesDialog
from src.ui.main_window import MainWindow
from src.core.config import obtener_settings

DIR_CAPTURAS_R7_E = Path(__file__).resolve().parent.parent / "captures" / "r7" / "bloque_e"


def test_r7_07_migracion_v11_y_ida_y_vuelta(tmp_path):
    ruta = tmp_path / "v10_legacy.tinta"
    crear_nuevo_proyecto(ruta, "Legacy")
    # Simular BD v10 eliminando la tabla catalogo y bajando user_version
    conn = sqlite3.connect(ruta)
    conn.execute("DROP TABLE IF EXISTS catalogo;")
    conn.execute("PRAGMA user_version = 10;")
    conn.commit()
    conn.close()

    asegurar_migrado_bd(ruta)
    conn = sqlite3.connect(ruta)
    ver = conn.execute("PRAGMA user_version;").fetchone()[0]
    conn.close()
    assert ver == VERSION_ACTUAL == 11

    cats = cargar_catalogos_bd(ruta)
    assert [r["nombre"] for r in cats["rol"]] == ["Protagonista", "Aliado", "Antagonista", "Secundario"]

    cats["rol"].append({"clave": "Mentor", "nombre": "Mentor", "color": "blue"})
    guardar_catalogos_bd(ruta, cats)
    cats2 = cargar_catalogos_bd(ruta)
    assert any(r["nombre"] == "Mentor" and r["color"] == "blue" for r in cats2["rol"])


def test_r7_07_rol_mentor_seccion_interludio_y_preferencias(qtbot, tmp_path):
    settings = obtener_settings()
    prev_cat = settings.value("catalogos/predeterminados_json", "")
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        settings.remove("catalogos/predeterminados_json")
        ruta = tmp_path / "r7_e.tinta"
        crear_nuevo_proyecto(ruta, "Novela R7E", "Autor Test")

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.resize(1280, 820)
        win.show()
        QApplication.processEvents()

        # 1. Editar catálogos en Propiedades del proyecto: añadir rol "Mentor" (blue) y sección "Interludio" ("Int.", ninguna)
        cats = catalogos_por_defecto_fabrica()
        cats["rol"].append({"clave": "Mentor", "nombre": "Mentor", "color": "blue"})
        cats["seccion"].append({
            "clave": "interludio",
            "nombre": "Interludio",
            "etiqueta_corta": "Int.",
            "numeracion": "ninguna",
            "titulo_export": "INTERLUDIO",
        })
        dlg_prop = ProjectPropertiesDialog(
            {
                "titulo": "Novela R7E",
                "autor": "Autor Test",
                "genero": "Novela",
                "meta": 60000,
                "fuente": "Georgia",
                "tamano_fuente": 13,
                "interlineado": 1.5,
                "estructura_libro": "continua",
                "catalogos": cats,
            },
            conteo_uso_fn=win._contar_uso_catalogo,
            parent=win,
        )
        qtbot.addWidget(dlg_prop)
        datos_prop = dlg_prop.obtener_datos()
        win._aplicar_cambios_catalogos(datos_prop["catalogos"], [], [])

        # Asignar rol "Mentor" a un personaje y sección "interludio" al capítulo 1
        win.vista_personajes.grafo.agregar_personaje(
            "p_mentor", "Eldrin", rol="Mentor", color="blue", estado_vital="Vivo", primera_aparicion=1, x=200.0, y=160.0
        )
        win.sidebar_izq._cambiar_tipo_fila(0, "interludio")
        win.sidebar_izq.capitulos_modelo()[0].titulo = "El sueño del gato"
        win.sidebar_izq.modelo.notificar_cambio(0)
        win.editor_canvas.editor_texto.setPlainText("Texto del interludio.")

        assert win.guardar_proyecto()
        win.close()

        # 2. Reabrir el proyecto y comprobar que rol, leyenda y sección persisten
        win2 = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win2)
        win2.resize(1280, 820)
        win2.show()
        win2.top_bar._cambiar_modo("personajes")
        QApplication.processEvents()

        leyenda_txts = [lbl.text() for lbl in win2.vista_personajes.barra_toolbar_grafo.findChildren(QLabel, "graph_leyenda")]
        assert "Mentor" in leyenda_txts
        assert win2.vista_personajes._items_nodos["p_mentor"].datos["_rol_color"] == "blue"
        assert win2.sidebar_izq.obtener_etiqueta_capitulo(0) == "Int."

        # Exportar a .docx y verificar que se exporta con su título
        caps_raw = win2.sidebar_izq.obtener_todos_los_capitulos()
        secs = win2._catalogos_proyecto["seccion"]
        etiq = etiqueta_capitulo_en_lista(caps_raw, 0, secs)
        enc_exp = formatear_encabezado_capitulo(etiq, caps_raw[0]["titulo"], sec_info=secs[-1])
        ruta_docx = tmp_path / "salida.docx"
        exportar_a_docx(
            str(ruta_docx),
            "Novela R7E",
            [{"num": etiq, "titulo": caps_raw[0]["titulo"], "encabezado_export": enc_exp, "contenido": "<p>Texto del interludio.</p>"}],
        )
        doc_out = Document(str(ruta_docx))
        texto_docx = "\n".join(p.text for p in doc_out.paragraphs)
        assert "EL SUEÑO DEL GATO" in texto_docx

        # 3. Renombrar "Mentor" -> "Guía" actualiza al personaje sin dejar huérfanos
        win2._aplicar_cambios_catalogos(
            None,
            [("rol", {"nombre": "Mentor", "color": "blue"}, {"nombre": "Guía", "color": "blue"})],
            [],
        )
        assert win2.vista_personajes.grafo.obtener_personaje("p_mentor")["rol"] == "Guía"
        assert win2.guardar_proyecto()

        # 4. Preferencias: copiar los catálogos del proyecto como predeterminados y verificar en proyecto nuevo
        dlg_pref = PreferencesDialog(ruta_proyecto=str(ruta), parent=win2)
        qtbot.addWidget(dlg_pref)
        QTest.mouseClick(dlg_pref.btn_copiar_cat_proyecto, Qt.MouseButton.LeftButton)
        dlg_pref._aplicar()

        ruta_nuevo = tmp_path / "heredado.tinta"
        crear_nuevo_proyecto(ruta_nuevo, "Nuevo Heredado")
        cats_heredados = cargar_catalogos_bd(ruta_nuevo)
        assert any(r["nombre"] == "Mentor" for r in cats_heredados["rol"])

        # Capturas en 1600, 1280, 1024 y 900 px en dos temas
        DIR_CAPTURAS_R7_E.mkdir(parents=True, exist_ok=True)
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            for ancho in (1600, 1280, 1024, 900):
                win2.resize(ancho, 820)
                QApplication.processEvents()
                win2.grab().save(str(DIR_CAPTURAS_R7_E / f"{tema}_{ancho}.png"))

        win2.close()
    finally:
        if prev_cat:
            settings.setValue("catalogos/predeterminados_json", prev_cat)
        else:
            settings.remove("catalogos/predeterminados_json")
        tm.establecer_tema(prev_tema)
