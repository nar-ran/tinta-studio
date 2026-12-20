"""Tests de regresión Ronda 9 · Bloque A (R9-01 a R9-04)."""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication, QFileDialog

from src.core.config import obtener_settings
from src.core.theme_manager import ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.main_window import MainWindow
from src.ui.widgets.character_graph_view import NodoPersonajeItem
from src.ui.widgets.editor_canvas import ANCHO_HOJA_CONTINUA
from src.ui.widgets.sidebar_manuscript import ChapterDelegate

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_YOONMIN = RAIZ_REPO.parent / "No te gusto - YoonMin.tinta"
RUTA_ROSA_NOCHE = RAIZ_REPO.parent / "Tinta Rosa noche.json"
DIR_CAPTURAS_R9_A = RAIZ_REPO / "captures" / "r9" / "bloque_a"


def test_r9_01_titulo_largo_modo_paginas_y_estimacion_coincide(qtbot, tmp_path):
    ruta = tmp_path / "titulo_largo.tinta"
    crear_nuevo_proyecto(ruta, "Título Largo")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 840)
    win.show()
    QApplication.processEvents()

    titulo = "CAP. 67: EXTRA · LA REINA DEL DRAMA: NUESTRO JIMINIE HACE BUENAS ACCIONES SIN DEJAR SU NOMBRE"
    win.editor_canvas.establecer_modo_vista_pagina("paginas")
    win.editor_canvas.establecer_titulo_capitulo(titulo)
    win.editor_canvas.editor_texto.setPlainText("Primera línea del capítulo.\n" + ("Texto de prueba. " * 220))
    QApplication.processEvents()

    ed = win.editor_canvas.editor_texto
    h_tit = ed._altura_titulo_paginas()
    assert h_tit >= 60  # 3 líneas en Georgia 20 px
    rect_tit = QRectF(72.0, 40.0, float(ANCHO_HOJA_CONTINUA - 144), float(h_tit))

    for zoom in (100, 50):
        win.editor_canvas.establecer_zoom(zoom, guardar=False)
        QApplication.processEvents()
        cur = ed.textCursor()
        cur.setPosition(0)
        ed.setTextCursor(cur)
        QApplication.processEvents()
        rect_cursor = QRectF(ed.cursorRect())
        rect_texto = QRectF(72.0, rect_cursor.top(), float(ANCHO_HOJA_CONTINUA - 144), max(16.0, rect_cursor.height()))
        assert not rect_tit.intersects(rect_texto), f"Solape título/texto a {zoom}%: {rect_tit} vs {rect_texto}"
        assert rect_cursor.top() >= rect_tit.bottom() + 28.0
        assert rect_tit.right() <= ANCHO_HOJA_CONTINUA - 72.0

    pags_paginas = win.editor_canvas.total_paginas()
    win.editor_canvas.establecer_modo_vista_pagina("infinito")
    QApplication.processEvents()
    pags_infinito = win.editor_canvas.total_paginas()
    assert pags_paginas == pags_infinito

    DIR_CAPTURAS_R9_A.mkdir(parents=True, exist_ok=True)
    win.editor_canvas.establecer_modo_vista_pagina("paginas")
    for zoom in (100, 50):
        win.editor_canvas.establecer_zoom(zoom, guardar=False)
        QApplication.processEvents()
        win.grab().save(str(DIR_CAPTURAS_R9_A / f"titulo_largo_{zoom}.png"))
    win.close()


def test_r9_02_cambiar_tema_mantiene_catalogos_y_delegate(qtbot, tmp_path):
    d = ChapterDelegate()
    assert d._catalogos_seccion is None

    if not RUTA_YOONMIN.exists():
        return
    dst = tmp_path / RUTA_YOONMIN.name
    shutil.copy2(RUTA_YOONMIN, dst)

    win = MainWindow(ruta_proyecto=str(dst))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    tm = ThemeManager.instancia()
    tm.establecer_tema("tinta")
    tm.establecer_tema("pergamino")
    QApplication.processEvents()

    modelo = win.sidebar_izq.lista_capitulos.model()
    etiq_67 = win.sidebar_izq.delegate._etiqueta_para_index(modelo.index(67, 0))
    assert etiq_67 == "Cap. 67"
    win.close()


def test_r9_03_ficha_y_mapa_coinciden_en_prologo(qtbot, tmp_path):
    if not RUTA_YOONMIN.exists():
        return
    dst = tmp_path / RUTA_YOONMIN.name
    shutil.copy2(RUTA_YOONMIN, dst)

    win = MainWindow(ruta_proyecto=str(dst))
    qtbot.addWidget(win)
    win.show()
    win.top_bar.act_personajes.trigger()
    QApplication.processEvents()

    vp = win.vista_personajes
    vp.slider_capitulo.setValue(1)  # Prólogo
    QApplication.processEvents()

    nombres_visibles = {
        it.datos.get("nombre")
        for it in vp.scene.items()
        if isinstance(it, NodoPersonajeItem) and it.isVisible()
    }
    assert "Park Jimin" in nombres_visibles
    assert "Min Yoongi" in nombres_visibles

    jimin = next(p for p in vp.grafo.obtener_todos_los_personajes() if p.get("nombre") == "Park Jimin")
    vp.personaje_seleccionado_id = jimin["id"]
    vp._actualizar_ficha()
    QApplication.processEvents()
    assert vp.lbl_vital_nota.text() != "No ha aparecido" or vp.lbl_vital_nota.isHidden()
    win.close()


def test_r9_04_importar_tema_aplica_y_guarda_y_cancelar_revierte(qtbot):
    if not RUTA_ROSA_NOCHE.exists():
        return
    tm = ThemeManager.instancia()
    assert tm.tema_actual() == "pergamino"

    prefs = PreferencesDialog()
    qtbot.addWidget(prefs)

    # Vista previa + cancelar vuelve al anterior
    prefs._seleccionar_tema_tarjeta("tinta")
    assert tm.tema_actual() == "tinta"
    prefs.reject()
    assert tm.tema_actual() == "pergamino"

    # Importar aplica y guarda en el acto
    prefs2 = PreferencesDialog()
    qtbot.addWidget(prefs2)
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(RUTA_ROSA_NOCHE), "")):
        prefs2._importar_tema_json()
    assert tm.tema_actual() != "pergamino"
    assert str(obtener_settings().value("tema")) == tm.tema_actual()
    prefs2.close()
