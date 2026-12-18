from pathlib import Path
from typing import Optional
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QSlider, QTextEdit, QListWidget, QFileDialog,
    QMessageBox, QFrame, QProgressDialog
)
from PySide6.QtCore import Qt, Signal, QThreadPool
from PySide6.QtGui import QPixmap, QImage

from src.core.tareas_async import TareaRunnable
from src.core.theme_manager import obtener_estilo_dialogos, ThemeManager


_MOTOR_RAPIDOCR = None


def _obtener_motor_ocr():
    global _MOTOR_RAPIDOCR
    if _MOTOR_RAPIDOCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _MOTOR_RAPIDOCR = RapidOCR()
    return _MOTOR_RAPIDOCR


def _ejecutar_ocr_local(ruta_imagen: str, idioma: str, umbral: int) -> dict:
    import numpy as np
    from PIL import Image, ImageOps

    img = Image.open(ruta_imagen).convert("RGB")
    if umbral > 0:
        gris = ImageOps.autocontrast(img.convert("L"))
        binaria = gris.point(lambda p: 255 if p > umbral else 0)
        img_arr = np.array(binaria.convert("RGB"))
    else:
        img_arr = np.array(img)

    motor = _obtener_motor_ocr()
    resultado, _ = motor(img_arr)

    lineas = []
    confs = []
    bajas = []
    if resultado:
        for item in resultado:
            # item = [box, text, score]
            texto_linea = str(item[1] or "").strip()
            if not texto_linea:
                continue
            lineas.append(texto_linea)
            try:
                c_pct = round(float(item[2]) * 100.0, 1)
            except (TypeError, ValueError):
                c_pct = 0.0
            confs.append(c_pct)
            if c_pct < 65.0:
                bajas.append(f"{texto_linea} ({int(c_pct)}%)")

    texto_final = "\n".join(lineas)
    conf_media = round(sum(confs) / len(confs), 1) if confs else 0.0
    return {"texto": texto_final, "confianza": conf_media, "bajas": bajas[:20]}


class OCRDialog(QDialog):
    """Pantalla 03 · Digitalización de cuadernos con Tesseract OCR local."""

    texto_listo = Signal(str, str)  # (texto, destino: cursor | capitulo_nuevo | final_capitulo)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("OCRDialog")
        self.setWindowTitle("Digitalizar cuaderno (OCR)")
        self.setMinimumSize(820, 520)
        self.setAcceptDrops(True)
        self.ruta_imagen: Optional[str] = None
        self._imagen_original = None

        self._inicializar_ui()
        self.setStyleSheet(obtener_estilo_dialogos(ThemeManager.instancia().tema_actual()))

    def _inicializar_ui(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(16, 16, 16, 16)
        raiz.setSpacing(12)

        t = ThemeManager.instancia().paleta_actual()
        lbl_cabecera = QLabel("DIGITALIZACIÓN DE CUADERNOS FÍSICOS (OCR LOCAL)")
        lbl_cabecera.setStyleSheet(
            f"font-size: 11px; font-weight: 700; letter-spacing: 1px; color: {t['muted']};"
        )
        raiz.addWidget(lbl_cabecera)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(16)

        # Columna izquierda: Imagen y controles
        col_izq = QVBoxLayout()
        col_izq.setSpacing(8)

        self.lbl_preview = QLabel("Arrastra una foto aquí o pulsa «Cargar foto»\n(JPG, PNG, TIFF)")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumSize(340, 280)
        self.lbl_preview.setFrameShape(QFrame.Shape.StyledPanel)
        col_izq.addWidget(self.lbl_preview, 1)

        fila_img = QHBoxLayout()
        btn_cargar = QPushButton("Cargar foto…")
        btn_cargar.clicked.connect(self._cargar_foto)
        fila_img.addWidget(btn_cargar)

        self.combo_idioma = QComboBox()
        self.combo_idioma.addItem("Español (spa)", "spa")
        self.combo_idioma.addItem("English (eng)", "eng")
        fila_img.addWidget(self.combo_idioma)
        col_izq.addLayout(fila_img)

        fila_umbral = QHBoxLayout()
        fila_umbral.addWidget(QLabel("Contraste / umbral:"))
        self.slider_umbral = QSlider(Qt.Orientation.Horizontal)
        self.slider_umbral.setRange(0, 220)
        self.slider_umbral.setValue(140)
        self.lbl_umbral_val = QLabel("140")
        self.lbl_umbral_val.setMinimumWidth(28)
        self.lbl_umbral_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider_umbral.valueChanged.connect(self._on_umbral_cambiado)
        fila_umbral.addWidget(self.slider_umbral, 1)
        fila_umbral.addWidget(self.lbl_umbral_val)
        col_izq.addLayout(fila_umbral)

        self.btn_reconocer = QPushButton("Reconocer texto")
        self.btn_reconocer.setObjectName("btn_primario")
        self.btn_reconocer.setEnabled(False)
        self.btn_reconocer.clicked.connect(self._procesar_ocr)
        col_izq.addWidget(self.btn_reconocer)
        cuerpo.addLayout(col_izq, 1)

        # Columna derecha: Texto reconocido y confianza
        col_der = QVBoxLayout()
        col_der.setSpacing(8)

        self.lbl_confianza = QLabel("Confianza media: —")
        col_der.addWidget(self.lbl_confianza)

        self.txt_resultado = QTextEdit()
        self.txt_resultado.setPlaceholderText("Aquí aparecerá el texto reconocido para que lo revises…")
        col_der.addWidget(self.txt_resultado, 1)

        col_der.addWidget(QLabel("Palabras con baja confianza:"))
        self.lista_bajas = QListWidget()
        self.lista_bajas.setFixedHeight(90)
        col_der.addWidget(self.lista_bajas)

        fila_dest = QHBoxLayout()
        fila_dest.addWidget(QLabel("Dónde insertar:"))
        self.combo_destino = QComboBox()
        self.combo_destino.addItem("En el cursor", "cursor")
        self.combo_destino.addItem("Al final del capítulo", "final_capitulo")
        self.combo_destino.addItem("Capítulo nuevo", "capitulo_nuevo")
        fila_dest.addWidget(self.combo_destino, 1)
        col_der.addLayout(fila_dest)

        cuerpo.addLayout(col_der, 1)
        raiz.addLayout(cuerpo, 1)

        fila_btns = QHBoxLayout()
        fila_btns.addStretch(1)
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.reject)
        fila_btns.addWidget(btn_cerrar)

        self.btn_insertar = QPushButton("Insertar en manuscrito")
        self.btn_insertar.setObjectName("btn_primario")
        self.btn_insertar.clicked.connect(self._insertar)
        fila_btns.addWidget(self.btn_insertar)
        raiz.addLayout(fila_btns)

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
            self.lbl_confianza.setText(f"Confianza media: {res.get('confianza', 0)} %")
            self.lista_bajas.clear()
            for item in res.get("bajas", []):
                self.lista_bajas.addItem(item)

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
