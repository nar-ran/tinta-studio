from PySide6.QtCore import QThreadPool

from src.core.tareas_async import TareaRunnable
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import CharacterGraphView
from src.ui.widgets.editor_canvas import EditorCanvas


def test_5_1_debounce_conteo_y_no_html_en_cada_tecla(qtbot, tmp_path):
    db = tmp_path / "perf.tinta"
    crear_nuevo_proyecto(db, "Perf")
    win = MainWindow(ruta_proyecto=str(db))
    qtbot.addWidget(win)

    assert win._timer_autoguardado.interval() == 3000
    assert win.editor_canvas._timer_conteo.interval() == 400

    conteos = []
    win.editor_canvas.conteo_palabras_actualizado.connect(conteos.append)
    win.editor_canvas.editor_texto.insertPlainText("Palabra nueva ")
    # Aún no debe haberse emitido el conteo antes de los 400 ms
    assert len(conteos) == 0
    assert win._cambios_pendientes is True

    qtbot.waitUntil(lambda: len(conteos) == 1, timeout=1500)
    win.close()


def test_5_4_grafo_no_recrea_escena_al_cambiar_capitulo_o_estado(qtbot):
    view = CharacterGraphView()
    qtbot.addWidget(view)
    pjs = [
        {"id": "a", "nombre": "Ana", "rol": "Protagonista", "color": "gold", "primera_aparicion": "c1", "x": 150.0, "y": 200.0},
        {"id": "b", "nombre": "Beto", "rol": "Aliado", "color": "green", "primera_aparicion": "c2", "x": 350.0, "y": 200.0},
    ]
    rels = [{"id": "r1", "origen": "a", "destino": "b", "tipo": "Alianza", "capitulo": 2, "capitulo_id": "c2", "fuerza": 3}]
    caps = [{"id": "c1", "titulo": "Uno"}, {"id": "c2", "titulo": "Dos"}]
    view.cargar_datos(pjs, rels, caps)

    nodo_a_antes = view._items_nodos["a"]
    view.slider_capitulo.setValue(2)
    assert view._items_nodos["a"] is nodo_a_antes
    assert view._items_nodos["b"].isVisible() is True

    view._cambiar_estado_vital("Fallecido")
    assert view._items_nodos["a"] is nodo_a_antes
    assert view._items_nodos["a"].datos["_estado_cap"] == "Fallecido"


def test_5_5_tarea_runnable_en_threadpool(qtbot):
    resultados = []
    tarea = TareaRunnable(lambda x, y: x + y, 4, 5)
    tarea.signals.terminado.connect(resultados.append)
    QThreadPool.globalInstance().start(tarea)
    qtbot.waitUntil(lambda: resultados == [9], timeout=2000)
