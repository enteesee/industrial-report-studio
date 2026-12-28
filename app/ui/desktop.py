"""Khởi chạy ứng dụng desktop PySide6 + Qt Quick/QML (Inter/IBM Plex Sans + JetBrains/IBM Plex Mono fallback)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from app.ui.bridge import StudioBridge

UI_SANS_FALLBACKS = ("Inter", "IBM Plex Sans", "Segoe UI", "DejaVu Sans", "Liberation Sans")
UI_MONO_FALLBACKS = ("JetBrains Mono", "IBM Plex Mono", "Consolas", "DejaVu Sans Mono", "Liberation Mono")


def resolve_available_font(candidates: tuple[str, ...], default: str) -> str:
    """Chọn font ưu tiên đã cài trên máy (Inter / IBM Plex Sans; JetBrains Mono / IBM Plex Mono) kèm fallback rõ."""
    try:
        families = set(QFontDatabase.families())
        for name in candidates:
            if name in families:
                return name
    except Exception:
        pass
    return default


def get_qml_dir() -> Path:
    """Tìm thư mục QML tương thích cả khi chạy từ source lẫn khi đóng gói PyInstaller."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "app" / "ui" / "qml"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "qml"


def create_desktop_engine(
    bridge: Optional[StudioBridge] = None,
) -> tuple[QQmlApplicationEngine, StudioBridge]:
    """Khởi tạo QQmlApplicationEngine gắn `studio` context property và nạp Main.qml."""
    QQuickStyle.setStyle("Basic")
    studio = bridge or StudioBridge()
    ui_sans = resolve_available_font(UI_SANS_FALLBACKS, "DejaVu Sans")
    ui_mono = resolve_available_font(UI_MONO_FALLBACKS, "DejaVu Sans Mono")
    studio.setResolvedFonts(ui_sans, ui_mono)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("studio", studio)

    qml_dir = get_qml_dir()
    engine.addImportPath(str(qml_dir))
    main_qml = qml_dir / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(main_qml)))
    if not engine.rootObjects():
        raise RuntimeError(f"Không thể nạp giao diện QML tại: {main_qml}")
    return engine, studio


def run_desktop_app(argv: Optional[list[str]] = None) -> int:
    """Điểm chạy chính của app desktop Industrial Report Studio."""
    args = argv if argv is not None else sys.argv
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen" and "QT_QUICK_BACKEND" not in os.environ:
        os.environ["QT_QUICK_BACKEND"] = "software"

    app = QGuiApplication(args)
    app.setApplicationName("Industrial Report Studio")
    app.setOrganizationName("IndustrialReportStudio")
    ui_sans = resolve_available_font(UI_SANS_FALLBACKS, "DejaVu Sans")
    app.setFont(QFont(ui_sans, 10))

    engine, studio = create_desktop_engine()
    app.aboutToQuit.connect(lambda: studio.saveCurrentProject(True))
    return app.exec()
