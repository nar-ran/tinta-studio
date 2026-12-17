from datetime import datetime
import logging
import os
from pathlib import Path
import sqlite3
import tempfile
import uuid
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFrame, QPushButton,
    QComboBox, QToolButton, QFileDialog, QMessageBox, QStackedWidget
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCursor, QTextDocument, QKeySequence, QShortcut

from src.core.icon_manager import obtener_icono_app
from src.core.theme_manager import obtener_estilo_ventana_principal
from src.core.history_manager import obtener_info_archivo_tinta, registrar_proyecto
from src.database.connection import crear_nuevo_proyecto
from src.database.repository import (
    cargar_proyecto_bd, guardar_proyecto_bd, cargar_grafo_bd, guardar_grafo_bd
)
from src.ui.dialogs import PageSetupDialog, BackupDialog, ExportDialog
from src.ui.widgets import (
    TopBar, SidebarManuscript, EditorCanvas, SidebarInspector, StatusBar, CharacterGraphView
)

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, ruta_proyecto: str = None, tema: str = "pergamino", parent=None):
        super().__init__(parent)
        self.ruta_proyecto = ruta_proyecto
        self.tema = tema
        self.meta_proyecto = 60000
        self.es_modo_zen = False
        self._cambios_pendientes = False
        self.carpeta_respaldos = None
        self.carga_exitosa = True

        self._timer_autoguardado = QTimer(self)
        self._timer_autoguardado.setSingleShot(True)
        self._timer_autoguardado.setInterval(2000)
        self._timer_autoguardado.timeout.connect(self._ejecutar_autoguardado)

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

        self.vista_personajes = CharacterGraphView(tema=self.tema)

        self.stack_vistas = QStackedWidget()
        self.stack_vistas.addWidget(self.cuerpo)
        self.stack_vistas.addWidget(self.vista_personajes)
        layout_maestro.addWidget(self.stack_vistas, 1)

        self.barra_estado = StatusBar(tema=self.tema)
        layout_maestro.addWidget(self.barra_estado)

        self.setCentralWidget(contenedor_central)

        self._cargar_datos_proyecto()

    def _conectar_senales(self):
        self.top_bar.toggle_sidebar_izq.connect(self._toggle_sidebar_izq)
        self.top_bar.toggle_sidebar_der.connect(self._toggle_sidebar_der)
        self.top_bar.toggle_zen.connect(self._toggle_zen)
        self.top_bar.modo_cambiado.connect(self._on_modo_cambiado)
        self.vista_personajes.grafo_modificado.connect(self._marcar_sin_guardar)
        self.top_bar.guardar_solicitado.connect(self.guardar_proyecto)
        self.top_bar.guardar_como_solicitado.connect(self.guardar_proyecto_como)
        self.top_bar.respaldos_solicitado.connect(self._abrir_respaldos)
        self.top_bar.exportar_manuscrito.connect(self._abrir_exportar)
        self.top_bar.configuracion_pagina_solicitada.connect(self._abrir_configuracion_pagina)

        QShortcut(QKeySequence.StandardKey.Save, self, activated=self.guardar_proyecto)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self.guardar_proyecto_como)
        QShortcut(QKeySequence("Ctrl+Shift+E"), self, activated=self._abrir_exportar)
        QShortcut(QKeySequence.StandardKey.Find, self, activated=lambda: self.editor_canvas.abrir_busqueda(False))
        QShortcut(QKeySequence("Ctrl+H"), self, activated=lambda: self.editor_canvas.abrir_busqueda(True))

        self.sidebar_izq.capitulo_seleccionado.connect(self._on_capitulo_seleccionado)
        self.sidebar_izq.capitulos_actualizados.connect(self._on_capitulos_actualizados)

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
        self.top_bar.buscar.connect(lambda: self.editor_canvas.abrir_busqueda(False))

        self.editor_canvas.formato_actual_cambiado.connect(self._on_formato_editor_cambiado)
        self.editor_canvas.conteo_palabras_actualizado.connect(self._on_conteo_palabras)
        self.editor_canvas.paginacion_cambiada.connect(self._on_paginacion_cambiada)

    def _cargar_datos_proyecto(self):
        if not self.ruta_proyecto:
            cap_vacio = [{
                "id": str(uuid.uuid4()),
                "num": "Cap. I",
                "titulo": "Capítulo 1",
                "contenido": "",
                "palabras": 0,
                "orden": 0,
            }]
            self.sidebar_izq.cargar_capitulos(cap_vacio, seleccionar_indice=0)
            self._on_capitulo_seleccionado(cap_vacio[0])
            self.vista_personajes.cargar_datos([], [], cap_vacio)
            self._cambios_pendientes = False
            self.barra_estado.actualizar_estado_guardado(True)
            return

        if not Path(self.ruta_proyecto).exists():
            msg = f"No se encontró el archivo de proyecto:\n{self.ruta_proyecto}"
            logger.error(msg)
            QMessageBox.critical(self, "Error al abrir proyecto", msg)
            self.carga_exitosa = False
            return

        try:
            from src.ui.widgets.sidebar_manuscript import a_romano
            docs, configs = cargar_proyecto_bd(self.ruta_proyecto)

            ultimo_id = configs.get("ultimo_capitulo_abierto")
            self.carpeta_respaldos = configs.get("carpeta_respaldos") or None
            cfg_pagina = {
                "tamano": configs.get("pagina_tamano", "A4"),
                "ancho_mm": int(configs.get("pagina_ancho_mm", 210)),
                "alto_mm": int(configs.get("pagina_alto_mm", 297)),
                "orientacion": configs.get("pagina_orientacion", "vertical"),
                "margen_preset": configs.get("pagina_margen_preset", "Normal"),
                "margen_sup_mm": int(configs.get("pagina_margen_sup_mm", 16)),
                "margen_inf_mm": int(configs.get("pagina_margen_inf_mm", 16)),
                "margen_izq_mm": int(configs.get("pagina_margen_izq_mm", 16)),
                "margen_der_mm": int(configs.get("pagina_margen_der_mm", 16)),
            }
            self.editor_canvas.configurar_pagina(cfg_pagina)

            if docs:
                capitulos = []
                idx_seleccionar = 0
                for idx, doc in enumerate(docs):
                    if ultimo_id and doc["id"] == ultimo_id:
                        idx_seleccionar = idx
                    doc_palabras = self._contar_palabras_contenido(doc["contenido"])
                    capitulos.append({
                        "id": doc["id"],
                        "num": f"Cap. {a_romano(idx + 1)}" if not str(doc["titulo"]).lower().startswith("prólogo") else "Prólogo",
                        "titulo": doc["titulo"],
                        "contenido": doc["contenido"],
                        "palabras": doc_palabras,
                        "orden": doc["orden"]
                    })
                self.sidebar_izq.cargar_capitulos(capitulos, seleccionar_indice=idx_seleccionar)
            else:
                cap_inicial = [{
                    "id": str(uuid.uuid4()),
                    "num": "Cap. I",
                    "titulo": "Capítulo 1",
                    "contenido": "",
                    "palabras": 0,
                    "orden": 0,
                }]
                self.sidebar_izq.cargar_capitulos(cap_inicial, seleccionar_indice=0)

            pjs, rels = cargar_grafo_bd(self.ruta_proyecto)
        except Exception as e:
            logger.exception("Error al cargar el proyecto: %s", self.ruta_proyecto)
            QMessageBox.critical(self, "Error al abrir proyecto", f"No se pudo abrir el archivo de proyecto:\n{e}")
            self.carga_exitosa = False
            return

        cap = self.sidebar_izq.obtener_capitulo_actual()
        self._on_capitulo_seleccionado(cap)
        caps_todos = self.sidebar_izq.obtener_todos_los_capitulos()
        self.vista_personajes.cargar_datos(pjs, rels, caps_todos)

        self._cambios_pendientes = False
        self.barra_estado.actualizar_estado_guardado(True)

    def _aplicar_tema(self):
        self.setStyleSheet(obtener_estilo_ventana_principal(self.tema))

    def _on_capitulo_seleccionado(self, cap: dict):
        if not cap:
            return
        num = cap.get("num", "")
        titulo = cap.get("titulo", "")
        contenido = cap.get("contenido", "")

        encabezado = f"{num}: {titulo}".upper() if num else titulo.upper()
        self.editor_canvas.lbl_titulo_capitulo.setText(encabezado)

        self._bloqueo_edicion_capitulo = True
        self.editor_canvas.establecer_contenido(contenido)
        self._bloqueo_edicion_capitulo = False

        self._actualizar_estadisticas()
        ed = self.editor_canvas.editor_texto
        self._on_paginacion_cambiada(
            ed._pagina_actual_previa,
            max(1, ed.document().pageCount())
        )

    def _on_capitulos_actualizados(self, capitulos: list):
        self._actualizar_estadisticas()
        ed = self.editor_canvas.editor_texto
        self._on_paginacion_cambiada(
            ed._pagina_actual_previa,
            max(1, ed.document().pageCount())
        )
        self._marcar_sin_guardar()

    def _marcar_sin_guardar(self):
        self._cambios_pendientes = True
        self.barra_estado.actualizar_estado_guardado(False)
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            self._timer_autoguardado.start()

    def _ejecutar_autoguardado(self):
        if self._cambios_pendientes and self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            self._guardar_en_bd(interactivo=False)

    def guardar_proyecto(self) -> bool:
        self._timer_autoguardado.stop()
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            return self._guardar_en_bd(interactivo=True)
        return self.guardar_proyecto_como()

    def guardar_proyecto_como(self, ruta_destino: str = None) -> bool:
        self._timer_autoguardado.stop()
        if not ruta_destino:
            ruta_destino, _ = QFileDialog.getSaveFileName(
                self,
                "Guardar proyecto de Tinta Studio",
                "",
                "Proyectos Tinta Studio (*.tinta)"
            )
        if not ruta_destino:
            return False

        ruta_path = Path(ruta_destino)
        if ruta_path.suffix.lower() != ".tinta":
            ruta_path = ruta_path.with_suffix(".tinta")

        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_db = Path(tmpdir) / ruta_path.name
                if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
                    conn_src = sqlite3.connect(self.ruta_proyecto)
                    conn_dst = sqlite3.connect(str(tmp_db))
                    try:
                        conn_src.backup(conn_dst)
                    finally:
                        conn_dst.close()
                        conn_src.close()
                else:
                    crear_nuevo_proyecto(tmp_db, ruta_path.stem)

                self._escribir_estado_en_bd(tmp_db)
                os.replace(tmp_db, ruta_path)

            self.ruta_proyecto = str(ruta_path)
            self._configurar_titulo()
            self._registrar_en_historial()
            self._cambios_pendientes = False
            hora_actual = datetime.now().strftime("%H:%M:%S")
            self.barra_estado.actualizar_estado_guardado(True, hora=hora_actual)
            return True
        except Exception as e:
            logger.exception("Error en Guardar como (%s)", ruta_path)
            self.barra_estado.actualizar_estado_guardado(False, error=str(e))
            QMessageBox.critical(self, "Error al guardar", f"No se pudo guardar el proyecto en la nueva ruta:\n{e}")
            return False

    def _actualizar_estadisticas(self):
        cap = self.sidebar_izq.obtener_capitulo_actual()
        cap_num = cap.get("num", "Cap. I") if cap else "Cap. I"
        cap_palabras = cap.get("palabras", 0) if cap else 0
        total_palabras = self.sidebar_izq.obtener_total_palabras()

        self.barra_estado.actualizar_conteo(
            capitulo_palabras=cap_palabras,
            total_palabras=total_palabras,
            capitulo_nombre=cap_num
        )
        self.sidebar_der.actualizar_metricas(total_palabras, self.meta_proyecto)

    def _sincronizar_contenido_editor(self):
        editor = self.editor_canvas.editor_texto
        texto_plano = editor.toPlainText()
        html_actual = editor.toHtml()
        contenido = html_actual if texto_plano.strip() or "<img" in html_actual or "<hr" in html_actual else ""
        self.sidebar_izq.actualizar_contenido_capitulo_actual(contenido)

    def _escribir_estado_en_bd(self, ruta_bd: str | Path) -> None:
        self._sincronizar_contenido_editor()
        capitulos = self.sidebar_izq.obtener_todos_los_capitulos()
        cap_actual = self.sidebar_izq.obtener_capitulo_actual()
        ultimo_id = cap_actual.get("id") if cap_actual else None
        cfg_p = self.editor_canvas.config_pagina

        guardar_proyecto_bd(
            ruta_bd=ruta_bd,
            capitulos=capitulos,
            ultimo_capitulo_id=ultimo_id,
            configs_extra={
                "pagina_tamano": cfg_p["tamano"],
                "pagina_ancho_mm": str(cfg_p["ancho_mm"]),
                "pagina_alto_mm": str(cfg_p["alto_mm"]),
                "pagina_orientacion": cfg_p["orientacion"],
                "pagina_margen_preset": cfg_p["margen_preset"],
                "pagina_margen_sup_mm": str(cfg_p["margen_sup_mm"]),
                "pagina_margen_inf_mm": str(cfg_p["margen_inf_mm"]),
                "pagina_margen_izq_mm": str(cfg_p["margen_izq_mm"]),
                "pagina_margen_der_mm": str(cfg_p["margen_der_mm"]),
                **({"carpeta_respaldos": self.carpeta_respaldos} if self.carpeta_respaldos else {}),
            }
        )

        guardar_grafo_bd(
            ruta_bd=ruta_bd,
            personajes=self.vista_personajes.grafo.obtener_todos_los_personajes(),
            relaciones=self.vista_personajes.grafo.obtener_todas_las_relaciones(),
        )

    def _registrar_en_historial(self) -> None:
        if not self.ruta_proyecto or not Path(self.ruta_proyecto).exists():
            return
        info = obtener_info_archivo_tinta(Path(self.ruta_proyecto))
        registrar_proyecto(
            titulo=info.get("titulo", Path(self.ruta_proyecto).stem),
            ruta=self.ruta_proyecto,
            genero=info.get("genero", "Novela"),
            palabras=self.sidebar_izq.obtener_total_palabras(),
            meta=info.get("meta", self.meta_proyecto)
        )

    def _guardar_en_bd(self, interactivo: bool = False) -> bool:
        if not self.ruta_proyecto or not Path(self.ruta_proyecto).exists():
            return False
        try:
            self._escribir_estado_en_bd(self.ruta_proyecto)
            self._registrar_en_historial()

            self._cambios_pendientes = False
            hora_actual = datetime.now().strftime("%H:%M:%S")
            self.barra_estado.actualizar_estado_guardado(True, hora=hora_actual)
            return True
        except Exception as e:
            logger.exception("Error al guardar proyecto en %s", self.ruta_proyecto)
            self.barra_estado.actualizar_estado_guardado(False, error=str(e))
            if interactivo:
                QMessageBox.critical(self, "Error al guardar", f"No se pudieron guardar los cambios:\n{e}")
            return False

    def _on_modo_cambiado(self, modo: str):
        if modo == "personajes":
            self.vista_personajes.actualizar_capitulos_info(self.sidebar_izq.obtener_todos_los_capitulos())
            self.stack_vistas.setCurrentWidget(self.vista_personajes)
            self.top_bar.fila_herramientas.hide()
            self.barra_estado.hide()
            self.vista_personajes.refrescar_grafo()
        else:
            self.stack_vistas.setCurrentWidget(self.cuerpo)
            self.barra_estado.show()
            if not self.es_modo_zen:
                self.top_bar.fila_herramientas.show()

    def _on_paginacion_cambiada(self, pag_actual: int, total_paginas: int):
        self.barra_estado.actualizar_paginacion(
            pag_actual,
            total_paginas,
            formato=self.editor_canvas.pagina_tamano
        )

    def _abrir_respaldos(self):
        if not self.ruta_proyecto or not Path(self.ruta_proyecto).exists():
            res = QMessageBox.question(
                self,
                "Respaldos",
                "Para crear un respaldo primero debes guardar el proyecto en un archivo .tinta.\n¿Deseas guardarlo ahora?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes
            )
            if res != QMessageBox.StandardButton.Yes or not self.guardar_proyecto():
                return

        dlg = BackupDialog(
            ruta_proyecto=self.ruta_proyecto,
            carpeta_respaldos=self.carpeta_respaldos,
            antes_de_respaldar=self.guardar_proyecto,
            tema=self.tema,
            parent=self
        )
        dlg.exec()
        nueva_carpeta = dlg.obtener_carpeta_destino()
        if nueva_carpeta != self.carpeta_respaldos:
            self.carpeta_respaldos = nueva_carpeta
            self._guardar_en_bd()

    def _abrir_exportar(self):
        self._sincronizar_contenido_editor()
        capitulos = self.sidebar_izq.obtener_todos_los_capitulos()
        titulo_obra = "Manuscrito"
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            info = obtener_info_archivo_tinta(Path(self.ruta_proyecto))
            titulo_obra = info.get("titulo", Path(self.ruta_proyecto).stem)

        dlg = ExportDialog(
            titulo_obra=titulo_obra,
            capitulos=capitulos,
            tema=self.tema,
            parent=self
        )
        dlg.exec()

    def _abrir_configuracion_pagina(self):
        dlg = PageSetupDialog(
            config_actual=self.editor_canvas.config_pagina,
            tema=self.tema,
            parent=self
        )
        if dlg.exec():
            cfg = dlg.obtener_configuracion()
            self.editor_canvas.configurar_pagina(cfg)
            self._on_paginacion_cambiada(
                self.editor_canvas.editor_texto._pagina_actual_previa,
                max(1, self.editor_canvas.editor_texto.document().pageCount())
            )
            self._marcar_sin_guardar()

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

    def _contar_palabras_contenido(self, contenido: str) -> int:
        if not contenido:
            return 0
        if Qt.mightBeRichText(contenido):
            doc = QTextDocument()
            doc.setHtml(contenido)
            texto = doc.toPlainText()
        else:
            texto = contenido
        return len(texto.split()) if texto.strip() else 0

    def _on_conteo_palabras(self, palabras: int):
        if getattr(self, "_bloqueo_edicion_capitulo", False):
            return
        self._sincronizar_contenido_editor()
        self.sidebar_izq.actualizar_palabras_capitulo_actual(palabras)
        self._actualizar_estadisticas()
        ed = self.editor_canvas.editor_texto
        self._on_paginacion_cambiada(
            ed._pagina_actual_previa,
            max(1, ed.document().pageCount())
        )
        self._marcar_sin_guardar()

    def closeEvent(self, event):
        self._timer_autoguardado.stop()
        if not self.carga_exitosa:
            super().closeEvent(event)
            return

        if self._cambios_pendientes:
            if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
                if self._guardar_en_bd(interactivo=False):
                    super().closeEvent(event)
                    return

            res = QMessageBox.question(
                self,
                "Cambios sin guardar",
                "Hay cambios sin guardar en el manuscrito.\n¿Deseas guardarlos antes de salir?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if res == QMessageBox.StandardButton.Save:
                if not self.guardar_proyecto():
                    event.ignore()
                    return
            elif res == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return

        super().closeEvent(event)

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
