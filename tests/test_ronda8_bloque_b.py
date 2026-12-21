"""Tests de regresión Ronda 8 · Bloque B (R8-07)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel

from src.core.catalogos import catalogos_por_defecto_fabrica
from src.core.narrative_graph import NarrativeGraph
from src.core.theme_manager import TEMAS, ThemeManager, eliminar_tema_usuario, instalar_tema_archivo
from src.ui.widgets.character_graph_view import CharacterGraphView, _RelacionDialog

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_ROSA_NOCHE = RAIZ_REPO / "tests" / "fixtures" / "temas" / "Tinta Rosa noche.json"
DIR_CAPTURAS_R8_B = RAIZ_REPO / "captures" / "r8" / "bloque_b"


def _nodos_ejemplo() -> list[dict]:
    return [
        {"id": "p1", "nombre": "Neil", "categoria": "Personaje", "rol": "Protagonista", "color": "gold"},
        {"id": "p2", "nombre": "Mara", "categoria": "Personaje", "rol": "Aliado", "color": "green"},
        {"id": "l1", "nombre": "Lago", "categoria": "Lugar", "color": "blue"},
        {"id": "l2", "nombre": "Castillo de la realeza", "categoria": "Lugar", "color": "blue"},
        {"id": "l3", "nombre": "Casa de la híbrida", "categoria": "Lugar", "color": "blue"},
        {"id": "l4", "nombre": "Nueva Orleans", "categoria": "Lugar", "color": "blue"},
        {"id": "h1", "nombre": "Neil se vuelve inmortal", "categoria": "Hito", "color": "gold"},
    ]


def test_r8_07_pares_disponibles_y_exclusion_hitos(qtbot):
    dlg = _RelacionDialog(_nodos_ejemplo())
    qtbot.addWidget(dlg)

    pares_claves = {(co, cd) for co, cd, _ in dlg.pares_disponibles}
    assert ("Personaje", "Personaje") in pares_claves
    assert ("Personaje", "Lugar") in pares_claves
    assert ("Lugar", "Lugar") in pares_claves
    assert ("Personaje", "Facción") not in pares_claves
    assert ("Personaje", "Objeto") not in pares_claves
    assert ("Facción", "Facción") not in pares_claves

    for co, cd, _ in dlg.pares_disponibles:
        assert dlg.seleccionar_par(co, cd)
        origenes = [dlg.combo_origen.itemText(i) for i in range(dlg.combo_origen.count())]
        destinos = [dlg.combo_destino.itemText(i) for i in range(dlg.combo_destino.count())]
        assert "Neil se vuelve inmortal" not in origenes
        assert "Neil se vuelve inmortal" not in destinos

    assert dlg.seleccionar_par("Personaje", "Lugar")
    destinos_lugar = [dlg.combo_destino.itemText(i) for i in range(dlg.combo_destino.count())]
    assert destinos_lugar == [
        "Lago",
        "Castillo de la realeza",
        "Casa de la híbrida",
        "Nueva Orleans",
    ]
    tipos_pl = [dlg.combo_tipo.itemText(i) for i in range(dlg.combo_tipo.count())]
    assert "Mentoría" not in tipos_pl
    assert "Vive en" in tipos_pl
    dlg.close()


def test_r8_07_nodo_seleccionado_preselecciona_par_y_desde(qtbot):
    dlg = _RelacionDialog(_nodos_ejemplo(), nodo_inicial_id="l2")
    qtbot.addWidget(dlg)
    assert dlg.combo_origen.currentData() == "l2"
    assert dlg.combo_destino.currentData() != "l2"
    dlg.close()


def test_r8_07_descripcion_tipo_y_ficha_agrupada(qtbot):
    vinculos = list(catalogos_por_defecto_fabrica()["vinculo"])
    vinculos.append({
        "clave": "Personaje|Lugar|Custodia",
        "nombre": "Custodia",
        "cat_origen": "Personaje",
        "cat_destino": "Lugar",
        "dirigido": True,
        "estilo": "continua",
        "descripcion": "Protege este enclave de intrusos.",
    })
    dlg = _RelacionDialog(_nodos_ejemplo(), vinculos_catalogo=vinculos)
    qtbot.addWidget(dlg)
    assert dlg.seleccionar_par("Personaje", "Lugar")
    dlg.combo_tipo.setCurrentText("Custodia")
    QApplication.processEvents()
    assert not dlg.lbl_desc_tipo.isHidden()
    assert "Protege este enclave" in dlg.lbl_desc_tipo.text()
    dlg.close()

    grafo = NarrativeGraph()
    grafo.agregar_personaje("p1", "Neil", rol="Protagonista", color="gold", categoria="Personaje")
    grafo.agregar_personaje("p2", "Mara", rol="Aliado", color="green", categoria="Personaje")
    grafo.agregar_personaje("l1", "Lago", color="blue", categoria="Lugar")
    grafo.agregar_personaje("o1", "Daga", color="gold", categoria="Objeto")
    grafo.agregar_personaje("f1", "Cónclave", color="red", categoria="Facción")
    grafo.agregar_relacion("p1", "p2", "Alianza", 1, 4)
    grafo.agregar_relacion("p1", "l1", "Visita", 1, 3)
    grafo.agregar_relacion("p1", "o1", "Posee", 1, 5)
    grafo.agregar_relacion("p1", "f1", "Enemigo de", 1, 4)

    vista = CharacterGraphView()
    qtbot.addWidget(vista)
    vista.grafo = grafo
    vista.capitulo_activo = 1
    vista.personaje_seleccionado_id = "p1"
    vista._actualizar_ficha()
    QApplication.processEvents()

    subtitulos = [
        w.text()
        for w in vista.panel_ficha.findChildren(QLabel, "graph_ficha_grupo_rel")
    ]
    assert subtitulos == ["Personajes", "Lugares", "Objetos", "Facciones"]
    vista.close()


def test_r8_capturas_bloque_b(qtbot):
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    tid_rn = None
    try:
        norm, errores, _ = instalar_tema_archivo(RUTA_ROSA_NOCHE)
        assert not errores and norm
        tid_rn = norm["id"]
        DIR_CAPTURAS_R8_B.mkdir(parents=True, exist_ok=True)
        for tid, nombre in (("pergamino", "dialogo_pergamino"), (tid_rn, "dialogo_rosa_noche")):
            tm.establecer_tema(tid)
            dlg = _RelacionDialog(_nodos_ejemplo(), tema=tid)
            qtbot.addWidget(dlg)
            dlg.seleccionar_par("Personaje", "Lugar")
            dlg.show()
            QApplication.processEvents()
            dlg.grab().save(str(DIR_CAPTURAS_R8_B / f"{nombre}.png"))
            dlg.close()
    finally:
        if tid_rn:
            eliminar_tema_usuario(tid_rn)
        tm.establecer_tema(prev_tema if prev_tema in TEMAS else "pergamino")
