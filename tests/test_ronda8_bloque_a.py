"""Tests de regresión Ronda 8 · Bloque A (R8-01 a R8-06)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QLibraryInfo, QObject, QTranslator
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QSpinBox, QWidget

from src.core.modelo import Capitulo
from src.core.theme_manager import (
    TEMAS,
    ThemeManager,
    eliminar_tema_usuario,
    instalar_tema_archivo,
    obtener_color_papel,
    obtener_tinta_papel,
)
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.backup_dialog import BackupDialog
from src.ui.dialogs.export_dialog import ExportDialog
from src.ui.dialogs.page_setup_dialog import PageSetupDialog
from src.ui.dialogs.papelera_dialog import PapeleraDialog
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.dialogs.project_properties_dialog import ProjectPropertiesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import _RelacionDialog

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_ROSA_NOCHE = RAIZ_REPO / "tests" / "fixtures" / "temas" / "Tinta Rosa noche.json"
DIR_CAPTURAS_R8_A = RAIZ_REPO / "captures" / "r8" / "bloque_a"


def _luminancia(c: QColor) -> float:
    def _lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * _lin(c.redF()) + 0.7152 * _lin(c.greenF()) + 0.0722 * _lin(c.blueF())


def _contraste(c1: QColor, c2: QColor) -> float:
    l1, l2 = _luminancia(c1), _luminancia(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_r8_01_cerrar_manuscrito_y_abrir_otro(qtbot, tmp_path, monkeypatch):
    r1 = tmp_path / "libro1.tinta"
    r2 = tmp_path / "libro2.tinta"
    crear_nuevo_proyecto(r1, "Libro Uno")
    crear_nuevo_proyecto(r2, "Libro Dos")

    win = MainWindow(ruta_proyecto=str(r1))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    class _FakeLauncher:
        DialogCode = QDialog.DialogCode

        def __init__(self, tema=None):
            self.tema = tema or "pergamino"
            self.ruta_proyecto = str(r2)

        def exec(self):
            return QDialog.DialogCode.Accepted

    import src.ui.launcher_dialog as ld_mod
    monkeypatch.setattr(ld_mod, "LauncherDialog", _FakeLauncher)

    win._cerrar_manuscrito()
    QApplication.processEvents()
    assert win.isVisible()
    assert "Libro Dos" in win.windowTitle()
    win.close()


def test_r8_02_aplicar_preferencias_no_crea_ventanas_emergentes(qtbot, tmp_path):
    app = QApplication.instance()
    ruta = tmp_path / "r8_02.tinta"
    crear_nuevo_proyecto(ruta, "R8-02")

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    dlg = PreferencesDialog(ruta_proyecto=str(ruta), parent=win)
    qtbot.addWidget(dlg)
    dlg.show()
    QApplication.processEvents()

    shows_extra = []

    class _FiltroShow(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow():
                if obj not in (win, dlg):
                    shows_extra.append((type(obj).__name__, obj.objectName()))
            return False

    filtro = _FiltroShow()
    app.installEventFilter(filtro)
    try:
        base_top = len(app.topLevelWidgets())
        for tid in ("tinta", "pergamino", "tinta"):
            idx = dlg.combo_tema.findData(tid)
            dlg.combo_tema.setCurrentIndex(idx)
            dlg._aplicar()
            QApplication.processEvents()
            assert len(app.topLevelWidgets()) == base_top
            assert shows_extra == []
    finally:
        app.removeEventFilter(filtro)
        dlg.close()
        win.close()


def test_r8_03_placeholder_bajo_titulo_y_scroll_arriba(qtbot, tmp_path):
    ruta = tmp_path / "r8_03.tinta"
    crear_nuevo_proyecto(ruta, "R8-03")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 820)
    win.show()
    QApplication.processEvents()

    ec = win.editor_canvas
    assert ec.editor_texto.placeholderText() == ""
    assert ec.editor_texto.document().isEmpty()
    assert ec.editor_texto.cursorRect().top() >= 60
    assert ec.scroll_area.verticalScrollBar().value() == 0
    win.close()


def test_r8_04_botones_traducidos_al_espanol(qtbot, tmp_path):
    app = QApplication.instance()
    trad = QTranslator(app)
    path_tr = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if trad.load("qtbase_es", path_tr):
        app.installTranslator(trad)

    ruta = tmp_path / "r8_04.tinta"
    crear_nuevo_proyecto(ruta, "R8-04")
    prohibidos = {"Save", "Discard", "Cancel", "Yes", "No", "OK", "Open", "Close", "Apply", "Reset"}

    dialogos = [
        PreferencesDialog(ruta_proyecto=str(ruta)),
        BackupDialog(str(ruta), str(tmp_path)),
        ExportDialog("Obra", [{"id": "1", "titulo": "Cap 1", "contenido": "<p>Hola</p>", "palabras": 1}]),
        PageSetupDialog({"tamano": "A4", "ancho_mm": 210, "alto_mm": 297, "orientacion": "vertical", "margen_preset": "Normal"}),
        ProjectPropertiesDialog({"titulo": "Obra", "autor": "Autor"}),
    ]
    for dlg in dialogos:
        qtbot.addWidget(dlg)
        for bb in dlg.findChildren(QDialogButtonBox):
            for b in bb.buttons():
                txt = b.text().replace("&", "").strip()
                assert txt not in prohibidos, f"Botón en inglés en {type(dlg).__name__}: {txt}"
        dlg.close()


def test_r8_05_papelera_contraste_tema_oscuro_y_lista_dos_lineas(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    prev_papel = tm.papel_actual()
    try:
        norm, errores, _ = instalar_tema_archivo(RUTA_ROSA_NOCHE)
        assert not errores and norm
        tid_rosa_noche = norm["id"]
        for tema_oscuro in ("tinta", tid_rosa_noche):
            tm.establecer_tema(tema_oscuro)
            tm.establecer_papel("auto")
            cap = Capitulo(
                id="c1",
                titulo="Episodio muy largo de prueba para verificar que no se corta",
                contenido="<p>Contenido oscuro legible.</p>",
                palabras=4,
                orden=0,
            )
            dlg = PapeleraDialog([cap], tema=tema_oscuro)
            qtbot.addWidget(dlg)
            dlg.show()
            QApplication.processEvents()

            bg = QColor(obtener_color_papel("auto", tema_oscuro))
            fg = QColor(obtener_tinta_papel("auto", tema_oscuro))
            assert _contraste(fg, bg) >= 7.0
            assert dlg.lista.itemWidget(dlg.lista.item(0)) is not None
            dlg.close()
    finally:
        eliminar_tema_usuario(tid_rosa_noche)
        tm.establecer_tema(prev_tema if prev_tema in TEMAS else "pergamino")
        tm.establecer_papel(prev_papel)


def test_r8_06_dialogo_relacion_titulo_y_controles(qtbot):
    pjs = [
        {"id": "p1", "nombre": "Neil", "categoria": "Personaje", "rol": "Protagonista"},
        {"id": "p2", "nombre": "Mara", "categoria": "Personaje", "rol": "Aliado"},
    ]
    dlg = _RelacionDialog(pjs)
    qtbot.addWidget(dlg)
    assert dlg.windowTitle() == "Nueva relación"
    assert dlg.minimumWidth() >= 400
    assert len(dlg.findChildren(QSpinBox)) == 0
    assert dlg.combo_fuerza.count() == 5
    dlg.close()


def test_r8_capturas_bloque_a(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        norm, errores, _ = instalar_tema_archivo(RUTA_ROSA_NOCHE)
        assert not errores and norm
        tid_rn = norm["id"]
        ruta = tmp_path / "r8_cap.tinta"
        crear_nuevo_proyecto(ruta, "Novela R8")
        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.resize(1280, 820)
        win.show()
        DIR_CAPTURAS_R8_A.mkdir(parents=True, exist_ok=True)
        for tid, nombre in (("pergamino", "pergamino"), (tid_rn, "rosa_noche")):
            tm.establecer_tema(tid)
            QApplication.processEvents()
            win.grab().save(str(DIR_CAPTURAS_R8_A / f"{nombre}.png"))
        win.close()
    finally:
        eliminar_tema_usuario(tid_rn)
        tm.establecer_tema(prev_tema if prev_tema in TEMAS else "pergamino")
