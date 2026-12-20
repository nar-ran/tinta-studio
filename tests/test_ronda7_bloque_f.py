"""Tests de regresión Ronda 7 · Bloque F (R7-08, R7-09, R7-10, R7-11)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QSpinBox

from src.core.backup_service import crear_respaldo
from src.core.modelo import Capitulo
from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.backup_dialog import BackupDialog
from src.ui.dialogs.papelera_dialog import PapeleraDialog
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow

RAIZ_REPO = Path(__file__).resolve().parent.parent
DIR_CAPTURAS_R7_F = RAIZ_REPO / "captures" / "r7" / "bloque_f"


def test_r7_08_papelera_con_vista_previa(qtbot):
    papelera = [
        Capitulo(
            id="c_del",
            titulo="Escena borrada",
            contenido="<p>Texto de prueba en la papelera.</p>",
            notas="Nota secreta de la escena",
            palabras=6,
            orden=0,
        )
    ]
    papelera[0]._fecha_borrado = "2026-12-19"
    restaurados = []

    dlg = PapeleraDialog(
        papelera,
        on_restaurar=lambda idx: restaurados.append(papelera.pop(idx)),
        on_eliminar=lambda idx: papelera.pop(idx),
        on_vaciar=papelera.clear,
    )
    qtbot.addWidget(dlg)
    dlg.show()
    QApplication.processEvents()

    assert dlg.lista.count() == 1
    assert dlg.preview_texto.isReadOnly()
    assert "Texto de prueba en la papelera" in dlg.preview_texto.toPlainText()
    assert not dlg.frame_notas.isVisible()

    QTest.mouseClick(dlg.btn_notas, Qt.MouseButton.LeftButton)
    assert dlg.frame_notas.isVisible()
    assert "Nota secreta" in dlg.lbl_notas.text()

    QTest.mouseClick(dlg.btn_restaurar, Qt.MouseButton.LeftButton)
    assert len(restaurados) == 1
    assert dlg.lbl_vacio.isVisible()
    dlg.close()


def test_r7_09_respaldos_y_lanzador(qtbot, tmp_path, monkeypatch):
    ruta = tmp_path / "novela_resp.tinta"
    crear_nuevo_proyecto(ruta, "Novela Respaldos", "Autor")
    carpeta_resp = tmp_path / "backups"
    info = crear_respaldo(str(ruta), str(carpeta_resp))

    dlg = BackupDialog(str(ruta), str(carpeta_resp))
    qtbot.addWidget(dlg)
    dlg.show()
    QApplication.processEvents()

    # Debe listar el respaldo con botón "Restaurar…"
    btns_rest = [b for b in dlg.findChildren(QPushButton) if b.text() == "Restaurar…"]
    assert len(btns_rest) >= 1

    # Al restaurar no sobrescribe el proyecto abierto y crea *_restaurado_*.tinta
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.No)
    dlg._restaurar_zip(info["ruta_zip"])
    restaurados = list(tmp_path.glob("novela_resp_restaurado_*.tinta"))
    assert len(restaurados) == 1
    dlg.close()

    # Lanzador tiene enlace "Restaurar desde un respaldo…"
    lanzador = LauncherDialog()
    qtbot.addWidget(lanzador)
    assert hasattr(lanzador, "btn_restaurar_respaldo")
    assert "respaldo" in lanzador.btn_restaurar_respaldo.text().lower()
    lanzador.close()


def test_r7_10_y_11_linea_tiempo_manual_y_qss(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    try:
        ruta = tmp_path / "r7_f.tinta"
        crear_nuevo_proyecto(ruta, "Novela R7F", "Autor Test")

        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.resize(1280, 820)
        win.show()
        win.top_bar._cambiar_modo("personajes")
        win.vista_personajes._cambiar_subvista(1)
        QApplication.processEvents()

        tl = win.vista_personajes.timeline_view
        assert tl.lbl_estado_vacio_hitos.isVisible()
        assert len(tl.findChildren(QSpinBox)) == 0
        assert hasattr(tl, "btn_ayuda_tl")
        assert hasattr(win.vista_personajes, "btn_ayuda_grafo")
        assert hasattr(win.top_bar, "act_manual")

        # Esqueleto del manual creado localmente
        manual_dir = RAIZ_REPO / "docs" / "manual"
        assert (manual_dir / "index.html").exists()
        for pag in (
            "primeros_pasos.html",
            "manuscrito.html",
            "personajes.html",
            "linea_tiempo.html",
            "temas.html",
            "respaldos.html",
            "exportar.html",
            "atajos.html",
        ):
            assert (manual_dir / pag).exists()

        # R7-11: QSS adicional al final de Apariencia con su explicación
        dlg_pref = PreferencesDialog(ruta_proyecto=str(ruta), parent=win)
        qtbot.addWidget(dlg_pref)
        textos_ap = [lbl.text() for lbl in dlg_pref.findChildren(QLabel)]
        assert any("Importar tema" in txt for txt in textos_ap)
        dlg_pref.close()

        # Capturas en 1600, 1280, 1024 y 900 px en dos temas
        DIR_CAPTURAS_R7_F.mkdir(parents=True, exist_ok=True)
        for tema in ("pergamino", "tinta"):
            tm.establecer_tema(tema)
            for ancho in (1600, 1280, 1024, 900):
                win.resize(ancho, 820)
                QApplication.processEvents()
                win.grab().save(str(DIR_CAPTURAS_R7_F / f"{tema}_{ancho}.png"))

        win.close()
    finally:
        tm.establecer_tema(prev_tema)
