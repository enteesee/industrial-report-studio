"""Mẫu báo cáo công nghiệp (6 loại), 13 bố cục, 6 theme kỹ thuật ISA-101 và trình tạo khung mẫu offline."""

from __future__ import annotations

import copy
from typing import Any, Optional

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

ALL_LAYOUTS = VALID_LAYOUTS + ("code",)

LAYOUT_CATALOG: list[dict[str, str]] = [
    {"id": "cover", "name": "Bìa báo cáo", "desc": "Tiêu đề, phụ đề, phạm vi kỳ báo cáo & thông tin phát hành"},
    {"id": "agenda", "name": "Mục lục", "desc": "Mục tiêu cuộc họp & cấu trúc các phần trình bày"},
    {"id": "kpi", "name": "Thẻ KPI & RAG", "desc": "3–4 chỉ số cốt lõi với giá trị mono, biến động & chip RAG"},
    {"id": "table", "name": "Bảng dày dữ liệu", "desc": "Bảng vận hành/kỹ thuật căn số phải, nổi bật trạng thái"},
    {"id": "chart", "name": "Biểu đồ Native", "desc": "Biểu đồ cột / đường / tròn nhúng dữ liệu chỉnh sửa được"},
    {"id": "process", "name": "Quy trình (Process)", "desc": "Chuỗi 3–5 công đoạn sản xuất / xử lý sự cố có mũi tên"},
    {"id": "timeline", "name": "Lộ trình (Timeline)", "desc": "Các mốc tiến độ dự án / kế hoạch triển khai theo thời gian"},
    {"id": "comparison", "name": "So sánh A vs B", "desc": "Đối chiếu Trước/Sau cải tiến hoặc Phương án A vs B theo tiêu chí"},
    {"id": "risk-action", "name": "Rủi ro & Hành động", "desc": "Ma trận rủi ro, mức độ RAG, biện pháp, Owner & Deadline"},
    {"id": "image-caption", "name": "Ảnh & Chú thích", "desc": "Khung sơ đồ / ảnh hiện trường bên trái, chú thích & thông số bên phải"},
    {"id": "code", "name": "Mã nguồn & Hướng dẫn", "desc": "Khối code mono giữ thụt lề tương phản cao + giải thích luồng & tham số"},
    {"id": "two-col", "name": "Hai cột đối xứng", "desc": "Trình bày song song Điểm đạt / Nút thắt hoặc Hiện trạng / Giải pháp"},
    {"id": "conclusion", "name": "Kết luận & Hành động", "desc": "Tổng kết điều hành & các mốc 7–14–30 ngày cần phê duyệt"},
    {"id": "appendix", "name": "Phụ lục kỹ thuật", "desc": "Tài liệu nguồn, định nghĩa công thức & bảng thông số tham chiếu"},
]

VALID_RAG = ("green", "amber", "red")

THEME_PRESETS: dict[str, dict[str, Any]] = {
    "executive-light": {
        "id": "executive-light",
        "name": "Báo cáo Điều hành Sáng",
        "category": "Sáng · Doanh nghiệp",
        "best_for": "Họp Ban Giám đốc, báo cáo điều hành SQDCM, in ấn & gửi PDF",
        "tagline": "Nền sáng chuẩn doanh nghiệp, nhấn xanh lam quản trị tiết chế — đọc sắc nét khi chiếu lẫn in",
        "is_light": True,
        "bg_color": "#F4F6F9",
        "surface_color": "#FFFFFF",
        "surface_alt_color": "#EBF0F6",
        "border_color": "#CBD5E1",
        "text_color": "#0F172A",
        "muted_color": "#475569",
        "accent_color": "#1D4ED8",
        "chart_palette": ["#1D4ED8", "#0F766E", "#B45309", "#475569", "#7C3AED"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Be Vietnam Pro",
        "mono_font": "JetBrains Mono",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 6,
    },
    "industrial-steel": {
        "id": "industrial-steel",
        "name": "Công nghiệp Xanh Thép",
        "category": "Sáng · Kỹ thuật",
        "best_for": "Vận hành nhà máy, bảo trì thiết bị, kỹ thuật & tự động hóa",
        "tagline": "Nền xám thép dịu mắt kết hợp xanh thép công nghiệp — tối ưu bảng KPI & biểu đồ kỹ thuật",
        "is_light": True,
        "bg_color": "#F1F5F8",
        "surface_color": "#FFFFFF",
        "surface_alt_color": "#E5EEF3",
        "border_color": "#C4D3DF",
        "text_color": "#10212E",
        "muted_color": "#41596B",
        "accent_color": "#0E5A6D",
        "chart_palette": ["#0E5A6D", "#2563EB", "#B45309", "#15803D", "#64748B"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Be Vietnam Pro",
        "mono_font": "JetBrains Mono",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 5,
    },
    "corporate-navy": {
        "id": "corporate-navy",
        "name": "Tài chính Navy",
        "category": "Sáng · Tài chính",
        "best_for": "Báo cáo tài chính, đầu tư CAPEX/ROI, khả thi & kiểm toán",
        "tagline": "Xanh navy cổ điển chuẩn tư vấn quản trị trên nền ngà sáng — trang trọng, tin cậy",
        "is_light": True,
        "bg_color": "#F6F7F9",
        "surface_color": "#FFFFFF",
        "surface_alt_color": "#ECEFF4",
        "border_color": "#CED6E2",
        "text_color": "#0F1B2D",
        "muted_color": "#46556B",
        "accent_color": "#1E3A5F",
        "chart_palette": ["#1E3A5F", "#2B6CB0", "#9C6615", "#1F7A5C", "#6B7280"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Be Vietnam Pro",
        "mono_font": "JetBrains Mono",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 4,
    },
    "safety-amber-light": {
        "id": "safety-amber-light",
        "name": "Sản xuất Cam An toàn",
        "category": "Sáng · Sản xuất",
        "best_for": "Sản xuất OEE, chất lượng QC/CAPA, an toàn HSE tại xưởng",
        "tagline": "Nền sáng trung tính ấm + cam công nghiệp tiết chế cho điểm nhấn & cảnh báo, không chói",
        "is_light": True,
        "bg_color": "#F8F7F4",
        "surface_color": "#FFFFFF",
        "surface_alt_color": "#EFECE5",
        "border_color": "#D6D1C6",
        "text_color": "#1C1917",
        "muted_color": "#57534E",
        "accent_color": "#9A4205",
        "chart_palette": ["#9A4205", "#1D4ED8", "#15803D", "#475569", "#B91C1C"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Be Vietnam Pro",
        "mono_font": "JetBrains Mono",
        "base_font_size": 14,
        "title_font_size": 22,
        "corner_radius": 5,
    },
    "minimal-white": {
        "id": "minimal-white",
        "name": "Tối giản Trắng",
        "category": "Sáng · Tối giản",
        "best_for": "Tài liệu kỹ thuật sâu, SOP, in trắng đen & báo cáo chuyên đề",
        "tagline": "Nền trắng tinh khiết, viền mảnh sắc nét, nhấn than chì tối giản — tối đa không gian dữ liệu",
        "is_light": True,
        "bg_color": "#FFFFFF",
        "surface_color": "#F8FAFC",
        "surface_alt_color": "#EEF2F6",
        "border_color": "#CBD5E1",
        "text_color": "#111827",
        "muted_color": "#4B5563",
        "accent_color": "#334155",
        "chart_palette": ["#334155", "#2563EB", "#0F766E", "#B45309", "#94A3B8"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Be Vietnam Pro",
        "mono_font": "JetBrains Mono",
        "base_font_size": 13,
        "title_font_size": 22,
        "corner_radius": 4,
    },
    "presentation-dark": {
        "id": "presentation-dark",
        "name": "Tối Trình chiếu",
        "category": "Tối · Phòng họp tối",
        "best_for": "Trình chiếu hội trường, màn hình LED phòng họp tắt đèn & ca đêm",
        "tagline": "Nền than xanh sâu chống chói trên màn chiếu lớn + nhấn xanh thép sáng đạt chuẩn WCAG AAA",
        "is_light": False,
        "bg_color": "#111722",
        "surface_color": "#182130",
        "surface_alt_color": "#212D40",
        "border_color": "#31415A",
        "text_color": "#F1F5F9",
        "muted_color": "#9FB0C7",
        "accent_color": "#38BDF8",
        "chart_palette": ["#38BDF8", "#F59E0B", "#34D399", "#A78BFA", "#94A3B8"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Be Vietnam Pro",
        "mono_font": "JetBrains Mono",
        "base_font_size": 14,
        "title_font_size": 22,
        "corner_radius": 6,
    },
}

_THEME_ALIASES = {
    "industrial-steel-dark": "presentation-dark",
    "industrial-dark": "presentation-dark",
    "control-room-light": "executive-light",
    "industrial-steel-light": "executive-light",
    "engineering-navy": "corporate-navy",
    "graphite-mono": "minimal-white",
    "safety-amber": "safety-amber-light",
    "high-contrast-ops": "safety-amber-light",
    "precision-teal": "industrial-steel",
}

DEFAULT_THEME_ID = "executive-light"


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
    theme.setdefault("corner_radius", 5)
    theme.setdefault("title_font_size", 22)
    theme.setdefault("title_font_family", theme.get("font_family", "Be Vietnam Pro"))
    theme.setdefault("footer_position", "")
    theme.setdefault("logo_position", "")
    theme.setdefault("best_for", theme.get("tagline", "Báo cáo doanh nghiệp & công nghiệp"))
    theme.setdefault("category", "Sáng · Doanh nghiệp" if theme.get("is_light") else "Tối · Trình chiếu")
    return theme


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
        if preset_key in THEME_PRESETS:
            base = copy.deepcopy(THEME_PRESETS[preset_key])
        else:
            saved = _lookup_saved_custom_theme(preset_key)
            base = copy.deepcopy(saved) if saved is not None else copy.deepcopy(THEME_PRESETS[DEFAULT_THEME_ID])

        if raw_id and raw_id != DEFAULT_THEME_ID:
            base["id"] = raw_id
        for meta_key in ("name", "tagline", "best_for", "category", "source_kind", "source_filename", "slide_size"):
            val = theme_input.get(meta_key)
            if isinstance(val, str) and val.strip():
                base[meta_key] = val.strip()
        if "custom" in theme_input:
            base["custom"] = bool(theme_input["custom"])

        for key in (
            "bg_color",
            "surface_color",
            "surface_alt_color",
            "border_color",
            "text_color",
            "muted_color",
            "accent_color",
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
    for key in ("accent_color", "bg_color", "font_family"):
        val = str(settings.get(key) or "").strip()
        if val:
            merged[key] = val
    if settings.get("bg_color"):
        merged["is_light"] = _luminance_is_light(merged["bg_color"])
    if settings.get("base_font_size"):
        try:
            s_size = max(10, min(18, int(settings["base_font_size"])))
            # Chỉ ghi đè nếu user đã đổi cỡ chữ hoặc theme chưa đặt cỡ riêng khác mặc định
            if s_size != 13 or merged.get("base_font_size") in (None, 13):
                merged["base_font_size"] = s_size
        except (TypeError, ValueError):
            pass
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
        "name": "Báo cáo Kỹ thuật & Cải tiến công nghệ",
        "short_name": "Kỹ thuật",
        "description": "Phân tích thông số quy trình, điều tra sự cố kỹ thuật, so sánh phương án thiết kế/cải tiến và đánh giá ROI kỹ thuật.",
        "default_slide_count": 8,
        "suggested_kpis": [
            "Độ ổn định quy trình (Cpk)",
            "Mức tiết giảm chu kỳ / năng lượng (%)",
            "Tỷ lệ thử nghiệm đạt chuẩn (%)",
            "Thời gian hoàn vốn dự kiến (tháng)",
        ],
        "recommended_layouts": [
            "cover",
            "agenda",
            "kpi",
            "comparison",
            "chart",
            "table",
            "risk-action",
            "conclusion",
        ],
        "prompt_guidance": (
            "Chú trọng thông số đo kiểm, so sánh Trước/Sau cải tiến hoặc Phương án A vs B, "
            "ràng buộc an toàn kỹ thuật và lộ trình nghiệm thu chuẩn hóa."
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
                {"step": "01", "title": "Khoanh vùng", "detail": "Chốt thiết bị & lô nghi ngờ trong 2 giờ", "rag": "red"},
                {"step": "02", "title": "Phân tích gốc", "detail": "Đo kiểm 4M1E & log SCADA", "rag": "amber"},
                {"step": "03", "title": "Khắc phục", "detail": "Thay linh kiện chuẩn & chạy thử 24h", "rag": "amber"},
                {"step": "04", "title": "Chuẩn hóa", "detail": "Cập nhật SOP & khóa ngưỡng PLC", "rag": "green"},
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
