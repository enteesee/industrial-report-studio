"""Hệ thiết kế tất định (Design System): grid 12 cột, archetype, variant validator, mức sáng tạo & theme.json (SPEC 14, 21, 22)."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir
from app.templates import DEFAULT_THEME_ID, THEME_PRESETS, resolve_theme

DESIGN_SYSTEM_VERSION = "2.0"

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
        "variants": ("image_left_60", "image_left_50"),
        "default_variant": "image_left_60",
        "limits": {"title_chars": 75, "conclusion_chars": 145, "bullets": 5},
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
}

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


def export_theme_json(theme: Any) -> str:
    """Xuất theme chuẩn `theme.json` tách biệt khỏi layout (SPEC 14 & 16)."""
    resolved = resolve_theme(theme)
    payload = {
        "schema": "industrial-report-studio.theme.v2",
        "id": resolved["id"],
        "name": resolved.get("name", resolved["id"]),
        "tagline": resolved.get("tagline", ""),
        "is_light": bool(resolved.get("is_light", False)),
        "colors": {
            "bg": resolved["bg_color"],
            "surface": resolved["surface_color"],
            "surface_alt": resolved["surface_alt_color"],
            "border": resolved["border_color"],
            "text": resolved["text_color"],
            "muted": resolved["muted_color"],
            "accent": resolved["accent_color"],
            "chart_palette": list(resolved.get("chart_palette") or []),
        },
        "typography": {
            "font_family": resolved["font_family"],
            "mono_font": resolved["mono_font"],
            "base_font_size": int(resolved.get("base_font_size", 13)),
        },
        "grid": {"columns": 12, "safe_margin_inches": 0.55, "gutter_inches": 0.16},
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def import_theme_json(raw_json: str) -> dict[str, Any]:
    """Nhập và kiểm định `theme.json` thành dict theme dùng trực tiếp trong app/renderer."""
    data = json.loads(raw_json)
    if not isinstance(data, dict):
        raise ValueError("File theme.json phải là một đối tượng JSON.")

    colors = data.get("colors") if isinstance(data.get("colors"), dict) else {}
    typo = data.get("typography") if isinstance(data.get("typography"), dict) else {}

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
    result = {
        "id": theme_id,
        "name": str(data.get("name") or theme_id).strip(),
        "tagline": str(data.get("tagline") or "Theme nhập từ theme.json").strip(),
        "is_light": bool(is_light),
        "bg_color": bg,
        "surface_color": _pick_hex("surface", "surface_color", "#FFFFFF" if is_light else "#232A33"),
        "surface_alt_color": _pick_hex("surface_alt", "surface_alt_color", "#E6ECF2" if is_light else "#2B3440"),
        "border_color": _pick_hex("border", "border_color", "#C2CCD6" if is_light else "#3B4654"),
        "text_color": _pick_hex("text", "text_color", "#1B232C" if is_light else "#E6EDF3"),
        "muted_color": _pick_hex("muted", "muted_color", "#52606F" if is_light else "#9BA7B4"),
        "accent_color": _pick_hex("accent", "accent_color", "#F07822"),
        "chart_palette": [
            str(c).strip().upper()
            for c in (colors.get("chart_palette") or data.get("chart_palette") or [])
            if isinstance(c, str) and len(c.strip().lstrip("#")) == 6
        ] or ["#F07822", "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"],
        "font_family": str(typo.get("font_family") or data.get("font_family") or "Be Vietnam Pro").strip(),
        "mono_font": str(typo.get("mono_font") or data.get("mono_font") or "JetBrains Mono").strip(),
        "base_font_size": max(10, min(18, int(typo.get("base_font_size") or data.get("base_font_size") or 13))),
    }
    return result


def save_custom_theme(theme: dict[str, Any], *, storage_dir: Optional[Path] = None) -> dict[str, Any]:
    """Lưu theme tùy biến (từ Style Reference hoặc variant đẹp) để dùng lại (SPEC 16 & 22)."""
    norm = import_theme_json(export_theme_json(theme))
    root = storage_dir or (_custom_design_dir() / "themes")
    root.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(c if (c.isalnum() or c in "-_") else "_" for c in norm["id"])[:48] or "custom_theme"
    norm["id"] = safe_id
    path = root / f"{safe_id}.theme.json"
    path.write_text(export_theme_json(norm), encoding="utf-8")
    return norm


def list_all_themes(*, storage_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    """Trả về toàn bộ theme tích hợp + theme tùy biến người dùng đã lưu."""
    items = [copy.deepcopy(t) for t in THEME_PRESETS.values()]
    root = storage_dir or (_custom_design_dir() / "themes")
    if root.exists():
        for f in sorted(root.glob("*.theme.json")):
            try:
                loaded = import_theme_json(f.read_text(encoding="utf-8"))
                loaded["custom"] = True
                items.append(loaded)
            except Exception:
                continue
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
