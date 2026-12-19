from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel

from src.core.theme_manager import (
    ThemeManager,
    _rutas_svg_tema,
    obtener_estilo_dialogos,
    obtener_estilo_ventana_principal,
)
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.interruptor import Interruptor


def test_r3_01_y_02_fusion_y_qpalette_en_tema_oscuro(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    try:
        tm.establecer_tema("tinta")
        app = QApplication.instance()
        assert app is not None
        assert app.style().objectName().lower() == "fusion"

        lbl = QLabel("Prueba")
        qtbot.addWidget(lbl)
        assert lbl.palette().color(QPalette.ColorRole.WindowText).name().upper() == "#D7DAE0"

        prefs = PreferencesDialog()
        qtbot.addWidget(prefs)
        chk = prefs.findChild(QCheckBox)
        assert chk is not None
        assert chk.palette().color(QPalette.ColorRole.WindowText).name().upper() == "#D7DAE0"
        prefs.close()
    finally:
        tm.establecer_tema(tema_prev)


def test_r3_03_svgs_indicadores_e_interruptor(qtbot):
    svgs = _rutas_svg_tema("tinta")
    for clave in ("check", "radio", "chevron"):
        from pathlib import Path
        assert Path(svgs[clave]).exists()

    qss = obtener_estilo_dialogos("tinta")
    assert "QCheckBox::indicator" in qss
    assert "QListWidget::indicator" in qss
    assert "QRadioButton::indicator" in qss

    sw = Interruptor(checked=False)
    qtbot.addWidget(sw)
    assert sw.isChecked() is False
    sw.click()
    assert sw.isChecked() is True


def test_r3_04_y_05_variantes_botones_combos_sliders_y_statusbar(qtbot, tmp_path):
    qss_dlg = obtener_estilo_dialogos("tinta")
    for sel in (
        'QPushButton[variante="primario"]',
        'QPushButton[variante="accion"]',
        'QPushButton[variante="exito"]',
        'QPushButton[variante="peligro"]',
        'QPushButton[segmento="true"]',
        "QComboBox::down-arrow",
        "QSlider::groove:horizontal",
        "QScrollBar:vertical",
    ):
        assert sel in qss_dlg

    qss_main = obtener_estilo_ventana_principal("tinta")
    assert "QCheckBox::indicator" in qss_main

    db = tmp_path / "r3a.tinta"
    crear_nuevo_proyecto(db, "R3 Bloque A")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    assert win.barra_estado.btn_sprint.autoRaise() is False
    assert win.barra_estado.btn_zoom_menos.autoRaise() is False
    assert win.barra_estado.btn_zoom_mas.autoRaise() is False
    assert win.barra_estado.btn_zoom_ajustar.autoRaise() is False
    win.close()
