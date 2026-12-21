"""Tests de Ronda 16 (R16-01): apertura directa de .tinta desde argumentos de línea de comandos."""

from __future__ import annotations

from main import ruta_inicial_desde_argv
from src.database.connection import crear_nuevo_proyecto


def test_r16_01_ruta_inicial_desde_argv(qapp, tmp_path):
    assert ruta_inicial_desde_argv(["Tinta Studio.exe"]) is None

    txt = tmp_path / "notas.txt"
    txt.write_text("hola", encoding="utf-8")
    assert ruta_inicial_desde_argv(["exe", str(txt)]) is None
    assert ruta_inicial_desde_argv(["exe", str(tmp_path / "no_existe.tinta")]) is None

    libro = tmp_path / "mi_libro.TINTA"
    crear_nuevo_proyecto(libro, "Mi Libro")
    assert ruta_inicial_desde_argv(["exe", str(libro)]) == str(libro)

    sub = tmp_path / "Mis libros"
    sub.mkdir()
    cancion = sub / "Canción.tinta"
    crear_nuevo_proyecto(cancion, "Canción")
    assert ruta_inicial_desde_argv(["exe", str(cancion)]) == str(cancion)
