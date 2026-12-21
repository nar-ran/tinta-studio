from pathlib import Path
import shutil
from typing import Optional
import shiboken6
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QSlider, QTextEdit, QListWidget, QListWidgetItem, QFileDialog,
    QMessageBox, QFrame, QProgressDialog, QButtonGroup
)
from PySide6.QtCore import Qt, Signal, QThreadPool, QSize, QRect, QPoint
from PySide6.QtGui import (
    QPixmap, QImage, QColor, QTextCharFormat, QTextBlockFormat, QTextCursor, QTextDocument,
    QPainter, QPen, QBrush, QPolygonF
)

from src.core.icon_manager import obtener_icono
from src.core.ocr_postprocess import postprocesar_ocr
from src.core.tareas_async import TareaRunnable
from src.core.theme_manager import obtener_estilo_dialogos, ThemeManager

# DECISIÓN: R3-20 — Soporta Tesseract 5 empaquetado en assets/ocr/tesseract/ (pytesseract) como motor
# preferido cuando está presente, y PP-OCRv5 latino en ONNX (medido al 100 % en R3-22) como motor
# local sin dependencias externas, con PP-OCRv3 latino como respaldo.
_DIR_OCR = Path(__file__).resolve().parent.parent.parent.parent / "assets" / "ocr"
_MODELO_LATIN_V5 = _DIR_OCR / "latin_PP-OCRv5_rec_infer.onnx"
_DICT_LATIN_V5 = _DIR_OCR / "latin_PP-OCRv5_dict.txt"
_MODELO_LATIN = _DIR_OCR / "latin_PP-OCRv3_rec_infer.onnx"
_DICT_LATIN = _DIR_OCR / "latin_dict.txt"
_TESSERACT_BUNDLED = _DIR_OCR / "tesseract" / "tesseract.exe"
_TESSDATA_BUNDLED = _DIR_OCR / "tesseract" / "tessdata"
_MOTORES_RAPIDOCR: dict[str, object] = {}


def _crear_decoder_con_chars(dict_path: Path):
    import numpy as np
    from rapidocr_onnxruntime.ch_ppocr_v3_rec.utils import CTCLabelDecode

    class _CTCLabelDecodeConChars(CTCLabelDecode):
        def __init__(self, character_dict_path: str):
            super().__init__(character_dict_path)
            self.ultima_conf_chars: list[list[float]] = []

        def decode(self, text_index, text_prob=None, is_remove_duplicate=False):
            result_list = []
            char_confs_batch: list[list[float]] = []
            ignored_tokens = self.get_ignored_tokens()
            for batch_idx in range(len(text_index)):
                char_list = []
                conf_list = []
                for idx in range(len(text_index[batch_idx])):
                    if text_index[batch_idx][idx] in ignored_tokens:
                        continue
                    if is_remove_duplicate and idx > 0 and text_index[batch_idx][idx - 1] == text_index[batch_idx][idx]:
                        continue
                    char_list.append(self.character[int(text_index[batch_idx][idx])])
                    conf_list.append(float(text_prob[batch_idx][idx]) if text_prob is not None else 1.0)
                text = "".join(char_list)
                char_confs_batch.append(conf_list)
                result_list.append((text, float(np.mean(conf_list + [1e-50]))))
            self.ultima_conf_chars.extend(char_confs_batch)
            return result_list

    return _CTCLabelDecodeConChars(str(dict_path))


def _configurar_umbrales_motor(motor) -> None:
    motor.text_score = 0.3
    det = getattr(motor, "text_detector", None)
    if det is not None:
        post = getattr(det, "postprocess_op", None)
        if post is not None:
            if hasattr(post, "box_thresh"):
                post.box_thresh = 0.3
            if hasattr(post, "unclip_ratio"):
                post.unclip_ratio = 1.8
        for op in (getattr(det, "preprocess_op", None) or []):
            if hasattr(op, "limit_side_len"):
                op.limit_type = "max"
                op.limit_side_len = 1800


def _obtener_motor_ocr(idioma: str = "spa"):
    clave = idioma or "spa"
    if clave not in _MOTORES_RAPIDOCR:
        from rapidocr_onnxruntime import RapidOCR
        if _MODELO_LATIN_V5.exists() and _DICT_LATIN_V5.exists():
            import onnxruntime as ort
            motor = RapidOCR()
            motor.text_recognizer.session.session = ort.InferenceSession(str(_MODELO_LATIN_V5))
            motor.text_recognizer.postprocess_op = _crear_decoder_con_chars(_DICT_LATIN_V5)
            _configurar_umbrales_motor(motor)
            _MOTORES_RAPIDOCR[clave] = motor
        elif _MODELO_LATIN.exists() and _DICT_LATIN.exists():
            motor = RapidOCR(
                rec_model_path=str(_MODELO_LATIN),
                rec_keys_path=str(_DICT_LATIN),
            )
            _configurar_umbrales_motor(motor)
            _MOTORES_RAPIDOCR[clave] = motor
        else:
            motor = RapidOCR()
            _configurar_umbrales_motor(motor)
            _MOTORES_RAPIDOCR[clave] = motor
    return _MOTORES_RAPIDOCR[clave]


def _unir_lineas_en_parrafos(resultado: list) -> str:
    """Une las líneas detectadas en párrafos continuos según separación vertical y puntuación."""
    if not resultado:
        return ""

    items = []
    for item in resultado:
        texto_linea = str(item[1] or "").strip()
        if not texto_linea:
            continue
        box = item[0] or [[0, 0], [100, 0], [100, 20], [0, 20]]
        ys = [pt[1] for pt in box]
        xs = [pt[0] for pt in box]
        top, bottom = min(ys), max(ys)
        left = min(xs)
        ancho = max(1.0, max(xs) - left)
        alto = max(8.0, bottom - top)
        items.append((top, bottom, alto, ancho, texto_linea, left))

    if not items:
        return ""

    altos = sorted(it[2] for it in items)
    alto_medio = altos[len(altos) // 2]
    items.sort(key=lambda it: (round(it[0] / max(1.0, alto_medio * 0.65)), it[5]))
    anchos = sorted(it[3] for it in items)
    ancho_ref = anchos[int(len(anchos) * 0.75)] if anchos else 100.0

    parrafos: list[str] = [items[0][4]]
    for prev, curr in zip(items, items[1:]):
        p_top, p_bot, _p_alto, p_ancho, p_txt, _p_left = prev
        c_top, _c_bot, _c_alto, _c_ancho, c_txt, _c_left = curr
        salto_vertical = c_top - p_bot
        misma_linea = abs(c_top - p_top) <= alto_medio * 0.5
        if misma_linea:
            parrafos[-1] = f"{parrafos[-1]} {c_txt}"
            continue
        fin_oracion = p_txt.endswith((".", "!", "?", "…"))
        linea_corta = p_ancho < ancho_ref * 0.72
        if salto_vertical > alto_medio * 1.3 or (fin_oracion and linea_corta):
            parrafos.append(c_txt)
        elif parrafos[-1].endswith("-") and len(parrafos[-1]) > 1:
            parrafos[-1] = parrafos[-1][:-1] + c_txt
        else:
            parrafos[-1] = f"{parrafos[-1]} {c_txt}"

    return "\n\n".join(parrafos)


def _resolver_ruta_tesseract() -> str | None:
    if _TESSERACT_BUNDLED.exists():
        return str(_TESSERACT_BUNDLED)
    return shutil.which("tesseract")


def _tesseract_disponible() -> bool:
    if _resolver_ruta_tesseract() is None:
        return False
    try:
        import pytesseract  # noqa: F401
        return True
    except ImportError:
        return False


def _binarizar_adaptativa_local(img_rgb):
    """Binarización adaptativa local (CLAHE + umbral adaptativo gaussiano) que conserva trazos claros a lápiz."""
    import cv2
    import numpy as np
    from PIL import Image

    arr = np.array(img_rgb)
    gris = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(12, 12)).apply(gris)
    ada = cv2.adaptiveThreshold(
        clahe, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 51, 15
    )
    return Image.fromarray(ada).convert("RGB")


def _ejecutar_rapidocr_en_imagen(motor, img_pil, lang: str, offset_xy: tuple[int, int] = (0, 0)) -> dict:
    import numpy as np

    dec = getattr(getattr(motor, "text_recognizer", None), "postprocess_op", None)
    if hasattr(dec, "ultima_conf_chars"):
        dec.ultima_conf_chars.clear()

    resultado, _ = motor(np.array(img_pil))
    char_confs_lista = list(getattr(dec, "ultima_conf_chars", []) or [])

    confs = []
    palabras_conf = []
    cajas_raw = []
    lineas_validas = 0
    ox, oy = offset_xy

    if resultado:
        for idx, item in enumerate(resultado):
            texto_linea = str(item[1] or "").strip()
            if not texto_linea:
                continue
            try:
                c_pct = round(float(item[2]) * 100.0, 1)
            except (TypeError, ValueError):
                c_pct = 0.0
            confs.append(c_pct)
            if sum(1 for ch in texto_linea if ch.isalnum()) >= 2:
                lineas_validas += 1

            char_confs = char_confs_lista[idx] if idx < len(char_confs_lista) else []
            raw_text = str(item[1] or "")
            pos_busq = 0
            for tok in texto_linea.split():
                idx_tok = raw_text.find(tok, pos_busq)
                if idx_tok >= 0 and len(char_confs) >= idx_tok + len(tok):
                    sub = char_confs[idx_tok : idx_tok + len(tok)]
                    min_pct = round(min(sub) * 100.0, 1) if sub else c_pct
                    pos_busq = idx_tok + len(tok)
                else:
                    min_pct = c_pct
                palabras_conf.append((tok, min_pct))

            box = item[0] or [[0, 0], [100, 0], [100, 20], [0, 20]]
            box_off = [[float(pt[0]) + ox, float(pt[1]) + oy] for pt in box]
            cajas_raw.append({"box": box_off, "texto": texto_linea, "conf": c_pct})

    texto_final = _unir_lineas_en_parrafos(resultado or [])
    conf_media = round(sum(confs) / len(confs), 1) if confs else 0.0
    post = postprocesar_ocr(texto_final, palabras_conf, idioma=lang)
    dudosas_set = {str(d.get("palabra", "")).lower() for d in post["bajas_detalle"]}
    dudosas_orig = {
        str(alt).lower()
        for d in post["bajas_detalle"]
        for alt in (d.get("alternativas") or [])
    }
    cajas = []
    for c in cajas_raw:
        toks = {t.strip(".,;:!?\"'()[]{}").lower() for t in c["texto"].split()}
        es_dudosa = c["conf"] < 60.0 or bool(toks & (dudosas_set | dudosas_orig))
        cajas.append({**c, "dudosa": es_dudosa})

    return {
        "texto": post["texto"],
        "confianza": conf_media,
        "bajas": post["bajas"],
        "bajas_detalle": post["bajas_detalle"],
        "cajas": cajas,
        "_lineas_validas": lineas_validas,
    }


def _ejecutar_ocr_local(
    ruta_imagen: str,
    idioma: str,
    umbral: int | str = -1,
    usar_tesseract: bool = False,
    region: tuple[int, int, int, int] | None = None,
) -> dict:
    import os
    from PIL import Image, ImageOps

    img = Image.open(ruta_imagen).convert("RGB")
    ox, oy = 0, 0
    if region is not None:
        x1, y1, x2, y2 = region
        x1 = max(0, min(img.width - 1, int(x1)))
        y1 = max(0, min(img.height - 1, int(y1)))
        x2 = max(x1 + 2, min(img.width, int(x2)))
        y2 = max(y1 + 2, min(img.height, int(y2)))
        img = img.crop((x1, y1, x2, y2))
        ox, oy = x1, y1

    lang = idioma or "spa"
    es_auto = umbral == "auto" or (isinstance(umbral, int) and umbral < 0)
    umbral_int = -1 if es_auto else int(umbral)

    if es_auto:
        img_proc = img
    elif umbral_int > 0:
        gris = ImageOps.autocontrast(img.convert("L"))
        binaria = gris.point(lambda p: 255 if p > umbral_int else 0)
        img_proc = binaria.convert("RGB")
    else:
        img_proc = img

    if usar_tesseract and _tesseract_disponible():
        try:
            import pytesseract
            ruta_tess = _resolver_ruta_tesseract()
            if ruta_tess:
                pytesseract.pytesseract.tesseract_cmd = ruta_tess
            if _TESSDATA_BUNDLED.exists():
                os.environ.setdefault("TESSDATA_PREFIX", str(_TESSDATA_BUNDLED))
            tess_img = _binarizar_adaptativa_local(img) if es_auto else img_proc
            datos = pytesseract.image_to_data(tess_img, lang=lang, output_type=pytesseract.Output.DICT)
            palabras = []
            confs = []
            palabras_conf = []
            for txt, conf in zip(datos.get("text", []), datos.get("conf", [])):
                t = str(txt or "").strip()
                if not t:
                    continue
                palabras.append(t)
                try:
                    c = max(0.0, float(conf))
                except (TypeError, ValueError):
                    c = 0.0
                confs.append(c)
                palabras_conf.append((t, c))
            texto_bruto = " ".join(palabras)
            conf_media = round(sum(confs) / len(confs), 1) if confs else 0.0
            post = postprocesar_ocr(texto_bruto, palabras_conf, idioma=lang)
            return {
                "texto": post["texto"],
                "confianza": conf_media,
                "bajas": post["bajas"],
                "bajas_detalle": post["bajas_detalle"],
                "cajas": [],
            }
        except Exception:
            pass

    motor = _obtener_motor_ocr(lang)
    if es_auto:
        res_orig = _ejecutar_rapidocr_en_imagen(motor, img, lang, (ox, oy))
        img_ada = _binarizar_adaptativa_local(img)
        res_ada = _ejecutar_rapidocr_en_imagen(motor, img_ada, lang, (ox, oy))
        punt_orig = res_orig["_lineas_validas"] * res_orig["confianza"]
        punt_ada = res_ada["_lineas_validas"] * res_ada["confianza"]
        elegido = res_ada if punt_ada > punt_orig else res_orig
        elegido.pop("_lineas_validas", None)
        return elegido

    res = _ejecutar_rapidocr_en_imagen(motor, img_proc, lang, (ox, oy))
    res.pop("_lineas_validas", None)
    return res


class _PreviewOCRLabel(QLabel):
    """Vista previa de imagen OCR con dibujo de cajas detectadas y selección de zona por arrastre."""

    zona_seleccionada = Signal(object)

    def __init__(self, texto_inicial: str = "", parent=None):
        super().__init__(texto_inicial, parent)
        self._pixmap_orig: QPixmap | None = None
        self._cajas: list[dict] = []
        self._img_size: tuple[int, int] = (0, 0)
        self._arrastrando = False
        self._pt_inicio: QPoint | None = None
        self._pt_fin: QPoint | None = None
        self._rect_imagen: tuple[int, int, int, int] | None = None
        self.setMouseTracking(True)

    def establecer_imagen(self, pixmap: QPixmap | None, img_w: int = 0, img_h: int = 0) -> None:
        self._pixmap_orig = pixmap
        self._img_size = (int(img_w), int(img_h)) if img_w and img_h else (
            (pixmap.width(), pixmap.height()) if pixmap is not None else (0, 0)
        )
        self.update()

    def establecer_cajas(self, cajas: list[dict]) -> None:
        self._cajas = list(cajas or [])
        self.update()

    def limpiar_zona(self) -> None:
        self._pt_inicio = None
        self._pt_fin = None
        self._rect_imagen = None
        self.zona_seleccionada.emit(None)
        self.update()

    def _rect_destino_pixmap(self) -> QRect | None:
        if self._pixmap_orig is None or self._pixmap_orig.isNull():
            return None
        esc = self._pixmap_orig.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        x = (self.width() - esc.width()) // 2
        y = (self.height() - esc.height()) // 2
        return QRect(x, y, esc.width(), esc.height())

    def _widget_a_imagen(self, pt: QPoint) -> tuple[int, int] | None:
        r = self._rect_destino_pixmap()
        iw, ih = self._img_size
        if r is None or iw <= 0 or ih <= 0 or r.width() <= 0 or r.height() <= 0:
            return None
        rx = max(0.0, min(1.0, (pt.x() - r.x()) / r.width()))
        ry = max(0.0, min(1.0, (pt.y() - r.y()) / r.height()))
        return int(round(rx * iw)), int(round(ry * ih))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._pixmap_orig is not None:
            self._arrastrando = True
            self._pt_inicio = event.position().toPoint()
            self._pt_fin = self._pt_inicio
            self._rect_imagen = None
            self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._arrastrando:
            self._pt_fin = event.position().toPoint()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._arrastrando:
            self._arrastrando = False
            self._pt_fin = event.position().toPoint()
            p1 = self._widget_a_imagen(self._pt_inicio) if self._pt_inicio else None
            p2 = self._widget_a_imagen(self._pt_fin) if self._pt_fin else None
            if p1 and p2:
                x1, x2 = min(p1[0], p2[0]), max(p1[0], p2[0])
                y1, y2 = min(p1[1], p2[1]), max(p1[1], p2[1])
                if (x2 - x1) >= 12 and (y2 - y1) >= 12:
                    self._rect_imagen = (x1, y1, x2, y2)
                    self.zona_seleccionada.emit(self._rect_imagen)
                else:
                    self._rect_imagen = None
                    self.zona_seleccionada.emit(None)
            self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        if self._pixmap_orig is None or self._pixmap_orig.isNull():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        dest = self._rect_destino_pixmap()
        if dest is not None:
            painter.drawPixmap(dest, self._pixmap_orig)
            iw, ih = self._img_size
            if iw > 0 and ih > 0:
                sx = dest.width() / iw
                sy = dest.height() / ih
                pal = ThemeManager.instancia().paleta_actual()
                c_ok = QColor(pal.get("blue", "#4E8EC9"))
                c_err = QColor(pal.get("red", "#E06C75"))
                for item in self._cajas:
                    pts = item.get("box") or []
                    if len(pts) < 4:
                        continue
                    es_dudosa = bool(item.get("dudosa"))
                    color = c_err if es_dudosa else c_ok
                    pen = QPen(color, 2 if es_dudosa else 1.5)
                    painter.setPen(pen)
                    fill = QColor(color)
                    fill.setAlpha(32 if es_dudosa else 16)
                    painter.setBrush(QBrush(fill))
                    poly = QPolygonF()
                    for pt in pts:
                        poly.append(QPoint(int(dest.x() + pt[0] * sx), int(dest.y() + pt[1] * sy)))
                    painter.drawPolygon(poly)

                # Rectángulo de selección de zona
                sel_rect = None
                if self._arrastrando and self._pt_inicio and self._pt_fin:
                    sel_rect = QRect(self._pt_inicio, self._pt_fin).normalized()
                elif self._rect_imagen is not None:
                    rx1, ry1, rx2, ry2 = self._rect_imagen
                    sel_rect = QRect(
                        int(dest.x() + rx1 * sx),
                        int(dest.y() + ry1 * sy),
                        max(1, int((rx2 - rx1) * sx)),
                        max(1, int((ry2 - ry1) * sy)),
                    )
                if sel_rect is not None and sel_rect.width() > 2 and sel_rect.height() > 2:
                    c_gold = QColor(pal.get("gold", "#C9A04F"))
                    pen_sel = QPen(c_gold, 2, Qt.PenStyle.DashLine)
                    painter.setPen(pen_sel)
                    fill_sel = QColor(c_gold)
                    fill_sel.setAlpha(40)
                    painter.setBrush(QBrush(fill_sel))
                    painter.drawRect(sel_rect)
        painter.end()


class OCRDialog(QDialog):
    """Pantalla 03 · Digitalización de cuadernos con OCR local."""

    texto_listo = Signal(str, str)  # (texto, destino: cursor | capitulo_nuevo | final_capitulo)

    def __init__(self, capitulo_ref: str = "", linea_cursor: int = 1, parent=None):
        super().__init__(parent)
        self.setObjectName("OCRDialog")
        self.setWindowTitle("Digitalizar cuaderno (OCR)")
        self.resize(980, 640)
        self.setMinimumSize(860, 560)
        self.setAcceptDrops(True)
        self.ruta_imagen: Optional[str] = None
        self._imagen_original = None
        self._capitulo_ref = capitulo_ref or "Cap. actual"
        self._linea_cursor = max(1, int(linea_cursor or 1))
        self._palabras_dudosas: list[dict] = []
        self._cajas_ocr: list[dict] = []
        self._zona_seleccionada: tuple[int, int, int, int] | None = None
        self._modo_umbral: str = "auto"

        self._inicializar_ui()
        self.setStyleSheet(obtener_estilo_dialogos(ThemeManager.instancia().tema_actual()))
        ThemeManager.instancia().tema_cambiado.connect(self._al_cambiar_tema)

    def _al_cambiar_tema(self, paleta: dict):
        self.setStyleSheet(obtener_estilo_dialogos(paleta.get("id", ThemeManager.instancia().tema_actual())))

    def _crear_segmentado(self, opciones: list[tuple[str, str]]) -> tuple[QFrame, QButtonGroup, dict[str, QPushButton]]:
        frame = QFrame()
        frame.setObjectName("seg_grupo")
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)
        grupo = QButtonGroup(frame)
        grupo.setExclusive(True)
        botones: dict[str, QPushButton] = {}
        for idx, (texto, val) in enumerate(opciones):
            btn = QPushButton(texto)
            btn.setProperty("seg_opcion", True)
            btn.setCheckable(True)
            btn.setFixedHeight(24)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if idx == 0:
                btn.setChecked(True)
            grupo.addButton(btn)
            lay.addWidget(btn)
            botones[val] = btn
        return frame, grupo, botones

    def _inicializar_ui(self):
        t = ThemeManager.instancia().paleta_actual()
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # Cabecera 44 px
        header = QFrame()
        header.setObjectName("ocr_header")
        header.setFixedHeight(44)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(18, 0, 18, 0)
        h_lay.setSpacing(10)
        lbl_ic = QLabel()
        lbl_ic.setPixmap(obtener_icono("ph.camera", color=t["gold"], tamano=16).pixmap(16, 16))
        h_lay.addWidget(lbl_ic)
        lbl_cab = QLabel("DIGITALIZACIÓN DE CUADERNOS FÍSICOS (OCR LOCAL)")
        lbl_cab.setObjectName("ocr_header_titulo")
        h_lay.addWidget(lbl_cab)
        h_lay.addStretch(1)
        raiz.addWidget(header)

        # Cuerpo en 2 columnas separadas por línea vertical
        cuerpo_frame = QFrame()
        cuerpo = QHBoxLayout(cuerpo_frame)
        cuerpo.setContentsMargins(20, 16, 20, 16)
        cuerpo.setSpacing(18)

        # --- Columna izquierda ---
        col_izq = QVBoxLayout()
        col_izq.setSpacing(10)

        hdr_izq = QHBoxLayout()
        lbl_s_izq = QLabel("IMAGEN ORIGINAL (MANUSCRITO)")
        lbl_s_izq.setObjectName("ocr_sec_titulo")
        hdr_izq.addWidget(lbl_s_izq)
        hdr_izq.addStretch(1)
        lbl_fmt = QLabel("JPG · PNG · TIFF")
        lbl_fmt.setObjectName("ocr_sec_meta")
        hdr_izq.addWidget(lbl_fmt)
        col_izq.addLayout(hdr_izq)

        self.lbl_preview = _PreviewOCRLabel(
            "Arrastra una foto aquí o pulsa «Cargar foto»\n(JPG, PNG, TIFF · Arrastra sobre la foto para seleccionar una zona)"
        )
        self.lbl_preview.setObjectName("ocr_preview")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumSize(360, 260)
        self.lbl_preview.zona_seleccionada.connect(self._on_zona_seleccionada)
        col_izq.addWidget(self.lbl_preview, 1)

        # Idioma del texto (selector segmentado + combo oculto por compatibilidad)
        fila_idioma = QHBoxLayout()
        fila_idioma.setSpacing(10)
        lbl_id_tit = QLabel("Idioma del texto:")
        lbl_id_tit.setObjectName("ocr_sec_meta")
        fila_idioma.addWidget(lbl_id_tit)

        seg_id, _grp_id, self._btns_idioma = self._crear_segmentado([("Español", "spa"), ("English", "eng")])
        fila_idioma.addWidget(seg_id)
        self.lbl_pista_idioma = QLabel("Conserva tildes, ñ y signos ¿ ¡")
        self.lbl_pista_idioma.setObjectName("ocr_pista_idioma_ok")
        fila_idioma.addWidget(self.lbl_pista_idioma, 1)
        col_izq.addLayout(fila_idioma)

        self.combo_idioma = QComboBox()
        self.combo_idioma.addItem("Español (spa)", "spa")
        self.combo_idioma.addItem("English (eng)", "eng")
        self.combo_idioma.hide()
        self._btns_idioma["spa"].clicked.connect(lambda: self._seleccionar_idioma("spa"))
        self._btns_idioma["eng"].clicked.connect(lambda: self._seleccionar_idioma("eng"))

        # Modo de umbral: Automático (por defecto), Sin binarizar o Ajuste manual
        fila_umbral = QHBoxLayout()
        fila_umbral.setSpacing(8)
        lbl_u = QLabel("Contraste:")
        lbl_u.setObjectName("ocr_sec_meta")
        fila_umbral.addWidget(lbl_u)
        seg_umbral, _grp_u, self._btns_umbral = self._crear_segmentado([
            ("Automático", "auto"),
            ("Sin binarizar", "0"),
            ("Manual", "manual"),
        ])
        fila_umbral.addWidget(seg_umbral)
        for modo_u, btn_u in self._btns_umbral.items():
            btn_u.clicked.connect(lambda _=False, m=modo_u: self._seleccionar_modo_umbral(m))

        self.slider_umbral = QSlider(Qt.Orientation.Horizontal)
        self.slider_umbral.setRange(0, 220)
        self.slider_umbral.setValue(0)
        self.slider_umbral.setEnabled(False)
        self.lbl_umbral_val = QLabel("Auto")
        self.lbl_umbral_val.setMinimumWidth(38)
        self.lbl_umbral_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider_umbral.valueChanged.connect(self._on_umbral_cambiado)
        fila_umbral.addWidget(self.slider_umbral, 1)
        fila_umbral.addWidget(self.lbl_umbral_val)
        col_izq.addLayout(fila_umbral)

        fila_acciones_izq = QHBoxLayout()
        fila_acciones_izq.setSpacing(8)
        btn_cargar = QPushButton("Cargar foto…")
        btn_cargar.setProperty("variante", "secundario")
        btn_cargar.setFixedHeight(34)
        btn_cargar.clicked.connect(self._cargar_foto)
        fila_acciones_izq.addWidget(btn_cargar)

        self.btn_reconocer = QPushButton("Escanear con OCR")
        self.btn_reconocer.setProperty("variante", "accion")
        self.btn_reconocer.setFixedHeight(34)
        self.btn_reconocer.setEnabled(False)
        self.btn_reconocer.clicked.connect(self._procesar_ocr)
        fila_acciones_izq.addWidget(self.btn_reconocer)

        self.btn_reconocer_zona = QPushButton("Reconocer esta zona")
        self.btn_reconocer_zona.setProperty("variante", "secundario")
        self.btn_reconocer_zona.setFixedHeight(34)
        self.btn_reconocer_zona.setEnabled(False)
        self.btn_reconocer_zona.clicked.connect(self._procesar_ocr_zona)
        fila_acciones_izq.addWidget(self.btn_reconocer_zona)

        lbl_async = QLabel("2.º plano")
        lbl_async.setObjectName("ocr_hint_async")
        fila_acciones_izq.addWidget(lbl_async)
        fila_acciones_izq.addStretch(1)
        col_izq.addLayout(fila_acciones_izq)

        self.lbl_expectativa = QLabel(
            "Funciona mejor con letra de imprenta clara y buena luz. Arrastra un recuadro sobre la foto si falta una línea."
        )
        self.lbl_expectativa.setObjectName("ocr_sec_meta")
        self.lbl_expectativa.setWordWrap(True)
        col_izq.addWidget(self.lbl_expectativa)
        cuerpo.addLayout(col_izq, 1)

        # Separador vertical
        sep_v = QFrame()
        sep_v.setObjectName("ocr_sep_v")
        cuerpo.addWidget(sep_v)

        # --- Columna derecha ---
        col_der = QVBoxLayout()
        col_der.setSpacing(10)

        hdr_der = QHBoxLayout()
        lbl_s_der = QLabel("TEXTO DIGITALIZADO (EDITABLE)")
        lbl_s_der.setObjectName("ocr_sec_titulo")
        hdr_der.addWidget(lbl_s_der)
        hdr_der.addStretch(1)
        self.lbl_confianza = QLabel("Confianza media: —")
        self.lbl_confianza.setObjectName("ocr_confianza_ok")
        hdr_der.addWidget(self.lbl_confianza)
        col_der.addLayout(hdr_der)

        self.txt_resultado = QTextEdit()
        self.txt_resultado.setObjectName("ocr_texto_papel")
        self.txt_resultado.setPlaceholderText("Aquí aparecerá el texto reconocido para que lo revises…")
        self._aplicar_formato_papel_ocr()
        col_der.addWidget(self.txt_resultado, 2)

        lbl_bajas_tit = QLabel("PALABRAS CON BAJA CONFIANZA")
        lbl_bajas_tit.setObjectName("ocr_sec_titulo")
        col_der.addWidget(lbl_bajas_tit)

        self.lista_bajas = QListWidget()
        self.lista_bajas.setObjectName("ocr_lista_bajas")
        self.lista_bajas.setFixedHeight(96)
        self.lista_bajas.setIconSize(QSize(14, 14))
        self.lista_bajas.itemClicked.connect(self._seleccionar_palabra_baja)
        col_der.addWidget(self.lista_bajas)

        fila_dest = QHBoxLayout()
        fila_dest.setSpacing(10)
        lbl_d_tit = QLabel("Dónde insertar:")
        lbl_d_tit.setObjectName("ocr_sec_meta")
        fila_dest.addWidget(lbl_d_tit)

        seg_dest, _grp_dest, self._btns_destino = self._crear_segmentado([
            ("En el cursor", "cursor"),
            ("Al final del capítulo", "final_capitulo"),
            ("Capítulo nuevo", "capitulo_nuevo"),
        ])
        fila_dest.addWidget(seg_dest)
        fila_dest.addStretch(1)
        col_der.addLayout(fila_dest)

        self.combo_destino = QComboBox()
        self.combo_destino.addItem("En el cursor", "cursor")
        self.combo_destino.addItem("Al final del capítulo", "final_capitulo")
        self.combo_destino.addItem("Capítulo nuevo", "capitulo_nuevo")
        self.combo_destino.hide()
        for val, btn in self._btns_destino.items():
            btn.clicked.connect(lambda _=False, v=val: self._seleccionar_destino(v))

        cuerpo.addLayout(col_der, 1)
        raiz.addWidget(cuerpo_frame, 1)

        # Pie del diálogo
        footer = QFrame()
        footer.setObjectName("ocr_footer")
        f_lay = QHBoxLayout(footer)
        f_lay.setContentsMargins(18, 12, 18, 12)
        f_lay.addStretch(1)
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setProperty("variante", "secundario")
        btn_cerrar.setFixedHeight(38)
        btn_cerrar.clicked.connect(self.reject)
        f_lay.addWidget(btn_cerrar)

        self.btn_insertar = QPushButton()
        self.btn_insertar.setProperty("variante", "exito")
        self.btn_insertar.setFixedHeight(38)
        self.btn_insertar.clicked.connect(self._insertar)
        f_lay.addWidget(self.btn_insertar)
        raiz.addWidget(footer)

        self._actualizar_texto_boton_insertar()

    def _seleccionar_idioma(self, codigo: str):
        idx = self.combo_idioma.findData(codigo)
        if idx >= 0:
            self.combo_idioma.setCurrentIndex(idx)
        if codigo == "eng":
            self.lbl_pista_idioma.setText("Modelo inglés: se perderán tildes, ñ y ¿ ¡")
            self.lbl_pista_idioma.setObjectName("ocr_pista_idioma_warn")
        else:
            self.lbl_pista_idioma.setText("Conserva tildes, ñ y signos ¿ ¡")
            self.lbl_pista_idioma.setObjectName("ocr_pista_idioma_ok")
        self.lbl_pista_idioma.style().unpolish(self.lbl_pista_idioma)
        self.lbl_pista_idioma.style().polish(self.lbl_pista_idioma)

    def _seleccionar_destino(self, destino: str):
        idx = self.combo_destino.findData(destino)
        if idx >= 0:
            self.combo_destino.setCurrentIndex(idx)
        self._actualizar_texto_boton_insertar()

    def _actualizar_texto_boton_insertar(self):
        dest = self.combo_destino.currentData()
        if dest == "cursor":
            self.btn_insertar.setText(f"Insertar en el cursor · {self._capitulo_ref}, línea {self._linea_cursor}")
        elif dest == "final_capitulo":
            self.btn_insertar.setText(f"Insertar al final de «{self._capitulo_ref}»")
        else:
            self.btn_insertar.setText("Insertar en capítulo nuevo")

    def _aplicar_formato_papel_ocr(self):
        cur = self.txt_resultado.textCursor()
        cur.select(QTextCursor.SelectionType.Document)
        bf = QTextBlockFormat()
        bf.setAlignment(Qt.AlignmentFlag.AlignJustify)
        bf.setLineHeight(185, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cur.mergeBlockFormat(bf)

    def _resaltar_dudosas_en_texto(self, bajas_detalle: list[dict]):
        self._palabras_dudosas = list(bajas_detalle or [])
        doc = self.txt_resultado.document()
        selecciones = []
        pal = ThemeManager.instancia().paleta_actual()
        c_red = QColor(pal.get("red", "#E06C75"))
        c_red_bg = QColor(c_red)
        c_red_bg.setAlpha(int(255 * 0.22))
        c_gold = QColor(pal.get("gold", "#C9A04F"))
        c_gold_bg = QColor(c_gold)
        c_gold_bg.setAlpha(int(255 * 0.35))
        for item in self._palabras_dudosas:
            palabra = str(item.get("palabra", "")).strip()
            conf = float(item.get("conf", 70))
            if not palabra:
                continue
            cur = doc.find(palabra, 0, QTextDocument.FindFlag.FindWholeWords)
            while not cur.isNull():
                extra = QTextEdit.ExtraSelection()
                extra.cursor = cur
                fmt = QTextCharFormat()
                if conf < 60:
                    fmt.setBackground(c_red_bg)
                    fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
                    fmt.setUnderlineColor(c_red)
                else:
                    fmt.setBackground(c_gold_bg)
                    fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
                    fmt.setUnderlineColor(c_gold)
                extra.format = fmt
                selecciones.append(extra)
                cur = doc.find(palabra, cur, QTextDocument.FindFlag.FindWholeWords)
        self.txt_resultado.setExtraSelections(selecciones)

    def _seleccionar_palabra_baja(self, item: QListWidgetItem):
        palabra = item.data(Qt.ItemDataRole.UserRole) or item.text().split(" ")[0]
        if not palabra:
            return
        cur = self.txt_resultado.document().find(str(palabra), 0, QTextDocument.FindFlag.FindWholeWords)
        if not cur.isNull():
            self.txt_resultado.setTextCursor(cur)
            self.txt_resultado.setFocus()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            self._establecer_imagen(urls[0].toLocalFile())

    def _cargar_foto(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen de cuaderno", "", "Imágenes (*.png *.jpg *.jpeg *.tif *.tiff)"
        )
        if ruta:
            self._establecer_imagen(ruta)

    def _establecer_imagen(self, ruta: str):
        p = Path(ruta)
        if not p.exists():
            return
        from PIL import Image
        self.ruta_imagen = str(p)
        self._cajas_ocr = []
        self._zona_seleccionada = None
        self.lbl_preview.establecer_cajas([])
        self.lbl_preview.limpiar_zona()
        try:
            self._imagen_original = Image.open(self.ruta_imagen).convert("RGB")
        except OSError:
            self._imagen_original = None
        self._actualizar_preview()
        self.btn_reconocer.setEnabled(True)

    def _seleccionar_modo_umbral(self, modo: str):
        self._modo_umbral = modo
        if modo == "auto":
            self.slider_umbral.setEnabled(False)
            self.lbl_umbral_val.setText("Auto")
        elif modo == "0":
            self.slider_umbral.setEnabled(False)
            self.slider_umbral.blockSignals(True)
            self.slider_umbral.setValue(0)
            self.slider_umbral.blockSignals(False)
            self.lbl_umbral_val.setText("0")
        else:
            self.slider_umbral.setEnabled(True)
            if self.slider_umbral.value() == 0:
                self.slider_umbral.blockSignals(True)
                self.slider_umbral.setValue(140)
                self.slider_umbral.blockSignals(False)
            self.lbl_umbral_val.setText(str(self.slider_umbral.value()))
        self._actualizar_preview()

    def _on_umbral_cambiado(self, valor: int):
        if valor > 0 and self._modo_umbral != "manual":
            self._modo_umbral = "manual"
            if "manual" in self._btns_umbral:
                self._btns_umbral["manual"].setChecked(True)
            self.slider_umbral.setEnabled(True)
        self.lbl_umbral_val.setText("Auto" if self._modo_umbral == "auto" else str(valor))
        self._actualizar_preview()

    def _umbral_actual_para_ocr(self) -> int | str:
        if self._modo_umbral == "auto":
            return "auto"
        if self._modo_umbral == "0":
            return 0
        return self.slider_umbral.value()

    def _on_zona_seleccionada(self, rect):
        self._zona_seleccionada = rect
        self.btn_reconocer_zona.setEnabled(bool(rect and self.ruta_imagen))

    def _actualizar_preview(self):
        if self._imagen_original is None:
            if self.ruta_imagen:
                pix = QPixmap.fromImage(QImage(self.ruta_imagen))
                if not pix.isNull():
                    self.lbl_preview.establecer_imagen(pix, pix.width(), pix.height())
            return
        from PIL import ImageOps
        img = self._imagen_original
        if self._modo_umbral == "manual" and self.slider_umbral.value() > 0:
            umbral = self.slider_umbral.value()
            gris = ImageOps.autocontrast(img.convert("L"))
            img = gris.point(lambda p: 255 if p > umbral else 0).convert("RGB")
        datos = img.tobytes("raw", "RGB")
        qimg = QImage(datos, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(qimg)
        if not pix.isNull():
            self.lbl_preview.establecer_imagen(pix, self._imagen_original.width, self._imagen_original.height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.ruta_imagen:
            self._actualizar_preview()

    def _procesar_ocr_zona(self):
        if self._zona_seleccionada:
            self._ejecutar_ocr_async(region=self._zona_seleccionada, anexar=True)

    def _procesar_ocr(self):
        self._ejecutar_ocr_async(region=None, anexar=False)

    def _ejecutar_ocr_async(self, region: tuple[int, int, int, int] | None = None, anexar: bool = False):
        if not self.ruta_imagen:
            return
        progreso = QProgressDialog("Reconociendo texto…", "Cancelar", 0, 0, self)
        progreso.setWindowModality(Qt.WindowModality.WindowModal)
        progreso.setMinimumDuration(0)
        progreso.show()
        self.btn_reconocer.setEnabled(False)
        self.btn_reconocer_zona.setEnabled(False)

        tarea = TareaRunnable(
            _ejecutar_ocr_local,
            self.ruta_imagen,
            self.combo_idioma.currentData(),
            self._umbral_actual_para_ocr(),
            True,
            region,
        )

        self._progreso_ocr = progreso
        self._ocr_anexar = anexar
        self._tarea_ocr = tarea
        progreso.canceled.connect(self._on_ocr_cancelado)
        tarea.signals.terminado.connect(self._on_ocr_ok, Qt.ConnectionType.QueuedConnection)
        tarea.signals.error.connect(self._on_ocr_err, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(tarea)

    def _on_ocr_cancelado(self) -> None:
        if getattr(self, "_tarea_ocr", None) is not None:
            self._tarea_ocr.cancelar()
        self.btn_reconocer.setEnabled(True)
        self.btn_reconocer_zona.setEnabled(bool(self._zona_seleccionada))

    def _on_ocr_ok(self, res: dict) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = getattr(self, "_tarea_ocr", None)
        if tarea is not None and tarea.cancelada:
            return
        self._tarea_ocr = None
        prog = getattr(self, "_progreso_ocr", None)
        if prog is not None and shiboken6.isValid(prog):
            prog.close()
        self.btn_reconocer.setEnabled(True)
        self.btn_reconocer_zona.setEnabled(bool(self._zona_seleccionada))

        anexar = bool(getattr(self, "_ocr_anexar", False))
        nuevo_txt = res.get("texto", "").strip()
        if anexar and self.txt_resultado.toPlainText().strip():
            if nuevo_txt:
                actual = self.txt_resultado.toPlainText().rstrip()
                self.txt_resultado.setPlainText(f"{actual}\n\n{nuevo_txt}")
            self._cajas_ocr.extend(res.get("cajas") or [])
        else:
            self.txt_resultado.setPlainText(nuevo_txt)
            self._cajas_ocr = list(res.get("cajas") or [])

        self.lbl_preview.establecer_cajas(self._cajas_ocr)
        self._aplicar_formato_papel_ocr()
        self.lbl_confianza.setText(f"Confianza media: {res.get('confianza', 0)} %")
        if not anexar:
            self.lista_bajas.clear()

        t = ThemeManager.instancia().paleta_actual()
        detalle = res.get("bajas_detalle") or []
        if not detalle:
            for raw in res.get("bajas", []):
                partes = str(raw).rsplit("(", 1)
                pal = partes[0].strip()
                pct = 65.0
                if len(partes) == 2:
                    try:
                        pct = float(partes[1].rstrip("%) "))
                    except ValueError:
                        pct = 65.0
                detalle.append({"palabra": pal, "conf": pct, "alternativas": []})

        combinado = (self._palabras_dudosas + detalle) if anexar else detalle
        self._resaltar_dudosas_en_texto(combinado)
        for item_d in detalle:
            pal = str(item_d.get("palabra", "")).strip()
            conf = float(item_d.get("conf", 70))
            alts = item_d.get("alternativas") or []
            alt_txt = f"  →  {', '.join(alts)}" if alts else ""
            txt = f"{pal}{alt_txt}  ({int(round(conf))} %)"
            li = QListWidgetItem(txt)
            li.setData(Qt.ItemDataRole.UserRole, pal)
            color_ic = t["red"] if conf < 60 else t["gold"]
            li.setIcon(obtener_icono("ph.warning", color=color_ic, tamano=14))
            self.lista_bajas.addItem(li)

    def _on_ocr_err(self, msg: str) -> None:
        if not shiboken6.isValid(self):
            return
        tarea = getattr(self, "_tarea_ocr", None)
        if tarea is not None and tarea.cancelada:
            return
        self._tarea_ocr = None
        prog = getattr(self, "_progreso_ocr", None)
        if prog is not None and shiboken6.isValid(prog):
            prog.close()
        self.btn_reconocer.setEnabled(True)
        self.btn_reconocer_zona.setEnabled(bool(self._zona_seleccionada))
        QMessageBox.information(self, "OCR local", msg)

    def _insertar(self):
        texto = self.txt_resultado.toPlainText().strip()
        if not texto:
            QMessageBox.warning(self, "OCR", "No hay texto para insertar.")
            return
        self.texto_listo.emit(texto, self.combo_destino.currentData())
        self.accept()
