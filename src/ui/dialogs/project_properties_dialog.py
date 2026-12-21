from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout,
    QLineEdit, QComboBox, QSpinBox, QFontComboBox, QPushButton, QLabel, QTabWidget, QWidget,
    QInputDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QFont

from src.core.theme_manager import ThemeManager, obtener_estilo_dialogos
from src.ui.widgets.catalogo_editor_widget import CatalogoEditorWidget

RANGOS_GENERO = {
    "Cuento": (1000, 7500, 5000),
    "Novela corta": (10000, 40000, 25000),
    "Novela": (50000, 90000, 60000),
    "Fantasía/Épica": (90000, None, 100000),
}


def evaluar_rango_genero(genero: str, palabras: int) -> str:
    """Devuelve si el manuscrito está por debajo, dentro o por encima del rango del género."""
    rango = RANGOS_GENERO.get(genero)
    if not rango:
        return ""
    min_p, max_p, _def = rango
    min_txt = f"{min_p:,}".replace(",", ".")
    if max_p is None:
        if palabras < min_p:
            return f"Por debajo del rango ({min_txt}+ pal.)"
        return f"Dentro del rango ({min_txt}+ pal.)"
    max_txt = f"{max_p:,}".replace(",", ".")
    if palabras < min_p:
        return f"Por debajo del rango ({min_txt}–{max_txt})"
    if palabras > max_p:
        return f"Por encima del rango ({min_txt}–{max_txt})"
    return f"Dentro del rango ({min_txt}–{max_txt})"


class ProjectPropertiesDialog(QDialog):
    """Diálogo para editar título, autor, género, meta y tipografía por defecto del proyecto."""

    def __init__(self, datos: dict, conteo_uso_fn=None, parent=None):
        super().__init__(parent)
        self.setObjectName("ProjectPropertiesDialog")
        self.setWindowTitle("Propiedades del proyecto")
        self.setMinimumWidth(500)
        self.setModal(True)
        self._conteo_uso_fn = conteo_uso_fn
        self._renombres_pendientes: list[tuple[str, dict, dict]] = []
        self._reemplazos_pendientes: list[tuple[str, str, str]] = []

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(20, 18, 20, 18)
        raiz.setSpacing(12)

        self.tabs = QTabWidget()
        pag_general = QWidget()
        lay_gen = QVBoxLayout(pag_general)
        lay_gen.setContentsMargins(8, 10, 8, 8)
        form = QFormLayout()
        form.setSpacing(8)

        self.input_titulo = QLineEdit(datos.get("titulo", ""))
        form.addRow("Título:", self.input_titulo)

        self.input_autor = QLineEdit(datos.get("autor", ""))
        form.addRow("Autor / seudónimo:", self.input_autor)

        self.combo_genero = QComboBox()
        self.combo_genero.setEditable(True)
        self.combo_genero.addItems(list(RANGOS_GENERO.keys()))
        gen_actual = datos.get("genero", "Novela")
        self.combo_genero.setCurrentText(gen_actual)
        self.combo_genero.currentTextChanged.connect(self._on_genero_cambiado)
        form.addRow("Género:", self.combo_genero)

        self.spin_meta = QSpinBox()
        self.spin_meta.setRange(100, 1000000)
        self.spin_meta.setSingleStep(1000)
        self.spin_meta.setValue(int(datos.get("meta", 60000)))
        form.addRow("Meta de palabras:", self.spin_meta)

        self.lbl_rango = QLabel("")
        form.addRow("", self.lbl_rango)

        from src.core.theme_manager import fuente_libro_predeterminada

        self.combo_fuente = QFontComboBox()
        self.combo_fuente.setCurrentFont(QFont(datos.get("fuente") or fuente_libro_predeterminada()))
        form.addRow("Fuente del libro:", self.combo_fuente)
        lbl_nota_fuente = QLabel("Se usa en todo el manuscrito, títulos incluidos, y al exportar.")
        pal_actual = ThemeManager.instancia().paleta_actual()
        lbl_nota_fuente.setStyleSheet(f"font-size: 11.5px; color: {pal_actual['muted']};")
        lbl_nota_fuente.setWordWrap(True)
        form.addRow("", lbl_nota_fuente)

        self.spin_tamano = QSpinBox()
        self.spin_tamano.setRange(8, 36)
        self.spin_tamano.setSuffix(" pt")
        self.spin_tamano.setValue(int(datos.get("tamano_fuente", 13)))
        form.addRow("Tamaño por defecto:", self.spin_tamano)

        self.combo_interlineado = QComboBox()
        self.combo_interlineado.addItems(["1.0", "1.5", "2.0"])
        lh = float(datos.get("interlineado", 1.5))
        self.combo_interlineado.setCurrentText(str(lh) if str(lh) in ("1.0", "1.5", "2.0") else "1.5")
        form.addRow("Interlineado por defecto:", self.combo_interlineado)

        self.combo_estructura = QComboBox()
        self.combo_estructura.addItem("Continua", "continua")
        self.combo_estructura.addItem("Episódica", "episodica")
        est_act = datos.get("estructura_libro", "continua") or "continua"
        idx_e = self.combo_estructura.findData(est_act)
        if idx_e >= 0:
            self.combo_estructura.setCurrentIndex(idx_e)
        self.combo_estructura.currentIndexChanged.connect(self._actualizar_hint_estructura)
        form.addRow("Estructura del libro:", self.combo_estructura)

        self.lbl_estructura_hint = QLabel("")
        self.lbl_estructura_hint.setWordWrap(True)
        form.addRow("", self.lbl_estructura_hint)

        lay_gen.addLayout(form)
        lay_gen.addStretch(1)
        self.tabs.addTab(pag_general, "General")

        self.catalogo_editor = CatalogoEditorWidget(
            catalogos=datos.get("catalogos"),
            on_renombrar=self._registrar_renombre,
            on_antes_borrar=self._resolver_borrado,
            conteo_uso_fn=conteo_uso_fn,
        )
        self.tabs.addTab(self.catalogo_editor, "Catálogos")
        raiz.addWidget(self.tabs, 1)

        fila_btns = QHBoxLayout()
        fila_btns.addStretch(1)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cancel)

        btn_ok = QPushButton("Guardar cambios")
        btn_ok.setObjectName("btn_primario")
        btn_ok.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_ok.clicked.connect(self.accept)
        fila_btns.addWidget(btn_ok)
        raiz.addLayout(fila_btns)

        self._actualizar_hint_rango(gen_actual)
        self._actualizar_hint_estructura()
        self.setStyleSheet(obtener_estilo_dialogos(ThemeManager.instancia().tema_actual()))
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.setStyleSheet(obtener_estilo_dialogos(paleta.get("id", ThemeManager.instancia().tema_actual())))

    def _on_genero_cambiado(self, genero: str):
        rango = RANGOS_GENERO.get(genero)
        if rango:
            self.spin_meta.setValue(rango[2])
        self._actualizar_hint_rango(genero)

    def _actualizar_hint_rango(self, genero: str):
        rango = RANGOS_GENERO.get(genero)
        if not rango:
            self.lbl_rango.setText("")
            return
        min_p, max_p, _ = rango
        min_txt = f"{min_p:,}".replace(",", ".")
        if max_p is None:
            self.lbl_rango.setText(f"Rango habitual: {min_txt}+ palabras")
        else:
            max_txt = f"{max_p:,}".replace(",", ".")
            self.lbl_rango.setText(f"Rango habitual: {min_txt}–{max_txt} palabras")

    def _actualizar_hint_estructura(self):
        if self.combo_estructura.currentData() == "episodica":
            self.lbl_estructura_hint.setText(
                "Episódica: el grafo muestra por defecto solo el capítulo activo y «Olvidados» avisa solo de recurrentes."
            )
        else:
            self.lbl_estructura_hint.setText(
                "Continua: el grafo acumula personajes y relaciones a lo largo de toda la historia."
            )

    def _registrar_renombre(self, tipo: str, viejo: dict, nuevo: dict) -> None:
        self._renombres_pendientes.append((tipo, viejo, nuevo))

    def _resolver_borrado(self, tipo: str, objetivo: dict, candidatos: list[dict]) -> tuple[bool, str | None]:
        if self._conteo_uso_fn is None:
            return True, None
        clave_obj = str(objetivo.get("clave") if tipo == "seccion" else objetivo.get("nombre", "")).strip()
        usos = int(self._conteo_uso_fn(tipo, clave_obj) or 0)
        if usos <= 0:
            return True, None
        opciones = [str(c.get("nombre", "")) for c in candidatos]
        destino, ok = QInputDialog.getItem(
            self,
            "Reasignar elementos en uso",
            f"Hay {usos} elemento(s) usando «{objetivo.get('nombre', '')}».\nElige a cuál reasignarlos:",
            opciones,
            0,
            False,
        )
        if not ok or not destino:
            return False, None
        idx = opciones.index(destino)
        cand = candidatos[idx]
        clave_dest = str(cand.get("clave") if tipo == "seccion" else cand.get("nombre", "")).strip()
        self._reemplazos_pendientes.append((tipo, clave_obj, clave_dest))
        return True, clave_dest

    def obtener_datos(self) -> dict:
        return {
            "titulo": self.input_titulo.text().strip() or "Sin título",
            "autor": self.input_autor.text().strip() or "Anónimo",
            "genero": self.combo_genero.currentText().strip() or "Novela",
            "meta": self.spin_meta.value(),
            "fuente": self.combo_fuente.currentFont().family(),
            "tamano_fuente": self.spin_tamano.value(),
            "interlineado": float(self.combo_interlineado.currentText()),
            "estructura_libro": self.combo_estructura.currentData() or "continua",
            "catalogos": self.catalogo_editor.obtener_catalogos(),
            "renombres_catalogo": list(self._renombres_pendientes),
            "reemplazos_catalogo": list(self._reemplazos_pendientes),
        }
