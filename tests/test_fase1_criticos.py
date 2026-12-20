import os
import sqlite3
import stat
import zipfile
from pathlib import Path
import pytest
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMessageBox

from src.core.backup_service import crear_respaldo, listar_respaldos
from src.core.texto import nombre_archivo_seguro
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import cargar_grafo_bd, validar_archivo_tinta
from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow


def test_1_1_proyecto_nuevo_sin_personajes_de_ejemplo(qtbot, tmp_path):
    ruta = tmp_path / "sin_personajes.tinta"
    crear_nuevo_proyecto(ruta, "Obra Limpia")

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    assert win.vista_personajes.personaje_seleccionado_id is None
    assert win.vista_personajes.grafo.obtener_todos_los_personajes() == []
    assert win.guardar_proyecto() is True

    conn = sqlite3.connect(str(ruta))
    count = conn.execute("SELECT count(*) FROM personajes;").fetchone()[0]
    conn.close()
    assert count == 0
    win.close()


def test_1_2_archivo_corrupto_no_carga_ejemplos(qtbot, tmp_path, monkeypatch):
    ruta_corrupta = tmp_path / "corrupto.tinta"
    contenido_original = b"esto no es sqlite ni tinta"
    ruta_corrupta.write_bytes(contenido_original)

    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))

    win = MainWindow(ruta_proyecto=str(ruta_corrupta))
    qtbot.addWidget(win)
    assert win.carga_exitosa is False
    assert win.sidebar_izq.lista_capitulos.count() == 0
    assert ruta_corrupta.read_bytes() == contenido_original
    win.close()


def test_1_3_error_guardado_solo_lectura_y_barra_estado(qtbot, tmp_path, monkeypatch):
    es_root = getattr(os, "geteuid", lambda: -1)() == 0
    es_admin_win = False
    if os.name == "nt":
        try:
            import ctypes

            es_admin_win = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            es_admin_win = False
    if es_root or es_admin_win:
        pytest.skip("Los permisos de solo lectura no aplican como administrador/root")

    ruta = tmp_path / "solo_lectura.tinta"
    crear_nuevo_proyecto(ruta, "Obra Protegida")

    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)

    errores_mostrados = []
    monkeypatch.setattr(
        QMessageBox,
        "critical",
        staticmethod(lambda *a, **k: errores_mostrados.append(a) or QMessageBox.StandardButton.Ok),
    )

    os.chmod(ruta, stat.S_IREAD)
    try:
        win.editor_canvas.editor_texto.insertPlainText("Cambio bloqueado")
        ok = win.guardar_proyecto()
        assert ok is False
        assert win.barra_estado.lbl_guardado_texto.text() == "Error al guardar"
        assert len(errores_mostrados) == 1
    finally:
        os.chmod(ruta, stat.S_IREAD | stat.S_IWRITE)
        win._cambios_pendientes = False
        win.close()


def test_1_4_close_event_protege_cambios_sin_guardar(qtbot, monkeypatch):
    win = MainWindow(ruta_proyecto=None)
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.insertPlainText("Texto sin archivo")
    assert win._cambios_pendientes is True

    monkeypatch.setattr(
        QMessageBox,
        "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Cancel),
    )

    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted() is False

    win._cambios_pendientes = False
    win.close()


def test_1_5_rechaza_sqlite_ajeno_sin_modificarlo(tmp_path):
    ruta_ajena = tmp_path / "ajeno.db"
    conn = sqlite3.connect(str(ruta_ajena))
    conn.execute("CREATE TABLE clientes (id INTEGER PRIMARY KEY, nombre TEXT);")
    conn.execute("INSERT INTO clientes VALUES (1, 'Ana');")
    conn.commit()
    conn.close()

    bytes_antes = ruta_ajena.read_bytes()

    try:
        validar_archivo_tinta(ruta_ajena)
        assert False, "Debió rechazar el archivo .db ajeno"
    except ValueError:
        pass

    try:
        cargar_grafo_bd(ruta_ajena)
        assert False, "cargar_grafo_bd debió rechazar el archivo .db ajeno"
    except ValueError:
        pass

    assert ruta_ajena.read_bytes() == bytes_antes


def test_1_6_crear_proyecto_existente_no_sobrescribe(qtbot, tmp_path, monkeypatch):
    ruta = tmp_path / "Mi_Novela.tinta"
    crear_nuevo_proyecto(ruta, "Mi Novela")
    conn = sqlite3.connect(str(ruta))
    conn.execute("UPDATE documento SET contenido = 'Contenido sagrado';")
    conn.commit()
    conn.close()

    lanzador = LauncherDialog()
    qtbot.addWidget(lanzador)
    lanzador.ui.input_titulo.setText("Mi Novela")
    lanzador.ui.input_ruta.setText(str(tmp_path))

    # Simular que el usuario elige "Elegir otro nombre" (no abrir ni sobrescribir)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: None)

    lanzador.on_crear_proyecto()

    conn2 = sqlite3.connect(str(ruta))
    contenido = conn2.execute("SELECT contenido FROM documento LIMIT 1;").fetchone()[0]
    conn2.close()
    assert contenido == "Contenido sagrado"


def test_1_7_nombre_archivo_seguro():
    assert nombre_archivo_seguro("Libro: parte 1") == "Libro_ parte 1"
    assert nombre_archivo_seguro("¿Quién?") == "¿Quién_"
    assert nombre_archivo_seguro("a/b") == "a_b"
    assert nombre_archivo_seguro("CON") == "_CON"
    assert nombre_archivo_seguro("   ...   ") == "Sin_titulo"


def test_1_8_papelera_capitulos_pide_confirmacion_y_restaura(qtbot, tmp_path, monkeypatch):
    ruta = tmp_path / "papelera.tinta"
    crear_nuevo_proyecto(ruta, "Obra Papelera")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)

    win.sidebar_izq.agregar_nuevo_capitulo()
    assert win.sidebar_izq.lista_capitulos.count() == 2

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    win.sidebar_izq.eliminar_capitulo_seleccionado()
    assert win.sidebar_izq.lista_capitulos.count() == 1
    assert len(win.sidebar_izq._papelera) == 1

    # Restaurar desde papelera
    from src.ui.dialogs.papelera_dialog import PapeleraDialog

    def _mock_papelera_exec(dlg_self):
        dlg_self.lista.setCurrentRow(0)
        dlg_self._restaurar_actual()
        return PapeleraDialog.DialogCode.Accepted

    monkeypatch.setattr(PapeleraDialog, "exec", _mock_papelera_exec)
    win.sidebar_izq.abrir_papelera()
    assert win.sidebar_izq.lista_capitulos.count() == 2
    assert len(win.sidebar_izq._papelera) == 0
    win.close()


def test_1_9_guardar_como_no_mezcla_proyectos(qtbot, tmp_path):
    ruta_a = tmp_path / "A.tinta"
    ruta_b = tmp_path / "B.tinta"
    crear_nuevo_proyecto(ruta_a, "Novela A")
    crear_nuevo_proyecto(ruta_b, "Novela B")

    win = MainWindow(ruta_proyecto=str(ruta_a))
    qtbot.addWidget(win)
    win.editor_canvas.editor_texto.insertPlainText("Texto exclusivo de A. ")
    assert win.guardar_proyecto_como(str(ruta_b)) is True
    assert Path(win.ruta_proyecto) == ruta_b

    conn = sqlite3.connect(str(ruta_b))
    filas = conn.execute("SELECT titulo, contenido FROM documento;").fetchall()
    conn.close()
    assert len(filas) == 1
    assert "Texto exclusivo de A." in filas[0][1]
    win.close()


def test_1_10_respaldo_zip_contiene_sqlite_valido_y_filtra_por_nombre(tmp_path):
    ruta_nov = tmp_path / "Novela.tinta"
    ruta_nov2 = tmp_path / "Novela_2.tinta"
    crear_nuevo_proyecto(ruta_nov, "Novela")
    crear_nuevo_proyecto(ruta_nov2, "Novela 2")
    carpeta_bak = tmp_path / "Backups"

    info = crear_respaldo(ruta_nov, carpeta_bak)
    crear_respaldo(ruta_nov2, carpeta_bak)

    assert "__" in info["nombre"]
    respaldos_nov = listar_respaldos(ruta_nov, carpeta_bak)
    assert len(respaldos_nov) == 1
    assert respaldos_nov[0]["nombre"].startswith("Novela__")

    extract_dir = tmp_path / "ext"
    with zipfile.ZipFile(info["ruta_zip"], "r") as zf:
        zf.extractall(extract_dir)

    copia = extract_dir / "Novela.tinta"
    assert copia.exists()
    conn = sqlite3.connect(str(copia))
    titulos = [r[0] for r in conn.execute("SELECT titulo FROM documento;").fetchall()]
    conn.close()
    assert "Capítulo 1" in titulos
