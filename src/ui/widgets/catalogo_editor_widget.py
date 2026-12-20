"""Editor ordenado de catálogos (Roles, Vínculos, Secciones) para R7-07 y R8-09."""

from __future__ import annotations

import copy
import re
from typing import Callable

from PySide6.QtCore import QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QIcon, QPainter, QPen, QPixmap, QPolygonF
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
    QMenu,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.catalogos import COLORES_TEMA_ROL, normalizar_catalogos, resolver_color_rol
from src.core.narrative_graph import CATEGORIAS_NODO
from src.core.theme_manager import ThemeManager

PARES_VINCULO_CATALOGO: tuple[tuple[str, str, str], ...] = (
    ("Personaje", "Personaje", "Personaje ↔ Personaje"),
    ("Personaje", "Lugar", "Personaje → Lugar"),
    ("Personaje", "Facción", "Personaje → Facción"),
    ("Personaje", "Objeto", "Personaje → Objeto"),
    ("Lugar", "Lugar", "Lugar → Lugar"),
    ("Facción", "Facción", "Facción ↔ Facción"),
)


def _slug_clave(texto: str) -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", (texto or "").strip().lower())
    return s.strip("_") or "seccion"


def _icono_punto_color(color_hex: str, size: int = 12) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(color_hex)))
    p.drawEllipse(1, 1, size - 2, size - 2)
    p.end()
    return QIcon(pix)


def _etiqueta_numeracion(numeracion: str) -> str:
    if numeracion == "romana":
        return "I, II…"
    if numeracion == "arabiga":
        return "1, 2…"
    return "ninguna"


def _preview_seccion(d: dict) -> str:
    corta = str(d.get("etiqueta_corta") or d.get("nombre") or "Cap.").strip()
    num = str(d.get("numeracion") or "ninguna")
    if num == "romana":
        return f"{corta} I · Título"
    if num == "arabiga":
        return f"{corta} 1 · Título"
    return f"{corta} · Título"


class _LineaEstiloPreview(QWidget):
    """Dibuja una muestra de línea (continua, discontinua o punteada) con o sin flecha."""

    def __init__(self, estilo: str, dirigido: bool, color_hex: str, parent=None):
        super().__init__(parent)
        self._estilo = estilo or "continua"
        self._dirigido = bool(dirigido)
        self._color = QColor(color_hex)
        self.setFixedSize(46, 18)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen_style = Qt.PenStyle.SolidLine
        if self._estilo == "discontinua":
            pen_style = Qt.PenStyle.DashLine
        elif self._estilo == "punteada":
            pen_style = Qt.PenStyle.DotLine
        pen = QPen(self._color, 1.8, pen_style)
        p.setPen(pen)
        y = self.height() / 2.0
        x_ini = 2.0
        x_fin = self.width() - (8.0 if self._dirigido else 3.0)
        p.drawLine(QPointF(x_ini, y), QPointF(x_fin, y))
        if self._dirigido:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(self._color))
            punta = QPolygonF([
                QPointF(self.width() - 2.0, y),
                QPointF(self.width() - 9.0, y - 4.0),
                QPointF(self.width() - 9.0, y + 4.0),
            ])
            p.drawPolygon(punta)
        p.end()


class _VinculoItemDialog(QDialog):
    def __init__(
        self,
        item: dict | None = None,
        par_defecto: tuple[str, str] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Editar tipo de vínculo" if item else "Nuevo tipo de vínculo")
        self.setMinimumWidth(380)
        lay = QFormLayout(self)

        d = item or {}
        cat_o_def = par_defecto[0] if par_defecto else "Personaje"
        cat_d_def = par_defecto[1] if par_defecto else "Personaje"

        self.input_nombre = QLineEdit(str(d.get("nombre", "")))
        self.input_nombre.setPlaceholderText("Ej. Pacto, Rivalidad...")
        lay.addRow("Nombre:", self.input_nombre)

        cats = [c for c in CATEGORIAS_NODO if c != "Hito"]
        self.combo_origen = QComboBox()
        self.combo_origen.addItems(cats)
        self.combo_origen.setCurrentText(str(d.get("cat_origen", cat_o_def)))
        lay.addRow("Categoría origen:", self.combo_origen)

        self.combo_destino = QComboBox()
        self.combo_destino.addItems(cats)
        self.combo_destino.setCurrentText(str(d.get("cat_destino", cat_d_def)))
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

        self.input_desc = QLineEdit(str(d.get("descripcion", "")))
        self.input_desc.setPlaceholderText("Descripción breve opcional...")
        lay.addRow("Descripción:", self.input_desc)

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
        out = {
            "clave": f"{co}|{cd}|{nom}",
            "nombre": nom,
            "cat_origen": co,
            "cat_destino": cd,
            "dirigido": self.chk_dirigido.isChecked(),
            "estilo": self.combo_estilo.currentData(),
        }
        desc = self.input_desc.text().strip()
        if desc:
            out["descripcion"] = desc
        return out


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
    """Editor de Roles, Vínculos y Secciones con edición en fila y agrupación por par."""

    catalogos_cambiados = Signal()

    def __init__(
        self,
        catalogos: dict[str, list[dict]] | None = None,
        on_renombrar: Callable[[str, dict, dict], None] | None = None,
        on_antes_borrar: Callable[[str, dict, list[dict]], tuple[bool, str | None]] | None = None,
        conteo_uso_fn: Callable[[str, dict], int] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self._catalogos = normalizar_catalogos(catalogos)
        self._on_renombrar = on_renombrar
        self._on_antes_borrar = on_antes_borrar
        self._conteo_uso_fn = conteo_uso_fn
        self._tm = ThemeManager.instancia()
        self._par_seleccionado: tuple[str, str] = ("Personaje", "Personaje")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(8)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._crear_tab_roles(), "Roles")
        self.tabs.addTab(self._crear_tab_vinculos(), "Vínculos")
        self.tabs.addTab(self._crear_tab_secciones(), "Secciones")
        raiz.addWidget(self.tabs, 1)

        self._repoblar_todas()

    def _crear_asa_arrastre(self) -> QLabel:
        pal = self._tm.paleta_actual()
        asa = QLabel("⋮⋮")
        asa.setObjectName("cat_drag_handle")
        asa.setToolTip("Arrastra para reordenar")
        asa.setCursor(QCursor(Qt.CursorShape.SizeVerCursor))
        asa.setFixedWidth(16)
        asa.setAlignment(Qt.AlignmentFlag.AlignCenter)
        asa.setStyleSheet(f"color: {pal['dim']}; font-size: 13px; background: transparent;")
        return asa

    # ------------------------------------------------------------------
    # Pestaña 1: Roles (edición en línea)
    # ------------------------------------------------------------------
    def _crear_tab_roles(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        self.lista_roles = QListWidget()
        self.lista_roles.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.lista_roles.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.lista_roles.setSpacing(2)
        self.lista_roles.model().rowsMoved.connect(lambda *_a: self._sincronizar_orden_roles())
        v.addWidget(self.lista_roles, 1)

        fila_btn = QHBoxLayout()
        self.btn_add_rol = QPushButton("Añadir rol")
        self.btn_add_rol.clicked.connect(self._agregar_rol_inline)
        fila_btn.addWidget(self.btn_add_rol)
        fila_btn.addStretch(1)
        lbl_tip = QLabel("Arrastra desde ⋮⋮ para reordenar.")
        lbl_tip.setStyleSheet(f"font-size: 11px; color: {self._tm.paleta_actual()['dim']};")
        fila_btn.addWidget(lbl_tip)
        v.addLayout(fila_btn)
        return w

    def _repoblar_roles(self, enfocar_idx: int | None = None) -> None:
        pal = self._tm.paleta_actual()
        self.lista_roles.clear()
        for idx, d in enumerate(self._catalogos["rol"]):
            it = QListWidgetItem()
            it.setData(Qt.ItemDataRole.UserRole, copy.deepcopy(d))
            it.setSizeHint(QSize(0, 38))
            self.lista_roles.addItem(it)

            fila_w = QWidget()
            hl = QHBoxLayout(fila_w)
            hl.setContentsMargins(6, 4, 6, 4)
            hl.setSpacing(8)

            hl.addWidget(self._crear_asa_arrastre())

            col_hex = resolver_color_rol(d.get("color", "gold"), pal)
            btn_col = QPushButton()
            btn_col.setFixedSize(20, 20)
            btn_col.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_col.setToolTip("Cambiar color del rol")
            btn_col.setStyleSheet(
                f"QPushButton {{ background: {col_hex}; border: 1px solid {pal['line']}; border-radius: 10px; padding: 0; }}"
            )
            btn_col.clicked.connect(lambda _=False, i=idx, b=btn_col: self._abrir_menu_color_rol(i, b))
            hl.addWidget(btn_col)

            edit_nom = QLineEdit(str(d.get("nombre", "")))
            edit_nom.setPlaceholderText("Nombre del rol...")
            edit_nom.editingFinished.connect(lambda i=idx, ed=edit_nom: self._renombrar_rol_inline(i, ed.text()))
            hl.addWidget(edit_nom, 1)

            if self._conteo_uso_fn is not None:
                n_uso = int(self._conteo_uso_fn("rol", d) or 0)
                suf = "personaje" if n_uso == 1 else "personajes"
                lbl_uso = QLabel(f"{n_uso} {suf}")
                lbl_uso.setStyleSheet(f"color: {pal['dim']}; font-size: 11px;")
                hl.addWidget(lbl_uso)

            btn_del = QPushButton("✕")
            btn_del.setFixedSize(24, 24)
            btn_del.setToolTip("Borrar rol")
            btn_del.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_del.setStyleSheet(
                f"QPushButton {{ border: none; background: transparent; color: {pal['dim']}; font-size: 12px; }}"
                f"QPushButton:hover {{ color: {pal['red']}; }}"
            )
            btn_del.clicked.connect(lambda _=False, i=idx: self._borrar_rol(i))
            hl.addWidget(btn_del)

            self.lista_roles.setItemWidget(it, fila_w)
            if enfocar_idx is not None and idx == enfocar_idx:
                edit_nom.setFocus()
                edit_nom.selectAll()

    def _abrir_menu_color_rol(self, idx: int, boton: QPushButton) -> None:
        if idx < 0 or idx >= len(self._catalogos["rol"]):
            return
        pal = self._tm.paleta_actual()
        menu = QMenu(self)
        for etiq, clave in COLORES_TEMA_ROL:
            hex_c = resolver_color_rol(clave, pal)
            act = menu.addAction(_icono_punto_color(hex_c, 12), etiq)
            act.triggered.connect(lambda _=False, i=idx, c=clave: self._cambiar_color_rol(i, c))
        menu.addSeparator()
        act_custom = menu.addAction("Personalizado (#hex)…")
        act_custom.triggered.connect(lambda _=False, i=idx: self._elegir_color_rol_custom(i))
        menu.exec(boton.mapToGlobal(boton.rect().bottomLeft()))

    def _cambiar_color_rol(self, idx: int, nuevo_color: str) -> None:
        if idx < 0 or idx >= len(self._catalogos["rol"]):
            return
        viejo = copy.deepcopy(self._catalogos["rol"][idx])
        self._catalogos["rol"][idx]["color"] = nuevo_color
        nuevo = copy.deepcopy(self._catalogos["rol"][idx])
        self._repoblar_roles()
        if self._on_renombrar is not None:
            self._on_renombrar("rol", viejo, nuevo)
        self.catalogos_cambiados.emit()

    def _elegir_color_rol_custom(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._catalogos["rol"]):
            return
        pal = self._tm.paleta_actual()
        actual = resolver_color_rol(self._catalogos["rol"][idx].get("color", "gold"), pal)
        c = QColorDialog.getColor(QColor(actual), self, "Elegir color del rol")
        if c.isValid():
            self._cambiar_color_rol(idx, c.name().upper())

    def _renombrar_rol_inline(self, idx: int, texto: str) -> None:
        if idx < 0 or idx >= len(self._catalogos["rol"]):
            return
        nom = texto.strip()
        if not nom:
            self._repoblar_roles()
            return
        viejo = copy.deepcopy(self._catalogos["rol"][idx])
        if nom == viejo.get("nombre"):
            return
        self._catalogos["rol"][idx]["nombre"] = nom
        self._catalogos["rol"][idx]["clave"] = nom
        nuevo = copy.deepcopy(self._catalogos["rol"][idx])
        it = self.lista_roles.item(idx)
        if it is not None:
            it.setData(Qt.ItemDataRole.UserRole, copy.deepcopy(nuevo))
        if self._on_renombrar is not None:
            self._on_renombrar("rol", viejo, nuevo)
        self.catalogos_cambiados.emit()

    def _agregar_rol_inline(self) -> None:
        existentes = {str(r.get("nombre", "")).strip().lower() for r in self._catalogos["rol"]}
        base = "Nuevo rol"
        nombre = base
        k = 2
        while nombre.lower() in existentes:
            nombre = f"{base} {k}"
            k += 1
        self._catalogos["rol"].append({"clave": nombre, "nombre": nombre, "color": "gold"})
        nuevo_idx = len(self._catalogos["rol"]) - 1
        self._repoblar_roles(enfocar_idx=nuevo_idx)
        self.catalogos_cambiados.emit()

    def _borrar_rol(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._catalogos["rol"]):
            return
        if len(self._catalogos["rol"]) <= 1:
            QMessageBox.information(self, "Catálogo", "Debe quedar al menos un rol en el catálogo.")
            return
        objetivo = copy.deepcopy(self._catalogos["rol"][idx])
        candidatos = [copy.deepcopy(x) for i, x in enumerate(self._catalogos["rol"]) if i != idx]
        if self._on_antes_borrar is not None:
            ok, _reemplazo = self._on_antes_borrar("rol", objetivo, candidatos)
            if not ok:
                return
        self._catalogos["rol"].pop(idx)
        self._repoblar_roles()
        self.catalogos_cambiados.emit()

    def _sincronizar_orden_roles(self) -> None:
        nuevos = []
        for i in range(self.lista_roles.count()):
            d = self.lista_roles.item(i).data(Qt.ItemDataRole.UserRole)
            if isinstance(d, dict):
                nuevos.append(copy.deepcopy(d))
        self._catalogos["rol"] = nuevos
        self.catalogos_cambiados.emit()
        QTimer.singleShot(0, self._repoblar_roles)

    # ------------------------------------------------------------------
    # Pestaña 2: Vínculos (agrupados por par + buscador + muestra de línea)
    # ------------------------------------------------------------------
    def _crear_tab_vinculos(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        self.input_buscar_vinculo = QLineEdit()
        self.input_buscar_vinculo.setPlaceholderText("Buscar vínculo en todos los pares…")
        self.input_buscar_vinculo.setClearButtonEnabled(True)
        self.input_buscar_vinculo.textChanged.connect(lambda _: self._repoblar_vinculos_lista())
        v.addWidget(self.input_buscar_vinculo)

        split_lay = QHBoxLayout()
        split_lay.setSpacing(10)

        self.lista_pares = QListWidget()
        self.lista_pares.setFixedWidth(235)
        self.lista_pares.currentRowChanged.connect(self._al_cambiar_par_lista)
        split_lay.addWidget(self.lista_pares)

        der = QVBoxLayout()
        der.setSpacing(6)
        self.lista_vinculos = QListWidget()
        self.lista_vinculos.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.lista_vinculos.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.lista_vinculos.setSpacing(2)
        self.lista_vinculos.model().rowsMoved.connect(lambda *_a: self._sincronizar_orden_vinculos())
        self.lista_vinculos.itemDoubleClicked.connect(lambda _it: self._editar_vinculo_actual())
        der.addWidget(self.lista_vinculos, 1)

        fila_btn = QHBoxLayout()
        self.btn_add_vinculo = QPushButton("Añadir…")
        self.btn_add_vinculo.clicked.connect(self._agregar_vinculo)
        self.btn_edit_vinculo = QPushButton("Editar…")
        self.btn_edit_vinculo.clicked.connect(self._editar_vinculo_actual)
        self.btn_del_vinculo = QPushButton("Borrar")
        self.btn_del_vinculo.clicked.connect(self._borrar_vinculo_actual)
        fila_btn.addWidget(self.btn_add_vinculo)
        fila_btn.addWidget(self.btn_edit_vinculo)
        fila_btn.addWidget(self.btn_del_vinculo)
        fila_btn.addStretch(1)
        der.addLayout(fila_btn)

        split_lay.addLayout(der, 1)
        v.addLayout(split_lay, 1)
        return w

    def _pares_con_conteo(self) -> list[tuple[str, str, str, int]]:
        conteos: dict[tuple[str, str], int] = {}
        for v in self._catalogos["vinculo"]:
            par = (str(v.get("cat_origen", "Personaje")), str(v.get("cat_destino", "Personaje")))
            conteos[par] = conteos.get(par, 0) + 1
        out: list[tuple[str, str, str, int]] = []
        vistos: set[tuple[str, str]] = set()
        for co, cd, etiq in PARES_VINCULO_CATALOGO:
            out.append((co, cd, etiq, conteos.get((co, cd), 0)))
            vistos.add((co, cd))
        for par, cnt in conteos.items():
            if par not in vistos:
                sep = "↔" if par[0] == par[1] else "→"
                out.append((par[0], par[1], f"{par[0]} {sep} {par[1]}", cnt))
        return out

    def _repoblar_pares(self) -> None:
        self.lista_pares.blockSignals(True)
        self.lista_pares.clear()
        fila_sel = 0
        for idx, (co, cd, etiq, cnt) in enumerate(self._pares_con_conteo()):
            it = QListWidgetItem(f"{etiq} ({cnt})")
            it.setData(Qt.ItemDataRole.UserRole, (co, cd))
            self.lista_pares.addItem(it)
            if (co, cd) == self._par_seleccionado:
                fila_sel = idx
        if self.lista_pares.count() > 0:
            self.lista_pares.setCurrentRow(fila_sel)
            par_actual = self.lista_pares.item(fila_sel).data(Qt.ItemDataRole.UserRole)
            if isinstance(par_actual, tuple):
                self._par_seleccionado = par_actual
        self.lista_pares.blockSignals(False)

    def _al_cambiar_par_lista(self, row: int) -> None:
        if row < 0 or row >= self.lista_pares.count():
            return
        par = self.lista_pares.item(row).data(Qt.ItemDataRole.UserRole)
        if isinstance(par, tuple):
            self._par_seleccionado = par
            self._repoblar_vinculos_lista()

    def seleccionar_par_vinculo(self, cat_origen: str, cat_destino: str) -> bool:
        for i in range(self.lista_pares.count()):
            par = self.lista_pares.item(i).data(Qt.ItemDataRole.UserRole)
            if par == (cat_origen, cat_destino):
                self.lista_pares.setCurrentRow(i)
                return True
        return False

    def _repoblar_vinculos_lista(self) -> None:
        pal = self._tm.paleta_actual()
        filtro = self.input_buscar_vinculo.text().strip().lower()
        co_sel, cd_sel = self._par_seleccionado
        self.lista_vinculos.clear()
        self.lista_vinculos.setDragEnabled(not bool(filtro))

        for idx_global, d in enumerate(self._catalogos["vinculo"]):
            co = str(d.get("cat_origen", "Personaje"))
            cd = str(d.get("cat_destino", "Personaje"))
            nom = str(d.get("nombre", ""))
            desc = str(d.get("descripcion", "") or "")
            if filtro:
                if filtro not in nom.lower() and filtro not in desc.lower():
                    continue
            elif (co, cd) != (co_sel, cd_sel):
                continue

            it = QListWidgetItem()
            it.setData(Qt.ItemDataRole.UserRole, (idx_global, copy.deepcopy(d)))
            it.setSizeHint(QSize(0, 38))
            self.lista_vinculos.addItem(it)

            fila_w = QWidget()
            hl = QHBoxLayout(fila_w)
            hl.setContentsMargins(6, 4, 6, 4)
            hl.setSpacing(8)

            if not filtro:
                hl.addWidget(self._crear_asa_arrastre())

            prev = _LineaEstiloPreview(
                str(d.get("estilo", "continua")),
                bool(d.get("dirigido", True)),
                pal["gold"],
            )
            hl.addWidget(prev)

            lbl_nom = QLabel(nom)
            lbl_nom.setStyleSheet(f"color: {pal['text']}; font-weight: 500;")
            hl.addWidget(lbl_nom, 1)

            if filtro:
                sep = "↔" if co == cd else "→"
                lbl_par = QLabel(f"{co} {sep} {cd}")
                lbl_par.setStyleSheet(f"color: {pal['dim']}; font-size: 11px;")
                hl.addWidget(lbl_par)

            lbl_fl = QLabel("Con flecha" if d.get("dirigido", True) else "Sin flecha")
            lbl_fl.setStyleSheet(f"color: {pal['dim']}; font-size: 11px;")
            hl.addWidget(lbl_fl)

            self.lista_vinculos.setItemWidget(it, fila_w)

    def _agregar_vinculo(self) -> None:
        dlg = _VinculoItemDialog(item=None, par_defecto=self._par_seleccionado, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        nuevo = dlg.datos()
        self._catalogos["vinculo"].append(nuevo)
        self._par_seleccionado = (nuevo["cat_origen"], nuevo["cat_destino"])
        self._repoblar_pares()
        self._repoblar_vinculos_lista()
        self.catalogos_cambiados.emit()

    def _editar_vinculo_actual(self) -> None:
        row = self.lista_vinculos.currentRow()
        if row < 0:
            return
        payload = self.lista_vinculos.item(row).data(Qt.ItemDataRole.UserRole)
        if not payload:
            return
        idx_global, viejo = payload
        dlg = _VinculoItemDialog(item=viejo, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        nuevo = dlg.datos()
        self._catalogos["vinculo"][idx_global] = nuevo
        self._par_seleccionado = (nuevo["cat_origen"], nuevo["cat_destino"])
        self._repoblar_pares()
        self._repoblar_vinculos_lista()
        if self._on_renombrar is not None:
            self._on_renombrar("vinculo", viejo, nuevo)
        self.catalogos_cambiados.emit()

    def _borrar_vinculo_actual(self) -> None:
        row = self.lista_vinculos.currentRow()
        if row < 0:
            return
        if len(self._catalogos["vinculo"]) <= 1:
            QMessageBox.information(self, "Catálogo", "Debe quedar al menos un tipo de vínculo.")
            return
        payload = self.lista_vinculos.item(row).data(Qt.ItemDataRole.UserRole)
        if not payload:
            return
        idx_global, objetivo = payload
        candidatos = [copy.deepcopy(x) for i, x in enumerate(self._catalogos["vinculo"]) if i != idx_global]
        if self._on_antes_borrar is not None:
            ok, _reemplazo = self._on_antes_borrar("vinculo", objetivo, candidatos)
            if not ok:
                return
        self._catalogos["vinculo"].pop(idx_global)
        self._repoblar_pares()
        self._repoblar_vinculos_lista()
        self.catalogos_cambiados.emit()

    def _sincronizar_orden_vinculos(self) -> None:
        if self.input_buscar_vinculo.text().strip():
            return
        reordenados_par: list[dict] = []
        for i in range(self.lista_vinculos.count()):
            payload = self.lista_vinculos.item(i).data(Qt.ItemDataRole.UserRole)
            if payload:
                reordenados_par.append(copy.deepcopy(payload[1]))
        co_sel, cd_sel = self._par_seleccionado
        nuevos: list[dict] = []
        insertado = False
        for d in self._catalogos["vinculo"]:
            par = (str(d.get("cat_origen", "Personaje")), str(d.get("cat_destino", "Personaje")))
            if par == (co_sel, cd_sel):
                if not insertado:
                    nuevos.extend(reordenados_par)
                    insertado = True
            else:
                nuevos.append(d)
        if not insertado:
            nuevos.extend(reordenados_par)
        self._catalogos["vinculo"] = nuevos
        self.catalogos_cambiados.emit()
        QTimer.singleShot(0, self._repoblar_vinculos_lista)

    # ------------------------------------------------------------------
    # Pestaña 3: Secciones (con vista previa y asa de arrastre)
    # ------------------------------------------------------------------
    def _crear_tab_secciones(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        self.lista_secciones = QListWidget()
        self.lista_secciones.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.lista_secciones.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.lista_secciones.setSpacing(2)
        self.lista_secciones.model().rowsMoved.connect(lambda *_a: self._sincronizar_orden_secciones())
        self.lista_secciones.itemDoubleClicked.connect(lambda _it: self._editar_seccion_actual())
        v.addWidget(self.lista_secciones, 1)

        fila_btn = QHBoxLayout()
        btn_add = QPushButton("Añadir…")
        btn_add.clicked.connect(self._agregar_seccion)
        btn_edit = QPushButton("Editar…")
        btn_edit.clicked.connect(self._editar_seccion_actual)
        btn_del = QPushButton("Borrar")
        btn_del.clicked.connect(self._borrar_seccion_actual)
        fila_btn.addWidget(btn_add)
        fila_btn.addWidget(btn_edit)
        fila_btn.addWidget(btn_del)
        fila_btn.addStretch(1)
        lbl_tip = QLabel("Arrastra desde ⋮⋮ para reordenar.")
        lbl_tip.setStyleSheet(f"font-size: 11px; color: {self._tm.paleta_actual()['dim']};")
        fila_btn.addWidget(lbl_tip)
        v.addLayout(fila_btn)
        return w

    def _repoblar_secciones(self) -> None:
        pal = self._tm.paleta_actual()
        self.lista_secciones.clear()
        for d in self._catalogos["seccion"]:
            it = QListWidgetItem()
            it.setData(Qt.ItemDataRole.UserRole, copy.deepcopy(d))
            it.setSizeHint(QSize(0, 38))
            self.lista_secciones.addItem(it)

            fila_w = QWidget()
            hl = QHBoxLayout(fila_w)
            hl.setContentsMargins(6, 4, 6, 4)
            hl.setSpacing(10)

            hl.addWidget(self._crear_asa_arrastre())

            lbl_nom = QLabel(str(d.get("nombre", "")))
            lbl_nom.setStyleSheet(f"color: {pal['text']}; font-weight: 600;")
            hl.addWidget(lbl_nom)

            corta = str(d.get("etiqueta_corta", ""))
            num_txt = _etiqueta_numeracion(str(d.get("numeracion", "ninguna")))
            lbl_meta = QLabel(f"«{corta}» · {num_txt}")
            lbl_meta.setStyleSheet(f"color: {pal['dim']}; font-size: 11px;")
            hl.addWidget(lbl_meta, 1)

            lbl_prev = QLabel(_preview_seccion(d))
            lbl_prev.setStyleSheet(
                f"color: {pal['muted']}; font-size: 11px; background: {pal['hover']}; "
                f"border-radius: 5px; padding: 2px 8px;"
            )
            hl.addWidget(lbl_prev)

            self.lista_secciones.setItemWidget(it, fila_w)

    def _agregar_seccion(self) -> None:
        dlg = _SeccionItemDialog(None, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self._catalogos["seccion"].append(dlg.datos())
        self._repoblar_secciones()
        self.catalogos_cambiados.emit()

    def _editar_seccion_actual(self) -> None:
        row = self.lista_secciones.currentRow()
        if row < 0 or row >= len(self._catalogos["seccion"]):
            return
        viejo = copy.deepcopy(self._catalogos["seccion"][row])
        dlg = _SeccionItemDialog(viejo, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        nuevo = dlg.datos()
        if viejo.get("clave"):
            nuevo["clave"] = viejo["clave"]
        self._catalogos["seccion"][row] = nuevo
        self._repoblar_secciones()
        self.lista_secciones.setCurrentRow(row)
        if self._on_renombrar is not None:
            self._on_renombrar("seccion", viejo, nuevo)
        self.catalogos_cambiados.emit()

    def _borrar_seccion_actual(self) -> None:
        row = self.lista_secciones.currentRow()
        if row < 0 or row >= len(self._catalogos["seccion"]):
            return
        if len(self._catalogos["seccion"]) <= 1:
            QMessageBox.information(self, "Catálogo", "Debe quedar al menos un tipo de sección.")
            return
        objetivo = copy.deepcopy(self._catalogos["seccion"][row])
        candidatos = [copy.deepcopy(x) for i, x in enumerate(self._catalogos["seccion"]) if i != row]
        if self._on_antes_borrar is not None:
            ok, _reemplazo = self._on_antes_borrar("seccion", objetivo, candidatos)
            if not ok:
                return
        self._catalogos["seccion"].pop(row)
        self._repoblar_secciones()
        self.catalogos_cambiados.emit()

    def _sincronizar_orden_secciones(self) -> None:
        nuevos = []
        for i in range(self.lista_secciones.count()):
            d = self.lista_secciones.item(i).data(Qt.ItemDataRole.UserRole)
            if isinstance(d, dict):
                nuevos.append(copy.deepcopy(d))
        self._catalogos["seccion"] = nuevos
        self.catalogos_cambiados.emit()
        QTimer.singleShot(0, self._repoblar_secciones)

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------
    def _repoblar_todas(self) -> None:
        self._repoblar_roles()
        self._repoblar_pares()
        self._repoblar_vinculos_lista()
        self._repoblar_secciones()

    def establecer_catalogos(self, catalogos: dict[str, list[dict]]) -> None:
        self._catalogos = normalizar_catalogos(catalogos)
        self._repoblar_todas()

    def obtener_catalogos(self) -> dict[str, list[dict]]:
        return copy.deepcopy(self._catalogos)
