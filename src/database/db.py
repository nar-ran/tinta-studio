from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


@contextmanager
def abrir_conexion(ruta: str | Path, solo_lectura: bool = False) -> Iterator[sqlite3.Connection]:
    """Abre una conexión SQLite con foreign_keys, row_factory y cierre garantizado."""
    ruta_path = Path(ruta)
    if solo_lectura:
        uri = f"file:{ruta_path.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    else:
        conn = sqlite3.connect(ruta_path)

    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        if not solo_lectura:
            conn.execute("PRAGMA journal_mode = WAL;")
        yield conn
    finally:
        conn.close()
