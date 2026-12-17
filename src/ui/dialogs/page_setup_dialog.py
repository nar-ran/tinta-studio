import json
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QComboBox,
    QPushButton, QFrame, QRadioButton, QButtonGroup, QSpinBox, QInputDialog, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor

from src.core.theme_manager import obtener_paleta


PX_POR_MM = 680.0 / 210.0
RUTA_FORMATOS_USUARIO = Path.home() / ".tinta_studio" / "formatos_pagina.json"

FORMATOS_BASE = {
    "A4": {"nombre": "A4 (210 × 297 mm)", "ancho_mm": 210, "alto_mm": 297, "personalizado": False},
    "Carta": {"nombre": "Carta / Letter (216 × 279 mm)", "ancho_mm": 216, "alto_mm": 279, "personalizado": False},
    "Oficio": {"nombre": "Oficio / Legal (216 × 356 mm)", "ancho_mm": 216, "alto_mm": 356, "personalizado": False},
    "A5": {"nombre": "A5 (148 × 210 mm)", "ancho_mm": 148, "alto_mm": 210, "personalizado": False},
    "Media Carta": {"nombre": "Media Carta (140 × 216 mm)", "ancho_mm": 140, "alto_mm": 216, "personalizado": False},
}

MARGENES_BASE = {
    "Estrecho": (10, 10, 10, 10),
    "Normal": (16, 16, 16, 16),
    "Amplio": (25, 25, 25, 25),
}


def mm_a_px(mm: float) -> int:
    return max(1, round(mm * PX_POR_MM))


def cargar_formatos_usuario() -> dict:
    if not RUTA_FORMATOS_USUARIO.exists():
        return {}
    try:
        with open(RUTA_FORMATOS_USUARIO, "r", encoding="utf-8") as f:
            datos = json.load(f)
            if isinstance(datos, dict):
                return datos
    except Exception:
        pass
    return {}


def guardar_formatos_usuario(datos: dict):
    try:
        RUTA_FORMATOS_USUARIO.parent.mkdir(parents=True, exist_ok=True)
        with open(RUTA_FORMATOS_USUARIO, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def obtener_todos_los_formatos() -> dict:
    todos = dict(FORMATOS_BASE)
    for clave, info in cargar_formatos_usuario().items():
        if clave not in FORMATOS_BASE and isinstance(info, dict):
            w = int(info.get("ancho_mm", 210))
            h = int(info.get("alto_mm", 297))
            todos[clave] = {
                "nombre": f"{clave} ({w} × {h} mm)",
                "ancho_mm": w,
                "alto_mm": h,
                "personalizado": True,
            }
    return todos


class PageSetupDialog(QDialog):
    def __init__(self, config_actual: dict = None, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.paleta = obtener_paleta(tema)
        self._bloqueo_eventos = False

        cfg = config_actual or {}
        self._cfg_inicial = {
            "tamano": cfg.get("tamano", "A4"),
            "ancho_mm": int(cfg.get("ancho_mm", 210)),
            "alto_mm": int(cfg.get("alto_mm", 297)),
            "orientacion": cfg.get("orientacion", "vertical"),
            "margen_preset": cfg.get("margen_preset", "Normal"),
            "margen_sup_mm": int(cfg.get("margen_sup_mm", 16)),
            "margen_inf_mm": int(cfg.get("margen_inf_mm", 16)),
            "margen_izq_mm": int(cfg.get("margen_izq_mm", 16)),
            "margen_der_mm": int(cfg.get("margen_der_mm", 16)),
        }

        self.setWindowTitle("Configuración de página")
        self.setFixedWidth(430)
        self.setModal(True)

        self._inicializar_ui()
        self._aplicar_estilo()
        self._cargar_valores_iniciales()

    def _inicializar_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        lbl_titulo = QLabel("CONFIGURACIÓN DE PÁGINA")
        lbl_titulo.setObjectName("dialog_titulo")
        layout.addWidget(lbl_titulo)

        # Tamaño de papel + botones guardar/eliminar preset
        lbl_tamano = QLabel("Tamaño de papel")
        lbl_tamano.setObjectName("dialog_label")
        layout.addWidget(lbl_tamano)

        fila_tamano = QHBoxLayout()
        fila_tamano.setSpacing(6)
        self.combo_tamano = QComboBox()
        self.combo_tamano.setFixedHeight(32)
        self.combo_tamano.currentIndexChanged.connect(self._on_tamano_combo_cambiado)
        fila_tamano.addWidget(self.combo_tamano, 1)

        self.btn_guardar_tamano = QPushButton("+ Guardar")
        self.btn_guardar_tamano.setObjectName("btn_dialog_secundario")
        self.btn_guardar_tamano.setToolTip("Guardar tamaño personalizado como predefinido")
        self.btn_guardar_tamano.setFixedHeight(32)
        self.btn_guardar_tamano.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_guardar_tamano.clicked.connect(self._guardar_tamano_personalizado)
        fila_tamano.addWidget(self.btn_guardar_tamano)

        self.btn_eliminar_tamano = QPushButton("Eliminar")
        self.btn_eliminar_tamano.setObjectName("btn_dialog_secundario")
        self.btn_eliminar_tamano.setToolTip("Eliminar tamaño personalizado seleccionado")
        self.btn_eliminar_tamano.setFixedHeight(32)
        self.btn_eliminar_tamano.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_eliminar_tamano.clicked.connect(self._eliminar_tamano_personalizado)
        fila_tamano.addWidget(self.btn_eliminar_tamano)

        layout.addLayout(fila_tamano)

        # Ancho y alto en mm
        grid_dims = QGridLayout()
        grid_dims.setHorizontalSpacing(12)
        grid_dims.setVerticalSpacing(4)

        lbl_ancho = QLabel("Ancho (mm)")
        lbl_ancho.setObjectName("dialog_sublabel")
        lbl_alto = QLabel("Alto (mm)")
        lbl_alto.setObjectName("dialog_sublabel")
        grid_dims.addWidget(lbl_ancho, 0, 0)
        grid_dims.addWidget(lbl_alto, 0, 1)

        self.spin_ancho = QSpinBox()
        self.spin_ancho.setRange(50, 600)
        self.spin_ancho.setSuffix(" mm")
        self.spin_ancho.setFixedHeight(30)
        self.spin_ancho.valueChanged.connect(self._on_dimension_manual_cambiada)
        grid_dims.addWidget(self.spin_ancho, 1, 0)

        self.spin_alto = QSpinBox()
        self.spin_alto.setRange(50, 600)
        self.spin_alto.setSuffix(" mm")
        self.spin_alto.setFixedHeight(30)
        self.spin_alto.valueChanged.connect(self._on_dimension_manual_cambiada)
        grid_dims.addWidget(self.spin_alto, 1, 1)

        layout.addLayout(grid_dims)

        # Orientación
        lbl_orientacion = QLabel("Orientación")
        lbl_orientacion.setObjectName("dialog_label")
        layout.addWidget(lbl_orientacion)

        fila_orient = QHBoxLayout()
        fila_orient.setSpacing(16)
        self.grupo_orient = QButtonGroup(self)
        self.rb_vertical = QRadioButton("Vertical")
        self.rb_horizontal = QRadioButton("Horizontal")
        self.rb_vertical.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.rb_horizontal.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.grupo_orient.addButton(self.rb_vertical)
        self.grupo_orient.addButton(self.rb_horizontal)
        self.rb_vertical.toggled.connect(self._actualizar_resumen)
        fila_orient.addWidget(self.rb_vertical)
        fila_orient.addWidget(self.rb_horizontal)
        fila_orient.addStretch(1)
        layout.addLayout(fila_orient)

        # Márgenes
        lbl_margenes = QLabel("Márgenes (mm)")
        lbl_margenes.setObjectName("dialog_label")
        layout.addWidget(lbl_margenes)

        self.combo_margenes = QComboBox()
        self.combo_margenes.setFixedHeight(32)
        for nombre in list(MARGENES_BASE.keys()) + ["Personalizado"]:
            self.combo_margenes.addItem(nombre, nombre)
        self.combo_margenes.currentIndexChanged.connect(self._on_margen_combo_cambiado)
        layout.addWidget(self.combo_margenes)

        grid_margenes = QGridLayout()
        grid_margenes.setHorizontalSpacing(12)
        grid_margenes.setVerticalSpacing(6)

        self.spin_m_sup = self._crear_spin_margen()
        self.spin_m_inf = self._crear_spin_margen()
        self.spin_m_izq = self._crear_spin_margen()
        self.spin_m_der = self._crear_spin_margen()

        for row, (txt_a, spin_a, txt_b, spin_b) in enumerate([
            ("Superior", self.spin_m_sup, "Inferior", self.spin_m_inf),
            ("Izquierdo", self.spin_m_izq, "Derecho", self.spin_m_der),
        ]):
            la = QLabel(txt_a)
            la.setObjectName("dialog_sublabel")
            lb = QLabel(txt_b)
            lb.setObjectName("dialog_sublabel")
            grid_margenes.addWidget(la, row * 2, 0)
            grid_margenes.addWidget(lb, row * 2, 1)
            grid_margenes.addWidget(spin_a, row * 2 + 1, 0)
            grid_margenes.addWidget(spin_b, row * 2 + 1, 1)

        layout.addLayout(grid_margenes)

        # Resumen visual
        self.frame_resumen = QFrame()
        self.frame_resumen.setObjectName("dialog_resumen")
        res_layout = QVBoxLayout(self.frame_resumen)
        res_layout.setContentsMargins(12, 10, 12, 10)
        self.lbl_resumen = QLabel("")
        self.lbl_resumen.setObjectName("dialog_resumen_texto")
        res_layout.addWidget(self.lbl_resumen)
        layout.addWidget(self.frame_resumen)

        # Botones
        fila_btns = QHBoxLayout()
        fila_btns.addStretch(1)

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setObjectName("btn_dialog_cancelar")
        self.btn_cancelar.setFixedHeight(32)
        self.btn_cancelar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cancelar.clicked.connect(self.reject)
        fila_btns.addWidget(self.btn_cancelar)

        self.btn_aplicar = QPushButton("Aplicar")
        self.btn_aplicar.setObjectName("btn_dialog_aplicar")
        self.btn_aplicar.setFixedHeight(32)
        self.btn_aplicar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_aplicar.clicked.connect(self.accept)
        fila_btns.addWidget(self.btn_aplicar)

        layout.addLayout(fila_btns)

    def _crear_spin_margen(self) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(5, 80)
        spin.setSuffix(" mm")
        spin.setFixedHeight(30)
        spin.valueChanged.connect(self._on_margen_manual_cambiado)
        return spin

    def _poblar_combo_tamanos(self, seleccionar_clave: str = None):
        self._bloqueo_eventos = True
        self.combo_tamano.clear()
        self._formatos = obtener_todos_los_formatos()
        for clave, datos in self._formatos.items():
            self.combo_tamano.addItem(datos["nombre"], clave)
        self.combo_tamano.addItem("Personalizado", "Personalizado")

        clave_target = seleccionar_clave or "Personalizado"
        idx = self.combo_tamano.findData(clave_target)
        if idx < 0:
            idx = self.combo_tamano.findData("Personalizado")
        self.combo_tamano.setCurrentIndex(idx)
        self._bloqueo_eventos = False
        self._actualizar_botones_tamano()

    def _cargar_valores_iniciales(self):
        self._poblar_combo_tamanos(self._cfg_inicial["tamano"])
        self._bloqueo_eventos = True
        self.spin_ancho.setValue(self._cfg_inicial["ancho_mm"])
        self.spin_alto.setValue(self._cfg_inicial["alto_mm"])

        if self._cfg_inicial["orientacion"] == "horizontal":
            self.rb_horizontal.setChecked(True)
        else:
            self.rb_vertical.setChecked(True)

        idx_m = self.combo_margenes.findData(self._cfg_inicial["margen_preset"])
        if idx_m < 0:
            idx_m = self.combo_margenes.findData("Personalizado")
        self.combo_margenes.setCurrentIndex(idx_m)

        self.spin_m_sup.setValue(self._cfg_inicial["margen_sup_mm"])
        self.spin_m_inf.setValue(self._cfg_inicial["margen_inf_mm"])
        self.spin_m_izq.setValue(self._cfg_inicial["margen_izq_mm"])
        self.spin_m_der.setValue(self._cfg_inicial["margen_der_mm"])
        self._bloqueo_eventos = False

        self._actualizar_botones_tamano()
        self._actualizar_resumen()

    def _actualizar_botones_tamano(self):
        clave = self.combo_tamano.currentData()
        info = self._formatos.get(clave, {})
        self.btn_eliminar_tamano.setEnabled(bool(info.get("personalizado", False)))

    def _on_tamano_combo_cambiado(self):
        if self._bloqueo_eventos:
            return
        clave = self.combo_tamano.currentData()
        if clave in self._formatos:
            self._bloqueo_eventos = True
            self.spin_ancho.setValue(self._formatos[clave]["ancho_mm"])
            self.spin_alto.setValue(self._formatos[clave]["alto_mm"])
            self._bloqueo_eventos = False
        self._actualizar_botones_tamano()
        self._actualizar_resumen()

    def _on_dimension_manual_cambiada(self):
        if self._bloqueo_eventos:
            return
        self._bloqueo_eventos = True
        idx = self.combo_tamano.findData("Personalizado")
        if idx >= 0:
            self.combo_tamano.setCurrentIndex(idx)
        self._bloqueo_eventos = False
        self._actualizar_botones_tamano()
        self._actualizar_resumen()

    def _on_margen_combo_cambiado(self):
        if self._bloqueo_eventos:
            return
        preset = self.combo_margenes.currentData()
        if preset in MARGENES_BASE:
            sup, inf, izq, der = MARGENES_BASE[preset]
            self._bloqueo_eventos = True
            self.spin_m_sup.setValue(sup)
            self.spin_m_inf.setValue(inf)
            self.spin_m_izq.setValue(izq)
            self.spin_m_der.setValue(der)
            self._bloqueo_eventos = False
        self._actualizar_resumen()

    def _on_margen_manual_cambiado(self):
        if self._bloqueo_eventos:
            return
        self._bloqueo_eventos = True
        idx = self.combo_margenes.findData("Personalizado")
        if idx >= 0:
            self.combo_margenes.setCurrentIndex(idx)
        self._bloqueo_eventos = False
        self._actualizar_resumen()

    def _guardar_tamano_personalizado(self):
        nombre, ok = QInputDialog.getText(
            self,
            "Guardar tamaño de papel",
            "Nombre del formato (ej. Novela 6×9, Bolsillo):"
        )
        if not ok or not nombre.strip():
            return
        clave = nombre.strip()
        if clave in FORMATOS_BASE or clave == "Personalizado":
            QMessageBox.warning(self, "Nombre reservado", "Elige un nombre distinto a los formatos predefinidos.")
            return

        datos = cargar_formatos_usuario()
        datos[clave] = {
            "ancho_mm": self.spin_ancho.value(),
            "alto_mm": self.spin_alto.value(),
        }
        guardar_formatos_usuario(datos)
        self._poblar_combo_tamanos(clave)
        self._actualizar_resumen()

    def _eliminar_tamano_personalizado(self):
        clave = self.combo_tamano.currentData()
        info = self._formatos.get(clave, {})
        if not info.get("personalizado"):
            return
        datos = cargar_formatos_usuario()
        if clave in datos:
            del datos[clave]
            guardar_formatos_usuario(datos)
        self._poblar_combo_tamanos("Personalizado")
        self._actualizar_resumen()

    def _actualizar_resumen(self):
        clave = self.combo_tamano.currentData() or "Personalizado"
        orient = "horizontal" if self.rb_horizontal.isChecked() else "vertical"
        w_mm = self.spin_ancho.value()
        h_mm = self.spin_alto.value()
        w_px, h_px = mm_a_px(w_mm), mm_a_px(h_mm)
        if orient == "horizontal":
            w_px, h_px = h_px, w_px
        self.lbl_resumen.setText(
            f"Formato: {clave} ({w_mm} × {h_mm} mm) · {orient.capitalize()}\n"
            f"Márgenes: Sup {self.spin_m_sup.value()} · Inf {self.spin_m_inf.value()} · "
            f"Izq {self.spin_m_izq.value()} · Der {self.spin_m_der.value()} mm  ({w_px} × {h_px} px)"
        )

    def obtener_configuracion(self) -> dict:
        return {
            "tamano": self.combo_tamano.currentData() or "Personalizado",
            "ancho_mm": self.spin_ancho.value(),
            "alto_mm": self.spin_alto.value(),
            "orientacion": "horizontal" if self.rb_horizontal.isChecked() else "vertical",
            "margen_preset": self.combo_margenes.currentData() or "Personalizado",
            "margen_sup_mm": self.spin_m_sup.value(),
            "margen_inf_mm": self.spin_m_inf.value(),
            "margen_izq_mm": self.spin_m_izq.value(),
            "margen_der_mm": self.spin_m_der.value(),
        }

    def _aplicar_estilo(self):
        t = self.paleta
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {t['bg']};
                color: {t['text']};
                font-family: 'Segoe UI', system-ui, sans-serif;
            }}
            #dialog_titulo {{
                font-size: 11px;
                font-weight: 600;
                letter-spacing: 1px;
                color: {t['muted']};
            }}
            #dialog_label {{
                font-size: 12.5px;
                color: {t['head']};
                font-weight: 500;
            }}
            #dialog_sublabel {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            QComboBox, QSpinBox {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 8px;
                color: {t['head']};
                font-size: 12.5px;
            }}
            QComboBox:hover, QSpinBox:hover {{
                border-color: {t['gold']};
            }}
            QComboBox QAbstractItemView {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                color: {t['text']};
                selection-background-color: {t['hover']};
                selection-color: {t['head']};
            }}
            QRadioButton {{
                font-size: 13px;
                color: {t['text']};
                spacing: 6px;
            }}
            #dialog_resumen {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #dialog_resumen_texto {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            #btn_dialog_secundario, #btn_dialog_cancelar {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 12px;
                color: {t['text']};
                font-size: 12px;
            }}
            #btn_dialog_secundario:hover, #btn_dialog_cancelar:hover {{
                background-color: {t['hover']};
            }}
            #btn_dialog_secundario:disabled {{
                color: {t['dim']};
            }}
            #btn_dialog_aplicar {{
                background-color: {t['gold']};
                border: none;
                border-radius: 4px;
                padding: 0 16px;
                color: {t['on']};
                font-weight: 600;
                font-size: 12.5px;
            }}
            #btn_dialog_aplicar:hover {{
                background-color: {t['gold_hover']};
            }}
        """)
