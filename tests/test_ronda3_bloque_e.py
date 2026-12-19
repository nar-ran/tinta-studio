"""Pruebas de regresión Ronda 3 Bloque E (R3-20..R3-23): OCR español PP-OCRv5 + postproceso."""

from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.core.ocr_postprocess import postprocesar_ocr_espanol
from src.ui.dialogs.ocr_dialog import (
    OCRDialog,
    _DICT_LATIN_V5,
    _MODELO_LATIN_V5,
    _ejecutar_ocr_local,
)

_FIXTURES = Path(__file__).resolve().parent / "fixtures"

FRASES_R3_22 = [
    "El niño miró el espejo y sonrió.",
    "—¿Qué pasó? —preguntó Jimin, señalándolo.",
    "¡Qué día tan extraño! Mañana será otro.",
]


def _renderizar_frases_ocr(
    ruta: Path,
    cursiva: bool = False,
    angulo: float = 0.0,
    papel: str = "#FFFFFF",
    tinta: str = "#000000",
) -> None:
    img = Image.new("RGB", (1180, 320), papel)
    draw = ImageDraw.Draw(img)
    fuente_path = _FIXTURES / ("DejaVuSerif-Italic.ttf" if cursiva else "DejaVuSerif.ttf")
    font = ImageFont.truetype(str(fuente_path), 30)
    for idx, frase in enumerate(FRASES_R3_22):
        draw.text((36, 40 + idx * 78), frase, fill=tinta, font=font)
    if angulo:
        img = img.rotate(angulo, resample=Image.Resampling.BICUBIC, fillcolor=papel)
    img.save(str(ruta), "PNG")


def test_r3_20_y_21_modelo_v5_y_correccion_posterior_espanol():
    assert _MODELO_LATIN_V5.exists()
    assert _DICT_LATIN_V5.exists()

    bruto = "El nino mir6 el espejo y sonri6.\n:Qué pas6? -pregunt6 Jimin.\niQué dia tan extrano!"
    post = postprocesar_ocr_espanol(bruto, [("nino", 80.0), ("espejo", 95.0), ("Jimin", 70.0)])
    txt = post["texto"]

    assert "niño" in txt
    assert "miró" in txt
    assert "sonrió" in txt
    assert "¿Qué" in txt
    assert "—preguntó" in txt
    assert "¡Qué" in txt
    assert "día" in txt
    assert "extraño" in txt
    # Palabras corregidas o con confianza < 75 % entran en la lista de dudosas
    bajas_palabras = {d["palabra"] for d in post["bajas_detalle"]}
    assert "niño" in bajas_palabras
    assert "Jimin" in bajas_palabras


def test_r3_22_calidad_ocr_impreso_cursiva_inclinado_y_papel_amarillo(qtbot, tmp_path):
    esperado = " ".join(FRASES_R3_22)

    img_limpia = tmp_path / "limpio.png"
    _renderizar_frases_ocr(img_limpia)
    res_limpio = _ejecutar_ocr_local(str(img_limpia), "spa", 0)
    obtenido_limpio = " ".join(res_limpio["texto"].split())
    sim_limpio = SequenceMatcher(None, esperado, obtenido_limpio).ratio()
    assert sim_limpio >= 0.98, f"Precisión insuficiente ({sim_limpio:.3f}): {obtenido_limpio}"
    for ch in ("ñ", "ó", "¿", "¡", "—"):
        assert ch in obtenido_limpio, f"Falta '{ch}' en: {obtenido_limpio}"

    # Variantes exigentes: cursiva, inclinado 3° y papel amarillento con trazo gris
    variantes = [
        ("cursiva.png", dict(cursiva=True), 0),
        ("inclinado.png", dict(angulo=3.0), 0),
        ("amarillo.png", dict(papel="#F4ECD8", tinta="#4A453E"), 140),
    ]
    for nombre, kwargs, umbral in variantes:
        ruta = tmp_path / nombre
        _renderizar_frases_ocr(ruta, **kwargs)
        res = _ejecutar_ocr_local(str(ruta), "spa", umbral)
        obtenido = " ".join(res["texto"].split())
        sim = SequenceMatcher(None, esperado, obtenido).ratio()
        assert sim >= 0.90, f"Precisión baja en {nombre} ({sim:.3f}): {obtenido}"


def test_r3_23_nota_expectativas_en_ocr_dialog(qtbot):
    ocr = OCRDialog()
    qtbot.addWidget(ocr)
    nota = ocr.lbl_expectativa.text()
    assert "letra de imprenta clara" in nota
    assert "cursiva" not in nota.lower()
    ocr.close()
