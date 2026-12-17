from pathlib import Path
from src.database.connection import crear_nuevo_proyecto
from src.ui.launcher_dialog import LauncherDialog
from src.ui.main_window import MainWindow


def test_smoke_launcher_y_main_window(qtbot, tmp_path):
    lanzador = LauncherDialog()
    qtbot.addWidget(lanzador)
    assert lanzador.objectName() == "LauncherDialog"

    ruta_tinta = tmp_path / "obra_prueba.tinta"
    crear_nuevo_proyecto(ruta_tinta, "Obra de Prueba")
    assert ruta_tinta.exists()

    ventana = MainWindow(ruta_proyecto=str(ruta_tinta))
    qtbot.addWidget(ventana)
    assert "Obra de Prueba" in ventana.windowTitle()
    assert ventana.editor_canvas.editor_texto.toPlainText() == "Érase una vez..."
    ventana.close()
