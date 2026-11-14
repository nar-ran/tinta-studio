from pathlib import Path
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFrame, QPushButton, QComboBox, QToolButton
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor

from src.core.icon_manager import obtener_icono_app
from src.core.theme_manager import obtener_estilo_ventana_principal
from src.core.history_manager import obtener_info_archivo_tinta
from src.ui.widgets import (
    TopBar, SidebarManuscript, EditorCanvas, SidebarInspector, StatusBar
)


class MainWindow(QMainWindow):
    def __init__(self, ruta_proyecto: str = None, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.ruta_proyecto = ruta_proyecto
        self.tema = tema
        self.meta_proyecto = 60000
        self.es_modo_zen = False

        self.resize(1280, 800)
        self.setMinimumSize(960, 600)
        self.setWindowIcon(obtener_icono_app())

        self._configurar_titulo()
        self._inicializar_ui()
        self._conectar_senales()
        self._aplicar_tema()

        for btn in self.findChildren(QPushButton):
            btn.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        for tb in self.findChildren(QToolButton):
            tb.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            tb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        for cb in self.findChildren(QComboBox):
            cb.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            cb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def _configurar_titulo(self):
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            info = obtener_info_archivo_tinta(Path(self.ruta_proyecto))
            titulo = info.get("titulo", Path(self.ruta_proyecto).stem)
            self.meta_proyecto = info.get("meta", 60000)
            self.setWindowTitle(f"Tinta Studio — {titulo}")
        else:
            self.setWindowTitle("Tinta Studio")

    def _inicializar_ui(self):
        contenedor_central = QWidget()
        layout_maestro = QVBoxLayout(contenedor_central)
        layout_maestro.setContentsMargins(0, 0, 0, 0)
        layout_maestro.setSpacing(0)

        self.top_bar = TopBar(tema=self.tema)
        layout_maestro.addWidget(self.top_bar)

        self.cuerpo = QFrame()
        self.cuerpo.setObjectName("cuerpo_principal")
        layout_cuerpo = QHBoxLayout(self.cuerpo)
        layout_cuerpo.setContentsMargins(0, 0, 0, 0)
        layout_cuerpo.setSpacing(0)

        self.sidebar_izq = SidebarManuscript(tema=self.tema)
        self.editor_canvas = EditorCanvas(tema=self.tema)
        self.sidebar_der = SidebarInspector(tema=self.tema)

        layout_cuerpo.addWidget(self.sidebar_izq)
        layout_cuerpo.addWidget(self.editor_canvas, 1)
        layout_cuerpo.addWidget(self.sidebar_der)

        layout_maestro.addWidget(self.cuerpo, 1)

        self.barra_estado = StatusBar(tema=self.tema)
        layout_maestro.addWidget(self.barra_estado)

        self.setCentralWidget(contenedor_central)

        self.sidebar_der.actualizar_metricas(0, self.meta_proyecto)

    def _conectar_senales(self):
        self.top_bar.toggle_sidebar_izq.connect(self._toggle_sidebar_izq)
        self.top_bar.toggle_sidebar_der.connect(self._toggle_sidebar_der)
        self.top_bar.toggle_zen.connect(self._toggle_zen)

        self.top_bar.deshacer.connect(self.editor_canvas.deshacer)
        self.top_bar.rehacer.connect(self.editor_canvas.rehacer)
        self.top_bar.formato_cambiado.connect(self.editor_canvas.aplicar_formato)
        self.top_bar.alineacion_cambiada.connect(self.editor_canvas.aplicar_alineacion)
        self.top_bar.fuente_cambiada.connect(self.editor_canvas.aplicar_fuente)
        self.top_bar.fuente_cambiada.connect(lambda f: self.barra_estado.actualizar_tipografia(fuente=f))
        self.top_bar.tamano_cambiado.connect(self.editor_canvas.aplicar_tamano)
        self.top_bar.tamano_cambiado.connect(lambda t: self.barra_estado.actualizar_tipografia(tamano=t))
        self.top_bar.interlineado_cambiado.connect(self.editor_canvas.cambiar_interlineado)
        self.top_bar.interlineado_cambiado.connect(lambda lh: self.barra_estado.actualizar_interlineado(lh))
        self.top_bar.estilo_parrafo_cambiado.connect(self.editor_canvas.aplicar_estilo_parrafo)
        self.top_bar.insertar_separador.connect(self.editor_canvas.insertar_separador)
        self.top_bar.insertar_raya.connect(self.editor_canvas.insertar_raya)
        self.top_bar.insertar_salto_pagina.connect(self.editor_canvas.insertar_salto_pagina)
        self.top_bar.insertar_imagen.connect(self.editor_canvas.insertar_imagen_dialogo)

        self.editor_canvas.formato_actual_cambiado.connect(self._on_formato_editor_cambiado)
        self.editor_canvas.conteo_palabras_actualizado.connect(self._on_conteo_palabras)

    def _aplicar_tema(self):
        self.setStyleSheet(obtener_estilo_ventana_principal(self.tema))

    def _on_formato_editor_cambiado(self, datos: dict):
        self.top_bar.sincronizar_formato(datos)
        fuente = datos.get("fuente")
        tamano = datos.get("tamano")
        self.barra_estado.actualizar_tipografia(fuente=fuente, tamano=tamano)

    def _toggle_sidebar_izq(self):
        self.sidebar_izq.setVisible(not self.sidebar_izq.isVisible())

    def _toggle_sidebar_der(self):
        self.sidebar_der.setVisible(not self.sidebar_der.isVisible())

    def _toggle_zen(self):
        self.es_modo_zen = not self.es_modo_zen
        if self.es_modo_zen:
            self._sidebar_izq_pre_zen = self.sidebar_izq.isVisible()
            self._sidebar_der_pre_zen = self.sidebar_der.isVisible()
            self.sidebar_izq.hide()
            self.sidebar_der.hide()
            self.top_bar.set_modo_zen(True)
        else:
            if getattr(self, "_sidebar_izq_pre_zen", True):
                self.sidebar_izq.show()
            if getattr(self, "_sidebar_der_pre_zen", True):
                self.sidebar_der.show()
            self.top_bar.set_modo_zen(False)

    def _on_conteo_palabras(self, palabras: int):
        self.barra_estado.actualizar_conteo(palabras, palabras)
        self.sidebar_der.actualizar_metricas(palabras, self.meta_proyecto)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F11:
            self._toggle_zen()
            event.accept()
            return
        super().keyPressEvent(event)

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
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    ventana = MainWindow()
    ventana.show()
    sys.exit(app.exec())
