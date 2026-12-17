import html
import json
import logging
import re
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

from src.core.texto import contar_palabras

logger = logging.getLogger(__name__)

RUTA_HISTORIAL = Path.home() / ".tinta_studio" / "recientes.json"


def cargar_historial() -> List[Dict[str, Any]]:
    if not RUTA_HISTORIAL.exists():
        return []

    try:
        with open(RUTA_HISTORIAL, "r", encoding="utf-8") as f:
            datos = json.load(f)
            existentes = [d for d in datos if Path(d.get("ruta", "")).exists()]
            if len(existentes) != len(datos):
                guardar_lista_completa(existentes)
            return existentes
    except Exception:
        return []


def guardar_lista_completa(lista: List[Dict[str, Any]]):
    try:
        RUTA_HISTORIAL.parent.mkdir(parents=True, exist_ok=True)
        with open(RUTA_HISTORIAL, "w", encoding="utf-8") as f:
            json.dump(lista, f, ensure_ascii=False, indent=2)
    except Exception:
        logger.exception("Error al guardar historial de proyectos recientes")


def registrar_proyecto(titulo: str, ruta: str, genero: str = "Novela", palabras: int = 0, meta: int = 60000, **kwargs):
    ruta_str = str(Path(ruta).resolve())
    recientes = cargar_historial()

    recientes = [r for r in recientes if r.get("ruta") != ruta_str]

    nueva_entrada = {
        "titulo": titulo,
        "ruta": ruta_str,
        "genero": genero,
        "palabras": palabras,
        "meta": meta,
        "fecha": datetime.now().strftime("%d %b, %H:%M")
    }

    recientes.insert(0, nueva_entrada)
    guardar_lista_completa(recientes[:8])


def quitar_de_historial(ruta: str):
    ruta_str = str(Path(ruta).resolve())
    recientes = cargar_historial()
    filtrados = [r for r in recientes if r.get("ruta") != ruta_str]
    guardar_lista_completa(filtrados)


def obtener_info_archivo_tinta(ruta_archivo: Path) -> Dict[str, Any]:
    info = {
        "titulo": ruta_archivo.stem,
        "genero": "Novela",
        "palabras": 0,
        "meta": 60000,
        "ruta": str(ruta_archivo.resolve())
    }

    try:
        conn = sqlite3.connect(ruta_archivo)
        cursor = conn.cursor()

        cursor.execute("SELECT titulo, genero, meta_palabras FROM proyecto LIMIT 1;")
        fila = cursor.fetchone()
        if fila:
            info["titulo"] = fila[0] or ruta_archivo.stem
            info["genero"] = fila[1] or "Novela"
            info["meta"] = fila[2] or 60000

        cursor.execute("SELECT contenido FROM documento;")
        filas_doc = cursor.fetchall()
        total_palabras = 0
        for txt in filas_doc:
            if txt and txt[0]:
                limpio = re.sub(r"<(head|style)[^>]*>.*?</\1>", " ", txt[0], flags=re.IGNORECASE | re.DOTALL)
                limpio = re.sub(r"<[^>]+>", " ", limpio)
                limpio = html.unescape(limpio)
                total_palabras += contar_palabras(limpio)
        info["palabras"] = total_palabras

        conn.close()
    except Exception:
        pass

    return info
