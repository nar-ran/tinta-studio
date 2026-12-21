"""Tests de regresión Ronda 9 · Bloque D (R9-07 y R9-08)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QComboBox, QLabel

from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _RelacionDialog
from src.ui.widgets.editor_canvas import _ContenedorLienzo

RAIZ_REPO = Path(__file__).resolve().parent.parent
DIR_CAPTURAS_R9_D = RAIZ_REPO / "captures" / "r9" / "bloque_d"


def test_r9_07_aplicar_preferencias_sin_ventanas_nuevas_ni_combos_huerfanos(qtbot, tmp_path):
    combos_previos = {id(w) for w in QApplication.topLevelWidgets() if isinstance(w, QComboBox)}
    ruta = tmp_path / "r9_07.tinta"
    crear_nuevo_proyecto(ruta, "R9-07")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    prefs = PreferencesDialog(ruta_proyecto=str(ruta), parent=win)
    qtbot.addWidget(prefs)
    prefs.preferencias_aplicadas.connect(win._aplicar_preferencias)
    prefs.show()
    QApplication.processEvents()

    n_antes = len(QApplication.topLevelWidgets())
    for tema in ("tinta", "pergamino", "tinta"):
        prefs._seleccionar_tema_tarjeta(tema)
        prefs._aplicar()
        QApplication.processEvents()
        assert len(QApplication.topLevelWidgets()) == n_antes

    for w in QApplication.topLevelWidgets():
        if isinstance(w, QComboBox):
            assert id(w) in combos_previos, f"QComboBox sin padre como ventana: {w!r}"
        if isinstance(w, _ContenedorLienzo):
            # En QGraphicsProxyWidget Qt exige parent=None, pero nunca debe estar suelto sin proxy.
            assert w.graphicsProxyWidget() is not None, "_ContenedorLienzo suelto sin QGraphicsProxyWidget"

    prefs.close()
    win.close()


def test_r9_08_dialogo_relacion_etiqueta_surge_en_capitulo_no_se_corta(qtbot):
    pjs = [
        {"id": "p1", "nombre": "Park Jimin", "categoria": "Personaje", "rol": "Protagonista"},
        {"id": "p2", "nombre": "Min Yoongi", "categoria": "Personaje", "rol": "Aliado"},
    ]
    caps = [
        {
            "id": "c67",
            "tipo": "capitulo",
            "titulo": "Extra · La reina del drama: Nuestro Jiminie hace buenas acciones sin dejar su nombre",
        }
    ]
    dlg = _RelacionDialog(pjs, capitulos_info=caps)
    qtbot.addWidget(dlg)
    dlg.show()
    QApplication.processEvents()

    lbl_surge = next(
        lbl for lbl in dlg.findChildren(QLabel) if "Surge en capítulo" in lbl.text()
    )
    assert lbl_surge.width() >= lbl_surge.sizeHint().width() - 1
    assert dlg.width() >= 500

    DIR_CAPTURAS_R9_D.mkdir(parents=True, exist_ok=True)
    dlg.grab().save(str(DIR_CAPTURAS_R9_D / "relacion_largo.png"))
    dlg.close()
