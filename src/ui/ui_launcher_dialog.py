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
    QListWidgetItem, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget)

class Ui_LauncheDialog(object):
    def setupUi(self, LauncheDialog):
        if not LauncheDialog.objectName():
            LauncheDialog.setObjectName(u"LauncheDialog")
        LauncheDialog.resize(754, 456)
        self.horizontalLayout = QHBoxLayout(LauncheDialog)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.layout_recientes = QHBoxLayout()
        self.layout_recientes.setObjectName(u"layout_recientes")
        self.frame_recientes = QFrame(LauncheDialog)
        self.frame_recientes.setObjectName(u"frame_recientes")
        self.frame_recientes.setFrameShape(QFrame.Shape.StyledPanel)
        self.frame_recientes.setFrameShadow(QFrame.Shadow.Raised)
        self.verticalLayout = QVBoxLayout(self.frame_recientes)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.label = QLabel(self.frame_recientes)
        self.label.setObjectName(u"label")
        self.label.setWordWrap(False)

        self.verticalLayout.addWidget(self.label)

        self.lista_recientes = QListWidget(self.frame_recientes)
        self.lista_recientes.setObjectName(u"lista_recientes")

        self.verticalLayout.addWidget(self.lista_recientes)

        self.btn_examinar = QPushButton(self.frame_recientes)
        self.btn_examinar.setObjectName(u"btn_examinar")

        self.verticalLayout.addWidget(self.btn_examinar)


        self.layout_recientes.addWidget(self.frame_recientes)


        self.horizontalLayout.addLayout(self.layout_recientes)

        self.layout_nuevo = QHBoxLayout()
        self.layout_nuevo.setObjectName(u"layout_nuevo")
        self.frame_nuevo = QFrame(LauncheDialog)
        self.frame_nuevo.setObjectName(u"frame_nuevo")
        self.frame_nuevo.setFrameShape(QFrame.Shape.StyledPanel)
        self.frame_nuevo.setFrameShadow(QFrame.Shadow.Raised)
        self.verticalLayout_2 = QVBoxLayout(self.frame_nuevo)
        self.verticalLayout_2.setObjectName(u"verticalLayout_2")
        self.label_2 = QLabel(self.frame_nuevo)
        self.label_2.setObjectName(u"label_2")

        self.verticalLayout_2.addWidget(self.label_2)

        self.label_3 = QLabel(self.frame_nuevo)
        self.label_3.setObjectName(u"label_3")

        self.verticalLayout_2.addWidget(self.label_3)

        self.input_titulo = QLineEdit(self.frame_nuevo)
        self.input_titulo.setObjectName(u"input_titulo")

        self.verticalLayout_2.addWidget(self.input_titulo)

        self.label_4 = QLabel(self.frame_nuevo)
        self.label_4.setObjectName(u"label_4")

        self.verticalLayout_2.addWidget(self.label_4)

        self.combo_genero = QComboBox(self.frame_nuevo)
        self.combo_genero.setObjectName(u"combo_genero")

        self.verticalLayout_2.addWidget(self.combo_genero)

        self.label_5 = QLabel(self.frame_nuevo)
        self.label_5.setObjectName(u"label_5")

        self.verticalLayout_2.addWidget(self.label_5)

        self.input_ruta = QLineEdit(self.frame_nuevo)
        self.input_ruta.setObjectName(u"input_ruta")

        self.verticalLayout_2.addWidget(self.input_ruta)

        self.btn_crear = QPushButton(self.frame_nuevo)
        self.btn_crear.setObjectName(u"btn_crear")

        self.verticalLayout_2.addWidget(self.btn_crear)

        self.btn_ruta = QPushButton(self.frame_nuevo)
        self.btn_ruta.setObjectName(u"btn_ruta")

        self.verticalLayout_2.addWidget(self.btn_ruta)


        self.layout_nuevo.addWidget(self.frame_nuevo)


        self.horizontalLayout.addLayout(self.layout_nuevo)


        self.retranslateUi(LauncheDialog)

        QMetaObject.connectSlotsByName(LauncheDialog)
    # setupUi

    def retranslateUi(self, LauncheDialog):
        LauncheDialog.setWindowTitle(QCoreApplication.translate("LauncheDialog", u"Dialog", None))
        self.label.setText(QCoreApplication.translate("LauncheDialog", u"PROYECTOS RECIENTES", None))
        self.btn_examinar.setText(QCoreApplication.translate("LauncheDialog", u"Abrir otro proyecto .tinta", None))
        self.label_2.setText(QCoreApplication.translate("LauncheDialog", u"NUEVO MANUSCRITO", None))
        self.label_3.setText(QCoreApplication.translate("LauncheDialog", u"Titulo de la obra", None))
        self.label_4.setText(QCoreApplication.translate("LauncheDialog", u"G\u00e9nero literario", None))
        self.label_5.setText(QCoreApplication.translate("LauncheDialog", u"Ubicaci\u00f3n del archivo (.tinta)", None))
        self.btn_crear.setText(QCoreApplication.translate("LauncheDialog", u"Crear y comenzar a escribir", None))
        self.btn_ruta.setText(QCoreApplication.translate("LauncheDialog", u"Buscar", None))
    # retranslateUi

