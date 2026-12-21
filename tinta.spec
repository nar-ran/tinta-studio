# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("assets", "assets"),
    ("locales", "locales"),
    ("licenses", "licenses"),
    ("docs/manual", "docs/manual"),
    ("LICENSE", "."),
]
datas += collect_data_files("rapidocr_onnxruntime")
datas += collect_data_files("qtawesome")

hiddenimports = [
    "PySide6.QtSvg",
    "onnxruntime",
    "pyclipper",
    "shapely.geometry",
    "cv2",
] + collect_submodules("rapidocr_onnxruntime")

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "scipy",
        "pandas",
        "matplotlib",
        "IPython",
        "tkinter",
        "PySide6.QtQuick",
        "PySide6.QtQml",
        "PySide6.QtQuickWidgets",
        "PySide6.QtDataVisualization",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.QtVirtualKeyboard",
        "PySide6.QtCharts",
        "PySide6.QtMultimedia",
        "PySide6.QtWebEngineCore",
        "PySide6.Qt3DCore",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Tinta Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/icons/app.ico",
    version="version_info.txt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Tinta Studio",
)
