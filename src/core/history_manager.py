import html
import json
import logging
import os
import re
import sqlite3
import tempfile
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

from src.core.texto import contar_palabras
from src.database.db import abrir_conexion

logger = logging.getLogger(__name__)

RUTA_HISTORIAL = Path.home() / ".tinta_studio" / "recientes.json"

_MESES_ES = (
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
)


def formatear_fecha_corta(fecha_str: str) -> str:
    """Formatea una fecha ISO 8601 para mostrarla en la UI; si ya viene formateada, la devuelve."""
    if not fecha_str:
        return "Reciente"
    try:
        dt = datetime.fromisoformat(fecha_str)
        mes = _MESES_ES[dt.month - 1]
        return f"{dt.day:02d} {mes}, {dt:%H:%M}"
    except ValueError:
        return fecha_str


def _clave_orden_fecha(entrada: Dict[str, Any]) -> str:
    fecha = str(entrada.get("fecha", ""))
    try:
        return datetime.fromisoformat(fecha).isoformat()
    except ValueError:
        return ""


def cargar_historial() -> List[Dict[str, Any]]:
    if not RUTA_HISTORIAL.exists():
        return []

    try:
        with open(RUTA_HISTORIAL, "r", encoding="utf-8") as f:
            datos = json.load(f)
        if not isinstance(datos, list):
            return []
        existentes = [d for d in datos if Path(d.get("ruta", "")).exists()]
        existentes.sort(key=_clave_orden_fecha, reverse=True)
        if len(existentes) != len(datos):
            guardar_lista_completa(existentes)
        return existentes
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("No se pudo leer el historial de recientes: %s", exc)
        return []


def guardar_lista_completa(lista: List[Dict[str, Any]]) -> None:
    tmp_path = None
    try:
        RUTA_HISTORIAL.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=RUTA_HISTORIAL.parent,
            prefix=".recientes_",
            suffix=".tmp",
            delete=False,
        ) as f:
            tmp_path = Path(f.name)
            json.dump(lista, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, RUTA_HISTORIAL)
    except OSError:
        logger.exception("Error al guardar historial de proyectos recientes")
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def registrar_proyecto(titulo: str, ruta: str, genero: str = "Novela", palabras: int = 0, meta: int = 60000, **kwargs) -> None:
    ruta_str = str(Path(ruta).resolve())
    recientes = cargar_historial()

    recientes = [r for r in recientes if r.get("ruta") != ruta_str]

    nueva_entrada = {
        "titulo": titulo,
        "ruta": ruta_str,
        "genero": genero,
        "palabras": palabras,
        "meta": meta,
        "fecha": datetime.now().isoformat(timespec="seconds"),
    }

    recientes.insert(0, nueva_entrada)
    guardar_lista_completa(recientes[:8])


def quitar_de_historial(ruta: str) -> None:
    ruta_str = str(Path(ruta).resolve())
    recientes = cargar_historial()
    filtrados = [r for r in recientes if r.get("ruta") != ruta_str]
    guardar_lista_completa(filtrados)


def obtener_info_archivo_tinta(ruta_archivo: Path) -> Dict[str, Any]:
    info = {
        "titulo": ruta_archivo.stem,
        "autor": "Anónimo",
        "genero": "Novela",
        "palabras": 0,
        "meta": 60000,
        "ruta": str(ruta_archivo.resolve()),
    }

    try:
        with abrir_conexion(ruta_archivo, solo_lectura=True) as conn:
            fila = conn.execute("SELECT titulo, autor, genero, meta_palabras FROM proyecto LIMIT 1;").fetchone()
            if fila:
                info["titulo"] = fila["titulo"] or ruta_archivo.stem
                info["autor"] = fila["autor"] or "Anónimo"
                info["genero"] = fila["genero"] or "Novela"
                info["meta"] = fila["meta_palabras"] or 60000

            cols = {row["name"] for row in conn.execute("PRAGMA table_info(documento);").fetchall()}
            filtro = "WHERE eliminado_en IS NULL" if "eliminado_en" in cols else ""
            filas_doc = conn.execute(f"SELECT contenido FROM documento {filtro};").fetchall()
            total_palabras = 0
            for txt in filas_doc:
                contenido = txt["contenido"]
                if contenido:
                    from PySide6.QtGui import QTextDocument
                    from PySide6.QtWidgets import QApplication
                    if QApplication.instance() is not None:
                        doc = QTextDocument()
                        doc.setHtml(contenido)
                        texto_plano = doc.toPlainText()
                    else:
                        limpio = re.sub(r"<(head|style)[^>]*>.*?</\1>", "", contenido, flags=re.IGNORECASE | re.DOTALL)
                        limpio = re.sub(r"</?(p|div|br|li|h[1-6]|tr)[^>]*>", "\n", limpio, flags=re.IGNORECASE)
                        limpio = re.sub(r"<[^>]+>", "", limpio)
                        texto_plano = html.unescape(limpio)
                    total_palabras += contar_palabras(texto_plano)
            info["palabras"] = total_palabras
    except (sqlite3.Error, OSError) as exc:
        logger.warning("No se pudo leer información de %s: %s", ruta_archivo, exc)

    return info
