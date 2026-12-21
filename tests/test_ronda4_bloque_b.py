"""Pruebas de regresión Ronda 4 Bloque B (R4-06..R4-07): Archivo/Abrir y orden de menús."""

import sqlite3

from PySide6.QtWidgets import QMessageBox

from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow


def test_r4_06_archivo_abrir_otro_proyecto_reinicia_estado_y_recientes(qtbot, tmp_path, monkeypatch):
    db_a = tmp_path / "novela_a.tinta"
    db_b = tmp_path / "novela_b.tinta"
    crear_nuevo_proyecto(db_a, "Novela A")
    crear_nuevo_proyecto(db_b, "Novela B")

    with sqlite3.connect(db_b) as conn:
        conn.execute(
            "INSERT INTO documento (id, orden, tipo, titulo, contenido, notas) "
            "VALUES ('cap_b_2', 1, 'capitulo', 'Capítulo B2', '<p>Texto B2</p>', '');"
        )
        conn.commit()

    win = MainWindow(ruta_proyecto=str(db_a))
    qtbot.addWidget(win)

    # Verificar estructura de Archivo
    textos_archivo = [a.text() for a in win.top_bar.menu_archivo.actions() if not a.isSeparator()]
    for esperado in (
        "Nuevo manuscrito…",
        "Abrir…",
        "Abrir reciente",
        "Cerrar manuscrito",
        "Guardar",
        "Guardar como…",
        "Exportar…",
        "Salir",
    ):
        assert esperado in textos_archivo

    # Escribir en A para dejar cambios sin guardar y pila de deshacer con contenido
    win.editor_canvas.editor_texto.insertPlainText("Texto escrito en A.")
    assert win._cambios_pendientes is True
    assert win.top_bar.act_deshacer.isEnabled() is True

    # Abrir B: debe preguntar, guardar A, cargar capítulos de B y limpiar deshacer
    def _mock_msg_exec(box_self):
        btn = box_self.defaultButton()
        if btn is not None:
            btn.click()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", _mock_msg_exec)
    assert win._abrir_manuscrito(str(db_b)) is True

    with sqlite3.connect(db_a) as conn:
        contenido_a = conn.execute("SELECT contenido FROM documento LIMIT 1").fetchone()[0]
    assert "Texto escrito en A." in contenido_a

    titulos_b = [c.get("titulo") for c in win.sidebar_izq.obtener_todos_los_capitulos()]
    assert "Capítulo B2" in titulos_b
    assert win.top_bar.act_deshacer.isEnabled() is False

    # Recientes: archivo inexistente aparece deshabilitado con "(no encontrado)"
    win.top_bar.actualizar_recientes([
        {"titulo": "Novela B", "ruta": str(db_b)},
        {"titulo": "Perdida", "ruta": str(tmp_path / "no_existe.tinta")},
    ])
    recs = [a for a in win.top_bar.menu_recientes.actions() if not a.isSeparator()]
    assert recs[0].isEnabled() is True
    assert recs[1].isEnabled() is False
    assert "(no encontrado)" in recs[1].text()
    win.close()


def test_r4_07_menus_sin_duplicados_estados_e_iconos_coherentes(qtbot, tmp_path):
    db = tmp_path / "menus_r4.tinta"
    crear_nuevo_proyecto(db, "Menús R4")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)
    tb = win.top_bar

    # Sin duplicados en Herramientas
    txt_herr = [a.text() for a in tb.menu_herramientas.actions() if not a.isSeparator()]
    assert "Temas…" not in txt_herr
    assert "Configuración de página…" not in txt_herr
    assert "Exportar…" not in txt_herr
    assert "Herramientas literarias…" in txt_herr
    assert tb.act_herramientas_lit.isEnabled() is True

    # OCR también en Insertar
    txt_ins = [a.text() for a in tb.menu_insertar.actions() if not a.isSeparator()]
    assert "Digitalizar cuaderno (OCR)…" in txt_ins

    # Estados checkables en Formato y Ver
    assert tb.act_b.isCheckable()
    assert tb.act_i.isCheckable()
    assert tb.act_u.isCheckable()
    assert tb.act_s.isCheckable()
    assert tb.act_al_izq.isChecked()
    tb.sincronizar_formato({"negrita": True, "alineacion": "center", "interlineado": 2.0, "estilo_parrafo": "Cita en bloque"})
    assert tb.act_b.isChecked() is True
    assert tb.act_al_cen.isChecked() is True
    assert tb.act_al_izq.isChecked() is False
    assert tb._acciones_interlineado["2.0"].isChecked() is True
    assert tb._acciones_estilo["Cita en bloque"].isChecked() is True

    assert tb.act_manuscrito.isChecked() is True
    tb._cambiar_modo("personajes")
    assert tb.act_personajes.isChecked() is True
    assert tb.act_manuscrito.isChecked() is False

    # Todos los ítems principales de los 7 menús tienen icono
    for menu in (
        tb.menu_archivo,
        tb.menu_editar,
        tb.menu_ver,
        tb.menu_insertar,
        tb.menu_formato,
        tb.menu_herramientas,
        tb.menu_ayuda,
    ):
        for act in menu.actions():
            if not act.isSeparator():
                assert not act.icon().isNull(), f"Falta icono en acción de menú: {act.text()}"
    win.close()
