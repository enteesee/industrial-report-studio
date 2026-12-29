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
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

from app.code_context import format_code_block_for_slide
from app.graphics import compile_scene, render_scene_pptx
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



_BUNDLED_FONT_FILES = {
    "Be Vietnam Pro": ("BeVietnamPro-Regular.ttf", "BeVietnamPro-Bold.ttf"),
    "Inter": ("Inter-Regular.ttf", "Inter-Bold.ttf"),
    "JetBrains Mono": ("JetBrainsMono-Regular.ttf", "JetBrainsMono-Bold.ttf"),
}


def _embed_bundled_fonts(prs: Presentation) -> None:
    """Nhúng font đóng gói vào PPTX để máy đích thiếu font vẫn khớp live view."""
    try:
        from pptx.opc.package import Part
        from pptx.opc.packuri import PackURI
        from pptx.oxml.ns import qn
        from lxml import etree
        pres_el = prs.part._element
        if pres_el.find(qn("p:embeddedFontLst")) is not None:
            return
        font_dir = Path(__file__).parent / "ui" / "assets" / "fonts"
        lst = etree.SubElement(pres_el, qn("p:embeddedFontLst"))
        # embeddedFontLst phải đứng trước defaultTextStyle/extLst theo schema.
        for tag in ("p:defaultTextStyle", "p:extLst"):
            ref = pres_el.find(qn(tag))
            if ref is not None:
                pres_el.remove(lst); ref.addprevious(lst); break
        idx = 1
        for typeface, (regular, bold) in _BUNDLED_FONT_FILES.items():
            entry = etree.SubElement(lst, qn("p:embeddedFont"))
            font_el = etree.SubElement(entry, qn("p:font"))
            font_el.set("typeface", typeface)
            for tag, fname in (("p:regular", regular), ("p:bold", bold)):
                fpath = font_dir / fname
                if not fpath.exists():
                    continue
                partname = PackURI(f"/ppt/fonts/font{idx}.fntdata"); idx += 1
                part = Part(partname, "application/x-fontdata", prs.part.package, fpath.read_bytes())
                r_id = prs.part.relate_to(
                    part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font")
                el = etree.SubElement(entry, qn(tag))
                el.set(qn("r:id"), r_id)
        pres_el.set("embedTrueTypeFonts", "1")
    except Exception:
        pass  # nhúng font thất bại không được chặn xuất file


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


def _theme_lang(theme: dict[str, Any]) -> str:
    return str(theme.get("design_language") or ("editorial" if theme.get("is_light") else "data_journalism")).lower()


def _theme_alpha(theme: dict[str, Any]) -> float:
    try:
        return max(0.25, min(1.0, float(theme.get("surface_alpha", 1.0))))
    except (TypeError, ValueError):
        return 1.0


def _apply_fill_alpha(shape: Any, alpha: float) -> None:
    """Áp độ mờ bán trong suốt OOXML `a:alpha` cho shape native (hỗ trợ Glassmorphism trên PowerPoint)."""
    if alpha >= 0.99:
        return
    try:
        val = str(max(1000, min(99000, int(round(alpha * 100000)))))
        srgb = shape.fill._xPr.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
        if srgb is not None:
            for existing in list(srgb.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}alpha")):
                srgb.remove(existing)
            el = OxmlElement("a:alpha")
            el.set("val", val)
            srgb.append(el)
    except Exception:
        pass


def _apply_line_alpha(shape: Any, alpha: float) -> None:
    if alpha >= 0.99:
        return
    try:
        val = str(max(1000, min(99000, int(round(alpha * 100000)))))
        ln = shape.line._get_or_add_ln()
        srgb = ln.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
        if srgb is not None:
            for existing in list(srgb.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}alpha")):
                srgb.remove(existing)
            el = OxmlElement("a:alpha")
            el.set("val", val)
            srgb.append(el)
    except Exception:
        pass


def _render_slide_motif(
    slide: Any,
    theme: dict[str, Any],
    slide_w: float,
    slide_h: float,
    *,
    is_cover: bool = False,
) -> None:
    """Vẽ lớp họa tiết kiến trúc bản sắc riêng cho từng hệ thiết kế (thay cho card bo góc lặp lại)."""
    lang = _theme_lang(theme)
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    sec_rgb = _hex_to_rgb(str(theme.get("accent_secondary") or theme["accent_color"]))
    border_rgb = _hex_to_rgb(theme["border_color"])
    alt_rgb = _hex_to_rgb(theme["surface_alt_color"])

    if lang == "blueprint":
        # Lưới bản vẽ kỹ thuật mờ + khung viền CAD với góc ngắm chữ L
        step = 0.85
        gx = step
        while gx < slide_w - 0.2:
            _add_rect(slide, gx, 0.0, 0.008, slide_h, fill_rgb=border_rgb, fill_alpha=0.22)
            gx += step
        gy = step
        while gy < slide_h - 0.2:
            _add_rect(slide, 0.0, gy, slide_w, 0.008, fill_rgb=border_rgb, fill_alpha=0.22)
            gy += step
        # Khung kỹ thuật mảnh quanh trang
        pad = 0.20
        _add_rect(
            slide, pad, pad, slide_w - 2 * pad, slide_h - 2 * pad,
            fill_rgb=None, border_rgb=border_rgb, border_pt=0.6, border_alpha=0.55,
        )
        # Dấu ngắm 4 góc (registration marks)
        tick = 0.22
        for cx, cy, dx, dy in (
            (pad, pad, 1, 1),
            (slide_w - pad, pad, -1, 1),
            (pad, slide_h - pad, 1, -1),
            (slide_w - pad, slide_h - pad, -1, -1),
        ):
            hx = cx if dx > 0 else cx - tick
            vy = cy if dy > 0 else cy - tick
            _add_rect(slide, hx, cy - 0.01, tick, 0.02, fill_rgb=accent_rgb)
            _add_rect(slide, cx - 0.01, vy, 0.02, tick, fill_rgb=accent_rgb)

    elif lang == "glass":
        # Lớp gradient vịnh sâu mô phỏng bằng các khối tròn/oval bán trong suốt tiết chế (không tím AI)
        _add_rect(
            slide, slide_w * 0.58, -0.8, slide_w * 0.52, slide_h * 0.72,
            fill_rgb=sec_rgb, shape_type=MSO_SHAPE.OVAL, fill_alpha=0.14,
        )
        _add_rect(
            slide, -1.0, slide_h * 0.52, slide_w * 0.44, slide_h * 0.62,
            fill_rgb=accent_rgb, shape_type=MSO_SHAPE.OVAL, fill_alpha=0.10,
        )
        if not is_cover:
            _add_rect(
                slide, slide_w * 0.76, slide_h * 0.64, slide_w * 0.30, slide_h * 0.42,
                fill_rgb=alt_rgb, shape_type=MSO_SHAPE.OVAL, fill_alpha=0.22,
            )

    elif lang == "swiss":
        if not is_cover:
            # Khối vuông đỏ tín hiệu góc trên trái + vạch lưới đen sắc
            _add_rect(slide, 0.0, 0.0, 0.42, 0.16, fill_rgb=accent_rgb)
            _add_rect(slide, 0.42, 0.0, slide_w - 0.42, 0.03, fill_rgb=sec_rgb)

    elif lang == "duotone":
        if not is_cover:
            # Dải in ấn xanh dầu dọc mép trái + khối nhấn cam góc trên phải
            _add_rect(slide, 0.0, 0.0, 0.14, slide_h, fill_rgb=sec_rgb)
            _add_rect(slide, slide_w - 1.35, 0.0, 1.35, 0.10, fill_rgb=accent_rgb)
            _add_rect(slide, 0.14, 0.0, slide_w - 1.49, 0.04, fill_rgb=sec_rgb)

    elif lang == "data_journalism":
        if not is_cover:
            # Thanh ticker vàng hổ phách + đoạn cyan mảnh trên cùng
            _add_rect(slide, 0.0, 0.0, slide_w * 0.72, 0.05, fill_rgb=accent_rgb)
            _add_rect(slide, slide_w * 0.72, 0.0, slide_w * 0.28, 0.05, fill_rgb=sec_rgb)

    else:  # editorial
        if not is_cover:
            # Đường kẻ tạp chí mảnh trên đỉnh (không băng màu nặng)
            _add_rect(slide, 0.55, 0.14, slide_w - 1.10, 0.02, fill_rgb=border_rgb)
            _add_rect(slide, 0.55, 0.14, 1.15, 0.035, fill_rgb=accent_rgb)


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
    """Vẽ thanh nhận định bên phải ít đóng khung, phân cấp chữ mạnh (khớp SlidePreview.qml)."""
    lang = _theme_lang(theme)
    surface_rgb = _hex_to_rgb(theme["surface_color"])
    border_rgb = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    sec_rgb = _hex_to_rgb(str(theme.get("accent_secondary") or theme["accent_color"]))
    font_name = theme["font_family"]
    mono_font = theme["mono_font"]
    alpha = _theme_alpha(theme)
    radius = int(theme.get("corner_radius") or 0)

    if lang == "glass":
        _add_rect(
            slide, left, top, width, height,
            fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85,
            corner_radius=radius, fill_alpha=alpha, border_alpha=0.55,
        )
    elif lang in ("blueprint", "data_journalism"):
        _add_rect(slide, left, top, width, height, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75)
        _add_rect(slide, left, top, width, 0.05, fill_rgb=accent_rgb)
    elif lang == "swiss":
        _add_rect(slide, left, top, 0.04, height, fill_rgb=sec_rgb)
    elif lang == "duotone":
        _add_rect(slide, left, top, width, 0.34, fill_rgb=sec_rgb)
    else:  # editorial: đường kẻ đứng mảnh bên trái, 0 hộp đóng khung
        _add_rect(slide, left, top, 0.018, height, fill_rgb=border_rgb)

    hdr_color = RGBColor(255, 255, 255) if lang == "duotone" else accent_rgb
    hdr_top = top + (0.04 if lang == "duotone" else 0.10)
    _add_textbox(
        slide, left + 0.16, hdr_top, width - 0.24, 0.28,
        title.upper(), font_name=mono_font if lang in ("blueprint", "data_journalism") else font_name,
        font_size=Pt(9.0), color=hdr_color, bold=True, valign=MSO_ANCHOR.MIDDLE,
    )
    if lang != "duotone":
        _add_rect(slide, left + 0.16, top + 0.40, width - 0.26, 0.015, fill_rgb=accent_rgb if lang == "swiss" else border_rgb)

    items = [str(b).strip() for b in (bullets or []) if str(b).strip()][:4]
    if not items:
        return
    row_top = top + 0.50
    avail = max(1.0, height - 0.56)
    row_h = min(1.08, avail / len(items))
    for i, item in enumerate(items):
        ry = row_top + i * row_h
        _add_textbox(
            slide, left + 0.16, ry + 0.02, 0.34, 0.28,
            f"{i + 1:02d}", font_name=mono_font, font_size=Pt(10.0), color=accent_rgb, bold=True,
        )
        _add_textbox(
            slide, left + 0.50, ry + 0.02, width - 0.60, row_h - 0.10,
            item[:145], font_name=font_name,
            font_size=_fit_font_size(item, 9.8, max_chars=95, min_pt=8.4),
            color=text_rgb,
        )
        if i < len(items) - 1:
            _add_rect(slide, left + 0.16, ry + row_h - 0.03, width - 0.26, 0.01, fill_rgb=border_rgb, fill_alpha=0.55)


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
    fill_alpha: float = 1.0,
    border_alpha: float = 1.0,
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
        Inches(max(0.015, width)),
        Inches(max(0.012, height)),
    )
    if use_round:
        try:
            shape.adjustments[0] = max(0.02, min(0.22, float(corner_radius) / 110.0))
        except Exception:
            pass
    if fill_rgb is not None:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_rgb
        if fill_alpha < 0.99:
            _apply_fill_alpha(shape, fill_alpha)
    else:
        shape.fill.background()
    if border_rgb is not None:
        shape.line.color.rgb = border_rgb
        shape.line.width = Pt(border_pt)
        if border_alpha < 0.99:
            _apply_line_alpha(shape, border_alpha)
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
    """Vẽ thanh đầu trang + chân trang theo ngôn ngữ thị giác từng theme; trả về (content_top, content_bottom)."""
    lang = _theme_lang(theme)
    font_name = theme["font_family"]
    title_font = str(theme.get("title_font_family") or font_name)
    title_base_pt = float(theme.get("title_font_size") or 22)
    card_radius = int(theme.get("corner_radius") or 0)
    alpha = _theme_alpha(theme)
    footer_pos = str(theme.get("footer_position") or "bottom-left").lower()
    logo_pos = str(theme.get("logo_position") or "").lower()
    mono_font = theme["mono_font"]
    surface = _hex_to_rgb(theme["surface_color"])
    border = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    muted_rgb = _hex_to_rgb(theme["muted_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    sec_rgb = _hex_to_rgb(str(theme.get("accent_secondary") or theme["accent_color"]))

    m = max(0.35, min(1.0, settings.margin_inches))
    if lang == "duotone":
        m = max(m, 0.58)
    cw = slide_w - 2 * m

    y = 0.24 if lang in ("editorial", "blueprint") else 0.18
    title_left_offset = 0.0
    if settings.logo_path and logo_pos == "top-left":
        if _try_add_logo(slide, settings.logo_path, m, y + 0.04, 0.36):
            title_left_offset = 0.85
    elif settings.logo_path and logo_pos == "top-right":
        _try_add_logo(slide, settings.logo_path, m + cw - 1.2, y + 0.04, 0.36)

    # Eyebrow / Header tinh tế theo ngôn ngữ theme
    layout_tag = str(slide_data.get("layout") or "").upper()
    if settings.header_enabled and (settings.header_text or settings.company_name or settings.confidentiality_label):
        hdr_parts = [
            p
            for p in (settings.company_name, settings.header_text, settings.confidentiality_label)
            if p
        ]
        eyebrow_txt = "  ·  ".join(hdr_parts)[:105]
    elif lang == "blueprint":
        eyebrow_txt = f"DWG // SHT {slide_number:02d}-{total_slides:02d} // {layout_tag}"
    elif lang == "swiss":
        eyebrow_txt = f"{slide_number:02d}  /  {layout_tag}"
    elif lang == "data_journalism":
        eyebrow_txt = f"DATA BRIEF  ·  {layout_tag}  ·  {slide_number:02d}/{total_slides:02d}"
    elif lang == "duotone":
        eyebrow_txt = f"PHẦN {slide_number:02d}  //  {layout_tag}"
    else:
        eyebrow_txt = f"BÁO CÁO ĐIỀU HÀNH  ·  {layout_tag}"

    _add_textbox(
        slide,
        m + title_left_offset,
        y,
        max(2.0, cw - 1.5 - title_left_offset),
        0.22,
        eyebrow_txt,
        font_name=mono_font if lang in ("blueprint", "data_journalism", "swiss") else font_name,
        font_size=Pt(8.2),
        color=accent_rgb if lang in ("swiss", "duotone", "blueprint") else muted_rgb,
        bold=(lang in ("swiss", "blueprint", "duotone")),
    )
    y += 0.22

    # Tiêu đề chính Action Title phân cấp mạnh
    title_txt = str(slide_data.get("title") or f"Slide {slide_number}").strip()
    title_w = max(2.0, cw - 1.45 - title_left_offset)
    eff_title_pt = title_base_pt if slide_w >= 11 else max(15.5, title_base_pt - 3.0)
    _add_textbox(
        slide,
        m + title_left_offset,
        y,
        title_w,
        0.54,
        title_txt[:115],
        font_name=title_font,
        font_size=_fit_font_size(title_txt, eff_title_pt, max_chars=54, min_pt=14.5),
        color=text_rgb,
        bold=True,
    )

    if logo_pos != "top-right" or not settings.logo_path:
        if lang == "swiss":
            _add_rect(slide, m + cw - 1.10, y + 0.06, 1.10, 0.30, fill_rgb=sec_rgb)
            _add_textbox(
                slide, m + cw - 1.10, y + 0.06, 1.10, 0.30,
                layout_tag, font_name=mono_font, font_size=Pt(8.2), color=RGBColor(255, 255, 255),
                bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            )
        elif lang == "duotone":
            _add_rect(slide, m + cw - 1.18, y + 0.06, 1.18, 0.30, fill_rgb=accent_rgb)
            _add_textbox(
                slide, m + cw - 1.18, y + 0.06, 1.18, 0.30,
                layout_tag, font_name=mono_font, font_size=Pt(8.2), color=RGBColor(255, 255, 255),
                bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            )
        else:
            _add_textbox(
                slide,
                m + cw - 1.35,
                y + 0.06,
                1.35,
                0.32,
                layout_tag,
                font_name=mono_font,
                font_size=Pt(8.5),
                color=accent_rgb if lang == "blueprint" else muted_rgb,
                bold=True,
                align=PP_ALIGN.RIGHT,
            )

    y += 0.54
    # Đường phân cách header đặc trưng từng theme
    if lang == "swiss":
        _add_rect(slide, m, y, cw, 0.032, fill_rgb=sec_rgb)
        _add_rect(slide, m, y, 1.40, 0.032, fill_rgb=accent_rgb)
    elif lang == "duotone":
        _add_rect(slide, m, y, cw, 0.025, fill_rgb=sec_rgb)
    elif lang == "editorial":
        _add_rect(slide, m, y, cw, 0.012, fill_rgb=border)
    elif lang == "blueprint":
        _add_rect(slide, m, y, cw, 0.016, fill_rgb=accent_rgb, fill_alpha=0.75)
    else:
        _add_rect(slide, m, y, cw, 0.015, fill_rgb=border, fill_alpha=0.8)
    y += 0.10

    # Câu dẫn kết luận (standfirst) — ít đóng khung kín! Ẩn ở slide `conclusion` / `tech-conclusion` để tránh lặp với Khối Quyết Định lớn
    conclusion = str(slide_data.get("conclusion") or "").strip()
    hide_standfirst = layout_tag == "CONCLUSION" or (
        layout_tag == "TECH-CONCLUSION" and bool((slide_data.get("tech_verdict") or {}).get("summary"))
    )
    if conclusion and not hide_standfirst:
        conc_h = 0.50 if slide_w >= 10 else 0.62
        if lang == "glass":
            _add_rect(
                slide, m, y, cw, conc_h,
                fill_rgb=surface, border_rgb=border, border_pt=0.75,
                corner_radius=min(10, card_radius), fill_alpha=alpha, border_alpha=0.55,
            )
            _add_rect(slide, m + 0.10, y + 0.10, 0.05, conc_h - 0.20, fill_rgb=accent_rgb)
            conc_x = m + 0.24
            conc_w = cw - 0.36
        elif lang == "blueprint":
            _add_rect(slide, m, y, 0.05, conc_h, fill_rgb=accent_rgb)
            _add_rect(slide, m + 0.05, y + conc_h - 0.01, cw - 0.05, 0.01, fill_rgb=border, fill_alpha=0.6)
            conc_x = m + 0.16
            conc_w = cw - 0.22
        else:
            # Editorial / Swiss / Data Journalism / Duotone: typographic standfirst không bọc khung hộp!
            _add_rect(slide, m, y + 0.05, 0.06, conc_h - 0.10, fill_rgb=accent_rgb)
            conc_x = m + 0.16
            conc_w = cw - 0.20

        _add_textbox(
            slide,
            conc_x,
            y + 0.02,
            conc_w,
            conc_h - 0.04,
            conclusion[:200],
            font_name=font_name,
            font_size=_fit_font_size(conclusion, 11.8, max_chars=118, min_pt=9.5),
            color=text_rgb if lang != "editorial" else muted_rgb,
            bold=(lang in ("data_journalism", "swiss")),
            valign=MSO_ANCHOR.MIDDLE,
        )
        y += conc_h + 0.14

    # Footer tinh tế theo setting & theme
    footer_h = 0.44 if settings.footer_enabled else 0.22
    content_bottom = slide_h - footer_h - 0.14

    if settings.footer_enabled:
        line_y = slide_h - 0.46
        _add_rect(
            slide, m, line_y, cw,
            0.02 if lang == "swiss" else 0.012,
            fill_rgb=sec_rgb if lang == "swiss" else border,
            fill_alpha=0.75,
        )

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
        footer_text_str = "  ·  ".join(left_parts)[:145]
        page_str = f"{slide_number:02d} / {total_slides:02d}"
        if footer_pos == "bottom-right":
            if settings.show_page_numbers:
                _add_textbox(
                    slide, m + logo_offset, line_y + 0.04, 1.5, 0.30, page_str,
                    font_name=mono_font, font_size=Pt(8.8), color=accent_rgb if lang == "swiss" else muted_rgb,
                    bold=True, align=PP_ALIGN.LEFT,
                )
            _add_textbox(
                slide, m + 1.6 + logo_offset, line_y + 0.04, max(1.5, cw - 1.65 - logo_offset), 0.30,
                footer_text_str, font_name=font_name, font_size=Pt(8.3), color=muted_rgb, align=PP_ALIGN.RIGHT,
            )
        else:
            _add_textbox(
                slide, m + logo_offset, line_y + 0.04, max(1.5, cw - 1.65 - logo_offset), 0.30,
                footer_text_str, font_name=font_name, font_size=Pt(8.3), color=muted_rgb, align=footer_align,
            )
            if settings.show_page_numbers:
                _add_textbox(
                    slide, m + cw - 1.5, line_y + 0.04, 1.5, 0.30, page_str,
                    font_name=mono_font, font_size=Pt(8.8), color=accent_rgb if lang in ("swiss", "blueprint") else muted_rgb,
                    bold=True, align=PP_ALIGN.RIGHT,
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
    lang = _theme_lang(theme)
    max_cols = min(len(headers), 8)
    headers = headers[:max_cols]
    max_rows = min(len(rows), 8)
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
    text_rgb = _hex_to_rgb(theme["text_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    sec_rgb = _hex_to_rgb(str(theme.get("accent_secondary") or theme["accent_color"]))
    font_name = theme["font_family"]
    mono_font = theme["mono_font"]

    # Header đậm theo hệ thiết kế riêng
    if lang == "duotone":
        hdr_bg = sec_rgb
        hdr_fg = RGBColor(255, 255, 255)
        hdr_fg_first = RGBColor(255, 255, 255)
        hl_bg = _hex_to_rgb("#FDE3D2")
    elif lang == "swiss":
        hdr_bg = _hex_to_rgb("#111317")
        hdr_fg = RGBColor(255, 255, 255)
        hdr_fg_first = RGBColor(255, 255, 255)
        hl_bg = _hex_to_rgb("#FEE2E2")
    elif lang == "blueprint":
        hdr_bg = _hex_to_rgb("#173A68")
        hdr_fg = accent_rgb
        hdr_fg_first = RGBColor(255, 255, 255)
        hl_bg = _hex_to_rgb("#3A2032")
    elif lang == "data_journalism":
        hdr_bg = _hex_to_rgb("#1B2538")
        hdr_fg = accent_rgb
        hdr_fg_first = RGBColor(255, 255, 255)
        hl_bg = _hex_to_rgb("#321B22")
    elif lang == "glass":
        hdr_bg = _hex_to_rgb("#1B3A4E")
        hdr_fg = accent_rgb
        hdr_fg_first = RGBColor(255, 255, 255)
        hl_bg = _hex_to_rgb("#36202A")
    else:  # editorial
        hdr_bg = _hex_to_rgb("#EDE6DA")
        hdr_fg = text_rgb
        hdr_fg_first = accent_rgb
        hl_bg = _hex_to_rgb("#FBE5DF")

    base_cell = 9.0 if table_style == "compact" else (10.5 if max_rows <= 6 and max_cols <= 6 else 9.0)
    cell_pt = Pt(base_cell)

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = hdr_bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = str(h_text)[:45].upper() if lang in ("swiss", "blueprint", "duotone") else str(h_text)[:45]
        run.font.name = mono_font if lang == "blueprint" else font_name
        run.font.size = Pt(base_cell + 0.3)
        run.font.bold = True
        run.font.color.rgb = hdr_fg_first if c_idx == 0 else hdr_fg

    for r_idx, row in enumerate(rows, start=1):
        has_red_status = any(
            str(c).strip().upper() in ("NGUY CƠ", "RED", "CRITICAL", "KHÔNG ĐẠT", "FAIL")
            for c in row
        )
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

            is_numeric = bool(val) and all(ch in "0123456789.,+-±/%()° hspmkwvnbarcµ~–—" for ch in val.lower()) and any(
                ch.isdigit() for ch in val
            )
            p.alignment = PP_ALIGN.RIGHT if is_numeric else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val[:64]
            run.font.name = mono_font if (is_numeric or lang == "blueprint") else font_name
            run.font.size = cell_pt

            upper_val = val.upper()
            is_light = bool(theme.get("is_light"))
            if upper_val in ("NGUY CƠ", "RED", "ĐỎ", "CRITICAL", "KHÔNG ĐẠT", "FAIL"):
                run.font.color.rgb = _hex_to_rgb("#B91C1C" if is_light else "#F87171")
                run.font.bold = True
            elif upper_val in ("CẢNH BÁO", "AMBER", "VÀNG", "WARNING", "ĐẠT CÓ ĐIỀU KIỆN") or "CAO (" in upper_val:
                run.font.color.rgb = _hex_to_rgb("#8C5200" if is_light else "#FBBF24")
                run.font.bold = True
            elif upper_val in ("ĐẠT", "ĐẠT CHUẨN", "PASS", "GREEN", "XANH", "OK"):
                run.font.color.rgb = _hex_to_rgb("#147236" if is_light else "#34D399")
                run.font.bold = True
            else:
                run.font.color.rgb = text_rgb
                if c_idx == 0:
                    run.font.bold = True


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


def _render_cover_slide(
    slide: Any,
    slide_data: dict[str, Any],
    total_slides: int,
    theme: dict[str, Any],
    report_title: str,
    report_subtitle: str,
    slide_w: float,
    slide_h: float,
    settings: ReportSettings,
) -> None:
    """Dựng 6 kiểu trang bìa full-bleed hoàn toàn khác biệt theo từng ngôn ngữ thiết kế."""
    lang = _theme_lang(theme)
    surface_rgb = _hex_to_rgb(theme["surface_color"])
    surface_alt_rgb = _hex_to_rgb(theme["surface_alt_color"])
    border_rgb = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    muted_rgb = _hex_to_rgb(theme["muted_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    sec_rgb = _hex_to_rgb(str(theme.get("accent_secondary") or theme["accent_color"]))
    font_name = theme["font_family"]
    title_font = str(theme.get("title_font_family") or font_name)
    mono_font = theme["mono_font"]
    alpha = _theme_alpha(theme)
    radius = int(theme.get("corner_radius") or 0)
    m = max(0.45, min(1.0, settings.margin_inches))

    cover_title = str(slide_data.get("title") or report_title or "Báo cáo Công nghiệp")
    sub_txt = str(slide_data.get("conclusion") or report_subtitle or "").strip()
    meta_bullets = list(slide_data.get("bullets") or [])
    if settings.author_name:
        meta_bullets.append(f"Người lập: {settings.author_name}")
    if settings.show_date:
        meta_bullets.append(f"Ngày phát hành: {settings.date_text or datetime.now().strftime('%Y-%m-%d')}")
    source_txt = str(slide_data.get("source") or settings.footer_text or "Industrial Report Studio")

    badge_parts = ["INDUSTRIAL REPORT STUDIO"]
    if settings.company_name:
        badge_parts.append(settings.company_name.upper())
    if settings.confidentiality_label:
        badge_parts.append(settings.confidentiality_label.upper())
    eyebrow = "  ·  ".join(badge_parts)

    if lang == "editorial":
        right_w = slide_w * 0.36
        right_x = slide_w - right_w
        _add_rect(slide, right_x, 0.0, right_w, slide_h, fill_rgb=sec_rgb)
        _add_rect(slide, right_x, 0.0, 0.09, slide_h, fill_rgb=accent_rgb)
        _add_rect(slide, right_x + 0.45, slide_h * 0.14, right_w - 0.90, 0.02, fill_rgb=RGBColor(247, 243, 236), fill_alpha=0.45)
        _add_textbox(
            slide, right_x + 0.45, slide_h * 0.17, right_w - 0.90, 0.36,
            "EDITION // 2026", font_name=mono_font, font_size=Pt(9.5), color=RGBColor(247, 243, 236), bold=True,
        )
        _add_textbox(
            slide, right_x + 0.38, slide_h * 0.28, right_w - 0.76, 1.85,
            "Q4", font_name=title_font, font_size=Pt(86), color=RGBColor(247, 243, 236), bold=True,
        )
        _add_rect(slide, right_x + 0.45, slide_h * 0.57, 1.35, 0.06, fill_rgb=accent_rgb)
        _add_textbox(
            slide, right_x + 0.45, slide_h * 0.62, right_w - 0.90, 1.5,
            "BÁO CÁO ĐIỀU HÀNH\n& HIỆU SUẤT VẬN HÀNH",
            font_name=font_name, font_size=Pt(12.5), color=RGBColor(235, 229, 218), bold=True,
        )

        left_w = right_x - m - 0.45
        _add_rect(slide, m, 0.55, left_w, 0.02, fill_rgb=border_rgb)
        _add_rect(slide, m, 0.55, 1.35, 0.045, fill_rgb=accent_rgb)
        _add_textbox(slide, m, 0.72, left_w, 0.30, eyebrow, font_name=mono_font, font_size=Pt(8.8), color=accent_rgb, bold=True)
        _add_textbox(
            slide, m, 1.25, left_w, 2.35, cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 36 if slide_w >= 11 else 28, max_chars=42, min_pt=21),
            color=text_rgb, bold=True,
        )
        if sub_txt:
            _add_textbox(
                slide, m, 3.68, left_w, 0.85, sub_txt,
                font_name=font_name, font_size=_fit_font_size(sub_txt, 13.5, max_chars=110, min_pt=10.5),
                color=muted_rgb,
            )
        _add_rect(slide, m, 4.72, left_w, 0.015, fill_rgb=border_rgb)
        for i, mb in enumerate(meta_bullets[:4]):
            ri, ci = divmod(i, 2)
            mx = m + ci * (left_w * 0.51)
            my = 4.90 + ri * 0.72
            _add_textbox(slide, mx, my, left_w * 0.48, 0.64, str(mb)[:95], font_name=font_name, font_size=Pt(9.8), color=text_rgb)

    elif lang == "data_journalism":
        _add_rect(slide, 0.0, 0.0, slide_w * 0.68, 0.10, fill_rgb=accent_rgb)
        _add_rect(slide, slide_w * 0.68, 0.0, slide_w * 0.32, 0.10, fill_rgb=sec_rgb)
        bar_base_x = slide_w * 0.68
        bar_base_y = slide_h * 0.78
        bar_heights = [1.4, 2.1, 1.75, 2.95, 2.4, 3.45, 2.8]
        for idx, bh in enumerate(bar_heights):
            bx = bar_base_x + idx * 0.52
            col = accent_rgb if idx == 5 else (sec_rgb if idx == 3 else surface_alt_rgb)
            _add_rect(slide, bx, bar_base_y - bh, 0.36, bh, fill_rgb=col)
        _add_rect(slide, bar_base_x - 0.15, bar_base_y - 2.65, 3.85, 0.025, fill_rgb=sec_rgb)
        _add_textbox(
            slide, bar_base_x, bar_base_y + 0.12, 3.6, 0.32,
            "LIVE TELEMETRY  ·  TARGET BENCHMARK", font_name=mono_font, font_size=Pt(8.2), color=sec_rgb, bold=True,
        )

        left_w = slide_w * 0.60 - m
        _add_textbox(slide, m, 0.62, left_w, 0.30, eyebrow, font_name=mono_font, font_size=Pt(9.0), color=accent_rgb, bold=True)
        _add_rect(slide, m, 1.00, 0.10, 2.45, fill_rgb=accent_rgb)
        _add_textbox(
            slide, m + 0.24, 1.00, left_w - 0.24, 2.45, cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 35 if slide_w >= 11 else 27, max_chars=42, min_pt=20),
            color=text_rgb, bold=True,
        )
        if sub_txt:
            _add_textbox(
                slide, m + 0.24, 3.60, left_w - 0.24, 0.85, sub_txt,
                font_name=font_name, font_size=_fit_font_size(sub_txt, 13.0, max_chars=115, min_pt=10.5),
                color=muted_rgb,
            )
        _add_rect(slide, m, 4.68, left_w, 0.015, fill_rgb=border_rgb)
        for i, mb in enumerate(meta_bullets[:4]):
            my = 4.86 + i * 0.42
            _add_textbox(slide, m, my, 0.36, 0.34, f"0{i + 1}", font_name=mono_font, font_size=Pt(9.0), color=sec_rgb, bold=True)
            _add_textbox(slide, m + 0.40, my, left_w - 0.40, 0.34, str(mb)[:105], font_name=font_name, font_size=Pt(10.0), color=text_rgb)

    elif lang == "swiss":
        red_w = slide_w * 0.34
        red_x = slide_w - red_w
        _add_rect(slide, red_x, 0.0, red_w, slide_h * 0.72, fill_rgb=accent_rgb)
        _add_rect(slide, red_x, slide_h * 0.72, red_w, slide_h * 0.28, fill_rgb=sec_rgb)
        _add_textbox(
            slide, red_x + 0.35, 0.35, red_w - 0.70, 2.20,
            "01", font_name=title_font, font_size=Pt(96), color=RGBColor(255, 255, 255), bold=True,
        )
        _add_textbox(
            slide, red_x + 0.38, slide_h * 0.76, red_w - 0.76, 1.20,
            "SWISS INDUSTRIAL\nSYSTEM REPORT\n2026 // REV 2.0",
            font_name=mono_font, font_size=Pt(10.0), color=RGBColor(255, 255, 255), bold=True,
        )

        left_w = red_x - m - 0.40
        _add_rect(slide, m, 0.55, left_w, 0.05, fill_rgb=sec_rgb)
        _add_textbox(slide, m, 0.72, left_w, 0.30, eyebrow, font_name=mono_font, font_size=Pt(9.0), color=accent_rgb, bold=True)
        _add_textbox(
            slide, m, 1.25, left_w, 2.50, cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 36 if slide_w >= 11 else 28, max_chars=40, min_pt=21),
            color=text_rgb, bold=True,
        )
        _add_rect(slide, m, 3.88, left_w, 0.03, fill_rgb=sec_rgb)
        if sub_txt:
            _add_textbox(
                slide, m, 4.06, left_w, 0.80, sub_txt,
                font_name=font_name, font_size=_fit_font_size(sub_txt, 13.0, max_chars=110, min_pt=10.5),
                color=muted_rgb,
            )
        for i, mb in enumerate(meta_bullets[:4]):
            ri, ci = divmod(i, 2)
            mx = m + ci * (left_w * 0.51)
            my = 5.05 + ri * 0.65
            _add_rect(slide, mx, my + 0.06, 0.14, 0.14, fill_rgb=accent_rgb if i == 0 else sec_rgb)
            _add_textbox(slide, mx + 0.24, my, left_w * 0.46, 0.58, str(mb)[:90], font_name=font_name, font_size=Pt(9.6), color=text_rgb)

    elif lang == "blueprint":
        _add_textbox(
            slide, m, 0.42, slide_w - 2 * m, 0.28,
            f"◄─── {slide_w:.2f}\" × {slide_h:.2f}\"  //  {eyebrow}  ───►",
            font_name=mono_font, font_size=Pt(8.5), color=accent_rgb, bold=True,
        )
        _add_rect(slide, m, 0.78, slide_w - 2 * m, 0.02, fill_rgb=accent_rgb)
        _add_textbox(
            slide, m, 1.15, slide_w * 0.68, 2.35, cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 34 if slide_w >= 11 else 26, max_chars=44, min_pt=20),
            color=text_rgb, bold=True,
        )
        if sub_txt:
            _add_textbox(
                slide, m, 3.62, slide_w * 0.64, 0.85, sub_txt,
                font_name=font_name, font_size=_fit_font_size(sub_txt, 13.0, max_chars=115, min_pt=10.5),
                color=muted_rgb,
            )
        for i, mb in enumerate(meta_bullets[:4]):
            my = 4.72 + i * 0.42
            _add_textbox(slide, m, my, 0.75, 0.34, f"[REF-0{i + 1}]", font_name=mono_font, font_size=Pt(8.5), color=accent_rgb, bold=True)
            _add_textbox(slide, m + 0.82, my, slide_w * 0.52, 0.34, str(mb)[:95], font_name=font_name, font_size=Pt(9.8), color=text_rgb)

        tb_w = 3.85
        tb_h = 2.05
        tb_x = slide_w - m - tb_w
        tb_y = slide_h - 0.72 - tb_h
        _add_rect(slide, tb_x, tb_y, tb_w, tb_h, fill_rgb=surface_rgb, border_rgb=accent_rgb, border_pt=1.0)
        _add_rect(slide, tb_x, tb_y + 0.42, tb_w, 0.015, fill_rgb=accent_rgb)
        _add_rect(slide, tb_x, tb_y + 1.05, tb_w, 0.015, fill_rgb=border_rgb)
        _add_rect(slide, tb_x + tb_w * 0.5, tb_y + 1.05, 0.015, tb_h - 1.05, fill_rgb=border_rgb)
        _add_textbox(slide, tb_x + 0.14, tb_y + 0.06, tb_w - 0.28, 0.32, "TECHNICAL TITLE BLOCK", font_name=mono_font, font_size=Pt(9.0), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
        _add_textbox(slide, tb_x + 0.14, tb_y + 0.48, tb_w - 0.28, 0.50, f"DWG NO: IRS-2026-Q4\nSHEETS: {total_slides:02d}  //  SCALE 16:9", font_name=mono_font, font_size=Pt(8.8), color=text_rgb)
        _add_textbox(slide, tb_x + 0.14, tb_y + 1.15, tb_w * 0.46, 0.78, "STATUS\nAPPROVED", font_name=mono_font, font_size=Pt(8.8), color=sec_rgb, bold=True)
        _add_textbox(slide, tb_x + tb_w * 0.52, tb_y + 1.15, tb_w * 0.46, 0.78, "REV\n2.0 / STD", font_name=mono_font, font_size=Pt(8.8), color=muted_rgb, bold=True)

    elif lang == "glass":
        panel_x = m + 0.15
        panel_y = 0.75
        panel_w = slide_w * 0.64
        panel_h = slide_h - 1.75
        _add_rect(
            slide, panel_x + 0.12, panel_y + 0.14, panel_w, panel_h,
            fill_rgb=_hex_to_rgb("#040B12"), corner_radius=radius, fill_alpha=0.35,
        )
        _add_rect(
            slide, panel_x, panel_y, panel_w, panel_h,
            fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0,
            corner_radius=radius, fill_alpha=alpha, border_alpha=0.72,
        )
        _add_rect(slide, panel_x + 0.32, panel_y + 0.36, 0.95, 0.08, fill_rgb=accent_rgb)
        _add_textbox(slide, panel_x + 0.32, panel_y + 0.56, panel_w - 0.64, 0.30, eyebrow, font_name=mono_font, font_size=Pt(8.8), color=accent_rgb, bold=True)
        _add_textbox(
            slide, panel_x + 0.32, panel_y + 0.98, panel_w - 0.64, 2.35, cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 33 if slide_w >= 11 else 26, max_chars=42, min_pt=20),
            color=text_rgb, bold=True,
        )
        if sub_txt:
            _add_textbox(
                slide, panel_x + 0.32, panel_y + 3.45, panel_w - 0.64, 1.0, sub_txt,
                font_name=font_name, font_size=_fit_font_size(sub_txt, 13.0, max_chars=115, min_pt=10.5),
                color=muted_rgb,
            )

        side_x = panel_x + panel_w - 0.35
        side_w = slide_w - m - side_x
        for i, mb in enumerate(meta_bullets[:4]):
            sy = 1.15 + i * 1.18
            _add_rect(
                slide, side_x, sy, side_w, 1.02,
                fill_rgb=surface_alt_rgb, border_rgb=accent_rgb if i == 0 else border_rgb,
                border_pt=0.9, corner_radius=min(12, radius), fill_alpha=0.80, border_alpha=0.65,
            )
            _add_textbox(slide, side_x + 0.18, sy + 0.12, side_w - 0.36, 0.24, f"0{i + 1}", font_name=mono_font, font_size=Pt(8.5), color=accent_rgb, bold=True)
            _add_textbox(slide, side_x + 0.18, sy + 0.36, side_w - 0.36, 0.58, str(mb)[:85], font_name=font_name, font_size=Pt(9.5), color=text_rgb)

    else:  # duotone
        poster_w = slide_w * 0.40
        poster_x = slide_w - poster_w
        _add_rect(slide, 0.0, 0.0, 0.24, slide_h, fill_rgb=accent_rgb)
        _add_rect(slide, poster_x, 0.0, poster_w, slide_h, fill_rgb=sec_rgb)
        _add_rect(
            slide, poster_x + 0.55, slide_h * 0.14, poster_w - 1.10, poster_w - 1.10,
            fill_rgb=accent_rgb, shape_type=MSO_SHAPE.OVAL,
        )
        _add_textbox(
            slide, poster_x + 0.55, slide_h * 0.25, poster_w - 1.10, 1.45,
            "Q4", font_name=title_font, font_size=Pt(74), color=RGBColor(252, 249, 242),
            bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
        )
        _add_rect(slide, poster_x + 0.45, slide_h * 0.68, poster_w - 0.90, 0.06, fill_rgb=RGBColor(245, 241, 232))
        _add_textbox(
            slide, poster_x + 0.45, slide_h * 0.72, poster_w - 0.90, 1.20,
            "DUOTONE PRODUCTION\nOPERATIONS DECK", font_name=mono_font, font_size=Pt(10.5),
            color=RGBColor(245, 241, 232), bold=True,
        )

        left_x = 0.68
        left_w = poster_x - left_x - 0.42
        _add_rect(slide, left_x, 0.62, 2.45, 0.34, fill_rgb=sec_rgb)
        _add_textbox(
            slide, left_x + 0.12, 0.62, 2.25, 0.34, "OPERATIONS REPORT",
            font_name=mono_font, font_size=Pt(8.8), color=RGBColor(255, 255, 255), bold=True, valign=MSO_ANCHOR.MIDDLE,
        )
        _add_textbox(
            slide, left_x, 1.18, left_w, 2.45, cover_title,
            font_name=title_font,
            font_size=_fit_font_size(cover_title, 35 if slide_w >= 11 else 27, max_chars=40, min_pt=20),
            color=text_rgb, bold=True,
        )
        if sub_txt:
            _add_textbox(
                slide, left_x, 3.72, left_w, 0.85, sub_txt,
                font_name=font_name, font_size=_fit_font_size(sub_txt, 13.0, max_chars=110, min_pt=10.5),
                color=muted_rgb,
            )
        _add_rect(slide, left_x, 4.72, left_w, 0.035, fill_rgb=accent_rgb)
        for i, mb in enumerate(meta_bullets[:4]):
            ri, ci = divmod(i, 2)
            mx = left_x + ci * (left_w * 0.51)
            my = 4.92 + ri * 0.68
            _add_textbox(slide, mx, my, left_w * 0.48, 0.62, f"▪  {str(mb)[:90]}", font_name=font_name, font_size=Pt(9.8), color=text_rgb)

    if settings.logo_path:
        _try_add_logo(slide, settings.logo_path, m, slide_h - 0.92, 0.36)

    foot_x = 0.68 if lang == "duotone" else m
    _add_textbox(
        slide, foot_x, slide_h - 0.52, slide_w * 0.56, 0.32, source_txt,
        font_name=font_name, font_size=Pt(8.6), color=muted_rgb,
    )
    if settings.show_page_numbers:
        pg_col = RGBColor(245, 241, 232) if lang in ("editorial", "swiss", "duotone") else muted_rgb
        _add_textbox(
            slide, slide_w - m - 1.5, slide_h - 0.52, 1.5, 0.32,
            f"01 / {total_slides:02d}", font_name=mono_font, font_size=Pt(9.0),
            color=pg_col, bold=True, align=PP_ALIGN.RIGHT,
        )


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
    """Xuất PPTX từ ĐÚNG scene live view hiển thị — mọi layout, một nguồn dựng."""
    scene = compile_scene(slide_data, theme, number=slide_number, total=total_slides,
                          slide_w_in=slide_w, slide_h_in=slide_h, logo_path=settings.logo_path)
    _set_slide_background(slide, _hex_to_rgb(scene["background"]))
    render_scene_pptx(slide, scene, slide_w, slide_h)
    from app.graphics import _add_scene_logo
    _add_scene_logo(slide, scene, slide_w, slide_h)
    notes_txt = str(slide_data.get("notes") or "").strip()
    if settings.speaker_notes_enabled and notes_txt:
        slide.notes_slide.notes_text_frame.text = notes_txt


def _render_slide_content_legacy(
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
    """Vẽ đầy đủ nội dung 1 slide theo 14 archetype × 6 ngôn ngữ thiết kế riêng biệt."""
    # WYSIWYG: slide đồ họa dựng từ đúng scene mà live view hiển thị.
    scene = compile_scene(slide_data, theme, number=slide_number, total=total_slides)
    if scene is not None:
        _set_slide_background(slide, _hex_to_rgb(scene["background"]))
        render_scene_pptx(slide, scene, slide_w, slide_h)
        return
    lang = _theme_lang(theme)
    bg_rgb = _hex_to_rgb(theme["bg_color"])
    surface_rgb = _hex_to_rgb(theme["surface_color"])
    surface_alt_rgb = _hex_to_rgb(theme["surface_alt_color"])
    border_rgb = _hex_to_rgb(theme["border_color"])
    text_rgb = _hex_to_rgb(theme["text_color"])
    muted_rgb = _hex_to_rgb(theme["muted_color"])
    accent_rgb = _hex_to_rgb(theme["accent_color"])
    sec_rgb = _hex_to_rgb(str(theme.get("accent_secondary") or theme["accent_color"]))
    font_name = theme["font_family"]
    title_font = str(theme.get("title_font_family") or font_name)
    mono_font = theme["mono_font"]
    base_pt = float(theme.get("base_font_size", 13))
    card_radius = int(theme.get("corner_radius") or 0)
    alpha = _theme_alpha(theme)

    m = max(0.35, min(1.0, settings.margin_inches))
    if lang == "duotone":
        m = max(m, 0.58)
    cw = slide_w - 2 * m

    _set_slide_background(slide, bg_rgb)
    layout = str(slide_data.get("layout") or "agenda").lower()
    _render_slide_motif(slide, theme, slide_w, slide_h, is_cover=(layout == "cover"))

    if layout == "cover":
        _render_cover_slide(
            slide, slide_data, total_slides, theme, report_title, report_subtitle, slide_w, slide_h, settings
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
                grid_h = avail_h * (0.74 if slide_data.get("bullets") else 0.95)
                gap = 0.24 if lang == "editorial" else (0.14 if lang == "swiss" else 0.20)
                if variant == "hero_stat_3" and not is_portrait and count >= 2:
                    grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=m)
                    hx, hw = grid.span(0, 5)
                    rx, rw = grid.span(5, 7)
                    hero = kpis[0]
                    rag_code = str(hero.get("rag") or "amber").lower()
                    rag_hex, _ = _rag_style(rag_code, is_light=bool(theme.get("is_light")))
                    rag_rgb = _hex_to_rgb(rag_hex)
                    _add_rect(
                        slide, hx, top, hw, grid_h,
                        fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0,
                        corner_radius=card_radius, fill_alpha=alpha,
                    )
                    _add_rect(slide, hx, top, hw, 0.10, fill_rgb=rag_rgb)
                    _add_textbox(slide, hx + 0.2, top + 0.22, hw - 0.4, 0.42, str(hero.get("label") or "KPI"), font_name=font_name, font_size=Pt(13.0), color=muted_rgb, bold=True)
                    hval = f"{hero.get('value', '—')} {hero.get('unit', '')}".strip()
                    _add_textbox(slide, hx + 0.2, top + grid_h * 0.22, hw - 0.4, grid_h * 0.36, hval, font_name=title_font if lang == "editorial" else font_name, font_size=_fit_font_size(hval, 42, max_chars=9, min_pt=22), color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                    if hero.get("delta"):
                        _add_textbox(slide, hx + 0.2, top + grid_h * 0.62, hw - 0.4, 0.40, str(hero["delta"]), font_name=mono_font, font_size=Pt(11.0), color=rag_rgb, bold=True)
                    _add_rag_chip(slide, hx + 0.2, top + grid_h - 0.44, 1.32, 0.28, rag_code, font_name=mono_font, is_light=bool(theme.get("is_light")))

                    sub_kpis = kpis[1:]
                    sub_h = (grid_h - gap * (len(sub_kpis) - 1)) / max(1, len(sub_kpis))
                    for s_i, skpi in enumerate(sub_kpis):
                        sy = top + s_i * (sub_h + gap)
                        s_code = str(skpi.get("rag") or "amber").lower()
                        srag, _ = _rag_style(s_code, is_light=bool(theme.get("is_light")))
                        _add_rect(slide, rx, sy, rw, sub_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85, corner_radius=card_radius, fill_alpha=alpha)
                        _add_rect(slide, rx, sy, 0.08, sub_h, fill_rgb=_hex_to_rgb(srag))
                        _add_textbox(slide, rx + 0.20, sy + 0.08, rw * 0.55, 0.34, str(skpi.get("label") or "KPI"), font_name=font_name, font_size=Pt(10.5), color=muted_rgb, bold=True)
                        sval = f"{skpi.get('value', '—')} {skpi.get('unit', '')}".strip()
                        _add_textbox(slide, rx + 0.20, sy + 0.42, rw * 0.55, max(0.45, sub_h - 0.52), sval, font_name=font_name, font_size=_fit_font_size(sval, 24, max_chars=12, min_pt=14), color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                        if skpi.get("delta"):
                            _add_textbox(slide, rx + rw * 0.60, sy + 0.14, rw * 0.36, 0.38, str(skpi["delta"]), font_name=mono_font, font_size=Pt(9.5), color=_hex_to_rgb(srag), align=PP_ALIGN.RIGHT)
                        _add_rag_chip(slide, rx + rw - 1.34, sy + sub_h - 0.36, 1.20, 0.25, s_code, font_name=mono_font, is_light=bool(theme.get("is_light")))
                    rows_n = 1
                    card_h = grid_h
                else:
                    cols = 2 if (is_portrait and count > 2) else count
                    rows_n = (count + cols - 1) // cols
                    card_w = (cw - gap * (cols - 1)) / cols
                    card_h = min(2.3 if variant == "strip_compact" else 3.65, (grid_h - gap * (rows_n - 1)) / rows_n)

                    for idx, kpi in enumerate(kpis):
                        r_i, c_i = divmod(idx, cols)
                        left = m + c_i * (card_w + gap)
                        cy = top + r_i * (card_h + gap)
                        rag_code = str(kpi.get("rag") or "amber").lower()
                        rag_hex, _ = _rag_style(rag_code, is_light=bool(theme.get("is_light")))
                        rag_rgb = _hex_to_rgb(rag_hex)

                        if lang == "editorial":
                            _add_rect(slide, left, cy, card_w, 0.045, fill_rgb=rag_rgb)
                            if c_i > 0:
                                _add_rect(slide, left - gap * 0.5, cy + 0.08, 0.012, card_h - 0.14, fill_rgb=border_rgb)
                        elif lang == "swiss":
                            _add_rect(slide, left, cy, card_w, card_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.9, corner_radius=0)
                            _add_rect(slide, left, cy, card_w, 0.10, fill_rgb=accent_rgb if rag_code == "red" else sec_rgb)
                        elif lang == "blueprint":
                            _add_rect(slide, left, cy, card_w, card_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85, corner_radius=0)
                            _add_rect(slide, left, cy, 0.22, 0.03, fill_rgb=accent_rgb)
                            _add_rect(slide, left, cy, 0.03, 0.22, fill_rgb=accent_rgb)
                            _add_rect(slide, left + card_w - 0.22, cy + card_h - 0.03, 0.22, 0.03, fill_rgb=accent_rgb)
                        elif lang == "glass":
                            _add_rect(
                                slide, left, cy, card_w, card_h,
                                fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.9,
                                corner_radius=card_radius, fill_alpha=alpha, border_alpha=0.65,
                            )
                            _add_rect(slide, left + 0.18, cy + 0.06, card_w - 0.36, 0.045, fill_rgb=rag_rgb)
                        elif lang == "duotone":
                            _add_rect(slide, left, cy, card_w, card_h, fill_rgb=surface_rgb, border_rgb=sec_rgb, border_pt=1.0, corner_radius=card_radius)
                            _add_rect(slide, left, cy, card_w, 0.12, fill_rgb=accent_rgb if rag_code == "red" else sec_rgb)
                        else:
                            _add_rect(slide, left, cy, card_w, card_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75, corner_radius=card_radius)
                            _add_rect(slide, left, cy, card_w, 0.06, fill_rgb=rag_rgb)

                        pad_x = 0.04 if lang == "editorial" else 0.14
                        lbl_txt = f"[{idx + 1:02d}] {kpi.get('label') or 'KPI'}" if lang == "blueprint" else str(kpi.get("label") or "KPI")
                        _add_textbox(
                            slide, left + pad_x, cy + 0.16, max(1.0, card_w - 1.24 - pad_x), 0.34,
                            lbl_txt.upper() if lang in ("swiss", "data_journalism", "blueprint") else lbl_txt,
                            font_name=mono_font if lang == "blueprint" else font_name,
                            font_size=Pt(9.5 if lang in ("swiss", "blueprint") else 10.2),
                            color=muted_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )
                        _add_rag_chip(
                            slide, left + card_w - 1.12, cy + 0.19, 1.02, 0.24, rag_code, font_name=mono_font,
                            is_light=bool(theme.get("is_light")),
                        )

                        val_str = f"{kpi.get('value', '—')} {kpi.get('unit', '')}".strip()
                        hero_font = title_font if lang == "editorial" else font_name
                        _add_textbox(
                            slide, left + pad_x, cy + 0.54, card_w - 2 * pad_x, 0.68,
                            val_str, font_name=hero_font,
                            font_size=_fit_font_size(val_str, 30 if lang in ("editorial", "swiss", "duotone") else 27, max_chars=9, min_pt=16),
                            color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )

                        delta_txt = str(kpi.get("delta") or "").strip()
                        target_txt = str(kpi.get("target") or "").strip()
                        if delta_txt:
                            _add_textbox(slide, left + pad_x, cy + 1.24, card_w - 2 * pad_x, 0.26, delta_txt, font_name=mono_font, font_size=Pt(9.0), color=rag_rgb, bold=True)
                        if target_txt:
                            _add_textbox(slide, left + pad_x, cy + 1.48, card_w - 2 * pad_x, 0.24, target_txt, font_name=font_name, font_size=Pt(8.6), color=muted_rgb)

                        if card_h >= 2.55:
                            spark_y = cy + 1.76
                            spark_h = 0.52
                            _render_native_sparkline_bars(
                                slide, left + pad_x, spark_y, card_w - 2 * pad_x, spark_h,
                                kpi.get("sparkline") or [],
                                bar_rgb=rag_rgb, bg_rgb=surface_alt_rgb, border_rgb=border_rgb,
                            )
                            prog = kpi.get("progress")
                            if prog is None:
                                prog = 96.0 if rag_code == "green" else (64.0 if rag_code == "red" else 84.0)
                            _render_native_progress_bar(
                                slide, left + pad_x, spark_y + spark_h + 0.10, card_w - 2 * pad_x, 0.075,
                                float(prog), fill_rgb=rag_rgb, track_rgb=surface_alt_rgb,
                            )
                            reason_txt = str(kpi.get("reason") or "").strip()
                            if reason_txt:
                                _add_rect(slide, left + pad_x, spark_y + spark_h + 0.25, card_w - 2 * pad_x, 0.012, fill_rgb=border_rgb)
                                _add_textbox(
                                    slide, left + pad_x, spark_y + spark_h + 0.30, card_w - 2 * pad_x,
                                    max(0.32, card_h - (spark_y - cy + spark_h + 0.34)),
                                    reason_txt[:110], font_name=font_name, font_size=Pt(8.6), color=muted_rgb,
                                )

                bullets = slide_data.get("bullets") or []
                if bullets:
                    box_top = top + rows_n * card_h + (rows_n - 1) * gap + 0.16
                    box_h = max(0.60, bottom - box_top)
                    if lang == "editorial":
                        _add_rect(slide, m, box_top, cw, 0.015, fill_rgb=border_rgb)
                        _add_rect(slide, m, box_top, 0.08, box_h, fill_rgb=accent_rgb)
                    else:
                        _add_rect(
                            slide, m, box_top, cw, box_h,
                            fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.65,
                            corner_radius=card_radius, fill_alpha=alpha,
                        )
                    _add_bullets_box(
                        slide, m + 0.14, box_top + 0.05, cw - 0.28, box_h - 0.10,
                        bullets, font_name=font_name, base_pt=10.8, color=text_rgb, accent=accent_rgb, max_items=3,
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
            code_hdr = f"{code_file or 'source_code'}  //  {code_lang}"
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
                        bullets, font_name=font_name, base_pt=10.5, color=text_rgb, accent=accent_rgb, max_items=5,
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
                    str(slide_data.get("right_title") or "Tham số & Luồng xử lý"),
                    font_name=font_name, font_size=Pt(11.5), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                )
                _add_bullets_box(
                    slide, ex + 0.14, top + 0.48, exp_w - 0.28, avail_h - 0.58,
                    bullets, font_name=font_name, base_pt=base_pt - 1.0, color=text_rgb, accent=accent_rgb, max_items=5,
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
                has_meta = any(
                    bool(st.get("input") or st.get("output") or st.get("duration") or st.get("owner"))
                    for st in steps
                )
                # Cân đối mật độ thẻ bước & co dải đáy chặt lại (không còn khoảng rỗng ở khối Kiểm soát quy trình)
                strip_target_h = min(1.22, max(0.95, avail_h * 0.24))
                step_h = max(2.2, avail_h - strip_target_h - 0.16)
                use_chevron = lang in ("swiss", "duotone", "data_journalism", "glass")
                gap = 0.08 if use_chevron else 0.24
                step_w = (cw - gap * (n - 1)) / n

                if not use_chevron:
                    _add_rect(slide, m + 0.20, top + 0.30, cw - 0.40, 0.025, fill_rgb=accent_rgb if lang == "blueprint" else border_rgb)

                for i, st in enumerate(steps):
                    sx = m + i * (step_w + gap)
                    rag_code = str(st.get("rag") or "amber").lower()
                    rag_hex, _ = _rag_style(rag_code, is_light=bool(theme.get("is_light")))
                    rag_rgb = _hex_to_rgb(rag_hex)
                    step_num = str(st.get("step") or f"0{i + 1}")
                    dur_txt = str(st.get("duration") or "").strip()
                    owner_txt = str(st.get("owner") or "").strip()
                    in_txt = str(st.get("input") or "").strip()
                    out_txt = str(st.get("output") or "").strip()

                    if use_chevron:
                        chev_shape = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
                        chev_fill = accent_rgb if (lang == "duotone" and i % 2 == 1) else (sec_rgb if lang in ("duotone", "swiss") else surface_alt_rgb)
                        if lang == "swiss" and i == 0:
                            chev_fill = accent_rgb
                        _add_rect(
                            slide, sx, top, step_w, 0.56,
                            fill_rgb=chev_fill, border_rgb=accent_rgb if lang == "glass" else None,
                            border_pt=0.75, shape_type=chev_shape, fill_alpha=0.88 if lang == "glass" else 1.0,
                        )
                        num_color = RGBColor(255, 255, 255) if lang in ("swiss", "duotone") else accent_rgb
                        hdr_lbl = f"{step_num} · {dur_txt}" if dur_txt else f"{step_num}  ·  BƯỚC {i + 1}"
                        _add_textbox(
                            slide, sx + (0.14 if i == 0 else 0.28), top + 0.06, step_w - 0.36, 0.44,
                            hdr_lbl[:24], font_name=mono_font, font_size=Pt(9.5),
                            color=num_color, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )
                        body_y = top + 0.66
                        body_h = step_h - 0.66
                        if lang == "glass":
                            _add_rect(
                                slide, sx, body_y, step_w, body_h,
                                fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85,
                                corner_radius=card_radius, fill_alpha=alpha, border_alpha=0.6,
                            )
                        else:
                            _add_rect(slide, sx, body_y, step_w, 0.04, fill_rgb=rag_rgb)
                            _add_rect(slide, sx, body_y + 0.04, step_w, body_h - 0.04, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.65)
                        pad = 0.12
                    else:
                        if lang == "blueprint":
                            _add_rect(slide, sx, top + 0.04, 0.58, 0.50, fill_rgb=surface_alt_rgb, border_rgb=accent_rgb, border_pt=1.0)
                            _add_textbox(slide, sx, top + 0.04, 0.58, 0.50, step_num, font_name=mono_font, font_size=Pt(14), color=accent_rgb, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
                            if dur_txt:
                                _add_textbox(slide, sx + 0.64, top + 0.10, step_w - 0.72, 0.36, dur_txt, font_name=mono_font, font_size=Pt(8.8), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                            body_y = top + 0.66
                            body_h = step_h - 0.66
                            _add_rect(slide, sx, body_y, step_w, body_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.8)
                            _add_rect(slide, sx, body_y, step_w, 0.05, fill_rgb=rag_rgb)
                            pad = 0.12
                        else:
                            _add_textbox(slide, sx, top - 0.04, 0.96, 0.62, step_num, font_name=title_font, font_size=Pt(30), color=accent_rgb, bold=True)
                            if dur_txt:
                                _add_textbox(slide, sx + 0.96, top + 0.14, step_w - 1.0, 0.34, dur_txt, font_name=mono_font, font_size=Pt(8.8), color=muted_rgb, bold=True, align=PP_ALIGN.RIGHT)
                            body_y = top + 0.66
                            body_h = step_h - 0.66
                            _add_rect(slide, sx, body_y, step_w, 0.035, fill_rgb=rag_rgb)
                            pad = 0.03
                        if i < n - 1:
                            _add_textbox(
                                slide, sx + step_w, top + 0.10, gap, 0.38,
                                "→", font_name=mono_font, font_size=Pt(14), color=accent_rgb,
                                bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                            )

                    # Tiêu đề + Mô tả chính trong thân bước
                    _add_textbox(
                        slide, sx + pad, body_y + 0.10, step_w - 2 * pad, 0.44,
                        str(st.get("title") or f"Công đoạn {i + 1}")[:48],
                        font_name=title_font if lang == "editorial" else font_name, font_size=Pt(11.4), color=text_rgb, bold=True,
                    )
                    detail_h = 0.72 if has_meta else max(0.85, body_h - 0.96)
                    _add_textbox(
                        slide, sx + pad, body_y + 0.54, step_w - 2 * pad, detail_h,
                        str(st.get("detail") or "")[:135], font_name=font_name, font_size=Pt(9.4), color=muted_rgb,
                    )

                    # Khối thông tin cấu trúc (Đầu vào / Đầu ra / Phụ trách) chống rỗng giữa
                    if has_meta:
                        meta_y = body_y + 1.28
                        _add_rect(slide, sx + pad, meta_y, step_w - 2 * pad, 0.012, fill_rgb=border_rgb)
                        meta_rows = []
                        if in_txt:
                            meta_rows.append(("VÀO", in_txt))
                        if out_txt:
                            meta_rows.append(("RA", out_txt))
                        if owner_txt:
                            meta_rows.append(("CHỦ TRÌ", owner_txt))
                        for mr_idx, (mk, mv) in enumerate(meta_rows[:3]):
                            my = meta_y + 0.06 + mr_idx * 0.28
                            if my + 0.26 < body_y + body_h - 0.38:
                                _add_textbox(
                                    slide, sx + pad, my, 0.62, 0.24, mk,
                                    font_name=mono_font, font_size=Pt(7.4), color=accent_rgb, bold=True,
                                )
                                _add_textbox(
                                    slide, sx + pad + 0.62, my, max(0.5, step_w - 2 * pad - 0.62), 0.24, mv[:42],
                                    font_name=font_name, font_size=Pt(8.2), color=text_rgb,
                                )

                    # Đáy thẻ: GATE + chip RAG
                    gate_y = body_y + body_h - 0.34
                    _add_rect(slide, sx + pad, gate_y - 0.05, step_w - 2 * pad, 0.012, fill_rgb=border_rgb)
                    _add_textbox(
                        slide, sx + pad, gate_y, max(0.7, step_w - 2 * pad - 0.95), 0.24,
                        f"GATE 0{i + 1}" + (f" · {dur_txt}" if (dur_txt and not use_chevron and lang != "blueprint") else ""),
                        font_name=mono_font, font_size=Pt(7.8), color=muted_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                    )
                    _add_rag_chip(
                        slide, sx + step_w - pad - 0.88, gate_y, 0.88, 0.23, rag_code,
                        font_name=mono_font, is_light=bool(theme.get("is_light")),
                    )

                # Dải kiểm soát quy trình & thông tin SLA gọn chặt phía dưới (thanh RAG + nhịp bước + quy tắc SLA)
                strip_y = top + step_h + 0.16
                strip_h = max(0.78, bottom - strip_y)
                bullets = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()]
                if strip_h >= 0.72:
                    left_sum_w = cw * 0.34
                    right_sum_x = m + left_sum_w + 0.16
                    right_sum_w = cw - left_sum_w - 0.16
                    _add_rect(
                        slide, m, strip_y, left_sum_w, strip_h,
                        fill_rgb=surface_alt_rgb if lang != "editorial" else surface_rgb,
                        border_rgb=border_rgb, border_pt=0.75, corner_radius=card_radius, fill_alpha=alpha,
                    )
                    _add_rect(slide, m, strip_y, 0.08, strip_h, fill_rgb=accent_rgb)
                    green_n = sum(1 for st in steps if str(st.get("rag") or "").lower() == "green")
                    amber_n = sum(1 for st in steps if str(st.get("rag") or "").lower() == "amber")
                    red_n = sum(1 for st in steps if str(st.get("rag") or "").lower() == "red")
                    _add_textbox(
                        slide, m + 0.16, strip_y + 0.07, left_sum_w - 0.96, 0.22,
                        "KIỂM SOÁT QUY TRÌNH", font_name=mono_font, font_size=Pt(7.8), color=accent_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, m + left_sum_w - 0.80, strip_y + 0.07, 0.72, 0.22,
                        f"{n} GATE", font_name=mono_font, font_size=Pt(7.6), color=muted_rgb, bold=True, align=PP_ALIGN.RIGHT,
                    )
                    # Thanh tỷ lệ trạng thái RAG các công đoạn
                    bar_x = m + 0.16
                    bar_y = strip_y + 0.32
                    bar_w = max(1.0, left_sum_w - 0.26)
                    cur_bx = bar_x
                    for cnt_seg, rag_k in ((green_n, "green"), (amber_n, "amber"), (red_n, "red")):
                        if cnt_seg > 0:
                            seg_w = max(0.14, bar_w * (cnt_seg / max(1, n)) - 0.03)
                            seg_hex, _ = _rag_style(rag_k, is_light=bool(theme.get("is_light")))
                            _add_rect(slide, cur_bx, bar_y, seg_w, 0.08, fill_rgb=_hex_to_rgb(seg_hex))
                            cur_bx += seg_w + 0.03
                    _add_textbox(
                        slide, m + 0.16, strip_y + 0.44, left_sum_w - 0.24, 0.26,
                        f"{green_n} Đạt · {amber_n} Cảnh báo" + (f" · {red_n} Nguy cơ" if red_n else ""),
                        font_name=mono_font, font_size=Pt(9.0), color=text_rgb, bold=True,
                    )
                    durs = [str(st.get("duration") or "").strip() for st in steps if str(st.get("duration") or "").strip()]
                    dur_line = ("Nhịp bước: " + " + ".join(durs[:4])) if durs else f"{n} Gate liên hoàn — chốt đầu ra"
                    _add_textbox(
                        slide, m + 0.16, strip_y + 0.70, left_sum_w - 0.24, max(0.22, strip_h - 0.76),
                        dur_line[:68], font_name=font_name, font_size=Pt(8.2), color=muted_rgb,
                    )

                    _add_rect(
                        slide, right_sum_x, strip_y, right_sum_w, strip_h,
                        fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75,
                        corner_radius=card_radius, fill_alpha=alpha,
                    )
                    _add_rect(slide, right_sum_x, strip_y, right_sum_w, 0.04, fill_rgb=sec_rgb)
                    _add_textbox(
                        slide, right_sum_x + 0.14, strip_y + 0.07, right_sum_w - 0.26, 0.20,
                        "QUY TẮC KIỂM SOÁT & SLA", font_name=mono_font, font_size=Pt(7.6), color=muted_rgb, bold=True,
                    )
                    summary_bullets = bullets[:3] if bullets else [
                        "Chuẩn hóa bàn giao đầu vào/đầu ra giữa các công đoạn giúp giảm thời gian chờ và lỗi lặp.",
                        "Mọi công đoạn ở mức Cảnh báo/Nguy cơ phải chốt xác nhận Gate trước khi chuyển sang bước tiếp theo.",
                    ]
                    _add_bullets_box(
                        slide, right_sum_x + 0.14, strip_y + 0.28, right_sum_w - 0.26, max(0.42, strip_h - 0.34),
                        summary_bullets, font_name=font_name, base_pt=9.4, color=text_rgb, accent=accent_rgb, max_items=3,
                    )

        elif layout == "timeline":
            milestones = slide_data.get("milestones") or slide_data.get("steps") or []
            if not milestones:
                milestones = [
                    {"date": f"Mốc {i + 1}", "title": f"Giai đoạn {i + 1}", "detail": b, "rag": "amber"}
                    for i, b in enumerate((slide_data.get("bullets") or [])[:5])
                ]
            milestones = milestones[:5]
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
                    _rag_lbl = RAG_COLORS.get(str(ms.get("rag") or "amber").lower(), RAG_COLORS["amber"])[1]
                    _add_textbox(
                        slide, mx + 0.1, card_top + 0.12, card_w - 0.2, 0.26,
                        f"GATE 0{i + 1}   ·   {_rag_lbl}",
                        font_name=mono_font, font_size=Pt(8.5), color=_hex_to_rgb(rag_hex), bold=True,
                    )
                    _add_textbox(
                        slide, mx + 0.1, card_top + 0.42, card_w - 0.2, 0.55,
                        str(ms.get("title") or ""),
                        font_name=font_name, font_size=Pt(11.5), color=text_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, mx + 0.1, card_top + 1.0, card_w - 0.2, card_h - 1.13,
                        str(ms.get("detail") or ""),
                        font_name=font_name, font_size=Pt(10.0), color=muted_rgb,
                    )

        elif layout == "image-caption":
            img_w = cw * 0.56
            gap = 0.24
            cap_x = m + img_w + gap
            cap_w = cw - img_w - gap
            callouts = [c for c in (slide_data.get("callouts") or []) if isinstance(c, dict)][:6]

            _add_rect(
                slide, m, top, img_w, avail_h,
                fill_rgb=surface_rgb, border_rgb=accent_rgb if lang == "blueprint" else border_rgb,
                border_pt=1.0, corner_radius=card_radius, fill_alpha=alpha,
            )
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
                # Khung kỹ thuật + hình vẽ khối thiết bị schematic gọn sạch khi chưa có ảnh chụp thật
                inner_x, inner_y, inner_w, inner_h = m + 0.22, top + 0.22, img_w - 0.44, avail_h - 0.72
                _add_rect(
                    slide, inner_x, inner_y, inner_w, inner_h,
                    fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.75, fill_alpha=0.55,
                )
                # Khối thiết bị trung tâm mô phỏng khung máy ép / CNC
                mach_x = inner_x + inner_w * 0.14
                mach_y = inner_y + inner_h * 0.12
                mach_w = inner_w * 0.72
                mach_h = inner_h * 0.74
                _add_rect(slide, mach_x, mach_y, mach_w, mach_h * 0.20, fill_rgb=surface_rgb, border_rgb=accent_rgb, border_pt=1.0)
                _add_rect(slide, mach_x + mach_w * 0.08, mach_y + mach_h * 0.20, mach_w * 0.12, mach_h * 0.60, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85)
                _add_rect(slide, mach_x + mach_w * 0.80, mach_y + mach_h * 0.20, mach_w * 0.12, mach_h * 0.60, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85)
                _add_rect(slide, mach_x + mach_w * 0.34, mach_y + mach_h * 0.20, mach_w * 0.32, mach_h * 0.34, fill_rgb=surface_alt_rgb, border_rgb=accent_rgb, border_pt=1.0)
                _add_rect(slide, mach_x, mach_y + mach_h * 0.76, mach_w, mach_h * 0.22, fill_rgb=surface_rgb, border_rgb=sec_rgb, border_pt=1.0)
                _add_textbox(
                    slide, m + 0.18, top + avail_h - 0.42, img_w - 0.36, 0.32,
                    str(slide_data.get("image_caption") or "[KHUNG ẢNH / SƠ ĐỒ THIẾT BỊ — CHÈN ẢNH HIỆN TRƯỜNG]")[:105],
                    font_name=mono_font, font_size=Pt(8.5), color=muted_rgb,
                    align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                )

            # Vẽ các điểm callout đánh số trực tiếp lên khung ảnh/thiết bị
            for idx_c, co in enumerate(callouts, start=1):
                c_num = str(co.get("num", idx_c))
                cx_pct = max(10.0, min(90.0, float(co.get("x", 22 + idx_c * 14)))) / 100.0
                cy_pct = max(12.0, min(80.0, float(co.get("y", 25 + (idx_c % 2) * 35)))) / 100.0
                px = m + 0.18 + (img_w - 0.36) * cx_pct - 0.18
                py = top + 0.18 + (avail_h - 0.68) * cy_pct - 0.18
                rag_hex, _ = _rag_style(co.get("rag", "green"), is_light=bool(theme.get("is_light")))
                pin = _add_rect(
                    slide, px, py, 0.36, 0.36,
                    fill_rgb=_hex_to_rgb(rag_hex), border_rgb=RGBColor(255, 255, 255), border_pt=1.2,
                    shape_type=MSO_SHAPE.OVAL,
                )
                tf_p = pin.text_frame
                tf_p.vertical_anchor = MSO_ANCHOR.MIDDLE
                p0 = tf_p.paragraphs[0]
                p0.alignment = PP_ALIGN.CENTER
                r0 = p0.add_run()
                r0.text = c_num
                r0.font.name = mono_font
                r0.font.size = Pt(9.5)
                r0.font.bold = True
                r0.font.color.rgb = RGBColor(255, 255, 255)

            # Cột phải: Bảng chú thích callout (nếu có) hoặc bullet truyền thống
            _add_rect(
                slide, cap_x, top, cap_w, avail_h,
                fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=1.0,
                corner_radius=card_radius, fill_alpha=alpha,
            )
            hdr_fill = sec_rgb if lang in ("swiss", "duotone") else surface_alt_rgb
            hdr_txt = RGBColor(255, 255, 255) if lang in ("swiss", "duotone") else accent_rgb
            _add_rect(slide, cap_x, top, cap_w, 0.40, fill_rgb=hdr_fill, border_rgb=border_rgb, border_pt=0.5)
            _add_textbox(
                slide, cap_x + 0.14, top + 0.03, cap_w - 0.28, 0.34,
                str(slide_data.get("caption_title") or ("Bảng chú thích Callout kỹ thuật" if callouts else "Chú thích & Thông số kỹ thuật")),
                font_name=font_name, font_size=Pt(11.2), color=hdr_txt, bold=True, valign=MSO_ANCHOR.MIDDLE,
            )
            if callouts:
                row_top = top + 0.48
                bullets_extra = slide_data.get("bullets") or []
                list_h = avail_h - (1.20 if bullets_extra else 0.56)
                item_h = min(0.76, max(0.48, list_h / len(callouts)))
                for idx_c, co in enumerate(callouts, start=1):
                    ry = row_top + (idx_c - 1) * item_h
                    rag_code = str(co.get("rag") or "green").lower()
                    rag_hex, _ = _rag_style(rag_code, is_light=bool(theme.get("is_light")))
                    badge = _add_rect(
                        slide, cap_x + 0.12, ry + 0.08, 0.30, 0.30,
                        fill_rgb=_hex_to_rgb(rag_hex), shape_type=MSO_SHAPE.OVAL,
                    )
                    tf_b = badge.text_frame
                    tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
                    pb = tf_b.paragraphs[0]
                    pb.alignment = PP_ALIGN.CENTER
                    rb = pb.add_run()
                    rb.text = str(co.get("num", idx_c))
                    rb.font.name = mono_font
                    rb.font.size = Pt(8.5)
                    rb.font.bold = True
                    rb.font.color.rgb = RGBColor(255, 255, 255)

                    _add_textbox(
                        slide, cap_x + 0.50, ry + 0.02, cap_w - 1.56, 0.26,
                        str(co.get("part") or "")[:44], font_name=font_name, font_size=Pt(9.8), color=text_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, cap_x + 0.50, ry + 0.26, cap_w - 0.62, max(0.24, item_h - 0.30),
                        str(co.get("spec") or "")[:68], font_name=mono_font if lang == "blueprint" else font_name,
                        font_size=Pt(8.4), color=muted_rgb,
                    )
                    st_lbl = str(co.get("status") or "").strip().upper()
                    if st_lbl:
                        _add_textbox(
                            slide, cap_x + cap_w - 1.02, ry + 0.04, 0.90, 0.22, st_lbl[:12],
                            font_name=mono_font, font_size=Pt(7.6), color=_hex_to_rgb(rag_hex),
                            bold=True, align=PP_ALIGN.RIGHT,
                        )
                    if idx_c < len(callouts):
                        _add_rect(slide, cap_x + 0.12, ry + item_h - 0.02, cap_w - 0.24, 0.01, fill_rgb=border_rgb)
                if bullets_extra:
                    note_y = top + avail_h - 0.68
                    _add_rect(slide, cap_x + 0.10, note_y, cap_w - 0.20, 0.58, fill_rgb=surface_alt_rgb, fill_alpha=0.85)
                    _add_textbox(
                        slide, cap_x + 0.18, note_y + 0.05, cap_w - 0.36, 0.48,
                        str(bullets_extra[0])[:115], font_name=font_name, font_size=Pt(8.6), color=text_rgb,
                    )
            else:
                _add_bullets_box(
                    slide, cap_x + 0.14, top + 0.50, cap_w - 0.28, avail_h - 0.60,
                    slide_data.get("bullets") or [str(slide_data.get("image_caption") or "Chưa có mô tả chi tiết.")],
                    font_name=font_name, base_pt=base_pt - 0.5, color=text_rgb, accent=accent_rgb, max_items=6,
                )

        elif layout == "spec-sheet":
            # Layout kỹ thuật 1: Bảng thông số kỹ thuật (Nameplate + 2-3 nhóm thông số + ghi chú)
            spec_meta = slide_data.get("spec_meta") if isinstance(slide_data.get("spec_meta"), dict) else {}
            spec_groups = [g for g in (slide_data.get("spec_groups") or []) if isinstance(g, dict) and g.get("items")][:3]
            cur_y = top

            if spec_meta:
                meta_items = [(k, v) for k, v in spec_meta.items() if str(v).strip()][:5]
                if meta_items:
                    strip_h = 0.54
                    mgap = 0.12
                    mw = (cw - mgap * (len(meta_items) - 1)) / len(meta_items)
                    meta_labels = {
                        "model": "MODEL / MÃ MÁY",
                        "serial": "SỐ SERI",
                        "standard": "TIÊU CHUẨN",
                        "power": "NGUỒN / CÔNG SUẤT",
                        "protection": "CẤP BẢO VỆ",
                        "manufacturer": "NHÀ SẢN XUẤT",
                        "date": "NGÀY NGHIỆM THU",
                    }
                    for m_i, (mk, mv) in enumerate(meta_items):
                        mx = m + m_i * (mw + mgap)
                        _add_rect(
                            slide, mx, cur_y, mw, strip_h,
                            fill_rgb=surface_alt_rgb if lang != "editorial" else surface_rgb,
                            border_rgb=accent_rgb if (lang == "blueprint" and m_i == 0) else border_rgb,
                            border_pt=0.8, corner_radius=card_radius, fill_alpha=alpha,
                        )
                        _add_rect(slide, mx, cur_y, 0.06, strip_h, fill_rgb=accent_rgb if m_i == 0 else sec_rgb)
                        _add_textbox(
                            slide, mx + 0.12, cur_y + 0.04, mw - 0.18, 0.20,
                            meta_labels.get(mk.lower(), mk.upper())[:22],
                            font_name=mono_font, font_size=Pt(7.4), color=muted_rgb, bold=True,
                        )
                        _add_textbox(
                            slide, mx + 0.12, cur_y + 0.23, mw - 0.18, 0.26,
                            str(mv)[:28], font_name=mono_font, font_size=Pt(10.0), color=text_rgb, bold=True,
                        )
                    cur_y += strip_h + 0.14

            bullets = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()]
            foot_h = 0.68 if bullets else 0.0
            body_h = max(1.8, bottom - cur_y - (foot_h + 0.12 if foot_h else 0.0))

            if spec_groups:
                g_cnt = len(spec_groups)
                ggap = 0.20
                gw = (cw - ggap * (g_cnt - 1)) / g_cnt
                for g_i, grp in enumerate(spec_groups):
                    gx = m + g_i * (gw + ggap)
                    if lang != "editorial":
                        _add_rect(
                            slide, gx, cur_y, gw, body_h,
                            fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85,
                            corner_radius=card_radius, fill_alpha=alpha,
                        )
                    hdr_bg = sec_rgb if lang in ("swiss", "duotone") else (surface_alt_rgb if lang != "editorial" else None)
                    if hdr_bg is not None:
                        _add_rect(slide, gx, cur_y, gw, 0.38, fill_rgb=hdr_bg)
                    else:
                        _add_rect(slide, gx, cur_y + 0.36, gw, 0.025, fill_rgb=accent_rgb)
                    _add_rect(slide, gx, cur_y, gw, 0.05, fill_rgb=accent_rgb if g_i == 0 else sec_rgb)
                    hdr_c = RGBColor(255, 255, 255) if lang in ("swiss", "duotone") else (accent_rgb if lang in ("blueprint", "data_journalism", "glass") else text_rgb)
                    _add_textbox(
                        slide, gx + 0.12, cur_y + 0.06, gw - 0.24, 0.30,
                        f"0{g_i + 1} // {str(grp.get('group') or 'Thông số').upper()}"[:42],
                        font_name=mono_font if lang in ("blueprint", "swiss") else font_name,
                        font_size=Pt(9.8), color=hdr_c, bold=True, valign=MSO_ANCHOR.MIDDLE,
                    )
                    items = grp.get("items") or []
                    row_start = cur_y + 0.44
                    row_avail = max(1.0, body_h - 0.50)
                    row_h = min(0.56, row_avail / max(1, len(items)))
                    for r_i, it in enumerate(items[:7]):
                        ry = row_start + r_i * row_h
                        if r_i % 2 == 1 and lang != "editorial":
                            _add_rect(slide, gx + 0.04, ry, gw - 0.08, row_h, fill_rgb=surface_alt_rgb, fill_alpha=0.55)
                        _add_textbox(
                            slide, gx + 0.12, ry + 0.04, gw * 0.48, row_h - 0.08,
                            str(it.get("name") or "")[:36], font_name=font_name, font_size=Pt(9.5),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
                        val_u = f"{it.get('value', '—')} {it.get('unit', '')}".strip()
                        _add_textbox(
                            slide, gx + gw * 0.50, ry + 0.02, gw * 0.46, row_h * 0.58,
                            val_u[:24], font_name=mono_font, font_size=Pt(10.0), color=accent_rgb if r_i == 0 else text_rgb,
                            bold=True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE,
                        )
                        note_s = str(it.get("note") or "").strip()
                        if note_s:
                            _add_textbox(
                                slide, gx + gw * 0.50, ry + row_h * 0.52, gw * 0.46, row_h * 0.44,
                                note_s[:30], font_name=font_name, font_size=Pt(7.6), color=muted_rgb,
                                align=PP_ALIGN.RIGHT,
                            )
                        _add_rect(slide, gx + 0.08, ry + row_h - 0.012, gw - 0.16, 0.01, fill_rgb=border_rgb, fill_alpha=0.6)

            if bullets and foot_h > 0:
                fy = bottom - foot_h
                _add_rect(slide, m, fy, 0.08, foot_h, fill_rgb=accent_rgb)
                if lang != "editorial":
                    _add_rect(slide, m + 0.08, fy, cw - 0.08, foot_h, fill_rgb=surface_alt_rgb, fill_alpha=alpha)
                _add_bullets_box(
                    slide, m + 0.18, fy + 0.05, cw - 0.28, foot_h - 0.10,
                    bullets, font_name=font_name, base_pt=9.6, color=text_rgb, accent=accent_rgb, max_items=2,
                )

        elif layout == "system-diagram":
            # Layout kỹ thuật 2: Sơ đồ hệ thống (khối + mũi tên + nhãn tín hiệu + chú giải)
            dgm = slide_data.get("diagram") if isinstance(slide_data.get("diagram"), dict) else {}
            nodes = [nd for nd in (dgm.get("nodes") or []) if isinstance(nd, dict)][:6]
            edges = [ed for ed in (dgm.get("edges") or []) if isinstance(ed, dict)][:10]
            bullets = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()]

            foot_h = 0.82 if bullets else 0.36
            diag_h = max(2.2, avail_h - foot_h - 0.14)
            _add_rect(
                slide, m, top, cw, diag_h,
                fill_rgb=surface_rgb, border_rgb=accent_rgb if lang == "blueprint" else border_rgb,
                border_pt=0.9, corner_radius=card_radius, fill_alpha=alpha,
            )
            if dgm.get("title"):
                _add_textbox(
                    slide, m + 0.16, top + 0.06, cw - 0.32, 0.28,
                    str(dgm["title"]).upper()[:95], font_name=mono_font, font_size=Pt(8.8),
                    color=accent_rgb, bold=True,
                )

            if nodes:
                max_row = max(int(nd.get("row", 0)) for nd in nodes)
                max_col = max(int(nd.get("col", 0)) for nd in nodes)
                n_rows = max(1, min(2, max_row + 1))
                n_cols = max(1, min(3, max_col + 1))
                pad_x, pad_top, pad_bot = 0.32, 0.42, 0.24
                gap_x = 1.05 if n_cols <= 3 else 0.72
                gap_y = 0.72 if n_rows == 2 else 0.20
                box_w = (cw - 2 * pad_x - gap_x * (n_cols - 1)) / n_cols
                box_h = min(1.38, (diag_h - pad_top - pad_bot - gap_y * (n_rows - 1)) / n_rows)
                # Căn giữa dọc bên trong khung sơ đồ
                total_grid_h = n_rows * box_h + (n_rows - 1) * gap_y
                origin_y = top + pad_top + max(0.0, (diag_h - pad_top - pad_bot - total_grid_h) / 2.0)

                node_pos: dict[str, tuple[float, float, float, float]] = {}
                for idx_n, nd in enumerate(nodes):
                    r_i = max(0, min(n_rows - 1, int(nd.get("row", idx_n // n_cols))))
                    c_i = max(0, min(n_cols - 1, int(nd.get("col", idx_n % n_cols))))
                    nx = m + pad_x + c_i * (box_w + gap_x)
                    ny = origin_y + r_i * (box_h + gap_y)
                    node_pos[str(nd.get("id") or f"N{idx_n + 1}")] = (nx, ny, box_w, box_h)

                    rag_hex, _ = _rag_style(nd.get("rag", "green"), is_light=bool(theme.get("is_light")))
                    rag_rgb = _hex_to_rgb(rag_hex)
                    blk_border = accent_rgb if nd.get("group") in ("control", "power") else border_rgb
                    _add_rect(
                        slide, nx, ny, box_w, box_h,
                        fill_rgb=surface_alt_rgb if lang == "blueprint" else surface_rgb,
                        border_rgb=blk_border, border_pt=1.1, corner_radius=min(6, card_radius),
                    )
                    _add_rect(slide, nx, ny, box_w, 0.06, fill_rgb=rag_rgb)
                    _add_textbox(
                        slide, nx + 0.12, ny + 0.10, box_w - 0.42, 0.24,
                        str(nd.get("code") or "")[:20], font_name=mono_font, font_size=Pt(8.2),
                        color=accent_rgb, bold=True,
                    )
                    _add_rect(
                        slide, nx + box_w - 0.24, ny + 0.14, 0.12, 0.12,
                        fill_rgb=rag_rgb, shape_type=MSO_SHAPE.OVAL,
                    )
                    _add_textbox(
                        slide, nx + 0.12, ny + 0.34, box_w - 0.24, 0.36,
                        str(nd.get("label") or "")[:34], font_name=font_name, font_size=Pt(11.0),
                        color=text_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, nx + 0.12, ny + 0.72, box_w - 0.24, max(0.32, box_h - 0.80),
                        str(nd.get("sub") or "")[:58], font_name=mono_font if lang == "blueprint" else font_name,
                        font_size=Pt(8.4), color=muted_rgb,
                    )

                # Vẽ mũi tên kết nối + nhãn tín hiệu giữa các khối
                sig_colors = {
                    "hydraulic": theme["accent_color"],
                    "power": theme["accent_color"],
                    "control": str(theme.get("accent_secondary") or theme["accent_color"]),
                    "feedback": "#147236" if theme.get("is_light") else "#34D399",
                    "sensor": "#147236" if theme.get("is_light") else "#34D399",
                    "data": theme["muted_color"],
                }
                for ed in edges:
                    p1 = node_pos.get(str(ed.get("from")))
                    p2 = node_pos.get(str(ed.get("to")))
                    if not p1 or not p2:
                        continue
                    x1, y1, w1, h1 = p1
                    x2, y2, w2, h2 = p2
                    sig_rgb = _hex_to_rgb(sig_colors.get(str(ed.get("signal") or "").lower(), theme["accent_color"]))
                    lbl = str(ed.get("label") or "").strip()[:24]

                    same_row = abs(y1 - y2) < 0.25
                    same_col = abs(x1 - x2) < 0.25
                    if same_row:
                        cy = y1 + h1 * 0.50
                        if x2 > x1:
                            lx = x1 + w1 + 0.04
                            lw = max(0.25, x2 - (x1 + w1) - 0.08)
                            _add_rect(slide, lx, cy - 0.018, lw - 0.14, 0.036, fill_rgb=sig_rgb)
                            _add_textbox(slide, lx + lw - 0.22, cy - 0.16, 0.24, 0.30, "▶", font_name=mono_font, font_size=Pt(9.5), color=sig_rgb, bold=True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
                        else:
                            lx = x2 + w2 + 0.04
                            lw = max(0.25, x1 - (x2 + w2) - 0.08)
                            _add_rect(slide, lx + 0.14, cy - 0.018, lw - 0.14, 0.036, fill_rgb=sig_rgb)
                            _add_textbox(slide, lx, cy - 0.16, 0.24, 0.30, "◀", font_name=mono_font, font_size=Pt(9.5), color=sig_rgb, bold=True, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE)
                        if lbl:
                            _add_textbox(
                                slide, lx - 0.06, cy - 0.34, lw + 0.12, 0.26, lbl,
                                font_name=mono_font, font_size=Pt(7.6), color=sig_rgb, bold=True, align=PP_ALIGN.CENTER,
                            )
                    elif same_col:
                        cx = x1 + w1 * 0.50
                        if y2 > y1:
                            ly = y1 + h1 + 0.03
                            lh = max(0.22, y2 - (y1 + h1) - 0.06)
                            _add_rect(slide, cx - 0.018, ly, 0.036, lh - 0.14, fill_rgb=sig_rgb)
                            _add_textbox(slide, cx - 0.14, ly + lh - 0.22, 0.28, 0.24, "▼", font_name=mono_font, font_size=Pt(9.5), color=sig_rgb, bold=True, align=PP_ALIGN.CENTER)
                        else:
                            ly = y2 + h2 + 0.03
                            lh = max(0.22, y1 - (y2 + h2) - 0.06)
                            _add_rect(slide, cx - 0.018, ly + 0.14, 0.036, lh - 0.14, fill_rgb=sig_rgb)
                            _add_textbox(slide, cx - 0.14, ly - 0.02, 0.28, 0.24, "▲", font_name=mono_font, font_size=Pt(9.5), color=sig_rgb, bold=True, align=PP_ALIGN.CENTER)
                        if lbl:
                            _add_textbox(
                                slide, cx + 0.10, ly + lh * 0.25, 1.55, 0.26, lbl,
                                font_name=mono_font, font_size=Pt(7.6), color=sig_rgb, bold=True,
                            )

            # Dải chú giải tín hiệu & liên động phía dưới
            fy = top + diag_h + 0.12
            fh = max(0.38, bottom - fy)
            _add_rect(slide, m, fy, 0.08, fh, fill_rgb=accent_rgb)
            if lang != "editorial":
                _add_rect(slide, m + 0.08, fy, cw - 0.08, fh, fill_rgb=surface_alt_rgb, fill_alpha=alpha)
            if bullets:
                _add_bullets_box(
                    slide, m + 0.18, fy + 0.04, cw - 0.28, fh - 0.08,
                    bullets, font_name=font_name, base_pt=9.4, color=text_rgb, accent=accent_rgb, max_items=2,
                )
            else:
                _add_textbox(
                    slide, m + 0.18, fy + 0.06, cw - 0.28, fh - 0.12,
                    "Tín hiệu:  ▪ Thủy lực / Động lực (Accent)   ▪ Điều khiển PID (Secondary)   ▪ Phản hồi cảm biến (Xanh)",
                    font_name=mono_font, font_size=Pt(8.4), color=muted_rgb, valign=MSO_ANCHOR.MIDDLE,
                )

        elif layout == "measurement":
            # Layout kỹ thuật 3: Kết quả đo/kiểm tra vs giới hạn + biểu đồ dung sai ngang (Tolerance Bars)
            meas = [ms for ms in (slide_data.get("measurements") or []) if isinstance(ms, dict)][:6]
            bullets = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()]
            cur_y = top

            if meas:
                n_all = len(meas)
                n_ok = sum(1 for x in meas if str(x.get("rag") or "").lower() == "green")
                n_warn = sum(1 for x in meas if str(x.get("rag") or "").lower() == "amber")
                n_fail = sum(1 for x in meas if str(x.get("rag") or "").lower() == "red")
                pass_pct = round(100.0 * n_ok / max(1, n_all), 1)
                strip_h = 0.50
                sgap = 0.14
                sw = (cw - sgap * 3) / 4.0
                stats = [
                    ("TỔNG PHÉP ĐO", f"{n_all} thông số", theme["accent_color"]),
                    ("ĐẠT CHUẨN", f"{n_ok}/{n_all} ({pass_pct}%)", "#147236" if theme.get("is_light") else "#34D399"),
                    ("CẢNH BÁO SÁT NGƯỠNG", f"{n_warn} mục", "#8C5200" if theme.get("is_light") else "#FBBF24"),
                    ("KHÔNG ĐẠT (VƯỢT USL/LSL)", f"{n_fail} mục", "#B91C1C" if theme.get("is_light") else "#F87171"),
                ]
                for s_i, (sl, sv, sc_hex) in enumerate(stats):
                    sx = m + s_i * (sw + sgap)
                    _add_rect(slide, sx, cur_y, sw, strip_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75, corner_radius=card_radius, fill_alpha=alpha)
                    _add_rect(slide, sx, cur_y, 0.06, strip_h, fill_rgb=_hex_to_rgb(sc_hex))
                    _add_textbox(slide, sx + 0.12, cur_y + 0.03, sw - 0.18, 0.19, sl, font_name=mono_font, font_size=Pt(7.2), color=muted_rgb, bold=True)
                    _add_textbox(slide, sx + 0.12, cur_y + 0.21, sw - 0.18, 0.25, sv, font_name=mono_font, font_size=Pt(10.5), color=text_rgb, bold=True)
                cur_y += strip_h + 0.14

                foot_h = 0.66 if bullets else 0.0
                bars_h = max(1.8, bottom - cur_y - (foot_h + 0.12 if foot_h else 0.0))
                row_gap = 0.10
                row_h = min(0.76, (bars_h - row_gap * (n_all - 1)) / n_all)

                for r_i, item in enumerate(meas):
                    ry = cur_y + r_i * (row_h + row_gap)
                    rag_code = str(item.get("rag") or "green").lower()
                    rag_hex, _ = _rag_style(rag_code, is_light=bool(theme.get("is_light")))
                    rag_rgb = _hex_to_rgb(rag_hex)

                    _add_rect(
                        slide, m, ry, cw, row_h,
                        fill_rgb=surface_rgb, border_rgb=rag_rgb if rag_code == "red" else border_rgb,
                        border_pt=1.0 if rag_code == "red" else 0.75, corner_radius=card_radius, fill_alpha=alpha,
                    )
                    _add_rect(slide, m, ry, 0.07, row_h, fill_rgb=rag_rgb)

                    # Cột trái (27%): Tên phép đo + ghi chú kỹ thuật
                    left_w = cw * 0.27
                    _add_textbox(slide, m + 0.15, ry + 0.06, left_w - 0.18, 0.28, str(item.get("name") or "")[:34], font_name=font_name, font_size=Pt(10.0), color=text_rgb, bold=True)
                    if item.get("note"):
                        _add_textbox(slide, m + 0.15, ry + 0.34, left_w - 0.18, max(0.24, row_h - 0.38), str(item["note"])[:48], font_name=font_name, font_size=Pt(8.2), color=muted_rgb)

                    # Cột giữa (45%): Thanh biểu đồ dung sai [LSL .. Nominal .. USL] + vị trí giá trị đo thực
                    bar_x = m + left_w + 0.12
                    bar_w = cw * 0.44
                    track_y = ry + row_h * 0.46
                    track_h = 0.18
                    lsl = float(item.get("lsl", 0.0))
                    usl = float(item.get("usl", 100.0))
                    val = float(item.get("value", 0.0))
                    nom = float(item["nominal"]) if item.get("nominal") is not None else (lsl + usl) / 2.0
                    span = max(0.0001, usl - lsl)
                    dom_lo = lsl - span * 0.20
                    dom_hi = usl + span * 0.20
                    dom_span = max(0.0001, dom_hi - dom_lo)

                    def _pos_x(v_in: float) -> float:
                        frac = max(0.02, min(0.98, (v_in - dom_lo) / dom_span))
                        return bar_x + frac * bar_w

                    # Nền toàn dải (vùng ngoài giới hạn mờ)
                    _add_rect(slide, bar_x, track_y, bar_w, track_h, fill_rgb=surface_alt_rgb, border_rgb=border_rgb, border_pt=0.5)
                    # Vùng dung sai cho phép [LSL..USL]
                    safe_x1 = _pos_x(lsl)
                    safe_x2 = _pos_x(usl)
                    safe_col = _hex_to_rgb("#D1FAE5" if theme.get("is_light") else "#144034")
                    _add_rect(slide, safe_x1, track_y, max(0.10, safe_x2 - safe_x1), track_h, fill_rgb=safe_col)
                    # Vạch biên LSL, Nominal, USL
                    _add_rect(slide, safe_x1, track_y - 0.05, 0.02, track_h + 0.10, fill_rgb=muted_rgb)
                    _add_rect(slide, safe_x2, track_y - 0.05, 0.02, track_h + 0.10, fill_rgb=muted_rgb)
                    nom_x = _pos_x(nom)
                    _add_rect(slide, nom_x, track_y - 0.04, 0.018, track_h + 0.08, fill_rgb=accent_rgb)
                    # Điểm giá trị đo thực
                    mx_val = _pos_x(val)
                    _add_rect(
                        slide, mx_val - 0.08, track_y - 0.05, 0.16, track_h + 0.10,
                        fill_rgb=rag_rgb, border_rgb=RGBColor(255, 255, 255), border_pt=0.9,
                        shape_type=MSO_SHAPE.OVAL,
                    )
                    unit_s = str(item.get("unit") or "").strip()
                    _add_textbox(slide, bar_x, ry + 0.04, bar_w * 0.34, 0.22, f"LSL {lsl:g}", font_name=mono_font, font_size=Pt(7.4), color=muted_rgb)
                    _add_textbox(slide, bar_x + bar_w * 0.33, ry + 0.04, bar_w * 0.34, 0.22, f"NOM {nom:g}", font_name=mono_font, font_size=Pt(7.4), color=accent_rgb, bold=True, align=PP_ALIGN.CENTER)
                    _add_textbox(slide, bar_x + bar_w * 0.66, ry + 0.04, bar_w * 0.34, 0.22, f"USL {usl:g} {unit_s}", font_name=mono_font, font_size=Pt(7.4), color=muted_rgb, align=PP_ALIGN.RIGHT)

                    # Cột phải (26%): Giá trị đo thực + giới hạn + nhãn ĐẠT/KHÔNG ĐẠT
                    rx = bar_x + bar_w + 0.18
                    rw = m + cw - rx - 0.12
                    _add_textbox(
                        slide, rx, ry + 0.06, rw - 1.14, 0.32,
                        f"{val:g} {unit_s}".strip(), font_name=mono_font, font_size=Pt(12.2), color=text_rgb, bold=True,
                    )
                    _add_textbox(
                        slide, rx, ry + 0.36, rw - 1.14, 0.24,
                        f"[{lsl:g} .. {usl:g}] {unit_s}", font_name=mono_font, font_size=Pt(7.8), color=muted_rgb,
                    )
                    st_text = str(item.get("status") or ("ĐẠT" if rag_code == "green" else ("KHÔNG ĐẠT" if rag_code == "red" else "CẢNH BÁO")))[:12]
                    st_chip = _add_rect(slide, m + cw - 1.20, ry + (row_h - 0.28) / 2.0, 1.08, 0.28, fill_rgb=rag_rgb)
                    tf_st = st_chip.text_frame
                    tf_st.vertical_anchor = MSO_ANCHOR.MIDDLE
                    ps = tf_st.paragraphs[0]
                    ps.alignment = PP_ALIGN.CENTER
                    rs = ps.add_run()
                    rs.text = st_text
                    rs.font.name = mono_font
                    rs.font.size = Pt(8.0)
                    rs.font.bold = True
                    rs.font.color.rgb = RGBColor(11, 16, 26) if ((not theme.get("is_light")) and rag_code == "amber") else RGBColor(255, 255, 255)

            if bullets:
                fy = bottom - 0.64
                _add_rect(slide, m, fy, 0.08, 0.64, fill_rgb=accent_rgb)
                if lang != "editorial":
                    _add_rect(slide, m + 0.08, fy, cw - 0.08, 0.64, fill_rgb=surface_alt_rgb, fill_alpha=alpha)
                _add_bullets_box(
                    slide, m + 0.18, fy + 0.04, cw - 0.28, 0.56,
                    bullets, font_name=font_name, base_pt=9.4, color=text_rgb, accent=accent_rgb, max_items=2,
                )

        elif layout == "tolerance-table":
            # Layout kỹ thuật 4: Bảng đặc tính & dung sai (Danh định, LSL/USL, Đo thực, Độ lệch, Kết luận)
            tols = [t for t in (slide_data.get("tolerances") or []) if isinstance(t, dict)][:9]
            bullets = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()]
            cur_y = top
            if tols:
                n_all = len(tols)
                n_ok = sum(1 for x in tols if str(x.get("rag") or "").lower() == "green")
                n_fail = sum(1 for x in tols if str(x.get("rag") or "").lower() == "red")
                strip_h = 0.46
                sgap = 0.14
                sw = (cw - sgap * 2) / 3.0
                for s_i, (sl, sv, sc_hex) in enumerate([
                    ("HẠNG MỤC DUNG SAI", f"{n_all} kích thước kiểm", theme["accent_color"]),
                    ("ĐẠT DUNG SAI", f"{n_ok}/{n_all} hạng mục", "#147236" if theme.get("is_light") else "#34D399"),
                    ("VƯỢT DUNG SAI (CẦN CĂN CHỈNH)", f"{n_fail} hạng mục", "#B91C1C" if theme.get("is_light") else "#F87171"),
                ]):
                    sx = m + s_i * (sw + sgap)
                    _add_rect(slide, sx, cur_y, sw, strip_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75, corner_radius=card_radius, fill_alpha=alpha)
                    _add_rect(slide, sx, cur_y, 0.06, strip_h, fill_rgb=_hex_to_rgb(sc_hex))
                    _add_textbox(slide, sx + 0.12, cur_y + 0.03, sw - 0.18, 0.18, sl, font_name=mono_font, font_size=Pt(7.2), color=muted_rgb, bold=True)
                    _add_textbox(slide, sx + 0.12, cur_y + 0.19, sw - 0.18, 0.24, sv, font_name=mono_font, font_size=Pt(10.0), color=text_rgb, bold=True)
                cur_y += strip_h + 0.12

                headers = ["Mã", "Đặc tính / Hạng mục đo", "Danh định", "Giới hạn (LSL..USL)", "Đo thực", "Độ lệch", "Kết luận"]
                rows = []
                hl_rows = []
                for idx_t, t in enumerate(tols):
                    u = str(t.get("unit") or "").strip()
                    lim_str = f"{t.get('lsl', '')} .. {t.get('usl', '')}" + (f" {u}" if u else "")
                    act_str = f"{t.get('actual', '')}" + (f" {u}" if u else "")
                    dev_str = f"{t.get('deviation', '')}" + (f" {u}" if u else "")
                    nom_str = f"{t.get('nominal', '')}" + (f" {u}" if u else "")
                    st_str = str(t.get("status") or "ĐẠT").upper()
                    if str(t.get("rag") or "").lower() == "red" or st_str in ("KHÔNG ĐẠT", "FAIL"):
                        hl_rows.append(idx_t)
                    rows.append([str(t.get("code") or f"D{idx_t + 1}"), str(t.get("feature") or ""), nom_str, lim_str, act_str, dev_str, st_str])
                max_tbl_h = max(1.6, bottom - cur_y - (0.84 if bullets else 0.08))
                compact_h = min(max_tbl_h, 0.42 + len(rows) * 0.46)
                _render_native_table(
                    slide, m, cur_y, cw, compact_h, headers, rows, theme,
                    table_style=settings.table_style, highlight_rows=hl_rows,
                )
                if bullets:
                    fy = cur_y + compact_h + 0.12
                    fh = min(0.86, max(0.52, bottom - fy))
                    _add_rect(slide, m, fy, 0.08, fh, fill_rgb=accent_rgb)
                    if lang != "editorial":
                        _add_rect(slide, m + 0.08, fy, cw - 0.08, fh, fill_rgb=surface_alt_rgb, fill_alpha=alpha)
                    _add_bullets_box(
                        slide, m + 0.18, fy + 0.05, cw - 0.28, fh - 0.10,
                        bullets, font_name=font_name, base_pt=9.4, color=text_rgb, accent=accent_rgb, max_items=2,
                    )
            elif isinstance(slide_data.get("table"), dict) and slide_data["table"].get("headers"):
                tbl = slide_data["table"]
                _render_native_table(slide, m, cur_y, cw, avail_h - 0.1, tbl["headers"], tbl.get("rows") or [], theme, table_style=settings.table_style)

        elif layout == "fmea":
            # Layout kỹ thuật 5: Rủi ro & biện pháp kỹ thuật (FMEA-lite: Lỗi, Nguyên nhân, Mức độ/RPN, Biện pháp, Chủ trì)
            fmeas = [f for f in (slide_data.get("fmea_items") or []) if isinstance(f, dict)][:7]
            if not fmeas and slide_data.get("risks"):
                fmeas = [
                    {
                        "id": f"FM-{i + 1:02d}",
                        "failure": r.get("risk", ""),
                        "cause": r.get("impact", ""),
                        "severity": RAG_COLORS.get(str(r.get("rag", "amber")).lower(), ("", "CẢNH BÁO"))[1],
                        "rag": r.get("rag", "amber"),
                        "mitigation": r.get("action", ""),
                        "owner": r.get("owner", ""),
                    }
                    for i, r in enumerate(slide_data["risks"][:7])
                ]
            bullets = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()]
            cur_y = top
            if fmeas:
                red_c = sum(1 for x in fmeas if str(x.get("rag") or "").lower() == "red")
                amb_c = sum(1 for x in fmeas if str(x.get("rag") or "").lower() == "amber")
                grn_c = sum(1 for x in fmeas if str(x.get("rag") or "").lower() == "green")
                strip_h = 0.48
                sgap = 0.14
                sw = (cw - sgap * 3) / 4.0
                for s_i, (sl, sv, sc_hex) in enumerate([
                    ("TỔNG DẠNG LỖI (FMEA)", f"{len(fmeas)} dạng lỗi phân tích", theme["accent_color"]),
                    ("MỨC CAO (RPN ≥ 120)", f"{red_c} ưu tiên chặn ngay", "#B91C1C" if theme.get("is_light") else "#F87171"),
                    ("MỨC TRUNG BÌNH", f"{amb_c} cần giám sát", "#8C5200" if theme.get("is_light") else "#FBBF24"),
                    ("KIỂM SOÁT ỔN ĐỊNH", f"{grn_c} dạng lỗi thấp", "#147236" if theme.get("is_light") else "#34D399"),
                ]):
                    sx = m + s_i * (sw + sgap)
                    _add_rect(slide, sx, cur_y, sw, strip_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75, corner_radius=card_radius, fill_alpha=alpha)
                    _add_rect(slide, sx, cur_y, 0.06, strip_h, fill_rgb=_hex_to_rgb(sc_hex))
                    _add_textbox(slide, sx + 0.12, cur_y + 0.03, sw - 0.18, 0.18, sl, font_name=mono_font, font_size=Pt(7.2), color=muted_rgb, bold=True)
                    _add_textbox(slide, sx + 0.12, cur_y + 0.20, sw - 0.18, 0.25, sv, font_name=mono_font, font_size=Pt(10.0), color=text_rgb, bold=True)
                cur_y += strip_h + 0.12

                headers = ["Mã", "Dạng lỗi kỹ thuật", "Nguyên nhân gốc", "Mức độ / RPN", "Biện pháp kỹ thuật", "Chủ trì"]
                rows = []
                hl_rows = []
                for idx_f, fm in enumerate(fmeas):
                    if str(fm.get("rag") or "").lower() == "red":
                        hl_rows.append(idx_f)
                    rows.append([
                        str(fm.get("id") or f"FM-{idx_f + 1:02d}"),
                        str(fm.get("failure") or ""),
                        str(fm.get("cause") or ""),
                        str(fm.get("severity") or ""),
                        str(fm.get("mitigation") or ""),
                        str(fm.get("owner") or ""),
                    ])
                max_tbl_h = max(1.6, bottom - cur_y - (0.84 if bullets else 0.08))
                compact_h = min(max_tbl_h, 0.42 + len(rows) * 0.50)
                _render_native_table(
                    slide, m, cur_y, cw, compact_h, headers, rows, theme,
                    table_style=settings.table_style, highlight_rows=hl_rows,
                )
                if bullets:
                    fy = cur_y + compact_h + 0.12
                    fh = min(0.86, max(0.52, bottom - fy))
                    _add_rect(slide, m, fy, 0.08, fh, fill_rgb=accent_rgb)
                    if lang != "editorial":
                        _add_rect(slide, m + 0.08, fy, cw - 0.08, fh, fill_rgb=surface_alt_rgb, fill_alpha=alpha)
                    _add_bullets_box(
                        slide, m + 0.18, fy + 0.05, cw - 0.28, fh - 0.10,
                        bullets, font_name=font_name, base_pt=9.4, color=text_rgb, accent=accent_rgb, max_items=2,
                    )

        elif layout == "tech-conclusion":
            # Layout kỹ thuật 6: Kết luận kỹ thuật 3 vùng (Đạt chuẩn / Khuyến nghị kỹ thuật / Giới hạn áp dụng)
            verdict = slide_data.get("tech_verdict") if isinstance(slide_data.get("tech_verdict"), dict) else {}
            recs = [str(x).strip() for x in (slide_data.get("recommendations") or []) if str(x).strip()][:4]
            lims = [str(x).strip() for x in (slide_data.get("limitations") or []) if str(x).strip()][:4]
            if not recs:
                recs = [str(b).strip() for b in (slide_data.get("bullets") or [])[:3] if str(b).strip()]
            if not lims:
                lims = ["Áp dụng đúng dải tải, áp suất & nhiệt độ danh định trong hồ sơ nghiệm thu."]

            grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=m)
            vx, vw = grid.span(0, 5)
            rx, rw = grid.span(5, 7)

            v_rag = str(verdict.get("rag") or "amber").lower()
            v_hex, _ = _rag_style(v_rag, is_light=bool(theme.get("is_light")))
            v_rgb = _hex_to_rgb(v_hex)
            v_status = str(verdict.get("status") or ("ĐẠT CHUẨN" if v_rag == "green" else ("KHÔNG ĐẠT" if v_rag == "red" else "ĐẠT CÓ ĐIỀU KIỆN"))).upper()
            v_score = str(verdict.get("score_label") or "").strip()
            v_summary = str(verdict.get("summary") or slide_data.get("conclusion") or "Hoàn tất đánh giá kỹ thuật nghiệm thu thiết bị.").strip()
            v_signoff = str(verdict.get("signoff") or "KỸ THUẬT · QA/QC · BẢO TRÌ · PHÊ DUYỆT").strip()

            dec_fill = sec_rgb if lang in ("editorial", "swiss", "duotone") else surface_rgb
            dec_text = RGBColor(255, 255, 255) if lang in ("editorial", "swiss", "duotone") else text_rgb
            dec_sub = RGBColor(232, 232, 228) if lang in ("editorial", "swiss", "duotone") else muted_rgb
            _add_rect(
                slide, vx, top, vw, avail_h,
                fill_rgb=dec_fill, border_rgb=v_rgb if lang in ("blueprint", "glass", "data_journalism") else None,
                border_pt=1.2, corner_radius=card_radius, fill_alpha=alpha if lang == "glass" else 1.0,
            )
            _add_rect(slide, vx, top, vw, 0.10, fill_rgb=v_rgb)
            _add_textbox(
                slide, vx + 0.24, top + 0.22, vw - 0.48, 0.26,
                "KẾT LUẬN NGHIỆM THU // VERDICT", font_name=mono_font, font_size=Pt(8.4),
                color=RGBColor(255, 226, 196) if lang in ("editorial", "swiss", "duotone") else accent_rgb, bold=True,
            )
            # Con dấu trạng thái đạt chuẩn nổi bật
            stamp = _add_rect(slide, vx + 0.24, top + 0.56, vw - 0.48, 0.54, fill_rgb=v_rgb, corner_radius=min(6, card_radius))
            tf_st = stamp.text_frame
            tf_st.vertical_anchor = MSO_ANCHOR.MIDDLE
            ps = tf_st.paragraphs[0]
            ps.alignment = PP_ALIGN.CENTER
            rs = ps.add_run()
            rs.text = v_status
            rs.font.name = mono_font
            rs.font.size = Pt(14.0)
            rs.font.bold = True
            rs.font.color.rgb = RGBColor(11, 16, 26) if ((not theme.get("is_light")) and v_rag == "amber") else RGBColor(255, 255, 255)

            if v_score:
                _add_textbox(
                    slide, vx + 0.24, top + 1.20, vw - 0.48, 0.30, v_score,
                    font_name=mono_font, font_size=Pt(9.5), color=dec_sub, bold=True,
                )
            _add_textbox(
                slide, vx + 0.24, top + 1.56, vw - 0.48, max(1.2, avail_h - 2.48),
                v_summary[:240], font_name=title_font if lang == "editorial" else font_name,
                font_size=_fit_font_size(v_summary, 14.0, max_chars=135, min_pt=10.5),
                color=dec_text, bold=True,
            )
            _add_rect(slide, vx + 0.24, top + avail_h - 0.72, vw - 0.48, 0.018, fill_rgb=v_rgb)
            _add_textbox(
                slide, vx + 0.24, top + avail_h - 0.62, vw - 0.48, 0.44,
                v_signoff[:65], font_name=mono_font, font_size=Pt(8.2), color=dec_sub, bold=True,
            )

            # Bên phải trên (56%): Khuyến nghị kỹ thuật
            rec_h = avail_h * 0.54
            lim_y = top + rec_h + 0.16
            lim_h = max(1.2, avail_h - rec_h - 0.16)

            _add_rect(
                slide, rx, top, rw, rec_h,
                fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85,
                corner_radius=card_radius, fill_alpha=alpha,
            )
            _add_rect(slide, rx, top, rw, 0.06, fill_rgb=accent_rgb)
            _add_textbox(
                slide, rx + 0.18, top + 0.12, rw - 0.36, 0.30,
                "KHUYẾN NGHỊ KỸ THUẬT & KHẮC PHỤC", font_name=mono_font, font_size=Pt(9.2), color=accent_rgb, bold=True,
            )
            _add_bullets_box(
                slide, rx + 0.16, top + 0.46, rw - 0.32, rec_h - 0.54,
                recs, font_name=font_name, base_pt=10.4, color=text_rgb, accent=accent_rgb, max_items=4,
            )

            # Bên phải dưới (42%): Giới hạn áp dụng & Điều kiện vận hành
            _add_rect(
                slide, rx, lim_y, rw, lim_h,
                fill_rgb=surface_alt_rgb if lang != "editorial" else surface_rgb,
                border_rgb=v_rgb, border_pt=0.85, corner_radius=card_radius, fill_alpha=alpha,
            )
            _add_rect(slide, rx, lim_y, 0.08, lim_h, fill_rgb=v_rgb)
            _add_textbox(
                slide, rx + 0.20, lim_y + 0.10, rw - 0.34, 0.28,
                "GIỚI HẠN ÁP DỤNG & ĐIỀU KIỆN VẬN HÀNH", font_name=mono_font, font_size=Pt(9.0), color=v_rgb, bold=True,
            )
            _add_bullets_box(
                slide, rx + 0.18, lim_y + 0.42, rw - 0.32, lim_h - 0.48,
                lims, font_name=mono_font if lang == "blueprint" else font_name, base_pt=9.6, color=text_rgb, accent=v_rgb, max_items=4,
            )

        elif layout == "table":
            tbl = slide_data.get("table")
            if isinstance(tbl, dict) and tbl.get("headers"):
                bullets = slide_data.get("bullets") or []
                rows_list = tbl.get("rows") or []
                max_tbl_h = avail_h - (0.95 if bullets else 0.08)
                compact_tbl_h = min(max(1.5, max_tbl_h), 0.46 + max(1, len(rows_list)) * 0.48)
                _render_native_table(
                    slide, m, top, cw, compact_tbl_h,
                    tbl.get("headers") or [], rows_list, theme,
                    table_style=settings.table_style,
                    highlight_rows=tbl.get("highlight_rows"),
                )
                if bullets:
                    strip_y = top + compact_tbl_h + 0.16
                    strip_h = min(1.05, max(0.58, bottom - strip_y))
                    _add_rect(slide, m, strip_y, 0.08, strip_h, fill_rgb=accent_rgb)
                    if lang != "editorial":
                        _add_rect(slide, m + 0.08, strip_y, cw - 0.08, strip_h, fill_rgb=surface_alt_rgb, fill_alpha=alpha)
                    _add_bullets_box(
                        slide, m + 0.16, strip_y + 0.05, cw - 0.28, strip_h - 0.10, bullets,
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
            tgt_lbl = str(ch.get("target_label") or "").strip() if isinstance(ch, dict) else ""
            if isinstance(ch, dict) and ch.get("categories") and ch.get("series"):
                if bullets and not is_portrait and variant == "split_right_notes":
                    chart_w = cw * 0.65
                    gap = 0.22
                    if lang != "editorial":
                        _add_rect(
                            slide, m, top, chart_w, avail_h,
                            fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75,
                            corner_radius=card_radius, fill_alpha=alpha,
                        )
                    ch_top = top + 0.08
                    ch_h = avail_h - 0.16
                    if ann_txt or tgt_lbl:
                        callout_str = ann_txt
                        if tgt_lbl and tgt_lbl.lower() not in callout_str.lower():
                            callout_str = f"{callout_str}  ·  {tgt_lbl}" if callout_str else tgt_lbl
                        _add_rect(slide, m + 0.10, ch_top, 0.07, 0.36, fill_rgb=accent_rgb)
                        if lang != "editorial":
                            _add_rect(slide, m + 0.17, ch_top, chart_w - 0.27, 0.36, fill_rgb=surface_alt_rgb, fill_alpha=0.85 if lang == "glass" else 1.0)
                        _add_textbox(
                            slide, m + 0.24, ch_top + 0.02, chart_w - 0.38, 0.32,
                            callout_str[:125], font_name=font_name, font_size=Pt(9.4), color=text_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE,
                        )
                        ch_top += 0.44
                        ch_h -= 0.44
                    _render_native_chart(
                        slide, m + 0.10, ch_top, chart_w - 0.20, max(1.6, ch_h), ch, theme, settings.default_chart_type
                    )
                    side_x = m + chart_w + gap
                    side_w = cw - chart_w - gap
                    _render_insight_rail(slide, side_x, top, side_w, avail_h, "Nhận định & Hành động", bullets, theme)
                else:
                    ch_h = avail_h * (0.70 if bullets else 0.98)
                    if lang != "editorial":
                        _add_rect(slide, m, top, cw, ch_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75, fill_alpha=alpha)
                    _render_native_chart(
                        slide, m + 0.12, top + 0.08, cw - 0.24, ch_h - 0.16, ch, theme, settings.default_chart_type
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
                for r in risks[:7]:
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
                gap_x = 0.42 if lang == "editorial" else 0.22
                gap_y = 0.24
                cw_card = (cw - gap_x * (cols - 1)) / cols
                ch_card = (avail_h - gap_y * (rows_n - 1)) / max(1, rows_n)
                for i, item in enumerate(items):
                    ri, ci = divmod(i, cols)
                    cx = m + ci * (cw_card + gap_x)
                    cy = top + ri * (ch_card + gap_y)
                    clean_item = item.lstrip("0123456789 .·-:") or item
                    num_str = f"{i + 1:02d}"

                    if lang == "editorial":
                        _add_rect(slide, cx, cy, cw_card, 0.02, fill_rgb=border_rgb)
                        _add_rect(slide, cx, cy, 0.72, 0.045, fill_rgb=accent_rgb)
                        _add_textbox(slide, cx, cy + 0.10, 1.15, 0.92, num_str, font_name=title_font, font_size=Pt(42), color=accent_rgb, bold=True)
                        _add_textbox(
                            slide, cx + 1.22, cy + 0.14, cw_card - 1.26, ch_card - 0.22,
                            clean_item[:180], font_name=font_name, font_size=_fit_font_size(clean_item, 12.2, max_chars=115, min_pt=9.6),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
                    elif lang == "swiss":
                        _add_rect(slide, cx, cy, cw_card, 0.04, fill_rgb=sec_rgb)
                        _add_rect(slide, cx, cy + 0.14, 1.05, min(1.05, ch_card - 0.24), fill_rgb=accent_rgb if i == 0 else sec_rgb)
                        _add_textbox(
                            slide, cx, cy + 0.14, 1.05, min(1.05, ch_card - 0.24), num_str,
                            font_name=title_font, font_size=Pt(34), color=RGBColor(255, 255, 255),
                            bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                        )
                        _add_textbox(
                            slide, cx + 1.24, cy + 0.14, cw_card - 1.28, ch_card - 0.22,
                            clean_item[:180], font_name=font_name, font_size=_fit_font_size(clean_item, 12.2, max_chars=115, min_pt=9.6),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
                    elif lang == "duotone":
                        blk_fill = accent_rgb if i % 2 == 1 else sec_rgb
                        _add_rect(slide, cx, cy, cw_card, ch_card, fill_rgb=surface_rgb, border_rgb=sec_rgb, border_pt=0.9, corner_radius=card_radius)
                        _add_rect(slide, cx, cy, 1.08, ch_card, fill_rgb=blk_fill)
                        _add_textbox(
                            slide, cx, cy, 1.08, ch_card, num_str,
                            font_name=title_font, font_size=Pt(36), color=RGBColor(255, 255, 255),
                            bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                        )
                        _add_textbox(
                            slide, cx + 1.24, cy + 0.12, cw_card - 1.38, ch_card - 0.24,
                            clean_item[:180], font_name=font_name, font_size=_fit_font_size(clean_item, 12.0, max_chars=115, min_pt=9.6),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
                    elif lang == "blueprint":
                        _add_rect(slide, cx, cy, cw_card, ch_card, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.85)
                        _add_rect(slide, cx, cy, 0.08, ch_card, fill_rgb=accent_rgb)
                        _add_textbox(slide, cx + 0.18, cy + 0.10, 1.05, 0.34, f"SEC // {num_str}", font_name=mono_font, font_size=Pt(9.0), color=accent_rgb, bold=True)
                        _add_textbox(slide, cx + 0.18, cy + 0.44, 0.90, 0.85, num_str, font_name=mono_font, font_size=Pt(30), color=text_rgb, bold=True)
                        _add_textbox(
                            slide, cx + 1.15, cy + 0.18, cw_card - 1.30, ch_card - 0.32,
                            clean_item[:180], font_name=font_name, font_size=_fit_font_size(clean_item, 11.8, max_chars=115, min_pt=9.5),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
                    elif lang == "glass":
                        _add_rect(
                            slide, cx, cy, cw_card, ch_card,
                            fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.9,
                            corner_radius=card_radius, fill_alpha=alpha, border_alpha=0.65,
                        )
                        _add_textbox(slide, cx + 0.22, cy + 0.14, 0.95, ch_card - 0.28, num_str, font_name=title_font, font_size=Pt(36), color=accent_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                        _add_textbox(
                            slide, cx + 1.22, cy + 0.16, cw_card - 1.40, ch_card - 0.32,
                            clean_item[:180], font_name=font_name, font_size=_fit_font_size(clean_item, 12.0, max_chars=115, min_pt=9.5),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
                    else:
                        _add_rect(slide, cx, cy, cw_card, ch_card, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.75)
                        _add_rect(slide, cx, cy, cw_card, 0.05, fill_rgb=accent_rgb if i % 2 == 0 else sec_rgb)
                        _add_textbox(slide, cx + 0.18, cy + 0.14, 0.95, ch_card - 0.28, num_str, font_name=mono_font, font_size=Pt(34), color=accent_rgb if i % 2 == 0 else sec_rgb, bold=True, valign=MSO_ANCHOR.MIDDLE)
                        _add_textbox(
                            slide, cx + 1.18, cy + 0.14, cw_card - 1.32, ch_card - 0.28,
                            clean_item[:180], font_name=font_name, font_size=_fit_font_size(clean_item, 11.8, max_chars=115, min_pt=9.5),
                            color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                        )
            else:
                _add_rect(slide, m, top, cw, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.8)

        elif layout == "conclusion":
            items = [str(b).strip() for b in (slide_data.get("bullets") or []) if str(b).strip()][:4]
            if items and not is_portrait:
                grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=m)
                dec_x, dec_w = grid.span(0, 5)
                act_x, act_w = grid.span(5, 7)

                dec_fill = sec_rgb if lang in ("editorial", "swiss", "duotone") else surface_rgb
                dec_text = RGBColor(255, 255, 255) if lang in ("editorial", "swiss", "duotone") else text_rgb
                dec_sub = RGBColor(235, 232, 224) if lang in ("editorial", "swiss", "duotone") else muted_rgb
                _add_rect(
                    slide, dec_x, top, dec_w, avail_h,
                    fill_rgb=dec_fill, border_rgb=accent_rgb if lang in ("blueprint", "glass", "data_journalism") else None,
                    border_pt=1.0, corner_radius=card_radius, fill_alpha=alpha if lang == "glass" else 1.0,
                )
                _add_rect(slide, dec_x, top, dec_w, 0.10, fill_rgb=accent_rgb)
                _add_textbox(
                    slide, dec_x + 0.26, top + 0.28, dec_w - 0.52, 0.32,
                    "QUYẾT ĐỊNH PHÊ DUYỆT  //  VERDICT", font_name=mono_font, font_size=Pt(8.8),
                    color=accent_rgb if lang not in ("swiss", "duotone") else RGBColor(255, 225, 195), bold=True,
                )
                verdict_txt = str(slide_data.get("conclusion") or slide_data.get("title") or "Phê duyệt kế hoạch hành động 7–14–30 ngày.")
                _add_textbox(
                    slide, dec_x + 0.26, top + 0.72, dec_w - 0.52, avail_h - 1.75,
                    verdict_txt[:220], font_name=title_font if lang == "editorial" else font_name,
                    font_size=_fit_font_size(verdict_txt, 20.0, max_chars=95, min_pt=14.0),
                    color=dec_text, bold=True,
                )
                _add_rect(slide, dec_x + 0.26, top + avail_h - 0.88, dec_w - 0.52, 0.02, fill_rgb=accent_rgb)
                _add_textbox(
                    slide, dec_x + 0.26, top + avail_h - 0.76, dec_w - 0.52, 0.54,
                    f"MỐC HÀNH ĐỘNG: {len(items)} HẠNG MỤC TRỌNG TÂM · CHỜ XÁC NHẬN",
                    font_name=mono_font, font_size=Pt(8.5), color=dec_sub, bold=True,
                )

                tags = ["07D", "14D", "30D", "LƯU Ý"]
                bar_hexes = ["#B91C1C" if theme.get("is_light") else "#EF4444", theme["accent_color"], "#147236" if theme.get("is_light") else "#22C55E", theme["border_color"]]
                row_gap = 0.18
                row_h = (avail_h - row_gap * (len(items) - 1)) / len(items)
                for i, item in enumerate(items):
                    ry = top + i * (row_h + row_gap)
                    t_rgb = _hex_to_rgb(bar_hexes[i % len(bar_hexes)])
                    if lang == "editorial":
                        _add_rect(slide, act_x, ry, act_w, 0.02, fill_rgb=border_rgb)
                        _add_rect(slide, act_x, ry, 0.85, 0.045, fill_rgb=t_rgb)
                    else:
                        _add_rect(slide, act_x, ry, act_w, row_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.8, corner_radius=card_radius, fill_alpha=alpha)
                        _add_rect(slide, act_x, ry, 0.10, row_h, fill_rgb=t_rgb)
                    _add_textbox(
                        slide, act_x + 0.22, ry + 0.10, 0.92, row_h - 0.20,
                        tags[i % len(tags)], font_name=mono_font, font_size=Pt(22), color=t_rgb,
                        bold=True, valign=MSO_ANCHOR.MIDDLE,
                    )
                    _add_textbox(
                        slide, act_x + 1.24, ry + 0.10, act_w - 1.40, row_h - 0.20,
                        item[:210], font_name=font_name, font_size=_fit_font_size(item, 11.4, max_chars=135, min_pt=9.4),
                        color=text_rgb, valign=MSO_ANCHOR.MIDDLE,
                    )
            else:
                _add_rect(slide, m, top, cw, avail_h, fill_rgb=surface_rgb, border_rgb=border_rgb, border_pt=0.9, fill_alpha=alpha)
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

        _embed_bundled_fonts(prs)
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

    _embed_bundled_fonts(prs)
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
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OSError(
            f"Không tạo/ghi được thư mục xuất '{output_dir}' ({exc}). "
            "Máy công ty có thể chặn ghi — hãy chọn thư mục khác hoặc định dạng ZIP."
        ) from exc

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
        try:
            zip_path.write_bytes(zip_bytes)
        except OSError as exc:
            raise OSError(f"Không ghi được file ZIP '{zip_path.name}' ({exc}). Hãy chọn thư mục xuất khác.") from exc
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
    try:
        pptx_path.write_bytes(pptx_bytes)
    except OSError as exc:
        raise OSError(
            f"Không ghi được file PPTX '{pptx_path.name}' ({exc}). "
            "Máy công ty có thể chặn ghi đuôi .pptx — hãy chọn định dạng ZIP."
        ) from exc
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
                meta_bits = [
                    f"{k}: {st[k]}"
                    for k in ("duration", "input", "output", "owner")
                    if st.get(k)
                ]
                suffix = f" ({' · '.join(meta_bits)})" if meta_bits else ""
                lines.append(f"- **Bước {st.get('step', '')} — {st.get('title', '')}**: {st.get('detail', '')}{suffix}")
            lines.append("")

        if s.get("spec_groups"):
            for sg in s["spec_groups"]:
                lines.append(f"### {sg.get('group', 'Thông số')}")
                lines.append("| Thông số | Giá trị | Đơn vị | Ghi chú |")
                lines.append("| --- | ---: | --- | --- |")
                for it in sg.get("items") or []:
                    lines.append(f"| {it.get('name', '')} | {it.get('value', '')} | {it.get('unit', '')} | {it.get('note', '')} |")
                lines.append("")

        if isinstance(s.get("diagram"), dict) and s["diagram"].get("nodes"):
            lines.append(f"**Sơ đồ hệ thống:** {s['diagram'].get('title', '')}")
            for nd in s["diagram"].get("nodes") or []:
                lines.append(f"- `[{nd.get('code', '')}]` **{nd.get('label', '')}**: {nd.get('sub', '')}")
            for ed in s["diagram"].get("edges") or []:
                lines.append(f"  - `{ed.get('from', '')} → {ed.get('to', '')}` ({ed.get('signal', '')}): {ed.get('label', '')}")
            lines.append("")

        if s.get("measurements"):
            lines.append("| Thông số đo | Đo thực | Giới hạn (LSL..USL) | Trạng thái | Ghi chú |")
            lines.append("| --- | ---: | --- | --- | --- |")
            for ms in s["measurements"]:
                u = ms.get("unit", "")
                lines.append(f"| {ms.get('name', '')} | {ms.get('value', '')} {u} | {ms.get('lsl', '')}..{ms.get('usl', '')} {u} | {ms.get('status', '')} | {ms.get('note', '')} |")
            lines.append("")

        if s.get("tolerances"):
            lines.append("| Mã | Đặc tính | Danh định | LSL..USL | Đo thực | Độ lệch | Kết luận |")
            lines.append("| --- | --- | ---: | --- | ---: | ---: | --- |")
            for tl in s["tolerances"]:
                u = tl.get("unit", "")
                lines.append(f"| {tl.get('code', '')} | {tl.get('feature', '')} | {tl.get('nominal', '')} {u} | {tl.get('lsl', '')}..{tl.get('usl', '')} {u} | {tl.get('actual', '')} {u} | {tl.get('deviation', '')} {u} | {tl.get('status', '')} |")
            lines.append("")

        if s.get("callouts"):
            lines.append("| # | Cụm chi tiết | Thông số / Ghi nhận | Trạng thái |")
            lines.append("| :---: | --- | --- | --- |")
            for co in s["callouts"]:
                lines.append(f"| {co.get('num', '')} | {co.get('part', '')} | {co.get('spec', '')} | {co.get('status', '')} |")
            lines.append("")

        if s.get("fmea_items"):
            lines.append("| Mã | Dạng lỗi | Nguyên nhân | Mức độ / RPN | Biện pháp kỹ thuật | Chủ trì |")
            lines.append("| --- | --- | --- | --- | --- | --- |")
            for fm in s["fmea_items"]:
                lines.append(f"| {fm.get('id', '')} | {fm.get('failure', '')} | {fm.get('cause', '')} | {fm.get('severity', '')} | {fm.get('mitigation', '')} | {fm.get('owner', '')} |")
            lines.append("")

        if isinstance(s.get("tech_verdict"), dict) and s["tech_verdict"].get("status"):
            tv = s["tech_verdict"]
            lines.append(f"**Kết luận nghiệm thu:** `{tv.get('status')}` — {tv.get('summary', '')}")
            if s.get("recommendations"):
                lines.append("### Khuyến nghị kỹ thuật")
                for rc in s["recommendations"]:
                    lines.append(f"- {rc}")
            if s.get("limitations"):
                lines.append("### Giới hạn áp dụng")
                for lm in s["limitations"]:
                    lines.append(f"- {lm}")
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
