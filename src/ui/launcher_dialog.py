import logging
import os
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QMessageBox, QWidget, QHBoxLayout,
    QVBoxLayout, QLabel, QPushButton, QProgressBar, QListWidgetItem,
    QFrame, QSizePolicy, QLineEdit
)
from PySide6.QtCore import Signal, Qt, QSize, QStandardPaths
from PySide6.QtGui import QCursor

from src.ui.ui_launcher_dialog import Ui_LauncherDialog
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import validar_archivo_tinta
from src.core.texto import nombre_archivo_seguro
from src.core.theme_manager import (
    obtener_estilo_lanzador, obtener_estilo_tarjeta, obtener_paleta, TEMAS
)
from src.core.history_manager import (
    cargar_historial, registrar_proyecto, quitar_de_historial,
    obtener_info_archivo_tinta, formatear_fecha_corta
)
from src.core.icon_manager import obtener_icono, obtener_pixmap, obtener_icono_app

logger = logging.getLogger(__name__)


class EstadoVacioWidget(QWidget):
    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        t = obtener_paleta(tema)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_icono = QLabel()
        lbl_icono.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_icono.setPixmap(obtener_pixmap("scroll", color=t["gold"], ancho=32, alto=32))
        layout.addWidget(lbl_icono)

        lbl_titulo = QLabel("Sin manuscritos recientes")
        lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titulo.setStyleSheet(f"font-family: 'Georgia', serif; font-size: 13.5px; font-weight: 600; color: {t['head']};")
        layout.addWidget(lbl_titulo)

        lbl_desc = QLabel("Tus obras creadas o abiertas aparecerán aquí.\nComienza una nueva a la derecha.")
        lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(f"font-size: 11px; color: {t['muted']};")
        layout.addWidget(lbl_desc)

        self.setStyleSheet(f"""
            EstadoVacioWidget {{
                background-color: transparent;
                border: 1px dashed {t['line']};
                border-radius: 8px;
            }}
        """)

    def sizeHint(self):
        return QSize(320, 150)


class TarjetaProyectoReciente(QFrame):
    abrir_solicitado = Signal(str)
    quitar_solicitado = Signal(dict)

    def __init__(self, datos: dict, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.datos = datos
        self.ruta = datos.get("ruta", "")
        self.titulo = datos.get("titulo", "Sin título")
        self.genero = datos.get("genero", "Novela")
        self.palabras = datos.get("palabras", 0)
        self.meta = datos.get("meta", 60000)
        self.fecha = formatear_fecha_corta(datos.get("fecha", ""))
        self.tema = tema
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        t = obtener_paleta(self.tema)
        estilos = obtener_estilo_tarjeta(self.tema)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(12)

        lbl_icono = QLabel()
        lbl_icono.setPixmap(obtener_pixmap("book-open-text", color=t["gold"], ancho=20, alto=20))
        layout.addWidget(lbl_icono, 0, Qt.AlignmentFlag.AlignTop)

        v_layout = QVBoxLayout()
        v_layout.setSpacing(5)
        v_layout.setContentsMargins(0, 0, 0, 0)

        top_fila = QHBoxLayout()
        top_fila.setContentsMargins(0, 0, 0, 0)
        top_fila.setSpacing(6)

        lbl_titulo = QLabel(self.titulo)
        lbl_titulo.setStyleSheet(estilos["titulo"])
        top_fila.addWidget(lbl_titulo, 1)

        btn_quitar = QPushButton()
        btn_quitar.setFixedSize(20, 20)
        btn_quitar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_quitar.setIcon(obtener_icono("x", color=t["dim"], tamano=12))
        btn_quitar.setIconSize(QSize(12, 12))
        btn_quitar.setStyleSheet(estilos["btn_quitar"])
        btn_quitar.setToolTip("Quitar de la lista de recientes (no borra el archivo .db)")
        btn_quitar.clicked.connect(lambda: self.quitar_solicitado.emit(self.datos))
        top_fila.addWidget(btn_quitar, 0)
        v_layout.addLayout(top_fila)

        meta_txt = f"{self.meta:,}".replace(",", ".")
        palabras_txt = f"{self.palabras:,}".replace(",", ".")
        lbl_info = QLabel(f"{self.genero} · {palabras_txt} / {meta_txt} pal.")
        lbl_info.setStyleSheet(estilos["info"])
        v_layout.addWidget(lbl_info)

        progreso = QProgressBar()
        progreso.setFixedHeight(3)
        progreso.setTextVisible(False)
        progreso.setRange(0, max(self.meta, 1))
        progreso.setValue(min(self.palabras, self.meta))
        progreso.setStyleSheet(estilos["barra_progreso"])
        v_layout.addWidget(progreso)

        lbl_fecha = QLabel(f"Modificado: {self.fecha}")
        lbl_fecha.setStyleSheet(estilos["fecha"])
        v_layout.addWidget(lbl_fecha)

        layout.addLayout(v_layout, 1)
        self.setStyleSheet(estilos["contenedor"])

    def sizeHint(self):
        return QSize(320, 86)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.abrir_solicitado.emit(self.ruta)
        super().mousePressEvent(event)


class LauncherDialog(QDialog):
    proyecto_seleccionado = Signal(str)

    def __init__(self, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.tema = tema
        self.ultimo_quitado = None
        self.ruta_proyecto = None

        self.ui = Ui_LauncherDialog()
        self.ui.setupUi(self)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setWindowIcon(obtener_icono_app())

        self.crear_banner_aviso()
        self.aplicar_tema(self.tema)

        for btn in self.findChildren(QPushButton):
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.combo_genero.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.generos_con_metas = {
            "Novela fantástica (meta: 80.000)": 80000,
            "Novela (meta: 60.000)": 60000,
            "Novela corta (meta: 30.000)": 30000,
            "Cuento (meta: 5.000)": 5000
        }
        self.ui.combo_genero.clear()
        self.ui.combo_genero.addItems(list(self.generos_con_metas.keys()))

        self.input_autor = QLineEdit()
        self.input_autor.setObjectName("input_autor")
        self.input_autor.setPlaceholderText("Autor o seudónimo (opcional)")
        layout_form = self.ui.input_titulo.parentWidget().layout()
        idx_titulo = layout_form.indexOf(self.ui.input_titulo)
        if idx_titulo >= 0:
            layout_form.insertWidget(idx_titulo + 1, self.input_autor)

        carpeta_default = self._carpeta_documentos() / "Tinta Studio"
        self.ui.input_ruta.setText(str(carpeta_default))

        self.ui.btn_examinar.setText("Abrir otro archivo .db")
        self.ui.btn_examinar.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

        self.ui.lista_recientes.setSpacing(8)
        self.ui.lista_recientes.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.ui.btn_crear.clicked.connect(self.on_crear_proyecto)
        self.ui.btn_ruta.clicked.connect(self.on_examinar_carpeta)
        self.ui.btn_examinar.clicked.connect(self.on_abrir_otro_proyecto)

        self.cargar_proyectos_recientes()

    def crear_banner_aviso(self):
        self.frame_aviso_quitado = QFrame(self.ui.frame_recientes)
        self.frame_aviso_quitado.setObjectName("frame_aviso_quitado")

        layout_aviso = QHBoxLayout(self.frame_aviso_quitado)
        layout_aviso.setContentsMargins(10, 8, 10, 8)
        layout_aviso.setSpacing(8)

        self.lbl_aviso_icono = QLabel()
        layout_aviso.addWidget(self.lbl_aviso_icono)

        self.lbl_aviso_texto = QLabel()
        self.lbl_aviso_texto.setObjectName("label_aviso_texto")
        layout_aviso.addWidget(self.lbl_aviso_texto, 1)

        self.btn_deshacer = QPushButton("Deshacer")
        self.btn_deshacer.setObjectName("btn_deshacer")
        self.btn_deshacer.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_deshacer.clicked.connect(self.on_deshacer_quitar)
        layout_aviso.addWidget(self.btn_deshacer)

        self.ui.layout_recientes_col.insertWidget(2, self.frame_aviso_quitado)
        self.frame_aviso_quitado.hide()

    def aplicar_tema(self, nombre_tema: str):
        self.tema = nombre_tema if nombre_tema in TEMAS else "pergamino"
        t = obtener_paleta(self.tema)

        self.setStyleSheet(obtener_estilo_lanzador(self.tema))

        self.ui.btn_crear.setIcon(obtener_icono("feather", color=t["on"], tamano=16))
        self.ui.btn_crear.setIconSize(QSize(16, 16))

        self.ui.btn_ruta.setIcon(obtener_icono("folder-open", color=t["text"], tamano=15))
        self.ui.btn_ruta.setIconSize(QSize(15, 15))

        self.ui.btn_examinar.setIcon(obtener_icono("folder-open", color=t["text"], tamano=15))
        self.ui.btn_examinar.setIconSize(QSize(15, 15))

        self.lbl_aviso_icono.setPixmap(obtener_pixmap("info", color=t["muted"], ancho=16, alto=16))

    def cargar_proyectos_recientes(self):
        self.ui.lista_recientes.clear()
        recientes = cargar_historial()

        if not recientes:
            item = QListWidgetItem(self.ui.lista_recientes)
            vacio = EstadoVacioWidget(tema=self.tema, parent=self)
            item.setSizeHint(vacio.sizeHint())
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.ui.lista_recientes.setItemWidget(item, vacio)
            return

        for p in recientes:
            item = QListWidgetItem(self.ui.lista_recientes)
            tarjeta = TarjetaProyectoReciente(datos=p, tema=self.tema, parent=self)
            item.setSizeHint(tarjeta.sizeHint())
            self.ui.lista_recientes.setItemWidget(item, tarjeta)

            tarjeta.abrir_solicitado.connect(self.on_abrir_reciente)
            tarjeta.quitar_solicitado.connect(self.on_quitar_reciente)

    def on_quitar_reciente(self, datos: dict):
        titulo = datos.get("titulo", "Proyecto")
        self.ultimo_quitado = datos
        quitar_de_historial(datos.get("ruta", ""))

        self.lbl_aviso_texto.setText(f"«{titulo}» quitado de la lista. El archivo .db sigue en el disco.")
        self.frame_aviso_quitado.show()
        self.cargar_proyectos_recientes()

    def on_deshacer_quitar(self):
        if self.ultimo_quitado:
            if Path(self.ultimo_quitado.get("ruta", "")).exists():
                registrar_proyecto(**self.ultimo_quitado)
            self.ultimo_quitado = None
            self.frame_aviso_quitado.hide()
            self.cargar_proyectos_recientes()

    def on_abrir_reciente(self, ruta: str):
        if not Path(ruta).exists():
            QMessageBox.warning(self, "Archivo no encontrado", f"El archivo ya no existe en la ruta:\n{ruta}")
            quitar_de_historial(ruta)
            self.cargar_proyectos_recientes()
            return
        self._abrir_ruta_validada(ruta)

    def _abrir_ruta_validada(self, ruta: str) -> bool:
        try:
            validar_archivo_tinta(ruta)
        except Exception as e:
            logger.exception("Archivo de proyecto no válido: %s", ruta)
            QMessageBox.critical(self, "Archivo no válido", f"Este archivo no es un proyecto de Tinta Studio.\n\n{e}")
            return False

        info = obtener_info_archivo_tinta(Path(ruta))
        registrar_proyecto(**info)
        self.cargar_proyectos_recientes()

        self.ruta_proyecto = ruta
        self.proyecto_seleccionado.emit(ruta)
        self.accept()
        return True

    def _carpeta_documentos(self) -> Path:
        ubicacion = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        return Path(ubicacion) if ubicacion else (Path.home() / "Documents")

    def on_examinar_carpeta(self):
        carpeta = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta para el proyecto")
        if carpeta:
            self.ui.input_ruta.setText(carpeta)

    def on_abrir_otro_proyecto(self):
        archivo, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir proyecto existente",
            str(self._carpeta_documentos()),
            "Proyectos Tinta Studio (*.tinta)"
        )
        if archivo:
            self._abrir_ruta_validada(archivo)

    def on_crear_proyecto(self):
        titulo = self.ui.input_titulo.text().strip()
        carpeta = self.ui.input_ruta.text().strip()
        genero_seleccionado = self.ui.combo_genero.currentText()
        meta = self.generos_con_metas.get(genero_seleccionado, 60000)

        if not titulo:
            QMessageBox.warning(self, "Campo requerido", "Por favor ingresa un título para la obra.")
            self.ui.input_titulo.setFocus()
            return

        if not carpeta:
            QMessageBox.warning(self, "Campo requerido", "Por favor selecciona una carpeta de destino.")
            return

        carpeta_path = Path(carpeta)
        carpeta_path.mkdir(parents=True, exist_ok=True)
        nombre_seguro = nombre_archivo_seguro(titulo)
        ruta_archivo = carpeta_path / f"{nombre_seguro}.tinta"

        if ruta_archivo.exists():
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Question)
            msg.setWindowTitle("Proyecto existente")
            msg.setText(f"Ya existe un proyecto llamado «{ruta_archivo.name}» en esta carpeta.")
            btn_abrir = msg.addButton("Abrir existente", QMessageBox.ButtonRole.AcceptRole)
            msg.addButton("Elegir otro nombre", QMessageBox.ButtonRole.RejectRole)
            msg.exec()
            if msg.clickedButton() == btn_abrir:
                self._abrir_ruta_validada(str(ruta_archivo))
            else:
                self.ui.input_titulo.setFocus()
                self.ui.input_titulo.selectAll()
            return

        genero_nombre = genero_seleccionado.split("(")[0].strip()
        autor = self.input_autor.text().strip() or "Anónimo"

        try:
            crear_nuevo_proyecto(
                ruta_archivo=ruta_archivo,
                titulo_novela=titulo,
                autor=autor,
                genero=genero_nombre,
                meta=meta
            )
        except Exception as e:
            logger.exception("Error al crear el proyecto en %s", ruta_archivo)
            QMessageBox.critical(self, "Error al crear proyecto", f"No se pudo crear el archivo:\n{e}")
            return

        registrar_proyecto(
            titulo=titulo,
            ruta=str(ruta_archivo),
            genero=genero_nombre,
            palabras=0,
            meta=meta
        )

        self.ruta_proyecto = str(ruta_archivo)
        self.proyecto_seleccionado.emit(str(ruta_archivo))
        self.accept()


    def showEvent(self, event):
        super().showEvent(event)
        import sys
        if sys.platform == "win32":
            try:
                import ctypes
                from src.core.icon_manager import RUTA_ICONO_ICO
                if RUTA_ICONO_ICO.exists():
                    hwnd = int(self.winId())
                    hicon_big = ctypes.windll.user32.LoadImageW(None, str(RUTA_ICONO_ICO), 1, 32, 32, 0x0010)
                    hicon_small = ctypes.windll.user32.LoadImageW(None, str(RUTA_ICONO_ICO), 1, 16, 16, 0x0010)
                    if hicon_big:
                        ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, hicon_big)
                    if hicon_small:
                        ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, hicon_small)
            except Exception:
                pass


if __name__ == "__main__":
    import sys
    import ctypes
    from PySide6.QtWidgets import QApplication

    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("tinta.studio.desktop.1.0")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setWindowIcon(obtener_icono_app())
    dialogo = LauncherDialog()
    dialogo.show()
    sys.exit(app.exec())