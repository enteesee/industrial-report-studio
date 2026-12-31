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
    "pentagon", "home_plate", "chevron", "arrow", "donut", "pie", "ring",
    "can", "cube", "cloud", "trapezoid", "inv_trapezoid", "parallelogram",
    "folded_corner", "snip_rect", "octagon", "callout",
    "line", "connector", "polyline", "polygon", "text", "icon", "chart", "table", "image",
)

GRAPHIC_KINDS = (
    "cover_art", "system_diagram", "process_flow", "chevron_process",
    "donut_infographic", "bar_infographic", "cross_section", "timeline_graphic",
    # Thư viện sơ đồ ghép AutoShape PowerPoint chuẩn (thay vẽ tự do méo mó):
    "cycle_diagram", "funnel_diagram", "pyramid_diagram", "hub_spoke",
    "matrix_2x2", "pillars_diagram",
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


def _lang(theme: dict[str, Any]) -> str:
    return str(theme.get("design_language") or ("editorial" if theme.get("is_light", True) else "data_journalism")).lower()


def _theme_radius(theme: dict[str, Any], default: float = 12.0) -> float:
    lang = _lang(theme)
    if lang == "swiss":
        return 0.0
    if lang == "glass":
        return 16.0
    if lang in ("editorial", "blueprint"):
        return 4.0
    if lang in ("data_journalism", "duotone"):
        return 6.0
    try:
        return float(theme.get("corner_radius", default))
    except (TypeError, ValueError):
        return default


def _on_color(hex_bg: str) -> str:
    """Chọn màu chữ tương phản cao nhất (#FFFFFF hoặc #0F141A) trên nền `hex_bg`."""
    bg = (hex_bg or "#111827").strip()
    if not _HEX_RE.match(bg):
        return "#FFFFFF"
    return "#FFFFFF" if contrast_ratio("#FFFFFF", bg) >= contrast_ratio("#0F141A", bg) else "#0F141A"


def _rag_palette(theme: dict[str, Any]) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Bảng màu RAG thích ứng nền sáng/tối — luôn đạt WCAG AA, không pill trắng chói trên nền tối."""
    if bool(theme.get("is_light", True)):
        return (
            {"green": "#147236", "amber": "#8C5200", "red": "#B91C1C"},
            {"green": "#E5F6EC", "amber": "#FEF3D6", "red": "#FDE7E7"},
            {"green": "#9AD6B1", "amber": "#E8C37A", "red": "#F2B2B2"},
        )
    return (
        {"green": "#34D399", "amber": "#FBBF24", "red": "#F87171"},
        {"green": "#0F2F25", "amber": "#33250B", "red": "#3B161C"},
        {"green": "#1F6B50", "amber": "#856015", "red": "#882934"},
    )


def _table_palette(theme: dict[str, Any], highlight_tone: str = "danger") -> tuple[str, str, str, str]:
    """(header_fill, header_text, highlight_fill, highlight_text) bảo đảm WCAG >= 4.5:1 cho mọi theme."""
    lang = _lang(theme)
    is_light = bool(theme.get("is_light", True))
    if lang == "swiss":
        h_fill, h_txt = "#111317", "#FFFFFF"
    elif lang == "blueprint":
        h_fill, h_txt = "#173A68", "#F0F7FF"
    elif lang == "data_journalism":
        h_fill, h_txt = "#1B2538", "#F5B027"
    elif lang == "glass":
        h_fill, h_txt = "#193B4E", "#F0F8FA"
    elif lang == "duotone":
        h_fill, h_txt = "#0E4D5C", "#FFFFFF"
    else:  # editorial / custom
        h_fill = str(theme.get("accent_secondary") or "#1E4D5C") if is_light else str(theme.get("surface_alt_color") or "#1B2538")
        h_txt = _on_color(h_fill)
    tone = str(highlight_tone or "danger").strip().lower()
    if tone == "positive":
        hl_fill, hl_txt = ("#E5F5EC", "#0F5A32") if is_light else ("#0F2F25", "#6EE7B7")
    elif tone == "accent":
        hl_fill, hl_txt = ("#EAF2FB", "#0B4F9C") if is_light else ("#142B47", "#93C5FD")
    else:
        hl_fill, hl_txt = ("#FDF0EE", "#8F1D1D") if is_light else ("#3A171E", "#FCA5A5")
    return h_fill, h_txt, hl_fill, hl_txt


def _infer_table_highlight_tone(rows: list[list[str]], highlight_rows: list[int], explicit: str = "") -> str:
    """Phân biệt dòng đề xuất/tổng/đạt (positive) với dòng nguy cơ/lỗi (danger) trong bảng."""
    ex = str(explicit or "").strip().lower()
    if ex in ("positive", "danger", "accent"):
        return ex
    if not highlight_rows:
        return "danger"
    sample = " ".join(" ".join(rows[i]) for i in highlight_rows if 0 <= i < len(rows)).lower()
    if any(k in sample for k in ("nguy cơ", "không đạt", "fail", "critical", "quá hạn", "lỗi nặng", "vượt ngưỡng")):
        return "danger"
    if any(k in sample for k in ("đề xuất", "ours", "proposed", "best", "chọn", "đạt chuẩn", "tổng", "total", "tối ưu")):
        return "positive"
    return "danger"


def _fmt_num(v: float) -> str:
    # Giữ nguyên độ chính xác đo (0,04 mm không được thành "0"; USL 0,05 không được thành "0.1").
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v))}"
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _nice_axis_max(vals: list[float], target: Optional[float] = None) -> tuple[float, float]:
    """Tính mốc trục Y đẹp (chia hết 4–5 vạch) dùng chung Live View + Pillow + PPTX."""
    all_v = [float(x) for x in vals if isinstance(x, (int, float))]
    if isinstance(target, (int, float)):
        all_v.append(float(target))
    raw_max = max(all_v + [1.0]) * 1.14
    exp = math.floor(math.log10(max(raw_max, 1e-6)))
    base = 10.0 ** exp
    norm = raw_max / base
    for nice in (1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
        if norm <= nice:
            vmax = nice * base
            return round(vmax, 6), round(vmax / 4.0, 6)
    vmax = math.ceil(norm) * base
    return round(vmax, 6), round(vmax / 4.0, 6)


def _is_numeric_cell(val: str) -> bool:
    s = str(val or "").strip()
    if not s or s in ("—", "-"):
        return False
    return bool(re.fullmatch(r"[\+\-±~<>≤≥]?\s*[0-9][0-9.,%\s/\-]*([a-zA-Z°µ%]+)?", s))


def _is_status_cell(val: str) -> bool:
    u = str(val or "").strip().upper()
    return u in ("ĐẠT", "ĐẠT CHUẨN", "CẢNH BÁO", "NGUY CƠ", "KHÔNG ĐẠT", "OK", "PASS", "FAIL", "CAO", "TRUNG BÌNH", "THẤP")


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
        "bleed": bool(raw.get("bleed")),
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
    if ptype == "ring":
        p["hole_ratio"] = max(0.35, min(0.92, _num(raw.get("hole_ratio"), 0.78)))
    if ptype in ("trapezoid", "inv_trapezoid"):
        p["inset_ratio"] = max(0.05, min(0.38, _num(raw.get("inset_ratio"), 0.14)))
    if ptype == "image":
        p["path"] = str(raw.get("path") or "").strip()
        p["fit"] = str(raw.get("fit") or "contain").lower()
        p["radius"] = max(0.0, min(40.0, _num(raw.get("radius"), 8.0)))
    if ptype == "icon":
        name = str(raw.get("name") or "gauge").strip().lower()
        p["name"] = name if name in ICON_PATHS else "gauge"
        p["paths"] = [[list(pt) for pt in path] for path in ICON_PATHS[p["name"]]]
        if not p["line"]:
            p["line"] = _color("$accent", theme)
    if ptype == "chart":
        chart = raw.get("chart") if isinstance(raw.get("chart"), dict) else {}
        sers = [{"name": str(sr.get("name") or f"Chuỗi {i+1}"),
                 "values": [_num(v) for v in (sr.get("values") or [])][:8]}
                for i, sr in enumerate(chart.get("series") or []) if isinstance(sr, dict)][:4]
        cats_list = [str(c) for c in (chart.get("categories") or [])][:8]
        all_vals = [v for sr in sers for v in sr["values"]]
        tv = chart.get("target_value")
        tv_num = _num(tv) if isinstance(tv, (int, float)) else None
        axis_max, axis_step = _nice_axis_max(all_vals, tv_num)
        raw_hl = chart.get("highlight_indices")
        hl_indices: list[int] = []
        if isinstance(raw_hl, list):
            hl_indices = [int(i) for i in raw_hl if isinstance(i, (int, float)) and 0 <= int(i) < len(cats_list)]
        elif len(sers) == 1 and str(chart.get("type") or "column").lower() in ("column", "bar") and len(cats_list) >= 3:
            # Tufte / FT Visual Vocabulary: cột đơn so sánh tự nhấn điểm nổi bật (đề xuất/cao nhất hoặc bất thường)
            vals0 = sers[0]["values"]
            if vals0:
                best_i = max(range(len(vals0)), key=lambda i: vals0[i])
                hl_indices = [best_i]
        is_light_t = bool(theme.get("is_light", True))
        p["chart"] = {
            "type": str(chart.get("type") or "column").lower(),
            "categories": cats_list,
            "series": sers,
            "palette": [str(c) for c in (chart.get("palette") or theme.get("chart_palette") or [])][:6],
            "highlight_indices": hl_indices,
            "muted_bar_color": "#94A3B8" if is_light_t else "#475569",
            "font": _font(theme.get("font_family"))[0], "font_size": 11.0,
            "text_color": _color("$text", theme), "muted_color": _color("$muted", theme),
            "grid_color": _color("$border", theme), "surface_color": _color("$surface", theme),
            "accent_color": _color("$accent", theme),
            "unit": str(chart.get("unit") or ""),
            "axis_max": axis_max, "axis_step": axis_step,
            "target_value": tv_num,
            "target_label": str(chart.get("target_label") or (f"Mục tiêu {_fmt_num(tv_num)}" if tv_num is not None else "")),
        }
    if ptype == "table":
        headers = [str(v) for v in (raw.get("headers") or [])][:8]
        rows = [[str(c) for c in r][:8] for r in (raw.get("rows") or []) if isinstance(r, (list, tuple))][:8]
        hl_rows_list = [int(i) for i in (raw.get("highlight_rows") or []) if isinstance(i, (int, float))]
        hl_tone = _infer_table_highlight_tone(rows, hl_rows_list, str(raw.get("highlight_tone") or ""))
        h_fill, h_txt, hl_fill, hl_txt = _table_palette(theme, highlight_tone=hl_tone)
        custom_hf = raw.get("header_fill")
        if custom_hf:
            h_fill = _color(custom_hf, theme, h_fill)
            h_txt = _on_color(h_fill)
        t_font = _font(theme.get("font_family"))[0]
        t_size = float(raw.get("font_size") or 12.5)
        # Bề rộng cột tỉ lệ theo độ dài chữ thực tế — không còn cột mô tả chật, cột số rộng thênh thang!
        n_cols = len(headers)
        col_widths: list[float] = []
        col_aligns: list[str] = []
        if n_cols:
            weights: list[float] = []
            for ci in range(n_cols):
                col_vals = [headers[ci]] + [r[ci] if ci < len(r) else "" for r in rows]
                max_len = max(len(v) for v in col_vals)
                avg_len = sum(len(v) for v in col_vals) / max(1, len(col_vals))
                w_score = max(7.0, min(36.0, 0.55 * max_len + 0.45 * avg_len + (6.0 if ci == 0 else 2.0)))
                weights.append(w_score)
                body_vals = [r[ci] if ci < len(r) else "" for r in rows if ci < len(r) and str(r[ci]).strip()]
                if ci > 0 and body_vals and all(_is_status_cell(v) for v in body_vals):
                    col_aligns.append("center")
                elif ci > 0 and body_vals and sum(1 for v in body_vals if _is_numeric_cell(v)) >= max(1, len(body_vals) * 0.65):
                    col_aligns.append("right")
                else:
                    col_aligns.append("left")
            tot_w = sum(weights) or 1.0
            col_widths = [round(p["w"] * wt / tot_w, 2) for wt in weights]
            # Chỉnh sai số làm tròn vào cột rộng nhất
            diff = round(p["w"] - sum(col_widths), 2)
            if col_widths:
                col_widths[0] = round(col_widths[0] + diff, 2)
        header_lines = [
            wrap_text_lines(headers[ci], t_font, True, t_size, max(44.0, col_widths[ci] - 20.0))[:2]
            for ci in range(n_cols)
        ] if n_cols else []
        cell_lines = [
            [
                wrap_text_lines(row[ci] if ci < len(row) else "", t_font, ci == 0, t_size, max(44.0, col_widths[ci] - 20.0))[:3]
                for ci in range(n_cols)
            ]
            for row in rows
        ] if n_cols else []
        # Chiều cao hàng thích ứng theo số dòng chữ thực tế
        line_px = t_size * PT_TO_PX * 1.28
        raw_rh = [max(46.0, max((len(hl) for hl in header_lines), default=1) * line_px + 20.0)] if n_cols else []
        for r_lines in cell_lines:
            max_ln = max((len(cl) for cl in r_lines), default=1)
            raw_rh.append(max(44.0, max_ln * line_px + 18.0))
        tot_rh = sum(raw_rh)
        if tot_rh > 0:
            if tot_rh > p["h"]:
                k_rh = p["h"] / tot_rh
                row_heights = [round(rh * k_rh, 2) for rh in raw_rh]
            else:
                row_heights = [round(rh, 2) for rh in raw_rh]
                p["h"] = round(tot_rh, 2)
        else:
            row_heights = []
        p["headers"] = headers
        p["rows"] = rows
        p["highlight_rows"] = [int(i) for i in (raw.get("highlight_rows") or []) if isinstance(i, (int, float))]
        p["header_fill"] = h_fill
        p["header_text_color"] = h_txt
        p["highlight_fill"] = hl_fill
        p["highlight_text_color"] = hl_txt
        p["col_widths"] = col_widths
        p["col_aligns"] = col_aligns
        p["row_heights"] = row_heights
        p["_header_lines"] = header_lines
        p["_cell_lines"] = cell_lines
        p["surface"] = _color("$surface", theme); p["surface_alt"] = _color("$surface_alt", theme)
        p["text_color"] = _color("$text", theme); p["border_color"] = _color("$border", theme)
        p["font"] = t_font
        p["font_size"] = t_size
        p["is_light"] = bool(theme.get("is_light", True))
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
# Đo chữ nội bộ: ưu tiên font có đủ dấu tiếng Việt VÀ ký hiệu kỹ thuật (✓ ✗ Δ → ↑ ↓ ▪) để Live View khớp PowerPoint Windows.
_FONT_FILES = {
    ("Calibri", False): ("Inter-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "BeVietnamPro-Regular.ttf"),
    ("Calibri", True): ("Inter-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "BeVietnamPro-Bold.ttf"),
    ("Segoe UI", False): ("Inter-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
    ("Segoe UI", True): ("Inter-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ("Arial", False): ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "Inter-Regular.ttf"),
    ("Arial", True): ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "Inter-Bold.ttf"),
    ("Tahoma", False): ("Inter-Regular.ttf",),
    ("Tahoma", True): ("Inter-Bold.ttf",),
    ("Verdana", False): ("Inter-Regular.ttf",),
    ("Verdana", True): ("Inter-Bold.ttf",),
    ("Times New Roman", False): ("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", "Inter-Regular.ttf"),
    ("Times New Roman", True): ("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", "Inter-Bold.ttf"),
    ("Consolas", False): ("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", "JetBrainsMono-Regular.ttf"),
    ("Consolas", True): ("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", "JetBrainsMono-Bold.ttf"),
    ("Courier New", False): ("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", "JetBrainsMono-Regular.ttf"),
    ("Courier New", True): ("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", "JetBrainsMono-Bold.ttf"),
}
# Hệ số bù bề rộng giữa font đo nội bộ và PowerPoint/LibreOffice thực tế để không bao giờ tràn/cắt dòng.
_FONT_WIDTH_SCALE = {
    "Calibri": 1.07, "Segoe UI": 1.08, "Arial": 1.06, "Tahoma": 1.11,
    "Verdana": 1.18, "Times New Roman": 1.05, "Consolas": 1.08, "Courier New": 1.12,
}
_font_cache: dict[tuple[str, bool, int], Any] = {}


def _pil_font(font: str, bold: bool, size_px: float):
    from PIL import ImageFont
    key = (font, bold, max(6, int(round(size_px))))
    if key not in _font_cache:
        candidates = _FONT_FILES.get((font, bold)) or _FONT_FILES[(DEFAULT_FONT, bold)]
        bundled_dir = Path(__file__).parent / "ui" / "assets" / "fonts"
        loaded = None
        for cand in candidates:
            p = Path(cand) if cand.startswith("/") else (bundled_dir / cand)
            if p.is_file():
                try:
                    loaded = ImageFont.truetype(str(p), key[2])
                    break
                except Exception:
                    continue
        _font_cache[key] = loaded if loaded is not None else ImageFont.load_default()
    return _font_cache[key]


def measure_text_width(text: str, font: str, bold: bool, font_size_pt: float) -> float:
    """Đo bề rộng thực của 1 dòng chữ có nhân hệ số bù Windows/LibreOffice khớp 1:1 với wrap_text_lines."""
    f = _pil_font(font, bold, font_size_pt * PT_TO_PX)
    w_scale = _FONT_WIDTH_SCALE.get(font, 1.07)
    return float(f.getlength(str(text or ""))) * w_scale


def wrap_text_lines(text: str, font: str, bold: bool, font_size_pt: float, width_px: float) -> list[str]:
    """Ngắt dòng có bù sai số bề rộng Windows/LibreOffice — dùng chung QC, PNG, QML và PPTX."""
    f = _pil_font(font, bold, font_size_pt * PT_TO_PX)
    w_scale = _FONT_WIDTH_SCALE.get(font, 1.07)
    eff_w = max(16.0, float(width_px) / w_scale)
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
            if f.getlength(trial) <= eff_w:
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
                    if p.get("_user_positioned"):
                        p["x"] = max(0.0, min(canvas_w - 40.0, p["x"]))
                        p["y"] = max(0.0, min(canvas_h - 20.0, p["y"]))
                        if p["x"] + p["w"] > canvas_w:
                            p["w"] = max(40.0, canvas_w - p["x"])
                        if p["y"] + p["h"] > canvas_h:
                            p["h"] = max(20.0, canvas_h - p["y"])
                    else:
                        p["x"] = max(0.0, min(canvas_w - p["w"], p["x"]))
                        p["y"] = max(0.0, min(canvas_h - p["h"], p["y"]))
                    fixes.append(f"{p['id']}: kẹp chữ vào khung")
    texts = [p for p in prims if p.get("text")]
    for p in texts:
        # Tràn chữ: đo bằng chiều cao dòng thật của PowerPoint/LibreOffice (ascender+descender+leading ~1.14x).
        for _ in range(18):
            lines = wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 10 * fit_scale)
            eff_ls = max(float(p["line_spacing"]), 1.12) * 1.14
            need_h = len(lines) * p["font_size"] * PT_TO_PX * eff_ls + 8 * fit_scale
            if need_h <= p["h"] + 4 * fit_scale or p["font_size"] <= 8.0 * fit_scale:
                break
            if autofix:
                p["font_size"] = round(max(8.0 * fit_scale, p["font_size"] - 1.0 * fit_scale), 3)
            else:
                break
        lines = wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 10 * fit_scale)
        eff_ls = max(float(p["line_spacing"]), 1.12) * 1.14
        need_h = len(lines) * p["font_size"] * PT_TO_PX * eff_ls + 8 * fit_scale
        if need_h > p["h"] + 6 * fit_scale:
            issues.append(f"{p['id']}: tràn chữ ({len(lines)} dòng cần {need_h:.0f}px > {p['h']:.0f}px)")
        p["_lines"] = lines
        # Tương phản với nền/hình nằm dưới chữ (chỉ tính hình phủ ≥55% hộp chữ và bỏ tam giác chéo).
        under = bg
        p_area = max(1.0, p["w"] * p["h"])
        for q in prims:
            if q["z"] < p["z"] and q.get("fill") and q["alpha"] > 0.55 and q["type"] not in ("text", "icon", "polygon", "line", "connector", "polyline"):
                if _overlap(p, q) >= 0.55 * p_area:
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


def _draw_theme_chrome(prims: list, slide: dict, theme: dict) -> None:
    """Lớp kiến trúc bản sắc sạch cho 6 hệ thiết kế — KHÔNG trộn họa tiết chéo giữa các theme."""
    lang = _lang(theme)
    if lang == "blueprint":
        for gx in range(120, 1600, 120):
            prims.append(_p("line", gx, 0, 1, 900, points=[[gx, 0], [gx, 900]],
                            line="$border", line_width=0.55, alpha=0.24))
        for gy in range(120, 900, 120):
            prims.append(_p("line", 0, gy, 1600, 1, points=[[0, gy], [1600, gy]],
                            line="$border", line_width=0.55, alpha=0.24))
        # Khung CAD mảnh + 4 góc ngắm kỹ thuật
        prims.append(_p("rect", 24, 24, 1552, 852, fill="", line="$border", line_width=0.9, alpha=0.55))
        for cx, cy, dx, dy in ((24, 24, 1, 1), (1576, 24, -1, 1), (24, 876, 1, -1), (1576, 876, -1, -1)):
            prims.append(_p("rect", cx if dx > 0 else cx - 26, cy - 1.5, 26, 3, fill="$accent"))
            prims.append(_p("rect", cx - 1.5, cy if dy > 0 else cy - 26, 3, 26, fill="$accent"))
    elif lang == "glass":
        prims.append(_p("ellipse", 1040, -140, 720, 560, fill="$accent2", alpha=0.10))
        prims.append(_p("ellipse", -180, 540, 560, 480, fill="$accent", alpha=0.09))
    elif lang == "duotone":
        prims.append(_p("rect", 0, 0, 18, CANVAS_H, fill="$accent2", bleed=True))
        prims.append(_p("rect", CANVAS_W - 180, 0, 180, 12, fill="$accent", bleed=True))
        prims.append(_p("rect", 18, 0, CANVAS_W - 198, 5, fill="$accent2", bleed=True))
    elif lang == "swiss":
        prims.append(_p("rect", 0, 0, 64, 20, fill="$accent", bleed=True))
        prims.append(_p("rect", 64, 0, CANVAS_W - 64, 5, fill="$accent2", bleed=True))
    elif lang == "data_journalism":
        prims.append(_p("rect", 0, 0, CANVAS_W * 0.72, 8, fill="$accent", bleed=True))
        prims.append(_p("rect", CANVAS_W * 0.72, 0, CANVAS_W * 0.28, 8, fill="$accent2", bleed=True))
        for gx in range(72, 1528, 96):
            prims.append(_p("rect", gx, 888, 18, 3, fill="$border", alpha=0.65))
    else:  # editorial
        prims.append(_p("rect", 72, 22, 1456, 2, fill="$border"))
        prims.append(_p("rect", 72, 20, 136, 5, fill="$accent"))


_ROLE_TAG_MAP = {
    "executive": "CHỈ SỐ",
    "exhibit": "BẰNG CHỨNG",
    "diagram": "KIẾN TRÚC",
    "technical": "KỸ THUẬT",
    "analysis": "PHÂN TÍCH",
    "decision": "QUYẾT ĐỊNH",
    "agenda": "MỤC LỤC",
    "appendix": "PHỤ LỤC",
}


def _header(prims: list, slide: dict, theme: dict, kicker: str = "", *, show_conclusion: bool = True) -> float:
    """Đầu trang trưởng thành theo 6 ngôn ngữ thiết kế; tự đo chiều cao tiêu đề để KHÔNG BAO GIỜ đè kết luận.
    Trả về tọa độ Y an toàn bắt đầu vùng nội dung (content_top)."""
    lang = _lang(theme)
    _draw_theme_chrome(prims, slide, theme)
    left_x = 80.0 if lang == "duotone" else 72.0
    width_w = CANVAS_W - left_x - 72.0

    quiet = bool(theme.get("quiet"))
    if quiet:
        kicker = ""
    # Eyebrow / kicker + nhãn vai trò tinh gọn (rộng gọn <= 520 để chừa chỗ legend phải)
    if lang == "swiss":
        if not quiet:
            prims.append(_p("rect", left_x, 42, 16, 16, fill="$accent"))
        if kicker:
            prims.append(_p("text", left_x + 28, 34, 520, 38, text=kicker.upper(),
                            font="Consolas", font_size=12.5, bold=True, color="$accent"))
    elif lang == "blueprint":
        tag = f"DWG // {(kicker or 'TECHNICAL').upper()}"
        prims.append(_p("text", left_x, 34, 540, 38, text=tag, font="Consolas",
                        font_size=12, bold=True, color="$accent"))
    elif lang == "data_journalism":
        prims.append(_p("rect", left_x, 44, 34, 5, fill="$accent"))
        if kicker:
            prims.append(_p("text", left_x + 46, 34, 520, 38, text=kicker.upper(),
                            font="Consolas", font_size=12, bold=True, color="$accent"))
    else:
        prims.append(_p("rect", left_x, 46, 40, 5, fill="$accent"))
        if kicker:
            prims.append(_p("text", left_x + 54, 34, 520, 38, text=kicker.upper(),
                            font_size=12.5, bold=True, color="$accent"))

    raw_role = str(slide.get("role") or "").strip().lower()
    role_lbl = _ROLE_TAG_MAP.get(raw_role, raw_role.upper()) if raw_role else ""
    if role_lbl and not quiet:
        if lang in ("swiss", "duotone"):
            badge_bg = "$accent2" if lang == "swiss" else "$accent"
            prims.append(_p("rect", CANVAS_W - 72 - 156, 34, 156, 32, fill=badge_bg))
            prims.append(_p("text", CANVAS_W - 72 - 156, 38, 156, 26, text=role_lbl[:14],
                            font="Consolas", font_size=10.5, bold=True, color=_on_color(_color(badge_bg, theme)),
                            align="center", valign="middle"))
        else:
            prims.append(_p("text", CANVAS_W - 72 - 220, 36, 220, 30, text=role_lbl[:18], font="Consolas",
                            font_size=10.5, bold=True, color="$muted", align="right"))

    # Đo chính xác số dòng tiêu đề với font + hệ số bù Windows/LibreOffice để đặt conclusion không bao giờ đè nhau!
    _title = str(slide.get("title") or "")
    t_font = _font(theme.get("title_font_family") or theme.get("font_family"))[0]
    title_w = width_w - 20.0
    _tsize = 31.0 if len(_title) <= 58 else (27.5 if len(_title) <= 84 else 24.5)
    t_lines = wrap_text_lines(_title, t_font, True, _tsize, title_w - 10.0)
    if len(t_lines) > 2:
        _tsize = 24.5
        t_lines = wrap_text_lines(_title, t_font, True, _tsize, title_w - 10.0)
    n_tlines = max(1, min(3, len(t_lines)))
    title_h = math.ceil(n_tlines * _tsize * PT_TO_PX * 1.24) + 12.0
    prims.append(_p("text", left_x, 74, title_w, title_h, text=_title, font_size=_tsize,
                    bold=True, color="$text", line_spacing=1.08, font=t_font))

    cur_y = 74.0 + title_h + 6.0
    concl = str(slide.get("conclusion") or "").strip() if show_conclusion else ""
    if concl:
        c_font = _font(theme.get("font_family"))[0]
        c_size = 14.5
        c_lines = wrap_text_lines(concl, c_font, False, c_size, title_w - 28.0)
        c_h = max(36.0, min(62.0, math.ceil(len(c_lines) * c_size * PT_TO_PX * 1.26) + 8.0))
        if lang in ("editorial", "swiss", "data_journalism", "duotone"):
            prims.append(_p("rect", left_x, cur_y + 3, 5, c_h - 6, fill="$accent"))
            prims.append(_p("text", left_x + 18, cur_y, title_w - 18, c_h, text=concl,
                            font_size=c_size, color="$muted", line_spacing=1.16))
        else:
            prims.append(_p("text", left_x, cur_y, title_w, c_h, text=concl,
                            font_size=c_size, color="$muted", line_spacing=1.16))
        cur_y += c_h + 10.0
    else:
        cur_y += 6.0

    div_y = min(268.0, max(194.0, cur_y))
    if lang == "swiss":
        prims.append(_p("rect", left_x, div_y, width_w, 3, fill="$accent2"))
        prims.append(_p("rect", left_x, div_y, 180, 3, fill="$accent"))
    elif lang == "duotone":
        prims.append(_p("rect", left_x, div_y, width_w, 2.5, fill="$accent2"))
    else:
        prims.append(_p("line", left_x, div_y, width_w, 2, points=[[left_x, div_y], [left_x + width_w, div_y]],
                        line="$border", line_width=1.2))
    return div_y + 18.0


def _footer(prims: list, slide: dict, number: int, total: int) -> None:
    src = str(slide.get("source") or "")
    prims.append(_p("line", 72, 842, 1456, 1, points=[[72, 842], [1528, 842]], line="$border", line_width=0.9, alpha=0.7))
    prims.append(_p("text", 72, 850, 1180, 30, text=src, font_size=10.5, color="$muted"))
    prims.append(_p("text", 1380, 850, 148, 30, text=f"{number:02d} / {total:02d}",
                    font="Consolas", font_size=10.5, bold=True, color="$muted", align="right"))


def _cover_title_block(prims: list, slide: dict, theme: dict, spec: dict,
                       x: float, y: float, w: float, *, max_title_h: float = 310.0,
                       title_color: str = "$text", muted_color: str = "$muted",
                       kicker_color: str = "$accent") -> float:
    """Vẽ kicker + tiêu đề + kết luận bìa bằng đo dòng thật — không bao giờ đè nhau trên LibreOffice/PowerPoint."""
    kicker = str(spec.get("kicker") or ("" if theme.get("quiet") else "BÁO CÁO ĐIỀU HÀNH · KỸ THUẬT")).upper()
    prims.append(_p("text", x, y, w, 34, text=kicker, font="Consolas", font_size=13.5, bold=True, color=kicker_color))
    title = str(slide.get("title") or "")
    t_font = _font(theme.get("title_font_family") or theme.get("font_family"))[0]
    tsize = 48.0 if len(title) <= 44 else (42.0 if len(title) <= 66 else 36.0)
    for _ in range(8):
        lines = wrap_text_lines(title, t_font, True, tsize, w - 12.0)
        need_h = math.ceil(len(lines) * tsize * PT_TO_PX * 1.24) + 16.0
        if need_h <= max_title_h or tsize <= 30.0:
            break
        tsize -= 2.5
    lines = wrap_text_lines(title, t_font, True, tsize, w - 12.0)
    title_h = min(max_title_h, math.ceil(len(lines) * tsize * PT_TO_PX * 1.24) + 18.0)
    prims.append(_p("text", x, y + 48, w, title_h, text=title, font_size=tsize, bold=True,
                    color=title_color, line_spacing=1.08, font=t_font))
    sub_y = y + 48 + title_h + 18.0
    concl = str(slide.get("conclusion") or "").strip()
    if concl:
        prims.append(_p("text", x, sub_y, w - 20, 118, text=concl, font_size=18.0,
                        color=muted_color, line_spacing=1.28))
        sub_y += 124.0
    return sub_y


def _cover_chips(prims: list, chips: list[str], x: float, y: float, w: float,
                 *, text_color: str = "$text", accent1: str = "$accent", accent2: str = "$accent2",
                 border_color: str = "$border") -> None:
    if not chips:
        return
    prims.append(_p("line", x, y, w, 2, points=[[x, y], [x + w, y]], line=border_color, line_width=1.4))
    cw = w / len(chips)
    for i, chip in enumerate(chips):
        cx = x + i * cw
        prims.append(_p("rect", cx, y + 18, 36, 5, fill=accent1 if i == 0 else accent2))
        prims.append(_p("text", cx, y + 32, cw - 20, 74, text=chip, font_size=15.5,
                        bold=True, color=text_color, line_spacing=1.18))


def _gen_cover(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """6 kiến trúc bìa riêng biệt theo từng ngôn ngữ thiết kế (Editorial · Data Journalism ·
    Swiss · Blueprint · Glass · Duotone) — không còn một khuôn tô lại màu."""
    prims: list[dict] = []
    lang = _lang(theme)
    icon = str(spec.get("icon") or slide.get("icon_id") or "factory")
    chips = [str(c) for c in (spec.get("chips") or slide.get("bullets") or [])][:4]
    panel_label = str(spec.get("panel_label") or ("" if theme.get("quiet") else "BÁO CÁO ĐIỀU HÀNH · KỸ THUẬT"))

    if lang == "swiss":
        # Swiss International Style: dải đỏ tín hiệu trái, cột chữ trắng/đen sắc cạnh 0 bo góc
        prims.append(_p("rect", 0, 0, 128, 900, fill="$accent", bleed=True))
        prims.append(_p("rect", 128, 0, 1472, 14, fill="$accent2", bleed=True))
        if not theme.get("quiet"):
            prims.append(_p("text", 28, 72, 72, 60, text="01", font="Consolas", font_size=34, bold=True, color=_on_color(_color("$accent", theme)), align="center"))
            prims.append(_p("icon", 34, 760, 60, 60, name=icon, line=_on_color(_color("$accent", theme)), line_width=2.2))
        prims.append(_p("rect", 196, 86, 1332, 3, fill="$accent2"))
        _cover_title_block(prims, slide, theme, spec, 196, 118, 1260, max_title_h=300)
        _cover_chips(prims, chips, 196, 686, 1280)
        if slide.get("source"):
            prims.append(_p("text", 196, 842, 1100, 30, text=str(slide["source"]), font="Consolas", font_size=11, color="$muted"))
        return prims

    if lang == "blueprint":
        # Bản vẽ CAD: lưới tọa độ + khung kỹ thuật + góc ngắm + titleblock góc phải dưới
        _draw_theme_chrome(prims, slide, theme)
        prims.append(_p("rect", 64, 64, 1472, 772, fill="", line="$border", line_width=1.4))
        prims.append(_p("rect", 1040, 64, 496, 772, fill="$surface", alpha=0.85, line="$border", line_width=1.2))
        prims.append(_p("ellipse", 1178, 180, 220, 220, fill="", line="$accent", line_width=1.8, alpha=0.75))
        prims.append(_p("ellipse", 1218, 220, 140, 140, fill="", line="$accent", line_width=1.2, dash="dash", alpha=0.55))
        prims.append(_p("icon", 1244, 246, 88, 88, name=icon, line="$accent", line_width=2.2))
        # CAD Titleblock kỹ thuật chuẩn góc phải dưới
        prims.append(_p("rect", 1072, 540, 432, 260, fill="$surface_alt", line="$accent", line_width=1.4))
        prims.append(_p("rect", 1072, 540, 432, 44, fill="$accent"))
        prims.append(_p("text", 1090, 548, 396, 30, text="TITLE BLOCK // DWG-01", font="Consolas",
                        font_size=13, bold=True, color=_on_color(_color("$accent", theme))))
        prims.append(_p("text", 1092, 602, 396, 44, text=panel_label, font="Consolas", font_size=12.5, bold=True, color="$text"))
        prims.append(_p("line", 1072, 662, 432, 1, points=[[1072, 662], [1504, 662]], line="$border", line_width=1.0))
        prims.append(_p("text", 1092, 680, 396, 90, text=str(slide.get("source") or "SPEC · TECHNICAL EDITION"),
                        font="Consolas", font_size=11.5, color="$muted", line_spacing=1.35))
        _cover_title_block(prims, slide, theme, spec, 108, 120, 880, max_title_h=300)
        _cover_chips(prims, chips, 108, 676, 880)
        return prims

    if lang == "data_journalism":
        # Bloomberg / FT Dark Terminal: thanh ticker trên, skyline dữ liệu phải, chữ siêu sắc nét
        prims.append(_p("rect", 0, 0, 1152, 12, fill="$accent", bleed=True))
        prims.append(_p("rect", 1152, 0, 448, 12, fill="$accent2", bleed=True))
        prims.append(_p("rect", 1080, 12, 520, 888, fill="$surface", bleed=True))
        # Biểu đồ cột trang trí kiểu terminal (hình khối dữ liệu trừu tượng, không đè chữ)
        bar_h = (160, 230, 190, 310, 270, 380, 330, 420)
        for bi, bh in enumerate(bar_h):
            col_b = "$accent" if bi in (5, 7) else ("$accent2" if bi == 3 else "$border")
            prims.append(_p("rect", 1136 + bi * 52, 610 - bh, 34, bh, fill=col_b, alpha=0.88 if bi >= 5 else 0.42))
        prims.append(_p("line", 1126, 610, 430, 2, points=[[1126, 610], [1556, 610]], line="$muted", line_width=1.4))
        prims.append(_p("text", 1126, 640, 430, 34, text=panel_label, font="Consolas", font_size=12, bold=True, color="$accent", align="left"))
        prims.append(_p("rect", 96, 102, 72, 6, fill="$accent"))
        _cover_title_block(prims, slide, theme, spec, 96, 126, 920, max_title_h=300)
        _cover_chips(prims, chips, 96, 692, 920)
        if slide.get("source"):
            prims.append(_p("text", 96, 846, 920, 28, text=str(slide["source"]), font="Consolas", font_size=11, color="$muted"))
        return prims

    if lang == "glass":
        # Modern Glass: orbs nền vịnh sâu + thẻ kính nổi bán trong suốt + viền sáng mảnh
        prims.append(_p("ellipse", 960, -120, 760, 620, fill="$accent2", alpha=0.16))
        prims.append(_p("ellipse", -160, 480, 640, 560, fill="$accent", alpha=0.13))
        prims.append(_p("ellipse", 1120, 520, 540, 440, fill="$surface_alt", alpha=0.28))
        prims.append(_p("round_rect", 80, 84, 980, 732, fill="$surface", alpha=0.80, line="$border", line_width=1.5, radius=20))
        prims.append(_p("round_rect", 80, 84, 980, 10, fill="$accent", radius=5))
        _cover_title_block(prims, slide, theme, spec, 132, 132, 876, max_title_h=290)
        _cover_chips(prims, chips, 132, 648, 876)
        # Thẻ kính biểu tượng phải
        prims.append(_p("round_rect", 1108, 180, 412, 540, fill="$surface", alpha=0.72, line="$border", line_width=1.4, radius=20))
        prims.append(_p("ellipse", 1218, 280, 192, 192, fill="$accent", alpha=0.16, line="$accent", line_width=2.0))
        prims.append(_p("icon", 1270, 332, 88, 88, name=icon, line="$accent", line_width=2.2))
        prims.append(_p("text", 1144, 520, 340, 56, text=panel_label, font="Consolas", font_size=12.5, bold=True, color="$text", align="center"))
        if slide.get("source"):
            prims.append(_p("text", 132, 774, 876, 28, text=str(slide["source"]), font_size=11, color="$muted"))
        return prims

    if lang == "duotone":
        # Duotone Risograph Poster: mảng xanh dầu sâu bên phải + khối cam công nghiệp nổi bật
        prims.append(_p("rect", 0, 0, 24, 900, fill="$accent2", bleed=True))
        prims.append(_p("rect", 1040, 0, 560, 900, fill="$accent2", bleed=True))
        prims.append(_p("rect", 1040, 620, 560, 280, fill="$accent", bleed=True))
        prims.append(_p("ellipse", 1188, 190, 264, 264, fill="", line="#FCF9F2", line_width=2.4, alpha=0.85))
        prims.append(_p("icon", 1266, 268, 108, 108, name=icon, line="#FCF9F2", line_width=2.6))
        prims.append(_p("text", 1090, 710, 460, 56, text=panel_label, font="Consolas", font_size=13, bold=True,
                        color=_on_color(_color("$accent", theme)), align="center", valign="middle"))
        prims.append(_p("rect", 96, 104, 88, 10, fill="$accent"))
        _cover_title_block(prims, slide, theme, spec, 96, 134, 888, max_title_h=300)
        _cover_chips(prims, chips, 96, 686, 888)
        if slide.get("source"):
            prims.append(_p("text", 96, 842, 888, 30, text=str(slide["source"]), font_size=11, color="$muted"))
        return prims

    # Mặc định: Editorial Điều Hành / Kỹ thuật — giấy ấm + panel mực kiến trúc phải ghép AutoShape lồng nhau
    ink = "#131C2B" if bool(theme.get("is_light", True)) else "$surface_alt"
    ink_card = "#1C293D" if bool(theme.get("is_light", True)) else "$surface"
    on_ink = _on_color(_color(ink, theme))
    acc_hex = _color("$accent", theme)
    acc2_hex = _color("$accent2", theme)
    prims.append(_p("rect", 1048, 0, 552, 900, fill=ink, bleed=True))
    prims.append(_p("rect", 1048, 0, 8, 900, fill=acc_hex, bleed=True))
    # Lưới kiến trúc tinh tế chỉ nằm trong panel mực bên phải
    for gx in range(1110, 1560, 88):
        prims.append(_p("line", gx, 36, 1, 828, points=[[gx, 36], [gx, 864]], line="#FFFFFF", line_width=0.5, alpha=0.07))
    for gy in range(84, 860, 88):
        prims.append(_p("line", 1068, gy, 500, 1, points=[[1068, gy], [1568, gy]], line="#FFFFFF", line_width=0.5, alpha=0.07))
    # Cụm biểu tượng AutoShape lồng ghép (hexagon + vòng viền + icon) ở đầu panel phải
    prims.append(_p("hexagon", 1104, 84, 112, 98, fill=acc_hex, alpha=0.22, line=acc_hex, line_width=1.8))
    prims.append(_p("icon", 1134, 107, 52, 52, name=icon, line="#FFFFFF", line_width=2.2))
    prims.append(_p("text", 1236, 94, 310, 28, text="EDITION // 2026", font="Consolas",
                    font_size=11.5, bold=True, color="#93C5FD" if bool(theme.get("is_light", True)) else "$accent"))
    prims.append(_p("text", 1236, 126, 310, 48, text="TECHNICAL BRIEF", font="Consolas",
                    font_size=15.0, bold=True, color=on_ink))
    prims.append(_p("line", 1104, 212, 444, 1.5, points=[[1104, 212], [1548, 212]], line="#FFFFFF", line_width=1.0, alpha=0.22))
    # 3–4 thẻ thông số trọng tâm lồng ghép AutoShape trên panel phải (không còn vòng tròn mục tiêu & không lặp kicker!)
    card_chips = chips[:4] if chips else ["Bằng chứng định lượng", "Kiến trúc hệ thống", "Đánh giá & quyết định"]
    cy_card = 248.0
    c_gap = 20.0
    c_h = min(116.0, (510.0 - c_gap * (len(card_chips) - 1)) / max(1, len(card_chips)))
    for ci_c, c_txt in enumerate(card_chips):
        stripe = acc_hex if ci_c == 0 else (acc2_hex if ci_c % 2 == 1 else "#38BDF8")
        prims.append(_p("round_rect", 1104, cy_card, 444, c_h, fill=ink_card, line="#334155", line_width=1.0, radius=10))
        prims.append(_p("rect", 1104, cy_card, 7, c_h, fill=stripe))
        prims.append(_p("round_rect", 1126, cy_card + (c_h - 36) / 2, 42, 36, fill=stripe, alpha=0.24, radius=8))
        prims.append(_p("text", 1126, cy_card + (c_h - 26) / 2, 42, 26, text=f"{ci_c + 1:02d}",
                        font="Consolas", font_size=13.0, bold=True, color="#FFFFFF", align="center", valign="middle"))
        prims.append(_p("text", 1184, cy_card + 12, 344, c_h - 24, text=c_txt,
                        font_size=17.0, bold=True, color=on_ink, valign="middle", line_spacing=1.15))
        cy_card += c_h + c_gap
    # Dải chân panel phải (title-block gọn)
    prims.append(_p("rect", 1048, 792, 552, 108, fill=acc_hex, bleed=True))
    prims.append(_p("text", 1104, 818, 444, 56, text="01  ·  NATIVE EDITABLE DECK", font="Consolas",
                    font_size=12.5, bold=True, color=_on_color(acc_hex), valign="middle"))
    # Cột nội dung trái thoáng & sắc nét
    prims.append(_p("rect", 96, 104, 88, 8, fill="$accent"))
    _cover_title_block(prims, slide, theme, spec, 96, 132, 884, max_title_h=340)
    prims.append(_p("line", 96, 766, 884, 1.4, points=[[96, 766], [980, 766]], line="$border", line_width=1.2))
    if slide.get("source"):
        prims.append(_p("text", 96, 792, 884, 54, text=str(slide["source"]), font_size=12.0, color="$muted", line_spacing=1.25))
    return prims

def _semantic_emblem_shape(node: dict[str, Any]) -> str:
    """Ánh xạ ngữ nghĩa nút sang AutoShape chuẩn PowerPoint để lồng ghép trực quan."""
    hint = " ".join(str(node.get(k) or "") for k in ("shape", "type", "icon", "code", "label")).lower()
    if any(k in hint for k in ("database", "db", "sql", "storage", "historian", "bồn", "bể", "tank", "xy lanh", "xi-lanh", "can", "press")):
        return "can"
    if any(k in hint for k in ("cloud", "saas", "aws", "azure", "internet", "api", "gateway")):
        return "cloud"
    if any(k in hint for k in ("server", "plc", "cube", "box", "hardware", "edge", "container", "bơm", "pump", "motor", "động cơ", "biến tần", "vfd")):
        return "cube"
    if any(k in hint for k in ("doc", "report", "spec", "sop", "log", "file", "hồ sơ", "tài liệu")):
        return "folded_corner"
    if any(k in hint for k in ("brain", "ai", "model", "engine", "cpu", "core", "agent", "robot", "hexagon")):
        return "hexagon"
    if any(k in hint for k in ("valve", "van", "shield", "safety", "an toàn", "estop", "e-stop", "check", "gate", "switch", "cb")):
        return "octagon"
    if any(k in hint for k in ("sensor", "cảm biến", "stream", "input", "output", "io", "queue", "mq", "conveyor")):
        return "parallelogram"
    return "ellipse"


def _draw_node_emblem(prims: list, x: float, y: float, size: float, node: dict[str, Any], color: str) -> None:
    """Vẽ cụm biểu tượng ghép từ AutoShape PowerPoint chuẩn + icon vector ở giữa."""
    eshape = _semantic_emblem_shape(node)
    icon_name = str(node.get("icon") or "gear")
    if eshape == "can":
        prims.append(_p("can", x + 4, y + 2, size - 8, size - 4, fill=color, alpha=0.22, line=color, line_width=1.8))
    elif eshape == "cube":
        prims.append(_p("cube", x + 3, y + 3, size - 6, size - 6, fill=color, alpha=0.22, line=color, line_width=1.8))
    elif eshape == "cloud":
        prims.append(_p("cloud", x, y + 7, size, size - 14, fill=color, alpha=0.22, line=color, line_width=1.8))
    elif eshape == "folded_corner":
        prims.append(_p("folded_corner", x + 6, y + 2, size - 12, size - 4, fill=color, alpha=0.20, line=color, line_width=1.8))
    elif eshape == "hexagon":
        prims.append(_p("hexagon", x + 1, y + 3, size - 2, size - 6, fill=color, alpha=0.20, line=color, line_width=1.8))
    elif eshape == "octagon":
        prims.append(_p("octagon", x + 2, y + 2, size - 4, size - 4, fill=color, alpha=0.20, line=color, line_width=1.8))
    elif eshape == "parallelogram":
        prims.append(_p("parallelogram", x + 1, y + 7, size - 2, size - 14, fill=color, alpha=0.20, line=color, line_width=1.8))
    else:
        prims.append(_p("ellipse", x, y, size, size, fill=color, alpha=0.18, line=color, line_width=1.4))
    pad = size * 0.26
    prims.append(_p("icon", x + pad, y + pad, size - 2 * pad, size - 2 * pad, name=icon_name, line=color, line_width=1.9))


def _gen_system(slide: dict, theme: dict, spec: dict) -> list[dict]:
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Sơ đồ hệ thống"))
    rad = _theme_radius(theme, 12.0)
    lang = _lang(theme)
    card_shape = "snip_rect" if lang in ("blueprint", "swiss", "duotone") else "round_rect"
    diagram = slide.get("diagram") if isinstance(slide.get("diagram"), dict) else {}
    nodes = spec.get("nodes") or diagram.get("nodes") or []
    edges = spec.get("edges") or diagram.get("edges") or []
    nodes = [n for n in nodes if isinstance(n, dict)][:8]
    if not nodes and slide.get("bullets"):
        nodes = [
            {"id": f"N{i+1}", "code": f"BLK-{i+1:02d}", "label": str(b).split("—")[0].strip()[:34],
             "sub": (str(b).split("—", 1)[1].strip()[:44] if "—" in str(b) else ""), "icon": "gear"}
            for i, b in enumerate((slide.get("bullets") or [])[:6])
        ]
    if not nodes:
        nodes = [{"id": f"N{i+1}", "label": f"Khối {i+1}", "sub": "", "icon": "gear"} for i in range(6)]
    cols = 3 if len(nodes) > 4 else max(1, len(nodes))
    rows = math.ceil(len(nodes) / cols)
    area_x, area_y, area_w = 72.0, max(top_y + 10.0, 260.0), 1456.0
    area_h = 804.0 - area_y
    cell_w, cell_h = area_w / cols, area_h / rows
    box_w, box_h = min(404.0, cell_w - 86), min(182.0, cell_h - 62)
    pos: dict[str, tuple[float, float]] = {}
    node_rects: list[tuple[float, float, float, float]] = []
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    for i, n in enumerate(nodes):
        r, c = divmod(i, cols)
        if r % 2 == 1 and rows > 1:
            c = cols - 1 - c  # luồng rắn bò
        x = area_x + c * cell_w + (cell_w - box_w) / 2
        y = area_y + r * cell_h + (cell_h - box_h) / 2
        pos[str(n.get("id") or f"N{i+1}")] = (x + box_w / 2, y + box_h / 2)
        node_rects.append((x, y, box_w, box_h))
        color = palette[i % len(palette)]
        prims.append(_p(card_shape, x, y, box_w, box_h, fill="$surface", line="$border", line_width=1.4, radius=rad))
        prims.append(_p("rect", x, y + (10 if card_shape == "snip_rect" else 0), 8, box_h - (20 if card_shape == "snip_rect" else 0), fill=color))
        _draw_node_emblem(prims, x + 22, y + 22, 56, n, color)
        prims.append(_p("text", x + 92, y + 16, box_w - 110, 26, text=str(n.get("code") or f"BLK-{i+1:02d}"), font="Consolas", font_size=11.5, bold=True, color=color))
        prims.append(_p("text", x + 92, y + 44, box_w - 110, max(52.0, box_h - 98), text=str(n.get("label") or ""), font_size=17.0, bold=True, color="$text", line_spacing=1.10))
        if n.get("sub"):
            prims.append(_p("line", x + 22, y + box_h - 46, box_w - 44, 1, points=[[x + 22, y + box_h - 46], [x + box_w - 22, y + box_h - 46]], line="$border", line_width=0.8, alpha=0.6))
            prims.append(_p("text", x + 22, y + box_h - 40, box_w - 44, 32, text=str(n["sub"]), font_size=12, color="$muted"))
    edge_list = [e for e in edges if isinstance(e, dict) and str(e.get("from")) in pos and str(e.get("to")) in pos]
    if not edge_list:
        ids = [str(n.get("id") or f"N{i+1}") for i, n in enumerate(nodes)]
        edge_list = [{"from": ids[i], "to": ids[i + 1], "label": ""} for i in range(len(ids) - 1)]
    # Vẽ toàn bộ đường nối TRƯỚC, né mọi hộp nút, rồi mới đặt pill nhãn vào khoảng trống thật!
    pill_queue: list[tuple[float, float, str]] = []
    placed_pills: list[tuple[float, float, float]] = []
    bottom_chan = 816.0
    mid_chan = (area_y + area_h / 2) if rows > 1 else (area_y - 16.0)
    for e in edge_list:
        x1, y1 = pos[str(e["from"])]; x2, y2 = pos[str(e["to"])]
        if abs(x2 - x1) > cell_w * 1.2:
            # Nhảy cách ≥ 2 cột (kể cả cùng hàng): luôn vòng theo hành lang ngoài, KHÔNG cắt xuyên hộp giữa!
            if y1 > area_y + area_h * 0.45 and y2 > area_y + area_h * 0.45:
                pts = [[x1, y1 + box_h / 2], [x1, bottom_chan], [x2, bottom_chan], [x2, y2 + box_h / 2]]
            else:
                pts = [[x1, y1 + box_h / 2], [x1, mid_chan], [x2, mid_chan], [x2, y2 - box_h / 2 if y2 > mid_chan else y2 + box_h / 2]]
        elif abs(y2 - y1) < 12:
            sx = x1 + (box_w / 2 if x2 > x1 else -box_w / 2)
            ex = x2 - (box_w / 2 if x2 > x1 else -box_w / 2)
            pts = [[sx, y1], [ex, y2]]
        else:
            sy_e = y1 + (box_h / 2 if y2 > y1 else -box_h / 2)
            ey_e = y2 - (box_h / 2 if y2 > y1 else -box_h / 2)
            pts = [[x1, sy_e], [x1, (y1 + y2) / 2], [x2, (y1 + y2) / 2], [x2, ey_e]]
        prims.append(_p("connector", 0, 0, 0, 0, points=pts, line="$accent", line_width=2.4, arrow_end=True))
        if e.get("label"):
            lbl = str(e["label"])[:18]
            pw = max(92.0, min(168.0, 32.0 + len(lbl) * 7.8))
            seg = max(range(len(pts) - 1), key=lambda k: abs(pts[k + 1][0] - pts[k][0]) + abs(pts[k + 1][1] - pts[k][1]))
            mx = (pts[seg][0] + pts[seg + 1][0]) / 2
            my = (pts[seg][1] + pts[seg + 1][1]) / 2
            for dx, dy in ((0, 0), (0, -28), (0, 28), (pw / 2 + 12, 0), (-pw / 2 - 12, 0), (0, -56), (0, 56)):
                cx, cy = mx + dx, my + dy
                hit_node = any(nx - pw / 2 - 4 < cx < nx + nw + pw / 2 + 4 and ny - 18 < cy < ny + nh + 18 for nx, ny, nw, nh in node_rects)
                hit_pill = any(abs(cx - px) < (pw + bw) / 2 + 6 and abs(cy - py) < 34 for px, py, bw in placed_pills)
                if not hit_node and not hit_pill and 80 < cx < 1520 and top_y < cy < 830:
                    mx, my = cx, cy
                    break
            placed_pills.append((mx, my, pw))
            pill_queue.append((mx, my, lbl))
    for mx, my, lbl in pill_queue:
        pw = max(92.0, min(168.0, 32.0 + len(lbl) * 7.8))
        prims.append(_p("round_rect", mx - pw / 2, my - 15, pw, 30, fill="$bg", line="$border", line_width=1.1, radius=14))
        prims.append(_p("text", mx - pw / 2 + 6, my - 11, pw - 12, 22, text=lbl, font_size=10.5, bold=True, color="$text", align="center", valign="middle"))
    return prims


def _gen_process(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Quy trình SmartArt PowerPoint chuẩn: dải mũi tên Chevron/Home-Plate lồng khít phía trên +
    thẻ công đoạn căn thẳng cột bên dưới (VÀO/RA/CHỦ TRÌ) + dải Kiểm soát Quy trình đáy."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Quy trình chuẩn"))
    rad = _theme_radius(theme, 10.0)
    lang = _lang(theme)
    card_shape = "snip_rect" if lang in ("blueprint", "swiss") else "round_rect"
    steps = [s for s in (spec.get("steps") or slide.get("steps") or []) if isinstance(s, dict)][:5]
    if not steps and slide.get("bullets"):
        steps = [{"title": str(b).split("—")[0].strip()[:44], "detail": (str(b).split("—", 1)[1].strip() if "—" in str(b) else "")}
                 for b in (slide.get("bullets") or [])[:5]]
    if not steps:
        steps = [{"title": f"Bước {i+1}", "detail": ""} for i in range(4)]
    n = len(steps)
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C"]
    bullets = slide.get("bullets") or spec.get("bullets") or []
    chev_y = max(top_y + 8.0, 272.0)
    chev_h = 84.0
    tip = chev_h * 0.30
    # Lồng ghép PowerPoint Home-Plate (bước 1) + Chevron (bước 2..N) với khe hở sạch chuẩn SmartArt!
    step_span = 1456.0 / n
    overlap = 14.0
    card_top = chev_y + chev_h + 18.0
    card_bot = 746.0 if bullets else 822.0
    card_h = card_bot - card_top
    card_gap = 18.0
    card_w = (1456.0 - card_gap * (n - 1)) / n
    for i, s in enumerate(steps):
        color = palette[i % len(palette)]
        on_col = _on_color(_color(color, theme))
        # Mũi tên PowerPoint Home-Plate (i=0) hoặc Chevron (i>0) lồng ghép chuẩn SmartArt
        cx_shape = 72.0 + i * step_span - (overlap if i > 0 else 0.0)
        cw_shape = step_span + (overlap if i > 0 else 0.0) - (6.0 if i < n - 1 else 0.0)
        stype = "home_plate" if i == 0 else "chevron"
        prims.append(_p(stype, cx_shape, chev_y, cw_shape, chev_h, fill=color))
        # Số thứ tự + nhãn ngắn nằm gọn vùng an toàn bên trong Chevron (né hoàn toàn mũi nhọn!)
        txt_left = cx_shape + (22.0 if i == 0 else tip + 18.0)
        txt_w = max(80.0, cw_shape - (tip + 30.0 if i == 0 else tip * 2.0 + 26.0))
        prims.append(_p("text", txt_left, chev_y + 10, txt_w, 24,
                        text=f"BƯỚC {i+1:02d}" + (f"  ·  {s['duration']}" if s.get("duration") else ""),
                        font="Consolas", font_size=11.0, bold=True, color=on_col))
        prims.append(_p("text", txt_left, chev_y + 34, txt_w, 42,
                        text=str(s.get("title") or ""), font_size=14.5, bold=True, color=on_col, line_spacing=1.06))
        # Thẻ chi tiết công đoạn căn thẳng cột bên dưới
        x = 72.0 + i * (card_w + card_gap)
        prims.append(_p(card_shape, x, card_top, card_w, card_h, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", x, card_top, card_w, 6, fill=color))
        detail_h = max(92.0, card_h - 148.0)
        prims.append(_p("text", x + 18, card_top + 20, card_w - 36, detail_h,
                        text=str(s.get("detail") or s.get("title") or ""),
                        font_size=13.5, color="$text", line_spacing=1.22))
        io_lines = []
        if s.get("input"): io_lines.append(f"VÀO: {s['input']}")
        if s.get("output"): io_lines.append(f"RA: {s['output']}")
        if io_lines:
            prims.append(_p("line", x + 18, card_bot - 116, card_w - 36, 1,
                            points=[[x + 18, card_bot - 116], [x + card_w - 18, card_bot - 116]],
                            line="$border", line_width=0.9, alpha=0.65))
            prims.append(_p("text", x + 18, card_bot - 108, card_w - 36, 56, text="\n".join(io_lines),
                            font_size=11.5, bold=True, color="$muted", line_spacing=1.18))
        owner_parts = []
        if s.get("owner"):
            owner_parts.append(f"CHỦ TRÌ: {s['owner']}")
        elif s.get("duration"):
            owner_parts.append(f"THỜI LƯỢNG: {s['duration']}")
        if owner_parts:
            prims.append(_p("rect", x + 14, card_bot - 44, card_w - 28, 32, fill="$surface_alt"))
            prims.append(_p("text", x + 20, card_bot - 41, card_w - 40, 26, text=" · ".join(owner_parts),
                            font="Consolas", font_size=10.5, bold=True, color=color, valign="middle"))
    if bullets:
        prims.append(_p("round_rect", 72, 760, 1456, 68, fill="$surface_alt", line="$border", line_width=1.1, radius=rad))
        prims.append(_p("rect", 72, 760, 8, 68, fill="$accent"))
        prims.append(_p("text", 96, 772, 236, 44, text="KIỂM SOÁT QUY TRÌNH", font="Consolas", font_size=12, bold=True, color="$accent", valign="middle"))
        prims.append(_p("text", 342, 768, 1164, 52, text=" · ".join(str(b) for b in bullets[:2]),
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
    """Mặt cắt & cụm thiết bị dựng từ AutoShape chuẩn PowerPoint lồng ghép (snip_rect, can,
    inv_trapezoid, cube, hexagon) + kích thước CAD + thẻ callout căn thẳng không chồng chữ."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Mặt cắt & điểm đo"))
    rad = _theme_radius(theme, 10.0)
    parts = [pt for pt in (spec.get("parts") or slide.get("callouts") or []) if isinstance(pt, dict)][:6]
    if not parts:
        parts = [{"part": "Khung thân thiết bị", "spec": ""}, {"part": "Cụm chấp hành chính", "spec": ""},
                 {"part": "Cụm làm việc", "spec": ""}, {"part": "Bàn / Bệ đỡ", "spec": ""},
                 {"part": "Cảm biến đo kiểm", "spec": ""}]
    by = max(top_y + 10.0, 276.0)
    bh = 780.0 - by
    # Khung bản vẽ CAD chuẩn PowerPoint AutoShape (snip_rect + lưới tọa độ mảnh)
    prims.append(_p("snip_rect", 148, by, 764, bh, fill="$surface", line="$border", line_width=1.4))
    for gx in range(1, 7):
        lx = 148 + gx * (764.0 / 7.0)
        prims.append(_p("line", lx, by + 16, 1, bh - 32, points=[[lx, by + 16], [lx, by + bh - 16]], line="$border", line_width=0.7, alpha=0.4))
    for gy in range(1, 4):
        ly = by + gy * (bh / 4.0)
        prims.append(_p("line", 164, ly, 732, 1, points=[[164, ly], [896, ly]], line="$border", line_width=0.7, alpha=0.4))
    # Cụm thiết bị lồng ghép từ AutoShape native: Dầm trên (snip_rect), Xi-lanh (can), Đầu công tác (inv_trapezoid),
    # Bàn máy (cube), Cảm biến/Điều khiển (hexagon + cube), Chân đỡ (trapezoid)
    prims.append(_p("snip_rect", 248, by + 26, 540, 68, fill="$accent2", line="$border", line_width=1.2))
    prims.append(_p("can", 456, by + 90, 124, 134, fill="$accent", line="$bg", line_width=1.6))
    prims.append(_p("inv_trapezoid", 412, by + 224, 212, 66, fill="$accent", alpha=0.88, line="$bg", line_width=1.2))
    prims.append(_p("cube", 286, by + 300, 464, 72, fill="$surface_alt", line="$accent2", line_width=1.8))
    prims.append(_p("trapezoid", 252, by + 388, 110, 62, fill="$muted", alpha=0.78))
    prims.append(_p("trapezoid", 674, by + 388, 110, 62, fill="$muted", alpha=0.78))
    prims.append(_p("hexagon", 746, by + 132, 108, 96, fill="$surface_alt", line="$accent", line_width=2.0))
    prims.append(_p("icon", 782, by + 162, 36, 36, name="sensor", line="$accent", line_width=2.2))
    # Đường kích thước CAD hai đầu mũi tên
    prims.append(_p("connector", 0, 0, 0, 0, points=[[248, 804], [788, 804]], line="$muted", line_width=1.6, arrow_start=True, arrow_end=True))
    prims.append(_p("text", 418, 774, 200, 28, text=str(spec.get("width_label") or "1.250 mm"), font="Consolas", font_size=12.5, bold=True, color="$muted", align="center"))
    prims.append(_p("connector", 0, 0, 0, 0, points=[[118, by + 26], [118, by + bh - 26]], line="$muted", line_width=1.6, arrow_start=True, arrow_end=True))
    prims.append(_p("text", 28, by + bh / 2 - 16, 84, 28, text=str(spec.get("height_label") or "2.400"), font="Consolas", font_size=12.5, bold=True, color="$muted", align="center", rotation=270))
    # Neo điểm đo + dây dẫn + thẻ chú thích căn thẳng cột phải
    anchors = [(518, by + 60), (518, by + 156), (518, by + 256), (518, by + 336), (800, by + 180), (306, by + 418)]
    n_parts = len(parts)
    row_step = min(92.0, (820.0 - by) / max(1, n_parts))
    row_h = min(76.0, row_step - 10.0)
    on_acc = _on_color(_color("$accent", theme))
    for i, part in enumerate(parts):
        ax, ay = anchors[i % len(anchors)]
        ry = by + i * row_step
        prims.append(_p("connector", 0, 0, 0, 0, points=[[ax + 20, ay], [948, ry + row_h / 2], [978, ry + row_h / 2]], line="$accent", line_width=1.4, dash="dash", arrow_end=False))
        prims.append(_p("ellipse", ax - 19, ay - 19, 38, 38, fill="$accent", line="$bg", line_width=2.0))
        prims.append(_p("text", ax - 19, ay - 13, 38, 26, text=str(i + 1), font="Consolas", font_size=14, bold=True, color=on_acc, align="center", valign="middle"))
        prims.append(_p("round_rect", 980, ry, 548, row_h, fill="$surface", line="$border", line_width=1.1, radius=rad))
        prims.append(_p("rect", 980, ry, 6, row_h, fill="$accent"))
        prims.append(_p("ellipse", 1002, ry + (row_h - 36) / 2, 36, 36, fill="$accent"))
        prims.append(_p("text", 1002, ry + (row_h - 26) / 2, 36, 26, text=str(i + 1), font="Consolas", font_size=14, bold=True, color=on_acc, align="center", valign="middle"))
        prims.append(_p("text", 1054, ry + 8, 458, 30, text=str(part.get("part") or part.get("label") or ""), font_size=15.5, bold=True, color="$text"))
        prims.append(_p("text", 1054, ry + 38, 458, max(24.0, row_h - 44.0), text=str(part.get("spec") or part.get("detail") or ""), font_size=12.0, color="$muted"))
    return prims


def _gen_timeline(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Lộ trình Milestone Track trưởng thành: dải mốc tiến độ, thẻ cột đầy đủ ngày/trạng thái/đầu ra, không còn 4 hộp trôi lơ lửng."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Lộ trình & mốc gate"))
    rad = _theme_radius(theme, 10.0)
    rag_fg, rag_bg, _ = _rag_palette(theme)
    items = [it for it in (spec.get("items") or slide.get("milestones") or []) if isinstance(it, dict)][:5]
    if not items and slide.get("bullets"):
        items = [{"date": f"Mốc {i+1:02d}", "title": str(b).split("—")[0].strip()[:44],
                  "detail": (str(b).split("—", 1)[1].strip() if "—" in str(b) else "")}
                 for i, b in enumerate((slide.get("bullets") or [])[:5])]
    if not items:
        items = [{"date": f"Mốc {i+1}", "title": "", "detail": ""} for i in range(4)]
    n = len(items)
    gap = 24.0
    col_w = (1456.0 - gap * (n - 1)) / n
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C"]
    track_y = max(top_y + 84.0, 344.0)
    # Thanh trục tiến độ chính
    prims.append(_p("rect", 72 + col_w / 2, track_y - 3, 1456 - col_w, 6, fill="$border"))
    prims.append(_p("connector", 0, 0, 0, 0,
                    points=[[72 + col_w / 2, track_y], [1528 - col_w / 2 + 24, track_y]],
                    line="$accent", line_width=3.6, arrow_end=True))
    card_top = track_y + 60.0
    bullets = slide.get("bullets") or spec.get("bullets") or []
    card_bot = 746.0 if bullets else 818.0
    card_h = card_bot - card_top
    for i, it in enumerate(items):
        x = 72.0 + i * (col_w + gap)
        cx = x + col_w / 2
        rag_k = str(it.get("rag") or "").strip().lower()
        color = rag_fg[rag_k] if rag_k in rag_fg else palette[i % len(palette)]
        on_col = _on_color(_color(color, theme))
        # Nhãn ngày phía trên trục
        date_str = str(it.get("date") or f"MỐC {i+1:02d}")
        prims.append(_p("round_rect", cx - min(col_w * 0.44, 110.0), track_y - 66,
                        min(col_w * 0.88, 220.0), 34, fill=color, radius=min(rad, 8.0)))
        prims.append(_p("text", cx - min(col_w * 0.44, 110.0) + 6, track_y - 62,
                        min(col_w * 0.88, 220.0) - 12, 26, text=date_str,
                        font="Consolas", font_size=12.5, bold=True, color=on_col, align="center", valign="middle"))
        # Nút mốc đánh số trên trục + vạch nối xuống thẻ
        prims.append(_p("line", cx, track_y + 24, 2, card_top - (track_y + 24),
                        points=[[cx, track_y + 24], [cx, card_top]], line=color, line_width=2.0, dash="dash"))
        prims.append(_p("ellipse", cx - 26, track_y - 26, 52, 52, fill=color, line="$bg", line_width=3.0))
        prims.append(_p("text", cx - 26, track_y - 16, 52, 32, text=f"{i+1:02d}",
                        font="Consolas", font_size=15, bold=True, color=on_col, align="center", valign="middle"))
        # Thẻ mốc đầy đặn, cân đối
        prims.append(_p("round_rect", x, card_top, col_w, card_h, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", x, card_top, col_w, 8, fill=color))
        prims.append(_p("text", x + 22, card_top + 26, col_w - 44, 82, text=str(it.get("title") or ""),
                        font_size=18.0, bold=True, color="$text", line_spacing=1.15))
        prims.append(_p("line", x + 22, card_top + 114, col_w - 44, 1,
                        points=[[x + 22, card_top + 114], [x + col_w - 22, card_top + 114]],
                        line="$border", line_width=0.9, alpha=0.7))
        prims.append(_p("text", x + 22, card_top + 128, col_w - 44, max(80.0, card_h - 196.0),
                        text=str(it.get("detail") or ""), font_size=14.0, color="$muted", line_spacing=1.26))
        if rag_k in rag_fg:
            lbl_map = {"green": "ĐÚNG HẠN", "amber": "THEO DÕI", "red": "ĐƯỜNG GĂNG"}
            prims.append(_p("round_rect", x + 22, card_bot - 48, min(col_w - 44, 146.0), 30,
                            fill=rag_bg[rag_k], radius=min(rad, 12.0)))
            prims.append(_p("text", x + 22, card_bot - 45, min(col_w - 44, 146.0), 24,
                            text=lbl_map[rag_k], font="Consolas", font_size=10.5, bold=True,
                            color=rag_fg[rag_k], align="center", valign="middle"))
    if bullets:
        prims.append(_p("round_rect", 72, 760, 1456, 68, fill="$surface_alt", line="$border", line_width=1.1, radius=rad))
        prims.append(_p("rect", 72, 760, 8, 68, fill="$accent"))
        prims.append(_p("text", 98, 772, 190, 44, text="ĐƯỜNG GĂNG", font="Consolas", font_size=12, bold=True, color="$accent", valign="middle"))
        prims.append(_p("text", 296, 768, 1200, 52, text=" · ".join(str(b) for b in bullets[:2]),
                        font_size=13.5, color="$text", valign="middle", line_spacing=1.2))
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


def _edge_prims(prims: list, pos: dict, sizes: dict, edges: list, *, channel_y: float = 812.0, avoid: list | None = None) -> set:
    """Vẽ đường nối trực giao dùng chung; vẽ hết mũi tên trước rồi mới đặt pill nhãn trong khoảng trống thật (kiểm tra FULL bbox pill để KHÔNG BAO GIỜ chạm khối/chữ)."""
    used: set = set()
    label_boxes: list[tuple[float, float, float]] = []
    pending_pills: list[tuple[float, float, float, str]] = []
    node_rects = [(pos[k][0] - sizes[k][0] / 2, pos[k][1] - sizes[k][1] / 2,
                   sizes[k][0], sizes[k][1]) for k in pos]
    pill_h = 24.0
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
            _drop = min(channel_y, y1 + h1 / 2 + 36)
            pts = [[x1, y1 + h1 / 2], [x1, _drop], [44, _drop], [44, y2], [x2 - w2 / 2, y2]]
        elif x2 < x1 - 40:
            # Luồng ngược/phản hồi: đi vòng kênh dưới sạch sẽ, không cắt qua khối.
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
                        line_width=2.8 if str(e.get("flow")).lower() == "light" else 2.2,
                        dash=dash, arrow_end=True))
        if e.get("label"):
            label = str(e["label"])[:18]
            # Chọn đoạn dài nhất để neo pill (ưu tiên đoạn ngang khi phản hồi dưới đáy)
            seg = max(range(len(pts) - 1),
                      key=lambda i: abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]))
            mx = (pts[seg][0] + pts[seg + 1][0]) / 2
            my = (pts[seg][1] + pts[seg + 1][1]) / 2
            lw = max(68.0, min(192.0, measure_text_width(label, "Consolas", True, 9.8) + 28.0))
            pill_h = 26.0
            half_w = lw / 2.0
            half_h = pill_h / 2.0

            def _pill_clear(cx: float, cy: float, pad: float = 4.0) -> bool:
                if cx - half_w < 54 or cx + half_w > 1546 or cy - half_h < 228 or cy + half_h > 834:
                    return False
                if any(abs(cx - bx) < (lw + bw) / 2 + 6 and abs(cy - by) < pill_h + 6
                       for bx, by, bw in label_boxes):
                    return False
                if any(cx + half_w + pad > nx and cx - half_w - pad < nx + nw
                       and cy + half_h + pad > ny and cy - half_h - pad < ny + nh
                       for nx, ny, nw, nh in node_rects):
                    return False
                if any(cx + half_w + 2 > ax and cx - half_w - 2 < ax + aw
                       and cy + half_h + 2 > ay and cy - half_h - 2 < ay + ah
                       for ax, ay, aw, ah in (avoid or [])):
                    return False
                return True

            # Thử đặt đúng tâm đoạn nối, sau đó thử các vị trí dọc theo chính đường nối & lân cận thoáng!
            candidates: list[tuple[float, float]] = [(mx, my)]
            # Thêm các điểm neo trên tất cả đoạn nối (kể cả đoạn ngang/dọc phụ)
            for si_p in range(len(pts) - 1):
                p0, p1 = pts[si_p], pts[si_p + 1]
                for t_frac in (0.5, 0.35, 0.65):
                    candidates.append((p0[0] + (p1[0] - p0[0]) * t_frac, p0[1] + (p1[1] - p0[1]) * t_frac))
            for dx, dy in (
                (0, -24), (0, 24), (0, -44), (0, 44), (0, -68), (0, 68),
                (lw + 10, 0), (-lw - 10, 0),
                (half_w + 14, 0), (-half_w - 14, 0),
                (lw + 10, -26), (-lw - 10, -26),
                (lw + 10, 26), (-lw - 10, 26),
                (half_w + 14, -28), (-half_w - 14, -28),
                (half_w + 14, 28), (-half_w - 14, 28),
                (0, -96), (0, 96), (0, -124), (0, 124),
            ):
                candidates.append((mx + dx, my + dy))
            placed_ok = False
            for cx, cy in candidates:
                if _pill_clear(cx, cy, pad=4.0):
                    mx, my = cx, cy
                    placed_ok = True
                    break
            if not placed_ok:
                for cx, cy in candidates:
                    if _pill_clear(cx, cy, pad=1.0):
                        mx, my = cx, cy
                        placed_ok = True
                        break
            if not placed_ok:
                # Bắt buộc không đè pill nhãn khác lẫn chữ trong node: ưu tiên dịch ngang ra khoảng thoáng trước!
                for pad_try in (2.0, -4.0):
                    for dx, dy in (
                        (lw + 12, 0), (-lw - 12, 0), (lw + 42, 0), (-lw - 42, 0),
                        (lw + 84, 0), (-lw - 84, 0), (0, -34), (0, 34),
                        (lw + 12, -30), (-lw - 12, -30), (lw + 12, 30), (-lw - 12, 30),
                        (0, -64), (0, 64), (0, -96), (0, 96),
                    ):
                        cx, cy = mx + dx, my + dy
                        if _pill_clear(cx, cy, pad=pad_try):
                            mx, my = cx, cy
                            placed_ok = True
                            break
                    if placed_ok:
                        break
            label_boxes.append((mx, my, lw))
            pending_pills.append((mx, my, lw, label))
    for mx, my, lw, label in pending_pills:
        prims.append(_p("round_rect", mx - lw / 2, my - pill_h / 2, lw, pill_h, fill="$bg",
                        line="$border", line_width=1.0, radius=12))
        prims.append(_p("text", mx - lw / 2 + 4, my - pill_h / 2 + 2, lw - 8, pill_h - 4, text=label,
                        font="Consolas", font_size=9.8, bold=True, color="$text", align="center", valign="middle"))
    return used


def _legend(prims: list, used: set) -> None:
    """Chú giải kiểu luồng đặt ở khoảng trống mép trên (x = 630..1260) — không bao giờ đè kicker hay badge layout."""
    flows = [f for f in FLOW_STYLES if f in used]
    if len(flows) < 2:
        return
    items = [(f, _flow_style(f)) for f in flows[:4]]
    text_ws = [max(76.0, len(lbl) * 10.2 + 12.0) for _, (_, _, lbl) in items]
    widths = [34.0 + tw + 12.0 for tw in text_ws]
    x = max(628.0, 1260.0 - sum(widths))
    for (_, (color, dash, label)), tw, wdt in zip(items, text_ws, widths):
        prims.append(_p("line", x, 52, 28, 2, points=[[x, 52], [x + 28, 52]],
                        line=color, line_width=2.6, dash=dash))
        prims.append(_p("text", x + 34, 38, tw, 28, text=label, font_size=10.5, color="$muted", valign="middle"))
        x += wdt


def _node_card(prims: list, n: dict, x: float, y: float, w: float, h: float, color: str,
               *, theme: dict[str, Any] | None = None) -> None:
    """Thẻ khối kiến trúc lồng ghép 3 tầng AutoShape PowerPoint chuẩn:
    thẻ nền sắc nét + dải nhấn trái + biểu tượng ngữ nghĩa (can/hexagon/cube/cloud) + dải thông số mono đáy."""
    explicit = str(n.get("shape") or "").lower()
    lang = _lang(theme or {}) if theme else "editorial"
    default_card = "snip_rect" if lang in ("blueprint", "swiss") else "round_rect"
    shape = explicit if explicit in ("round_rect", "rect", "snip_rect", "ellipse", "diamond", "hexagon") else default_card
    rad = _theme_radius(theme or {}, 10.0) if theme else 10.0
    prims.append(_p(shape, x, y, w, h, fill="$surface", line="$border", line_width=1.2, radius=rad))
    prims.append(_p("rect", x, y + 8, 6, h - 16, fill=color))
    emb_sz = 44.0 if h < 132 else 48.0
    _draw_node_emblem(prims, x + 16, y + 14, emb_sz, n, color)
    code_s = str(n.get("code") or "").strip()
    if code_s:
        badge_w = min(w - emb_sz - 34, max(44.0, len(code_s) * 9.5 + 16.0))
        prims.append(_p("round_rect", x + emb_sz + 26, y + 12, badge_w, 22, fill=color, alpha=0.14, radius=6))
        prims.append(_p("text", x + emb_sz + 28, y + 13, badge_w - 4, 20, text=code_s,
                        font="Consolas", font_size=10.2, bold=True, color=color, align="center", valign="middle"))
    title_top = y + (38 if code_s else 16)
    has_sub = bool(n.get("sub") and h >= 104)
    title_h = max(30.0, h - (76.0 if has_sub else 46.0))
    prims.append(_p("text", x + emb_sz + 26, title_top, w - emb_sz - 36, title_h, text=str(n.get("label") or ""),
                    font_size=15.0, bold=True, color="$text", line_spacing=1.08))
    if has_sub:
        sub_h = 30.0
        prims.append(_p("rect", x + 12, y + h - sub_h - 6, w - 24, sub_h, fill="$surface_alt", alpha=0.85))
        prims.append(_p("text", x + 20, y + h - sub_h - 4, w - 40, sub_h - 4, text=str(n["sub"]),
                        font="Consolas", font_size=10.5, color="$muted", valign="middle"))


def _gen_architecture(slide: dict, theme: dict, spec: dict, kind: str) -> list[dict]:
    """Sơ đồ kiến trúc đa tầng theo vùng/lớp — 3 tầng AutoShape PowerPoint lồng ghép + hành lang nối rộng sạch không đè chữ."""
    preset = _DOMAIN_PRESETS.get(kind) or _DOMAIN_PRESETS["data_flow"]
    kicker, default_orientation = ARCHITECTURE_DOMAINS.get(kind, ("Sơ đồ kiến trúc", "columns"))
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or kicker))
    raw_nodes = [n for n in (spec.get("nodes") or []) if isinstance(n, dict)][:12]
    raw_layers = [l for l in (spec.get("layers") or []) if isinstance(l, dict)][:5]
    raw_edges = spec.get("edges") or []
    # Chịu biến thể JSON Qwen 3.8 Flash: layers lồng `nodes` bên trong và dùng `name` thay `label`!
    norm_layers: list[dict] = []
    extracted_nodes: list[dict] = []
    for li_r, l_item in enumerate(raw_layers):
        lid_r = str(l_item.get("id") or f"L{li_r + 1}").strip()
        lbl_r = str(l_item.get("label") or l_item.get("name") or l_item.get("title") or f"Tầng {li_r + 1}").strip()
        norm_layers.append({"id": lid_r, "label": lbl_r})
        if isinstance(l_item.get("nodes"), list):
            for nd_i in l_item["nodes"]:
                if isinstance(nd_i, dict):
                    nd_c = dict(nd_i)
                    nd_c.setdefault("layer", lid_r)
                    extracted_nodes.append(nd_c)
    if not raw_nodes and extracted_nodes:
        raw_nodes = extracted_nodes[:12]
    if raw_nodes:
        nodes = raw_nodes
        layers = norm_layers or [{"id": "main", "label": kicker}]
        edges = raw_edges
    elif slide.get("bullets"):
        # Nếu user/Qwen đưa bullets thật mà quên điền nodes, dựng node thật từ bullets — KHÔNG đổ preset OEE/mẫu!
        b_items = [str(b).strip() for b in (slide.get("bullets") or []) if str(b).strip()][:8]
        n_layers = min(3, max(2, (len(b_items) + 1) // 2))
        layers = [{"id": f"L{i+1}", "label": f"Tầng {i+1}"} for i in range(n_layers)]
        nodes = []
        for i, b in enumerate(b_items):
            parts_b = b.split("—", 1) if "—" in b else (b.split(":", 1) if ":" in b else [b, ""])
            nodes.append({
                "id": f"N{i+1}", "layer": layers[min(n_layers - 1, i * n_layers // max(1, len(b_items)))]["id"],
                "code": f"M-{i+1:02d}", "label": parts_b[0].strip()[:38],
                "sub": parts_b[1].strip()[:44] if len(parts_b) > 1 else "", "icon": "gear",
            })
        edges = [{"from": f"N{i+1}", "to": f"N{i+2}", "label": "", "flow": "data"} for i in range(len(nodes) - 1)]
    else:
        layers = [l for l in (raw_layers or preset.get("layers") or []) if isinstance(l, dict)][:5]
        nodes = [n for n in (preset.get("nodes") or []) if isinstance(n, dict)][:12]
        edges = raw_edges or preset.get("edges") or []
    if not nodes:
        nodes = [{"id": f"N{i+1}", "label": f"Khối {i+1}", "icon": "gear"} for i in range(6)]
    layer_ids = [str(l.get("id") or f"L{i}") for i, l in enumerate(layers)]
    if not layer_ids:
        layer_ids = ["main"]
        layers = [{"id": "main", "label": ""}]
    groups: dict[str, list[dict]] = {lid: [] for lid in layer_ids}
    for i, n in enumerate(nodes):
        lid = str(n.get("layer") or "")
        if lid not in groups:
            lid = layer_ids[min(len(layer_ids) - 1, i * len(layer_ids) // max(1, len(nodes)))]
        groups[lid].append(n)
    orientation = str(spec.get("orientation") or default_orientation).lower()
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    area_x, area_y, area_w = 72.0, max(top_y + 4.0, 250.0), 1456.0
    area_h = 774.0 - area_y
    pos: dict[str, tuple[float, float]] = {}
    sizes: dict[str, tuple[float, float]] = {}
    rad = _theme_radius(theme, 10.0)
    if orientation == "rows":
        row_gap = 20.0
        band_h = (area_h - row_gap * (len(layer_ids) - 1)) / len(layer_ids)
        for li, lid in enumerate(layer_ids):
            y0 = area_y + li * (band_h + row_gap)
            color = palette[li % len(palette)]
            prims.append(_p("round_rect", area_x, y0, area_w, band_h, fill=color,
                            alpha=0.06, line="$border", line_width=1.0, dash="dash", radius=rad))
            prims.append(_p("rect", area_x, y0, 8, band_h, fill=color))
            prims.append(_p("text", area_x + 22, y0 + 10, 320, 24,
                            text=str(layers[li].get("label") or "").upper(),
                            font="Consolas", font_size=11.0, bold=True, color=color))
            group = groups[lid]
            if not group:
                continue
            node_gap = 44.0
            box_w = min(370.0, (area_w - 64 - node_gap * (len(group) - 1)) / len(group))
            box_h = min(114.0, band_h - 46)
            total_w = box_w * len(group) + node_gap * (len(group) - 1)
            x = area_x + (area_w - total_w) / 2
            y = y0 + band_h - box_h - 10
            for n in group:
                _node_card(prims, n, x, y, box_w, box_h, color, theme=theme)
                nid = str(n.get("id") or n.get("label"))
                pos[nid] = (x + box_w / 2, y + box_h / 2); sizes[nid] = (box_w, box_h)
                x += box_w + node_gap
    else:
        n_lanes = len(layer_ids)
        lane_gap = 38.0 if n_lanes >= 3 else 48.0
        band_w = (area_w - lane_gap * (n_lanes - 1)) / n_lanes
        for li, lid in enumerate(layer_ids):
            x0 = area_x + li * (band_w + lane_gap)
            color = palette[li % len(palette)]
            # Tầng 1 lồng ghép: container vùng nét đứt + dải tiêu đề giai đoạn rõ ràng
            prims.append(_p("round_rect", x0, area_y, band_w, area_h, fill=color,
                            alpha=0.05, line="$border", line_width=1.0, dash="dash", radius=rad))
            prims.append(_p("round_rect", x0, area_y, band_w, 34, fill=color, alpha=0.14, radius=min(rad, 8.0)))
            prims.append(_p("rect", x0, area_y, band_w, 4, fill=color))
            prims.append(_p("text", x0 + 12, area_y + 6, band_w - 24, 24,
                            text=f"0{li + 1} · {str(layers[li].get('label') or '').upper()}",
                            font="Consolas", font_size=11.0, bold=True, color=color, align="center", valign="middle"))
            group = groups[lid]
            if not group:
                continue
            node_pad_x = 14.0
            v_gap = 46.0 if len(group) == 2 else 30.0
            box_w = min(360.0, band_w - 2 * node_pad_x)
            avail_lane_h = area_h - 54.0
            box_h = min(142.0, (avail_lane_h - v_gap * (len(group) - 1)) / len(group))
            total_h = box_h * len(group) + v_gap * (len(group) - 1)
            x = x0 + (band_w - box_w) / 2
            y = area_y + 44.0 + max(0.0, (avail_lane_h - total_h) / 2)
            for n in group:
                _node_card(prims, n, x, y, box_w, box_h, color, theme=theme)
                nid = str(n.get("id") or n.get("label"))
                pos[nid] = (x + box_w / 2, y + box_h / 2); sizes[nid] = (box_w, box_h)
                y += box_h + v_gap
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


# --------------------------------------------- Bộ SmartArt ghép AutoShape chuẩn PowerPoint
# Khi không vẽ tự do được: ghép các AutoShape gốc PowerPoint (trapezoid, triangle,
# hexagon, ring, snip_rect, can, cube, cloud, chevron) theo hình học tất định chính xác.

def _coerce_named_items(raw_items: Any, bullets: Any, defaults: list[dict[str, str]], limit: int = 6) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for it in (raw_items or [])[:limit]:
        if isinstance(it, dict):
            items.append(it)
        elif str(it).strip():
            s = str(it).strip()
            p0, p1 = (s.split("—", 1) if "—" in s else (s.split(":", 1) if ":" in s else (s, "")))
            items.append({"label": p0.strip(), "detail": p1.strip()})
    if not items and bullets:
        for b in (bullets or [])[:limit]:
            s = str(b).strip()
            if not s:
                continue
            p0, p1 = (s.split("—", 1) if "—" in s else (s.split(":", 1) if ":" in s else (s, "")))
            items.append({"label": p0.strip(), "detail": p1.strip()})
    return items or defaults


def _gen_cycle(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Chu trình PDCA / Kaizen / Vòng đời: ghép vòng tròn PowerPoint `ring` + lõi `ellipse` +
    các trạm đối xứng hai cánh nối mũi tên thuận chiều kim đồng hồ."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Chu trình khép kín"))
    rad = _theme_radius(theme, 12.0)
    palette = _palette(theme)
    items = _coerce_named_items(
        spec.get("steps") or spec.get("items") or slide.get("steps"),
        slide.get("bullets"),
        [
            {"label": "Plan · Lập kế hoạch", "detail": "Xác định mục tiêu, chỉ tiêu & tiêu chuẩn đầu ra"},
            {"label": "Do · Triển khai thử", "detail": "Thực thi có kiểm soát tại khu vực thí điểm"},
            {"label": "Check · Đo kiểm", "detail": "So sánh kết quả thực đo với ngưỡng mục tiêu"},
            {"label": "Act · Chuẩn hóa", "detail": "Khóa quy trình SOP và nhân rộng toàn hệ thống"},
        ],
        limit=6,
    )
    n = len(items)
    cy = max(top_y + 266.0, 540.0)
    cx = 800.0
    ring_r = 210.0
    # Vòng tròn dẫn hướng (PowerPoint DONUT/ring) + lõi trung tâm (OVAL)
    prims.append(_p("ring", cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2,
                    fill="$accent", alpha=0.18, line="$accent", line_width=1.4, hole_ratio=0.78))
    core_r = 112.0
    prims.append(_p("ellipse", cx - core_r, cy - core_r, core_r * 2, core_r * 2,
                    fill="$accent2", line="$bg", line_width=3.0))
    on_core = _on_color(_color("$accent2", theme))
    center_lbl = str(spec.get("center_label") or "VÒNG LẶP\nCẢI TIẾN")
    prims.append(_p("text", cx - 94, cy - 42, 188, 84, text=center_lbl,
                    font_size=16.5, bold=True, color=on_core, align="center", valign="middle", line_spacing=1.14))
    # Đặt trạm đối xứng trái/phải gọn gàng, nối chấm trên vòng ring -> thẻ giải thích
    left_n = n // 2
    right_items = items[:n - left_n]
    left_items = items[n - left_n:]
    # Các nút số trên vành tròn theo chiều kim đồng hồ + mũi tên dẫn hướng
    node_angles: list[float] = []
    for i in range(n):
        ang = -math.pi / 2 + (2 * math.pi * i / n) + (math.pi / n if n % 2 == 0 else 0.0)
        node_angles.append(ang)
    for i in range(n):
        a1 = node_angles[i]
        a2 = node_angles[(i + 1) % n]
        am = a1 + ((a2 - a1) % (2 * math.pi)) * 0.5
        p1 = [cx + ring_r * 0.89 * math.cos(am - 0.14), cy + ring_r * 0.89 * math.sin(am - 0.14)]
        p2 = [cx + ring_r * 0.89 * math.cos(am + 0.14), cy + ring_r * 0.89 * math.sin(am + 0.14)]
        prims.append(_p("connector", 0, 0, 0, 0, points=[p1, p2], line="$accent", line_width=2.6, arrow_end=True))
    card_w = 430.0
    # Cánh phải (trên xuống dưới)
    r_count = max(1, len(right_items))
    r_step = min(158.0, (808.0 - (top_y + 20.0)) / r_count)
    r_h = min(132.0, r_step - 16.0)
    r_start_y = cy - (r_count * r_step - 16.0) / 2.0
    for idx_r, it in enumerate(right_items):
        color = palette[idx_r % len(palette)]
        on_c = _on_color(_color(color, theme))
        ang = node_angles[idx_r]
        nx = cx + ring_r * 0.89 * math.cos(ang)
        ny = cy + ring_r * 0.89 * math.sin(ang)
        ox_rim = cx + ring_r * 1.04 * math.cos(ang)
        oy_rim = cy + ring_r * 1.04 * math.sin(ang)
        ry = max(top_y + 12.0, min(818.0 - r_h, r_start_y + idx_r * r_step))
        rx = 1094.0
        prims.append(_p("connector", 0, 0, 0, 0, points=[[ox_rim, oy_rim], [rx - 22, ry + r_h / 2], [rx, ry + r_h / 2]],
                        line=color, line_width=1.8, dash="dash", arrow_end=False))
        prims.append(_p("ellipse", nx - 22, ny - 22, 44, 44, fill=color, line="$bg", line_width=2.5))
        prims.append(_p("text", nx - 22, ny - 14, 44, 28, text=f"{idx_r + 1:02d}",
                        font="Consolas", font_size=14, bold=True, color=on_c, align="center", valign="middle"))
        prims.append(_p("round_rect", rx, ry, card_w, r_h, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", rx, ry, 8, r_h, fill=color))
        prims.append(_p("text", rx + 22, ry + 12, card_w - 38, 36, text=str(it.get("label") or it.get("title") or ""),
                        font_size=16.0, bold=True, color="$text"))
        prims.append(_p("text", rx + 22, ry + 50, card_w - 38, max(36.0, r_h - 60.0),
                        text=str(it.get("detail") or it.get("sub") or ""), font_size=13.0, color="$muted", line_spacing=1.2))
    # Cánh trái (dưới lên trên theo chiều kim đồng hồ)
    l_count = max(1, len(left_items))
    l_step = min(158.0, (808.0 - (top_y + 20.0)) / l_count)
    l_h = min(132.0, l_step - 16.0)
    l_start_y = cy - (l_count * l_step - 16.0) / 2.0
    for j, it in enumerate(left_items):
        g_idx = len(right_items) + j
        color = palette[g_idx % len(palette)]
        on_c = _on_color(_color(color, theme))
        ang = node_angles[g_idx]
        nx = cx + ring_r * 0.89 * math.cos(ang)
        ny = cy + ring_r * 0.89 * math.sin(ang)
        ox_rim = cx + ring_r * 1.04 * math.cos(ang)
        oy_rim = cy + ring_r * 1.04 * math.sin(ang)
        slot_y = (l_count - 1 - j)
        ly = max(top_y + 12.0, min(818.0 - l_h, l_start_y + slot_y * l_step))
        lx = 76.0
        prims.append(_p("connector", 0, 0, 0, 0, points=[[ox_rim, oy_rim], [lx + card_w + 22, ly + l_h / 2], [lx + card_w, ly + l_h / 2]],
                        line=color, line_width=1.8, dash="dash", arrow_end=False))
        prims.append(_p("ellipse", nx - 22, ny - 22, 44, 44, fill=color, line="$bg", line_width=2.5))
        prims.append(_p("text", nx - 22, ny - 14, 44, 28, text=f"{g_idx + 1:02d}",
                        font="Consolas", font_size=14, bold=True, color=on_c, align="center", valign="middle"))
        prims.append(_p("round_rect", lx, ly, card_w, l_h, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", lx + card_w - 8, ly, 8, l_h, fill=color))
        prims.append(_p("text", lx + 18, ly + 12, card_w - 40, 36, text=str(it.get("label") or it.get("title") or ""),
                        font_size=16.0, bold=True, color="$text"))
        prims.append(_p("text", lx + 18, ly + 50, card_w - 40, max(36.0, l_h - 60.0),
                        text=str(it.get("detail") or it.get("sub") or ""), font_size=13.0, color="$muted", line_spacing=1.2))
    return prims


def _gen_funnel(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Phễu chuyển đổi / Sàng lọc lỗi bằng các tầng `inv_trapezoid` PowerPoint thu hẹp dần bên trái
    + đường gióng sang thẻ số liệu & giải thích căn thẳng cột bên phải."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Phễu sàng lọc & chuyển đổi"))
    rad = _theme_radius(theme, 10.0)
    palette = _palette(theme)
    items = _coerce_named_items(
        spec.get("stages") or spec.get("items") or slide.get("steps"),
        slide.get("bullets"),
        [
            {"label": "Đầu vào tổng thể", "value": "100%", "detail": "Toàn bộ sản phẩm / yêu cầu tiếp nhận ban đầu"},
            {"label": "Qua kiểm tra tự động", "value": "82%", "detail": "Loại sớm lỗi kích thước & ngoại quan rõ"},
            {"label": "Thử tải & kiểm định", "value": "68%", "detail": "Đạt thông số vận hành liên tục ở điều kiện chuẩn"},
            {"label": "Đạt chuẩn xuất xưởng", "value": "61%", "detail": "Đủ điều kiện đóng gói và bàn giao khách hàng"},
        ],
        limit=5,
    )
    n = len(items)
    y0 = max(top_y + 16.0, 272.0)
    avail_h = 816.0 - y0
    gap = 10.0
    tier_h = min(104.0, (avail_h - gap * (n - 1)) / n)
    center_x = 396.0
    max_w, min_w = 620.0, 224.0
    for i, it in enumerate(items):
        color = palette[i % len(palette)]
        on_c = _on_color(_color(color, theme))
        t_top = i / max(1, n)
        w_tier = max_w - (max_w - min_w) * t_top
        y = y0 + i * (tier_h + gap)
        x = center_x - w_tier / 2.0
        prims.append(_p("inv_trapezoid", x, y, w_tier, tier_h, fill=color, inset_ratio=0.11))
        val_txt = str(it.get("value") or f"T{i+1:02d}")
        lbl_txt = str(it.get("label") or it.get("title") or "")
        safe_w = max(120.0, w_tier * 0.72)
        prims.append(_p("text", center_x - safe_w / 2, y + 10, safe_w, 34, text=val_txt,
                        font="Consolas", font_size=22.0, bold=True, color=on_c, align="center", valign="middle"))
        prims.append(_p("text", center_x - safe_w / 2, y + 46, safe_w, max(28.0, tier_h - 52.0), text=lbl_txt[:30],
                        font_size=13.5, bold=True, color=on_c, align="center", valign="middle"))
        # Đường gióng ngang sang cột giải thích phải
        prims.append(_p("connector", 0, 0, 0, 0,
                        points=[[x + w_tier - w_tier * 0.05, y + tier_h / 2], [776, y + tier_h / 2]],
                        line=color, line_width=1.8, dash="dash", arrow_end=True))
        prims.append(_p("round_rect", 786, y, 742, tier_h, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", 786, y, 8, tier_h, fill=color))
        prims.append(_p("text", 814, y + 12, 520, 32, text=f"{i+1:02d}. {lbl_txt}",
                        font_size=16.0, bold=True, color="$text"))
        prims.append(_p("text", 1344, y + 12, 162, 32, text=val_txt,
                        font="Consolas", font_size=16.5, bold=True, color=color, align="right"))
        prims.append(_p("text", 814, y + 46, 692, max(28.0, tier_h - 54.0),
                        text=str(it.get("detail") or it.get("sub") or ""),
                        font_size=13.0, color="$muted", line_spacing=1.2))
    return prims


def _gen_pyramid(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Kim tự tháp phân tầng chuẩn PowerPoint: đỉnh `triangle` + các tầng `trapezoid` ghép khít bên trái
    + cột mô tả tương ứng bên phải."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Cấu trúc phân tầng"))
    rad = _theme_radius(theme, 10.0)
    palette = _palette(theme)
    items = _coerce_named_items(
        spec.get("levels") or spec.get("items") or slide.get("steps"),
        slide.get("bullets"),
        [
            {"label": "Mục tiêu chiến lược", "detail": "Định hướng dài hạn và chuẩn đầu ra cấp lãnh đạo"},
            {"label": "Hệ quản trị & KPI", "detail": "Cơ chế giám sát tiến độ, rủi ro và chất lượng"},
            {"label": "Quy trình vận hành", "detail": "Chuẩn hóa thao tác, công đoạn và kiểm soát cổng"},
            {"label": "Nền tảng kỹ thuật & con người", "detail": "Thiết bị, dữ liệu đo kiểm và năng lực đội ngũ"},
        ],
        limit=5,
    )
    n = len(items)
    y0 = max(top_y + 16.0, 272.0)
    avail_h = 816.0 - y0
    gap = 10.0
    tier_h = min(108.0, (avail_h - gap * (n - 1)) / n)
    center_x = 396.0
    base_w = 624.0
    for i, it in enumerate(items):
        color = palette[i % len(palette)]
        on_c = _on_color(_color(color, theme))
        y = y0 + i * (tier_h + gap)
        w_tier = base_w * (i + 1) / n
        x = center_x - w_tier / 2.0
        if i == 0:
            prims.append(_p("triangle", x, y, w_tier, tier_h, fill=color))
            prims.append(_p("text", center_x - 42, y + tier_h * 0.44, 84, 34, text="01",
                            font="Consolas", font_size=18.0, bold=True, color=on_c, align="center", valign="middle"))
        else:
            inset = min(0.24, (base_w / n) / (2.0 * w_tier))
            prims.append(_p("trapezoid", x, y, w_tier, tier_h, fill=color, inset_ratio=inset))
            raw_lbl = str(it.get("label") or it.get("title") or "").strip()
            lbl_short = raw_lbl if len(raw_lbl) <= 22 else (raw_lbl[:22].rsplit(" ", 1)[0].rstrip(" ,&-") + "…")
            safe_w = max(110.0, w_tier * 0.68)
            prims.append(_p("text", center_x - safe_w / 2, y + (tier_h - 32) / 2, safe_w, 32,
                            text=f"{i+1:02d} · {lbl_short}", font_size=14.0, bold=True, color=on_c, align="center", valign="middle"))
        edge_x = x + w_tier - (w_tier * 0.14 if i > 0 else w_tier * 0.22)
        prims.append(_p("connector", 0, 0, 0, 0,
                        points=[[edge_x, y + tier_h / 2], [776, y + tier_h / 2]],
                        line=color, line_width=1.8, dash="dash", arrow_end=True))
        prims.append(_p("round_rect", 786, y, 742, tier_h, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", 786, y, 8, tier_h, fill=color))
        prims.append(_p("text", 814, y + 12, 688, 34, text=f"Tầng {i+1:02d} — {str(it.get('label') or it.get('title') or '')}",
                        font_size=16.0, bold=True, color="$text"))
        prims.append(_p("text", 814, y + 48, 688, max(28.0, tier_h - 56.0),
                        text=str(it.get("detail") or it.get("sub") or ""),
                        font_size=13.0, color="$muted", line_spacing=1.2))
    return prims


def _gen_hub_spoke(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Sơ đồ Trục trung tâm tỏa nhánh (Hub & Spoke): lõi `hexagon` + vòng `ring` ở giữa +
    4–6 thẻ vệ tinh đối xứng hai bên có AutoShape biểu tượng theo ngữ nghĩa."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Mô hình trung tâm & vệ tinh"))
    rad = _theme_radius(theme, 12.0)
    palette = _palette(theme)
    items = _coerce_named_items(
        spec.get("spokes") or spec.get("nodes") or spec.get("items"),
        slide.get("bullets"),
        [
            {"label": "Thu thập cảm biến", "detail": "Dữ liệu đo thời gian thực từ hiện trường", "icon": "sensor"},
            {"label": "Cơ sở dữ liệu lịch sử", "detail": "Lưu trữ chuỗi thời gian & truy xuất nhanh", "icon": "database"},
            {"label": "Phân tích & cảnh báo", "detail": "Phát hiện sớm sai lệch vượt ngưỡng dung sai", "icon": "brain"},
            {"label": "Bảng điều hành KPI", "detail": "Trực quan hóa chỉ số sản xuất theo ca", "icon": "chart"},
            {"label": "Tích hợp ERP / MES", "detail": "Đồng bộ lệnh sản xuất & tồn kho vật tư", "icon": "cloud"},
            {"label": "Bảo mật & phân quyền", "detail": "Kiểm soát truy cập và nhật ký thay đổi", "icon": "shield"},
        ],
        limit=6,
    )
    n = len(items)
    cx, cy = 800.0, max(top_y + 266.0, 540.0)
    # Vòng halo + lõi Hexagon trung tâm chuẩn PowerPoint
    prims.append(_p("ring", cx - 156, cy - 156, 312, 312, fill="$accent", alpha=0.14, hole_ratio=0.84))
    prims.append(_p("hexagon", cx - 134, cy - 116, 268, 232, fill="$accent", line="$bg", line_width=3.0))
    on_hub = _on_color(_color("$accent", theme))
    hub_title = str(spec.get("hub_label") or spec.get("center_label") or "NỀN TẢNG\nTRUNG TÂM")
    hub_sub = str(spec.get("hub_sub") or "")
    prims.append(_p("text", cx - 102, cy - (48 if hub_sub else 36), 204, 76, text=hub_title,
                    font_size=18.0, bold=True, color=on_hub, align="center", valign="middle", line_spacing=1.12))
    if hub_sub:
        prims.append(_p("text", cx - 96, cy + 32, 192, 32, text=hub_sub, font="Consolas", font_size=11.5, color=on_hub, align="center"))
    half = (n + 1) // 2
    left_items = items[:half]
    right_items = items[half:]
    card_w = 486.0
    for side, group in (("left", left_items), ("right", right_items)):
        cnt = max(1, len(group))
        step_y = min(168.0, (812.0 - (top_y + 18.0)) / cnt)
        ch = min(142.0, step_y - 18.0)
        start_y = cy - (cnt * step_y - 18.0) / 2.0
        for idx_s, it in enumerate(group):
            g_i = idx_s if side == "left" else half + idx_s
            color = palette[g_i % len(palette)]
            y = max(top_y + 12.0, min(818.0 - ch, start_y + idx_s * step_y))
            x = 72.0 if side == "left" else 1042.0
            mid_y = y + ch / 2.0
            if side == "left":
                pts = [[cx - 134, cy], [612, cy], [612, mid_y], [x + card_w, mid_y]]
            else:
                pts = [[cx + 134, cy], [988, cy], [988, mid_y], [x, mid_y]]
            prims.append(_p("connector", 0, 0, 0, 0, points=pts, line=color, line_width=2.2, arrow_end=True))
            prims.append(_p("snip_rect" if _lang(theme) in ("blueprint", "swiss") else "round_rect",
                            x, y, card_w, ch, fill="$surface", line="$border", line_width=1.2, radius=rad))
            prims.append(_p("rect", x if side == "right" else x + card_w - 8, y, 8, ch, fill=color))
            _draw_node_emblem(prims, x + 20, y + (ch - 52) / 2, 52, it, color)
            prims.append(_p("text", x + 88, y + 14, card_w - 112, 34,
                            text=str(it.get("label") or it.get("title") or ""),
                            font_size=16.0, bold=True, color="$text"))
            prims.append(_p("text", x + 88, y + 50, card_w - 112, max(36.0, ch - 60.0),
                            text=str(it.get("detail") or it.get("sub") or ""),
                            font_size=13.0, color="$muted", line_spacing=1.2))
    return prims


def _gen_matrix_2x2(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Ma trận 2×2 chuẩn tư vấn (Tác động–Nỗ lực / Rủi ro–Tần suất): 2 trục mũi tên PowerPoint +
    4 góc phần tư phối màu tinh tế theo theme sáng/tối."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Ma trận ưu tiên 2×2"))
    rad = _theme_radius(theme, 10.0)
    rag_fg, rag_bg, _ = _rag_palette(theme)
    raw_q = spec.get("quadrants") if isinstance(spec.get("quadrants"), list) else []
    default_q = [
        {"title": "ƯU TIÊN NGAY (Thắng nhanh)", "tag": "Q1 · Tác động cao / Nỗ lực thấp", "tone": "green",
         "items": ["Tối ưu thông số vận hành sẵn có", "Khóa chuẩn thao tác ca 2"]},
        {"title": "DỰ ÁN CHIẾN LƯỢC", "tag": "Q2 · Tác động cao / Nỗ lực cao", "tone": "accent",
         "items": ["Tự động hóa kiểm tra ngoại quan", "Nâng cấp liên động an toàn 2 kênh"]},
        {"title": "BỔ TRỢ KHI DƯ NGUỒN LỰC", "tag": "Q3 · Tác động thấp / Nỗ lực thấp", "tone": "amber",
         "items": ["Chuẩn hóa nhãn cảnh báo trực quan", "Bổ sung checklist kiểm tra đầu ca"]},
        {"title": "HOÃN / LOẠI BỎ", "tag": "Q4 · Tác động thấp / Nỗ lực cao", "tone": "red",
         "items": ["Thay mới toàn bộ khung cơ khí chưa cấp bách", "Tùy biến giao diện không tăng năng suất"]},
    ]
    quads = [q for q in raw_q if isinstance(q, dict)][:4]
    if len(quads) < 4:
        b_list = [str(b).strip() for b in (slide.get("bullets") or []) if str(b).strip()]
        if b_list and not quads:
            for qi in range(4):
                dq = dict(default_q[qi])
                dq["items"] = [b_list[k] for k in range(qi, len(b_list), 4)][:3] or dq["items"]
                quads.append(dq)
        else:
            quads.extend(default_q[len(quads):])
    ax_left, ax_top = 96.0, max(top_y + 34.0, 294.0)
    ax_right, ax_bot = 1516.0, 778.0
    mid_x = (ax_left + ax_right) / 2.0
    mid_y = (ax_top + ax_bot) / 2.0
    # Hai trục tọa độ chuẩn PowerPoint có mũi tên đầu trục
    prims.append(_p("connector", 0, 0, 0, 0, points=[[ax_left, ax_bot], [ax_left, ax_top - 10]],
                    line="$text", line_width=2.6, arrow_end=True))
    prims.append(_p("connector", 0, 0, 0, 0, points=[[ax_left, ax_bot], [ax_right + 10, ax_bot]],
                    line="$text", line_width=2.6, arrow_end=True))
    y_lbl = str(spec.get("y_axis") or "TÁC ĐỘNG / GIÁ TRỊ").lstrip("↑ ").strip()
    x_lbl = str(spec.get("x_axis") or "NỖ LỰC / ĐỘ PHỨC TẠP TRIỂN KHAI →")
    prims.append(_p("text", ax_left + 12, ax_top - 30, 420, 26, text=f"↑ {y_lbl}",
                    font="Consolas", font_size=11.5, bold=True, color="$accent", align="left"))
    prims.append(_p("text", ax_left, ax_bot + 14, ax_right - ax_left, 28, text=x_lbl,
                    font="Consolas", font_size=12.0, bold=True, color="$muted", align="center"))
    # 4 ô góc phần tư (trên-trái, trên-phải, dưới-trái, dưới-phải)
    gap = 18.0
    qw = (ax_right - ax_left - gap * 2) / 2.0
    qh = (ax_bot - ax_top - gap * 2) / 2.0
    coords = [
        (ax_left + gap, ax_top + gap / 2),
        (mid_x + gap / 2, ax_top + gap / 2),
        (ax_left + gap, mid_y + gap / 2),
        (mid_x + gap / 2, mid_y + gap / 2),
    ]
    tone_colors = {
        "green": (rag_fg["green"], rag_bg["green"]),
        "amber": (rag_fg["amber"], rag_bg["amber"]),
        "red": (rag_fg["red"], rag_bg["red"]),
        "accent": (_color("$accent", theme), _color("$surface_alt", theme)),
    }
    default_tones = ("green", "accent", "amber", "red")
    for qi, (qx, qy) in enumerate(coords):
        q = quads[qi]
        fg, bg = tone_colors.get(str(q.get("tone") or default_tones[qi]).lower(), tone_colors["accent"])
        prims.append(_p("round_rect", qx, qy, qw, qh, fill="$surface", line="$border", line_width=1.2, radius=rad))
        prims.append(_p("rect", qx, qy, qw, 8, fill=fg))
        prims.append(_p("round_rect", qx + 18, qy + 22, min(qw - 36, 350), 28, fill=bg, radius=min(rad, 8.0)))
        prims.append(_p("text", qx + 26, qy + 24, min(qw - 52, 334), 24,
                        text=str(q.get("tag") or f"GÓC PHẦN TƯ {qi+1}"),
                        font="Consolas", font_size=10.5, bold=True, color=fg, valign="middle"))
        prims.append(_p("text", qx + 20, qy + 56, qw - 40, 34,
                        text=str(q.get("title") or f"Nhóm {qi+1}"),
                        font_size=16.5, bold=True, color="$text"))
        q_items = [str(x).strip() for x in (q.get("items") or []) if str(x).strip()][:3]
        body_txt = "\n".join(f"▪ {it}" for it in q_items)
        prims.append(_p("text", qx + 20, qy + 94, qw - 40, max(54.0, qh - 106.0),
                        text=body_txt, font_size=13.5, color="$muted", line_spacing=1.26))
    return prims


def _gen_pillars(slide: dict, theme: dict, spec: dict) -> list[dict]:
    """Kiến trúc Trụ cột chiến lược / kỹ thuật: Mái `trapezoid` mục tiêu + 3–5 cột trụ dọc +
    Nền tảng chung chạy suốt đáy (100% AutoShape chuẩn PowerPoint)."""
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, str(spec.get("kicker") or "Kiến trúc trụ cột"))
    rad = _theme_radius(theme, 8.0)
    palette = _palette(theme)
    items = _coerce_named_items(
        spec.get("pillars") or spec.get("items") or slide.get("steps"),
        slide.get("bullets"),
        [
            {"label": "Chuẩn hóa vận hành", "detail": "SOP trực quan, kiểm soát cổng & đào tạo ca", "icon": "check"},
            {"label": "Đo kiểm & dữ liệu", "detail": "Cảm biến tự động, nhật ký SCADA & cảnh báo", "icon": "sensor"},
            {"label": "Tối ưu thiết bị", "detail": "Bảo trì dự đoán, giảm dừng máy ngoài kế hoạch", "icon": "gear"},
            {"label": "An toàn & tuân thủ", "detail": "Liên động 2 kênh và kiểm toán định kỳ", "icon": "shield"},
        ],
        limit=5,
    )
    n = len(items)
    roof_y = max(top_y + 12.0, 266.0)
    roof_h = 84.0
    # Mái vòm chiến lược (PowerPoint TRAPEZOID)
    prims.append(_p("trapezoid", 72, roof_y, 1456, roof_h, fill="$accent2", inset_ratio=0.06))
    on_roof = _on_color(_color("$accent2", theme))
    roof_txt = str(spec.get("roof_label") or spec.get("goal") or "MỤC TIÊU TỔNG THỂ & CHUẨN ĐẦU RA")
    prims.append(_p("text", 180, roof_y + 18, 1240, 48, text=roof_txt,
                    font_size=19.0, bold=True, color=on_roof, align="center", valign="middle"))
    # Các trụ cột dọc ở giữa
    found_h = 68.0
    found_y = 822.0 - found_h
    col_top = roof_y + roof_h + 16.0
    col_h = found_y - col_top - 16.0
    gap = 22.0
    col_w = (1456.0 - gap * (n - 1)) / n
    for i, it in enumerate(items):
        x = 72.0 + i * (col_w + gap)
        color = palette[i % len(palette)]
        on_c = _on_color(_color(color, theme))
        # Đầu cột (snip_rect) + thân cột (rect)
        prims.append(_p("snip_rect", x, col_top, col_w, 64, fill=color))
        prims.append(_p("text", x + 16, col_top + 8, col_w - 32, 48,
                        text=f"0{i+1} · {str(it.get('label') or it.get('title') or '')}",
                        font_size=15.0, bold=True, color=on_c, align="center", valign="middle"))
        prims.append(_p("round_rect", x, col_top + 68, col_w, col_h - 68, fill="$surface", line="$border", line_width=1.2, radius=rad))
        _draw_node_emblem(prims, x + col_w / 2 - 26, col_top + 86, 52, it, color)
        pts_list = it.get("points") if isinstance(it.get("points"), list) else None
        body = "\n".join(f"▪ {p_it}" for p_it in pts_list[:4]) if pts_list else str(it.get("detail") or it.get("sub") or "")
        prims.append(_p("text", x + 20, col_top + 152, col_w - 40, max(72.0, col_h - 172.0),
                        text=body, font_size=13.5, color="$text", line_spacing=1.28))
    # Thanh nền tảng (Foundation bar) chạy suốt đáy
    prims.append(_p("snip_rect", 72, found_y, 1456, found_h, fill="$surface_alt", line="$accent", line_width=1.6))
    prims.append(_p("rect", 72, found_y, 12, found_h, fill="$accent"))
    found_txt = str(spec.get("foundation_label") or "NỀN TẢNG CHUNG: CON NGƯỜI · DỮ LIỆU ĐO KIỂM · KỶ LUẬT VẬN HÀNH")
    prims.append(_p("text", 104, found_y + 14, 1400, 40, text=found_txt,
                    font="Consolas", font_size=13.5, bold=True, color="$text", align="center", valign="middle"))
    return prims


_GENERATORS = {
    "cover_art": _gen_cover, "system_diagram": _gen_system,
    "process_flow": _gen_process, "chevron_process": _gen_process,
    "donut_infographic": _gen_donut, "bar_infographic": _gen_bars,
    "cross_section": _gen_cross_section, "timeline_graphic": _gen_timeline,
    "cycle_diagram": _gen_cycle, "funnel_diagram": _gen_funnel,
    "pyramid_diagram": _gen_pyramid, "hub_spoke": _gen_hub_spoke,
    "matrix_2x2": _gen_matrix_2x2, "pillars_diagram": _gen_pillars,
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
    4:3/A4/custom): nội dung co giãn đều, căn giữa; riêng nền và dải bleed
    phủ chạm mép canvas. Cỡ chữ/nét/bo góc/bảng co cùng hệ số.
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
        orig_x, orig_y, orig_w, orig_h = p["x"], p["y"], p["w"], p["h"]
        p["x"] = ox + orig_x * k; p["w"] = orig_w * k
        p["y"] = oy + orig_y * k; p["h"] = orig_h * k
        # Dải trang trí bleed (top bar / side spine / panel nền bìa): kéo chạm mép thật không để viền hở
        if p.get("bleed") and not p.get("text") and p["type"] == "rect":
            if orig_x <= 0 and orig_x + orig_w >= CANVAS_W - 4:
                p["x"], p["w"] = 0.0, canvas_w
            elif orig_x <= 0:
                p["w"] = p["x"] + p["w"]; p["x"] = 0.0
            elif orig_x + orig_w >= CANVAS_W - 4:
                p["w"] = canvas_w - p["x"]
            if orig_y <= 0 and orig_y + orig_h >= CANVAS_H - 4:
                p["y"], p["h"] = 0.0, canvas_h
            elif orig_y <= 0:
                p["h"] = p["y"] + p["h"]; p["y"] = 0.0
            elif orig_y + orig_h >= CANVAS_H - 4:
                p["h"] = canvas_h - p["y"]
        if p.get("points"):
            p["points"] = [[ox + q[0] * k, oy + q[1] * k] for q in p["points"]]
        if p.get("radius"):
            p["radius"] *= k
        if p.get("line_width"):
            p["line_width"] *= k
        if p.get("font_size"):
            p["font_size"] = round(float(p["font_size"]) * k, 3)
        if p.get("col_widths"):
            p["col_widths"] = [round(cw * k, 2) for cw in p["col_widths"]]
        if p.get("row_heights"):
            p["row_heights"] = [round(rh * k, 2) for rh in p["row_heights"]]
        chart = p.get("chart") if isinstance(p.get("chart"), dict) else None
        if chart and chart.get("font_size"):
            chart["font_size"] = round(float(chart["font_size"]) * k, 3)
    return {"scale": k, "offset_x": ox, "offset_y": oy,
            "design_w": CANVAS_W, "design_h": CANVAS_H}



# ------------------------------------------- Thẩm mỹ tất định (bù model yếu)
_TYPE_SCALE = (10.5, 11.5, 12.5, 13.5, 15.5, 17.0, 19.0, 22.0, 27.0, 34.0, 44.0, 54.0)


_SEMANTIC_SAFE_COLORS = frozenset({
    "#147236", "#8C5200", "#B91C1C", "#E5F6EC", "#FEF3D6", "#FDE7E7",
    "#9AD6B1", "#E8C37A", "#F2B2B2", "#34D399", "#FBBF24", "#F87171",
    "#0F2F25", "#33250B", "#3B161C", "#1F6B50", "#856015", "#882934",
    "#0F172A", "#1E293B", "#334155", "#131C2B", "#131C2E", "#1C293D", "#14181F",
    "#E2E8F0", "#94A3B8", "#475569", "#BEE8CE", "#144734", "#E5F5EC",
    "#0F5A32", "#FDF0EE", "#8F1D1D", "#38BDF8", "#FFFFFF", "#111111",
    "#0B4F9C", "#EAF2FB", "#142B47", "#93C5FD",
    "#22C55E", "#EF4444", "#F59E0B", "#16A34A", "#DC2626", "#D97706",
})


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
    # Chồng chữ
    overlaps = 0
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if _overlap(a, b) > 0.18 * min(a["w"] * a["h"], b["w"] * b["h"]):
                overlaps += 1
    if overlaps:
        score -= min(30.0, overlaps * 10); reasons.append(f"{overlaps} cặp chữ chồng nhau")
    # Tràn chữ (đo font thật sau khi qc_scene đã chạy)
    overflow = 0
    for p in texts:
        lines = p.get("_lines") or wrap_text_lines(p["text"], p["font"], p["bold"], p["font_size"], p["w"] - 10 * fit_scale)
        eff_ls = max(float(p["line_spacing"]), 1.12) * 1.14
        if len(lines) * p["font_size"] * PT_TO_PX * eff_ls + 8 * fit_scale > p["h"] + 16 * fit_scale:
            overflow += 1
    if overflow:
        score -= min(24.0, overflow * 8); reasons.append(f"{overflow} khối tràn chữ")
    # Phân cấp: phải có chữ lớn làm điểm nhấn
    sizes = [p["font_size"] for p in texts]
    if max(sizes) < 20 * fit_scale:
        score -= 12; reasons.append("không có điểm nhấn chữ lớn")
    # Mật độ + số màu ngoài hệ theme (cho phép màu RAG / code / ngữ nghĩa)
    if len(prims) > 165:
        score -= 10; reasons.append("quá nhiều khối, rối mắt")
    colors = {str(p.get("fill") or "").upper() for p in shapes if p.get("fill")}
    if theme:
        theme_colors = {str(theme.get(k) or "").upper() for k in
                        ("bg_color", "surface_color", "surface_alt_color", "accent_color",
                         "accent_secondary", "border_color", "text_color", "muted_color")}
        theme_colors |= {str(c).upper() for c in (theme.get("chart_palette") or [])}
        theme_colors |= _SEMANTIC_SAFE_COLORS
        foreign = {c for c in colors if c and c not in theme_colors}
        if len(foreign) > 2:
            score -= min(16.0, (len(foreign) - 2) * 5)
            reasons.append(f"{len(foreign)} màu ngoài hệ theme")
    non_semantic = colors - _SEMANTIC_SAFE_COLORS
    if len(non_semantic) > 8:
        score -= min(10.0, (len(non_semantic) - 8) * 2); reasons.append(f"{len(non_semantic)} màu nền, quá nhiều")
    # Lề an toàn cho chữ
    edge = sum(1 for p in texts if fit_scale >= 0.999 and (p["x"] < 20 or p["x"] + p["w"] > CANVAS_W - 20))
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
                if "x" in ov or "y" in ov:
                    p["_user_positioned"] = True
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
    is_portrait_native = (canvas_h > canvas_w * 1.05 and not raw_graphics and spec is None and layout != "graphic")
    if is_portrait_native:
        from app.scene_layouts import compile_portrait_scene
        p_raw = compile_portrait_scene(slide, theme, canvas_w, canvas_h, number=number, total=total)
        if p_raw is not None:
            prims, issues = validate_graphics(p_raw, theme)
            prims.sort(key=lambda q: q.get("z", 0))
            if abs(factor - 1.0) > 1e-9:
                for p in prims:
                    if p.get("font_size"):
                        p["font_size"] = round(max(6.0, min(120.0, float(p["font_size"]) * factor)), 2)
                    if p.get("type") == "chart" and isinstance(p.get("chart"), dict):
                        p["chart"]["font_size"] = round(11.0 * factor, 2)
            fit = {"scale": 1.0, "offset_x": 0.0, "offset_y": 0.0,
                   "design_w": canvas_w, "design_h": canvas_h, "mode": "portrait"}
        else:
            fit = _scale_prims(prims, canvas_w, canvas_h)
    else:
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
    if not aesthetic:
        scene["aesthetic"] = score_scene_aesthetics(scene["primitives"], theme, fit["scale"])
    return scene


# ------------------------------------------------------- Renderer PPTX native
def _rgb(hex_color: str):
    from pptx.dml.color import RGBColor
    s = hex_color.lstrip("#")
    return RGBColor(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _clear_shadow_xml(shape: Any) -> None:
    """Gỡ hoàn toàn bóng đổ mặc định Office (effectRef idx=2) để shape phẳng sắc nét khớp 100% Live View."""
    try:
        from pptx.oxml.ns import qn
        shape.shadow.inherit = False
        el = shape._element
        style = el.find(qn("p:style"))
        if style is not None:
            eff_ref = style.find(qn("a:effectRef"))
            if eff_ref is not None:
                eff_ref.set("idx", "0")
        sp_pr = el.find(qn("p:spPr"))
        if sp_pr is not None:
            for tag in ("a:effectLst", "a:effectDag"):
                for old in sp_pr.findall(qn(tag)):
                    sp_pr.remove(old)
            sp_pr.append(sp_pr.makeelement(qn("a:effectLst"), {}))
    except Exception:
        pass


def _set_cell_borders_hairline(cell: Any, border_hex: str, *, bottom_only: bool = True) -> None:
    """Kẻ ngang mảnh kiểu Tufte/CVPR (bỏ kẻ dọc nặng kiểu Excel) và khóa padding ô bảng."""
    try:
        from pptx.oxml.ns import qn
        tc_pr = cell._tc.get_or_add_tcPr()
        clr = border_hex.lstrip("#").upper()
        for side in ("lnL", "lnR", "lnT", "lnB"):
            for old in tc_pr.findall(qn(f"a:{side}")):
                tc_pr.remove(old)
            ln = tc_pr.makeelement(qn(f"a:{side}"), {"w": "6350" if (side == "lnB" or not bottom_only) else "0", "cap": "flat", "cmpd": "sng", "algn": "ctr"})
            if side == "lnB" or not bottom_only:
                sf = ln.makeelement(qn("a:solidFill"), {})
                sf.append(sf.makeelement(qn("a:srgbClr"), {"val": clr}))
                ln.append(sf)
            else:
                ln.append(ln.makeelement(qn("a:noFill"), {}))
            tc_pr.append(ln)
    except Exception:
        pass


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


def _set_line_alpha(line: Any, alpha: float) -> None:
    if alpha >= 0.999:
        return
    try:
        from pptx.oxml.ns import qn
        ln = line._get_or_add_ln()
        sf = ln.find(qn("a:solidFill"))
        if sf is None:
            return
        clr = sf.find(qn("a:srgbClr"))
        if clr is None:
            return
        for old_a in clr.findall(qn("a:alpha")):
            clr.remove(old_a)
        clr.append(clr.makeelement(qn("a:alpha"), {"val": str(int(max(0.02, min(1.0, alpha)) * 100000))}))
    except Exception:
        pass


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
        _set_line_alpha(shape.line, p["alpha"])
        if p["dash"] != "solid":
            _set_dash(shape.line, p["dash"])
    else:
        shape.line.fill.background()
    _clear_shadow_xml(shape)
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
        "pentagon": MSO_SHAPE.REGULAR_PENTAGON, "home_plate": MSO_SHAPE.PENTAGON,
        "chevron": MSO_SHAPE.CHEVRON, "arrow": MSO_SHAPE.RIGHT_ARROW,
        "donut": MSO_SHAPE.BLOCK_ARC, "pie": MSO_SHAPE.PIE,
        "ring": MSO_SHAPE.DONUT, "can": MSO_SHAPE.CAN,
        "cube": MSO_SHAPE.CUBE, "cloud": MSO_SHAPE.CLOUD,
        "trapezoid": MSO_SHAPE.TRAPEZOID, "inv_trapezoid": MSO_SHAPE.TRAPEZOID,
        "parallelogram": MSO_SHAPE.PARALLELOGRAM, "folded_corner": MSO_SHAPE.FOLDED_CORNER,
        "snip_rect": MSO_SHAPE.SNIP_2_DIAG_RECTANGLE, "octagon": MSO_SHAPE.OCTAGON,
        "callout": MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT,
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
            elif ptype in ("home_plate", "chevron"):
                try:
                    tip = min(p["w"] * 0.22, p["h"] * 0.30)
                    shape.adjustments[0] = max(0.08, min(0.55, tip / max(1.0, min(p["w"], p["h"]))))
                except Exception:
                    pass
            elif ptype == "ring":
                try:
                    shape.adjustments[0] = max(0.04, min(0.45, (1.0 - float(p.get("hole_ratio", 0.78))) / 2.0))
                except Exception:
                    pass
            elif ptype in ("trapezoid", "inv_trapezoid"):
                try:
                    inset = p["w"] * float(p.get("inset_ratio", 0.14))
                    shape.adjustments[0] = max(0.04, min(0.45, inset / max(1.0, min(p["w"], p["h"]))))
                except Exception:
                    pass
            elif ptype == "snip_rect":
                try:
                    shape.adjustments[0] = 0.0
                    shape.adjustments[1] = 0.14
                except Exception:
                    pass
            elif ptype in ("pie", "donut"):
                # adjustment: adj1/adj2 góc (60000 = 1 độ), adj3 độ dày vòng.
                try:
                    shape.adjustments[0] = (p["start_angle"] % 360) * 60000
                    shape.adjustments[1] = ((p["start_angle"] + p["sweep_angle"]) % 360) * 60000
                    if ptype == "donut":
                        shape.adjustments[2] = (1.0 - p.get("hole_ratio", 0.58)) / 2.0
                except Exception:
                    pass
            _style_shape(shape, p)
            if ptype == "inv_trapezoid":
                shape.rotation = (float(p.get("rotation") or 0.0) + 180.0) % 360.0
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
                    _set_line_alpha(conn.line, p["alpha"])
                    if p["dash"] != "solid":
                        _set_dash(conn.line, p["dash"])
                    _clear_shadow_xml(conn)
                    shape = conn
                if shape is not None and (p.get("arrow_start") or p.get("arrow_end")):
                    _add_arrowhead(shape, start=bool(p.get("arrow_start")), end=bool(p.get("arrow_end")))
        elif ptype == "image":
            img_path = str(p.get("path") or "").strip()
            if img_path and Path(img_path).is_file():
                try:
                    from PIL import Image as _PILImage
                    with _PILImage.open(img_path) as _im:
                        iw_px, ih_px = _im.size
                    box_w_in, box_h_in = p["w"] * sx, p["h"] * sy
                    if iw_px > 0 and ih_px > 0:
                        k_img = min(box_w_in / iw_px, box_h_in / ih_px)
                        draw_w, draw_h = iw_px * k_img, ih_px * k_img
                        dx_in = p["x"] * sx + (box_w_in - draw_w) / 2.0
                        dy_in = p["y"] * sy + (box_h_in - draw_h) / 2.0
                        shape = slide.shapes.add_picture(img_path, Inches(dx_in), Inches(dy_in),
                                                         width=Inches(draw_w), height=Inches(draw_h))
                except Exception:
                    shape = None
        elif ptype == "chart":
            from pptx.chart.data import CategoryChartData
            from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
            from pptx.oxml.ns import qn as _qn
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
                ctype_str = str(chart.get("type") or "column").lower()
                ctype = {
                    "line": XL_CHART_TYPE.LINE_MARKERS,
                    "pie": XL_CHART_TYPE.PIE,
                    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
                }.get(ctype_str, XL_CHART_TYPE.COLUMN_CLUSTERED)
                gf = slide.shapes.add_chart(ctype, Inches(p["x"] * sx), Inches(p["y"] * sy),
                                            Inches(p["w"] * sx), Inches(p["h"] * sy), data)
                ch = gf.chart
                ch.has_title = False
                show_leg = len(series) > 1 or ctype_str == "pie"
                ch.has_legend = show_leg
                if ch.has_legend:
                    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
                    ch.legend.include_in_layout = False
                    ch.legend.font.name = chart.get("font") or DEFAULT_FONT
                    ch.legend.font.size = Pt(float(chart.get("font_size") or 11))
                    ch.legend.font.color.rgb = _rgb(chart.get("text_color") or "#111111")
                # Bỏ viền khung ngoài chartSpace để phẳng sạch
                try:
                    cs_el = ch._chartSpace
                    cs_sppr = cs_el.find(_qn("c:spPr"))
                    if cs_sppr is None:
                        cs_sppr = cs_el.makeelement(_qn("c:spPr"), {})
                        cs_el.append(cs_sppr)
                    for old_ln in cs_sppr.findall(_qn("a:ln")):
                        cs_sppr.remove(old_ln)
                    ln_none = cs_sppr.makeelement(_qn("a:ln"), {})
                    ln_none.append(ln_none.makeelement(_qn("a:noFill"), {}))
                    cs_sppr.append(ln_none)
                except Exception:
                    pass
                try:
                    ch.plots[0].has_data_labels = True
                except Exception:
                    pass
                palette = chart.get("palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
                hl_set = set(chart.get("highlight_indices") or [])
                muted_bar_hex = str(chart.get("muted_bar_color") or "#94A3B8")
                use_focal_hl = (len(series) == 1 and ctype_str in ("column", "bar") and bool(hl_set))
                for si, sr in enumerate(ch.series):
                    base_hex = palette[si % len(palette)]
                    try:
                        sr.format.fill.solid()
                        sr.format.fill.fore_color.rgb = _rgb(base_hex)
                        if ctype_str == "line":
                            sr.format.line.color.rgb = _rgb(base_hex)
                            sr.format.line.width = Pt(2.4)
                        else:
                            sr.format.line.fill.background()
                    except Exception:
                        pass
                    if use_focal_hl:
                        for ci_pt in range(len(cats)):
                            pt_hex = base_hex if ci_pt in hl_set else muted_bar_hex
                            try:
                                pt = sr.points[ci_pt]
                                pt.format.fill.solid()
                                pt.format.fill.fore_color.rgb = _rgb(pt_hex)
                                pt.format.line.fill.background()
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
                        dl.font.color.rgb = _rgb(chart.get("text_color") or base_hex) if use_focal_hl else _rgb(base_hex)
                    except Exception:
                        pass
                # Khóa plotArea bằng manualLayout để trục khớp 1-1 với Live View & vẽ đường target_value đồng nhất!
                bottom_pad = (86.0 if show_leg else 52.0) * fit_scale
                plot_x, plot_y, plot_w, plot_h = None, None, None, None
                if ctype_str == "bar":
                    max_cat_len = max((len(c) for c in cats), default=6)
                    lbl_w = min(p["w"] * 0.30, max(120.0 * fit_scale, max_cat_len * 11.0 * fit_scale))
                    plot_x = p["x"] + lbl_w + 14.0 * fit_scale
                    plot_y = p["y"] + 20.0 * fit_scale
                    plot_w = max(40.0, p["w"] - lbl_w - 78.0 * fit_scale)
                    plot_h = max(40.0, p["h"] - bottom_pad - 20.0 * fit_scale)
                elif ctype_str in ("column", "line"):
                    plot_x = p["x"] + 68.0 * fit_scale
                    plot_y = p["y"] + 34.0 * fit_scale
                    plot_w = max(40.0, p["w"] - 98.0 * fit_scale)
                    plot_h = max(40.0, p["h"] - bottom_pad - 34.0 * fit_scale)
                try:
                    if plot_x is not None and p["w"] > 10 and p["h"] > 10:
                        pa = ch._chartSpace.chart.plotArea
                        for old_ly in pa.findall(_qn("c:layout")):
                            pa.remove(old_ly)
                        ly = pa.makeelement(_qn("c:layout"), {})
                        ml = ly.makeelement(_qn("c:manualLayout"), {})
                        ml.append(ml.makeelement(_qn("c:layoutTarget"), {"val": "inner"}))
                        ml.append(ml.makeelement(_qn("c:xMode"), {"val": "edge"}))
                        ml.append(ml.makeelement(_qn("c:yMode"), {"val": "edge"}))
                        ml.append(ml.makeelement(_qn("c:x"), {"val": f"{(plot_x - p['x']) / p['w']:.4f}"}))
                        ml.append(ml.makeelement(_qn("c:y"), {"val": f"{(plot_y - p['y']) / p['h']:.4f}"}))
                        ml.append(ml.makeelement(_qn("c:w"), {"val": f"{plot_w / p['w']:.4f}"}))
                        ml.append(ml.makeelement(_qn("c:h"), {"val": f"{plot_h / p['h']:.4f}"}))
                        ly.append(ml)
                        pa.insert(0, ly)
                except Exception:
                    pass
                try:
                    if ctype_str != "pie":
                        ch.value_axis.minimum_scale = 0.0
                        if chart.get("axis_max"):
                            ch.value_axis.maximum_scale = float(chart["axis_max"])
                        if chart.get("axis_step"):
                            ch.value_axis.major_unit = float(chart["axis_step"])
                        ch.value_axis.has_major_gridlines = True
                        try:
                            gl = ch.value_axis.major_gridlines.format.line
                            gl.color.rgb = _rgb(chart.get("grid_color") or "#CBD5E1")
                            gl.width = Pt(0.6)
                        except Exception:
                            pass
                        for axis in (ch.category_axis, ch.value_axis):
                            axis.tick_labels.font.name = chart.get("font") or DEFAULT_FONT
                            axis.tick_labels.font.size = Pt(float(chart.get("font_size") or 11))
                            axis.tick_labels.font.color.rgb = _rgb(chart.get("muted_color") or "#555555")
                except Exception:
                    pass
                # Vẽ đường ngưỡng mục tiêu (target_value) bằng native dashed connector khớp 1-1 Live View!
                tv = chart.get("target_value")
                vmax = float(chart.get("axis_max") or 0.0)
                if isinstance(tv, (int, float)) and vmax > 0 and 0 <= tv <= vmax and plot_x is not None:
                    acc_hex = str(chart.get("accent_color") or "#B5381A")
                    if ctype_str == "bar":
                        tx_t = plot_x + plot_w * float(tv) / vmax
                        t_conn = slide.shapes.add_connector(
                            MSO_CONNECTOR.STRAIGHT,
                            Inches(tx_t * sx), Inches(plot_y * sy),
                            Inches(tx_t * sx), Inches((plot_y + plot_h) * sy),
                        )
                    else:
                        ty_t = plot_y + plot_h - plot_h * float(tv) / vmax
                        t_conn = slide.shapes.add_connector(
                            MSO_CONNECTOR.STRAIGHT,
                            Inches(plot_x * sx), Inches(ty_t * sy),
                            Inches((plot_x + plot_w) * sx), Inches(ty_t * sy),
                        )
                    t_conn.line.color.rgb = _rgb(acc_hex)
                    t_conn.line.width = Pt(1.6)
                    _set_dash(t_conn.line, "dash")
                    _clear_shadow_xml(t_conn)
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
                col_widths = p.get("col_widths") or []
                col_aligns = p.get("col_aligns") or []
                row_heights = p.get("row_heights") or []
                for ci in range(len(headers)):
                    if ci < len(col_widths) and col_widths[ci] > 0:
                        tbl.columns[ci].width = Inches(col_widths[ci] * sx)
                for ri_h, rh_px in enumerate(row_heights):
                    if ri_h < len(tbl.rows) and rh_px > 0:
                        tbl.rows[ri_h].height = Inches(rh_px * sy)
                highlight = set(p.get("highlight_rows") or [])
                h_fill = p.get("header_fill") or "#1E4D5C"
                h_txt = p.get("header_text_color") or _on_color(h_fill)
                hl_fill = p.get("highlight_fill") or "#FDF0EE"
                hl_txt = p.get("highlight_text_color") or "#8F1D1D"
                bdr_hex = p.get("border_color") or "#CBD5E1"
                align_map = {"left": _ALIGN.LEFT, "center": _ALIGN.CENTER, "right": _ALIGN.RIGHT}
                for ci, head in enumerate(headers):
                    cell = tbl.cell(0, ci)
                    cell.text = head
                    cell.margin_left = cell.margin_right = Inches(0.08 * fit_scale)
                    cell.margin_top = cell.margin_bottom = Inches(0.04 * fit_scale)
                    cell.fill.solid(); cell.fill.fore_color.rgb = _rgb(h_fill)
                    _set_cell_borders_hairline(cell, h_fill, bottom_only=True)
                    cell.vertical_anchor = _ANCHOR.MIDDLE
                    al = align_map.get(col_aligns[ci] if ci < len(col_aligns) else ("left" if ci == 0 else "center"), _ALIGN.LEFT)
                    for para in cell.text_frame.paragraphs:
                        para.alignment = al
                        for run in para.runs:
                            run.font.name = p.get("font") or DEFAULT_FONT
                            run.font.size = Pt(float(p.get("font_size") or 12.5)); run.font.bold = True
                            run.font.color.rgb = _rgb(h_txt)
                for ri, row in enumerate(rows):
                    for ci in range(len(headers)):
                        cell = tbl.cell(ri + 1, ci)
                        val = row[ci] if ci < len(row) else ""
                        cell.text = val
                        cell.margin_left = cell.margin_right = Inches(0.08 * fit_scale)
                        cell.margin_top = cell.margin_bottom = Inches(0.04 * fit_scale)
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = _rgb(
                            hl_fill if ri in highlight else
                            (p.get("surface") if ri % 2 == 0 else p.get("surface_alt")) or "#FFFFFF")
                        _set_cell_borders_hairline(cell, bdr_hex, bottom_only=True)
                        cell.vertical_anchor = _ANCHOR.MIDDLE
                        al = align_map.get(col_aligns[ci] if ci < len(col_aligns) else ("left" if ci == 0 else "center"), _ALIGN.LEFT)
                        for para in cell.text_frame.paragraphs:
                            para.alignment = al
                            for run in para.runs:
                                run.font.name = p.get("font") or DEFAULT_FONT
                                run.font.size = Pt(float(p.get("font_size") or 12.5)); run.font.bold = (ci == 0 or ri in highlight)
                                run.font.color.rgb = _rgb(hl_txt if ri in highlight else (p.get("text_color") or "#111111"))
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
                    _clear_shadow_xml(conn)
                    shape = conn
            if p["name"] == "clock":
                circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(p["x"] * sx), Inches(p["y"] * sy),
                                              Inches(p["w"] * sx), Inches(p["h"] * sy))
                circ.fill.background()
                circ.line.color.rgb = _rgb(p["line"] or "#000000")
                circ.line.width = Pt(max(0.75, p["line_width"]))
                _clear_shadow_xml(circ)
                circ.text_frame.clear()
                shape = circ
        if p.get("text"):
            from pptx.enum.text import MSO_AUTO_SIZE
            # Chữ luôn là textbox riêng nằm đúng hộp scene (kể cả khi hình có chữ).
            tx = slide.shapes.add_textbox(Inches(p["x"] * sx), Inches(p["y"] * sy),
                                          Inches(p["w"] * sx), Inches(p["h"] * sy))
            tf = tx.text_frame
            tf.word_wrap = True
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.margin_left = tf.margin_right = Inches(4 * fit_scale * sx)
            tf.margin_top = tf.margin_bottom = Inches(2 * fit_scale * sy)
            tf.vertical_anchor = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE,
                                  "bottom": MSO_ANCHOR.BOTTOM}[p["valign"]]
            # Ghi theo đoạn logic (\n thật) thay vì cắt cứng từng dòng bằng Pillow — PowerPoint tự wrap sạch và sửa tay mượt!
            raw_paras = str(p["text"]).split("\n")
            logical_paras = []
            for rp in raw_paras:
                indent = rp[:len(rp) - len(rp.lstrip(" "))]
                words = rp.split()
                logical_paras.append((indent + " ".join(words)) if words else "")
            for li, para_txt in enumerate(logical_paras):
                para = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
                para.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[p["align"]]
                para.line_spacing = p["line_spacing"]
                para.space_before = Pt(0)
                para.space_after = Pt(0)
                run = para.add_run()
                run.text = para_txt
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
    d = ImageDraw.Draw(img, "RGBA")

    def X(v: float) -> float: return v * scale
    for p in scene["primitives"]:
        fill = _rgba(p["fill"], p["alpha"]) if p.get("fill") else None
        line = _rgba(p["line"], p["alpha"]) if p.get("line") else None
        lw = max(1, int(p["line_width"] * PT_TO_PX * scale))
        box = [X(p["x"]), X(p["y"]), X(p["x"] + p["w"]), X(p["y"] + p["h"])]
        t = p["type"]
        if t == "rect":
            if p.get("dash") in ("dash", "dot") and line:
                if fill:
                    d.rectangle(box, fill=fill)
                dl = (10.0 if p["dash"] == "dash" else 3.0) * cs * scale
                gl = (7.0 if p["dash"] == "dash" else 5.0) * cs * scale
                rx0_d, ry0_d, rx1_d, ry1_d = box
                for (ax_r, ay_r), (bx_r, by_r) in (
                    ((rx0_d, ry0_d), (rx1_d, ry0_d)), ((rx1_d, ry0_d), (rx1_d, ry1_d)),
                    ((rx1_d, ry1_d), (rx0_d, ry1_d)), ((rx0_d, ry1_d), (rx0_d, ry0_d)),
                ):
                    dist_r = math.hypot(bx_r - ax_r, by_r - ay_r)
                    if dist_r < 1e-3:
                        continue
                    ux_r, uy_r = (bx_r - ax_r) / dist_r, (by_r - ay_r) / dist_r
                    pos_r = 0.0
                    while pos_r < dist_r:
                        end_r = min(dist_r, pos_r + dl)
                        d.line([(ax_r + ux_r * pos_r, ay_r + uy_r * pos_r),
                                (ax_r + ux_r * end_r, ay_r + uy_r * end_r)], fill=line, width=lw)
                        pos_r += dl + gl
            else:
                d.rectangle(box, fill=fill, outline=line, width=lw)
        elif t == "round_rect":
            d.rounded_rectangle(box, radius=X(p.get("radius", 14)), fill=fill, outline=line, width=lw)
        elif t == "ellipse":
            d.ellipse(box, fill=fill, outline=line, width=lw)
        elif t in ("triangle", "diamond", "hexagon", "pentagon", "home_plate", "chevron", "arrow",
                   "trapezoid", "inv_trapezoid", "parallelogram", "folded_corner", "snip_rect", "octagon"):
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            tip = min(w * 0.22, h * 0.30)
            ins = w * float(p.get("inset_ratio", 0.14))
            sk = min(w * 0.18, h * 0.40)
            ch = min(w, h) * 0.14
            oc = min(w, h) * 0.26
            fc = min(w, h) * 0.22
            shapes = {
                "triangle": [(x + w / 2, y), (x + w, y + h), (x, y + h)],
                "diamond": [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)],
                "hexagon": [(x + w * .25, y), (x + w * .75, y), (x + w, y + h / 2), (x + w * .75, y + h), (x + w * .25, y + h), (x, y + h / 2)],
                "pentagon": [(x + w / 2, y), (x + w, y + h * .38), (x + w * .81, y + h), (x + w * .19, y + h), (x, y + h * .38)],
                "home_plate": [(x, y), (x + w - tip, y), (x + w, y + h / 2), (x + w - tip, y + h), (x, y + h)],
                "chevron": [(x, y), (x + w - tip, y), (x + w, y + h / 2), (x + w - tip, y + h), (x, y + h), (x + tip, y + h / 2)],
                "arrow": [(x, y + h * .3), (x + w * .62, y + h * .3), (x + w * .62, y), (x + w, y + h / 2), (x + w * .62, y + h), (x + w * .62, y + h * .7), (x, y + h * .7)],
                "trapezoid": [(x + ins, y), (x + w - ins, y), (x + w, y + h), (x, y + h)],
                "inv_trapezoid": [(x, y), (x + w, y), (x + w - ins, y + h), (x + ins, y + h)],
                "parallelogram": [(x + sk, y), (x + w, y), (x + w - sk, y + h), (x, y + h)],
                "folded_corner": [(x, y), (x + w, y), (x + w, y + h - fc), (x + w - fc, y + h), (x, y + h)],
                "snip_rect": [(x + ch, y), (x + w, y), (x + w, y + h - ch), (x + w - ch, y + h), (x, y + h), (x, y + ch)],
                "octagon": [(x + oc, y), (x + w - oc, y), (x + w, y + oc), (x + w, y + h - oc), (x + w - oc, y + h), (x + oc, y + h), (x, y + h - oc), (x, y + oc)],
            }
            d.polygon([(X(a), X(b)) for a, b in shapes[t]], fill=fill, outline=line, width=lw)
            if t == "folded_corner" and line:
                d.polygon([(X(x + w - fc), X(y + h - fc)), (X(x + w), X(y + h - fc)), (X(x + w - fc), X(y + h))],
                          fill=line if fill else None, outline=line, width=max(1, lw))
        elif t == "ring":
            d.ellipse(box, fill=fill, outline=line, width=lw)
            hr = float(p.get("hole_ratio", 0.78))
            inset_x = p["w"] * (1 - hr) / 2; inset_y = p["h"] * (1 - hr) / 2
            d.ellipse([X(p["x"] + inset_x), X(p["y"] + inset_y), X(p["x"] + p["w"] - inset_x), X(p["y"] + p["h"] - inset_y)],
                      fill=_rgba(scene["background"]), outline=line, width=max(1, lw) if line else 0)
        elif t == "can":
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            cap = min(h * 0.24, w * 0.28)
            d.rectangle([X(x), X(y + cap / 2), X(x + w), X(y + h - cap / 2)], fill=fill)
            d.ellipse([X(x), X(y + h - cap), X(x + w), X(y + h)], fill=fill, outline=line, width=lw)
            d.ellipse([X(x), X(y), X(x + w), X(y + cap)], fill=fill, outline=line, width=lw)
            if line:
                d.line([(X(x), X(y + cap / 2)), (X(x), X(y + h - cap / 2))], fill=line, width=lw)
                d.line([(X(x + w), X(y + cap / 2)), (X(x + w), X(y + h - cap / 2))], fill=line, width=lw)
        elif t == "cube":
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            dp = min(w, h) * 0.20
            d.rectangle([X(x), X(y + dp), X(x + w - dp), X(y + h)], fill=fill, outline=line, width=lw)
            top_pts = [(X(x), X(y + dp)), (X(x + dp), X(y)), (X(x + w), X(y)), (X(x + w - dp), X(y + dp))]
            side_pts = [(X(x + w - dp), X(y + dp)), (X(x + w), X(y)), (X(x + w), X(y + h - dp)), (X(x + w - dp), X(y + h))]
            d.polygon(top_pts, fill=fill, outline=line, width=lw)
            d.polygon(side_pts, fill=fill, outline=line, width=lw)
        elif t == "cloud":
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            puffs = [
                (x + w * 0.04, y + h * 0.34, x + w * 0.44, y + h * 0.94),
                (x + w * 0.22, y + h * 0.06, x + w * 0.68, y + h * 0.80),
                (x + w * 0.50, y + h * 0.22, x + w * 0.96, y + h * 0.92),
            ]
            for bx in puffs:
                d.ellipse([X(bx[0]), X(bx[1]), X(bx[2]), X(bx[3])], fill=fill, outline=line, width=lw)
            d.rectangle([X(x + w * 0.20), X(y + h * 0.44), X(x + w * 0.80), X(y + h * 0.92)], fill=fill)
        elif t == "callout":
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            body_h = h * 0.82
            d.rounded_rectangle([X(x), X(y), X(x + w), X(y + body_h)], radius=X(10), fill=fill, outline=line, width=lw)
            d.polygon([(X(x + w * 0.18), X(y + body_h)), (X(x + w * 0.30), X(y + body_h)), (X(x + w * 0.14), X(y + h))],
                      fill=fill, outline=line, width=lw)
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
                dash_mode = str(p.get("dash") or "solid")
                if dash_mode == "solid" or not line:
                    d.line(pts, fill=line, width=lw, joint="curve")
                else:
                    dash_len = (10.0 if dash_mode == "dash" else 3.0) * cs * scale
                    gap_len = (7.0 if dash_mode == "dash" else 5.0) * cs * scale
                    for (ax_p, ay_p), (bx_p, by_p) in zip(pts, pts[1:]):
                        dist = math.hypot(bx_p - ax_p, by_p - ay_p)
                        if dist < 1e-3:
                            continue
                        ux, uy = (bx_p - ax_p) / dist, (by_p - ay_p) / dist
                        pos_d = 0.0
                        while pos_d < dist:
                            end_d = min(dist, pos_d + dash_len)
                            d.line([(ax_p + ux * pos_d, ay_p + uy * pos_d),
                                    (ax_p + ux * end_d, ay_p + uy * end_d)], fill=line, width=lw)
                            pos_d += dash_len + gap_len
                for at_start, on in ((True, p.get("arrow_start")), (False, p.get("arrow_end"))):
                    if on and len(pts) >= 2:
                        tip = pts[0] if at_start else pts[-1]
                        prev = pts[1] if at_start else pts[-2]
                        ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
                        for da in (2.65, -2.65):
                            d.line([tip, (tip[0] + 18 * cs * scale * math.cos(ang + da),
                                           tip[1] + 18 * cs * scale * math.sin(ang + da))], fill=line, width=lw)
        elif t == "image":
            img_path = str(p.get("path") or "").strip()
            if img_path and Path(img_path).is_file():
                try:
                    with Image.open(img_path) as src_im:
                        im_rgba = src_im.convert("RGBA")
                        bw_i, bh_i = max(1, int(X(p["w"]))), max(1, int(X(p["h"])))
                        k_im = min(bw_i / max(1, im_rgba.width), bh_i / max(1, im_rgba.height))
                        nw_i, nh_i = max(1, int(im_rgba.width * k_im)), max(1, int(im_rgba.height * k_im))
                        resized = im_rgba.resize((nw_i, nh_i))
                        ox_i = int(X(p["x"]) + (bw_i - nw_i) / 2)
                        oy_i = int(X(p["y"]) + (bh_i - nh_i) / 2)
                        img.paste(resized, (ox_i, oy_i), resized)
                except Exception:
                    pass
        elif t == "chart":
            chart = p.get("chart") or {}; cats = chart.get("categories") or []
            series = chart.get("series") or []; palette = chart.get("palette") or ["#B5381A"]
            ctype = str(chart.get("type") or "column").lower()
            hl_set = set(chart.get("highlight_indices") or [])
            muted_bar_c = _rgba(str(chart.get("muted_bar_color") or "#94A3B8"))
            use_focal_hl = (len(series) == 1 and ctype in ("column", "bar") and bool(hl_set))
            vals = [v for sr in series for v in (sr.get("values") or [])]
            tv = chart.get("target_value")
            vmax = float(chart.get("axis_max") or _nice_axis_max(vals, tv if isinstance(tv, (int, float)) else None)[0])
            f = _pil_font(chart.get("font") or DEFAULT_FONT, False, float(chart.get("font_size") or 11) * PT_TO_PX * scale)
            fb = _pil_font(chart.get("font") or DEFAULT_FONT, True, float(chart.get("font_size") or 11) * PT_TO_PX * scale)
            grid_c = _rgba(chart.get("grid_color") or "#CBD5E1", 0.55)
            muted_c = _rgba(chart.get("muted_color") or "#555555")
            text_c = _rgba(chart.get("text_color") or "#111111")
            show_legend = len(series) > 1 or ctype == "pie"
            bottom_pad = 86 * cs if show_legend else 52 * cs

            if ctype == "bar" and cats and series:
                # Biểu đồ cột ngang (Ranked Horizontal Bar): lý tưởng cho nhãn tiếng Việt dài
                label_w = min(p["w"] * 0.30, max(120.0 * cs, max((len(c) for c in cats), default=6) * 11.0 * cs))
                px, py = p["x"] + label_w + 14 * cs, p["y"] + 20 * cs
                pw, ph = p["w"] - label_w - 78 * cs, p["h"] - bottom_pad - 20 * cs
                for g in range(5):
                    gx = px + g * pw / 4
                    d.line([(X(gx), X(py)), (X(gx), X(py + ph))], fill=grid_c, width=1)
                    lab = _fmt_num(vmax * g / 4)
                    d.text((X(gx) - f.getlength(lab) / 2, X(py + ph + 8 * cs)), lab, font=f, fill=muted_c)
                gh = ph / len(cats)
                for ci, cat in enumerate(cats):
                    cy_cat = py + ci * gh + gh / 2
                    cat_s = cat[:26] + ("…" if len(cat) > 26 else "")
                    d.text((X(px - 10 * cs) - fb.getlength(cat_s), X(cy_cat) - 9 * cs * scale), cat_s, font=fb, fill=text_c)
                    bh = min(34.0 * cs, gh * 0.66 / len(series))
                    for si, sr in enumerate(series):
                        v = float((sr.get("values") or [0] * len(cats))[ci] or 0)
                        base_c = _rgba(palette[si % len(palette)])
                        color = (base_c if ci in hl_set else muted_bar_c) if use_focal_hl else base_c
                        lbl_c = (base_c if ci in hl_set else text_c) if use_focal_hl else base_c
                        by = cy_cat - bh * len(series) / 2 + si * bh
                        bw_bar = max(4.0 * cs, pw * v / vmax)
                        d.rectangle([X(px), X(by), X(px + bw_bar), X(by + bh - 4 * cs)], fill=color)
                        lab = _fmt_num(v)
                        d.text((X(px + bw_bar + 8 * cs), X(by + bh / 2) - 9 * cs * scale), lab, font=fb, fill=lbl_c)
                if isinstance(tv, (int, float)) and 0 <= tv <= vmax:
                    tx = px + pw * tv / vmax
                    for sy_d in range(int(py), int(py + ph), int(max(6, 12 * cs))):
                        d.line([(X(tx), X(sy_d)), (X(tx), X(min(py + ph, sy_d + 7 * cs)))],
                               fill=_rgba(chart.get("accent_color") or "#B5381A"), width=max(2, int(2.2 * scale)))
            elif ctype == "pie" and cats and series:
                px, py = p["x"] + 24 * cs, p["y"] + 20 * cs
                pw, ph = p["w"] - 48 * cs, p["h"] - 40 * cs
                total = sum(max(0.0, float(v)) for v in (series[0].get("values") or [])) or 1.0
                angle = -90.0; size = min(pw * 0.56, ph)
                for ci, cat in enumerate(cats):
                    v = max(0.0, float((series[0].get("values") or [0] * len(cats))[ci] or 0))
                    sweep = 360.0 * v / total
                    d.pieslice([X(px), X(py + (ph - size) / 2), X(px + size), X(py + (ph + size) / 2)],
                               start=angle, end=angle + max(2.0, sweep - 1),
                               fill=_rgba(palette[ci % len(palette)]))
                    ly = py + 24 * cs + ci * 42 * cs
                    d.rectangle([X(px + size + 36 * cs), X(ly + 4 * cs), X(px + size + 56 * cs), X(ly + 24 * cs)],
                                fill=_rgba(palette[ci % len(palette)]))
                    d.text((X(px + size + 68 * cs), X(ly + 2 * cs)), f"{cat} ({100 * v / total:.1f}%)", font=fb, fill=text_c)
                    angle += sweep
            else:
                px, py = p["x"] + 68 * cs, p["y"] + 34 * cs
                pw, ph = p["w"] - 98 * cs, p["h"] - bottom_pad - 34 * cs
                for g in range(5):
                    gy = py + ph - g * ph / 4
                    d.line([(X(px), X(gy)), (X(px + pw), X(gy))], fill=grid_c, width=1)
                    lab = _fmt_num(vmax * g / 4)
                    d.text((X(px - 10 * cs) - f.getlength(lab), X(gy) - 9 * cs * scale), lab, font=f, fill=muted_c)
                if cats and series:
                    gw = pw / len(cats)
                    for si, sr in enumerate(series):
                        base_c = _rgba(palette[si % len(palette)]); pts = []
                        for ci in range(len(cats)):
                            v = float((sr.get("values") or [0] * len(cats))[ci] or 0)
                            color = (base_c if ci in hl_set else muted_bar_c) if use_focal_hl else base_c
                            lbl_c = (base_c if ci in hl_set else text_c) if use_focal_hl else base_c
                            cx = px + ci * gw + gw / 2; vy = py + ph - ph * v / vmax
                            if ctype == "line":
                                pts.append((X(cx), X(vy)))
                                d.ellipse([X(cx - 7 * cs), X(vy - 7 * cs), X(cx + 7 * cs), X(vy + 7 * cs)], fill=color)
                                lx_val = cx
                            else:
                                bw = min(64.0 * cs, gw * 0.68 / len(series))
                                bx = cx - bw * len(series) / 2 + si * bw
                                d.rectangle([X(bx), X(vy), X(bx + bw - 6 * cs), X(py + ph)], fill=color)
                                lx_val = bx + (bw - 6 * cs) / 2
                            lab = _fmt_num(v)
                            d.text((X(lx_val) - fb.getlength(lab) / 2, X(vy - 26 * cs)), lab, font=fb, fill=lbl_c)
                        if ctype == "line" and len(pts) >= 2:
                            d.line(pts, fill=base_c, width=max(2, int(3 * cs * scale)))
                    # Đường mục tiêu chuẩn trục 0..vmax (khớp 1-1 PPTX; chip nhãn nằm gọn trên header chart, KHÔNG đè lên số cột!)
                    if isinstance(tv, (int, float)) and 0 <= tv <= vmax:
                        ty = py + ph - ph * tv / vmax
                        acc_c = _rgba(chart.get("accent_color") or "#B5381A")
                        for sx_d in range(int(px), int(px + pw), int(max(6, 14 * cs))):
                            d.line([(X(sx_d), X(ty)), (X(min(px + pw, sx_d + 8 * cs)), X(ty))],
                                   fill=acc_c, width=max(2, int(2.2 * scale)))
                    for ci, cat in enumerate(cats):
                        d.text((X(px + ci * gw + gw / 2) - fb.getlength(cat) / 2, X(py + ph + 12 * cs)), cat,
                               font=fb, fill=muted_c)
                    if show_legend:
                        lx = px
                        for si, sr in enumerate(series):
                            d.rectangle([X(lx), X(p["y"] + p["h"] - 32 * cs), X(lx + 22 * cs), X(p["y"] + p["h"] - 18 * cs)],
                                        fill=_rgba(palette[si % len(palette)]))
                            sname = str(sr.get("name") or "")
                            d.text((X(lx + 30 * cs), X(p["y"] + p["h"] - 36 * cs)), sname, font=fb, fill=text_c)
                            lx += max(170 * cs, fb.getlength(sname) / scale + 64 * cs)
        elif t == "table":
            headers = p.get("headers") or []; rows = p.get("rows") or []
            if headers:
                cols = len(headers)
                col_widths = p.get("col_widths") or [p["w"] / cols] * cols
                col_aligns = p.get("col_aligns") or (["left"] + ["center"] * (cols - 1))
                row_heights = p.get("row_heights") or [p["h"] / (len(rows) + 1)] * (len(rows) + 1)
                h_lines = p.get("_header_lines") or [[h] for h in headers]
                c_lines = p.get("_cell_lines") or [[[r[ci] if ci < len(r) else ""] for ci in range(cols)] for r in rows]
                fsize = float(p.get("font_size") or 12.5)
                fh = _pil_font(p.get("font") or DEFAULT_FONT, True, fsize * PT_TO_PX * scale)
                fc = _pil_font(p.get("font") or DEFAULT_FONT, False, fsize * PT_TO_PX * scale)
                fcb = _pil_font(p.get("font") or DEFAULT_FONT, True, fsize * PT_TO_PX * scale)
                lh_px = fsize * PT_TO_PX * 1.24 * scale
                h_fill = _rgba(p.get("header_fill") or "#1E4D5C")
                h_txt = _rgba(p.get("header_text_color") or "#FFFFFF")
                hl_fill = p.get("highlight_fill") or "#FDF0EE"
                hl_txt = p.get("highlight_text_color") or "#8F1D1D"
                cx = p["x"]
                rh0 = row_heights[0]
                for ci, head in enumerate(headers):
                    cw_c = col_widths[ci]
                    d.rectangle([X(cx), X(p["y"]), X(cx + cw_c), X(p["y"] + rh0)], fill=h_fill)
                    lines_h = h_lines[ci] if ci < len(h_lines) else [head]
                    ty = X(p["y"]) + (X(rh0) - lh_px * len(lines_h)) / 2
                    al = col_aligns[ci] if ci < len(col_aligns) else "left"
                    for ln in lines_h:
                        tw_l = fh.getlength(ln)
                        tx = X(cx + 10 * cs) if al == "left" else (X(cx + cw_c - 10 * cs) - tw_l if al == "right" else X(cx) + (X(cw_c) - tw_l) / 2)
                        d.text((tx, ty), ln, font=fh, fill=h_txt)
                        ty += lh_px
                    cx += cw_c
                highlight = set(p.get("highlight_rows") or [])
                ry = p["y"] + rh0
                for ri, row in enumerate(rows):
                    rh_r = row_heights[ri + 1] if ri + 1 < len(row_heights) else rh0
                    fillc = hl_fill if ri in highlight else (p.get("surface") if ri % 2 == 0 else p.get("surface_alt"))
                    txtc = hl_txt if ri in highlight else (p.get("text_color") or "#111111")
                    cx = p["x"]
                    for ci in range(cols):
                        cw_c = col_widths[ci]
                        d.rectangle([X(cx), X(ry), X(cx + cw_c), X(ry + rh_r)],
                                    fill=_rgba(fillc or "#FFFFFF"))
                        d.line([(X(cx), X(ry + rh_r)), (X(cx + cw_c), X(ry + rh_r))],
                               fill=_rgba(p.get("border_color") or "#CCCCCC", 0.8), width=1)
                        lines_c = (c_lines[ri][ci] if ri < len(c_lines) and ci < len(c_lines[ri]) else [row[ci] if ci < len(row) else ""])
                        f_use = fcb if (ci == 0 or ri in highlight) else fc
                        ty = X(ry) + (X(rh_r) - lh_px * len(lines_c)) / 2
                        al = col_aligns[ci] if ci < len(col_aligns) else "left"
                        for ln in lines_c:
                            tw_l = f_use.getlength(ln)
                            tx = X(cx + 10 * cs) if al == "left" else (X(cx + cw_c - 10 * cs) - tw_l if al == "right" else X(cx) + (X(cw_c) - tw_l) / 2)
                            d.text((tx, ty), ln, font=f_use, fill=_rgba(txtc))
                            ty += lh_px
                        cx += cw_c
                    ry += rh_r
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
