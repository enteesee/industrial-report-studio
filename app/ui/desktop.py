"""Khởi chạy ứng dụng desktop PySide6 + Qt Quick/QML (Be Vietnam Pro + Inter + JetBrains Mono đóng gói kèm OFL + Lucide SVG)."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtSvg import QSvgRenderer

from app.ui.bridge import StudioBridge

UI_SANS_FALLBACKS = ("Be Vietnam Pro", "Inter", "IBM Plex Sans", "Segoe UI", "DejaVu Sans", "Liberation Sans")
UI_MONO_FALLBACKS = ("JetBrains Mono", "IBM Plex Mono", "Consolas", "DejaVu Sans Mono", "Liberation Mono")

# Ánh xạ tên icon ngắn gọn trong QML sang tên tệp SVG Lucide chuẩn
ICON_NAME_ALIASES: dict[str, str] = {
    "edit": "pencil",
    "file": "file-text",
    "chat": "message-square-text",
    "globe": "globe",
    "translate": "languages",
    "slide": "presentation",
    "chart": "chart-column",
    "image": "image",
    "code": "code-xml",
    "play": "play",
    "stop": "square",
    "save": "save",
    "folder": "folder",
    "export": "download",
    "import": "upload",
    "undo": "undo-2",
    "redo": "redo-2",
    "sun": "sun",
    "moon": "moon",
    "plus": "plus",
    "minus": "minus",
    "trash": "x",
    "layers": "layers",
    "skills": "layers",
    "sliders": "sliders-horizontal",
    "settings": "sliders-horizontal",
    "gear": "settings",
    "history": "clock",
    "panel": "panel-right",
    "lock": "lock",
    "check": "check",
    "x": "x",
    "chevron-down": "chevron-down",
    "chevron-right": "chevron-right",
    "chevron-left": "chevron-left",
    "palette": "palette",
    "grid": "layout-grid",
    "diff": "git-compare",
    "ok": "circle-check",
    "shield": "shield-check",
    "copy": "copy",
    "refresh": "refresh-cw",
    "send": "send",
    "terminal": "terminal",
    "help": "circle-help",
}

_HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")


def get_qml_dir() -> Path:
    """Tìm thư mục QML tương thích cả khi chạy từ source lẫn khi đóng gói PyInstaller."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "app" / "ui" / "qml"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "qml"


def get_assets_dir() -> Path:
    """Tìm thư mục assets (fonts + Lucide SVG icons) tương thích cả source lẫn PyInstaller."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "app" / "ui" / "assets"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "assets"


def register_bundled_fonts() -> list[str]:
    """Nạp toàn bộ font TTF đóng gói (Be Vietnam Pro + Inter + JetBrains Mono) vào QFontDatabase, trả về danh sách family đã nạp."""
    fonts_dir = get_assets_dir() / "fonts"
    loaded_families: list[str] = []
    if not fonts_dir.exists():
        return loaded_families
    for ttf_path in sorted(fonts_dir.glob("*.ttf")):
        try:
            fid = QFontDatabase.addApplicationFont(str(ttf_path))
            if fid != -1:
                for fam in QFontDatabase.applicationFontFamilies(fid):
                    if fam not in loaded_families:
                        loaded_families.append(fam)
        except Exception:
            continue
    return loaded_families


def resolve_available_font(candidates: tuple[str, ...], default: str) -> str:
    """Chọn font ưu tiên đã nạp hoặc đã cài trên máy kèm fallback rõ hỗ trợ tiếng Việt."""
    try:
        families = set(QFontDatabase.families())
        for name in candidates:
            if name in families:
                return name
    except Exception:
        pass
    return default


class LucideIconProvider(QQuickImageProvider):
    """Cung cấp icon SVG Lucide đơn sắc nét mảnh cho QML qua `image://lucide/<name>?color=#HEX&sw=1.75`."""

    def __init__(self, icons_dir: Path) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._icons_dir = icons_dir
        self._svg_cache: dict[str, str] = {}

    def _read_svg(self, icon_name: str) -> Optional[str]:
        clean = re.sub(r"[^a-zA-Z0-9_-]", "", icon_name).lower()
        target = ICON_NAME_ALIASES.get(clean, clean)
        if target in self._svg_cache:
            return self._svg_cache[target]
        svg_path = self._icons_dir / f"{target}.svg"
        if not svg_path.exists():
            svg_path = self._icons_dir / "file-text.svg"
            if not svg_path.exists():
                return None
        try:
            content = svg_path.read_text(encoding="utf-8")
            self._svg_cache[target] = content
            return content
        except OSError:
            return None

    def requestImage(self, id: str, size: QSize, requestedSize: QSize) -> QImage:  # noqa: N802
        if "?" in id:
            name_part, query_part = id.split("?", 1)
            params = parse_qs(query_part)
        else:
            name_part, params = id, {}

        raw_color = (params.get("color", ["#CBD5E1"])[0] or "#CBD5E1").strip()
        if not _HEX_RE.match(raw_color):
            raw_color = "#CBD5E1"
        if not raw_color.startswith("#"):
            raw_color = "#" + raw_color

        raw_sw = (params.get("sw", ["1.75"])[0] or "1.75").strip()
        try:
            stroke_w = max(1.0, min(2.5, float(raw_sw)))
        except ValueError:
            stroke_w = 1.75

        w = requestedSize.width() if requestedSize.width() > 0 else 32
        h = requestedSize.height() if requestedSize.height() > 0 else 32
        render_w = max(16, min(128, w))
        render_h = max(16, min(128, h))

        img = QImage(render_w, render_h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)

        svg_text = self._read_svg(name_part)
        if not svg_text:
            return img

        tinted = svg_text.replace('stroke="currentColor"', f'stroke="{raw_color}"')
        tinted = re.sub(r'stroke-width="[0-9.]+"', f'stroke-width="{stroke_w:.2f}"', tinted)

        renderer = QSvgRenderer(QByteArray(tinted.encode("utf-8")))
        if renderer.isValid():
            painter = QPainter(img)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            renderer.render(painter, QRectF(0.0, 0.0, float(render_w), float(render_h)))
            painter.end()
        return img


def create_desktop_engine(
    bridge: Optional[StudioBridge] = None,
) -> tuple[QQmlApplicationEngine, StudioBridge]:
    """Khởi tạo QQmlApplicationEngine gắn `studio` context, font Inter/JetBrains Mono và provider Lucide SVG."""
    QQuickStyle.setStyle("Basic")
    register_bundled_fonts()

    studio = bridge or StudioBridge()
    ui_sans = resolve_available_font(UI_SANS_FALLBACKS, "DejaVu Sans")
    ui_mono = resolve_available_font(UI_MONO_FALLBACKS, "DejaVu Sans Mono")
    studio.setResolvedFonts(ui_sans, ui_mono)

    engine = QQmlApplicationEngine()
    assets_dir = get_assets_dir()
    engine.addImageProvider("lucide", LucideIconProvider(assets_dir / "icons"))
    engine.rootContext().setContextProperty("studio", studio)
    engine.rootContext().setContextProperty(
        "bundledFontsUrl", QUrl.fromLocalFile(str(assets_dir / "fonts")).toString()
    )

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
    register_bundled_fonts()
    ui_sans = resolve_available_font(UI_SANS_FALLBACKS, "DejaVu Sans")
    app.setFont(QFont(ui_sans, 10))

    engine, studio = create_desktop_engine()
    app.aboutToQuit.connect(lambda: studio.saveCurrentProject(True))
    return app.exec()
