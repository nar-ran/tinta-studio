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


def consolidar_y_cerrar_wal(ruta: str | Path) -> None:
    """Ejecuta checkpoint WAL(TRUNCATE) desde conexión RW para eliminar -wal y -shm al cerrar."""
    if not ruta:
        return
    ruta_p = Path(ruta)
    if not ruta_p.exists():
        return
    conn = sqlite3.connect(str(ruta_p))
    try:
        conn.execute("PRAGMA busy_timeout = 2000;")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        conn.execute("PRAGMA journal_mode = DELETE;")
        conn.commit()
    except sqlite3.Error:
        pass
    finally:
        conn.close()
