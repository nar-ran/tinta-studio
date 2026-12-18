from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional
from PySide6.QtCore import QObject, QEvent, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QPushButton, QToolButton, QComboBox

from src.database.repository import (
    cargar_grafo_bd,
    cargar_metadatos_proyecto_bd,
    cargar_papelera_bd,
    cargar_proyecto_bd,
    cargar_recursos_bd,
    guardar_todo_atomico_bd,
)


@dataclass
class ConfiguracionPagina:
    tamano: str = "A4"
    ancho_mm: int = 210
    alto_mm: int = 297
    orientacion: str = "vertical"
    margen_preset: str = "Normal"
    margen_sup_mm: int = 16
    margen_inf_mm: int = 16
    margen_izq_mm: int = 16
    margen_der_mm: int = 16

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass
class Capitulo:
    id: str
    titulo: str
    tipo: str = "capitulo"
    contenido: str = ""
    notas: str = ""
    palabras: int = 0
    orden: int = 0
    estado: str = "borrador"
    _sucio: bool = False

    @classmethod
    def desde_dict(cls, data: dict) -> "Capitulo":
        return cls(
            id=data["id"],
            titulo=data.get("titulo", "Sin título"),
            tipo=data.get("tipo", "capitulo") or "capitulo",
            contenido=data.get("contenido", "") or "",
            notas=data.get("notas", "") or "",
            palabras=int(data.get("palabras", 0) or 0),
            orden=int(data.get("orden", 0) or 0),
            estado=data.get("estado", "borrador") or "borrador",
            _sucio=bool(data.get("_sucio", False)),
        )

    def a_dict(self) -> dict:
        return {
            "id": self.id,
            "titulo": self.titulo,
            "tipo": self.tipo,
            "contenido": self.contenido,
            "notas": self.notas,
            "palabras": self.palabras,
            "orden": self.orden,
            "estado": self.estado,
            "_sucio": self._sucio,
        }


@dataclass
class Personaje:
    id: str
    nombre: str
    rol: str = "Aliado"
    color: str = "green"
    arquetipo: str = ""
    motivacion: str = ""
    miedo: str = ""
    primera_aparicion: object = 1
    estado_vital: str = "Vivo"
    estados_por_capitulo: Dict[str, str] = field(default_factory=dict)
    notas: str = ""
    x: Optional[float] = None
    y: Optional[float] = None


@dataclass
class Relacion:
    id: str
    origen: str
    destino: str
    tipo: str = "Alianza"
    capitulo: int = 1
    capitulo_id: str = ""
    fuerza: int = 2
    notas: str = ""


@dataclass
class Proyecto:
    id: str = ""
    titulo: str = "Tinta Studio"
    autor: str = "Anónimo"
    genero: str = "Novela"
    meta_palabras: int = 60000
    fuente: str = "Georgia"
    tamano_fuente: int = 13
    interlineado: float = 1.5
    ultimo_capitulo_abierto: Optional[str] = None
    carpeta_respaldos: Optional[str] = None
    pagina: ConfiguracionPagina = field(default_factory=ConfiguracionPagina)
    capitulos: List[Capitulo] = field(default_factory=list)
    papelera: List[Capitulo] = field(default_factory=list)
    personajes: List[dict] = field(default_factory=list)
    relaciones: List[dict] = field(default_factory=list)
    recursos: List[dict] = field(default_factory=list)


class ProyectoService(QObject):
    """Servicio centralizado de carga y guardado del modelo de proyecto."""

    proyecto_cargado = Signal(object)
    capitulos_cambiados = Signal(list)
    proyecto_guardado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proyecto: Optional[Proyecto] = None

    def cargar(self, ruta_bd: str | Path) -> Proyecto:
        meta = cargar_metadatos_proyecto_bd(ruta_bd)
        docs, configs = cargar_proyecto_bd(ruta_bd)
        eliminados = cargar_papelera_bd(ruta_bd)
        pjs, rels = cargar_grafo_bd(ruta_bd)
        recursos = cargar_recursos_bd(ruta_bd)

        pagina = ConfiguracionPagina(
            tamano=configs.get("pagina_tamano", "A4"),
            ancho_mm=int(configs.get("pagina_ancho_mm", 210)),
            alto_mm=int(configs.get("pagina_alto_mm", 297)),
            orientacion=configs.get("pagina_orientacion", "vertical"),
            margen_preset=configs.get("pagina_margen_preset", "Normal"),
            margen_sup_mm=int(configs.get("pagina_margen_sup_mm", 16)),
            margen_inf_mm=int(configs.get("pagina_margen_inf_mm", 16)),
            margen_izq_mm=int(configs.get("pagina_margen_izq_mm", 16)),
            margen_der_mm=int(configs.get("pagina_margen_der_mm", 16)),
        )
        proyecto = Proyecto(
            id=str(meta.get("id", "")),
            titulo=str(meta.get("titulo", "Tinta Studio")),
            autor=str(meta.get("autor", "Anónimo")),
            genero=str(meta.get("genero", "Novela")),
            meta_palabras=int(meta.get("meta_palabras", 60000)),
            fuente=configs.get("fuente", "Georgia") or "Georgia",
            tamano_fuente=int(configs.get("tamano_fuente", 13)),
            interlineado=float(configs.get("interlineado", 1.5)),
            ultimo_capitulo_abierto=configs.get("ultimo_capitulo_abierto"),
            carpeta_respaldos=configs.get("carpeta_respaldos") or None,
            pagina=pagina,
            capitulos=[Capitulo.desde_dict(d) for d in docs],
            papelera=[Capitulo.desde_dict(d) for d in eliminados],
            personajes=pjs,
            relaciones=rels,
            recursos=recursos,
        )
        self.proyecto = proyecto
        self.proyecto_cargado.emit(proyecto)
        return proyecto

    def guardar(
        self,
        ruta_bd: str | Path,
        capitulos: List[Capitulo | dict],
        personajes: List[dict],
        relaciones: List[dict],
        recursos: Optional[List[dict]] = None,
        ultimo_capitulo_id: Optional[str] = None,
        configs_extra: Optional[Dict[str, str]] = None,
        diario_hoy: Optional[tuple[str, int, str]] = None,
        vaciar_papelera: bool = False,
        papelera: Optional[List[Capitulo | dict]] = None,
    ) -> None:
        caps_dict = [c.a_dict() if isinstance(c, Capitulo) else c for c in capitulos]
        pap_dict = [c.a_dict() if isinstance(c, Capitulo) else c for c in (papelera or [])]
        guardar_todo_atomico_bd(
            ruta_bd=ruta_bd,
            capitulos=caps_dict,
            personajes=personajes,
            relaciones=relaciones,
            recursos=recursos,
            ultimo_capitulo_id=ultimo_capitulo_id,
            configs_extra=configs_extra,
            diario_hoy=diario_hoy,
            vaciar_papelera=vaciar_papelera,
            papelera=pap_dict,
        )
        self.proyecto_guardado.emit()


class CursorManoFilter(QObject):
    """Aplica cursor de mano y hover a botones y combos creados en cualquier momento."""

    _TIPOS = (QPushButton, QToolButton, QComboBox)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Show and isinstance(obj, self._TIPOS):
            obj.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            obj.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        return super().eventFilter(obj, event)
