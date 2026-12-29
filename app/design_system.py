"""Hệ thiết kế tất định (Design System): grid 12 cột, archetype, variant validator, mức sáng tạo & theme.json (SPEC 14, 21, 22)."""

from __future__ import annotations

import colorsys
import copy
import json
import math
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir
from app.fonts import safe_font_name
from app.templates import DEFAULT_THEME_ID, THEME_PRESETS, _THEME_ALIASES, resolve_theme

DESIGN_SYSTEM_VERSION = "2.0"

VALID_FOOTER_POSITIONS = ("", "bottom-left", "bottom-center", "bottom-right")
VALID_LOGO_POSITIONS = ("", "top-left", "top-right", "bottom-left", "bottom-right")

# 10+ archetype chuẩn công nghiệp ánh xạ rõ sang layout renderer (SPEC 14)
ARCHETYPE_MAP: dict[str, dict[str, Any]] = {
    "cover": {
        "layout": "cover",
        "label": "Bìa báo cáo",
        "variants": ("standard", "executive_bar", "minimal_split"),
        "default_variant": "standard",
        "limits": {"title_chars": 80, "bullets": 4, "bullet_chars": 110},
    },
    "section": {
        "layout": "agenda",
        "label": "Mục lục / Chuyển phần",
        "variants": ("standard", "numbered_grid"),
        "default_variant": "standard",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "bullets": 5, "bullet_chars": 120},
    },
    "exec_kpi": {
        "layout": "kpi",
        "label": "KPI Điều hành",
        "variants": ("cards_4", "hero_stat_3", "strip_compact"),
        "default_variant": "cards_4",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "kpis": 4, "bullets": 3},
    },
    "split_diag": {
        "layout": "two-col",
        "label": "Phân tích 2 cột",
        "variants": ("balanced_50_50", "asymmetric_60_40", "asymmetric_40_60"),
        "default_variant": "balanced_50_50",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "col_bullets": 5, "bullet_chars": 120},
    },
    "data_table": {
        "layout": "table",
        "label": "Bảng số liệu",
        "variants": ("striped", "compact_dense", "highlighted_status"),
        "default_variant": "striped",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_cols": 6, "max_rows": 8, "cell_chars": 45},
    },
    "chart_insight": {
        "layout": "chart",
        "label": "Biểu đồ & Nhận định",
        "variants": ("split_right_notes", "full_width_bottom_notes", "focus_chart"),
        "default_variant": "split_right_notes",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_categories": 8, "max_series": 4},
    },
    "process_flow": {
        "layout": "process",
        "label": "Quy trình / Luồng",
        "variants": ("stepped_cards", "chevron_horizontal"),
        "default_variant": "stepped_cards",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_steps": 5},
    },
    "timeline_gate": {
        "layout": "timeline",
        "label": "Lộ trình & Mốc Gate",
        "variants": ("horizontal_track", "milestone_cards"),
        "default_variant": "horizontal_track",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_milestones": 6},
    },
    "risk_matrix": {
        "layout": "risk-action",
        "label": "Rủi ro & Hành động",
        "variants": ("matrix_table", "priority_cards"),
        "default_variant": "matrix_table",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_risks": 6},
    },
    "before_after": {
        "layout": "comparison",
        "label": "So sánh Trước / Sau",
        "variants": ("balanced_50_50", "asymmetric_40_60"),
        "default_variant": "balanced_50_50",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "col_bullets": 5},
    },
    "visual_callout": {
        "layout": "image-caption",
        "label": "Ảnh & Chú thích",
        "variants": ("image_left_60", "image_left_50", "callout_table"),
        "default_variant": "image_left_60",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "bullets": 5, "max_callouts": 6},
    },
    "code_guide": {
        "layout": "code",
        "label": "Hướng dẫn & Mã nguồn",
        "variants": ("code_left_explain_right", "code_top_notes_bottom"),
        "default_variant": "code_left_explain_right",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_lines": 18, "max_line_chars": 78},
    },
    "conclusion": {
        "layout": "conclusion",
        "label": "Kết luận & Quyết định",
        "variants": ("standard", "horizon_7_14_30"),
        "default_variant": "standard",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "bullets": 5},
    },
    "appendix_ref": {
        "layout": "appendix",
        "label": "Phụ lục & Tham chiếu",
        "variants": ("standard", "dense_mono"),
        "default_variant": "standard",
        "limits": {"title_chars": 75, "bullets": 8},
    },
    # ==================== NHÓM ARCHETYPE BÁO CÁO KỸ THUẬT (MỞ RỘNG) ====================
    "spec_sheet": {
        "layout": "spec-sheet",
        "label": "Thông số kỹ thuật (Spec Sheet)",
        "category": "technical",
        "variants": ("two_group_grid", "spec_with_limits"),
        "default_variant": "two_group_grid",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_groups": 3, "max_items_per_group": 6},
    },
    "system_diagram": {
        "layout": "system-diagram",
        "label": "Sơ đồ hệ thống / Quy trình kỹ thuật",
        "category": "technical",
        "variants": ("block_flow", "control_loop"),
        "default_variant": "block_flow",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_nodes": 6, "max_edges": 8},
    },
    "measurement_result": {
        "layout": "measurement",
        "label": "Kết quả đo & Biểu đồ dung sai",
        "category": "technical",
        "variants": ("tolerance_bars", "cards_and_bars"),
        "default_variant": "tolerance_bars",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_measurements": 6},
    },
    "tolerance_table": {
        "layout": "tolerance-table",
        "label": "Bảng đặc tính & Dung sai",
        "category": "technical",
        "variants": ("iso_tolerance", "compact_dense"),
        "default_variant": "iso_tolerance",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_rows": 8},
    },
    "fmea_risk": {
        "layout": "fmea",
        "label": "Rủi ro & Biện pháp kỹ thuật (FMEA-lite)",
        "category": "technical",
        "variants": ("fmea_table", "severity_cards"),
        "default_variant": "fmea_table",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_items": 6},
    },
    "graphic_art": {
        "layout": "graphic",
        "label": "Đồ họa nâng cao vẽ cấu trúc",
        "category": "technical",
        "variants": ("cover_art", "system_diagram", "process_flow", "donut_infographic", "bar_infographic", "cross_section", "timeline_graphic", "architecture_diagram", "ai_architecture", "optical_system", "software_architecture", "electrical_control", "mechanical_system", "production_line", "org_chart", "data_flow", "code_flowchart", "sequence_diagram", "class_diagram", "state_diagram", "erd_diagram", "call_graph", "folder_tree", "error_flow"),
        "default_variant": "system_diagram",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_primitives": 220},
    },
    "tech_conclusion": {
        "layout": "tech-conclusion",
        "label": "Kết luận kỹ thuật & Giới hạn áp dụng",
        "category": "technical",
        "variants": ("verdict_3zone", "acceptance_signoff"),
        "default_variant": "verdict_3zone",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "max_recommendations": 4, "max_limitations": 4},
    },
}

CORE_ARCHETYPE_IDS: tuple[str, ...] = (
    "cover",
    "section",
    "exec_kpi",
    "split_diag",
    "data_table",
    "chart_insight",
    "process_flow",
    "timeline_gate",
    "risk_matrix",
    "before_after",
    "visual_callout",
    "code_guide",
    "conclusion",
    "appendix_ref",
)

TECHNICAL_ARCHETYPE_IDS: tuple[str, ...] = (
    "spec_sheet",
    "system_diagram",
    "measurement_result",
    "tolerance_table",
    "fmea_risk",
    "tech_conclusion",
    "graphic_art",
)

LAYOUT_TO_ARCHETYPE: dict[str, str] = {
    spec["layout"]: arch_id for arch_id, spec in ARCHETYPE_MAP.items()
}
LAYOUT_TO_ARCHETYPE["agenda"] = "section"

# Mức sáng tạo cân bằng (SPEC 22): guardrail là khung an toàn, không phải lồng cứng
CREATIVITY_LEVELS: dict[str, dict[str, Any]] = {
    "strict": {
        "id": "strict",
        "label": "Chặt chẽ",
        "description": "Ưu tiên chuẩn xác, ít biến thể, temperature thấp cho số liệu/kỹ thuật/dịch.",
        "temperature_planner": 0.12,
        "temperature_writer": 0.15,
        "temperature_designer": 0.10,
        "allow_variants": False,
        "proposal_count": 1,
    },
    "balanced": {
        "id": "balanced",
        "label": "Cân bằng",
        "description": "Cho phép biến thể hợp lệ trong hệ thiết kế, cân bằng trực quan và kiểm soát.",
        "temperature_planner": 0.25,
        "temperature_writer": 0.28,
        "temperature_designer": 0.15,
        "allow_variants": True,
        "proposal_count": 1,
    },
    "creative": {
        "id": "creative",
        "label": "Sáng tạo",
        "description": "Khuyến khích biến thể bố cục/nhấn thị giác đa dạng (vẫn qua bộ kiểm định lưới & tương phản).",
        "temperature_planner": 0.45,
        "temperature_writer": 0.45,
        "temperature_designer": 0.25,
        "allow_variants": True,
        "proposal_count": 2,
    },
}


def resolve_creativity_level(level: str) -> dict[str, Any]:
    key = (level or "balanced").strip().lower()
    return copy.deepcopy(CREATIVITY_LEVELS.get(key, CREATIVITY_LEVELS["balanced"]))


def resolve_archetype_and_layout(layout_or_archetype: str) -> tuple[str, str]:
    """Chuyển đổi mượt giữa tên archetype (exec_kpi, data_table, ...) và layout renderer."""
    raw = (layout_or_archetype or "agenda").strip().lower()
    if raw in ARCHETYPE_MAP:
        return raw, ARCHETYPE_MAP[raw]["layout"]
    if raw in LAYOUT_TO_ARCHETYPE:
        arch = LAYOUT_TO_ARCHETYPE[raw]
        return arch, ARCHETYPE_MAP[arch]["layout"]
    return "section", "agenda"


class Grid12:
    """Hệ lưới 12 cột tất định kèm safe margin (SPEC 14 & 21)."""

    def __init__(
        self,
        slide_w: float = 13.333,
        slide_h: float = 7.5,
        margin: float = 0.55,
        gutter: float = 0.16,
    ) -> None:
        self.slide_w = max(4.0, float(slide_w))
        self.slide_h = max(4.0, float(slide_h))
        self.margin = max(0.25, min(1.2, float(margin)))
        self.gutter = max(0.08, min(0.4, float(gutter)))
        self.content_w = self.slide_w - 2 * self.margin
        self.col_w = (self.content_w - 11 * self.gutter) / 12.0

    def span(self, start_col: int, col_span: int) -> tuple[float, float]:
        """Trả (left, width) theo cột 0..11 trên lưới 12 cột."""
        sc = max(0, min(11, int(start_col)))
        sp = max(1, min(12 - sc, int(col_span)))
        left = self.margin + sc * (self.col_w + self.gutter)
        width = sp * self.col_w + (sp - 1) * self.gutter
        return round(left, 4), round(width, 4)

    def box_in_bounds(self, left: float, top: float, width: float, height: float) -> bool:
        eps = 0.02
        return (
            left >= self.margin - eps
            and top >= 0.0 - eps
            and (left + width) <= (self.slide_w - self.margin + eps)
            and (top + height) <= (self.slide_h + eps)
        )


def _hex_to_rgb_tuple(hex_color: str) -> tuple[int, int, int]:
    cleaned = (hex_color or "#1B2027").strip().lstrip("#")
    if len(cleaned) != 6:
        return (27, 32, 39)
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return (27, 32, 39)


def relative_luminance(hex_color: str) -> float:
    r, g, b = _hex_to_rgb_tuple(hex_color)
    def _lin(ch: int) -> float:
        s = ch / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Tính tỷ lệ tương phản WCAG 2.1 giữa 2 màu hex (chuẩn chữ đọc rõ >= 4.5)."""
    la = relative_luminance(hex_a)
    lb = relative_luminance(hex_b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _rgb_tuple_to_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, int(round(c)))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def adjust_color_for_contrast(
    fg_hex: str,
    bg_hex: str,
    min_ratio: float = 4.5,
    *,
    bg_secondary_hex: Optional[str] = None,
    prefer_light: Optional[bool] = None,
) -> tuple[str, float, float]:
    """
    Điều chỉnh màu tiền cảnh (giữ sắc độ gần nhất có thể) để đạt tối thiểu `min_ratio`
    so với `bg_hex` (và `bg_secondary_hex` nếu có). Trả về `(new_hex, ratio_before, ratio_after)`.
    """
    bgs = [bg_hex] + ([bg_secondary_hex] if bg_secondary_hex else [])
    before_ratio = min(contrast_ratio(fg_hex, b) for b in bgs)
    if before_ratio >= min_ratio:
        return fg_hex.upper(), before_ratio, before_ratio

    r, g, b = _hex_to_rgb_tuple(fg_hex)
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    avg_bg_lum = sum(relative_luminance(bg) for bg in bgs) / len(bgs)
    go_lighter = (avg_bg_lum < 0.42) if prefer_light is None else bool(prefer_light)

    best_hex = fg_hex.upper()
    best_ratio = before_ratio

    # Tìm theo hướng sáng hơn hoặc tối hơn trước, giữ hue/saturation gần nhất
    directions = ([True, False] if go_lighter else [False, True])
    for lighter in directions:
        for step in range(1, 45):
            frac = step / 44.0
            cand_l = l + (0.97 - l) * frac if lighter else l * (1.0 - frac)
            cand_s = s if step < 28 else max(0.0, s * (1.0 - (step - 27) / 22.0))
            cr, cg, cb = colorsys.hls_to_rgb(h, max(0.0, min(1.0, cand_l)), max(0.0, min(1.0, cand_s)))
            cand_hex = _rgb_tuple_to_hex((int(round(cr * 255)), int(round(cg * 255)), int(round(cb * 255))))
            ratio = min(contrast_ratio(cand_hex, bg) for bg in bgs)
            if ratio > best_ratio:
                best_ratio = ratio
                best_hex = cand_hex
            if ratio >= min_ratio:
                return cand_hex, before_ratio, ratio

    # Fallback chắc chắn: chọn trắng tinh / đen sâu đạt tương phản cao nhất
    for fallback_hex in ("#F8FAFC", "#FFFFFF", "#0F172A", "#000000"):
        ratio = min(contrast_ratio(fallback_hex, bg) for bg in bgs)
        if ratio > best_ratio:
            best_ratio = ratio
            best_hex = fallback_hex
        if ratio >= min_ratio:
            return fallback_hex, before_ratio, ratio

    return best_hex, before_ratio, best_ratio


def ensure_theme_wcag_contrast(theme: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """
    Kiểm tra & tự sửa mọi cặp chữ/nền và accent/nền không đạt chuẩn WCAG AA (>= 4.5:1).
    Trả về `(repaired_theme, contrast_fixes)`.
    """
    out = copy.deepcopy(theme)
    fixes: list[dict[str, Any]] = []

    bg = str(out.get("bg_color") or "#11151B").upper()
    surface = str(out.get("surface_color") or ("#FFFFFF" if out.get("is_light") else "#181E27")).upper()
    is_light = bool(out.get("is_light", relative_luminance(bg) > 0.42))
    out["is_light"] = is_light

    # Đảm bảo bề mặt có cùng cực sáng/tối với nền để tránh xung đột tương phản không thể cứu
    if is_light and relative_luminance(surface) < 0.45:
        old_s = surface
        surface = "#FFFFFF"
        out["surface_color"] = surface
        fixes.append(
            {
                "field": "surface_color",
                "pair": "surface/bg",
                "before": old_s,
                "after": surface,
                "ratio_before": contrast_ratio(old_s, bg),
                "ratio_after": contrast_ratio("#0F172A", surface),
                "reason": "Đồng bộ bề mặt sáng theo nền sáng để đảm bảo chữ đọc rõ.",
            }
        )
    elif (not is_light) and relative_luminance(surface) > 0.42:
        old_s = surface
        r, g, b = _hex_to_rgb_tuple(bg)
        surface = _rgb_tuple_to_hex((min(255, r + 14), min(255, g + 16), min(255, b + 20)))
        out["surface_color"] = surface
        fixes.append(
            {
                "field": "surface_color",
                "pair": "surface/bg",
                "before": old_s,
                "after": surface,
                "ratio_before": contrast_ratio(old_s, bg),
                "ratio_after": contrast_ratio("#F1F5F9", surface),
                "reason": "Đồng bộ bề mặt tối theo nền tối để tránh chói mắt.",
            }
        )

    prefer_light_fg = not is_light

    checks = [
        ("text_color", "text/bg+surface", 4.5, "Chữ chính chưa đạt WCAG AA (>= 4.5:1)"),
        ("muted_color", "muted/bg+surface", 4.5, "Chữ phụ chưa đạt WCAG AA (>= 4.5:1)"),
        ("accent_color", "accent/bg+surface", 4.5, "Màu nhấn chưa đạt WCAG AA (>= 4.5:1)"),
    ]
    old_accent = str(out.get("accent_color") or "#F07822").upper()

    for field, pair_label, min_r, reason_prefix in checks:
        raw_val = str(out.get(field) or "").strip().upper()
        if len(raw_val) != 7 or not raw_val.startswith("#"):
            raw_val = "#0F172A" if is_light else "#F1F5F9"
        fixed_hex, r_before, r_after = adjust_color_for_contrast(
            raw_val,
            bg,
            min_ratio=min_r,
            bg_secondary_hex=surface,
            prefer_light=prefer_light_fg,
        )
        out[field] = fixed_hex
        if fixed_hex != raw_val:
            fixes.append(
                {
                    "field": field,
                    "pair": pair_label,
                    "before": raw_val,
                    "after": fixed_hex,
                    "ratio_before": r_before,
                    "ratio_after": r_after,
                    "reason": f"{reason_prefix} ({r_before}:1 → {r_after}:1).",
                }
            )

    # Đảm bảo bề mặt phụ (surface_alt) và cỡ chữ đọc rõ đạt chuẩn thực tế (đặc biệt cho theme trích từ PPTX)
    surf_alt = str(out.get("surface_alt_color") or "").strip().upper()
    if len(surf_alt) == 7 and surf_alt.startswith("#"):
        if contrast_ratio(out["text_color"], surf_alt) < 4.5:
            old_alt = surf_alt
            r_s, g_s, b_s = _hex_to_rgb_tuple(surface)
            delta = -14 if is_light else 14
            out["surface_alt_color"] = _rgb_tuple_to_hex((r_s + delta, g_s + delta, b_s + delta))
            fixes.append(
                {
                    "field": "surface_alt_color",
                    "pair": "text/surface_alt",
                    "before": old_alt,
                    "after": out["surface_alt_color"],
                    "ratio_before": contrast_ratio(out["text_color"], old_alt),
                    "ratio_after": contrast_ratio(out["text_color"], out["surface_alt_color"]),
                    "reason": "Điều chỉnh bề mặt phụ (header bảng / thanh phụ) để chữ đạt WCAG AA (>= 4.5:1).",
                }
            )

    try:
        bf = int(out.get("base_font_size") or 13)
        if bf < 12:
            out["base_font_size"] = 12
    except (TypeError, ValueError):
        out["base_font_size"] = 13
    try:
        tf = int(out.get("title_font_size") or 22)
        if tf < 18:
            out["title_font_size"] = 18
    except (TypeError, ValueError):
        out["title_font_size"] = 22

    # Cập nhật màu đầu tiên của chart_palette nếu khớp accent cũ
    palette = list(out.get("chart_palette") or [])
    if palette:
        if palette[0].upper() == old_accent and out["accent_color"] != old_accent:
            palette[0] = out["accent_color"]
        fixed_palette: list[str] = []
        for idx, col in enumerate(palette[:6]):
            c = str(col).strip().upper()
            if not c.startswith("#"):
                c = "#" + c
            if len(c) != 7:
                continue
            if idx == 0:
                c = out["accent_color"]
            elif contrast_ratio(c, surface) < 2.2:
                c, _, _ = adjust_color_for_contrast(c, surface, min_ratio=2.8, prefer_light=prefer_light_fg)
            if c not in fixed_palette:
                fixed_palette.append(c)
        if fixed_palette:
            out["chart_palette"] = fixed_palette

    return out, fixes


def validate_variant(
    layout_or_archetype: str,
    proposed_variant: Optional[str],
    *,
    theme: Optional[dict[str, Any]] = None,
    creativity: str = "balanced",
    custom_variants: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Kiểm định biến thể (variant) do model đề xuất trong khung hệ thiết kế (SPEC 22):
    - Kiểm tra mức sáng tạo cho phép variant hay không.
    - Kiểm tra variant có hợp lệ với archetype/custom_variants, lưới 12 cột & tương phản WCAG.
    - Nếu không hợp lệ -> fallback an toàn về `default_variant` kèm lý do rõ ràng.
    """
    arch_id, layout = resolve_archetype_and_layout(layout_or_archetype)
    arch = ARCHETYPE_MAP[arch_id]
    default_v = arch["default_variant"]
    crea = resolve_creativity_level(creativity)

    resolved_theme = resolve_theme(theme or DEFAULT_THEME_ID)
    text_contrast = contrast_ratio(resolved_theme["text_color"], resolved_theme["bg_color"])
    surface_contrast = contrast_ratio(resolved_theme["text_color"], resolved_theme["surface_color"])
    contrast_ok = text_contrast >= 4.5 and surface_contrast >= 4.5

    raw_v = (proposed_variant or "").strip().lower()
    if not raw_v or raw_v == default_v:
        return {
            "archetype": arch_id,
            "layout": layout,
            "variant": default_v,
            "accepted": True,
            "fallback": False,
            "contrast_ratio": min(text_contrast, surface_contrast),
            "contrast_ok": contrast_ok,
            "reason": "Sử dụng biến thể chuẩn của hệ thiết kế.",
        }

    if not crea["allow_variants"]:
        return {
            "archetype": arch_id,
            "layout": layout,
            "variant": default_v,
            "accepted": False,
            "fallback": True,
            "contrast_ratio": min(text_contrast, surface_contrast),
            "contrast_ok": contrast_ok,
            "reason": f"Chế độ '{crea['label']}' khóa biến thể '{raw_v}' về mặc định '{default_v}'.",
        }

    allowed = set(arch["variants"])
    if isinstance(custom_variants, dict):
        for k, vspec in custom_variants.items():
            if isinstance(vspec, dict) and vspec.get("layout") == layout:
                allowed.add(k.lower())

    if raw_v in allowed and contrast_ok:
        return {
            "archetype": arch_id,
            "layout": layout,
            "variant": raw_v,
            "accepted": True,
            "fallback": False,
            "contrast_ratio": min(text_contrast, surface_contrast),
            "contrast_ok": contrast_ok,
            "reason": f"Biến thể '{raw_v}' đạt kiểm định lưới 12 cột & tương phản ({min(text_contrast, surface_contrast)}:1).",
        }

    reason = (
        f"Tỷ lệ tương phản màu thấp ({min(text_contrast, surface_contrast)}:1 < 4.5:1)"
        if not contrast_ok
        else f"Biến thể '{raw_v}' không thuộc tập hợp lệ {sorted(allowed)} của '{arch_id}'"
    )
    return {
        "archetype": arch_id,
        "layout": layout,
        "variant": default_v,
        "accepted": False,
        "fallback": True,
        "contrast_ratio": min(text_contrast, surface_contrast),
        "contrast_ok": contrast_ok,
        "reason": f"{reason} — đã fallback an toàn về '{default_v}'.",
    }


def _custom_design_dir() -> Path:
    d = get_config_dir() / "design_system"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_custom_themes_dir(storage_dir: Optional[Path] = None) -> Path:
    root = Path(storage_dir) if storage_dir is not None else (_custom_design_dir() / "themes")
    root.mkdir(parents=True, exist_ok=True)
    return root


def _sanitize_theme_id(raw_id: str, *, avoid_builtin: bool = False) -> str:
    cleaned = "".join(c if (c.isalnum() or c in "-_") else "_" for c in (raw_id or "").strip().lower())
    cleaned = cleaned.strip("_-")[:48] or "custom_theme"
    if avoid_builtin and (cleaned in THEME_PRESETS or cleaned in _THEME_ALIASES):
        cleaned = f"custom_{cleaned}"[:48]
    return cleaned


def export_theme_json(theme: Any) -> str:
    """Xuất theme chuẩn `theme.json` tách biệt khỏi layout (SPEC 14 & 16 + mở rộng PPTX Custom Theme)."""
    resolved = resolve_theme(theme)
    raw = theme if isinstance(theme, dict) else {}

    corner_radius = resolved.get("corner_radius", raw.get("corner_radius", 6))
    try:
        corner_radius = max(0, min(16, int(corner_radius)))
    except (TypeError, ValueError):
        corner_radius = 6

    title_font_size = resolved.get("title_font_size", raw.get("title_font_size", 21))
    try:
        title_font_size = max(14, min(32, int(title_font_size)))
    except (TypeError, ValueError):
        title_font_size = 21

    title_font_family = str(
        resolved.get("title_font_family") or raw.get("title_font_family") or resolved["font_family"]
    ).strip() or resolved["font_family"]

    footer_pos = str(resolved.get("footer_position") or raw.get("footer_position") or "").strip().lower()
    if footer_pos not in VALID_FOOTER_POSITIONS:
        footer_pos = ""
    logo_pos = str(resolved.get("logo_position") or raw.get("logo_position") or "").strip().lower()
    if logo_pos not in VALID_LOGO_POSITIONS:
        logo_pos = ""

    payload: dict[str, Any] = {
        "schema": "industrial-report-studio.theme.v2",
        "id": resolved["id"],
        "name": resolved.get("name", resolved["id"]),
        "category": resolved.get("category", ""),
        "best_for": resolved.get("best_for", ""),
        "tagline": resolved.get("tagline", ""),
        "is_light": bool(resolved.get("is_light", False)),
        "design_language": str(resolved.get("design_language") or "editorial"),
        "colors": {
            "bg": resolved["bg_color"],
            "bg_gradient_end": resolved.get("bg_gradient_end", resolved["bg_color"]),
            "surface": resolved["surface_color"],
            "surface_alt": resolved["surface_alt_color"],
            "surface_alpha": float(resolved.get("surface_alpha", 1.0)),
            "border": resolved["border_color"],
            "text": resolved["text_color"],
            "muted": resolved["muted_color"],
            "accent": resolved["accent_color"],
            "accent_secondary": resolved.get("accent_secondary", resolved["accent_color"]),
            "chart_palette": list(resolved.get("chart_palette") or []),
        },
        "typography": {
            "font_family": resolved["font_family"],
            "title_font_family": title_font_family,
            "mono_font": resolved["mono_font"],
            "base_font_size": int(resolved.get("base_font_size", 13)),
            "title_font_size": title_font_size,
            "type_scale": dict(resolved.get("type_scale") or {}),
        },
        "layout": {
            "corner_radius": corner_radius,
            "spacing": dict(resolved.get("spacing") or {}),
            "slide_size": str(resolved.get("slide_size") or raw.get("slide_size") or ""),
            "slide_width_inches": resolved.get("slide_width_inches") or raw.get("slide_width_inches"),
            "slide_height_inches": resolved.get("slide_height_inches") or raw.get("slide_height_inches"),
            "footer_position": footer_pos,
            "logo_position": logo_pos,
        },
        "styles": {
            "cover_style": str(resolved.get("cover_style") or ""),
            "section_style": str(resolved.get("section_style") or ""),
            "kpi_style": str(resolved.get("kpi_style") or ""),
            "chart_style": str(resolved.get("chart_style") or ""),
            "table_style_variant": str(resolved.get("table_style_variant") or ""),
            "process_style": str(resolved.get("process_style") or ""),
            "conclusion_style": str(resolved.get("conclusion_style") or ""),
            "motif": str(resolved.get("motif") or ""),
        },
        "grid": {"columns": 12, "safe_margin_inches": 0.55, "gutter_inches": 0.16},
        "meta": {
            "source_kind": str(resolved.get("source_kind") or raw.get("source_kind") or "custom"),
            "source_filename": str(resolved.get("source_filename") or raw.get("source_filename") or ""),
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def import_theme_json(raw_json: str) -> dict[str, Any]:
    """Nhập và kiểm định `theme.json` thành dict theme dùng trực tiếp trong app/renderer."""
    data = json.loads(raw_json)
    if not isinstance(data, dict):
        raise ValueError("File theme.json phải là một đối tượng JSON.")

    colors = data.get("colors") if isinstance(data.get("colors"), dict) else {}
    typo = data.get("typography") if isinstance(data.get("typography"), dict) else {}
    layout_cfg = data.get("layout") if isinstance(data.get("layout"), dict) else {}
    styles_cfg = data.get("styles") if isinstance(data.get("styles"), dict) else {}
    meta_cfg = data.get("meta") if isinstance(data.get("meta"), dict) else {}

    def _pick_hex(nested_key: str, flat_key: str, fallback: str) -> str:
        val = str(colors.get(nested_key) or data.get(flat_key) or fallback).strip()
        if not val.startswith("#"):
            val = "#" + val
        if len(val) != 7:
            return fallback
        try:
            int(val[1:], 16)
            return val.upper()
        except ValueError:
            return fallback

    bg = _pick_hex("bg", "bg_color", "#1B2027")
    is_light = data.get("is_light")
    if is_light is None:
        is_light = relative_luminance(bg) > 0.42

    theme_id = str(data.get("id") or "custom-theme").strip() or "custom-theme"
    font_family = safe_font_name(str(typo.get("font_family") or data.get("font_family") or "Calibri").strip())
    title_font_family = safe_font_name(
        str(typo.get("title_font_family") or data.get("title_font_family") or font_family).strip())

    try:
        base_font_size = max(10, min(18, int(typo.get("base_font_size") or data.get("base_font_size") or 13)))
    except (TypeError, ValueError):
        base_font_size = 13

    try:
        title_font_size = max(14, min(32, int(typo.get("title_font_size") or data.get("title_font_size") or 21)))
    except (TypeError, ValueError):
        title_font_size = 21

    raw_cr = layout_cfg.get("corner_radius") if "corner_radius" in layout_cfg else data.get("corner_radius", 6)
    try:
        corner_radius = max(0, min(16, int(raw_cr)))
    except (TypeError, ValueError):
        corner_radius = 6

    footer_pos = str(layout_cfg.get("footer_position") or data.get("footer_position") or "").strip().lower()
    if footer_pos not in VALID_FOOTER_POSITIONS:
        footer_pos = ""
    logo_pos = str(layout_cfg.get("logo_position") or data.get("logo_position") or "").strip().lower()
    if logo_pos not in VALID_LOGO_POSITIONS:
        logo_pos = ""

    raw_palette = colors.get("chart_palette") or data.get("chart_palette") or []
    clean_palette: list[str] = []
    for c in raw_palette:
        if isinstance(c, str):
            s = c.strip()
            if not s.startswith("#"):
                s = "#" + s
            if len(s) == 7:
                try:
                    int(s[1:], 16)
                    clean_palette.append(s.upper())
                except ValueError:
                    pass

    accent = _pick_hex("accent", "accent_color", "#F07822")
    if not clean_palette:
        clean_palette = [accent, "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"]

    result: dict[str, Any] = {
        "id": theme_id,
        "name": str(data.get("name") or theme_id).strip(),
        "category": str(data.get("category") or "").strip(),
        "best_for": str(data.get("best_for") or "").strip(),
        "tagline": str(data.get("tagline") or "Theme nhập từ theme.json").strip(),
        "is_light": bool(is_light),
        "design_language": str(data.get("design_language") or ("editorial" if is_light else "data_journalism")).strip(),
        "bg_color": bg,
        "bg_gradient_end": _pick_hex("bg_gradient_end", "bg_gradient_end", bg),
        "surface_color": _pick_hex("surface", "surface_color", "#FFFFFF" if is_light else "#232A33"),
        "surface_alt_color": _pick_hex("surface_alt", "surface_alt_color", "#E6ECF2" if is_light else "#2B3440"),
        "surface_alpha": max(0.25, min(1.0, float(colors.get("surface_alpha", data.get("surface_alpha", 1.0)) or 1.0))),
        "border_color": _pick_hex("border", "border_color", "#C2CCD6" if is_light else "#3B4654"),
        "text_color": _pick_hex("text", "text_color", "#1B232C" if is_light else "#E6EDF3"),
        "muted_color": _pick_hex("muted", "muted_color", "#52606F" if is_light else "#9BA7B4"),
        "accent_color": accent,
        "accent_secondary": _pick_hex("accent_secondary", "accent_secondary", clean_palette[1] if len(clean_palette) > 1 else accent),
        "chart_palette": clean_palette,
        "font_family": font_family,
        "title_font_family": title_font_family,
        "mono_font": safe_font_name(str(typo.get("mono_font") or data.get("mono_font") or "Consolas").strip(), "mono"),
        "base_font_size": base_font_size,
        "title_font_size": title_font_size,
        "corner_radius": corner_radius,
        "footer_position": footer_pos,
        "logo_position": logo_pos,
        "source_kind": str(meta_cfg.get("source_kind") or data.get("source_kind") or "custom"),
        "source_filename": str(meta_cfg.get("source_filename") or data.get("source_filename") or ""),
    }
    if isinstance(typo.get("type_scale"), dict) and typo["type_scale"]:
        result["type_scale"] = copy.deepcopy(typo["type_scale"])
    elif isinstance(data.get("type_scale"), dict) and data["type_scale"]:
        result["type_scale"] = copy.deepcopy(data["type_scale"])
    if isinstance(layout_cfg.get("spacing"), dict) and layout_cfg["spacing"]:
        result["spacing"] = copy.deepcopy(layout_cfg["spacing"])
    elif isinstance(data.get("spacing"), dict) and data["spacing"]:
        result["spacing"] = copy.deepcopy(data["spacing"])
    for skey in (
        "cover_style",
        "section_style",
        "kpi_style",
        "chart_style",
        "table_style_variant",
        "process_style",
        "conclusion_style",
        "motif",
    ):
        sval = str(styles_cfg.get(skey) or data.get(skey) or "").strip()
        if sval:
            result[skey] = sval

    slide_size = str(layout_cfg.get("slide_size") or data.get("slide_size") or "").strip()
    if slide_size:
        result["slide_size"] = slide_size
    for dim_key in ("slide_width_inches", "slide_height_inches"):
        val = layout_cfg.get(dim_key) if dim_key in layout_cfg else data.get(dim_key)
        if val is not None:
            try:
                result[dim_key] = round(float(val), 3)
            except (TypeError, ValueError):
                pass

    return result


def get_custom_theme(theme_id: str, *, storage_dir: Optional[Path] = None) -> Optional[dict[str, Any]]:
    """Đọc 1 theme tùy chỉnh theo id từ thư mục dữ liệu người dùng ngoài repo."""
    safe_id = _sanitize_theme_id(theme_id, avoid_builtin=False)
    root = get_custom_themes_dir(storage_dir)
    path = root / f"{safe_id}.theme.json"
    if not path.exists() or not path.is_file():
        return None
    try:
        loaded = import_theme_json(path.read_text(encoding="utf-8"))
        loaded["id"] = safe_id
        loaded["custom"] = True
        return loaded
    except Exception:
        return None


def save_custom_theme(
    theme: dict[str, Any],
    *,
    storage_dir: Optional[Path] = None,
    auto_fix_contrast: bool = True,
) -> dict[str, Any]:
    """Lưu theme tùy biến (từ PPTX / Style Reference / nhập JSON) ra ngoài repo để dùng lại (SPEC 16 & 22)."""
    norm = import_theme_json(export_theme_json(theme))
    if auto_fix_contrast:
        norm, _fixes = ensure_theme_wcag_contrast(norm)
    root = get_custom_themes_dir(storage_dir)
    safe_id = _sanitize_theme_id(norm["id"], avoid_builtin=True)
    norm["id"] = safe_id
    norm["custom"] = True
    path = root / f"{safe_id}.theme.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(export_theme_json(norm), encoding="utf-8")
    tmp.replace(path)
    return norm


def delete_custom_theme(theme_id: str, *, storage_dir: Optional[Path] = None) -> bool:
    """Xóa 1 theme tùy chỉnh (không bao giờ xóa theme tích hợp)."""
    cleaned = (theme_id or "").strip()
    if not cleaned or cleaned in THEME_PRESETS or cleaned in _THEME_ALIASES:
        return False
    safe_id = _sanitize_theme_id(cleaned, avoid_builtin=False)
    root = get_custom_themes_dir(storage_dir)
    path = root / f"{safe_id}.theme.json"
    if not path.exists():
        return False
    try:
        path.unlink()
        return True
    except OSError:
        return False


def duplicate_custom_theme(
    theme_id: str,
    *,
    new_name: str = "",
    storage_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Nhân bản một theme (tùy chỉnh hoặc tích hợp) thành bản sao mới trong thư viện tùy chỉnh."""
    src = get_custom_theme(theme_id, storage_dir=storage_dir)
    if src is None:
        mapped_id = _THEME_ALIASES.get(theme_id, theme_id)
        if mapped_id in THEME_PRESETS:
            src = copy.deepcopy(THEME_PRESETS[mapped_id])
        else:
            raise FileNotFoundError(f"Không tìm thấy theme '{theme_id}' để nhân bản.")

    root = get_custom_themes_dir(storage_dir)
    base_id = _sanitize_theme_id(src["id"], avoid_builtin=True)
    cand_id = f"{base_id[:40]}_copy"
    suffix = 2
    while (root / f"{cand_id}.theme.json").exists() or cand_id in THEME_PRESETS:
        cand_id = f"{base_id[:38]}_copy{suffix}"
        suffix += 1

    cloned = copy.deepcopy(src)
    cloned["id"] = cand_id
    cloned["name"] = (new_name or "").strip() or f"{src.get('name', src['id'])} (Bản sao)"
    cloned["custom"] = True
    return save_custom_theme(cloned, storage_dir=storage_dir, auto_fix_contrast=False)


def list_custom_themes(*, storage_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    """Trả về danh sách các theme tùy chỉnh người dùng đã lưu."""
    items: list[dict[str, Any]] = []
    root = get_custom_themes_dir(storage_dir)
    if root.exists():
        for f in sorted(root.glob("*.theme.json")):
            try:
                loaded = import_theme_json(f.read_text(encoding="utf-8"))
                loaded["custom"] = True
                items.append(loaded)
            except Exception:
                continue
    return items


def list_all_themes(*, storage_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    """Trả về toàn bộ theme tích hợp + theme tùy biến người dùng đã lưu."""
    items = []
    for t in THEME_PRESETS.values():
        c = copy.deepcopy(t)
        c["custom"] = False
        c.setdefault("corner_radius", 5)
        c.setdefault("title_font_size", 22)
        c.setdefault("title_font_family", c["font_family"])
        c.setdefault("best_for", c.get("tagline", ""))
        c.setdefault("category", "Sáng · Doanh nghiệp" if c.get("is_light") else "Tối · Trình chiếu")
        items.append(c)
    items.extend(list_custom_themes(storage_dir=storage_dir))
    return items


def save_custom_variant(
    name: str,
    layout: str,
    spec: dict[str, Any],
    *,
    storage_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Lưu biến thể bố cục đã kiểm định thành preset tái sử dụng (SPEC 22)."""
    arch_id, norm_layout = resolve_archetype_and_layout(layout)
    safe_name = "".join(c if (c.isalnum() or c in "-_") else "_" for c in (name or "").strip().lower())[:40]
    if not safe_name:
        raise ValueError("Tên variant không được trống.")
    root = storage_dir or (_custom_design_dir() / "variants")
    root.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": safe_name,
        "archetype": arch_id,
        "layout": norm_layout,
        "spec": copy.deepcopy(spec or {}),
    }
    (root / f"{safe_name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def list_custom_variants(*, storage_dir: Optional[Path] = None) -> dict[str, dict[str, Any]]:
    root = storage_dir or (_custom_design_dir() / "variants")
    out: dict[str, dict[str, Any]] = {}
    if root.exists():
        for f in sorted(root.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("name"):
                    out[str(data["name"]).lower()] = data
            except Exception:
                continue
    return out
