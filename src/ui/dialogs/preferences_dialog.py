from pathlib import Path
from typing import Callable, List, Optional, Tuple
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget, QFormLayout,
    QComboBox, QPushButton, QCheckBox, QLabel, QLineEdit, QFileDialog,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QFrame
)
from PySide6.QtCore import Signal, QSettings, Qt
from PySide6.QtGui import QCursor

from src.core.backup_service import (
    crear_respaldo,
    obtener_carpeta_respaldos_defecto,
    obtener_ultimo_respaldo,
)
from src.core.theme_manager import (
    PAPELES_COLORES,
    TEMAS,
    ThemeManager,
    obtener_estilo_dialogos,
)


class PreferencesDialog(QDialog):
    """Pantalla 05 · Preferencias globales con aplicación en caliente vía QSettings."""

    preferencias_aplicadas = Signal(dict)

    def __init__(
        self,
        ruta_proyecto: Optional[str] = None,
        carpeta_respaldos: Optional[str] = None,
        atajos_info: Optional[List[Tuple[str, str]]] = None,
        antes_de_respaldar: Optional[Callable[[], bool]] = None,
        tab_inicial: int = 0,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("PreferencesDialog")
        self.setWindowTitle("Preferencias")
        self.setMinimumSize(600, 480)
        self.ruta_proyecto = ruta_proyecto
        self.carpeta_respaldos = carpeta_respaldos or (
            str(obtener_carpeta_respaldos_defecto(ruta_proyecto)) if ruta_proyecto else ""
        )
        self.atajos_info = atajos_info or []
        self.antes_de_respaldar = antes_de_respaldar
        self._settings = QSettings("Tinta Studio", "TintaStudio")
        self._tm = ThemeManager.instancia()
        self._qss_custom = self._tm.qss_personalizado_path()

        self._inicializar_ui()
        self._cargar_valores()
        if 0 <= tab_inicial < self.tabs.count():
            self.tabs.setCurrentIndex(tab_inicial)
        self.setStyleSheet(obtener_estilo_dialogos(self._tm.tema_actual()))

    def _inicializar_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(16, 16, 16, 16)
        raiz.setSpacing(12)

        self.tabs = QTabWidget()
        tabs = self.tabs
        tabs.addTab(self._crear_tab_apariencia(), "Apariencia")
        tabs.addTab(self._crear_tab_inspector(), "Herramientas literarias")
        tabs.addTab(self._crear_tab_seguridad(), "Seguridad y respaldo")
        tabs.addTab(self._crear_tab_atajos(), "Atajos de teclado")
        raiz.addWidget(tabs, 1)

        fila_btns = QHBoxLayout()
        fila_btns.addStretch(1)
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cancelar)

        btn_aplicar = QPushButton("Aplicar")
        btn_aplicar.setObjectName("btn_primario")
        btn_aplicar.setProperty("variante", "primario")
        btn_aplicar.setFixedHeight(34)
        btn_aplicar.clicked.connect(self._aplicar)
        fila_btns.addWidget(btn_aplicar)
        raiz.addLayout(fila_btns)

    def _crear_tab_apariencia(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.combo_idioma = QComboBox()
        self.combo_idioma.addItem("Español", "es")
        self.combo_idioma.addItem("English (Próximamente)", "en")
        self.combo_idioma.setEnabled(False)
        self.combo_idioma.setToolTip("Próximamente")
        form.addRow("Idioma de la interfaz:", self.combo_idioma)

        self.combo_tema = QComboBox()
        for clave, datos in TEMAS.items():
            self.combo_tema.addItem(datos["nombre"], clave)
        self.combo_tema.hide()

        fila_tarjetas = QHBoxLayout()
        fila_tarjetas.setSpacing(8)
        self._tarjetas_tema: dict[str, QPushButton] = {}
        t_actual = self._tm.paleta_actual()
        for clave, datos in TEMAS.items():
            card = QPushButton(f"  {datos['nombre']}")
            card.setCheckable(True)
            card.setFixedHeight(44)
            card.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            card.setStyleSheet(
                f"QPushButton {{ background-color: {datos['panel']}; color: {datos['head']}; "
                f"border: 2px solid {datos['line']}; border-radius: 6px; padding: 6px 10px; font-weight: 600; }}"
                f"QPushButton:checked {{ border: 2px solid {datos['gold']}; }}"
            )
            card.clicked.connect(lambda _=False, k=clave: self._seleccionar_tema_tarjeta(k))
            self._tarjetas_tema[clave] = card
            fila_tarjetas.addWidget(card)
        self.combo_tema.currentIndexChanged.connect(self._sincronizar_tarjetas_tema)
        form.addRow("Tema de la interfaz:", fila_tarjetas)

        fila_qss = QHBoxLayout()
        self.lbl_qss = QLabel("Ninguno")
        fila_qss.addWidget(self.lbl_qss, 1)
        btn_qss = QPushButton("Importar tema (.qss)…")
        btn_qss.clicked.connect(self._importar_qss)
        fila_qss.addWidget(btn_qss)
        btn_limpiar_qss = QPushButton("Quitar")
        btn_limpiar_qss.clicked.connect(self._limpiar_qss)
        fila_qss.addWidget(btn_limpiar_qss)
        form.addRow("Hoja QSS adicional:", fila_qss)

        self.combo_papel = QComboBox()
        nombres_papel = {"marfil": "Marfil", "blanco": "Blanco", "sepia": "Sepia"}
        for k in PAPELES_COLORES:
            self.combo_papel.addItem(nombres_papel.get(k, k.title()), k)
        self.combo_papel.hide()

        fila_papel = QHBoxLayout()
        fila_papel.setSpacing(10)
        self._botones_papel: dict[str, QPushButton] = {}
        for k, color_hex in PAPELES_COLORES.items():
            btn_p = QPushButton()
            btn_p.setCheckable(True)
            btn_p.setFixedSize(28, 28)
            btn_p.setToolTip(f"{nombres_papel.get(k, k.title())} ({color_hex})")
            btn_p.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_p.setStyleSheet(
                f"QPushButton {{ background-color: {color_hex}; border: 2px solid {t_actual['line']}; border-radius: 14px; }}"
                f"QPushButton:checked {{ border: 3px solid {t_actual['gold']}; }}"
            )
            btn_p.clicked.connect(lambda _=False, key=k: self._seleccionar_papel_muestra(key))
            self._botones_papel[k] = btn_p
            fila_papel.addWidget(btn_p)
            lbl_p = QLabel(nombres_papel.get(k, k.title()))
            fila_papel.addWidget(lbl_p)
            fila_papel.addSpacing(8)
        fila_papel.addStretch(1)
        self.combo_papel.currentIndexChanged.connect(self._sincronizar_muestras_papel)
        form.addRow("Color del papel:", fila_papel)

        layout.addLayout(form)
        layout.addStretch(1)
        return w

    def _seleccionar_tema_tarjeta(self, clave: str):
        idx = self.combo_tema.findData(clave)
        if idx >= 0:
            self.combo_tema.setCurrentIndex(idx)

    def _sincronizar_tarjetas_tema(self):
        clave = self.combo_tema.currentData()
        for k, card in self._tarjetas_tema.items():
            card.setChecked(k == clave)

    def _seleccionar_papel_muestra(self, clave: str):
        idx = self.combo_papel.findData(clave)
        if idx >= 0:
            self.combo_papel.setCurrentIndex(idx)

    def _sincronizar_muestras_papel(self):
        clave = self.combo_papel.currentData()
        for k, btn in self._botones_papel.items():
            btn.setChecked(k == clave)

    def _crear_tab_inspector(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(8)
        t = self._tm.paleta_actual()

        self.chk_ritmo = QCheckBox("Índice de legibilidad (Ritmo)")
        self.chk_repeticiones = QCheckBox("Alertas de repeticiones")
        self.chk_sinonimos = QCheckBox("Sinónimos locales")
        self.chk_diario = QCheckBox("Diario y racha de escritura")
        self.chk_notas = QCheckBox("Notas de escena")

        herramientas = [
            (self.chk_ritmo, "Calcula la legibilidad Fernández Huerta del capítulo actual.", "Inspector derecho · Ritmo"),
            (self.chk_repeticiones, "Detecta palabras repetidas cercanas para evitar cacofonías.", "Inspector derecho · Repeticiones"),
            (self.chk_sinonimos, "Sugiere sinónimos al seleccionar una palabra en el editor.", "Inspector derecho · Sinónimos"),
            (self.chk_diario, "Registra palabras diarias, racha y franja horaria.", "Inspector derecho · Diario"),
            (self.chk_notas, "Block de apuntes específico de cada capítulo.", "Inspector derecho · Notas"),
        ]
        for chk, desc, ubic in herramientas:
            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background-color: {t['panel']}; border: 1px solid {t['line']}; border-radius: 6px; padding: 6px 10px; }}"
            )
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(4, 2, 4, 2)
            c_lay.setSpacing(2)
            c_lay.addWidget(chk)
            lbl_d = QLabel(f"{desc}  ·  Aparece en: {ubic}")
            lbl_d.setStyleSheet(f"border: none; color: {t['muted']}; font-size: 11px; padding-left: 20px;")
            lbl_d.setWordWrap(True)
            c_lay.addWidget(lbl_d)
            layout.addWidget(card)
        layout.addStretch(1)
        return w

    def _crear_tab_seguridad(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)

        fila_dir = QHBoxLayout()
        self.input_carpeta = QLineEdit(self.carpeta_respaldos)
        self.input_carpeta.setReadOnly(True)
        fila_dir.addWidget(self.input_carpeta, 1)
        btn_dir = QPushButton("Cambiar…")
        btn_dir.clicked.connect(self._elegir_carpeta)
        fila_dir.addWidget(btn_dir)
        form.addRow("Carpeta de respaldos:", fila_dir)

        self.combo_autoguardado = QComboBox()
        self.combo_autoguardado.addItem("Cada 3 segundos", 3000)
        self.combo_autoguardado.addItem("Al pausar la escritura (5 s)", 5000)
        self.combo_autoguardado.addItem("Cada minuto", 60000)
        form.addRow("Frecuencia de autoguardado:", self.combo_autoguardado)

        self.combo_respaldo_auto = QComboBox()
        self.combo_respaldo_auto.addItem("Al cerrar el proyecto", "cerrar")
        self.combo_respaldo_auto.addItem("Una vez al día", "diario")
        self.combo_respaldo_auto.addItem("Nunca", "nunca")
        form.addRow("Respaldo automático .zip:", self.combo_respaldo_auto)

        self.combo_copias = QComboBox()
        self.combo_copias.addItem("Conservar últimas 10", 10)
        self.combo_copias.addItem("Conservar últimas 30", 30)
        self.combo_copias.addItem("Conservar todas", 0)
        form.addRow("Copias a conservar:", self.combo_copias)

        self.lbl_ultimo_respaldo = QLabel("Último respaldo: —")
        form.addRow("Estado:", self.lbl_ultimo_respaldo)

        self.btn_respaldar_ahora = QPushButton("Crear respaldo .zip ahora")
        self.btn_respaldar_ahora.setProperty("variante", "accion")
        self.btn_respaldar_ahora.setFixedHeight(34)
        self.btn_respaldar_ahora.setEnabled(bool(self.ruta_proyecto and Path(self.ruta_proyecto).exists()))
        self.btn_respaldar_ahora.clicked.connect(self._crear_respaldo_ahora)
        form.addRow("", self.btn_respaldar_ahora)
        self._refrescar_ultimo_respaldo()
        return w

    def _crear_tab_atajos(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        tabla = QTableWidget(len(self.atajos_info), 2)
        tabla.setHorizontalHeaderLabels(["Acción", "Atajo"])
        tabla.verticalHeader().setVisible(False)
        tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        for row, (desc, seq) in enumerate(self.atajos_info):
            tabla.setItem(row, 0, QTableWidgetItem(desc))
            item_seq = QTableWidgetItem(seq)
            item_seq.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            tabla.setItem(row, 1, item_seq)
        layout.addWidget(tabla)
        return w

    def _cargar_valores(self):
        idx_i = self.combo_idioma.findData(self._tm.idioma_actual())
        if idx_i >= 0:
            self.combo_idioma.setCurrentIndex(idx_i)
        idx_t = self.combo_tema.findData(self._tm.tema_actual())
        if idx_t >= 0:
            self.combo_tema.setCurrentIndex(idx_t)
        self._sincronizar_tarjetas_tema()
        idx_p = self.combo_papel.findData(self._tm.papel_actual())
        if idx_p >= 0:
            self.combo_papel.setCurrentIndex(idx_p)
        self._sincronizar_muestras_papel()
        self.lbl_qss.setText(Path(self._qss_custom).name if self._qss_custom else "Ninguno")

        self.chk_ritmo.setChecked(self._settings.value("inspector/ritmo", True, type=bool))
        self.chk_repeticiones.setChecked(self._settings.value("inspector/repeticiones", True, type=bool))
        self.chk_sinonimos.setChecked(self._settings.value("inspector/sinonimos", True, type=bool))
        self.chk_diario.setChecked(self._settings.value("inspector/diario", True, type=bool))
        self.chk_notas.setChecked(self._settings.value("inspector/notas", True, type=bool))

        auto_ms = int(self._settings.value("seguridad/autoguardado_ms", 3000))
        idx_a = self.combo_autoguardado.findData(auto_ms)
        if idx_a >= 0:
            self.combo_autoguardado.setCurrentIndex(idx_a)

        resp_auto = str(self._settings.value("seguridad/respaldo_auto", "nunca"))
        idx_r = self.combo_respaldo_auto.findData(resp_auto)
        if idx_r >= 0:
            self.combo_respaldo_auto.setCurrentIndex(idx_r)

        copias = int(self._settings.value("seguridad/copias_conservar", 10))
        idx_c = self.combo_copias.findData(copias)
        if idx_c >= 0:
            self.combo_copias.setCurrentIndex(idx_c)

    def _importar_qss(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar tema QSS", "", "Hojas de estilo (*.qss)")
        if ruta:
            self._qss_custom = ruta
            self.lbl_qss.setText(Path(ruta).name)

    def _limpiar_qss(self):
        self._qss_custom = ""
        self.lbl_qss.setText("Ninguno")

    def _elegir_carpeta(self):
        carpeta = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de respaldos", self.carpeta_respaldos)
        if carpeta:
            self.carpeta_respaldos = carpeta
            self.input_carpeta.setText(carpeta)
            self._refrescar_ultimo_respaldo()

    def _refrescar_ultimo_respaldo(self):
        if not self.ruta_proyecto or not self.carpeta_respaldos:
            self.lbl_ultimo_respaldo.setText("Último respaldo: —")
            return
        ultimo = obtener_ultimo_respaldo(self.ruta_proyecto, self.carpeta_respaldos)
        if ultimo:
            self.lbl_ultimo_respaldo.setText(f"Último respaldo: {ultimo['fecha_texto']} ({ultimo['tamano_texto']})")
        else:
            self.lbl_ultimo_respaldo.setText("Último respaldo: ninguno todavía")

    def _crear_respaldo_ahora(self):
        if not self.ruta_proyecto:
            return
        if self.antes_de_respaldar and self.antes_de_respaldar() is False:
            return
        try:
            info = crear_respaldo(self.ruta_proyecto, self.carpeta_respaldos)
            self._refrescar_ultimo_respaldo()
            QMessageBox.information(self, "Respaldo", f"Respaldo creado: {info['nombre']}")
        except OSError as exc:
            QMessageBox.warning(self, "Respaldo", f"No se pudo crear el respaldo:\n{exc}")

    def _aplicar(self):
        idioma = self.combo_idioma.currentData()
        tema = self.combo_tema.currentData()
        papel = self.combo_papel.currentData()

        self._settings.setValue("inspector/ritmo", self.chk_ritmo.isChecked())
        self._settings.setValue("inspector/repeticiones", self.chk_repeticiones.isChecked())
        self._settings.setValue("inspector/sinonimos", self.chk_sinonimos.isChecked())
        self._settings.setValue("inspector/diario", self.chk_diario.isChecked())
        self._settings.setValue("inspector/notas", self.chk_notas.isChecked())
        self._settings.setValue("seguridad/autoguardado_ms", self.combo_autoguardado.currentData())
        self._settings.setValue("seguridad/respaldo_auto", self.combo_respaldo_auto.currentData())
        self._settings.setValue("seguridad/copias_conservar", self.combo_copias.currentData())

        self._tm.establecer_idioma(idioma)
        self._tm.establecer_qss_personalizado(self._qss_custom)
        self._tm.establecer_papel(papel)
        self._tm.establecer_tema(tema)

        datos = {
            "idioma": idioma,
            "tema": tema,
            "papel": papel,
            "carpeta_respaldos": self.carpeta_respaldos,
            "autoguardado_ms": self.combo_autoguardado.currentData(),
            "respaldo_auto": self.combo_respaldo_auto.currentData(),
            "copias_conservar": self.combo_copias.currentData(),
            "inspector": {
                "ritmo": self.chk_ritmo.isChecked(),
                "repeticiones": self.chk_repeticiones.isChecked(),
                "sinonimos": self.chk_sinonimos.isChecked(),
                "diario": self.chk_diario.isChecked(),
                "notas": self.chk_notas.isChecked(),
            },
        }
        self.preferencias_aplicadas.emit(datos)
        self.accept()
