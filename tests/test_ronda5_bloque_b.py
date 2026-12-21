"""Pruebas de regresión Ronda 5 Bloque B (R5-05..R5-06): Papelera en menús y centrado del selector."""

import sqlite3
from PySide6.QtWidgets import QMessageBox

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_r5_05_papelera_en_archivo_y_editar_con_contador_y_reapertura(qtbot, tmp_path, monkeypatch):
    db = tmp_path / "papelera_menus.tinta"
    crear_nuevo_proyecto(db, "Papelera Menús")
    texto_largo = "<p>" + ("El gato inmortal cruzó la plaza silenciosa. " * 260) + "</p>"
    with sqlite3.connect(db) as conn:
        conn.execute("DELETE FROM documento;")
        conn.executemany(
            "INSERT INTO documento (id, orden, tipo, titulo, contenido, notas) VALUES (?,?,?,?,?,'');",
            [
                ("c1", 0, "capitulo", "Cap Uno", "<p>Inicio</p>"),
                ("c2", 1, "capitulo", "Cap Dos Largo", texto_largo),
                ("c3", 2, "capitulo", "Cap Tres", "<p>Final</p>"),
            ],
        )
        conn.commit()

    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)

    # Verificar orden en Archivo y Editar
    acciones_archivo = [a.text() for a in win.top_bar.menu_archivo.actions() if not a.isSeparator()]
    idx_prop = acciones_archivo.index("Propiedades del proyecto…")
    idx_pap = acciones_archivo.index("Papelera de capítulos")
    idx_resp = acciones_archivo.index("Respaldos…")
    assert idx_prop < idx_pap < idx_resp

    acciones_editar = [a.text() for a in win.top_bar.menu_editar.actions() if not a.isSeparator()]
    assert acciones_editar.index("Enviar capítulo a la papelera") == acciones_editar.index("Seleccionar todo") + 1

    assert win.top_bar.act_restaurar_papelera.text() == "Restaurar… (0)"
    assert win.top_bar.act_restaurar_papelera.isEnabled() is False
    assert win.top_bar.act_vaciar_papelera.isEnabled() is False

    # Enviar Cap Dos Largo a la papelera desde el menú Editar
    win.sidebar_izq.seleccionar_fila(1)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.Yes)
    win.top_bar.act_enviar_papelera.trigger()

    assert win.top_bar.act_restaurar_papelera.text() == "Restaurar… (1)"
    assert win.top_bar.act_restaurar_papelera.isEnabled() is True
    assert win.top_bar.act_vaciar_papelera.isEnabled() is True
    assert [c["titulo"] for c in win.sidebar_izq.obtener_todos_los_capitulos()] == ["Cap Uno", "Cap Tres"]

    # Guardar, cerrar y reabrir
    assert win.guardar_proyecto() is True
    win.close()

    win2 = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win2)
    assert win2.top_bar.act_restaurar_papelera.text() == "Restaurar… (1)"
    assert win2.top_bar.act_restaurar_papelera.isEnabled() is True

    # Restaurar desde Archivo ▸ Papelera de capítulos ▸ Restaurar…
    from src.ui.dialogs.papelera_dialog import PapeleraDialog

    def _mock_papelera_exec(dlg_self):
        dlg_self.lista.setCurrentRow(0)
        dlg_self._restaurar_actual()
        return PapeleraDialog.DialogCode.Accepted

    monkeypatch.setattr(PapeleraDialog, "exec", _mock_papelera_exec)
    win2.top_bar.act_restaurar_papelera.trigger()

    titulos_restaurados = [c["titulo"] for c in win2.sidebar_izq.obtener_todos_los_capitulos()]
    assert titulos_restaurados == ["Cap Uno", "Cap Dos Largo", "Cap Tres"]
    assert win2.top_bar.act_restaurar_papelera.text() == "Restaurar… (0)"
    assert win2.top_bar.act_restaurar_papelera.isEnabled() is False


def test_r5_06_selector_manuscrito_personajes_centrado_y_sin_solape(qtbot, tmp_path):
    db = tmp_path / "centrado.tinta"
    crear_nuevo_proyecto(db, "Centrado Selector")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    win.show()

    for ancho in (1000, 1280, 1700):
        win.resize(ancho, 760)
        qtbot.wait(30)
        fm = win.top_bar.frame_modos
        mb = win.top_bar.menu_bar
        ay = mb.actionGeometry(win.top_bar.menu_ayuda.menuAction())
        menu_fin = mb.x() + (ay.right() + 1 if ay.isValid() else mb.sizeHint().width()) + 6
        x_ideal = round((win.top_bar.fila_superior.width() - fm.width()) / 2)
        centro_sel = fm.x() + fm.width() / 2.0
        centro_win = win.top_bar.fila_superior.width() / 2.0
        if x_ideal >= menu_fin:
            assert abs(centro_sel - centro_win) <= 1.0, f"Ancho {ancho}: desvío {centro_sel - centro_win}"
        else:
            assert fm.x() == menu_fin
        assert fm.x() >= mb.x() + mb.width()

    # A 1700 px siempre está centrado incluso con fuente fallback offscreen
    assert abs((win.top_bar.frame_modos.x() + win.top_bar.frame_modos.width() / 2.0) - win.top_bar.fila_superior.width() / 2.0) <= 1.0

    # A 900 px no se solapa con la barra de menús ("Ayuda")
    win.resize(900, 760)
    qtbot.wait(30)
    fm = win.top_bar.frame_modos
    mb = win.top_bar.menu_bar
    assert fm.x() >= mb.x() + mb.width()
