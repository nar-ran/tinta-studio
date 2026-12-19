from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QMenuBar, QSplitter

from src.core.literary_analysis import (
    buscar_sinonimos,
    calcular_fernandez_huerta,
    calcular_racha_y_franja,
    detectar_repeticiones,
)
from src.core.theme_manager import obtener_estilo_ventana_principal
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.ocr_dialog import OCRDialog, _ejecutar_ocr_local
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.launcher_dialog import TarjetaProyectoReciente
from src.ui.main_window import MainWindow
from src.ui.widgets.search_overlay import SearchOverlay


def test_7_2_hoja_papel_clara_con_texto_oscuro_en_tema_tinta(qtbot, tmp_path):
    from src.core.theme_manager import ThemeManager
    tm = ThemeManager.instancia()
    papel_prev = tm.papel_actual()
    tm.establecer_papel("marfil")
    try:
        db = tmp_path / "tinta_dark.tinta"
        crear_nuevo_proyecto(db, "Tema Oscuro")
        win = MainWindow(ruta_proyecto=str(db), tema="tinta")
        qtbot.addWidget(win)
        win.show()

        qss = obtener_estilo_ventana_principal("tinta", "marfil")
        assert "#FDFBF7" in qss

        bg_papel = win.editor_canvas.hoja_papel.palette().color(win.editor_canvas.hoja_papel.backgroundRole())
        fg_editor = win.editor_canvas.editor_texto.palette().color(win.editor_canvas.editor_texto.foregroundRole())
        assert bg_papel.lightness() > 200
        assert fg_editor.lightness() < 80
        win.close()
    finally:
        tm.establecer_papel(papel_prev)


def test_7_1_y_7_4_preferencias_y_ocr(qtbot, tmp_path):
    db = tmp_path / "pref.tinta"
    crear_nuevo_proyecto(db, "Pref")

    dlg_pref = PreferencesDialog(ruta_proyecto=str(db), atajos_info=[("Guardar", "Ctrl+S")])
    qtbot.addWidget(dlg_pref)
    assert dlg_pref.combo_tema.count() >= 4
    assert dlg_pref.combo_papel.count() >= 3

    dlg_ocr = OCRDialog()
    qtbot.addWidget(dlg_ocr)
    assert dlg_ocr.combo_destino.count() == 3

    img = QImage(320, 80, QImage.Format.Format_RGB32)
    img.fill(QColor("#FFFFFF"))
    painter = QPainter(img)
    painter.setPen(QColor("#000000"))
    painter.setFont(QFont("Georgia", 22))
    painter.drawText(20, 50, "Hola Mundo")
    painter.end()
    ruta_img = tmp_path / "ocr_test.png"
    img.save(str(ruta_img))

    res_ocr = _ejecutar_ocr_local(str(ruta_img), "spa", 0)
    assert "hola" in res_ocr["texto"].lower() or "mundo" in res_ocr["texto"].lower()


def test_7_3_analisis_literario_y_sinonimos():
    texto = (
        "El viento soplaba fuerte sobre el camino antiguo. "
        "El viento movía las hojas del camino mientras el viajero caminaba lento por el camino."
    )
    idx, etiq = calcular_fernandez_huerta(texto)
    assert idx > 0 and etiq != "Sin datos suficientes"

    reps = detectar_repeticiones(texto, top_n=5)
    assert any(p == "camino" and c == 3 for p, c in reps)

    sins = buscar_sinonimos("caminar")
    assert "andar" in sins

    racha, _ = calcular_racha_y_franja([
        {"fecha": "2099-01-01", "palabras_inicio": 0, "palabras_fin": 100, "franja_horaria": "Mañana (05–12 h)"}
    ])
    assert racha == 0


def test_7_5_a_7_10_ui_mejoras(qtbot, tmp_path):
    db = tmp_path / "ui7.tinta"
    crear_nuevo_proyecto(db, "UI7")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)

    # 7.6: QMenuBar real
    assert isinstance(win.top_bar.menu_bar, QMenuBar)
    # 7.7: QSplitter
    assert isinstance(win.splitter_cuerpo, QSplitter)
    assert isinstance(win.vista_personajes.splitter_grafo, QSplitter)
    # 7.8: Edición inline en CapituloListModel
    idx0 = win.sidebar_izq.modelo.index(0, 0)
    assert bool(win.sidebar_izq.modelo.flags(idx0) & Qt.ItemFlag.ItemIsEditable)
    assert win.sidebar_izq.modelo.setData(idx0, "Nuevo título inline", Qt.ItemDataRole.EditRole)
    assert win.sidebar_izq.obtener_capitulo_actual()["titulo"] == "Nuevo título inline"

    # 7.9: Opciones visibles en modo búsqueda
    so = SearchOverlay()
    qtbot.addWidget(so)
    so.set_modo_reemplazo(False)
    assert not so.chk_mayusculas.isHidden()
    assert not so.chk_palabras_completas.isHidden()
    assert not so.chk_todo_manuscrito.isHidden()

    # 7.10: Tarjeta de proyecto reciente responde a Enter
    tarjeta = TarjetaProyectoReciente({"titulo": "Obra", "ruta": str(db)})
    qtbot.addWidget(tarjeta)
    abiertos = []
    tarjeta.abrir_solicitado.connect(abiertos.append)
    qtbot.keyClick(tarjeta, Qt.Key.Key_Return)
    assert abiertos == [str(db)]
    win.close()
