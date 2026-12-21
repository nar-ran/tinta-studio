from typing import Dict, List, Optional, Tuple
import uuid
import networkx as nx


ROLES_COLOR = {
    "Protagonista": "gold",
    "Aliado": "green",
    "Antagonista": "red",
    "Secundario": "blue",
}

CATEGORIAS_NODO = ("Personaje", "Lugar", "Facción", "Objeto", "Hito")

TIPOS_RELACION = [
    "Alianza",
    "Familia",
    "Enemistad",
    "Amor",
    "Mentoría",
    "Traición",
    "Rivalidad",
]

RELACIONES_POR_CATEGORIA = {
    ("Personaje", "Personaje"): TIPOS_RELACION,
    ("Personaje", "Lugar"): ["Vive en", "Nació en", "Visita", "Gobierna", "Huye de"],
    ("Personaje", "Facción"): ["Miembro de", "Líder de", "Enemigo de", "Traiciona a"],
    ("Personaje", "Objeto"): ["Posee", "Busca", "Creó", "Perdió"],
    ("Lugar", "Lugar"): ["Dentro de", "Cerca de"],
    ("Facción", "Facción"): ["Aliada de", "En guerra con"],
}

ESTADOS_POR_CATEGORIA = {
    "Personaje": ["Vivo", "Fallecido", "Desaparecido"],
    "Lugar": ["Existe", "Destruido", "Abandonado"],
    "Facción": ["Activa", "Disuelta"],
    "Objeto": ["Intacto", "Perdido", "Destruido"],
}


def tipos_relacion_para(cat_origen: str, cat_destino: str) -> List[str]:
    par = (cat_origen or "Personaje", cat_destino or "Personaje")
    if par in RELACIONES_POR_CATEGORIA:
        return list(RELACIONES_POR_CATEGORIA[par])
    par_inv = (par[1], par[0])
    if par_inv in RELACIONES_POR_CATEGORIA:
        return list(RELACIONES_POR_CATEGORIA[par_inv])
    return list(TIPOS_RELACION)


class NarrativeGraph:
    """Gestiona personajes y relaciones narrativas en memoria usando NetworkX MultiDiGraph."""

    def __init__(self):
        self.grafo = nx.MultiDiGraph()
        self._orden_capitulos: List[str] = []

    def limpiar(self) -> None:
        self.grafo.clear()

    def establecer_orden_capitulos(self, capitulos_ids: List[str]) -> None:
        self._orden_capitulos = [cid for cid in (capitulos_ids or []) if cid]

    def pos_capitulo(self, ref, respaldo: int = 1) -> int:
        if isinstance(ref, int):
            return max(1, ref)
        if isinstance(ref, str):
            if ref in self._orden_capitulos:
                return self._orden_capitulos.index(ref) + 1
            if ref.isdigit():
                return max(1, int(ref))
        return max(1, int(respaldo or 1))

    def id_capitulo_en_pos(self, pos: int) -> str:
        idx = int(pos) - 1
        if 0 <= idx < len(self._orden_capitulos):
            return self._orden_capitulos[idx]
        return str(pos)

    def agregar_personaje(
        self,
        id: str,
        nombre: str,
        rol: str = "Aliado",
        color: str = "green",
        arquetipo: str = "",
        motivacion: str = "",
        miedo: str = "",
        primera_aparicion=1,
        estado_vital: str = "Vivo",
        estados_por_capitulo: Optional[Dict] = None,
        notas: str = "",
        categoria: str = "Personaje",
        alias: str = "",
        atributos: Optional[Dict] = None,
        nombre_corto: str = "",
        recurrente: Optional[bool] = None,
        presencia_manual: Optional[Dict] = None,
        x: Optional[float] = None,
        y: Optional[float] = None,
    ) -> None:
        estados = {}
        if isinstance(estados_por_capitulo, dict):
            for k, v in estados_por_capitulo.items():
                estados[str(k)] = v
        if not estados:
            estados[str(primera_aparicion)] = estado_vital or "Vivo"

        cat_limpia = categoria or "Personaje"
        es_rec = bool(recurrente) if recurrente is not None else (cat_limpia == "Personaje" and rol in ("Protagonista", "Antagonista"))

        atrs = dict(atributos or {})
        nc = (nombre_corto or atrs.get("nombre_corto") or "").strip()
        if nc:
            atrs["nombre_corto"] = nc

        self.grafo.add_node(
            id,
            id=id,
            nombre=nombre,
            nombre_corto=nc,
            rol=rol,
            color=color or ROLES_COLOR.get(rol, "green"),
            arquetipo=arquetipo,
            motivacion=motivacion,
            miedo=miedo,
            primera_aparicion=primera_aparicion,
            estado_vital=estado_vital,
            estados_por_capitulo=estados,
            notas=notas,
            categoria=cat_limpia,
            alias=alias,
            atributos=atrs,
            recurrente=es_rec,
            presencia_manual=dict(presencia_manual or {}),
            x=x,
            y=y,
        )

    def establecer_estado_en_capitulo(self, id_personaje: str, capitulo_o_id, estado: str) -> None:
        if id_personaje not in self.grafo:
            return
        nodo = self.grafo.nodes[id_personaje]
        estados = dict(nodo.get("estados_por_capitulo") or {})
        clave = self.id_capitulo_en_pos(capitulo_o_id) if isinstance(capitulo_o_id, int) else str(capitulo_o_id)
        estados[clave] = estado
        nodo["estados_por_capitulo"] = estados

        # Calcular estado_vital cronológicamente último, no el último editado
        ordenados = sorted(estados.items(), key=lambda kv: self.pos_capitulo(kv[0]))
        nodo["estado_vital"] = ordenados[-1][1] if ordenados else estado

    def obtener_estado_en_capitulo(self, id_personaje: str, capitulo: int) -> Tuple[Optional[str], Optional[int]]:
        """Devuelve (estado_vital, pos_capitulo_cambio) o (None, None) si aún no aparece."""
        if id_personaje not in self.grafo:
            return None, None
        nodo = self.grafo.nodes[id_personaje]
        pos_aparicion = self.pos_capitulo(nodo.get("primera_aparicion", 1))
        if capitulo < pos_aparicion:
            return None, None

        estados = nodo.get("estados_por_capitulo") or {}
        if not estados:
            return nodo.get("estado_vital", "Vivo"), pos_aparicion

        entradas = sorted(
            ((self.pos_capitulo(k), v) for k, v in estados.items()),
            key=lambda x: x[0],
        )
        validas = [(pos, est) for pos, est in entradas if pos <= capitulo]
        if validas:
            return validas[-1][1], validas[-1][0]

        return nodo.get("estado_vital", "Vivo"), pos_aparicion

    def actualizar_personaje(self, id_personaje: str, **campos) -> None:
        if id_personaje not in self.grafo:
            return
        for clave, valor in campos.items():
            self.grafo.nodes[id_personaje][clave] = valor

    def eliminar_personaje(self, id_personaje: str) -> None:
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
        id: Optional[str] = None,
        capitulo_id: str = "",
    ) -> None:
        if origen not in self.grafo or destino not in self.grafo or origen == destino:
            return
        rel_id = id or uuid.uuid4().hex
        cap_id = capitulo_id or (self.id_capitulo_en_pos(capitulo) if self._orden_capitulos else "")
        self.grafo.add_edge(
            origen,
            destino,
            key=rel_id,
            id=rel_id,
            origen=origen,
            destino=destino,
            tipo=tipo,
            capitulo=int(capitulo),
            capitulo_id=cap_id,
            fuerza=max(1, min(5, int(fuerza))),
            notas=notas,
        )

    def eliminar_relacion(self, origen: str, destino: str, rel_id: Optional[str] = None) -> None:
        if not self.grafo.has_edge(origen, destino):
            return
        if rel_id is not None and self.grafo.has_edge(origen, destino, key=rel_id):
            self.grafo.remove_edge(origen, destino, key=rel_id)
        elif rel_id is None:
            for k in list(self.grafo[origen][destino].keys()):
                self.grafo.remove_edge(origen, destino, key=k)

    def obtener_personaje(self, id_personaje: str) -> Optional[dict]:
        if id_personaje not in self.grafo:
            return None
        return dict(self.grafo.nodes[id_personaje])

    def obtener_todos_los_personajes(self) -> List[dict]:
        return [dict(datos) for _, datos in self.grafo.nodes(data=True)]

    def obtener_todas_las_relaciones(self) -> List[dict]:
        return [dict(datos) for _, _, _, datos in self.grafo.edges(keys=True, data=True)]

    def _pos_arista(self, datos: dict) -> int:
        cap_id = datos.get("capitulo_id") or ""
        if cap_id:
            return self.pos_capitulo(cap_id, respaldo=datos.get("capitulo", 1))
        return int(datos.get("capitulo", 1))

    def filtrar_por_capitulo(self, capitulo_max: int) -> Tuple[List[dict], List[dict], List[dict]]:
        """Devuelve (nodos_activos, aristas_activas_vigentes, aristas_futuras) hasta capitulo_max."""
        nodos_activos = [
            dict(datos)
            for _, datos in self.grafo.nodes(data=True)
            if self.pos_capitulo(datos.get("primera_aparicion", 1)) <= capitulo_max
        ]
        ids_activos = {n["id"] for n in nodos_activos}

        por_pareja: Dict[Tuple[str, str], List[Tuple[int, dict]]] = {}
        for u, v, _k, datos in self.grafo.edges(keys=True, data=True):
            if u not in ids_activos or v not in ids_activos:
                continue
            pos = self._pos_arista(datos)
            d_copia = dict(datos)
            d_copia["capitulo"] = pos
            por_pareja.setdefault((u, v), []).append((pos, d_copia))

        aristas_activas = []
        aristas_futuras = []
        for lista in por_pareja.values():
            lista.sort(key=lambda item: item[0])
            activas = [d for pos, d in lista if pos <= capitulo_max]
            if activas:
                aristas_activas.append(activas[-1])
            else:
                aristas_futuras.append(lista[0][1])

        return nodos_activos, aristas_activas, aristas_futuras

    def obtener_conexiones_personaje(self, id_personaje: str, capitulo_max: int) -> List[dict]:
        if id_personaje not in self.grafo:
            return []
        conexiones = []
        for u, v, _k, datos in self.grafo.edges(keys=True, data=True):
            pos = self._pos_arista(datos)
            if pos > capitulo_max:
                continue
            if u == id_personaje:
                otro = self.grafo.nodes[v]
                conexiones.append({
                    "id": datos.get("id"),
                    "otro_id": v,
                    "otro_nombre": otro.get("nombre", v),
                    "otro_color": otro.get("color", "green"),
                    "otro_rol": otro.get("rol", "Aliado"),
                    "otro_categoria": otro.get("categoria") or "Personaje",
                    "tipo": datos.get("tipo", "Alianza"),
                    "capitulo": pos,
                    "capitulo_id": datos.get("capitulo_id", ""),
                    "fuerza": datos.get("fuerza", 3),
                    "direccion": "saliente",
                })
            elif v == id_personaje:
                otro = self.grafo.nodes[u]
                conexiones.append({
                    "id": datos.get("id"),
                    "otro_id": u,
                    "otro_nombre": otro.get("nombre", u),
                    "otro_color": otro.get("color", "green"),
                    "otro_rol": otro.get("rol", "Aliado"),
                    "otro_categoria": otro.get("categoria") or "Personaje",
                    "tipo": datos.get("tipo", "Alianza"),
                    "capitulo": pos,
                    "capitulo_id": datos.get("capitulo_id", ""),
                    "fuerza": datos.get("fuerza", 3),
                    "direccion": "entrante",
                })
        conexiones.sort(key=lambda c: c["capitulo"])
        return conexiones

    def calcular_layout(self, ancho: float = 760.0, alto: float = 480.0) -> None:
        nodos_sin_pos = [
            nid for nid, d in self.grafo.nodes(data=True)
            if d.get("x") is None or d.get("y") is None
        ]
        if not nodos_sin_pos or self.grafo.number_of_nodes() == 0:
            return

        undirected = self.grafo.to_undirected()
        try:
            pos = nx.spring_layout(undirected, seed=42, k=1.4)
        except ImportError:
            pos = nx.circular_layout(undirected)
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
