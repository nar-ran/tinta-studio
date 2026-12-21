from html import escape
from typing import List
import shiboken6
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QComboBox,
    QPushButton, QFrame, QListWidget, QListWidgetItem, QCheckBox,
    QLineEdit, QFileDialog, QMessageBox, QGraphicsDropShadowEffect, QProgressDialog,
    QButtonGroup
)
from PySide6.QtCore import Qt, QSize, QThreadPool
from PySide6.QtGui import QCursor, QColor

from src.core.export_docx import exportar_a_docx, html_a_parrafos
from src.core.export_epub import exportar_a_epub
from src.core.icon_manager import obtener_icono
from src.core.tareas_async import TareaRunnable
from src.core.theme_manager import PAPELES_COLORES, PAPELES_TINTAS, ThemeManager, obtener_paleta, obtener_estilo_dialogos


class ExportDialog(QDialog):
    def __init__(
        self,
        titulo_obra: str,
        capitulos: List[dict],
        autor_defecto: str = "",
        interlineado_proyecto: float = 1.5,
        idioma: str = "es",
        recursos: list | None = None,
        config_pagina: dict | None = None,
        tema: str | None = None,
        fuente_libro: str = "",
        parent=None
    ):
        super().__init__(parent)
        self.setObjectName("ExportDialog")
        self.titulo_obra = titulo_obra or "Manuscrito"
        from src.core.theme_manager import fuente_libro_predeterminada

        self.fuente_libro = (fuente_libro or "").strip() or fuente_libro_predeterminada()
        self.capitulos = capitulos or []
        self.autor_defecto = autor_defecto
        self.interlineado_proyecto = float(interlineado_proyecto or 1.5)
        self.idioma = idioma or "es"
        self.recursos = list(recursos or [])
        self.config_pagina = dict(config_pagina or {})
        self.ruta_portada_img: str | None = None
        self.tema = tema or ThemeManager.instancia().tema_actual()
        self.paleta = obtener_paleta(self.tema)

        self.setWindowTitle("Exportar manuscrito")
        self.setFixedWidth(920)
        self.setModal(True)

        self._inicializar_ui()
        self._aplicar_estilo()
        self._aplicar_preset_exportacion("editorial")
        self._cargar_capitulos()
        self._actualizar_resumen_y_vista_previa()
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", ThemeManager.instancia().tema_actual())
        self.paleta = dict(paleta)
        self._aplicar_estilo()
        self._aplicar_preset_exportacion("editorial")
        self._cargar_capitulos()
        self._actualizar_resumen_y_vista_previa()

    def _inicializar_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # Cabecera estilo mockup
        header = QFrame()
        header.setObjectName("export_header")
        header.setFixedHeight(44)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(18, 0, 12, 0)
        h_layout.setSpacing(10)

        lbl_ic = QLabel()
        lbl_ic.setPixmap(obtener_icono("ph.file-text", color=self.paleta["gold"], tamano=16).pixmap(16, 16))
        h_layout.addWidget(lbl_ic)

        lbl_titulo = QLabel("EXPORTAR MANUSCRITO")
        lbl_titulo.setObjectName("export_header_titulo")
        h_layout.addWidget(lbl_titulo)
        h_layout.addStretch(1)
        raiz.addWidget(header)

        # Cuerpo: 2 columnas (configuración a la izquierda, vista previa a la derecha)
        cuerpo = QFrame()
        cuerpo_layout = QHBoxLayout(cuerpo)
        cuerpo_layout.setContentsMargins(22, 18, 22, 18)
        cuerpo_layout.setSpacing(24)

        # --- Columna Izquierda ---
        col_izq = QVBoxLayout()
        col_izq.setSpacing(14)

        fila_presets = QHBoxLayout()
        seg_presets = QFrame()
        seg_presets.setObjectName("seg_grupo")
        seg_lay = QHBoxLayout(seg_presets)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)
        grp_presets = QButtonGroup(seg_presets)
        grp_presets.setExclusive(True)

        self.btn_preset_editorial = QPushButton("Estándar editorial / certamen")
        self.btn_preset_editorial.setProperty("seg_opcion", True)
        self.btn_preset_editorial.setCheckable(True)
        self.btn_preset_editorial.setChecked(True)
        self.btn_preset_editorial.setFixedHeight(24)
        self.btn_preset_editorial.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_preset_editorial.clicked.connect(lambda: self._aplicar_preset_exportacion("editorial"))
        grp_presets.addButton(self.btn_preset_editorial)
        seg_lay.addWidget(self.btn_preset_editorial)

        self.btn_preset_manuscrito = QPushButton("Como en el manuscrito")
        self.btn_preset_manuscrito.setProperty("seg_opcion", True)
        self.btn_preset_manuscrito.setCheckable(True)
        self.btn_preset_manuscrito.setFixedHeight(24)
        self.btn_preset_manuscrito.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_preset_manuscrito.clicked.connect(lambda: self._aplicar_preset_exportacion("manuscrito"))
        grp_presets.addButton(self.btn_preset_manuscrito)
        seg_lay.addWidget(self.btn_preset_manuscrito)

        fila_presets.addWidget(seg_presets)
        fila_presets.addStretch(1)
        col_izq.addLayout(fila_presets)

        # Formato de salida
        fila_fmt = QGridLayout()
        fila_fmt.setColumnMinimumWidth(0, 130)
        fila_fmt.setHorizontalSpacing(12)

        lbl_fmt = QLabel("Formato de salida")
        lbl_fmt.setObjectName("export_label")
        fila_fmt.addWidget(lbl_fmt, 0, 0)

        self.combo_formato = QComboBox()
        self.combo_formato.setFixedHeight(32)
        self.combo_formato.addItem("Word (.docx) · manuscrito editorial", "docx")
        self.combo_formato.addItem("ePub (.epub) · libro electrónico", "epub")
        self.combo_formato.currentIndexChanged.connect(self._on_formato_cambiado)
        fila_fmt.addWidget(self.combo_formato, 0, 1)
        col_izq.addLayout(fila_fmt)

        # Estándar editorial
        lbl_estandar = QLabel("ESTÁNDAR EDITORIAL")
        lbl_estandar.setObjectName("export_seccion_titulo")
        col_izq.addWidget(lbl_estandar)

        grid_est = QGridLayout()
        grid_est.setColumnMinimumWidth(0, 130)
        grid_est.setHorizontalSpacing(12)
        grid_est.setVerticalSpacing(8)

        lbl_tip = QLabel("Tipografía")
        lbl_tip.setObjectName("export_label")
        self.combo_tipografia = QComboBox()
        self.combo_tipografia.setFixedHeight(30)
        self.combo_tipografia.addItem("Igual que el libro (tal como está escrito)", None)
        self.combo_tipografia.addItem("Times New Roman (12 pt)", "Times New Roman")
        self.combo_tipografia.addItem("Courier New (12 pt)", "Courier New")
        self.combo_tipografia.currentIndexChanged.connect(self._actualizar_resumen_y_vista_previa)
        grid_est.addWidget(lbl_tip, 0, 0)
        grid_est.addWidget(self.combo_tipografia, 0, 1)

        lbl_lh = QLabel("Interlineado")
        lbl_lh.setObjectName("export_label")
        self.combo_interlineado = QComboBox()
        self.combo_interlineado.setFixedHeight(30)
        self.combo_interlineado.addItem(f"Estilos del manuscrito ({self.interlineado_proyecto:.1f})", None)
        self.combo_interlineado.addItem("Doble (2.0) · exigido en certámenes", 2.0)
        self.combo_interlineado.addItem("1.5 líneas", 1.5)
        self.combo_interlineado.currentIndexChanged.connect(self._actualizar_resumen_y_vista_previa)
        grid_est.addWidget(lbl_lh, 1, 0)
        grid_est.addWidget(self.combo_interlineado, 1, 1)

        lbl_mar = QLabel("Márgenes")
        lbl_mar.setObjectName("export_label")
        self.combo_margenes = QComboBox()
        self.combo_margenes.setFixedHeight(30)
        if self.config_pagina:
            preset = self.config_pagina.get("margen_preset", "Del proyecto")
            m_izq_cm = round(float(self.config_pagina.get("margen_izq_mm", 16)) / 10.0, 2)
            self.combo_margenes.addItem(f"Del manuscrito ({preset}: {m_izq_cm:.2f} cm)", "proyecto")
        self.combo_margenes.addItem("2.54 cm en los 4 lados (1 pulg.)", 2.54)
        self.combo_margenes.addItem("2.00 cm en los 4 lados", 2.0)
        grid_est.addWidget(lbl_mar, 2, 0)
        grid_est.addWidget(self.combo_margenes, 2, 1)

        lbl_san = QLabel("Sangría de párrafo")
        lbl_san.setObjectName("export_label")
        self.combo_sangria = QComboBox()
        self.combo_sangria.setFixedHeight(30)
        self.combo_sangria.addItem("1.27 cm (primera línea)", 1.27)
        self.combo_sangria.addItem("Sin sangría", 0.0)
        self.combo_sangria.currentIndexChanged.connect(self._actualizar_resumen_y_vista_previa)
        grid_est.addWidget(lbl_san, 3, 0)
        grid_est.addWidget(self.combo_sangria, 3, 1)

        col_izq.addLayout(grid_est)

        # Capítulos a incluir
        fila_cap_hdr = QHBoxLayout()
        lbl_caps = QLabel("CAPÍTULOS A INCLUIR")
        lbl_caps.setObjectName("export_seccion_titulo")
        fila_cap_hdr.addWidget(lbl_caps)

        fila_cap_hdr.addStretch(1)

        self.btn_marcar_todos = QPushButton("Marcar todos")
        self.btn_marcar_todos.setObjectName("export_btn_link")
        self.btn_marcar_todos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_marcar_todos.clicked.connect(lambda: self._marcar_todos(True))
        fila_cap_hdr.addWidget(self.btn_marcar_todos)

        self.btn_desmarcar_todos = QPushButton("Desmarcar todos")
        self.btn_desmarcar_todos.setObjectName("export_btn_link")
        self.btn_desmarcar_todos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_desmarcar_todos.clicked.connect(lambda: self._marcar_todos(False))
        fila_cap_hdr.addWidget(self.btn_desmarcar_todos)

        self.lbl_resumen_caps = QLabel("0 de 0 seleccionados")
        self.lbl_resumen_caps.setObjectName("export_resumen_caps")
        fila_cap_hdr.addWidget(self.lbl_resumen_caps)
        col_izq.addLayout(fila_cap_hdr)

        self.lista_capitulos = QListWidget()
        self.lista_capitulos.setObjectName("lista_capitulos_exportar")
        self.lista_capitulos.setFixedHeight(135)
        self.lista_capitulos.itemChanged.connect(lambda _: self._actualizar_resumen_y_vista_previa())
        col_izq.addWidget(self.lista_capitulos)

        self.chk_solo_final = QCheckBox("Exportar solo capítulos en estado final")
        self.chk_solo_final.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.chk_solo_final.toggled.connect(self._filtrar_solo_final)
        col_izq.addWidget(self.chk_solo_final)

        # Opciones adicionales
        lbl_opc = QLabel("OPCIONES ADICIONALES")
        lbl_opc.setObjectName("export_seccion_titulo")
        col_izq.addWidget(lbl_opc)

        self.chk_portada = QCheckBox("Incluir portada formal (título y seudónimo)")
        self.chk_portada.setChecked(True)
        self.chk_portada.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.chk_portada.toggled.connect(self._on_portada_toggled)
        col_izq.addWidget(self.chk_portada)

        fila_seu = QHBoxLayout()
        fila_seu.setContentsMargins(22, 0, 0, 0)
        lbl_seu = QLabel("Seudónimo / Autor")
        lbl_seu.setObjectName("export_label")
        fila_seu.addWidget(lbl_seu)
        self.input_seudonimo = QLineEdit(self.autor_defecto)
        self.input_seudonimo.setObjectName("export_input")
        self.input_seudonimo.setPlaceholderText("Nombre o seudónimo para certámenes…")
        self.input_seudonimo.setFixedHeight(28)
        fila_seu.addWidget(self.input_seudonimo, 1)
        col_izq.addLayout(fila_seu)

        self.chk_numeracion = QCheckBox("Numerar páginas y encabezado con título de la obra")
        self.chk_numeracion.setChecked(True)
        self.chk_numeracion.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.chk_numeracion.toggled.connect(self._actualizar_resumen_y_vista_previa)
        col_izq.addWidget(self.chk_numeracion)

        cuerpo_layout.addLayout(col_izq, 1)

        # --- Columna Derecha: Vista previa ---
        col_der = QVBoxLayout()
        col_der.setSpacing(10)

        lbl_prev_hdr = QLabel("VISTA PREVIA · PÁGINA 1")
        lbl_prev_hdr.setObjectName("export_seccion_titulo")
        col_der.addWidget(lbl_prev_hdr)

        self.preview_hoja = QFrame()
        self.preview_hoja.setObjectName("export_preview_hoja")
        self.preview_hoja.setFixedSize(310, 415)

        sombra = QGraphicsDropShadowEffect(self.preview_hoja)
        sombra.setBlurRadius(24)
        sombra.setOffset(0, 6)
        sombra.setColor(QColor(0, 0, 0, 50))
        self.preview_hoja.setGraphicsEffect(sombra)

        prev_layout = QVBoxLayout(self.preview_hoja)
        prev_layout.setContentsMargins(32, 30, 32, 24)
        prev_layout.setSpacing(10)

        self.lbl_prev_cap = QLabel("")
        self.lbl_prev_cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_prev_cap.setWordWrap(True)
        prev_layout.addWidget(self.lbl_prev_cap)

        self.lbl_prev_cuerpo = QLabel("")
        self.lbl_prev_cuerpo.setAlignment(Qt.AlignmentFlag.AlignJustify | Qt.AlignmentFlag.AlignTop)
        self.lbl_prev_cuerpo.setWordWrap(True)
        self.lbl_prev_cuerpo.setTextFormat(Qt.TextFormat.RichText)
        prev_layout.addWidget(self.lbl_prev_cuerpo, 1)

        self.lbl_prev_pie = QLabel("")
        self.lbl_prev_pie.setAlignment(Qt.AlignmentFlag.AlignRight)
        prev_layout.addWidget(self.lbl_prev_pie)

        col_der.addWidget(self.preview_hoja)
        col_der.addStretch(1)
        cuerpo_layout.addLayout(col_der)

        raiz.addWidget(cuerpo, 1)

        # Footer
        footer = QFrame()
        footer.setObjectName("export_footer")
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(22, 12, 22, 12)

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setObjectName("btn_dialog_cancelar")
        self.btn_cancelar.setFixedHeight(34)
        self.btn_cancelar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cancelar.clicked.connect(self.reject)
        f_layout.addWidget(self.btn_cancelar)

        f_layout.addStretch(1)

        self.btn_exportar = QPushButton("Generar archivo Word (.docx)")
        self.btn_exportar.setObjectName("btn_exportar")
        self.btn_exportar.setFixedHeight(34)
        self.btn_exportar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_exportar.setIcon(obtener_icono("ph.file-text", color=self.paleta["on"], tamano=15))
        self.btn_exportar.setIconSize(QSize(15, 15))
        self.btn_exportar.clicked.connect(self._ejecutar_exportacion)
        f_layout.addWidget(self.btn_exportar)

        raiz.addWidget(footer)

    def _cargar_capitulos(self):
        self.lista_capitulos.blockSignals(True)
        self.lista_capitulos.clear()
        for cap in self.capitulos:
            num = cap.get("num", "")
            titulo = cap.get("titulo", "Sin título")
            palabras = cap.get("palabras", 0)
            etiqueta = f"{num} · {titulo}" if num else titulo
            etiqueta += f"   ({palabras:,} pal.)".replace(",", ".")

            item = QListWidgetItem(etiqueta, self.lista_capitulos)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setData(Qt.ItemDataRole.UserRole, cap)
        self.lista_capitulos.blockSignals(False)

    def _aplicar_preset_exportacion(self, modo: str):
        es_ed = modo == "editorial"
        self.btn_preset_editorial.setChecked(es_ed)
        self.btn_preset_manuscrito.setChecked(not es_ed)
        if es_ed:
            idx_t = self.combo_tipografia.findData("Times New Roman")
            if idx_t >= 0:
                self.combo_tipografia.setCurrentIndex(idx_t)
            idx_l = self.combo_interlineado.findData(2.0)
            if idx_l >= 0:
                self.combo_interlineado.setCurrentIndex(idx_l)
            idx_m = self.combo_margenes.findData(2.54)
            if idx_m >= 0:
                self.combo_margenes.setCurrentIndex(idx_m)
            idx_s = self.combo_sangria.findData(1.27)
            if idx_s >= 0:
                self.combo_sangria.setCurrentIndex(idx_s)
        else:
            idx_t = self.combo_tipografia.findData(None)
            if idx_t >= 0:
                self.combo_tipografia.setCurrentIndex(idx_t)
            idx_l = self.combo_interlineado.findData(None)
            if idx_l >= 0:
                self.combo_interlineado.setCurrentIndex(idx_l)
            idx_m = self.combo_margenes.findData("proyecto")
            if idx_m >= 0:
                self.combo_margenes.setCurrentIndex(idx_m)
            idx_s = self.combo_sangria.findData(0.0)
            if idx_s >= 0:
                self.combo_sangria.setCurrentIndex(idx_s)
        self._actualizar_resumen_y_vista_previa()

    def _filtrar_solo_final(self, solo_final: bool):
        self.lista_capitulos.blockSignals(True)
        for i in range(self.lista_capitulos.count()):
            item = self.lista_capitulos.item(i)
            cap = item.data(Qt.ItemDataRole.UserRole) or {}
            if solo_final:
                est = (cap.get("estado") or "borrador").lower()
                item.setCheckState(Qt.CheckState.Checked if est == "final" else Qt.CheckState.Unchecked)
            else:
                item.setCheckState(Qt.CheckState.Checked)
        self.lista_capitulos.blockSignals(False)
        self._actualizar_resumen_y_vista_previa()

    def _marcar_todos(self, marcar: bool):
        estado = Qt.CheckState.Checked if marcar else Qt.CheckState.Unchecked
        self.lista_capitulos.blockSignals(True)
        for i in range(self.lista_capitulos.count()):
            self.lista_capitulos.item(i).setCheckState(estado)
        self.lista_capitulos.blockSignals(False)
        self._actualizar_resumen_y_vista_previa()

    def _on_portada_toggled(self, activo: bool):
        self.input_seudonimo.setEnabled(activo)
        self._actualizar_resumen_y_vista_previa()

    def _on_formato_cambiado(self):
        fmt = self.combo_formato.currentData()
        if fmt == "epub":
            self.btn_exportar.setText("Generar libro electrónico (.epub)")
            self.btn_exportar.setIcon(obtener_icono("ph.book-bookmark", color=self.paleta["on"], tamano=15))
            self.chk_numeracion.setEnabled(False)
        else:
            self.btn_exportar.setText("Generar archivo Word (.docx)")
            self.btn_exportar.setIcon(obtener_icono("ph.file-text", color=self.paleta["on"], tamano=15))
            self.chk_numeracion.setEnabled(True)
        self._actualizar_resumen_y_vista_previa()

    def obtener_capitulos_seleccionados(self) -> List[dict]:
        seleccionados = []
        for i in range(self.lista_capitulos.count()):
            item = self.lista_capitulos.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                cap = item.data(Qt.ItemDataRole.UserRole)
                if cap:
                    seleccionados.append(cap)
        return seleccionados

    def _actualizar_resumen_y_vista_previa(self):
        total = self.lista_capitulos.count()
        seleccionados = self.obtener_capitulos_seleccionados()
        self.lbl_resumen_caps.setText(f"{len(seleccionados)} de {total} seleccionados")

        fuente = self.combo_tipografia.currentData() or self.fuente_libro
        lh = self.combo_interlineado.currentData() or self.interlineado_proyecto
        sangria = self.combo_sangria.currentData()
        sangria_px = 18 if (sangria is None or sangria > 0) else 0

        bloques_html = ""
        if seleccionados:
            cap0 = seleccionados[0]
            num = cap0.get("num", "")
            titulo = cap0.get("titulo", "")
            encabezado = f"{num}: {titulo}".upper() if num else titulo.upper()
            parrafos = html_a_parrafos(cap0.get("contenido", ""))[:3]
            line_h_pct = int(lh * 100)
            if parrafos:
                for p in parrafos:
                    frags = []
                    restantes = 260
                    for seg in p.segmentos:
                        if restantes <= 0:
                            break
                        if seg.es_salto_linea:
                            frags.append("<br/>")
                            continue
                        trozo = seg.texto[:restantes]
                        restantes -= len(trozo)
                        t_seg = escape(trozo)
                        if seg.negrita:
                            t_seg = f"<b>{t_seg}</b>"
                        if seg.cursiva:
                            t_seg = f"<i>{t_seg}</i>"
                        if seg.subrayado:
                            t_seg = f"<u>{t_seg}</u>"
                        frags.append(t_seg)
                    bloques_html += (
                        f"<p style='text-align:{p.alineacion}; text-indent:{sangria_px}px; "
                        f"line-height:{line_h_pct}%; margin:0 0 6px 0;'>{''.join(frags)}</p>"
                    )
            else:
                bloques_html = "<p>Este capítulo aún no contiene texto.</p>"
        else:
            encabezado = "SIN CAPÍTULOS SELECCIONADOS"
            bloques_html = "<p>Marca al menos un capítulo para previsualizar el formato editorial.</p>"

        tinta_imp = PAPELES_TINTAS["blanco"]
        self.lbl_prev_cap.setStyleSheet(
            f"font-family: '{fuente}'; font-size: 10px; font-weight: bold; color: {tinta_imp}; letter-spacing: 1px;"
        )
        self.lbl_prev_cap.setText(encabezado)

        self.lbl_prev_cuerpo.setStyleSheet(f"font-family: '{fuente}'; font-size: 9px; color: {tinta_imp};")
        self.lbl_prev_cuerpo.setText(bloques_html)

        if self.chk_numeracion.isChecked() and self.combo_formato.currentData() == "docx":
            self.lbl_prev_pie.setStyleSheet(
                f"font-family: '{fuente}'; font-size: 8px; color: {self.paleta['muted']};"
            )
            self.lbl_prev_pie.setText(f"{self.titulo_obra} · 1")
        else:
            self.lbl_prev_pie.setText("")

    def _ejecutar_exportacion(self):
        seleccionados = self.obtener_capitulos_seleccionados()
        if not seleccionados:
            QMessageBox.warning(self, "Exportar manuscrito", "Selecciona al menos un capítulo para exportar.")
            return

        fmt = self.combo_formato.currentData()
        ext = "epub" if fmt == "epub" else "docx"
        filtro = "Libro electrónico (*.epub)" if fmt == "epub" else "Documento Word (*.docx)"
        nombre_sugerido = f"{self.titulo_obra}.{ext}".replace(" ", "_")

        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar manuscrito", nombre_sugerido, filtro)
        if not ruta:
            return

        tipografia = self.combo_tipografia.currentData()
        lh_val = self.combo_interlineado.currentData()
        interlineado = float(lh_val) if lh_val is not None else self.interlineado_proyecto
        margen_sel = self.combo_margenes.currentData()
        margen_cm = 2.54 if margen_sel == "proyecto" else float(margen_sel or 2.54)
        sangria_cm = float(self.combo_sangria.currentData() if self.combo_sangria.currentData() is not None else 1.27)
        incluir_portada = self.chk_portada.isChecked()
        seudonimo = self.input_seudonimo.text()
        numerar = self.chk_numeracion.isChecked()

        datos_copiados = [dict(c) for c in seleccionados]
        titulo_copia = str(self.titulo_obra)
        recursos_copiados = [dict(r) for r in self.recursos]

        progreso = QProgressDialog("Exportando manuscrito…", "Cancelar", 0, 0, self)
        progreso.setWindowTitle("Exportar")
        progreso.setWindowModality(Qt.WindowModality.WindowModal)
        progreso.setMinimumDuration(0)
        progreso.show()
        self.btn_exportar.setEnabled(False)

        if fmt == "epub":
            tarea = TareaRunnable(
                exportar_a_epub,
                ruta_salida=ruta,
                titulo_obra=titulo_copia,
                capitulos=datos_copiados,
                tipografia=tipografia,
                interlineado=interlineado,
                sangria_cm=sangria_cm,
                incluir_portada=incluir_portada,
                seudonimo=seudonimo,
                idioma=self.idioma,
                recursos=recursos_copiados,
                ruta_portada_img=self.ruta_portada_img,
            )
        else:
            kwargs_pag = {}
            if self.config_pagina:
                w_mm = float(self.config_pagina.get("ancho_mm", 210))
                h_mm = float(self.config_pagina.get("alto_mm", 297))
                if self.config_pagina.get("orientacion") == "horizontal":
                    w_mm, h_mm = h_mm, w_mm
                kwargs_pag["ancho_mm"] = w_mm
                kwargs_pag["alto_mm"] = h_mm
                if margen_sel == "proyecto":
                    kwargs_pag["margen_sup_cm"] = float(self.config_pagina.get("margen_sup_mm", 16)) / 10.0
                    kwargs_pag["margen_inf_cm"] = float(self.config_pagina.get("margen_inf_mm", 16)) / 10.0
                    kwargs_pag["margen_izq_cm"] = float(self.config_pagina.get("margen_izq_mm", 16)) / 10.0
                    kwargs_pag["margen_der_cm"] = float(self.config_pagina.get("margen_der_mm", 16)) / 10.0

            tarea = TareaRunnable(
                exportar_a_docx,
                ruta_salida=ruta,
                titulo_obra=titulo_copia,
                capitulos=datos_copiados,
                tipografia=tipografia,
                interlineado=interlineado,
                margen_cm=margen_cm,
                sangria_cm=sangria_cm,
                incluir_portada=incluir_portada,
                seudonimo=seudonimo,
                numerar_paginas=numerar,
                recursos=recursos_copiados,
                **kwargs_pag,
            )

        self._progreso_export = progreso
        self._tarea_export = tarea
        progreso.canceled.connect(self._on_export_cancelado)
        tarea.signals.terminado.connect(self._on_export_ok, Qt.ConnectionType.QueuedConnection)
        tarea.signals.error.connect(self._on_export_err, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(tarea)

    def _on_export_cancelado(self) -> None:
        if getattr(self, "_tarea_export", None) is not None:
            self._tarea_export.cancelar()
        self.btn_exportar.setEnabled(True)

    def _on_export_ok(self, archivo_final) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = getattr(self, "_tarea_export", None)
        if tarea is not None and tarea.cancelada:
            return
        self._tarea_export = None
        prog = getattr(self, "_progreso_export", None)
        if prog is not None and shiboken6.isValid(prog):
            prog.close()
        self.btn_exportar.setEnabled(True)
        QMessageBox.information(
            self,
            "Exportación completada",
            f"Manuscrito exportado con éxito en:\n{archivo_final}"
        )
        self.accept()

    def _on_export_err(self, msg: str) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = getattr(self, "_tarea_export", None)
        if tarea is not None and tarea.cancelada:
            return
        self._tarea_export = None
        prog = getattr(self, "_progreso_export", None)
        if prog is not None and shiboken6.isValid(prog):
            prog.close()
        self.btn_exportar.setEnabled(True)
        QMessageBox.critical(self, "Error al exportar", f"No se pudo generar el archivo:\n{msg}")

    def _aplicar_estilo(self):
        t = self.paleta
        base_qss = obtener_estilo_dialogos(self.tema)
        self.setStyleSheet(base_qss + f"""
            #export_header, #export_footer {{
                background-color: {t['panel']};
                border-bottom: 1px solid {t['line']};
            }}
            #export_footer {{
                border-bottom: none;
                border-top: 1px solid {t['line']};
            }}
            #export_header_titulo {{
                font-size: 12px;
                font-weight: 600;
                letter-spacing: 1px;
                color: {t['head']};
            }}
            #export_seccion_titulo {{
                font-size: 11px;
                font-weight: 600;
                letter-spacing: 1px;
                color: {t['muted']};
            }}
            #export_label, #export_resumen_caps {{
                font-size: 12px;
                color: {t['muted']};
            }}
            #lista_capitulos_exportar {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 4px;
                color: {t['text']};
                font-size: 12.5px;
            }}
            #lista_capitulos_exportar::item {{
                padding: 5px 8px;
                border-radius: 3px;
            }}
            #lista_capitulos_exportar::item:hover {{
                background-color: {t['hover']};
            }}
            #export_preview_hoja {{
                background-color: {PAPELES_COLORES['blanco']};
                border-radius: 2px;
            }}
            #btn_dialog_cancelar {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 16px;
                color: {t['text']};
                font-size: 13px;
            }}
            #btn_dialog_cancelar:hover {{
                background-color: {t['hover']};
            }}
            #btn_exportar {{
                background-color: {t['gold']};
                border: none;
                border-radius: 4px;
                padding: 0 18px;
                color: {t['on']};
                font-size: 13px;
                font-weight: 600;
            }}
            #btn_exportar:hover {{
                background-color: {t['gold_hover']};
            }}
        """)
