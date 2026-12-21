"""Tests de regresión Ronda 10 · Bloque C (R10-07 a R10-12)."""

from __future__ import annotations

import importlib.metadata as importlib_metadata
from pathlib import Path

from src.ui.dialogs.about_dialog import COMPONENTES_TERCEROS

_RAIZ = Path(__file__).resolve().parent.parent


def test_r10_07_licencias_remixicon_y_spylls_corregidas():
    mapa = {c["nombre"]: c for c in COMPONENTES_TERCEROS}
    remix = next(v for k, v in mapa.items() if "RemixIcon" in k)
    spylls = next(v for k, v in mapa.items() if "spylls" in k)
    assert "Apache-2.0" in remix["licencia"]
    assert "MPL-2.0" in spylls["licencia"] or "Mozilla Public License 2.0" in spylls["licencia"]


def test_r10_08_opencv_headless_sin_qt5():
    assert importlib_metadata.version("opencv-python-headless")
    try:
        importlib_metadata.version("opencv-python")
        raise AssertionError("opencv-python (con Qt5) no debe estar instalado junto a opencv-python-headless")
    except importlib_metadata.PackageNotFoundError:
        pass


def test_r10_09_carpeta_licenses_y_tinta_spec():
    lic_dir = _RAIZ / "licenses"
    esperados = (
        "LGPL-3.0_Qt_PySide6.txt",
        "MPL-2.0_spylls.txt",
        "HPND_Pillow.txt",
        "Apache-2.0_y_NOTICE.txt",
        "FontAwesome_OFL-1.1_CC-BY-4.0.txt",
        "MIT_python-docx.txt",
        "MIT_QtAwesome.txt",
        "onnxruntime_LICENSE",
        "onnxruntime_ThirdPartyNotices.txt",
        "BSD-3-Clause_lxml.txt",
        "BSD-3-Clause_NetworkX.txt",
        "BSD-3-Clause_Shapely.txt",
        "BSD_NumPy.txt",
        "opencv-python-headless_LICENSE.txt",
        "opencv-python-headless_LICENSE-3RD-PARTY.txt",
    )
    for nombre in esperados:
        p = lic_dir / nombre
        assert p.exists(), f"Falta {p}"
        assert p.stat().st_size > 50

    assert "https://code.qt.io/" in (lic_dir / "LGPL-3.0_Qt_PySide6.txt").read_text(encoding="utf-8")

    spec = (_RAIZ / "tinta.spec").read_text(encoding="utf-8")
    assert '("licenses", "licenses")' in spec
    assert '("docs/manual", "docs/manual")' in spec
    assert '("LICENSE", ".")' in spec
    assert "COLLECT(" in spec


def test_r10_10_y_12_licencia_dejavu_y_doc_empaquetado():
    lic_dejavu = _RAIZ / "tests" / "fixtures" / "LICENSE_DejaVu.txt"
    assert lic_dejavu.exists()
    assert lic_dejavu.stat().st_size > 500

    doc_emp = _RAIZ / "docs" / "empaquetado.md"
    assert doc_emp.exists()
    assert "pyinstaller" in doc_emp.read_text(encoding="utf-8").lower()
