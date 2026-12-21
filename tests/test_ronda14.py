"""Tests de Ronda 14 (R14-02..R14-05)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication, QLabel

import src.ui.dialogs.ocr_dialog as ocr_mod
from src.core.config import obtener_settings
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.about_dialog import COMPONENTES_TERCEROS
from src.ui.dialogs.project_properties_dialog import ProjectPropertiesDialog
from src.ui.main_window import MainWindow


def test_r14_02_manual_numeracion_de_9_y_sin_catalogos_en_pie():
    manual_dir = Path(__file__).resolve().parent.parent / "docs" / "manual"
    for idx, nombre in enumerate(
        (
            "primeros_pasos.html",
            "manuscrito.html",
            "personajes.html",
            "linea_tiempo.html",
            "temas.html",
            "respaldos.html",
            "exportar.html",
            "atajos.html",
            "faq.html",
        ),
        start=1,
    ):
        txt = (manual_dir / nombre).read_text(encoding="utf-8")
        assert f"Capítulo {idx} de 9" in txt
        assert "de 8" not in txt

    temas_txt = (manual_dir / "temas.html").read_text(encoding="utf-8")
    assert "corrector local, catálogos" not in temas_txt


def test_r14_03_ocr_usa_rapidocr_aunque_tesseract_este_disponible(tmp_path, monkeypatch):
    img_path = tmp_path / "ocr_test.png"
    Image.new("RGB", (120, 40), color=(255, 255, 255)).save(img_path)

    llamadas_rapid = []

    def _fake_rapid(_motor, _img, _lang, _origen):
        llamadas_rapid.append(True)
        return {
            "texto": "Hola mundo",
            "confianza": 95.0,
            "bajas": [],
            "bajas_detalle": [],
            "cajas": [{"texto": "Hola mundo", "bbox": [0, 0, 50, 20]}],
            "_lineas_validas": 1,
        }

    monkeypatch.setattr(ocr_mod, "_tesseract_disponible", lambda: True)
    monkeypatch.setattr(ocr_mod, "_obtener_motor_ocr", lambda _lang: object())
    monkeypatch.setattr(ocr_mod, "_ejecutar_rapidocr_en_imagen", _fake_rapid)

    res = ocr_mod._ejecutar_ocr_local(str(img_path), "spa", "auto")
    assert len(llamadas_rapid) >= 1
    assert res["texto"] == "Hola mundo"
    assert len(res["cajas"]) == 1
    assert not any("tesseract" in c["nombre"].lower() for c in COMPONENTES_TERCEROS)


def test_r14_04_nota_fuente_propiedades_usa_muted(qtbot):
    dlg = ProjectPropertiesDialog({"titulo": "Prueba", "fuente": "Calibri"})
    qtbot.addWidget(dlg)
    notas = [l for l in dlg.findChildren(QLabel) if "Se usa en todo el manuscrito" in l.text()]
    assert len(notas) == 1
    st = notas[0].styleSheet()
    assert "11.5px" in st
    assert "palette(mid)" not in st
    dlg.close()


def test_r14_05_corrector_y_arcos_activados_por_defecto_y_respetan_apagado(qtbot, tmp_path):
    settings = obtener_settings()
    settings.remove("editor/corrector_ortografico")
    settings.remove("inspector/arcos")

    ruta = tmp_path / "r14_05.tinta"
    crear_nuevo_proyecto(ruta, "R14 05")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    assert win.editor_canvas._highlighter.activo() is True
    assert win.sidebar_der.bloque_arcos.isVisibleTo(win.sidebar_der) is True
    win.close()

    # Si la usuaria lo apagó a mano, se respeta
    settings.setValue("editor/corrector_ortografico", False)
    settings.setValue("inspector/arcos", False)
    win2 = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win2)
    win2.show()
    QApplication.processEvents()

    assert win2.editor_canvas._highlighter.activo() is False
    assert win2.sidebar_der.bloque_arcos.isVisibleTo(win2.sidebar_der) is False
    win2.close()


def test_sidebar_der_redimensionable_en_splitter(qtbot, tmp_path):
    ruta = tmp_path / "split_der.tinta"
    crear_nuevo_proyecto(ruta, "Splitter Der")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1400, 820)
    win.show()
    QApplication.processEvents()

    win.splitter_cuerpo.setSizes([220, 830, 350])
    QApplication.processEvents()
    assert win.sidebar_der.width() >= 320
    win.close()


def test_personajes_boton_mostrar_ocultar_panel_detalle(qtbot, tmp_path):
    ruta = tmp_path / "toggle_ficha.tinta"
    crear_nuevo_proyecto(ruta, "Toggle Ficha")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    win.top_bar.btn_modo_personajes.click()
    QApplication.processEvents()

    vp = win.vista_personajes
    assert vp.panel_ficha.isVisible() is True
    assert vp.btn_toggle_ficha.isChecked() is True

    vp.btn_toggle_ficha.click()
    QApplication.processEvents()
    assert vp.panel_ficha.isVisible() is False

    vp.btn_toggle_ficha.click()
    QApplication.processEvents()
    assert vp.panel_ficha.isVisible() is True
    win.close()


def test_personajes_leyenda_incluye_lugar_faccion_y_objeto(qtbot, tmp_path):
    ruta = tmp_path / "leyenda_mundo.tinta"
    crear_nuevo_proyecto(ruta, "Leyenda Mundo")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.top_bar.btn_modo_personajes.click()
    QApplication.processEvents()

    vp = win.vista_personajes
    textos = [
        vp.leyenda_roles_layout.itemAt(i).widget().text()
        for i in range(vp.leyenda_roles_layout.count())
        if vp.leyenda_roles_layout.itemAt(i).widget() is not None
        and hasattr(vp.leyenda_roles_layout.itemAt(i).widget(), "text")
    ]
    for esperado in ("Protagonista", "Lugar", "Facción", "Objeto", "--- Aún no ocurre"):
        assert esperado in textos
    win.close()


def test_personajes_toolbar_alojada_en_top_bar(qtbot, tmp_path):
    ruta = tmp_path / "toolbar_unificada.tinta"
    crear_nuevo_proyecto(ruta, "Toolbar Unificada")
    win = MainWindow(ruta_proyecto=str(ruta))
    qtbot.addWidget(win)
    win.show()
    QApplication.processEvents()

    assert win.vista_personajes.barra_toolbar_grafo.parent() is win.top_bar
    assert win.top_bar.fila_herramientas.isVisible() is True
    assert win.vista_personajes.barra_toolbar_grafo.isVisible() is False

    win.top_bar.btn_modo_personajes.click()
    QApplication.processEvents()
    assert win.top_bar.fila_herramientas.isVisible() is False
    assert win.vista_personajes.barra_toolbar_grafo.isVisible() is True

    win.top_bar.btn_modo_manuscrito.click()
    QApplication.processEvents()
    assert win.top_bar.fila_herramientas.isVisible() is True
    assert win.vista_personajes.barra_toolbar_grafo.isVisible() is False
    win.close()
