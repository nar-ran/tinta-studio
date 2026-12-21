import math
import uuid
from typing import Dict, List, Optional
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGraphicsView, QGraphicsScene, QGraphicsItem, QSlider,
    QScrollArea, QWidget, QDialog, QFormLayout, QLineEdit,
    QComboBox, QTextEdit, QMessageBox, QSplitter,
    QStackedWidget, QCheckBox, QButtonGroup, QSizePolicy, QStyle, QStyleOptionSlider,
    QToolTip, QToolButton, QMenu
)
from PySide6.QtCore import Signal, Qt, QRectF, QPointF, QSize, QEvent, QTimer
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QFontMetrics,
    QCursor, QPolygonF, QPainterPath, QIcon, QPixmap
)

from src.core.catalogos import (
    buscar_rol_en_catalogo,
    buscar_vinculo_en_catalogo,
    catalogos_por_defecto_fabrica,
    resolver_color_rol,
)
from src.core.config import obtener_settings
from src.core.icon_manager import obtener_icono
from src.core.menciones_service import alias_por_defecto, resumir_apariciones_personaje
from src.core.narrative_graph import (
    CATEGORIAS_NODO,
    ESTADOS_POR_CATEGORIA,
    NarrativeGraph,
    ROLES_COLOR,
    tipos_relacion_para,
)
from src.core.texto import etiqueta_capitulo_en_lista, _normalizar_comparacion
from src.core.theme_manager import ThemeManager, _rgba, obtener_paleta, obtener_estilo_dialogos
from src.ui.widgets.combo_capitulo import ComboCapitulo
from src.ui.widgets.flow_layout import FlowLayout
from src.ui.widgets.overflow_bar import BarraConOverflow
from src.ui.widgets.timeline_view import TimelineView


def _poblar_combo_capitulos(
    combo: QComboBox,
    capitulos_info: Optional[List[dict]],
    max_cap: int,
    valor_actual: int = 1,
    catalogos_seccion: Optional[List[dict]] = None,
) -> None:
    caps = capitulos_info or []
    total = max(len(caps), max_cap, 1)
    for pos in range(1, total + 1):
        idx = pos - 1
        if idx < len(caps):
            etiq = etiqueta_capitulo_en_lista(caps, idx, catalogos_seccion)
            tit = (caps[idx].get("titulo") or "").strip()
            texto = (
                f"{etiq} · {tit}"
                if tit and _normalizar_comparacion(tit) != _normalizar_comparacion(etiq)
                else etiq
            )
        else:
            texto = etiqueta_capitulo_en_lista([{"tipo_seccion": "capitulo"}] * pos, pos - 1, catalogos_seccion)
        combo.addItem(texto, pos)
    idx_sel = combo.findData(max(1, int(valor_actual)))
    if idx_sel >= 0:
        combo.setCurrentIndex(idx_sel)
    le = combo.lineEdit()
    if le is not None:
        le.setCursorPosition(0)


PARES_VINCULO: tuple[tuple[str, str, str], ...] = (
    ("Personaje", "Personaje", "Personaje ↔ Personaje"),
    ("Personaje", "Lugar", "Personaje → Lugar"),
    ("Personaje", "Facción", "Personaje → Facción"),
    ("Personaje", "Objeto", "Personaje → Objeto"),
    ("Lugar", "Lugar", "Lugar → Lugar"),
    ("Facción", "Facción", "Facción ↔ Facción"),
)


def _color_nodo_hex(nodo: dict, paleta: dict, roles_catalogo: Optional[List[dict]] = None) -> str:
    cat = (nodo.get("categoria") or "Personaje").strip() or "Personaje"
    if cat == "Lugar":
        return paleta.get("blue", "#4A6FA5")
    if cat == "Facción":
        return paleta.get("red", "#A8443A")
    if cat == "Objeto":
        return paleta.get("gold", "#8F6B3E")
    rol = nodo.get("rol", "")
    reg = buscar_rol_en_catalogo(roles_catalogo or [], rol)
    if reg and reg.get("color"):
        return resolver_color_rol(reg["color"], paleta)
    return resolver_color_rol(nodo.get("color", "green"), paleta)


def _icono_categoria_nodo(categoria: str, color_hex: str, size: int = 14) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    c = QColor(color_hex)
    fill = QColor(c)
    fill.setAlpha(45)
    p.setPen(QPen(c, 1.5))
    p.setBrush(QBrush(fill))
    cx = size / 2.0
    cy = size / 2.0
    r = size / 2.0 - 2.0
    cat = (categoria or "Personaje").strip() or "Personaje"
    if cat == "Lugar":
        p.drawRoundedRect(QRectF(2.0, 3.0, size - 4.0, size - 6.0), 2.5, 2.5)
    elif cat == "Facción":
        poly = QPolygonF([
            QPointF(cx + r * math.cos(math.radians(60 * k)), cy + r * math.sin(math.radians(60 * k)))
            for k in range(6)
        ])
        p.drawPolygon(poly)
    elif cat == "Objeto":
        poly = QPolygonF([
            QPointF(cx, cy - r),
            QPointF(cx + r, cy),
            QPointF(cx, cy + r),
            QPointF(cx - r, cy),
        ])
        p.drawPolygon(poly)
    else:
        p.drawEllipse(QRectF(cx - r, cy - r, r * 2.0, r * 2.0))
    p.end()
    return QIcon(pix)


class _PersonajeDialog(QDialog):
    def __init__(
        self,
        personaje: Optional[dict] = None,
        max_cap: int = 8,
        tema: str | None = None,
        parent=None,
        capitulos_info: Optional[List[dict]] = None,
        roles_catalogo: Optional[List[dict]] = None,
        catalogos_seccion: Optional[List[dict]] = None,
    ):
        super().__init__(parent)
        self._roles_catalogo = list(roles_catalogo) if roles_catalogo else catalogos_por_defecto_fabrica()["rol"]
        self.tema = tema or ThemeManager.instancia().tema_actual()
        self.personaje = personaje
        self.paleta = obtener_paleta(self.tema)
        self.eliminar_solicitado = False
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

        self.setWindowTitle("Editar personaje" if personaje else "Nuevo personaje")
        self.setFixedWidth(480)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        form_comun = QFormLayout()
        form_comun.setSpacing(8)
        form_comun.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form_comun.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        atr = dict((personaje or {}).get("atributos") or {})
        self.input_nombre = QLineEdit(personaje.get("nombre", "") if personaje else "")
        self.input_nombre.setPlaceholderText("Nombre completo…")
        form_comun.addRow("Nombre:", self.input_nombre)

        nc_ini = str((personaje or {}).get("nombre_corto") or atr.get("nombre_corto") or "")
        self.input_nombre_corto = QLineEdit(nc_ini)
        self.input_nombre_corto.setPlaceholderText("Opcional: cómo aparece en el mapa")
        form_comun.addRow("Nombre corto (en el mapa):", self.input_nombre_corto)

        self.combo_categoria = QComboBox()
        self.combo_categoria.addItems(list(CATEGORIAS_NODO))
        cat_inicial = (personaje.get("categoria") if personaje else None) or "Personaje"
        if cat_inicial in CATEGORIAS_NODO:
            self.combo_categoria.setCurrentText(cat_inicial)
        form_comun.addRow("Categoría:", self.combo_categoria)

        self.combo_aparicion = ComboCapitulo()
        val_ap = int(personaje.get("primera_aparicion", 1)) if personaje else 1
        _poblar_combo_capitulos(
            self.combo_aparicion,
            capitulos_info,
            max(12, max_cap),
            val_ap,
            catalogos_seccion=catalogos_seccion,
        )
        form_comun.addRow("Primera aparición:", self.combo_aparicion)
        layout.addLayout(form_comun)
        self.stack_categoria = QStackedWidget()

        # Página 0: Personaje
        w_pj = QWidget()
        f_pj = QFormLayout(w_pj)
        f_pj.setContentsMargins(0, 0, 0, 0)
        f_pj.setSpacing(8)
        f_pj.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f_pj.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.combo_rol = QComboBox()
        nombres_roles = [str(r.get("nombre", "")) for r in self._roles_catalogo if r.get("nombre")]
        if not nombres_roles:
            nombres_roles = list(ROLES_COLOR.keys())
        self.combo_rol.addItems(nombres_roles)
        if personaje and personaje.get("rol"):
            if personaje["rol"] not in nombres_roles:
                self.combo_rol.addItem(personaje["rol"])
            self.combo_rol.setCurrentText(personaje["rol"])
        f_pj.addRow("Rol:", self.combo_rol)

        self.input_alias = QLineEdit(personaje.get("alias", "") if personaje else "")
        self.input_alias.setPlaceholderText("Ej. Mateo, Mat, El Capitán (separados por comas)")
        f_pj.addRow("Alias:", self.input_alias)

        self.input_arquetipo = QLineEdit(personaje.get("arquetipo", "") if personaje else "")
        self.input_arquetipo.setPlaceholderText("Ej. El Errante, La Mentora…")
        f_pj.addRow("Arquetipo:", self.input_arquetipo)

        self.input_motivacion = QTextEdit(personaje.get("motivacion", "") if personaje else "")
        self.input_motivacion.setFixedHeight(50)
        f_pj.addRow("Motivación:", self.input_motivacion)

        self.input_miedo = QTextEdit(personaje.get("miedo", "") if personaje else "")
        self.input_miedo.setFixedHeight(44)
        f_pj.addRow("Miedo:", self.input_miedo)

        self.input_deseo = QLineEdit(atr.get("deseo", ""))
        self.input_deseo.setPlaceholderText("Meta consciente o anhelo principal…")
        f_pj.addRow("Deseo:", self.input_deseo)

        self.input_defecto = QLineEdit(atr.get("defecto", ""))
        self.input_defecto.setPlaceholderText("Falla trágica o debilidad…")
        f_pj.addRow("Defecto:", self.input_defecto)

        self.input_rasgos = QLineEdit(atr.get("rasgos", ""))
        self.input_rasgos.setPlaceholderText("Ej. Valiente, impulsivo, leal (separados por comas)")
        f_pj.addRow("Rasgos:", self.input_rasgos)

        self.chk_recurrente = QCheckBox("Personaje recurrente (genera alertas si desaparece)")
        rec_def = personaje.get("recurrente") if personaje and "recurrente" in personaje else (
            self.combo_rol.currentText() in ("Protagonista", "Antagonista")
        )
        self.chk_recurrente.setChecked(bool(rec_def))
        self.combo_rol.currentTextChanged.connect(
            lambda r: self.chk_recurrente.setChecked(r in ("Protagonista", "Antagonista")) if not self.personaje else None
        )
        f_pj.addRow("", self.chk_recurrente)
        self.stack_categoria.addWidget(w_pj)

        # Página 1: Lugar
        w_lug = QWidget()
        f_lug = QFormLayout(w_lug)
        f_lug.setContentsMargins(0, 0, 0, 0)
        f_lug.setSpacing(8)
        f_lug.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f_lug.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.input_lugar_tipo = QLineEdit(atr.get("tipo", ""))
        self.input_lugar_tipo.setPlaceholderText("Ciudad, casa, región…")
        f_lug.addRow("Tipo:", self.input_lugar_tipo)
        self.input_lugar_desc = QTextEdit(atr.get("descripcion", ""))
        self.input_lugar_desc.setFixedHeight(58)
        f_lug.addRow("Descripción:", self.input_lugar_desc)
        self.input_lugar_dentro = QLineEdit(atr.get("dentro_de", ""))
        self.input_lugar_dentro.setPlaceholderText("Otro lugar contenedor…")
        f_lug.addRow("Dentro de:", self.input_lugar_dentro)
        self.input_lugar_epoca = QLineEdit(atr.get("epoca", ""))
        self.input_lugar_epoca.setPlaceholderText("Ej. Siglo XIX, 1879…")
        f_lug.addRow("Época:", self.input_lugar_epoca)
        self.stack_categoria.addWidget(w_lug)

        # Página 2: Facción
        w_fac = QWidget()
        f_fac = QFormLayout(w_fac)
        f_fac.setContentsMargins(0, 0, 0, 0)
        f_fac.setSpacing(8)
        f_fac.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f_fac.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.input_faccion_obj = QLineEdit(atr.get("objetivo", ""))
        f_fac.addRow("Objetivo:", self.input_faccion_obj)
        self.input_faccion_ideo = QLineEdit(atr.get("ideologia", ""))
        f_fac.addRow("Ideología:", self.input_faccion_ideo)
        self.input_faccion_lider = QLineEdit(atr.get("lider", ""))
        f_fac.addRow("Líder:", self.input_faccion_lider)
        self.input_faccion_desc = QTextEdit(atr.get("descripcion", ""))
        self.input_faccion_desc.setFixedHeight(58)
        f_fac.addRow("Descripción:", self.input_faccion_desc)
        self.stack_categoria.addWidget(w_fac)

        # Página 3: Objeto
        w_obj = QWidget()
        f_obj = QFormLayout(w_obj)
        f_obj.setContentsMargins(0, 0, 0, 0)
        f_obj.setSpacing(8)
        f_obj.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f_obj.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.input_obj_desc = QTextEdit(atr.get("descripcion", ""))
        self.input_obj_desc.setFixedHeight(58)
        f_obj.addRow("Descripción:", self.input_obj_desc)
        self.input_obj_origen = QLineEdit(atr.get("origen", ""))
        f_obj.addRow("Origen:", self.input_obj_origen)
        self.input_obj_poder = QLineEdit(atr.get("poder_uso", ""))
        f_obj.addRow("Poder o uso:", self.input_obj_poder)
        self.stack_categoria.addWidget(w_obj)

        # Página 4: Hito
        w_hito = QWidget()
        f_hito = QFormLayout(w_hito)
        f_hito.setContentsMargins(0, 0, 0, 0)
        f_hito.setSpacing(8)
        f_hito.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f_hito.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.input_hito_fecha = QLineEdit(atr.get("fecha", ""))
        self.input_hito_fecha.setPlaceholderText("Ej. Año 680, Siglo XIX, 1879…")
        f_hito.addRow("Fecha / época:", self.input_hito_fecha)
        self.input_hito_participantes = QLineEdit(atr.get("participantes", ""))
        self.input_hito_participantes.setPlaceholderText("Ej. Mara, Neil…")
        f_hito.addRow("Participantes:", self.input_hito_participantes)
        self.input_hito_desc = QTextEdit(atr.get("descripcion", ""))
        self.input_hito_desc.setFixedHeight(54)
        f_hito.addRow("Descripción:", self.input_hito_desc)
        self.stack_categoria.addWidget(w_hito)

        layout.addWidget(self.stack_categoria)

        form_notas = QFormLayout()
        form_notas.setSpacing(8)
        form_notas.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form_notas.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.input_notas = QTextEdit(personaje.get("notas", "") if personaje else "")
        self.input_notas.setFixedHeight(52)
        form_notas.addRow("Notas:", self.input_notas)
        layout.addLayout(form_notas)

        self.combo_categoria.currentTextChanged.connect(self._actualizar_categoria_ui)
        self._actualizar_categoria_ui(self.combo_categoria.currentText())

        fila_btns = QHBoxLayout()
        if personaje:
            btn_elim = QPushButton("Eliminar")
            btn_elim.setObjectName("btn_peligro")
            btn_elim.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_elim.clicked.connect(self._on_eliminar)
            fila_btns.addWidget(btn_elim)

        fila_btns.addStretch(1)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cancel.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cancel)

        btn_ok = QPushButton("Guardar")
        btn_ok.setObjectName("btn_primario")
        btn_ok.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_ok.clicked.connect(self._on_guardar)
        fila_btns.addWidget(btn_ok)

        layout.addLayout(fila_btns)

        self.setStyleSheet(obtener_estilo_dialogos(self.tema))
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)
        self.finished.connect(self._desconectar_tema)

    def _desconectar_tema(self, *_args):
        try:
            ThemeManager.instancia().tema_cambiado.disconnect(self._al_cambiar_tema)
        except RuntimeError:
            pass

    def _actualizar_categoria_ui(self, categoria: str):
        mapa_idx = {"Personaje": 0, "Lugar": 1, "Facción": 2, "Objeto": 3, "Hito": 4}
        self.stack_categoria.setCurrentIndex(mapa_idx.get(categoria, 0))
        tit_map = {
            "Personaje": "personaje",
            "Lugar": "lugar",
            "Facción": "facción",
            "Objeto": "objeto",
            "Hito": "hito",
        }
        pref = "Editar" if self.personaje else ("Nueva" if categoria == "Facción" else "Nuevo")
        self.setWindowTitle(f"{pref} {tit_map.get(categoria, 'elemento')}")

    def _actualizar_tipos_relacion(self):
        cat_o = self._cat_por_id.get(self.combo_origen.currentData(), "Personaje")
        cat_d = self._cat_por_id.get(self.combo_destino.currentData(), "Personaje")
        actual = self.combo_tipo.currentText().strip()
        tipos = [
            str(v.get("nombre", ""))
            for v in getattr(self, "_vinculos_catalogo", [])
            if v.get("nombre")
            and (
                (v.get("cat_origen") == cat_o and v.get("cat_destino") == cat_d)
                or (v.get("cat_origen") == cat_d and v.get("cat_destino") == cat_o)
            )
        ]
        if not tipos:
            tipos = tipos_relacion_para(cat_o, cat_d)
        self.combo_tipo.blockSignals(True)
        self.combo_tipo.clear()
        self.combo_tipo.addItems(tipos)
        if actual and actual in tipos:
            self.combo_tipo.setCurrentText(actual)
        self.combo_tipo.blockSignals(False)

    def _on_eliminar(self):
        self.eliminar_solicitado = True
        self.accept()

    def _on_guardar(self):
        if not self.input_nombre.text().strip():
            QMessageBox.warning(self, "Elemento narrativo", "Ingresa el nombre.")
            return
        self.accept()

    def obtener_datos(self) -> dict:
        cat = self.combo_categoria.currentText() or "Personaje"
        nombre = self.input_nombre.text().strip()
        atr = dict((self.personaje or {}).get("atributos") or {})
        if cat == "Personaje":
            rol = self.combo_rol.currentText()
            rol_cat = buscar_rol_en_catalogo(self._roles_catalogo, rol)
            color = (rol_cat.get("color") if rol_cat else None) or ROLES_COLOR.get(rol, "green")
            alias_txt = alias_por_defecto(nombre, self.input_alias.text().strip(), cat)
            arq = self.input_arquetipo.text().strip()
            mot = self.input_motivacion.toPlainText().strip()
            mie = self.input_miedo.toPlainText().strip()
            rec = self.chk_recurrente.isChecked()
            estado_def = (self.personaje or {}).get("estado_vital") or "Vivo"
            atr.update({
                "deseo": self.input_deseo.text().strip(),
                "defecto": self.input_defecto.text().strip(),
                "rasgos": self.input_rasgos.text().strip(),
            })
        else:
            rol = cat
            color = {"Lugar": "blue", "Facción": "red", "Objeto": "gold"}.get(cat, "gold")
            alias_txt = alias_por_defecto(nombre, "", cat)
            arq, mot, mie, rec = "", "", "", False
            estado_def = (self.personaje or {}).get("estado_vital") or ESTADOS_POR_CATEGORIA.get(cat, ["Activo"])[0]
            if cat == "Lugar":
                atr.update({
                    "tipo": self.input_lugar_tipo.text().strip(),
                    "descripcion": self.input_lugar_desc.toPlainText().strip(),
                    "dentro_de": self.input_lugar_dentro.text().strip(),
                    "epoca": self.input_lugar_epoca.text().strip(),
                })
            elif cat == "Facción":
                atr.update({
                    "objetivo": self.input_faccion_obj.text().strip(),
                    "ideologia": self.input_faccion_ideo.text().strip(),
                    "lider": self.input_faccion_lider.text().strip(),
                    "descripcion": self.input_faccion_desc.toPlainText().strip(),
                })
            elif cat == "Objeto":
                atr.update({
                    "descripcion": self.input_obj_desc.toPlainText().strip(),
                    "origen": self.input_obj_origen.text().strip(),
                    "poder_uso": self.input_obj_poder.text().strip(),
                })
            elif cat == "Hito":
                atr.update({
                    "fecha": self.input_hito_fecha.text().strip(),
                    "participantes": self.input_hito_participantes.text().strip(),
                    "descripcion": self.input_hito_desc.toPlainText().strip(),
                })

        nc = self.input_nombre_corto.text().strip()
        if nc:
            atr["nombre_corto"] = nc
        else:
            atr.pop("nombre_corto", None)

        return {
            "nombre": nombre,
            "nombre_corto": nc,
            "alias": alias_txt,
            "categoria": cat,
            "rol": rol,
            "color": color,
            "primera_aparicion": int(self.combo_aparicion.currentData() or 1),
            "estado_vital": estado_def,
            "arquetipo": arq,
            "motivacion": mot,
            "miedo": mie,
            "atributos": atr,
            "recurrente": rec,
            "notas": self.input_notas.toPlainText().strip(),
        }

    def _al_cambiar_tema(self, pal: dict):
        self.setStyleSheet(obtener_estilo_dialogos(pal.get("id", ThemeManager.instancia().tema_actual())))


class _RelacionDialog(QDialog):
    def __init__(
        self,
        personajes: List[dict],
        capitulo_actual: int = 1,
        max_cap: int = 8,
        relacion: Optional[dict] = None,
        tema: str | None = None,
        parent=None,
        capitulos_info: Optional[List[dict]] = None,
        vinculos_catalogo: Optional[List[dict]] = None,
        nodo_inicial_id: Optional[str] = None,
        roles_catalogo: Optional[List[dict]] = None,
        catalogos_seccion: Optional[List[dict]] = None,
    ):
        super().__init__(parent)
        self._vinculos_catalogo = list(vinculos_catalogo) if vinculos_catalogo else catalogos_por_defecto_fabrica()["vinculo"]
        self._roles_catalogo = list(roles_catalogo) if roles_catalogo else []
        self.tema = tema or ThemeManager.instancia().tema_actual()
        self.paleta = obtener_paleta(self.tema)
        self.relacion = relacion
        self.eliminar_solicitado = False
        self.setWindowTitle("Editar relación" if relacion else "Nueva relación")
        self.setMinimumWidth(500)
        self.setModal(True)

        # Excluir hitos: sus participantes se gestionan en el propio hito.
        nodos_rel = [p for p in personajes if (p.get("categoria") or "Personaje") != "Hito"]
        self._nodos_por_id = {p["id"]: p for p in nodos_rel}
        self._cat_por_id = {p["id"]: (p.get("categoria") or "Personaje") for p in nodos_rel}
        self._nodos_por_cat: Dict[str, List[dict]] = {}
        for p in nodos_rel:
            cat = p.get("categoria") or "Personaje"
            self._nodos_por_cat.setdefault(cat, []).append(p)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        lbl_que = QLabel("¿Qué quieres relacionar?")
        lbl_que.setStyleSheet("font-weight: 600;")
        layout.addWidget(lbl_que)

        pares_disp: List[tuple[str, str, str]] = []
        for cat_o, cat_d, etiq in PARES_VINCULO:
            cnt_o = len(self._nodos_por_cat.get(cat_o, []))
            cnt_d = len(self._nodos_por_cat.get(cat_d, []))
            valido = (cnt_o >= 2) if cat_o == cat_d else (cnt_o >= 1 and cnt_d >= 1)
            if valido:
                pares_disp.append((cat_o, cat_d, etiq))

        if relacion:
            cat_o_r = self._cat_por_id.get(relacion.get("origen"), "Personaje")
            cat_d_r = self._cat_por_id.get(relacion.get("destino"), "Personaje")
            if not any(co == cat_o_r and cd == cat_d_r for co, cd, _ in pares_disp):
                sep = "↔" if cat_o_r == cat_d_r else "→"
                pares_disp.append((cat_o_r, cat_d_r, f"{cat_o_r} {sep} {cat_d_r}"))

        self.pares_disponibles = pares_disp
        self.grupo_pares = QButtonGroup(self)
        self.grupo_pares.setExclusive(True)
        self._btns_par: Dict[tuple[str, str], QPushButton] = {}

        cont_pares = QWidget()
        flow_pares = FlowLayout(cont_pares, h_spacing=6, v_spacing=6)
        flow_pares.setContentsMargins(0, 0, 0, 0)
        for cat_o, cat_d, etiq in pares_disp:
            btn = QPushButton(etiq)
            btn.setCheckable(True)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setObjectName("btn_par_vinculo")
            btn.setStyleSheet(
                f"QPushButton#btn_par_vinculo {{ padding: 5px 10px; border-radius: 7px; "
                f"border: 1px solid {self.paleta['line']}; background: transparent; color: {self.paleta['text']}; font-size: 12px; }}"
                f"QPushButton#btn_par_vinculo:hover {{ border-color: {self.paleta['gold']}; }}"
                f"QPushButton#btn_par_vinculo:checked {{ background: {_rgba(self.paleta['gold'], 0.16)}; "
                f"border-color: {self.paleta['gold']}; font-weight: 600; }}"
            )
            if relacion:
                btn.setEnabled(False)
            btn.clicked.connect(lambda _=False, co=cat_o, cd=cat_d: self._al_seleccionar_par(co, cd))
            self.grupo_pares.addButton(btn)
            self._btns_par[(cat_o, cat_d)] = btn
            flow_pares.addWidget(btn)
        layout.addWidget(cont_pares)

        form = QFormLayout()
        form.setSpacing(8)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.combo_origen = QComboBox()
        self.combo_destino = QComboBox()
        for cb in (self.combo_origen, self.combo_destino):
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(18)
        form.addRow("Desde:", self.combo_origen)
        form.addRow("Hacia:", self.combo_destino)

        self.combo_tipo = QComboBox()
        self.combo_tipo.setEditable(True)
        self.combo_tipo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_tipo.setMinimumContentsLength(18)
        self.combo_tipo.currentTextChanged.connect(lambda _: self._actualizar_descripcion_tipo())
        form.addRow("Tipo de vínculo:", self.combo_tipo)

        self.lbl_desc_tipo = QLabel("")
        self.lbl_desc_tipo.setWordWrap(True)
        self.lbl_desc_tipo.setStyleSheet(f"color: {self.paleta['dim']}; font-size: 11px;")
        self.lbl_desc_tipo.hide()
        form.addRow("", self.lbl_desc_tipo)

        limite_cap = max(1, max_cap)
        self.combo_capitulo = ComboCapitulo()
        self.combo_capitulo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_capitulo.setMinimumContentsLength(18)
        val_cap = int(relacion.get("capitulo", capitulo_actual)) if relacion else int(capitulo_actual)
        _poblar_combo_capitulos(
            self.combo_capitulo,
            capitulos_info,
            limite_cap,
            val_cap,
            catalogos_seccion=catalogos_seccion,
        )
        form.addRow("Surge en capítulo:", self.combo_capitulo)

        self.combo_fuerza = QComboBox()
        for f_val in range(1, 6):
            self.combo_fuerza.addItem(str(f_val), f_val)
        val_f = max(1, min(5, int(relacion.get("fuerza", 3)) if relacion else 3))
        idx_f = self.combo_fuerza.findData(val_f)
        if idx_f >= 0:
            self.combo_fuerza.setCurrentIndex(idx_f)
        form.addRow("Fuerza (1–5):", self.combo_fuerza)

        layout.addLayout(form)

        # Seleccionar par inicial
        par_inicial: Optional[tuple[str, str]] = None
        if relacion:
            par_inicial = (
                self._cat_por_id.get(relacion.get("origen"), "Personaje"),
                self._cat_por_id.get(relacion.get("destino"), "Personaje"),
            )
        elif nodo_inicial_id and nodo_inicial_id in self._cat_por_id:
            cat_ini = self._cat_por_id[nodo_inicial_id]
            for co, cd, _ in pares_disp:
                if co == cat_ini:
                    par_inicial = (co, cd)
                    break
        if par_inicial is None or par_inicial not in self._btns_par:
            if ("Personaje", "Personaje") in self._btns_par:
                par_inicial = ("Personaje", "Personaje")
            elif pares_disp:
                par_inicial = (pares_disp[0][0], pares_disp[0][1])

        if par_inicial and par_inicial in self._btns_par:
            self._btns_par[par_inicial].setChecked(True)
            self._al_seleccionar_par(par_inicial[0], par_inicial[1])

        if relacion:
            idx_o = self.combo_origen.findData(relacion.get("origen"))
            idx_d = self.combo_destino.findData(relacion.get("destino"))
            if idx_o >= 0:
                self.combo_origen.setCurrentIndex(idx_o)
            if idx_d >= 0:
                self.combo_destino.setCurrentIndex(idx_d)
            self.combo_origen.setEnabled(False)
            self.combo_destino.setEnabled(False)
            if relacion.get("tipo"):
                self.combo_tipo.setCurrentText(relacion["tipo"])
        elif nodo_inicial_id:
            idx_ini = self.combo_origen.findData(nodo_inicial_id)
            if idx_ini >= 0:
                self.combo_origen.setCurrentIndex(idx_ini)
                if (
                    self.combo_destino.count() > 1
                    and self.combo_destino.currentData() == nodo_inicial_id
                ):
                    self.combo_destino.setCurrentIndex(1 if idx_ini == 0 else 0)

        self._actualizar_descripcion_tipo()

        fila_btns = QHBoxLayout()
        if relacion:
            btn_elim = QPushButton("Eliminar")
            btn_elim.setObjectName("btn_peligro")
            btn_elim.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_elim.clicked.connect(self._on_eliminar)
            fila_btns.addWidget(btn_elim)

        fila_btns.addStretch(1)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cancel)

        btn_ok = QPushButton("Guardar" if relacion else "Conectar")
        btn_ok.setObjectName("btn_primario")
        btn_ok.clicked.connect(self._on_conectar)
        fila_btns.addWidget(btn_ok)
        layout.addLayout(fila_btns)

        self.setStyleSheet(obtener_estilo_dialogos(self.tema))
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)
        self.finished.connect(self._desconectar_tema)

    def _desconectar_tema(self, *_args):
        try:
            ThemeManager.instancia().tema_cambiado.disconnect(self._al_cambiar_tema)
        except RuntimeError:
            pass

    def seleccionar_par(self, cat_origen: str, cat_destino: str) -> bool:
        btn = self._btns_par.get((cat_origen, cat_destino))
        if btn is None:
            return False
        btn.setChecked(True)
        self._al_seleccionar_par(cat_origen, cat_destino)
        return True

    def _poblar_combo_nodos(self, combo: QComboBox, categoria: str) -> None:
        combo.blockSignals(True)
        combo.clear()
        for p in self._nodos_por_cat.get(categoria, []):
            c_hex = _color_nodo_hex(p, self.paleta, self._roles_catalogo)
            ico = _icono_categoria_nodo(categoria, c_hex, size=14)
            combo.addItem(ico, p["nombre"], p["id"])
        combo.blockSignals(False)

    def _al_seleccionar_par(self, cat_o: str, cat_d: str) -> None:
        self._par_actual = (cat_o, cat_d)
        self._poblar_combo_nodos(self.combo_origen, cat_o)
        self._poblar_combo_nodos(self.combo_destino, cat_d)
        if cat_o == cat_d and self.combo_destino.count() > 1:
            self.combo_destino.setCurrentIndex(1)
        self._actualizar_tipos_relacion()

    def _actualizar_tipos_relacion(self):
        cat_o, cat_d = getattr(self, "_par_actual", ("Personaje", "Personaje"))
        actual = self.combo_tipo.currentText().strip()
        tipos = [
            str(v.get("nombre", ""))
            for v in getattr(self, "_vinculos_catalogo", [])
            if v.get("nombre")
            and (
                (v.get("cat_origen") == cat_o and v.get("cat_destino") == cat_d)
                or (v.get("cat_origen") == cat_d and v.get("cat_destino") == cat_o)
            )
        ]
        if not tipos:
            tipos = tipos_relacion_para(cat_o, cat_d)
        self.combo_tipo.blockSignals(True)
        self.combo_tipo.clear()
        self.combo_tipo.addItems(tipos)
        if actual and actual in tipos:
            self.combo_tipo.setCurrentText(actual)
        self.combo_tipo.blockSignals(False)
        self._actualizar_descripcion_tipo()

    def _actualizar_descripcion_tipo(self):
        cat_o, cat_d = getattr(self, "_par_actual", ("Personaje", "Personaje"))
        nombre_tipo = self.combo_tipo.currentText().strip()
        reg = buscar_vinculo_en_catalogo(self._vinculos_catalogo, nombre_tipo, cat_o, cat_d)
        desc = str(reg.get("descripcion", "") or "").strip() if reg else ""
        if desc:
            self.lbl_desc_tipo.setText(desc)
            self.lbl_desc_tipo.show()
        else:
            self.lbl_desc_tipo.setText("")
            self.lbl_desc_tipo.hide()

    def _on_eliminar(self):
        self.eliminar_solicitado = True
        self.accept()

    def _on_conectar(self):
        if not self.combo_origen.currentData() or not self.combo_destino.currentData():
            QMessageBox.warning(self, "Relación", "Selecciona origen y destino para crear el vínculo.")
            return
        if self.combo_origen.currentData() == self.combo_destino.currentData():
            QMessageBox.warning(self, "Relación", "Selecciona dos elementos distintos.")
            return
        if not self.combo_tipo.currentText().strip():
            QMessageBox.warning(self, "Relación", "Ingresa un tipo de vínculo.")
            return
        self.accept()

    def obtener_datos(self) -> dict:
        return {
            "origen": self.combo_origen.currentData(),
            "destino": self.combo_destino.currentData(),
            "tipo": self.combo_tipo.currentText().strip(),
            "capitulo": int(self.combo_capitulo.currentData() or 1),
            "fuerza": int(self.combo_fuerza.currentData() or 3),
        }

    def _al_cambiar_tema(self, pal: dict):
        self.paleta = pal
        self.setStyleSheet(obtener_estilo_dialogos(pal.get("id", ThemeManager.instancia().tema_actual())))
        if hasattr(self, "lbl_desc_tipo"):
            self.lbl_desc_tipo.setStyleSheet(f"color: {self.paleta['dim']}; font-size: 11px;")


RADIO_NODO = 38


class AristaRelacionItem(QGraphicsItem):
    def __init__(
        self,
        origen_item,
        destino_item,
        datos: dict,
        futura: bool,
        destacada: bool,
        paleta: dict,
        curvatura: float = 0.0,
        on_click=None,
    ):
        super().__init__()
        self.origen_item = origen_item
        self.destino_item = destino_item
        self.datos = datos
        self.futura = futura
        self.destacada = destacada
        self.paleta = paleta
        self.curvatura = curvatura
        self.on_click = on_click
        self.setZValue(1)
        if on_click is not None:
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def boundingRect(self) -> QRectF:
        p1 = self.origen_item.pos()
        p2 = self.destino_item.pos()
        extra = 64 + abs(self.curvatura)
        return QRectF(p1, p2).normalized().adjusted(-extra, -extra, extra, extra)

    def actualizar_geometria(self):
        self.prepareGeometryChange()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.on_click is not None:
            self.on_click(self.datos)
            event.accept()
            return
        super().mousePressEvent(event)

    def paint(self, painter: QPainter, option, widget=None):
        p1 = self.origen_item.pos()
        p2 = self.destino_item.pos()
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        dist = math.hypot(dx, dy)
        if dist <= (RADIO_NODO * 2 + 8):
            return

        ux, uy = dx / dist, dy / dist
        nx_p, ny_p = -uy, ux
        margen_borde = RADIO_NODO + 4
        inicio = QPointF(p1.x() + ux * margen_borde, p1.y() + uy * margen_borde)
        fin = QPointF(p2.x() - ux * margen_borde, p2.y() - uy * margen_borde)
        ctrl = QPointF(
            (inicio.x() + fin.x()) / 2 + nx_p * self.curvatura,
            (inicio.y() + fin.y()) / 2 + ny_p * self.curvatura,
        )

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self.futura:
            color_linea = QColor(self.paleta["dim"])
            color_linea.setAlpha(150)
            pen = QPen(color_linea, 1.3, Qt.PenStyle.DashLine)
        else:
            estilo_cat = str(self.datos.get("_estilo", "continua"))
            qt_pen_style = (
                Qt.PenStyle.DashLine
                if estilo_cat == "discontinua"
                else (Qt.PenStyle.DotLine if estilo_cat == "punteada" else Qt.PenStyle.SolidLine)
            )
            if self.destacada:
                pen = QPen(QColor(self.paleta["gold"]), 1.8, qt_pen_style)
            else:
                pen = QPen(QColor(self.paleta["muted"]), 1.4, qt_pen_style)

        painter.setPen(pen)
        if abs(self.curvatura) > 0.5:
            path = QPainterPath(inicio)
            path.quadTo(ctrl, fin)
            painter.drawPath(path)
            angulo = math.atan2(fin.y() - ctrl.y(), fin.x() - ctrl.x())
            medio = QPointF(
                0.25 * inicio.x() + 0.5 * ctrl.x() + 0.25 * fin.x(),
                0.25 * inicio.y() + 0.5 * ctrl.y() + 0.25 * fin.y(),
            )
        else:
            painter.drawLine(inicio, fin)
            angulo = math.atan2(dy, dx)
            medio = QPointF((inicio.x() + fin.x()) / 2, (inicio.y() + fin.y()) / 2)

        # Punta de flecha en el borde del círculo destino (solo si es relación dirigida)
        if self.datos.get("_dirigido", True):
            tam_flecha = 8.5
            p_a = QPointF(fin.x() - tam_flecha * math.cos(angulo - math.pi / 6), fin.y() - tam_flecha * math.sin(angulo - math.pi / 6))
            p_b = QPointF(fin.x() - tam_flecha * math.cos(angulo + math.pi / 6), fin.y() - tam_flecha * math.sin(angulo + math.pi / 6))
            painter.setBrush(QBrush(pen.color()))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF([fin, p_a, p_b]))

        # Etiqueta central en pastilla
        etiqueta = self.datos.get("tipo", "")
        if etiqueta:
            font = QFont("Segoe UI", 8)
            painter.setFont(font)
            fm = QFontMetrics(font)
            w_txt = fm.horizontalAdvance(etiqueta) + 12
            rect_lbl = QRectF(medio.x() - w_txt / 2, medio.y() - 9, w_txt, 18)

            bg_lbl = QColor(self.paleta["panel"])
            bg_lbl.setAlpha(235 if not self.futura else 170)
            painter.setBrush(bg_lbl)
            borde_lbl = QColor(self.paleta["line"])
            if self.futura:
                borde_lbl.setAlpha(130)
            painter.setPen(QPen(borde_lbl, 1))
            painter.drawRoundedRect(rect_lbl, 4, 4)

            txt_color = QColor(self.paleta["dim"] if self.futura else self.paleta["muted"])
            painter.setPen(txt_color)
            painter.drawText(rect_lbl, Qt.AlignmentFlag.AlignCenter, etiqueta)

        painter.restore()


class NodoPersonajeItem(QGraphicsItem):
    def __init__(self, datos: dict, paleta: dict, on_seleccionado, on_movido):
        super().__init__()
        self.datos = datos
        self.paleta = paleta
        self.on_seleccionado = on_seleccionado
        self.on_movido = on_movido
        self.seleccionado = False
        self.aristas: List[AristaRelacionItem] = []
        self._pos_inicial: Optional[tuple] = None

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setZValue(2)
        x_val = datos.get("x")
        y_val = datos.get("y")
        self.setPos(
            200.0 if x_val is None else float(x_val),
            200.0 if y_val is None else float(y_val),
        )

    def boundingRect(self) -> QRectF:
        r = RADIO_NODO + 8
        return QRectF(-r, -r, r * 2, r * 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for arista in self.aristas:
                arista.actualizar_geometria()
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        pos = self.pos()
        self._pos_inicial = (round(pos.x(), 1), round(pos.y(), 1))
        self.on_seleccionado(self.datos["id"])
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        pos = self.pos()
        pos_final = (round(pos.x(), 1), round(pos.y(), 1))
        if self._pos_inicial is None or pos_final != self._pos_inicial:
            self.on_movido(self.datos["id"], pos_final[0], pos_final[1])
        self._pos_inicial = None

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        estado_cap = self.datos.get("_estado_cap", "Vivo")
        if self.datos.get("_atenuado_olvido"):
            painter.setOpacity(0.30)
        elif self.datos.get("_atenuado_acumulado"):
            painter.setOpacity(0.35)
        elif estado_cap in ("Fallecido", "Destruido", "Disuelta"):
            painter.setOpacity(0.55)
        elif estado_cap in ("Desaparecido", "Abandonado", "Perdido"):
            painter.setOpacity(0.75)

        r = RADIO_NODO
        categoria = self.datos.get("categoria", "Personaje") or "Personaje"
        if categoria == "Lugar":
            color_rol = QColor(self.paleta["blue"])
            circ_rect = QRectF(-38, -26, 76, 52)
            forma = None
        elif categoria == "Facción":
            color_rol = QColor(self.paleta["red"])
            r_hex = 40
            circ_rect = QRectF(-r_hex, -r_hex, r_hex * 2, r_hex * 2)
            forma = QPolygonF([
                QPointF(r_hex * math.cos(math.radians(60 * k)), r_hex * math.sin(math.radians(60 * k)))
                for k in range(6)
            ])
        elif categoria == "Objeto":
            color_rol = QColor(self.paleta["gold"])
            r_rom = 32
            circ_rect = QRectF(-r_rom, -r_rom, r_rom * 2, r_rom * 2)
            forma = QPolygonF([QPointF(0, -r_rom), QPointF(r_rom, 0), QPointF(0, r_rom), QPointF(-r_rom, 0)])
        else:
            color_clave = self.datos.get("_rol_color") or self.datos.get("color", "green")
            color_rol = QColor(resolver_color_rol(color_clave, self.paleta))
            circ_rect = QRectF(-r, -r, r * 2, r * 2)
            forma = None

        def _dibujar_forma(rect_f: QRectF, poly: QPolygonF | None = None):
            if poly is not None:
                painter.drawPolygon(poly)
            elif categoria == "Lugar":
                painter.drawRoundedRect(rect_f, 10, 10)
            else:
                painter.drawEllipse(rect_f)

        # Sombra sutil bajo el nodo
        sombra_rect = circ_rect.translated(0, 3)
        painter.setBrush(QColor(0, 0, 0, 28))
        painter.setPen(Qt.PenStyle.NoPen)
        _dibujar_forma(sombra_rect, forma.translated(0, 3) if forma is not None else None)

        # Halo dorado si está seleccionado
        if self.seleccionado:
            halo_color = QColor(self.paleta["gold"])
            halo_color.setAlpha(75)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(halo_color, 6.0))
            _dibujar_forma(circ_rect.adjusted(-2, -2, 2, 2), forma)

        # Fondo del nodo (<panel> siempre) y borde de rol/categoría
        fondo_nodo = QColor(self.paleta["panel"])
        painter.setBrush(fondo_nodo)
        grosor_borde = 3.0 if self.seleccionado else 2.0
        pen_borde = QPen(color_rol, grosor_borde)
        es_olvidado = bool(self.datos.get("_olvidado")) and estado_cap == "Vivo" and categoria == "Personaje"
        if categoria == "Lugar":
            pen_borde.setStyle(Qt.PenStyle.DotLine)
        elif es_olvidado:
            pen_borde.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen_borde)
        _dibujar_forma(circ_rect, forma)

        # Círculo interior de 28 px con fondo <bg> para la inicial (13 px, peso 600)
        nombre = str(self.datos.get("nombre") or "?")
        nc = str(
            self.datos.get("nombre_corto")
            or (self.datos.get("atributos") or {}).get("nombre_corto")
            or ""
        ).strip()
        texto_nodo = nc if nc else nombre
        self.texto_etiqueta = texto_nodo
        inicial = texto_nodo[0].upper() if texto_nodo else "?"
        rect_in = QRectF(-14, -27, 28, 28)
        painter.setBrush(QColor(self.paleta["bg"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(rect_in)

        from src.core.theme_manager import fuente_interfaz

        painter.setPen(color_rol)
        font_in = QFont(fuente_interfaz())
        font_in.setPixelSize(13)
        font_in.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font_in)
        painter.drawText(rect_in, Qt.AlignmentFlag.AlignCenter, inicial)

        # Nombre completo (o corto si existe) centrado debajo en hasta 2 líneas
        painter.setPen(QColor(self.paleta["head"]))
        font_nom = QFont(fuente_interfaz())
        font_nom.setPixelSize(11)
        painter.setFont(font_nom)
        fm = QFontMetrics(font_nom)
        ancho_txt = r * 2 - 10
        palabras = texto_nodo.split()
        lineas: list[str] = []
        actual = ""
        for pal in palabras:
            cand = f"{actual} {pal}".strip() if actual else pal
            if fm.horizontalAdvance(cand) <= ancho_txt:
                actual = cand
            else:
                if actual:
                    lineas.append(actual)
                    actual = pal
                else:
                    lineas.append(fm.elidedText(pal, Qt.TextElideMode.ElideRight, ancho_txt))
                    actual = ""
            if len(lineas) == 2:
                break
        if len(lineas) < 2 and actual:
            lineas.append(actual)
        elif len(lineas) == 2 and actual:
            lineas[1] = fm.elidedText(f"{lineas[1]} {actual}", Qt.TextElideMode.ElideRight, ancho_txt)
        if not lineas:
            lineas = [fm.elidedText(texto_nodo, Qt.TextElideMode.ElideRight, ancho_txt)]
        else:
            lineas = [fm.elidedText(ln, Qt.TextElideMode.ElideRight, ancho_txt) for ln in lineas[:2]]
        texto_2l = "\n".join(lineas)
        painter.drawText(
            QRectF(-r + 5, 2, ancho_txt, 30),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            texto_2l,
        )

        # Indicador de reloj arriba a la derecha si el personaje vivo lleva muchos capítulos olvidado
        if es_olvidado:
            hace_caps = int(self.datos.get("_hace_capitulos", 0))
            c_reloj = QColor(self.paleta["red"] if hace_caps > 5 else self.paleta["gold"])
            reloj_r = QRectF(r - 15, -r - 1, 16, 16)
            painter.setBrush(QColor(self.paleta["panel"]))
            painter.setPen(QPen(c_reloj, 1.6))
            painter.drawEllipse(reloj_r)
            cx_r, cy_r = reloj_r.center().x(), reloj_r.center().y()
            painter.drawLine(QPointF(cx_r, cy_r), QPointF(cx_r, cy_r - 4))
            painter.drawLine(QPointF(cx_r, cy_r), QPointF(cx_r + 3.5, cy_r + 1))

        painter.restore()


class GraphCanvasView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene, paleta: dict, on_zoom_delta=None, on_vista_movida=None, parent=None):
        super().__init__(scene, parent)
        self.paleta = paleta
        self.on_zoom_delta = on_zoom_delta
        self.on_vista_movida = on_vista_movida
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)

    def wheelEvent(self, event):
        mods = event.modifiers()
        if (mods & Qt.KeyboardModifier.ControlModifier) and self.on_zoom_delta is not None:
            delta = 10 if event.angleDelta().y() > 0 else -10
            self.on_zoom_delta(delta)
            event.accept()
            return
        if mods & Qt.KeyboardModifier.ShiftModifier:
            sb = self.horizontalScrollBar()
            sb.setValue(sb.value() - event.angleDelta().y())
            if self.on_vista_movida is not None:
                self.on_vista_movida()
            event.accept()
            return
        super().wheelEvent(event)
        if self.on_vista_movida is not None:
            self.on_vista_movida()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self.on_vista_movida is not None:
            self.on_vista_movida()

    def drawBackground(self, painter: QPainter, rect: QRectF):
        painter.fillRect(rect, QColor(self.paleta["bg"]))
        paso = 24
        left = int(rect.left()) - (int(rect.left()) % paso)
        top = int(rect.top()) - (int(rect.top()) % paso)

        painter.setPen(QPen(QColor(self.paleta["line"]), 1.2))
        puntos = []
        x = left
        while x < rect.right():
            y = top
            while y < rect.bottom():
                puntos.append(QPointF(x, y))
                y += paso
            x += paso
        if puntos:
            painter.drawPoints(puntos)


class _SliderCapitulos(QSlider):
    """Slider de capítulos con clic exacto, tooltip al vuelo, teclado y marcas de sección."""

    def __init__(self, orientation: Qt.Orientation, parent=None):
        super().__init__(orientation, parent)
        self.setSingleStep(1)
        self.setPageStep(10)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self._marcas_bloque: List[int] = []
        self._tooltip_fn = None
        self._color_marca = "#8F6B3E"

    def establecer_marcas_bloque(self, marcas: List[int], color_hex: str = "#8F6B3E") -> None:
        self._marcas_bloque = [int(m) for m in (marcas or []) if int(m) > 1]
        self._color_marca = color_hex
        self.update()

    def establecer_tooltip_fn(self, fn) -> None:
        self._tooltip_fn = fn

    def _valor_en_pos(self, pos_x: float) -> int:
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        gr = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderGroove, self)
        hr = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self)
        span = max(1, gr.width() - hr.width())
        pos = int(pos_x) - gr.left() - hr.width() // 2
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), pos, span)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            val = self._valor_en_pos(event.position().x())
            self.setValue(val)
            if self._tooltip_fn is not None:
                QToolTip.showText(event.globalPosition().toPoint(), self._tooltip_fn(val), self)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._tooltip_fn is not None:
            val = self._valor_en_pos(event.position().x())
            QToolTip.showText(event.globalPosition().toPoint(), self._tooltip_fn(val), self)
        super().mouseMoveEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_PageUp:
            self.setValue(min(self.maximum(), self.value() + 10))
            event.accept()
            return
        if key == Qt.Key.Key_PageDown:
            self.setValue(max(self.minimum(), self.value() - 10))
            event.accept()
            return
        if key == Qt.Key.Key_Home:
            self.setValue(self.minimum())
            event.accept()
            return
        if key == Qt.Key.Key_End:
            self.setValue(self.maximum())
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._marcas_bloque or self.maximum() <= self.minimum():
            return
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        gr = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderGroove, self)
        hr = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self)
        span = max(1, gr.width() - hr.width())
        x0 = gr.left() + hr.width() / 2.0
        painter = QPainter(self)
        c = QColor(self._color_marca)
        c.setAlpha(170)
        painter.setPen(QPen(c, 1.5))
        for m in self._marcas_bloque:
            if self.minimum() <= m <= self.maximum():
                frac = (m - self.minimum()) / max(1, self.maximum() - self.minimum())
                px = x0 + frac * span
                painter.drawLine(QPointF(px, 2.0), QPointF(px, self.height() - 2.0))
        painter.end()


class _TiraAparicionesWidget(QWidget):
    """Tira compacta de segmentos (2-4 px) para > 30 capítulos con tooltip y clic."""

    def __init__(self, puntos: List[dict], paleta: dict, on_toggle, parent=None):
        super().__init__(parent)
        self._puntos = list(puntos or [])
        self._paleta = paleta
        self._on_toggle = on_toggle
        self.setFixedHeight(14)
        self.setMinimumWidth(160)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def _indice_en_x(self, pos_x: float) -> int:
        n = max(1, len(self._puntos))
        w = max(1.0, float(self.width()))
        idx = int((pos_x / w) * n)
        return max(0, min(n - 1, idx))

    def mouseMoveEvent(self, event):
        if self._puntos:
            idx = self._indice_en_x(event.position().x())
            pt = self._puntos[idx]
            suf_m = f" · manual: {pt['marca_manual']}" if pt.get("marca_manual") else ""
            txt = f"{pt['etiqueta']} · {pt['cantidad']} menciones{suf_m}\nClic para marcar/desmarcar"
            QToolTip.showText(event.globalPosition().toPoint(), txt, self)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._puntos and self._on_toggle:
            idx = self._indice_en_x(event.position().x())
            pt = self._puntos[idx]
            self._on_toggle(pt)
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, _event):
        n = len(self._puntos)
        if n <= 0:
            return
        painter = QPainter(self)
        w = float(self.width())
        h = float(self.height())
        paso = w / n
        seg_w = max(2.0, min(4.0, paso - 0.5))
        c_gold = QColor(self._paleta["gold"])
        c_line = QColor(self._paleta["line"])
        c_blue = QColor(self._paleta["blue"])
        for i, pt in enumerate(self._puntos):
            x = i * paso
            rect = QRectF(x, 2.0, min(seg_w, max(1.5, paso - 0.2)), h - 4.0)
            if pt.get("presente"):
                painter.fillRect(rect, c_gold)
                if pt.get("marca_manual"):
                    painter.setPen(QPen(c_blue, 1.0))
                    painter.drawRect(rect)
            else:
                painter.setPen(QPen(c_blue if pt.get("marca_manual") else c_line, 1.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(rect)
        painter.end()


class CharacterGraphView(QFrame):
    grafo_modificado = Signal()
    ir_a_mencion_capitulo = Signal(str, int)  # (cap_id, primera_pos)
    cronologia_cambiada = Signal(dict)
    ir_a_capitulo = Signal(str)
    salir_zen_solicitado = Signal()
    catalogos_modificados = Signal(dict)

    def __init__(self, tema: str | None = None, parent=None):
        super().__init__(parent)
        self.tema = tema or ThemeManager.instancia().tema_actual()
        self.paleta = obtener_paleta(self.tema)
        self.grafo = NarrativeGraph()

        self.capitulo_activo = 1
        self.capitulos_info: List[dict] = []
        self.personaje_seleccionado_id: Optional[str] = None
        self.zoom_pct = 100
        self._items_nodos: Dict[str, NodoPersonajeItem] = {}
        self._items_aristas: List[AristaRelacionItem] = []
        self._aros_leyenda: list[tuple[QLabel, str]] = []
        self._menciones_por_pj: dict[str, dict[str, dict]] = {}
        self._umbral_olvido: int = 3
        self._estructura_libro: str = "continua"
        self._modo_vista: str = "acumulado"
        self._cronologia_capitulos: dict = {}
        self._modo_zen: bool = False
        self._ficha_pre_zen: bool = True
        self._ficha_flotante_zen: bool = False
        self._catalogos: dict[str, list[dict]] = catalogos_por_defecto_fabrica()

        self.setObjectName("character_graph_view")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._inicializar_ui()
        self._aplicar_estilo()
        self.refrescar_grafo()
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def establecer_estructura_libro(self, estructura: str) -> None:
        est = "episodica" if str(estructura or "").lower() == "episodica" else "continua"
        self._estructura_libro = est
        if est == "episodica" and hasattr(self, "_btns_vista") and "capitulo" in self._btns_vista:
            self._seleccionar_modo_vista("capitulo")
        elif est == "continua" and hasattr(self, "_btns_vista") and "acumulado" in self._btns_vista:
            self._seleccionar_modo_vista("acumulado")

    def establecer_menciones(self, por_personaje: dict[str, dict[str, dict]], umbral_olvido: int = 3) -> None:
        self._menciones_por_pj = dict(por_personaje or {})
        self._umbral_olvido = max(2, int(umbral_olvido or 3))
        if not getattr(self, "_render_pendiente", False):
            self._actualizar_por_capitulo()

    def _resumen_personaje(self, pj: dict, estado_cap: str) -> dict:
        m_pj = self._menciones_por_pj.get(pj["id"], {})
        return resumir_apariciones_personaje(
            pj=pj,
            capitulos=self.capitulos_info,
            menciones_pj=m_pj,
            cap_activo_idx=max(0, self.capitulo_activo - 1),
            estado_vital_activo=estado_cap or "Vivo",
            umbral_olvido=self._umbral_olvido,
            estructura_libro=self._estructura_libro,
            catalogos_seccion=self._catalogos.get("seccion"),
        )

    def obtener_alertas_olvidados(self) -> list[dict]:
        """Devuelve alertas de personajes vivos olvidados (y desaparecidos informativos) en el capítulo activo."""
        alertas: list[dict] = []
        for pj in self.grafo.obtener_todos_los_personajes():
            estado_cap, _ = self.grafo.obtener_estado_en_capitulo(pj["id"], self.capitulo_activo)
            estado = estado_cap or pj.get("estado_vital") or "Vivo"
            if estado == "Fallecido":
                continue
            res = self._resumen_personaje(pj, estado)
            if not (res["olvidado"] or res["info_desaparecido"]):
                continue
            u_idx = res["ultima_idx"]
            etiq_u = self._etiq_cap(u_idx) if u_idx is not None else "—"
            alertas.append({
                "personaje_id": pj["id"],
                "nombre": pj["nombre"],
                "estado_vital": estado,
                "ultima_etiqueta": etiq_u,
                "hace_capitulos": res["hace_capitulos"],
                "es_rojo": estado == "Vivo" and res["hace_capitulos"] > 5,
                "solo_info": estado == "Desaparecido",
            })
        return alertas

    def _inicializar_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # Barra superior del grafo en 2 filas limpias (evita recortes a 1000-1280 px)
        barra = QFrame()
        self.barra_toolbar_grafo = barra
        barra.setObjectName("graph_toolbar")
        barra_v = QVBoxLayout(barra)
        barra_v.setContentsMargins(16, 6, 16, 6)
        barra_v.setSpacing(6)

        self.barra_principal_grafo = BarraConOverflow(spacing=10)
        fila_1 = self.barra_principal_grafo

        lbl_tit = QLabel("Vínculos de personajes")
        lbl_tit.setObjectName("graph_titulo")
        fila_1.agregar_widget(lbl_tit, prioridad_ocultar=0)

        seg_sub = QFrame()
        seg_sub.setObjectName("seg_grupo")
        ls = QHBoxLayout(seg_sub)
        ls.setContentsMargins(2, 2, 2, 2)
        ls.setSpacing(2)
        self.btn_subvista_mapa = QPushButton("Mapa")
        self.btn_subvista_mapa.setObjectName("graph_btn_vista")
        self.btn_subvista_mapa.setCheckable(True)
        self.btn_subvista_mapa.setChecked(True)
        self.btn_subvista_mapa.setFixedHeight(24)
        self.btn_subvista_mapa.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_subvista_timeline = QPushButton("Línea de tiempo")
        self.btn_subvista_timeline.setObjectName("graph_btn_vista")
        self.btn_subvista_timeline.setCheckable(True)
        self.btn_subvista_timeline.setFixedHeight(24)
        self.btn_subvista_timeline.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_subvista_mapa.clicked.connect(lambda: self._cambiar_subvista(0))
        self.btn_subvista_timeline.clicked.connect(lambda: self._cambiar_subvista(1))
        ls.addWidget(self.btn_subvista_mapa)
        ls.addWidget(self.btn_subvista_timeline)
        fila_1.agregar_widget(seg_sub, prioridad_ocultar=0)

        self.btn_nuevo_pj = QPushButton("Personaje")
        self.btn_nuevo_pj.setObjectName("graph_btn_accion")
        self.btn_nuevo_pj.setFixedHeight(28)
        self.btn_nuevo_pj.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nuevo_pj.setIcon(obtener_icono("ph.user-plus", color=self.paleta["blue"], tamano=14))
        self.btn_nuevo_pj.setIconSize(QSize(14, 14))
        self.btn_nuevo_pj.clicked.connect(self._agregar_personaje_dialogo)
        fila_1.agregar_widget(self.btn_nuevo_pj, prioridad_ocultar=0)

        self.btn_nueva_rel = QPushButton("Relación")
        self.btn_nueva_rel.setObjectName("graph_btn_accion")
        self.btn_nueva_rel.setFixedHeight(28)
        self.btn_nueva_rel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_nueva_rel.setIcon(obtener_icono("ph.arrow-right", color=self.paleta["blue"], tamano=14))
        self.btn_nueva_rel.setIconSize(QSize(14, 14))
        self.btn_nueva_rel.clicked.connect(self._agregar_relacion_dialogo)
        fila_1.agregar_widget(self.btn_nueva_rel, prioridad_ocultar=0)

        fila_1.agregar_stretch(1)

        leyenda_wrap = QWidget()
        leyenda_wrap.setMinimumWidth(0)
        self._leyenda_wrap = leyenda_wrap
        self.leyenda_roles_layout = QHBoxLayout(leyenda_wrap)
        self.leyenda_roles_layout.setContentsMargins(0, 0, 0, 0)
        self.leyenda_roles_layout.setSpacing(4)
        self._leyenda_roles_widgets: list[QWidget] = []
        self._leyenda_roles_textos: list[QWidget] = []
        self._leyenda_mundo_widgets: list[QWidget] = []
        self._leyenda_fut_widget: QWidget | None = None
        self._btn_leyenda_mas: QToolButton | None = None
        self._reconstruir_leyenda_roles()

        def _poblar_leyenda(menu):
            sub = menu.addMenu("Leyenda del mapa")
            for r in self._catalogos.get("rol", []):
                a = sub.addAction(f"○ {r.get('nombre', '')}")
                a.setEnabled(False)
            sub.addSeparator()
            for cat, sym in (("Lugar", "▢"), ("Facción", "⬡"), ("Objeto", "◇")):
                a_cat = sub.addAction(f"{sym} {cat}")
                a_cat.setEnabled(False)
            sub.addSeparator()
            a_fut = sub.addAction("--- Aún no ocurre")
            a_fut.setEnabled(False)

        self._poblar_leyenda_fn = _poblar_leyenda
        fila_1._antes_recalcular = self._actualizar_leyenda_responsiva
        fila_1.agregar_widget(leyenda_wrap, prioridad_ocultar=1, poblar_menu=_poblar_leyenda, al_final=True)

        self.btn_ayuda_grafo = QPushButton("?")
        self.btn_ayuda_grafo.setObjectName("graph_btn_accion")
        self.btn_ayuda_grafo.setFixedSize(26, 26)
        self.btn_ayuda_grafo.setToolTip("Ayuda sobre el mapa de personajes")
        self.btn_ayuda_grafo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ayuda_grafo.clicked.connect(self._mostrar_ayuda_grafo)
        fila_1.agregar_widget(self.btn_ayuda_grafo, prioridad_ocultar=0, al_final=True)
        barra_v.addWidget(self.barra_principal_grafo)

        self.barra_filtros_grafo = BarraConOverflow(spacing=10)
        fila_2 = self.barra_filtros_grafo

        self.combo_filtro_categoria = QComboBox()
        self.combo_filtro_categoria.setFixedHeight(28)
        self.combo_filtro_categoria.setMinimumWidth(160)
        self.combo_filtro_categoria.addItem("Todas las categorías", "")
        for cat in CATEGORIAS_NODO:
            self.combo_filtro_categoria.addItem(cat, cat)
        self.combo_filtro_categoria.currentIndexChanged.connect(lambda _: self.refrescar_grafo())
        fila_2.agregar_widget(self.combo_filtro_categoria, prioridad_ocultar=2, etiqueta_menu="Categoría")

        self.chk_mostrar_mundo = QCheckBox("Mostrar mundo")
        self.chk_mostrar_mundo.setChecked(True)
        self.chk_mostrar_mundo.toggled.connect(lambda _: self.refrescar_grafo())
        fila_2.agregar_widget(self.chk_mostrar_mundo, prioridad_ocultar=3, etiqueta_menu="Mostrar mundo")

        # Modo de vista (Acumulado | Este capítulo | Reparto completo)
        seg_vista = QFrame()
        seg_vista.setObjectName("seg_grupo")
        lv = QHBoxLayout(seg_vista)
        lv.setContentsMargins(2, 2, 2, 2)
        lv.setSpacing(2)
        grp_vista = QButtonGroup(seg_vista)
        grp_vista.setExclusive(True)
        self._btns_vista: dict[str, QPushButton] = {}
        for txt_v, key_v in [("Acumulado", "acumulado"), ("Este capítulo", "capitulo"), ("Reparto completo", "todos")]:
            bv = QPushButton(txt_v)
            bv.setCheckable(True)
            bv.setFixedHeight(24)
            bv.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            if key_v == "acumulado":
                bv.setChecked(True)
            bv.clicked.connect(lambda _=False, k=key_v: self._seleccionar_modo_vista(k))
            grp_vista.addButton(bv)
            lv.addWidget(bv)
            self._btns_vista[key_v] = bv
        fila_2.agregar_widget(seg_vista, prioridad_ocultar=0)

        self.btn_reordenar = QPushButton("Reordenar")
        self.btn_reordenar.setObjectName("graph_btn_accion")
        self.btn_reordenar.setFixedHeight(28)
        self.btn_reordenar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_reordenar.clicked.connect(self._reordenar_visibles)
        fila_2.agregar_widget(self.btn_reordenar, prioridad_ocultar=4, etiqueta_menu="Reordenar")

        self.btn_filtro_olvidados = QPushButton("Olvidados (0)")
        self.btn_filtro_olvidados.setObjectName("graph_btn_accion")
        self.btn_filtro_olvidados.setCheckable(True)
        self.btn_filtro_olvidados.setFixedHeight(28)
        self.btn_filtro_olvidados.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_filtro_olvidados.setIcon(obtener_icono("ph.clock", color=self.paleta["gold"], tamano=14))
        self.btn_filtro_olvidados.setIconSize(QSize(14, 14))
        self.btn_filtro_olvidados.toggled.connect(lambda _: self._actualizar_por_capitulo())
        fila_2.agregar_widget(self.btn_filtro_olvidados, prioridad_ocultar=1, etiqueta_menu="Olvidados")

        self.btn_toggle_ficha = QPushButton("Detalle")
        self.btn_toggle_ficha.setObjectName("graph_btn_accion")
        self.btn_toggle_ficha.setCheckable(True)
        self.btn_toggle_ficha.setChecked(True)
        self.btn_toggle_ficha.setFixedHeight(28)
        self.btn_toggle_ficha.setToolTip("Mostrar u ocultar el panel de detalle")
        self.btn_toggle_ficha.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_toggle_ficha.setIcon(obtener_icono("ri.layout-right-line", color=self.paleta["muted"], tamano=14))
        self.btn_toggle_ficha.setIconSize(QSize(14, 14))
        self.btn_toggle_ficha.toggled.connect(self._on_toggle_ficha)
        fila_2.agregar_stretch(1)
        fila_2.agregar_widget(self.btn_toggle_ficha, prioridad_ocultar=1, etiqueta_menu="Panel de detalle", al_final=True)

        barra_v.addWidget(self.barra_filtros_grafo)
        raiz.addWidget(barra)

        # Cuerpo: Lienzo + Línea de tiempo a la izquierda, Ficha a la derecha en QSplitter
        self.splitter_grafo = QSplitter(Qt.Orientation.Horizontal)
        self.splitter_grafo.setChildrenCollapsible(False)

        panel_izq = QWidget()
        col_izq = QVBoxLayout(panel_izq)
        col_izq.setContentsMargins(0, 0, 0, 0)
        col_izq.setSpacing(0)

        # Contenedor del canvas + controles de zoom flotantes
        canvas_wrap = QFrame()
        canvas_wrap_layout = QVBoxLayout(canvas_wrap)
        canvas_wrap_layout.setContentsMargins(0, 0, 0, 0)

        self.scene = QGraphicsScene(0, 0, 900, 560)
        self.view = GraphCanvasView(
            self.scene,
            self.paleta,
            on_zoom_delta=self._cambiar_zoom,
            on_vista_movida=self._recalcular_scene_rect,
        )
        canvas_wrap_layout.addWidget(self.view)
        self.view.viewport().installEventFilter(self)
        self._grafo_movido_manualmente = False

        self.zoom_box = QFrame(canvas_wrap)
        self.zoom_box.setObjectName("graph_zoom_box")
        z_layout = QHBoxLayout(self.zoom_box)
        z_layout.setContentsMargins(4, 4, 4, 4)
        z_layout.setSpacing(4)

        btn_z_out = QPushButton("-")
        btn_z_out.setFixedSize(24, 24)
        btn_z_out.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_z_out.clicked.connect(lambda: self._cambiar_zoom(-15))
        z_layout.addWidget(btn_z_out)

        self.lbl_zoom = QLabel("100 %")
        self.lbl_zoom.setObjectName("graph_zoom_lbl")
        self.lbl_zoom.setMinimumWidth(42)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        z_layout.addWidget(self.lbl_zoom)

        btn_z_in = QPushButton("+")
        btn_z_in.setFixedSize(24, 24)
        btn_z_in.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_z_in.clicked.connect(lambda: self._cambiar_zoom(15))
        z_layout.addWidget(btn_z_in)

        btn_centrar = QPushButton("Centrar")
        btn_centrar.setFixedHeight(24)
        btn_centrar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_centrar.clicked.connect(self._centrar_grafo)
        z_layout.addWidget(btn_centrar)

        self.zoom_box.adjustSize()

        col_izq.addWidget(canvas_wrap, 1)

        # Línea de tiempo inferior (78 px, 2 filas: título + «Ir a…», y barra + etiquetas)
        timeline = QFrame()
        timeline.setObjectName("graph_timeline")
        timeline.setFixedHeight(78)
        tl_root = QVBoxLayout(timeline)
        tl_root.setContentsMargins(18, 6, 18, 6)
        tl_root.setSpacing(4)

        tl_top = QHBoxLayout()
        tl_top.setSpacing(10)
        lbl_cap_sub = QLabel("Capítulo activo:")
        lbl_cap_sub.setObjectName("graph_tl_sub")
        tl_top.addWidget(lbl_cap_sub)

        self.lbl_cap_activo = QLabel("Cap. I")
        self.lbl_cap_activo.setObjectName("graph_tl_titulo")
        self.lbl_cap_activo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        tl_top.addWidget(self.lbl_cap_activo, 1)

        self.combo_ir_a_capitulo = ComboCapitulo()
        self.combo_ir_a_capitulo.setObjectName("graph_ir_a_cap")
        self.combo_ir_a_capitulo.setFixedWidth(210)
        self.combo_ir_a_capitulo.capitulo_elegido.connect(self._ir_a_capitulo_desde_combo)
        self.input_ir_a_capitulo = self.combo_ir_a_capitulo.lineEdit()
        self.input_ir_a_capitulo.setPlaceholderText("Ir a… (nº o título)")
        self.input_ir_a_capitulo.setClearButtonEnabled(True)
        self.input_ir_a_capitulo.returnPressed.connect(self._ir_a_capitulo_enter)
        tl_top.addWidget(self.combo_ir_a_capitulo)
        tl_root.addLayout(tl_top)

        t_layout = QHBoxLayout()
        t_layout.setContentsMargins(0, 0, 0, 0)
        t_layout.setSpacing(10)

        self.btn_cap_prev = QPushButton()
        self.btn_cap_prev.setObjectName("graph_btn_tl")
        self.btn_cap_prev.setFixedSize(26, 26)
        self.btn_cap_prev.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cap_prev.setIcon(obtener_icono("ph.caret-left", color=self.paleta["text"], tamano=13))
        self.btn_cap_prev.clicked.connect(lambda: self._mover_capitulo(-1))
        t_layout.addWidget(self.btn_cap_prev)

        slider_col = QVBoxLayout()
        slider_col.setSpacing(2)

        self.slider_capitulo = _SliderCapitulos(Qt.Orientation.Horizontal)
        self.slider_capitulo.setObjectName("graph_slider")
        self.slider_capitulo.setRange(1, 1)
        self.slider_capitulo.setValue(1)
        self.slider_capitulo.establecer_tooltip_fn(self._tooltip_capitulo_pos)
        self.slider_capitulo.valueChanged.connect(self._on_slider_capitulo_cambiado)
        slider_col.addWidget(self.slider_capitulo)

        self.fila_romanos = QHBoxLayout()
        self.fila_romanos.setContentsMargins(4, 0, 4, 0)
        self._reconstruir_etiquetas_romanos(1)
        slider_col.addLayout(self.fila_romanos)

        t_layout.addLayout(slider_col, 1)

        self.btn_cap_next = QPushButton()
        self.btn_cap_next.setObjectName("graph_btn_tl")
        self.btn_cap_next.setFixedSize(26, 26)
        self.btn_cap_next.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cap_next.setIcon(obtener_icono("ph.caret-right", color=self.paleta["text"], tamano=13))
        self.btn_cap_next.clicked.connect(lambda: self._mover_capitulo(1))
        t_layout.addWidget(self.btn_cap_next)

        tl_root.addLayout(t_layout)
        col_izq.addWidget(timeline)
        self.splitter_grafo.addWidget(panel_izq)

        # Panel derecho: FICHA (ancho mínimo 220 px, inicial ~268 px)
        self.panel_ficha = QFrame()
        self.panel_ficha.setObjectName("graph_ficha")
        self.panel_ficha.setMinimumWidth(256)
        ficha_raiz = QVBoxLayout(self.panel_ficha)
        ficha_raiz.setContentsMargins(0, 0, 0, 0)
        ficha_raiz.setSpacing(0)

        ficha_hdr = QFrame()
        ficha_hdr.setObjectName("graph_ficha_hdr")
        hdr_layout = QVBoxLayout(ficha_hdr)
        hdr_layout.setContentsMargins(18, 16, 18, 14)
        hdr_layout.setSpacing(6)

        lbl_ficha = QLabel("FICHA")
        lbl_ficha.setObjectName("graph_ficha_sub")
        hdr_layout.addWidget(lbl_ficha)

        self.lbl_ficha_nombre = QLabel("—")
        self.lbl_ficha_nombre.setObjectName("graph_ficha_nombre")
        self.lbl_ficha_nombre.setWordWrap(True)
        hdr_layout.addWidget(self.lbl_ficha_nombre)

        self.lbl_ficha_rol = QLabel("Rol")
        self.lbl_ficha_rol.setObjectName("graph_ficha_rol")
        self.lbl_ficha_rol.setSizePolicy(self.lbl_ficha_rol.sizePolicy().horizontalPolicy(), self.lbl_ficha_rol.sizePolicy().verticalPolicy())
        hdr_layout.addWidget(self.lbl_ficha_rol, 0, Qt.AlignmentFlag.AlignLeft)
        ficha_raiz.addWidget(ficha_hdr)

        scroll_ficha = QScrollArea()
        scroll_ficha.setWidgetResizable(True)
        scroll_ficha.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_ficha.setFrameShape(QFrame.Shape.NoFrame)
        scroll_ficha.setObjectName("graph_ficha_scroll")

        cont_ficha = QWidget()
        cont_ficha.setObjectName("graph_ficha_contenido")
        cont_ficha.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        cont_layout = QVBoxLayout(cont_ficha)
        cont_layout.setContentsMargins(18, 14, 18, 14)
        cont_layout.setSpacing(12)

        self.lbl_estado_titulo = QLabel("Estado vital en Cap. I")
        self.lbl_estado_titulo.setObjectName("graph_ficha_campo")
        cont_layout.addWidget(self.lbl_estado_titulo)

        fila_vital = QHBoxLayout()
        fila_vital.setSpacing(4)
        self.btns_vital: Dict[str, QPushButton] = {}
        self._orden_estados_vital = ("Vivo", "Fallecido", "Desaparecido")
        _stretches_vital = {"Vivo": 2, "Fallecido": 3, "Desaparecido": 4}
        for estado in self._orden_estados_vital:
            b = QPushButton(estado)
            b.setObjectName(f"graph_btn_vital_{estado.lower()}")
            b.setProperty("class", "graph_btn_vital")
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            b.setMinimumWidth(0)
            b.setMinimumHeight(26)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda checked, est=estado: self._cambiar_estado_vital_slot(est))
            fila_vital.addWidget(b, _stretches_vital.get(estado, 1))
            self.btns_vital[estado] = b
        cont_layout.addLayout(fila_vital)

        self.lbl_vital_nota = QLabel("")
        self.lbl_vital_nota.setObjectName("graph_ficha_campo")
        self.lbl_vital_nota.hide()
        cont_layout.addWidget(self.lbl_vital_nota)

        self.chk_ficha_recurrente = QCheckBox("Personaje recurrente")
        self.chk_ficha_recurrente.setObjectName("graph_ficha_recurrente")
        self.chk_ficha_recurrente.setToolTip(
            "Si está desmarcado, no generará alertas de «Olvidado» cuando salga de escena."
        )
        self.chk_ficha_recurrente.toggled.connect(self._al_cambiar_recurrente_ficha)
        cont_layout.addWidget(self.chk_ficha_recurrente)

        self._ficha_campos: dict[str, tuple[QLabel, QLabel]] = {}
        self.lbl_ficha_aparicion = self._agregar_campo_ficha(cont_layout, "Primera aparición")
        self.lbl_ficha_ultima = self._agregar_campo_ficha(cont_layout, "Última aparición")
        self.lbl_ficha_ultima.setWordWrap(True)

        lbl_ap_tira = QLabel("Apariciones")
        lbl_ap_tira.setObjectName("graph_ficha_campo")
        cont_layout.addWidget(lbl_ap_tira)
        self.layout_apariciones = QHBoxLayout()
        self.layout_apariciones.setContentsMargins(0, 0, 0, 4)
        self.layout_apariciones.setSpacing(4)
        cont_layout.addLayout(self.layout_apariciones)

        self.layout_atributos_cat = QVBoxLayout()
        self.layout_atributos_cat.setSpacing(8)
        cont_layout.addLayout(self.layout_atributos_cat)

        self.lbl_ficha_alias = self._agregar_campo_ficha(cont_layout, "Alias", clave="alias")
        self.lbl_ficha_arquetipo = self._agregar_campo_ficha(cont_layout, "Arquetipo", clave="arquetipo")
        self.lbl_ficha_motivacion = self._agregar_campo_ficha(cont_layout, "Motivación", serif=True, clave="motivacion")
        self.lbl_ficha_miedo = self._agregar_campo_ficha(cont_layout, "Miedo", serif=True, clave="miedo")
        self.lbl_ficha_deseo = self._agregar_campo_ficha(cont_layout, "Deseo", serif=True, clave="deseo")
        self.lbl_ficha_defecto = self._agregar_campo_ficha(cont_layout, "Defecto", serif=True, clave="defecto")

        self.lbl_ficha_rasgos_titulo = QLabel("Rasgos")
        self.lbl_ficha_rasgos_titulo.setObjectName("graph_ficha_campo")
        cont_layout.addWidget(self.lbl_ficha_rasgos_titulo)
        self.cont_rasgos = QWidget()
        self.layout_rasgos = FlowLayout(self.cont_rasgos, margin=0, h_spacing=6, v_spacing=6)
        cont_layout.addWidget(self.cont_rasgos)

        lbl_rels = QLabel("Relaciones hasta Cap. I")
        lbl_rels.setObjectName("graph_ficha_campo")
        self.lbl_rels_titulo = lbl_rels
        cont_layout.addWidget(lbl_rels)

        self.layout_relaciones = QVBoxLayout()
        self.layout_relaciones.setSpacing(6)
        cont_layout.addLayout(self.layout_relaciones)

        self.lbl_ficha_notas = self._agregar_campo_ficha(cont_layout, "Notas de evolución", serif=True)
        cont_layout.addStretch(1)

        scroll_ficha.setWidget(cont_ficha)
        ficha_raiz.addWidget(scroll_ficha, 1)

        ficha_footer = QFrame()
        ficha_footer.setObjectName("graph_ficha_footer")
        ff_layout = QHBoxLayout(ficha_footer)
        ff_layout.setContentsMargins(18, 12, 18, 12)
        self.btn_editar_ficha = QPushButton("Editar ficha")
        self.btn_editar_ficha.setObjectName("graph_btn_editar")
        self.btn_editar_ficha.setFixedHeight(32)
        self.btn_editar_ficha.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_editar_ficha.setIcon(obtener_icono("ph.pencil-simple", color=self.paleta["gold"], tamano=14))
        self.btn_editar_ficha.clicked.connect(self._editar_personaje_actual)
        ff_layout.addWidget(self.btn_editar_ficha)
        ficha_raiz.addWidget(ficha_footer)

        self.splitter_grafo.addWidget(self.panel_ficha)
        self.splitter_grafo.setStretchFactor(0, 1)
        self.splitter_grafo.setStretchFactor(1, 0)
        settings = obtener_settings()
        tam_grafo = settings.value("ui/splitter_grafo")
        if isinstance(tam_grafo, list) and len(tam_grafo) == 2:
            self.splitter_grafo.setSizes([int(x) for x in tam_grafo])
        else:
            self.splitter_grafo.setSizes([820, 268])
        self.splitter_grafo.splitterMoved.connect(
            lambda: obtener_settings().setValue("ui/splitter_grafo", self.splitter_grafo.sizes())
        )
        self.stack_grafo_tl = QStackedWidget()
        self.stack_grafo_tl.addWidget(self.splitter_grafo)

        self.timeline_view = TimelineView(tema=self.tema)
        self.timeline_view.cronologia_cambiada.connect(self._on_cronologia_cambiada)
        self.timeline_view.crear_hito_solicitado.connect(self._crear_hito_en_capitulo)
        self.timeline_view.editar_hito_solicitado.connect(self._editar_hito_por_id)
        self.timeline_view.ir_a_capitulo_solicitado.connect(self.ir_a_capitulo.emit)
        self.stack_grafo_tl.addWidget(self.timeline_view)

        raiz.addWidget(self.stack_grafo_tl, 1)

    def _cambiar_subvista(self, idx: int):
        self.stack_grafo_tl.setCurrentIndex(idx)
        self.btn_subvista_mapa.setChecked(idx == 0)
        self.btn_subvista_timeline.setChecked(idx == 1)
        if idx == 1 and getattr(self, "_timeline_pendiente", False):
            self._timeline_pendiente = False
            self._refrescar_timeline()
        if hasattr(self, "barra_filtros_grafo"):
            self.barra_filtros_grafo.setVisible(idx == 0)
        if idx == 1:
            self._refrescar_timeline()

    def establecer_cronologia(self, cronologia: dict) -> None:
        self._cronologia_capitulos = dict(cronologia or {})
        self._refrescar_timeline()

    def _refrescar_timeline(self):
        if hasattr(self, "stack_grafo_tl") and self.stack_grafo_tl.currentIndex() != 1:
            self._timeline_pendiente = True
            return
        self._timeline_pendiente = False
        if hasattr(self, "timeline_view"):
            self.timeline_view.cargar_datos(
                self.capitulos_info,
                self.grafo.obtener_todos_los_personajes(),
                self._cronologia_capitulos,
                catalogos_seccion=self._catalogos.get("seccion"),
            )

    def _on_cronologia_cambiada(self, datos: dict):
        self._cronologia_capitulos = dict(datos or {})
        self.cronologia_cambiada.emit(self._cronologia_capitulos)

    def _crear_hito_en_capitulo(self, cap_id: str):
        dlg = _PersonajeDialog(
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
            catalogos_seccion=self._catalogos.get("seccion"),
        )
        dlg.combo_categoria.setCurrentText("Hito")
        if cap_id:
            pos = self.grafo.pos_capitulo(cap_id)
            idx_c = dlg.combo_aparicion.findData(pos)
            if idx_c >= 0:
                dlg.combo_aparicion.setCurrentIndex(idx_c)
        if dlg.exec():
            datos = dlg.obtener_datos()
            pos_ap = int(datos["primera_aparicion"])
            datos["primera_aparicion"] = self.grafo.id_capitulo_en_pos(pos_ap)
            nuevo_id = f"hito_{uuid.uuid4().hex[:8]}"
            self.grafo.agregar_personaje(id=nuevo_id, **datos)
            self._refrescar_timeline()
            self.grafo_modificado.emit()

    def _editar_hito_por_id(self, hito_id: str):
        h = self.grafo.obtener_personaje(hito_id)
        if not h:
            return
        h_dlg = dict(h)
        h_dlg["primera_aparicion"] = self.grafo.pos_capitulo(h.get("primera_aparicion", 1))
        dlg = _PersonajeDialog(
            personaje=h_dlg,
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
            catalogos_seccion=self._catalogos.get("seccion"),
        )
        if dlg.exec():
            if dlg.eliminar_solicitado:
                self.grafo.eliminar_personaje(hito_id)
            else:
                datos = dlg.obtener_datos()
                pos_ap = int(datos["primera_aparicion"])
                datos["primera_aparicion"] = self.grafo.id_capitulo_en_pos(pos_ap)
                self.grafo.actualizar_personaje(hito_id, **datos)
            self._refrescar_timeline()
            self.grafo_modificado.emit()

    def _agregar_campo_ficha(
        self,
        parent_layout: QVBoxLayout,
        titulo: str,
        serif: bool = False,
        clave: Optional[str] = None,
    ) -> QLabel:
        lbl_tit = QLabel(titulo)
        lbl_tit.setObjectName("graph_ficha_campo")
        parent_layout.addWidget(lbl_tit)

        lbl_val = QLabel("—")
        lbl_val.setObjectName("graph_ficha_valor_serif" if serif else "graph_ficha_valor")
        lbl_val.setWordWrap(True)
        parent_layout.addWidget(lbl_val)
        if clave:
            self._ficha_campos[clave] = (lbl_tit, lbl_val)
        return lbl_val

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._posicionar_zoom_box()
        self._posicionar_zen_ui()

    def _mostrar_ayuda_grafo(self):
        QMessageBox.information(
            self,
            "Ayuda · Mapa de personajes",
            "Crea personajes, lugares, facciones u objetos con «Personaje» y conéctalos con «Relación».\n\n"
            "• Formas en el mapa: Personaje (círculo según su rol), Lugar (cuadro azul), "
            "Facción (hexágono rojo) y Objeto (rombo dorado). Los Hitos se gestionan en Línea de tiempo.\n"
            "• Relaciones entre categorías: al pulsar «Relación», los tipos de vínculo se adaptan al par "
            "que conectas (p. ej. Vive en, Pertenece a, Posee). La línea discontinua (---) indica un elemento "
            "o vínculo que aún no ocurre en el capítulo activo.\n\n"
            "Usa la barra inferior para avanzar capítulo a capítulo y ver cómo cambian los vínculos "
            "y el estado (Vivo/Fallecido/Desaparecido o Existe/Destruido) en cada momento de la novela.",
        )

    def _crear_zen_barra_flotante(self):
        if hasattr(self, "_zen_barra_flotante"):
            return
        bar = QFrame(self)
        bar.setObjectName("graph_zen_bar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(6)
        self._zen_btns_vista: dict[str, QPushButton] = {}
        grp = QButtonGroup(bar)
        grp.setExclusive(True)
        for txt_v, key_v in [("Este capítulo", "capitulo"), ("Acumulado", "acumulado"), ("Reparto completo", "todos")]:
            b = QPushButton(txt_v)
            b.setCheckable(True)
            b.setChecked(self._modo_vista == key_v)
            b.setFixedHeight(26)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _=False, k=key_v: self._seleccionar_modo_vista(k))
            grp.addButton(b)
            lay.addWidget(b)
            self._zen_btns_vista[key_v] = b
        btn_salir = QPushButton("Salir del Modo Zen")
        btn_salir.setObjectName("graph_btn_accion")
        btn_salir.setFixedHeight(26)
        btn_salir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_salir.clicked.connect(self.salir_zen_solicitado.emit)
        lay.addWidget(btn_salir)
        bar.adjustSize()
        bar.hide()
        self._zen_barra_flotante = bar
        self.setMouseTracking(True)
        if hasattr(self, "view") and self.view.viewport():
            self.view.viewport().setMouseTracking(True)
            self.view.viewport().installEventFilter(self)

    def _posicionar_zen_ui(self):
        if hasattr(self, "_zen_barra_flotante"):
            b = self._zen_barra_flotante
            b.adjustSize()
            b.move(max(12, (self.width() - b.width()) // 2), 10)
            b.raise_()
        if self._modo_zen and self._ficha_flotante_zen and self.panel_ficha.isVisible():
            self.panel_ficha.setGeometry(
                max(12, self.width() - 280),
                12,
                268,
                max(260, self.height() - 86),
            )
            self.panel_ficha.raise_()

    def eventFilter(self, obj, event):
        if obj is self.view.viewport() and event.type() == QEvent.Type.Resize:
            self._posicionar_zoom_box()
        if self._modo_zen and hasattr(self, "_zen_barra_flotante") and event.type() == QEvent.Type.MouseMove:
            pt = event.position() if hasattr(event, "position") else None
            y_loc = pt.y() if pt is not None else 999
            if obj is self.view.viewport():
                y_loc = self.view.viewport().mapTo(self, pt.toPoint()).y() if pt is not None else 999
            if y_loc <= 36:
                self._posicionar_zen_ui()
                self._zen_barra_flotante.show()
                self._zen_barra_flotante.raise_()
            elif y_loc > self._zen_barra_flotante.y() + self._zen_barra_flotante.height() + 18:
                self._zen_barra_flotante.hide()
        return super().eventFilter(obj, event)

    def set_modo_zen(self, activo: bool) -> None:
        self._crear_zen_barra_flotante()
        self._modo_zen = bool(activo)
        if activo:
            self._ficha_pre_zen = self.panel_ficha.isVisible()
            self._ficha_flotante_zen = False
            self.barra_toolbar_grafo.hide()
            self.panel_ficha.hide()
            for k, b in self._zen_btns_vista.items():
                b.setChecked(k == self._modo_vista)
        else:
            self._zen_barra_flotante.hide()
            if self._ficha_flotante_zen or self.panel_ficha.parent() is self:
                self.splitter_grafo.addWidget(self.panel_ficha)
            self._ficha_flotante_zen = False
            self.barra_toolbar_grafo.show()
            self.panel_ficha.setVisible(self._ficha_pre_zen)
        self._posicionar_zoom_box()

    def _reajustar_tras_toggle_ficha(self) -> None:
        self._posicionar_zoom_box()
        if not getattr(self, "_grafo_movido_manualmente", False):
            self._centrar_grafo()

    def _on_toggle_ficha(self, visible: bool) -> None:
        self.panel_ficha.setVisible(bool(visible))
        if not visible:
            self._ficha_flotante_zen = False
        QTimer.singleShot(0, self._reajustar_tras_toggle_ficha)

    def cerrar_ficha_flotante_zen(self) -> bool:
        if self._modo_zen and self._ficha_flotante_zen and self.panel_ficha.isVisible():
            self.panel_ficha.hide()
            self._ficha_flotante_zen = False
            return True
        return False

    def _posicionar_zoom_box(self):
        if hasattr(self, "zoom_box") and self.view.viewport():
            parent_w = self.view.width()
            parent_h = self.view.height()
            self.zoom_box.move(
                max(10, parent_w - self.zoom_box.width() - 14),
                max(10, parent_h - self.zoom_box.height() - 14),
            )
            self.zoom_box.raise_()

    def _etiq_cap(self, idx_0: int) -> str:
        return etiqueta_capitulo_en_lista(
            self.capitulos_info,
            idx_0,
            self._catalogos.get("seccion") if hasattr(self, "_catalogos") else None,
        )

    def _tooltip_capitulo_pos(self, pos_1: int) -> str:
        idx = max(0, int(pos_1) - 1)
        etiq = self._etiq_cap(idx)
        if 0 <= idx < len(self.capitulos_info):
            tit = (self.capitulos_info[idx].get("titulo") or "").strip()
            if tit and _normalizar_comparacion(tit) != _normalizar_comparacion(etiq):
                return f"{etiq} · {tit}"
        return etiq

    def _actualizar_marcas_y_buscador(self) -> None:
        caps = self.capitulos_info or []
        marcas: list[int] = []
        items_busq: list[str] = []
        self._mapa_ir_a: dict[str, int] = {}
        prev_tipo = None
        prev_extra = False
        for i, c in enumerate(caps):
            pos = i + 1
            tipo = (c.get("tipo_seccion") or "capitulo").strip()
            tit = (c.get("titulo") or "").strip()
            es_extra = "extra" in tit.lower()
            if i > 0 and (tipo != prev_tipo or (es_extra and not prev_extra)):
                marcas.append(pos)
            prev_tipo = tipo
            prev_extra = es_extra

            etiq = self._etiq_cap(i)
            txt = f"{etiq} · {tit}" if tit and _normalizar_comparacion(tit) != _normalizar_comparacion(etiq) else etiq
            items_busq.append(txt)
            self._mapa_ir_a[txt.lower()] = pos

        if hasattr(self, "slider_capitulo"):
            self.slider_capitulo.establecer_marcas_bloque(marcas, self.paleta.get("gold", "#8F6B3E"))
        if hasattr(self, "combo_ir_a_capitulo"):
            self.combo_ir_a_capitulo.blockSignals(True)
            self.combo_ir_a_capitulo.clear()
            for i, txt in enumerate(items_busq):
                self.combo_ir_a_capitulo.addItem(txt, i + 1)
            self.combo_ir_a_capitulo.setCurrentIndex(-1)
            if self.input_ir_a_capitulo is not None:
                self.input_ir_a_capitulo.clear()
            self.combo_ir_a_capitulo.blockSignals(False)

    def _ir_a_capitulo_desde_combo(self, row: int) -> None:
        if 0 <= row < self.combo_ir_a_capitulo.count():
            pos = int(self.combo_ir_a_capitulo.itemData(row) or (row + 1))
            self.slider_capitulo.setValue(pos)
            if self.input_ir_a_capitulo is not None:
                self.input_ir_a_capitulo.clear()

    def _ir_a_capitulo_por_texto(self, texto: str) -> None:
        pos = getattr(self, "_mapa_ir_a", {}).get(str(texto or "").strip().lower())
        if pos is not None:
            self.slider_capitulo.setValue(pos)
            self.input_ir_a_capitulo.clear()

    def _ir_a_capitulo_enter(self) -> None:
        q = self.input_ir_a_capitulo.text().strip()
        if not q:
            return
        ql = q.lower()
        # 1. Coincidencia exacta por etiqueta o número de capítulo (ej. "67" -> Cap. 67)
        if q.isdigit():
            num_q = int(q)
            for i, c in enumerate(self.capitulos_info):
                etiq = self._etiq_cap(i).lower()
                if f" {num_q}" in etiq or etiq.endswith(str(num_q)):
                    self.slider_capitulo.setValue(i + 1)
                    self.input_ir_a_capitulo.clear()
                    return
            if 1 <= num_q <= self.slider_capitulo.maximum():
                self.slider_capitulo.setValue(num_q)
                self.input_ir_a_capitulo.clear()
                return
        # 2. Primera coincidencia parcial en título o etiqueta
        for txt_l, pos in getattr(self, "_mapa_ir_a", {}).items():
            if ql in txt_l:
                self.slider_capitulo.setValue(pos)
                self.input_ir_a_capitulo.clear()
                return

    def _reconstruir_etiquetas_romanos(self, max_cap: int):
        while self.fila_romanos.count():
            item = self.fila_romanos.takeAt(0)
            if item.widget():
                w = item.widget()
                w.hide()
                w.deleteLater()
        max_cap = max(1, max_cap)
        ancho_disp = max(280, self.slider_capitulo.width() if hasattr(self, "slider_capitulo") and self.slider_capitulo.width() > 60 else 720)
        max_etiqs = max(2, ancho_disp // 48)
        if max_cap <= max_etiqs:
            indices = list(range(1, max_cap + 1))
        else:
            paso = 10
            for cand in (2, 5, 10, 20, 25, 50, 100):
                if (max_cap // cand) + 2 <= max_etiqs:
                    paso = cand
                    break
            indices = [1]
            cur = paso
            while cur < max_cap:
                if cur > 1:
                    indices.append(cur)
                cur += paso
            if indices[-1] != max_cap:
                if (max_cap - indices[-1]) < max(2, paso // 3) and len(indices) > 2:
                    indices[-1] = max_cap
                else:
                    indices.append(max_cap)

        for pos, idx_r in enumerate(indices):
            etiq_r = self._etiq_cap(idx_r - 1)
            corto = "Pról." if etiq_r == "Prólogo" else ("Epíl." if etiq_r == "Epílogo" else etiq_r.replace("Cap. ", ""))
            btn_r = QPushButton(corto)
            btn_r.setObjectName("graph_tl_romano")
            btn_r.setFlat(True)
            btn_r.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_r.setStyleSheet("background: transparent; border: none; padding: 0 2px;")
            btn_r.clicked.connect(lambda _=False, pos_c=idx_r: self.slider_capitulo.setValue(pos_c))
            self.fila_romanos.addWidget(btn_r)
            if pos < len(indices) - 1:
                self.fila_romanos.addStretch(1)

    def cargar_datos(
        self,
        personajes: List[dict],
        relaciones: List[dict],
        capitulos: List[dict],
        diferir_render: bool = False,
    ):
        self.capitulos_info = capitulos or []
        self.grafo.establecer_orden_capitulos([c["id"] for c in self.capitulos_info if c.get("id")])
        max_cap = max(1, len(self.capitulos_info))
        self.slider_capitulo.blockSignals(True)
        self.slider_capitulo.setRange(1, max_cap)
        self.capitulo_activo = min(self.capitulo_activo, max_cap)
        self.slider_capitulo.setValue(self.capitulo_activo)
        self.slider_capitulo.blockSignals(False)

        self.grafo.limpiar()
        if personajes:
            for p in personajes:
                self.grafo.agregar_personaje(**p)
            for r in relaciones:
                self.grafo.agregar_relacion(**r)
            self.grafo.calcular_layout()

        todos = self.grafo.obtener_todos_los_personajes()
        if todos and (not self.personaje_seleccionado_id or not self.grafo.obtener_personaje(self.personaje_seleccionado_id)):
            self.personaje_seleccionado_id = todos[0]["id"]
        elif not todos:
            self.personaje_seleccionado_id = None

        if diferir_render:
            self._render_pendiente = True
            return

        self._render_pendiente = False
        self._reconstruir_etiquetas_romanos(max_cap)
        self._actualizar_marcas_y_buscador()
        self.refrescar_grafo()

    def actualizar_capitulos_info(self, capitulos: List[dict]):
        self.capitulos_info = capitulos or []
        self.grafo.establecer_orden_capitulos([c["id"] for c in self.capitulos_info if c.get("id")])
        max_cap = max(1, len(self.capitulos_info))
        self.slider_capitulo.blockSignals(True)
        self.slider_capitulo.setRange(1, max_cap)
        self.capitulo_activo = min(self.capitulo_activo, max_cap)
        self.slider_capitulo.setValue(self.capitulo_activo)
        self.slider_capitulo.blockSignals(False)
        self._reconstruir_etiquetas_romanos(max_cap)
        self._actualizar_marcas_y_buscador()
        self._actualizar_etiqueta_capitulo()

    def _actualizar_etiqueta_capitulo(self):
        cap_idx = self.capitulo_activo - 1
        etiq = self._etiq_cap(cap_idx)
        completo = etiq
        if 0 <= cap_idx < len(self.capitulos_info):
            tit = (self.capitulos_info[cap_idx].get("titulo") or "").strip()
            if tit and _normalizar_comparacion(tit) != _normalizar_comparacion(etiq):
                completo = f"{etiq}: {tit}"
        self.lbl_cap_activo.setToolTip(completo)
        ancho = max(220, self.lbl_cap_activo.width() if self.lbl_cap_activo.width() > 40 else 480)
        fm = QFontMetrics(self.lbl_cap_activo.font())
        self.lbl_cap_activo.setText(fm.elidedText(completo, Qt.TextElideMode.ElideRight, ancho))

    def _mover_capitulo(self, delta: int):
        nuevo = max(1, min(self.slider_capitulo.maximum(), self.capitulo_activo + delta))
        self.slider_capitulo.setValue(nuevo)

    def _on_slider_capitulo_cambiado(self, valor: int):
        self.capitulo_activo = valor
        if self._items_nodos:
            self._actualizar_por_capitulo()
        else:
            self.refrescar_grafo()

    def _cambiar_zoom(self, delta: int):
        nuevo = max(50, min(200, self.zoom_pct + delta))
        factor = nuevo / self.zoom_pct
        self.zoom_pct = nuevo
        self.view.scale(factor, factor)
        self.lbl_zoom.setText(f"{self.zoom_pct} %")

    def _recalcular_scene_rect(self):
        items_rect = self.scene.itemsBoundingRect()
        vp_rect = self.view.viewport().rect() if hasattr(self, "view") else QRectF(0, 0, 900, 560)
        base = QRectF(0, 0, max(900, vp_rect.width()), max(560, vp_rect.height()))
        rect = items_rect.adjusted(-400, -400, 400, 400).united(base) if not items_rect.isNull() else base
        self.scene.setSceneRect(rect)

    def _centrar_grafo(self):
        visibles = [item.sceneBoundingRect() for item in self._items_nodos.values() if item.isVisible()]
        if not visibles:
            self.view.resetTransform()
            self.zoom_pct = 100
            self.lbl_zoom.setText("100 %")
            return
        r_vis = visibles[0]
        for r in visibles[1:]:
            r_vis = r_vis.united(r)
        self.view.resetTransform()
        self.view.fitInView(r_vis.adjusted(-60, -60, 60, 60), Qt.AspectRatioMode.KeepAspectRatio)
        scale_x = self.view.transform().m11()
        if scale_x > 1.0:
            self.view.resetTransform()
            self.view.centerOn(r_vis.center())
            scale_x = 1.0
        self.zoom_pct = max(25, min(200, int(round(scale_x * 100))))
        self.lbl_zoom.setText(f"{self.zoom_pct} %")

    def _seleccionar_modo_vista(self, modo: str):
        if modo not in ("acumulado", "capitulo", "todos"):
            return
        self._modo_vista = modo
        if hasattr(self, "_btns_vista"):
            for k, btn in self._btns_vista.items():
                btn.blockSignals(True)
                btn.setChecked(k == modo)
                btn.blockSignals(False)
        if self._items_nodos:
            self._actualizar_por_capitulo()
        else:
            self.refrescar_grafo()

    def _reordenar_visibles(self):
        visibles_ids = [nid for nid, it in self._items_nodos.items() if it.isVisible()]
        if len(visibles_ids) < 2:
            self._centrar_grafo()
            return
        import networkx as nx
        sub = self.grafo.grafo.subgraph(visibles_ids)
        try:
            pos = nx.spring_layout(sub, seed=42, k=1.4)
        except ImportError:
            pos = nx.circular_layout(sub)
        for nid, (nx_x, nx_y) in pos.items():
            px = 450.0 + float(nx_x) * 320.0
            py = 280.0 + float(nx_y) * 200.0
            self.grafo.actualizar_personaje(nid, x=px, y=py)
            item = self._items_nodos.get(nid)
            if item is not None:
                item.setPos(px, py)
        self._recalcular_scene_rect()
        self._centrar_grafo()

    def _tiene_relacion_en_capitulo(self, nid: str, cap_pos: int) -> bool:
        for rel in self.grafo.obtener_todas_las_relaciones():
            if (rel.get("origen") == nid or rel.get("destino") == nid) and self.grafo._pos_arista(rel) == cap_pos:
                return True
        return False

    def _primera_aparicion_efectiva(self, n: dict) -> tuple[int, int | None, int]:
        pos_campo = self.grafo.pos_capitulo(n.get("primera_aparicion", 1))
        nid = n.get("id")
        pres_manual = n.get("presencia_manual") or {}
        incluir = {str(x) for x in (pres_manual.get("incluir") or [])}
        excluir = {str(x) for x in (pres_manual.get("excluir") or [])}
        m_pj = self._menciones_por_pj.get(nid, {}) if nid else {}
        pos_detect: int | None = None
        for idx, cap in enumerate(self.capitulos_info or []):
            cid = str(cap.get("id", "") or "")
            cant = int((m_pj.get(cid) or {}).get("cantidad", 0))
            if (cant > 0 or cid in incluir) and (cid not in excluir):
                pos_detect = idx + 1
                break
        pos_ef = min(pos_campo, pos_detect) if pos_detect is not None else pos_campo
        return pos_campo, pos_detect, pos_ef

    def _evaluar_visibilidad_nodo(self, n: dict, res_m: dict) -> tuple[bool, bool]:
        """Devuelve (visible, atenuado_acumulado) según categoría, filtro mundo y modo de vista."""
        cat = n.get("categoria") or "Personaje"
        if cat == "Hito":
            return False, False
        mostrar_mundo = self.chk_mostrar_mundo.isChecked() if hasattr(self, "chk_mostrar_mundo") else True
        if not mostrar_mundo and cat != "Personaje":
            return False, False
        cat_filtro = self.combo_filtro_categoria.currentData() if hasattr(self, "combo_filtro_categoria") else ""
        if cat_filtro and cat != cat_filtro:
            return False, False

        cap_idx = max(0, self.capitulo_activo - 1)
        puntos = res_m.get("puntos", [])
        pt = puntos[cap_idx] if 0 <= cap_idx < len(puntos) else {}
        presente = bool(pt.get("presente"))
        marca_manual = pt.get("marca_manual", "")

        if self._modo_vista == "todos":
            return True, False
        if self._modo_vista == "capitulo":
            if marca_manual == "excluir":
                return False, False
            if presente:
                return True, False
            nid = n.get("id")
            if nid and self._tiene_relacion_en_capitulo(nid, self.capitulo_activo):
                return True, False
            return False, False
        _, _, pos_ef = self._primera_aparicion_efectiva(n)
        visible_cap = pos_ef <= self.capitulo_activo
        if not visible_cap:
            return False, False
        return True, (not presente)

    def refrescar_grafo(self):
        self._render_pendiente = False
        self._actualizar_etiqueta_capitulo()
        self.scene.clear()
        self._items_nodos.clear()
        self._items_aristas.clear()

        todos_pjs = self.grafo.obtener_todos_los_personajes()
        if not todos_pjs:
            from src.core.theme_manager import fuente_interfaz

            vacio_item = self.scene.addText(
                "Aún no hay personajes. Crea el primero con «Personaje»",
                QFont(fuente_interfaz(), 11),
            )
            vacio_item.setDefaultTextColor(QColor(self.paleta["muted"]))
            rect_txt = vacio_item.boundingRect()
            vacio_item.setPos((900 - rect_txt.width()) / 2, (560 - rect_txt.height()) / 2)

        solo_olv = self.btn_filtro_olvidados.isChecked() if hasattr(self, "btn_filtro_olvidados") else False
        cont_olvidados = 0
        for n in todos_pjs:
            estado_cap, _ = self.grafo.obtener_estado_en_capitulo(n["id"], self.capitulo_activo)
            est = estado_cap or n.get("estado_vital") or "Vivo"
            n["_estado_cap"] = est
            rol_cat = buscar_rol_en_catalogo(self._catalogos.get("rol", []), n.get("rol", ""))
            n["_rol_color"] = (rol_cat.get("color") if rol_cat else None) or n.get("color", "green")
            res_m = self._resumen_personaje(n, est)
            n["_olvidado"] = res_m["olvidado"]
            n["_hace_capitulos"] = res_m["hace_capitulos"]
            if res_m["olvidado"]:
                cont_olvidados += 1
            n["_atenuado_olvido"] = bool(solo_olv and not res_m["olvidado"])
            visible, atenuado_acum = self._evaluar_visibilidad_nodo(n, res_m)
            n["_atenuado_acumulado"] = atenuado_acum
            item = NodoPersonajeItem(
                datos=n,
                paleta=self.paleta,
                on_seleccionado=self._seleccionar_personaje,
                on_movido=self._on_nodo_movido,
            )
            item.seleccionado = (n["id"] == self.personaje_seleccionado_id)
            item.setVisible(visible)
            self.scene.addItem(item)
            self._items_nodos[n["id"]] = item
        if hasattr(self, "btn_filtro_olvidados"):
            self.btn_filtro_olvidados.setText(f"Olvidados ({cont_olvidados})")

        self._reconstruir_aristas_activas()
        self._recalcular_scene_rect()
        self._actualizar_ficha()
        if self._modo_zen:
            self._ficha_flotante_zen = True
            self.panel_ficha.setParent(self)
            self.panel_ficha.show()
            self._posicionar_zen_ui()
        self._posicionar_zoom_box()
        self._refrescar_timeline()

    def _reconstruir_aristas_activas(self):
        for arista in self._items_aristas:
            self.scene.removeItem(arista)
        self._items_aristas.clear()
        for item in self._items_nodos.values():
            item.aristas.clear()

        _, aristas_activas, aristas_futuras = self.grafo.filtrar_por_capitulo(self.capitulo_activo)
        todas_aristas = [(a, False) for a in aristas_activas] + [(a, True) for a in aristas_futuras]
        pares_aristas = {(a["origen"], a["destino"]) for a, _ in todas_aristas}
        for arista_datos, es_futura in todas_aristas:
            u_item = self._items_nodos.get(arista_datos["origen"])
            v_item = self._items_nodos.get(arista_datos["destino"])
            if u_item and v_item and u_item.isVisible() and v_item.isVisible():
                cat_o = u_item.datos.get("categoria", "Personaje")
                cat_d = v_item.datos.get("categoria", "Personaje")
                vinc_cat = buscar_vinculo_en_catalogo(
                    self._catalogos.get("vinculo", []), arista_datos.get("tipo", ""), cat_o, cat_d
                )
                if vinc_cat is not None:
                    arista_datos["_dirigido"] = bool(vinc_cat.get("dirigido", True))
                    arista_datos["_estilo"] = str(vinc_cat.get("estilo", "continua"))
                destacada = (
                    not es_futura
                    and (arista_datos["origen"] == self.personaje_seleccionado_id or arista_datos["destino"] == self.personaje_seleccionado_id)
                )
                es_bidireccional = (arista_datos["destino"], arista_datos["origen"]) in pares_aristas
                curvatura = 26.0 if es_bidireccional else 0.0
                arista_item = AristaRelacionItem(
                    u_item, v_item, arista_datos, es_futura, destacada, self.paleta,
                    curvatura=curvatura, on_click=self._editar_relacion_dialogo,
                )
                u_item.aristas.append(arista_item)
                v_item.aristas.append(arista_item)
                self.scene.addItem(arista_item)
                self._items_aristas.append(arista_item)

    def _actualizar_por_capitulo(self):
        self._actualizar_etiqueta_capitulo()
        solo_olv = self.btn_filtro_olvidados.isChecked() if hasattr(self, "btn_filtro_olvidados") else False
        cont_olvidados = 0
        for nid, item in self._items_nodos.items():
            pj = self.grafo.obtener_personaje(nid)
            if not pj:
                continue
            estado_cap, _ = self.grafo.obtener_estado_en_capitulo(nid, self.capitulo_activo)
            est = estado_cap or pj.get("estado_vital") or "Vivo"
            item.datos["_estado_cap"] = est
            res_m = self._resumen_personaje(pj, est)
            item.datos["_olvidado"] = res_m["olvidado"]
            item.datos["_hace_capitulos"] = res_m["hace_capitulos"]
            visible, atenuado_acum = self._evaluar_visibilidad_nodo(pj, res_m)
            if res_m["olvidado"] and visible:
                cont_olvidados += 1
            item.datos["_atenuado_olvido"] = bool(solo_olv and not res_m["olvidado"])
            item.datos["_atenuado_acumulado"] = atenuado_acum
            item.setVisible(visible)
            item.update()
        if hasattr(self, "btn_filtro_olvidados"):
            self.btn_filtro_olvidados.setText(f"Olvidados ({cont_olvidados})")
        self._reconstruir_aristas_activas()
        self._recalcular_scene_rect()
        self._actualizar_ficha()
        if self._modo_zen:
            self._ficha_flotante_zen = True
            self.panel_ficha.setParent(self)
            self.panel_ficha.show()
            self._posicionar_zen_ui()

    def _seleccionar_personaje(self, id_personaje: str):
        self.personaje_seleccionado_id = id_personaje
        for nid, item in self._items_nodos.items():
            item.seleccionado = (nid == id_personaje)
            item.update()
            for arista in item.aristas:
                if not arista.futura:
                    arista.destacada = (
                        arista.datos["origen"] == id_personaje or arista.datos["destino"] == id_personaje
                    )
                    arista.update()
        self._actualizar_ficha()
        if self._modo_zen:
            self._ficha_flotante_zen = True
            self.panel_ficha.setParent(self)
            self.panel_ficha.show()
            self._posicionar_zen_ui()

    def _on_nodo_movido(self, id_personaje: str, x: float, y: float):
        self.grafo.actualizar_personaje(id_personaje, x=x, y=y)
        self._recalcular_scene_rect()
        self.grafo_modificado.emit()

    def _actualizar_ficha(self):
        etiq_cap = self._etiq_cap(self.capitulo_activo - 1)
        self.lbl_rels_titulo.setText(f"Relaciones hasta {etiq_cap}")

        while self.layout_relaciones.count():
            child = self.layout_relaciones.takeAt(0)
            if child.widget():
                w = child.widget()
                w.hide()
                w.deleteLater()

        while self.layout_atributos_cat.count():
            child = self.layout_atributos_cat.takeAt(0)
            if child.widget():
                w = child.widget()
                w.hide()
                w.deleteLater()

        pj = self.grafo.obtener_personaje(self.personaje_seleccionado_id) if self.personaje_seleccionado_id else None
        if not pj:
            self.lbl_estado_titulo.setText(f"Estado vital en {etiq_cap}")
            self.lbl_ficha_nombre.setText("Sin selección")
            self.lbl_ficha_rol.setText("—")
            self.chk_ficha_recurrente.setVisible(False)
            self.btn_editar_ficha.setEnabled(False)
            return

        self.btn_editar_ficha.setEnabled(True)
        cat = pj.get("categoria") or "Personaje"
        es_personaje = (cat == "Personaje")

        self.lbl_ficha_nombre.setText(pj["nombre"])
        color_hex = self.paleta.get(pj.get("color", "green"), self.paleta["green"])
        if es_personaje:
            self.lbl_ficha_rol.setText(pj.get("rol", "Aliado"))
            self.lbl_ficha_rol.setStyleSheet(
                f"border: 1px solid {color_hex}; color: {color_hex}; border-radius: 9px; padding: 2px 8px; font-size: 11px;"
            )
            self.lbl_ficha_rol.setVisible(True)
        else:
            self.lbl_ficha_rol.setVisible(False)

        self.lbl_estado_titulo.setText(f"Estado vital en {etiq_cap}" if es_personaje else f"Estado en {etiq_cap}")
        estados_cat = ESTADOS_POR_CATEGORIA.get(cat, ESTADOS_POR_CATEGORIA["Personaje"])
        self._mapa_estados_actual = dict(zip(self._orden_estados_vital, estados_cat))
        for clave_slot, btn in self.btns_vital.items():
            btn.setText(self._mapa_estados_actual[clave_slot])

        pos_campo, pos_detect, pos_ef = self._primera_aparicion_efectiva(pj)
        estado_vital, cap_cambio = self.grafo.obtener_estado_en_capitulo(pj["id"], self.capitulo_activo)
        if estado_vital is None and self.capitulo_activo >= pos_ef:
            estado_vital = pj.get("estado_vital") or estados_cat[0]
            cap_cambio = pos_ef
        if estado_vital is None:
            for btn in self.btns_vital.values():
                btn.setAutoExclusive(False)
                btn.setChecked(False)
                btn.setAutoExclusive(True)
            self.lbl_vital_nota.setText("No ha aparecido")
            self.lbl_vital_nota.show()
        else:
            for clave_slot, btn in self.btns_vital.items():
                etiqueta_slot = self._mapa_estados_actual[clave_slot]
                btn.setChecked(etiqueta_slot == estado_vital or clave_slot == estado_vital)

            if estado_vital not in ("Vivo", "Existente", "Activa", "Intacto") and cap_cambio:
                etiq_cambio = self._etiq_cap(cap_cambio - 1)
                self.lbl_vital_nota.setText(f"{estado_vital} desde {etiq_cambio}")
                self.lbl_vital_nota.show()
            else:
                self.lbl_vital_nota.hide()

        self.chk_ficha_recurrente.blockSignals(True)
        self.chk_ficha_recurrente.setVisible(es_personaje)
        self.chk_ficha_recurrente.setChecked(bool(pj.get("recurrente", True)))
        self.chk_ficha_recurrente.blockSignals(False)

        while self.layout_apariciones.count():
            child = self.layout_apariciones.takeAt(0)
            if child.widget():
                w = child.widget()
                w.hide()
                w.deleteLater()

        res_m = self._resumen_personaje(pj, estado_vital or pj.get("estado_vital") or estados_cat[0])
        if res_m["primera_idx"] is not None:
            self.lbl_ficha_aparicion.setText(self._etiq_cap(res_m["primera_idx"]))
        else:
            self.lbl_ficha_aparicion.setText(self._etiq_cap(pos_campo - 1))

        if pos_detect is not None and pos_detect < pos_campo:
            btn_usar = QPushButton(
                f"Se le nombra antes, en {self._etiq_cap(pos_detect - 1)} · Usar como primera aparición"
            )
            btn_usar.setObjectName("btn_usar_primera_ap")
            btn_usar.setFlat(True)
            btn_usar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_usar.setStyleSheet(
                f"text-align: left; border: none; padding: 0; background: transparent; "
                f"color: {self.paleta['dim']}; font-size: 11px; text-decoration: underline;"
            )
            btn_usar.clicked.connect(
                lambda _=False, pid=pj["id"], p_nueva=pos_detect: self._usar_deteccion_como_primera_aparicion(
                    pid, p_nueva
                )
            )
            self.layout_apariciones.addWidget(btn_usar)

        u_idx = res_m["ultima_idx"]
        if u_idx is None:
            self.lbl_ficha_ultima.setText("Aún no aparece en el texto")
            self.lbl_ficha_ultima.setStyleSheet(f"color: {self.paleta['dim']};")
        else:
            etiq_u = self._etiq_cap(u_idx)
            tit_u = (self.capitulos_info[u_idx].get("titulo") or "").strip() if 0 <= u_idx < len(self.capitulos_info) else ""
            nombre_cap_u = f"{etiq_u} · {tit_u}" if tit_u and _normalizar_comparacion(tit_u) != _normalizar_comparacion(etiq_u) else etiq_u
            hace = res_m["hace_capitulos"]
            if hace == 0:
                suf = "en este capítulo"
            elif hace == 1:
                suf = "hace 1 capítulo"
            else:
                suf = f"hace {hace} capítulos"
            self.lbl_ficha_ultima.setText(f"{nombre_cap_u} — {suf}")
            if hace <= 1:
                c_ult = self.paleta["green"]
            elif hace <= 5:
                c_ult = self.paleta["gold"]
            elif (estado_vital or "Vivo") == "Vivo":
                c_ult = self.paleta["red"]
            else:
                c_ult = self.paleta["dim"]
            self.lbl_ficha_ultima.setStyleSheet(f"color: {c_ult};")

        # Tira de apariciones por capítulo (clic alterna presencia manual en el capítulo)
        puntos = res_m["puntos"]
        if len(puntos) > 30:
            col_ap = QWidget()
            v_ap = QVBoxLayout(col_ap)
            v_ap.setContentsMargins(0, 0, 0, 0)
            v_ap.setSpacing(4)
            tira = _TiraAparicionesWidget(
                puntos,
                self.paleta,
                on_toggle=lambda pt, pid=pj["id"]: self._alternar_presencia_manual(
                    pid, pt["cap_id"], bool(pt.get("presente")), pt.get("marca_manual")
                ),
            )
            v_ap.addWidget(tira)
            n_pres = sum(1 for pt in puntos if pt.get("presente"))
            ult_txt = self._etiq_cap(u_idx) if u_idx is not None else "—"
            lbl_res = QLabel(f"Aparece en {n_pres} de {len(puntos)} capítulos · última: {ult_txt}")
            lbl_res.setWordWrap(True)
            lbl_res.setObjectName("graph_ficha_campo")
            lbl_res.setStyleSheet(f"color: {self.paleta['dim']}; font-size: 11px;")
            v_ap.addWidget(lbl_res)
            self.layout_apariciones.addWidget(col_ap, 1)
        else:
            for pt in puntos:
                cant = pt["cantidad"]
                presente_pt = bool(pt.get("presente", cant > 0))
                marca = pt.get("marca_manual")
                tam = 10 if cant >= 6 else (9 if cant >= 3 else 8)
                dot_btn = QPushButton()
                dot_btn.setFixedSize(tam, tam)
                dot_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                suf_manual = f" · manual: {marca}" if marca else ""
                dot_btn.setToolTip(
                    f"{pt['etiqueta']} · {cant} menciones{suf_manual}\nClic para marcar/desmarcar presencia"
                )
                borde_manual = f"1px solid {self.paleta['blue']}" if marca else "none"
                if presente_pt:
                    dot_btn.setStyleSheet(
                        f"background: {self.paleta['gold']}; border: {borde_manual}; border-radius: {tam // 2}px; padding: 0;"
                    )
                else:
                    c_borde = self.paleta["blue"] if marca else self.paleta["line"]
                    dot_btn.setStyleSheet(
                        f"background: transparent; border: 1px solid {c_borde}; border-radius: {tam // 2}px; padding: 0;"
                    )
                dot_btn.clicked.connect(
                    lambda _=False, pid=pj["id"], cid=pt["cap_id"], pres=presente_pt, m=marca: self._alternar_presencia_manual(
                        pid, cid, pres, m
                    )
                )
                self.layout_apariciones.addWidget(dot_btn)
            self.layout_apariciones.addStretch(1)

        for clave_c, (lbl_t, lbl_v) in self._ficha_campos.items():
            lbl_t.setVisible(es_personaje)
            lbl_v.setVisible(es_personaje)

        while self.layout_rasgos.count():
            child = self.layout_rasgos.takeAt(0)
            if child.widget():
                w = child.widget()
                w.hide()
                w.deleteLater()

        self.lbl_ficha_rasgos_titulo.setVisible(es_personaje)

        if es_personaje:
            atr_pj = pj.get("atributos") or {}
            self.lbl_ficha_alias.setText(alias_por_defecto(pj.get("nombre", ""), pj.get("alias", "")) or "—")
            self.lbl_ficha_arquetipo.setText(pj.get("arquetipo") or "—")
            self.lbl_ficha_motivacion.setText(pj.get("motivacion") or "—")
            self.lbl_ficha_miedo.setText(pj.get("miedo") or "—")
            self.lbl_ficha_deseo.setText((atr_pj.get("deseo") or "").strip() or "—")
            self.lbl_ficha_defecto.setText((atr_pj.get("defecto") or "").strip() or "—")
            rasgos_lista = [r.strip() for r in (atr_pj.get("rasgos") or "").split(",") if r.strip()]
            if not rasgos_lista:
                lbl_r_vacio = QLabel("—")
                lbl_r_vacio.setObjectName("graph_ficha_valor")
                self.layout_rasgos.addWidget(lbl_r_vacio)
            else:
                for r in rasgos_lista[:8]:
                    chip = QLabel(r)
                    chip.setObjectName("graph_ficha_chip")
                    chip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                    chip.setStyleSheet(
                        f"background: {self.paleta['hover']}; color: {self.paleta['text']}; "
                        f"border: 1px solid {self.paleta['line']}; border-radius: 10px; "
                        f"padding: 2px 8px; font-size: 11px;"
                    )
                    self.layout_rasgos.addWidget(chip)
        else:
            atr = pj.get("atributos") or {}
            if cat == "Lugar":
                campos_cat = [
                    ("Tipo", atr.get("tipo")),
                    ("Descripción", atr.get("descripcion")),
                    ("Dentro de", atr.get("dentro_de")),
                    ("Época", atr.get("epoca")),
                ]
            elif cat == "Facción":
                campos_cat = [
                    ("Objetivo", atr.get("objetivo")),
                    ("Ideología", atr.get("ideologia")),
                    ("Líder", atr.get("lider")),
                    ("Descripción", atr.get("descripcion")),
                ]
            elif cat == "Objeto":
                campos_cat = [
                    ("Descripción", atr.get("descripcion")),
                    ("Origen", atr.get("origen")),
                    ("Poder o uso", atr.get("poder_uso")),
                ]
            else:
                campos_cat = []
            for tit_c, val_c in campos_cat:
                lbl_val = self._agregar_campo_ficha(self.layout_atributos_cat, tit_c)
                lbl_val.setText((val_c or "").strip() or "—")

        self.lbl_ficha_notas.setText(pj.get("notas") or "—")

        conexiones = self.grafo.obtener_conexiones_personaje(pj["id"], self.capitulo_activo)
        if not conexiones:
            lbl_vacio = QLabel("Sin vínculos todavía en este punto.")
            lbl_vacio.setObjectName("graph_ficha_vacio")
            self.layout_relaciones.addWidget(lbl_vacio)
        else:
            grupos_orden = (
                ("Personaje", "Personajes"),
                ("Lugar", "Lugares"),
                ("Objeto", "Objetos"),
                ("Facción", "Facciones"),
            )
            por_cat: Dict[str, List[dict]] = {}
            for c in conexiones:
                cat_otro = c.get("otro_categoria") or "Personaje"
                por_cat.setdefault(cat_otro, []).append(c)
            for cat_g, subtitulo in grupos_orden:
                lista_g = por_cat.get(cat_g, [])
                if not lista_g:
                    continue
                lbl_sub = QLabel(subtitulo)
                lbl_sub.setObjectName("graph_ficha_grupo_rel")
                lbl_sub.setStyleSheet(
                    f"color: {self.paleta['dim']}; font-size: 11px; font-weight: 600; margin-top: 4px;"
                )
                self.layout_relaciones.addWidget(lbl_sub)
                for c in lista_g:
                    fila = QPushButton()
                    fila.setFlat(True)
                    fila.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                    fila.setToolTip("Haz clic para editar o eliminar este vínculo")
                    fila.setStyleSheet("text-align: left; border: none; padding: 2px 0; background: transparent;")
                    fl = QHBoxLayout(fila)
                    fl.setContentsMargins(0, 0, 0, 0)
                    fl.setSpacing(6)
                    dot = QLabel("●")
                    dot_c = _color_nodo_hex(
                        {
                            "categoria": cat_g,
                            "color": c.get("otro_color", "green"),
                            "rol": c.get("otro_rol", "Aliado"),
                        },
                        self.paleta,
                        self._catalogos.get("rol"),
                    )
                    dot.setStyleSheet(f"color: {dot_c}; font-size: 9px;")
                    fl.addWidget(dot)
                    nom = QLabel(c["otro_nombre"])
                    nom.setObjectName("graph_ficha_valor")
                    fl.addWidget(nom, 1)
                    pos_c = self.grafo.pos_capitulo(c.get("capitulo_id") or c["capitulo"])
                    etiq_c = self._etiq_cap(max(0, pos_c - 1))
                    corto_c = "Pról." if etiq_c == "Prólogo" else ("Epíl." if etiq_c == "Epílogo" else etiq_c)
                    det = QLabel(f"{c['tipo']} · {corto_c}")
                    det.setObjectName("graph_ficha_campo")
                    fl.addWidget(det)
                    if c.get("direccion") == "saliente":
                        rel_data = {
                            "id": c.get("id"),
                            "origen": pj["id"],
                            "destino": c["otro_id"],
                            "tipo": c["tipo"],
                            "capitulo": c["capitulo"],
                            "capitulo_id": c.get("capitulo_id", ""),
                            "fuerza": c.get("fuerza", 3),
                        }
                    else:
                        rel_data = {
                            "id": c.get("id"),
                            "origen": c["otro_id"],
                            "destino": pj["id"],
                            "tipo": c["tipo"],
                            "capitulo": c["capitulo"],
                            "capitulo_id": c.get("capitulo_id", ""),
                            "fuerza": c.get("fuerza", 3),
                        }
                    fila.clicked.connect(lambda _checked=False, d=rel_data: self._editar_relacion_dialogo(d))
                    self.layout_relaciones.addWidget(fila)

    def _usar_deteccion_como_primera_aparicion(self, pid: str, pos_nueva: int) -> None:
        self.grafo.actualizar_personaje(pid, primera_aparicion=self.grafo.id_capitulo_en_pos(pos_nueva))
        self.refrescar_grafo()
        self.grafo_modificado.emit()

    def _al_cambiar_recurrente_ficha(self, checked: bool):
        if not self.personaje_seleccionado_id:
            return
        self.grafo.actualizar_personaje(self.personaje_seleccionado_id, recurrente=bool(checked))
        self._actualizar_por_capitulo()
        self.grafo_modificado.emit()

    def _alternar_presencia_manual(
        self,
        pj_id: str,
        cap_id: str,
        presente_actual: bool,
        marca_actual: str,
    ):
        pj = self.grafo.obtener_personaje(pj_id)
        if not pj or not cap_id:
            return
        pres = dict(pj.get("presencia_manual") or {})
        incluir = [str(x) for x in (pres.get("incluir") or []) if str(x) != cap_id]
        excluir = [str(x) for x in (pres.get("excluir") or []) if str(x) != cap_id]
        if not marca_actual:
            if presente_actual:
                excluir.append(cap_id)
            else:
                incluir.append(cap_id)
        self.grafo.actualizar_personaje(
            pj_id,
            presencia_manual={"incluir": incluir, "excluir": excluir},
        )
        self._actualizar_por_capitulo()
        self.grafo_modificado.emit()

    def _cambiar_estado_vital_slot(self, clave_slot: str):
        mapa = getattr(self, "_mapa_estados_actual", None)
        estado = mapa.get(clave_slot, clave_slot) if mapa else clave_slot
        self._cambiar_estado_vital(estado)

    def _cambiar_estado_vital(self, estado: str):
        if not self.personaje_seleccionado_id:
            return
        self.grafo.establecer_estado_en_capitulo(self.personaje_seleccionado_id, self.capitulo_activo, estado)
        item = self._items_nodos.get(self.personaje_seleccionado_id)
        if item is not None:
            item.datos["_estado_cap"] = estado
            item.update()
            self._actualizar_ficha()
        if self._modo_zen:
            self._ficha_flotante_zen = True
            self.panel_ficha.setParent(self)
            self.panel_ficha.show()
            self._posicionar_zen_ui()
        else:
            self._reconstruir_aristas_activas()
            self._refrescar_timeline()
        self.grafo_modificado.emit()

    def establecer_catalogos(self, catalogos: dict) -> None:
        from src.core.catalogos import normalizar_catalogos

        self._catalogos = normalizar_catalogos(catalogos)
        self._reconstruir_leyenda_roles()
        if not getattr(self, "_render_pendiente", False):
            self._reconstruir_etiquetas_romanos(self.slider_capitulo.maximum())
            self._actualizar_marcas_y_buscador()
            self._actualizar_etiqueta_capitulo()
            self.refrescar_grafo()

    def _reconstruir_leyenda_roles(self) -> None:
        if not hasattr(self, "leyenda_roles_layout"):
            return
        while self.leyenda_roles_layout.count():
            item = self.leyenda_roles_layout.takeAt(0)
            if item.widget():
                w = item.widget()
                w.hide()
                w.deleteLater()
        self._aros_leyenda.clear()
        self._leyenda_roles_widgets = []
        self._leyenda_roles_textos = []
        self._leyenda_mundo_widgets = []
        self._leyenda_fut_widget = None
        self._btn_leyenda_mas = None
        for r in self._catalogos.get("rol", []):
            nombre_r = str(r.get("nombre", "")).strip()
            color_spec = str(r.get("color", "gold"))
            if not nombre_r:
                continue
            aro = QLabel()
            aro.setFixedSize(10, 10)
            aro.setToolTip(nombre_r)
            col_hex = resolver_color_rol(color_spec, self.paleta)
            aro.setStyleSheet(
                f"background: transparent; border: 2px solid {col_hex}; border-radius: 5px;"
            )
            self._aros_leyenda.append((aro, color_spec))
            lbl = QLabel(nombre_r)
            lbl.setObjectName("graph_leyenda")
            self.leyenda_roles_layout.addWidget(aro)
            self.leyenda_roles_layout.addWidget(lbl)
            self.leyenda_roles_layout.addSpacing(2)
            self._leyenda_roles_widgets.extend([aro, lbl])
            self._leyenda_roles_textos.append(lbl)
        sep_cat = QLabel("·")
        sep_cat.setObjectName("graph_leyenda")
        self.leyenda_roles_layout.addWidget(sep_cat)
        self._leyenda_mundo_widgets.append(sep_cat)
        for cat_nombre, color_clave in (
            ("Lugar", "blue"),
            ("Facción", "red"),
            ("Objeto", "gold"),
        ):
            ico_lbl = QLabel()
            ico_lbl.setFixedSize(12, 12)
            ico_lbl.setToolTip(cat_nombre)
            col_cat = self.paleta.get(color_clave, "#8F6B3E")
            ico_lbl.setPixmap(_icono_categoria_nodo(cat_nombre, col_cat, size=12).pixmap(12, 12))
            lbl_cat = QLabel(cat_nombre)
            lbl_cat.setObjectName("graph_leyenda")
            self.leyenda_roles_layout.addWidget(ico_lbl)
            self.leyenda_roles_layout.addWidget(lbl_cat)
            self.leyenda_roles_layout.addSpacing(2)
            self._leyenda_mundo_widgets.extend([ico_lbl, lbl_cat])
        lbl_fut = QLabel("--- Aún no ocurre")
        lbl_fut.setObjectName("graph_leyenda")
        self.leyenda_roles_layout.addWidget(lbl_fut)
        self._leyenda_fut_widget = lbl_fut

        btn_mas_ley = QToolButton()
        btn_mas_ley.setObjectName("btn_overflow_mas")
        btn_mas_ley.setText("⋯")
        btn_mas_ley.setToolTip("Ver leyenda de categorías y vínculos")
        btn_mas_ley.setFixedSize(22, 22)
        btn_mas_ley.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_mas_ley.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu_ley = QMenu(btn_mas_ley)
        if hasattr(self, "_poblar_leyenda_fn"):
            menu_ley.aboutToShow.connect(lambda: (menu_ley.clear(), self._poblar_leyenda_fn(menu_ley)))
        btn_mas_ley.setMenu(menu_ley)
        btn_mas_ley.hide()
        self.leyenda_roles_layout.addWidget(btn_mas_ley)
        self._btn_leyenda_mas = btn_mas_ley

        if hasattr(self, "barra_principal_grafo"):
            self.barra_principal_grafo.actualizar_distribucion()

    def _actualizar_leyenda_responsiva(self, ancho_util: int) -> None:
        if ancho_util <= 0 or not hasattr(self, "_leyenda_wrap"):
            return
        lay_barra = self.barra_principal_grafo._layout
        esp = max(0, lay_barra.spacing())
        ancho_fijos = 12
        for i in range(lay_barra.count()):
            w = lay_barra.itemAt(i).widget()
            if w is None or w is self._leyenda_wrap or w is self.barra_principal_grafo.btn_mas:
                continue
            ancho_fijos += w.sizeHint().width() + esp
        disp = max(0, ancho_util - ancho_fijos)

        def _ancho_leyenda() -> int:
            self.leyenda_roles_layout.invalidate()
            self.leyenda_roles_layout.activate()
            return self.leyenda_roles_layout.sizeHint().width()

        # Nivel 0: leyenda completa (roles + mundo + "--- Aún no ocurre")
        for w in self._leyenda_roles_widgets:
            w.setVisible(True)
        for w in self._leyenda_mundo_widgets:
            w.setVisible(True)
        if self._leyenda_fut_widget is not None:
            self._leyenda_fut_widget.setVisible(True)
        if self._btn_leyenda_mas is not None:
            self._btn_leyenda_mas.setVisible(False)
        if _ancho_leyenda() <= disp:
            return

        # Nivel 0.5: roles + categorías de mundo (sin "--- Aún no ocurre")
        if self._leyenda_fut_widget is not None:
            self._leyenda_fut_widget.setVisible(False)
        if self._btn_leyenda_mas is not None:
            self._btn_leyenda_mas.setVisible(True)
        if _ancho_leyenda() <= disp:
            return

        # Nivel 1: solo roles (categorías de mundo al menú)
        for w in self._leyenda_mundo_widgets:
            w.setVisible(False)
        if _ancho_leyenda() <= disp:
            return

        # Nivel 2: solo símbolos con tooltip (sin texto de roles)
        for w in self._leyenda_roles_textos:
            w.setVisible(False)

    def _verificar_nuevo_tipo_vinculo(self, origen_id: str, destino_id: str, tipo_txt: str) -> None:
        po = self.grafo.obtener_personaje(origen_id) or {}
        pd = self.grafo.obtener_personaje(destino_id) or {}
        cat_o = po.get("categoria", "Personaje")
        cat_d = pd.get("categoria", "Personaje")
        existente = buscar_vinculo_en_catalogo(self._catalogos.get("vinculo", []), tipo_txt, cat_o, cat_d)
        if existente is not None and str(existente.get("nombre", "")).strip().lower() == tipo_txt.lower():
            return
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setWindowTitle("Nuevo tipo de vínculo")
        msg.setText(f"¿Añadir «{tipo_txt}» al catálogo de vínculos ({cat_o} → {cat_d}) de este libro?")
        btn_si = msg.addButton("Sí", QMessageBox.ButtonRole.YesRole)
        msg.addButton("No", QMessageBox.ButtonRole.NoRole)
        msg.setDefaultButton(btn_si)
        msg.exec()
        if msg.clickedButton() == btn_si:
            self._catalogos.setdefault("vinculo", []).append({
                "clave": f"{cat_o}|{cat_d}|{tipo_txt}",
                "nombre": tipo_txt,
                "cat_origen": cat_o,
                "cat_destino": cat_d,
                "dirigido": True,
                "estilo": "continua",
            })
            self.catalogos_modificados.emit(self._catalogos)

    def _agregar_personaje_dialogo(self):
        dlg = _PersonajeDialog(
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
            roles_catalogo=self._catalogos.get("rol"),
            catalogos_seccion=self._catalogos.get("seccion"),
        )
        if dlg.exec():
            datos = dlg.obtener_datos()
            pos_ap = int(datos["primera_aparicion"])
            datos["primera_aparicion"] = self.grafo.id_capitulo_en_pos(pos_ap)
            nuevo_id = f"pj_{uuid.uuid4().hex[:8]}"
            self.grafo.agregar_personaje(id=nuevo_id, **datos)
            self.grafo.calcular_layout()
            self.personaje_seleccionado_id = nuevo_id
            if pos_ap > self.capitulo_activo:
                self.slider_capitulo.setValue(pos_ap)
            else:
                self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _editar_personaje_actual(self):
        if not self.personaje_seleccionado_id:
            return
        pj = self.grafo.obtener_personaje(self.personaje_seleccionado_id)
        if not pj:
            return
        pj_dlg = dict(pj)
        pj_dlg["primera_aparicion"] = self.grafo.pos_capitulo(pj.get("primera_aparicion", 1))
        dlg = _PersonajeDialog(
            personaje=pj_dlg,
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
            roles_catalogo=self._catalogos.get("rol"),
            catalogos_seccion=self._catalogos.get("seccion"),
        )
        if dlg.exec():
            if dlg.eliminar_solicitado:
                resp = QMessageBox.question(
                    self,
                    "Eliminar personaje",
                    f"¿Eliminar a «{pj.get('nombre', 'este personaje')}» y todas sus relaciones?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if resp != QMessageBox.StandardButton.Yes:
                    return
                self.grafo.eliminar_personaje(pj["id"])
                todos = self.grafo.obtener_todos_los_personajes()
                self.personaje_seleccionado_id = todos[0]["id"] if todos else None
            else:
                datos = dlg.obtener_datos()
                datos["primera_aparicion"] = self.grafo.id_capitulo_en_pos(int(datos["primera_aparicion"]))
                self.grafo.actualizar_personaje(pj["id"], **datos)
            self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _agregar_relacion_dialogo(self):
        todos = [p for p in self.grafo.obtener_todos_los_personajes() if (p.get("categoria") or "Personaje") != "Hito"]
        if len(todos) < 2:
            QMessageBox.information(
                self,
                "Relación",
                "Necesitas al menos dos elementos (sin contar hitos) para crear un vínculo.",
            )
            return
        dlg = _RelacionDialog(
            todos,
            capitulo_actual=self.slider_capitulo.value() or self.capitulo_activo,
            max_cap=self.slider_capitulo.maximum(),
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
            vinculos_catalogo=self._catalogos.get("vinculo"),
            nodo_inicial_id=self.personaje_seleccionado_id,
            roles_catalogo=self._catalogos.get("rol"),
            catalogos_seccion=self._catalogos.get("seccion"),
        )
        if dlg.exec():
            d = dlg.obtener_datos()
            self._verificar_nuevo_tipo_vinculo(d["origen"], d["destino"], d["tipo"])
            d["capitulo_id"] = self.grafo.id_capitulo_en_pos(d["capitulo"])
            self.grafo.agregar_relacion(**d)
            self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _editar_relacion_dialogo(self, relacion: dict):
        todos = self.grafo.obtener_todos_los_personajes()
        if len(todos) < 2:
            return
        dlg = _RelacionDialog(
            todos,
            capitulo_actual=self.slider_capitulo.value() or self.capitulo_activo,
            max_cap=self.slider_capitulo.maximum(),
            relacion=relacion,
            tema=self.tema,
            parent=self,
            capitulos_info=self.capitulos_info,
            vinculos_catalogo=self._catalogos.get("vinculo"),
            roles_catalogo=self._catalogos.get("rol"),
            catalogos_seccion=self._catalogos.get("seccion"),
        )
        if dlg.exec():
            rel_id = relacion.get("id")
            if dlg.eliminar_solicitado:
                self.grafo.eliminar_relacion(relacion["origen"], relacion["destino"], rel_id=rel_id)
            else:
                d = dlg.obtener_datos()
                self._verificar_nuevo_tipo_vinculo(d["origen"], d["destino"], d["tipo"])
                d["id"] = rel_id
                d["capitulo_id"] = self.grafo.id_capitulo_en_pos(d["capitulo"])
                self.grafo.agregar_relacion(**d)
            self.refrescar_grafo()
            self.grafo_modificado.emit()

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", self.tema)
        self.paleta = dict(paleta)
        self.view.paleta = dict(paleta)
        self.scene.setBackgroundBrush(QBrush(QColor(self.paleta["bg"])))
        self.btn_nuevo_pj.setIcon(obtener_icono("ph.user-plus", color=self.paleta["blue"], tamano=14))
        self.btn_nueva_rel.setIcon(obtener_icono("ph.arrow-right", color=self.paleta["blue"], tamano=14))
        self.btn_cap_prev.setIcon(obtener_icono("ph.caret-left", color=self.paleta["text"], tamano=13))
        self.btn_cap_next.setIcon(obtener_icono("ph.caret-right", color=self.paleta["text"], tamano=13))
        self.btn_editar_ficha.setIcon(obtener_icono("ph.pencil-simple", color=self.paleta["gold"], tamano=14))
        for aro, color_key in self._aros_leyenda:
            aro.setStyleSheet(
                f"background: transparent; border: 2px solid {self.paleta[color_key]}; border-radius: 5px;"
            )
        self._aplicar_estilo()
        for item in self._items_nodos.values():
            item.paleta = dict(paleta)
            item.update()
        for arista in self._items_aristas:
            arista.paleta = dict(paleta)
            arista.update()
        self.view.viewport().update()

    def _aplicar_estilo(self):
        from src.core.theme_manager import fuente_interfaz

        t = self.paleta
        qss = f"""
            #character_graph_view {{
                background-color: {t['bg']};
            }}
            #graph_timeline, #graph_ficha {{
                background-color: {t['panel']};
            }}
            #graph_toolbar {{
                background-color: transparent;
                border-bottom: none;
            }}
            #graph_timeline {{
                border-top: 1px solid {t['line']};
            }}
            #graph_ficha {{
                border-left: 1px solid {t['line']};
            }}
            #graph_ficha_hdr {{
                border-bottom: 1px solid {t['line']};
            }}
            #graph_ficha_footer {{
                border-top: 1px solid {t['line']};
            }}
            #graph_ficha_scroll, #graph_ficha_contenido {{
                background-color: {t['panel']};
            }}
            #graph_titulo {{
                font-size: 13px;
                font-weight: 600;
                color: {t['head']};
                margin-right: 6px;
            }}
            #graph_btn_accion, #graph_btn_tl {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 10px;
                color: {t['blue']};
                font-size: 12px;
            }}
            #graph_btn_tl {{
                padding: 0px;
                color: {t['text']};
            }}
            #graph_btn_accion:hover, #graph_btn_tl:hover {{
                background-color: {t['hover']};
            }}
            #graph_btn_accion:checked {{
                background-color: {t['hover']};
                border-color: {t['gold']};
                color: {t['gold']};
                font-weight: 600;
            }}
            #seg_grupo {{
                background-color: {t['bg']};
                border: 1px solid {t['line']};
                border-radius: 5px;
            }}
            #seg_grupo QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 0 10px;
                color: {t['muted']};
                font-size: 11.5px;
            }}
            #seg_grupo QPushButton:hover {{
                color: {t['text']};
                background-color: {t['hover']};
            }}
            #seg_grupo QPushButton:checked {{
                background-color: {t['panel']};
                color: {t['head']};
                font-weight: 600;
            }}
            #graph_leyenda {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            #graph_zoom_box {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #graph_zoom_box QPushButton {{
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0 6px;
                color: {t['text']};
                font-size: 12px;
            }}
            #graph_zoom_box QPushButton:hover {{
                background-color: {t['hover']};
            }}
            #graph_zoom_lbl {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            #graph_tl_sub, #graph_ficha_sub, #graph_ficha_campo {{
                font-size: 11px;
                color: {t['muted']};
            }}
            #graph_tl_romano {{
                font-size: 10.5px;
                color: {t['dim']};
            }}
            #graph_slider::groove:horizontal {{
                height: 4px;
                background: {t['line']};
                border-radius: 2px;
            }}
            #graph_slider::sub-page:horizontal {{
                background: {t['gold']};
                border-radius: 2px;
            }}
            #graph_slider::handle:horizontal {{
                background: {t['gold']};
                border: none;
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }}
            #graph_ficha_sub {{
                font-weight: 600;
                letter-spacing: 1px;
            }}
            #graph_tl_titulo {{
                font-family: '{fuente_interfaz()}';
                font-size: 13.5px;
                font-weight: 600;
                color: {t['head']};
            }}
            #graph_ficha_nombre {{
                font-family: '{fuente_interfaz()}';
                font-size: 20px;
                font-weight: 600;
                color: {t['head']};
            }}
            #graph_ficha_valor {{
                font-size: 13px;
                color: {t['text']};
            }}
            #graph_ficha_valor_serif {{
                font-family: '{fuente_interfaz()}';
                font-size: 13px;
                color: {t['text']};
            }}
            #graph_ficha_vacio {{
                font-size: 12px;
                font-style: italic;
                color: {t['dim']};
            }}
            QPushButton[class="graph_btn_vital"] {{
                background: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 4px 2px;
                font-size: 10.5px;
                color: {t['muted']};
            }}
            #graph_btn_vital_vivo:checked {{
                background-color: {_rgba(t['green'], 0.20)};
                border-color: {t['green']};
                color: {t['green']};
                font-weight: 600;
            }}
            #graph_btn_vital_fallecido:checked {{
                background-color: {_rgba(t['red'], 0.20)};
                border-color: {t['red']};
                color: {t['red']};
                font-weight: 600;
            }}
            #graph_btn_vital_desaparecido:checked {{
                background-color: {_rgba(t['gold'], 0.20)};
                border-color: {t['gold']};
                color: {t['gold']};
                font-weight: 600;
            }}
            #graph_btn_editar {{
                background: transparent;
                border: 1px solid {t['gold']};
                border-radius: 4px;
                color: {t['gold']};
                font-size: 12.5px;
            }}
            #graph_btn_editar:hover {{
                background-color: {t['hover']};
            }}
            #graph_zen_bar {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #graph_zen_bar QPushButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 2px 8px;
                color: {t['text']};
                font-size: 12px;
            }}
            #graph_zen_bar QPushButton:checked {{
                background-color: {t['hover']};
                border-color: {t['gold']};
                color: {t['gold']};
                font-weight: 600;
            }}
        """
        self.setStyleSheet(qss)
        if hasattr(self, "barra_toolbar_grafo"):
            self.barra_toolbar_grafo.setStyleSheet(qss)
