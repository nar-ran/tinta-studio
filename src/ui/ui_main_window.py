# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
##
## Created by: Qt User Interface Compiler version 6.11.2
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QApplication, QMainWindow, QMenu, QMenuBar,
    QSizePolicy, QStatusBar, QWidget)

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1280, 800)
        self.actionNuevo_proyecto = QAction(MainWindow)
        self.actionNuevo_proyecto.setObjectName(u"actionNuevo_proyecto")
        self.actionAbrir_Proyecto = QAction(MainWindow)
        self.actionAbrir_Proyecto.setObjectName(u"actionAbrir_Proyecto")
        self.actionGuardar = QAction(MainWindow)
        self.actionGuardar.setObjectName(u"actionGuardar")
        self.actionSalir = QAction(MainWindow)
        self.actionSalir.setObjectName(u"actionSalir")
        self.actionModo_Zen = QAction(MainWindow)
        self.actionModo_Zen.setObjectName(u"actionModo_Zen")
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        MainWindow.setCentralWidget(self.centralwidget)
        self.menubar = QMenuBar(MainWindow)
        self.menubar.setObjectName(u"menubar")
        self.menubar.setGeometry(QRect(0, 0, 1280, 33))
        self.menu_Archivo = QMenu(self.menubar)
        self.menu_Archivo.setObjectName(u"menu_Archivo")
        self.menu_Editar = QMenu(self.menubar)
        self.menu_Editar.setObjectName(u"menu_Editar")
        self.menu_Ver = QMenu(self.menubar)
        self.menu_Ver.setObjectName(u"menu_Ver")
        self.menu_insertar = QMenu(self.menubar)
        self.menu_insertar.setObjectName(u"menu_insertar")
        self.menu_Formato = QMenu(self.menubar)
        self.menu_Formato.setObjectName(u"menu_Formato")
        self.menu_Herramientas = QMenu(self.menubar)
        self.menu_Herramientas.setObjectName(u"menu_Herramientas")
        self.menu_Ayuda = QMenu(self.menubar)
        self.menu_Ayuda.setObjectName(u"menu_Ayuda")
        MainWindow.setMenuBar(self.menubar)
        self.statusbar = QStatusBar(MainWindow)
        self.statusbar.setObjectName(u"statusbar")
        MainWindow.setStatusBar(self.statusbar)

        self.menubar.addAction(self.menu_Archivo.menuAction())
        self.menubar.addAction(self.menu_Editar.menuAction())
        self.menubar.addAction(self.menu_Ver.menuAction())
        self.menubar.addAction(self.menu_insertar.menuAction())
        self.menubar.addAction(self.menu_Formato.menuAction())
        self.menubar.addAction(self.menu_Herramientas.menuAction())
        self.menubar.addAction(self.menu_Ayuda.menuAction())
        self.menu_Archivo.addAction(self.actionNuevo_proyecto)
        self.menu_Archivo.addAction(self.actionAbrir_Proyecto)
        self.menu_Archivo.addSeparator()
        self.menu_Archivo.addAction(self.actionGuardar)
        self.menu_Archivo.addSeparator()
        self.menu_Archivo.addAction(self.actionSalir)
        self.menu_Ver.addAction(self.actionModo_Zen)

        self.retranslateUi(MainWindow)

        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"Tinta Studio", None))
        self.actionNuevo_proyecto.setText(QCoreApplication.translate("MainWindow", u"Nuevo Proyecto", None))
#if QT_CONFIG(shortcut)
        self.actionNuevo_proyecto.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+N", None))
#endif // QT_CONFIG(shortcut)
        self.actionAbrir_Proyecto.setText(QCoreApplication.translate("MainWindow", u"Abrir Proyecto", None))
#if QT_CONFIG(shortcut)
        self.actionAbrir_Proyecto.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+O", None))
#endif // QT_CONFIG(shortcut)
        self.actionGuardar.setText(QCoreApplication.translate("MainWindow", u"Guardar", None))
#if QT_CONFIG(shortcut)
        self.actionGuardar.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+S", None))
#endif // QT_CONFIG(shortcut)
        self.actionSalir.setText(QCoreApplication.translate("MainWindow", u"Salir", None))
#if QT_CONFIG(shortcut)
        self.actionSalir.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+Q", None))
#endif // QT_CONFIG(shortcut)
        self.actionModo_Zen.setText(QCoreApplication.translate("MainWindow", u"Modo Zen / Pantalla Completa", None))
#if QT_CONFIG(shortcut)
        self.actionModo_Zen.setShortcut(QCoreApplication.translate("MainWindow", u"F11", None))
#endif // QT_CONFIG(shortcut)
        self.menu_Archivo.setTitle(QCoreApplication.translate("MainWindow", u"&Archivo", None))
        self.menu_Editar.setTitle(QCoreApplication.translate("MainWindow", u"&Editar", None))
        self.menu_Ver.setTitle(QCoreApplication.translate("MainWindow", u"&Ver", None))
        self.menu_insertar.setTitle(QCoreApplication.translate("MainWindow", u"&Insertar", None))
        self.menu_Formato.setTitle(QCoreApplication.translate("MainWindow", u"&Formato", None))
        self.menu_Herramientas.setTitle(QCoreApplication.translate("MainWindow", u"&Herramientas", None))
        self.menu_Ayuda.setTitle(QCoreApplication.translate("MainWindow", u"&Ayuda", None))
    # retranslateUi

