"""Pruebas de regresión Ronda 4 Bloque C (R4-08): OCR sobre foto real de cuaderno."""

import difflib
import re
from pathlib import Path

import pytest

from src.core.ocr_postprocess import postprocesar_ocr
from src.ui.dialogs.ocr_dialog import OCRDialog, _ejecutar_ocr_local

_FIXTURE_EN = Path(__file__).resolve().parent / "fixtures" / "ocr_manuscrito_en.jpg"


def test_r4_08_ocr_dialogo_umbral_automatico_cajas_y_zona(qtbot):
    ocr = OCRDialog()
    qtbot.addWidget(ocr)

    # Por defecto debe usar modo Automático, nunca 140
    assert ocr._modo_umbral == "auto"
    assert ocr._umbral_actual_para_ocr() == "auto"
    assert ocr.lbl_umbral_val.text() == "Auto"
    assert ocr.btn_reconocer_zona.isEnabled() is False

    ocr._establecer_imagen(str(_FIXTURE_EN))
    assert ocr.btn_reconocer.isEnabled() is True

    # Simular selección de zona en el preview
    ocr.lbl_preview.zona_seleccionada.emit((40, 40, 600, 300))
    assert ocr.btn_reconocer_zona.isEnabled() is True


def test_r4_08_diccionario_ingles_y_probabilidad_minima_por_caracter():
    res = postprocesar_ocr(
        "noemal weiting impiove fou normal",
        [("noemal", 82.0), ("weiting", 86.0), ("impiove", 91.0), ("fou", 85.0), ("normal", 55.0)],
        idioma="eng",
    )
    assert "normal writing improve for normal" == res["texto"]
    marcadas = {d["palabra"].lower() for d in res["bajas_detalle"]}
    # "normal" tenía prob mínima < 60% y debe marcarse pese a estar en diccionario
    assert "normal" in marcadas
    assert "writing" in marcadas
    assert "improve" in marcadas
    assert "for" in marcadas


@pytest.mark.skipif(not _FIXTURE_EN.exists(), reason="Falta la foto de prueba en fixtures")
def test_r4_08_foto_real_cuaderno_ingles_cumple_criterios():
    assert _FIXTURE_EN.exists(), f"Falta la foto de prueba en {_FIXTURE_EN}"

    res = _ejecutar_ocr_local(str(_FIXTURE_EN), "eng", "auto")
    texto = res["texto"]

    # Al menos 10 líneas de imprenta detectadas (incluido el párrafo a lápiz y las cajas devueltas)
    assert len(res["cajas"]) >= 10
    assert "pencil" in texto.lower()
    assert "guys" in texto.lower()
    assert "improve" in texto.lower()
    assert "cursive" in texto.lower()

    # Precisión >= 85% sobre el texto de imprenta (hasta antes de P.S)
    esperado_imprenta = (
        "Hey guys so this is my normal handwriting in pencil. Currently I'm writing at a normal pace. "
        "This is fast pace. And this is slow pace. "
        "Now I'm doing the same with pen. This is normal pace. This is fast pace. And this is slow/chill pace. "
        "I want to improve my writing mainly so that it doesn't look that bad when I'm writing at full speed, "
        "which is a requirement for many subjects at school. I'll take tips for my normal writing too, though. "
        "Maybe make it more legible or fancy."
    )
    texto_imprenta = re.split(r"\bP\.?S\b", texto, maxsplit=1)[0]
    esp_words = [w.lower() for w in re.findall(r"[A-Za-z']+", esperado_imprenta)]
    got_words = [w.lower() for w in re.findall(r"[A-Za-z']+", texto_imprenta)]

    sm = difflib.SequenceMatcher(None, esp_words, got_words)
    matched = sum(b.size for b in sm.get_matching_blocks())
    precision = matched / len(esp_words)
    assert precision >= 0.85, f"Precisión insuficiente: {precision:.1%}\nTexto:\n{texto}"

    # >= 80% de las palabras erróneas detectadas deben estar marcadas como dudosas
    dud_words = {str(d["palabra"]).lower() for d in res["bajas_detalle"]}
    dud_words |= {str(a).lower() for d in res["bajas_detalle"] for a in (d.get("alternativas") or [])}
    err_words = []
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            err_words.extend(got_words[j1:j2])
    marcadas = [w for w in err_words if w in dud_words]
    tasa_dudosas = (len(marcadas) / len(err_words)) if err_words else 1.0
    assert tasa_dudosas >= 0.80, (
        f"Tasa de dudosas insuficiente: {len(marcadas)}/{len(err_words)} ({tasa_dudosas:.1%}); "
        f"sin marcar: {set(err_words) - set(marcadas)}"
    )

    # Reconocimiento parcial por zona (párrafo en cursiva al pie)
    res_zona = _ejecutar_ocr_local(str(_FIXTURE_EN), "eng", "auto", region=(0, 2900, 3024, 3900))
    assert "honest" in res_zona["texto"].lower()
    assert len(res_zona["cajas"]) >= 1
    assert len(res_zona["bajas_detalle"]) >= 1
