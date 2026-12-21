from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QComboBox, QDialog, QFileDialog,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from src.core.backup_service import (
    crear_respaldo,
    obtener_carpeta_respaldos_defecto,
    obtener_ultimo_respaldo,
)
from src.core.config import obtener_settings
from src.core.icon_manager import obtener_icono
from src.core.languagetool_service import (
    LT_SERVIDOR_DEFECTO,
    cargar_api_key_lt,
    guardar_api_key_lt,
    keyring_disponible,
)
from src.core.catalogos import guardar_catalogos_predeterminados, obtener_catalogos_predeterminados
from src.core.literary_analysis import MULETILLAS_DEFECTO
from src.ui.widgets.catalogo_editor_widget import CatalogoEditorWidget
from src.core.theme_manager import (
    PAPELES_COLORES,
    TEMAS,
    TEMAS_USUARIO,
    ThemeManager,
    eliminar_tema_usuario,
    exportar_tema_json,
    fuente_interfaz,
    instalar_tema_archivo,
    obtener_color_papel,
    obtener_estilo_dialogos,
    obtener_tinta_papel,
)
from src.ui.widgets.interruptor import Interruptor


def mostrar_dialogo_consentimiento_lt(parent: Optional[QWidget], tema_nombre: str = "") -> bool:
    """Diálogo de consentimiento informado de 3 frases antes de activar LanguageTool."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Revisión gramatical en línea (LanguageTool)")
    dlg.setMinimumWidth(440)
    if tema_nombre:
        dlg.setStyleSheet(obtener_estilo_dialogos(tema_nombre))
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(12)

    titulo = QLabel("¿Activar revisión gramatical en línea?")
    titulo.setStyleSheet("font-size: 14px; font-weight: bold;")
    lay.addWidget(titulo)

    cuerpo = QLabel(
        "<p style='margin:0 0 10px 0;'>Al pulsar «Revisar gramática», el texto seleccionado o el capítulo activo "
        "se enviará al servidor configurado de LanguageTool para su análisis.</p>"
        "<p style='margin:0 0 10px 0;'>No se envía ningún texto automáticamente mientras escribes, y puedes "
        "desactivar esta función o configurar un servidor local en cualquier momento.</p>"
        "<p style='margin:0;'>Si usas el servicio público, aplican los términos de privacidad de LanguageTool.</p>"
    )
    cuerpo.setTextFormat(Qt.TextFormat.RichText)
    cuerpo.setWordWrap(True)
    lay.addWidget(cuerpo)

    enlace = QLabel('<a href="https://languagetool.org/legal/privacy">Política de privacidad de LanguageTool</a>')
    enlace.setOpenExternalLinks(True)
    lay.addWidget(enlace)

    botones = QHBoxLayout()
    botones.addStretch(1)
    btn_cancelar = QPushButton("Cancelar")
    btn_cancelar.clicked.connect(dlg.reject)
    btn_activar = QPushButton("Activar")
    btn_activar.setProperty("variante", "primario")
    btn_activar.setDefault(True)
    btn_activar.clicked.connect(dlg.accept)
    botones.addWidget(btn_cancelar)
    botones.addWidget(btn_activar)
    lay.addLayout(botones)

    return dlg.exec() == QDialog.DialogCode.Accepted


class _TarjetaTemaWidget(QAbstractButton):
    """Miniatura pintada con QPainter (110 px) + nombre completo del tema debajo."""

    exportar_solicitado = Signal(str)
    eliminar_solicitado = Signal(str)

    def __init__(self, clave_tema: str, datos_tema: dict, es_usuario: bool = False, parent=None):
        super().__init__(parent)
        self.clave_tema = clave_tema
        self.datos_tema = dict(datos_tema)
        self.es_usuario = es_usuario
        self.setCheckable(True)
        self.setFixedHeight(138)
        self.setMinimumWidth(145)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._btn_menu: Optional[QPushButton] = None
        if es_usuario:
            self._btn_menu = QPushButton("⋯", self)
            self._btn_menu.setObjectName("pref_tarjeta_menu_btn")
            self._btn_menu.setFixedSize(22, 18)
            self._btn_menu.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            self._btn_menu.setToolTip("Opciones del tema")
            self._btn_menu.clicked.connect(self._mostrar_menu_tarjeta)
            self._btn_menu.move(6, 6)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._btn_menu is not None:
            self._btn_menu.move(6, 6)

    def _mostrar_menu_tarjeta(self) -> None:
        menu = QMenu(self)
        act_exp = menu.addAction("Exportar…")
        act_elim = menu.addAction("Eliminar")
        if self._btn_menu is not None:
            pos = self._btn_menu.mapToGlobal(self._btn_menu.rect().bottomLeft())
        else:
            pos = self.mapToGlobal(self.rect().topLeft())
        elegida = menu.exec(pos)
        if elegida == act_exp:
            self.exportar_solicitado.emit(self.clave_tema)
        elif elegida == act_elim:
            self.eliminar_solicitado.emit(self.clave_tema)

    def sizeHint(self) -> QSize:
        return QSize(170, 138)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        t_card = self.datos_tema
        t_ui = ThemeManager.instancia().paleta_actual()
        w = float(self.width())
        h_mini = 110.0
        rect_mini = QRectF(1.0, 1.0, w - 2.0, h_mini - 2.0)

        # Fondo de la miniatura con la paleta de ESE tema
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t_card["bg"]))
        painter.drawRoundedRect(rect_mini, 6, 6)

        # Panel izquierdo 30%
        panel_w = rect_mini.width() * 0.30
        rect_panel = QRectF(rect_mini.left(), rect_mini.top(), panel_w, rect_mini.height())
        painter.save()
        painter.setClipRect(rect_panel)
        painter.setBrush(QColor(t_card["panel"]))
        painter.drawRoundedRect(rect_mini, 6, 6)
        painter.restore()

        painter.setPen(QPen(QColor(t_card["line"]), 1.0))
        painter.drawLine(
            int(rect_panel.right()), int(rect_mini.top() + 1),
            int(rect_panel.right()), int(rect_mini.bottom() - 1),
        )

        # Tres rayitas de 4 px en el panel
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t_card["gold"]))
        painter.drawRoundedRect(QRectF(rect_panel.left() + 8, 16, (panel_w - 16) * 0.70, 4), 2, 2)

        muted_50 = QColor(t_card["muted"])
        muted_50.setAlpha(128)
        painter.setBrush(muted_50)
        painter.drawRoundedRect(QRectF(rect_panel.left() + 8, 28, (panel_w - 16) * 0.82, 4), 2, 2)
        painter.drawRoundedRect(QRectF(rect_panel.left() + 8, 38, (panel_w - 16) * 0.62, 4), 2, 2)

        # Hoja derecha del 58% de ancho con el color del papel activo
        papel_clave = ThemeManager.instancia().papel_actual()
        paper_hex = obtener_color_papel(papel_clave, self.clave_tema)
        ink_hex = obtener_tinta_papel(papel_clave, self.clave_tema)
        zona_der_x = rect_panel.right()
        zona_der_w = rect_mini.right() - zona_der_x
        hoja_w = rect_mini.width() * 0.58
        hoja_x = zona_der_x + (zona_der_w - hoja_w) / 2.0
        rect_hoja = QRectF(hoja_x, rect_mini.top() + 12, hoja_w, rect_mini.height() - 12)
        painter.setBrush(QColor(paper_hex))
        painter.drawRoundedRect(rect_hoja, 3, 3)

        c_linea_mini = QColor(ink_hex)
        c_linea_mini.setAlpha(75)
        painter.setBrush(c_linea_mini)
        for idx_l, factor in enumerate((0.76, 0.84, 0.65)):
            painter.drawRoundedRect(
                QRectF(rect_hoja.left() + 10, rect_hoja.top() + 14 + idx_l * 10, (hoja_w - 20) * factor, 3),
                1.5, 1.5,
            )

        # Borde de selección o contorno normal
        if self.isChecked():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(t_ui["gold"]), 2.0))
            painter.drawRoundedRect(rect_mini, 6, 6)

            # Check relleno green arriba a la derecha
            cx, cy = rect_mini.right() - 16, rect_mini.top() + 8
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t_ui["green"]))
            painter.drawEllipse(QRectF(cx - 8, cy, 16, 16))
            pen_chk = QPen(QColor(t_ui["on"]), 2.0)
            pen_chk.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen_chk.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen_chk)
            painter.drawLine(int(cx - 4), int(cy + 8), int(cx - 1), int(cy + 11))
            painter.drawLine(int(cx - 1), int(cy + 11), int(cx + 4), int(cy + 5))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(t_ui["line"]), 1.0))
            painter.drawRoundedRect(rect_mini, 6, 6)

        # Nombre completo debajo (nunca cortado)
        painter.setPen(QColor(t_ui["text"]))
        font_nom = QFont(fuente_interfaz(), 10)
        if self.isChecked():
            font_nom.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font_nom)
        painter.drawText(
            QRectF(0, h_mini + 4, w, 24),
            Qt.AlignmentFlag.AlignCenter,
            t_card.get("nombre", self.clave_tema),
        )


def _icono_cuadro_color(hex_color: str, borde_hex: str = "") -> QIcon:
    borde = borde_hex or ThemeManager.instancia().paleta_actual()["line"]
    pix = QPixmap(14, 14)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor(hex_color))
    p.setPen(QPen(QColor(borde), 1.0))
    p.drawRoundedRect(QRectF(0.5, 0.5, 13, 13), 3, 3)
    p.end()
    return QIcon(pix)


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
        self.resize(1120, 660)
        self.setMinimumSize(960, 580)
        self.ruta_proyecto = ruta_proyecto
        self.carpeta_respaldos = carpeta_respaldos or (
            str(obtener_carpeta_respaldos_defecto(ruta_proyecto)) if ruta_proyecto else ""
        )
        self.atajos_info = atajos_info or []
        self.antes_de_respaldar = antes_de_respaldar
        self._settings = obtener_settings()
        self._tm = ThemeManager.instancia()
        self._tema_inicial = self._tm.tema_actual()
        self._papel_inicial = self._tm.papel_actual()
        self._qss_custom = self._tm.qss_personalizado_path()
        self._herr_icon_labels: list[tuple[QLabel, str, Interruptor]] = []

        self._inicializar_ui()
        self._cargar_valores()
        if 0 <= tab_inicial < self.stack.count():
            self._seleccionar_seccion(tab_inicial)
        self.setStyleSheet(obtener_estilo_dialogos(self._tm.tema_actual()))
        self._tm.tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.setStyleSheet(obtener_estilo_dialogos(paleta.get("id", self._tm.tema_actual())))

    def _inicializar_ui(self):
        t = self._tm.paleta_actual()
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # Cabecera (44 px)
        header = QFrame()
        header.setObjectName("pref_header")
        header.setFixedHeight(44)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(18, 0, 8, 0)
        h_lay.setSpacing(8)

        lbl_ic = QLabel()
        lbl_ic.setPixmap(obtener_icono("ph.sliders-horizontal", color=t["gold"], tamano=16).pixmap(16, 16))
        h_lay.addWidget(lbl_ic)

        lbl_tit = QLabel("PREFERENCIAS")
        lbl_tit.setObjectName("pref_header_titulo")
        h_lay.addWidget(lbl_tit)
        h_lay.addStretch(1)

        # Idioma de la interfaz: comentado temporalmente (por el momento solo tiene soporte para español)
        # lbl_globo = QLabel()
        # lbl_globo.setPixmap(obtener_icono("ph.globe", color=t["muted"], tamano=14).pixmap(14, 14))
        # h_lay.addWidget(lbl_globo)
        #
        # lbl_idi = QLabel("Idioma de la interfaz")
        # lbl_idi.setObjectName("pref_header_idioma_lbl")
        # h_lay.addWidget(lbl_idi)
        #
        # self.combo_idioma = QComboBox()
        # self.combo_idioma.setFixedHeight(28)
        # self.combo_idioma.addItem("Español (España / Latam)", "es")
        # self.combo_idioma.addItem("English (Próximamente)", "en")
        # self.combo_idioma.setEnabled(False)
        # self.combo_idioma.setToolTip("Próximamente")
        # h_lay.addWidget(self.combo_idioma)
        raiz.addWidget(header)

        # Cuerpo: Navegación lateral (210 px) + Stack de contenido
        cuerpo = QHBoxLayout()
        cuerpo.setContentsMargins(0, 0, 0, 0)
        cuerpo.setSpacing(0)

        nav = QFrame()
        nav.setObjectName("pref_nav")
        nav.setFixedWidth(250)
        nav_lay = QVBoxLayout(nav)
        nav_lay.setContentsMargins(8, 12, 8, 12)
        nav_lay.setSpacing(2)

        self._grupo_nav = QButtonGroup(self)
        self._grupo_nav.setExclusive(True)
        self._botones_nav: list[QPushButton] = []
        secciones = [
            ("Apariencia", "ph.palette"),
            ("Herramientas literarias", "ri.quill-pen-line"),
            ("Plantilla de proyecto", "ph.books"),
            ("Seguridad y respaldo", "ph.shield-check"),
            ("Atajos de teclado", "ph.keyboard"),
        ]
        for idx, (nombre, ic_id) in enumerate(secciones):
            btn = QPushButton(f"  {nombre}")
            btn.setObjectName("pref_nav_btn")
            btn.setCheckable(True)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setIcon(obtener_icono(ic_id, color=t["muted"], tamano=16))
            btn.setIconSize(QSize(16, 16))
            btn.clicked.connect(lambda _=False, i=idx: self._seleccionar_seccion(i))
            self._grupo_nav.addButton(btn, idx)
            self._botones_nav.append(btn)
            nav_lay.addWidget(btn)
        nav_lay.addStretch(1)
        cuerpo.addWidget(nav)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._crear_tab_apariencia())
        self.stack.addWidget(self._crear_tab_inspector())
        self.stack.addWidget(self._crear_tab_plantilla())
        self.stack.addWidget(self._crear_tab_seguridad())
        self.stack.addWidget(self._crear_tab_atajos())
        scroll.setWidget(self.stack)
        cuerpo.addWidget(scroll, 1)
        raiz.addLayout(cuerpo, 1)

        # Pie (R3-12)
        footer = QFrame()
        footer.setObjectName("pref_footer")
        f_lay = QHBoxLayout(footer)
        f_lay.setContentsMargins(18, 12, 18, 12)
        f_lay.setSpacing(10)
        f_lay.addStretch(1)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setFixedHeight(34)
        btn_cancelar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cancelar.clicked.connect(self.reject)
        f_lay.addWidget(btn_cancelar)

        btn_aplicar = QPushButton("Aplicar")
        btn_aplicar.setObjectName("btn_primario")
        btn_aplicar.setProperty("variante", "primario")
        btn_aplicar.setFixedHeight(34)
        btn_aplicar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_aplicar.clicked.connect(self._aplicar)
        f_lay.addWidget(btn_aplicar)
        raiz.addWidget(footer)

        self._seleccionar_seccion(0)

    def _seleccionar_seccion(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._botones_nav):
            btn.setChecked(i == idx)

    def _crear_tab_apariencia(self) -> QWidget:
        t = self._tm.paleta_actual()
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(22)

        # Sección Tema
        sec_tema = QVBoxLayout()
        sec_tema.setSpacing(10)

        hdr_tema = QHBoxLayout()
        lbl_tema = QLabel("TEMA DE LA INTERFAZ")
        lbl_tema.setObjectName("pref_sec_titulo")
        hdr_tema.addWidget(lbl_tema)
        hdr_tema.addStretch(1)

        self.btn_exportar_tema = QPushButton("Exportar tema actual…")
        self.btn_exportar_tema.setFixedHeight(28)
        self.btn_exportar_tema.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_exportar_tema.setIcon(obtener_icono("ph.download-simple", color=t["muted"], tamano=14))
        self.btn_exportar_tema.setIconSize(QSize(14, 14))
        self.btn_exportar_tema.clicked.connect(self._exportar_tema_actual)
        hdr_tema.addWidget(self.btn_exportar_tema)

        self.btn_importar_tema = QPushButton("Importar tema…")
        self.btn_importar_tema.setObjectName("pref_btn_importar")
        self.btn_importar_tema.setFixedHeight(28)
        self.btn_importar_tema.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_importar_tema.setIcon(obtener_icono("ph.upload-simple", color=t["blue"], tamano=14))
        self.btn_importar_tema.setIconSize(QSize(14, 14))
        self.btn_importar_tema.clicked.connect(self._importar_tema_json)
        hdr_tema.addWidget(self.btn_importar_tema)
        sec_tema.addLayout(hdr_tema)

        self.combo_tema = QComboBox(w)
        self.combo_tema.hide()

        self.grid_temas = QGridLayout()
        self.grid_temas.setHorizontalSpacing(12)
        self.grid_temas.setVerticalSpacing(10)
        self._tarjetas_tema: dict[str, _TarjetaTemaWidget] = {}
        self.combo_tema.currentIndexChanged.connect(self._sincronizar_tarjetas_tema)
        self._reconstruir_tarjetas_tema()
        sec_tema.addLayout(self.grid_temas)

        layout.addLayout(sec_tema)

        # Sección Color del papel
        sec_papel = QVBoxLayout()
        sec_papel.setSpacing(10)
        lbl_papel = QLabel("COLOR DEL PAPEL")
        lbl_papel.setObjectName("pref_sec_titulo")
        sec_papel.addWidget(lbl_papel)

        self.combo_papel = QComboBox(w)
        nombres_papel = {
            "marfil": "Marfil",
            "blanco": "Blanco",
            "sepia": "Sepia",
            "grafito": "Grafito",
            "noche_calida": "Noche cálida",
            "auto": "Automático",
        }
        for k in PAPELES_COLORES:
            self.combo_papel.addItem(nombres_papel.get(k, k.title()), k)
        self.combo_papel.hide()

        fila_papel = QGridLayout()
        fila_papel.setSpacing(8)
        self._botones_papel: dict[str, QPushButton] = {}
        for idx_p, (k, color_hex) in enumerate(PAPELES_COLORES.items()):
            btn_p = QPushButton(f" {nombres_papel.get(k, k.title())}")
            btn_p.setObjectName("pref_btn_papel")
            btn_p.setCheckable(True)
            btn_p.setFixedHeight(32)
            btn_p.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            if k == "auto":
                btn_p.setIcon(obtener_icono("ph.circle-half", color=t["gold"], tamano=14))
            else:
                btn_p.setIcon(_icono_cuadro_color(color_hex, t["line"]))
            btn_p.setIconSize(QSize(14, 14))
            btn_p.clicked.connect(lambda _=False, key=k: self._seleccionar_papel_muestra(key))
            self._botones_papel[k] = btn_p
            fila_papel.addWidget(btn_p, idx_p // 3, idx_p % 3)
        self.combo_papel.currentIndexChanged.connect(self._sincronizar_muestras_papel)
        sec_papel.addLayout(fila_papel)

        lbl_nota = QLabel(
            "Los temas son hojas QSS con variables de color. La hoja de papel puede ser clara u oscura; "
            "al exportar siempre se usa texto negro sobre blanco."
        )
        lbl_nota.setObjectName("pref_subtitulo")
        lbl_nota.setWordWrap(True)
        sec_papel.addWidget(lbl_nota)
        layout.addLayout(sec_papel)

        sec_fl = QVBoxLayout()
        sec_fl.setSpacing(6)
        lbl_fl = QLabel("FUENTE PARA LIBROS NUEVOS")
        lbl_fl.setObjectName("pref_sec_titulo")
        sec_fl.addWidget(lbl_fl)
        from PySide6.QtWidgets import QFontComboBox

        self.combo_fuente_libro = QFontComboBox()
        sec_fl.addWidget(self.combo_fuente_libro)
        layout.addLayout(sec_fl)

        # Sección plegada Avanzado · QSS adicional al final de la pestaña (R7-11)
        sec_qss = QVBoxLayout()
        sec_qss.setSpacing(6)
        self.btn_toggle_qss = QPushButton("▸ Avanzado · QSS adicional")
        self.btn_toggle_qss.setObjectName("pref_btn_plegable")
        self.btn_toggle_qss.setCheckable(True)
        self.btn_toggle_qss.setChecked(False)
        self.btn_toggle_qss.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_toggle_qss.setFlat(True)
        self.btn_toggle_qss.setStyleSheet("text-align: left; padding: 4px 0;")
        self.btn_toggle_qss.toggled.connect(self._toggle_avanzado_qss)
        sec_qss.addWidget(self.btn_toggle_qss)

        lbl_qss_nota = QLabel(
            "Solo para usuarios avanzados: una hoja de estilos Qt que se aplica encima de cualquier tema. "
            "Para cambiar colores usa «Importar tema…»"
        )
        lbl_qss_nota.setObjectName("pref_subtitulo")
        lbl_qss_nota.setWordWrap(True)
        sec_qss.addWidget(lbl_qss_nota)

        self.panel_avanzado_qss = QFrame()
        self.panel_avanzado_qss.setVisible(False)
        av_lay = QVBoxLayout(self.panel_avanzado_qss)
        av_lay.setContentsMargins(12, 6, 0, 4)
        av_lay.setSpacing(6)

        fila_qss = QHBoxLayout()
        self.lbl_qss = QLabel("QSS adicional: Ninguno")
        self.lbl_qss.setObjectName("pref_subtitulo")
        fila_qss.addWidget(self.lbl_qss, 1)

        btn_qss = QPushButton("Elegir .qss…")
        btn_qss.setFixedHeight(26)
        btn_qss.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_qss.clicked.connect(self._importar_qss)
        fila_qss.addWidget(btn_qss)

        btn_limpiar_qss = QPushButton("Quitar")
        btn_limpiar_qss.setFixedHeight(26)
        btn_limpiar_qss.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_limpiar_qss.clicked.connect(self._limpiar_qss)
        fila_qss.addWidget(btn_limpiar_qss)
        av_lay.addLayout(fila_qss)
        sec_qss.addWidget(self.panel_avanzado_qss)
        layout.addLayout(sec_qss)

        layout.addStretch(1)
        return w

    def _reconstruir_tarjetas_tema(self):
        actual = self.combo_tema.currentData() or self._tm.tema_actual()
        self.combo_tema.blockSignals(True)
        self.combo_tema.clear()
        while self.grid_temas.count():
            it = self.grid_temas.takeAt(0)
            if it.widget():
                w = it.widget()
                w.hide()
                w.deleteLater()
        self._tarjetas_tema.clear()
        for idx, (clave, datos) in enumerate(TEMAS.items()):
            self.combo_tema.addItem(datos["nombre"], clave)
            es_usr = clave in TEMAS_USUARIO
            card = _TarjetaTemaWidget(clave, datos, es_usuario=es_usr)
            card.clicked.connect(lambda _=False, k=clave: self._seleccionar_tema_tarjeta(k))
            if es_usr:
                card.exportar_solicitado.connect(self._exportar_tema_por_id)
                card.eliminar_solicitado.connect(self._eliminar_tema_por_id)
            self._tarjetas_tema[clave] = card
            self.grid_temas.addWidget(card, idx // 4, idx % 4)
        idx_sel = self.combo_tema.findData(actual)
        if idx_sel >= 0:
            self.combo_tema.setCurrentIndex(idx_sel)
        self.combo_tema.blockSignals(False)
        self._sincronizar_tarjetas_tema()

    def _toggle_avanzado_qss(self, abierto: bool):
        self.panel_avanzado_qss.setVisible(abierto)
        self.btn_toggle_qss.setText(
            "▾ Avanzado · QSS adicional" if abierto else "▸ Avanzado · QSS adicional"
        )

    def _seleccionar_tema_tarjeta(self, clave: str):
        idx = self.combo_tema.findData(clave)
        if idx >= 0:
            self.combo_tema.setCurrentIndex(idx)
            papel_def = TEMAS.get(clave, {}).get("papel")
            if papel_def and hasattr(self, "combo_papel"):
                idx_p = self.combo_papel.findData(papel_def)
                if idx_p >= 0:
                    self.combo_papel.setCurrentIndex(idx_p)
            self._tm.establecer_tema(clave)
            if papel_def:
                self._tm.establecer_papel(papel_def)

    def _sincronizar_tarjetas_tema(self):
        clave = self.combo_tema.currentData()
        for k, card in self._tarjetas_tema.items():
            card.setChecked(k == clave)
            card.update()

    def _seleccionar_papel_muestra(self, clave: str):
        idx = self.combo_papel.findData(clave)
        if idx >= 0:
            self.combo_papel.setCurrentIndex(idx)

    def _sincronizar_muestras_papel(self):
        clave = self.combo_papel.currentData()
        for k, btn in self._botones_papel.items():
            btn.setChecked(k == clave)

    def _crear_tab_inspector(self) -> QWidget:
        t = self._tm.paleta_actual()
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(14)

        hdr = QHBoxLayout()
        lbl_tit = QLabel("HERRAMIENTAS LITERARIAS INTEGRADAS · ")
        lbl_tit.setObjectName("pref_sec_titulo")
        hdr.addWidget(lbl_tit)
        self.lbl_herr_conteo = QLabel("5 de 5 activadas")
        self.lbl_herr_conteo.setObjectName("pref_conteo_activas")
        hdr.addWidget(self.lbl_herr_conteo)
        hdr.addStretch(1)
        layout.addLayout(hdr)

        lbl_sub = QLabel(
            "Funciones nativas de Tinta Studio. Desactiva las que no uses para mantener la interfaz limpia."
        )
        lbl_sub.setObjectName("pref_subtitulo")
        layout.addWidget(lbl_sub)

        lista_frame = QFrame()
        lista_frame.setObjectName("pref_lista_herramientas")
        lista_lay = QVBoxLayout(lista_frame)
        lista_lay.setContentsMargins(0, 0, 0, 0)
        lista_lay.setSpacing(0)

        self.chk_ritmo = Interruptor(True)
        self.chk_repeticiones = Interruptor(True)
        self.chk_sinonimos = Interruptor(True)
        self.chk_arcos = Interruptor(False)
        self.chk_diario = Interruptor(True)
        self.chk_notas = Interruptor(True)
        self.chk_corrector = Interruptor(False)
        self.chk_olvidados = Interruptor(True)
        self.chk_lt_online = Interruptor(False)
        self.spin_olvidados = QSpinBox()
        self.spin_olvidados.setRange(2, 10)
        self.spin_olvidados.setValue(3)
        self.spin_olvidados.setSuffix(" caps.")
        self.spin_olvidados.setFixedWidth(82)

        herramientas = [
            (self.chk_ritmo, "ph.activity", "Índice de legibilidad (Ritmo)",
             "Calcula la legibilidad Fernández Huerta y muestra la longitud de oraciones.", "Inspector derecho · Ritmo"),
            (self.chk_repeticiones, "ph.arrows-clockwise", "Alertas de repeticiones",
             "Detecta palabras repetidas cercanas para evitar cacofonías.", "Inspector derecho · Repeticiones"),
            (self.chk_olvidados, "ph.clock", "Personajes olvidados",
             "Avisa si un personaje no aparece en N capítulos.", "Ficha, Grafo, Alertas"),
            (self.chk_sinonimos, "ph.book-open", "Sinónimos locales",
             "Sugiere alternativas del tesauro español al seleccionar una palabra.", "Inspector derecho · Sinónimos"),
            (self.chk_arcos, "ph.git-branch", "Checklist de arcos narrativos",
             "Seguimiento de puntos clave de estructura (por libro o por capítulo).", "Inspector derecho · Arcos"),
            (self.chk_diario, "ph.calendar-check", "Diario y racha de escritura",
             "Registra palabras diarias, racha consecutiva y mejor franja horaria.", "Inspector derecho · Diario"),
            (self.chk_notas, "ph.note-pencil", "Notas de escena",
             "Block de apuntes específico de cada capítulo.", "Inspector derecho · Notas"),
            (self.chk_corrector, "ph.check-circle", "Corrector ortográfico",
             "Subraya palabras fuera del diccionario español RLA-ES.", "Lienzo"),
            (self.chk_lt_online, "ph.check-circle", "Revisión gramatical en línea",
             "LanguageTool revisa concordancia, tiempos verbales, tildes diacríticas y puntuación. Solo envía texto cuando tú lo pides.",
             "Herramientas · F7"),
        ]
        for sw, ic_id, nombre, desc, ubic in herramientas:
            fila = QFrame()
            fila.setObjectName("pref_herr_fila")
            f_lay = QHBoxLayout(fila)
            f_lay.setContentsMargins(16, 12, 16, 12)
            f_lay.setSpacing(12)

            ic_box = QLabel()
            ic_box.setObjectName("pref_herr_icono")
            ic_box.setFixedSize(36, 36)
            ic_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ic_box.setPixmap(obtener_icono(ic_id, color=t["gold"], tamano=18).pixmap(18, 18))
            f_lay.addWidget(ic_box)
            self._herr_icon_labels.append((ic_box, ic_id, sw))

            col_txt = QVBoxLayout()
            col_txt.setSpacing(3)
            lbl_n = QLabel(nombre)
            lbl_n.setObjectName("pref_herr_nombre")
            col_txt.addWidget(lbl_n)

            lbl_d = QLabel(desc)
            lbl_d.setObjectName("pref_herr_desc")
            lbl_d.setWordWrap(True)
            col_txt.addWidget(lbl_d)

            f_lay.addLayout(col_txt, 1)

            pill = QLabel(f"Aparece en: {ubic}")
            pill.setObjectName("pref_herr_pill")
            f_lay.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)

            if sw is self.chk_olvidados:
                f_lay.addWidget(self.spin_olvidados, 0, Qt.AlignmentFlag.AlignVCenter)

            f_lay.addWidget(sw, 0, Qt.AlignmentFlag.AlignVCenter)
            if sw is self.chk_lt_online:
                sw.toggled.connect(self._on_lt_online_toggled)
            else:
                sw.toggled.connect(self._actualizar_estado_herramientas)
            lista_lay.addWidget(fila)

        layout.addWidget(lista_frame)

        # Detalles y opciones avanzadas de LanguageTool (debajo de la fila, sin recuadro gris)
        self.lbl_lt_listo = QLabel(
            "Listo. Usa <b>Herramientas → Revisar gramática</b> o pulsa <b>F7</b>. "
            "Si seleccionas un fragmento, solo se revisa ese fragmento."
        )
        self.lbl_lt_listo.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_lt_listo.setWordWrap(True)
        self.lbl_lt_listo.setStyleSheet(f"color: {t['green']}; font-size: 12px;")
        self.lbl_lt_listo.setVisible(False)
        layout.addWidget(self.lbl_lt_listo)

        fila_lt_links = QHBoxLayout()
        fila_lt_links.setSpacing(12)
        lbl_lt_priv = QLabel(
            '<a href="https://languagetool.org/legal/privacy">Política de privacidad</a>'
        )
        lbl_lt_priv.setOpenExternalLinks(True)
        lbl_lt_priv.setObjectName("pref_subtitulo")
        fila_lt_links.addWidget(lbl_lt_priv)

        self.btn_lt_como = QPushButton("¿Cómo funciona?")
        self.btn_lt_como.setFlat(True)
        self.btn_lt_como.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_lt_como.setStyleSheet(
            f"border: none; background: transparent; padding: 0; color: {t['blue']}; font-size: 12px; text-decoration: underline;"
        )
        self.btn_lt_como.clicked.connect(self._abrir_ayuda_lt)
        fila_lt_links.addWidget(self.btn_lt_como)

        self.btn_lt_avanzado = QPushButton("▸ Avanzado")
        self.btn_lt_avanzado.setFlat(True)
        self.btn_lt_avanzado.setCheckable(True)
        self.btn_lt_avanzado.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_lt_avanzado.setStyleSheet(
            f"border: none; background: transparent; padding: 0; color: {t['muted']}; font-size: 12px;"
        )
        fila_lt_links.addWidget(self.btn_lt_avanzado)
        fila_lt_links.addStretch(1)
        layout.addLayout(fila_lt_links)

        self.panel_lt_avanzado = QWidget()
        av_lay = QVBoxLayout(self.panel_lt_avanzado)
        av_lay.setContentsMargins(0, 4, 0, 4)
        av_lay.setSpacing(6)

        row_srv = QHBoxLayout()
        row_srv.addWidget(QLabel("Servidor:"))
        self.input_lt_servidor = QLineEdit()
        self.input_lt_servidor.setPlaceholderText(LT_SERVIDOR_DEFECTO)
        row_srv.addWidget(self.input_lt_servidor, 1)
        av_lay.addLayout(row_srv)

        row_usr = QHBoxLayout()
        row_usr.addWidget(QLabel("Usuario (opcional):"))
        self.input_lt_usuario = QLineEdit()
        self.input_lt_usuario.setPlaceholderText("correo@ejemplo.com")
        row_usr.addWidget(self.input_lt_usuario, 1)
        av_lay.addLayout(row_usr)

        row_key = QHBoxLayout()
        row_key.addWidget(QLabel("Clave API (opcional):"))
        self.input_lt_api_key = QLineEdit()
        self.input_lt_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_lt_api_key.setPlaceholderText("Clave de cuenta Plus / servidor")
        row_key.addWidget(self.input_lt_api_key, 1)
        av_lay.addLayout(row_key)

        if not keyring_disponible():
            lbl_key_aviso = QLabel(
                "Sin keyring del sistema disponible: la clave API se guarda en la configuración local de este equipo."
            )
            lbl_key_aviso.setObjectName("pref_subtitulo")
            lbl_key_aviso.setWordWrap(True)
            lbl_key_aviso.setStyleSheet(f"color: {t['muted']};")
            av_lay.addWidget(lbl_key_aviso)

        self.panel_lt_avanzado.setVisible(False)
        self.btn_lt_avanzado.toggled.connect(self._toggle_lt_avanzado)
        layout.addWidget(self.panel_lt_avanzado)

        lbl_mul = QLabel("MULETILLAS DETECTADAS (SEPARADAS POR COMAS, 1–3 PALABRAS)")
        lbl_mul.setObjectName("pref_sec_titulo")
        layout.addWidget(lbl_mul)

        self.input_muletillas = QLineEdit()
        self.input_muletillas.setPlaceholderText(", ".join(MULETILLAS_DEFECTO))
        layout.addWidget(self.input_muletillas)

        pie = QHBoxLayout()
        pie.setSpacing(6)
        ic_esc = QLabel()
        ic_esc.setPixmap(obtener_icono("ph.shield-check", color=t["green"], tamano=14).pixmap(14, 14))
        pie.addWidget(ic_esc)
        self.lbl_pie_privacidad = QLabel(
            "Todo funciona en local y sin conexión; tu manuscrito nunca sale del archivo .tinta."
        )
        self.lbl_pie_privacidad.setObjectName("pref_subtitulo")
        self.lbl_pie_privacidad.setWordWrap(True)
        pie.addWidget(self.lbl_pie_privacidad, 1)
        pie.addStretch(1)
        layout.addLayout(pie)
        layout.addStretch(1)
        return w

    def _crear_tab_plantilla(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)

        lbl_tit = QLabel("PLANTILLA DE PROYECTO")
        lbl_tit.setObjectName("pref_sec_titulo")
        layout.addWidget(lbl_tit)

        lbl_sub = QLabel(
            "Roles, vínculos y tipos de sección con los que nacen tus libros nuevos. "
            "Cada libro puede cambiarlos en Propiedades del proyecto."
        )
        lbl_sub.setObjectName("pref_subtitulo")
        lbl_sub.setWordWrap(True)
        layout.addWidget(lbl_sub)

        self.catalogo_pred_editor = CatalogoEditorWidget(catalogos=obtener_catalogos_predeterminados())
        self.catalogo_pred_editor.setMinimumHeight(320)
        layout.addWidget(self.catalogo_pred_editor, 1)

        fila_cp = QHBoxLayout()
        self.btn_copiar_cat_proyecto = QPushButton("Usar los catálogos de este proyecto como predeterminados")
        self.btn_copiar_cat_proyecto.setVisible(bool(self.ruta_proyecto))
        self.btn_copiar_cat_proyecto.clicked.connect(self._copiar_catalogos_del_proyecto)
        fila_cp.addWidget(self.btn_copiar_cat_proyecto)
        fila_cp.addStretch(1)
        layout.addLayout(fila_cp)
        return w

    def _copiar_catalogos_del_proyecto(self):
        if not self.ruta_proyecto:
            return
        from src.database.repository import cargar_catalogos_bd

        cat_p = cargar_catalogos_bd(self.ruta_proyecto)
        self.catalogo_pred_editor.establecer_catalogos(cat_p)

    def _actualizar_estado_herramientas(self):
        t = self._tm.paleta_actual()
        activas = 0
        total = 0
        for ic_lbl, ic_id, sw in self._herr_icon_labels:
            on = sw.isChecked()
            if sw is not getattr(self, "chk_lt_online", None):
                total += 1
                if on:
                    activas += 1
            col = t["gold"] if on else t["dim"]
            ic_lbl.setPixmap(obtener_icono(ic_id, color=col, tamano=18).pixmap(18, 18))
        self.lbl_herr_conteo.setText(f"{activas} de {total} activadas")

    def _crear_tab_seguridad(self) -> QWidget:
        t = self._tm.paleta_actual()
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(16)

        lbl_tit = QLabel("SEGURIDAD Y RESPALDO")
        lbl_tit.setObjectName("pref_sec_titulo")
        layout.addWidget(lbl_tit)

        lbl_sub = QLabel("Soberanía total: tus manuscritos y respaldos viven solo en tu equipo.")
        lbl_sub.setObjectName("pref_subtitulo")
        layout.addWidget(lbl_sub)

        cont = QWidget()
        cont.setMaximumWidth(640)
        grid = QGridLayout(cont)
        grid.setContentsMargins(0, 6, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(12)
        grid.setColumnMinimumWidth(0, 200)

        def _lbl(texto: str) -> QLabel:
            lbl = QLabel(texto)
            lbl.setObjectName("pref_subtitulo")
            return lbl

        self.input_carpeta = QLineEdit(self.carpeta_respaldos)
        self.input_carpeta.setObjectName("pref_ruta_mono")
        self.input_carpeta.setReadOnly(True)
        self.input_carpeta.setFixedHeight(32)
        btn_dir = QPushButton("Examinar")
        btn_dir.setFixedHeight(32)
        btn_dir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_dir.clicked.connect(self._elegir_carpeta)
        fila_dir = QHBoxLayout()
        fila_dir.setSpacing(8)
        fila_dir.addWidget(self.input_carpeta, 1)
        fila_dir.addWidget(btn_dir)
        grid.addWidget(_lbl("Carpeta de respaldos:"), 0, 0)
        grid.addLayout(fila_dir, 0, 1)

        self.combo_autoguardado = QComboBox()
        self.combo_autoguardado.setFixedHeight(32)
        self.combo_autoguardado.addItem("Cada 3 segundos", 3000)
        self.combo_autoguardado.addItem("Al pausar la escritura (5 s)", 5000)
        self.combo_autoguardado.addItem("Cada minuto", 60000)
        grid.addWidget(_lbl("Frecuencia de autoguardado:"), 1, 0)
        grid.addWidget(self.combo_autoguardado, 1, 1)

        self.combo_respaldo_auto = QComboBox()
        self.combo_respaldo_auto.setFixedHeight(32)
        self.combo_respaldo_auto.addItem("Al cerrar el proyecto", "cerrar")
        self.combo_respaldo_auto.addItem("Una vez al día", "diario")
        self.combo_respaldo_auto.addItem("Nunca", "nunca")
        grid.addWidget(_lbl("Respaldo automático .zip:"), 2, 0)
        grid.addWidget(self.combo_respaldo_auto, 2, 1)

        self.combo_copias = QComboBox()
        self.combo_copias.setFixedHeight(32)
        self.combo_copias.addItem("Conservar últimas 10", 10)
        self.combo_copias.addItem("Conservar últimas 30", 30)
        self.combo_copias.addItem("Conservar todas", 0)
        grid.addWidget(_lbl("Copias a conservar:"), 3, 0)
        grid.addWidget(self.combo_copias, 3, 1)

        layout.addWidget(cont)

        fila_accion = QHBoxLayout()
        fila_accion.setSpacing(12)
        self.btn_respaldar_ahora = QPushButton("Crear respaldo .zip ahora")
        self.btn_respaldar_ahora.setProperty("variante", "accion")
        self.btn_respaldar_ahora.setFixedHeight(36)
        self.btn_respaldar_ahora.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_respaldar_ahora.setIcon(obtener_icono("ph.archive", color=t["on"], tamano=15))
        self.btn_respaldar_ahora.setIconSize(QSize(15, 15))
        self.btn_respaldar_ahora.setEnabled(bool(self.ruta_proyecto and Path(self.ruta_proyecto).exists()))
        self.btn_respaldar_ahora.clicked.connect(self._crear_respaldo_ahora)
        fila_accion.addWidget(self.btn_respaldar_ahora)

        self.lbl_ultimo_respaldo = QLabel("Último respaldo: —")
        self.lbl_ultimo_respaldo.setObjectName("pref_subtitulo")
        fila_accion.addWidget(self.lbl_ultimo_respaldo)
        fila_accion.addStretch(1)
        layout.addLayout(fila_accion)

        self._refrescar_ultimo_respaldo()
        layout.addStretch(1)
        return w

    def _crear_tab_atajos(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(14)

        lbl_tit = QLabel("ATAJOS DE TECLADO")
        lbl_tit.setObjectName("pref_sec_titulo")
        layout.addWidget(lbl_tit)

        self.grid_atajos = QGridLayout()
        self.grid_atajos.setHorizontalSpacing(24)
        self.grid_atajos.setVerticalSpacing(2)

        for idx, (desc, seq) in enumerate(self.atajos_info):
            fila_w = QFrame()
            fila_w.setObjectName("pref_atajo_fila")
            f_lay = QHBoxLayout(fila_w)
            f_lay.setContentsMargins(0, 6, 0, 6)
            lbl_d = QLabel(desc)
            lbl_d.setObjectName("pref_atajo_desc")
            lbl_s = QLabel(seq)
            lbl_s.setObjectName("pref_atajo_seq")
            f_lay.addWidget(lbl_d)
            f_lay.addStretch(1)
            f_lay.addWidget(lbl_s)
            self.grid_atajos.addWidget(fila_w, idx // 2, idx % 2)

        layout.addLayout(self.grid_atajos)
        layout.addStretch(1)
        return w

    def _cargar_valores(self):
        if hasattr(self, "combo_idioma"):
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
        if hasattr(self, "combo_fuente_libro"):
            from src.core.theme_manager import fuente_libro_predeterminada

            self.combo_fuente_libro.setCurrentFont(QFont(fuente_libro_predeterminada()))
        self.lbl_qss.setText(
            f"QSS adicional: {Path(self._qss_custom).name}" if self._qss_custom else "QSS adicional: Ninguno"
        )

        from src.core.config import ARCOS_ACTIVO_DEFECTO, CORRECTOR_ACTIVO_DEFECTO

        self.chk_ritmo.setChecked(self._settings.value("inspector/ritmo", True, type=bool))
        self.chk_repeticiones.setChecked(self._settings.value("inspector/repeticiones", True, type=bool))
        self.chk_sinonimos.setChecked(self._settings.value("inspector/sinonimos", True, type=bool))
        self.chk_arcos.setChecked(self._settings.value("inspector/arcos", ARCOS_ACTIVO_DEFECTO, type=bool))
        self.chk_diario.setChecked(self._settings.value("inspector/diario", True, type=bool))
        self.chk_notas.setChecked(self._settings.value("inspector/notas", True, type=bool))
        self.chk_corrector.setChecked(self._settings.value("editor/corrector_ortografico", CORRECTOR_ACTIVO_DEFECTO, type=bool))
        self.chk_olvidados.setChecked(self._settings.value("herramientas/olvidados_activo", True, type=bool))
        self.spin_olvidados.setValue(max(2, min(10, int(self._settings.value("herramientas/olvidados_umbral", 3, type=int) or 3))))
        raw_mul = str(self._settings.value("herramientas/muletillas", "") or "").strip()
        self.input_muletillas.setText(raw_mul if raw_mul else ", ".join(MULETILLAS_DEFECTO))
        self.chk_lt_online.blockSignals(True)
        self.chk_lt_online.setChecked(self._settings.value("herramientas/lt_activo", False, type=bool))
        self.chk_lt_online.blockSignals(False)
        lt_srv = str(self._settings.value("herramientas/lt_servidor", LT_SERVIDOR_DEFECTO) or "").strip()
        self.input_lt_servidor.setText(lt_srv or LT_SERVIDOR_DEFECTO)
        lt_usr = str(self._settings.value("herramientas/lt_usuario", "") or "").strip()
        self.input_lt_usuario.setText(lt_usr)
        self.input_lt_api_key.setText(cargar_api_key_lt(lt_usr))
        self._actualizar_estado_herramientas()
        self._actualizar_pie_privacidad_lt()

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

    def _toggle_lt_avanzado(self, abierto: bool) -> None:
        self.panel_lt_avanzado.setVisible(bool(abierto))
        self.btn_lt_avanzado.setText("▾ Avanzado" if abierto else "▸ Avanzado")

    def _actualizar_pie_privacidad_lt(self) -> None:
        activo = self.chk_lt_online.isChecked()
        if hasattr(self, "lbl_lt_listo"):
            self.lbl_lt_listo.setVisible(activo)
        if hasattr(self, "lbl_pie_privacidad"):
            self.lbl_pie_privacidad.setText(
                "Todo funciona en local, salvo la revisión gramatical en línea, que envía texto solo cuando pulsas «Revisar gramática»."
                if activo
                else "Todo funciona en local y sin conexión; tu manuscrito nunca sale del archivo .tinta."
            )

    def _abrir_ayuda_lt(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        raiz = Path(__file__).resolve().parents[3]
        ruta = raiz / "docs" / "manual" / "index.html"
        if ruta.exists():
            url = QUrl.fromLocalFile(str(ruta))
            url.setFragment("revision-gramatical")
            QDesktopServices.openUrl(url)

    def _on_lt_online_toggled(self, activado: bool) -> None:
        if activado:
            fecha = str(self._settings.value("herramientas/lt_consentimiento_fecha", "") or "").strip()
            if not fecha:
                tema_actual = getattr(self._tm, "tema_actual", "") or "papel"
                if mostrar_dialogo_consentimiento_lt(self, tema_actual):
                    self._settings.setValue(
                        "herramientas/lt_consentimiento_fecha",
                        datetime.now().isoformat(timespec="seconds"),
                    )
                else:
                    self.chk_lt_online.blockSignals(True)
                    self.chk_lt_online.setChecked(False)
                    self.chk_lt_online.blockSignals(False)
        self._actualizar_pie_privacidad_lt()

    def _importar_tema_json(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Importar tema (.json)", "", "Temas de Tinta Studio (*.json)"
        )
        if not ruta:
            return
        norm, errores, advertencias = instalar_tema_archivo(ruta)
        if errores or not norm:
            QMessageBox.warning(
                self,
                "Tema no válido",
                "No se pudo importar el tema:\n\n• " + "\n• ".join(errores),
            )
            return
        if advertencias:
            QMessageBox.information(
                self,
                "Contraste bajo",
                "El tema se importó, pero tiene avisos de contraste:\n\n• " + "\n• ".join(advertencias),
            )
        self._reconstruir_tarjetas_tema()
        self._seleccionar_tema_tarjeta(norm["id"])
        self._tema_inicial = norm["id"]
        self._papel_inicial = self._tm.papel_actual()
        self._tm.establecer_tema(norm["id"])

    def reject(self):
        if self._tm.tema_actual() != self._tema_inicial:
            self._tm.establecer_tema(self._tema_inicial)
        if self._tm.papel_actual() != self._papel_inicial:
            self._tm.establecer_papel(self._papel_inicial)
        super().reject()

    def _exportar_tema_actual(self):
        clave = self.combo_tema.currentData() or self._tm.tema_actual()
        self._exportar_tema_por_id(clave)

    def _exportar_tema_por_id(self, clave: str):
        sugerido = f"Tinta {TEMAS.get(clave, {}).get('nombre', clave)}.json"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar tema (.json)", sugerido, "Temas de Tinta Studio (*.json)"
        )
        if not ruta:
            return
        exportar_tema_json(clave, ruta)
        QMessageBox.information(self, "Exportar tema", f"Tema exportado a:\n{ruta}")

    def _eliminar_tema_por_id(self, clave: str):
        era_activo = (self._tm.tema_actual() == clave) or (self.combo_tema.currentData() == clave)
        if eliminar_tema_usuario(clave):
            self._reconstruir_tarjetas_tema()
            if era_activo:
                self._seleccionar_tema_tarjeta("pergamino")

    def _importar_qss(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar tema QSS", "", "Hojas de estilo (*.qss)")
        if ruta:
            self._qss_custom = ruta
            self.lbl_qss.setText(f"QSS adicional: {Path(ruta).name}")

    def _limpiar_qss(self):
        self._qss_custom = ""
        self.lbl_qss.setText("QSS adicional: Ninguno")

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
        idioma = self.combo_idioma.currentData() if hasattr(self, "combo_idioma") else self._tm.idioma_actual()
        tema = self.combo_tema.currentData()
        papel = self.combo_papel.currentData()

        if hasattr(self, "combo_fuente_libro"):
            self._settings.setValue("editor/fuente_libro_nuevo", self.combo_fuente_libro.currentFont().family())
        self._settings.setValue("inspector/ritmo", self.chk_ritmo.isChecked())
        self._settings.setValue("inspector/repeticiones", self.chk_repeticiones.isChecked())
        self._settings.setValue("inspector/sinonimos", self.chk_sinonimos.isChecked())
        self._settings.setValue("inspector/arcos", self.chk_arcos.isChecked())
        self._settings.setValue("inspector/diario", self.chk_diario.isChecked())
        self._settings.setValue("inspector/notas", self.chk_notas.isChecked())
        self._settings.setValue("editor/corrector_ortografico", self.chk_corrector.isChecked())
        self._settings.setValue("herramientas/olvidados_activo", self.chk_olvidados.isChecked())
        self._settings.setValue("herramientas/olvidados_umbral", self.spin_olvidados.value())
        self._settings.setValue("herramientas/muletillas", self.input_muletillas.text().strip())
        self._settings.setValue("herramientas/lt_activo", self.chk_lt_online.isChecked())
        lt_srv = self.input_lt_servidor.text().strip() or LT_SERVIDOR_DEFECTO
        lt_usr = self.input_lt_usuario.text().strip()
        self._settings.setValue("herramientas/lt_servidor", lt_srv)
        self._settings.setValue("herramientas/lt_usuario", lt_usr)
        guardar_api_key_lt(lt_usr, self.input_lt_api_key.text().strip())
        if hasattr(self, "catalogo_pred_editor"):
            guardar_catalogos_predeterminados(self.catalogo_pred_editor.obtener_catalogos())
        self._settings.setValue("seguridad/autoguardado_ms", self.combo_autoguardado.currentData())
        self._settings.setValue("seguridad/respaldo_auto", self.combo_respaldo_auto.currentData())
        self._settings.setValue("seguridad/copias_conservar", self.combo_copias.currentData())

        self._tm.aplicar_configuracion(
            tema=tema,
            papel=papel,
            qss_extra=self._qss_custom,
            idioma=idioma,
        )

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
                "arcos": self.chk_arcos.isChecked(),
                "diario": self.chk_diario.isChecked(),
                "notas": self.chk_notas.isChecked(),
                "corrector": self.chk_corrector.isChecked(),
            },
            "languagetool": self.chk_lt_online.isChecked(),
        }
        self.preferencias_aplicadas.emit(datos)
        self.accept()
