from datetime import date, datetime
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import uuid
import shiboken6
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFrame, QFileDialog, QMessageBox, QStackedWidget,
    QSplitter
)
from PySide6.QtCore import Qt, QTimer, QThreadPool
from PySide6.QtGui import QTextDocument, QKeySequence, QAction
from src.core.config import obtener_settings

from src.core.icon_manager import obtener_icono_app
from src.core.languagetool_service import (
    LanguageToolClient,
    LT_SERVIDOR_DEFECTO,
    cargar_api_key_lt,
)
from src.core.literary_analysis import franja_horaria_actual
from src.core.menciones_service import calcular_menciones_proyecto
from src.core.modelo import ProyectoService
from src.core.spellcheck import diccionario_hunspell_disponible
from src.core.tareas_async import TareaRunnable
from src.core.theme_manager import (
    fuente_libro_predeterminada,
    obtener_estilo_ventana_principal,
    ThemeManager,
)
from src.core.history_manager import (
    cargar_historial,
    guardar_lista_completa,
    obtener_info_archivo_tinta,
    registrar_proyecto,
)
from src.core.backup_service import ejecutar_respaldo_automatico_si_corresponde, restaurar_respaldo
from src.core.catalogos import buscar_seccion_en_catalogo, catalogos_por_defecto_fabrica, normalizar_catalogos
from src.core.texto import contar_palabras, etiqueta_capitulo_en_lista, formatear_encabezado_capitulo
from src.database.connection import crear_nuevo_proyecto
from src.database.db import consolidar_y_cerrar_wal
from src.database.repository import (
    actualizar_metadatos_proyecto_bd,
    cargar_catalogos_bd,
    cargar_clave_config_bd,
    cargar_diario_bd,
    cargar_menciones_bd,
    guardar_catalogos_bd,
    guardar_clave_config_bd,
    guardar_menciones_bd,
    registrar_diario_bd,
    validar_archivo_tinta,
)
from src.ui.dialogs import PageSetupDialog, BackupDialog, ExportDialog, ProjectPropertiesDialog
from src.ui.dialogs.ocr_dialog import OCRDialog
from src.ui.dialogs.preferences_dialog import PreferencesDialog
from src.ui.widgets import (
    TopBar, SidebarManuscript, EditorCanvas, SidebarInspector, StatusBar, CharacterGraphView
)
from src.ui.widgets.busy_overlay import mostrar_ocupado, ocultar_ocupado, ocupado

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, ruta_proyecto: str = None, tema: str | None = None, parent=None):
        super().__init__(parent)
        self.ruta_proyecto = ruta_proyecto
        self.tema = tema or ThemeManager.instancia().tema_actual()
        self.meta_proyecto = 60000
        self.es_modo_zen = False
        self._cambios_pendientes = False
        self._bloqueo_edicion_capitulo = False
        self.carpeta_respaldos = None
        self.carga_exitosa = True
        self._fuente_defecto = fuente_libro_predeterminada()
        self._tamano_defecto = 13
        self._interlineado_defecto = 1.5
        self._recursos_proyecto: list[dict] = []
        self._registros_diario: list[dict] = []
        self._estructura_libro: str = "continua"
        self._cronologia_capitulos: dict = {}
        self._arcos_narrativos: dict = {}
        self._aviso_corrector_limitado_mostrado: bool = False
        self._atajos_info: list[tuple[str, str]] = []
        self.servicio_proyecto = ProyectoService(self)

        settings = obtener_settings()
        auto_ms = int(settings.value("seguridad/autoguardado_ms", 3000))

        self._timer_autoguardado = QTimer(self)
        self._timer_autoguardado.setSingleShot(True)
        self._timer_autoguardado.setInterval(auto_ms)
        self._timer_autoguardado.timeout.connect(self._ejecutar_autoguardado)

        self._timer_analisis = QTimer(self)
        self._timer_analisis.setSingleShot(True)
        self._timer_analisis.setInterval(800)
        self._timer_analisis.timeout.connect(self._actualizar_analisis_inspector)

        self._cap_pendiente: dict | None = None
        self._timer_cambio_cap = QTimer(self)
        self._timer_cambio_cap.setSingleShot(True)
        self._timer_cambio_cap.setInterval(150)
        self._timer_cambio_cap.timeout.connect(self._aplicar_cambio_capitulo_pendiente)
        self._tarea_menciones: TareaRunnable | None = None
        self._menciones_en_curso: bool = False
        self._lt_client: LanguageToolClient | None = None
        self._lt_offset_base: int = 0
        self._lt_texto_revisado: str = ""
        self._lt_cap_id: str = ""
        self._lt_es_seleccion: bool = False

        self.resize(1280, 800)
        self.setMinimumSize(860, 560)
        self.setWindowIcon(obtener_icono_app())
        self._izq_auto_oculto = False
        self._der_auto_oculto = False
        self._izq_flotante = False
        self._der_flotante = False

        self._configurar_titulo()
        self._inicializar_ui()
        self._conectar_senales()
        self._aplicar_tema()

    def _configurar_titulo(self):
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            info = obtener_info_archivo_tinta(Path(self.ruta_proyecto))
            titulo = info.get("titulo", Path(self.ruta_proyecto).stem)
            self.autor_proyecto = info.get("autor", "Anónimo")
            self.meta_proyecto = info.get("meta", 60000)
            self.setWindowTitle(f"Tinta Studio — {titulo}")
        else:
            self.autor_proyecto = "Anónimo"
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

        self.splitter_cuerpo = QSplitter(Qt.Orientation.Horizontal)
        self.splitter_cuerpo.setChildrenCollapsible(False)
        self.splitter_cuerpo.addWidget(self.sidebar_izq)
        self.splitter_cuerpo.addWidget(self.editor_canvas)
        self.splitter_cuerpo.addWidget(self.sidebar_der)
        self.splitter_cuerpo.setStretchFactor(0, 0)
        self.splitter_cuerpo.setStretchFactor(1, 1)
        self.splitter_cuerpo.setStretchFactor(2, 0)

        settings = obtener_settings()
        tams = settings.value("ui/splitter_cuerpo")
        if isinstance(tams, list) and len(tams) == 3:
            self.splitter_cuerpo.setSizes([int(x) for x in tams])
        else:
            self.splitter_cuerpo.setSizes([220, 810, 250])
        self.splitter_cuerpo.splitterMoved.connect(
            lambda: obtener_settings().setValue("ui/splitter_cuerpo", self.splitter_cuerpo.sizes())
        )

        layout_cuerpo.addWidget(self.splitter_cuerpo)

        self.vista_personajes = CharacterGraphView(tema=self.tema)
        self.top_bar.alojar_barra_personajes(self.vista_personajes.barra_toolbar_grafo)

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
        self.top_bar.manual_solicitado.connect(self._abrir_manual_usuario)
        self.vista_personajes.salir_zen_solicitado.connect(lambda: self._toggle_zen() if self.es_modo_zen else None)
        self.vista_personajes.catalogos_modificados.connect(self._on_catalogos_modificados_desde_grafo)
        self.top_bar.modo_cambiado.connect(self._on_modo_cambiado)
        self.top_bar.modo_vista_pagina_cambiado.connect(self.editor_canvas.establecer_modo_vista_pagina)
        self.vista_personajes.grafo_modificado.connect(self._marcar_sin_guardar)
        self.vista_personajes.grafo_modificado.connect(self._recalcular_menciones_async)
        self.vista_personajes.ir_a_mencion_capitulo.connect(self._ir_a_mencion_en_manuscrito)
        self.vista_personajes.cronologia_cambiada.connect(self._on_cronologia_cambiada)
        self.vista_personajes.ir_a_capitulo.connect(self._ir_a_capitulo_desde_timeline)
        self.sidebar_der.arcos_cambiados.connect(self._on_arcos_cambiados)
        self.top_bar.nuevo_manuscrito_solicitado.connect(self._nuevo_manuscrito)
        self.top_bar.abrir_manuscrito_solicitado.connect(lambda: self._abrir_manuscrito(None))
        self.top_bar.abrir_reciente_solicitado.connect(self._abrir_manuscrito)
        self.top_bar.limpiar_recientes_solicitado.connect(self._limpiar_recientes)
        self.top_bar.cerrar_manuscrito_solicitado.connect(self._cerrar_manuscrito)
        self.top_bar.salir_solicitado.connect(self.close)
        self.top_bar.guardar_solicitado.connect(self.guardar_proyecto)
        self.top_bar.guardar_como_solicitado.connect(self.guardar_proyecto_como)
        self.top_bar.propiedades_solicitadas.connect(self._abrir_propiedades_proyecto)
        self.top_bar.restaurar_papelera_solicitado.connect(self.sidebar_izq.abrir_papelera)
        self.top_bar.vaciar_papelera_solicitado.connect(self.sidebar_izq.vaciar_papelera)
        self.top_bar.enviar_papelera_solicitado.connect(self.sidebar_izq.eliminar_capitulo_seleccionado)
        self.top_bar.respaldos_solicitado.connect(self._abrir_respaldos)
        self.top_bar.restaurar_respaldo_solicitado.connect(self._restaurar_desde_respaldo)
        self.top_bar.exportar_manuscrito.connect(self._abrir_exportar)
        self.top_bar.configuracion_pagina_solicitada.connect(self._abrir_configuracion_pagina)
        self.top_bar.preferencias_solicitadas.connect(self._abrir_preferencias)
        self.top_bar.herramientas_literarias.connect(lambda: self._abrir_preferencias(tab_inicial=1))
        self.top_bar.abrir_temas.connect(self._abrir_preferencias)
        self.top_bar.atajos_solicitados.connect(lambda: self._abrir_preferencias(tab_inicial=3))
        self.top_bar.digitalizar_ocr.connect(self._abrir_ocr)
        self.top_bar.acerca_de_solicitado.connect(self._mostrar_acerca_de)
        self.top_bar.gramatica_solicitada.connect(self._revisar_gramatica_online)
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

        self._registrar_atajos_centrales()

        self.sidebar_izq.capitulo_seleccionado.connect(self._on_capitulo_seleccionado)
        self.sidebar_izq.capitulos_actualizados.connect(self._on_capitulos_actualizados)
        self.sidebar_izq.papelera_cambiada.connect(self.top_bar.actualizar_papelera)
        self.sidebar_izq.antes_de_duplicar.connect(self._sincronizar_contenido_editor)
        self.sidebar_der.notas_cambiadas.connect(self._on_notas_cambiadas)
        self.sidebar_der.buscar_repeticion.connect(self._ir_a_repeticion_en_editor)
        self.sidebar_der.ir_a_parrafo.connect(lambda n: self._ir_a_repeticion_en_editor("", n))
        self.sidebar_der.reemplazar_sinonimo.connect(self._reemplazar_con_sinonimo)
        self.sidebar_der.personaje_olvidado_clicado.connect(self._ir_a_personaje_en_grafo)
        self.editor_canvas.editor_texto.selectionChanged.connect(self._on_seleccion_editor_cambiada)
        self.editor_canvas.busqueda_fuera_limite.connect(self._navegar_busqueda_todo_manuscrito)
        self.editor_canvas.busqueda_actualizada.connect(self._actualizar_etiqueta_busqueda_global)
        self.editor_canvas.zoom_cambiado.connect(self.barra_estado.actualizar_zoom)
        self.editor_canvas.palabra_ignorada.connect(lambda p: self._guardar_lista_corrector("spellcheck_ignoradas", p))
        self.editor_canvas.palabra_diccionario.connect(lambda p: self._guardar_lista_corrector("spellcheck_diccionario", p))
        self.editor_canvas.regla_gramatica_desactivada.connect(self._desactivar_regla_lt)
        self.editor_canvas.revisar_seleccion_gramatica_solicitada.connect(self._revisar_gramatica_online)
        self.barra_estado.siguiente_aviso_gramatica.connect(
            lambda: self.editor_canvas.navegar_aviso_gramatica(1)
        )
        self.barra_estado.zoom_menos.connect(
            lambda: self.editor_canvas.establecer_zoom(self.editor_canvas.zoom_porcentaje() - 10)
        )
        self.barra_estado.zoom_mas.connect(
            lambda: self.editor_canvas.establecer_zoom(self.editor_canvas.zoom_porcentaje() + 10)
        )
        self.barra_estado.zoom_ajustar.connect(self.editor_canvas.ajustar_al_ancho)
        self.barra_estado.fuente_clickeada.connect(self._abrir_propiedades_proyecto)
        self.barra_estado.actualizar_zoom(self.editor_canvas.zoom_porcentaje())

        self.top_bar.deshacer.connect(self.editor_canvas.deshacer)
        self.top_bar.rehacer.connect(self.editor_canvas.rehacer)
        self.top_bar.cortar.connect(self.editor_canvas.editor_texto.cut)
        self.top_bar.copiar.connect(self.editor_canvas.editor_texto.copy)
        self.top_bar.pegar.connect(self.editor_canvas.editor_texto.paste)
        self.top_bar.pegar_sin_formato_solicitado.connect(self.editor_canvas.pegar_sin_formato)
        self.top_bar.seleccionar_todo.connect(self.editor_canvas.editor_texto.selectAll)
        self.top_bar.formato_cambiado.connect(self.editor_canvas.aplicar_formato)
        self.top_bar.alineacion_cambiada.connect(self.editor_canvas.aplicar_alineacion)
        self.top_bar.fuente_cambiada.connect(self._on_fuente_cambiada)
        self.top_bar.tamano_cambiado.connect(self._on_tamano_cambiado)
        self.top_bar.interlineado_cambiado.connect(self._on_interlineado_cambiado)
        self.top_bar.estilo_parrafo_cambiado.connect(self.editor_canvas.aplicar_estilo_parrafo)
        self.top_bar.insertar_separador.connect(self.editor_canvas.insertar_separador)
        self.top_bar.insertar_raya.connect(self.editor_canvas.insertar_raya)
        self.top_bar.insertar_salto_pagina.connect(self.editor_canvas.insertar_salto_pagina)
        self.top_bar.insertar_imagen.connect(self.editor_canvas.insertar_imagen_dialogo)
        self.top_bar.limpiar_formato_solicitado.connect(self.editor_canvas.limpiar_formato_seleccion)
        self.top_bar.alternar_mayusculas_solicitado.connect(self.editor_canvas.alternar_mayusculas_seleccion)
        self.top_bar.insertar_comillas_solicitado.connect(self.editor_canvas.insertar_comillas_latinas)
        self.top_bar.buscar.connect(lambda: self.editor_canvas.abrir_busqueda(False))
        self.top_bar.reemplazar.connect(lambda: self.editor_canvas.abrir_busqueda(True))

        self.editor_canvas.deshacer_disponible.connect(self.top_bar.actualizar_deshacer)
        self.editor_canvas.rehacer_disponible.connect(self.top_bar.actualizar_rehacer)
        self.editor_canvas.formato_actual_cambiado.connect(self._on_formato_editor_cambiado)
        self.editor_canvas.texto_editado.connect(self._on_texto_editado)
        self.editor_canvas.conteo_palabras_actualizado.connect(self._on_conteo_palabras)
        self.editor_canvas.paginacion_cambiada.connect(self._on_paginacion_cambiada)
        self.editor_canvas.imagen_insertada.connect(self._on_imagen_insertada)

    def _registrar_atajos_centrales(self):
        acciones = self.top_bar.obtener_acciones_con_atajo()
        self._atajos_info = []
        for accion in acciones:
            sec_str = accion.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            self._atajos_info.append((accion.text().replace("…", ""), sec_str))

        globales = [
            ("Nuevo capítulo", QKeySequence("Ctrl+N"), self.sidebar_izq.agregar_nuevo_capitulo),
            ("Renombrar capítulo", QKeySequence("F2"), self.sidebar_izq.renombrar_capitulo_seleccionado),
            ("Ir a capítulo", QKeySequence("Ctrl+G"), self._ir_a_capitulo_atajo),
            ("Siguiente aviso de gramática", QKeySequence("F8"), lambda: self.editor_canvas.navegar_aviso_gramatica(1)),
            ("Aviso de gramática anterior", QKeySequence("Shift+F8"), lambda: self.editor_canvas.navegar_aviso_gramatica(-1)),
        ]
        for desc, secuencia, receptor in globales:
            accion = QAction(desc, self)
            accion.setShortcut(secuencia)
            accion.triggered.connect(receptor)
            self.addAction(accion)
            self._atajos_info.append((desc, QKeySequence(secuencia).toString(QKeySequence.SequenceFormat.NativeText)))

    def _cargar_datos_proyecto(self):
        self.editor_canvas.limpiar_cache_documentos()
        self._recursos_proyecto = []
        if not self.ruta_proyecto:
            cap_vacio = [{
                "id": str(uuid.uuid4()),
                "tipo": "capitulo",
                "titulo": "Capítulo 1",
                "contenido": "",
                "notas": "",
                "palabras": 0,
                "orden": 0,
            }]
            self._aplicar_tipografia_proyecto(self._fuente_defecto, self._tamano_defecto, self._interlineado_defecto)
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
            proyecto = self.servicio_proyecto.cargar(self.ruta_proyecto)
            self.sidebar_der.establecer_genero(proyecto.genero)
            self._recursos_proyecto = proyecto.recursos
            self.editor_canvas.registrar_recursos(self._recursos_proyecto)

            ultimo_id = proyecto.ultimo_capitulo_abierto
            self.carpeta_respaldos = proyecto.carpeta_respaldos
            self._fuente_defecto = proyecto.fuente
            self._tamano_defecto = proyecto.tamano_fuente
            self._interlineado_defecto = proyecto.interlineado
            self._estructura_libro = getattr(proyecto, "estructura_libro", "continua") or "continua"
            self.vista_personajes.establecer_estructura_libro(self._estructura_libro)
            try:
                raw_crono = cargar_clave_config_bd(self.ruta_proyecto, "cronologia_capitulos_json", "{}")
                self._cronologia_capitulos = json.loads(raw_crono or "{}")
            except Exception:
                self._cronologia_capitulos = {}
            self.vista_personajes.establecer_cronologia(self._cronologia_capitulos)
            try:
                raw_arcos = cargar_clave_config_bd(self.ruta_proyecto, "arcos_narrativos_json", "{}")
                self._arcos_narrativos = json.loads(raw_arcos or "{}")
            except Exception:
                self._arcos_narrativos = {}
            self._aplicar_tipografia_proyecto(self._fuente_defecto, self._tamano_defecto, self._interlineado_defecto)
            self.editor_canvas.configurar_pagina(proyecto.pagina.a_dict())

            if proyecto.capitulos:
                idx_seleccionar = 0
                for idx, cap_obj in enumerate(proyecto.capitulos):
                    if ultimo_id and cap_obj.id == ultimo_id:
                        idx_seleccionar = idx
                    cap_obj.palabras = self._contar_palabras_contenido(cap_obj.contenido)
                self.sidebar_izq.cargar_capitulos(proyecto.capitulos, seleccionar_indice=idx_seleccionar)
            else:
                cap_inicial = [{
                    "id": str(uuid.uuid4()),
                    "tipo": "capitulo",
                    "titulo": "Capítulo 1",
                    "contenido": "",
                    "notas": "",
                    "palabras": 0,
                    "orden": 0,
                }]
                self.sidebar_izq.cargar_capitulos(cap_inicial, seleccionar_indice=0)

            self.sidebar_izq.cargar_papelera(proyecto.papelera)
            self.top_bar.actualizar_papelera(len(self.sidebar_izq.papelera()))
            pjs, rels = proyecto.personajes, proyecto.relaciones
            self._ejecutar_respaldo_automatico(es_cierre=False)
        except (sqlite3.Error, OSError, ValueError) as e:
            logger.exception("Error al cargar el proyecto: %s", self.ruta_proyecto)
            QMessageBox.critical(self, "Error al abrir proyecto", f"No se pudo abrir el archivo de proyecto:\n{e}")
            self.carga_exitosa = False
            return

        total_inicial = self.sidebar_izq.obtener_total_palabras()
        try:
            registrar_diario_bd(
                self.ruta_proyecto,
                date.today().isoformat(),
                total_inicial,
                franja_horaria_actual(),
            )
            self._registros_diario = cargar_diario_bd(self.ruta_proyecto)
        except (sqlite3.Error, OSError):
            self._registros_diario = []

        self._cargar_listas_corrector()
        self._actualizar_recientes_menu()
        try:
            self._catalogos_proyecto = cargar_catalogos_bd(self.ruta_proyecto)
        except (sqlite3.Error, OSError):
            self._catalogos_proyecto = catalogos_por_defecto_fabrica()
        self.sidebar_izq.establecer_catalogos_seccion(self._catalogos_proyecto.get("seccion"))
        self.sidebar_der.establecer_catalogos_seccion(self._catalogos_proyecto.get("seccion"))
        self.vista_personajes.establecer_catalogos(self._catalogos_proyecto)
        cap = self.sidebar_izq.obtener_capitulo_actual()
        self._cargar_capitulo_inmediato(cap)
        caps_todos = self.sidebar_izq.obtener_todos_los_capitulos()
        self.vista_personajes.cargar_datos(
            pjs,
            rels,
            caps_todos,
            diferir_render=(self.stack_vistas.currentWidget() is not self.vista_personajes),
        )
        settings_m = obtener_settings()
        self._firma_menciones_prefs = (
            bool(settings_m.value("herramientas/olvidados_activo", True, type=bool)),
            int(settings_m.value("herramientas/olvidados_umbral", 3, type=int) or 3),
        )
        self._recalcular_menciones_async()

        self._cambios_pendientes = False
        self.barra_estado.actualizar_estado_guardado(True)
        self._registrar_en_historial()

    def _aplicar_tipografia_proyecto(self, fuente: str, tamano: int, interlineado: float):
        self.editor_canvas.aplicar_tipografia_defecto(fuente, tamano, interlineado)
        self.top_bar.establecer_tipografia(fuente, tamano, interlineado)
        self.barra_estado.actualizar_tipografia(fuente=fuente, tamano=tamano)
        self.barra_estado.actualizar_interlineado(interlineado)

    def _aplicar_tema(self):
        self.setStyleSheet(obtener_estilo_ventana_principal(self.tema))

    def _al_cambiar_tema(self, paleta: dict):
        self.tema = paleta.get("id", self.tema)
        self._aplicar_tema()

    def _abrir_preferencias(self, tab_inicial: int = 0):
        dlg = PreferencesDialog(
            ruta_proyecto=self.ruta_proyecto,
            carpeta_respaldos=self.carpeta_respaldos,
            atajos_info=self._atajos_info,
            antes_de_respaldar=self.guardar_proyecto,
            tab_inicial=tab_inicial,
            parent=self,
        )
        dlg.preferencias_aplicadas.connect(self._aplicar_preferencias)
        dlg.exec()

    def _aplicar_preferencias(self, datos: dict):
        if datos.get("carpeta_respaldos"):
            self.carpeta_respaldos = datos["carpeta_respaldos"]
        auto_ms = int(datos.get("autoguardado_ms", 3000))
        self._timer_autoguardado.setInterval(auto_ms)
        if "inspector" in datos:
            self.sidebar_der.aplicar_visibilidad_secciones(datos["inspector"])
            if "corrector" in datos["inspector"]:
                activo_corr = bool(datos["inspector"]["corrector"])
                self.editor_canvas.establecer_corrector_activo(activo_corr)
                if activo_corr:
                    self._verificar_diccionario_corrector()
            self._actualizar_analisis_inspector()

        settings = obtener_settings()
        lt_activo = bool(datos.get("languagetool", settings.value("herramientas/lt_activo", False, type=bool)))
        self.top_bar.establecer_gramatica_visible(lt_activo)
        if not lt_activo:
            if self._lt_client is not None:
                self._lt_client.cancelar()
            self.editor_canvas.limpiar_marcas_gramatica()
            self.barra_estado.limpiar_aviso_gramatica()
        firma_menciones = (
            bool(settings.value("herramientas/olvidados_activo", True, type=bool)),
            int(settings.value("herramientas/olvidados_umbral", 3, type=int) or 3),
        )
        if firma_menciones != getattr(self, "_firma_menciones_prefs", None):
            self._firma_menciones_prefs = firma_menciones
            self._recalcular_menciones_async()

    def _detener_tareas_segundo_plano(self) -> None:
        if self._tarea_menciones is not None:
            self._tarea_menciones.cancelar()
            self._tarea_menciones = None
        if self._lt_client is not None:
            self._lt_client.cancelar()
        self._menciones_en_curso = False
        hl = getattr(self.editor_canvas, "_highlighter", None)
        if hl is not None and getattr(hl, "_tarea_dicc", None) is not None:
            hl._tarea_dicc.cancelar()
            hl._tarea_dicc = None
        QThreadPool.globalInstance().waitForDone(5000)

    def _al_terminar_menciones(self, paquete) -> None:
        if not shiboken6.isValid(self):
            return
        if not isinstance(paquete, tuple) or len(paquete) != 2:
            return
        tid, res = paquete
        if tid != getattr(self, "_menciones_tarea_id", 0):
            return
        self._menciones_en_curso = False
        self._tarea_menciones = None
        try:
            settings = obtener_settings()
            activo = settings.value("herramientas/olvidados_activo", True, type=bool)
            umbral = int(settings.value("herramientas/olvidados_umbral", 3, type=int) or 3)
            self.vista_personajes.establecer_menciones(res.get("por_personaje", {}), umbral_olvido=umbral)
            alertas = self.vista_personajes.obtener_alertas_olvidados()
            self.sidebar_der.actualizar_alertas_olvidados(alertas, habilitado=bool(activo))
        except RuntimeError:
            pass
        finally:
            ocultar_ocupado(self.vista_personajes)

    def _recalcular_menciones_async(self, sincrono: bool = False) -> None:
        if self._tarea_menciones is not None:
            self._tarea_menciones.cancelar()
            self._tarea_menciones = None
        tid = getattr(self, "_menciones_tarea_id", 0) + 1
        self._menciones_tarea_id = tid
        self._sincronizar_contenido_editor()
        caps = [dict(c) for c in self.sidebar_izq.obtener_todos_los_capitulos()]
        for c in caps:
            cid = c.get("id", "")
            doc_cache = self.editor_canvas._documentos_cache.get(cid)
            if doc_cache is not None:
                c["_texto_plano"] = doc_cache.toPlainText()
        pjs = [dict(p) for p in self.vista_personajes.grafo.obtener_todos_los_personajes()]
        ruta = self.ruta_proyecto
        self._menciones_en_curso = True

        def _tarea():
            cache = []
            if ruta and Path(ruta).exists():
                try:
                    cache = cargar_menciones_bd(ruta)
                except (sqlite3.Error, OSError):
                    cache = []
            res = calcular_menciones_proyecto(caps, pjs, cache)
            if ruta and Path(ruta).exists() and res.get("nuevas_filas"):
                try:
                    guardar_menciones_bd(ruta, res["nuevas_filas"])
                except (sqlite3.Error, OSError):
                    pass
            return (tid, res)

        if sincrono:
            self._al_terminar_menciones(_tarea())
            return

        tarea = TareaRunnable(_tarea)
        tarea.signals.terminado.connect(self._al_terminar_menciones, Qt.ConnectionType.QueuedConnection)
        self._tarea_menciones = tarea
        QThreadPool.globalInstance().start(tarea)

    def _ir_a_personaje_en_grafo(self, personaje_id: str) -> None:
        self.top_bar.establecer_modo("personajes")
        self._on_modo_cambiado("personajes")
        if personaje_id:
            self.vista_personajes._seleccionar_personaje(personaje_id)

    def _ir_a_mencion_en_manuscrito(self, cap_id: str, primera_pos: int) -> None:
        self.top_bar.establecer_modo("manuscrito")
        self._on_modo_cambiado("manuscrito")
        caps = self.sidebar_izq.obtener_todos_los_capitulos()
        for idx, c in enumerate(caps):
            if c.get("id") == cap_id:
                self.sidebar_izq.seleccionar_capitulo(idx)
                break
        if primera_pos >= 0:
            cur = self.editor_canvas.editor_texto.textCursor()
            max_pos = max(0, len(self.editor_canvas.editor_texto.toPlainText()) - 1)
            cur.setPosition(min(primera_pos, max_pos))
            self.editor_canvas.editor_texto.setTextCursor(cur)
            self.editor_canvas.editor_texto.ensureCursorVisible()
            self.editor_canvas.editor_texto.setFocus()

    def _verificar_diccionario_corrector(self) -> None:
        if not self._aviso_corrector_limitado_mostrado and not diccionario_hunspell_disponible():
            self._aviso_corrector_limitado_mostrado = True
            self.barra_estado.mostrar_aviso("Corrector limitado: falta el diccionario completo", 6000)

    def _cargar_listas_corrector(self) -> None:
        if not self.ruta_proyecto:
            return
        try:
            ign = json.loads(cargar_clave_config_bd(self.ruta_proyecto, "spellcheck_ignoradas", "[]"))
            dic = json.loads(cargar_clave_config_bd(self.ruta_proyecto, "spellcheck_diccionario", "[]"))
        except (sqlite3.Error, OSError, ValueError):
            ign, dic = [], []
        self.editor_canvas.establecer_listas_corrector(ign, dic)
        from src.core.config import CORRECTOR_ACTIVO_DEFECTO

        if obtener_settings().value("editor/corrector_ortografico", CORRECTOR_ACTIVO_DEFECTO, type=bool):
            self._verificar_diccionario_corrector()

    def _guardar_lista_corrector(self, clave: str, palabra: str) -> None:
        if not self.ruta_proyecto or not palabra.strip():
            return
        try:
            lista = json.loads(cargar_clave_config_bd(self.ruta_proyecto, clave, "[]"))
        except (sqlite3.Error, OSError, ValueError):
            lista = []
        p_low = palabra.strip().lower()
        if p_low not in lista:
            lista.append(p_low)
            try:
                guardar_clave_config_bd(self.ruta_proyecto, clave, json.dumps(lista, ensure_ascii=False))
            except (sqlite3.Error, OSError):
                pass

    def _desactivar_regla_lt(self, rule_id: str) -> None:
        if not self.ruta_proyecto or not rule_id.strip():
            return
        try:
            reglas = json.loads(cargar_clave_config_bd(self.ruta_proyecto, "lt_reglas_desactivadas", "[]"))
        except (sqlite3.Error, OSError, ValueError):
            reglas = []
        rid = rule_id.strip()
        if rid not in reglas:
            reglas.append(rid)
            try:
                guardar_clave_config_bd(
                    self.ruta_proyecto,
                    "lt_reglas_desactivadas",
                    json.dumps(reglas, ensure_ascii=False),
                )
            except (sqlite3.Error, OSError):
                pass

    def _revisar_gramatica_online(self) -> None:
        settings = obtener_settings()
        lt_activo = bool(settings.value("herramientas/lt_activo", False, type=bool))
        fecha_cons = str(settings.value("herramientas/lt_consentimiento_fecha", "") or "").strip()
        if not lt_activo or not fecha_cons:
            return

        cur = self.editor_canvas.editor_texto.textCursor()
        if cur.hasSelection():
            self._lt_offset_base = cur.selectionStart()
            texto = cur.selectedText().replace("\u2029", "\n")
        else:
            self._lt_offset_base = 0
            texto = self.editor_canvas.editor_texto.toPlainText()

        if not texto.strip():
            self.barra_estado.mostrar_aviso_gramatica("No hay texto para revisar.")
            return

        reglas_desactivadas: list[str] = []
        if self.ruta_proyecto:
            try:
                reglas_desactivadas = json.loads(
                    cargar_clave_config_bd(self.ruta_proyecto, "lt_reglas_desactivadas", "[]")
                )
            except (sqlite3.Error, OSError, ValueError):
                reglas_desactivadas = []

        servidor = str(settings.value("herramientas/lt_servidor", LT_SERVIDOR_DEFECTO) or "").strip() or LT_SERVIDOR_DEFECTO
        usuario = str(settings.value("herramientas/lt_usuario", "") or "").strip()
        api_key = cargar_api_key_lt(usuario)

        if self._lt_client is not None:
            self._lt_client.cancelar()
            self._lt_client.deleteLater()
        self._lt_client = LanguageToolClient(
            servidor=servidor,
            usuario=usuario,
            api_key=api_key,
            parent=self,
        )
        self._lt_client.progreso.connect(self._on_lt_progreso)
        self._lt_client.terminado.connect(self._on_lt_completado)
        self._lt_client.error.connect(self._on_lt_error)

        self._lt_texto_revisado = texto
        self._lt_cap_id = self.editor_canvas.capitulo_actual_id() or ""
        self._lt_es_seleccion = bool(cur.hasSelection())
        self.barra_estado.mostrar_aviso_gramatica("Revisando gramática…")
        self._lt_client.revisar_texto(
            texto=texto,
            reglas_desactivadas=set(reglas_desactivadas),
        )

    def _on_lt_progreso(self, actual: int, total: int) -> None:
        if total > 1:
            self.barra_estado.mostrar_aviso_gramatica(f"Revisando gramática… {actual} de {total}")
        else:
            self.barra_estado.mostrar_aviso_gramatica("Revisando gramática…")

    def _on_lt_completado(self, matches: list[dict]) -> None:
        cap_id = self._lt_cap_id or (self.editor_canvas.capitulo_actual_id() or "")
        total = self.editor_canvas.establecer_marcas_gramatica_en_capitulo(
            cap_id,
            matches,
            base_utf16=self._lt_offset_base,
            texto_revisado=self._lt_texto_revisado,
        )
        if cap_id == (self.editor_canvas.capitulo_actual_id() or ""):
            self.barra_estado.mostrar_aviso_gramatica(
                "",
                es_atribucion=True,
                total_avisos=total,
                es_seleccion=self._lt_es_seleccion,
            )
            if total > 0:
                self.editor_canvas.navegar_aviso_gramatica(0, solo_si_fuera_de_vista=True)

    def _on_lt_error(self, mensaje: str) -> None:
        if mensaje:
            self.barra_estado.mostrar_aviso_gramatica(mensaje, es_atribucion=False)
        else:
            self.barra_estado.limpiar_aviso_gramatica()

    def _abrir_ocr(self):
        dlg = OCRDialog(parent=self)
        dlg.texto_listo.connect(lambda txt, dest, d=dlg: self._insertar_texto_ocr(txt, dest, d.ruta_imagen))
        dlg.exec()

    def _insertar_texto_ocr(self, texto: str, destino: str, ruta_imagen_ocr: str | None = None):
        if ruta_imagen_ocr and Path(ruta_imagen_ocr).exists():
            try:
                datos_img = Path(ruta_imagen_ocr).read_bytes()
                rec_id = uuid.uuid4().hex
                nom_img = f"ocr_{Path(ruta_imagen_ocr).name}"
                self._recursos_proyecto = [r for r in self._recursos_proyecto if r.get("nombre") != nom_img]
                self._recursos_proyecto.append({"id": rec_id, "nombre": nom_img, "mime": "image/png", "datos": datos_img})
                self.editor_canvas.registrar_recursos([{"id": rec_id, "nombre": nom_img, "mime": "image/png", "datos": datos_img}])
            except OSError:
                logger.warning("No se pudo adjuntar la imagen OCR %s al respaldo.", ruta_imagen_ocr)
        if destino == "capitulo_nuevo":
            self.sidebar_izq.agregar_nuevo_capitulo()
            self.editor_canvas.editor_texto.insertPlainText(texto)
        elif destino == "final_capitulo":
            cur = self.editor_canvas.editor_texto.textCursor()
            cur.movePosition(cur.MoveOperation.End)
            self.editor_canvas.editor_texto.setTextCursor(cur)
            self.editor_canvas.editor_texto.insertPlainText("\n\n" + texto)
        else:
            self.editor_canvas.editor_texto.insertPlainText(texto)
        self.editor_canvas.editor_texto.setFocus()

    def _on_cronologia_cambiada(self, datos: dict):
        self._cronologia_capitulos = dict(datos or {})
        self._marcar_sin_guardar()

    def _on_arcos_cambiados(self, datos: dict):
        self._arcos_narrativos = dict(datos or {})
        self._marcar_sin_guardar()

    def _ir_a_capitulo_desde_timeline(self, cap_id: str):
        if cap_id:
            for idx, c in enumerate(self.sidebar_izq.obtener_todos_los_capitulos()):
                if c.get("id") == cap_id:
                    self.sidebar_izq.seleccionar_fila(idx)
                    break
        self.top_bar.act_manuscrito.trigger()

    def _actualizar_analisis_inspector(self):
        texto = self.editor_canvas.editor_texto.toPlainText()
        nombres_pjs = {
            p.get("nombre", "")
            for p in self.vista_personajes.grafo.obtener_todos_los_personajes()
            if p.get("nombre")
        }
        caps = self.sidebar_izq.obtener_todos_los_capitulos()
        total_pal = sum(int(c.get("palabras", 0) or 0) for c in caps)
        self.sidebar_der.actualizar_analisis(
            texto,
            self._registros_diario,
            nombres_personajes=nombres_pjs,
            palabras_manuscrito=total_pal,
        )
        meta = max(1, int(getattr(self.sidebar_der, "_meta_novela", 60000) or 60000))
        fila_act = self.sidebar_izq.fila_actual()
        cap_id = caps[fila_act]["id"] if 0 <= fila_act < len(caps) else ""
        self.sidebar_der.actualizar_arcos(
            caps,
            estructura_libro=getattr(self, "_estructura_libro", "continua"),
            cap_activo_id=cap_id,
            arcos_data=self._arcos_narrativos,
            pct_avance=min(1.0, total_pal / meta),
        )

    def _ir_a_repeticion_en_editor(self, palabra: str, parrafo: int):
        editor = self.editor_canvas.editor_texto
        doc = editor.document()
        bloque = doc.findBlockByNumber(max(0, parrafo - 1))
        if bloque.isValid():
            cur = editor.textCursor()
            cur.setPosition(bloque.position())
            editor.setTextCursor(cur)
            if palabra:
                found = doc.find(palabra, bloque.position())
                if not found.isNull():
                    editor.setTextCursor(found)
        editor.setFocus()
        if palabra:
            self._buscar_palabra_en_editor(palabra)

    def _buscar_palabra_en_editor(self, palabra: str):
        self.editor_canvas.search_overlay.input_buscar.setText(palabra)
        self.editor_canvas.abrir_busqueda(False)

    def _on_seleccion_editor_cambiada(self):
        sel = self.editor_canvas.editor_texto.textCursor().selectedText().strip()
        if sel and " " not in sel and len(sel) <= 40:
            self.sidebar_der.actualizar_sinonimos_palabra(sel)
        else:
            self.sidebar_der.actualizar_sinonimos_palabra("")

    def _reemplazar_con_sinonimo(self, sinonimo: str):
        cur = self.editor_canvas.editor_texto.textCursor()
        if cur.hasSelection():
            sel = cur.selectedText()
            if sel and sel[0].isupper():
                sinonimo = sinonimo[0].upper() + sinonimo[1:]
            cur.insertText(sinonimo)
            self.editor_canvas.editor_texto.setTextCursor(cur)
            self.editor_canvas.editor_texto.setFocus()

    def _contar_coincidencias_en_texto(self, texto: str, termino: str, mayus: bool, completas: bool) -> int:
        if not texto or not termino:
            return 0
        patron = re.escape(termino)
        if completas:
            patron = rf"\b{patron}\b"
        flags = 0 if mayus else re.IGNORECASE
        return len(re.findall(patron, texto, flags=flags))

    def _navegar_busqueda_todo_manuscrito(self, direccion: str):
        so = self.editor_canvas.search_overlay
        if not so.chk_todo_manuscrito.isChecked():
            return
        termino = so.obtener_texto_busqueda()
        if not termino:
            return
        caps = self.sidebar_izq.obtener_todos_los_capitulos()
        if not caps:
            return
        actual = max(0, self.sidebar_izq.fila_actual())
        mayus, completas = so.obtener_opciones()
        paso = 1 if direccion == "siguiente" else -1
        for offset in range(1, len(caps) + 1):
            idx = (actual + paso * offset) % len(caps)
            cap = caps[idx]
            texto_plano = self.editor_canvas.obtener_texto_plano_de_documento(
                cap["id"], cap.get("contenido", "")
            )
            if self._contar_coincidencias_en_texto(texto_plano, termino, mayus, completas) > 0:
                if idx != actual:
                    self.sidebar_izq.seleccionar_fila(idx)
                    self.editor_canvas.abrir_busqueda(so.modo_reemplazo())
                if direccion == "anterior":
                    self.editor_canvas.enfocar_ultima_coincidencia()
                self._actualizar_etiqueta_busqueda_global()
                return

    def _actualizar_etiqueta_busqueda_global(self):
        so = self.editor_canvas.search_overlay
        if so.isHidden() or not so.chk_todo_manuscrito.isChecked():
            return
        termino = so.obtener_texto_busqueda()
        if not termino:
            return
        caps = self.sidebar_izq.obtener_todos_los_capitulos()
        actual = self.sidebar_izq.fila_actual()
        mayus, completas = so.obtener_opciones()

        total_global = 0
        previos = 0
        for idx, cap in enumerate(caps):
            texto_plano = self.editor_canvas.obtener_texto_plano_de_documento(
                cap["id"], cap.get("contenido", "")
            )
            n = self._contar_coincidencias_en_texto(texto_plano, termino, mayus, completas)
            total_global += n
            if idx < actual:
                previos += n

        if total_global == 0:
            so.actualizar_contador(0, 0)
            return

        if self.editor_canvas.coincidencias_busqueda() and self.editor_canvas.indice_busqueda() >= 0:
            pos_global = previos + self.editor_canvas.indice_busqueda() + 1
            etiqueta = self.sidebar_izq.obtener_etiqueta_actual()
            so.actualizar_contador(pos_global, total_global, sufijo=etiqueta)
        else:
            # Saltar automáticamente al primer capítulo con coincidencias si el actual tiene 0
            for offset in range(1, len(caps)):
                idx = (actual + offset) % len(caps)
                cap = caps[idx]
                texto_plano = self.editor_canvas.obtener_texto_plano_de_documento(
                    cap["id"], cap.get("contenido", "")
                )
                if self._contar_coincidencias_en_texto(texto_plano, termino, mayus, completas) > 0:
                    self.sidebar_izq.seleccionar_fila(idx)
                    self.editor_canvas.abrir_busqueda(so.modo_reemplazo())
                    return

    def _on_capitulo_seleccionado(self, cap: dict):
        if not cap:
            return
        self._cap_pendiente = cap
        self._timer_cambio_cap.start()

    def _aplicar_cambio_capitulo_pendiente(self):
        cap = self._cap_pendiente
        self._cap_pendiente = None
        if cap:
            self._cargar_capitulo_inmediato(cap)

    def _cargar_capitulo_inmediato(self, cap: dict):
        if not cap:
            return
        with ocupado(self.editor_canvas, "Cargando capítulo…"):
            cap_anterior_id = self.editor_canvas.capitulo_actual_id()
            if cap_anterior_id and cap_anterior_id != cap.get("id"):
                contenido_ant = self.editor_canvas.obtener_contenido_de_documento(cap_anterior_id)
                if contenido_ant is not None:
                    self.sidebar_izq.actualizar_contenido_capitulo(cap_anterior_id, contenido_ant)

            etiqueta = self.sidebar_izq.obtener_etiqueta_actual()
            titulo = cap.get("titulo", "")
            contenido = cap.get("contenido", "")
            sec_info = buscar_seccion_en_catalogo(
                getattr(self, "_catalogos_proyecto", {}).get("seccion", []),
                cap.get("tipo", "capitulo"),
            )
            encabezado = formatear_encabezado_capitulo(etiqueta, titulo, sec_info=sec_info)

            self._bloqueo_edicion_capitulo = True
            self.editor_canvas.cargar_capitulo(
                cap.get("id", ""),
                encabezado,
                contenido,
                self._recursos_proyecto,
            )
            self._bloqueo_edicion_capitulo = False
            if cap_anterior_id and cap_anterior_id != cap.get("id"):
                self.barra_estado.limpiar_aviso_gramatica()

            self.sidebar_der.establecer_notas(cap.get("notas", ""))
            self.sidebar_der.marcar_analizando()
            self._actualizar_estadisticas()
            self._timer_analisis.start()
            self._on_paginacion_cambiada(
                self.editor_canvas.pagina_actual(),
                self.editor_canvas.total_paginas(),
            )

    def _on_capitulos_actualizados(self, capitulos: list):
        cap = self.sidebar_izq.obtener_capitulo_actual()
        if cap:
            etiqueta = self.sidebar_izq.obtener_etiqueta_actual()
            titulo = cap.get("titulo", "")
            sec_info = buscar_seccion_en_catalogo(
                getattr(self, "_catalogos_proyecto", {}).get("seccion", []),
                cap.get("tipo", "capitulo"),
            )
            encabezado = formatear_encabezado_capitulo(etiqueta, titulo, sec_info=sec_info)
            self.editor_canvas.establecer_titulo_capitulo(encabezado)
        self._actualizar_estadisticas()
        self._on_paginacion_cambiada(
            self.editor_canvas.pagina_actual(),
            self.editor_canvas.total_paginas(),
        )
        self._marcar_sin_guardar()

    def _on_notas_cambiadas(self, texto: str):
        self.sidebar_izq.actualizar_notas_capitulo_actual(texto)
        self._marcar_sin_guardar()

    def _on_imagen_insertada(self, rec_id: str, nombre: str, mime: str, datos: bytes):
        self._recursos_proyecto = [r for r in self._recursos_proyecto if r.get("id") != rec_id]
        self._recursos_proyecto.append({"id": rec_id, "nombre": nombre, "mime": mime, "datos": datos})
        self._marcar_sin_guardar()

    def _limpiar_fuentes_fijas_libro(self, nueva_fuente: str, preguntar: bool = True) -> None:
        from PySide6.QtGui import QTextDocument
        from src.ui.widgets.editor_canvas import EditorCanvas, limpiar_html_capitulo_para_guardar

        caps_modelo = self.sidebar_izq.capitulos_modelo()
        caps_con_fijas: list[tuple[object, QTextDocument, bool]] = []
        for cap in caps_modelo:
            doc = self.editor_canvas._documentos_cache.get(cap.id)
            es_cache = doc is not None
            if doc is None:
                doc = QTextDocument(self)
                if cap.contenido and ("<" in cap.contenido and ">" in cap.contenido):
                    doc.setHtml(cap.contenido)
                else:
                    doc.setPlainText(cap.contenido or "")
            if EditorCanvas.doc_tiene_fuentes_fijas(doc, nueva_fuente):
                caps_con_fijas.append((cap, doc, es_cache))

        if not caps_con_fijas:
            return

        if preguntar:
            box = QMessageBox(self)
            box.setWindowTitle("Fuente del libro")
            box.setText(
                f"Hay texto con otra fuente aplicada a mano en {len(caps_con_fijas)} capítulo(s). "
                f"¿Quieres usar «{nueva_fuente}» también ahí?"
            )
            btn_todo = box.addButton("Aplicar a todo el libro", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("Mantener esos fragmentos", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(btn_todo)
            box.exec()
            if box.clickedButton() is not btn_todo:
                return

        for cap, doc, es_cache in caps_con_fijas:
            if EditorCanvas.limpiar_fuentes_fijas_en_doc(doc):
                cap._sucio = True
                if not es_cache:
                    from PySide6.QtGui import QFont

                    doc.setDefaultFont(QFont(nueva_fuente, self._tamano_defecto))
                    cap.contenido = limpiar_html_capitulo_para_guardar(doc)

    def _on_fuente_cambiada(self, fuente: str):
        editor = self.editor_canvas.editor_texto
        cur = editor.textCursor()
        max_pos = max(0, editor.document().characterCount() - 1)
        if cur.hasSelection() and cur.selectionStart() == 0 and cur.selectionEnd() >= max_pos and max_pos > 0:
            settings = obtener_settings()
            accion = str(settings.value("editor/fuente_sel_todo_accion", "") or "")
            if accion not in ("todo", "capitulo"):
                from PySide6.QtWidgets import QCheckBox

                box = QMessageBox(self)
                box.setWindowTitle("Fuente del libro")
                box.setText(f"¿Cambiar la fuente de todo el libro a {fuente}?")
                btn_todo = box.addButton("Todo el libro", QMessageBox.ButtonRole.AcceptRole)
                box.addButton("Solo este capítulo", QMessageBox.ButtonRole.RejectRole)
                box.setDefaultButton(btn_todo)
                chk = QCheckBox("No volver a preguntar")
                box.setCheckBox(chk)
                box.exec()
                accion = "todo" if box.clickedButton() is btn_todo else "capitulo"
                if chk.isChecked():
                    settings.setValue("editor/fuente_sel_todo_accion", accion)
            if accion == "todo":
                self._fuente_defecto = fuente
                self._limpiar_fuentes_fijas_libro(fuente, preguntar=False)
                self._aplicar_tipografia_proyecto(self._fuente_defecto, self._tamano_defecto, self._interlineado_defecto)
                self._marcar_sin_guardar()
                return

        self.editor_canvas.aplicar_fuente(fuente)
        self.barra_estado.actualizar_tipografia(fuente=fuente)
        self._marcar_sin_guardar()

    def _on_tamano_cambiado(self, tamano: int):
        self.editor_canvas.aplicar_tamano(tamano)
        self.barra_estado.actualizar_tipografia(tamano=tamano)
        self._marcar_sin_guardar()

    def _on_interlineado_cambiado(self, lh: float):
        self._interlineado_defecto = lh
        self.editor_canvas.cambiar_interlineado(lh)
        self.barra_estado.actualizar_interlineado(lh)
        self._marcar_sin_guardar()

    def _abrir_manual_usuario(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        raiz = (
            Path(sys._MEIPASS)
            if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
            else Path(__file__).resolve().parent.parent.parent
        )
        ruta_manual = raiz / "docs" / "manual" / "index.html"
        if ruta_manual.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(ruta_manual)))
        else:
            QMessageBox.information(self, "Manual de usuario", f"No se encontró el manual en:\n{ruta_manual}")

    def _mostrar_acerca_de(self):
        from src.ui.dialogs.about_dialog import AboutDialog

        dlg = AboutDialog(parent=self)
        dlg.exec()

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
            self._recalcular_menciones_async()
            return True
        except Exception as e:
            logger.exception("Error en Guardar como (%s)", ruta_path)
            self.barra_estado.actualizar_estado_guardado(False, error=str(e))
            QMessageBox.critical(self, "Error al guardar", f"No se pudo guardar el proyecto en la nueva ruta:\n{e}")
            return False

    def _actualizar_recientes_menu(self):
        self.top_bar.actualizar_recientes(cargar_historial())

    def _limpiar_recientes(self):
        guardar_lista_completa([])
        self._actualizar_recientes_menu()

    def _confirmar_cambios_antes_de_cambiar(self) -> bool:
        if not getattr(self, "_cambios_pendientes", False):
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Cambios sin guardar")
        box.setText("El manuscrito actual tiene cambios sin guardar. ¿Deseas guardarlos antes de continuar?")
        box.setIcon(QMessageBox.Icon.Question)
        btn_guardar = box.addButton("Guardar", QMessageBox.ButtonRole.AcceptRole)
        btn_descartar = box.addButton("No guardar", QMessageBox.ButtonRole.DestructiveRole)
        btn_cancelar = box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_guardar)
        box.exec()
        clic = box.clickedButton()
        if clic is btn_cancelar or clic is None:
            return False
        if clic is btn_guardar:
            return bool(self.guardar_proyecto())
        if clic is btn_descartar:
            return True
        return True

    def _cargar_otro_proyecto(self, ruta: str) -> bool:
        ruta_norm = str(Path(ruta).resolve())
        ruta_anterior = self.ruta_proyecto
        self._timer_autoguardado.stop()
        self.editor_canvas.cerrar_busqueda()
        self.editor_canvas.limpiar_cache_documentos()
        self.sidebar_der.actualizar_sinonimos_palabra("")
        self.top_bar.actualizar_deshacer(False)
        self.top_bar.actualizar_rehacer(False)
        self._cambios_pendientes = False
        if ruta_anterior and Path(ruta_anterior).resolve() != Path(ruta_norm):
            self._detener_tareas_segundo_plano()
            consolidar_y_cerrar_wal(ruta_anterior)
        self.ruta_proyecto = ruta_norm
        self._cargar_datos_proyecto()
        if not self.carga_exitosa:
            self._timer_autoguardado.start()
            return False
        self._configurar_titulo()
        self._registrar_en_historial()
        self._actualizar_recientes_menu()
        self.barra_estado.actualizar_estado_guardado(True)
        self._timer_autoguardado.start()
        return True

    def _abrir_manuscrito(self, ruta: str | None = None) -> bool:
        if not self._confirmar_cambios_antes_de_cambiar():
            return False
        if not ruta:
            ruta, _ = QFileDialog.getOpenFileName(
                self,
                "Abrir manuscrito",
                "",
                "Manuscritos Tinta (*.tinta)",
            )
        if not ruta:
            return False
        try:
            validar_archivo_tinta(ruta)
        except Exception as exc:
            QMessageBox.critical(self, "Error al abrir proyecto", f"El archivo no es un proyecto válido:\n{exc}")
            return False
        return self._cargar_otro_proyecto(ruta)

    def _nuevo_manuscrito(self) -> bool:
        if not self._confirmar_cambios_antes_de_cambiar():
            return False
        dlg = ProjectPropertiesDialog(
            datos={
                "titulo": "",
                "autor": self.autor_proyecto,
                "genero": "Novela",
                "meta": 60000,
                "fuente": self._fuente_defecto,
                "tamano": self._tamano_defecto,
                "interlineado": self._interlineado_defecto,
            },
            parent=self,
        )
        dlg.setWindowTitle("Nuevo manuscrito")
        if dlg.exec() != dlg.DialogCode.Accepted:
            return False
        datos = dlg.obtener_datos()
        titulo = (datos.get("titulo") or "").strip() or "Nuevo manuscrito"
        ruta, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar nuevo manuscrito",
            f"{titulo}.tinta",
            "Manuscritos Tinta (*.tinta)",
        )
        if not ruta:
            return False
        if not ruta.lower().endswith(".tinta"):
            ruta += ".tinta"
        crear_nuevo_proyecto(
            ruta,
            titulo,
            autor=datos.get("autor", ""),
            genero=datos.get("genero", "Novela"),
            meta=int(datos.get("meta", 60000)),
        )
        registrar_proyecto(
            titulo,
            ruta,
            genero=datos.get("genero", "Novela"),
            palabras=0,
            meta=int(datos.get("meta", 60000)),
        )
        return self._cargar_otro_proyecto(ruta)

    def _cerrar_manuscrito(self) -> None:
        if not self._confirmar_cambios_antes_de_cambiar():
            return
        self._detener_tareas_segundo_plano()
        if self.ruta_proyecto:
            consolidar_y_cerrar_wal(self.ruta_proyecto)
        from src.ui.launcher_dialog import LauncherDialog
        lanzador = LauncherDialog(tema=ThemeManager.instancia().tema_actual())
        self._cambios_pendientes = False
        if lanzador.exec() == lanzador.DialogCode.Accepted and lanzador.ruta_proyecto:
            self._cargar_otro_proyecto(lanzador.ruta_proyecto)
        else:
            self.close()

    def _actualizar_estadisticas(self):
        cap = self.sidebar_izq.obtener_capitulo_actual()
        cap_num = self.sidebar_izq.obtener_etiqueta_actual() or "Cap. I"
        cap_palabras = cap.get("palabras", 0) if cap else 0
        total_palabras = self.sidebar_izq.obtener_total_palabras()

        self.barra_estado.actualizar_conteo(
            capitulo_palabras=cap_palabras,
            total_palabras=total_palabras,
            capitulo_nombre=cap_num
        )
        hoy_palabras = self.sidebar_der.calcular_palabras_hoy(self._registros_diario)
        self.sidebar_der.actualizar_metricas(total_palabras, self.meta_proyecto, hoy_palabras=hoy_palabras)

    def _sincronizar_contenido_editor(self):
        editor = self.editor_canvas.editor_texto
        cap_id = self.editor_canvas.capitulo_actual_id()
        texto_plano = editor.toPlainText()
        html_actual = editor.toHtml()
        contenido = html_actual if texto_plano.strip() or "<img" in html_actual or "<hr" in html_actual else ""
        if cap_id:
            self.sidebar_izq.actualizar_contenido_capitulo(cap_id, contenido)
            self.sidebar_izq.actualizar_palabras_capitulo(cap_id, contar_palabras(texto_plano))
        else:
            self.sidebar_izq.actualizar_contenido_capitulo_actual(contenido)
            self.sidebar_izq.actualizar_palabras_capitulo_actual(contar_palabras(texto_plano))
        for cap in self.sidebar_izq.capitulos_modelo():
            html_doc = self.editor_canvas.obtener_contenido_de_documento(cap.id)
            if html_doc is not None and html_doc != cap.contenido:
                cap.contenido = html_doc
                cap._sucio = True

    def _escribir_estado_en_bd(self, ruta_bd: str | Path) -> None:
        self._sincronizar_contenido_editor()
        capitulos_raw = self.sidebar_izq.obtener_todos_los_capitulos()
        secs_cat = getattr(self, "_catalogos_proyecto", {}).get("seccion", [])
        capitulos = []
        for idx, c in enumerate(capitulos_raw):
            cp = dict(c)
            etiq = etiqueta_capitulo_en_lista(capitulos_raw, idx, secs_cat)
            sec_info = buscar_seccion_en_catalogo(secs_cat, cp.get("tipo", "capitulo"))
            cp["num"] = etiq
            cp["encabezado_export"] = formatear_encabezado_capitulo(etiq, cp.get("titulo", ""), sec_info=sec_info)
            capitulos.append(cp)
        cap_actual = self.sidebar_izq.obtener_capitulo_actual()
        ultimo_id = cap_actual.get("id") if cap_actual else None
        cfg_p = self.editor_canvas.config_pagina
        total_palabras = self.sidebar_izq.obtener_total_palabras()
        recursos_lista = [
            {"id": rid, "nombre": nom, "mime": mime, "datos": datos}
            for rid, (nom, mime, datos) in self.editor_canvas.recursos_cache().items()
        ]

        self.servicio_proyecto.guardar(
            ruta_bd=ruta_bd,
            capitulos=capitulos,
            personajes=self.vista_personajes.grafo.obtener_todos_los_personajes(),
            relaciones=self.vista_personajes.grafo.obtener_todas_las_relaciones(),
            recursos=recursos_lista,
            ultimo_capitulo_id=ultimo_id,
            configs_extra={
                "fuente": self._fuente_defecto,
                "tamano_fuente": str(self._tamano_defecto),
                "interlineado": str(self._interlineado_defecto),
                "pagina_tamano": cfg_p["tamano"],
                "pagina_ancho_mm": str(cfg_p["ancho_mm"]),
                "pagina_alto_mm": str(cfg_p["alto_mm"]),
                "pagina_orientacion": cfg_p["orientacion"],
                "pagina_margen_preset": cfg_p["margen_preset"],
                "pagina_margen_sup_mm": str(cfg_p["margen_sup_mm"]),
                "pagina_margen_inf_mm": str(cfg_p["margen_inf_mm"]),
                "pagina_margen_izq_mm": str(cfg_p["margen_izq_mm"]),
                "pagina_margen_der_mm": str(cfg_p["margen_der_mm"]),
                "estructura_libro": getattr(self, "_estructura_libro", "continua"),
                "cronologia_capitulos_json": json.dumps(self._cronologia_capitulos or {}, ensure_ascii=False),
                "arcos_narrativos_json": json.dumps(self._arcos_narrativos or {}, ensure_ascii=False),
                **({"carpeta_respaldos": self.carpeta_respaldos} if self.carpeta_respaldos else {}),
            },
            diario_hoy=(date.today().isoformat(), total_palabras, franja_horaria_actual()),
            vaciar_papelera=self.sidebar_izq.vaciar_papelera_pendiente(),
            papelera=self.sidebar_izq.papelera(),
        )
        self.sidebar_izq.limpiar_vaciar_papelera_pendiente()
        if hasattr(self, "_catalogos_proyecto"):
            guardar_catalogos_bd(ruta_bd, self._catalogos_proyecto)
        try:
            self._registros_diario = cargar_diario_bd(ruta_bd)
        except (sqlite3.Error, OSError):
            logger.warning("No se pudo recargar la tabla diario en %s", ruta_bd)

    def _registrar_en_historial(self) -> None:
        if not self.ruta_proyecto or not Path(self.ruta_proyecto).exists():
            return
        titulo = self.servicio_proyecto.proyecto.titulo if self.servicio_proyecto.proyecto else Path(self.ruta_proyecto).stem
        genero = self.servicio_proyecto.proyecto.genero if self.servicio_proyecto.proyecto else "Novela"
        registrar_proyecto(
            titulo=titulo,
            ruta=self.ruta_proyecto,
            genero=genero,
            palabras=self.sidebar_izq.obtener_total_palabras(),
            meta=self.meta_proyecto,
        )

    def _guardar_en_bd(self, interactivo: bool = False) -> bool:
        if not self.ruta_proyecto or not Path(self.ruta_proyecto).exists():
            return False
        try:
            self._escribir_estado_en_bd(self.ruta_proyecto)
            self._actualizar_estadisticas()

            self._cambios_pendientes = False
            hora_actual = datetime.now().strftime("%H:%M:%S")
            self.barra_estado.actualizar_estado_guardado(True, hora=hora_actual)
            self._recalcular_menciones_async()
            return True
        except Exception as e:
            logger.exception("Error al guardar proyecto en %s", self.ruta_proyecto)
            self.barra_estado.actualizar_estado_guardado(False, error=str(e))
            if interactivo:
                QMessageBox.critical(self, "Error al guardar", f"No se pudieron guardar los cambios:\n{e}")
            return False

    def _on_modo_cambiado(self, modo: str):
        if modo == "personajes":
            ya_en_personajes = self.stack_vistas.currentWidget() is self.vista_personajes
            self.stack_vistas.setCurrentWidget(self.vista_personajes)
            self.top_bar.mostrar_herramientas(False)
            self.barra_estado.hide()
            if not ya_en_personajes or getattr(self.vista_personajes, "_render_pendiente", False):
                mostrar_ocupado(self.vista_personajes, "Preparando el mapa…")
                QTimer.singleShot(0, self._preparar_vista_personajes)
        else:
            ocultar_ocupado(self.vista_personajes)
            self.stack_vistas.setCurrentWidget(self.cuerpo)
            self.barra_estado.show()
            if not self.es_modo_zen:
                self.top_bar.mostrar_herramientas(True)

    def _preparar_vista_personajes(self):
        if self.stack_vistas.currentWidget() is not self.vista_personajes:
            ocultar_ocupado(self.vista_personajes)
            return
        try:
            self.vista_personajes.actualizar_capitulos_info(self.sidebar_izq.obtener_todos_los_capitulos())
            self.vista_personajes.refrescar_grafo()
        finally:
            if not self._menciones_en_curso:
                ocultar_ocupado(self.vista_personajes)

    def _on_paginacion_cambiada(self, pag_actual: int, total_paginas: int):
        self.barra_estado.actualizar_paginacion(
            pag_actual,
            total_paginas,
            formato=self.editor_canvas.pagina_tamano,
            pag_cursor=pag_actual,
        )

    def _on_catalogos_modificados_desde_grafo(self, catalogos: dict):
        self._catalogos_proyecto = normalizar_catalogos(catalogos)
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            guardar_catalogos_bd(self.ruta_proyecto, self._catalogos_proyecto)

    def _contar_uso_catalogo(self, tipo: str, clave_o_nombre: str) -> int:
        obj = str(clave_o_nombre or "").strip().lower()
        if not obj:
            return 0
        if tipo == "rol":
            return sum(
                1 for p in self.vista_personajes.grafo.obtener_todos_los_personajes()
                if str(p.get("rol", "")).strip().lower() == obj
            )
        if tipo == "vinculo":
            return sum(
                1 for r in self.vista_personajes.grafo.obtener_todas_las_relaciones()
                if str(r.get("tipo", "")).strip().lower() == obj
            )
        if tipo == "seccion":
            return sum(
                1 for c in self.sidebar_izq.obtener_todos_los_capitulos()
                if str(c.get("tipo", "capitulo")).strip().lower() == obj
            )
        return 0

    def _aplicar_cambios_catalogos(self, catalogos_nuevos: dict | None, renombres: list, reemplazos: list):
        if catalogos_nuevos is not None:
            self._catalogos_proyecto = normalizar_catalogos(catalogos_nuevos)
        g = self.vista_personajes.grafo
        for tipo, viejo, nuevo in renombres:
            if tipo == "rol":
                v_nom = str(viejo.get("nombre", "")).strip()
                n_nom = str(nuevo.get("nombre", "")).strip()
                n_col = str(nuevo.get("color", "gold"))
                for p in g.obtener_todos_los_personajes():
                    if str(p.get("rol", "")).strip() == v_nom:
                        g.actualizar_personaje(p["id"], rol=n_nom, color=n_col)
            elif tipo == "vinculo":
                v_nom = str(viejo.get("nombre", "")).strip()
                n_nom = str(nuevo.get("nombre", "")).strip()
                if v_nom != n_nom:
                    for r in g.obtener_todas_las_relaciones():
                        if str(r.get("tipo", "")).strip() == v_nom:
                            r_cop = dict(r)
                            r_cop["tipo"] = n_nom
                            g.agregar_relacion(**r_cop)

        for tipo, viejo_cl, dest_cl in reemplazos:
            if tipo == "rol":
                for p in g.obtener_todos_los_personajes():
                    if str(p.get("rol", "")).strip() == viejo_cl:
                        g.actualizar_personaje(p["id"], rol=dest_cl)
            elif tipo == "vinculo":
                for r in g.obtener_todas_las_relaciones():
                    if str(r.get("tipo", "")).strip() == viejo_cl:
                        r_cop = dict(r)
                        r_cop["tipo"] = dest_cl
                        g.agregar_relacion(**r_cop)
            elif tipo == "seccion":
                for idx, cap_m in enumerate(self.sidebar_izq.capitulos_modelo()):
                    if str(getattr(cap_m, "tipo", "capitulo")).strip() == viejo_cl:
                        cap_m.tipo = dest_cl
                        self.sidebar_izq.modelo.notificar_cambio(idx)

        self.sidebar_izq.establecer_catalogos_seccion(self._catalogos_proyecto.get("seccion"))
        self.sidebar_der.establecer_catalogos_seccion(self._catalogos_proyecto.get("seccion"))
        self.vista_personajes.establecer_catalogos(self._catalogos_proyecto)
        self._on_capitulos_actualizados(self.sidebar_izq.obtener_todos_los_capitulos())

    def _abrir_propiedades_proyecto(self):
        proy = self.servicio_proyecto.proyecto
        datos_act = {
            "titulo": proy.titulo if proy else (Path(self.ruta_proyecto).stem if self.ruta_proyecto else "Sin título"),
            "autor": self.autor_proyecto,
            "genero": proy.genero if proy else "Novela",
            "meta": self.meta_proyecto,
            "fuente": self._fuente_defecto,
            "tamano_fuente": self._tamano_defecto,
            "interlineado": self._interlineado_defecto,
            "estructura_libro": getattr(self, "_estructura_libro", "continua"),
            "catalogos": getattr(self, "_catalogos_proyecto", catalogos_por_defecto_fabrica()),
        }
        dlg = ProjectPropertiesDialog(datos_act, conteo_uso_fn=self._contar_uso_catalogo, parent=self)
        if dlg.exec():
            nuevos = dlg.obtener_datos()
            self._aplicar_cambios_catalogos(
                nuevos.get("catalogos"),
                nuevos.get("renombres_catalogo", []),
                nuevos.get("reemplazos_catalogo", []),
            )
            fuente_anterior = self._fuente_defecto
            self.autor_proyecto = nuevos["autor"]
            self.meta_proyecto = nuevos["meta"]
            self._fuente_defecto = nuevos["fuente"]
            self._tamano_defecto = nuevos["tamano_fuente"]
            self._interlineado_defecto = nuevos["interlineado"]
            self._estructura_libro = nuevos.get("estructura_libro", "continua")
            if self._fuente_defecto != fuente_anterior:
                self._limpiar_fuentes_fijas_libro(self._fuente_defecto, preguntar=True)
            if proy is not None:
                proy.titulo = nuevos["titulo"]
                proy.autor = nuevos["autor"]
                proy.genero = nuevos["genero"]
                proy.meta_palabras = nuevos["meta"]
                proy.estructura_libro = self._estructura_libro
            self.vista_personajes.establecer_estructura_libro(self._estructura_libro)
            self._recalcular_menciones_async()
            self.setWindowTitle(f"Tinta Studio — {nuevos['titulo']}")
            self.sidebar_der.establecer_genero(nuevos["genero"])
            self._aplicar_tipografia_proyecto(self._fuente_defecto, self._tamano_defecto, self._interlineado_defecto)
            self._actualizar_estadisticas()
            if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
                actualizar_metadatos_proyecto_bd(
                    self.ruta_proyecto,
                    nuevos["titulo"],
                    nuevos["autor"],
                    nuevos["genero"],
                    nuevos["meta"],
                )
                self._guardar_en_bd(interactivo=True)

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
        dlg.proyecto_restaurado_solicitado.connect(self._cargar_otro_proyecto)
        dlg.exec()
        nueva_carpeta = dlg.obtener_carpeta_destino()
        if nueva_carpeta != self.carpeta_respaldos:
            self.carpeta_respaldos = nueva_carpeta
            self._guardar_en_bd()

    def _abrir_exportar(self):
        self._sincronizar_contenido_editor()
        capitulos_raw = self.sidebar_izq.obtener_todos_los_capitulos()
        secs_cat = getattr(self, "_catalogos_proyecto", {}).get("seccion", [])
        capitulos = []
        for idx, c in enumerate(capitulos_raw):
            cp = dict(c)
            etiq = etiqueta_capitulo_en_lista(capitulos_raw, idx, secs_cat)
            sec_info = buscar_seccion_en_catalogo(secs_cat, cp.get("tipo", "capitulo"))
            cp["num"] = etiq
            cp["encabezado_export"] = formatear_encabezado_capitulo(etiq, cp.get("titulo", ""), sec_info=sec_info)
            capitulos.append(cp)
        titulo_obra = "Manuscrito"
        if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
            info = obtener_info_archivo_tinta(Path(self.ruta_proyecto))
            titulo_obra = info.get("titulo", Path(self.ruta_proyecto).stem)

        autor_obra = getattr(self, "autor_proyecto", "")
        if autor_obra == "Anónimo":
            autor_obra = ""

        dlg = ExportDialog(
            titulo_obra=titulo_obra,
            capitulos=capitulos,
            autor_defecto=autor_obra,
            interlineado_proyecto=self._interlineado_defecto,
            idioma="es",
            recursos=self._recursos_proyecto,
            config_pagina=self.editor_canvas.config_pagina,
            tema=self.tema,
            fuente_libro=self._fuente_defecto,
            parent=self
        )
        dlg.exec()

    def _restaurar_desde_respaldo(self):
        ruta_zip, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar respaldo", self.carpeta_respaldos or "", "Respaldos (*.zip)"
        )
        if not ruta_zip:
            return
        ruta_dest, _ = QFileDialog.getSaveFileName(
            self, "Guardar proyecto restaurado como…", f"{Path(ruta_zip).stem}_restaurado.tinta", "Proyectos Tinta (*.tinta)"
        )
        if not ruta_dest:
            return
        try:
            restaurado = restaurar_respaldo(ruta_zip, ruta_dest)
            QMessageBox.information(
                self,
                "Respaldo restaurado",
                f"El proyecto se restauró correctamente en:\n{restaurado}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al restaurar", f"No se pudo restaurar el respaldo:\n{exc}")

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
                self.editor_canvas.pagina_actual(),
                self.editor_canvas.total_paginas(),
            )
            self._marcar_sin_guardar()

    def _on_formato_editor_cambiado(self, datos: dict):
        self.top_bar.sincronizar_formato(datos)
        fuente = datos.get("fuente")
        tamano = datos.get("tamano")
        self.barra_estado.actualizar_tipografia(fuente=fuente, tamano=tamano)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._actualizar_paneles_responsivos()

    def _posicionar_panel_flotante(self, panel: QWidget, es_derecho: bool):
        if not hasattr(self, "cuerpo"):
            return
        w_c = self.cuerpo.width()
        h_c = self.cuerpo.height()
        w_p = max(210, min(280, panel.width() or 240))
        x = max(0, w_c - w_p) if es_derecho else 0
        panel.setGeometry(x, 0, w_p, h_c)
        panel.raise_()

    def _actualizar_paneles_responsivos(self):
        if self.es_modo_zen or not hasattr(self, "splitter_cuerpo"):
            return
        w = self.width()

        # Inspector derecho (< 1200 px)
        if w < 1200:
            if self._der_flotante and self.sidebar_der.isVisible():
                self._posicionar_panel_flotante(self.sidebar_der, True)
            elif not self._der_flotante and self.sidebar_der.isVisible():
                self._der_auto_oculto = True
                self.sidebar_der.hide()
                self.top_bar.act_panel_der.setChecked(False)
        else:
            if self._der_flotante:
                self._der_flotante = False
                self.splitter_cuerpo.insertWidget(2, self.sidebar_der)
                self.sidebar_der.show()
                self.top_bar.act_panel_der.setChecked(True)
            elif self._der_auto_oculto:
                self._der_auto_oculto = False
                self.sidebar_der.show()
                self.top_bar.act_panel_der.setChecked(True)

        # Lista de capítulos (< 1000 px)
        if w < 1000:
            if self._izq_flotante and self.sidebar_izq.isVisible():
                self._posicionar_panel_flotante(self.sidebar_izq, False)
            elif not self._izq_flotante and self.sidebar_izq.isVisible():
                self._izq_auto_oculto = True
                self.sidebar_izq.hide()
                self.top_bar.act_panel_izq.setChecked(False)
        else:
            if self._izq_flotante:
                self._izq_flotante = False
                self.splitter_cuerpo.insertWidget(0, self.sidebar_izq)
                self.sidebar_izq.show()
                self.top_bar.act_panel_izq.setChecked(True)
            elif self._izq_auto_oculto:
                self._izq_auto_oculto = False
                self.sidebar_izq.show()
                self.top_bar.act_panel_izq.setChecked(True)

    def _ir_a_capitulo_atajo(self):
        if not self.sidebar_izq.isVisible():
            self.sidebar_izq.show()
        self.sidebar_izq.enfocar_buscador_capitulos()

    def _toggle_sidebar_izq(self):
        if self.width() < 1000:
            if self._izq_flotante and self.sidebar_izq.isVisible():
                self.sidebar_izq.hide()
                self._izq_flotante = False
                self.splitter_cuerpo.insertWidget(0, self.sidebar_izq)
                self.top_bar.act_panel_izq.setChecked(False)
            else:
                self._izq_flotante = True
                self._izq_auto_oculto = False
                self.sidebar_izq.setParent(self.cuerpo)
                self._posicionar_panel_flotante(self.sidebar_izq, False)
                self.sidebar_izq.show()
                self.sidebar_izq.raise_()
                self.top_bar.act_panel_izq.setChecked(True)
            return
        if self._izq_flotante:
            self._izq_flotante = False
            self.splitter_cuerpo.insertWidget(0, self.sidebar_izq)
        self._izq_auto_oculto = False
        visible = not self.sidebar_izq.isVisible()
        self.sidebar_izq.setVisible(visible)
        self.top_bar.act_panel_izq.setChecked(visible)

    def _toggle_sidebar_der(self):
        if self.width() < 1200:
            if self._der_flotante and self.sidebar_der.isVisible():
                self.sidebar_der.hide()
                self._der_flotante = False
                self.splitter_cuerpo.insertWidget(2, self.sidebar_der)
                self.top_bar.act_panel_der.setChecked(False)
            else:
                self._der_flotante = True
                self._der_auto_oculto = False
                self.sidebar_der.setParent(self.cuerpo)
                self._posicionar_panel_flotante(self.sidebar_der, True)
                self.sidebar_der.show()
                self.sidebar_der.raise_()
                self.top_bar.act_panel_der.setChecked(True)
            return
        if self._der_flotante:
            self._der_flotante = False
            self.splitter_cuerpo.insertWidget(2, self.sidebar_der)
        self._der_auto_oculto = False
        visible = not self.sidebar_der.isVisible()
        self.sidebar_der.setVisible(visible)
        self.top_bar.act_panel_der.setChecked(visible)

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
        self.top_bar.act_zen.setChecked(self.es_modo_zen)
        self.top_bar.act_panel_izq.setChecked(self.sidebar_izq.isVisible())
        self.top_bar.act_panel_der.setChecked(self.sidebar_der.isVisible())
        self.vista_personajes.set_modo_zen(self.es_modo_zen)

    def _contar_palabras_contenido(self, contenido: str) -> int:
        if not contenido:
            return 0
        if Qt.mightBeRichText(contenido):
            doc = QTextDocument()
            doc.setHtml(contenido)
            texto = doc.toPlainText()
        else:
            texto = contenido
        return contar_palabras(texto)

    def _on_texto_editado(self):
        if self._bloqueo_edicion_capitulo:
            return
        self.sidebar_izq.marcar_capitulo_actual_sucio()
        self._marcar_sin_guardar()

    def _on_conteo_palabras(self, cap_id: str, palabras: int):
        if self._bloqueo_edicion_capitulo:
            return
        self.sidebar_izq.actualizar_palabras_capitulo(cap_id, palabras)
        self._actualizar_estadisticas()
        self._timer_analisis.start()
        self._on_paginacion_cambiada(
            self.editor_canvas.pagina_actual(),
            self.editor_canvas.total_paginas(),
        )

    def closeEvent(self, event):
        self._timer_autoguardado.stop()
        self._timer_cambio_cap.stop()
        if hasattr(self, "editor_canvas") and hasattr(self.editor_canvas, "_timer_conteo"):
            self.editor_canvas._timer_conteo.stop()
        self._detener_tareas_segundo_plano()
        if not self.carga_exitosa:
            super().closeEvent(event)
            return

        if self._cambios_pendientes:
            if self.ruta_proyecto and Path(self.ruta_proyecto).exists():
                if self._guardar_en_bd(interactivo=False):
                    self._registrar_en_historial()
                    self._ejecutar_respaldo_automatico(es_cierre=True)
                    self._detener_tareas_segundo_plano()
                    consolidar_y_cerrar_wal(self.ruta_proyecto)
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

        self._registrar_en_historial()
        self._ejecutar_respaldo_automatico(es_cierre=True)
        self._detener_tareas_segundo_plano()
        if self.ruta_proyecto:
            consolidar_y_cerrar_wal(self.ruta_proyecto)
        super().closeEvent(event)

    def _ejecutar_respaldo_automatico(self, es_cierre: bool) -> None:
        if not self.ruta_proyecto or not Path(self.ruta_proyecto).exists():
            return
        settings = obtener_settings()
        modo = str(settings.value("seguridad/respaldo_auto", "nunca"))
        copias = int(settings.value("seguridad/copias_conservar", 10))
        try:
            ejecutar_respaldo_automatico_si_corresponde(
                self.ruta_proyecto,
                self.carpeta_respaldos or None,
                modo=modo,
                copias_conservar=copias,
                es_cierre=es_cierre,
            )
        except OSError:
            logger.warning("No se pudo ejecutar respaldo automático para %s", self.ruta_proyecto)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F11:
            self._toggle_zen()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and self.es_modo_zen:
            if (
                self.vista_personajes.isVisible()
                and self.vista_personajes.cerrar_ficha_flotante_zen()
            ):
                event.accept()
                return
            self._toggle_zen()
            event.accept()
            return
        super().keyPressEvent(event)
