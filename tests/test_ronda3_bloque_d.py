"""Pruebas de regresión Ronda 3 Bloque D (R3-15..R3-19): OCR, Exportar, Grafo, MainWindow y contraste."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QCheckBox, QFrame, QLabel

from src.core.theme_manager import TEMAS, ThemeManager, obtener_paleta
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.backup_dialog import BackupDialog
from src.ui.dialogs.export_dialog import ExportDialog
from src.ui.dialogs.ocr_dialog import OCRDialog
from src.ui.dialogs.page_setup_dialog import PageSetupDialog
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow


def _luminancia(c: QColor) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(c.redF()) + 0.7152 * lin(c.greenF()) + 0.0722 * lin(c.blueF())


def _contraste(c1: QColor, c2: QColor) -> float:
    l1, l2 = _luminancia(c1), _luminancia(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_r3_15_ocr_pantalla_03_segmentados_papel_y_resaltado_dudosas(qtbot):
    ocr = OCRDialog(capitulo_ref="Cap. II", linea_cursor=48)
    qtbot.addWidget(ocr)

    assert ocr.findChild(QFrame, "ocr_header").height() == 44
    assert ocr.lbl_preview.objectName() == "ocr_preview"
    assert ocr.txt_resultado.objectName() == "ocr_texto_papel"
    assert ocr.btn_reconocer.property("variante") == "accion"
    assert ocr.btn_insertar.property("variante") == "exito"
    assert ocr.btn_insertar.height() == 38
    assert "Cap. II, línea 48" in ocr.btn_insertar.text()

    qtbot.mouseClick(ocr._btns_idioma["eng"], Qt.MouseButton.LeftButton)
    assert ocr.combo_idioma.currentData() == "eng"
    assert ocr.lbl_pista_idioma.objectName() == "ocr_pista_idioma_warn"

    qtbot.mouseClick(ocr._btns_idioma["spa"], Qt.MouseButton.LeftButton)
    assert ocr.combo_idioma.currentData() == "spa"
    assert ocr.lbl_pista_idioma.objectName() == "ocr_pista_idioma_ok"

    qtbot.mouseClick(ocr._btns_destino["final_capitulo"], Qt.MouseButton.LeftButton)
    assert ocr.combo_destino.currentData() == "final_capitulo"
    assert "Insertar al final de «Cap. II»" == ocr.btn_insertar.text()

    ocr.txt_resultado.setPlainText("El niño miró el cielo.")
    ocr._resaltar_dudosas_en_texto([
        {"palabra": "niño", "conf": 52, "alternativas": ["niña"]},
        {"palabra": "miró", "conf": 68, "alternativas": ["mira"]},
    ])
    extras = ocr.txt_resultado.extraSelections()
    assert len(extras) == 2
    from src.core.theme_manager import ThemeManager
    pal = ThemeManager.instancia().paleta_actual()
    assert extras[0].format.underlineColor().name().upper() == pal["red"].upper()
    assert extras[1].format.underlineColor().name().upper() == pal["gold"].upper()
    ocr.close()


def test_r3_16_a_18_exportar_segmentado_grafo_y_ventana_principal(qtbot, tmp_path):
    exp = ExportDialog(
        titulo_obra="Obra",
        capitulos=[{"id": "1", "titulo": "Cap 1", "contenido": "<p>Texto</p>", "palabras": 1}],
        tema="tinta",
    )
    qtbot.addWidget(exp)
    assert exp.btn_preset_editorial.property("seg_opcion") is True
    assert exp.btn_preset_manuscrito.property("seg_opcion") is True
    exp.close()

    db = tmp_path / "r3_17_18.tinta"
    crear_nuevo_proyecto(db, "R3 17 y 18")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)

    # R3-17: botones del grafo
    assert win.vista_personajes.btn_nuevo_pj.objectName() == "graph_btn_accion"
    assert win.vista_personajes.btn_nueva_rel.objectName() == "graph_btn_accion"
    assert win.vista_personajes.btn_nuevo_pj.height() == 28
    assert win.vista_personajes.btn_nueva_rel.height() == 28

    # R3-18 / R4-05: fuente no instalada muestra "(no instalada)" en tooltip y elide a la derecha
    win.top_bar.establecer_tipografia("FuenteInexistenteXYZ", 13, 1.5)
    assert "(no instalada)" in win.top_bar.combo_fuente.toolTip()
    assert win.top_bar._etiqueta_fuente("FuenteInexistenteXYZ") == "FuenteInexistenteXYZ (no instalada)"

    # R3-18: tooltip de estado de capítulo en sidebar
    idx0 = win.sidebar_izq.modelo.index(0, 0)
    tip0 = win.sidebar_izq.modelo.data(idx0, Qt.ItemDataRole.ToolTipRole)
    assert "Borrador" in str(tip0)
    win.sidebar_izq.modelo.capitulo_en(0).estado = "final"
    assert "Final" in str(win.sidebar_izq.modelo.data(idx0, Qt.ItemDataRole.ToolTipRole))
    win.close()


def test_r3_19_contraste_wcag_aa_en_todos_los_dialogos_y_temas(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    tema_orig = tm.tema_actual()
    db = tmp_path / "contraste.tinta"
    crear_nuevo_proyecto(db, "Contraste")

    try:
        for tema_id in TEMAS:
            tm.establecer_tema(tema_id)
            pal = obtener_paleta(tema_id)
            bg_tema = QColor(pal["bg"])
            panel_tema = QColor(pal["panel"])

            dialogos = [
                PreferencesDialog(ruta_proyecto=str(db)),
                OCRDialog(),
                ExportDialog("Obra", [{"id": "1", "titulo": "Cap 1", "contenido": "<p>Hola</p>", "palabras": 1}], tema=tema_id),
                BackupDialog(str(db), str(tmp_path)),
                PageSetupDialog({"tamano": "A4", "ancho_mm": 210, "alto_mm": 297, "orientacion": "vertical", "margen_preset": "Normal"}),
            ]
            for dlg in dialogos:
                qtbot.addWidget(dlg)
                dlg.show()
                for w in dlg.findChildren(QLabel) + dlg.findChildren(QCheckBox):
                    if not w.isVisible():
                        continue
                    # Saltar etiquetas sobre hoja papel blanca/marfil (texto oscuro sobre papel claro)
                    if w.objectName() in ("ocr_texto_papel", "export_preview_hoja") or (
                        w.parentWidget() is not None
                        and w.parentWidget().objectName() in ("ocr_texto_papel", "export_preview_hoja")
                    ):
                        continue
                    fg = w.palette().color(QPalette.ColorRole.WindowText)
                    assert max(_contraste(fg, bg_tema), _contraste(fg, panel_tema)) >= 4.5, (
                        f"Bajo contraste en {tema_id} para {dlg.objectName()}/{w.objectName()}: {fg.name()}"
                    )
                dlg.close()
    finally:
        tm.establecer_tema(tema_orig)
