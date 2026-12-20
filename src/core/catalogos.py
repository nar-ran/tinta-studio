"""Gestión de catálogos por proyecto y predeterminados globales (R7-07)."""

from __future__ import annotations

import copy
import json

from PySide6.QtCore import QSettings

from src.core.narrative_graph import RELACIONES_POR_CATEGORIA, ROLES_COLOR

COLORES_TEMA_ROL: tuple[tuple[str, str], ...] = (
    ("Dorado (tema)", "gold"),
    ("Verde (tema)", "green"),
    ("Rojo (tema)", "red"),
    ("Azul (tema)", "blue"),
    ("Tinta (tema)", "ink"),
    ("Neutro (tema)", "muted"),
)


def catalogos_por_defecto_fabrica() -> dict[str, list[dict]]:
    """Devuelve los catálogos iniciales idénticos a los valores históricos de Tinta Studio."""
    roles = [
        {"clave": nombre, "nombre": nombre, "color": color}
        for nombre, color in ROLES_COLOR.items()
    ]

    vinculos: list[dict] = []
    for (cat_o, cat_d), tipos in RELACIONES_POR_CATEGORIA.items():
        for t in tipos:
            vinculos.append({
                "clave": f"{cat_o}|{cat_d}|{t}",
                "nombre": t,
                "cat_origen": cat_o,
                "cat_destino": cat_d,
                "dirigido": True,
                "estilo": "continua",
            })

    secciones = [
        {
            "clave": "prologo",
            "nombre": "Prólogo",
            "etiqueta_corta": "Prólogo",
            "numeracion": "ninguna",
            "titulo_export": "PRÓLOGO",
        },
        {
            "clave": "capitulo",
            "nombre": "Capítulo",
            "etiqueta_corta": "Cap.",
            "numeracion": "romana",
            "titulo_export": "CAPÍTULO {num}",
        },
        {
            "clave": "epilogo",
            "nombre": "Epílogo",
            "etiqueta_corta": "Epílogo",
            "numeracion": "ninguna",
            "titulo_export": "EPÍLOGO",
        },
    ]

    return {"rol": roles, "vinculo": vinculos, "seccion": secciones}


def normalizar_catalogos(raw: dict | None) -> dict[str, list[dict]]:
    base = catalogos_por_defecto_fabrica()
    if not isinstance(raw, dict):
        return base
    out: dict[str, list[dict]] = {}
    for tipo in ("rol", "vinculo", "seccion"):
        lista = raw.get(tipo)
        if isinstance(lista, list) and lista:
            out[tipo] = [dict(x) for x in lista if isinstance(x, dict)]
        else:
            out[tipo] = copy.deepcopy(base[tipo])
    return out


def obtener_catalogos_predeterminados() -> dict[str, list[dict]]:
    settings = QSettings("Tinta Studio", "TintaStudio")
    raw_txt = str(settings.value("catalogos/predeterminados_json", "") or "").strip()
    if not raw_txt:
        return catalogos_por_defecto_fabrica()
    try:
        data = json.loads(raw_txt)
        return normalizar_catalogos(data)
    except (ValueError, TypeError):
        return catalogos_por_defecto_fabrica()


def guardar_catalogos_predeterminados(catalogos: dict[str, list[dict]]) -> None:
    norm = normalizar_catalogos(catalogos)
    settings = QSettings("Tinta Studio", "TintaStudio")
    settings.setValue("catalogos/predeterminados_json", json.dumps(norm, ensure_ascii=False))


def resolver_color_rol(color_spec: str, paleta: dict) -> str:
    c = str(color_spec or "gold").strip()
    if c.startswith("#") and len(c) in (4, 7, 9):
        return c
    return paleta.get(c, paleta.get("gold", "#8F6B3E"))


def buscar_rol_en_catalogo(roles: list[dict], nombre_rol: str) -> dict | None:
    busq = str(nombre_rol or "").strip().lower()
    for r in roles or []:
        if str(r.get("nombre", "")).strip().lower() == busq or str(r.get("clave", "")).strip().lower() == busq:
            return r
    return None


def buscar_vinculo_en_catalogo(vinculos: list[dict], nombre: str, cat_o: str = "", cat_d: str = "") -> dict | None:
    busq = str(nombre or "").strip().lower()
    co = str(cat_o or "").strip()
    cd = str(cat_d or "").strip()
    exacto = None
    generico = None
    for v in vinculos or []:
        if str(v.get("nombre", "")).strip().lower() != busq:
            continue
        vo = str(v.get("cat_origen", "")).strip()
        vd = str(v.get("cat_destino", "")).strip()
        if (vo == co and vd == cd) or (vo == cd and vd == co):
            exacto = v
            break
        if generico is None:
            generico = v
    return exacto or generico


def buscar_seccion_en_catalogo(secciones: list[dict], tipo_o_clave: str) -> dict | None:
    busq = str(tipo_o_clave or "").strip().lower()
    for s in secciones or []:
        if str(s.get("clave", "")).strip().lower() == busq or str(s.get("nombre", "")).strip().lower() == busq:
            return s
    return None
