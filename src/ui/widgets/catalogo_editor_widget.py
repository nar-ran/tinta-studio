"""Editor reutilizable de catálogos (Roles, Tipos de vínculo, Tipos de sección) para R7-07."""

from __future__ import annotations

import copy
import re
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.catalogos import COLORES_TEMA_ROL, normalizar_catalogos
from src.core.narrative_graph import CATEGORIAS_NODO


def _slug_clave(texto: str) -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", (texto or "").strip().lower())
    return s.strip("_") or "seccion"


class _RolItemDialog(QDialog):
    def __init__(self, item: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar rol" if item else "Nuevo rol")
        self.setMinimumWidth(340)
        lay = QFormLayout(self)

        self.input_nombre = QLineEdit(str((item or {}).get("nombre", "")))
        self.input_nombre.setPlaceholderText("Ej. Mentor, Testigo...")
        lay.addRow("Nombre:", self.input_nombre)

        fila_col = QHBoxLayout()
        self.combo_color = QComboBox()
        for etiq, clave in COLORES_TEMA_ROL:
            self.combo_color.addItem(etiq, clave)
        self.combo_color.addItem("Personalizado (#hex)...", "custom")

        self._hex_custom = "#3B82F6"
        col_actual = str((item or {}).get("color", "gold"))
        if col_actual.startswith("#"):
            self._hex_custom = col_actual
            self.combo_color.setCurrentIndex(self.combo_color.count() - 1)
        else:
            idx = self.combo_color.findData(col_actual)
            self.combo_color.setCurrentIndex(max(0, idx))

        self.btn_color_libre = QPushButton(self._hex_custom)
        self.btn_color_libre.setVisible(self.combo_color.currentData() == "custom")
        self.btn_color_libre.clicked.connect(self._elegir_color_libre)
        self.combo_color.currentIndexChanged.connect(
            lambda _: self.btn_color_libre.setVisible(self.combo_color.currentData() == "custom")
        )
        fila_col.addWidget(self.combo_color, 1)
        fila_col.addWidget(self.btn_color_libre)
        lay.addRow("Color:", fila_col)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._validar)
        btns.rejected.connect(self.reject)
        lay.addRow(btns)

    def _elegir_color_libre(self):
        c = QColorDialog.getColor(QColor(self._hex_custom), self, "Elegir color del rol")
        if c.isValid():
            self._hex_custom = c.name().upper()
            self.btn_color_libre.setText(self._hex_custom)

    def _validar(self):
        if not self.input_nombre.text().strip():
            QMessageBox.warning(self, "Rol", "Escribe un nombre para el rol.")
            return
        self.accept()

    def datos(self) -> dict:
        nom = self.input_nombre.text().strip()
        col = self.combo_color.currentData()
        if col == "custom":
            col = self._hex_custom
        return {"clave": nom, "nombre": nom, "color": col}


class _VinculoItemDialog(QDialog):
    def __init__(self, item: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar tipo de vínculo" if item else "Nuevo tipo de vínculo")
        self.setMinimumWidth(360)
        lay = QFormLayout(self)

        d = item or {}
        self.input_nombre = QLineEdit(str(d.get("nombre", "")))
        self.input_nombre.setPlaceholderText("Ej. Pacto, Rivalidad...")
        lay.addRow("Nombre:", self.input_nombre)

        cats = [c for c in CATEGORIAS_NODO if c != "Hito"]
        self.combo_origen = QComboBox()
        self.combo_origen.addItems(cats)
        self.combo_origen.setCurrentText(str(d.get("cat_origen", "Personaje")))
        lay.addRow("Categoría origen:", self.combo_origen)

        self.combo_destino = QComboBox()
        self.combo_destino.addItems(cats)
        self.combo_destino.setCurrentText(str(d.get("cat_destino", "Personaje")))
        lay.addRow("Categoría destino:", self.combo_destino)

        self.chk_dirigido = QCheckBox("Relación dirigida (con flecha)")
        self.chk_dirigido.setChecked(bool(d.get("dirigido", True)))
        lay.addRow("", self.chk_dirigido)

        self.combo_estilo = QComboBox()
        self.combo_estilo.addItem("Continua", "continua")
        self.combo_estilo.addItem("Discontinua", "discontinua")
        self.combo_estilo.addItem("Punteada", "punteada")
        idx_est = self.combo_estilo.findData(str(d.get("estilo", "continua")))
        self.combo_estilo.setCurrentIndex(max(0, idx_est))
        lay.addRow("Estilo de línea:", self.combo_estilo)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._validar)
        btns.rejected.connect(self.reject)
        lay.addRow(btns)

    def _validar(self):
        if not self.input_nombre.text().strip():
            QMessageBox.warning(self, "Vínculo", "Escribe un nombre para el tipo de vínculo.")
            return
        self.accept()

    def datos(self) -> dict:
        nom = self.input_nombre.text().strip()
        co = self.combo_origen.currentText()
        cd = self.combo_destino.currentText()
        return {
            "clave": f"{co}|{cd}|{nom}",
            "nombre": nom,
            "cat_origen": co,
            "cat_destino": cd,
            "dirigido": self.chk_dirigido.isChecked(),
            "estilo": self.combo_estilo.currentData(),
        }


class _SeccionItemDialog(QDialog):
    def __init__(self, item: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar tipo de sección" if item else "Nuevo tipo de sección")
        self.setMinimumWidth(380)
        lay = QFormLayout(self)

        d = item or {}
        self._clave_orig = str(d.get("clave", "")).strip()
        self.input_nombre = QLineEdit(str(d.get("nombre", "")))
        self.input_nombre.setPlaceholderText("Ej. Interludio, Carta, Flashback...")
        lay.addRow("Nombre:", self.input_nombre)

        self.input_corta = QLineEdit(str(d.get("etiqueta_corta", "")))
        self.input_corta.setPlaceholderText("Ej. Int., Cap., Parte...")
        lay.addRow("Etiqueta corta (lista):", self.input_corta)

        self.combo_num = QComboBox()
        self.combo_num.addItem("Romana (I, II, III...)", "romana")
        self.combo_num.addItem("Arábiga (1, 2, 3...)", "arabiga")
        self.combo_num.addItem("Sin numeración", "ninguna")
        idx_n = self.combo_num.findData(str(d.get("numeracion", "romana")))
        self.combo_num.setCurrentIndex(max(0, idx_n))
        lay.addRow("Numeración:", self.combo_num)

        self.input_export = QLineEdit(str(d.get("titulo_export", "")))
        self.input_export.setPlaceholderText("Ej. INTERLUDIO o {titulo}")
        lay.addRow("Título al exportar:", self.input_export)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._validar)
        btns.rejected.connect(self.reject)
        lay.addRow(btns)

    def _validar(self):
        if not self.input_nombre.text().strip():
            QMessageBox.warning(self, "Sección", "Escribe un nombre para el tipo de sección.")
            return
        self.accept()

    def datos(self) -> dict:
        nom = self.input_nombre.text().strip()
        corta = self.input_corta.text().strip() or nom[:4] + "."
        clave = self._clave_orig or _slug_clave(nom)
        tit_exp = self.input_export.text().strip() or nom.upper()
        return {
            "clave": clave,
            "nombre": nom,
            "etiqueta_corta": corta,
            "numeracion": self.combo_num.currentData(),
            "titulo_export": tit_exp,
        }


class CatalogoEditorWidget(QWidget):
    """Editor de Roles, Tipos de vínculo y Tipos de sección con reordenamiento."""

    catalogos_cambiados = Signal()

    def __init__(
        self,
        catalogos: dict[str, list[dict]] | None = None,
        on_renombrar: Callable[[str, dict, dict], None] | None = None,
        on_antes_borrar: Callable[[str, dict, list[dict]], tuple[bool, str | None]] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self._catalogos = normalizar_catalogos(catalogos)
        self._on_renombrar = on_renombrar
        self._on_antes_borrar = on_antes_borrar
        self._listas: dict[str, QListWidget] = {}

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(8)

        self.tabs = QTabWidget()
        for tipo, titulo in (("rol", "Roles"), ("vinculo", "Tipos de vínculo"), ("seccion", "Tipos de sección")):
            pag = QWidget()
            v = QVBoxLayout(pag)
            v.setContentsMargins(8, 8, 8, 8)
            v.setSpacing(8)

            lista = QListWidget()
            lista.setDragDropMode(QListWidget.DragDropMode.InternalMove)
            lista.setDefaultDropAction(Qt.DropAction.MoveAction)
            lista.model().rowsMoved.connect(lambda *_a, t=tipo: self._sincronizar_orden(t))
            lista.itemDoubleClicked.connect(lambda _it, t=tipo: self._editar_actual(t))
            v.addWidget(lista, 1)

            fila_btn = QHBoxLayout()
            btn_add = QPushButton("Añadir…")
            btn_add.clicked.connect(lambda _=False, t=tipo: self._agregar(t))
            btn_edit = QPushButton("Renombrar / Editar…")
            btn_edit.clicked.connect(lambda _=False, t=tipo: self._editar_actual(t))
            btn_del = QPushButton("Borrar")
            btn_del.clicked.connect(lambda _=False, t=tipo: self._borrar_actual(t))
            fila_btn.addWidget(btn_add)
            fila_btn.addWidget(btn_edit)
            fila_btn.addWidget(btn_del)
            fila_btn.addStretch(1)
            v.addLayout(fila_btn)

            lbl_tip = QLabel("Arrastra los elementos para reordenarlos.")
            lbl_tip.setStyleSheet("font-size: 11px; opacity: 0.75;")
            v.addWidget(lbl_tip)

            self._listas[tipo] = lista
            self.tabs.addTab(pag, titulo)

        raiz.addWidget(self.tabs, 1)
        self._repoblar_todas()

    def _formato_item(self, tipo: str, d: dict) -> str:
        if tipo == "rol":
            return f"{d.get('nombre', '')}  [{d.get('color', 'gold')}]"
        if tipo == "vinculo":
            flecha = "→" if d.get("dirigido", True) else "—"
            return f"{d.get('nombre', '')}  ({d.get('cat_origen', 'Personaje')} {flecha} {d.get('cat_destino', 'Personaje')} · {d.get('estilo', 'continua')})"
        num = d.get("numeracion", "romana")
        return f"{d.get('nombre', '')}  (lista: «{d.get('etiqueta_corta', '')}» · {num})"

    def _repoblar(self, tipo: str) -> None:
        lista = self._listas[tipo]
        lista.clear()
        for d in self._catalogos[tipo]:
            it = QListWidgetItem(self._formato_item(tipo, d))
            it.setData(Qt.ItemDataRole.UserRole, copy.deepcopy(d))
            lista.addItem(it)

    def _repoblar_todas(self) -> None:
        for tipo in ("rol", "vinculo", "seccion"):
            self._repoblar(tipo)

    def _sincronizar_orden(self, tipo: str) -> None:
        lista = self._listas[tipo]
        nuevos = []
        for i in range(lista.count()):
            d = lista.item(i).data(Qt.ItemDataRole.UserRole)
            if isinstance(d, dict):
                nuevos.append(copy.deepcopy(d))
        self._catalogos[tipo] = nuevos
        self.catalogos_cambiados.emit()

    def _abrir_dialogo(self, tipo: str, item: dict | None = None) -> dict | None:
        if tipo == "rol":
            dlg = _RolItemDialog(item, self)
        elif tipo == "vinculo":
            dlg = _VinculoItemDialog(item, self)
        else:
            dlg = _SeccionItemDialog(item, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.datos()
        return None

    def _agregar(self, tipo: str) -> None:
        nuevo = self._abrir_dialogo(tipo, None)
        if not nuevo:
            return
        self._catalogos[tipo].append(nuevo)
        self._repoblar(tipo)
        self.catalogos_cambiados.emit()

    def _editar_actual(self, tipo: str) -> None:
        lista = self._listas[tipo]
        row = lista.currentRow()
        if row < 0 or row >= len(self._catalogos[tipo]):
            return
        viejo = copy.deepcopy(self._catalogos[tipo][row])
        nuevo = self._abrir_dialogo(tipo, viejo)
        if not nuevo:
            return
        if tipo == "seccion" and viejo.get("clave"):
            nuevo["clave"] = viejo["clave"]
        self._catalogos[tipo][row] = nuevo
        self._repoblar(tipo)
        lista.setCurrentRow(row)
        if self._on_renombrar is not None:
            self._on_renombrar(tipo, viejo, nuevo)
        self.catalogos_cambiados.emit()

    def _borrar_actual(self, tipo: str) -> None:
        lista = self._listas[tipo]
        row = lista.currentRow()
        if row < 0 or row >= len(self._catalogos[tipo]):
            return
        if len(self._catalogos[tipo]) <= 1:
            QMessageBox.information(self, "Catálogo", "Debe quedar al menos un elemento en el catálogo.")
            return
        objetivo = copy.deepcopy(self._catalogos[tipo][row])
        candidatos = [copy.deepcopy(x) for i, x in enumerate(self._catalogos[tipo]) if i != row]
        if self._on_antes_borrar is not None:
            ok, _reemplazo = self._on_antes_borrar(tipo, objetivo, candidatos)
            if not ok:
                return
        self._catalogos[tipo].pop(row)
        self._repoblar(tipo)
        self.catalogos_cambiados.emit()

    def establecer_catalogos(self, catalogos: dict[str, list[dict]]) -> None:
        self._catalogos = normalizar_catalogos(catalogos)
        self._repoblar_todas()

    def obtener_catalogos(self) -> dict[str, list[dict]]:
        return copy.deepcopy(self._catalogos)
