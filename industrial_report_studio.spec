# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec đóng gói Industrial Report Studio (PySide6/QML) thành .exe Windows."""

from pathlib import Path

ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "skills"), "skills"),
    (str(ROOT / "app" / "ui" / "qml"), "app/ui/qml"),
    (str(ROOT / "app" / "ui" / "assets"), "app/ui/assets"),
]

hiddenimports = [
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickControls2",
    "PySide6.QtSvg",
    "PIL",
    "PIL.Image",
    "sqlite3",
    "pptx",
    "pptx.chart.data",
    "pptx.dml.color",
    "pptx.enum.chart",
    "pptx.enum.shapes",
    "pptx.enum.text",
    "openpyxl",
    "docx",
    "pypdf",
    "httpx",
]

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["fastapi", "uvicorn", "starlette", "tkinter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="IndustrialReportStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="IndustrialReportStudio",
)
