from typing import Dict, List, Optional, Tuple
import networkx as nx


ROLES_COLOR = {
    "Protagonista": "gold",
    "Aliado": "green",
    "Antagonista": "red",
    "Secundario": "blue",
}

TIPOS_RELACION = [
    "Alianza",
    "Familia",
    "Enemistad",
    "Amor",
    "Mentoría",
    "Traición",
    "Rivalidad",
]


class NarrativeGraph:
    """Gestiona personajes y relaciones narrativas en memoria usando NetworkX."""

    def __init__(self):
        self.grafo = nx.DiGraph()

    def limpiar(self):
        self.grafo.clear()

    def agregar_personaje(
        self,
        id: str,
        nombre: str,
        rol: str = "Aliado",
        color: str = "green",
        arquetipo: str = "",
        motivacion: str = "",
        miedo: str = "",
        primera_aparicion: int = 1,
        estado_vital: str = "Vivo",
        estados_por_capitulo: Optional[Dict[int, str]] = None,
        notas: str = "",
        x: Optional[float] = None,
        y: Optional[float] = None,
    ):
        estados = {}
        if isinstance(estados_por_capitulo, dict):
            for k, v in estados_por_capitulo.items():
                estados[int(k)] = v
        if not estados:
            estados[int(primera_aparicion)] = estado_vital or "Vivo"

        self.grafo.add_node(
            id,
            id=id,
            nombre=nombre,
            rol=rol,
            color=color or ROLES_COLOR.get(rol, "green"),
            arquetipo=arquetipo,
            motivacion=motivacion,
            miedo=miedo,
            primera_aparicion=int(primera_aparicion),
            estado_vital=estado_vital,
            estados_por_capitulo=estados,
            notas=notas,
            x=x,
            y=y,
        )

    def establecer_estado_en_capitulo(self, id_personaje: str, capitulo: int, estado: str):
        if id_personaje not in self.grafo:
            return
        nodo = self.grafo.nodes[id_personaje]
        estados = dict(nodo.get("estados_por_capitulo") or {})
        estados[int(capitulo)] = estado
        nodo["estados_por_capitulo"] = estados
        nodo["estado_vital"] = estado

    def obtener_estado_en_capitulo(self, id_personaje: str, capitulo: int) -> Tuple[str, Optional[int]]:
        """Devuelve (estado_vital, capitulo_del_cambio) vigente en el capítulo dado."""
        if id_personaje not in self.grafo:
            return "Vivo", None
        nodo = self.grafo.nodes[id_personaje]
        estados = nodo.get("estados_por_capitulo") or {}
        if not estados:
            return nodo.get("estado_vital", "Vivo"), None

        claves_validas = sorted(int(k) for k in estados.keys() if int(k) <= capitulo)
        if claves_validas:
            cap_cambio = claves_validas[-1]
            return estados[cap_cambio], cap_cambio

        primera_clave = min(int(k) for k in estados.keys())
        return estados[primera_clave], primera_clave

    def actualizar_personaje(self, id_personaje: str, **campos):
        if id_personaje not in self.grafo:
            return
        for clave, valor in campos.items():
            self.grafo.nodes[id_personaje][clave] = valor

    def eliminar_personaje(self, id_personaje: str):
        if id_personaje in self.grafo:
            self.grafo.remove_node(id_personaje)

    def agregar_relacion(
        self,
        origen: str,
        destino: str,
        tipo: str = "Alianza",
        capitulo: int = 1,
        fuerza: int = 2,
        notas: str = "",
    ):
        if origen not in self.grafo or destino not in self.grafo or origen == destino:
            return
        self.grafo.add_edge(
            origen,
            destino,
            origen=origen,
            destino=destino,
            tipo=tipo,
            capitulo=int(capitulo),
            fuerza=max(1, min(5, int(fuerza))),
            notas=notas,
        )

    def eliminar_relacion(self, origen: str, destino: str):
        if self.grafo.has_edge(origen, destino):
            self.grafo.remove_edge(origen, destino)

    def obtener_personaje(self, id_personaje: str) -> Optional[dict]:
        if id_personaje not in self.grafo:
            return None
        return dict(self.grafo.nodes[id_personaje])

    def obtener_todos_los_personajes(self) -> List[dict]:
        return [dict(datos) for _, datos in self.grafo.nodes(data=True)]

    def obtener_todas_las_relaciones(self) -> List[dict]:
        return [dict(datos) for _, _, datos in self.grafo.edges(data=True)]

    def filtrar_por_capitulo(self, capitulo_max: int) -> Tuple[List[dict], List[dict], List[dict]]:
        """Devuelve (nodos_activos, aristas_activas, aristas_futuras) hasta capitulo_max."""
        nodos_activos = [
            dict(datos)
            for _, datos in self.grafo.nodes(data=True)
            if int(datos.get("primera_aparicion", 1)) <= capitulo_max
        ]
        ids_activos = {n["id"] for n in nodos_activos}

        aristas_activas = []
        aristas_futuras = []
        for u, v, datos in self.grafo.edges(data=True):
            if u not in ids_activos or v not in ids_activos:
                continue
            if int(datos.get("capitulo", 1)) <= capitulo_max:
                aristas_activas.append(dict(datos))
            else:
                aristas_futuras.append(dict(datos))

        return nodos_activos, aristas_activas, aristas_futuras

    def obtener_conexiones_personaje(self, id_personaje: str, capitulo_max: int) -> List[dict]:
        if id_personaje not in self.grafo:
            return []
        conexiones = []
        for u, v, datos in self.grafo.edges(data=True):
            if int(datos.get("capitulo", 1)) > capitulo_max:
                continue
            if u == id_personaje:
                otro = self.grafo.nodes[v]
                conexiones.append({
                    "otro_id": v,
                    "otro_nombre": otro.get("nombre", v),
                    "otro_color": otro.get("color", "green"),
                    "tipo": datos.get("tipo", "Alianza"),
                    "capitulo": datos.get("capitulo", 1),
                    "direccion": "saliente",
                })
            elif v == id_personaje:
                otro = self.grafo.nodes[u]
                conexiones.append({
                    "otro_id": u,
                    "otro_nombre": otro.get("nombre", u),
                    "otro_color": otro.get("color", "green"),
                    "tipo": datos.get("tipo", "Alianza"),
                    "capitulo": datos.get("capitulo", 1),
                    "direccion": "entrante",
                })
        return conexiones

    def calcular_layout(self, ancho: float = 760.0, alto: float = 480.0):
        nodos_sin_pos = [
            nid for nid, d in self.grafo.nodes(data=True)
            if d.get("x") is None or d.get("y") is None
        ]
        if not nodos_sin_pos or self.grafo.number_of_nodes() == 0:
            return

        pos = nx.spring_layout(self.grafo.to_undirected(), seed=42, k=1.4)
        margen_x = 120.0
        margen_y = 90.0
        for nid in nodos_sin_pos:
            px, py = pos[nid]
            cx = margen_x + ((px + 1.0) / 2.0) * max(100.0, ancho - 2 * margen_x)
            cy = margen_y + ((py + 1.0) / 2.0) * max(100.0, alto - 2 * margen_y)
            self.grafo.nodes[nid]["x"] = round(cx, 1)
            self.grafo.nodes[nid]["y"] = round(cy, 1)

    def calcular_centralidad(self) -> Dict[str, int]:
        return dict(self.grafo.degree())

    def cargar_ejemplo_por_defecto(self):
        self.limpiar()
        self.agregar_personaje(
            id="neil",
            nombre="Neil Arden",
            rol="Protagonista",
            color="gold",
            arquetipo="Antihéroe",
            motivacion="Vengar a su familia, muerta en el incendio de la casa Arden.",
            miedo="Convertirse en aquello que persigue.",
            primera_aparicion=1,
            estado_vital="Vivo",
            notas="Zurdo. Nunca duerme dos noches en el mismo lugar.",
            x=400.0,
            y=250.0,
        )
        self.agregar_personaje(
            id="principe",
            nombre="Príncipe Aldric",
            rol="Aliado",
            color="green",
            arquetipo="El Heredero",
            motivacion="Recuperar el trono legítimo sin incendiar la ciudadela.",
            miedo="Repetir la tiranía de su linaje.",
            primera_aparicion=1,
            estado_vital="Vivo",
            notas="Confía en Neil desde la infancia.",
            x=200.0,
            y=120.0,
        )
        self.agregar_personaje(
            id="vane",
            nombre="Conde Vane",
            rol="Antagonista",
            color="red",
            arquetipo="El Usurpador",
            motivacion="Consolidar el control del puerto y silenciar la corte marcial.",
            miedo="Que las cartas del consejo salgan a la luz.",
            primera_aparicion=1,
            estado_vital="Vivo",
            notas="Ordenó el incendio de la casa Arden.",
            x=600.0,
            y=120.0,
        )
        self.agregar_personaje(
            id="mara",
            nombre="Mara Quill",
            rol="Aliado",
            color="green",
            arquetipo="La Mentora",
            motivacion="Proteger a los supervivientes del muelle viejo.",
            miedo="Perder a otro aprendiz bajo la niebla.",
            primera_aparicion=1,
            estado_vital="Vivo",
            notas="Antigua maestra de esgrima de Neil.",
            x=200.0,
            y=380.0,
        )
        self.agregar_personaje(
            id="rhos",
            nombre="Rhos",
            rol="Antagonista",
            color="red",
            arquetipo="El Inquisidor",
            motivacion="Cazar a los desertores del consejo.",
            miedo="Fallar ante el Conde Vane.",
            primera_aparicion=2,
            estado_vital="Vivo",
            notas="Sigue el rastro de Neil por el puerto.",
            x=600.0,
            y=380.0,
        )
        self.agregar_personaje(
            id="elena",
            nombre="Elena Arden",
            rol="Secundario",
            color="gold",
            arquetipo="La Superviviente",
            motivacion="Reencontrarse con su hermano tras el exilio.",
            miedo="El olvido.",
            primera_aparicion=1,
            estado_vital="Vivo",
            estados_por_capitulo={1: "Vivo", 5: "Fallecido"},
            notas="Dada por desaparecida en el incendio.",
            x=400.0,
            y=440.0,
        )

        self.agregar_relacion("neil", "principe", tipo="Lealtad", capitulo=1, fuerza=3)
        self.agregar_relacion("neil", "mara", tipo="Amistad", capitulo=1, fuerza=3)
        self.agregar_relacion("principe", "vane", tipo="Rivalidad", capitulo=1, fuerza=2)
        self.agregar_relacion("neil", "vane", tipo="Enemigo", capitulo=2, fuerza=4)
        self.agregar_relacion("rhos", "neil", tipo="Persecución", capitulo=2, fuerza=4)
        self.agregar_relacion("vane", "rhos", tipo="Pacto secreto", capitulo=4, fuerza=2)
        self.agregar_relacion("mara", "rhos", tipo="Traición", capitulo=5, fuerza=3)
        self.agregar_relacion("elena", "neil", tipo="Hermanos", capitulo=6, fuerza=4)
