from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
import shiboken6
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QLineEdit, QFileDialog, QMessageBox, QProgressDialog, QScrollArea, QWidget
)
from PySide6.QtCore import Qt, QSize, QThreadPool, Signal
from PySide6.QtGui import QCursor

from src.core.backup_service import (
    crear_respaldo,
    inspeccionar_respaldo_zip,
    listar_respaldos,
    obtener_carpeta_respaldos_defecto,
    obtener_ultimo_respaldo,
    restaurar_respaldo,
)
from src.core.icon_manager import obtener_icono
from src.core.tareas_async import TareaRunnable
from src.core.theme_manager import obtener_paleta, ThemeManager


class BackupDialog(QDialog):
    proyecto_restaurado_solicitado = Signal(str)

    def __init__(
        self,
        ruta_proyecto: str,
        carpeta_respaldos: Optional[str] = None,
        antes_de_respaldar: Optional[Callable[[], bool]] = None,
        tema: Optional[str] = None,
        parent=None
    ):
        super().__init__(parent)
        self.ruta_proyecto = str(ruta_proyecto)
        self.antes_de_respaldar = antes_de_respaldar
        self.tema = tema or ThemeManager.instancia().tema_actual()
        self.paleta = obtener_paleta(self.tema)

        self.carpeta_destino = (
            carpeta_respaldos
            if carpeta_respaldos
            else str(obtener_carpeta_respaldos_defecto(self.ruta_proyecto))
        )

        self.setWindowTitle("Seguridad y respaldos")
        self.setFixedWidth(540)
        self.setModal(True)

        self._inicializar_ui()
        self._aplicar_estilo()
        self._actualizar_estado_respaldo()
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", ThemeManager.instancia().tema_actual())
        self.paleta = dict(paleta)
        if hasattr(self, "_aplicar_estilo"):
            self._aplicar_estilo()

    def _inicializar_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        # Cabecera
        fila_header = QHBoxLayout()
        fila_header.setSpacing(8)
        lbl_icon = QLabel()
        lbl_icon.setPixmap(obtener_icono("ph.shield-check", color=self.paleta["green"], tamano=18).pixmap(18, 18))
        fila_header.addWidget(lbl_icon)

        lbl_titulo = QLabel("SEGURIDAD Y RESPALDOS (.ZIP)")
        lbl_titulo.setObjectName("dialog_titulo")
        fila_header.addWidget(lbl_titulo)
        fila_header.addStretch(1)
        layout.addLayout(fila_header)

        lbl_desc = QLabel(
            "Tus manuscritos viven en local. Crea copias comprimidas .zip del archivo .tinta "
            "para proteger tu avance ante cualquier imprevisto."
        )
        lbl_desc.setObjectName("dialog_desc")
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_desc)

        # Tarjeta de estado del último respaldo
        self.card_estado = QFrame()
        self.card_estado.setObjectName("backup_card")
        card_layout = QVBoxLayout(self.card_estado)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(4)

        lbl_card_sub = QLabel("ESTADO DEL ÚLTIMO RESPALDO")
        lbl_card_sub.setObjectName("backup_card_titulo")
        card_layout.addWidget(lbl_card_sub)

        self.lbl_ultimo_respaldo = QLabel("")
        self.lbl_ultimo_respaldo.setObjectName("backup_card_texto")
        self.lbl_ultimo_respaldo.setWordWrap(True)
        card_layout.addWidget(self.lbl_ultimo_respaldo)

        self.lbl_ubicacion_zip = QLabel("")
        self.lbl_ubicacion_zip.setObjectName("backup_card_ruta")
        self.lbl_ubicacion_zip.setWordWrap(True)
        card_layout.addWidget(self.lbl_ubicacion_zip)

        layout.addWidget(self.card_estado)

        # Carpeta de destino
        lbl_carpeta = QLabel("Carpeta de respaldos")
        lbl_carpeta.setObjectName("dialog_label")
        layout.addWidget(lbl_carpeta)

        fila_carpeta = QHBoxLayout()
        fila_carpeta.setSpacing(8)
        self.input_carpeta = QLineEdit(self.carpeta_destino)
        self.input_carpeta.setObjectName("backup_input_carpeta")
        self.input_carpeta.setReadOnly(True)
        self.input_carpeta.setFixedHeight(32)
        fila_carpeta.addWidget(self.input_carpeta, 1)

        self.btn_examinar = QPushButton("Examinar")
        self.btn_examinar.setObjectName("btn_dialog_secundario")
        self.btn_examinar.setFixedHeight(32)
        self.btn_examinar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_examinar.clicked.connect(self._seleccionar_carpeta)
        fila_carpeta.addWidget(self.btn_examinar)
        layout.addLayout(fila_carpeta)

        # Lista de respaldos disponibles con botón «Restaurar…»
        lbl_lista = QLabel("Respaldos disponibles en esta carpeta")
        lbl_lista.setObjectName("dialog_label")
        layout.addWidget(lbl_lista)

        scroll_resp = QScrollArea()
        scroll_resp.setWidgetResizable(True)
        scroll_resp.setFixedHeight(150)
        scroll_resp.setFrameShape(QFrame.Shape.StyledPanel)
        cont_resp = QWidget()
        self.layout_lista_respaldos = QVBoxLayout(cont_resp)
        self.layout_lista_respaldos.setContentsMargins(8, 8, 8, 8)
        self.layout_lista_respaldos.setSpacing(6)
        scroll_resp.setWidget(cont_resp)
        layout.addWidget(scroll_resp)

        # Banner / toast de éxito (oculto hasta crear respaldo)
        self.banner_exito = QFrame()
        self.banner_exito.setObjectName("backup_banner_exito")
        banner_layout = QHBoxLayout(self.banner_exito)
        banner_layout.setContentsMargins(12, 8, 12, 8)
        banner_layout.setSpacing(8)

        lbl_ok_icon = QLabel()
        lbl_ok_icon.setPixmap(obtener_icono("ph.check-circle", color=self.paleta["green"], tamano=16).pixmap(16, 16))
        banner_layout.addWidget(lbl_ok_icon)

        self.lbl_exito = QLabel("¡Copia de seguridad guardada con éxito!")
        self.lbl_exito.setObjectName("backup_banner_texto")
        banner_layout.addWidget(self.lbl_exito, 1)
        self.banner_exito.hide()
        layout.addWidget(self.banner_exito)

        # Botones de acción
        fila_acciones = QHBoxLayout()
        fila_acciones.setSpacing(10)

        self.btn_crear_respaldo = QPushButton("Crear Respaldo .zip Ahora")
        self.btn_crear_respaldo.setObjectName("btn_crear_respaldo")
        self.btn_crear_respaldo.setFixedHeight(36)
        self.btn_crear_respaldo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_crear_respaldo.setIcon(obtener_icono("ph.archive", color=self.paleta["on"], tamano=15))
        self.btn_crear_respaldo.setIconSize(QSize(15, 15))
        self.btn_crear_respaldo.clicked.connect(self._ejecutar_respaldo)
        fila_acciones.addWidget(self.btn_crear_respaldo, 1)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setObjectName("btn_dialog_secundario")
        self.btn_cerrar.setFixedHeight(36)
        self.btn_cerrar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cerrar.clicked.connect(self.accept)
        fila_acciones.addWidget(self.btn_cerrar)

        layout.addLayout(fila_acciones)

    def _seleccionar_carpeta(self):
        carpeta = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta de respaldos",
            self.carpeta_destino
        )
        if carpeta:
            self.carpeta_destino = carpeta
            self.input_carpeta.setText(carpeta)
            self._actualizar_estado_respaldo()

    def _actualizar_estado_respaldo(self):
        ultimo = obtener_ultimo_respaldo(self.ruta_proyecto, self.carpeta_destino)
        if ultimo:
            self.lbl_ultimo_respaldo.setText(
                f"Último respaldo: {ultimo['fecha_texto']} · Peso: {ultimo['tamano_texto']}"
            )
            self.lbl_ubicacion_zip.setText(f"Ubicación: {ultimo['ruta_zip']}")
            self.lbl_ubicacion_zip.show()
        else:
            self.lbl_ultimo_respaldo.setText("Aún no se han creado respaldos en esta carpeta.")
            self.lbl_ubicacion_zip.hide()
        self._repoblar_lista_respaldos()

    def _repoblar_lista_respaldos(self):
        if not hasattr(self, "layout_lista_respaldos"):
            return
        while self.layout_lista_respaldos.count():
            it = self.layout_lista_respaldos.takeAt(0)
            if it.widget():
                w = it.widget()
                w.hide()
                w.deleteLater()
        respaldos = listar_respaldos(self.ruta_proyecto, self.carpeta_destino)
        if not respaldos:
            lbl = QLabel("No hay respaldos todavía en esta carpeta.")
            lbl.setObjectName("dialog_desc")
            self.layout_lista_respaldos.addWidget(lbl)
            self.layout_lista_respaldos.addStretch(1)
            return
        for info in respaldos[:15]:
            stats = inspeccionar_respaldo_zip(info["ruta_zip"])
            fila = QHBoxLayout()
            fila.setSpacing(8)
            lbl = QLabel(
                f"{info['fecha_texto']} · {info['tamano_texto']} · "
                f"{stats['capitulos']} cap. · {stats['palabras']} pal."
            )
            lbl.setWordWrap(True)
            fila.addWidget(lbl, 1)
            btn_r = QPushButton("Restaurar…")
            btn_r.setObjectName("btn_dialog_secundario")
            btn_r.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn_r.clicked.connect(lambda _=False, rz=info["ruta_zip"]: self._restaurar_zip(rz))
            fila.addWidget(btn_r)
            wrap = QWidget()
            wrap.setLayout(fila)
            self.layout_lista_respaldos.addWidget(wrap)
        self.layout_lista_respaldos.addStretch(1)

    def _restaurar_zip(self, ruta_zip: str):
        p_orig = Path(self.ruta_proyecto)
        fecha_tag = datetime.now().strftime("%Y-%m-%d_%H%M")
        ruta_dest = p_orig.with_name(f"{p_orig.stem}_restaurado_{fecha_tag}.tinta")
        restaurar_respaldo(ruta_zip, ruta_dest)
        resp = QMessageBox.question(
            self,
            "Respaldo restaurado",
            f"Copia restaurada en:\n{ruta_dest}\n\n¿Abrir el proyecto restaurado ahora?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.proyecto_restaurado_solicitado.emit(str(ruta_dest))
            self.accept()

    def _ejecutar_respaldo(self):
        if self.antes_de_respaldar:
            guardado_ok = self.antes_de_respaldar()
            if guardado_ok is False:
                QMessageBox.warning(
                    self,
                    "Respaldo cancelado",
                    "No se pudo guardar el proyecto antes de crear el respaldo."
                )
                return

        progreso = QProgressDialog("Creando copia de seguridad comprimida…", "Cancelar", 0, 0, self)
        progreso.setWindowTitle("Respaldo")
        progreso.setWindowModality(Qt.WindowModality.WindowModal)
        progreso.setMinimumDuration(0)
        progreso.show()

        self.btn_crear_respaldo.setEnabled(False)
        ruta_proy = str(self.ruta_proyecto)
        carpeta_dest = str(self.carpeta_destino)
        tarea = TareaRunnable(crear_respaldo, ruta_proy, carpeta_dest)
        self._progreso_respaldo = progreso
        self._tarea_actual = tarea
        progreso.canceled.connect(self._on_respaldo_cancelado)
        tarea.signals.terminado.connect(self._on_respaldo_ok, Qt.ConnectionType.QueuedConnection)
        tarea.signals.error.connect(self._on_respaldo_err, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(tarea)

    def _on_respaldo_cancelado(self) -> None:
        if getattr(self, "_tarea_actual", None) is not None:
            self._tarea_actual.cancelar()
        self.btn_crear_respaldo.setEnabled(True)

    def _on_respaldo_ok(self, info: dict) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = getattr(self, "_tarea_actual", None)
        if tarea is not None and tarea.cancelada:
            return
        self._tarea_actual = None
        prog = getattr(self, "_progreso_respaldo", None)
        if prog is not None and shiboken6.isValid(prog):
            prog.close()
        self.btn_crear_respaldo.setEnabled(True)
        self._actualizar_estado_respaldo()
        self.lbl_exito.setText(f"¡Copia de seguridad guardada con éxito! ({info['nombre']})")
        self.banner_exito.show()
        QMessageBox.information(
            self,
            "Respaldo completado",
            f"¡Copia de seguridad guardada con éxito!\n\n"
            f"Archivo: {info['nombre']}\n"
            f"Peso: {info['tamano_texto']}\n"
            f"Ubicación: {info['ruta_zip']}"
        )

    def _on_respaldo_err(self, msg: str) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = getattr(self, "_tarea_actual", None)
        if tarea is not None and tarea.cancelada:
            return
        self._tarea_actual = None
        prog = getattr(self, "_progreso_respaldo", None)
        if prog is not None and shiboken6.isValid(prog):
            prog.close()
        self.btn_crear_respaldo.setEnabled(True)
        QMessageBox.warning(self, "Error al crear respaldo", f"No se pudo crear el respaldo:\n{msg}")

    def obtener_carpeta_destino(self) -> str:
        return self.carpeta_destino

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
            #dialog_desc {{
                font-size: 12.5px;
                color: {t['muted']};
            }}
            #dialog_label {{
                font-size: 12.5px;
                color: {t['head']};
                font-weight: 500;
            }}
            #backup_card {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 6px;
            }}
            #backup_card_titulo {{
                font-size: 10.5px;
                font-weight: 600;
                letter-spacing: 0.8px;
                color: {t['muted']};
            }}
            #backup_card_texto {{
                font-size: 13px;
                font-weight: 600;
                color: {t['head']};
            }}
            #backup_card_ruta {{
                font-size: 11.5px;
                color: {t['muted']};
            }}
            #backup_input_carpeta {{
                background-color: {t['panel']};
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 10px;
                color: {t['text']};
                font-size: 12px;
            }}
            #backup_banner_exito {{
                background-color: {t['panel']};
                border: 1px solid {t['green']};
                border-radius: 6px;
            }}
            #backup_banner_texto {{
                font-size: 12.5px;
                font-weight: 500;
                color: {t['green']};
            }}
            #btn_dialog_secundario {{
                background-color: transparent;
                border: 1px solid {t['line']};
                border-radius: 4px;
                padding: 0 14px;
                color: {t['text']};
                font-size: 12.5px;
            }}
            #btn_dialog_secundario:hover {{
                background-color: {t['hover']};
            }}
            #btn_crear_respaldo {{
                background-color: {t['gold']};
                border: none;
                border-radius: 4px;
                padding: 0 16px;
                color: {t['on']};
                font-weight: 600;
                font-size: 13px;
            }}
            #btn_crear_respaldo:hover {{
                background-color: {t['gold_hover']};
            }}
        """)
