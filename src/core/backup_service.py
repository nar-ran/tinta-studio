import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from src.core.history_manager import obtener_info_archivo_tinta


def obtener_carpeta_respaldos_defecto(ruta_tinta: str | Path) -> Path:
    ruta = Path(ruta_tinta).resolve()
    return ruta.parent / "Backups"


def _formatear_tamano(tamano_bytes: int) -> str:
    if tamano_bytes >= 1024 * 1024:
        return f"{tamano_bytes / (1024 * 1024):.2f} MB"
    if tamano_bytes >= 1024:
        return f"{tamano_bytes / 1024:.1f} KB"
    return f"{tamano_bytes} B"


def _formatear_fecha(dt: datetime) -> str:
    hoy = datetime.now().date()
    if dt.date() == hoy:
        return f"Hoy a las {dt.strftime('%H:%M')}"
    return dt.strftime("%d/%m/%Y a las %H:%M")


def crear_respaldo(ruta_tinta: str | Path, carpeta_destino: str | Path | None = None) -> Dict[str, str]:
    origen = Path(ruta_tinta).resolve()
    if not origen.exists():
        raise FileNotFoundError(f"No se encontró el archivo de proyecto: {origen}")

    destino_dir = Path(carpeta_destino).resolve() if carpeta_destino else obtener_carpeta_respaldos_defecto(origen)
    destino_dir.mkdir(parents=True, exist_ok=True)

    ahora = datetime.now()
    nombre_base = f"{origen.stem}__{ahora.strftime('%Y-%m-%d_%H%M')}"
    ruta_zip = destino_dir / f"{nombre_base}.zip"
    if ruta_zip.exists():
        ruta_zip = destino_dir / f"{origen.stem}__{ahora.strftime('%Y-%m-%d_%H%M%S')}.zip"

    with tempfile.TemporaryDirectory() as tmpdir:
        copia_sqlite = Path(tmpdir) / origen.name
        conn_src = sqlite3.connect(str(origen))
        conn_dst = sqlite3.connect(str(copia_sqlite))
        try:
            conn_src.execute("PRAGMA wal_checkpoint(PASSIVE);")
            conn_src.backup(conn_dst)
        finally:
            conn_dst.close()
            conn_src.close()

        with zipfile.ZipFile(ruta_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.write(copia_sqlite, arcname=origen.name)
            info_proy = obtener_info_archivo_tinta(origen)
            schema_ver = 0
            ocr_recursos = []
            try:
                conn_meta = sqlite3.connect(str(copia_sqlite))
                try:
                    schema_ver = conn_meta.execute("PRAGMA user_version;").fetchone()[0]
                    ocr_recursos = conn_meta.execute(
                        "SELECT id, nombre, datos FROM recurso WHERE nombre LIKE 'ocr_%';"
                    ).fetchall()
                except sqlite3.Error:
                    pass
                finally:
                    conn_meta.close()
            except sqlite3.Error:
                pass

            metadatos = {
                "app_version": "1.0",
                "schema_version": int(schema_ver),
                "fecha": ahora.isoformat(timespec="seconds"),
                "titulo": info_proy.get("titulo", origen.stem),
                "palabras": int(info_proy.get("palabras", 0)),
            }
            zf.writestr("metadata.json", json.dumps(metadatos, ensure_ascii=False, indent=2))
            for rec_id, nombre, datos in ocr_recursos:
                if datos:
                    nom_seg = Path(str(nombre or f"{rec_id}.png")).name
                    zf.writestr(f"imagenes_ocr/{nom_seg}", bytes(datos))

    tamano_bytes = ruta_zip.stat().st_size
    return {
        "ruta_zip": str(ruta_zip),
        "nombre": ruta_zip.name,
        "fecha_texto": _formatear_fecha(ahora),
        "tamano_texto": _formatear_tamano(tamano_bytes),
        "tamano_bytes": str(tamano_bytes),
    }


def listar_respaldos(ruta_tinta: str | Path, carpeta_destino: str | Path | None = None) -> List[Dict[str, str]]:
    origen = Path(ruta_tinta).resolve()
    destino_dir = Path(carpeta_destino).resolve() if carpeta_destino else obtener_carpeta_respaldos_defecto(origen)
    if not destino_dir.exists():
        return []

    patron_regex = re.compile(rf"^{re.escape(origen.stem)}__\d{{4}}-\d{{2}}-\d{{2}}_\d{{4,6}}\.zip$")
    archivos = sorted(
        (p for p in destino_dir.iterdir() if p.is_file() and patron_regex.match(p.name)),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    resultado = []
    for p in archivos:
        st = p.stat()
        dt = datetime.fromtimestamp(st.st_mtime)
        resultado.append({
            "ruta_zip": str(p),
            "nombre": p.name,
            "fecha_texto": _formatear_fecha(dt),
            "tamano_texto": _formatear_tamano(st.st_size),
            "tamano_bytes": str(st.st_size),
        })
    return resultado


def obtener_ultimo_respaldo(ruta_tinta: str | Path, carpeta_destino: str | Path | None = None) -> Optional[Dict[str, str]]:
    respaldos = listar_respaldos(ruta_tinta, carpeta_destino)
    return respaldos[0] if respaldos else None


def restaurar_respaldo(ruta_zip: str | Path, ruta_destino: str | Path) -> Path:
    """Valida integrity_check y application_id de un .tinta dentro del .zip y lo restaura en ruta_destino."""
    zip_path = Path(ruta_zip).resolve()
    dst_path = Path(ruta_destino).resolve()
    if not zip_path.exists():
        raise FileNotFoundError(f"No se encontró el respaldo: {zip_path}")
    if dst_path.exists():
        raise FileExistsError(f"Ya existe un archivo en la ruta destino: {dst_path}")

    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zip_path, "r") as zf:
            candidatos = [n for n in zf.namelist() if n.lower().endswith(".tinta")]
            if not candidatos:
                raise ValueError("El archivo .zip no contiene ningún proyecto .tinta.")
            extraido = Path(zf.extract(candidatos[0], tmpdir))

        conn = sqlite3.connect(str(extraido))
        try:
            integ = conn.execute("PRAGMA integrity_check;").fetchone()
            app_id = conn.execute("PRAGMA application_id;").fetchone()
            if not integ or integ[0] != "ok":
                raise ValueError("El archivo de respaldo falló PRAGMA integrity_check.")
            if not app_id or int(app_id[0]) != 0x54494E54:
                raise ValueError("El archivo restaurado no tiene el application_id válido de Tinta Studio.")
        finally:
            conn.close()

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(extraido, dst_path)
    return dst_path


def inspeccionar_respaldo_zip(ruta_zip: str | Path) -> Dict[str, int]:
    """Devuelve {'capitulos': N, 'palabras': M} leyendo la BD .tinta dentro del respaldo .zip."""
    ruta_zip = Path(ruta_zip)
    if not ruta_zip.exists():
        return {"capitulos": 0, "palabras": 0}
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            with zipfile.ZipFile(ruta_zip, "r") as zf:
                tinta_name = next((n for n in zf.namelist() if n.lower().endswith(".tinta")), None)
                if not tinta_name:
                    return {"capitulos": 0, "palabras": 0}
                extraido = Path(zf.extract(tinta_name, tmpdir))
            conn = sqlite3.connect(str(extraido))
            filas = conn.execute(
                "SELECT contenido FROM documento WHERE COALESCE(en_papelera, 0) = 0;"
            ).fetchall()
            conn.close()
            from src.core.menciones_service import html_a_texto_plano
            from src.core.texto import contar_palabras

            palabras = sum(contar_palabras(html_a_texto_plano(f[0] or "")) for f in filas)
            return {"capitulos": len(filas), "palabras": palabras}
    except Exception:
        return {"capitulos": 0, "palabras": 0}


def depurar_respaldos(
    ruta_tinta: str | Path,
    carpeta_destino: str | Path | None,
    copias_conservar: int,
) -> int:
    """Elimina los respaldos .zip más antiguos por encima del límite configurado."""
    if copias_conservar <= 0:
        return 0
    respaldos = listar_respaldos(ruta_tinta, carpeta_destino)
    eliminados = 0
    for item in respaldos[copias_conservar:]:
        try:
            Path(item["ruta_zip"]).unlink(missing_ok=True)
            eliminados += 1
        except OSError:
            continue
    return eliminados


def ejecutar_respaldo_automatico_si_corresponde(
    ruta_tinta: str | Path,
    carpeta_destino: str | Path | None,
    modo: str,
    copias_conservar: int = 10,
    es_cierre: bool = False,
) -> Optional[Dict[str, str]]:
    """Crea un respaldo automático según preferencia ('cerrar', 'diario', 'nunca') y rota copias."""
    if modo not in ("cerrar", "diario"):
        return None
    origen = Path(ruta_tinta)
    if not origen.exists():
        return None
    if modo == "cerrar" and not es_cierre:
        return None
    if modo == "diario":
        if es_cierre:
            return None
        ultimo = obtener_ultimo_respaldo(origen, carpeta_destino)
        if ultimo:
            try:
                fecha_ult = datetime.fromtimestamp(Path(ultimo["ruta_zip"]).stat().st_mtime).date()
                if fecha_ult == date.today():
                    return None
            except OSError:
                pass
    info = crear_respaldo(origen, carpeta_destino)
    depurar_respaldos(origen, carpeta_destino, copias_conservar)
    return info
