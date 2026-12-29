"""Bộ máy đồ họa nâng cao + WYSIWYG một nguồn dựng duy nhất.

Luật cứng (user chốt 29/12/2026): live view thế nào, xuất PPTX y hệt.
Cách thực thi: mọi slide đồ họa được biên dịch thành MỘT "scene" duy nhất —
danh sách primitive (hình khối / đường nối / chữ / biểu tượng) với tọa độ,
màu, font, cỡ chữ và thứ tự lớp cố định trên canvas chuẩn 1600x900.
Live view QML, renderer PNG kiểm chứng và renderer PPTX native đều đọc
đúng scene này, không nơi nào tự vẽ lại theo cách riêng.

AI (Designer) có 2 cách ra đồ họa:
1. `graphic_spec`: {kind, ...dữ liệu} — generator tất định dựng scene đẹp
   (cover_art / system_diagram / process_flow / donut_infographic /
   bar_infographic / cross_section / timeline_graphic / kiến trúc đa lĩnh vực:
   ai_architecture / optical_system / software_architecture /
   electrical_control / mechanical_system / production_line / org_chart /
   data_flow / architecture_diagram).
2. `graphics`: ĐÃ ĐÓNG BĂNG (template-first 29/12/2026) — model không còn
   sinh primitive tự do; chỉ còn khối người dùng tự thêm trên live view.

Font: chỉ dùng font cơ bản Windows có sẵn (Calibri/Arial/Times New
Roman/Consolas/Courier New/Segoe UI/Tahoma/Verdana), KHÔNG nhúng font
vào PPTX (nhúng gây lỗi 'Cannot be installed' trên máy công ty). Font lạ
được ánh xạ về font Windows an toàn ở CẢ preview lẫn PPTX và ghi rõ
`font_substituted`, để hai phía không bao giờ lệch mặt chữ.
"""

from __future__ import annotations

import copy
import io
import math
import re
from pathlib import Path
from typing import Any, Optional

CANVAS_W = 1600.0
CANVAS_H = 900.0
# Canvas chuẩn ứng với slide 13.333 x 7.5 inch -> 120 px/inch.
PX_PER_INCH = 120.0
PT_TO_PX = CANVAS_W / (13.333 * 72.0)  # ~1.6667

from app.fonts import WINDOWS_SAFE_FONTS, safe_font

BUNDLED_FONTS = WINDOWS_SAFE_FONTS  # tên cũ giữ tương thích; nay là font Windows an toàn
DEFAULT_FONT = "Calibri"
DEFAULT_MONO_FONT = "Consolas"

PRIMITIVE_TYPES = (
    "rect", "round_rect", "ellipse", "triangle", "diamond", "hexagon",
    "pentagon", "chevron", "arrow", "donut", "pie", "line", "connector",
    "polyline", "polygon", "text", "icon", "chart", "table",
)

GRAPHIC_KINDS = (
    "cover_art", "system_diagram", "process_flow", "donut_infographic",
    "bar_infographic", "cross_section", "timeline_graphic",
    # Sơ đồ kiến trúc đa lĩnh vực: khối/biểu tượng/đường nối dùng chung,
    # AI ghép theo lĩnh vực thay vì khóa cứng một mẫu.
    "architecture_diagram", "ai_architecture", "optical_system",
    "software_architecture", "electrical_control", "mechanical_system",
    "production_line", "org_chart", "data_flow",
    # Sơ đồ code: thuật toán/tuần tự/lớp/trạng thái/dữ liệu/gọi hàm/cây thư mục/lỗi.
    "code_flowchart", "sequence_diagram", "class_diagram", "state_diagram",
    "erd_diagram", "call_graph", "folder_tree", "error_flow",
)

# Lĩnh vực -> (kicker mặc định, hướng xếp vùng)
ARCHITECTURE_DOMAINS = {
    "architecture_diagram": ("Sơ đồ kiến trúc", "columns"),
    "ai_architecture": ("Kiến trúc AI", "columns"),
    "software_architecture": ("Kiến trúc phần mềm", "columns"),
    "electrical_control": ("Điện & điều khiển", "columns"),
    "mechanical_system": ("Hệ cơ khí", "columns"),
    "production_line": ("Dây chuyền sản xuất", "columns"),
    "org_chart": ("Sơ đồ tổ chức", "rows"),
    "data_flow": ("Luồng dữ liệu", "columns"),
    "call_graph": ("Đồ thị gọi hàm / phụ thuộc module", "columns"),
}

# Kiểu luồng -> (màu, nét, nhãn chú giải). Một bộ dùng chung mọi lĩnh vực:
# dữ liệu/tín hiệu/ánh sáng/điện/vật liệu/phản hồi nhìn là phân biệt được.
FLOW_STYLES = {
    "data": ("$accent", "solid", "Dữ liệu"),
    "signal": ("$accent2", "dash", "Tín hiệu"),
    "light": ("#D97706", "solid", "Ánh sáng"),
    "power": ("#B91C1C", "solid", "Điện / công suất"),
    "material": ("#2E6B4E", "solid", "Vật liệu"),
    "feedback": ("$muted", "dash", "Phản hồi"),
    "control": ("$accent2", "solid", "Điều khiển"),
}

# Biểu tượng vector nét đơn sắc, viewBox 0..24, mỗi icon là list polyline.
ICON_PATHS: dict[str, list[list[tuple[float, float]]]] = {
    "gauge": [[(4, 18), (4, 12), (12, 4), (20, 12), (20, 18)], [(12, 14), (16, 8)]],
    "gear": [[(12, 3), (14, 6), (18, 5), (19, 9), (22, 11), (20, 14), (21, 18), (17, 19), (15, 22), (12, 20), (9, 22), (7, 19), (3, 18), (4, 14), (2, 11), (5, 9), (6, 5), (10, 6), (12, 3)]],
    "factory": [[(3, 21), (3, 10), (9, 14), (9, 10), (15, 14), (15, 6), (19, 6), (19, 21), (3, 21)]],
    "bolt": [[(13, 2), (5, 13), (11, 13), (9, 22), (19, 10), (13, 10), (13, 2)]],
    "shield": [[(12, 3), (19, 5), (19, 11), (12, 21), (5, 11), (5, 5), (12, 3)], [(9, 11), (11, 14), (15, 8)]],
    "check": [[(4, 13), (10, 19), (20, 5)]],
    "warning": [[(12, 3), (22, 20), (2, 20), (12, 3)], [(12, 10), (12, 15)]],
    "chart": [[(4, 20), (20, 20)], [(7, 20), (7, 12)], [(12, 20), (12, 6)], [(17, 20), (17, 9)]],
    "wrench": [[(14, 4), (17, 7), (14, 10), (7, 17), (4, 20), (7, 17), (14, 10)], [(14, 4), (20, 4), (20, 10)]],
    "sensor": [[(12, 12), (12, 21)], [(7, 8), (12, 4), (17, 8)], [(4, 12), (12, 6), (20, 12)]],
    "motor": [[(4, 8), (16, 8), (16, 18), (4, 18), (4, 8)], [(16, 11), (21, 11), (21, 15), (16, 15)], [(7, 18), (7, 21)], [(13, 18), (13, 21)]],
    "valve": [[(4, 7), (12, 13), (4, 19), (4, 7)], [(20, 7), (12, 13), (20, 19), (20, 7)], [(12, 13), (12, 5)], [(8, 5), (16, 5)]],
    "thermo": [[(10, 4), (14, 4), (14, 14), (16, 17), (12, 21), (8, 17), (10, 14), (10, 4)]],
    "press": [[(5, 3), (19, 3), (19, 7), (5, 7), (5, 3)], [(12, 7), (12, 13)], [(7, 13), (17, 13), (17, 16), (7, 16), (7, 13)], [(4, 20), (20, 20)]],
    "drop": [[(12, 3), (18, 12), (16, 18), (12, 20), (8, 18), (6, 12), (12, 3)]],
    "clock": [[(12, 4), (12, 12), (17, 15)]],
    "brain": [[(8, 5), (5, 8), (5, 13), (8, 16), (8, 20), (12, 20), (12, 4), (8, 5)], [(16, 5), (19, 8), (19, 13), (16, 16), (16, 20), (12, 20)], [(8, 10), (11, 10)], [(13, 14), (16, 14)]],
    "cpu": [[(7, 7), (17, 7), (17, 17), (7, 17), (7, 7)], [(10, 10), (14, 10), (14, 14), (10, 14), (10, 10)], [(9, 4), (9, 7)], [(15, 4), (15, 7)], [(9, 17), (9, 20)], [(15, 17), (15, 20)], [(4, 9), (7, 9)], [(4, 15), (7, 15)], [(17, 9), (20, 9)], [(17, 15), (20, 15)]],
    "database": [[(5, 5), (19, 5), (19, 19), (5, 19), (5, 5)], [(5, 5), (8, 3), (16, 3), (19, 5)], [(5, 12), (19, 12)]],
    "cloud": [[(7, 19), (17, 19), (20, 15), (18, 11), (14, 11), (12, 7), (8, 8), (6, 12), (4, 15), (7, 19)]],
    "user": [[(12, 5), (15, 8), (12, 11), (9, 8), (12, 5)], [(5, 20), (7, 15), (17, 15), (19, 20)]],
    "api": [[(8, 6), (4, 12), (8, 18)], [(16, 6), (20, 12), (16, 18)], [(13, 5), (11, 19)]],
    "queue": [[(4, 6), (10, 6), (10, 12), (4, 12), (4, 6)], [(11, 6), (17, 6), (17, 12), (11, 12), (11, 6)], [(7, 15), (20, 15)], [(16, 11), (20, 15), (16, 19)]],
    "server": [[(5, 4), (19, 4), (19, 10), (5, 10), (5, 4)], [(5, 14), (19, 14), (19, 20), (5, 20), (5, 14)], [(8, 7), (9, 7)], [(8, 17), (9, 17)]],
    "network": [[(12, 5), (12, 10)], [(6, 19), (6, 14), (18, 14), (18, 19)], [(12, 10), (12, 14)], [(9, 3), (15, 3), (15, 7), (9, 7), (9, 3)]],
    "code": [[(8, 7), (4, 12), (8, 17)], [(16, 7), (20, 12), (16, 17)]],
    "lens": [[(12, 3), (16, 8), (16, 16), (12, 21), (8, 16), (8, 8), (12, 3)], [(12, 6), (12, 18)]],
    "mirror": [[(6, 20), (18, 4)], [(9, 20), (13, 15)], [(14, 20), (18, 15)], [(4, 12), (10, 12)], [(14, 8), (20, 4)]],
    "light": [[(12, 3), (12, 7)], [(5, 6), (8, 9)], [(19, 6), (16, 9)], [(9, 21), (15, 21)], [(10, 17), (14, 17)], [(8, 13), (10, 17), (14, 17), (16, 13), (14, 9), (10, 9), (8, 13)]],
    "camera": [[(4, 8), (20, 8), (20, 19), (4, 19), (4, 8)], [(9, 8), (11, 5), (15, 5), (17, 8)], [(12, 11), (15, 14), (12, 17), (9, 14), (12, 11)]],
    "eye": [[(3, 12), (8, 6), (16, 6), (21, 12), (16, 18), (8, 18), (3, 12)], [(12, 9), (15, 12), (12, 15), (9, 12), (12, 9)]],
    "switch": [[(5, 18), (15, 7)], [(5, 21), (5, 18)], [(15, 4), (18, 7), (15, 10), (12, 7), (15, 4)], [(19, 18), (19, 21)]],
    "plc": [[(4, 5), (20, 5), (20, 19), (4, 19), (4, 5)], [(7, 9), (10, 9)], [(13, 9), (16, 9)], [(7, 14), (17, 14)]],
    "box": [[(4, 8), (12, 4), (20, 8), (20, 17), (12, 21), (4, 17), (4, 8)], [(4, 8), (12, 12), (20, 8)], [(12, 12), (12, 21)]],
    "doc": [[(7, 3), (15, 3), (19, 7), (19, 21), (7, 21), (7, 3)], [(15, 3), (15, 7), (19, 7)], [(10, 12), (16, 12)], [(10, 16), (16, 16)]],
    "search": [[(10, 4), (16, 10), (10, 16), (4, 10), (10, 4)], [(15, 15), (20, 20)]],
    "chat": [[(4, 5), (20, 5), (20, 16), (12, 16), (7, 20), (7, 16), (4, 16), (4, 5)]],
    "conveyor": [[(3, 16), (21, 16)], [(6, 13), (8, 16), (6, 19), (4, 16), (6, 13)], [(12, 13), (14, 16), (12, 19), (10, 16), (12, 13)], [(18, 13), (20, 16), (18, 19), (16, 16), (18, 13)], [(7, 10), (11, 10), (11, 13), (7, 13), (7, 10)]],
    "robot": [[(7, 9), (17, 9), (17, 17), (7, 17), (7, 9)], [(12, 9), (12, 5)], [(9, 13), (10, 13)], [(14, 13), (15, 13)], [(9, 20), (15, 20)]],
    "people": [[(8, 5), (11, 8), (8, 11), (5, 8), (8, 5)], [(16, 5), (19, 8), (16, 11), (13, 8), (16, 5)], [(3, 20), (5, 15), (11, 15), (13, 20)], [(13, 20), (15, 15), (19, 15), (21, 20)]],
}

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _num(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _color(v: Any, theme: dict[str, Any], default: str = "#000000") -> str:
    """Màu hex hoặc token theme dạng $accent/$text/$surface/$bg/$muted/$border/$accent2."""
    s = str(v or "").strip()
    tokens = {
        "$bg": theme.get("bg_color"), "$surface": theme.get("surface_color"),
        "$surface_alt": theme.get("surface_alt_color"), "$text": theme.get("text_color"),
        "$muted": theme.get("muted_color"), "$accent": theme.get("accent_color"),
        "$accent2": theme.get("accent_secondary") or theme.get("accent_color"),
        "$border": theme.get("border_color"),
    }
    if s in tokens and tokens[s]:
        s = str(tokens[s])
    if s.lower() == "none" or s == "":
        return ""
    return s.upper() if _HEX_RE.match(s) else default


def _font(v: Any, role: str = "sans") -> tuple[str, bool]:
    # Chỉ font Windows an toàn, không nhúng font: font lạ ánh xạ về font
    # an toàn gần nhất ở cả live view lẫn PPTX.
    return safe_font(v or (DEFAULT_MONO_FONT if role == "mono" else DEFAULT_FONT), role)


def normalize_primitive(raw: Any, theme: dict[str, Any], idx: int) -> Optional[dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    ptype = str(raw.get("type") or "").strip().lower()
    if ptype not in PRIMITIVE_TYPES:
        return None
    p: dict[str, Any] = {
        "id": str(raw.get("id") or f"g{idx}"),
        "type": ptype,
        "x": _num(raw.get("x")), "y": _num(raw.get("y")),
        "w": max(1.0, _num(raw.get("w"), 100.0)), "h": max(1.0, _num(raw.get("h"), 60.0)),
        "fill": _color(raw.get("fill"), theme, ""),
        "line": _color(raw.get("line"), theme, ""),
        "line_width": max(0.0, min(12.0, _num(raw.get("line_width"), 1.0))),
        "alpha": max(0.05, min(1.0, _num(raw.get("alpha"), 1.0))),
        "rotation": _num(raw.get("rotation")) % 360.0,
        "z": int(_num(raw.get("z"), idx)),
        "dash": str(raw.get("dash") or "solid").lower() if str(raw.get("dash") or "solid").lower() in ("solid", "dash", "dot") else "solid",
    }
    if ptype == "round_rect":
        p["radius"] = max(0.0, min(80.0, _num(raw.get("radius"), 14.0)))
    if ptype in ("line", "connector", "polyline", "polygon"):
        pts = []
        for pt in raw.get("points") or []:
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                pts.append([_num(pt[0]), _num(pt[1])])
            elif isinstance(pt, dict):
                pts.append([_num(pt.get("x")), _num(pt.get("y"))])
        if ptype == "line" and len(pts) < 2:
            pts = [[p["x"], p["y"]], [p["x"] + p["w"], p["y"] + p["h"]]]
        if len(pts) < 2:
            return None
        p["points"] = pts
        xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
        p["x"], p["y"] = min(xs), min(ys)
        p["w"], p["h"] = max(1.0, max(xs) - min(xs)), max(1.0, max(ys) - min(ys))
        p["arrow_start"] = bool(raw.get("arrow_start"))
        p["arrow_end"] = bool(raw.get("arrow_end", ptype == "connector"))
        if not p["line"]:
            p["line"] = _color("$accent", theme)
    if ptype in ("pie", "donut"):
        p["start_angle"] = _num(raw.get("start_angle"), -90.0)
        p["sweep_angle"] = max(1.0, min(360.0, _num(raw.get("sweep_angle"), 90.0)))
        if ptype == "donut":
            p["hole_ratio"] = max(0.2, min(0.85, _num(raw.get("hole_ratio"), 0.58)))
    if ptype == "icon":
        name = str(raw.get("name") or "gauge").strip().lower()
        p["name"] = name if name in ICON_PATHS else "gauge"
        p["paths"] = [[list(pt) for pt in path] for path in ICON_PATHS[p["name"]]]
        if not p["line"]:
            p["line"] = _color("$accent", theme)
    if ptype == "chart":
        chart = raw.get("chart") if isinstance(raw.get("chart"), dict) else {}
        p["chart"] = {
            "type": str(chart.get("type") or "column").lower(),
            "categories": [str(c) for c in (chart.get("categories") or [])][:8],
            "series": [{"name": str(sr.get("name") or f"Chuỗi {i+1}"),
                        "values": [_num(v) for v in (sr.get("values") or [])][:8]}
                       for i, sr in enumerate(chart.get("series") or []) if isinstance(sr, dict)][:4],
            "palette": [str(c) for c in (chart.get("palette") or theme.get("chart_palette") or [])][:6],
            "font": _font(theme.get("font_family"))[0], "font_size": 11.0,
            "text_color": _color("$text", theme), "muted_color": _color("$muted", theme),
        }
    if ptype == "table":
        p["headers"] = [str(v) for v in (raw.get("headers") or [])][:8]
        p["rows"] = [[str(c) for c in r][:8] for r in (raw.get("rows") or []) if isinstance(r, (list, tuple))][:8]
        p["highlight_rows"] = [int(i) for i in (raw.get("highlight_rows") or []) if isinstance(i, (int, float))]
        p["header_fill"] = _color(raw.get("header_fill") or "$accent2", theme)
        p["surface"] = _color("$surface", theme); p["surface_alt"] = _color("$surface_alt", theme)
        p["text_color"] = _color("$text", theme); p["border_color"] = _color("$border", theme)
        p["font"] = _font(theme.get("font_family"))[0]
        p["font_size"] = 13.0
    if ptype == "text" or str(raw.get("text") or "").strip():
        raw_font = str(raw.get("font") or "").strip()
        if raw_font in ("JetBrains Mono", "Consolas", "$mono"):
            raw_font = str(theme.get("mono_font") or "Consolas")
        elif raw_font == "$title":
            raw_font = str(theme.get("title_font_family") or theme.get("font_family") or "")
        elif raw_font == "$body":
            raw_font = str(theme.get("font_family") or "")
        font, substituted = _font(raw_font or theme.get("font_family"))
        p["text"] = str(raw.get("text") or "")
        p["font"] = font
        p["font_substituted"] = substituted
        p["font_size"] = max(7.0, min(96.0, _num(raw.get("font_size"), 16.0)))
        p["bold"] = bool(raw.get("bold"))
        p["italic"] = bool(raw.get("italic"))
        p["color"] = _color(raw.get("color"), theme, str(theme.get("text_color") or "#111111"))
        p["align"] = str(raw.get("align") or "left").lower() if str(raw.get("align") or "left").lower() in ("left", "center", "right") else "left"
        p["valign"] = str(raw.get("valign") or "top").lower() if str(raw.get("valign") or "top").lower() in ("top", "middle", "bottom") else "top"
        p["line_spacing"] = max(0.9, min(1.8, _num(raw.get("line_spacing"), 1.12)))
    return p


def validate_graphics(raw: Any, theme: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    issues: list[str] = []
    prims: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return [], ["graphics phải là mảng primitive"]
    if len(raw) > 220:
        issues.append(f"graphics có {len(raw)} primitive, cắt còn 220")
        raw = raw[:220]
    for i, item in enumerate(raw):
        p = normalize_primitive(item, theme, i)
        if p is None:
            issues.append(f"primitive #{i} không hợp lệ, đã bỏ")
        else:
            prims.append(p)
    prims.sort(key=lambda q: q["z"])
    return prims, issues


# ---------------------------------------------------------------- QC đồ họa
# Đo chữ nội bộ bằng font đóng gói gần nhất (chỉ đo, không ghi vào file xuất).
_FONT_FILES = {
    ("Calibri", False): "BeVietnamPro-Regular.ttf",
    ("Calibri", True): "BeVietnamPro-Bold.ttf",
    ("Segoe UI", False): "Inter-Regular.ttf",
    ("Segoe UI", True): "Inter-Bold.ttf",
    ("Arial", False): "Inter-Regular.ttf",
    ("Arial", True): "Inter-Bold.ttf",
    ("Tahoma", False): "Inter-Regular.ttf",
    ("Tahoma", True): "Inter-Bold.ttf",
    ("Verdana", False): "Inter-Regular.ttf",
    ("Verdana", True): "Inter-Bold.ttf",
    ("Times New Roman", False): "BeVietnamPro-Regular.ttf",
    ("Times New Roman", True): "BeVietnamPro-Bold.ttf",
    ("Consolas", False): "JetBrainsMono-Regular.ttf",
    ("Consolas", True): "JetBrainsMono-Bold.ttf",
    ("Courier New", False): "JetBrainsMono-Regular.ttf",
    ("Courier New", True): "JetBrainsMono-Bold.ttf",
}
_font_cache: dict[tuple[str, bool, int], Any] = {}


def _pil_font(font: str, bold: bool, size_px: float):
    from PIL import ImageFont
    key = (font, bold, max(6, int(round(size_px))))
    if key not in _font_cache:
        fname = _FONT_FILES.get((font, bold)) or _FONT_FILES[(DEFAULT_FONT, bold)]
        path = Path(__file__).parent / "ui" / "assets" / "fonts" / fname
        try:
            _font_cache[key] = ImageFont.truetype(str(path), key[2])
        except Exception:
            _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


def wrap_text_lines(text: str, font: str, bold: bool, font_size_pt: float, width_px: float) -> list[str]:
    """Ngắt dòng bằng đúng font đóng gói — dùng chung cho QC, PNG và QML (qua scene)."""
    f = _pil_font(font, bold, font_size_pt * PT_TO_PX)
    lines: list[str] = []
    for para in str(text or "").split("\n"):
        indent = para[:len(para) - len(para.lstrip(" "))]
        words = para.split()
        if not words:
            lines.append("")
            continue
        cur = indent + words[0]
        for w in words[1:]:
            trial = f"{cur} {w}"
            if f.getlength(trial) <= width_px:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def _lum(hex_color: str) -> float:
    s = hex_color.lstrip("#")
    if len(s) != 6:
        return 0.0
    vals = []
    for i in (0, 2, 4):
        c = int(s[i:i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _overlap(a: dict, b: dict) -> float:
    ox = max(0.0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    oy = max(0.0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    return ox * oy


def qc_scene(scene: dict[str, Any], *, autofix: bool = True) -> dict[str, Any]:
    """QC: ngoài khung, tràn chữ, tương phản, lớp che chữ, chữ chồng chữ.

    Tự sửa khi autofix: kẹp vào khung, giảm cỡ chữ, đổi màu chữ đen/trắng,
    hạ lớp hình trang trí che chữ xuống dưới chữ. Phần không sửa được ghi issue.
    """
    prims = scene.get("primitives") or []
    canvas = scene.get("canvas") or {}
    canvas_w = float(canvas.get("w") or CANVAS_W)
    canvas_h = float(canvas.get("h") or CANVAS_H)
    bg = scene.get("background") or "#FFFFFF"
    fit_scale = float((scene.get("fit") or {}).get("scale") or 1.0)
    issues: list[str] = []
    fixes: list[str] = []
    for p in prims:
        if p["type"] in ("line", "connector", "polyline", "polygon"):
            for pt in p.get("points") or []:
                if not (-4 <= pt[0] <= canvas_w + 4 and -4 <= pt[1] <= canvas_h + 4):
                    issues.append(f"{p['id']}: điểm ngoài khung slide")
                    if autofix:
                        pt[0] = max(0.0, min(canvas_w, pt[0]))
                        pt[1] = max(0.0, min(canvas_h, pt[1]))
                        fixes.append(f"{p['id']}: kẹp điểm vào khung")
            continue
        if p["x"] < -4 or p["y"] < -4 or p["x"] + p["w"] > canvas_w + 4 or p["y"] + p["h"] > canvas_h + 4:
            # Hình trang trí tràn mép có chủ đích (bleed) được phép nếu là hình không chữ.
            if p.get("text"):
                issues.append(f"{p['id']}: chữ ngoài khung slide")
                if autofix:
                    p["x"] = max(0.0, min(canvas_w - p["w"], p["x"]))
                    p["y"] = max(0.0, min(canvas_h - p["h"], p["y"]))
                    fixes.append(f"{p['id']}: kẹp chữ vào khung")
    texts = [p for p in prims if p.get("text")]
    for p in texts:
        # Tràn chữ: đo bằng font đóng gói thật.
        for _ in range(14):
            lines = wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 8 * fit_scale)
            need_h = len(lines) * p["font_size"] * PT_TO_PX * p["line_spacing"] + 6 * fit_scale
            if need_h <= p["h"] + 2 * fit_scale or p["font_size"] <= 8.0 * fit_scale:
                break
            if autofix:
                p["font_size"] = round(p["font_size"] - fit_scale, 3)
            else:
                break
        lines = wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 8 * fit_scale)
        need_h = len(lines) * p["font_size"] * PT_TO_PX * p["line_spacing"] + 6 * fit_scale
        if need_h > p["h"] + 2 * fit_scale:
            issues.append(f"{p['id']}: tràn chữ ({len(lines)} dòng cần {need_h:.0f}px > {p['h']:.0f}px)")
        elif fixes is not None and p["font_size"] < 16 and len(p["text"]) > 60:
            pass
        p["_lines"] = lines
        # Tương phản với nền/hình nằm dưới chữ.
        under = bg
        for q in prims:
            if q["z"] < p["z"] and q.get("fill") and q["alpha"] > 0.5 and q["type"] not in ("text", "icon"):
                cx, cy = p["x"] + p["w"] / 2, p["y"] + p["h"] / 2
                if q["x"] <= cx <= q["x"] + q["w"] and q["y"] <= cy <= q["y"] + q["h"]:
                    under = q["fill"]
        ratio = contrast_ratio(p["color"], under)
        if ratio < 4.5:
            if not autofix:
                issues.append(f"{p['id']}: tương phản chữ {ratio:.2f}:1 < 4.5:1 trên nền {under}")
            if autofix:
                p["color"] = "#FFFFFF" if contrast_ratio("#FFFFFF", under) >= contrast_ratio("#111111", under) else "#111111"
                fixes.append(f"{p['id']}: đổi màu chữ đạt tương phản")
    # Lớp hình đặc che chữ.
    for p in texts:
        for q in prims:
            if q["z"] > p["z"] and q.get("fill") and q["type"] not in ("text", "icon") and q["alpha"] > 0.5:
                if _overlap(p, q) > 0.3 * max(1.0, p["w"] * p["h"]):
                    if not autofix:
                        issues.append(f"{q['id']} che chữ {p['id']}")
                    if autofix:
                        q["z"] = p["z"] - 1
                        fixes.append(f"{q['id']}: hạ lớp xuống dưới chữ {p['id']}")
    prims.sort(key=lambda q: q["z"])
    for i, p in enumerate(prims):
        p["z"] = i
    # Chữ chồng chữ.
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if _overlap(a, b) > 0.25 * min(a["w"] * a["h"], b["w"] * b["h"]):
                issues.append(f"chữ {a['id']} chồng chữ {b['id']}")
    scene["qc"] = {"issues": issues, "fixes": fixes, "passed": not issues}
    return scene["qc"]


# ------------------------------------------------------------- Generator cảnh
def _p(ptype: str, x: float, y: float, w: float, h: float, **kw: Any) -> dict[str, Any]:
    d = {"type": ptype, "x": x, "y": y, "w": w, "h": h}
    d.update(kw)
    return d


def _header(prims: list, slide: dict, theme: dict, kicker: str = "") -> None:
    prims.append(_p("rect", 0, 0, CANVAS_W, 14, fill="$accent"))
    # Tracker phần báo cáo + vạch accent: dấu hiệu exhibit trưởng thành.
    prims.append(_p("rect", 72, 46, 44, 6, fill="$accent"))
    if kicker:
        prims.append(_p("text", 130, 36, 900, 34, text=kicker.upper(), font_size=13, bold=True, color="$accent"))
    role = str(slide.get("role") or "").upper()
    if role:
        prims.append(_p("text", 1250, 36, 278, 34, text=role, font="Consolas",
                        font_size=11.5, bold=True, color="$muted", align="right"))
    _title = str(slide.get("title") or "")
    _tsize = 34 if len(_title) <= 52 else (30 if len(_title) <= 72 else 27)
    _cy = 150 if len(_title) <= 52 else 172
    prims.append(_p("text", 72, 72, 1240, _cy - 76, text=_title, font_size=_tsize, bold=True, color="$text", line_spacing=1.05, font=str(theme.get("title_font_family") or theme.get("font_family") or "")))
    if slide.get("conclusion"):
        prims.append(_p("text", 72, _cy, 1240, 48, text=str(slide["conclusion"]), font_size=15.5, color="$muted"))
    prims.append(_p("line", 72, 232, 1456, 2, points=[[72, 232], [1528, 232]], line="$border", line_width=1.2))


def _footer(prims: list, slide: dict, number: int, total: int) -> None:
    src = str(slide.get("source") or "")
    prims.append(_p("text", 72, 852, 1100, 30, text=src, font_size=10.5, color="$muted"))
    prims.append(_p("text", 1400, 852, 128, 30, text=f"{number} / {total}", font_size=11, bold=True, color="$muted", align="right"))


def _gen_cover(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Bìa full-bleed trưởng thành: panel mực phải + contour/dot-matrix,
    tiêu đề action-title khổ lớn trái, dải số liệu chân trang. Chất liệu
    nằm trong template, model chỉ điền chữ + chọn icon_id/asset_id."""
    prims: list[dict] = []
    light = bool(theme.get("is_light", True))
    ink = "#14181F" if light else "$surface_alt"
    on_ink = "#FFFFFF" if light else "$text"
    # Panel phải full-bleed + lớp chất liệu (contour rings, dot matrix, band).
    prims.append(_p("rect", 1060, 0, 540, 900, fill=ink))
    prims.append(_p("polygon", 0, 0, 0, 0, points=[[1060, 900], [1600, 900], [1600, 560]], fill="$accent", alpha=0.92))
    for i, r in enumerate((265, 200, 140)):
        prims.append(_p("ellipse", 1335 - r, 285 - r, r * 2, r * 2, fill="",
                        line="$accent", line_width=1.6, alpha=0.55 - i * 0.12))
    for gx in range(5):
        for gy in range(4):
            prims.append(_p("ellipse", 1140 + gx * 54, 120 + gy * 54, 8, 8, fill=on_ink, alpha=0.35))
    icon = str(spec.get("icon") or slide.get("icon_id") or "factory")
    prims.append(_p("ellipse", 1218, 330, 224, 224, fill="", line=on_ink, line_width=2.2, alpha=0.85))
    prims.append(_p("icon", 1278, 390, 104, 104, name=icon, line=on_ink, line_width=2.4))
    prims.append(_p("text", 1130, 610, 400, 40, text=str(spec.get("panel_label") or "BÁO CÁO ĐIỀU HÀNH · KỸ THUẬT"),
                    font="Consolas", font_size=12.5, bold=True, color=on_ink, align="center"))
    # Cột chữ trái: kicker, action title khổ lớn, kết luận, dải số liệu.
    prims.append(_p("rect", 96, 104, 88, 10, fill="$accent"))
    prims.append(_p("text", 96, 136, 880, 40, text=str(spec.get("kicker") or "BÁO CÁO KỸ THUẬT").upper(),
                    font_size=15, bold=True, color="$accent"))
    title = str(slide.get("title") or "")
    tsize = 56 if len(title) <= 58 else (48 if len(title) <= 80 else 42)
    prims.append(_p("text", 96, 196, 900, 330, text=title, font_size=tsize, bold=True,
                    color="$text", line_spacing=1.04,
                    font=str(theme.get("title_font_family") or theme.get("font_family") or "")))
    prims.append(_p("text", 96, 548, 860, 120, text=str(slide.get("conclusion") or ""),
                    font_size=19, color="$muted", line_spacing=1.28))
    chips = [str(c) for c in (spec.get("chips") or slide.get("bullets") or [])][:4]
    if chips:
        prims.append(_p("line", 96, 706, 880, 2, points=[[96, 706], [976, 706]], line="$border", line_width=1.4))
        cw = 880 / len(chips)
        for i, chip in enumerate(chips):
            x = 96 + i * cw
            prims.append(_p("rect", x, 730, 34, 6, fill="$accent" if i == 0 else "$accent2"))
            prims.append(_p("text", x, 750, cw - 18, 74, text=chip, font_size=16.5,
                            bold=True, color="$text", line_spacing=1.15))
    if slide.get("source"):
        prims.append(_p("text", 96, 846, 880, 30, text=str(slide["source"]),
                        font_size=11, color="$muted"))
    return prims

def _gen_system(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Sơ đồ hệ thống"))
    diagram = slide.get("diagram") if isinstance(slide.get("diagram"), dict) else {}
    nodes = spec.get("nodes") or diagram.get("nodes") or []
    edges = spec.get("edges") or diagram.get("edges") or []
    nodes = [n for n in nodes if isinstance(n, dict)][:8]
    if not nodes:
        nodes = [{"id": f"N{i+1}", "label": f"Khối {i+1}", "sub": "", "icon": "gear"} for i in range(6)]
    cols = 3 if len(nodes) > 4 else max(1, len(nodes))
    rows = math.ceil(len(nodes) / cols)
    area_x, area_y, area_w, area_h = 72.0, 268.0, 1456.0, 540.0
    cell_w, cell_h = area_w / cols, area_h / rows
    box_w, box_h = min(400.0, cell_w - 90), min(168.0, cell_h - 64)
    pos: dict[str, tuple[float, float]] = {}
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    for i, n in enumerate(nodes):
        r, c = divmod(i, cols)
        if r % 2 == 1 and rows > 1:
            c = cols - 1 - c  # luồng rắn bò
        x = area_x + c * cell_w + (cell_w - box_w) / 2
        y = area_y + r * cell_h + (cell_h - box_h) / 2
        pos[str(n.get("id") or f"N{i+1}")] = (x + box_w / 2, y + box_h / 2)
        color = palette[i % len(palette)]
        prims.append(_p("round_rect", x, y, box_w, box_h, fill="$surface", line="$border", line_width=1.4, radius=16))
        prims.append(_p("rect", x, y, 12, box_h, fill=color))
        prims.append(_p("ellipse", x + 30, y + 24, 62, 62, fill=color, alpha=0.16))
        prims.append(_p("icon", x + 44, y + 38, 34, 34, name=str(n.get("icon") or "gear"), line=color, line_width=2.0))
        prims.append(_p("text", x + 112, y + 20, box_w - 132, 40, text=str(n.get("code") or f"BLK-{i+1:02d}"), font="Consolas", font_size=12, bold=True, color=color))
        prims.append(_p("text", x + 112, y + 52, box_w - 132, 66, text=str(n.get("label") or ""), font_size=19, bold=True, color="$text", line_spacing=1.08))
        if n.get("sub"):
            prims.append(_p("text", x + 32, y + box_h - 52, box_w - 64, 40, text=str(n["sub"]), font_size=13, color="$muted"))
    edge_list = [e for e in edges if isinstance(e, dict) and str(e.get("from")) in pos and str(e.get("to")) in pos]
    if not edge_list:
        ids = [str(n.get("id") or f"N{i+1}") for i, n in enumerate(nodes)]
        edge_list = [{"from": ids[i], "to": ids[i + 1], "label": ""} for i in range(len(ids) - 1)]
    for e in edge_list:
        x1, y1 = pos[str(e["from"])]; x2, y2 = pos[str(e["to"])]
        if abs(y2 - y1) < 10:
            sx = x1 + (box_w / 2 if x2 > x1 else -box_w / 2)
            ex = x2 - (box_w / 2 if x2 > x1 else -box_w / 2)
            pts = [[sx, y1], [ex, y2]]
        elif abs(x2 - x1) > cell_w * 1.2:
            # Tuyến phản hồi dài đi vòng kênh dưới, không cắt qua khối.
            pts = [[x1, y1 + box_h / 2], [x1, 818], [x2, 818], [x2, y2 + box_h / 2]]
        else:
            pts = [[x1, y1 + box_h / 2], [x1, (y1 + y2) / 2], [x2, (y1 + y2) / 2], [x2, y2 - box_h / 2]]
        prims.append(_p("connector", 0, 0, 0, 0, points=pts, line="$accent", line_width=2.6, arrow_end=True))
        if e.get("label"):
            mx = sum(q[0] for q in pts) / len(pts); my = sum(q[1] for q in pts) / len(pts) if len(pts) == 2 else pts[len(pts) // 2][1]
            prims.append(_p("round_rect", mx - 72, my - 48, 144, 38, fill="$bg", line="$border", line_width=1.0, radius=15))
            prims.append(_p("text", mx - 68, my - 42, 136, 30, text=str(e["label"]), font_size=10.5, bold=True, color="$muted", align="center"))
    return prims


def _gen_process(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Quy trình"))
    steps = [s for s in (spec.get("steps") or slide.get("steps") or []) if isinstance(s, dict)][:5]
    if not steps:
        steps = [{"title": f"Bước {i+1}", "detail": ""} for i in range(4)]
    n = len(steps)
    gap = 28.0
    w = (1456 - gap * (n - 1)) / n
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C"]
    prims.append(_p("line", 72, 372, 1456, 2, points=[[72, 372], [1528, 372]], line="$border", line_width=3))
    for i, s in enumerate(steps):
        x = 72 + i * (w + gap)
        color = palette[i % len(palette)]
        prims.append(_p("ellipse", x + w / 2 - 44, 328, 88, 88, fill=color))
        prims.append(_p("text", x + w / 2 - 44, 348, 88, 48, text=f"{i+1:02d}", font_size=26, bold=True, color="#FFFFFF", align="center", valign="middle"))
        prims.append(_p("chevron", x, 452, w, 56, fill=color, alpha=0.92))
        prims.append(_p("text", x + 22, 462, w - 44, 38, text=str(s.get("title") or ""), font_size=17, bold=True, color="#FFFFFF", align="center", valign="middle"))
        prims.append(_p("round_rect", x, 532, w, 214, fill="$surface", line="$border", line_width=1.2, radius=14))
        prims.append(_p("text", x + 24, 550, w - 48, 86, text=str(s.get("detail") or ""), font_size=14, color="$text", line_spacing=1.22))
        io_lines = []
        if s.get("input"): io_lines.append(f"VÀO: {s['input']}")
        if s.get("output"): io_lines.append(f"RA: {s['output']}")
        if io_lines:
            prims.append(_p("text", x + 24, 640, w - 48, 58, text="\n".join(io_lines), font_size=12.5, bold=True, color="$muted", line_spacing=1.2))
        meta = " · ".join(([str(s["duration"])] if s.get("duration") else []) +
                          ([f"CHỦ TRÌ: {s['owner']}"] if s.get("owner") else []))
        if meta:
            prims.append(_p("text", x + 24, 702, w - 48, 34, text=meta, font="Consolas", font_size=11.5, bold=True, color=color))
    bullets = slide.get("bullets") or spec.get("bullets") or []
    if bullets:
        prims.append(_p("round_rect", 72, 762, 1456, 72, fill="$surface_alt", line="$border", line_width=1.2, radius=14))
        prims.append(_p("rect", 72, 762, 10, 72, fill="$accent"))
        prims.append(_p("text", 102, 776, 250, 44, text="KIỂM SOÁT QUY TRÌNH", font_size=13, bold=True, color="$accent", valign="middle"))
        prims.append(_p("text", 362, 772, 1140, 52, text=" · ".join(str(b) for b in bullets[:2]),
                        font_size=13.5, color="$text", valign="middle", line_spacing=1.2))
    return prims


def _gen_donut(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Infographic tỉ trọng"))
    items = [it for it in (spec.get("items") or []) if isinstance(it, dict)][:6]
    if not items:
        items = [{"label": "Đạt chuẩn", "value": 72}, {"label": "Cần theo dõi", "value": 18}, {"label": "Nguy cơ", "value": 10}]
    total = sum(max(0.0, _num(it.get("value"))) for it in items) or 1.0
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C", "#94A3B8"]
    cx, cy, r = 470.0, 545.0, 238.0
    angle = -90.0
    for i, it in enumerate(items):
        sweep = 360.0 * max(0.0, _num(it.get("value"))) / total
        prims.append(_p("donut", cx - r, cy - r, r * 2, r * 2, fill=palette[i % len(palette)],
                        start_angle=angle, sweep_angle=max(2.0, sweep - 1.2), hole_ratio=0.60))
        angle += sweep
    prims.append(_p("text", cx - 150, cy - 62, 300, 70, text=str(spec.get("center_value") or f"{items[0].get('value', '')}"), font_size=44, bold=True, color="$text", align="center"))
    prims.append(_p("text", cx - 150, cy + 14, 300, 40, text=str(spec.get("center_label") or items[0].get("label") or ""), font_size=15, color="$muted", align="center"))
    y = 300.0
    for i, it in enumerate(items):
        pct = 100.0 * max(0.0, _num(it.get("value"))) / total
        prims.append(_p("round_rect", 850, y, 678, 82, fill="$surface", line="$border", line_width=1.1, radius=14))
        prims.append(_p("ellipse", 882, y + 24, 34, 34, fill=palette[i % len(palette)]))
        prims.append(_p("text", 940, y + 14, 360, 54, text=str(it.get("label") or ""), font_size=17, bold=True, color="$text", valign="middle"))
        prims.append(_p("text", 1320, y + 12, 176, 58, text=f"{pct:.1f}%", font_size=26, bold=True, color=palette[i % len(palette)], align="right", valign="middle"))
        y += 100
    return prims


def _gen_bars(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Infographic so sánh"))
    items = [it for it in (spec.get("items") or []) if isinstance(it, dict)][:6]
    if not items:
        items = [{"label": f"Hạng mục {i+1}", "value": v} for i, v in enumerate((82, 64, 47, 31))]
    vmax = max([_num(it.get("value")) for it in items] + [1.0])
    target = spec.get("target")
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C", "#94A3B8"]
    x0, x1 = 470.0, 1380.0
    y = 292.0
    row_h = min(92.0, 500.0 / max(1, len(items)))
    for i, it in enumerate(items):
        v = _num(it.get("value"))
        prims.append(_p("text", 72, y + 6, 370, 44, text=str(it.get("label") or ""), font_size=16, bold=True, color="$text", align="right"))
        prims.append(_p("round_rect", x0, y, x1 - x0, 44, fill="$surface_alt", radius=22))
        prims.append(_p("round_rect", x0, y, max(44.0, (x1 - x0) * v / vmax), 44, fill=palette[i % len(palette)], radius=22))
        prims.append(_p("text", x1 + 24, y + 2, 130, 42, text=f"{v:g}{spec.get('unit') or ''}", font_size=19, bold=True, color="$text"))
        y += row_h
    if target is not None:
        tx = x0 + (x1 - x0) * _num(target) / vmax
        prims.append(_p("line", tx, 272, 2, y - 292, points=[[tx, 272], [tx, y - 20]], line="$accent", line_width=2.4, dash="dash"))
        prims.append(_p("text", tx - 90, 238, 180, 30, text=str(spec.get("target_label") or f"Mục tiêu {_num(target):g}"), font_size=12.5, bold=True, color="$accent", align="center"))
    return prims


def _gen_cross_section(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Mặt cắt thiết bị"))
    parts = [pt for pt in (spec.get("parts") or slide.get("callouts") or []) if isinstance(pt, dict)][:6]
    if not parts:
        parts = [{"part": "Khung máy", "spec": ""}, {"part": "Xy lanh", "spec": ""},
                 {"part": "Đầu ép", "spec": ""}, {"part": "Bàn ép", "spec": ""}, {"part": "Cảm biến", "spec": ""}]
    # Silhouette máy ép vẽ bằng hình khối thật: khung, xy lanh, đầu ép, bàn, chân.
    prims.append(_p("round_rect", 150, 300, 760, 470, fill="$surface", line="$border", line_width=1.4, radius=18))
    for gx in range(7):
        prims.append(_p("line", 190 + gx * 110, 300, 2, 470, points=[[190 + gx * 110, 300], [190 + gx * 110, 770]], line="$border", line_width=0.7, alpha=0.5))
    prims.append(_p("rect", 250, 330, 560, 74, fill="$accent2"))
    prims.append(_p("rect", 470, 404, 120, 120, fill="$accent"))
    prims.append(_p("polygon", 0, 0, 0, 0, points=[[430, 524], [630, 524], [590, 584], [470, 584]], fill="$accent"))
    prims.append(_p("rect", 390, 584, 280, 26, fill="$accent"))
    prims.append(_p("rect", 300, 620, 460, 44, fill="$text"))
    prims.append(_p("rect", 250, 700, 70, 70, fill="$muted"))
    prims.append(_p("rect", 740, 700, 70, 70, fill="$muted"))
    prims.append(_p("ellipse", 770, 450, 54, 54, fill="$surface", line="$accent", line_width=2.4))
    prims.append(_p("icon", 784, 464, 26, 26, name="sensor", line="$accent", line_width=2.0))
    # Đường kích thước.
    prims.append(_p("connector", 0, 0, 0, 0, points=[[250, 812], [810, 812]], line="$muted", line_width=1.6, arrow_start=True, arrow_end=True))
    prims.append(_p("text", 430, 778, 200, 30, text=str(spec.get("width_label") or "1.250 mm"), font="Consolas", font_size=13, bold=True, color="$muted", align="center"))
    prims.append(_p("connector", 0, 0, 0, 0, points=[[120, 330], [120, 770]], line="$muted", line_width=1.6, arrow_start=True, arrow_end=True))
    prims.append(_p("text", 28, 520, 84, 30, text=str(spec.get("height_label") or "2.400"), font="Consolas", font_size=13, bold=True, color="$muted", align="center", rotation=270))
    anchors = [(530, 367), (530, 464), (530, 560), (530, 642), (797, 477), (285, 735)]
    y = 300.0
    for i, part in enumerate(parts):
        ax, ay = anchors[i % len(anchors)]
        prims.append(_p("ellipse", ax - 21, ay - 21, 42, 42, fill="$accent"))
        prims.append(_p("text", ax - 21, ay - 14, 42, 30, text=str(i + 1), font_size=16, bold=True, color="#FFFFFF", align="center", valign="middle"))
        prims.append(_p("connector", 0, 0, 0, 0, points=[[ax + 21, ay], [990, y + 36]], line="$accent", line_width=1.4, dash="dash"))
        prims.append(_p("round_rect", 990, y, 538, 74, fill="$surface", line="$border", line_width=1.1, radius=12))
        prims.append(_p("ellipse", 1014, y + 17, 40, 40, fill="$accent"))
        prims.append(_p("text", 1014, y + 24, 40, 28, text=str(i + 1), font_size=15, bold=True, color="#FFFFFF", align="center"))
        prims.append(_p("text", 1074, y + 10, 430, 32, text=str(part.get("part") or part.get("label") or ""), font_size=16.5, bold=True, color="$text"))
        prims.append(_p("text", 1074, y + 40, 430, 28, text=str(part.get("spec") or part.get("detail") or ""), font_size=12.5, color="$muted"))
        y += 90
    return prims


def _gen_timeline(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Lộ trình"))
    items = [it for it in (spec.get("items") or slide.get("milestones") or []) if isinstance(it, dict)][:5]
    if not items:
        items = [{"date": f"Mốc {i+1}", "title": "", "detail": ""} for i in range(4)]
    n = len(items)
    prims.append(_p("connector", 0, 0, 0, 0, points=[[110, 560], [1490, 560]], line="$accent", line_width=4, arrow_end=True))
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C"]
    for i, it in enumerate(items):
        cx = 220 + i * (1160 / max(1, n - 1)) if n > 1 else 800
        color = palette[i % len(palette)]
        up = i % 2 == 0
        card_y = 300 if up else 640
        prims.append(_p("line", cx, 0, 2, 0, points=[[cx, 560], [cx, card_y + (150 if up else 0)]], line=color, line_width=2.2, dash="dash"))
        prims.append(_p("ellipse", cx - 30, 530, 60, 60, fill=color))
        prims.append(_p("text", cx - 30, 546, 60, 32, text=str(i + 1), font_size=19, bold=True, color="#FFFFFF", align="center"))
        prims.append(_p("round_rect", cx - 150, card_y, 300, 150, fill="$surface", line="$border", line_width=1.2, radius=14))
        prims.append(_p("text", cx - 126, card_y + 16, 252, 30, text=str(it.get("date") or ""), font="Consolas", font_size=12.5, bold=True, color=color, align="center"))
        prims.append(_p("text", cx - 126, card_y + 48, 252, 44, text=str(it.get("title") or ""), font_size=16, bold=True, color="$text", align="center"))
        prims.append(_p("text", cx - 126, card_y + 94, 252, 48, text=str(it.get("detail") or ""), font_size=12.5, color="$muted", align="center"))
    return prims


# ------------------------------------------------- Sơ đồ kiến trúc đa lĩnh vực
# Một bộ khối/biểu tượng/đường nối dùng chung: AI chỉ khai báo vùng (layer),
# khối (node) và luồng (edge + flow), generator xếp chỗ + vẽ. Đổi lĩnh vực
# (AI, hệ quang, phần mềm, điện, cơ khí, sản xuất, tổ chức) không đổi bộ máy.
_DOMAIN_PRESETS: dict[str, dict[str, Any]] = {
    "ai_architecture": {
        "layers": [{"id": "data", "label": "Dữ liệu"}, {"id": "train", "label": "Huấn luyện"},
                   {"id": "serve", "label": "Suy luận"}, {"id": "app", "label": "Ứng dụng"}],
        "nodes": [
            {"id": "SRC", "layer": "data", "code": "DATA", "label": "Nguồn dữ liệu", "sub": "Tài liệu · log · cảm biến", "icon": "database"},
            {"id": "ETL", "layer": "data", "code": "ETL", "label": "Làm sạch & gắn nhãn", "sub": "Chuẩn hóa · kiểm chất lượng", "icon": "gear"},
            {"id": "TRAIN", "layer": "train", "code": "TRAIN", "label": "Huấn luyện mô hình", "sub": "GPU · tinh chỉnh", "icon": "cpu"},
            {"id": "EVAL", "layer": "train", "code": "EVAL", "label": "Đánh giá", "sub": "Bộ kiểm tra độc lập", "icon": "check"},
            {"id": "MODEL", "layer": "serve", "code": "MODEL", "label": "Mô hình suy luận", "sub": "API · độ trễ thấp", "icon": "brain"},
            {"id": "RAG", "layer": "serve", "code": "RAG", "label": "Truy xuất tri thức", "sub": "Vector DB · trích dẫn", "icon": "search"},
            {"id": "AGENT", "layer": "app", "code": "AGENT", "label": "Agent điều phối", "sub": "Lập kế hoạch · gọi công cụ", "icon": "robot"},
            {"id": "UI", "layer": "app", "code": "UI", "label": "Người dùng", "sub": "Hỏi đáp · báo cáo", "icon": "user"}],
        "edges": [
            {"from": "SRC", "to": "ETL", "label": "thô", "flow": "data"},
            {"from": "ETL", "to": "TRAIN", "label": "tập huấn luyện", "flow": "data"},
            {"from": "TRAIN", "to": "EVAL", "label": "checkpoint", "flow": "data"},
            {"from": "EVAL", "to": "MODEL", "label": "đạt chuẩn", "flow": "data"},
            {"from": "RAG", "to": "MODEL", "label": "ngữ cảnh", "flow": "data"},
            {"from": "MODEL", "to": "AGENT", "label": "kết quả", "flow": "data"},
            {"from": "AGENT", "to": "UI", "label": "trả lời", "flow": "data"},
            {"from": "UI", "to": "AGENT", "label": "yêu cầu", "flow": "feedback"}]},
    "software_architecture": {
        "layers": [{"id": "client", "label": "Client"}, {"id": "api", "label": "API / Dịch vụ"},
                   {"id": "data", "label": "Dữ liệu"}],
        "nodes": [
            {"id": "WEB", "layer": "client", "code": "WEB", "label": "Web / Mobile", "sub": "Giao diện người dùng", "icon": "user"},
            {"id": "GW", "layer": "api", "code": "GW", "label": "API Gateway", "sub": "Xác thực · giới hạn tần suất", "icon": "api"},
            {"id": "SVC", "layer": "api", "code": "SVC", "label": "Dịch vụ nghiệp vụ", "sub": "Logic · quy tắc", "icon": "server"},
            {"id": "QUEUE", "layer": "api", "code": "MQ", "label": "Hàng đợi", "sub": "Việc nền · sự kiện", "icon": "queue"},
            {"id": "DB", "layer": "data", "code": "DB", "label": "Cơ sở dữ liệu", "sub": "Giao dịch · sao lưu", "icon": "database"},
            {"id": "CACHE", "layer": "data", "code": "CACHE", "label": "Bộ nhớ đệm", "sub": "Đọc nhanh", "icon": "bolt"}],
        "edges": [
            {"from": "WEB", "to": "GW", "label": "HTTPS", "flow": "data"},
            {"from": "GW", "to": "SVC", "label": "REST", "flow": "data"},
            {"from": "SVC", "to": "DB", "label": "SQL", "flow": "data"},
            {"from": "SVC", "to": "CACHE", "label": "đọc/ghi", "flow": "data"},
            {"from": "SVC", "to": "QUEUE", "label": "sự kiện", "flow": "signal"}]},
    "electrical_control": {
        "layers": [{"id": "power", "label": "Nguồn & phân phối"}, {"id": "control", "label": "Điều khiển"},
                   {"id": "load", "label": "Tải & phản hồi"}],
        "nodes": [
            {"id": "GRID", "layer": "power", "code": "SRC", "label": "Nguồn 3 pha", "sub": "380V · bảo vệ quá dòng", "icon": "bolt"},
            {"id": "CB", "layer": "power", "code": "CB", "label": "Aptomat / MCCB", "sub": "Cắt sự cố", "icon": "switch"},
            {"id": "PLC", "layer": "control", "code": "PLC", "label": "PLC điều khiển", "sub": "Logic liên động", "icon": "plc"},
            {"id": "VFD", "layer": "control", "code": "VFD", "label": "Biến tần", "sub": "Điều tốc động cơ", "icon": "gauge"},
            {"id": "MOTOR", "layer": "load", "code": "M", "label": "Động cơ", "sub": "Tải cơ khí", "icon": "motor"},
            {"id": "SEN", "layer": "load", "code": "SEN", "label": "Cảm biến", "sub": "Dòng · nhiệt · vị trí", "icon": "sensor"}],
        "edges": [
            {"from": "GRID", "to": "CB", "label": "380V", "flow": "power"},
            {"from": "CB", "to": "VFD", "label": "cấp nguồn", "flow": "power"},
            {"from": "PLC", "to": "VFD", "label": "lệnh tốc độ", "flow": "control"},
            {"from": "VFD", "to": "MOTOR", "label": "U/f", "flow": "power"},
            {"from": "SEN", "to": "PLC", "label": "phản hồi", "flow": "feedback"}]},
    "mechanical_system": {
        "layers": [{"id": "drive", "label": "Truyền động"}, {"id": "work", "label": "Cụm công tác"},
                   {"id": "support", "label": "Đỡ & bôi trơn"}],
        "nodes": [
            {"id": "MOTOR", "layer": "drive", "code": "M", "label": "Động cơ", "sub": "Công suất · tốc độ", "icon": "motor"},
            {"id": "GEAR", "layer": "drive", "code": "GB", "label": "Hộp giảm tốc", "sub": "Tỉ số truyền", "icon": "gear"},
            {"id": "SHAFT", "layer": "work", "code": "SH", "label": "Trục & khớp nối", "sub": "Mô-men xoắn", "icon": "wrench"},
            {"id": "TOOL", "layer": "work", "code": "TOOL", "label": "Cụm công tác", "sub": "Tải làm việc", "icon": "factory"},
            {"id": "BEARING", "layer": "support", "code": "BRG", "label": "Ổ đỡ", "sub": "Tải hướng kính", "icon": "gauge"},
            {"id": "LUBE", "layer": "support", "code": "LUBE", "label": "Bôi trơn", "sub": "Dầu · lọc · làm mát", "icon": "drop"}],
        "edges": [
            {"from": "MOTOR", "to": "GEAR", "label": "mô-men", "flow": "material"},
            {"from": "GEAR", "to": "SHAFT", "label": "tốc độ ra", "flow": "material"},
            {"from": "SHAFT", "to": "TOOL", "label": "truyền lực", "flow": "material"},
            {"from": "LUBE", "to": "BEARING", "label": "dầu", "flow": "material"}]},
    "production_line": {
        "layers": [{"id": "in", "label": "Đầu vào"}, {"id": "make", "label": "Gia công"},
                   {"id": "qc", "label": "Kiểm tra & đóng gói"}],
        "nodes": [
            {"id": "RAW", "layer": "in", "code": "IN", "label": "Nguyên liệu", "sub": "Kiểm đầu vào", "icon": "box"},
            {"id": "CUT", "layer": "make", "code": "ST1", "label": "Cắt / tạo hình", "sub": "Thông số máy", "icon": "factory"},
            {"id": "ASM", "layer": "make", "code": "ST2", "label": "Lắp ráp", "sub": "Robot + thao tác", "icon": "robot"},
            {"id": "QC", "layer": "qc", "code": "QC", "label": "Kiểm tra", "sub": "Đo · ngoại quan", "icon": "eye"},
            {"id": "PACK", "layer": "qc", "code": "OUT", "label": "Đóng gói", "sub": "Truy xuất nguồn gốc", "icon": "conveyor"}],
        "edges": [
            {"from": "RAW", "to": "CUT", "label": "phôi", "flow": "material"},
            {"from": "CUT", "to": "ASM", "label": "bán thành phẩm", "flow": "material"},
            {"from": "ASM", "to": "QC", "label": "thành phẩm", "flow": "material"},
            {"from": "QC", "to": "PACK", "label": "đạt", "flow": "material"},
            {"from": "QC", "to": "ASM", "label": "làm lại", "flow": "feedback"}]},
    "org_chart": {
        "layers": [{"id": "top", "label": "Ban điều hành"}, {"id": "mid", "label": "Phòng ban"},
                   {"id": "team", "label": "Tổ đội"}],
        "nodes": [
            {"id": "CEO", "layer": "top", "code": "GĐ", "label": "Giám đốc", "sub": "Chịu trách nhiệm chung", "icon": "user"},
            {"id": "ENG", "layer": "mid", "code": "KT", "label": "Kỹ thuật", "sub": "Thiết kế · cải tiến", "icon": "gear"},
            {"id": "PROD", "layer": "mid", "code": "SX", "label": "Sản xuất", "sub": "Kế hoạch · vận hành", "icon": "factory"},
            {"id": "QA", "layer": "mid", "code": "QA", "label": "Chất lượng", "sub": "Kiểm tra · hệ thống", "icon": "shield"},
            {"id": "TEAM1", "layer": "team", "code": "T1", "label": "Tổ máy", "sub": "Ca A/B/C", "icon": "people"},
            {"id": "TEAM2", "layer": "team", "code": "T2", "label": "Tổ kiểm tra", "sub": "Đo kiểm cuối", "icon": "people"}],
        "edges": [
            {"from": "CEO", "to": "ENG", "label": "", "flow": "control"},
            {"from": "CEO", "to": "PROD", "label": "", "flow": "control"},
            {"from": "CEO", "to": "QA", "label": "", "flow": "control"},
            {"from": "PROD", "to": "TEAM1", "label": "", "flow": "control"},
            {"from": "QA", "to": "TEAM2", "label": "", "flow": "control"}]},
    "data_flow": {
        "layers": [{"id": "collect", "label": "Thu thập"}, {"id": "process", "label": "Xử lý"},
                   {"id": "use", "label": "Khai thác"}],
        "nodes": [
            {"id": "SEN", "layer": "collect", "code": "SEN", "label": "Cảm biến / máy", "sub": "Tín hiệu thô", "icon": "sensor"},
            {"id": "EDGE", "layer": "collect", "code": "EDGE", "label": "Cổng biên", "sub": "Lọc · đệm", "icon": "network"},
            {"id": "PIPE", "layer": "process", "code": "PIPE", "label": "Đường ống dữ liệu", "sub": "Làm sạch · tổng hợp", "icon": "queue"},
            {"id": "LAKE", "layer": "process", "code": "LAKE", "label": "Kho dữ liệu", "sub": "Lịch sử · truy vấn", "icon": "database"},
            {"id": "DASH", "layer": "use", "code": "BI", "label": "Báo cáo / cảnh báo", "sub": "Bảng điều khiển", "icon": "chart"}],
        "edges": [
            {"from": "SEN", "to": "EDGE", "label": "tín hiệu", "flow": "signal"},
            {"from": "EDGE", "to": "PIPE", "label": "bản ghi", "flow": "data"},
            {"from": "PIPE", "to": "LAKE", "label": "bảng sạch", "flow": "data"},
            {"from": "LAKE", "to": "DASH", "label": "chỉ số", "flow": "data"}]},
    "call_graph": {
        "layers": [{"id": "entry", "label": "Điểm vào"}, {"id": "logic", "label": "Logic / dịch vụ"},
                   {"id": "infra", "label": "Hạ tầng"}],
        "nodes": [
            {"id": "MAIN", "layer": "entry", "code": "main()", "label": "Điểm vào", "sub": "Khởi tạo · cấu hình", "icon": "code"},
            {"id": "API", "layer": "entry", "code": "api.py", "label": "Tầng API", "sub": "Nhận yêu cầu · xác thực", "icon": "api"},
            {"id": "SVC", "layer": "logic", "code": "service.py", "label": "Dịch vụ nghiệp vụ", "sub": "Quy tắc · điều phối", "icon": "gear"},
            {"id": "REPO", "layer": "logic", "code": "repo.py", "label": "Kho dữ liệu", "sub": "Truy vấn · giao dịch", "icon": "database"},
            {"id": "DB", "layer": "infra", "code": "DB", "label": "Cơ sở dữ liệu", "sub": "Bảng · chỉ mục", "icon": "database"},
            {"id": "EXT", "layer": "infra", "code": "EXT", "label": "Dịch vụ ngoài", "sub": "HTTP · hàng đợi", "icon": "cloud"}],
        "edges": [
            {"from": "MAIN", "to": "API", "label": "gọi", "flow": "control"},
            {"from": "API", "to": "SVC", "label": "gọi hàm", "flow": "control"},
            {"from": "SVC", "to": "REPO", "label": "gọi hàm", "flow": "control"},
            {"from": "REPO", "to": "DB", "label": "SQL", "flow": "data"},
            {"from": "SVC", "to": "EXT", "label": "import/gọi", "flow": "signal"}]},
}


def _flow_style(flow: Any) -> tuple[str, str, str]:
    return FLOW_STYLES.get(str(flow or "data").lower(), FLOW_STYLES["data"])


def _edge_prims(prims: list, pos: dict, sizes: dict, edges: list, *, channel_y: float = 818.0, avoid: list | None = None) -> set:
    """Vẽ đường nối trực giao dùng chung; trả tập kiểu luồng đã dùng (cho chú giải)."""
    used: set = set()
    label_boxes: list[tuple[float, float, float]] = []
    for e in edges:
        if not isinstance(e, dict):
            continue
        a, b = str(e.get("from")), str(e.get("to"))
        if a not in pos or b not in pos or a == b:
            continue
        x1, y1 = pos[a]; x2, y2 = pos[b]
        w1, h1 = sizes[a]; w2, h2 = sizes[b]
        color, dash, _ = _flow_style(e.get("flow"))
        used.add(str(e.get("flow") or "data").lower())
        if str(e.get("flow") or "").lower() == "feedback" and abs(y2 - y1) < 12:
            drop = max(y1 + h1 / 2, y2 + h2 / 2) + 34
            pts = [[x1, y1 + h1 / 2], [x1, drop], [x2, drop], [x2, y2 + h2 / 2]]
        elif abs(y2 - y1) < 12 and abs(x2 - x1) > (w1 + w2) / 2:
            sx = x1 + (w1 / 2 if x2 > x1 else -w1 / 2)
            ex = x2 - (w2 / 2 if x2 > x1 else -w2 / 2)
            pts = [[sx, y1], [ex, y2]]
        elif str(e.get("flow") or "").lower() == "feedback" and y2 < y1 - 40 and abs(x2 - x1) > 200:
            _drop = y1 + h1 / 2 + 36
            pts = [[x1, y1 + h1 / 2], [x1, _drop], [44, _drop], [44, y2], [x2 - w2 / 2, y2]]
        elif x2 < x1 - 40:
            # Luồng ngược/phản hồi: đi vòng kênh dưới, không cắt qua khối.
            pts = [[x1, y1 + h1 / 2], [x1, channel_y], [x2, channel_y], [x2, y2 + h2 / 2]]
        elif abs(x2 - x1) < 12:
            sy = y1 + (h1 / 2 if y2 > y1 else -h1 / 2)
            ey = y2 - (h2 / 2 if y2 > y1 else -h2 / 2)
            pts = [[x1, sy], [x2, ey]]
        else:
            sx = x1 + (w1 / 2 if x2 > x1 else -w1 / 2)
            ex = x2 - (w2 / 2 if x2 > x1 else -w2 / 2)
            mx = (sx + ex) / 2
            pts = [[sx, y1], [mx, y1], [mx, y2], [ex, y2]]
        prims.append(_p("connector", 0, 0, 0, 0, points=pts, line=color,
                        line_width=3.0 if str(e.get("flow")).lower() == "light" else 2.5,
                        dash=dash, arrow_end=True))
        if e.get("label"):
            label = str(e["label"])[:22]
            # Nhãn đặt tại đoạn giữa dài nhất, có nền pill để không đè nét.
            seg = max(range(len(pts) - 1),
                      key=lambda i: abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]))
            mx = (pts[seg][0] + pts[seg + 1][0]) / 2
            my = (pts[seg][1] + pts[seg + 1][1]) / 2
            lw = min(190.0, 34 + len(label) * 7.2)
            node_rects = [(pos[k][0] - sizes[k][0] / 2, pos[k][1] - sizes[k][1] / 2,
                           sizes[k][0], sizes[k][1]) for k in pos]
            for dx, dy in ((0, 0), (lw / 2 + 16, 0), (-lw / 2 - 16, 0), (0, -38), (0, 38),
                           (lw / 2 + 16, -38), (-lw / 2 - 16, 38), (0, -76), (0, 76), (lw + 40, 0), (-lw - 40, 0),
                           (lw / 2 + 16, 38), (-lw / 2 - 16, -38), (lw + 40, -38), (-lw - 40, 38),
                           (lw + 40, 38), (-lw - 40, -38), (0, -114), (0, 114)):
                cx, cy = mx + dx, my + dy
                if any(abs(cx - bx) < (lw + bw) / 2 and abs(cy - by) < 34
                       for bx, by, bw in label_boxes):
                    continue
                if any(nx - 4 < cx < nx + nw + 4 and ny - 4 < cy < ny + nh + 4
                       for nx, ny, nw, nh in node_rects):
                    continue
                if any(ax - lw / 2 < cx < ax + aw + lw / 2 and ay - 18 < cy < ay + ah + 18
                       for ax, ay, aw, ah in (avoid or [])):
                    continue
                mx, my = cx, cy
                break
            label_boxes.append((mx, my, lw))
            prims.append(_p("round_rect", mx - lw / 2, my - 15, lw, 30, fill="$bg",
                            line="$border", line_width=1.0, radius=15))
            prims.append(_p("text", mx - lw / 2 + 4, my - 10, lw - 8, 22, text=label,
                            font_size=11, bold=True, color="$muted", align="center"))
    return used


def _legend(prims: list, used: set) -> None:
    flows = [f for f in FLOW_STYLES if f in used]
    if len(flows) < 2:
        return
    widths = [52 + 14 + len(_flow_style(f)[2]) * 7.4 + 26 for f in flows[:5]]
    x = 1528.0 - sum(widths)
    for f, wdt in zip(flows[:5], widths):
        color, dash, label = _flow_style(f)
        prims.append(_p("line", x, 58, 44, 2, points=[[x, 58], [x + 44, 58]],
                        line=color, line_width=2.6, dash=dash))
        prims.append(_p("text", x + 52, 46, 150, 24, text=label, font_size=11.5, color="$muted"))
        x += wdt


def _node_card(prims: list, n: dict, x: float, y: float, w: float, h: float, color: str) -> None:
    shape = str(n.get("shape") or "round_rect").lower()
    if shape not in ("round_rect", "rect", "ellipse", "diamond", "hexagon"):
        shape = "round_rect"
    prims.append(_p(shape, x, y, w, h, fill="$surface", line="$border", line_width=1.4, radius=14))
    prims.append(_p("rect", x, y + 10, 10, h - 20, fill=color))
    prims.append(_p("ellipse", x + 24, y + 18, 54, 54, fill=color, alpha=0.16))
    prims.append(_p("icon", x + 37, y + 31, 28, 28, name=str(n.get("icon") or "gear"),
                    line=color, line_width=2.0))
    prims.append(_p("text", x + 92, y + 14, w - 110, 26, text=str(n.get("code") or ""),
                    font="Consolas", font_size=11.5, bold=True, color=color))
    prims.append(_p("text", x + 92, y + 40, w - 110, max(30.0, h - 92), text=str(n.get("label") or ""),
                    font_size=17, bold=True, color="$text", line_spacing=1.06))
    if n.get("sub") and h >= 108:
        prims.append(_p("text", x + 26, y + h - 44, w - 52, 36, text=str(n["sub"]),
                        font_size=12.5, color="$muted"))


def _gen_architecture(slide: dict, theme: dict, spec: dict, kind: str) -> list[dict]:
    """Sơ đồ kiến trúc theo vùng/lớp — một bộ máy cho mọi lĩnh vực."""
    preset = _DOMAIN_PRESETS.get(kind) or _DOMAIN_PRESETS["data_flow"]
    kicker, default_orientation = ARCHITECTURE_DOMAINS.get(kind, ("Sơ đồ kiến trúc", "columns"))
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or kicker))
    layers = [l for l in (spec.get("layers") or preset.get("layers") or []) if isinstance(l, dict)][:5]
    nodes = [n for n in (spec.get("nodes") or preset.get("nodes") or []) if isinstance(n, dict)][:12]
    edges = spec.get("edges") or preset.get("edges") or []
    if not nodes:
        nodes = [{"id": f"N{i+1}", "label": f"Khối {i+1}", "icon": "gear"} for i in range(6)]
    layer_ids = [str(l.get("id") or f"L{i}") for i, l in enumerate(layers)]
    if not layer_ids:
        layer_ids = ["main"]
        layers = [{"id": "main", "label": ""}]
    for n in nodes:
        if str(n.get("layer") or "") not in layer_ids:
            n = dict(n)
    groups: dict[str, list[dict]] = {lid: [] for lid in layer_ids}
    for i, n in enumerate(nodes):
        lid = str(n.get("layer") or "")
        if lid not in groups:
            lid = layer_ids[min(len(layer_ids) - 1, i * len(layer_ids) // max(1, len(nodes)))]
        groups[lid].append(n)
    orientation = str(spec.get("orientation") or default_orientation).lower()
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    area_x, area_y, area_w, area_h = 72.0, 258.0, 1456.0, 528.0
    pos: dict[str, tuple[float, float]] = {}
    sizes: dict[str, tuple[float, float]] = {}
    if orientation == "rows":
        band_h = area_h / len(layer_ids)
        for li, lid in enumerate(layer_ids):
            y0 = area_y + li * band_h
            color = palette[li % len(palette)]
            prims.append(_p("round_rect", area_x, y0 + 4, area_w, band_h - 10, fill=color,
                            alpha=0.07, line="$border", line_width=1.0, radius=16))
            prims.append(_p("text", area_x + 20, y0 + 12, 320, 26,
                            text=str(layers[li].get("label") or "").upper(),
                            font_size=12, bold=True, color=color))
            group = groups[lid]
            if not group:
                continue
            box_w = min(380.0, (area_w - 60 - 36 * (len(group) - 1)) / len(group))
            box_h = min(118.0, band_h - 58)
            total_w = box_w * len(group) + 36 * (len(group) - 1)
            x = area_x + (area_w - total_w) / 2
            y = y0 + band_h - box_h - 16
            for n in group:
                _node_card(prims, n, x, y, box_w, box_h, color)
                nid = str(n.get("id") or n.get("label"))
                pos[nid] = (x + box_w / 2, y + box_h / 2); sizes[nid] = (box_w, box_h)
                x += box_w + 36
    else:
        band_w = area_w / len(layer_ids)
        for li, lid in enumerate(layer_ids):
            x0 = area_x + li * band_w
            color = palette[li % len(palette)]
            prims.append(_p("round_rect", x0 + 5, area_y, band_w - 10, area_h, fill=color,
                            alpha=0.07, line="$border", line_width=1.0, radius=16))
            prims.append(_p("text", x0 + 18, area_y + 14, band_w - 36, 28,
                            text=str(layers[li].get("label") or "").upper(),
                            font_size=12.5, bold=True, color=color, align="center"))
            group = groups[lid]
            if not group:
                continue
            box_w = min(392.0, band_w - 44)
            box_h = min(150.0, (area_h - 84 - 26 * (len(group) - 1)) / len(group))
            total_h = box_h * len(group) + 26 * (len(group) - 1)
            x = x0 + (band_w - box_w) / 2
            y = area_y + 56 + max(0.0, (area_h - 72 - total_h) / 2)
            for n in group:
                _node_card(prims, n, x, y, box_w, box_h, color)
                nid = str(n.get("id") or n.get("label"))
                pos[nid] = (x + box_w / 2, y + box_h / 2); sizes[nid] = (box_w, box_h)
                y += box_h + 26
    used = _edge_prims(prims, pos, sizes, edges, channel_y=806.0)
    _legend(prims, used)
    return prims


def _gen_optical(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Bàn quang học: nguồn sáng -> thấu kính/gương/lọc -> cảm biến, vẽ đường tia thật."""
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Kiến trúc hệ quang"))
    comps = [c for c in (spec.get("components") or spec.get("nodes") or []) if isinstance(c, dict)][:7]
    if not comps:
        comps = [
            {"id": "LED", "code": "SRC", "label": "Nguồn LED", "sub": "850 nm · 3 W", "icon": "light", "type": "source"},
            {"id": "COL", "code": "L1", "label": "Thấu kính chuẩn trực", "sub": "f = 25 mm", "icon": "lens", "type": "lens"},
            {"id": "MIR", "code": "M1", "label": "Gương gập 45°", "sub": "Phản xạ > 95%", "icon": "mirror", "type": "mirror"},
            {"id": "OBJ", "code": "OBJ", "label": "Vật kính", "sub": "f = 50 mm · NA 0,25", "icon": "lens", "type": "lens"},
            {"id": "FIL", "code": "F1", "label": "Kính lọc", "sub": "Bandpass 850±10 nm", "icon": "eye", "type": "filter"},
            {"id": "CAM", "code": "CAM", "label": "Cảm biến ảnh", "sub": "CMOS 5 MP · GigE", "icon": "camera", "type": "sensor"}]
    n = len(comps)
    axis_y = 520.0
    x_start, x_end = 210.0, 1390.0
    xs = [x_start + i * (x_end - x_start) / max(1, n - 1) for i in range(n)]
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    # Bàn quang + trục quang.
    prims.append(_p("round_rect", 110, 300, 1380, 430, fill="$surface", line="$border",
                    line_width=1.2, radius=18))
    for gx in range(12):
        for gy in range(4):
            prims.append(_p("ellipse", 170 + gx * 112, 350 + gy * 104, 8, 8,
                            fill="$muted", alpha=0.28))
    prims.append(_p("line", 140, axis_y, 1320, 2, points=[[140, axis_y], [1460, axis_y]],
                    line="$muted", line_width=1.4, dash="dash"))
    prims.append(_p("text", 1110, axis_y + 14, 160, 26, text="TRỤC QUANG", font_size=11,
                    bold=True, color="$muted"))
    # Chùm tia: biên trên/dưới hội tụ qua từng phần tử (mô hình tia biên đơn giản).
    ray_color = FLOW_STYLES["light"][0]
    spreads = [64, 44, 40, 30, 22, 16, 12][:n]
    for sign in (-1, 1):
        pts = [[xs[i], axis_y + sign * spreads[i]] for i in range(n)]
        prims.append(_p("polyline", 0, 0, 0, 0, points=pts, line=ray_color,
                        line_width=2.6, alpha=0.85))
    prims.append(_p("connector", 0, 0, 0, 0, points=[[xs[0], axis_y], [xs[-1], axis_y]],
                    line=ray_color, line_width=3.0, arrow_end=True))
    for i, c in enumerate(comps):
        cx = xs[i]
        color = palette[i % len(palette)]
        ctype = str(c.get("type") or "").lower()
        if ctype == "lens":
            prims.append(_p("ellipse", cx - 26, axis_y - 118, 52, 236, fill=color,
                            alpha=0.20, line=color, line_width=2.4))
            prims.append(_p("line", cx, axis_y - 132, 2, 264,
                            points=[[cx, axis_y - 132], [cx, axis_y + 132]], line=color, line_width=1.6))
        elif ctype == "mirror":
            prims.append(_p("line", cx - 52, axis_y + 92, 104, 184,
                            points=[[cx - 52, axis_y + 92], [cx + 52, axis_y - 92]],
                            line=color, line_width=7))
            for k in range(4):
                prims.append(_p("line", cx - 40 + k * 26, axis_y + 92 - k * 46, 20, 20,
                                points=[[cx - 40 + k * 26, axis_y + 92 - k * 46],
                                        [cx - 58 + k * 26, axis_y + 112 - k * 46]],
                                line=color, line_width=1.6))
        elif ctype == "filter":
            prims.append(_p("rect", cx - 12, axis_y - 104, 24, 208, fill=color,
                            alpha=0.35, line=color, line_width=2.2))
        elif ctype == "sensor":
            prims.append(_p("round_rect", cx - 46, axis_y - 96, 92, 192, fill="$surface",
                            line=color, line_width=2.4, radius=12))
            prims.append(_p("rect", cx - 30, axis_y - 62, 60, 124, fill=color, alpha=0.30))
        else:  # source / khối thường
            prims.append(_p("round_rect", cx - 56, axis_y - 84, 112, 168, fill="$surface",
                            line=color, line_width=2.4, radius=14))
            prims.append(_p("icon", cx - 30, axis_y - 30, 60, 60,
                            name=str(c.get("icon") or "light"), line=color, line_width=2.2))
        # Chân đỡ + nhãn dưới bàn quang.
        prims.append(_p("rect", cx - 7, axis_y + 118, 14, 74, fill="$muted"))
        prims.append(_p("rect", cx - 44, axis_y + 192, 88, 12, fill="$muted"))
        prims.append(_p("text", cx - 104, 742, 208, 26, text=str(c.get("code") or ""),
                        font="Consolas", font_size=12, bold=True, color=color, align="center"))
        prims.append(_p("text", cx - 104, 766, 208, 46, text=str(c.get("label") or ""),
                        font_size=15.5, bold=True, color="$text", align="center", line_spacing=1.05))
        if c.get("sub"):
            prims.append(_p("text", cx - 104, 810, 208, 24, text=str(c["sub"]),
                            font_size=11.5, color="$muted", align="center"))
    # Khoảng cách giữa các phần tử (kích thước kỹ thuật).
    for i in range(n - 1):
        prims.append(_p("connector", 0, 0, 0, 0,
                        points=[[xs[i], 332], [xs[i + 1], 332]], line="$muted",
                        line_width=1.3, arrow_start=(i == 0), arrow_end=True))
    if spec.get("distance_label"):
        prims.append(_p("text", 650, 300, 300, 28, text=str(spec["distance_label"]),
                        font="Consolas", font_size=12.5, bold=True, color="$muted", align="center"))
    _legend(prims, {"light"})
    return prims



# ------------------------------------------------------- Sơ đồ code (flow)
# Lưu đồ thuật toán / tuần tự / lớp / trạng thái / ERD / cây thư mục / lỗi:
# cùng scene WYSIWYG, hình khối chuẩn ký hiệu, nhãn điều kiện/luồng rõ ràng.
def _palette(theme: dict) -> list:
    return theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C"]


def _pill(prims: list, cx: float, cy: float, text: str, color: str = "$muted") -> None:
    label = str(text)[:30]
    lw = min(250.0, 36 + len(label) * 7.4)
    prims.append(_p("round_rect", cx - lw / 2, cy - 15, lw, 30, fill="$bg",
                    line="$border", line_width=1.0, radius=15))
    prims.append(_p("text", cx - lw / 2 + 4, cy - 10, lw - 8, 22, text=label,
                    font_size=11, bold=True, color=color, align="center"))


def _arrow(prims: list, pts: list, color: str = "$accent", dash: str = "solid", width: float = 2.5) -> None:
    prims.append(_p("connector", 0, 0, 0, 0, points=pts, line=color,
                    line_width=width, dash=dash, arrow_end=True))


_FLOW_DEFAULT = [
    {"id": "START", "type": "start", "label": "Bắt đầu", "sub": "Nhận đầu vào"},
    {"id": "VALID", "type": "decision", "label": "Dữ liệu hợp lệ?", "sub": "Kiểm tra điều kiện biên"},
    {"id": "PROC", "type": "process", "label": "Xử lý chính", "sub": "Tính toán · biến đổi"},
    {"id": "LOOP", "type": "decision", "label": "Còn phần tử?", "sub": "Vòng lặp từng mục"},
    {"id": "OUT", "type": "io", "label": "Xuất kết quả", "sub": "Ghi / trả về"},
    {"id": "END", "type": "end", "label": "Kết thúc", "sub": ""}]
_ERROR_DEFAULT = [
    {"id": "TRY", "type": "process", "label": "Thử thực thi (try)", "sub": "Gọi API / đọc file / truy vấn"},
    {"id": "OK", "type": "decision", "label": "Thành công?", "sub": "Không ngoại lệ · mã 2xx"},
    {"id": "CATCH", "type": "process", "label": "Bắt lỗi (catch)", "sub": "Phân loại: tạm thời / vĩnh viễn"},
    {"id": "RETRY", "type": "decision", "label": "Thử lại được?", "sub": "Còn lượt · lỗi tạm thời"},
    {"id": "BACKOFF", "type": "process", "label": "Chờ giãn cách", "sub": "Backoff · giảm tải"},
    {"id": "FALLBACK", "type": "io", "label": "Dự phòng / báo lỗi", "sub": "Giá trị mặc định · thông báo rõ"},
    {"id": "LOG", "type": "end", "label": "Ghi nhật ký", "sub": "Nguyên nhân · số lần thử"}]


def _gen_flowchart(slide: dict, theme: dict, spec: dict, kind: str = "code_flowchart") -> list[dict]:
    prims: list[dict] = []
    kicker = "Dòng xử lý lỗi" if kind == "error_flow" else "Lưu đồ thuật toán"
    _header(prims, slide, theme, str(spec.get("kicker") or kicker))
    steps = [s for s in (spec.get("steps") or spec.get("nodes") or []) if isinstance(s, dict)][:8]
    if not steps:
        steps = _ERROR_DEFAULT if kind == "error_flow" else _FLOW_DEFAULT
    palette = _palette(theme)
    cols = 1 if len(steps) <= 5 else 3
    rows = math.ceil(len(steps) / cols)
    area_x, area_y, area_w, area_h = 72.0, 258.0, 1456.0, 528.0
    cell_w, cell_h = area_w / cols, area_h / rows
    pos: dict[str, tuple[float, float]] = {}
    sizes: dict[str, tuple[float, float]] = {}
    badges: list[tuple[float, float, float, float]] = []
    shape_of = {"start": "ellipse", "end": "ellipse", "decision": "diamond",
                "io": "hexagon", "input": "hexagon", "output": "hexagon",
                "loop": "hexagon", "process": "round_rect", "subprocess": "rect"}
    for i, s in enumerate(steps):
        r, c = divmod(i, cols)
        if cols > 1 and r % 2 == 1:
            c = cols - 1 - c  # rắn bò: luồng liên tục không nhảy cột
        stype = str(s.get("type") or "process").lower()
        shape = shape_of.get(stype, "round_rect")
        bw = min(560.0 if cols == 1 else 400.0, cell_w - 86)
        bh = min(118.0, cell_h - 34)
        if shape == "diamond":
            bw, bh = min(bw + 50, cell_w - 40), min(140.0, cell_h - 18)
        x = area_x + c * cell_w + (cell_w - bw) / 2
        y = area_y + r * cell_h + (cell_h - bh) / 2
        color = palette[i % len(palette)]
        prims.append(_p(shape, x, y, bw, bh, fill="$surface", line=color,
                        line_width=2.2, radius=16))
        if shape == "rect":  # subprocess: hai vạch dọc hai bên
            prims.append(_p("line", x + 22, y, 2, bh, points=[[x + 22, y], [x + 22, y + bh]], line=color, line_width=1.6))
            prims.append(_p("line", x + bw - 22, y, 2, bh, points=[[x + bw - 22, y], [x + bw - 22, y + bh]], line=color, line_width=1.6))
        tw = bw * (0.62 if shape == "diamond" else 0.86)
        prims.append(_p("text", x + (bw - tw) / 2, y + bh / 2 - 36, tw, 34,
                        text=str(s.get("label") or ""), font_size=17, bold=True,
                        color="$text", align="center", line_spacing=1.05))
        if s.get("sub"):
            prims.append(_p("text", x + (bw - tw) / 2, y + bh / 2 + 2, tw, 30,
                            text=str(s["sub"]), font_size=12, color="$muted", align="center"))
        prims.append(_p("ellipse", x - 15, y - 15, 30, 30, fill=color))
        prims.append(_p("text", x - 15, y - 10, 30, 22, text=str(i + 1), font_size=13,
                        bold=True, color="#FFFFFF", align="center"))
        sid = str(s.get("id") or f"S{i+1}")
        pos[sid] = (x + bw / 2, y + bh / 2); sizes[sid] = (bw, bh)
        badges.append((x - 15, y - 15, 30, 30))
    edges = [e for e in (spec.get("edges") or []) if isinstance(e, dict)
             and str(e.get("from")) in pos and str(e.get("to")) in pos]
    if not edges:
        ids = [str(s.get("id") or f"S{i+1}") for i, s in enumerate(steps)]
        edges = []
        for i in range(len(ids) - 1):
            stype = str(steps[i].get("type") or "").lower()
            _lbl = str(steps[i].get("label") or "").lower()
            label = ("Hết" if ("còn" in _lbl or "lặp" in _lbl) else "Đúng") if stype == "decision" else ""
            edges.append({"from": ids[i], "to": ids[i + 1], "label": label, "flow": "control"})
        # Nhánh sai/vòng lặp mặc định: decision cuối quay lại bước xử lý trước nó.
        for i, s in enumerate(steps):
            if str(s.get("type") or "").lower() == "decision" and i >= 2 and kind != "error_flow":
                edges.append({"from": ids[i], "to": ids[i - 1], "label": "Còn — lặp", "flow": "feedback"})
                break
        if kind == "error_flow" and len(ids) >= 6:
            edges = [
                {"from": ids[0], "to": ids[1], "label": "", "flow": "control"},
                {"from": ids[1], "to": ids[5], "label": "Đúng", "flow": "control"},
                {"from": ids[1], "to": ids[2], "label": "Sai — ngoại lệ", "flow": "feedback"},
                {"from": ids[2], "to": ids[3], "label": "", "flow": "control"},
                {"from": ids[3], "to": ids[4], "label": "Còn lượt", "flow": "feedback"},
                {"from": ids[4], "to": ids[0], "label": "Thử lại", "flow": "feedback"},
                {"from": ids[3], "to": ids[5], "label": "Hết lượt", "flow": "feedback"},
                {"from": ids[5], "to": ids[6], "label": "", "flow": "control"}][:len(ids) + 2]
    used = _edge_prims(prims, pos, sizes, edges, channel_y=806.0, avoid=badges)
    _legend(prims, used)
    return prims


def _gen_sequence(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Sơ đồ tuần tự"))
    actors = [a for a in (spec.get("actors") or spec.get("nodes") or []) if isinstance(a, dict)][:6]
    if not actors:
        actors = [{"id": "USER", "label": "Người dùng", "icon": "user"},
                  {"id": "UI", "label": "Giao diện", "icon": "api"},
                  {"id": "SVC", "label": "Dịch vụ", "icon": "gear"},
                  {"id": "DB", "label": "Cơ sở dữ liệu", "icon": "database"}]
    msgs = [m for m in (spec.get("messages") or spec.get("edges") or []) if isinstance(m, dict)][:9]
    if not msgs:
        ids = [str(a.get("id") or f"A{i+1}") for i, a in enumerate(actors)]
        msgs = [{"from": ids[0], "to": ids[1], "label": "1. Gửi yêu cầu"},
                {"from": ids[1], "to": ids[2], "label": "2. Gọi xử lý"},
                {"from": ids[2], "to": ids[3], "label": "3. Truy vấn dữ liệu"},
                {"from": ids[3], "to": ids[2], "label": "4. Trả bản ghi", "type": "return"},
                {"from": ids[2], "to": ids[1], "label": "5. Kết quả", "type": "return"},
                {"from": ids[1], "to": ids[0], "label": "6. Hiển thị", "type": "return"}]
    palette = _palette(theme)
    n = len(actors)
    xs = [180 + i * (1240 / max(1, n - 1)) if n > 1 else 800 for i in range(n)]
    x_of = {str(a.get("id") or f"A{i+1}"): xs[i] for i, a in enumerate(actors)}
    for i, a in enumerate(actors):
        cx, color = xs[i], palette[i % len(palette)]
        prims.append(_p("round_rect", cx - 118, 262, 236, 84, fill="$surface",
                        line=color, line_width=2.2, radius=14))
        prims.append(_p("icon", cx - 104, 286, 34, 34, name=str(a.get("icon") or "code"),
                        line=color, line_width=2.0))
        prims.append(_p("text", cx - 60, 278, 168, 30, text=str(a.get("label") or ""),
                        font_size=16, bold=True, color="$text"))
        prims.append(_p("text", cx - 60, 308, 168, 26, text=str(a.get("sub") or a.get("id") or ""),
                        font="Consolas", font_size=11.5, color="$muted"))
        prims.append(_p("line", cx, 346, 2, 452, points=[[cx, 346], [cx, 798]],
                        line="$muted", line_width=1.6, dash="dash"))
    step = 452 / max(1, len(msgs))
    for i, m in enumerate(msgs):
        y = 386 + i * step
        x1, x2 = x_of.get(str(m.get("from"))), x_of.get(str(m.get("to")))
        if x1 is None or x2 is None:
            continue
        mtype = str(m.get("type") or "call").lower()
        color = "$muted" if mtype == "return" else "$accent"
        dash = "dash" if mtype in ("return", "async") else "solid"
        if x1 == x2:  # tự gọi: vòng nhỏ bên phải lifeline
            _arrow(prims, [[x1, y], [x1 + 74, y], [x1 + 74, y + 30], [x1 + 6, y + 30]], color, dash)
            prims.append(_p("text", x1 + 86, y - 4, 300, 28, text=str(m.get("label") or ""),
                            font_size=13, bold=True, color="$text"))
        else:
            prims.append(_p("rect", x2 - 7, y - 6, 14, min(44.0, step - 8),
                            fill="$accent", alpha=0.18))
            _arrow(prims, [[x1, y], [x2, y]], color, dash, 2.6)
            prims.append(_p("text", min(x1, x2) + 14, y - 32, abs(x2 - x1) - 28, 28,
                            text=str(m.get("label") or ""), font_size=13.5, bold=True,
                            color="$text", align="center"))
    return prims


def _gen_class_like(slide: dict, theme: dict, spec: dict, kind: str) -> list[dict]:
    """Sơ đồ lớp + ERD: hộp có ngăn thuộc tính/phương thức hoặc trường dữ liệu."""
    prims: list[dict] = []
    is_erd = kind == "erd_diagram"
    _header(prims, slide, theme, str(spec.get("kicker") or ("Sơ đồ quan hệ dữ liệu (ERD)" if is_erd else "Sơ đồ lớp")))
    items = [c for c in (spec.get("classes") or spec.get("entities") or spec.get("nodes") or [])
             if isinstance(c, dict)][:6]
    if not items:
        items = ([{"id": "USER", "name": "users", "fields": ["id · PK", "email · duy nhất", "created_at"]},
                  {"id": "ORDER", "name": "orders", "fields": ["id · PK", "user_id · FK", "total", "status"]},
                  {"id": "ITEM", "name": "order_items", "fields": ["id · PK", "order_id · FK", "sku", "qty"]}]
                 if is_erd else
                 [{"id": "BASE", "name": "BaseService", "stereotype": "abstract",
                   "attrs": ["- logger", "- config"], "methods": ["+ run()", "# validate()"]},
                  {"id": "SVC", "name": "ReportService", "attrs": ["- repo", "- renderer"],
                   "methods": ["+ create()", "+ export()"]},
                  {"id": "REPO", "name": "ReportRepository", "attrs": ["- db"],
                   "methods": ["+ save()", "+ find(id)"]}])
    palette = _palette(theme)
    cols = 3 if len(items) > 2 else max(1, len(items))
    rows = math.ceil(len(items) / cols)
    area_x, area_y, area_w, area_h = 72.0, 258.0, 1456.0, 528.0
    cell_w, cell_h = area_w / cols, area_h / rows
    pos: dict[str, tuple[float, float]] = {}
    sizes: dict[str, tuple[float, float]] = {}
    for i, c in enumerate(items):
        r, col = divmod(i, cols)
        _lines_n = len(c.get("fields") or c.get("attrs") or []) + len(c.get("methods") or []) + (1 if c.get("methods") else 0)
        bw = min(430.0, cell_w - 70)
        bh = min(cell_h - 56, max(190.0, 96 + max(3, _lines_n) * 27))
        x = area_x + col * cell_w + (cell_w - bw) / 2
        y = area_y + r * cell_h + (cell_h - bh) / 2
        color = palette[i % len(palette)]
        prims.append(_p("round_rect", x, y, bw, bh, fill="$surface", line=color,
                        line_width=2.2, radius=14))
        prims.append(_p("round_rect", x + 2, y + 2, bw - 4, 56, fill=color, alpha=0.14, radius=12))
        title = str(c.get("name") or c.get("label") or c.get("id") or "")
        if c.get("stereotype"):
            title = f"«{c['stereotype']}» {title}"
        prims.append(_p("text", x + 22, y + 12, bw - 44, 36, text=title,
                        font="Consolas", font_size=17, bold=True, color="$text"))
        lines: list[str] = []
        if is_erd:
            for f in (c.get("fields") or [])[:7]:
                if isinstance(f, dict):
                    key = f" · {f['key']}" if f.get("key") else ""
                    lines.append(f"{f.get('name','')} : {f.get('type','')}{key}".strip(" :"))
                else:
                    lines.append(str(f))
        else:
            lines = [str(a) for a in (c.get("attrs") or c.get("attributes") or [])[:4]]
            methods = [str(m) for m in (c.get("methods") or [])[:4]]
            if methods:
                lines.append("—" * 18)
                lines += methods
        prims.append(_p("text", x + 24, y + 72, bw - 48, bh - 88, text="\n".join(lines),
                        font="Consolas", font_size=13.5, color="$text", line_spacing=1.35))
        cid = str(c.get("id") or c.get("name") or f"C{i+1}")
        pos[cid] = (x + bw / 2, y + bh / 2); sizes[cid] = (bw, bh)
    rels = [e for e in (spec.get("relations") or spec.get("edges") or []) if isinstance(e, dict)
            and str(e.get("from")) in pos and str(e.get("to")) in pos]
    if not rels and len(items) > 1:
        ids = list(pos)
        rels = [{"from": ids[i + 1], "to": ids[i],
                 "label": "N — 1" if is_erd else "kế thừa / dùng", "flow": "control"}
                for i in range(len(ids) - 1)]
    used = _edge_prims(prims, pos, sizes, rels, channel_y=806.0)
    _legend(prims, used)
    return prims


def _gen_state(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Sơ đồ trạng thái"))
    states = [s for s in (spec.get("states") or spec.get("nodes") or []) if isinstance(s, dict)][:8]
    if not states:
        states = [{"id": "IDLE", "label": "Chờ", "sub": "idle", "type": "initial"},
                  {"id": "RUN", "label": "Đang chạy", "sub": "running"},
                  {"id": "PAUSE", "label": "Tạm dừng", "sub": "paused"},
                  {"id": "DONE", "label": "Hoàn tất", "sub": "done", "type": "final"},
                  {"id": "FAIL", "label": "Lỗi", "sub": "failed"}]
    palette = _palette(theme)
    cols = 3 if len(states) > 3 else max(1, len(states))
    rows = math.ceil(len(states) / cols)
    area_x, area_y, area_w, area_h = 72.0, 258.0, 1456.0, 528.0
    cell_w, cell_h = area_w / cols, area_h / rows
    pos: dict[str, tuple[float, float]] = {}
    sizes: dict[str, tuple[float, float]] = {}
    for i, s in enumerate(states):
        r, c = divmod(i, cols)
        if rows > 1 and r % 2 == 1:
            c = cols - 1 - c
        bw, bh = min(380.0, cell_w - 110), min(150.0, cell_h - 70)
        x = area_x + c * cell_w + (cell_w - bw) / 2
        y = area_y + r * cell_h + (cell_h - bh) / 2
        color = palette[i % len(palette)]
        prims.append(_p("round_rect", x, y, bw, bh, fill="$surface", line=color,
                        line_width=2.4, radius=42))
        stype = str(s.get("type") or "").lower()
        if stype == "initial":
            prims.append(_p("ellipse", x + 22, y + bh / 2 - 13, 26, 26, fill=color))
        if stype == "final":
            prims.append(_p("ellipse", x + 18, y + bh / 2 - 17, 34, 34, fill="",
                            line=color, line_width=2.4))
            prims.append(_p("ellipse", x + 27, y + bh / 2 - 8, 16, 16, fill=color))
        prims.append(_p("text", x + 40, y + bh / 2 - 36, bw - 80, 40,
                        text=str(s.get("label") or ""), font_size=19, bold=True,
                        color="$text", align="center"))
        if s.get("sub"):
            prims.append(_p("text", x + 40, y + bh / 2 + 6, bw - 80, 30, text=str(s["sub"]),
                            font="Consolas", font_size=12.5, color="$muted", align="center"))
        sid = str(s.get("id") or f"S{i+1}")
        pos[sid] = (x + bw / 2, y + bh / 2); sizes[sid] = (bw, bh)
    trans = [e for e in (spec.get("transitions") or spec.get("edges") or []) if isinstance(e, dict)
             and str(e.get("from")) in pos and str(e.get("to")) in pos]
    if not trans:
        ids = list(pos)
        if {"IDLE", "RUN", "PAUSE", "DONE", "FAIL"} <= set(ids):
            trans = [{"from": "IDLE", "to": "RUN", "label": "start", "flow": "control"},
                     {"from": "RUN", "to": "PAUSE", "label": "pause", "flow": "control"},
                     {"from": "PAUSE", "to": "RUN", "label": "resume", "flow": "feedback"},
                     {"from": "RUN", "to": "DONE", "label": "complete", "flow": "control"},
                     {"from": "RUN", "to": "FAIL", "label": "error", "flow": "feedback"},
                     {"from": "FAIL", "to": "IDLE", "label": "retry", "flow": "feedback"}]
        else:
            trans = [{"from": ids[i], "to": ids[i + 1], "label": "sự kiện", "flow": "control"}
                     for i in range(len(ids) - 1)]
    used = _edge_prims(prims, pos, sizes, trans, channel_y=806.0)
    _legend(prims, used)
    return prims


def _gen_folder_tree(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    _header(prims, slide, theme, str(spec.get("kicker") or "Cây thư mục / cấu trúc mã"))
    entries = [e for e in (spec.get("entries") or spec.get("tree") or []) if isinstance(e, (dict, str))][:16]
    if not entries:
        entries = [{"path": "app/", "note": "Mã chính"},
                   {"path": "main.py", "depth": 1, "note": "Điểm vào"},
                   {"path": "api/", "depth": 1, "note": "Tầng giao tiếp"},
                   {"path": "services/", "depth": 1, "note": "Logic nghiệp vụ"},
                   {"path": "data/", "depth": 1, "note": "Truy cập dữ liệu"},
                   {"path": "tests/", "note": "Kiểm thử tự động"},
                   {"path": "docs/", "note": "Tài liệu"},
                   {"path": "README.md", "note": "Hướng dẫn chạy"}]
    palette = _palette(theme)
    prims.append(_p("round_rect", 72, 258, 860, 528, fill="$surface", line="$border",
                    line_width=1.4, radius=16))
    prims.append(_p("rect", 72, 258, 860, 52, fill="$accent", alpha=0.12))
    prims.append(_p("text", 100, 270, 800, 30, text=str(spec.get("root") or "project/"),
                    font="Consolas", font_size=15, bold=True, color="$accent"))
    lines = []
    for e in entries:
        if isinstance(e, str):
            lines.append(e)
        else:
            depth = int(_num(e.get("depth"), 0))
            lines.append(("    " * depth + "|-- " if depth else "") + str(e.get("path") or e.get("name") or "").strip())
    prims.append(_p("text", 104, 330, 800, 440, text="\n".join(lines),
                    font="Consolas", font_size=16, color="$text", line_spacing=1.45))
    notes = [e for e in entries if isinstance(e, dict) and e.get("note")][:5]
    if spec.get("notes"):
        notes = [{"path": "", "note": str(n)} for n in list(spec["notes"])[:5]]
    y = 258.0
    for i, e in enumerate(notes):
        color = palette[i % len(palette)]
        prims.append(_p("round_rect", 972, y, 556, 92, fill="$surface", line="$border",
                        line_width=1.2, radius=14))
        prims.append(_p("rect", 972, y + 12, 10, 68, fill=color))
        prims.append(_p("text", 1006, y + 14, 500, 28,
                        text=str(e.get("path") or f"Ghi chú {i+1}").strip(),
                        font="Consolas", font_size=13, bold=True, color=color))
        prims.append(_p("text", 1006, y + 44, 500, 40, text=str(e.get("note") or ""),
                        font_size=14.5, color="$text"))
        y += 108
    return prims


def sample_code_deck(theme_id: str = "technical-blueprint") -> dict[str, Any]:
    """Deck mẫu sơ đồ code: lưu đồ + tuần tự + lớp/ERD."""
    anim = {"enabled": True, "transition": "fade", "entrance": "fade",
            "stagger_ms": 70, "duration_ms": 420}
    return {"title": "Sơ đồ code mẫu", "theme": theme_id, "slides": [
        {"layout": "graphic", "title": "Thuật toán xử lý yêu cầu: kiểm tra trước, lặp có điều kiện dừng",
         "conclusion": "Còn phần tử thì quay lại xử lý, hết mới xuất kết quả.",
         "graphic_spec": {"kind": "code_flowchart"}, "animation": anim,
         "source": "Dữ kiện mẫu minh họa", "notes": "Đi theo số thứ tự, nhấn nhánh điều kiện."},
        {"layout": "graphic", "title": "Luồng gọi API: giao diện, dịch vụ, dữ liệu, trả kết quả",
         "conclusion": "Mũi tên nét đứt là phản hồi, đọc từ trên xuống theo thời gian.",
         "graphic_spec": {"kind": "sequence_diagram"}, "animation": anim,
         "source": "Dữ kiện mẫu minh họa", "notes": "Chỉ vào từng lifeline khi trình bày."},
        {"layout": "graphic", "title": "Quan hệ dữ liệu: một người dùng có nhiều đơn, mỗi đơn nhiều dòng",
         "conclusion": "Khóa ngoại đặt ở phía nhiều (N), khóa chính ở phía một (1).",
         "graphic_spec": {"kind": "erd_diagram"}, "animation": anim,
         "source": "Dữ kiện mẫu minh họa", "notes": "Giải thích PK/FK trước khi vào chi tiết bảng."}]}


_GENERATORS = {
    "cover_art": _gen_cover, "system_diagram": _gen_system, "process_flow": _gen_process,
    "donut_infographic": _gen_donut, "bar_infographic": _gen_bars,
    "cross_section": _gen_cross_section, "timeline_graphic": _gen_timeline,
    "optical_system": _gen_optical,
    "code_flowchart": lambda slide, theme, spec: _gen_flowchart(slide, theme, spec, "code_flowchart"),
    "error_flow": lambda slide, theme, spec: _gen_flowchart(slide, theme, spec, "error_flow"),
    "sequence_diagram": _gen_sequence,
    "class_diagram": lambda slide, theme, spec: _gen_class_like(slide, theme, spec, "class_diagram"),
    "erd_diagram": lambda slide, theme, spec: _gen_class_like(slide, theme, spec, "erd_diagram"),
    "state_diagram": _gen_state, "folder_tree": _gen_folder_tree,
    **{k: (lambda kind: lambda slide, theme, spec: _gen_architecture(slide, theme, spec, kind))(k)
       for k in ARCHITECTURE_DOMAINS},
}

# Hiệu ứng tiết chế cho báo cáo kỹ thuật.
TRANSITIONS = ("none", "fade", "push", "wipe", "morph")
ENTRANCE_EFFECTS = ("none", "fade", "fly_in", "wipe", "zoom")


def normalize_animation(raw: Any) -> dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    transition = str(raw.get("transition") or "fade").lower()
    entrance = str(raw.get("entrance") or "fade").lower()
    return {
        "enabled": bool(raw.get("enabled", True)),
        "transition": transition if transition in TRANSITIONS else "fade",
        "entrance": entrance if entrance in ENTRANCE_EFFECTS else "fade",
        "stagger_ms": max(0, min(600, int(_num(raw.get("stagger_ms"), 90)))),
        "duration_ms": max(150, min(2000, int(_num(raw.get("duration_ms"), 450)))),
    }


def _scale_prims(prims: list[dict[str, Any]], canvas_w: float, canvas_h: float) -> dict[str, float]:
    """Đặt scene thiết kế 1600x900 vào canvas khổ thật bằng MỘT hệ số.

    Không kéo hai trục khác nhau (nguyên nhân khối/chữ méo, vỡ bố cục ở
    4:3/A4/custom): nội dung co giãn đều, căn giữa; riêng nền phủ toàn khổ.
    Cỡ chữ/nét/bo góc co cùng hệ số để chữ luôn vừa đúng hộp của nó.
    """
    k = min(canvas_w / CANVAS_W, canvas_h / CANVAS_H)
    ox = (canvas_w - CANVAS_W * k) / 2.0
    oy = (canvas_h - CANVAS_H * k) / 2.0
    for p in prims:
        is_background = (p.get("x", 0) <= 0 and p.get("y", 0) <= 0
                         and p.get("w", 0) >= CANVAS_W - 4 and p.get("h", 0) >= CANVAS_H - 4
                         and not p.get("text"))
        if is_background:
            p["x"], p["y"], p["w"], p["h"] = 0.0, 0.0, canvas_w, canvas_h
            continue
        p["x"] = ox + p["x"] * k; p["w"] *= k
        p["y"] = oy + p["y"] * k; p["h"] *= k
        if p.get("points"):
            p["points"] = [[ox + q[0] * k, oy + q[1] * k] for q in p["points"]]
        if p.get("radius"):
            p["radius"] *= k
        if p.get("line_width"):
            p["line_width"] *= k
        if p.get("font_size"):
            p["font_size"] = round(float(p["font_size"]) * k, 3)
        chart = p.get("chart") if isinstance(p.get("chart"), dict) else None
        if chart and chart.get("font_size"):
            chart["font_size"] = round(float(chart["font_size"]) * k, 3)
    return {"scale": k, "offset_x": ox, "offset_y": oy,
            "design_w": CANVAS_W, "design_h": CANVAS_H}



# ------------------------------------------- Thẩm mỹ tất định (bù model yếu)
_TYPE_SCALE = (10.5, 11.5, 12.5, 13.5, 15.5, 17.0, 19.0, 22.0, 27.0, 34.0, 44.0, 54.0)


def score_scene_aesthetics(prims: list[dict[str, Any]], theme: dict[str, Any] | None = None, fit_scale: float = 1.0) -> dict[str, Any]:
    """Chấm thẩm mỹ 0–100 tất định: căn lề/lưới, chồng chữ, phân cấp,
    mật độ, số màu. Không cần AI — cùng scene luôn cùng điểm."""
    texts = [p for p in prims if p.get("text")]
    shapes = [p for p in prims if p["type"] not in ("text", "icon")
              and not (p["w"] >= CANVAS_W - 4 and p["h"] >= CANVAS_H - 4)]
    score = 100.0
    reasons: list[str] = []
    if not texts:
        return {"score": 0, "reasons": ["không có chữ"]}
    # Căn lưới 8px + mép thẳng hàng
    off_grid = sum(1 for p in prims if p["type"] != "line"
                   and (abs(p["x"] % 4) > 1 and abs(p["x"] % 4) < 3))
    if off_grid:
        pen = min(6.0, off_grid * 0.6); score -= pen
        reasons.append(f"{off_grid} khối lệch lưới")
    lefts = [round(p["x"]) for p in texts if p["w"] > 300]
    if lefts:
        from collections import Counter
        common = Counter(lefts).most_common(1)[0][1]
        if len(lefts) <= 12 and common / len(lefts) < 0.35:
            score -= 10; reasons.append("mép trái chữ không thẳng hàng")
    # Chồng chữ
    overlaps = 0
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if _overlap(a, b) > 0.18 * min(a["w"] * a["h"], b["w"] * b["h"]):
                overlaps += 1
    if overlaps:
        score -= min(30.0, overlaps * 10); reasons.append(f"{overlaps} cặp chữ chồng nhau")
    # Tràn chữ (đo font thật)
    overflow = 0
    for p in texts:
        lines = wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 8 * fit_scale)
        if len(lines) * p["font_size"] * PT_TO_PX * p["line_spacing"] + 6 * fit_scale > p["h"] + 14 * fit_scale:
            overflow += 1
    if overflow:
        score -= min(24.0, overflow * 8); reasons.append(f"{overflow} khối tràn chữ")
    # Phân cấp: phải có chữ lớn làm điểm nhấn, không quá nhiều cỡ chữ lạ
    sizes = [p["font_size"] for p in texts]
    if max(sizes) < 20 * fit_scale:
        score -= 12; reasons.append("không có điểm nhấn chữ lớn")
    odd_sizes = sum(1 for v in sizes if min(abs(v - t * fit_scale) for t in _TYPE_SCALE) > 1.1 * fit_scale)
    if odd_sizes:
        score -= min(8.0, odd_sizes * 1.5); reasons.append(f"{odd_sizes} cỡ chữ ngoài thang chuẩn")
    # Mật độ + số màu
    if len(prims) > 140:
        score -= 10; reasons.append("quá nhiều khối, rối mắt")
    colors = {p.get("fill") for p in shapes if p.get("fill")}
    if theme:
        theme_colors = {str(theme.get(k) or "").upper() for k in
                        ("bg_color", "surface_color", "surface_alt_color", "accent_color",
                         "accent_secondary", "border_color", "text_color", "muted_color")}
        theme_colors |= {str(c).upper() for c in (theme.get("chart_palette") or [])}
        foreign = {c for c in colors if c and c.upper() not in theme_colors}
        if len(foreign) > 2:
            score -= min(16.0, (len(foreign) - 2) * 5)
            reasons.append(f"{len(foreign)} màu ngoài hệ theme")
    if len(colors) > 7:
        score -= min(12.0, (len(colors) - 7) * 2); reasons.append(f"{len(colors)} màu nền, quá nhiều")
    # Lề an toàn cho chữ
    edge = sum(1 for p in texts if fit_scale >= 0.999 and (p["x"] < 24 or p["x"] + p["w"] > CANVAS_W - 24))
    if edge:
        score -= min(12.0, edge * 4); reasons.append(f"{edge} khối chữ sát mép")
    return {"score": max(0, round(score)), "reasons": reasons}


def beautify_primitives(prims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Căn lưới 8px, thẳng mép gần nhau, chuẩn cỡ chữ về thang — sửa hình học
    tất định cho primitive model yếu tự đặt tọa độ."""
    for p in prims:
        if p["type"] not in ("line", "connector", "polyline", "polygon") \
                and not (p["w"] >= CANVAS_W - 4 and p["h"] >= CANVAS_H - 4):
            p["x"] = round(p["x"] / 8.0) * 8.0
            p["y"] = round(p["y"] / 8.0) * 8.0
    lefts = sorted({round(p["x"]) for p in prims if p.get("text") and p["w"] > 60})
    for p in prims:
        if p["type"] in ("line", "connector", "polyline", "polygon"):
            continue
        if p["w"] >= CANVAS_W - 4 and p["h"] >= CANVAS_H - 4:
            continue
        for key in ("x", "y"):
            p[key] = round(p[key] / 8.0) * 8.0
        if p.get("text") and p["w"] > 60:
            near = [v for v in lefts if abs(v - p["x"]) <= 16]
            if near:
                p["x"] = float(min(near, key=lambda v: abs(v - p["x"])))
            p["font_size"] = min(_TYPE_SCALE, key=lambda t: abs(t - p["font_size"]))
    return prims


def _rebuild_freeform_deterministic(slide: dict, theme: dict,
                                    prims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Scene tự do quá xấu: giữ nội dung model đã quyết, app dựng lại bằng
    mẫu bố cục khóa sẵn (quy trình hoặc sơ đồ khối) — hình học đẹp tất định."""
    skip = {str(slide.get("title") or "").strip(), str(slide.get("conclusion") or "").strip()}
    labels: list[str] = []
    for p in sorted(prims, key=lambda q: (q["y"], q["x"])):
        t = str(p.get("text") or "").strip()
        if t and t not in skip and t not in labels and len(t) <= 90:
            labels.append(t)
    labels = labels[:6] or [str(slide.get("title") or "Nội dung")]
    has_links = any(p["type"] in ("connector", "line") for p in prims)
    if has_links and len(labels) >= 3:
        nodes = [{"id": f"n{i+1}", "layer": "main", "code": f"BLK-{i+1:02d}",
                  "label": t[:42], "sub": "", "icon": "box"} for i, t in enumerate(labels)]
        edges = [{"from": f"n{i+1}", "to": f"n{i+2}", "label": "", "flow": "data"}
                 for i in range(len(nodes) - 1)]
        spec = {"kind": "architecture_diagram",
                "layers": [{"id": "main", "label": "Hệ thống"}],
                "nodes": nodes, "edges": edges}
        raw = _GENERATORS["architecture_diagram"](slide, theme, spec)
    else:
        steps = [{"title": t[:42], "detail": "", "duration": "", "owner": ""}
                 for t in labels[:5]]
        raw = _GENERATORS["process_flow"](slide, theme, {"kind": "process_flow", "steps": steps})
    _footer(raw, slide, 1, 1)
    rebuilt, _ = validate_graphics(raw, theme)
    return rebuilt


def compile_scene(slide: dict[str, Any], theme: dict[str, Any], *, number: int = 1, total: int = 1,
                  slide_w_in: float = 13.333, slide_h_in: float = 7.5, logo_path: str = "") -> dict[str, Any]:
    """Biên dịch MỌI slide thành một scene duy nhất cho live view + PPTX.

    Slide đồ họa dùng graphic_spec/graphics; slide thường/kỹ thuật dùng
    generator layout trong app.scene_layouts. Không còn renderer riêng.
    """
    if not isinstance(slide, dict):
        slide = {}
    spec = slide.get("graphic_spec") if isinstance(slide.get("graphic_spec"), dict) else None
    raw_graphics = slide.get("graphics")
    layout = str(slide.get("layout") or "agenda").lower()
    issues: list[str] = []
    aesthetic: dict[str, Any] = {}
    if raw_graphics:
        kind = "freeform"
        prims, issues = validate_graphics(raw_graphics, theme)
        if not any(p["type"] == "rect" and p["w"] >= CANVAS_W - 4 and p["h"] >= CANVAS_H - 4 for p in prims):
            prims.insert(0, normalize_primitive(_p("rect", 0, 0, CANVAS_W, CANVAS_H, fill="$bg", z=-1), theme, -1))
        # Bù model yếu: căn lưới/chuẩn cỡ chữ tất định, chấm thẩm mỹ,
        # xấu (<70) thì dựng lại bằng mẫu khóa sẵn, giữ nội dung model quyết.
        prims = beautify_primitives(prims)
        aesthetic = score_scene_aesthetics(prims, theme)
        if aesthetic["score"] < 75:
            rebuilt = _rebuild_freeform_deterministic(slide, theme, prims)
            new_score = score_scene_aesthetics(rebuilt, theme)
            if new_score["score"] > aesthetic["score"]:
                prims = rebuilt
                aesthetic = {**new_score, "rebuilt": True,
                             "before_score": aesthetic["score"],
                             "before_reasons": aesthetic["reasons"]}
    elif spec is not None or layout == "graphic":
        kind = str((spec or {}).get("kind") or "system_diagram").lower()
        if kind not in GRAPHIC_KINDS:
            kind = "system_diagram"
        raw_prims = _GENERATORS[kind](slide, theme, spec or {})
        if kind != "cover_art":
            _footer(raw_prims, slide, number, total)
        prims, issues = validate_graphics(raw_prims, theme)
    else:
        kind = layout
        from app.scene_layouts import compile_layout_scene
        prims, issues = validate_graphics(compile_layout_scene(slide, theme, number, total), theme)
    # --- Chỉnh sửa trực tiếp trên live view: override + khối thêm tay ---
    overrides = slide.get("scene_overrides") if isinstance(slide.get("scene_overrides"), dict) else {}
    if overrides:
        kept = []
        for p in prims:
            ov = overrides.get(p.get("id"))
            if isinstance(ov, dict):
                if ov.get("deleted"):
                    continue
                merged = dict(p)
                for k in ("x", "y", "w", "h", "text", "fill", "line", "color",
                          "font_size", "bold", "z", "radius", "alpha"):
                    if k in ov:
                        merged[k] = ov[k]
                p = normalize_primitive(merged, theme, int(str(p.get("id", "g0"))[1:] or 0)
                                        if str(p.get("id", "")).startswith("g") else 0)
                p["id"] = merged.get("id")
                if "z" in ov:
                    p["z"] = ov["z"]
            kept.append(p)
        prims = kept
    added = slide.get("scene_added") if isinstance(slide.get("scene_added"), list) else []
    for raw in added:
        if isinstance(raw, dict) and not raw.get("deleted"):
            np_ = normalize_primitive(raw, theme, 900 + len(prims))
            np_["id"] = str(raw.get("id") or np_["id"])
            prims.append(np_)
    # Hệ số phóng chữ từ Cài đặt font: áp một lần lên scene dùng chung
    # nên live view và PPTX luôn cùng cỡ chữ.
    try:
        factor = max(0.7, min(1.6, float(theme.get("font_size_factor", 1.0))))
    except (TypeError, ValueError):
        factor = 1.0
    if abs(factor - 1.0) > 1e-9:
        for p in prims:
            if p.get("font_size"):
                p["font_size"] = round(max(6.0, min(120.0, float(p["font_size"]) * factor)), 2)
            if p.get("type") == "chart" and isinstance(p.get("chart"), dict):
                p["chart"]["font_size"] = round(11.0 * factor, 2)
    prims.sort(key=lambda q: q.get("z", 0))
    canvas_w = round(max(4.0, float(slide_w_in)) * PX_PER_INCH, 2)
    canvas_h = round(max(4.0, float(slide_h_in)) * PX_PER_INCH, 2)
    fit = _scale_prims(prims, canvas_w, canvas_h)
    animation = normalize_animation(slide.get("animation") or (spec or {}).get("animation"))
    if animation["enabled"] and animation["entrance"] != "none":
        order = 0
        for p in prims:
            if p["w"] >= canvas_w - 4 and p["h"] >= canvas_h - 4:
                p["animation"] = {"effect": "none", "order": -1, "delay_ms": 0, "duration_ms": 0}
            else:
                p["animation"] = {"effect": animation["entrance"], "order": order,
                                  "delay_ms": order * animation["stagger_ms"],
                                  "duration_ms": animation["duration_ms"]}
                order += 1
    if not aesthetic:
        aesthetic = score_scene_aesthetics(prims, theme, fit["scale"])
    scene = {
        "schema": "irs.scene.v2", "kind": kind, "layout": layout,
        "canvas": {"w": canvas_w, "h": canvas_h}, "fit": fit,
        "slide_inches": {"w": float(slide_w_in), "h": float(slide_h_in)},
        "pt_to_px": PX_PER_INCH / 72.0,
        "background": str(theme.get("bg_color") or "#FFFFFF"),
        "primitives": prims, "animation": animation,
        "validate_issues": issues, "aesthetic": aesthetic,
        "font_substituted": any(p.get("font_substituted") for p in prims), "logo_path": str(logo_path or ""),
    }
    qc_scene(scene, autofix=True)
    return scene


# ------------------------------------------------------- Renderer PPTX native
def _rgb(hex_color: str):
    from pptx.dml.color import RGBColor
    s = hex_color.lstrip("#")
    return RGBColor(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _set_alpha(shape: Any, alpha: float) -> None:
    if alpha >= 0.999:
        return
    from pptx.oxml.ns import qn
    srgb = shape.fill._xPr.find(qn("a:solidFill"))
    if srgb is None:
        return
    clr = srgb.find(qn("a:srgbClr"))
    if clr is None:
        return
    a = clr.makeelement(qn("a:alpha"), {"val": str(int(alpha * 100000))})
    clr.append(a)


def _style_shape(shape: Any, p: dict[str, Any]) -> None:
    from pptx.util import Pt
    if p.get("fill"):
        shape.fill.solid()
        shape.fill.fore_color.rgb = _rgb(p["fill"])
        _set_alpha(shape, p["alpha"])
    else:
        shape.fill.background()
    if p.get("line") and p["line_width"] > 0:
        shape.line.color.rgb = _rgb(p["line"])
        shape.line.width = Pt(p["line_width"])
        if p["dash"] != "solid":
            _set_dash(shape.line, p["dash"])
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    if p.get("rotation"):
        shape.rotation = p["rotation"]


def _set_dash(line: Any, dash: str) -> None:
    from pptx.oxml.ns import qn
    ln = line._get_or_add_ln()
    el = ln.makeelement(qn("a:prstDash"), {"val": "dash" if dash == "dash" else "sysDot"})
    ln.append(el)


def _add_arrowhead(connector: Any, *, start: bool = False, end: bool = True) -> None:
    from pptx.oxml.ns import qn
    ln = connector.line._get_or_add_ln()
    for tag, on in (("a:headEnd", start), ("a:tailEnd", end)):
        if on:
            el = ln.makeelement(qn(tag), {"type": "triangle", "w": "med", "len": "med"})
            ln.append(el)


def render_scene_pptx(slide: Any, scene: dict[str, Any], slide_w_in: float, slide_h_in: float) -> list[int]:
    """Dựng scene thành hình khối native sửa được. Trả về shape id theo thứ tự primitive."""
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    canvas = scene.get('canvas') or {}
    sx = slide_w_in / float(canvas.get('w') or CANVAS_W)
    sy = slide_h_in / float(canvas.get('h') or CANVAS_H)
    fit_scale = float((scene.get('fit') or {}).get('scale') or 1.0)
    shape_ids: list[int] = []
    autoshape = {
        "rect": MSO_SHAPE.RECTANGLE, "round_rect": MSO_SHAPE.ROUNDED_RECTANGLE,
        "ellipse": MSO_SHAPE.OVAL, "triangle": MSO_SHAPE.ISOSCELES_TRIANGLE,
        "diamond": MSO_SHAPE.DIAMOND, "hexagon": MSO_SHAPE.HEXAGON,
        "pentagon": MSO_SHAPE.REGULAR_PENTAGON, "chevron": MSO_SHAPE.CHEVRON,
        "arrow": MSO_SHAPE.RIGHT_ARROW, "donut": MSO_SHAPE.BLOCK_ARC,
        "pie": MSO_SHAPE.PIE,
    }
    for p in scene["primitives"]:
        shape = None
        ptype = p["type"]
        if ptype in autoshape:
            shape = slide.shapes.add_shape(autoshape[ptype], Inches(p["x"] * sx), Inches(p["y"] * sy),
                                           Inches(p["w"] * sx), Inches(p["h"] * sy))
            if ptype == "round_rect":
                try:
                    shape.adjustments[0] = max(0.0, min(0.5, p.get("radius", 14) / max(1.0, min(p["w"], p["h"]))))
                except Exception:
                    pass
            if ptype in ("pie", "donut"):
                # adjustment: adj1/adj2 góc (60000 = 1 độ), adj3 độ dày vòng.
                try:
                    shape.adjustments[0] = (p["start_angle"] % 360) * 60000
                    shape.adjustments[1] = ((p["start_angle"] + p["sweep_angle"]) % 360) * 60000
                    if ptype == "donut":
                        shape.adjustments[2] = (1.0 - p.get("hole_ratio", 0.58)) / 2.0
                except Exception:
                    pass
            _style_shape(shape, p)
            shape.text_frame.clear()
        elif ptype in ("line", "connector", "polyline", "polygon"):
            pts = p["points"]
            if ptype == "polygon":
                builder = slide.shapes.build_freeform(Inches(pts[0][0] * sx), Inches(pts[0][1] * sy), scale=1.0)
                builder.add_line_segments([(Inches(q[0] * sx), Inches(q[1] * sy)) for q in pts[1:]], close=True)
                shape = builder.convert_to_shape()
                _style_shape(shape, p)
            else:
                for a, b in zip(pts, pts[1:]):
                    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                                      Inches(a[0] * sx), Inches(a[1] * sy),
                                                      Inches(b[0] * sx), Inches(b[1] * sy))
                    conn.line.color.rgb = _rgb(p["line"] or "#000000")
                    conn.line.width = Pt(max(0.5, p["line_width"]))
                    if p["dash"] != "solid":
                        _set_dash(conn.line, p["dash"])
                    conn.shadow.inherit = False
                    shape = conn
                if shape is not None and (p.get("arrow_start") or p.get("arrow_end")):
                    _add_arrowhead(shape, start=bool(p.get("arrow_start")), end=bool(p.get("arrow_end")))
        elif ptype == "chart":
            from pptx.chart.data import CategoryChartData
            from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
            chart = p.get("chart") or {}
            cats = chart.get("categories") or []
            series = chart.get("series") or []
            if cats and series:
                data = CategoryChartData()
                data.categories = cats
                for sr in series:
                    vals = list(sr.get("values") or [])[:len(cats)]
                    vals += [0] * (len(cats) - len(vals))
                    data.add_series(sr.get("name") or "Chuỗi", vals)
                ctype = {"line": XL_CHART_TYPE.LINE_MARKERS, "pie": XL_CHART_TYPE.PIE}.get(
                    chart.get("type"), XL_CHART_TYPE.COLUMN_CLUSTERED)
                gf = slide.shapes.add_chart(ctype, Inches(p["x"] * sx), Inches(p["y"] * sy),
                                            Inches(p["w"] * sx), Inches(p["h"] * sy), data)
                ch = gf.chart
                ch.has_title = False
                ch.has_legend = len(series) > 1 or chart.get("type") == "pie"
                if ch.has_legend:
                    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
                    ch.legend.include_in_layout = False
                    ch.legend.font.name = chart.get("font") or DEFAULT_FONT
                    ch.legend.font.size = Pt(float(chart.get("font_size") or 11))
                    ch.legend.font.color.rgb = _rgb(chart.get("text_color") or "#111111")
                try:
                    ch.plots[0].has_data_labels = True
                except Exception:
                    pass
                palette = chart.get("palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
                for si, sr in enumerate(ch.series):
                    try:
                        sr.format.fill.solid()
                        sr.format.fill.fore_color.rgb = _rgb(palette[si % len(palette)])
                        sr.format.line.color.rgb = _rgb(palette[si % len(palette)])
                        sr.format.line.width = Pt(2.5)
                    except Exception:
                        pass
                    try:
                        sr.has_data_labels = True
                        dl = sr.data_labels
                        dl.show_value = True
                        dl.position = XL_LABEL_POSITION.OUTSIDE_END
                        dl.font.name = chart.get("font") or DEFAULT_FONT
                        dl.font.size = Pt(float(chart.get("font_size") or 11))
                        dl.font.bold = True
                        dl.font.color.rgb = _rgb(palette[si % len(palette)])
                    except Exception:
                        pass
                try:
                    for axis in (ch.category_axis, ch.value_axis):
                        axis.tick_labels.font.name = chart.get("font") or DEFAULT_FONT
                        axis.tick_labels.font.size = Pt(float(chart.get("font_size") or 11))
                        axis.tick_labels.font.color.rgb = _rgb(chart.get("muted_color") or "#555555")
                    ch.value_axis.has_major_gridlines = True
                except Exception:
                    pass
                shape = gf
        elif ptype == "table":
            from pptx.enum.text import MSO_ANCHOR as _ANCHOR, PP_ALIGN as _ALIGN
            headers = p.get("headers") or []
            rows = p.get("rows") or []
            if headers:
                gf = slide.shapes.add_table(len(rows) + 1, len(headers),
                                            Inches(p["x"] * sx), Inches(p["y"] * sy),
                                            Inches(p["w"] * sx), Inches(p["h"] * sy))
                tbl = gf.table
                highlight = set(p.get("highlight_rows") or [])
                for ci, head in enumerate(headers):
                    cell = tbl.cell(0, ci)
                    cell.text = head
                    cell.fill.solid(); cell.fill.fore_color.rgb = _rgb(p.get("header_fill") or "#1E4D5C")
                    cell.vertical_anchor = _ANCHOR.MIDDLE
                    for para in cell.text_frame.paragraphs:
                        para.alignment = _ALIGN.CENTER if ci else _ALIGN.LEFT
                        for run in para.runs:
                            run.font.name = p.get("font") or DEFAULT_FONT
                            run.font.size = Pt(float(p.get("font_size") or 13)); run.font.bold = True
                            run.font.color.rgb = _rgb("#FFFFFF")
                for ri, row in enumerate(rows):
                    for ci in range(len(headers)):
                        cell = tbl.cell(ri + 1, ci)
                        val = row[ci] if ci < len(row) else ""
                        cell.text = val
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = _rgb(
                            "#FDE7E7" if ri in highlight else
                            (p.get("surface") if ri % 2 == 0 else p.get("surface_alt")) or "#FFFFFF")
                        cell.vertical_anchor = _ANCHOR.MIDDLE
                        for para in cell.text_frame.paragraphs:
                            para.alignment = _ALIGN.CENTER if ci else _ALIGN.LEFT
                            for run in para.runs:
                                run.font.name = p.get("font") or DEFAULT_FONT
                                run.font.size = Pt(float(p.get("font_size") or 13)); run.font.bold = ci == 0
                                run.font.color.rgb = _rgb("#7F1D1D" if ri in highlight else (p.get("text_color") or "#111111"))
                shape = gf
        elif ptype == "icon":
            scale = min(p["w"], p["h"]) / 24.0
            ox = p["x"] + (p["w"] - 24 * scale) / 2
            oy = p["y"] + (p["h"] - 24 * scale) / 2
            for path in ICON_PATHS.get(p["name"], []):
                for a, b in zip(path, path[1:]):
                    conn = slide.shapes.add_connector(
                        MSO_CONNECTOR.STRAIGHT,
                        Inches((ox + a[0] * scale) * sx), Inches((oy + a[1] * scale) * sy),
                        Inches((ox + b[0] * scale) * sx), Inches((oy + b[1] * scale) * sy))
                    conn.line.color.rgb = _rgb(p["line"] or "#000000")
                    conn.line.width = Pt(max(0.75, p["line_width"]))
                    conn.shadow.inherit = False
                    shape = conn
            if p["name"] == "clock":
                circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(p["x"] * sx), Inches(p["y"] * sy),
                                              Inches(p["w"] * sx), Inches(p["h"] * sy))
                circ.fill.background()
                circ.line.color.rgb = _rgb(p["line"] or "#000000")
                circ.line.width = Pt(max(0.75, p["line_width"]))
                circ.shadow.inherit = False
                circ.text_frame.clear()
                shape = circ
        if p.get("text"):
            # Chữ luôn là textbox riêng nằm đúng hộp scene (kể cả khi hình có chữ).
            tx = slide.shapes.add_textbox(Inches(p["x"] * sx), Inches(p["y"] * sy),
                                          Inches(p["w"] * sx), Inches(p["h"] * sy))
            tf = tx.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = Inches(4 * fit_scale * sx)
            tf.margin_top = tf.margin_bottom = Inches(2 * fit_scale * sy)
            tf.vertical_anchor = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE,
                                  "bottom": MSO_ANCHOR.BOTTOM}[p["valign"]]
            lines = p.get("_lines") or wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 8)
            for li, line in enumerate(lines):
                para = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
                para.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[p["align"]]
                para.line_spacing = p["line_spacing"]
                run = para.add_run()
                run.text = line
                run.font.name = p["font"]
                run.font.size = Pt(p["font_size"])
                run.font.bold = p["bold"]
                run.font.italic = p["italic"]
                run.font.color.rgb = _rgb(p["color"])
            if p.get("rotation"):
                tx.rotation = p["rotation"]
            shape = tx
        shape_ids.append(int(shape.shape_id) if shape is not None else -1)
    _apply_animation_xml(slide, scene, shape_ids)
    return shape_ids


def _apply_animation_xml(slide: Any, scene: dict[str, Any], shape_ids: list[int]) -> None:
    """Ghi transition + timing entrance thật vào XML slide (PowerPoint chạy được)."""
    anim = scene.get("animation") or {}
    if not anim.get("enabled"):
        return
    from lxml import etree
    from pptx.oxml.ns import qn

    sld = slide._element
    transition = anim.get("transition", "fade")
    if transition != "none":
        for old in sld.findall(qn("p:transition")):
            sld.remove(old)
        if transition == "morph":
            xml = (
                '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                'xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" spd="med" dur="700">'
                '<mc:AlternateContent><mc:Choice Requires="p14"><p14:morph option="byObject"/></mc:Choice>'
                '<mc:Fallback><p:fade thruBlk="1"/></mc:Fallback></mc:AlternateContent></p:transition>'
            )
        elif transition == "push":
            xml = ('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" dur="500">'
                   '<p:push dir="l"/></p:transition>')
        elif transition == "wipe":
            xml = ('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" dur="500">'
                   '<p:wipe dir="l"/></p:transition>')
        else:
            xml = ('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" dur="450">'
                   '<p:fade thruBlk="0"/></p:transition>')
        el = etree.fromstring(xml)
        # p:transition đứng sau p:cSld, trước p:timing.
        csld = sld.find(qn("p:cSld"))
        csld.addnext(el)
    entrance = anim.get("entrance", "fade")
    if entrance == "none":
        return
    effect_filter = {"fade": "fade", "wipe": "wipe(left)", "zoom": "fade"}.get(entrance, "fade")
    pars = []
    node_id = 10
    for p, sid in zip(scene["primitives"], shape_ids):
        pa = p.get("animation") or {}
        if pa.get("effect") in (None, "none") or sid < 0:
            continue
        delay = int(pa.get("delay_ms", 0))
        dur = int(pa.get("duration_ms", 450))
        node_id += 1
        if entrance == "fly_in":
            body = (
                f'<p:set><p:cBhvr><p:cTn id="{node_id+100}" dur="1" fill="hold">'
                f'<p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl>'
                f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
                f'<p:to><p:strVal val="visible"/></p:to></p:set>'
                f'<p:animMotion origin="layout" ptsTypes="" rAng="0" dur="{dur}" fill="hold">'
                f'<p:cBhvr><p:cTn id="{node_id+200}" dur="{dur}" fill="hold"/>'
                f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl>'
                f'<p:attrNameLst><p:attrName>ppt_x</p:attrName><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr>'
                f'<p:by x="0" y="-12000"/></p:animMotion>'
            )
        else:
            body = (
                f'<p:set><p:cBhvr><p:cTn id="{node_id+100}" dur="1" fill="hold">'
                f'<p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl>'
                f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
                f'<p:to><p:strVal val="visible"/></p:to></p:set>'
                f'<p:animEffect transition="in" filter="{effect_filter}">'
                f'<p:cBhvr><p:cTn id="{node_id+200}" dur="{dur}"/>'
                f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
            )
        pars.append(
            f'<p:par><p:cTn id="{node_id}" presetID="10" presetClass="entr" presetSubtype="0" '
            f'fill="hold" grpId="0" nodeType="withEffect">'
            f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>'
            f'<p:childTnLst>{body}</p:childTnLst></p:cTn></p:par>'
        )
    if not pars:
        return
    timing_xml = (
        '<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst>'
        '<p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
        '<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite" evt="onClick"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:stCondLst>'
        '<p:childTnLst><p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
        + "".join(pars) +
        '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
        '</p:childTnLst></p:cTn><p:prevCondLst><p:cond delay="indefinite" evt="onPrev"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        '<p:nextCondLst><p:cond delay="indefinite" evt="onNext"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
        '</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'
    )
    for old in sld.findall(qn("p:timing")):
        sld.remove(old)
    sld.append(etree.fromstring(timing_xml))


# --------------------------------------------------- Renderer PNG (kiểm chứng)
def _rgba(hex_color: str, alpha: float = 1.0) -> tuple[int, int, int, int]:
    s = hex_color.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(255 * alpha))


def _add_scene_logo(slide: Any, scene: dict[str, Any], slide_w_in: float, slide_h_in: float) -> None:
    logo = str(scene.get("logo_path") or "").strip()
    if not logo:
        return
    from pathlib import Path as _P
    from pptx.util import Inches as _In
    if _P(logo).is_file():
        try:
            slide.shapes.add_picture(logo, _In(0.45), _In(max(0.2, slide_h_in - 0.85)), height=_In(0.42))
        except Exception:
            pass


def render_scene_png_bytes(scene: dict[str, Any], width: int = 1600) -> bytes:
    """Render scene ra PNG bằng Pillow — cùng primitive/tọa độ/font với PPTX."""
    from PIL import Image, ImageDraw
    canvas = scene.get("canvas") or {}
    canvas_w = float(canvas.get("w") or CANVAS_W)
    canvas_h = float(canvas.get("h") or CANVAS_H)
    scale = width / canvas_w
    cs = float((scene.get("fit") or {}).get("scale") or 1.0)
    img = Image.new("RGB", (width, int(canvas_h * scale)), _rgba(scene["background"])[:3])
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    def X(v: float) -> float: return v * scale
    for p in scene["primitives"]:
        fill = _rgba(p["fill"], p["alpha"]) if p.get("fill") else None
        line = _rgba(p["line"], p["alpha"]) if p.get("line") else None
        lw = max(1, int(p["line_width"] * PT_TO_PX * scale))
        box = [X(p["x"]), X(p["y"]), X(p["x"] + p["w"]), X(p["y"] + p["h"])]
        t = p["type"]
        if t == "rect":
            d.rectangle(box, fill=fill, outline=line, width=lw)
        elif t == "round_rect":
            d.rounded_rectangle(box, radius=X(p.get("radius", 14)), fill=fill, outline=line, width=lw)
        elif t == "ellipse":
            d.ellipse(box, fill=fill, outline=line, width=lw)
        elif t in ("triangle", "diamond", "hexagon", "pentagon", "chevron", "arrow"):
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            shapes = {
                "triangle": [(x + w / 2, y), (x + w, y + h), (x, y + h)],
                "diamond": [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)],
                "hexagon": [(x + w * .25, y), (x + w * .75, y), (x + w, y + h / 2), (x + w * .75, y + h), (x + w * .25, y + h), (x, y + h / 2)],
                "pentagon": [(x + w / 2, y), (x + w, y + h * .38), (x + w * .81, y + h), (x + w * .19, y + h), (x, y + h * .38)],
                "chevron": [(x, y), (x + w - h / 2, y), (x + w, y + h / 2), (x + w - h / 2, y + h), (x, y + h), (x + h / 2, y + h / 2)],
                "arrow": [(x, y + h * .3), (x + w * .62, y + h * .3), (x + w * .62, y), (x + w, y + h / 2), (x + w * .62, y + h), (x + w * .62, y + h * .7), (x, y + h * .7)],
            }
            d.polygon([(X(a), X(b)) for a, b in shapes[t]], fill=fill, outline=line, width=lw)
        elif t in ("pie", "donut"):
            d.pieslice(box, start=p["start_angle"], end=p["start_angle"] + p["sweep_angle"], fill=fill, outline=line, width=lw)
            if t == "donut":
                hr = p.get("hole_ratio", 0.58)
                inset_x = p["w"] * (1 - hr) / 2; inset_y = p["h"] * (1 - hr) / 2
                d.ellipse([X(p["x"] + inset_x), X(p["y"] + inset_y), X(p["x"] + p["w"] - inset_x), X(p["y"] + p["h"] - inset_y)],
                          fill=_rgba(scene["background"]))
        elif t in ("line", "connector", "polyline", "polygon"):
            pts = [(X(a), X(b)) for a, b in p["points"]]
            if t == "polygon":
                d.polygon(pts, fill=fill, outline=line, width=lw)
            else:
                d.line(pts, fill=line, width=lw, joint="curve")
                for at_start, on in ((True, p.get("arrow_start")), (False, p.get("arrow_end"))):
                    if on and len(pts) >= 2:
                        tip = pts[0] if at_start else pts[-1]
                        prev = pts[1] if at_start else pts[-2]
                        ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
                        for da in (2.65, -2.65):
                            d.line([tip, (tip[0] + 20 * cs * scale * math.cos(ang + da),
                                           tip[1] + 20 * cs * scale * math.sin(ang + da))], fill=line, width=lw)
        elif t == "chart":
            chart = p.get("chart") or {}; cats = chart.get("categories") or []
            series = chart.get("series") or []; palette = chart.get("palette") or ["#B5381A"]
            vals = [v for sr in series for v in (sr.get("values") or [])]
            vmax = max(vals + [1.0]) * 1.12
            px, py = p["x"] + 70 * cs, p["y"] + 26 * cs
            pw, ph = p["w"] - 110 * cs, p["h"] - 110 * cs
            f = _pil_font(chart.get("font") or DEFAULT_FONT, False, float(chart.get("font_size") or 11) * PT_TO_PX * scale)
            fb = _pil_font(chart.get("font") or DEFAULT_FONT, True, float(chart.get("font_size") or 11) * PT_TO_PX * scale)
            for g in range(5):
                gy = py + ph - g * ph / 4
                d.line([(X(px), X(gy)), (X(px + pw), X(gy))], fill=_rgba("#CCCCCC"), width=1)
                lab = f"{vmax * g / 4:.0f}"
                d.text((X(px - 10 * cs) - f.getlength(lab), X(gy) - 10 * cs * scale), lab, font=f,
                       fill=_rgba(chart.get("muted_color") or "#555555"))
            if cats and series:
                gw = pw / len(cats)
                for si, sr in enumerate(series):
                    color = _rgba(palette[si % len(palette)]); pts = []
                    for ci in range(len(cats)):
                        v = float((sr.get("values") or [0] * len(cats))[ci] or 0)
                        cx = px + ci * gw + gw / 2; vy = py + ph - ph * v / vmax
                        if chart.get("type") == "line":
                            pts.append((X(cx), X(vy)))
                            d.ellipse([X(cx - 7 * cs), X(vy - 7 * cs), X(cx + 7 * cs), X(vy + 7 * cs)], fill=color)
                        elif chart.get("type") == "pie":
                            pass
                        else:
                            bw = min(64.0 * cs, gw * 0.62 / len(series))
                            bx = cx - bw * len(series) / 2 + si * bw
                            d.rectangle([X(bx), X(vy), X(bx + bw - 6 * cs), X(py + ph)], fill=color)
                        lab = f"{v:g}"
                        d.text((X(cx) - fb.getlength(lab) / 2, X(vy - (34 + si * 28) * cs)), lab, font=fb, fill=color)
                    if chart.get("type") == "line" and len(pts) >= 2:
                        d.line(pts, fill=color, width=max(2, int(3 * cs * scale)))
                if chart.get("type") == "pie":
                    total = sum(max(0.0, float(v)) for v in (series[0].get("values") or [])) or 1.0
                    angle = -90.0; size = min(pw, ph + 60 * cs)
                    for ci, cat in enumerate(cats):
                        v = max(0.0, float((series[0].get("values") or [0] * len(cats))[ci] or 0))
                        sweep = 360.0 * v / total
                        d.pieslice([X(px + 60 * cs), X(py), X(px + 60 * cs + size), X(py + size)],
                                   start=angle, end=angle + max(2.0, sweep - 1),
                                   fill=_rgba(palette[ci % len(palette)]))
                        angle += sweep
                for ci, cat in enumerate(cats):
                    d.text((X(px + ci * gw + gw / 2) - f.getlength(cat) / 2, X(py + ph + 12 * cs)), cat,
                           font=fb, fill=_rgba(chart.get("muted_color") or "#555555"))
                lx = px
                for si, sr in enumerate(series):
                    d.rectangle([X(lx), X(p["y"] + p["h"] - 34 * cs), X(lx + 26 * cs), X(p["y"] + p["h"] - 18 * cs)],
                                fill=_rgba(palette[si % len(palette)]))
                    d.text((X(lx + 36 * cs), X(p["y"] + p["h"] - 38 * cs)), str(sr.get("name") or ""), font=fb,
                           fill=_rgba(chart.get("text_color") or "#111111"))
                    lx += 290 * cs
        elif t == "table":
            headers = p.get("headers") or []; rows = p.get("rows") or []
            if headers:
                cols = len(headers); cw = p["w"] / cols; rh = p["h"] / (len(rows) + 1)
                fh = _pil_font(p.get("font") or DEFAULT_FONT, True, float(p.get("font_size") or 13) * PT_TO_PX * scale)
                fc = _pil_font(p.get("font") or DEFAULT_FONT, False, float(p.get("font_size") or 13) * PT_TO_PX * scale)
                fcb = _pil_font(p.get("font") or DEFAULT_FONT, True, float(p.get("font_size") or 13) * PT_TO_PX * scale)
                for ci, head in enumerate(headers):
                    d.rectangle([X(p["x"] + ci * cw), X(p["y"]), X(p["x"] + (ci + 1) * cw), X(p["y"] + rh)],
                                fill=_rgba(p.get("header_fill") or "#1E4D5C"))
                    d.text((X(p["x"] + ci * cw + 12 * cs), X(p["y"] + rh / 2) - 11 * cs * scale), head, font=fh, fill=(255, 255, 255, 255))
                highlight = set(p.get("highlight_rows") or [])
                for ri, row in enumerate(rows):
                    fillc = "#FDE7E7" if ri in highlight else (p.get("surface") if ri % 2 == 0 else p.get("surface_alt"))
                    for ci in range(cols):
                        d.rectangle([X(p["x"] + ci * cw), X(p["y"] + (ri + 1) * rh),
                                     X(p["x"] + (ci + 1) * cw), X(p["y"] + (ri + 2) * rh)],
                                    fill=_rgba(fillc or "#FFFFFF"), outline=_rgba(p.get("border_color") or "#CCCCCC"), width=1)
                        val = row[ci] if ci < len(row) else ""
                        d.text((X(p["x"] + ci * cw + 12 * cs), X(p["y"] + (ri + 1) * rh + rh / 2) - 11 * cs * scale), val,
                               font=fcb if ci == 0 else fc, fill=_rgba("#7F1D1D" if ri in highlight else (p.get("text_color") or "#111111")))
        elif t == "icon":
            sc = min(p["w"], p["h"]) / 24.0
            ox = p["x"] + (p["w"] - 24 * sc) / 2; oy = p["y"] + (p["h"] - 24 * sc) / 2
            if p["name"] == "clock":
                d.ellipse(box, outline=line, width=lw)
            for path in ICON_PATHS.get(p["name"], []):
                d.line([(X(ox + a * sc), X(oy + b * sc)) for a, b in path], fill=line, width=lw, joint="curve")
        if p.get("text"):
            f = _pil_font(p["font"], p["bold"], p["font_size"] * PT_TO_PX * scale)
            lines = p.get("_lines") or wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 8)
            line_h = p["font_size"] * PT_TO_PX * p["line_spacing"] * scale
            total_h = line_h * len(lines)
            ty = X(p["y"]) + (X(p["h"]) - total_h) / 2 if p["valign"] == "middle" else (
                X(p["y"] + p["h"]) - total_h if p["valign"] == "bottom" else X(p["y"]) + 2 * cs * scale)
            for line in lines:
                tw = f.getlength(line)
                tx = X(p["x"]) + 4 * cs * scale
                if p["align"] == "center":
                    tx = X(p["x"]) + (X(p["w"]) - tw) / 2
                elif p["align"] == "right":
                    tx = X(p["x"] + p["w"]) - tw - 4 * cs * scale
                d.text((tx, ty), line, font=f, fill=_rgba(p["color"]))
                ty += line_h
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"), (0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()



def sample_multidomain_deck(theme_id: str = "technical-blueprint") -> dict[str, Any]:
    """Deck mẫu 3 lĩnh vực: kiến trúc AI, hệ quang, phần mềm (dữ kiện mẫu)."""
    anim = {"enabled": True, "transition": "fade", "entrance": "fade",
            "stagger_ms": 70, "duration_ms": 450}
    return {
        "title": "Sơ đồ kiến trúc đa lĩnh vực", "subtitle": "Dữ kiện mẫu minh họa",
        "theme": theme_id,
        "slides": [
            {"layout": "graphic", "title": "Kiến trúc AI kiểm tra ngoại quan",
             "conclusion": "Dữ liệu ảnh đi qua huấn luyện, đánh giá độc lập rồi mới suy luận kèm truy xuất tri thức.",
             "graphic_spec": {"kind": "ai_architecture"}, "animation": anim,
             "source": "Nguồn: sơ đồ mẫu minh họa", "notes": "Nhấn mạnh cổng đánh giá độc lập trước suy luận."},
            {"layout": "graphic", "title": "Hệ quang kiểm tra bề mặt 850 nm",
             "conclusion": "LED chuẩn trực, gương gập 45°, vật kính và kính lọc đưa ảnh về cảm biến CMOS.",
             "graphic_spec": {"kind": "optical_system", "distance_label": "Khoảng cách phần tử theo bản vẽ"},
             "animation": anim, "source": "Nguồn: sơ đồ mẫu minh họa", "notes": "Đi theo đường tia từ nguồn tới cảm biến, nêu thông số thật khi có bản vẽ."},
            {"layout": "graphic", "title": "Kiến trúc phần mềm báo cáo",
             "conclusion": "Client gọi qua API Gateway; dịch vụ nghiệp vụ tách hàng đợi việc nền và bộ nhớ đệm.",
             "graphic_spec": {"kind": "software_architecture"}, "animation": anim,
             "source": "Nguồn: sơ đồ mẫu minh họa", "notes": "Chỉ rõ ranh giới client, API, dịch vụ và dữ liệu."},
        ],
    }


def sample_technical_deck(theme_id: str = "technical-blueprint") -> dict[str, Any]:
    """Deck mẫu báo cáo kỹ thuật đồ họa nâng cao (dữ kiện mẫu ghi rõ)."""
    anim = {"enabled": True, "transition": "fade", "entrance": "fade", "stagger_ms": 80, "duration_ms": 450}
    return {
        "title": "Nghiệm thu máy ép thủy lực 250T",
        "subtitle": "Dữ kiện mẫu minh họa",
        "theme": theme_id,
        "slides": [
            {"layout": "graphic", "title": "Nghiệm thu máy ép thủy lực 250T",
             "conclusion": "Đo kiểm lực ép, độ song song và an toàn liên động — dữ kiện mẫu minh họa.",
             "graphic_spec": {"kind": "cover_art", "kicker": "Báo cáo kỹ thuật · Xưởng cơ khí", "icon": "press",
                              "chips": ["Lực ép 250T", "Song song 0,04 mm", "Liên động ĐẠT"]},
             "animation": anim, "notes": "Mở bằng phạm vi nghiệm thu và lưu ý dữ kiện mẫu.", "source": "Nguồn: dữ kiện mẫu minh họa"},
            {"layout": "graphic", "title": "Kiến trúc điều khiển máy ép",
             "conclusion": "PLC điều phối bơm, van tỉ lệ và cảm biến lực; HMI giám sát, E-stop cắt độc lập.",
             "graphic_spec": {"kind": "system_diagram", "nodes": [
                 {"id": "HMI", "code": "HMI-01", "label": "Màn hình vận hành", "sub": "Đặt lực · xem đồ thị", "icon": "chart"},
                 {"id": "PLC", "code": "PLC-01", "label": "Bộ điều khiển PLC", "sub": "Chu trình ép tự động", "icon": "gear"},
                 {"id": "PUMP", "code": "PMP-01", "label": "Bơm thủy lực 45 kW", "sub": "Áp suất tối đa 315 bar", "icon": "motor"},
                 {"id": "VALVE", "code": "VLV-01", "label": "Van tỉ lệ", "sub": "Điều tiết lưu lượng", "icon": "valve"},
                 {"id": "PRESS", "code": "PRS-01", "label": "Xy lanh ép 250T", "sub": "Hành trình 400 mm", "icon": "press"},
                 {"id": "SENSOR", "code": "SEN-01", "label": "Cảm biến lực + vị trí", "sub": "Phản hồi vòng kín", "icon": "sensor"}],
                 "edges": [{"from": "HMI", "to": "PLC", "label": "Ethernet"},
                           {"from": "PLC", "to": "PUMP", "label": "Khởi động"},
                           {"from": "PUMP", "to": "VALVE", "label": "315 bar"},
                           {"from": "VALVE", "to": "PRESS", "label": "Dầu áp lực"},
                           {"from": "PRESS", "to": "SENSOR", "label": "Lực · vị trí"},
                           {"from": "SENSOR", "to": "PLC", "label": "Phản hồi"}]},
             "animation": anim, "notes": "Đi theo luồng điều khiển và phản hồi, nhấn mạnh E-stop độc lập.", "source": "Nguồn: sơ đồ mẫu minh họa"},
            {"layout": "graphic", "title": "Mặt cắt cụm ép và điểm đo",
             "conclusion": "Sáu điểm đo chính trên khung, xy lanh, đầu ép, bàn ép và cảm biến.",
             "graphic_spec": {"kind": "cross_section", "width_label": "1.250 mm", "height_label": "2.400 mm", "parts": [
                 {"part": "Khung máy hàn", "spec": "Thép SS400 · sơn tĩnh điện"},
                 {"part": "Xy lanh chính", "spec": "Ø320 mm · hành trình 400 mm"},
                 {"part": "Đầu ép di động", "spec": "Song song ≤ 0,05 mm/m"},
                 {"part": "Bàn ép", "spec": "1.250 × 900 mm · rãnh T"},
                 {"part": "Cảm biến lực", "spec": "0–300T · sai số ±0,5% FS"},
                 {"part": "Chân đế chống rung", "spec": "6 điểm · chỉnh cao độ"}]},
             "animation": anim, "notes": "Chỉ từng điểm đo và giới hạn dung sai tương ứng.", "source": "Nguồn: bản vẽ mẫu minh họa"},
            {"layout": "graphic", "title": "Tỉ trọng kết quả nghiệm thu",
             "conclusion": "86% hạng mục đạt ngay lần đầu; phần còn lại theo dõi và khắc phục có hạn.",
             "graphic_spec": {"kind": "donut_infographic", "center_value": "86%", "center_label": "đạt lần đầu", "items": [
                 {"label": "Đạt chuẩn", "value": 86}, {"label": "Đạt có điều kiện", "value": 9},
                 {"label": "Cần khắc phục", "value": 5}]},
             "animation": anim, "notes": "Giải thích mẫu số hạng mục trước khi kết luận tỉ lệ đạt.", "source": "Nguồn: dữ kiện mẫu minh họa"},
            {"layout": "graphic", "title": "Chu trình ép tự động 5 bước",
             "conclusion": "Chu trình khép kín có kiểm tra liên động trước mỗi nhát ép.",
             "graphic_spec": {"kind": "process_flow", "steps": [
                 {"title": "Cấp phôi", "detail": "Đặt phôi đúng cữ, cảm biến xác nhận vị trí.", "duration": "8 s", "owner": "Vận hành"},
                 {"title": "Đóng khuôn", "detail": "Đầu ép hạ nhanh, chuyển chậm trước điểm chạm.", "duration": "6 s", "owner": "PLC"},
                 {"title": "Ép định hình", "detail": "Tăng lực theo ramp, giữ áp theo thời gian đặt.", "duration": "12 s", "owner": "PLC"},
                 {"title": "Xả áp", "detail": "Van tỉ lệ xả êm, tránh sốc thủy lực.", "duration": "4 s", "owner": "PLC"},
                 {"title": "Lấy sản phẩm", "detail": "Đầu ép về vị trí trên, kiểm tra ngoại quan.", "duration": "7 s", "owner": "QC"}]},
             "animation": anim, "notes": "Trình bày theo thứ tự chu trình và điểm kiểm tra liên động.", "source": "Nguồn: quy trình mẫu minh họa"},
        ],
    }
