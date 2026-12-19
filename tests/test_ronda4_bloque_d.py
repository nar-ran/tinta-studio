"""Pruebas de regresión Ronda 4 Bloque D (R4-09..R4-11): Olvidados, herramientas y papel oscuro."""

import sqlite3
from docx import Document
from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QPalette

from src.core.export_docx import exportar_a_docx
from src.core.menciones_service import contar_menciones_texto
from src.core.theme_manager import (
    PAPELES_COLORES,
    PAPELES_TINTAS,
    ThemeManager,
    obtener_color_papel,
    obtener_estilo_ventana_principal,
    obtener_tinta_papel,
)
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow


def _contraste_wcag(hex_a: str, hex_b: str) -> float:
    def _lum(h: str) -> float:
        rgb = [int(h[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
        lin = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    l1, l2 = sorted([_lum(hex_a), _lum(hex_b)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def test_r4_09_ultima_aparicion_olvidados_ficha_grafo_e_inspector(qtbot, tmp_path):
    # Regla de palabra común: "Rosa" solo cuenta en mayúscula
    res_comun = contar_menciones_texto(
        "Compré una rosa roja para Rosa en el jardín.",
        [{"id": "p_rosa", "nombre": "Rosa", "alias": "Rosa"}],
    )
    assert res_comun["p_rosa"][0] == 1

    db = tmp_path / "olvidados.tinta"
    crear_nuevo_proyecto(db, "Novela Olvidados")
    with sqlite3.connect(db) as conn:
        conn.execute("DELETE FROM documento;")
        caps = [
            ("cap_1", 0, "capitulo", "El Inicio", "<p>Lyra Soren cruzó la plaza al alba.</p>"),
            ("cap_2", 1, "capitulo", "El Juicio", "<p>Lyra habló ante el consejo. Marco también estaba allí.</p>"),
            ("cap_3", 2, "capitulo", "Viaje", "<p>El camino hacia el norte estaba desierto.</p>"),
            ("cap_4", 3, "capitulo", "Niebla", "<p>Nadie recordó la señal.</p>"),
            ("cap_5", 4, "capitulo", "Puerto", "<p>Las velas se perdieron en la bruma.</p>"),
            ("cap_6", 5, "capitulo", "Regreso", "<p>La ciudad dormía en silencio.</p>"),
        ]
        conn.executemany(
            "INSERT INTO documento (id, orden, tipo, titulo, contenido, notas) VALUES (?,?,?,?,?,'');",
            caps,
        )
        conn.execute(
            "INSERT INTO personajes (id, nombre, rol, color, primera_aparicion, estado_vital, alias) "
            "VALUES ('pj_lyra', 'Lyra Soren', 'Protagonista', 'gold', 'cap_1', 'Vivo', 'Lyra, Lyra Soren');"
        )
        conn.execute(
            "INSERT INTO personajes (id, nombre, rol, color, primera_aparicion, estado_vital, alias) "
            "VALUES ('pj_marco', 'Marco', 'Aliado', 'green', 'cap_2', 'Fallecido', 'Marco');"
        )
        conn.commit()

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.vista_personajes.slider_capitulo.setValue(6)
    win._recalcular_menciones_async(sincrono=True)

    # Seleccionar a Lyra en la vista de personajes
    win.vista_personajes._seleccionar_personaje("pj_lyra")
    assert "Cap. II" in win.vista_personajes.lbl_ficha_ultima.text()
    assert "hace 4 capítulos" in win.vista_personajes.lbl_ficha_ultima.text()
    # 6 botones de puntos + stretch final
    assert win.vista_personajes.layout_apariciones.count() >= 6
    assert "Olvidados (1)" in win.vista_personajes.btn_filtro_olvidados.text()
    assert win.vista_personajes._items_nodos["pj_lyra"].datos["_olvidado"] is True
    # El personaje fallecido no genera alerta
    assert win.vista_personajes._items_nodos["pj_marco"].datos["_olvidado"] is False
    assert win.sidebar_der.layout_olvidados.count() == 1

    # Verificar que la tabla menciones se guardó en caché
    with sqlite3.connect(db) as conn:
        n_cache = conn.execute("SELECT COUNT(*) FROM menciones;").fetchone()[0]
    assert n_cache >= 12


def test_r4_10_preferencias_herramientas_literarias_olvidados(qtbot, tmp_path):
    db = tmp_path / "pref_herr.tinta"
    crear_nuevo_proyecto(db, "Pref Herramientas")

    dlg = PreferencesDialog(ruta_proyecto=str(db), tab_inicial=2)
    qtbot.addWidget(dlg)
    assert dlg.chk_olvidados.isChecked() is True
    assert dlg.spin_olvidados.minimum() == 2
    assert dlg.spin_olvidados.maximum() == 10
    assert dlg.spin_olvidados.value() == 3

    dlg.spin_olvidados.setValue(5)
    dlg._aplicar()
    assert int(QSettings("Tinta Studio", "TintaStudio").value("herramientas/olvidados_umbral", 3, type=int)) == 5
    # Restaurar umbral por defecto
    QSettings("Tinta Studio", "TintaStudio").setValue("herramientas/olvidados_umbral", 3)


def test_r4_11_papel_oscuro_contraste_tema_y_exportacion_bn(qtbot, tmp_path):
    assert _contraste_wcag(PAPELES_COLORES["grafito"], PAPELES_TINTAS["grafito"]) >= 7.0
    assert _contraste_wcag(PAPELES_COLORES["noche_calida"], PAPELES_TINTAS["noche_calida"]) >= 7.0

    # Automático: Marfil en claro, Grafito en oscuro
    assert obtener_color_papel("auto", "pergamino") == PAPELES_COLORES["marfil"]
    assert obtener_color_papel("auto", "tinta") == PAPELES_COLORES["grafito"]
    assert obtener_tinta_papel("auto", "tinta") == PAPELES_TINTAS["grafito"]

    tm = ThemeManager.instancia()
    papel_prev = tm.papel_actual()
    tema_prev = tm.tema_actual()
    db = tmp_path / "papel_oscuro.tinta"
    crear_nuevo_proyecto(db, "Papel Oscuro")
    try:
        win = MainWindow(ruta_proyecto=str(db))
        qtbot.addWidget(win)
        tm.establecer_papel("grafito")
        win._al_cambiar_tema(tm.paleta_actual())

        qss = obtener_estilo_ventana_principal(tm.tema_actual(), "grafito")
        assert "#23262B" in qss
        assert "#DAD5CB" in qss

        fg = win.editor_canvas.editor_texto.palette().color(QPalette.ColorRole.Text)
        assert fg.name().upper() == "#DAD5CB"
        assert QColor(tm.paleta_actual()["paper"]).name().upper() == "#23262B"

        # Exportar a DOCX: los runs no deben heredar el color claro de tinta (#DAD5CB)
        win.editor_canvas.editor_texto.insertPlainText("Texto en papel grafito.")
        ruta_docx = tmp_path / "salida.docx"
        exportar_a_docx(
            ruta_docx,
            "Papel Oscuro",
            [{"titulo": "Capítulo 1", "contenido": win.editor_canvas.editor_texto.toHtml()}],
        )
        doc = Document(str(ruta_docx))
        for par in doc.paragraphs:
            for run in par.runs:
                if run.font.color is not None and run.font.color.rgb is not None:
                    assert str(run.font.color.rgb).upper() != "DAD5CB"
    finally:
        tm.establecer_tema(tema_prev)
        tm.establecer_papel(papel_prev)
