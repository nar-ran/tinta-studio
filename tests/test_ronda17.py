"""Tests de Ronda 17 (R17-01..R17-03): dependencias sin opencv-python, hiddenimports y autoprueba."""

from __future__ import annotations

from pathlib import Path

from main import ejecutar_autoprueba


def test_r17_01_y_02_requirements_y_spec_correctos():
    raiz = Path(__file__).resolve().parent.parent
    reqs = (raiz / "requirements.txt").read_text(encoding="utf-8")
    lineas_activas = [l.strip() for l in reqs.splitlines() if l.strip() and not l.strip().startswith("#")]
    assert any(l.startswith("opencv-python-headless") for l in lineas_activas)
    assert not any(l.startswith("rapidocr-onnxruntime") for l in lineas_activas)

    spec = (raiz / "tinta.spec").read_text(encoding="utf-8")
    assert 'collect_submodules("rapidocr_onnxruntime")' in spec
    for mod in ('"cv2"', '"pyclipper"', '"shapely.geometry"'):
        assert mod in spec


def test_r17_03_ejecutar_autoprueba_pasa_e_imprime_informe(qapp, tmp_path):
    informe = tmp_path / "autoprueba.txt"
    codigo = ejecutar_autoprueba(informe)
    txt = informe.read_text(encoding="utf-8")
    assert codigo == 0, f"Autoprueba falló:\n{txt}"
    assert "[OK] OpenCV + RapidOCR" in txt
    assert "[OK] OCR muestra" in txt
    assert "[OK] Corrector es_ES" in txt
    assert "[OK] Exportar DOCX y EPUB" in txt
    assert "[OK] Manual y licencias" in txt
    assert "[OK] Soporte SSL (QSslSocket)" in txt
