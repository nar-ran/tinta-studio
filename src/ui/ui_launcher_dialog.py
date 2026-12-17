# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'launcher_dialog.ui'
##
## Created by: Qt User Interface Compiler version 6.11.2
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSizePolicy, QSpacerItem,
    QVBoxLayout, QWidget)

class Ui_LauncherDialog(object):
    def setupUi(self, LauncherDialog):
        if not LauncherDialog.objectName():
            LauncherDialog.setObjectName(u"LauncherDialog")
        LauncherDialog.resize(780, 520)
        LauncherDialog.setMinimumSize(QSize(760, 500))
        self.layout_principal = QVBoxLayout(LauncherDialog)
        self.layout_principal.setSpacing(0)
        self.layout_principal.setObjectName(u"layout_principal")
        self.layout_principal.setContentsMargins(0, 0, 0, 0)
        self.frame_header = QFrame(LauncherDialog)
        self.frame_header.setObjectName(u"frame_header")
        self.frame_header.setFrameShape(QFrame.Shape.NoFrame)
        self.layout_header = QVBoxLayout(self.frame_header)
        self.layout_header.setSpacing(6)
        self.layout_header.setObjectName(u"layout_header")
        self.layout_header.setContentsMargins(20, 24, 20, 18)
        self.label_logo = QLabel(self.frame_header)
        self.label_logo.setObjectName(u"label_logo")

        self.layout_header.addWidget(self.label_logo, 0, Qt.AlignmentFlag.AlignHCenter)

        self.label_lema = QLabel(self.frame_header)
        self.label_lema.setObjectName(u"label_lema")

        self.layout_header.addWidget(self.label_lema, 0, Qt.AlignmentFlag.AlignHCenter)


        self.layout_principal.addWidget(self.frame_header)

        self.frame_cuerpo = QFrame(LauncherDialog)
        self.frame_cuerpo.setObjectName(u"frame_cuerpo")
        self.frame_cuerpo.setFrameShape(QFrame.Shape.NoFrame)
        self.layout_columnas = QHBoxLayout(self.frame_cuerpo)
        self.layout_columnas.setSpacing(0)
        self.layout_columnas.setObjectName(u"layout_columnas")
        self.layout_columnas.setContentsMargins(0, 0, 0, 0)
        self.frame_recientes = QFrame(self.frame_cuerpo)
        self.frame_recientes.setObjectName(u"frame_recientes")
        self.frame_recientes.setFrameShape(QFrame.Shape.NoFrame)
        self.layout_recientes_col = QVBoxLayout(self.frame_recientes)
        self.layout_recientes_col.setSpacing(12)
        self.layout_recientes_col.setObjectName(u"layout_recientes_col")
        self.layout_recientes_col.setContentsMargins(26, 20, 24, 22)
        self.label_header_recientes = QLabel(self.frame_recientes)
        self.label_header_recientes.setObjectName(u"label_header_recientes")

        self.layout_recientes_col.addWidget(self.label_header_recientes)

        self.lista_recientes = QListWidget(self.frame_recientes)
        self.lista_recientes.setObjectName(u"lista_recientes")

        self.layout_recientes_col.addWidget(self.lista_recientes)

        self.btn_examinar = QPushButton(self.frame_recientes)
        self.btn_examinar.setObjectName(u"btn_examinar")

        self.layout_recientes_col.addWidget(self.btn_examinar)


        self.layout_columnas.addWidget(self.frame_recientes)

        self.frame_nuevo = QFrame(self.frame_cuerpo)
        self.frame_nuevo.setObjectName(u"frame_nuevo")
        self.frame_nuevo.setFrameShape(QFrame.Shape.NoFrame)
        self.layout_nuevo_col = QVBoxLayout(self.frame_nuevo)
        self.layout_nuevo_col.setSpacing(10)
        self.layout_nuevo_col.setObjectName(u"layout_nuevo_col")
        self.layout_nuevo_col.setContentsMargins(26, 20, 26, 22)
        self.label_header_nuevo = QLabel(self.frame_nuevo)
        self.label_header_nuevo.setObjectName(u"label_header_nuevo")

        self.layout_nuevo_col.addWidget(self.label_header_nuevo)

        self.label_titulo = QLabel(self.frame_nuevo)
        self.label_titulo.setObjectName(u"label_titulo")

        self.layout_nuevo_col.addWidget(self.label_titulo)

        self.input_titulo = QLineEdit(self.frame_nuevo)
        self.input_titulo.setObjectName(u"input_titulo")

        self.layout_nuevo_col.addWidget(self.input_titulo)

        self.label_genero = QLabel(self.frame_nuevo)
        self.label_genero.setObjectName(u"label_genero")

        self.layout_nuevo_col.addWidget(self.label_genero)

        self.combo_genero = QComboBox(self.frame_nuevo)
        self.combo_genero.setObjectName(u"combo_genero")

        self.layout_nuevo_col.addWidget(self.combo_genero)

        self.label_ruta = QLabel(self.frame_nuevo)
        self.label_ruta.setObjectName(u"label_ruta")

        self.layout_nuevo_col.addWidget(self.label_ruta)

        self.layout_ruta_fila = QHBoxLayout()
        self.layout_ruta_fila.setSpacing(6)
        self.layout_ruta_fila.setObjectName(u"layout_ruta_fila")
        self.input_ruta = QLineEdit(self.frame_nuevo)
        self.input_ruta.setObjectName(u"input_ruta")

        self.layout_ruta_fila.addWidget(self.input_ruta)

        self.btn_ruta = QPushButton(self.frame_nuevo)
        self.btn_ruta.setObjectName(u"btn_ruta")

        self.layout_ruta_fila.addWidget(self.btn_ruta)


        self.layout_nuevo_col.addLayout(self.layout_ruta_fila)

        self.spacer_nuevo = QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.layout_nuevo_col.addItem(self.spacer_nuevo)

        self.btn_crear = QPushButton(self.frame_nuevo)
        self.btn_crear.setObjectName(u"btn_crear")

        self.layout_nuevo_col.addWidget(self.btn_crear)


        self.layout_columnas.addWidget(self.frame_nuevo)


        self.layout_principal.addWidget(self.frame_cuerpo)


        self.retranslateUi(LauncherDialog)

        QMetaObject.connectSlotsByName(LauncherDialog)
    # setupUi

    def retranslateUi(self, LauncherDialog):
        LauncherDialog.setWindowTitle(QCoreApplication.translate("LauncherDialog", u"Tinta Studio", None))
        self.label_logo.setText(QCoreApplication.translate("LauncherDialog", u"TINTA STUDIO", None))
        self.label_lema.setText(QCoreApplication.translate("LauncherDialog", u"Un refugio para la creaci\u00f3n literaria", None))
        self.label_header_recientes.setText(QCoreApplication.translate("LauncherDialog", u"PROYECTOS RECIENTES", None))
        self.btn_examinar.setText(QCoreApplication.translate("LauncherDialog", u"Abrir otro archivo .tinta...", None))
        self.label_header_nuevo.setText(QCoreApplication.translate("LauncherDialog", u"NUEVO MANUSCRITO", None))
        self.label_titulo.setText(QCoreApplication.translate("LauncherDialog", u"T\u00edtulo de la obra", None))
        self.input_titulo.setPlaceholderText(QCoreApplication.translate("LauncherDialog", u"El Eco de los Mares", None))
        self.label_genero.setText(QCoreApplication.translate("LauncherDialog", u"G\u00e9nero literario", None))
        self.label_ruta.setText(QCoreApplication.translate("LauncherDialog", u"Ubicaci\u00f3n del archivo (.tinta)", None))
        self.input_ruta.setPlaceholderText(QCoreApplication.translate("LauncherDialog", u"Selecciona una carpeta...", None))
        self.btn_ruta.setText(QCoreApplication.translate("LauncherDialog", u"Buscar", None))
        self.btn_crear.setText(QCoreApplication.translate("LauncherDialog", u"Crear y comenzar a escribir", None))
    # retranslateUi

