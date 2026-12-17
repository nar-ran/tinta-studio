import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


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
    nombre_base = f"{origen.stem}_{ahora.strftime('%Y-%m-%d_%H%M')}"
    ruta_zip = destino_dir / f"{nombre_base}.zip"
    if ruta_zip.exists():
        ruta_zip = destino_dir / f"{origen.stem}_{ahora.strftime('%Y-%m-%d_%H%M%S')}.zip"

    with zipfile.ZipFile(ruta_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.write(origen, arcname=origen.name)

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

    patron = f"{origen.stem}_*.zip"
    archivos = sorted(destino_dir.glob(patron), key=lambda p: p.stat().st_mtime, reverse=True)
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
