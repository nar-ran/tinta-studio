"""Tests de píxeles y capturas para Ronda 6 · Bloque A (la hoja, R6-01 a R6-04)."""

from __future__ import annotations

from pathlib import Path
import sqlite3

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

import src.core.theme_manager as tm_mod
from src.core.theme_manager import TEMAS, TEMAS_USUARIO, ThemeManager
from src.database.connection import crear_nuevo_proyecto
from src.ui.main_window import MainWindow
from src.ui.widgets.editor_canvas import ANCHO_HOJA_CONTINUA, GAP_PAGINAS_PX
from src.core.config import obtener_settings


RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_ROSA = RAIZ_REPO / "tests" / "fixtures" / "temas" / "Tinta Rosa.json"
DIR_CAPTURAS_R6 = RAIZ_REPO / "captures" / "r6"


def _texto_capitulo_largo() -> str:
    parrafos = []
    for i in range(1, 42):
        parrafos.append(
            f"Párrafo {i}. El viento nocturno recorría los tejados de pizarra mientras las farolas "
            "proyectaban sombras largas sobre los adoquines húmedos del callejón antiguo."
        )
    return "\n\n".join(parrafos)


def _es_color_cercano(c: QColor, hex_ref: str, tol: int = 12) -> bool:
    ref = QColor(hex_ref)
    return (
        abs(c.red() - ref.red()) <= tol
        and abs(c.green() - ref.green()) <= tol
        and abs(c.blue() - ref.blue()) <= tol
    )


def test_r6_bloque_a_pixeles_margenes_titulo_cortes_y_scroll(qtbot, tmp_path, monkeypatch):
    settings = obtener_settings()
    prev_modo = settings.value("editor/modo_vista_pagina", "paginas")
    prev_zoom = settings.value("editor/zoom_pct", 100)
    prev_auto = settings.value("editor/zoom_auto", False)
    tm = ThemeManager.instancia()
    tema_prev = tm.tema_actual()
    papel_prev = tm.papel_actual()

    carpeta_temas = tmp_path / "temas_r6"
    monkeypatch.setattr(tm_mod, "DIR_TEMAS_USUARIO", carpeta_temas)

    try:
        # Instalar Tinta Rosa.json para capturas en 3 temas
        if RUTA_ROSA.exists():
            tm_mod.instalar_tema_archivo(RUTA_ROSA)

        db = tmp_path / "r6_hoja.tinta"
        crear_nuevo_proyecto(db, "Aventuras De Un Gato Inmortal")
        texto = _texto_capitulo_largo()
        with sqlite3.connect(db) as conn:
            conn.execute(
                "UPDATE documento SET titulo = ?, contenido = ?;",
                ("CAP. I: EL PRIMERO", "".join(f"<p>{p}</p>" for p in texto.split("\n\n"))),
            )
            conn.commit()

        DIR_CAPTURAS_R6.mkdir(parents=True, exist_ok=True)
        from PySide6.QtGui import QFontDatabase

        ruta_dejavu = Path(__file__).resolve().parent / "fixtures" / "DejaVuSerif.ttf"
        if ruta_dejavu.exists():
            fid = QFontDatabase.addApplicationFont(str(ruta_dejavu))
            fams = QFontDatabase.applicationFontFamilies(fid)
            if fams:
                with sqlite3.connect(db) as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO configuracion(clave, valor) VALUES('fuente_defecto', ?);",
                        (fams[0],),
                    )
                    conn.commit()
        win = MainWindow(ruta_proyecto=str(db))
        qtbot.addWidget(win)
        win.resize(1280, 800)
        win.show()
        QApplication.processEvents()

        # 1. Criterio: Scroll infinito — hoja 680 px con márgenes 64/72/48 y título dentro en Georgia 20 px
        win.top_bar.act_vista_infinito.trigger()
        win.editor_canvas.establecer_zoom(100)
        QApplication.processEvents()

        ec = win.editor_canvas
        assert ec.hoja_papel.width() == ANCHO_HOJA_CONTINUA == 680
        assert ec.lbl_titulo_capitulo.parentWidget() is ec.hoja_papel
        assert ec.lbl_titulo_capitulo.font().pixelSize() == 20
        assert ec.lbl_titulo_capitulo.y() >= 64
        assert abs(ec.editor_texto.x() - 72) <= 2

        # Comprobar por píxeles que la hoja de papel existe en x=0..680 (márgenes pintados en color paper)
        img_inf = ec.hoja_papel.grab().toImage()
        pal = tm.paleta_actual()
        assert _es_color_cercano(img_inf.pixelColor(20, 20), pal["paper"])
        assert _es_color_cercano(img_inf.pixelColor(660, 20), pal["paper"])
        # En la franja del margen izquierdo (x=20) no hay píxeles de texto
        for y_check in range(64, min(img_inf.height() - 48, 400), 12):
            assert _es_color_cercano(img_inf.pixelColor(20, y_check), pal["paper"])

        # 2. Criterio: Modo Separado por páginas — páginas iguales + separación de 24 px sin sobresalir
        win.top_bar.act_vista_paginas.trigger()
        QApplication.processEvents()
        total_pags = ec.total_paginas()
        assert total_pags >= 2
        vp = ec.editor_texto
        h_pag = ec._alto_pagina_actual
        assert vp.height() == total_pags * h_pag + (total_pags - 1) * GAP_PAGINAS_PX

        # Píxeles en página 1, separación (y = h_pag + 12) y página 2
        img_vp = vp.grab().toImage()
        # Dentro de página 1 (margen izquierdo y derecho) es color paper
        assert _es_color_cercano(img_vp.pixelColor(20, 100), pal["paper"])
        assert _es_color_cercano(img_vp.pixelColor(660, 100), pal["paper"])
        # Dentro de la separación de 24 px NO es color paper (transparente/canvas)
        assert not _es_color_cercano(img_vp.pixelColor(340, h_pag + 12), pal["paper"], tol=4)

        # 3. Criterio R6-04: "pág. X de N" sigue al scroll (centro del área visible)
        sb = ec.scroll_area.verticalScrollBar()
        assert ec.pagina_visible() == 1
        sb.setValue(int((h_pag + GAP_PAGINAS_PX) * 1.1))
        QApplication.processEvents()
        assert ec.pagina_visible() >= 2
        assert f"pág. {ec.pagina_visible()} de {total_pags}" in win.barra_estado.lbl_paginas.text()

        # Al bajar el scroll hasta el final se ve el final de la última página
        sb.setValue(sb.maximum())
        QApplication.processEvents()
        assert ec.pagina_visible() == total_pags

        # 4. Capturas obligatorias en captures/r6/ para Pergamino, Tinta y Rosa a 50, 100, 150 %
        temas_cap = [t for t in ("pergamino", "tinta", "rosa") if t in TEMAS]
        for tema in temas_cap:
            tm.establecer_tema(tema)
            for modo in ("paginas", "infinito"):
                if modo == "paginas":
                    win.top_bar.act_vista_paginas.trigger()
                else:
                    win.top_bar.act_vista_infinito.trigger()
                for z in (50, 100, 150):
                    ec.establecer_zoom(z)
                    sb.setValue(0)
                    QApplication.processEvents()
                    ec.grab().save(str(DIR_CAPTURAS_R6 / f"{tema}_{modo}_z{z}_inicio.png"))
                    if modo == "paginas":
                        sb.setValue(max(0, h_pag - 250))
                        QApplication.processEvents()
                        ec.grab().save(str(DIR_CAPTURAS_R6 / f"{tema}_{modo}_z{z}_corte1.png"))
                        sb.setValue(sb.maximum())
                        QApplication.processEvents()
                        ec.grab().save(str(DIR_CAPTURAS_R6 / f"{tema}_{modo}_z{z}_final.png"))

        win.close()
    finally:
        for tid in list(TEMAS_USUARIO):
            TEMAS.pop(tid, None)
            TEMAS_USUARIO.discard(tid)
        tm.establecer_tema(tema_prev if tema_prev in TEMAS else "pergamino")
        tm.establecer_papel(papel_prev)
        settings.setValue("editor/modo_vista_pagina", prev_modo)
        settings.setValue("editor/zoom_pct", prev_zoom)
        settings.setValue("editor/zoom_auto", prev_auto)
