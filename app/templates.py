"""Mẫu báo cáo công nghiệp (6 loại), 13 bố cục, 6 theme kỹ thuật ISA-101 và trình tạo khung mẫu offline."""

from __future__ import annotations

import copy
from typing import Any, Optional

from app.fonts import sanitize_theme_fonts

VALID_LAYOUTS = (
    "cover",
    "agenda",
    "kpi",
    "two-col",
    "table",
    "chart",
    "process",
    "timeline",
    "comparison",
    "risk-action",
    "image-caption",
    "conclusion",
    "appendix",
)

TECH_LAYOUTS = (
    "spec-sheet",
    "system-diagram",
    "measurement",
    "tolerance-table",
    "fmea",
    "tech-conclusion",
)

ALL_LAYOUTS = VALID_LAYOUTS + ("section", "code", "graphic") + TECH_LAYOUTS

LAYOUT_CATALOG: list[dict[str, str]] = [
    {"id": "cover", "name": "Bìa báo cáo", "desc": "Tiêu đề, phụ đề, phạm vi kỳ báo cáo & thông tin phát hành"},
    {"id": "agenda", "name": "Mục lục", "desc": "Mục tiêu cuộc họp & cấu trúc các phần trình bày"},
    {"id": "section", "name": "Chuyển phần", "desc": "Số phần khổng lồ + band mực, slide thở giữa các phần"},
    {"id": "kpi", "name": "Thẻ KPI & RAG", "desc": "3–4 chỉ số cốt lõi với giá trị mono, biến động & chip RAG"},
    {"id": "table", "name": "Bảng dày dữ liệu", "desc": "Bảng vận hành/kỹ thuật căn số phải, nổi bật trạng thái"},
    {"id": "chart", "name": "Biểu đồ Native", "desc": "Biểu đồ cột / đường / tròn nhúng dữ liệu chỉnh sửa được"},
    {"id": "process", "name": "Quy trình (Process)", "desc": "Chuỗi 3–5 công đoạn sản xuất / xử lý sự cố kèm đầu vào, đầu ra, thời gian & phụ trách"},
    {"id": "timeline", "name": "Lộ trình (Timeline)", "desc": "Các mốc tiến độ dự án / kế hoạch triển khai theo thời gian"},
    {"id": "comparison", "name": "So sánh A vs B", "desc": "Đối chiếu Trước/Sau cải tiến hoặc Phương án A vs B theo tiêu chí"},
    {"id": "risk-action", "name": "Rủi ro & Hành động", "desc": "Ma trận rủi ro, mức độ RAG, biện pháp, Owner & Deadline"},
    {"id": "image-caption", "name": "Ảnh & Chú thích kỹ thuật", "desc": "Khung ảnh/sơ đồ thiết bị kèm callout đánh số và bảng chú thích thông số"},
    {"id": "code", "name": "Mã nguồn & Hướng dẫn", "desc": "Khối code mono giữ thụt lề tương phản cao + giải thích luồng & tham số"},
    {"id": "two-col", "name": "Hai cột đối xứng", "desc": "Trình bày song song Điểm đạt / Nút thắt hoặc Hiện trạng / Giải pháp"},
    {"id": "conclusion", "name": "Kết luận & Hành động", "desc": "Tổng kết điều hành & các mốc 7–14–30 ngày cần phê duyệt"},
    {"id": "appendix", "name": "Phụ lục kỹ thuật", "desc": "Tài liệu nguồn, định nghĩa công thức & bảng thông số tham chiếu"},
    {"id": "spec-sheet", "name": "Thông số kỹ thuật (Spec Sheet)", "desc": "Bảng nameplate & nhóm thông số máy/thiết bị kèm đơn vị và tiêu chuẩn"},
    {"id": "system-diagram", "name": "Sơ đồ hệ thống (System Diagram)", "desc": "Sơ đồ khối kỹ thuật kết nối mũi tên, nhãn tín hiệu & vòng điều khiển"},
    {"id": "measurement", "name": "Kết quả đo & Biểu đồ dung sai", "desc": "So sánh giá trị đo thực vs LSL/USL, trạng thái ĐẠT/KHÔNG ĐẠT & thanh dung sai"},
    {"id": "tolerance-table", "name": "Bảng đặc tính & Dung sai", "desc": "Bảng danh định, LSL/USL, đo thực, độ lệch & kết luận đạt/không đạt"},
    {"id": "fmea", "name": "Rủi ro kỹ thuật (FMEA-lite)", "desc": "Bảng dạng lỗi, nguyên nhân gốc, mức độ/RPN & biện pháp khắc phục"},
    {"id": "graphic", "name": "Đồ họa nâng cao (Graphic)", "desc": "AI vẽ sơ đồ/infographic/mặt cắt bằng hình khối thật, live view khớp PPTX, có hiệu ứng tiết chế"},
    {"id": "tech-conclusion", "name": "Kết luận kỹ thuật", "desc": "Trạng thái nghiệm thu đạt chuẩn, khuyến nghị kỹ thuật & giới hạn áp dụng"},
]

VALID_RAG = ("green", "amber", "red")

THEME_PRESETS: dict[str, dict[str, Any]] = {
    "vision-lab": {
        "id": "vision-lab",
        "name": "Vision Lab",
        "category": "Sáng · Kỹ thuật",
        "best_for": "Báo cáo AI Vision, nghiệm thu mô hình, phân tích ảnh lỗi, đo kiểm",
        "tagline": "Giấy trắng lạnh, mực than, một màu xanh petrol; xanh lá/đỏ/hổ phách chỉ dành cho kết quả kiểm tra",
        "is_light": True,
        "design_language": "swiss",
        "quiet": True,  # không nhãn viết hoa trang trí, không huy hiệu, không icon mặc định
        "bg_color": "#FBFCFC",
        "bg_gradient_end": "#FBFCFC",
        "surface_color": "#FFFFFF",
        "surface_alt_color": "#EEF1F2",
        "surface_alpha": 1.0,
        "border_color": "#D5DADD",
        "text_color": "#161B1F",
        "muted_color": "#4E5A62",
        "accent_color": "#0B5C6B",
        "accent_secondary": "#5B6B75",
        "chart_palette": ["#0B5C6B", "#9AA8B0", "#3F4C54", "#6FA3AD", "#C5CDD2"],
        "font_family": "Calibri",
        "title_font_family": "Segoe UI",
        "mono_font": "Consolas",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 0,
        "type_scale": {"hero": 40, "section_num": 52, "title": 22, "subtitle": 13,
                       "body": 12.5, "caption": 9.5, "mono": 10},
        "spacing": {"margin": 0.55, "gutter": 0.20, "section_gap": 0.18, "card_pad": 0.14},
        "cover_style": "swiss_poster_grid",
        "section_style": "swiss_oversized_index",
        "kpi_style": "swiss_grid_cells",
        "chart_style": "swiss_bars",
        "table_style_variant": "swiss_bold_header",
        "process_style": "swiss_chevron_blocks",
        "conclusion_style": "swiss_decision_grid",
        "motif": "swiss_blocks",
    },
    "editorial-executive": {
        "id": "editorial-executive",
        "name": "Editorial Điều Hành",
        "category": "Sáng · Tạp chí",
        "best_for": "Họp Ban Giám đốc, báo cáo điều hành SQDCM, in ấn & thuyết trình điềm tĩnh",
        "tagline": "Giấy ấm tạp chí, lưới bất đối xứng, tiêu đề serif lớn, đường kẻ mảnh & số hero không khung hộp",
        "is_light": True,
        "design_language": "editorial",
        "bg_color": "#F7F3EC",
        "bg_gradient_end": "#EFE8DC",
        "surface_color": "#FDFBF7",
        "surface_alt_color": "#EDE6DA",
        "surface_alpha": 1.0,
        "border_color": "#CFC5B4",
        "text_color": "#171614",
        "muted_color": "#534E46",
        "accent_color": "#B5381A",
        "accent_secondary": "#1E4D5C",
        "chart_palette": ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E", "#6B645C"],
        "font_family": "Calibri",
        "title_font_family": "Segoe UI",
        "mono_font": "Consolas",
        "base_font_size": 13,
        "title_font_size": 23,
        "corner_radius": 2,
        "type_scale": {
            "hero": 44,
            "section_num": 58,
            "title": 23,
            "subtitle": 13,
            "body": 12,
            "caption": 9,
            "mono": 10,
        },
        "spacing": {"margin": 0.60, "gutter": 0.22, "section_gap": 0.18, "card_pad": 0.14},
        "cover_style": "editorial_asymmetric",
        "section_style": "editorial_giant_num",
        "kpi_style": "editorial_typographic",
        "chart_style": "editorial_clean",
        "table_style_variant": "editorial_hairline",
        "process_style": "editorial_numbered_flow",
        "conclusion_style": "editorial_manifesto",
        "motif": "editorial_rules",
    },
    "data-journalism-dark": {
        "id": "data-journalism-dark",
        "name": "Data Journalism Tối",
        "category": "Tối · Dữ liệu",
        "best_for": "Trình chiếu phân tích dữ liệu, phòng họp tối, điều hành chỉ số mật độ cao",
        "tagline": "Nền mực đêm kiểu Bloomberg, biểu đồ dẫn dắt, nhãn trực tiếp & nhấn vàng hổ phách + cyan tiết chế",
        "is_light": False,
        "design_language": "data_journalism",
        "bg_color": "#0B101A",
        "bg_gradient_end": "#101829",
        "surface_color": "#121A28",
        "surface_alt_color": "#1B2538",
        "surface_alpha": 1.0,
        "border_color": "#28364D",
        "text_color": "#F2F5FA",
        "muted_color": "#95A6BF",
        "accent_color": "#F5B027",
        "accent_secondary": "#22D3EE",
        "chart_palette": ["#F5B027", "#22D3EE", "#34D399", "#F87171", "#94A3B8"],
        "font_family": "Calibri",
        "title_font_family": "Calibri",
        "mono_font": "Consolas",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 3,
        "type_scale": {
            "hero": 42,
            "section_num": 56,
            "title": 22,
            "subtitle": 12,
            "body": 11.5,
            "caption": 9,
            "mono": 10,
        },
        "spacing": {"margin": 0.52, "gutter": 0.16, "section_gap": 0.14, "card_pad": 0.12},
        "cover_style": "dark_terminal_hero",
        "section_style": "ticker_band",
        "kpi_style": "terminal_metrics",
        "chart_style": "bloomberg_dark",
        "table_style_variant": "terminal_dense",
        "process_style": "terminal_pipeline",
        "conclusion_style": "dark_decision_desk",
        "motif": "data_ticks",
    },
    "swiss-industrial": {
        "id": "swiss-industrial",
        "name": "Swiss Công Nghiệp",
        "category": "Sáng · Lưới Swiss",
        "best_for": "Báo cáo chuẩn mực kỹ thuật, SOP, năng suất, kiểm toán & in ấn sắc nét",
        "tagline": "Lưới module Swiss nghiêm khắc, trắng/đen + 1 accent đỏ tín hiệu, khối phẳng 0 bo góc & số phần khổng lồ",
        "is_light": True,
        "design_language": "swiss",
        "bg_color": "#FFFFFF",
        "bg_gradient_end": "#F5F5F3",
        "surface_color": "#F5F5F3",
        "surface_alt_color": "#E8E8E4",
        "surface_alpha": 1.0,
        "border_color": "#1E2228",
        "text_color": "#0D0F12",
        "muted_color": "#4A4F57",
        "accent_color": "#C21B1B",
        "accent_secondary": "#111317",
        "chart_palette": ["#C21B1B", "#111317", "#4B5563", "#0F766E", "#9CA3AF"],
        "font_family": "Calibri",
        "title_font_family": "Calibri",
        "mono_font": "Consolas",
        "base_font_size": 13,
        "title_font_size": 24,
        "corner_radius": 0,
        "type_scale": {
            "hero": 48,
            "section_num": 64,
            "title": 24,
            "subtitle": 13,
            "body": 12,
            "caption": 9,
            "mono": 10,
        },
        "spacing": {"margin": 0.55, "gutter": 0.18, "section_gap": 0.16, "card_pad": 0.12},
        "cover_style": "swiss_poster_grid",
        "section_style": "swiss_oversized_index",
        "kpi_style": "swiss_grid_cells",
        "chart_style": "swiss_bars",
        "table_style_variant": "swiss_bold_header",
        "process_style": "swiss_chevron_blocks",
        "conclusion_style": "swiss_decision_grid",
        "motif": "swiss_blocks",
    },
    "technical-blueprint": {
        "id": "technical-blueprint",
        "name": "Blueprint Kỹ Thuật",
        "category": "Tối · Bản vẽ CAD",
        "best_for": "Kiến trúc hệ thống, tự động hóa PLC/SCADA, bảo trì thiết bị & cơ điện M&E",
        "tagline": "Nền xanh bản vẽ CAD, lưới tọa độ mảnh, góc ngắm kỹ thuật, khung đo kích thước & chữ mono cho mã số",
        "is_light": False,
        "design_language": "blueprint",
        "bg_color": "#0C2340",
        "bg_gradient_end": "#081930",
        "surface_color": "#112D52",
        "surface_alt_color": "#173A68",
        "surface_alpha": 1.0,
        "border_color": "#2E6099",
        "text_color": "#F0F7FF",
        "muted_color": "#9CC2E8",
        "accent_color": "#4DD8FF",
        "accent_secondary": "#FBBF24",
        "chart_palette": ["#4DD8FF", "#FBBF24", "#4ADE80", "#FB7185", "#93C5FD"],
        "font_family": "Calibri",
        "title_font_family": "Calibri",
        "mono_font": "Consolas",
        "base_font_size": 13,
        "title_font_size": 21,
        "corner_radius": 2,
        "type_scale": {
            "hero": 40,
            "section_num": 54,
            "title": 21,
            "subtitle": 12,
            "body": 11.5,
            "caption": 8.5,
            "mono": 10,
        },
        "spacing": {"margin": 0.55, "gutter": 0.18, "section_gap": 0.15, "card_pad": 0.12},
        "cover_style": "blueprint_titleblock",
        "section_style": "blueprint_spec_index",
        "kpi_style": "blueprint_gauges",
        "chart_style": "blueprint_plot",
        "table_style_variant": "blueprint_schedule",
        "process_style": "blueprint_schematic",
        "conclusion_style": "blueprint_signoff",
        "motif": "blueprint_grid",
    },
    "modern-glass": {
        "id": "modern-glass",
        "name": "Glass Hiện Đại",
        "category": "Tối · Lớp kính",
        "best_for": "Thuyết trình chiến lược, đề án chuyển đổi số, khả thi đầu tư & giới thiệu sản phẩm",
        "tagline": "Gradient vịnh sâu tiết chế (không tím AI), lớp kính mờ bán trong suốt, bo góc lớn & bóng mềm hiện đại",
        "is_light": False,
        "design_language": "glass",
        "bg_color": "#0B1C28",
        "bg_gradient_end": "#143547",
        "surface_color": "#132B3B",
        "surface_alt_color": "#1B3A4E",
        "surface_alpha": 0.72,
        "border_color": "#34627D",
        "text_color": "#F0F8FA",
        "muted_color": "#9BC0D1",
        "accent_color": "#3EE0BE",
        "accent_secondary": "#38BDF8",
        "chart_palette": ["#3EE0BE", "#38BDF8", "#FBBF24", "#FB923C", "#CBD5E1"],
        "font_family": "Calibri",
        "title_font_family": "Calibri",
        "mono_font": "Consolas",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 14,
        "type_scale": {
            "hero": 42,
            "section_num": 54,
            "title": 22,
            "subtitle": 12.5,
            "body": 12,
            "caption": 9,
            "mono": 10,
        },
        "spacing": {"margin": 0.56, "gutter": 0.20, "section_gap": 0.16, "card_pad": 0.15},
        "cover_style": "glass_layered",
        "section_style": "glass_floating_panels",
        "kpi_style": "glass_frosted_tiles",
        "chart_style": "glass_translucent",
        "table_style_variant": "glass_floating_rows",
        "process_style": "glass_chevron_cards",
        "conclusion_style": "glass_decision_cards",
        "motif": "glass_orbs",
    },
    "duotone-manufacturing": {
        "id": "duotone-manufacturing",
        "name": "Duotone Sản Xuất",
        "category": "Sáng · In ấn",
        "best_for": "Sản xuất OEE, chất lượng QC/CAPA, an toàn HSE & chiến dịch cải tiến tại xưởng",
        "tagline": "Hai tông in ấn Risograph xanh dầu + cam công nghiệp, bìa poster hình học lớn & bảng zebra tương phản mạnh",
        "is_light": True,
        "design_language": "duotone",
        "bg_color": "#F5F1E8",
        "bg_gradient_end": "#ECE5D6",
        "surface_color": "#FCF9F2",
        "surface_alt_color": "#E3ECEB",
        "surface_alpha": 1.0,
        "border_color": "#165260",
        "text_color": "#0E343D",
        "muted_color": "#3A5C64",
        "accent_color": "#B83B0B",
        "accent_secondary": "#0E4D5C",
        "chart_palette": ["#0E4D5C", "#B83B0B", "#1F7A6E", "#C67D08", "#55727A"],
        "font_family": "Calibri",
        "title_font_family": "Calibri",
        "mono_font": "Consolas",
        "base_font_size": 14,
        "title_font_size": 23,
        "corner_radius": 4,
        "type_scale": {
            "hero": 46,
            "section_num": 60,
            "title": 23,
            "subtitle": 13,
            "body": 12,
            "caption": 9,
            "mono": 10,
        },
        "spacing": {"margin": 0.55, "gutter": 0.18, "section_gap": 0.16, "card_pad": 0.13},
        "cover_style": "duotone_poster",
        "section_style": "duotone_split_blocks",
        "kpi_style": "duotone_poster_blocks",
        "chart_style": "duotone_bold",
        "table_style_variant": "duotone_zebra",
        "process_style": "duotone_chevron_strip",
        "conclusion_style": "duotone_poster_cta",
        "motif": "duotone_geometry",
    },
}

_THEME_ALIASES = {
    # 6 theme cơ bản cũ -> map sang theme hệ thiết kế mới gần nhất
    "executive-light": "editorial-executive",
    "industrial-steel": "technical-blueprint",
    "corporate-navy": "swiss-industrial",
    "safety-amber-light": "duotone-manufacturing",
    "minimal-white": "swiss-industrial",
    "presentation-dark": "data-journalism-dark",
    # Các alias đời trước nữa
    "industrial-steel-dark": "data-journalism-dark",
    "industrial-dark": "data-journalism-dark",
    "control-room-light": "editorial-executive",
    "industrial-steel-light": "editorial-executive",
    "engineering-navy": "technical-blueprint",
    "graphite-mono": "swiss-industrial",
    "safety-amber": "duotone-manufacturing",
    "high-contrast-ops": "duotone-manufacturing",
    "precision-teal": "modern-glass",
}

DEFAULT_THEME_ID = "vision-lab"


def list_themes() -> list[dict[str, Any]]:
    return [copy.deepcopy(t) for t in THEME_PRESETS.values()]


def list_layouts() -> list[dict[str, str]]:
    return copy.deepcopy(LAYOUT_CATALOG)


def _lookup_saved_custom_theme(theme_id: str) -> Optional[dict[str, Any]]:
    """Tra cứu theme tùy chỉnh đã lưu trên đĩa theo id (lazy import tránh vòng lặp)."""
    cleaned = (theme_id or "").strip()
    if not cleaned or cleaned in THEME_PRESETS:
        return None
    try:
        from app.design_system import get_custom_theme

        return get_custom_theme(cleaned)
    except Exception:
        return None


def _luminance_is_light(hex_color: str) -> bool:
    c = (hex_color or "").strip().lstrip("#")
    if len(c) != 6:
        return False
    try:
        r, g, b = int(c[0:2], 16) / 255.0, int(c[2:4], 16) / 255.0, int(c[4:6], 16) / 255.0
    except ValueError:
        return False

    def _lin(ch: float) -> float:
        return ch / 12.92 if ch <= 0.03928 else ((ch + 0.055) / 1.055) ** 2.4

    return (0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)) > 0.42


def _ensure_extended_theme_defaults(theme: dict[str, Any]) -> dict[str, Any]:
    theme.setdefault("corner_radius", 4)
    theme.setdefault("slide_font_scale", 1.0)
    theme.setdefault("font_size_factor", 1.0)
    theme.setdefault("title_font_size", 22)
    theme.setdefault("title_font_family", theme.get("font_family", "Calibri"))
    theme.setdefault("footer_position", "")
    theme.setdefault("logo_position", "")
    theme.setdefault("best_for", theme.get("tagline", "Báo cáo doanh nghiệp & công nghiệp"))
    theme.setdefault("category", "Sáng · Hệ thiết kế" if theme.get("is_light") else "Tối · Hệ thiết kế")
    theme.setdefault("design_language", "editorial" if theme.get("is_light") else "data_journalism")
    theme.setdefault("bg_gradient_end", theme.get("surface_alt_color", theme.get("bg_color", "#F7F3EC")))
    theme.setdefault("surface_alpha", 1.0)
    theme.setdefault("accent_secondary", (theme.get("chart_palette") or [theme.get("accent_color", "#B5381A"), "#1E4D5C"])[1 if len(theme.get("chart_palette") or []) > 1 else 0])
    theme.setdefault(
        "type_scale",
        {"hero": 42, "section_num": 56, "title": int(theme.get("title_font_size") or 22), "subtitle": 13, "body": int(theme.get("base_font_size") or 13), "caption": 9, "mono": 10},
    )
    theme.setdefault("spacing", {"margin": 0.55, "gutter": 0.18, "section_gap": 0.16, "card_pad": 0.13})
    theme.setdefault("cover_style", "editorial_asymmetric" if theme.get("is_light") else "dark_terminal_hero")
    theme.setdefault("section_style", "editorial_giant_num" if theme.get("is_light") else "ticker_band")
    theme.setdefault("kpi_style", "editorial_typographic" if theme.get("is_light") else "terminal_metrics")
    theme.setdefault("chart_style", "editorial_clean" if theme.get("is_light") else "bloomberg_dark")
    theme.setdefault("table_style_variant", "editorial_hairline" if theme.get("is_light") else "terminal_dense")
    theme.setdefault("process_style", "editorial_numbered_flow" if theme.get("is_light") else "terminal_pipeline")
    theme.setdefault("conclusion_style", "editorial_manifesto" if theme.get("is_light") else "dark_decision_desk")
    theme.setdefault("motif", "editorial_rules" if theme.get("is_light") else "data_ticks")
    return sanitize_theme_fonts(theme)


def resolve_theme(theme_input: Any) -> dict[str, Any]:
    """Chuẩn hóa theme từ tên preset, id theme tùy chỉnh đã lưu, hoặc dict tùy biến của người dùng."""
    if isinstance(theme_input, str):
        preset_key = theme_input.strip()
        preset_key = _THEME_ALIASES.get(preset_key, preset_key)
        if preset_key in THEME_PRESETS:
            return _ensure_extended_theme_defaults(copy.deepcopy(THEME_PRESETS[preset_key]))
        saved = _lookup_saved_custom_theme(preset_key)
        if saved is not None:
            return _ensure_extended_theme_defaults(saved)
        return _ensure_extended_theme_defaults(copy.deepcopy(THEME_PRESETS[DEFAULT_THEME_ID]))

    if isinstance(theme_input, dict):
        raw_id = str(theme_input.get("id") or theme_input.get("preset") or DEFAULT_THEME_ID).strip()
        preset_key = _THEME_ALIASES.get(raw_id, raw_id)
        is_builtin_source = preset_key in THEME_PRESETS
        if is_builtin_source:
            base = copy.deepcopy(THEME_PRESETS[preset_key])
        else:
            saved = _lookup_saved_custom_theme(preset_key)
            if saved is not None:
                base = copy.deepcopy(saved)
            else:
                inferred_light = theme_input.get("is_light")
                if inferred_light is None and isinstance(theme_input.get("bg_color"), str) and theme_input["bg_color"].strip():
                    inferred_light = _luminance_is_light(theme_input["bg_color"])
                fallback_key = DEFAULT_THEME_ID if (inferred_light is None or bool(inferred_light)) else "data-journalism-dark"
                base = copy.deepcopy(THEME_PRESETS[fallback_key])

        if raw_id and raw_id != DEFAULT_THEME_ID:
            base["id"] = raw_id
        for meta_key in (
            "name",
            "tagline",
            "best_for",
            "category",
            "source_kind",
            "source_filename",
            "slide_size",
            "design_language",
            "cover_style",
            "section_style",
            "kpi_style",
            "chart_style",
            "table_style_variant",
            "process_style",
            "conclusion_style",
            "motif",
        ):
            val = theme_input.get(meta_key)
            if isinstance(val, str) and val.strip():
                base[meta_key] = val.strip()
        if "custom" in theme_input:
            base["custom"] = bool(theme_input["custom"])
        if isinstance(theme_input.get("type_scale"), dict):
            base["type_scale"] = copy.deepcopy(theme_input["type_scale"])
        if isinstance(theme_input.get("spacing"), dict):
            base["spacing"] = copy.deepcopy(theme_input["spacing"])
        if "surface_alpha" in theme_input:
            try:
                base["surface_alpha"] = max(0.25, min(1.0, float(theme_input["surface_alpha"])))
            except (TypeError, ValueError):
                pass

        for key in (
            "bg_color",
            "bg_gradient_end",
            "surface_color",
            "surface_alt_color",
            "border_color",
            "text_color",
            "muted_color",
            "accent_color",
            "accent_secondary",
            "font_family",
            "title_font_family",
            "mono_font",
            "footer_position",
            "logo_position",
        ):
            val = theme_input.get(key)
            if isinstance(val, str) and val.strip():
                base[key] = val.strip()

        if "is_light" in theme_input:
            base["is_light"] = bool(theme_input["is_light"])
        elif isinstance(theme_input.get("bg_color"), str) and theme_input["bg_color"].strip():
            base["is_light"] = _luminance_is_light(theme_input["bg_color"])

        if isinstance(theme_input.get("chart_palette"), list) and theme_input["chart_palette"]:
            base["chart_palette"] = [str(c).strip() for c in theme_input["chart_palette"] if str(c).strip()][:6]
        if not is_builtin_source and not str(theme_input.get("accent_secondary") or "").strip():
            pal = base.get("chart_palette") or []
            base["accent_secondary"] = pal[1] if len(pal) > 1 else base["accent_color"]
        if not is_builtin_source and not str(theme_input.get("design_language") or "").strip():
            base["design_language"] = "editorial" if base.get("is_light") else "data_journalism"
        if "base_font_size" in theme_input:
            try:
                size = int(theme_input["base_font_size"])
                base["base_font_size"] = max(10, min(18, size))
            except (TypeError, ValueError):
                pass
        if "title_font_size" in theme_input:
            try:
                tsize = int(theme_input["title_font_size"])
                base["title_font_size"] = max(14, min(32, tsize))
            except (TypeError, ValueError):
                pass
        if "corner_radius" in theme_input:
            try:
                cr = int(theme_input["corner_radius"])
                base["corner_radius"] = max(0, min(16, cr))
            except (TypeError, ValueError):
                pass
        for dim_key in ("slide_width_inches", "slide_height_inches"):
            if theme_input.get(dim_key) is not None:
                try:
                    base[dim_key] = round(float(theme_input[dim_key]), 3)
                except (TypeError, ValueError):
                    pass
        return _ensure_extended_theme_defaults(base)

    return _ensure_extended_theme_defaults(copy.deepcopy(THEME_PRESETS[DEFAULT_THEME_ID]))


def apply_settings_to_theme(theme: dict[str, Any], settings: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Áp các tùy chỉnh màu/font/cỡ chữ từ ReportSettings lên theme hiện tại (giữ nguyên theme tùy chỉnh)."""
    merged = resolve_theme(theme)
    if not isinstance(settings, dict):
        return merged
    req_theme_id = str(settings.get("theme_id") or "").strip()
    if req_theme_id and req_theme_id != merged.get("id"):
        # Chỉ nạp lại từ preset/custom nếu theme_id khác với theme đang có trong slide_plan
        resolved_req = resolve_theme(req_theme_id)
        if resolved_req.get("id") == req_theme_id or req_theme_id in THEME_PRESETS or req_theme_id in _THEME_ALIASES:
            merged = resolved_req
    for key in ("accent_color", "bg_color", "font_family", "title_font_family", "mono_font"):
        val = str(settings.get(key) or "").strip()
        if val:
            merged[key] = val
    if settings.get("bg_color"):
        merged["is_light"] = _luminance_is_light(merged["bg_color"])
    # Cỡ cơ sở: 0/trống = giữ theme; user chốt 10–18 thì ghi đè tuyệt đối.
    try:
        s_size = int(settings.get("base_font_size") or 0)
        if s_size > 0:
            merged["base_font_size"] = max(10, min(18, s_size))
    except (TypeError, ValueError):
        pass
    try:
        merged["slide_font_scale"] = round(
            max(0.8, min(1.4, float(settings.get("slide_font_scale", 1.0)))), 2)
    except (TypeError, ValueError):
        merged["slide_font_scale"] = 1.0
    # Hệ số chữ hiệu dụng cho scene dùng chung live view + PPTX:
    # (cỡ cơ sở user chốt / cỡ cơ sở gốc của theme) × hệ số phóng slide.
    theme_base = float(resolve_theme(theme).get("base_font_size") or 13)
    merged["font_size_factor"] = round(max(0.7, min(1.6,
        (float(merged.get("base_font_size") or theme_base) / theme_base)
        * merged["slide_font_scale"])), 4)
    return _ensure_extended_theme_defaults(merged)


REPORT_TEMPLATES: dict[str, dict[str, Any]] = {
    "production": {
        "id": "production",
        "name": "Báo cáo Sản xuất (OEE & Sản lượng)",
        "short_name": "Sản xuất",
        "description": "Theo dõi sản lượng thực tế vs kế hoạch, OEE (A/P/Q), thời gian dừng máy, tiêu hao và hành động khắc phục nút thắt.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "OEE toàn xưởng (%)",
            "Sản lượng thực tế vs kế hoạch",
            "Tỷ lệ phế phẩm / Scrap (%)",
            "Tổng thời gian dừng ngoài kế hoạch (giờ)",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "kpi",
            "chart",
            "table",
            "process",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Ưu tiên đối chiếu sản lượng theo dây chuyền/ca, phân rã tổn thất OEE (Availability/Performance/Quality), "
            "chỉ rõ nút thắt dây chuyền và kế hoạch bù sản lượng kèm owner/deadline."
        ),
    },
    "quality": {
        "id": "quality",
        "name": "Báo cáo Chất lượng (FPY, PPM, NCR & CAPA)",
        "short_name": "Chất lượng",
        "description": "Tổng hợp tỷ lệ đạt ngay lần đầu (FPY), tỷ lệ lỗi PPM, Pareto nhóm lỗi chính, NCR mở và tiến độ đóng CAPA.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "FPY — Tỷ lệ đạt ngay lần đầu (%)",
            "Tỷ lệ lỗi nội bộ (PPM)",
            "Số phiếu NCR đang mở",
            "Tỷ lệ đóng CAPA đúng hạn (%)",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "kpi",
            "chart",
            "table",
            "comparison",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Nhấn mạnh phân tích Pareto khuyết tật, nguyên nhân gốc 4M1E, kiểm soát lô nghi ngờ (containment) "
            "và hiệu lực hành động khắc phục phòng ngừa (CAPA)."
        ),
    },
    "maintenance": {
        "id": "maintenance",
        "name": "Báo cáo Bảo trì & Độ tin cậy thiết bị",
        "short_name": "Bảo trì",
        "description": "Đánh giá MTBF, MTTR, tỷ lệ tuân thủ bảo trì phòng ngừa (PM), danh mục thiết bị trọng yếu và vật tư dự phòng.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "MTBF — Thời gian giữa các sự cố (giờ)",
            "MTTR — Thời gian sửa chữa TB (phút)",
            "Tuân thủ kế hoạch PM (%)",
            "Số sự cố dừng máy khẩn cấp",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "kpi",
            "chart",
            "table",
            "process",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Tập trung vào thiết bị trọng yếu (critical assets), phân tích nguyên nhân hỏng lặp lại, "
            "tồn kho phụ tùng chiến lược và lịch dừng máy bảo dưỡng định kỳ."
        ),
    },
    "progress": {
        "id": "progress",
        "name": "Báo cáo Tiến độ Dự án công nghiệp",
        "short_name": "Tiến độ dự án",
        "description": "Theo dõi đường găng (Critical Path), chỉ số SPI/CPI, mốc bàn giao (Milestones), vướng mắc và quyết định cần tháo gỡ.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "Tiến độ tổng thể vs Kế hoạch (%)",
            "Chỉ số tiến độ SPI",
            "Giải ngân / Ngân sách (CPI)",
            "Số hạng mục đường găng chậm hạn",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "kpi",
            "timeline",
            "table",
            "chart",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Làm rõ tiến độ từng gói thầu/hạng mục đường găng, số ngày trễ, nguyên nhân vướng mắc "
            "và phương án kéo tiến độ (recovery plan)."
        ),
    },
    "executive": {
        "id": "executive",
        "name": "Báo cáo Điều hành nhà máy / Ban Giám đốc",
        "short_name": "Điều hành",
        "description": "Bức tranh tổng thể Sản xuất – Chất lượng – Giao hàng – Chi phí – An toàn (SQDCM) và các quyết định cần phê duyệt.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "An toàn — Số ngày không TNLĐ",
            "Giao hàng đúng hạn OTIF (%)",
            "Hiệu suất vận hành OEE (%)",
            "Biến động chi phí đơn vị (%)",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "kpi",
            "two-col",
            "chart",
            "table",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Trình bày theo khung SQDCM, đi thẳng vào kết luận điều hành, chênh lệch mục tiêu trọng yếu "
            "và danh mục quyết định/ngân sách cần Ban Giám đốc duyệt."
        ),
    },
    "technical": {
        "id": "technical",
        "name": "Báo cáo Kỹ thuật & Nghiệm thu thiết bị",
        "short_name": "Kỹ thuật",
        "description": "Thông số máy (spec sheet), sơ đồ hệ thống, kết quả đo vs giới hạn, bảng dung sai, ảnh thiết bị + callout, FMEA-lite và kết luận nghiệm thu.",
        "default_slide_count": 9,
        "suggested_kpis": [
            "Độ ổn định quy trình (Cpk)",
            "Tỷ lệ hạng mục đo đạt chuẩn (%)",
            "Áp suất / Nhiệt độ / Độ rung RMS",
            "Số dạng lỗi mức cao cần khắc phục",
        ],
        "recommended_layouts": [
            "cover",
            "spec-sheet",
            "system-diagram",
            "measurement",
            "tolerance-table",
            "image-caption",
            "fmea",
            "tech-conclusion",
        ],
        "prompt_guidance": (
            "Ưu tiên bộ bố cục báo cáo kỹ thuật chuyên sâu: thông số máy (spec-sheet), sơ đồ hệ thống khối + nhãn tín hiệu (system-diagram), "
            "kết quả đo kiểm vs LSL/USL (measurement), bảng dung sai (tolerance-table), ảnh thiết bị kèm callout đánh số (image-caption), "
            "FMEA-lite (fmea) và kết luận kỹ thuật gồm trạng thái đạt chuẩn, khuyến nghị & giới hạn áp dụng (tech-conclusion)."
        ),
    },
    "audit_incident": {
        "id": "audit_incident",
        "name": "Báo cáo Điều tra Sự cố / Audit (RCA & CAPA)",
        "short_name": "Audit / Sự cố",
        "description": "Chuỗi sự kiện (timeline), phân tích nguyên nhân gốc 5-Why/4M1E, khoanh vùng khắc phục và hành động phòng ngừa.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "Thời gian gián đoạn (giờ)",
            "Tác động sản lượng / chi phí",
            "Số điểm không phù hợp (NC)",
            "Tiến độ đóng hành động khắc phục (%)",
        ],
        "recommended_layouts": [
            "cover",
            "kpi",
            "timeline",
            "process",
            "table",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Dựng đúng dòng thời gian sự cố, bằng chứng log/đo kiểm trích rõ nguồn, nguyên nhân gốc 4M1E, "
            "biện pháp khoanh vùng tức thời và CAPA có owner/deadline cụ thể."
        ),
    },
    "architecture_review": {
        "id": "architecture_review",
        "name": "Đánh giá Kiến trúc Hệ thống / Tự động hóa",
        "short_name": "Kiến trúc",
        "description": "Bối cảnh hệ thống, luồng dữ liệu/tín hiệu, mã nguồn/cấu hình trọng yếu, đánh đổi phương án và rủi ro vận hành.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "Độ sẵn sàng mục tiêu (SLA %)",
            "Độ trễ / Chu kỳ xử lý (ms)",
            "Mức độ bao phủ kiểm thử (%)",
            "Số rủi ro kiến trúc mức cao",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "process",
            "code",
            "comparison",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Làm rõ kiến trúc hiện tại vs đề xuất, luồng xử lý chính, đoạn mã/cấu hình cốt lõi bằng layout `code`, "
            "so sánh phương án và kế hoạch chuyển đổi an toàn."
        ),
    },
    "feasibility": {
        "id": "feasibility",
        "name": "Nghiên cứu Khả thi Kỹ thuật & Đầu tư (Feasibility)",
        "short_name": "Khả thi",
        "description": "Bài toán kinh doanh/sản xuất, so sánh phương án kỹ thuật, chi phí CAPEX/OPEX, hoàn vốn ROI và lộ trình triển khai.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "Tổng mức đầu tư dự kiến",
            "Tiết giảm chi phí / năm",
            "Thời gian hoàn vốn (tháng)",
            "Mức độ sẵn sàng kỹ thuật (TRL)",
        ],
        "recommended_layouts": [
            "cover",
            "kpi",
            "comparison",
            "chart",
            "table",
            "timeline",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Tách rõ số liệu thực tế (FACT), ước tính (ESTIMATE) và giả định [ASSUMPTION]; so sánh ít nhất 2 phương án "
            "cùng phân tích độ nhạy rủi ro và mốc ra quyết định (Gate)."
        ),
    },
}


def list_templates() -> list[dict[str, Any]]:
    return [copy.deepcopy(tpl) for tpl in REPORT_TEMPLATES.values()]


def get_template(template_id: str) -> dict[str, Any]:
    return copy.deepcopy(REPORT_TEMPLATES.get(template_id, REPORT_TEMPLATES["production"]))


def _extract_snippet_bullets(raw_text: str, limit: int = 4) -> list[str]:
    lines: list[str] = []
    for raw_line in (raw_text or "").splitlines():
        cleaned = raw_line.strip().lstrip("-*•").strip()
        if len(cleaned) < 8:
            continue
        lines.append(cleaned[:115])
        if len(lines) >= limit:
            break
    return lines


def build_technical_demo_slide_plan(
    *,
    title: str = "",
    objective: str = "",
    audience: str = "Phòng Kỹ thuật, QA/QC & Ban Giám đốc",
    slide_count: int = 9,
    source_text: str = "",
    theme: Any = "technical-blueprint",
) -> dict[str, Any]:
    """Tạo bộ báo cáo KỸ THUẬT mẫu offline (9 slide: Spec Sheet, Sơ đồ hệ thống, Kết quả đo, Dung sai, Callout, FAT, FMEA, Kết luận kỹ thuật — ghi rõ DỮ LIỆU MẪU)."""
    report_title = (title or "").strip() or "[DỮ LIỆU MẪU] Báo cáo Nghiệm thu Kỹ thuật Máy ép Thủy lực CNC 250T"
    if "DỮ LIỆU MẪU" not in report_title.upper():
        report_title = f"{report_title} (DỮ LIỆU MẪU)"
    subtitle = (
        f"DỮ LIỆU MẪU — Đối tượng: {audience or 'Phòng Kỹ thuật & QA'} | "
        f"Mục tiêu: {(objective or 'Nghiệm thu kỹ thuật FAT/SAT máy ép thủy lực HP-250T-CNC')[:90]}"
    )
    user_snippets = _extract_snippet_bullets(source_text, limit=3)
    src = "[Nguồn: DỮ LIỆU MẪU — Hồ sơ Nghiệm thu Kỹ thuật HP-250T" + (" + ghi chú người dùng]" if user_snippets else "]")

    tech_pool: list[dict[str, Any]] = [
        {
            "layout": "cover",
            "variant": "standard",
            "title": report_title,
            "conclusion": "Đánh giá thông số thiết kế, vòng điều khiển thủy lực PLC, đo kiểm áp suất/nhiệt/rung, dung sai hình học & FMEA nghiệm thu FAT.",
            "bullets": (
                user_snippets
                + ["Cảnh báo: Khung DỮ LIỆU MẪU tạo offline — thay thông số đo kiểm thật trước khi phát hành"]
                if user_snippets
                else [
                    "Thiết bị: Máy ép thủy lực CNC 4 trụ HP-250T-CNC · Seri VN26-0418 (DỮ LIỆU MẪU)",
                    "Tiêu chuẩn: ISO 16092-3, ISO 10816-3 Nhóm II, JIS B 6403 Cấp 1",
                    "Hạng mục: 12 phép đo vận hành & 7 kích thước hình học · Phòng Kỹ thuật & QA",
                    "Cảnh báo: DỮ LIỆU MẪU minh họa đầy đủ bộ archetype báo cáo kỹ thuật",
                ]
            ),
            "notes": "Mở đầu báo cáo kỹ thuật: chốt phạm vi thiết bị, chuẩn nghiệm thu ISO/JIS và nhấn mạnh DỮ LIỆU MẪU.",
            "source": src,
        },
        {
            "layout": "spec-sheet",
            "variant": "two_group_grid",
            "title": "Thông số kỹ thuật danh định máy ép thủy lực HP-250T-CNC (DỮ LIỆU MẪU)",
            "conclusion": "Cấu hình lực ép 2,500 kN, hành trình 600 mm, điều khiển PID vòng kín 2 ms đáp ứng gia công chính xác cao.",
            "spec_meta": {
                "model": "HP-250T-CNC",
                "serial": "VN26-0418",
                "standard": "ISO 16092-3 / IEC 60204",
                "power": "380V 3P · 37 kW",
                "protection": "IP54 / IP67",
            },
            "spec_groups": [
                {
                    "group": "Cơ khí & Khung ép",
                    "items": [
                        {"name": "Lực ép danh định tối đa", "value": "2,500", "unit": "kN", "note": "±1.5% toàn hành trình"},
                        {"name": "Hành trình xi-lanh chính", "value": "600", "unit": "mm", "note": "Thước quang 5 µm"},
                        {"name": "Kích thước bàn ép (R×S)", "value": "1,400 × 1,100", "unit": "mm", "note": "Rãnh T chuẩn DIN 650"},
                        {"name": "Chiều cao mở khuôn tối đa", "value": "950", "unit": "mm", "note": "Đóng kín min 350 mm"},
                        {"name": "Độ chính xác lặp BDC", "value": "±0.015", "unit": "mm", "note": "Tốc độ ép ≤15 mm/s"},
                    ],
                },
                {
                    "group": "Thủy lực & Điều khiển PLC",
                    "items": [
                        {"name": "Áp suất làm việc danh định", "value": "250", "unit": "bar", "note": "Van an toàn 280 bar"},
                        {"name": "Lưu lượng bơm biến thiên", "value": "120", "unit": "L/phút", "note": "Động cơ IE3 · 1,450 RPM"},
                        {"name": "Thùng dầu & cấp độ lọc", "value": "680", "unit": "L", "note": "ISO VG46 · Lọc hồi 10 µm"},
                        {"name": "Bộ điều khiển Safety PLC", "value": "S7-1515F", "unit": "", "note": "Chu kỳ PID 2 ms"},
                        {"name": "Cụm van tỷ lệ & rèm quang", "value": "4WRPEH / PLe", "unit": "", "note": "Dừng khẩn ≤85 ms"},
                    ],
                },
            ],
            "bullets": [
                "Điều kiện môi trường thiết kế: Nhiệt độ xưởng 15–40°C, độ ẩm ≤80%, khí nén phụ trợ 6.0 bar.",
            ],
            "notes": "Tổng hợp thông số nameplate và hai nhóm thông số cơ khí / thủy lực làm chuẩn đối chiếu nghiệm thu.",
            "source": src,
        },
        {
            "layout": "system-diagram",
            "variant": "control_loop",
            "title": "Sơ đồ hệ thống thủy lực & vòng điều khiển kín PLC S7-1515F",
            "conclusion": "Vòng phản hồi kép (áp suất 4–20 mA + thước quang SSI 5 µm) hiệu chỉnh van tỷ lệ mỗi 2 ms và ngắt an toàn khi quá áp.",
            "diagram": {
                "title": "SƠ ĐỒ KHỐI THỦY LỰC & ĐIỀU KHIỂN VÒNG KÍN // HP-250T-CNC",
                "nodes": [
                    {"id": "N1", "code": "PUMP-01", "label": "Trạm bơm thủy lực", "sub": "37 kW · 250 bar · 120 L/phút", "group": "power", "rag": "green", "row": 0, "col": 0},
                    {"id": "N2", "code": "VALVE-02", "label": "Cụm van tỷ lệ", "sub": "4WRPEH · 4–20 mA · 12 ms", "group": "actuator", "rag": "amber", "row": 0, "col": 1},
                    {"id": "N3", "code": "CYL-03", "label": "Xi-lanh chính 250T", "sub": "Ø360 mm · Hành trình 600 mm", "group": "actuator", "rag": "green", "row": 0, "col": 2},
                    {"id": "N4", "code": "SENS-04", "label": "Cụm cảm biến đo", "sub": "Áp suất + Thước quang 5 µm", "group": "sensor", "rag": "green", "row": 1, "col": 2},
                    {"id": "N5", "code": "PLC-05", "label": "Safety PLC S7-1515F", "sub": "Chu kỳ PID 2 ms · Interlock", "group": "control", "rag": "green", "row": 1, "col": 1},
                    {"id": "N6", "code": "SCADA-06", "label": "HMI & SCADA Log", "sub": "OPC-UA · Chu kỳ ghi 50 ms", "group": "monitor", "rag": "green", "row": 1, "col": 0},
                ],
                "edges": [
                    {"from": "N1", "to": "N2", "label": "Dầu 250 bar", "signal": "hydraulic"},
                    {"from": "N2", "to": "N3", "label": "Lưu lượng Q(t)", "signal": "hydraulic"},
                    {"from": "N3", "to": "N4", "label": "Áp/Vị trí/Nhiệt", "signal": "sensor"},
                    {"from": "N4", "to": "N5", "label": "4–20 mA / SSI", "signal": "feedback"},
                    {"from": "N5", "to": "N2", "label": "Lệnh PID ±10V", "signal": "control"},
                    {"from": "N5", "to": "N6", "label": "OPC-UA / Alarm", "signal": "data"},
                ],
            },
            "bullets": [
                "Interlock cứng: Quá áp >275 bar, nhiệt dầu >62°C hoặc cắt rèm quang → xả van an toàn trong ≤85 ms.",
            ],
            "notes": "Trình bày luồng thủy lực phía trên và vòng phản hồi điều khiển kín phía dưới.",
            "source": src,
        },
        {
            "layout": "measurement",
            "variant": "tolerance_bars",
            "title": "Kết quả đo vận hành FAT: 4/6 thông số đạt, 1 mục vượt biên (DỮ LIỆU MẪU)",
            "conclusion": "Áp suất, nhiệt dầu, độ ồn và lặp vị trí đạt chuẩn; độ song song bàn ép vượt +0.002 mm/m cần căn chỉnh trước bàn giao.",
            "measurements": [
                {"name": "Áp suất giữ tải 300s", "value": 248.5, "unit": "bar", "nominal": 250.0, "lsl": 245.0, "usl": 255.0, "status": "ĐẠT", "rag": "green", "note": "Tụt áp 0.6 bar / 5p"},
                {"name": "Nhiệt độ dầu ổn định 4h", "value": 54.2, "unit": "°C", "nominal": 48.0, "lsl": 35.0, "usl": 58.0, "status": "ĐẠT", "rag": "green", "note": "Làm mát nước 22°C"},
                {"name": "Độ rung RMS cụm bơm", "value": 3.4, "unit": "mm/s", "nominal": 2.0, "lsl": 0.0, "usl": 3.5, "status": "CẢNH BÁO", "rag": "amber", "note": "Sát giới hạn ISO 10816-3"},
                {"name": "Độ lặp điểm chết dưới (BDC)", "value": 0.011, "unit": "mm", "nominal": 0.008, "lsl": 0.0, "usl": 0.015, "status": "ĐẠT", "rag": "green", "note": "TB 30 chu kỳ liên tiếp"},
                {"name": "Độ ồn vị trí vận hành", "value": 76.5, "unit": "dB(A)", "nominal": 74.0, "lsl": 60.0, "usl": 82.0, "status": "ĐẠT", "rag": "green", "note": "Cách máy 1.0 m"},
                {"name": "Độ song song bàn ép (X)", "value": 0.042, "unit": "mm/m", "nominal": 0.020, "lsl": 0.0, "usl": 0.040, "status": "KHÔNG ĐẠT", "rag": "red", "note": "Vượt USL +0.002 mm/m"},
            ],
            "bullets": [
                "Hành động ngay: Căn chỉnh đai ốc trụ dẫn hướng bên phải và đo kiểm lại bằng đồng hồ so 0.001 mm.",
            ],
            "notes": "Biểu đồ thanh dung sai ngang chỉ rõ vị trí giá trị đo so với LSL, danh định và USL.",
            "source": src,
        },
        {
            "layout": "tolerance-table",
            "variant": "iso_tolerance",
            "title": "Bảng đặc tính & dung sai kích thước hình học theo JIS B 6403 (DỮ LIỆU MẪU)",
            "conclusion": "6/7 đặc tính hình học đạt dung sai nghiệm thu; duy nhất D1 (song song trục X) lệch +0.002 mm/m so với USL.",
            "tolerances": [
                {"code": "D1", "feature": "Độ song song bàn trượt vs bàn dưới (X)", "nominal": "0.000", "lsl": "0.000", "usl": "0.040", "actual": "0.042", "deviation": "+0.002", "unit": "mm/m", "status": "KHÔNG ĐẠT", "rag": "red"},
                {"code": "D2", "feature": "Độ song song bàn trượt vs bàn dưới (Y)", "nominal": "0.000", "lsl": "0.000", "usl": "0.040", "actual": "0.028", "deviation": "-0.012", "unit": "mm/m", "status": "ĐẠT", "rag": "green"},
                {"code": "D3", "feature": "Độ vuông góc hành trình trượt", "nominal": "0.000", "lsl": "0.000", "usl": "0.050", "actual": "0.031", "deviation": "-0.019", "unit": "mm/m", "status": "ĐẠT", "rag": "green"},
                {"code": "D4", "feature": "Độ phẳng bề mặt bàn ép dưới", "nominal": "0.000", "lsl": "0.000", "usl": "0.030", "actual": "0.018", "deviation": "-0.012", "unit": "mm/m", "status": "ĐẠT", "rag": "green"},
                {"code": "D5", "feature": "Độ lặp vị trí điểm chết dưới (BDC)", "nominal": "0.000", "lsl": "-0.015", "usl": "+0.015", "actual": "+0.011", "deviation": "+0.011", "unit": "mm", "status": "ĐẠT", "rag": "green"},
                {"code": "D6", "feature": "Khe hở dẫn hướng 4 trụ (ổn định nhiệt)", "nominal": "0.040", "lsl": "0.025", "usl": "0.055", "actual": "0.051", "deviation": "+0.011", "unit": "mm", "status": "CẢNH BÁO", "rag": "amber"},
                {"code": "D7", "feature": "Độ đồng tâm lỗ gá khuôn trung tâm", "nominal": "0.000", "lsl": "0.000", "usl": "0.025", "actual": "0.014", "deviation": "-0.011", "unit": "mm", "status": "ĐẠT", "rag": "green"},
            ],
            "bullets": [
                "Thiết bị đo chuẩn: Thước thẳng granite cấp 00 + đồng hồ so Mitutoyo 0.001 mm (CAL-26-114), nhiệt độ đo 22.5°C.",
            ],
            "notes": "Bảng dung sai đầy đủ danh định, LSL..USL, đo thực, độ lệch và kết luận.",
            "source": src,
        },
        {
            "layout": "image-caption",
            "variant": "callout_table",
            "title": "Bố trí 5 điểm kiểm tra trọng yếu & callout thiết bị HP-250T",
            "conclusion": "Định vị chính xác 3 cụm ĐẠT, 2 cụm CẢNH BÁO và vị trí góc phải bàn ép cần căn chỉnh lại dung sai D1.",
            "image_caption": "MẶT ĐỨNG MÁY ÉP HP-250T-CNC · 5 ĐIỂM ĐO KIỂM FAT (DỮ LIỆU MẪU)",
            "caption_title": "Bảng chú thích Callout thiết bị",
            "callouts": [
                {"num": 1, "x": 50, "y": 30, "part": "Xi-lanh chính 250T (CYL-03)", "spec": "Giữ áp 248.5 bar / 300s · Không rò dầu", "status": "ĐẠT", "rag": "green"},
                {"num": 2, "x": 74, "y": 32, "part": "Cụm van tỷ lệ 4WRPEH", "spec": "Độ trễ 14 ms ở 54°C · Tinh chỉnh PID", "status": "CẢNH BÁO", "rag": "amber"},
                {"num": 3, "x": 22, "y": 54, "part": "Thước quang tuyến tính 5 µm", "spec": "Độ lặp BDC ±0.011 mm · IP67", "status": "ĐẠT", "rag": "green"},
                {"num": 4, "x": 76, "y": 56, "part": "Cụm bơm chính & khớp nối", "spec": "Rung RMS 3.4 mm/s · Cân đồng tâm laser", "status": "CẢNH BÁO", "rag": "amber"},
                {"num": 5, "x": 56, "y": 80, "part": "Bàn ép dưới & trụ dẫn hướng phải", "spec": "Song song X = 0.042 mm/m · Cần căn chỉnh", "status": "KHÔNG ĐẠT", "rag": "red"},
            ],
            "bullets": [
                "Khi có ảnh chụp thiết bị hiện trường, gán `image_path` để phủ 5 điểm callout trực tiếp lên ảnh.",
            ],
            "notes": "Điểm callout đánh số khớp trực tiếp bảng chú thích bên phải.",
            "source": src,
        },
        {
            "layout": "process",
            "variant": "stepped_cards",
            "title": "Quy trình thử tải nghiệm thu FAT 4 bước có kiểm soát Gate đầu ra",
            "conclusion": "Mỗi bước thử tải khóa chặt đầu vào, đầu ra biên bản, thời lượng và đơn vị chủ trì để đảm bảo an toàn thiết bị.",
            "steps": [
                {"step": "01", "title": "Kiểm nguội & Liên động", "detail": "Đo cách điện, chiều quay bơm, test rèm quang PLe & dừng khẩn.", "input": "Sơ đồ điện & P&ID", "output": "Checklist an toàn đạt", "duration": "45 phút", "owner": "Điện / HSE", "rag": "green"},
                {"step": "02", "title": "Chạy không tải & Hâm dầu", "detail": "100 chu kỳ không tải đưa dầu về 48°C, xả khí mạch thủy lực.", "input": "Checklist Gate 01", "output": "Nhiệt dầu ổn định", "duration": "60 phút", "owner": "Bảo trì Thủy lực", "rag": "green"},
                {"step": "03", "title": "Thử tải bậc 50–100–110%", "detail": "Giữ áp 250 bar × 300s, đo rung RMS, độ ồn & độ lặp BDC.", "input": "Khuôn thử 250T", "output": "Biên bản 12 phép đo", "duration": "120 phút", "owner": "QA Lab & Kỹ thuật", "rag": "amber"},
                {"step": "04", "title": "Đo dung sai & Ký FAT", "detail": "Kiểm 7 kích thước JIS B 6403, chốt Punch List & biên bản.", "input": "Biên bản Gate 03", "output": "Hồ sơ FAT có điều kiện", "duration": "75 phút", "owner": "Trưởng Ban FAT", "rag": "amber"},
            ],
            "bullets": [
                "Tổng thời lượng phiên thử FAT chuẩn: 300 phút (5 giờ) liên tục; dừng khẩn ngay nếu áp >275 bar.",
                "Điều kiện chuyển bước: Ký xác nhận đầu ra Gate trước và lưu log SCADA 50 ms toàn phiên.",
            ],
            "notes": "Quy trình thử tải kỹ thuật có cấu trúc đầy đủ Đầu vào/Đầu ra/Thời gian/Chủ trì.",
            "source": src,
        },
        {
            "layout": "fmea",
            "variant": "fmea_table",
            "title": "Phân tích rủi ro & biện pháp kỹ thuật (FMEA-lite) cho HP-250T-CNC",
            "conclusion": "Hai dạng lỗi mức cao (RPN ≥120) đã khóa biện pháp phòng ngừa kỹ thuật trước khi chạy sản xuất hàng loạt.",
            "fmea_items": [
                {"id": "FM-01", "failure": "Tụt áp giữ tải >2 bar / 5p", "cause": "Mòn phớt piston xi-lanh hoặc rò van 1 chiều", "severity": "Cao (S=8 · RPN 160)", "rag": "red", "mitigation": "Dùng phớt Viton 320 bar + test giữ áp 260 bar × 15p", "owner": "Bảo trì Thủy lực"},
                {"id": "FM-02", "failure": "Nhiệt dầu vượt 60°C chạy 3 ca", "cause": "Cáu cặn két nước làm mát hoặc xả tràn van an toàn", "severity": "Cao (S=7 · RPN 135)", "rag": "red", "mitigation": "Gắn PT100 cảnh báo 56°C / ngắt 62°C + vệ sinh định kỳ quý", "owner": "Tự động hóa"},
                {"id": "FM-03", "failure": "Rung cụm bơm >3.5 mm/s RMS", "cause": "Lệch đồng tâm khớp nối bơm–động cơ", "severity": "Trung bình (RPN 96)", "rag": "amber", "mitigation": "Cân đồng tâm laser ≤0.05 mm + gắn cảm biến rung IEPE", "owner": "Cơ khí / Bảo trì"},
                {"id": "FM-04", "failure": "Trôi điểm chết dưới BDC đầu ca", "cause": "Bỏ qua chu trình hâm nóng dầu 15p gây giãn nhiệt khung", "severity": "Trung bình (RPN 84)", "rag": "amber", "mitigation": "Khóa PLC bắt buộc hâm dầu ≥40°C mới mở Auto", "owner": "Kỹ sư PLC"},
                {"id": "FM-05", "failure": "Nhiễu tín hiệu thước quang SSI", "cause": "Đi chung máng cáp động lực biến tần 37 kW", "severity": "Thấp (RPN 45)", "rag": "green", "mitigation": "Tách riêng máng tín hiệu + cáp bọc giáp nối đất 1 đầu", "owner": "Kỹ sư Điện"},
            ],
            "bullets": [
                "Ngưỡng hành động FMEA: Mọi dạng lỗi RPN ≥120 bắt buộc đóng biện pháp kỹ thuật trước nghiệm thu SAT.",
            ],
            "notes": "Bảng FMEA-lite tập trung dạng lỗi, nguyên nhân gốc, mức độ RPN và biện pháp kỹ thuật.",
            "source": src,
        },
        {
            "layout": "tech-conclusion",
            "variant": "verdict_3zone",
            "title": "Kết luận kỹ thuật FAT: Đạt có điều kiện — Khuyến nghị & Giới hạn áp dụng",
            "conclusion": "Chấp thuận nghiệm thu FAT có điều kiện; hoàn tất căn chỉnh song song bàn ép D1 và cân đồng tâm bơm trước bàn giao SAT.",
            "tech_verdict": {
                "status": "ĐẠT CÓ ĐIỀU KIỆN",
                "rag": "amber",
                "score_label": "11/12 hạng mục đạt (91.7%) · 1 mục D1 vượt biên",
                "summary": "Máy ép thủy lực HP-250T-CNC đáp ứng yêu cầu lực ép, an toàn PLe, điều khiển PID và độ lặp BDC; đủ điều kiện chuyển SAT sau khi đóng 2 hạng mục kỹ thuật trong 7 ngày.",
                "signoff": "KỸ THUẬT · QA LAB · BẢO TRÌ · PHÊ DUYỆT GĐ NHÀ MÁY",
            },
            "recommendations": [
                "Bắt buộc (≤3 ngày · NCC & Cơ khí): Căn chỉnh trụ dẫn hướng phải đưa song song D1 về ≤0.035 mm/m.",
                "Bắt buộc (≤5 ngày · Bảo trì): Cân đồng tâm laser khớp nối bơm hạ độ rung RMS xuống ≤2.5 mm/s.",
                "Tối ưu PLC (≤7 ngày · Tự động hóa): Tinh chỉnh PID van 4WRPEH ở 50–56°C và bật khóa hâm dầu 15p.",
                "Nghiệm thu SAT (Tuần +2 · QA Lab): Chạy bền 72 giờ tải thực tế, xác nhận Cpk ≥1.33.",
            ],
            "limitations": [
                "Giới hạn tải: Không vận hành liên tục vượt 2,500 kN (250 bar); tải lệch tâm ≤12% bề rộng bàn ép.",
                "Giới hạn nhiệt/dầu: Dầu ISO VG46 làm việc 38–58°C (cảnh báo 56°C, ngắt tự động 62°C).",
                "Phạm vi hiệu lực: Kết quả FAT áp dụng cho cấu hình khuôn chuẩn; khuôn dập sâu đặc biệt phải đo lại BDC.",
                "Lưu ý: Toàn bộ thông số trên là DỮ LIỆU MẪU minh họa bộ báo cáo kỹ thuật.",
            ],
            "notes": "Chốt rõ trạng thái nghiệm thu, khuyến nghị kỹ thuật và giới hạn áp dụng.",
            "source": src,
        },
    ]

    desired = max(3, min(16, int(slide_count or 9)))
    if desired <= len(tech_pool):
        if desired == 3:
            selected = [tech_pool[0], tech_pool[3], tech_pool[-1]]
        else:
            selected = [tech_pool[0]] + tech_pool[1 : desired - 1] + [tech_pool[-1]]
    else:
        selected = list(tech_pool)

    return {
        "title": report_title,
        "subtitle": subtitle,
        "theme": resolve_theme(theme),
        "is_demo": True,
        "template_id": "technical",
        "slides": selected,
    }


def build_demo_slide_plan(
    *,
    template_id: str = "production",
    title: str = "",
    objective: str = "",
    audience: str = "Ban Giám đốc & Quản lý vận hành",
    slide_count: int = 8,
    source_text: str = "",
    theme: Any = DEFAULT_THEME_ID,
) -> dict[str, Any]:
    """Tạo khung báo cáo mẫu offline không cần API key (luôn gắn nhãn DỮ LIỆU MẪU)."""
    if template_id == "technical":
        return build_technical_demo_slide_plan(
            title=title,
            objective=objective,
            audience=audience,
            slide_count=slide_count,
            source_text=source_text,
            theme=theme,
        )
    tpl = get_template(template_id)
    report_title = (title or "").strip() or f"[DỮ LIỆU MẪU] {tpl['name']}"
    if "DỮ LIỆU MẪU" not in report_title.upper():
        report_title = f"{report_title} (KHUNG MẪU)"

    subtitle = (
        f"DỮ LIỆU MẪU — Đối tượng: {audience or 'Ban điều hành'} | "
        f"Mục tiêu: {(objective or tpl['description'])[:90]}"
    )

    user_snippets = _extract_snippet_bullets(source_text, limit=4)
    source_label = "Nguồn: DỮ LIỆU MẪU (khung chạy thử offline" + (
        " + ghi chú đầu vào người dùng)" if user_snippets else ")"
    )

    demo_presets: dict[str, dict[str, Any]] = {
        "production": {
            "kpis": [
                {
                    "label": "OEE Toàn Xưởng",
                    "value": "79.4",
                    "unit": "%",
                    "delta": "-2.6đ% vs KH 82.0%",
                    "target": "Mục tiêu ≥ 82.0%",
                    "progress": 96.8,
                    "sparkline": [81.6, 80.9, 80.2, 78.8, 79.4],
                    "reason": "Chuyền 2 kéo giảm -3.1đ% do dừng cảm biến phôi",
                    "rag": "amber",
                },
                {
                    "label": "Sản Lượng Tháng",
                    "value": "14,820",
                    "unit": "sp",
                    "delta": "+3.1% vs kỳ trước",
                    "target": "KH 14,500 sp (102%)",
                    "progress": 100.0,
                    "sparkline": [13650, 14100, 14380, 14510, 14820],
                    "reason": "Chuyền 1 & 3 vượt kế hoạch nhờ rút SMED xuống 14p",
                    "rag": "green",
                },
                {
                    "label": "Dừng Máy Ngoài KH",
                    "value": "42.5",
                    "unit": "giờ",
                    "delta": "+11.0h vs ngưỡng 31.5h",
                    "target": "Ngưỡng ≤ 31.5h",
                    "progress": 100.0,
                    "sparkline": [28.0, 31.2, 35.8, 44.0, 42.5],
                    "reason": "Chuyền 2 chiếm 19.5h (46%) — lỗi quang cấp phôi lặp",
                    "rag": "red",
                },
                {
                    "label": "Tỷ Lệ Phế Phẩm",
                    "value": "1.65",
                    "unit": "%",
                    "delta": "-0.25đ% vs T-1",
                    "target": "Ngưỡng ≤ 1.80%",
                    "progress": 91.7,
                    "sparkline": [2.05, 1.96, 1.90, 1.78, 1.65],
                    "reason": "Siết kiểm đầu ca giảm 32% lỗi sai dung sai",
                    "rag": "green",
                },
            ],
            "chart": {
                "type": "column",
                "title": "DỮ LIỆU MẪU — OEE theo dây chuyền vs Mục tiêu (%)",
                "unit": "%",
                "target_value": 82.0,
                "target_label": "Mục tiêu 82%",
                "annotation": "Chuyền 2 thấp hơn mục tiêu 10.5đ% do 19.5h dừng ngoài KH",
                "categories": ["Chuyền 1", "Chuyền 2", "Chuyền 3", "Chuyền 4"],
                "series": [
                    {"name": "Thực tế (%)", "values": [84.2, 71.5, 81.8, 80.1]},
                    {"name": "Mục tiêu (%)", "values": [82.0, 82.0, 82.0, 82.0]},
                ],
            },
            "table": {
                "headers": ["Dây chuyền", "Sản lượng (sp)", "Kế hoạch (sp)", "OEE (%)", "Dừng máy (h)", "Phế phẩm (%)", "Trạng thái"],
                "highlight_rows": [1],
                "rows": [
                    ["Chuyền 1 — Gia công", "4,120", "4,000", "84.2%", "6.0", "1.10%", "ĐẠT"],
                    ["Chuyền 2 — Ép phôi", "3,210", "3,650", "71.5%", "19.5", "2.40%", "NGUY CƠ"],
                    ["Chuyền 3 — Lắp ráp", "3,890", "3,850", "81.8%", "8.5", "1.50%", "CẢNH BÁO"],
                    ["Chuyền 4 — Hàn tự động", "3,600", "3,600", "80.1%", "8.5", "1.60%", "CẢNH BÁO"],
                    ["Khu Đóng gói & QC", "14,580", "14,500", "86.4%", "2.1", "0.45%", "ĐẠT"],
                    ["Toàn xưởng A (Tổng)", "14,820", "14,500", "79.4%", "42.5", "1.65%", "CẢNH BÁO"],
                ],
            },
            "left_title": "Điểm đạt & Tín hiệu tích cực",
            "left_bullets": [
                "Chuyền 1 vượt mục tiêu OEE (+2.2 điểm %) nhờ chuẩn hóa chuyển đổi khuôn SMED.",
                "Tỷ lệ phế phẩm chung giảm 0.25 điểm % sau khi siết kiểm soát đầu ca.",
                "Tổng sản lượng tăng 3.1% so với kỳ trước dù có 1 đợt bảo dưỡng định kỳ.",
            ],
            "right_title": "Nút thắt & Nguyên nhân gốc (4M1E)",
            "right_bullets": [
                "Chuyền 2 chiếm 46% tổng thời gian dừng máy do cảm biến cấp phôi lỗi lặp lại.",
                "Ca đêm thiếu kỹ thuật viên điều chỉnh thông số khi đổi mã hàng.",
                "Độ ẩm khu vực đóng gói tăng gây kẹt tem ở 2 ca liên tiếp.",
            ],
        },
        "quality": {
            "kpis": [
                {
                    "label": "FPY Toàn Xưởng",
                    "value": "97.2",
                    "unit": "%",
                    "delta": "-0.8đ% vs KH 98.0%",
                    "target": "Mục tiêu ≥ 98.0%",
                    "progress": 97.2,
                    "sparkline": [98.1, 97.9, 97.6, 97.0, 97.2],
                    "reason": "CNC-02 sai kích thước đầu ca sau bảo dưỡng",
                    "rag": "amber",
                },
                {
                    "label": "Tỷ Lệ Lỗi PPM",
                    "value": "2,840",
                    "unit": "PPM",
                    "delta": "+440 vs ngưỡng 2,400",
                    "target": "Ngưỡng ≤ 2,400 PPM",
                    "progress": 100.0,
                    "sparkline": [2120, 2280, 2490, 2910, 2840],
                    "reason": "42% lỗi tập trung ở mòn dao mã hàng A12",
                    "rag": "red",
                },
                {
                    "label": "Phiếu NCR Mở",
                    "value": "7",
                    "unit": "phiếu",
                    "delta": "2 phiếu quá hạn 5 ngày",
                    "target": "Ngưỡng ≤ 3 phiếu",
                    "progress": 100.0,
                    "sparkline": [4, 5, 6, 8, 7],
                    "reason": "Chờ đồ gá kiểm nhanh từ xưởng khuôn mẫu",
                    "rag": "red",
                },
                {
                    "label": "Đóng CAPA Đúng Hạn",
                    "value": "88.0",
                    "unit": "%",
                    "delta": "+4.0đ% vs T-1",
                    "target": "Mục tiêu ≥ 85.0%",
                    "progress": 88.0,
                    "sparkline": [78.0, 81.5, 84.0, 86.2, 88.0],
                    "reason": "Họp rà soát CAPA cố định thứ Tư hằng tuần",
                    "rag": "green",
                },
            ],
            "chart": {
                "type": "pie",
                "title": "DỮ LIỆU MẪU — Cơ cấu nguyên nhân lỗi chính (%)",
                "unit": "%",
                "annotation": "Sai kích thước + Xước bề mặt chiếm 69% tổng lỗi",
                "categories": ["Sai kích thước", "Lỗi bề mặt", "Lắp ráp lệch", "Vật liệu đầu vào"],
                "series": [{"name": "Tỷ trọng lỗi (%)", "values": [42.0, 27.0, 19.0, 12.0]}],
            },
            "table": {
                "headers": ["Nhóm lỗi", "Số lượng", "PPM", "Khu vực", "CAPA", "Mức độ"],
                "highlight_rows": [0],
                "rows": [
                    ["Sai kích thước", "184", "1,192", "CNC-02", "Đang chạy", "NGUY CƠ"],
                    ["Xước bề mặt", "118", "765", "Đóng gói", "Hoàn tất", "CẢNH BÁO"],
                    ["Lệch khớp nối", "83", "538", "Lắp ráp B", "Đang chạy", "CẢNH BÁO"],
                    ["Lỗi phôi NCC", "53", "345", "Kho IQC", "Chờ NCC", "ĐẠT"],
                ],
            },
            "left_title": "Kiểm soát chất lượng đạt yêu cầu",
            "left_bullets": [
                "Tỷ lệ đóng CAPA đúng hạn tăng lên 88% sau khi áp dụng họp rà soát tuần.",
                "Không phát sinh khiếu nại khách hàng nghiêm trọng (0 Critical Complaint).",
                "Lỗi bề mặt giảm 30% sau khi thay khay chống tĩnh điện mới.",
            ],
            "right_title": "Điểm lệch trọng yếu cần xử lý",
            "right_bullets": [
                "Sai kích thước tại máy CNC-02 chiếm 42% tổng lỗi do mòn dao vượt định mức.",
                "2 phiếu NCR nhóm lắp ráp quá hạn 5 ngày do chờ đồ gá kiểm tra mới.",
                "Cần tăng tần suất lấy mẫu SPC từ 2 giờ/lần lên 1 giờ/lần ở mã hàng A12.",
            ],
        },
        "maintenance": {
            "kpis": [
                {
                    "label": "MTBF Trung Bình",
                    "value": "164",
                    "unit": "giờ",
                    "delta": "-16h vs KH 180h",
                    "target": "Mục tiêu ≥ 180h",
                    "progress": 91.1,
                    "sparkline": [178, 174, 169, 160, 164],
                    "reason": "PR-02 dừng lặp 4 lần do van tỷ lệ quá áp",
                    "rag": "amber",
                },
                {
                    "label": "MTTR Trung Bình",
                    "value": "48",
                    "unit": "phút",
                    "delta": "+8p vs ngưỡng 40p",
                    "target": "Ngưỡng ≤ 40 phút",
                    "progress": 100.0,
                    "sparkline": [39, 42, 46, 51, 48],
                    "reason": "Mất 18p chờ xuất phụ tùng kho ca đêm",
                    "rag": "red",
                },
                {
                    "label": "Tuân Thủ Lịch PM",
                    "value": "94.5",
                    "unit": "%",
                    "delta": "+2.5đ% vs T-1",
                    "target": "Mục tiêu ≥ 92.0%",
                    "progress": 94.5,
                    "sparkline": [89.0, 91.2, 92.0, 93.8, 94.5],
                    "reason": "Khí nén & đóng gói đạt 100% đúng lịch",
                    "rag": "green",
                },
                {
                    "label": "Sự Cố Khẩn Cấp",
                    "value": "9",
                    "unit": "vụ",
                    "delta": "3 vụ lặp lại tại PR-02",
                    "target": "Ngưỡng ≤ 5 vụ",
                    "progress": 100.0,
                    "sparkline": [6, 7, 10, 11, 9],
                    "reason": "Chưa có tủ phụ tùng nhanh tại xưởng ép",
                    "rag": "red",
                },
            ],
            "chart": {
                "type": "line",
                "title": "DỮ LIỆU MẪU — Xu hướng thời gian dừng máy theo tuần (giờ)",
                "unit": "h",
                "target_value": 10.0,
                "target_label": "Ngưỡng 10h",
                "annotation": "Tuần 46 giảm còn 9.8h sau khi thay van tỷ lệ PR-02",
                "categories": ["Tuần 43", "Tuần 44", "Tuần 45", "Tuần 46"],
                "series": [
                    {"name": "Dừng ngoài KH (h)", "values": [14.0, 12.5, 16.2, 9.8]},
                    {"name": "Ngưỡng cho phép (h)", "values": [10.0, 10.0, 10.0, 10.0]},
                ],
            },
            "table": {
                "headers": ["Mã thiết bị", "Số sự cố", "Downtime (h)", "MTTR (p)", "Tuân thủ PM", "Mức độ"],
                "highlight_rows": [0],
                "rows": [
                    ["PR-02 (Ép thủy lực)", "4", "15.5", "62", "90%", "NGUY CƠ"],
                    ["CNC-04 (Phay)", "2", "6.2", "45", "96%", "CẢNH BÁO"],
                    ["PK-01 (Đóng gói)", "2", "4.0", "35", "100%", "ĐẠT"],
                    ["AC-03 (Khí nén)", "1", "2.1", "30", "100%", "ĐẠT"],
                ],
            },
            "left_title": "Hiệu quả bảo trì phòng ngừa (PM)",
            "left_bullets": [
                "Tỷ lệ hoàn thành PM đạt 94.5%, thiết bị phụ trợ khí nén không sự cố lớn.",
                "Tuần 46 downtime giảm xuống 9.8h sau khi thay van tỷ lệ trên PR-02.",
                "Danh mục kiểm tra nhiệt hồng ngoại đã phát hiện sớm 2 điểm nóng tủ điện.",
            ],
            "right_title": "Rủi ro thiết bị & phụ tùng",
            "right_bullets": [
                "Máy ép PR-02 lặp lại lỗi quá áp dầu thủy lực 3 lần trong 30 ngày.",
                "Bạc đạn trục chính CNC-04 chỉ còn 1 bộ dự phòng, lead time đặt hàng 3 tuần.",
                "MTTR cao do mất trung bình 18 phút chờ cấp phát vật tư ca đêm.",
            ],
        },
        "progress": {
            "kpis": [
                {
                    "label": "Tiến Độ Tổng Thể",
                    "value": "68.5",
                    "unit": "%",
                    "delta": "-4.5đ% vs KH 73.0%",
                    "target": "KH tuần 46: 73.0%",
                    "progress": 68.5,
                    "sparkline": [42.0, 50.5, 58.0, 63.4, 68.5],
                    "reason": "Tủ MSB về cảng chậm 8 ngày kéo gói M&E",
                    "rag": "amber",
                },
                {
                    "label": "Chỉ Số SPI",
                    "value": "0.94",
                    "unit": "idx",
                    "delta": "-0.04 vs ngưỡng 0.98",
                    "target": "Ngưỡng ≥ 0.98",
                    "progress": 94.0,
                    "sparkline": [0.99, 0.98, 0.96, 0.93, 0.94],
                    "reason": "Cần Dry-run song song để kéo SPI về 0.99",
                    "rag": "amber",
                },
                {
                    "label": "Chỉ Số Chi Phí CPI",
                    "value": "1.02",
                    "unit": "idx",
                    "delta": "+2.0% tiết kiệm dự toán",
                    "target": "Mục tiêu ≥ 1.00",
                    "progress": 100.0,
                    "sparkline": [1.00, 1.01, 1.01, 1.02, 1.02],
                    "reason": "Kiểm soát tốt khối lượng phát sinh M&E",
                    "rag": "green",
                },
                {
                    "label": "Gói Đường Găng Trễ",
                    "value": "2",
                    "unit": "gói",
                    "delta": "Chậm tối đa 8 ngày",
                    "target": "Mục tiêu 0 gói trễ",
                    "progress": 100.0,
                    "sparkline": [0, 1, 1, 2, 2],
                    "reason": "Gói M&E (-8d) và Lắp đặt chuyền (-5d)",
                    "rag": "red",
                },
            ],
            "chart": {
                "type": "column",
                "title": "DỮ LIỆU MẪU — Tiến độ theo gói hạng mục (%)",
                "unit": "%",
                "annotation": "Gói M&E lệch -8đ% là nút thắt quyết định mốc SAT",
                "categories": ["Xây lắp", "Cơ điện M&E", "Lắp đặt máy", "Chạy thử SAT"],
                "series": [
                    {"name": "Thực tế (%)", "values": [95.0, 72.0, 58.0, 20.0]},
                    {"name": "Kế hoạch (%)", "values": [95.0, 80.0, 65.0, 25.0]},
                ],
            },
            "table": {
                "headers": ["Gói hạng mục", "Kế hoạch", "Thực tế", "Chênh lệch", "Đường găng", "Trạng thái"],
                "highlight_rows": [1],
                "rows": [
                    ["Hạ tầng & Xây lắp", "95%", "95%", "0 ngày", "Có", "ĐẠT"],
                    ["Hệ thống M&E", "80%", "72%", "-8 ngày", "Có", "NGUY CƠ"],
                    ["Lắp đặt dây chuyền", "65%", "58%", "-5 ngày", "Có", "CẢNH BÁO"],
                    ["Đào tạo & SAT", "25%", "20%", "-3 ngày", "Không", "CẢNH BÁO"],
                ],
            },
            "left_title": "Hạng mục bám sát mốc bàn giao",
            "left_bullets": [
                "Chi phí thực tế kiểm soát tốt (CPI = 1.02), không phát sinh vượt dự toán.",
                "Nghiệm thu mặt bằng nền xưởng đạt chuẩn độ phẳng trước hạn 2 ngày.",
                "Đủ 100% tài liệu P&ID và sơ đồ tủ điều khiển phục vụ đấu nối.",
            ],
            "right_title": "Vướng mắc đường găng cần tháo gỡ",
            "right_bullets": [
                "Gói M&E chậm 8 ngày do tủ phân phối MSB về cảng trễ lịch thông quan.",
                "Thiếu nhân lực đấu nối SCADA ca tăng cường trong 2 tuần tới.",
                "Cần phê duyệt phương án chạy thử từng cụm (Dry-run) để bù 5 ngày.",
            ],
        },
        "executive": {
            "kpis": [
                {
                    "label": "An Toàn (Không TNLĐ)",
                    "value": "142",
                    "unit": "ngày",
                    "delta": "0 sự cố LTI trong quý",
                    "target": "Mục tiêu 0 LTI",
                    "progress": 100.0,
                    "sparkline": [52, 82, 112, 128, 142],
                    "reason": "100% kiểm tra khóa LOTO đầu ca đạt chuẩn",
                    "rag": "green",
                },
                {
                    "label": "Giao Hàng OTIF",
                    "value": "95.8",
                    "unit": "%",
                    "delta": "-2.2đ% vs KH 98.0%",
                    "target": "Mục tiêu ≥ 98.0%",
                    "progress": 95.8,
                    "sparkline": [97.4, 97.1, 96.8, 96.2, 95.8],
                    "reason": "Trễ 2 lô hàng do dừng đột xuất Chuyền 2",
                    "rag": "amber",
                },
                {
                    "label": "OEE Tổng Hợp",
                    "value": "79.4",
                    "unit": "%",
                    "delta": "-2.6đ% vs KH 82.0%",
                    "target": "Mục tiêu ≥ 82.0%",
                    "progress": 96.8,
                    "sparkline": [81.0, 80.5, 79.8, 78.9, 79.4],
                    "reason": "Cải thiện nhẹ +0.5đ% so với tháng trước",
                    "rag": "amber",
                },
                {
                    "label": "Chi Phí Đơn Vị",
                    "value": "+1.9",
                    "unit": "%",
                    "delta": "+1.9% vượt định mức",
                    "target": "Mục tiêu ≤ 0.0%",
                    "progress": 100.0,
                    "sparkline": [-0.4, 0.2, 0.9, 1.5, 1.9],
                    "reason": "Tiêu hao điện giờ cao điểm & chạy bù ca đêm",
                    "rag": "red",
                },
            ],
            "chart": {
                "type": "line",
                "title": "DỮ LIỆU MẪU — Xu hướng OTIF và OEE 4 tháng (%)",
                "unit": "%",
                "target_value": 82.0,
                "target_label": "OEE chuẩn 82%",
                "annotation": "OTIF giảm liên tiếp 4 tháng theo đà sụt OEE Chuyền 2",
                "categories": ["T8", "T9", "T10", "T11"],
                "series": [
                    {"name": "OTIF (%)", "values": [97.1, 96.8, 96.2, 95.8]},
                    {"name": "OEE (%)", "values": [81.0, 80.5, 78.9, 79.4]},
                ],
            },
            "table": {
                "headers": ["Trụ cột SQDCM", "Mục tiêu", "Thực tế", "Chênh lệch", "Đơn vị chủ trì", "RAG"],
                "highlight_rows": [3],
                "rows": [
                    ["S — An toàn", "0 LTI", "0 LTI", "Đạt", "HSE", "ĐẠT"],
                    ["Q — Chất lượng", "≤ 2,000 PPM", "2,450 PPM", "+450 PPM", "QA/QC", "CẢNH BÁO"],
                    ["D — Giao hàng", "≥ 98.0%", "95.8%", "-2.2đ%", "Kế hoạch", "CẢNH BÁO"],
                    ["C — Chi phí", "≤ 0%", "+1.9%", "+1.9%", "Sản xuất", "NGUY CƠ"],
                ],
            },
            "left_title": "Thành tựu vận hành kỳ báo cáo",
            "left_bullets": [
                "Duy trì 142 ngày liên tiếp không tai nạn lao động mất ngày công (LTI).",
                "Tồn kho bán thành phẩm giảm 9% nhờ điều độ kéo theo đơn hàng.",
                "Hoàn thành đào tạo đa kỹ năng cho 18 trưởng ca và vận hành viên.",
            ],
            "right_title": "Quyết định cần Ban Giám đốc phê duyệt",
            "right_bullets": [
                "Duyệt gói nâng cấp cảm biến và biến tần cho Chuyền 2 (hoàn vốn 7 tháng).",
                "Phê duyệt bổ sung kho phụ tùng chiến lược cho 3 máy nút thắt.",
                "Chốt cơ chế thưởng giảm phế phẩm theo ca áp dụng từ tháng kế tiếp.",
            ],
        },
        "technical": {
            "kpis": [
                {
                    "label": "Chỉ Số Năng Lực Cpk",
                    "value": "1.42",
                    "unit": "idx",
                    "delta": "+0.24 sau cải tiến",
                    "target": "Chuẩn ≥ 1.33",
                    "progress": 100.0,
                    "sparkline": [1.14, 1.18, 1.26, 1.35, 1.42],
                    "reason": "Ổn định trên 300 mẫu đo kiểm liên tiếp",
                    "rag": "green",
                },
                {
                    "label": "Giảm Chu Kỳ Gia Công",
                    "value": "-14.5",
                    "unit": "%",
                    "delta": "42.0s → 35.9s / sp",
                    "target": "Mục tiêu ≤ 38.0s",
                    "progress": 100.0,
                    "sparkline": [42.0, 40.5, 38.8, 36.7, 35.9],
                    "reason": "Tối ưu đường chạy dao & bước tiến thô",
                    "rag": "green",
                },
                {
                    "label": "Tiêu Hao Điện / SP",
                    "value": "1.18",
                    "unit": "kWh",
                    "delta": "-6.3% vs chuẩn cũ",
                    "target": "Chuẩn ≤ 1.25 kWh",
                    "progress": 94.4,
                    "sparkline": [1.28, 1.26, 1.23, 1.20, 1.18],
                    "reason": "Giảm thời gian chạy không tải trục chính",
                    "rag": "green",
                },
                {
                    "label": "Mẫu Thử Đạt Chuẩn",
                    "value": "96.0",
                    "unit": "%",
                    "delta": "-2.0đ% vs ngưỡng 98%",
                    "target": "Nghiệm thu ≥ 98.0%",
                    "progress": 96.0,
                    "sparkline": [91.0, 92.5, 93.5, 95.0, 96.0],
                    "reason": "4% mẫu đầu ca lệch +0.02mm do giãn nhiệt",
                    "rag": "amber",
                },
            ],
            "chart": {
                "type": "column",
                "title": "DỮ LIỆU MẪU — So sánh thông số Trước vs Sau cải tiến",
                "unit": "",
                "annotation": "Giảm 10.5°C nhiệt ổ trục và 40% rung động RMS",
                "categories": ["Chu kỳ (s)", "Nhiệt trục (°C)", "Độ rung (mm/s)", "Phế phẩm (%)"],
                "series": [
                    {"name": "Trước cải tiến", "values": [42.0, 68.0, 4.8, 2.4]},
                    {"name": "Sau cải tiến", "values": [35.9, 57.5, 2.9, 1.2]},
                ],
            },
            "table": {
                "headers": ["Thông số kỹ thuật", "Giới hạn chuẩn", "Trước", "Sau thử nghiệm", "Đánh giá"],
                "highlight_rows": [3],
                "rows": [
                    ["Thời gian chu kỳ", "≤ 38.0 s", "42.0 s", "35.9 s", "ĐẠT"],
                    ["Nhiệt độ ổ trục", "≤ 65.0 °C", "68.0 °C", "57.5 °C", "ĐẠT"],
                    ["Độ rung RMS", "≤ 3.5 mm/s", "4.8 mm/s", "2.9 mm/s", "ĐẠT"],
                    ["Tỷ lệ mẫu đạt", "≥ 98.0 %", "93.5 %", "96.0 %", "CẢNH BÁO"],
                ],
            },
            "left_title": "Phương án cải tiến đã kiểm chứng",
            "left_bullets": [
                "Tối ưu đường chạy dao và áp suất tưới nguội giảm nhiệt ổ trục 10.5°C.",
                "Cpk tăng từ 1.18 lên 1.42 trên 300 mẫu đo liên tục.",
                "Tiết giảm 6.3% điện năng trên mỗi sản phẩm trong ca thử nghiệm.",
            ],
            "right_title": "Hạng mục kỹ thuật cần tinh chỉnh tiếp",
            "right_bullets": [
                "4% mẫu đầu ca sau dừng máy dài vẫn lệch dung sai +0.02mm do giãn nhiệt.",
                "Cần bổ sung chu trình hâm nóng trục chính tự động 6 phút trong PLC.",
                "Cập nhật SOP vận hành và bảng thông số khóa quyền chỉnh tay.",
            ],
        },
    }

    preset = demo_presets.get(template_id, demo_presets["production"])

    slides_pool: list[dict[str, Any]] = [
        {
            "layout": "cover",
            "title": report_title,
            "conclusion": "",
            "bullets": [
                f"Loại mẫu: {tpl['name']}",
                f"Đối tượng: {audience or 'Ban điều hành'}",
                "Cảnh báo: Khung DỮ LIỆU MẪU tạo offline — thay số liệu thật trước khi trình bày",
            ],
            "notes": "Mở đầu cuộc họp: nêu rõ phạm vi kỳ báo cáo và nhấn mạnh đây là khung dữ liệu mẫu cần đối chiếu nguồn thật.",
            "source": source_label,
        },
        {
            "layout": "agenda",
            "title": "Mục tiêu & Cấu trúc nội dung báo cáo",
            "conclusion": f"Báo cáo tập trung trả lời hiện trạng KPI, nguyên nhân gốc và kế hoạch hành động cho {tpl['short_name'].lower()}.",
            "bullets": (
                user_snippets
                if user_snippets
                else [
                    "1. Tổng quan chỉ số cốt lõi (KPI & trạng thái RAG).",
                    "2. Phân tích biểu đồ xu hướng / so sánh trọng yếu.",
                    "3. Bảng số liệu chi tiết theo đơn vị / hạng mục.",
                    "4. Quy trình xử lý / mốc lộ trình & kế hoạch hành động.",
                ]
            ),
            "notes": "Giới thiệu nhanh 4 phần của báo cáo để người nghe nắm mạch từ tổng quan đến quyết định hành động.",
            "source": source_label,
        },
        {
            "layout": "kpi",
            "title": f"Bảng chỉ số cốt lõi — {tpl['short_name']} (DỮ LIỆU MẪU)",
            "conclusion": "Một chỉ số ở mức NGUY CƠ và hai chỉ số CẢNH BÁO cần ưu tiên xử lý trong tuần tới.",
            "kpis": preset["kpis"],
            "bullets": [
                "Mọi con số trên slide là DỮ LIỆU MẪU minh họa bố cục KPI chuẩn ISA-101.",
            ],
            "notes": "Đọc nhanh trạng thái 4 KPI chính, tập trung giải thích ngay các ô ở mức đỏ và vàng.",
            "source": source_label,
        },
        {
            "layout": "chart",
            "title": "Phân tích biểu đồ hiệu suất & so sánh mục tiêu",
            "conclusion": "Biểu đồ chỉ rõ khu vực lệch mục tiêu lớn nhất cần tập trung nguồn lực xử lý trước.",
            "chart": preset["chart"],
            "bullets": [
                "Chuyền 2 đạt 71.5% (-10.5đ% vs mục tiêu 82.0%) — chiếm 46% tổng thời gian dừng ngoài kế hoạch.",
                "Chuyền 1 dẫn đầu 84.2% nhờ rút thời gian đổi khuôn SMED xuống 14 phút; nhân rộng sang Chuyền 3–4.",
                "Ưu tiên thay cụm cảm biến quang cấp phôi IP67 ở Chuyền 2 trong ca bảo dưỡng Chủ nhật.",
                "Mục tiêu kéo OEE toàn xưởng lên ≥ 82.8% trong 2 tuần tới (biểu đồ native chỉnh sửa trực tiếp).",
            ],
            "notes": "Chỉ rõ điểm lệch trên biểu đồ native và liên kết sang nguyên nhân gốc ở các slide sau.",
            "source": source_label,
        },
        {
            "layout": "table",
            "title": "Bảng dữ liệu vận hành chi tiết (DỮ LIỆU MẪU)",
            "conclusion": "Số liệu phân rã giúp khoanh vùng đúng đơn vị / thiết bị gây ảnh hưởng lớn nhất.",
            "table": preset["table"],
            "bullets": [
                "Trọng tâm xử lý: Chuyền 2 dừng 19.5h & phế phẩm 2.40% — Owner: Tổ Bảo trì · Hạn: Tuần +1.",
                "Chuyền 1 & Khu Đóng gói giữ ổn định trên mục tiêu; chia sẻ checklist đầu ca cho toàn xưởng.",
            ],
            "notes": "Đi nhanh qua các dòng có trạng thái NGUY CƠ và CẢNH BÁO trong bảng.",
            "source": source_label,
        },
        {
            "layout": "process" if template_id in ("production", "maintenance") else (
                "timeline" if template_id == "progress" else "comparison"
            ),
            "title": (
                "Quy trình chuẩn hóa khắc phục nút thắt (DỮ LIỆU MẪU)"
                if template_id in ("production", "maintenance")
                else (
                    "Lộ trình mốc bàn giao đường găng (DỮ LIỆU MẪU)"
                    if template_id == "progress"
                    else "So sánh Hiện trạng vs Mục tiêu cải tiến (DỮ LIỆU MẪU)"
                )
            ),
            "conclusion": "Chuẩn hóa từng bước thực thi với mốc đo kiểm rõ ràng giúp rút ngắn thời gian phục hồi.",
            "left_title": preset["left_title"],
            "left_bullets": preset["left_bullets"],
            "right_title": preset["right_title"],
            "right_bullets": preset["right_bullets"],
            "steps": [
                {"step": "01", "title": "Khoanh vùng", "detail": "Chốt thiết bị & lô nghi ngờ trong 2 giờ", "input": "Tín hiệu lỗi Andon", "output": "Lô cách ly & log", "duration": "< 10 phút", "owner": "Trưởng ca", "rag": "red"},
                {"step": "02", "title": "Phân tích gốc", "detail": "Đo kiểm 4M1E & log SCADA", "input": "Log rung/nhiệt", "output": "Nguyên nhân gốc", "duration": "< 20 phút", "owner": "Kỹ thuật", "rag": "amber"},
                {"step": "03", "title": "Khắc phục", "detail": "Thay linh kiện chuẩn & chạy thử 24h", "input": "Phụ tùng tủ nhanh", "output": "Máy chạy ổn định", "duration": "< 30 phút", "owner": "Bảo trì", "rag": "amber"},
                {"step": "04", "title": "Chuẩn hóa", "detail": "Cập nhật SOP & khóa ngưỡng PLC", "input": "Biên bản chạy thử", "output": "SOP & ngưỡng khóa", "duration": "< 15 phút", "owner": "QA & Tự động", "rag": "green"},
            ],
            "bullets": [
                "Mục tiêu SLA: Tổng thời gian khôi phục sự cố ≤ 75 phút, giảm 40% thời gian dừng máy lặp lại.",
                "Kiểm soát Gate: Không chuyển bước khi chưa ký xác nhận đầu ra của bước trước.",
            ],
            "milestones": [
                {"date": "Tuần 47", "title": "Thông quan tủ MSB", "detail": "Hoàn tất nghiệm thu đầu vào", "rag": "amber"},
                {"date": "Tuần 48", "title": "Đấu nối M&E", "detail": "Tăng cường 2 tổ SCADA", "rag": "amber"},
                {"date": "Tuần 49", "title": "Chạy thử Dry-run", "detail": "Kiểm tra liên động an toàn", "rag": "green"},
                {"date": "Tuần 50", "title": "Nghiệm thu SAT", "detail": "Bàn giao vận hành chính thức", "rag": "green"},
            ],
            "notes": "Trình bày rõ tiến trình/so sánh để Ban điều hành thấy lộ trình thực thi cụ thể.",
            "source": source_label,
        },
        {
            "layout": "risk-action",
            "title": "Ma trận Rủi ro & Kế hoạch hành động khắc phục",
            "conclusion": "3 hành động trọng tâm có phân công chủ trì và mốc thời hạn rõ trong 14 ngày tới.",
            "risks": [
                {
                    "risk": "Sự cố lặp lại tại nút thắt chính gây trượt kế hoạch",
                    "impact": "Giảm 5–8% hiệu suất tuần kế tiếp",
                    "rag": "red",
                    "action": "Thay cụm cảm biến/linh kiện lỗi & chạy kiểm chuẩn 24h",
                    "owner": "Phòng Kỹ thuật / Bảo trì",
                    "deadline": "Tuần +1",
                },
                {
                    "risk": "Thiếu phụ tùng dự phòng chiến lược cho thiết bị trọng yếu",
                    "impact": "Nguy cơ dừng máy kéo dài > 48h",
                    "rag": "amber",
                    "action": "Kích hoạt đặt hàng khẩn mức tồn kho tối thiểu (Min-Max)",
                    "owner": "Phòng Mua hàng & Kho",
                    "deadline": "Tuần +2",
                },
                {
                    "risk": "Chênh lệch tuân thủ quy trình vận hành giữa các ca",
                    "impact": "Dao động chất lượng và thời gian đổi mã",
                    "rag": "amber",
                    "action": "Chuẩn hóa bảng kiểm đầu ca & đào tạo chéo trưởng ca",
                    "owner": "Quản đốc & QA",
                    "deadline": "Tuần +2",
                },
            ],
            "notes": "Chốt rõ từng hành động với người chịu trách nhiệm và thời hạn nghiệm thu.",
            "source": source_label,
        },
        {
            "layout": "conclusion",
            "title": "Kết luận điều hành & Các mốc hành động 7–30 ngày",
            "conclusion": "Ưu tiên xử lý dứt điểm điểm đỏ trong 7 ngày đầu để kéo chỉ số chính về ngưỡng xanh.",
            "bullets": [
                "7 ngày tới: Hoàn tất khắc phục sự cố nút thắt chính và khóa quy trình kiểm soát đầu ca.",
                "14 ngày tới: Đóng toàn bộ phiếu hành động quá hạn và bổ sung phụ tùng dự phòng.",
                "30 ngày tới: Đánh giá lại xu hướng KPI và chuẩn hóa tài liệu vận hành trên toàn xưởng.",
                "Lưu ý: Thay thế toàn bộ DỮ LIỆU MẪU bằng dữ liệu nguồn thực tế trước khi phát hành.",
            ],
            "notes": "Nhắc lại các quyết định cần phê duyệt ngay trong cuộc họp và thống nhất lịch rà soát kỳ tới.",
            "source": source_label,
        },
    ]

    desired = max(3, min(16, int(slide_count or 8)))
    if desired <= len(slides_pool):
        if desired == 3:
            selected = [slides_pool[0], slides_pool[2], slides_pool[-1]]
        else:
            middle = slides_pool[1 : desired - 1]
            selected = [slides_pool[0]] + middle + [slides_pool[-1]]
    else:
        selected = list(slides_pool)
        extra_needed = desired - len(selected)
        for idx in range(extra_needed):
            selected.insert(
                -1,
                {
                    "layout": "appendix" if idx == extra_needed - 1 else "two-col",
                    "title": (
                        "Phụ lục thông số & tài liệu nguồn (DỮ LIỆU MẪU)"
                        if idx == extra_needed - 1
                        else f"Phân tích bổ sung #{idx + 1} (DỮ LIỆU MẪU)"
                    ),
                    "conclusion": "Bổ sung phân tích chi tiết theo từng khu vực hoặc dữ liệu nguồn người dùng cung cấp.",
                    "left_title": "Hiện trạng ghi nhận",
                    "left_bullets": [
                        "Chưa có dữ liệu chi tiết — cập nhật từ file nguồn hoặc chạy pipeline AI.",
                        "Đối chiếu thông số thực tế với tiêu chuẩn vận hành.",
                    ],
                    "right_title": "Đề xuất xử lý",
                    "right_bullets": [
                        "Xác minh dữ liệu tại hiện trường và cập nhật biểu bảng.",
                        "Phân công owner & deadline cụ thể khi phát sinh độ lệch.",
                    ],
                    "bullets": [
                        "Định nghĩa OEE = Availability × Performance × Quality.",
                        "Nguồn tổng hợp: dữ liệu trích xuất từ hệ thống MES/SCADA.",
                    ],
                    "notes": "Slide mở rộng phục vụ bổ sung chi tiết theo yêu cầu số trang.",
                    "source": source_label,
                },
            )

    return {
        "title": report_title,
        "subtitle": subtitle,
        "theme": resolve_theme(theme),
        "is_demo": True,
        "template_id": tpl["id"],
        "slides": selected,
    }
