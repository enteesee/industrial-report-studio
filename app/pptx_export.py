"""Xuất PPTX native editable (python-pptx==1.0.2, 13 layout, đa kích thước) & ZIP thuần RAM không ghi .pptx xuống đĩa."""

from __future__ import annotations

import html
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from app.code_context import format_code_block_for_slide
from app.design_system import Grid12
from app.settings import ReportSettings
from app.source_registry import build_source_manifest_entries
from app.templates import apply_settings_to_theme, resolve_theme

SLIDE_WIDTH = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)

RAG_COLORS = {
    "green": ("#22C55E", "ĐẠT"),
    "amber": ("#EAB308", "CẢNH BÁO"),
    "red": ("#EF4444", "NGUY CƠ"),
}

RAG_COLORS_LIGHT = {
    "green": ("#147236", "ĐẠT"),
    "amber": ("#8C5200", "CẢNH BÁO"),
    "red": ("#B91C1C", "NGUY CƠ"),
}


def _rag_style(rag: Any, is_light: bool = False) -> tuple[str, str]:
    table = RAG_COLORS_LIGHT if is_light else RAG_COLORS
    return table.get(str(rag or "amber").lower(), table["amber"])

CHART_SERIES_PALETTE = [
    "#F07822",
    "#5B8DEF",
    "#2EB872",
    "#E5B43B",
    "#8B9CB3",
]


def _render_native_sparkline_bars(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    points: list[Any],
    *,
    bar_rgb: RGBColor,
    bg_rgb: RGBColor,
    border_rgb: RGBColor,
) -> None:
    """Vẽ biểu đồ xu hướng sparkline bằng native PPTX shapes (chỉnh sửa được trong PowerPoint)."""
    _add_rect(slide, left, top, width, height, fill_rgb=bg_rgb, border_rgb=border_rgb, border_pt=0.5)
    vals: list[float] = []
    for p in points[:8]:
        try:
            vals.append(float(p))
        except (TypeError, ValueError):
            continue
    if len(vals) < 2:
        vals = [72.0, 75.0, 74.0, 78.0, 80.0]
    lo, hi = min(vals), max(vals)
    span = max(0.001, hi - lo)
    pad_x = 0.08
    pad_y = 0.06
    inner_w = max(0.2, width - 2 * pad_x)
    inner_h = max(0.15, height - 2 * pad_y)
    n = len(vals)
    gap = 0.04
    bar_w = max(0.06, (inner_w - gap * (n - 1)) / n)
    for idx, v in enumerate(vals):
        ratio = 0.22 + 0.78 * ((v - lo) / span)
        bh = max(0.06, inner_h * ratio)
        bx = left + pad_x + idx * (bar_w + gap)
        by = top + height - pad_y - bh
        _add_rect(slide, bx, by, bar_w, bh, fill_rgb=bar_rgb, border_rgb=None)


def _render_native_progress_bar(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    progress_pct: float,
    *,
    fill_rgb: RGBColor,
    track_rgb: RGBColor,
) -> None:
    pct = max(4.0, min(100.0, float(progress_pct)))
    _add_rect(slide, left, top, width, height, fill_rgb=track_rgb, border_rgb=None)
    _add_rect(slide, left, top, width * (pct / 100.0), height, fill_rgb=fill_rgb, border_rgb=None)


def _render_insight_rail(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullets: list[str],
    theme: dict[str, Any],
) -> None:
    """Vẽ thanh nhận định bên phải gồm các thẻ đánh số gọn giàu bằng chứng (khớp SlidePreview.qml)."""
    surface_rgb = _hex_to_rgb(theme["surface_color"])
    surface_alt_rgb = _hex_to_rgb(theme["surface_alt_color"])
    border_rgb = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    font_name = theme["font_family"]
    mono_font = theme["mono_font"]

    _add_rect(slide, left, top, width, height, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75)
    _add_rect(slide, left + 0.14, top + 0.14, 0.05, 0.22, fill_rgb=accent_rgb)
    _add_textbox(
        slide, left + 0.24, top + 0.10, width - 0.36, 0.30,
        title.upper(), font_name=font_name, font_size=Pt(9.5), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
    )
    items = [str(b).strip() for b in (bullets or []) if str(b).strip()][:4]
    if not items:
        return
    card_top = top + 0.48
    gap = 0.10
    avail = max(1.0, height - 0.58)
    card_h = min(1.05, (avail - gap * (len(items) - 1)) / len(items))
    for i, item in enumerate(items):
        cy = card_top + i * (card_h + gap)
        _add_rect(slide, left + 0.12, cy, width - 0.24, card_h, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
        _add_rect(slide, left + 0.12, cy, 0.06, card_h, fill_rgb=accent_rgb)
        _add_textbox(
            slide, left + 0.22, cy + 0.04, 0.26, 0.24,
            f"{i + 1:02d}", font_name=mono_font, font_size=Pt(8.5), color=accent_rgb, bold=True,
        )
        _add_textbox(
            slide, left + 0.48, cy + 0.04, width - 0.66, card_h - 0.08,
            item[:145], font_name=font_name,
            font_size=_fit_font_size(item, 9.8, max_chars=95, min_pt=8.2),
            color=text_rgb,
        )


def _hex_to_rgb(hex_color: str, fallback: str = "#1C2128") -> RGBColor:
    cleaned = (hex_color or fallback).strip().lstrip("#")
    if len(cleaned) != 6:
        cleaned = fallback.lstrip("#")
    try:
        return RGBColor(int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        fb = fallback.lstrip("#")
        return RGBColor(int(fb[0:2], 16), int(fb[2:4], 16), int(fb[4:6], 16))


def _fit_font_size(text: str, base_pt: float, max_chars: int, min_pt: float = 9.0) -> Pt:
    """Tự giảm cỡ chữ khi văn bản dài để tránh tràn khung."""
    length = len(text or "")
    if length <= max_chars:
        return Pt(base_pt)
    ratio = max_chars / max(1, length)
    scaled = max(min_pt, base_pt * (0.62 + 0.38 * ratio))
    return Pt(round(scaled, 1))


def _set_slide_background(slide: Any, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill_rgb: Optional[RGBColor] = None,
    border_rgb: Optional[RGBColor] = None,
    border_pt: float = 0.75,
    shape_type: Any = MSO_SHAPE.RECTANGLE,
    corner_radius: int = 0,
) -> Any:
    effective_shape = shape_type
    use_round = (
        shape_type == MSO_SHAPE.RECTANGLE
        and int(corner_radius or 0) >= 4
        and width >= 0.45
        and height >= 0.35
    )
    if use_round:
        effective_shape = MSO_SHAPE.ROUNDED_RECTANGLE

    shape = slide.shapes.add_shape(
        effective_shape,
        Inches(max(0.0, left)),
        Inches(max(0.0, top)),
        Inches(max(0.05, width)),
        Inches(max(0.02, height)),
    )
    if use_round:
        try:
            shape.adjustments[0] = max(0.02, min(0.18, float(corner_radius) / 140.0))
        except Exception:
            pass
    if fill_rgb is not None:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_rgb
    else:
        shape.fill.background()
    if border_rgb is not None:
        shape.line.color.rgb = border_rgb
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def _add_textbox(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    font_name: str,
    font_size: Pt,
    color: RGBColor,
    bold: bool = False,
    align: Any = PP_ALIGN.LEFT,
    valign: Any = MSO_ANCHOR.TOP,
) -> Any:
    tb = slide.shapes.add_textbox(
        Inches(max(0.0, left)),
        Inches(max(0.0, top)),
        Inches(max(0.1, width)),
        Inches(max(0.1, height)),
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = font_size
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def _add_bullets_box(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    bullets: list[str],
    *,
    font_name: str,
    base_pt: float,
    color: RGBColor,
    accent: RGBColor,
    max_items: int = 6,
) -> None:
    items = [str(b).strip() for b in (bullets or []) if str(b).strip()][:max_items]
    if not items:
        return
    tb = slide.shapes.add_textbox(
        Inches(max(0.0, left)),
        Inches(max(0.0, top)),
        Inches(max(0.2, width)),
        Inches(max(0.2, height)),
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.05)
    tf.margin_bottom = Inches(0.05)

    total_chars = sum(len(x) for x in items)
    font_pt = _fit_font_size(" " * total_chars, base_pt, max_chars=420, min_pt=9.5)

    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(5)
        p.line_spacing = 1.14
        r_mark = p.add_run()
        r_mark.text = "▪ "
        r_mark.font.name = font_name
        r_mark.font.size = font_pt
        r_mark.font.bold = True
        r_mark.font.color.rgb = accent

        r_txt = p.add_run()
        r_txt.text = item[:190]
        r_txt.font.name = font_name
        r_txt.font.size = font_pt
        r_txt.font.color.rgb = color


def _add_rag_chip(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    rag: str,
    *,
    font_name: str,
    is_light: bool = False,
) -> None:
    rag_hex, rag_label = _rag_style(rag, is_light=is_light)
    chip = _add_rect(
        slide,
        left,
        top,
        width,
        height,
        fill_rgb=_hex_to_rgb(rag_hex),
        border_rgb=None,
    )
    tf = chip.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = rag_label
    run.font.name = font_name
    run.font.size = Pt(8.5)
    run.font.bold = True
    run.font.color.rgb = RGBColor(255, 255, 255)


def _try_add_logo(
    slide: Any,
    logo_path: str,
    left: float,
    top: float,
    max_height: float,
) -> bool:
    if not logo_path:
        return False
    p = Path(logo_path)
    if not p.exists() or not p.is_file():
        return False
    try:
        slide.shapes.add_picture(str(p), Inches(left), Inches(top), height=Inches(max_height))
        return True
    except Exception:
        return False


def _add_header_and_footer(
    slide: Any,
    slide_data: dict[str, Any],
    slide_number: int,
    total_slides: int,
    theme: dict[str, Any],
    report_title: str,
    slide_w: float,
    slide_h: float,
    settings: ReportSettings,
) -> tuple[float, float]:
    """Vẽ thanh đầu trang + chân trang theo kích thước slide thực tế; trả về (content_top, content_bottom)."""
    font_name = theme["font_family"]
    title_font = str(theme.get("title_font_family") or font_name)
    title_base_pt = float(theme.get("title_font_size") or 21)
    card_radius = int(theme.get("corner_radius") or 0)
    footer_pos = str(theme.get("footer_position") or "bottom-left").lower()
    logo_pos = str(theme.get("logo_position") or "").lower()
    mono_font = theme["mono_font"]
    surface = _hex_to_rgb(theme["surface_color"])
    border = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    muted_rgb = _hex_to_rgb(theme["muted_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])

    m = max(0.3, min(1.0, settings.margin_inches))
    cw = slide_w - 2 * m

    # Dải nhấn mảnh trên cùng
    _add_rect(slide, 0.0, 0.0, slide_w, 0.07, fill_rgb=accent_rgb)

    y = 0.14
    # Logo ở góc trên nếu theme chỉ định top-left / top-right
    title_left_offset = 0.0
    if settings.logo_path and logo_pos == "top-left":
        if _try_add_logo(slide, settings.logo_path, m, y + 0.04, 0.36):
            title_left_offset = 0.85
    elif settings.logo_path and logo_pos == "top-right":
        _try_add_logo(slide, settings.logo_path, m + cw - 1.2, y + 0.04, 0.36)

    # Header tùy chọn (công ty / nhãn bảo mật / chữ header)
    if settings.header_enabled and (settings.header_text or settings.company_name or settings.confidentiality_label):
        hdr_parts = [
            p
            for p in (settings.company_name, settings.header_text, settings.confidentiality_label)
            if p
        ]
        _add_textbox(
            slide,
            m + title_left_offset,
            y,
            max(1.8, cw - 1.4 - title_left_offset),
            0.22,
            "  |  ".join(hdr_parts)[:110],
            font_name=mono_font,
            font_size=Pt(8.0),
            color=muted_rgb,
        )
        y += 0.22

    # Tiêu đề slide
    title_txt = str(slide_data.get("title") or f"Slide {slide_number}").strip()
    title_w = max(2.0, cw - 1.35 - title_left_offset)
    eff_title_pt = title_base_pt if slide_w >= 11 else max(15.0, title_base_pt - 3.0)
    _add_textbox(
        slide,
        m + title_left_offset,
        y,
        title_w,
        0.52,
        title_txt[:115],
        font_name=title_font,
        font_size=_fit_font_size(title_txt, eff_title_pt, max_chars=54, min_pt=14.0),
        color=text_rgb,
        bold=True,
    )

    layout_tag = str(slide_data.get("layout") or "").upper()
    if logo_pos != "top-right" or not settings.logo_path:
        _add_textbox(
            slide,
            m + cw - 1.3,
            y + 0.05,
            1.3,
            0.34,
            layout_tag,
            font_name=mono_font,
            font_size=Pt(8.5),
            color=muted_rgb,
            bold=True,
            align=PP_ALIGN.RIGHT,
        )

    y += 0.54
    _add_rect(slide, m, y, cw, 0.015, fill_rgb=border)
    y += 0.12

    conclusion = str(slide_data.get("conclusion") or "").strip()
    if conclusion:
        conc_h = 0.58 if slide_w >= 10 else 0.68
        _add_rect(
            slide,
            m,
            y,
            cw,
            conc_h,
            fill_rgb=surface,
            border_rgb=border,
            border_pt=0.75,
            corner_radius=card_radius,
        )
        _add_rect(slide, m, y, 0.08, conc_h, fill_rgb=accent_rgb)
        _add_textbox(
            slide,
            m + 0.16,
            y + 0.03,
            cw - 0.24,
            conc_h - 0.06,
            conclusion[:200],
            font_name=font_name,
            font_size=_fit_font_size(conclusion, 12.0, max_chars=115, min_pt=9.5),
            color=text_rgb,
            valign=MSO_ANCHOR.MIDDLE,
        )
        y += conc_h + 0.14

    # Footer chuẩn theo setting & footer_position của theme
    footer_h = 0.44 if settings.footer_enabled else 0.22
    content_bottom = slide_h - footer_h - 0.14

    if settings.footer_enabled:
        line_y = slide_h - 0.46
        _add_rect(slide, m, line_y, cw, 0.015, fill_rgb=border)

        left_parts: list[str] = []
        if settings.footer_text:
            left_parts.append(settings.footer_text)
        source_txt = str(slide_data.get("source") or report_title or "Industrial Report Studio").strip()
        if source_txt:
            left_parts.append(source_txt)
        if settings.show_date:
            left_parts.append(settings.date_text or datetime.now().strftime("%Y-%m-%d"))
        if settings.confidentiality_label and not settings.header_enabled:
            left_parts.append(settings.confidentiality_label)

        logo_offset = 0.0
        if settings.logo_path and logo_pos in ("", "bottom-left"):
            if _try_add_logo(slide, settings.logo_path, m, line_y + 0.06, 0.26):
                logo_offset = 0.72
        elif settings.logo_path and logo_pos == "bottom-right":
            _try_add_logo(slide, settings.logo_path, m + cw - 0.78, line_y + 0.06, 0.26)

        footer_align = (
            PP_ALIGN.CENTER
            if footer_pos == "bottom-center"
            else (PP_ALIGN.RIGHT if footer_pos == "bottom-right" else PP_ALIGN.LEFT)
        )
        footer_text_str = "  •  ".join(left_parts)[:145]
        if footer_pos == "bottom-right":
            if settings.show_page_numbers:
                _add_textbox(
                    slide,
                    m + logo_offset,
                    line_y + 0.04,
                    1.5,
                    0.32,
                    f"{slide_number:02d} / {total_slides:02d}",
                    font_name=mono_font,
                    font_size=Pt(9.0),
                    color=muted_rgb,
                    bold=True,
                    align=PP_ALIGN.LEFT,
                )
            _add_textbox(
                slide,
                m + 1.6 + logo_offset,
                line_y + 0.04,
                max(1.5, cw - 1.65 - logo_offset),
                0.32,
                footer_text_str,
                font_name=font_name,
                font_size=Pt(8.5),
                color=muted_rgb,
                align=PP_ALIGN.RIGHT,
            )
        else:
            _add_textbox(
                slide,
                m + logo_offset,
                line_y + 0.04,
                max(1.5, cw - 1.65 - logo_offset),
                0.32,
                footer_text_str,
                font_name=font_name,
                font_size=Pt(8.5),
                color=muted_rgb,
                align=footer_align,
            )
            if settings.show_page_numbers:
                _add_textbox(
                    slide,
                    m + cw - 1.5,
                    line_y + 0.04,
                    1.5,
                    0.32,
                    f"{slide_number:02d} / {total_slides:02d}",
                    font_name=mono_font,
                    font_size=Pt(9.0),
                    color=muted_rgb,
                    bold=True,
                    align=PP_ALIGN.RIGHT,
                )

    return y, content_bottom


def _render_native_table(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    theme: dict[str, Any],
    table_style: str = "striped",
    highlight_rows: Optional[list[int]] = None,
) -> None:
    if not headers:
        return
    max_cols = min(len(headers), 8)
    headers = headers[:max_cols]
    max_rows = min(len(rows), 12)
    rows = [r[:max_cols] for r in rows[:max_rows]]
    hl_set = set(highlight_rows or [])

    table_shape = slide.shapes.add_table(
        max_rows + 1,
        max_cols,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    tbl = table_shape.table

    surface = _hex_to_rgb(theme["surface_color"])
    surface_alt = _hex_to_rgb(theme["surface_alt_color"])
    hl_bg = _hex_to_rgb("#FEE2E2" if theme.get("is_light") else "#2C181C")
    text_rgb = _hex_to_rgb(theme["text_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    font_name = theme["font_family"]
    mono_font = theme["mono_font"]

    base_cell = 9.0 if table_style == "compact" else (10.5 if max_rows <= 6 and max_cols <= 6 else 9.0)
    cell_pt = Pt(base_cell)

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = surface_alt
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = str(h_text)[:45]
        run.font.name = font_name
        run.font.size = Pt(base_cell + 0.5)
        run.font.bold = True
        run.font.color.rgb = accent_rgb if c_idx == 0 else text_rgb

    for r_idx, row in enumerate(rows, start=1):
        has_red_status = any(str(c).strip().upper() in ("NGUY CƠ", "RED", "CRITICAL") for c in row)
        if (r_idx - 1) in hl_set or has_red_status:
            row_bg = hl_bg
        else:
            row_bg = surface if (table_style == "grid" or r_idx % 2 == 1) else surface_alt
        for c_idx in range(max_cols):
            val = str(row[c_idx] if c_idx < len(row) else "").strip()
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = row_bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]

            is_numeric = bool(val) and all(ch in "0123456789.,+-/%() hsp" for ch in val.lower()) and any(
                ch.isdigit() for ch in val
            )
            p.alignment = PP_ALIGN.RIGHT if is_numeric else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val[:60]
            run.font.name = mono_font if is_numeric else font_name
            run.font.size = cell_pt

            upper_val = val.upper()
            is_light = bool(theme.get("is_light"))
            if upper_val in ("NGUY CƠ", "RED", "ĐỎ", "CRITICAL"):
                run.font.color.rgb = _hex_to_rgb("#B91C1C" if is_light else "#F85149")
                run.font.bold = True
            elif upper_val in ("CẢNH BÁO", "AMBER", "VÀNG", "WARNING"):
                run.font.color.rgb = _hex_to_rgb("#8C5200" if is_light else "#D29922")
                run.font.bold = True
            elif upper_val in ("ĐẠT", "GREEN", "XANH", "OK"):
                run.font.color.rgb = _hex_to_rgb("#147236" if is_light else "#2EA043")
                run.font.bold = True
            else:
                run.font.color.rgb = text_rgb


def _render_native_chart(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    chart_spec: dict[str, Any],
    theme: dict[str, Any],
    default_chart_type: str = "column",
) -> None:
    categories = [str(c) for c in (chart_spec.get("categories") or [])]
    series_list = chart_spec.get("series") or []
    if not categories or not series_list:
        return

    ctype = str(chart_spec.get("type") or default_chart_type or "column").lower()
    chart_data = CategoryChartData()
    chart_data.categories = categories

    if ctype == "pie":
        first_s = series_list[0]
        vals = [max(0.0, float(v)) for v in (first_s.get("values") or [])[: len(categories)]]
        if len(vals) < len(categories):
            vals.extend([0.0] * (len(categories) - len(vals)))
        if sum(vals) <= 0:
            vals = [1.0] * len(categories)
        chart_data.add_series(str(first_s.get("name") or "Tỷ trọng"), vals)
        xl_type = XL_CHART_TYPE.PIE
    else:
        for s in series_list[:5]:
            vals = [float(v) for v in (s.get("values") or [])[: len(categories)]]
            if len(vals) < len(categories):
                vals.extend([0.0] * (len(categories) - len(vals)))
            chart_data.add_series(str(s.get("name") or "Chuỗi"), vals)
        xl_type = XL_CHART_TYPE.LINE_MARKERS if ctype == "line" else XL_CHART_TYPE.COLUMN_CLUSTERED

    chart_shape = slide.shapes.add_chart(
        xl_type,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
        chart_data,
    )
    chart = chart_shape.chart
    text_rgb = _hex_to_rgb(theme["text_color"])
    muted_rgb = _hex_to_rgb(theme["muted_color"])
    font_name = theme["font_family"]

    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.name = font_name
    chart.legend.font.size = Pt(9.5)
    chart.legend.font.color.rgb = text_rgb

    if chart_spec.get("title"):
        chart.has_title = True
        chart.chart_title.text_frame.text = str(chart_spec["title"])[:85]
        for p in chart.chart_title.text_frame.paragraphs:
            p.font.name = font_name
            p.font.size = Pt(11.5)
            p.font.bold = True
            p.font.color.rgb = text_rgb
    else:
        chart.has_title = False

    theme_pal = theme.get("chart_palette")
    palette = (
        list(theme_pal)
        if isinstance(theme_pal, list) and len(theme_pal) >= 3
        else ([theme["accent_color"]] + CHART_SERIES_PALETTE[1:])
    )
    if ctype == "pie":
        plot = chart.plots[0]
        plot.has_data_labels = True
        plot.data_labels.font.size = Pt(9.5)
        plot.data_labels.font.color.rgb = text_rgb
        series_0 = plot.series[0]
        for p_idx, point in enumerate(series_0.points):
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = _hex_to_rgb(palette[p_idx % len(palette)])
    else:
        for s_idx, series in enumerate(chart.series):
            color_rgb = _hex_to_rgb(palette[s_idx % len(palette)])
            if ctype == "line":
                series.format.line.color.rgb = color_rgb
                series.format.line.width = Pt(2.25)
            else:
                series.format.fill.solid()
                series.format.fill.fore_color.rgb = color_rgb
        try:
            plot = chart.plots[0]
            plot.has_data_labels = True
            plot.data_labels.font.name = theme["mono_font"]
            plot.data_labels.font.size = Pt(8.5)
            plot.data_labels.font.color.rgb = text_rgb
        except Exception:
            pass

        try:
            chart.category_axis.tick_labels.font.name = font_name
            chart.category_axis.tick_labels.font.size = Pt(9.5)
            chart.category_axis.tick_labels.font.color.rgb = text_rgb
            chart.value_axis.tick_labels.font.name = theme["mono_font"]
            chart.value_axis.tick_labels.font.size = Pt(9.0)
            chart.value_axis.tick_labels.font.color.rgb = muted_rgb
            chart.value_axis.has_major_gridlines = True
            chart.value_axis.major_gridlines.format.line.color.rgb = _hex_to_rgb(theme["border_color"])
            unit_lbl = str(chart_spec.get("unit") or "").strip()
            if unit_lbl:
                chart.value_axis.has_title = True
                chart.value_axis.axis_title.text_frame.text = f"Đơn vị: {unit_lbl}"
                for p in chart.value_axis.axis_title.text_frame.paragraphs:
                    p.font.name = font_name
                    p.font.size = Pt(8.5)
                    p.font.color.rgb = muted_rgb
        except Exception:
            pass


def _render_slide_content(
    slide: Any,
    slide_data: dict[str, Any],
    slide_number: int,
    total_slides: int,
    theme: dict[str, Any],
    report_title: str,
    report_subtitle: str,
    slide_w: float,
    slide_h: float,
    settings: ReportSettings,
) -> None:
    """Vẽ đầy đủ nội dung 1 slide theo 13 layout chuẩn công nghiệp, co giãn đúng kích thước slide."""
    bg_rgb = _hex_to_rgb(theme["bg_color"])
    surface_rgb = _hex_to_rgb(theme["surface_color"])
    surface_alt_rgb = _hex_to_rgb(theme["surface_alt_color"])
    border_rgb = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    muted_rgb = _hex_to_rgb(theme["muted_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    font_name = theme["font_family"]
    title_font = str(theme.get("title_font_family") or font_name)
    mono_font = theme["mono_font"]
    base_pt = float(theme.get("base_font_size", 13))
    card_radius = int(theme.get("corner_radius") or 0)

    m = max(0.3, min(1.0, settings.margin_inches))
    cw = slide_w - 2 * m

    _set_slide_background(slide, bg_rgb)
    layout = str(slide_data.get("layout") or "agenda").lower()

    if layout == "cover":
        _add_rect(slide, 0.0, 0.0, 0.22, slide_h, fill_rgb=accent_rgb)
        box_x = max(0.65, m + 0.15)
        box_w = slide_w - box_x - m
        box_y = slide_h * 0.13
        box_h = slide_h * 0.68

        _add_rect(
            slide, box_x, box_y, box_w, box_h,
            fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0, corner_radius=card_radius,
        )
        _add_rect(slide, box_x, box_y, box_w, 0.09, fill_rgb=accent_rgb)

        if settings.logo_path:
            _try_add_logo(slide, settings.logo_path, box_x + box_w - 1.65, box_y + 0.22, 0.55)

        badge_parts = ["INDUSTRIAL REPORT STUDIO"]
        if settings.company_name:
            badge_parts.append(settings.company_name.upper())
        if settings.confidentiality_label:
            badge_parts.append(settings.confidentiality_label.upper())

        _add_textbox(
            slide,
            box_x + 0.35,
            box_y + 0.28,
            box_w - 2.1,
            0.34,
            "  //  ".join(badge_parts),
            font_name=mono_font,
            font_size=Pt(9.5),
            color=accent_rgb,
            bold=True,
        )
        cover_title = str(slide_data.get("title") or report_title or "Báo cáo Công nghiệp")
        _add_textbox(
            slide,
            box_x + 0.35,
            box_y + 0.72,
            box_w - 0.7,
            box_h * 0.32,
            cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 32 if slide_w >= 11 else 26, max_chars=44, min_pt=19),
            color=text_rgb,
            bold=True,
        )
        sub_txt = str(slide_data.get("conclusion") or report_subtitle or "").strip()
        if sub_txt:
            _add_textbox(
                slide,
                box_x + 0.35,
                box_y + 0.72 + box_h * 0.34,
                box_w - 0.7,
                0.72,
                sub_txt,
                font_name=font_name,
                font_size=_fit_font_size(sub_txt, 14, max_chars=110, min_pt=10.5),
                color=muted_rgb,
            )

        meta_bullets = list(slide_data.get("bullets") or [])
        if settings.author_name:
            meta_bullets.append(f"Người lập: {settings.author_name}")
        if settings.show_date:
            meta_bullets.append(f"Ngày phát hành: {settings.date_text or datetime.now().strftime('%Y-%m-%d')}")
        if meta_bullets:
            _add_bullets_box(
                slide,
                box_x + 0.35,
                box_y + box_h * 0.62,
                box_w - 0.7,
                box_h * 0.34,
                meta_bullets,
                font_name=font_name,
                base_pt=11.5,
                color=text_rgb,
                accent=accent_rgb,
                max_items=4,
            )

        _add_textbox(
            slide,
            box_x,
            slide_h - 0.62,
            box_w - 1.6,
            0.36,
            str(slide_data.get("source") or settings.footer_text or "Industrial Report Studio"),
            font_name=font_name,
            font_size=Pt(9.0),
            color=muted_rgb,
        )
        if settings.show_page_numbers:
            _add_textbox(
                slide,
                box_x + box_w - 1.5,
                slide_h - 0.62,
                1.5,
                0.36,
                f"01 / {total_slides:02d}",
                font_name=mono_font,
                font_size=Pt(9.5),
                color=muted_rgb,
                bold=True,
                align=PP_ALIGN.RIGHT,
            )
    else:
        top, bottom = _add_header_and_footer(
            slide, slide_data, slide_number, total_slides, theme, report_title, slide_w, slide_h, settings
        )
        avail_h = max(1.8, bottom - top)
        is_portrait = slide_h > slide_w

        if layout == "kpi":
            kpis = (slide_data.get("kpis") or [])[:4]
            variant = str(slide_data.get("variant") or "cards_4").lower()
            if kpis:
                count = len(kpis)
                grid_h = avail_h * (0.70 if slide_data.get("bullets") else 0.94)
                gap = 0.2
                if variant == "hero_stat_3" and not is_portrait and count >= 2:
                    # Biến thể Hero Stat: KPI đầu nổi bật bên trái (5 cột), các KPI còn lại xếp gọn bên phải (7 cột)
                    grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=m)
                    hx, hw = grid.span(0, 5)
                    rx, rw = grid.span(5, 7)
                    hero = kpis[0]
                    _add_rect(slide, hx, top, hw, grid_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.2)
                    rag_hex, _ = RAG_COLORS.get(str(hero.get("rag") or "amber").lower(), RAG_COLORS["amber"])
                    _add_rect(slide, hx, top, hw, 0.12, fill_rgb=_hex_to_rgb(rag_hex))
                    _add_textbox(slide, hx + 0.2, top + 0.24, hw - 0.4, 0.5, str(hero.get("label") or "KPI"), font_name=font_name, font_size=Pt(13.0), color=muted_rgb, bold=True)
                    hval = f"{hero.get('value', '—')} {hero.get('unit', '')}".strip()
                    _add_textbox(slide, hx + 0.2, top + grid_h * 0.26, hw - 0.4, grid_h * 0.38, hval, font_name=font_name, font_size=_fit_font_size(hval, 36, max_chars=9, min_pt=20), color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                    if hero.get("delta"):
                        _add_textbox(slide, hx + 0.2, top + grid_h * 0.68, hw - 0.4, 0.45, str(hero["delta"]), font_name=mono_font, font_size=Pt(11.0), color=muted_rgb)
                    _add_rag_chip(slide, hx + 0.2, top + grid_h - 0.44, 1.4, 0.30, str(hero.get("rag") or "amber"), font_name=mono_font)

                    sub_kpis = kpis[1:]
                    sub_h = (grid_h - gap * (len(sub_kpis) - 1)) / max(1, len(sub_kpis))
                    for s_i, skpi in enumerate(sub_kpis):
                        sy = top + s_i * (sub_h + gap)
                        _add_rect(slide, rx, sy, rw, sub_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                        srag, _ = RAG_COLORS.get(str(skpi.get("rag") or "amber").lower(), RAG_COLORS["amber"])
                        _add_rect(slide, rx, sy, 0.10, sub_h, fill_rgb=_hex_to_rgb(srag))
                        _add_textbox(slide, rx + 0.20, sy + 0.10, rw * 0.55, 0.36, str(skpi.get("label") or "KPI"), font_name=font_name, font_size=Pt(11.0), color=muted_rgb, bold=True)
                        sval = f"{skpi.get('value', '—')} {skpi.get('unit', '')}".strip()
                        _add_textbox(slide, rx + 0.20, sy + 0.46, rw * 0.55, max(0.45, sub_h - 0.56), sval, font_name=font_name, font_size=_fit_font_size(sval, 22, max_chars=12, min_pt=13), color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                        if skpi.get("delta"):
                            _add_textbox(slide, rx + rw * 0.60, sy + 0.16, rw * 0.36, 0.42, str(skpi["delta"]), font_name=mono_font, font_size=Pt(9.5), color=muted_rgb, align=PP_ALIGN.RIGHT)
                        _add_rag_chip(slide, rx + rw - 1.38, sy + sub_h - 0.38, 1.24, 0.26, str(skpi.get("rag") or "amber"), font_name=mono_font)
                    rows_n = 1
                    card_h = grid_h
                else:
                    cols = 2 if (is_portrait and count > 2) else count
                    rows_n = (count + cols - 1) // cols
                    card_w = (cw - gap * (cols - 1)) / cols
                    card_h = min(2.2 if variant == "strip_compact" else 3.35, (grid_h - gap * (rows_n - 1)) / rows_n)

                    for idx, kpi in enumerate(kpis):
                        r_i, c_i = divmod(idx, cols)
                        left = m + c_i * (card_w + gap)
                        cy = top + r_i * (card_h + gap)
                        _add_rect(
                            slide,
                            left,
                            cy,
                            card_w,
                            card_h,
                            fill_rgb=surface_rgb,
                            border_rgb=border_rgb,
                            border_pt=1.0,
                            corner_radius=card_radius,
                        )
                        rag_code = str(kpi.get("rag") or "amber").lower()
                        rag_hex, _ = _rag_style(rag_code, is_light=bool(theme.get("is_light")))
                        rag_rgb = _hex_to_rgb(rag_hex)
                        _add_rect(slide, left, cy, card_w, 0.08, fill_rgb=rag_rgb)

                        # Hàng 1: Nhãn KPI + Chip RAG góc phải
                        _add_textbox(
                            slide, left + 0.14, cy + 0.16, max(1.0, card_w - 1.38), 0.36,
                            str(kpi.get("label") or "KPI"),
                            font_name=font_name, font_size=Pt(10.5), color=muted_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )
                        _add_rag_chip(
                            slide, left + card_w - 1.18, cy + 0.19, 1.04, 0.25, rag_code, font_name=mono_font,
                            is_light=bool(theme.get("is_light")),
                        )

                        # Hàng 2: Giá trị chính sans lớn (mono làm giãn số kiểu 79 . 4)
                        val_str = f"{kpi.get('value', '—')} {kpi.get('unit', '')}".strip()
                        _add_textbox(
                            slide, left + 0.14, cy + 0.56, card_w - 0.28, 0.58,
                            val_str, font_name=font_name,
                            font_size=_fit_font_size(val_str, 24, max_chars=10, min_pt=14),
                            color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )

                        # Hàng 3: Delta + Mục tiêu
                        delta_txt = str(kpi.get("delta") or "").strip()
                        target_txt = str(kpi.get("target") or "").strip()
                        if delta_txt:
                            _add_textbox(
                                slide, left + 0.14, cy + 1.14, card_w - 0.28, 0.26,
                                delta_txt, font_name=mono_font, font_size=Pt(9.0), color=rag_rgb, bold=True,
                            )
                        if target_txt:
                            _add_textbox(
                                slide, left + 0.14, cy + 1.38, card_w - 0.28, 0.24,
                                target_txt, font_name=font_name, font_size=Pt(8.5), color=muted_rgb,
                            )

                        # Hàng 4: Sparkline native + Progress bar (khi card đủ cao)
                        if card_h >= 2.55:
                            spark_y = cy + 1.66
                            spark_h = 0.52
                            _render_native_sparkline_bars(
                                slide, left + 0.14, spark_y, card_w - 0.28, spark_h,
                                kpi.get("sparkline") or [],
                                bar_rgb=rag_rgb, bg_rgb=surface_alt_rgb, border_rgb=border_rgb,
                            )
                            prog = kpi.get("progress")
                            if prog is None:
                                prog = 96.0 if rag_code == "green" else (64.0 if rag_code == "red" else 84.0)
                            _render_native_progress_bar(
                                slide, left + 0.14, spark_y + spark_h + 0.10, card_w - 0.28, 0.08,
                                float(prog), fill_rgb=rag_rgb, track_rgb=surface_alt_rgb,
                            )
                            reason_txt = str(kpi.get("reason") or "").strip()
                            if reason_txt:
                                _add_rect(slide, left + 0.14, spark_y + spark_h + 0.26, card_w - 0.28, 0.012, fill_rgb=border_rgb)
                                _add_textbox(
                                    slide, left + 0.14, spark_y + spark_h + 0.32, card_w - 0.28,
                                    max(0.32, card_h - (spark_y - cy + spark_h + 0.38)),
                                    reason_txt[:110], font_name=font_name, font_size=Pt(8.5), color=muted_rgb,
                                )

                bullets = slide_data.get("bullets") or []
                if bullets:
                    box_top = top + rows_n * card_h + (rows_n - 1) * gap + 0.18
                    box_h = max(0.7, bottom - box_top)
                    _add_rect(
                        slide, m, box_top, cw, box_h, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.75
                    )
                    _add_bullets_box(
                        slide,
                        m + 0.14,
                        box_top + 0.06,
                        cw - 0.28,
                        box_h - 0.12,
                        bullets,
                        font_name=font_name,
                        base_pt=11.0,
                        color=text_rgb,
                        accent=accent_rgb,
                        max_items=3,
                    )
            else:
                _add_bullets_box(
                    slide, m, top, cw, avail_h, slide_data.get("bullets") or [],
                    font_name=font_name, base_pt=base_pt, color=text_rgb, accent=accent_rgb,
                )

        elif layout in ("two-col", "comparison"):
            variant = str(slide_data.get("variant") or "balanced_50_50").lower()
            grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=m)
            if variant == "asymmetric_60_40":
                l_x, l_w = grid.span(0, 7)
                r_x, r_w = grid.span(7, 5)
            elif variant == "asymmetric_40_60":
                l_x, l_w = grid.span(0, 5)
                r_x, r_w = grid.span(5, 7)
            else:
                l_x, l_w = grid.span(0, 6)
                r_x, r_w = grid.span(6, 6)

            left_bullets = slide_data.get("left_bullets") or []
            right_bullets = slide_data.get("right_bullets") or []
            if not left_bullets and not right_bullets:
                all_b = slide_data.get("bullets") or []
                mid = max(1, (len(all_b) + 1) // 2)
                left_bullets = all_b[:mid]
                right_bullets = all_b[mid:]

            l_default = "Phương án A / Trước" if layout == "comparison" else "Hiện trạng / Phân tích"
            r_default = "Phương án B / Sau" if layout == "comparison" else "Nguyên nhân / Giải pháp"

            for idx, (x, col_w, col_title, col_items) in enumerate(
                [
                    (l_x, l_w, slide_data.get("left_title") or l_default, left_bullets),
                    (r_x, r_w, slide_data.get("right_title") or r_default, right_bullets),
                ]
            ):
                _add_rect(
                    slide, x, top, col_w, avail_h,
                    fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0, corner_radius=card_radius,
                )
                if layout == "comparison":
                    bar_color = accent_rgb if idx == 1 else border_rgb
                    _add_rect(slide, x, top, col_w, 0.08, fill_rgb=bar_color)
                _add_rect(
                    slide, x, top + (0.08 if layout == "comparison" else 0.0), col_w, 0.44,
                    fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.75,
                )
                _add_textbox(
                    slide,
                    x + 0.14,
                    top + (0.11 if layout == "comparison" else 0.04),
                    col_w - 0.28,
                    0.36,
                    str(col_title),
                    font_name=font_name,
                    font_size=Pt(12.5),
                    color=accent_rgb if idx == 1 else text_rgb,
                    bold=True,
                    valign=MSO_ANCHOR.MIDDLE,
                )
                _add_bullets_box(
                    slide,
                    x + 0.14,
                    top + 0.58,
                    col_w - 0.28,
                    avail_h - 0.68,
                    col_items,
                    font_name=font_name,
                    base_pt=base_pt - 0.5,
                    color=text_rgb,
                    accent=accent_rgb,
                    max_items=6,
                )

        elif layout == "code":
            # Layout `code` (SPEC 17): khối mã nguồn mono tương phản cao giữ thụt lề + giải thích tham số/luồng
            raw_cb = slide_data.get("code_block") if isinstance(slide_data.get("code_block"), dict) else {}
            fmt_cb = format_code_block_for_slide(
                str(raw_cb.get("code") or slide_data.get("code") or "# Chưa có đoạn mã nguồn"),
                language=str(raw_cb.get("language") or "python"),
            )
            code_lang = str(raw_cb.get("language") or fmt_cb["language"] or "code").upper()
            code_file = str(raw_cb.get("filename") or "").strip()
            code_hdr = f"{code_file}  //  {code_lang}" if code_file else code_lang
            code_bg = _hex_to_rgb("#0F141A") if theme.get("is_light") else _hex_to_rgb("#11161C")
            code_fg = _hex_to_rgb("#E6EDF3")
            variant = str(slide_data.get("variant") or "code_left_explain_right").lower()
            bullets = slide_data.get("bullets") or []
            grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=m)

            if variant == "code_top_notes_bottom" or is_portrait or not bullets:
                code_h = avail_h * (0.68 if bullets else 0.98)
                _add_rect(slide, m, top, cw, code_h, fill_rgb=code_bg, border_rgb=border_rgb, border_pt=1.0)
                _add_rect(slide, m, top, cw, 0.34, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                _add_textbox(
                    slide, m + 0.14, top + 0.03, cw - 0.28, 0.28, code_hdr,
                    font_name=mono_font, font_size=Pt(9.0), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                )
                _add_textbox(
                    slide, m + 0.14, top + 0.40, cw - 0.28, code_h - 0.48, fmt_cb["code"],
                    font_name=mono_font, font_size=Pt(9.5 if fmt_cb["line_count"] <= 14 else 8.5), color=code_fg,
                )
                if bullets:
                    box_y = top + code_h + 0.14
                    box_h = max(0.75, bottom - box_y)
                    _add_rect(slide, m, box_y, cw, box_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75)
                    _add_bullets_box(
                        slide, m + 0.14, box_y + 0.06, cw - 0.28, box_h - 0.12,
                        bullets, font_name=font_name, base_pt=10.5, color=text_rgb, accent=accent_rgb, max_items=4,
                    )
            else:
                cx, code_w = grid.span(0, 7)
                ex, exp_w = grid.span(7, 5)
                _add_rect(slide, cx, top, code_w, avail_h, fill_rgb=code_bg, border_rgb=border_rgb, border_pt=1.0)
                _add_rect(slide, cx, top, code_w, 0.36, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                _add_textbox(
                    slide, cx + 0.14, top + 0.04, code_w - 0.28, 0.28, code_hdr,
                    font_name=mono_font, font_size=Pt(9.0), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                )
                _add_textbox(
                    slide, cx + 0.14, top + 0.44, code_w - 0.28, avail_h - 0.54, fmt_cb["code"],
                    font_name=mono_font, font_size=Pt(9.2 if fmt_cb["line_count"] <= 14 else 8.2), color=code_fg,
                )
                _add_rect(slide, ex, top, exp_w, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                _add_rect(slide, ex, top, exp_w, 0.38, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                _add_textbox(
                    slide, ex + 0.14, top + 0.04, exp_w - 0.28, 0.30,
                    str(slide_data.get("right_title") or "Giải thích & Tham số chính"),
                    font_name=font_name, font_size=Pt(11.5), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                )
                _add_bullets_box(
                    slide, ex + 0.14, top + 0.48, exp_w - 0.28, avail_h - 0.58,
                    bullets, font_name=font_name, base_pt=base_pt - 1.0, color=text_rgb, accent=accent_rgb, max_items=6,
                )

        elif layout == "process":
            steps = slide_data.get("steps") or []
            if not steps:
                steps = [
                    {"step": f"0{i + 1}", "title": f"Bước {i + 1}", "detail": b, "rag": "amber"}
                    for i, b in enumerate((slide_data.get("bullets") or [])[:5])
                ]
            steps = steps[:5]
            if steps:
                n = len(steps)
                arrow_w = 0.26
                step_w = (cw - arrow_w * (n - 1)) / n
                step_h = min(3.4, avail_h * 0.72)
                for i, st in enumerate(steps):
                    sx = m + i * (step_w + arrow_w)
                    _add_rect(slide, sx, top, step_w, step_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                    rag_hex, _ = RAG_COLORS.get(str(st.get("rag") or "amber").lower(), RAG_COLORS["amber"])
                    _add_rect(slide, sx, top, step_w, 0.36, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                    _add_rect(slide, sx, top, 0.10, 0.36, fill_rgb=_hex_to_rgb(rag_hex))
                    _add_textbox(
                        slide, sx + 0.16, top + 0.04, step_w - 0.24, 0.28,
                        f"BƯỚC {st.get('step') or f'0{i + 1}'}",
                        font_name=mono_font, font_size=Pt(9.5), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                    )
                    _add_textbox(
                        slide, sx + 0.12, top + 0.48, step_w - 0.24, 0.52,
                        str(st.get("title") or f"Công đoạn {i + 1}"),
                        font_name=font_name, font_size=Pt(12.5), color=text_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, sx + 0.12, top + 1.04, step_w - 0.24, step_h - 1.16,
                        str(st.get("detail") or ""),
                        font_name=font_name, font_size=Pt(10.5), color=muted_rgb,
                    )
                    if i < n - 1:
                        _add_textbox(
                            slide, sx + step_w, top + step_h * 0.42, arrow_w, 0.4,
                            "→", font_name=mono_font, font_size=Pt(16), color=accent_rgb,
                            bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                        )
                bullets = slide_data.get("bullets") or []
                if bullets and avail_h - step_h > 0.85:
                    _add_rect(
                        slide, m, top + step_h + 0.18, cw, bottom - (top + step_h + 0.18),
                        fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.75,
                    )
                    _add_bullets_box(
                        slide, m + 0.14, top + step_h + 0.24, cw - 0.28, bottom - (top + step_h + 0.28),
                        bullets, font_name=font_name, base_pt=10.5, color=text_rgb, accent=accent_rgb, max_items=3,
                    )

        elif layout == "timeline":
            milestones = slide_data.get("milestones") or slide_data.get("steps") or []
            if not milestones:
                milestones = [
                    {"date": f"Mốc {i + 1}", "title": f"Giai đoạn {i + 1}", "detail": b, "rag": "amber"}
                    for i, b in enumerate((slide_data.get("bullets") or [])[:5])
                ]
            milestones = milestones[:6]
            if milestones:
                n = len(milestones)
                track_y = top + 0.65
                _add_rect(slide, m + 0.2, track_y, cw - 0.4, 0.06, fill_rgb=border_rgb)
                gap = 0.18
                card_w = (cw - gap * (n - 1)) / n
                card_top = track_y + 0.34
                card_h = max(1.8, bottom - card_top - 0.1)
                for i, ms in enumerate(milestones):
                    mx = m + i * (card_w + gap)
                    rag_hex, _ = RAG_COLORS.get(str(ms.get("rag") or "amber").lower(), RAG_COLORS["amber"])
                    # Nhãn thời gian trên trục
                    _add_textbox(
                        slide, mx, top + 0.05, card_w, 0.36,
                        str(ms.get("date") or ms.get("step") or f"M{i + 1}"),
                        font_name=mono_font, font_size=Pt(10.5), color=accent_rgb, bold=True, align=PP_ALIGN.CENTER,
                    )
                    # Nút tròn trên trục
                    _add_rect(
                        slide, mx + card_w / 2.0 - 0.11, track_y - 0.08, 0.22, 0.22,
                        fill_rgb=_hex_to_rgb(rag_hex), shape_type=MSO_SHAPE.OVAL,
                    )
                    # Thẻ chi tiết mốc
                    _add_rect(slide, mx, card_top, card_w, card_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                    _add_rect(slide, mx, card_top, card_w, 0.06, fill_rgb=_hex_to_rgb(rag_hex))
                    _add_textbox(
                        slide, mx + 0.1, card_top + 0.14, card_w - 0.2, 0.55,
                        str(ms.get("title") or ""),
                        font_name=font_name, font_size=Pt(11.5), color=text_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, mx + 0.1, card_top + 0.72, card_w - 0.2, card_h - 0.85,
                        str(ms.get("detail") or ""),
                        font_name=font_name, font_size=Pt(10.0), color=muted_rgb,
                    )

        elif layout == "image-caption":
            img_w = cw * 0.58
            gap = 0.24
            cap_x = m + img_w + gap
            cap_w = cw - img_w - gap

            _add_rect(slide, m, top, img_w, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
            img_path = str(slide_data.get("image_path") or "").strip()
            inserted = False
            if img_path and Path(img_path).exists() and Path(img_path).is_file():
                try:
                    slide.shapes.add_picture(
                        img_path, Inches(m + 0.12), Inches(top + 0.12), width=Inches(img_w - 0.24)
                    )
                    inserted = True
                except Exception:
                    inserted = False
            if not inserted:
                _add_textbox(
                    slide, m + 0.25, top + avail_h * 0.38, img_w - 0.5, 1.0,
                    str(slide_data.get("image_caption") or "[KHUNG ẢNH / SƠ ĐỒ KỸ THUẬT — CHÈN ẢNH HIỆN TRƯỜNG]"),
                    font_name=mono_font, font_size=Pt(11), color=muted_rgb,
                    align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                )

            _add_rect(slide, cap_x, top, cap_w, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
            _add_rect(slide, cap_x, top, cap_w, 0.42, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
            _add_textbox(
                slide, cap_x + 0.14, top + 0.04, cap_w - 0.28, 0.34,
                str(slide_data.get("caption_title") or "Chú thích & Thông số kỹ thuật"),
                font_name=font_name, font_size=Pt(12), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
            )
            _add_bullets_box(
                slide, cap_x + 0.14, top + 0.52, cap_w - 0.28, avail_h - 0.62,
                slide_data.get("bullets") or [str(slide_data.get("image_caption") or "Chưa có mô tả chi tiết.")],
                font_name=font_name, base_pt=base_pt - 0.5, color=text_rgb, accent=accent_rgb, max_items=6,
            )

        elif layout == "table":
            tbl = slide_data.get("table")
            if isinstance(tbl, dict) and tbl.get("headers"):
                bullets = slide_data.get("bullets") or []
                rows_list = tbl.get("rows") or []
                # Khóa chiều cao hàng gọn gàng (~0.48 in/hàng), tránh hàng bảng cao rỗng dọc
                max_tbl_h = avail_h - (0.95 if bullets else 0.08)
                compact_tbl_h = min(max(1.5, max_tbl_h), 0.44 + max(1, len(rows_list)) * 0.48)
                _render_native_table(
                    slide, m, top, cw, compact_tbl_h,
                    tbl.get("headers") or [], rows_list, theme,
                    table_style=settings.table_style,
                    highlight_rows=tbl.get("highlight_rows"),
                )
                if bullets:
                    strip_y = top + compact_tbl_h + 0.14
                    strip_h = min(1.05, max(0.62, bottom - strip_y))
                    _add_rect(slide, m, strip_y, cw, strip_h, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                    _add_bullets_box(
                        slide, m + 0.12, strip_y + 0.06, cw - 0.24, strip_h - 0.12, bullets,
                        font_name=font_name, base_pt=10.0, color=text_rgb, accent=accent_rgb, max_items=2,
                    )
            else:
                _add_bullets_box(
                    slide, m, top, cw, avail_h, slide_data.get("bullets") or ["Chưa có dữ liệu bảng."],
                    font_name=font_name, base_pt=base_pt, color=text_rgb, accent=accent_rgb,
                )

        elif layout == "chart":
            ch = slide_data.get("chart")
            bullets = slide_data.get("bullets") or []
            variant = str(slide_data.get("variant") or "split_right_notes").lower()
            ann_txt = str(ch.get("annotation") or "").strip() if isinstance(ch, dict) else ""
            if isinstance(ch, dict) and ch.get("categories") and ch.get("series"):
                if bullets and not is_portrait and variant == "split_right_notes":
                    chart_w = cw * 0.65
                    gap = 0.20
                    _add_rect(
                        slide, m, top, chart_w, avail_h,
                        fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75, corner_radius=card_radius,
                    )
                    ch_top = top + 0.10
                    ch_h = avail_h - 0.20
                    if ann_txt:
                        _add_rect(slide, m + 0.12, ch_top, chart_w - 0.24, 0.36, fill_rgb=surface_alt_rgb, border_rgb=accent_rgb, border_pt=0.75)
                        _add_textbox(
                            slide, m + 0.20, ch_top + 0.02, chart_w - 0.40, 0.32,
                            f"▪  {ann_txt[:120]}", font_name=font_name, font_size=Pt(9.5), color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )
                        ch_top += 0.44
                        ch_h -= 0.44
                    _render_native_chart(
                        slide, m + 0.12, ch_top, chart_w - 0.24, max(1.6, ch_h), ch, theme, settings.default_chart_type
                    )
                    side_x = m + chart_w + gap
                    side_w = cw - chart_w - gap
                    _render_insight_rail(slide, side_x, top, side_w, avail_h, "Nhận định & Hành động", bullets, theme)
                else:
                    ch_h = avail_h * (0.70 if bullets else 0.98)
                    _add_rect(slide, m, top, cw, ch_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75)
                    _render_native_chart(
                        slide, m + 0.14, top + 0.1, cw - 0.28, ch_h - 0.2, ch, theme, settings.default_chart_type
                    )
                    if bullets:
                        _add_bullets_box(
                            slide, m, top + ch_h + 0.12, cw, avail_h - ch_h - 0.14,
                            bullets, font_name=font_name, base_pt=10.5, color=text_rgb, accent=accent_rgb, max_items=3,
                        )
            else:
                _add_bullets_box(
                    slide, m, top, cw, avail_h, bullets or ["Chưa có dữ liệu biểu đồ."],
                    font_name=font_name, base_pt=base_pt, color=text_rgb, accent=accent_rgb,
                )

        elif layout == "risk-action":
            risks = slide_data.get("risks") or []
            if risks:
                # 1. Dải tóm tắt 4 chỉ số rủi ro gọn phía trên bảng (khớp SlidePreview.qml)
                red_cnt = sum(1 for r in risks if str(r.get("rag") or "").lower() == "red")
                amber_cnt = sum(1 for r in risks if str(r.get("rag") or "").lower() == "amber")
                owner_cnt = sum(1 for r in risks if str(r.get("owner") or "").strip())
                strip_h = 0.52
                gap = 0.14
                stat_w = (cw - gap * 3) / 4.0
                stat_items = [
                    ("TỔNG RỦI RO", f"{len(risks)} hạng mục", theme["accent_color"]),
                    ("MỨC ĐỎ (NGUY CƠ)", f"{red_cnt} ưu tiên nóng", "#B91C1C" if theme.get("is_light") else "#EF4444"),
                    ("MỨC VÀNG (CẢNH BÁO)", f"{amber_cnt} cần theo dõi", "#8C5200" if theme.get("is_light") else "#EAB308"),
                    ("PHÂN CÔNG OWNER", f"{owner_cnt}/{len(risks)} đã giao chốt", "#147236" if theme.get("is_light") else "#22C55E"),
                ]
                for idx, (s_lbl, s_val, s_col) in enumerate(stat_items):
                    sx = m + idx * (stat_w + gap)
                    _add_rect(slide, sx, top, stat_w, strip_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75)
                    _add_rect(slide, sx, top, 0.06, strip_h, fill_rgb=_hex_to_rgb(s_col))
                    _add_textbox(
                        slide, sx + 0.12, top + 0.03, stat_w - 0.18, 0.20, s_lbl,
                        font_name=font_name, font_size=Pt(7.5), color=muted_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, sx + 0.12, top + 0.22, stat_w - 0.18, 0.26, s_val,
                        font_name=mono_font, font_size=Pt(11.0), color=text_rgb, bold=True,
                    )

                # 2. Bảng ma trận rủi ro chiều cao chặt (không kéo hàng rỗng dọc)
                headers = ["Rủi ro / Vấn đề", "Tác động", "Mức", "Hành động khắc phục", "Owner", "Hạn"]
                rows = []
                for r in risks[:8]:
                    rag_code = str(r.get("rag") or "amber").lower()
                    _, rag_label = RAG_COLORS.get(rag_code, RAG_COLORS["amber"])
                    rows.append(
                        [
                            str(r.get("risk") or ""),
                            str(r.get("impact") or ""),
                            rag_label,
                            str(r.get("action") or ""),
                            str(r.get("owner") or "chưa có dữ liệu"),
                            str(r.get("deadline") or "chưa có dữ liệu"),
                        ]
                    )
                tbl_top = top + strip_h + 0.12
                bullets = slide_data.get("bullets") or [
                    "Cơ chế kiểm soát CAPA: Rà soát sáng thứ Tư hằng tuần; hạng mục ĐỎ quá hạn >48h tự động leo thang.",
                    "Tiêu chí đóng rủi ro: Xác nhận chạy ổn định 72h liên tục sau khắc phục đạt ngưỡng OEE & PPM mục tiêu.",
                ]
                max_tbl_h = max(1.6, bottom - tbl_top - 0.92)
                compact_tbl_h = min(max_tbl_h, 0.42 + len(rows) * 0.50)
                _render_native_table(
                    slide, m, tbl_top, cw, compact_tbl_h, headers, rows, theme, table_style=settings.table_style
                )

                # 3. Dải kiểm soát CAPA phía dưới bảng
                gov_top = tbl_top + compact_tbl_h + 0.12
                gov_h = min(0.95, max(0.58, bottom - gov_top))
                if gov_h >= 0.45:
                    _add_rect(slide, m, gov_top, cw, gov_h, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                    _add_bullets_box(
                        slide, m + 0.12, gov_top + 0.05, cw - 0.24, gov_h - 0.10,
                        bullets, font_name=font_name, base_pt=9.8, color=text_rgb, accent=accent_rgb, max_items=2,
                    )
            elif isinstance(slide_data.get("table"), dict) and slide_data["table"].get("headers"):
                tbl = slide_data["table"]
                rows_list = tbl.get("rows") or []
                compact_tbl_h = min(avail_h - 0.05, 0.44 + max(1, len(rows_list)) * 0.50)
                _render_native_table(
                    slide, m, top, cw, compact_tbl_h, tbl["headers"], rows_list,
                    theme, table_style=settings.table_style,
                )
            else:
                _add_bullets_box(
                    slide, m, top, cw, avail_h, slide_data.get("bullets") or [],
                    font_name=font_name, base_pt=base_pt, color=text_rgb, accent=accent_rgb,
                )

        elif layout == "agenda":
            items = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()][:6]
            if items:
                cols = 2 if len(items) >= 2 and not is_portrait else 1
                rows_n = (len(items) + cols - 1) // cols
                gap = 0.20
                cw_card = (cw - gap * (cols - 1)) / cols
                ch_card = (avail_h - gap * (rows_n - 1)) / max(1, rows_n)
                for i, item in enumerate(items):
                    ri, ci = divmod(i, cols)
                    cx = m + ci * (cw_card + gap)
                    cy = top + ri * (ch_card + gap)
                    _add_rect(slide, cx, cy, cw_card, ch_card, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                    _add_rect(slide, cx + 0.18, cy + 0.22, 0.56, 0.56, fill_rgb=surface_alt_rgb, border_rgb=accent_rgb, border_pt=0.75)
                    _add_textbox(
                        slide, cx + 0.18, cy + 0.22, 0.56, 0.56, f"{i + 1:02d}",
                        font_name=mono_font, font_size=Pt(14), color=accent_rgb, bold=True,
                        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                    )
                    _add_textbox(
                        slide, cx + 0.88, cy + 0.18, cw_card - 1.04, ch_card - 0.32,
                        item[:180], font_name=font_name, font_size=_fit_font_size(item, 12.0, max_chars=120, min_pt=9.5),
                        color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                    )
            else:
                _add_rect(slide, m, top, cw, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)

        elif layout == "conclusion":
            items = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()][:4]
            if items and not is_portrait:
                n = len(items)
                gap = 0.20
                cw_card = (cw - gap * (n - 1)) / n
                tags = ["ƯU TIÊN 7 NGÀY", "MỐC 14 NGÀY", "MỐC 30 NGÀY", "LƯU Ý"]
                bar_hexes = ["#EF4444", theme["accent_color"], "#22C55E", theme["border_color"]]
                for i, item in enumerate(items):
                    cx = m + i * (cw_card + gap)
                    _add_rect(slide, cx, top, cw_card, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                    _add_rect(slide, cx, top, cw_card, 0.08, fill_rgb=_hex_to_rgb(bar_hexes[i % len(bar_hexes)]))
                    _add_rect(slide, cx + 0.16, top + 0.22, min(1.8, cw_card - 0.32), 0.30, fill_rgb=surface_alt_rgb)
                    _add_textbox(
                        slide, cx + 0.18, top + 0.22, min(1.76, cw_card - 0.36), 0.30,
                        tags[i % len(tags)], font_name=mono_font, font_size=Pt(8.5), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                    )
                    _add_textbox(
                        slide, cx + 0.16, top + 0.64, cw_card - 0.32, avail_h - 0.80,
                        item[:210], font_name=font_name, font_size=_fit_font_size(item, 11.5, max_chars=130, min_pt=9.5),
                        color=text_rgb,
                    )
            else:
                _add_rect(slide, m, top, cw, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
                _add_bullets_box(
                    slide, m + 0.25, top + 0.18, cw - 0.5, avail_h - 0.34, items,
                    font_name=font_name, base_pt=base_pt + 0.5, color=text_rgb, accent=accent_rgb, max_items=6,
                )

        else:  # appendix
            _add_rect(slide, m, top, cw, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0)
            _add_bullets_box(
                slide, m + 0.25, top + 0.18, cw - 0.5, avail_h - 0.34,
                slide_data.get("bullets") or [],
                font_name=mono_font,
                base_pt=base_pt - 1.5,
                color=text_rgb,
                accent=accent_rgb,
                max_items=8,
            )

    # Speaker notes tôn trọng setting `speaker_notes_enabled`
    notes_txt = str(slide_data.get("notes") or "").strip()
    if settings.speaker_notes_enabled and notes_txt:
        notes_slide = slide.notes_slide
        notes_slide.notes_text_frame.text = notes_txt


def _clear_slide_shapes(slide: Any) -> None:
    for shape in list(slide.shapes):
        el = shape._element
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)


def _reorder_and_prune_slides(prs: Presentation, keep_original_indices: list[Optional[int]]) -> None:
    sld_id_lst = prs.slides._sldIdLst
    all_sld_ids = list(sld_id_lst)

    new_slide_cursor = 0
    orig_count = len(all_sld_ids) - sum(1 for x in keep_original_indices if x is None)
    desired_elements = []
    used_indices: set[int] = set()

    for ref in keep_original_indices:
        if ref is not None and 0 <= ref < orig_count and ref not in used_indices:
            desired_elements.append(all_sld_ids[ref])
            used_indices.add(ref)
        else:
            new_idx = orig_count + new_slide_cursor
            new_slide_cursor += 1
            if new_idx < len(all_sld_ids):
                desired_elements.append(all_sld_ids[new_idx])

    for el in all_sld_ids:
        sld_id_lst.remove(el)
    for el in desired_elements:
        sld_id_lst.append(el)


def export_pptx_bytes(
    slide_plan: dict[str, Any],
    *,
    source_pptx_path: Optional[Path] = None,
    source_pptx_bytes: Optional[bytes] = None,
    settings: Optional[ReportSettings | dict[str, Any]] = None,
) -> bytes:
    """
    Xuất PPTX native hoàn toàn trong bộ nhớ (`io.BytesIO`, KHÔNG ghi file tạm xuống đĩa).
    Tôn trọng đầy đủ `ReportSettings` (kích thước slide, font, header/footer, logo, bảo mật, notes).
    """
    cfg = (
        settings
        if isinstance(settings, ReportSettings)
        else ReportSettings.from_dict(settings if isinstance(settings, dict) else None)
    )
    slides_data = slide_plan.get("slides") or []
    base_theme = resolve_theme(slide_plan.get("theme"))
    theme = apply_settings_to_theme(base_theme, cfg.to_dict()) if settings is not None else base_theme
    report_title = str(slide_plan.get("title") or "Báo cáo Công nghiệp")
    report_subtitle = str(slide_plan.get("subtitle") or "")
    total_slides = max(1, len(slides_data))

    raw_orig: Optional[bytes] = None
    if source_pptx_bytes is not None:
        raw_orig = bytes(source_pptx_bytes)
    elif source_pptx_path is not None and source_pptx_path.exists() and source_pptx_path.is_file():
        raw_orig = source_pptx_path.read_bytes()

    if raw_orig is not None:
        prs = Presentation(io.BytesIO(raw_orig))
        orig_count = len(prs.slides)

        # SPEC 14: Tránh load-save vô điều kiện nếu không có slide nào sửa/thêm/xóa/đổi thứ tự
        expected_orig_order = list(range(orig_count))
        actual_orig_order = [s.get("original_slide_index") for s in slides_data]
        any_edited = any(bool(s.get("edited")) for s in slides_data)
        if not any_edited and actual_orig_order == expected_orig_order:
            return raw_orig
        slide_w = round(prs.slide_width / Inches(1), 3)
        slide_h = round(prs.slide_height / Inches(1), 3)
        blank_layout = prs.slide_layouts[min(6, len(prs.slide_layouts) - 1)]

        keep_plan: list[Optional[int]] = []
        used_orig: set[int] = set()

        for pos, sdata in enumerate(slides_data):
            orig_idx = sdata.get("original_slide_index")
            is_valid_orig = (
                isinstance(orig_idx, int)
                and 0 <= orig_idx < orig_count
                and orig_idx not in used_orig
            )
            if is_valid_orig:
                used_orig.add(orig_idx)
                keep_plan.append(orig_idx)
                if sdata.get("edited"):
                    target_slide = prs.slides[orig_idx]
                    _clear_slide_shapes(target_slide)
                    _render_slide_content(
                        target_slide, sdata, pos + 1, total_slides, theme,
                        report_title, report_subtitle, slide_w, slide_h, cfg,
                    )
            else:
                new_slide = prs.slides.add_slide(blank_layout)
                _render_slide_content(
                    new_slide, sdata, pos + 1, total_slides, theme,
                    report_title, report_subtitle, slide_w, slide_h, cfg,
                )
                keep_plan.append(None)

        if slides_data:
            _reorder_and_prune_slides(prs, keep_plan)

        buf = io.BytesIO()
        prs.save(buf)
        return buf.getvalue()

    # Chế độ Tạo mới với kích thước slide theo ReportSettings
    slide_w, slide_h = cfg.get_slide_dimensions_inches()
    prs = Presentation()
    prs.slide_width = Inches(slide_w)
    prs.slide_height = Inches(slide_h)
    blank_layout = prs.slide_layouts[6]

    for idx, sdata in enumerate(slides_data, start=1):
        slide = prs.slides.add_slide(blank_layout)
        _render_slide_content(
            slide, sdata, idx, total_slides, theme,
            report_title, report_subtitle, slide_w, slide_h, cfg,
        )

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def build_export_manifest(
    *,
    slide_plan: dict[str, Any],
    sources: Optional[list[dict[str, Any]]] = None,
    model: str = "",
    usage: Optional[dict[str, Any]] = None,
    diff: Optional[list[dict[str, Any]]] = None,
    user_prompt: str = "",
    mode: str = "",
    optimization_mode: str = "balanced",
    creativity_level: str = "balanced",
    version_tag: str = "v1",
) -> dict[str, Any]:
    """Tạo `manifest.json` đóng gói trong ZIP (SPEC 14 & 19) — KHÔNG bao gồm nội dung tài liệu nội bộ."""
    return {
        "schema": "industrial-report-studio.manifest.v2",
        "exported_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "version": version_tag,
        "title": str(slide_plan.get("title") or "Báo cáo Công nghiệp"),
        "ir_version": str(slide_plan.get("ir_version") or "2.0"),
        "slides_count": len(slide_plan.get("slides") or []),
        "mode": mode,
        "optimization_mode": optimization_mode,
        "creativity_level": creativity_level,
        "model": model,
        "user_prompt": (user_prompt or "").strip(),
        "sources": build_source_manifest_entries(sources or []),
        "usage": usage or {},
        "diff_summary": [
            {"slide_index": d.get("slide_index"), "status": d.get("status"), "summary": d.get("summary")}
            for d in (diff or [])
            if isinstance(d, dict)
        ],
        "pptx_preservation_warning": (
            "python-pptx không bảo toàn đầy đủ SmartArt, animation phức tạp, group lồng sâu hoặc đối tượng OLE khi sửa slide gốc."
        ),
    }


def export_pptx_to_zip_bytes(
    slide_plan: dict[str, Any],
    *,
    source_pptx_path: Optional[Path] = None,
    source_pptx_bytes: Optional[bytes] = None,
    settings: Optional[ReportSettings | dict[str, Any]] = None,
    entry_name: Optional[str] = None,
    manifest: Optional[dict[str, Any]] = None,
    qa_report_md: Optional[str] = None,
) -> tuple[bytes, str]:
    """
    SPEC mục 11.2 & 14: Dựng PPTX hoàn toàn trong RAM (`io.BytesIO`) và đóng gói trực tiếp vào `.zip`
    trong RAM. TUYỆT ĐỐI KHÔNG ghi file `.pptx` xuống đĩa!
    Khi truyền `manifest` / `qa_report_md`, đóng gói kèm `manifest.json` và `qa_report.md` (không chứa tài liệu nội bộ gốc).
    """
    cfg = (
        settings
        if isinstance(settings, ReportSettings)
        else ReportSettings.from_dict(settings if isinstance(settings, dict) else None)
    )
    pptx_bytes = export_pptx_bytes(
        slide_plan,
        source_pptx_path=source_pptx_path,
        source_pptx_bytes=source_pptx_bytes,
        settings=cfg,
    )

    has_source_pptx = (source_pptx_bytes is not None) or (source_pptx_path is not None)
    if entry_name:
        inner_name = entry_name if entry_name.lower().endswith(".pptx") else f"{entry_name}.pptx"
    else:
        stem = cfg.format_output_stem(str(slide_plan.get("title") or "industrial_report"))
        if has_source_pptx and not stem.endswith("_edited"):
            stem = f"{stem}_edited"
        inner_name = f"{stem}.pptx"

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(inner_name, pptx_bytes)
        if manifest is not None:
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        if qa_report_md is not None:
            zf.writestr("qa_report.md", qa_report_md)

    return zip_buf.getvalue(), inner_name


def export_report_to_disk(
    output_dir: Path,
    slide_plan: dict[str, Any],
    *,
    source_pptx_path: Optional[Path] = None,
    source_pptx_bytes: Optional[bytes] = None,
    settings: Optional[ReportSettings | dict[str, Any]] = None,
    filename_override: Optional[str] = None,
    manifest: Optional[dict[str, Any]] = None,
    qa_report_md: Optional[str] = None,
) -> dict[str, Any]:
    """
    Xuất báo cáo ra thư mục đích theo `settings.export_format` (`pptx` | `zip` | `both`).
    Ở chế độ `zip`, CHỈ ghi file `.zip` (không bao giờ ghi file `.pptx` tạm ở bất kỳ đâu).
    """
    cfg = (
        settings
        if isinstance(settings, ReportSettings)
        else ReportSettings.from_dict(settings if isinstance(settings, dict) else None)
    )
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    has_source_pptx = (source_pptx_bytes is not None) or (source_pptx_path is not None)
    stem = (
        Path(filename_override).stem
        if filename_override
        else cfg.format_output_stem(str(slide_plan.get("title") or "industrial_report"))
    )
    if has_source_pptx and not stem.endswith("_edited"):
        stem = f"{stem}_edited"

    written_files: list[str] = []
    fmt = cfg.export_format

    if fmt == "zip":
        zip_bytes, inner_name = export_pptx_to_zip_bytes(
            slide_plan,
            source_pptx_path=source_pptx_path,
            source_pptx_bytes=source_pptx_bytes,
            settings=cfg,
            entry_name=f"{stem}.pptx",
            manifest=manifest,
            qa_report_md=qa_report_md,
        )
        zip_path = output_dir / f"{stem}.zip"
        zip_path.write_bytes(zip_bytes)
        written_files.append(str(zip_path))
        return {
            "format": "zip",
            "files": written_files,
            "zip_path": str(zip_path),
            "zip_entry": inner_name,
            "has_manifest": manifest is not None,
            "has_qa_report": qa_report_md is not None,
            "size_bytes": len(zip_bytes),
        }

    pptx_bytes = export_pptx_bytes(
        slide_plan,
        source_pptx_path=source_pptx_path,
        source_pptx_bytes=source_pptx_bytes,
        settings=cfg,
    )
    pptx_path = output_dir / f"{stem}.pptx"
    pptx_path.write_bytes(pptx_bytes)
    written_files.append(str(pptx_path))

    result: dict[str, Any] = {
        "format": fmt,
        "files": written_files,
        "pptx_path": str(pptx_path),
        "size_bytes": len(pptx_bytes),
    }

    if fmt == "both":
        zip_buf = io.BytesIO()
        inner_name = f"{stem}.pptx"
        with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(inner_name, pptx_bytes)
            if manifest is not None:
                zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            if qa_report_md is not None:
                zf.writestr("qa_report.md", qa_report_md)
        zip_path = output_dir / f"{stem}.zip"
        zip_path.write_bytes(zip_buf.getvalue())
        written_files.append(str(zip_path))
        result["zip_path"] = str(zip_path)
        result["zip_entry"] = inner_name
        result["has_manifest"] = manifest is not None
        result["has_qa_report"] = qa_report_md is not None

    return result


def export_markdown(slide_plan: dict[str, Any]) -> str:
    """Xuất slide plan ra tài liệu Markdown có cấu trúc rõ ràng (hỗ trợ đủ 13 layout)."""
    title = str(slide_plan.get("title") or "Báo cáo Công nghiệp")
    subtitle = str(slide_plan.get("subtitle") or "")
    lines = [f"# {title}"]
    if subtitle:
        lines.append(f"*{subtitle}*")
    lines.append("")

    for idx, s in enumerate(slide_plan.get("slides") or [], start=1):
        lines.append(f"## Slide {idx}: {s.get('title') or f'Slide {idx}'} (`{s.get('layout')}`)")
        if s.get("conclusion"):
            lines.append(f"> **Kết luận:** {s['conclusion']}")
        lines.append("")

        if s.get("kpis"):
            lines.append("| Chỉ số KPI | Giá trị | Biến động | RAG |")
            lines.append("| --- | ---: | --- | --- |")
            for k in s["kpis"]:
                rag_label = RAG_COLORS.get(str(k.get("rag", "amber")).lower(), ("", "CẢNH BÁO"))[1]
                val = f"{k.get('value', '')} {k.get('unit', '')}".strip()
                lines.append(f"| {k.get('label', '')} | {val} | {k.get('delta', '')} | {rag_label} |")
            lines.append("")

        if s.get("steps"):
            for st in s["steps"]:
                lines.append(f"- **Bước {st.get('step', '')} — {st.get('title', '')}**: {st.get('detail', '')}")
            lines.append("")

        if s.get("milestones"):
            for ms in s["milestones"]:
                lines.append(f"- **{ms.get('date', '')} — {ms.get('title', '')}**: {ms.get('detail', '')}")
            lines.append("")

        if s.get("left_bullets") or s.get("right_bullets"):
            lines.append(f"### {s.get('left_title') or 'Cột trái'}")
            for b in s.get("left_bullets") or []:
                lines.append(f"- {b}")
            lines.append("")
            lines.append(f"### {s.get('right_title') or 'Cột phải'}")
            for b in s.get("right_bullets") or []:
                lines.append(f"- {b}")
            lines.append("")

        for b in s.get("bullets") or []:
            lines.append(f"- {b}")
        if s.get("bullets"):
            lines.append("")

        cb = s.get("code_block")
        if isinstance(cb, dict) and cb.get("code"):
            lang = str(cb.get("language") or "")
            if cb.get("filename"):
                lines.append(f"**File:** `{cb['filename']}`")
            lines.append(f"```{lang}")
            lines.append(str(cb["code"]))
            lines.append("```")
            lines.append("")

        tbl = s.get("table")
        if isinstance(tbl, dict) and tbl.get("headers"):
            headers = tbl["headers"]
            lines.append("| " + " | ".join(str(h) for h in headers) + " |")
            lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
            for row in tbl.get("rows") or []:
                lines.append("| " + " | ".join(str(c) for c in row) + " |")
            lines.append("")

        ch = s.get("chart")
        if isinstance(ch, dict) and ch.get("categories") and ch.get("series"):
            lines.append(f"**Biểu đồ ({ch.get('type')}):** {ch.get('title') or ''}")
            cats = ch["categories"]
            hdr = ["Chuỗi"] + [str(c) for c in cats]
            lines.append("| " + " | ".join(hdr) + " |")
            lines.append("| " + " | ".join(["---"] * len(hdr)) + " |")
            for ser in ch["series"]:
                vals = [str(v) for v in (ser.get("values") or [])]
                lines.append("| " + " | ".join([str(ser.get("name", ""))] + vals) + " |")
            lines.append("")

        if s.get("risks"):
            lines.append("| Rủi ro | Tác động | Mức | Hành động | Owner | Hạn |")
            lines.append("| --- | --- | --- | --- | --- | --- |")
            for r in s["risks"]:
                rag_label = RAG_COLORS.get(str(r.get("rag", "amber")).lower(), ("", "CẢNH BÁO"))[1]
                lines.append(
                    f"| {r.get('risk', '')} | {r.get('impact', '')} | {rag_label} | "
                    f"{r.get('action', '')} | {r.get('owner', '')} | {r.get('deadline', '')} |"
                )
            lines.append("")

        if s.get("notes"):
            lines.append(f"**Ghi chú diễn giả:** {s['notes']}")
        if s.get("source"):
            lines.append(f"*{s['source']}*")
        lines.append("\n---\n")

    return "\n".join(lines).strip() + "\n"


def export_html(slide_plan: dict[str, Any]) -> str:
    """Xuất HTML độc lập kèm Print CSS (in ra PDF trực tiếp)."""
    theme = resolve_theme(slide_plan.get("theme"))
    title = html.escape(str(slide_plan.get("title") or "Báo cáo Công nghiệp"))
    subtitle = html.escape(str(slide_plan.get("subtitle") or ""))
    slides = slide_plan.get("slides") or []
    total = max(1, len(slides))

    cards_html: list[str] = []
    for idx, s in enumerate(slides, start=1):
        s_title = html.escape(str(s.get("title") or f"Slide {idx}"))
        s_layout = html.escape(str(s.get("layout") or "agenda").upper())
        s_concl = html.escape(str(s.get("conclusion") or ""))
        s_notes = html.escape(str(s.get("notes") or ""))
        s_source = html.escape(str(s.get("source") or ""))

        body_parts: list[str] = []
        if s_concl:
            body_parts.append(f"<div class='conclusion'>{s_concl}</div>")

        if s.get("kpis"):
            k_items = []
            for k in s["kpis"]:
                rag_code = str(k.get("rag", "amber")).lower()
                rag_hex, rag_label = RAG_COLORS.get(rag_code, RAG_COLORS["amber"])
                k_items.append(
                    "<div class='kpi-card'>"
                    f"<div class='kpi-label'>{html.escape(str(k.get('label', '')))}</div>"
                    f"<div class='kpi-val'>{html.escape(str(k.get('value', '')))} "
                    f"<span>{html.escape(str(k.get('unit', '')))}</span></div>"
                    f"<div class='kpi-delta'>{html.escape(str(k.get('delta', '')))}</div>"
                    f"<span class='rag' style='background:{rag_hex}'>{rag_label}</span>"
                    "</div>"
                )
            body_parts.append(f"<div class='kpi-grid'>{''.join(k_items)}</div>")

        if s.get("steps"):
            st_items = "".join(
                f"<div class='kpi-card'><div class='kpi-label'>BƯỚC {html.escape(str(st.get('step', '')))}</div>"
                f"<strong>{html.escape(str(st.get('title', '')))}</strong>"
                f"<div class='kpi-delta'>{html.escape(str(st.get('detail', '')))}</div></div>"
                for st in s["steps"]
            )
            body_parts.append(f"<div class='kpi-grid'>{st_items}</div>")

        if s.get("milestones"):
            ms_items = "".join(
                f"<div class='kpi-card'><div class='kpi-label'>{html.escape(str(ms.get('date', '')))}</div>"
                f"<strong>{html.escape(str(ms.get('title', '')))}</strong>"
                f"<div class='kpi-delta'>{html.escape(str(ms.get('detail', '')))}</div></div>"
                for ms in s["milestones"]
            )
            body_parts.append(f"<div class='kpi-grid'>{ms_items}</div>")

        if s.get("left_bullets") or s.get("right_bullets"):
            lb = "".join(f"<li>{html.escape(str(x))}</li>" for x in (s.get("left_bullets") or []))
            rb = "".join(f"<li>{html.escape(str(x))}</li>" for x in (s.get("right_bullets") or []))
            body_parts.append(
                "<div class='two-col'>"
                f"<div class='col'><h4>{html.escape(str(s.get('left_title') or 'Cột trái'))}</h4><ul>{lb}</ul></div>"
                f"<div class='col'><h4>{html.escape(str(s.get('right_title') or 'Cột phải'))}</h4><ul>{rb}</ul></div>"
                "</div>"
            )

        if s.get("bullets"):
            bl = "".join(f"<li>{html.escape(str(x))}</li>" for x in s["bullets"])
            body_parts.append(f"<ul class='bullets'>{bl}</ul>")

        tbl = s.get("table")
        if isinstance(tbl, dict) and tbl.get("headers"):
            th = "".join(f"<th>{html.escape(str(h))}</th>" for h in tbl["headers"])
            trs = "".join(
                "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in row) + "</tr>"
                for row in (tbl.get("rows") or [])
            )
            body_parts.append(f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>")

        ch = s.get("chart")
        if isinstance(ch, dict) and ch.get("categories") and ch.get("series"):
            cats = ch["categories"]
            th = "<th>Chuỗi</th>" + "".join(f"<th>{html.escape(str(c))}</th>" for c in cats)
            trs = "".join(
                "<tr><td>"
                + html.escape(str(ser.get("name", "")))
                + "</td>"
                + "".join(f"<td class='num'>{html.escape(str(v))}</td>" for v in (ser.get("values") or []))
                + "</tr>"
                for ser in ch["series"]
            )
            body_parts.append(
                f"<div class='chart-box'><strong>Biểu đồ ({html.escape(str(ch.get('type')))}): "
                f"{html.escape(str(ch.get('title') or ''))}</strong>"
                f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>"
            )

        if s.get("risks"):
            trs = []
            for r in s["risks"]:
                rag_code = str(r.get("rag", "amber")).lower()
                rag_hex, rag_label = RAG_COLORS.get(rag_code, RAG_COLORS["amber"])
                trs.append(
                    "<tr>"
                    f"<td>{html.escape(str(r.get('risk', '')))}</td>"
                    f"<td>{html.escape(str(r.get('impact', '')))}</td>"
                    f"<td><span class='rag' style='background:{rag_hex}'>{rag_label}</span></td>"
                    f"<td>{html.escape(str(r.get('action', '')))}</td>"
                    f"<td>{html.escape(str(r.get('owner', '')))}</td>"
                    f"<td class='num'>{html.escape(str(r.get('deadline', '')))}</td>"
                    "</tr>"
                )
            body_parts.append(
                "<table><thead><tr><th>Rủi ro</th><th>Tác động</th><th>Mức</th>"
                f"<th>Hành động</th><th>Owner</th><th>Hạn</th></tr></thead><tbody>{''.join(trs)}</tbody></table>"
            )

        notes_html = f"<div class='notes'><strong>Ghi chú diễn giả:</strong> {s_notes}</div>" if s_notes else ""
        cards_html.append(
            "<section class='slide'>"
            f"<header><span class='idx'>{idx:02d}/{total:02d}</span><h2>{s_title}</h2>"
            f"<span class='tag'>{s_layout}</span></header>"
            f"<div class='body'>{''.join(body_parts)}</div>"
            f"{notes_html}"
            f"<footer><span>{s_source}</span><span>{title}</span></footer>"
            "</section>"
        )

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<style>
  :root {{
    --bg: {theme['bg_color']};
    --surface: {theme['surface_color']};
    --surface2: {theme['surface_alt_color']};
    --border: {theme['border_color']};
    --text: {theme['text_color']};
    --muted: {theme['muted_color']};
    --accent: {theme['accent_color']};
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 20px; background: var(--bg); color: var(--text); font-family: {theme['font_family']}, system-ui, sans-serif; }}
  .doc-head {{ max-width: 1120px; margin: 0 auto 18px; display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
  .btn-print {{ background: var(--accent); color: #fff; border: 0; padding: 8px 14px; font-weight: 600; cursor: pointer; }}
  .slide {{ max-width: 1120px; margin: 0 auto 20px; background: var(--surface); border: 1px solid var(--border); border-top: 3px solid var(--accent); padding: 18px 22px; page-break-after: always; }}
  .slide header {{ display: flex; align-items: center; gap: 12px; border-bottom: 1px solid var(--border); padding-bottom: 10px; margin-bottom: 12px; }}
  .slide header h2 {{ margin: 0; font-size: 19px; flex: 1; }}
  .idx, .tag, .num, .kpi-val {{ font-family: Consolas, ui-monospace, monospace; }}
  .idx {{ color: var(--accent); font-weight: 700; }}
  .tag {{ font-size: 11px; color: var(--muted); border: 1px solid var(--border); padding: 2px 6px; }}
  .conclusion {{ background: var(--surface2); border-left: 3px solid var(--accent); padding: 8px 12px; margin-bottom: 12px; font-size: 13px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; margin-bottom: 12px; }}
  .kpi-card {{ background: var(--surface2); border: 1px solid var(--border); padding: 12px; }}
  .kpi-label {{ font-size: 12px; color: var(--muted); }}
  .kpi-val {{ font-size: 24px; font-weight: 700; margin: 6px 0; }}
  .kpi-delta {{ font-size: 11px; color: var(--muted); margin-bottom: 6px; }}
  .rag {{ display: inline-block; color: #fff; font-size: 10px; font-weight: 700; padding: 2px 6px; font-family: Consolas, monospace; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 10px; }}
  .col {{ background: var(--surface2); border: 1px solid var(--border); padding: 10px 12px; }}
  .col h4 {{ margin: 0 0 8px; font-size: 13px; color: var(--accent); }}
  ul {{ margin: 4px 0 8px 18px; padding: 0; line-height: 1.45; font-size: 13px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 12px; }}
  th, td {{ border: 1px solid var(--border); padding: 6px 8px; text-align: left; }}
  th {{ background: var(--surface2); }}
  .num {{ text-align: right; }}
  .notes {{ margin-top: 10px; padding-top: 8px; border-top: 1px dashed var(--border); font-size: 12px; color: var(--muted); }}
  footer {{ margin-top: 10px; padding-top: 8px; border-top: 1px solid var(--border); display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); }}
  @media print {{
    body {{ background: #fff; color: #111; padding: 0; }}
    .no-print {{ display: none !important; }}
    .slide {{ border: 1px solid #bbb; margin: 0 0 12px; background: #fff; color: #111; }}
  }}
</style>
</head>
<body>
  <div class="doc-head no-print">
    <div><strong>{title}</strong><div style="font-size:12px;color:var(--muted)">{subtitle}</div></div>
    <button class="btn-print" onclick="window.print()">In / Lưu PDF</button>
  </div>
  {''.join(cards_html)}
</body>
</html>
"""
