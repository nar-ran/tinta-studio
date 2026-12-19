from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from src.ui.dialogs.ocr_dialog import (
    OCRDialog,
    _DICT_LATIN,
    _MODELO_LATIN,
    _ejecutar_ocr_local,
    _unir_lineas_en_parrafos,
)

_FUENTE_OCR = Path(__file__).resolve().parent / "fixtures" / "DejaVuSerif.ttf"


def test_r2_35_ocr_modelo_latino_y_union_parrafos(qtbot, tmp_path):
    assert _MODELO_LATIN.exists()
    assert _DICT_LATIN.exists()
    assert "Tesseract" not in (OCRDialog.__doc__ or "") or "RapidOCR" in (OCRDialog.__doc__ or "")

    # Verificar unión de líneas en párrafos continuos
    lineas_sim = [
        ([[0, 10], [400, 10], [400, 30], [0, 30]], "Primera línea que continúa", 0.95),
        ([[0, 38], [390, 38], [390, 58], [0, 58]], "en la segunda línea.", 0.94),
        ([[0, 110], [380, 110], [380, 130], [0, 130]], "Segundo párrafo separado.", 0.93),
    ]
    unido = _unir_lineas_en_parrafos(lineas_sim)
    assert unido == "Primera línea que continúa en la segunda línea.\n\nSegundo párrafo separado."

    # Flujo con imagen limpia en español usando fuente libre en tests/fixtures/
    img_path = tmp_path / "texto_es.png"
    img = Image.new("RGB", (760, 140), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(_FUENTE_OCR), 32)
    draw.text((24, 42), "El espejo y la voz.", fill="black", font=font)
    img.save(img_path)

    res = _ejecutar_ocr_local(str(img_path), "spa", 0)
    assert "espejo" in res["texto"].lower()
    assert res["confianza"] > 50.0
