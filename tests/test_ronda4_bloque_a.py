"""Pruebas de regresión Ronda 4 Bloque A (R4-01..R4-05)."""

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor

from src.core.spellcheck import CorrectorOrtograficoES
from src.core.theme_manager import TEMAS, ThemeManager, obtener_paleta
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow


def _luminancia(c: QColor) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(c.redF()) + 0.7152 * lin(c.greenF()) + 0.0722 * lin(c.blueF())


def _contraste(c1: QColor, c2: QColor) -> float:
    l1, l2 = _luminancia(c1), _luminancia(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_r4_01_nodos_grafo_tema_claro_a_oscuro_y_contraste_45(qtbot, tmp_path):
    db = tmp_path / "grafo_r4.tinta"
    crear_nuevo_proyecto(db, "Grafo Temas")
    tm = ThemeManager.instancia()
    tema_orig = tm.tema_actual()

    try:
        # Regla 4: arrancar en tema claro y cambiar a oscuro con la app abierta
        tm.establecer_tema("pergamino")
        win = MainWindow(ruta_proyecto=str(db), tema="pergamino")
        qtbot.addWidget(win)
        win.vista_personajes.grafo.agregar_personaje("p1", "Lyra Soren", "aliado", "green")
        win.vista_personajes.refrescar_grafo()
        win.show()

        for tid in ("tinta", "bosque", "contraste", "pergamino"):
            tm.establecer_tema(tid)
            pal = obtener_paleta(tid)
            item = win.vista_personajes._items_nodos["p1"]
            assert item.paleta["panel"] == pal["panel"]
            assert _contraste(QColor(pal["head"]), QColor(pal["panel"])) >= 4.5
        win.close()

        # También arrancar directamente en oscuro
        win_dark = MainWindow(ruta_proyecto=str(db), tema="tinta")
        qtbot.addWidget(win_dark)
        assert win_dark.vista_personajes.paleta["panel"] == TEMAS["tinta"]["panel"]
        win_dark.close()
    finally:
        tm.establecer_tema(tema_orig)


def test_r4_02_sombra_hoja_gaussiana_sin_escalones_ni_linea_dura(qtbot, tmp_path):
    db = tmp_path / "sombra_r4.tinta"
    crear_nuevo_proyecto(db, "Sombra")
    tm = ThemeManager.instancia()
    tema_orig = tm.tema_actual()

    try:
        tm.establecer_tema("pergamino")
        win = MainWindow(ruta_proyecto=str(db), tema="pergamino")
        qtbot.addWidget(win)
        win.resize(1280, 800)
        win.show()
        qtbot.wait(30)

        cont = win.editor_canvas._contenedor_scroll
        img = cont.grab().toImage()
        rect_hoja = win.editor_canvas.hoja_papel.geometry()
        bg_c = QColor(obtener_paleta("pergamino")["bg"])

        # Muestrear 25 píxeles hacia la izquierda desde el borde izquierdo de la hoja
        y_muestra = rect_hoja.top() + 200
        x_borde = rect_hoja.left() - 1
        if x_borde >= 30 and y_muestra < img.height():
            niveles = [QColor(img.pixel(x_borde - dx, y_muestra)).lightness() for dx in range(25)]
            # Sin línea dura pegada al borde: no más oscuro que bg - 40
            assert niveles[0] >= bg_c.lightness() - 40
            # Baja de forma suave sin escalones > 12 entre píxeles vecinos
            for a, b in zip(niveles, niveles[1:]):
                assert abs(a - b) <= 12

        # Cambiar a tema oscuro en vivo y verificar sombra regenerada
        tm.establecer_tema("tinta")
        qtbot.wait(20)
        assert cont._tema_oscuro is True
        win.close()
    finally:
        tm.establecer_tema(tema_orig)


def test_r4_03_y_05_inspector_sin_desborde_pastillas_y_topbar(qtbot, tmp_path):
    QSettings("Tinta Studio", "TintaStudio").setValue("inspector/sinonimos", True)
    db = tmp_path / "inspector_r4.tinta"
    crear_nuevo_proyecto(db, "Inspector")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()

    insp = win.sidebar_der
    assert insp.width() == 250
    assert insp.grafico_ritmo.isHidden()
    insp.btn_ritmo_detalle.click()
    assert not insp.grafico_ritmo.isHidden()

    # Repeticiones en filas con comillas tipográficas y ×N
    texto = " ".join(["espejo"] * 6 + ["luz", "sombra", "camino", "noche"])
    insp.actualizar_analisis(texto)
    assert insp.layout_repeticiones.count() >= 1
    fila_btn = insp.layout_repeticiones.itemAt(0).widget()
    assert "espejo" in "".join(lbl.text() for lbl in fila_btn.findChildren(type(insp.lbl_diario)))

    # Sinónimos en pastillas y reemplazo con clic (con deshacer)
    win.editor_canvas.establecer_contenido("Una casa grande.")
    cur = win.editor_canvas.editor_texto.textCursor()
    cur.setPosition(4)
    cur.setPosition(8, cur.MoveMode.KeepAnchor)
    win.editor_canvas.editor_texto.setTextCursor(cur)
    qtbot.wait(20)
    assert not insp.bloque_sinonimos.isHidden()
    assert insp.flow_sinonimos.count() >= 1
    pill = insp.flow_sinonimos.itemAt(0).widget()
    pill.click()
    assert "casa" not in win.editor_canvas.editor_texto.toPlainText().lower()
    win.editor_canvas.deshacer()
    assert "casa" in win.editor_canvas.editor_texto.toPlainText().lower()

    # R4-05: combo de fuente de 180 px con elide por la derecha y botón raya
    assert win.top_bar.combo_fuente.width() == 180
    win.top_bar.establecer_tipografia("FuenteMuyLargaInexistente", 13, 1.5)
    txt_f = win.top_bar.combo_fuente.currentText()
    assert txt_f.startswith("Fuente")
    assert "FuenteMuyLargaInexistente (no instalada)" == win.top_bar.combo_fuente.toolTip()
    assert win.top_bar.btn_raya.text() == "—"
    assert win.top_bar.btn_raya.width() >= 34
    win.close()


def test_r4_04_corrector_hunspell_apagado_por_defecto_y_menu_contextual(qtbot, tmp_path):
    corr = CorrectorOrtograficoES()
    for w in ("gusto", "acuerdo", "alrededor", "bolsillos", "amable", "actitud"):
        assert corr.es_valida(w) is True

    # Menos del 2 % de palabras marcadas en prosa española normal
    prosa = (
        "De acuerdo con la actitud amable que mostró alrededor de la plaza, "
        "guardó las llaves en los bolsillos del abrigo y caminó sin prisa hacia "
        "la vieja librería donde siempre encontraba historias inolvidables."
    )
    palabras = [p.strip(".,;") for p in prosa.split()]
    marcadas = [p for p in palabras if not corr.es_valida(p)]
    assert len(marcadas) / len(palabras) < 0.02

    QSettings("Tinta Studio", "TintaStudio").remove("editor/corrector_ortografico")
    db = tmp_path / "ort_r4.tinta"
    crear_nuevo_proyecto(db, "Ortografía")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    # Por defecto viene apagado
    assert win.editor_canvas._highlighter.activo() is False

    # Preferencias tiene el interruptor Corrector ortográfico apagado por defecto
    prefs = PreferencesDialog(ruta_proyecto=str(db))
    qtbot.addWidget(prefs)
    assert prefs.chk_corrector.isChecked() is False
    prefs.close()

    # Activar y probar menú contextual con sugerencias e "Ignorar en este proyecto"
    win.editor_canvas.establecer_corrector_activo(True)
    win.editor_canvas.establecer_contenido("Una palbra rara.")
    ed = win.editor_canvas.editor_texto
    cur = ed.textCursor()
    cur.setPosition(6)
    ed.setTextCursor(cur)
    menu = ed.construir_menu_contextual(ed.cursorRect(cur).center())
    etiquetas = [a.text() for a in menu.actions() if a.text()]
    assert "Ignorar en este proyecto" in etiquetas
    assert "Añadir al diccionario" in etiquetas
    assert any(t in ("palabra", "palabro") for t in etiquetas)

    # Ignorar palabra y verificar persistencia al reabrir
    ed.palabra_ignorada.emit("palbra")
    assert win.editor_canvas._highlighter.corrector.es_valida("palbra") is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.editor_canvas._highlighter.corrector.es_valida("palbra") is True
    win2.editor_canvas.establecer_corrector_activo(False)
    win2.close()
