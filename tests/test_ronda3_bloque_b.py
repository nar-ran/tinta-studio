"""Pruebas de regresión Ronda 3 Bloque B (R3-06..R3-12): Preferencias pantalla 05."""

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QFrame

from src.core.theme_manager import ThemeManager
from src.ui.dialogs.preferences_dialog import PreferencesDialog, _TarjetaTemaWidget
from src.ui.widgets.interruptor import Interruptor


def test_r3_06_estructura_pantalla_05_header_sidebar_y_footer(qtbot):
    prefs = PreferencesDialog(
        atajos_info=[
            ("Guardar", "Ctrl+S"),
            ("Buscar", "Ctrl+F"),
            ("Deshacer", "Ctrl+Z"),
        ]
    )
    qtbot.addWidget(prefs)

    assert prefs.width() == 1120
    assert prefs.height() == 660
    assert prefs.stack is not None

    header = prefs.findChild(QFrame, "pref_header")
    assert header is not None
    assert header.height() == 44
    assert not hasattr(prefs, "combo_idioma")

    nav = prefs.findChild(QFrame, "pref_nav")
    assert nav is not None
    assert nav.width() == 250
    assert len(prefs._botones_nav) == 5
    assert prefs.stack.count() == 5

    for idx, btn in enumerate(prefs._botones_nav):
        qtbot.mouseClick(btn, Qt.MouseButton.LeftButton)
        assert prefs.stack.currentIndex() == idx

    footer = prefs.findChild(QFrame, "pref_footer")
    assert footer is not None
    prefs.close()


def test_r3_07_a_11_apariencia_herramientas_seguridad_y_atajos(qtbot):
    prefs = PreferencesDialog(
        atajos_info=[
            ("Guardar", "Ctrl+S"),
            ("Buscar", "Ctrl+F"),
            ("Exportar", "Ctrl+E"),
        ]
    )
    qtbot.addWidget(prefs)

    tarjetas = prefs.findChildren(_TarjetaTemaWidget)
    assert len(tarjetas) == 4
    assert len(prefs._botones_papel) >= 3
    for btn in prefs._botones_papel.values():
        assert btn.objectName() == "pref_btn_papel"
        assert btn.minimumHeight() == 32

    qtbot.mouseClick(prefs._tarjetas_tema["pergamino"], Qt.MouseButton.LeftButton)
    assert prefs.combo_tema.currentData() == "pergamino"

    qtbot.mouseClick(prefs._botones_papel["blanco"], Qt.MouseButton.LeftButton)
    assert prefs.combo_papel.currentData() == "blanco"

    interruptores = [sw for sw in prefs.findChildren(Interruptor) if sw is not prefs.chk_lt_online]
    assert len(interruptores) >= 6

    total_sw = len(interruptores)
    for sw in interruptores:
        sw.setChecked(True)
    assert prefs.lbl_herr_conteo.text() == f"{total_sw} de {total_sw} activadas"

    prefs.chk_ritmo.setChecked(False)
    assert prefs.lbl_herr_conteo.text() == f"{total_sw - 1} de {total_sw} activadas"

    filas_atajo = prefs.findChildren(QFrame, "pref_atajo_fila")
    assert len(filas_atajo) == 3
    assert prefs.grid_atajos.columnCount() == 2
    assert prefs.btn_respaldar_ahora.property("variante") == "accion"
    prefs.close()


def test_r3_12_aplicar_guarda_qsettings_y_actualiza_tema(qtbot):
    tm = ThemeManager.instancia()
    tema_orig = tm.tema_actual()
    papel_orig = tm.papel_actual()
    settings = QSettings("TintaStudio", "TintaStudio")
    sin_orig = settings.value("inspector/sinonimos", True, type=bool)

    try:
        prefs = PreferencesDialog()
        qtbot.addWidget(prefs)

        qtbot.mouseClick(prefs._tarjetas_tema["bosque"], Qt.MouseButton.LeftButton)
        qtbot.mouseClick(prefs._botones_papel["blanco"], Qt.MouseButton.LeftButton)
        prefs.chk_sinonimos.setChecked(False)

        prefs._aplicar()

        assert tm.tema_actual() == "bosque"
        assert tm.papel_actual() == "blanco"
        assert prefs._settings.value("inspector/sinonimos", type=bool) is False
    finally:
        tm.establecer_tema(tema_orig)
        tm.establecer_papel(papel_orig)
        settings.setValue("inspector/sinonimos", sin_orig)
