from pathlib import Path
import shutil
from typing import Optional
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QSlider, QTextEdit, QListWidget, QListWidgetItem, QFileDialog,
    QMessageBox, QFrame, QProgressDialog, QButtonGroup
)
from PySide6.QtCore import Qt, Signal, QThreadPool, QSize
from PySide6.QtGui import (
    QPixmap, QImage, QColor, QTextCharFormat, QTextBlockFormat, QTextCursor, QTextDocument
)

from src.core.icon_manager import obtener_icono
from src.core.ocr_postprocess import postprocesar_ocr_espanol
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


def _obtener_motor_ocr(idioma: str = "spa"):
    clave = idioma or "spa"
    if clave not in _MOTORES_RAPIDOCR:
        from rapidocr_onnxruntime import RapidOCR
        if _MODELO_LATIN_V5.exists() and _DICT_LATIN_V5.exists():
            import onnxruntime as ort
            from rapidocr_onnxruntime.ch_ppocr_v3_rec.utils import CTCLabelDecode
            motor = RapidOCR()
            motor.text_recognizer.session.session = ort.InferenceSession(str(_MODELO_LATIN_V5))
            motor.text_recognizer.postprocess_op = CTCLabelDecode(str(_DICT_LATIN_V5))
            _MOTORES_RAPIDOCR[clave] = motor
        elif _MODELO_LATIN.exists() and _DICT_LATIN.exists():
            _MOTORES_RAPIDOCR[clave] = RapidOCR(
                rec_model_path=str(_MODELO_LATIN),
                rec_keys_path=str(_DICT_LATIN),
            )
        else:
            _MOTORES_RAPIDOCR[clave] = RapidOCR()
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


def _ejecutar_ocr_local(ruta_imagen: str, idioma: str, umbral: int, usar_tesseract: bool = True) -> dict:
    import os
    import numpy as np
    from PIL import Image, ImageOps

    img = Image.open(ruta_imagen).convert("RGB")
    if umbral > 0:
        gris = ImageOps.autocontrast(img.convert("L"))
        binaria = gris.point(lambda p: 255 if p > umbral else 0)
        img_proc = binaria.convert("RGB")
    else:
        img_proc = img

    lang = idioma or "spa"
    if usar_tesseract and _tesseract_disponible():
        try:
            import pytesseract
            ruta_tess = _resolver_ruta_tesseract()
            if ruta_tess:
                pytesseract.pytesseract.tesseract_cmd = ruta_tess
            if _TESSDATA_BUNDLED.exists():
                os.environ.setdefault("TESSDATA_PREFIX", str(_TESSDATA_BUNDLED))
            datos = pytesseract.image_to_data(img_proc, lang=lang, output_type=pytesseract.Output.DICT)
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
            if lang == "spa":
                post = postprocesar_ocr_espanol(texto_bruto, palabras_conf)
                return {
                    "texto": post["texto"],
                    "confianza": conf_media,
                    "bajas": post["bajas"],
                    "bajas_detalle": post["bajas_detalle"],
                }
            bajas = [f"{t} ({int(c)}%)" for t, c in palabras_conf if c < 75.0]
            return {"texto": texto_bruto, "confianza": conf_media, "bajas": bajas[:25], "bajas_detalle": []}
        except Exception:
            pass

    img_arr = np.array(img_proc)
    motor = _obtener_motor_ocr(lang)
    resultado, _ = motor(img_arr)

    confs = []
    palabras_conf = []
    if resultado:
        for item in resultado:
            texto_linea = str(item[1] or "").strip()
            if not texto_linea:
                continue
            try:
                c_pct = round(float(item[2]) * 100.0, 1)
            except (TypeError, ValueError):
                c_pct = 0.0
            confs.append(c_pct)
            for tok in texto_linea.split():
                palabras_conf.append((tok, c_pct))

    texto_final = _unir_lineas_en_parrafos(resultado or [])
    conf_media = round(sum(confs) / len(confs), 1) if confs else 0.0
    if lang == "spa":
        post = postprocesar_ocr_espanol(texto_final, palabras_conf)
        return {
            "texto": post["texto"],
            "confianza": conf_media,
            "bajas": post["bajas"],
            "bajas_detalle": post["bajas_detalle"],
        }
    bajas = [f"{t} ({int(c)}%)" for t, c in palabras_conf if c < 75.0]
    return {"texto": texto_final, "confianza": conf_media, "bajas": bajas[:25], "bajas_detalle": []}


class OCRDialog(QDialog):
    """Pantalla 03 · Digitalización de cuadernos con OCR local."""

    texto_listo = Signal(str, str)  # (texto, destino: cursor | capitulo_nuevo | final_capitulo)

    def __init__(self, capitulo_ref: str = "", linea_cursor: int = 1, parent=None):
        super().__init__(parent)
        self.setObjectName("OCRDialog")
        self.setWindowTitle("Digitalizar cuaderno (OCR)")
        self.resize(980, 620)
        self.setMinimumSize(860, 540)
        self.setAcceptDrops(True)
        self.ruta_imagen: Optional[str] = None
        self._imagen_original = None
        self._capitulo_ref = capitulo_ref or "Cap. actual"
        self._linea_cursor = max(1, int(linea_cursor or 1))
        self._palabras_dudosas: list[dict] = []

        self._inicializar_ui()
        self.setStyleSheet(obtener_estilo_dialogos(ThemeManager.instancia().tema_actual()))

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

        self.lbl_preview = QLabel("Arrastra una foto aquí o pulsa «Cargar foto»\n(JPG, PNG, TIFF)")
        self.lbl_preview.setObjectName("ocr_preview")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumSize(360, 260)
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

        # Slider umbral adaptativo
        fila_umbral = QHBoxLayout()
        lbl_u = QLabel("Contraste / umbral adaptativo (binarizar):")
        lbl_u.setObjectName("ocr_sec_meta")
        fila_umbral.addWidget(lbl_u)
        self.slider_umbral = QSlider(Qt.Orientation.Horizontal)
        self.slider_umbral.setRange(0, 220)
        self.slider_umbral.setValue(140)
        self.lbl_umbral_val = QLabel("140")
        self.lbl_umbral_val.setMinimumWidth(30)
        self.lbl_umbral_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider_umbral.valueChanged.connect(self._on_umbral_cambiado)
        fila_umbral.addWidget(self.slider_umbral, 1)
        fila_umbral.addWidget(self.lbl_umbral_val)
        col_izq.addLayout(fila_umbral)

        fila_acciones_izq = QHBoxLayout()
        fila_acciones_izq.setSpacing(10)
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

        lbl_async = QLabel("Procesado en segundo plano")
        lbl_async.setObjectName("ocr_hint_async")
        fila_acciones_izq.addWidget(lbl_async)
        fila_acciones_izq.addStretch(1)
        col_izq.addLayout(fila_acciones_izq)

        self.lbl_expectativa = QLabel(
            "Funciona mejor con letra de imprenta clara y buena luz. Revisa siempre las palabras marcadas."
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
                    fmt.setBackground(QColor(224, 108, 117, int(255 * 0.22)))
                    fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
                    fmt.setUnderlineColor(QColor("#E06C75"))
                else:
                    fmt.setBackground(QColor(229, 192, 123, int(255 * 0.35)))
                    fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
                    fmt.setUnderlineColor(QColor("#C9A04F"))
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
        try:
            self._imagen_original = Image.open(self.ruta_imagen).convert("RGB")
        except OSError:
            self._imagen_original = None
        self._actualizar_preview()
        self.btn_reconocer.setEnabled(True)

    def _on_umbral_cambiado(self, valor: int):
        self.lbl_umbral_val.setText(str(valor))
        self._actualizar_preview()

    def _actualizar_preview(self):
        if self._imagen_original is None:
            if self.ruta_imagen:
                pix = QPixmap.fromImage(QImage(self.ruta_imagen))
                if not pix.isNull():
                    self.lbl_preview.setPixmap(
                        pix.scaled(
                            self.lbl_preview.size(),
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
            return
        from PIL import ImageOps
        umbral = self.slider_umbral.value()
        img = self._imagen_original
        if umbral > 0:
            gris = ImageOps.autocontrast(img.convert("L"))
            img = gris.point(lambda p: 255 if p > umbral else 0).convert("RGB")
        datos = img.tobytes("raw", "RGB")
        qimg = QImage(datos, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888).copy()
        pix = QPixmap.fromImage(qimg)
        if not pix.isNull():
            self.lbl_preview.setPixmap(
                pix.scaled(
                    self.lbl_preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.ruta_imagen:
            self._actualizar_preview()

    def _procesar_ocr(self):
        if not self.ruta_imagen:
            return
        progreso = QProgressDialog("Reconociendo texto…", "Cancelar", 0, 0, self)
        progreso.setWindowModality(Qt.WindowModality.WindowModal)
        progreso.setMinimumDuration(0)
        progreso.show()
        self.btn_reconocer.setEnabled(False)

        tarea = TareaRunnable(
            _ejecutar_ocr_local,
            self.ruta_imagen,
            self.combo_idioma.currentData(),
            self.slider_umbral.value(),
        )

        def on_ok(res: dict):
            progreso.close()
            self.btn_reconocer.setEnabled(True)
            self.txt_resultado.setPlainText(res.get("texto", ""))
            self._aplicar_formato_papel_ocr()
            self.lbl_confianza.setText(f"Confianza media: {res.get('confianza', 0)} %")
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

            self._resaltar_dudosas_en_texto(detalle)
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

        def on_err(msg: str):
            progreso.close()
            self.btn_reconocer.setEnabled(True)
            QMessageBox.information(self, "OCR local", msg)

        progreso.canceled.connect(lambda: setattr(tarea, "cancelada", True))
        tarea.signals.terminado.connect(on_ok)
        tarea.signals.error.connect(on_err)
        self._tarea_ocr = tarea
        QThreadPool.globalInstance().start(tarea)

    def _insertar(self):
        texto = self.txt_resultado.toPlainText().strip()
        if not texto:
            QMessageBox.warning(self, "OCR", "No hay texto para insertar.")
            return
        self.texto_listo.emit(texto, self.combo_destino.currentData())
        self.accept()
