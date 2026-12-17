from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListView, QPushButton

from src.core.modelo import Capitulo, CursorManoFilter, ProyectoService
from src.core.pagina import FORMATOS_BASE, MARGENES_BASE, mm_a_px
from src.core.texto import a_romano
from src.core.theme_manager import ThemeManager, obtener_paleta
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.ui.widgets.sidebar_manuscript import SidebarManuscript


def test_4_1_modelo_y_qlistview(qtbot, tmp_path):
    db = tmp_path / "modelo.tinta"
    crear_nuevo_proyecto(db, "Obra Modelo", autor="Autora")

    svc = ProyectoService()
    proyecto = svc.cargar(db)
    assert proyecto.titulo == "Obra Modelo"
    assert proyecto.autor == "Autora"
    assert len(proyecto.capitulos) == 1
    assert isinstance(proyecto.capitulos[0], Capitulo)

    sidebar = SidebarManuscript()
    qtbot.addWidget(sidebar)
    assert isinstance(sidebar.lista_capitulos, QListView)
    sidebar.cargar_capitulos(proyecto.capitulos)
    assert sidebar.modelo.rowCount() == 1


def test_4_2_y_4_9_api_publica_y_bloqueo_inicial(qtbot, tmp_path):
    db = tmp_path / "api.tinta"
    crear_nuevo_proyecto(db, "API")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)

    assert win._bloqueo_edicion_capitulo is False
    win.editor_canvas.establecer_titulo_capitulo("PRÓLOGO")
    assert win.editor_canvas.lbl_titulo_capitulo.text() == "PRÓLOGO"
    assert win.editor_canvas.pagina_actual() >= 1
    assert win.editor_canvas.total_paginas() >= 1

    win.top_bar.mostrar_herramientas(False)
    assert win.top_bar.fila_herramientas.isHidden() is True
    win.close()


def test_4_3_dependencias_pagina_y_romano():
    assert "A4" in FORMATOS_BASE
    assert "Normal" in MARGENES_BASE
    assert mm_a_px(210) >= 600
    assert a_romano(4) == "IV"
    assert a_romano(14) == "XIV"


def test_4_7_theme_manager_copia_y_senal(qtbot):
    p1 = obtener_paleta("pergamino")
    p1["gold"] = "#000000"
    p2 = obtener_paleta("pergamino")
    assert p2["gold"] != "#000000"

    tm = ThemeManager.instancia()
    recibidos = []
    tm.tema_cambiado.connect(lambda d: recibidos.append(d["id"]))
    tm.establecer_tema("tinta")
    assert tm.tema_actual() == "tinta"
    assert "tinta" in recibidos
    tm.establecer_tema("pergamino")


def test_4_10_cursor_mano_filter(qtbot):
    filtro = CursorManoFilter()
    btn = QPushButton("Dinámico")
    btn.installEventFilter(filtro)
    qtbot.addWidget(btn)
    btn.show()
    assert btn.cursor().shape() == Qt.CursorShape.PointingHandCursor
