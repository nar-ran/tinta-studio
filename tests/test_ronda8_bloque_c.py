"""Tests de regresión Ronda 8 · Bloque C (R8-08 y R8-09)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QDialog, QLabel, QLineEdit

from src.core.catalogos import catalogos_por_defecto_fabrica
from src.core.theme_manager import TEMAS, ThemeManager, eliminar_tema_usuario, instalar_tema_archivo
from src.database.connection import crear_nuevo_proyecto
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.widgets.catalogo_editor_widget import CatalogoEditorWidget, _VinculoItemDialog

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_ROSA_NOCHE = RAIZ_REPO / "tests" / "fixtures" / "temas" / "Tinta Rosa noche.json"
DIR_CAPTURAS_R8_C = RAIZ_REPO / "captures" / "r8" / "bloque_c"


def test_r8_08_preferencias_plantilla_de_proyecto(qtbot, tmp_path):
    prefs_sin = PreferencesDialog()
    qtbot.addWidget(prefs_sin)
    nombres_nav = [b.text().strip() for b in prefs_sin._botones_nav]
    assert nombres_nav == [
        "Apariencia",
        "Herramientas literarias",
        "Plantilla de proyecto",
        "Seguridad y respaldo",
        "Atajos de teclado",
    ]
    assert prefs_sin.btn_copiar_cat_proyecto.isHidden() is True
    prefs_sin.close()

    ruta = tmp_path / "proy_c.tinta"
    crear_nuevo_proyecto(ruta, "Novela C")
    prefs_con = PreferencesDialog(ruta_proyecto=str(ruta))
    qtbot.addWidget(prefs_con)
    assert prefs_con.btn_copiar_cat_proyecto.isHidden() is False
    prefs_con.close()


def test_r8_09_roles_inline_vinculos_por_par_y_buscador(qtbot):
    editor = CatalogoEditorWidget(
        catalogos=catalogos_por_defecto_fabrica(),
        conteo_uso_fn=lambda tipo, d: 3 if (tipo == "rol" and d.get("nombre") == "Protagonista") else 0,
    )
    qtbot.addWidget(editor)

    # 1. Roles: inline + conteo + asa de arrastre
    assert editor.tabs.tabText(0) == "Roles"
    assert editor.tabs.tabText(1) == "Vínculos"
    assert editor.tabs.tabText(2) == "Secciones"
    w_rol0 = editor.lista_roles.itemWidget(editor.lista_roles.item(0))
    assert any(lbl.text() == "3 personajes" for lbl in w_rol0.findChildren(QLabel))
    assert w_rol0.findChild(QLabel, "cat_drag_handle") is not None
    ed_rol0 = w_rol0.findChild(QLineEdit)
    assert ed_rol0 is not None
    ed_rol0.setText("Héroe")
    ed_rol0.editingFinished.emit()
    assert editor.obtener_catalogos()["rol"][0]["nombre"] == "Héroe"

    # 2. Vínculos: elegir par Personaje -> Lugar muestra solo sus tipos y Añadir crea en ese par
    editor.tabs.setCurrentIndex(1)
    assert editor.seleccionar_par_vinculo("Personaje", "Lugar")
    nombres_pl = [
        editor.lista_vinculos.item(i).data(256)[1]["nombre"]  # Qt.ItemDataRole.UserRole == 256
        for i in range(editor.lista_vinculos.count())
    ]
    assert "Vive en" in nombres_pl
    assert "Mentoría" not in nombres_pl

    def _mock_exec(dlg_self):
        dlg_self.input_nombre.setText("Refugio")
        return QDialog.DialogCode.Accepted

    with patch.object(_VinculoItemDialog, "exec", _mock_exec):
        editor.btn_add_vinculo.click()

    cats = editor.obtener_catalogos()
    refugio = [v for v in cats["vinculo"] if v["nombre"] == "Refugio"]
    assert len(refugio) == 1
    assert (refugio[0]["cat_origen"], refugio[0]["cat_destino"]) == ("Personaje", "Lugar")

    # 3. Buscador filtra entre todos los pares
    editor.input_buscar_vinculo.setText("Mentoría")
    QApplication.processEvents()
    assert editor.lista_vinculos.count() == 1
    assert editor.lista_vinculos.item(0).data(256)[1]["nombre"] == "Mentoría"
    editor.close()


def test_r8_capturas_bloque_c(qtbot, tmp_path):
    tm = ThemeManager.instancia()
    prev_tema = tm.tema_actual()
    tid_rn = None
    try:
        norm, errores, _ = instalar_tema_archivo(RUTA_ROSA_NOCHE)
        assert not errores and norm
        tid_rn = norm["id"]
        DIR_CAPTURAS_R8_C.mkdir(parents=True, exist_ok=True)
        for tid, nombre in (("pergamino", "plantilla_pergamino"), (tid_rn, "plantilla_rosa_noche")):
            tm.establecer_tema(tid)
            prefs = PreferencesDialog(tab_inicial=2)
            qtbot.addWidget(prefs)
            prefs.catalogo_pred_editor.tabs.setCurrentIndex(1)
            prefs.catalogo_pred_editor.seleccionar_par_vinculo("Personaje", "Lugar")
            prefs.resize(1120, 660)
            prefs.show()
            QApplication.processEvents()
            prefs.grab().save(str(DIR_CAPTURAS_R8_C / f"{nombre}.png"))
            prefs.close()
    finally:
        if tid_rn:
            eliminar_tema_usuario(tid_rn)
        tm.establecer_tema(prev_tema if prev_tema in TEMAS else "pergamino")
