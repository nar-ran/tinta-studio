"""Tests de regresión Ronda 8 · Bloque E (R8-15 y R8-16)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QDialog

from src.database.connection import crear_nuevo_proyecto
from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow


def _assert_sin_wal_ni_shm(ruta: Path) -> None:
    assert ruta.exists()
    assert not Path(f"{ruta}-wal").exists(), f"Quedó {ruta}-wal"
    assert not Path(f"{ruta}-shm").exists(), f"Quedó {ruta}-shm"


def test_r8_15_cerrar_ventana_abrir_otro_y_cerrar_manuscrito_sin_wal_ni_shm(qtbot, tmp_path):
    ruta_a = tmp_path / "libro_a.tinta"
    ruta_b = tmp_path / "libro_b.tinta"
    crear_nuevo_proyecto(ruta_a, "Libro A")
    crear_nuevo_proyecto(ruta_b, "Libro B")

    # 1. Abrir, editar, guardar y cerrar ventana -> solo queda libro_a.tinta
    win = MainWindow(ruta_proyecto=str(ruta_a))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()
    win.editor_canvas.editor_texto.setPlainText("Texto guardado en libro A.")
    win._cambios_pendientes = True
    assert win.guardar_proyecto()
    win.close()
    QApplication.processEvents()
    _assert_sin_wal_ni_shm(ruta_a)

    # 2. Abrir A, editar, guardar y abrir B -> A no deja -wal/-shm
    win2 = MainWindow(ruta_proyecto=str(ruta_a))
    qtbot.addWidget(win2)
    win2.show()
    QApplication.processEvents()
    win2.editor_canvas.editor_texto.setPlainText("Segunda edición de A.")
    win2._cambios_pendientes = True
    assert win2.guardar_proyecto()
    assert win2._cargar_otro_proyecto(str(ruta_b))
    QApplication.processEvents()
    _assert_sin_wal_ni_shm(ruta_a)

    # 3. Cerrar manuscrito en B -> B no deja -wal/-shm
    win2.editor_canvas.editor_texto.setPlainText("Texto en B.")
    win2._cambios_pendientes = True
    assert win2.guardar_proyecto()
    with patch.object(LauncherDialog, "exec", return_value=QDialog.DialogCode.Rejected):
        win2._cerrar_manuscrito()
    QApplication.processEvents()
    _assert_sin_wal_ni_shm(ruta_b)


def test_r8_16_html_guardado_sin_margenes_vista_y_migracion_silenciosa(qtbot, tmp_path):
    ruta = tmp_path / "html_limpio.tinta"
    crear_nuevo_proyecto(ruta, "HTML Limpio")

    # Ciclo 1..3: abrir, editar, guardar y reabrir sin acumular márgenes ni guardar root table
    margenes_primera = None
    for i in range(3):
        win = MainWindow(ruta_proyecto=str(ruta))
        qtbot.addWidget(win)
        win.show()
        QApplication.processEvents()
        fmt = win.editor_canvas.editor_texto.document().rootFrame().frameFormat()
        margenes_actual = (fmt.bottomMargin(), fmt.leftMargin(), fmt.rightMargin())
        if margenes_primera is None:
            margenes_primera = margenes_actual
        else:
            assert margenes_actual == margenes_primera

        win.editor_canvas.editor_texto.setPlainText(f"Párrafo limpio ciclo {i}.")
        win._cambios_pendientes = True
        assert win.guardar_proyecto()
        win.close()
        QApplication.processEvents()

        conn = sqlite3.connect(str(ruta))
        try:
            html_bd = conn.execute("SELECT contenido FROM documento LIMIT 1;").fetchone()[0]
        finally:
            conn.close()
        assert "-qt-table-type: root" not in html_bd
        assert "margin-left:72px" not in html_bd
        assert "margin-top:64px" not in html_bd

    # Migración silenciosa: inyectar HTML legado con -qt-table-type: root
    html_legado = (
        '<table style="-qt-table-type: root; margin-top:64px; margin-bottom:72px; '
        'margin-left:72px; margin-right:72px;"><tr><td><p>Texto legado limpio</p></td></tr></table>'
    )
    conn = sqlite3.connect(str(ruta))
    try:
        conn.execute("UPDATE documento SET contenido = ?;", (html_legado,))
        conn.commit()
    finally:
        conn.close()

    win_mig = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win_mig)
    win_mig.show()
    QApplication.processEvents()
    assert "Texto legado limpio" in win_mig.editor_canvas.editor_texto.toPlainText()
    win_mig._cambios_pendientes = True
    assert win_mig.guardar_proyecto()
    win_mig.close()
    QApplication.processEvents()

    conn = sqlite3.connect(str(ruta))
    try:
        html_post = conn.execute("SELECT contenido FROM documento LIMIT 1;").fetchone()[0]
    finally:
        conn.close()
    assert "-qt-table-type: root" not in html_post
    assert "Texto legado limpio" in html_post
