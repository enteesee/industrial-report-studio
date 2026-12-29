"""Style Reference & Custom Theme từ PPTX (SPEC 16 + Theme Studio):
- Trích xuất tất định 0 token từ Theme XML / Slide Master / Layouts / Slides của file PPTX.
- Kiểm tra & tự sửa tương phản WCAG AA (>= 4.5:1), báo rõ phần trích được / không trích được.
- Tinh chỉnh bằng AI qua prompt tùy chọn (chỉ gửi tóm tắt token JSON, nhận patch có schema, diff trước/sau).
- Giữ nguyên hỗ trợ ảnh mẫu (Pillow + Vision tùy chọn) và cache SHA-256.
"""

from __future__ import annotations

import base64
import colorsys
import copy
import hashlib
import io
import json
import math
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER

from app.fonts import safe_font_name
from app.ai_client import AIClientError, OpenAICompatibleClient
from app.ai_log import log_ai_event
from app.cache import get_cached_analysis, set_cached_analysis
from app.token_budget import compute_artifact_max_tokens
from app.design_system import (
    VALID_FOOTER_POSITIONS,
    VALID_LOGO_POSITIONS,
    contrast_ratio,
    ensure_theme_wcag_contrast,
    export_theme_json,
    import_theme_json,
    relative_luminance,
)
from app.templates import DEFAULT_THEME_ID, resolve_theme

VALID_SIMILARITY_LEVELS = ("strict", "inspired", "colors_only")

SIMILARITY_LABELS: dict[str, str] = {
    "strict": "Giống chặt (bảng màu + nền + font + mật độ)",
    "inspired": "Lấy cảm hứng (giữ tinh thần màu & tỷ lệ, tối ưu đọc rõ)",
    "colors_only": "Chỉ lấy màu (giữ cấu trúc & font chuẩn công nghiệp)",
}

_NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
}

_MONO_FONT_HINTS = (
    "mono",
    "consolas",
    "courier",
    "fira code",
    "cascadia",
    "menlo",
    "monaco",
    "inconsolata",
    "source code",
)

_TOKEN_FIELD_LABELS: dict[str, str] = {
    "name": "Tên theme",
    "is_light": "Chế độ sáng/tối",
    "bg_color": "Màu nền",
    "surface_color": "Màu bề mặt",
    "surface_alt_color": "Bề mặt phụ",
    "border_color": "Màu viền",
    "text_color": "Màu chữ chính",
    "muted_color": "Màu chữ phụ",
    "accent_color": "Màu nhấn",
    "chart_palette": "Palette biểu đồ",
    "font_family": "Font nội dung",
    "title_font_family": "Font tiêu đề",
    "mono_font": "Font mono",
    "base_font_size": "Cỡ chữ nội dung",
    "title_font_size": "Cỡ chữ tiêu đề",
    "corner_radius": "Bo góc",
    "footer_position": "Vị trí footer",
    "logo_position": "Vị trí logo",
}


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, int(round(c)))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    c = (hex_color or "#1B2027").strip().lstrip("#")
    if len(c) != 6:
        return (27, 32, 39)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return (27, 32, 39)


def _normalize_hex(val: Any) -> Optional[str]:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    if not s.startswith("#"):
        s = "#" + s
    if len(s) != 7:
        return None
    try:
        int(s[1:], 16)
        return s.upper()
    except ValueError:
        return None


def _adjust_brightness(hex_color: str, delta: float) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    return _rgb_to_hex((int(r + delta), int(g + delta), int(b + delta)))


def _color_distance(hex_a: str, hex_b: str) -> int:
    ra, ga, ba = _hex_to_rgb(hex_a)
    rb, gb, bb = _hex_to_rgb(hex_b)
    return abs(ra - rb) + abs(ga - gb) + abs(ba - bb)


def _saturation(rgb: tuple[int, int, int]) -> float:
    _h, _l, s = colorsys.rgb_to_hls(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    return s


def _apply_drawingml_color_mods(hex_color: str, color_el: ET.Element) -> str:
    """Áp lumMod / lumOff / tint / shade cơ bản của DrawingML lên màu gốc."""
    r, g, b = _hex_to_rgb(hex_color)
    lum_mod_el = color_el.find("a:lumMod", _NS)
    lum_off_el = color_el.find("a:lumOff", _NS)
    tint_el = color_el.find("a:tint", _NS)
    shade_el = color_el.find("a:shade", _NS)

    if lum_mod_el is not None or lum_off_el is not None:
        h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        if lum_mod_el is not None:
            try:
                l *= int(lum_mod_el.attrib.get("val", "100000")) / 100000.0
            except ValueError:
                pass
        if lum_off_el is not None:
            try:
                l += int(lum_off_el.attrib.get("val", "0")) / 100000.0
            except ValueError:
                pass
        l = max(0.0, min(1.0, l))
        cr, cg, cb = colorsys.hls_to_rgb(h, l, s)
        r, g, b = int(round(cr * 255)), int(round(cg * 255)), int(round(cb * 255))

    if tint_el is not None:
        try:
            t = int(tint_el.attrib.get("val", "100000")) / 100000.0
            r = int(round(r * t + 255 * (1.0 - t)))
            g = int(round(g * t + 255 * (1.0 - t)))
            b = int(round(b * t + 255 * (1.0 - t)))
        except ValueError:
            pass

    if shade_el is not None:
        try:
            sh = int(shade_el.attrib.get("val", "100000")) / 100000.0
            r = int(round(r * sh))
            g = int(round(g * sh))
            b = int(round(b * sh))
        except ValueError:
            pass

    return _rgb_to_hex((r, g, b))


def _resolve_xml_fill_color(
    parent_el: Optional[ET.Element],
    scheme_colors: dict[str, str],
    clr_map: dict[str, str],
) -> Optional[str]:
    """Đọc màu solidFill (srgbClr / schemeClr / sysClr) từ phần tử XML DrawingML."""
    if parent_el is None:
        return None
    for tag in ("a:srgbClr", "a:schemeClr", "a:sysClr"):
        el = parent_el.find(tag, _NS)
        if el is None:
            continue
        if tag == "a:srgbClr":
            hx = _normalize_hex(el.attrib.get("val", ""))
            if hx:
                return _apply_drawingml_color_mods(hx, el)
        elif tag == "a:sysClr":
            hx = _normalize_hex(el.attrib.get("lastClr", ""))
            if hx:
                return _apply_drawingml_color_mods(hx, el)
        elif tag == "a:schemeClr":
            key = el.attrib.get("val", "")
            mapped = clr_map.get(key, key)
            base_hx = scheme_colors.get(mapped) or scheme_colors.get(key)
            if base_hx:
                return _apply_drawingml_color_mods(base_hx, el)
    return None


def _extract_bg_from_xml(
    part_el: Optional[ET.Element],
    scheme_colors: dict[str, str],
    clr_map: dict[str, str],
) -> Optional[str]:
    if part_el is None:
        return None
    bg_el = part_el.find("p:cSld/p:bg", _NS)
    if bg_el is None:
        return None
    solid = bg_el.find("p:bgPr/a:solidFill", _NS)
    if solid is not None:
        return _resolve_xml_fill_color(solid, scheme_colors, clr_map)
    bg_ref = bg_el.find("p:bgRef", _NS)
    if bg_ref is not None:
        return _resolve_xml_fill_color(bg_ref, scheme_colors, clr_map)
    grad_stops = bg_el.findall("p:bgPr/a:gradFill/a:gsLst/a:gs", _NS)
    if grad_stops:
        return _resolve_xml_fill_color(grad_stops[0], scheme_colors, clr_map)
    return None


def _detect_slide_size_preset(w_in: float, h_in: float) -> str:
    presets = [
        ("16:9", 13.333, 7.5),
        ("16:9", 10.0, 5.625),
        ("4:3", 10.0, 7.5),
        ("16:10", 12.8, 8.0),
        ("16:10", 10.0, 6.25),
        ("a4_landscape", 11.693, 8.268),
        ("a4_portrait", 8.268, 11.693),
    ]
    for key, pw, ph in presets:
        if abs(w_in - pw) <= 0.18 and abs(h_in - ph) <= 0.18:
            return key
    return "custom"


def _resolve_font_name(raw_name: Optional[str], major_font: str, minor_font: str) -> str:
    name = (raw_name or "").strip()
    if not name:
        return ""
    if name.startswith("+mj"):
        return major_font
    if name.startswith("+mn"):
        return minor_font
    return name


def _is_mono_font(font_name: str) -> bool:
    low = (font_name or "").strip().lower()
    return any(hint in low for hint in _MONO_FONT_HINTS)


def extract_palette_from_images(image_blobs: list[bytes]) -> dict[str, Any]:
    """
    Trích bảng màu chủ đạo từ 1 hoặc nhiều ảnh mẫu bằng Pillow (0 token AI — SPEC 16).
    Xác định nền sáng/tối, màu bề mặt, màu viền, chữ tương phản chuẩn WCAG và màu nhấn bão hòa nhất.
    """
    if not image_blobs:
        raise ValueError("Cần ít nhất 1 ảnh mẫu để trích bảng màu.")

    color_counts: Counter[tuple[int, int, int]] = Counter()
    edge_counts: Counter[tuple[int, int, int]] = Counter()

    for blob in image_blobs:
        with Image.open(io.BytesIO(blob)) as im:
            rgb_im = im.convert("RGB")
            rgb_im.thumbnail((160, 160))
            quant = rgb_im.quantize(colors=12, method=Image.Quantize.MEDIANCUT).convert("RGB")
            w, h = quant.size
            get_px = getattr(quant, "get_flattened_data", quant.getdata)
            pixels = list(get_px())
            for idx, px in enumerate(pixels):
                bucket = (px[0] // 4 * 4, px[1] // 4 * 4, px[2] // 4 * 4)
                color_counts[bucket] += 1
                y, x = divmod(idx, w)
                if x < 6 or x >= w - 6 or y < 6 or y >= h - 6:
                    edge_counts[bucket] += 1

    bg_rgb = edge_counts.most_common(1)[0][0] if edge_counts else color_counts.most_common(1)[0][0]
    bg_hex = _rgb_to_hex(bg_rgb)
    bg_lum = relative_luminance(bg_hex)
    is_light = bg_lum > 0.42

    accent_rgb = None
    best_score = -1.0
    total_px = max(1, sum(color_counts.values()))
    for rgb, cnt in color_counts.most_common(16):
        dist = sum(abs(rgb[i] - bg_rgb[i]) for i in range(3))
        if dist < 55:
            continue
        sat = _saturation(rgb)
        freq = cnt / float(total_px)
        score = sat * 2.2 + min(0.25, freq) * 1.5 + (dist / 765.0)
        if score > best_score:
            best_score = score
            accent_rgb = rgb

    accent_hex = _rgb_to_hex(accent_rgb) if accent_rgb else ("#D4580F" if is_light else "#E86A17")
    surface_hex = "#FFFFFF" if is_light else _adjust_brightness(bg_hex, 12)
    surface_alt_hex = _adjust_brightness(bg_hex, -10) if is_light else _adjust_brightness(bg_hex, 22)
    border_hex = _adjust_brightness(bg_hex, -36) if is_light else _adjust_brightness(bg_hex, 38)
    text_hex = "#18212B" if is_light else "#E8EEF5"
    muted_hex = "#52606F" if is_light else "#9BA7B4"

    if contrast_ratio(text_hex, bg_hex) < 4.5:
        text_hex = "#0F141A" if is_light else "#F5F7FA"

    top_palette = [_rgb_to_hex(rgb) for rgb, _ in color_counts.most_common(6)]
    return {
        "is_light": is_light,
        "bg_color": bg_hex,
        "surface_color": surface_hex,
        "surface_alt_color": surface_alt_hex,
        "border_color": border_hex,
        "text_color": text_hex,
        "muted_color": muted_hex,
        "accent_color": accent_hex,
        "palette_swatches": top_palette,
    }


def extract_pptx_theme_details(pptx_bytes: bytes, filename: str = "reference.pptx") -> dict[str, Any]:
    """
    Trích xuất TẤT ĐỊNH 0 token từ file PPTX:
    - Theme XML (dk1/lt1/dk2/lt2/accent1-6/hlink/folHlink, majorFont/minorFont)
    - Slide Master & Layouts (clrMap, txStyles, nền, logo lặp lại)
    - Slides thực tế (màu nền, màu fill & màu chữ theo tần suất, palette biểu đồ native,
      cỡ chữ tiêu đề/nội dung, bo góc, vị trí footer/logo, kích thước slide).
    - Tự kiểm tra & sửa tương phản WCAG AA (>= 4.5:1), trả báo cáo rõ phần trích được & không trích được.
    """
    prs = Presentation(io.BytesIO(pptx_bytes))
    slide_w_emu = int(prs.slide_width or 12192000)
    slide_h_emu = int(prs.slide_height or 6858000)
    slide_w_in = round(slide_w_emu / 914400.0, 3)
    slide_h_in = round(slide_h_emu / 914400.0, 3)
    slide_size_preset = _detect_slide_size_preset(slide_w_in, slide_h_in)

    extracted_items: list[str] = [
        f"Kích thước slide: {slide_size_preset} ({slide_w_in:.2f} × {slide_h_in:.2f} in)"
    ]
    missing_items: list[str] = []

    # 1. Đọc clrMap từ Slide Master
    clr_map: dict[str, str] = {
        "bg1": "lt1",
        "tx1": "dk1",
        "bg2": "lt2",
        "tx2": "dk2",
        "accent1": "accent1",
        "accent2": "accent2",
        "accent3": "accent3",
        "accent4": "accent4",
        "accent5": "accent5",
        "accent6": "accent6",
        "hlink": "hlink",
        "folHlink": "folHlink",
    }
    try:
        cmap_el = prs.slide_master._element.find("p:clrMap", _NS)
        if cmap_el is not None:
            for k, v in cmap_el.attrib.items():
                if v:
                    clr_map[k] = v
    except Exception:
        pass

    # 2. Đọc Theme XML: clrScheme (12 màu) + fontScheme (majorFont / minorFont)
    scheme_colors: dict[str, str] = {}
    major_font = ""
    minor_font = ""
    theme_xml_name = ""
    try:
        for rel in prs.slide_master.part.rels.values():
            if "theme" in str(rel.reltype).lower():
                root = ET.fromstring(rel.target_part.blob)
                theme_xml_name = (root.attrib.get("name") or "").strip()
                clr_scheme = root.find(".//a:clrScheme", _NS)
                if clr_scheme is not None:
                    for tag in (
                        "dk1",
                        "lt1",
                        "dk2",
                        "lt2",
                        "accent1",
                        "accent2",
                        "accent3",
                        "accent4",
                        "accent5",
                        "accent6",
                        "hlink",
                        "folHlink",
                    ):
                        el = clr_scheme.find(f"a:{tag}", _NS)
                        if el is not None:
                            hx = _resolve_xml_fill_color(el, scheme_colors, clr_map)
                            if hx:
                                scheme_colors[tag] = hx

                font_scheme = root.find(".//a:fontScheme", _NS)
                if font_scheme is not None:
                    maj_el = font_scheme.find("a:majorFont/a:latin", _NS)
                    min_el = font_scheme.find("a:minorFont/a:latin", _NS)
                    if maj_el is not None and maj_el.attrib.get("typeface"):
                        major_font = maj_el.attrib["typeface"].strip()
                    if min_el is not None and min_el.attrib.get("typeface"):
                        minor_font = min_el.attrib["typeface"].strip()
                break
    except Exception:
        pass

    if scheme_colors:
        extracted_items.append(
            f"Theme XML ({theme_xml_name or 'clrScheme'}): {len(scheme_colors)} màu chuẩn (dk/lt/accent/hlink)"
        )
    else:
        missing_items.append("Không tìm thấy Theme XML clrScheme — suy màu từ shape thực tế")

    if major_font or minor_font:
        extracted_items.append(
            f"Font Scheme XML: tiêu đề '{major_font or minor_font}', nội dung '{minor_font or major_font}'"
        )
    else:
        missing_items.append("Không có fontScheme trong Theme XML — suy font từ text run thực tế")

    # 3. Đọc txStyles từ Slide Master (cỡ chữ & màu mặc định của tiêu đề/nội dung)
    master_title_sizes: list[float] = []
    master_body_sizes: list[float] = []
    master_text_colors: Counter[str] = Counter()
    try:
        tx_styles = prs.slide_master._element.find("p:txStyles", _NS)
        if tx_styles is not None:
            for style_tag, bucket in (("p:titleStyle", master_title_sizes), ("p:bodyStyle", master_body_sizes)):
                st_el = tx_styles.find(style_tag, _NS)
                if st_el is None:
                    continue
                lvl1 = st_el.find("a:lvl1pPr/a:defRPr", _NS)
                if lvl1 is not None:
                    sz = lvl1.attrib.get("sz")
                    if sz and sz.isdigit():
                        bucket.append(round(int(sz) / 100.0, 1))
                    col = _resolve_xml_fill_color(lvl1.find("a:solidFill", _NS), scheme_colors, clr_map)
                    if col:
                        master_text_colors[col] += 1
    except Exception:
        pass

    master_bg = _extract_bg_from_xml(prs.slide_master._element, scheme_colors, clr_map)

    # 4. Quét thực tế các slide, layout & master: nền, fill, text color, font, cỡ chữ, chart, footer, logo, bo góc
    bg_counter: Counter[str] = Counter()
    fill_counter: Counter[str] = Counter()
    fill_slide_spread: dict[str, set[int]] = {}
    card_fill_counter: Counter[str] = Counter()
    text_color_counter: Counter[str] = Counter()
    title_font_counter: Counter[str] = Counter()
    body_font_counter: Counter[str] = Counter()
    mono_font_counter: Counter[str] = Counter()
    title_sizes: list[float] = []
    body_sizes: list[float] = []
    chart_colors: list[str] = []
    footer_pos_counter: Counter[str] = Counter()
    logo_pos_counter: Counter[str] = Counter()
    rounded_rect_count = 0
    sharp_rect_count = 0
    rounded_adj_vals: list[int] = []

    def _classify_corner(left: int, top: int, width: int, height: int) -> Optional[str]:
        cx = (left + width / 2.0) / max(1, slide_w_emu)
        cy = (top + height / 2.0) / max(1, slide_h_emu)
        if width > slide_w_emu * 0.34 or height > slide_h_emu * 0.24:
            return None
        if cy <= 0.24:
            if cx <= 0.35:
                return "top-left"
            if cx >= 0.65:
                return "top-right"
        elif cy >= 0.78:
            if cx <= 0.35:
                return "bottom-left"
            if cx >= 0.65:
                return "bottom-right"
        return None

    # Logo trên Slide Master & Layouts (trọng số cao vì là tài nguyên thương hiệu lặp lại)
    for container in [prs.slide_master] + list(prs.slide_layouts)[:8]:
        for sh in container.shapes:
            try:
                if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    corner = _classify_corner(int(sh.left), int(sh.top), int(sh.width), int(sh.height))
                    if corner:
                        logo_pos_counter[corner] += 3
                if getattr(sh, "is_placeholder", False):
                    ph_type = sh.placeholder_format.type
                    if ph_type in (PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.DATE):
                        cx = (int(sh.left) + int(sh.width) / 2.0) / max(1, slide_w_emu)
                        pos = "bottom-left" if cx < 0.38 else ("bottom-right" if cx > 0.62 else "bottom-center")
                        footer_pos_counter[pos] += 1
            except Exception:
                continue

    slides_sample = list(prs.slides)[:15]
    slide_logo_hits: Counter[str] = Counter()

    for slide_i, slide in enumerate(slides_sample):
        # Nền slide -> layout -> master
        s_bg = (
            _extract_bg_from_xml(slide._element, scheme_colors, clr_map)
            or _extract_bg_from_xml(slide.slide_layout._element, scheme_colors, clr_map)
            or master_bg
        )
        if s_bg:
            bg_counter[s_bg] += 1

        for sh in slide.shapes:
            sh_left = int(getattr(sh, "left", 0) or 0)
            sh_top = int(getattr(sh, "top", 0) or 0)
            sh_w = int(getattr(sh, "width", 0) or 0)
            sh_h = int(getattr(sh, "height", 0) or 0)
            area_ratio = (sh_w * sh_h) / float(max(1, slide_w_emu * slide_h_emu))

            # Logo (ảnh nhỏ ở góc)
            try:
                if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    corner = _classify_corner(sh_left, sh_top, sh_w, sh_h)
                    if corner:
                        slide_logo_hits[corner] += 1
            except Exception:
                pass

            # Kiểm tra hình chữ nhật bo góc vs vuông góc
            try:
                prst_geom = sh._element.find(".//p:spPr/a:prstGeom", _NS)
                if prst_geom is not None:
                    prst = prst_geom.attrib.get("prst", "")
                    if prst == "roundRect":
                        rounded_rect_count += 1
                        gd = prst_geom.find("a:avLst/a:gd", _NS)
                        if gd is not None and gd.attrib.get("fmla", "").startswith("val "):
                            try:
                                rounded_adj_vals.append(int(gd.attrib["fmla"].split()[1]))
                            except ValueError:
                                pass
                    elif prst == "rect" and area_ratio >= 0.015:
                        sharp_rect_count += 1
            except Exception:
                pass

            # Màu fill shape (hỗ trợ cả srgbClr và schemeClr)
            fill_hx: Optional[str] = None
            try:
                sp_pr = sh._element.find("p:spPr", _NS)
                if sp_pr is not None:
                    solid = sp_pr.find("a:solidFill", _NS)
                    if solid is not None:
                        fill_hx = _resolve_xml_fill_color(solid, scheme_colors, clr_map)
                if not fill_hx and sh.fill.type is not None and sh.fill.fore_color and sh.fill.fore_color.rgb:
                    fill_hx = f"#{sh.fill.fore_color.rgb}".upper()
            except Exception:
                pass

            if fill_hx:
                # Hình phủ gần toàn bộ slide là nền
                if sh_w >= slide_w_emu * 0.88 and sh_h >= slide_h_emu * 0.88:
                    bg_counter[fill_hx] += 1
                else:
                    # Thanh nhấn đầu/lề slide lặp lại là tín hiệu accent thương hiệu mạnh
                    is_accent_strip = (
                        (sh_w >= slide_w_emu * 0.80 and sh_h <= slide_h_emu * 0.04)
                        or (sh_h >= slide_h_emu * 0.80 and sh_w <= slide_w_emu * 0.04)
                    )
                    fill_counter[fill_hx] += 5 if is_accent_strip else 1
                    fill_slide_spread.setdefault(fill_hx, set()).add(slide_i)
                    if area_ratio >= 0.045:
                        card_fill_counter[fill_hx] += 1

            # Biểu đồ native -> trích palette chuỗi thực tế
            if getattr(sh, "has_chart", False):
                try:
                    chart_el = sh.chart._element
                    for ser_fill in chart_el.findall(".//c:ser/c:spPr/a:solidFill", _NS):
                        ch_hx = _resolve_xml_fill_color(ser_fill, scheme_colors, clr_map)
                        if ch_hx and ch_hx not in chart_colors:
                            chart_colors.append(ch_hx)
                    for ser_ln in chart_el.findall(".//c:ser/c:spPr/a:ln/a:solidFill", _NS):
                        ch_hx = _resolve_xml_fill_color(ser_ln, scheme_colors, clr_map)
                        if ch_hx and ch_hx not in chart_colors:
                            chart_colors.append(ch_hx)
                    for dpt_fill in chart_el.findall(".//c:dPt/c:spPr/a:solidFill", _NS):
                        ch_hx = _resolve_xml_fill_color(dpt_fill, scheme_colors, clr_map)
                        if ch_hx and ch_hx not in chart_colors:
                            chart_colors.append(ch_hx)
                except Exception:
                    pass

            # Text runs -> màu chữ, font, cỡ chữ tiêu đề/nội dung, nhận diện footer
            if getattr(sh, "has_text_frame", False):
                is_title_shape = False
                is_footer_shape = False
                try:
                    if getattr(sh, "is_placeholder", False):
                        pht = sh.placeholder_format.type
                        if pht in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                            is_title_shape = True
                        elif pht in (PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.DATE):
                            is_footer_shape = True
                except Exception:
                    pass

                if not is_footer_shape and sh_top >= slide_h_emu * 0.86 and sh_h <= slide_h_emu * 0.12:
                    is_footer_shape = True
                if is_footer_shape and (sh.text_frame.text or "").strip():
                    cx = (sh_left + sh_w / 2.0) / max(1, slide_w_emu)
                    fpos = "bottom-left" if cx < 0.38 else ("bottom-right" if cx > 0.62 else "bottom-center")
                    footer_pos_counter[fpos] += 1

                if not is_title_shape and sh_top <= slide_h_emu * 0.22 and sh_h <= slide_h_emu * 0.20:
                    is_title_shape = True

                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        txt = (r.text or "").strip()
                        if not txt:
                            continue
                        weight = max(1, min(6, len(txt) // 8 + 1))

                        # Cỡ chữ
                        pt_val: Optional[float] = None
                        if r.font.size is not None:
                            pt_val = round(r.font.size.pt, 1)
                        else:
                            sz_attr = r._r.find("a:rPr", _NS)
                            if sz_attr is not None and sz_attr.attrib.get("sz", "").isdigit():
                                pt_val = round(int(sz_attr.attrib["sz"]) / 100.0, 1)

                        run_is_title = is_title_shape or (pt_val is not None and pt_val >= 17.5)
                        if pt_val is not None and not is_footer_shape:
                            if run_is_title and 15.0 <= pt_val <= 44.0:
                                title_sizes.append(pt_val)
                            elif 8.5 <= pt_val <= 16.5:
                                body_sizes.append(pt_val)

                        # Font name
                        raw_fname = r.font.name
                        if not raw_fname:
                            rpr = r._r.find("a:rPr", _NS)
                            if rpr is not None:
                                latin = rpr.find("a:latin", _NS)
                                if latin is not None:
                                    raw_fname = latin.attrib.get("typeface")
                        resolved_fname = _resolve_font_name(raw_fname, major_font, minor_font)
                        if resolved_fname:
                            if _is_mono_font(resolved_fname):
                                mono_font_counter[resolved_fname] += weight
                            elif run_is_title:
                                title_font_counter[resolved_fname] += weight
                            else:
                                body_font_counter[resolved_fname] += weight

                        # Màu chữ (srgb hoặc schemeClr)
                        r_col: Optional[str] = None
                        try:
                            rpr = r._r.find("a:rPr", _NS)
                            if rpr is not None:
                                r_col = _resolve_xml_fill_color(rpr.find("a:solidFill", _NS), scheme_colors, clr_map)
                            if not r_col and r.font.color and r.font.color.rgb:
                                r_col = f"#{r.font.color.rgb}".upper()
                        except Exception:
                            pass
                        if r_col and not is_footer_shape:
                            text_color_counter[r_col] += weight

    # Gom logo trên slides nếu xuất hiện ở cùng góc từ >= 2 slide (hoặc duy nhất 1 slide có logo nhỏ rõ)
    for corner, cnt in slide_logo_hits.items():
        if cnt >= 2 or (len(slides_sample) <= 2 and cnt >= 1):
            logo_pos_counter[corner] += cnt

    # 5. Tổng hợp các token màu cốt lõi
    # 5a. Màu nền
    if bg_counter:
        bg_hex = bg_counter.most_common(1)[0][0]
        extracted_items.append(f"Nền slide thực tế: {bg_hex}")
    elif clr_map.get("bg1") in scheme_colors:
        bg_hex = scheme_colors[clr_map["bg1"]]
        extracted_items.append(f"Nền slide từ Theme XML (bg1): {bg_hex}")
    else:
        bg_hex = "#11151B"
        missing_items.append("Không tìm thấy nền slide tường minh — dùng nền mặc định #11151B")

    is_light = relative_luminance(bg_hex) > 0.42

    # 5b. Màu bề mặt (surface) từ card fill thực tế hoặc Theme XML bg2/lt2/dk2
    surface_hex: Optional[str] = None
    for cand_hx, _cnt in card_fill_counter.most_common(10):
        if cand_hx == bg_hex:
            continue
        dist = _color_distance(cand_hx, bg_hex)
        r_c, g_c, b_c = _hex_to_rgb(cand_hx)
        max_ch = max(r_c, g_c, b_c, 1)
        min_ch = min(r_c, g_c, b_c)
        hsv_sat = (max_ch - min_ch) / float(max_ch)
        cand_light = relative_luminance(cand_hx) > 0.42
        if dist >= 12 and dist <= 220 and hsv_sat <= 0.68 and cand_light == is_light:
            surface_hex = cand_hx
            break
    if not surface_hex:
        bg2_key = clr_map.get("bg2", "lt2" if is_light else "dk2")
        bg2_cand = scheme_colors.get(bg2_key)
        if bg2_cand and bg2_cand != bg_hex and (relative_luminance(bg2_cand) > 0.42) == is_light:
            surface_hex = bg2_cand
    if not surface_hex:
        surface_hex = "#FFFFFF" if is_light else _adjust_brightness(bg_hex, 12)
        if surface_hex == bg_hex:
            surface_hex = "#F8FAFC" if is_light else _adjust_brightness(bg_hex, 16)
    else:
        extracted_items.append(f"Màu bề mặt thẻ: {surface_hex}")

    surface_alt_hex = _adjust_brightness(surface_hex, -10) if is_light else _adjust_brightness(surface_hex, 14)
    border_hex = _adjust_brightness(bg_hex, -34) if is_light else _adjust_brightness(bg_hex, 36)

    # 5c. Màu nhấn (accent): ưu tiên shape fill bão hòa lặp lại trên slide, rồi Theme XML accent1
    accent_hex = scheme_colors.get("accent1", "#B54708" if is_light else "#F07822")
    best_accent_score = -1.0
    found_fill_accent = False
    for hx, cnt in fill_counter.most_common(16):
        if hx in (bg_hex, surface_hex):
            continue
        if _color_distance(hx, bg_hex) < 45:
            continue
        sat = _saturation(_hex_to_rgb(hx))
        if sat >= 0.32:
            spread = len(fill_slide_spread.get(hx) or set())
            score = sat * (1.0 + math.log1p(cnt)) * (1.0 + 0.75 * spread)
            if score > best_accent_score:
                best_accent_score = score
                accent_hex = hx
                found_fill_accent = True
    if found_fill_accent:
        extracted_items.append(f"Màu nhấn chủ đạo từ fill thực tế: {accent_hex}")
    elif "accent1" in scheme_colors:
        extracted_items.append(f"Màu nhấn từ Theme XML accent1: {accent_hex}")
    else:
        missing_items.append("Không có màu nhấn bão hòa rõ — dùng màu nhấn dự phòng")

    # 5d. Màu chữ chính & phụ từ text_color thực tế -> master txStyles -> Theme XML tx1/dk1/lt1
    text_hex: Optional[str] = None
    for cand_hx, _cnt in text_color_counter.most_common(10):
        if cand_hx in (bg_hex, surface_hex):
            continue
        if _saturation(_hex_to_rgb(cand_hx)) <= 0.45 and _color_distance(cand_hx, bg_hex) >= 90:
            text_hex = cand_hx
            break
    if not text_hex and text_color_counter:
        # Nếu text duy nhất có độ tương phản kém, vẫn lấy để WCAG auto-fix phát hiện & ghi báo cáo sửa!
        first_txt = text_color_counter.most_common(1)[0][0]
        if first_txt != accent_hex:
            text_hex = first_txt
    if not text_hex and master_text_colors:
        text_hex = master_text_colors.most_common(1)[0][0]
    if not text_hex:
        tx1_key = clr_map.get("tx1", "dk1" if is_light else "lt1")
        text_hex = scheme_colors.get(tx1_key) or ("#0F172A" if is_light else "#F1F5F9")
    else:
        extracted_items.append(f"Màu chữ thực tế: {text_hex}")

    # Màu chữ phụ: tìm màu chữ phổ biến thứ 2 ít bão hòa hơn, hoặc suy từ nền
    muted_hex: Optional[str] = None
    for cand_hx, _cnt in text_color_counter.most_common(8):
        if cand_hx in (text_hex, bg_hex, surface_hex, accent_hex):
            continue
        if _saturation(_hex_to_rgb(cand_hx)) <= 0.35 and _color_distance(cand_hx, bg_hex) >= 60:
            muted_hex = cand_hx
            break
    if not muted_hex:
        muted_hex = "#475569" if is_light else "#94A3B8"

    # 5e. Palette biểu đồ (ưu tiên biểu đồ native -> Theme XML accent1..6 -> fill bão hòa -> fallback)
    chart_palette: list[str] = []
    if chart_colors:
        for c in chart_colors:
            if c not in chart_palette:
                chart_palette.append(c)
        extracted_items.append(f"Palette biểu đồ native ({len(chart_colors)} màu)")
    else:
        missing_items.append("Không có biểu đồ native — xây palette biểu đồ từ accent Theme XML & màu nhấn")

    if accent_hex not in chart_palette:
        chart_palette.insert(0, accent_hex)

    for tag in ("accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink"):
        c = scheme_colors.get(tag)
        if c and c not in chart_palette and _color_distance(c, bg_hex) >= 40:
            chart_palette.append(c)
        if len(chart_palette) >= 5:
            break

    if len(chart_palette) < 5:
        for hx, _cnt in fill_counter.most_common(12):
            if hx not in chart_palette and hx not in (bg_hex, surface_hex) and _saturation(_hex_to_rgb(hx)) >= 0.28:
                chart_palette.append(hx)
            if len(chart_palette) >= 5:
                break

    fallback_pal = (
        ["#B54708", "#2563EB", "#147236", "#8C5200", "#475569"]
        if is_light
        else ["#F07822", "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"]
    )
    for c in fallback_pal:
        if len(chart_palette) >= 5:
            break
        if c not in chart_palette:
            chart_palette.append(c)
    chart_palette = chart_palette[:6]

    # 5f. Font & cỡ chữ
    body_font = (
        body_font_counter.most_common(1)[0][0]
        if body_font_counter
        else (minor_font or (title_font_counter.most_common(1)[0][0] if title_font_counter else "") or major_font or "Calibri")
    )
    title_font = (
        title_font_counter.most_common(1)[0][0]
        if title_font_counter
        else (major_font or body_font)
    )
    if mono_font_counter:
        mono_font = mono_font_counter.most_common(1)[0][0]
        extracted_items.append(f"Font monospace: {mono_font}")
    else:
        mono_font = "Consolas"
        missing_items.append("Không có font monospace trong PPTX — dùng Consolas (Windows có sẵn)")

    if body_font_counter or title_font_counter:
        extracted_items.append(
            f"Font thực dùng: tiêu đề '{title_font}', nội dung '{body_font}'"
        )
    # Chỉ font Windows an toàn, không nhúng font: font mẫu lạ ánh xạ gần nhất.
    _mapped = (safe_font_name(body_font), safe_font_name(title_font),
               safe_font_name(mono_font, "mono"))
    if _mapped != (body_font, title_font, mono_font):
        extracted_items.append(
            f"Font ánh xạ về Windows an toàn: tiêu đề '{_mapped[1]}', "
            f"nội dung '{_mapped[0]}', mono '{_mapped[2]}'")
    body_font, title_font, mono_font = _mapped

    all_body_sz = body_sizes or master_body_sizes
    if all_body_sz:
        base_pt = int(round(sum(all_body_sz) / len(all_body_sz)))
        base_pt = max(10, min(18, base_pt))
    else:
        base_pt = 13

    all_title_sz = title_sizes or master_title_sizes
    if all_title_sz:
        title_pt = int(round(sum(all_title_sz) / len(all_title_sz)))
        title_pt = max(16, min(30, title_pt))
    else:
        title_pt = 21

    if all_body_sz or all_title_sz:
        extracted_items.append(f"Cỡ chữ: tiêu đề {title_pt}pt, nội dung {base_pt}pt")
    else:
        missing_items.append("Không đo được cỡ chữ rõ ràng — dùng chuẩn 21pt / 13pt")

    # 5g. Bo góc (corner_radius)
    if rounded_rect_count > 0 and rounded_rect_count >= sharp_rect_count:
        if rounded_adj_vals:
            avg_adj = sum(rounded_adj_vals) / len(rounded_adj_vals)
            corner_radius = max(4, min(14, int(round(avg_adj / 2000.0))))
        else:
            corner_radius = 8
        extracted_items.append(f"Bo góc thẻ nhận diện từ hình khối: {corner_radius}px")
    elif sharp_rect_count > 0:
        corner_radius = 4
        extracted_items.append("Hình khối góc vuông/gọn: bo góc 4px")
    else:
        corner_radius = 6

    # 5h. Footer & Logo vị trí
    footer_pos = footer_pos_counter.most_common(1)[0][0] if footer_pos_counter else ""
    logo_pos = logo_pos_counter.most_common(1)[0][0] if logo_pos_counter else ""
    if footer_pos:
        extracted_items.append(f"Vị trí footer: {footer_pos}")
    else:
        missing_items.append("Không nhận diện được vị trí footer cố định")
    if logo_pos:
        extracted_items.append(f"Vị trí logo lặp lại: {logo_pos}")
    else:
        missing_items.append("Không nhận diện được logo lặp lại ở góc slide")

    stem = Path(filename).stem[:32] or "pptx_ref"
    safe_stem = "".join(c if (c.isalnum() or c in "-_") else "_" for c in stem.lower()).strip("_-") or "pptx_ref"

    raw_theme: dict[str, Any] = {
        "id": f"pptx_{safe_stem}",
        "name": f"Theme từ {stem}",
        "tagline": f"Trích xuất tất định từ {filename} ({slide_size_preset})",
        "is_light": is_light,
        "bg_color": bg_hex.upper(),
        "surface_color": surface_hex.upper(),
        "surface_alt_color": surface_alt_hex.upper(),
        "border_color": border_hex.upper(),
        "text_color": text_hex.upper(),
        "muted_color": muted_hex.upper(),
        "accent_color": accent_hex.upper(),
        "chart_palette": chart_palette,
        "font_family": body_font,
        "title_font_family": title_font,
        "mono_font": mono_font,
        "base_font_size": base_pt,
        "title_font_size": title_pt,
        "corner_radius": corner_radius,
        "slide_size": slide_size_preset,
        "slide_width_inches": slide_w_in,
        "slide_height_inches": slide_h_in,
        "footer_position": footer_pos,
        "logo_position": logo_pos,
        "source_kind": "pptx_reference",
        "source_filename": filename,
        "vision_used": False,
        "note": "Trích xuất tất định từ Theme XML, Master, Layout & Shape PPTX (0 token AI).",
    }

    # 6. Kiểm tra & tự sửa tương phản WCAG AA (>= 4.5:1)
    repaired_theme, contrast_fixes = ensure_theme_wcag_contrast(raw_theme)
    if contrast_fixes:
        extracted_items.append(f"WCAG AA tự sửa {len(contrast_fixes)} cặp màu chưa đủ tương phản")
    else:
        extracted_items.append("WCAG AA: tất cả cặp chữ/nền & accent đạt chuẩn >= 4.5:1")

    raw_signals = {
        "filename": filename,
        "slides_scanned": len(slides_sample),
        "slide_size": slide_size_preset,
        "slide_width_inches": slide_w_in,
        "slide_height_inches": slide_h_in,
        "theme_xml_name": theme_xml_name,
        "scheme_colors": scheme_colors,
        "major_font": major_font,
        "minor_font": minor_font,
        "top_backgrounds": [c for c, _ in bg_counter.most_common(3)],
        "top_fills": [c for c, _ in fill_counter.most_common(6)],
        "top_text_colors": [c for c, _ in text_color_counter.most_common(4)],
        "chart_colors": chart_colors[:6],
        "footer_position": footer_pos,
        "logo_position": logo_pos,
        "corner_radius": corner_radius,
    }

    extraction_report = {
        "extracted": extracted_items,
        "missing": missing_items,
        "contrast_fixes": contrast_fixes,
    }

    repaired_theme["extraction_report"] = extraction_report
    repaired_theme["raw_signals"] = raw_signals

    return {
        "theme": repaired_theme,
        "extraction_report": extraction_report,
        "raw_signals": raw_signals,
    }


def extract_theme_from_pptx_bytes(pptx_bytes: bytes, filename: str = "reference.pptx") -> dict[str, Any]:
    """Đọc theme XML / slide master / layout / shape / font / chart / footer-logo từ PPTX mẫu (0 token AI)."""
    details = extract_pptx_theme_details(pptx_bytes, filename=filename)
    return details["theme"]


def compute_theme_token_diff(before_theme: dict[str, Any], after_theme: dict[str, Any]) -> list[dict[str, Any]]:
    """Tạo danh sách diff rõ ràng giữa theme trước và sau khi AI/user chỉnh sửa."""
    diffs: list[dict[str, Any]] = []
    for key, label in _TOKEN_FIELD_LABELS.items():
        b_val = before_theme.get(key)
        a_val = after_theme.get(key)
        if b_val != a_val:
            diffs.append(
                {
                    "field": key,
                    "label": label,
                    "before": b_val,
                    "after": a_val,
                }
            )
    return diffs


def _validate_and_apply_theme_patch(
    base_theme: dict[str, Any],
    patch: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Kiểm định schema JSON patch từ AI, áp lên base_theme và tự sửa WCAG nếu cần."""
    out = copy.deepcopy(base_theme)
    applied: dict[str, Any] = {}

    if not isinstance(patch, dict):
        return out, applied, []

    old_bg = str(out.get("bg_color") or "#11151B").upper()
    old_is_light = bool(out.get("is_light", False))

    # 1. is_light / bg_color trước để đồng bộ polarity nếu AI đổi sáng <-> tối
    if isinstance(patch.get("is_light"), bool):
        out["is_light"] = patch["is_light"]
        applied["is_light"] = patch["is_light"]

    for color_key in (
        "bg_color",
        "surface_color",
        "surface_alt_color",
        "border_color",
        "text_color",
        "muted_color",
        "accent_color",
    ):
        hx = _normalize_hex(patch.get(color_key))
        if hx:
            out[color_key] = hx
            applied[color_key] = hx

    if "bg_color" in applied and "is_light" not in applied:
        out["is_light"] = relative_luminance(out["bg_color"]) > 0.42

    # Nếu AI đổi nền sáng <-> tối mà quên gửi màu surface/text/border, tự đồng bộ thông minh
    polarity_flipped = bool(out.get("is_light")) != old_is_light
    bg_changed = out.get("bg_color", "").upper() != old_bg
    if polarity_flipped or (bg_changed and _color_distance(out["bg_color"], old_bg) > 120):
        is_l = bool(out["is_light"])
        if "bg_color" not in applied:
            out["bg_color"] = "#F4F6F9" if is_l else "#11151B"
        if "surface_color" not in applied:
            out["surface_color"] = "#FFFFFF" if is_l else _adjust_brightness(out["bg_color"], 12)
        if "surface_alt_color" not in applied:
            out["surface_alt_color"] = _adjust_brightness(out["surface_color"], -10) if is_l else _adjust_brightness(out["surface_color"], 14)
        if "border_color" not in applied:
            out["border_color"] = _adjust_brightness(out["bg_color"], -34) if is_l else _adjust_brightness(out["bg_color"], 36)
        if "text_color" not in applied:
            out["text_color"] = "#0F172A" if is_l else "#F1F5F9"
        if "muted_color" not in applied:
            out["muted_color"] = "#475569" if is_l else "#94A3B8"

    # 2. Palette biểu đồ
    raw_pal = patch.get("chart_palette")
    if isinstance(raw_pal, list):
        clean_pal = [c for c in (_normalize_hex(x) for x in raw_pal) if c]
        if len(clean_pal) >= 3:
            out["chart_palette"] = list(dict.fromkeys(clean_pal))[:6]
            applied["chart_palette"] = out["chart_palette"]

    # 3. Chuỗi văn bản an toàn
    for str_key, max_len in (
        ("name", 64),
        ("tagline", 140),
        ("font_family", 48),
        ("title_font_family", 48),
        ("mono_font", 48),
    ):
        val = patch.get(str_key)
        if isinstance(val, str) and val.strip():
            out[str_key] = val.strip()[:max_len]
            applied[str_key] = out[str_key]

    if "font_family" in applied and "title_font_family" not in applied:
        out["title_font_family"] = out["font_family"]

    # 4. Thông số số học có giới hạn an toàn
    for int_key, lo, hi in (
        ("base_font_size", 10, 18),
        ("title_font_size", 14, 32),
        ("corner_radius", 0, 16),
    ):
        if int_key in patch and patch[int_key] is not None:
            try:
                clamped = max(lo, min(hi, int(round(float(patch[int_key])))))
                out[int_key] = clamped
                applied[int_key] = clamped
            except (TypeError, ValueError):
                pass

    # 5. Vị trí footer / logo
    fpos = patch.get("footer_position")
    if isinstance(fpos, str) and fpos.strip().lower() in VALID_FOOTER_POSITIONS:
        out["footer_position"] = fpos.strip().lower()
        applied["footer_position"] = out["footer_position"]
    lpos = patch.get("logo_position")
    if isinstance(lpos, str) and lpos.strip().lower() in VALID_LOGO_POSITIONS:
        out["logo_position"] = lpos.strip().lower()
        applied["logo_position"] = out["logo_position"]

    if isinstance(patch.get("notes"), str) and patch["notes"].strip():
        out["style_notes"] = patch["notes"].strip()[:240]

    # Luôn kiểm tra & sửa WCAG AA sau khi áp patch AI
    repaired, contrast_fixes = ensure_theme_wcag_contrast(out)
    return repaired, applied, contrast_fixes


async def refine_theme_with_prompt(
    base_theme: dict[str, Any],
    *,
    user_prompt: str = "",
    raw_signals: Optional[dict[str, Any]] = None,
    client: Optional[OpenAICompatibleClient] = None,
    model: str = "",
) -> dict[str, Any]:
    """
    Tinh chỉnh token theme đã trích xuất theo prompt người dùng.
    - Prompt trống -> 0 token, không gọi API.
    - Có prompt + API -> chỉ gửi tóm tắt token JSON (KHÔNG gửi file PPTX), nhận patch JSON có schema,
      validate, sửa WCAG, trả diff trước/sau & usage token.
    - Không có API hoặc lỗi API -> fallback offline nguyên bản kèm thông báo rõ ràng.
    """
    before_theme = copy.deepcopy(base_theme)
    zero_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "is_estimated": False}
    clean_prompt = (user_prompt or "").strip()

    if not clean_prompt:
        return {
            "theme": copy.deepcopy(before_theme),
            "before_theme": before_theme,
            "after_theme": copy.deepcopy(before_theme),
            "token_diff": [],
            "patch_applied": {},
            "contrast_fixes": [],
            "ai_refined": False,
            "notice": "Trích xuất nguyên bản từ PPTX bằng code (0 token AI).",
            "usage": zero_usage,
        }

    if client is None or not model or not client.api_key:
        return {
            "theme": copy.deepcopy(before_theme),
            "before_theme": before_theme,
            "after_theme": copy.deepcopy(before_theme),
            "token_diff": [],
            "patch_applied": {},
            "contrast_fixes": [],
            "ai_refined": False,
            "notice": (
                "Chưa cấu hình API Key/Model — đã dùng bản trích xuất offline 0 token. "
                "Bạn vẫn có thể chỉnh tay toàn bộ màu, font và bo góc ngay bên dưới."
            ),
            "usage": zero_usage,
        }

    compact_tokens = {
        "name": before_theme.get("name"),
        "is_light": before_theme.get("is_light"),
        "bg_color": before_theme.get("bg_color"),
        "surface_color": before_theme.get("surface_color"),
        "surface_alt_color": before_theme.get("surface_alt_color"),
        "border_color": before_theme.get("border_color"),
        "text_color": before_theme.get("text_color"),
        "muted_color": before_theme.get("muted_color"),
        "accent_color": before_theme.get("accent_color"),
        "chart_palette": before_theme.get("chart_palette"),
        "font_family": before_theme.get("font_family"),
        "title_font_family": before_theme.get("title_font_family"),
        "mono_font": before_theme.get("mono_font"),
        "base_font_size": before_theme.get("base_font_size"),
        "title_font_size": before_theme.get("title_font_size"),
        "corner_radius": before_theme.get("corner_radius"),
        "slide_size": before_theme.get("slide_size"),
        "footer_position": before_theme.get("footer_position"),
        "logo_position": before_theme.get("logo_position"),
    }
    signals_summary = {}
    if isinstance(raw_signals, dict):
        signals_summary = {
            "theme_xml_name": raw_signals.get("theme_xml_name", ""),
            "scheme_colors": raw_signals.get("scheme_colors", {}),
            "top_fills": raw_signals.get("top_fills", []),
            "major_font": raw_signals.get("major_font", ""),
            "minor_font": raw_signals.get("minor_font", ""),
        }

    system_msg = (
        "Bạn là chuyên gia thiết kế hệ thống theme trình chiếu công nghiệp chuẩn WCAG AA. "
        "Chỉ trả về DUY NHẤT một đối tượng JSON chứa các trường token CẦN THAY ĐỔI (patch) "
        "theo đúng schema sau (chỉ gồm các khóa muốn sửa): "
        '{"name": str, "is_light": bool, "bg_color": "#RRGGBB", "surface_color": "#RRGGBB", '
        '"surface_alt_color": "#RRGGBB", "border_color": "#RRGGBB", "text_color": "#RRGGBB", '
        '"muted_color": "#RRGGBB", "accent_color": "#RRGGBB", "chart_palette": ["#RRGGBB", ...], '
        '"font_family": str, "title_font_family": str, "mono_font": str, '
        '"base_font_size": int(10-18), "title_font_size": int(14-32), "corner_radius": int(0-16), '
        '"footer_position": "bottom-left|bottom-center|bottom-right|", '
        '"logo_position": "top-left|top-right|bottom-left|bottom-right|", "notes": str}. '
        "Đảm bảo mọi cặp text/bg, muted/bg và accent/bg có tương phản >= 4.5:1."
    )
    user_msg = (
        "Token hiện tại trích từ PPTX:\n"
        + json.dumps(compact_tokens, ensure_ascii=False)
        + ("\nTín hiệu gốc Theme XML: " + json.dumps(signals_summary, ensure_ascii=False) if signals_summary else "")
        + f"\n\nYêu cầu tinh chỉnh của người dùng: {clean_prompt}\n"
        "Trả về JSON patch gọn nhất."
    )

    try:
        theme_max_tok = compute_artifact_max_tokens(
            "theme",
            count=1,
            user_cap=8192,
            reasoning_effort=client.reasoning_effort,
        )
        res = await client.chat_completion(
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
            model=model,
            temperature=0.2,
            max_tokens=theme_max_tok,
            response_format={"type": "json_object"},
            log_feature="custom_theme",
            log_step="theme_refine",
        )
        log_ai_event(
            feature="custom_theme",
            step="theme_refine",
            model=res.model,
            status="ok",
            prompt_tokens=int(res.usage.get("prompt_tokens") or 0),
            completion_tokens=int(res.usage.get("completion_tokens") or 0),
            reasoning_tokens=int(res.usage.get("reasoning_tokens") or 0),
            total_tokens=int(res.usage.get("total_tokens") or 0),
            duration_ms=res.latency_ms,
            finish_reason=res.finish_reason,
            attempt=res.retry_count + 1,
            summary="Tinh chỉnh token theme từ PPTX bằng prompt thành công.",
            api_key=client.api_key,
            proxy_url=client.proxy_url,
            extra_headers=client.extra_headers,
        )
        raw = (res.content or "").strip()
        fb, lb = raw.find("{"), raw.rfind("}")
        parsed = json.loads(raw[fb : lb + 1]) if fb != -1 and lb > fb else {}
        if not isinstance(parsed, dict):
            raise ValueError("Phản hồi AI không phải đối tượng JSON hợp lệ.")

        after_theme, applied, contrast_fixes = _validate_and_apply_theme_patch(before_theme, parsed)
        if applied.get("name") and after_theme.get("id") == before_theme.get("id"):
            base_id = str(before_theme.get("id") or "pptx_theme")[:38]
            after_theme["id"] = f"{base_id}_ai"
        token_diff = compute_theme_token_diff(before_theme, after_theme)
        usage = dict(res.usage or zero_usage)
        tot_tok = int(usage.get("total_tokens") or 0)
        note = str(parsed.get("notes") or "").strip()
        notice = (
            f"Đã tinh chỉnh {len(token_diff)} token theo yêu cầu ({tot_tok:,} token)"
            + (f" — {note}" if note else ".")
        )
        return {
            "theme": after_theme,
            "before_theme": before_theme,
            "after_theme": after_theme,
            "token_diff": token_diff,
            "patch_applied": applied,
            "contrast_fixes": contrast_fixes,
            "ai_refined": True,
            "notice": notice,
            "usage": usage,
        }
    except (AIClientError, json.JSONDecodeError, ValueError) as exc:
        log_ai_event(
            feature="custom_theme",
            step="theme_refine",
            model=model,
            status="error",
            error_code=getattr(exc, "code", "THEME_REFINE_ERROR"),
            summary=str(exc),
            api_key=client.api_key if client else "",
            proxy_url=client.proxy_url if client else "",
            extra_headers=client.extra_headers if client else None,
        )
        return {
            "theme": copy.deepcopy(before_theme),
            "before_theme": before_theme,
            "after_theme": copy.deepcopy(before_theme),
            "token_diff": [],
            "patch_applied": {},
            "contrast_fixes": [],
            "ai_refined": False,
            "notice": f"Không thể tinh chỉnh bằng AI ({exc}) — giữ bản trích xuất offline từ PPTX.",
            "usage": zero_usage,
        }


def _apply_similarity_level(
    extracted: dict[str, Any],
    similarity: str,
    base_theme: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    sim = (similarity or "inspired").strip().lower()
    if sim not in VALID_SIMILARITY_LEVELS:
        sim = "inspired"
    base = resolve_theme(base_theme or DEFAULT_THEME_ID)
    out = copy.deepcopy(extracted)
    out["similarity"] = sim

    if sim == "colors_only":
        out["font_family"] = base["font_family"]
        out["title_font_family"] = base.get("title_font_family", base["font_family"])
        out["mono_font"] = base["mono_font"]
        out["base_font_size"] = base["base_font_size"]
        out["title_font_size"] = base.get("title_font_size", 21)
    elif sim == "inspired":
        out, _ = ensure_theme_wcag_contrast(out)
    return out


async def analyze_style_reference(
    *,
    files: list[tuple[str, bytes]],
    similarity: str = "inspired",
    user_prompt: str = "",
    client: Optional[OpenAICompatibleClient] = None,
    model: str = "",
    use_vision: bool = True,
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """
    Phân tích 1 hoặc nhiều ảnh mẫu / PPTX mẫu -> trả `theme` + `theme_json` + báo cáo trích xuất + diff trước/sau.
    - PPTX + prompt trống: 100% tất định, 0 token, không gọi API.
    - PPTX + có prompt + API: trích tất định trước rồi chỉ gửi tóm tắt token + prompt cho model -> patch JSON.
    - Ảnh mẫu: Pillow (0 token) + Vision tùy chọn gửi tối đa 1 lần rồi cache theo SHA-256.
    """
    if not files:
        raise ValueError("Chưa cung cấp ảnh, file PPTX hoặc gói ZIP mẫu phong cách.")

    from app.ingest import extract_style_files_from_inputs

    expanded_files, zip_notes = extract_style_files_from_inputs(files)
    if not expanded_files:
        raise ValueError("Không tìm thấy ảnh (.png/.jpg/.webp) hoặc PowerPoint (.pptx) hợp lệ để phân tích.")

    sim = similarity if similarity in VALID_SIMILARITY_LEVELS else "inspired"
    clean_prompt = (user_prompt or "").strip()

    pptx_files = [(n, b) for n, b in expanded_files if Path(n).suffix.lower() == ".pptx"]
    image_files = [(n, b) for n, b in expanded_files if Path(n).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]

    hasher = hashlib.sha256()
    hasher.update(sim.encode("utf-8"))
    if pptx_files and clean_prompt:
        hasher.update(f"|prompt:{clean_prompt}|model:{model}".encode("utf-8"))
    for fname, blob in sorted(expanded_files, key=lambda x: x[0]):
        hasher.update(fname.encode("utf-8"))
        hasher.update(hashlib.sha256(blob).digest())
    ref_hash = hasher.hexdigest()

    if use_cache:
        cached = get_cached_analysis(ref_hash, namespace="style_reference", cache_dir=cache_dir)
        if isinstance(cached, dict) and isinstance(cached.get("theme"), dict):
            res = copy.deepcopy(cached)
            res["cache_hit"] = True
            return res

    vision_used = False
    ai_refined = False
    vision_notice = ""
    extraction_report: dict[str, Any] = {"extracted": [], "missing": [], "contrast_fixes": []}
    before_theme: Optional[dict[str, Any]] = None
    token_diff: list[dict[str, Any]] = []
    usage: dict[str, Any] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "is_estimated": False}

    if pptx_files:
        fname, blob = pptx_files[0]
        details = extract_pptx_theme_details(blob, filename=fname)
        extracted_theme = _apply_similarity_level(details["theme"], sim)
        extraction_report = details["extraction_report"]
        before_theme = copy.deepcopy(extracted_theme)

        refined = await refine_theme_with_prompt(
            extracted_theme,
            user_prompt=clean_prompt,
            raw_signals=details["raw_signals"],
            client=client,
            model=model,
        )
        theme = refined["theme"]
        ai_refined = bool(refined["ai_refined"])
        token_diff = list(refined["token_diff"])
        usage = dict(refined["usage"])
        vision_notice = str(refined["notice"])
        if refined.get("contrast_fixes"):
            extraction_report = copy.deepcopy(extraction_report)
            extraction_report["contrast_fixes"] = list(extraction_report.get("contrast_fixes") or []) + list(
                refined["contrast_fixes"]
            )
    elif image_files:
        palette = extract_palette_from_images([b for _, b in image_files])
        stem = Path(image_files[0][0]).stem[:32] or "image_style"
        theme = {
            "id": f"style_{ref_hash[:8]}",
            "name": f"Style mẫu: {stem}",
            "tagline": f"Trích bảng màu từ {len(image_files)} ảnh mẫu",
            "is_light": palette["is_light"],
            "bg_color": palette["bg_color"],
            "surface_color": palette["surface_color"],
            "surface_alt_color": palette["surface_alt_color"],
            "border_color": palette["border_color"],
            "text_color": palette["text_color"],
            "muted_color": palette["muted_color"],
            "accent_color": palette["accent_color"],
            "chart_palette": [palette["accent_color"], "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"],
            "font_family": "Calibri",
            "title_font_family": "Calibri",
            "mono_font": "Consolas",
            "base_font_size": 13,
            "title_font_size": 21,
            "corner_radius": 6,
            "palette_swatches": palette["palette_swatches"],
            "source_kind": "image_reference",
            "source_filename": image_files[0][0],
        }
        before_theme = copy.deepcopy(theme)
        extraction_report = {
            "extracted": [f"Trích bảng màu chủ đạo bằng Pillow từ {len(image_files)} ảnh mẫu"],
            "missing": ["Ảnh tĩnh không chứa Theme XML / metadata font chính xác"],
            "contrast_fixes": [],
        }

        if use_vision and client is not None and model and client.api_key:
            content_parts: list[dict[str, Any]] = [
                {
                    "type": "text",
                    "text": (
                        "Phân tích phong cách thiết kế của ảnh slide mẫu dưới đây (KHÔNG sao chép nội dung chữ hay logo). "
                        f"Bảng màu sơ bộ đo bằng Pillow: bg={theme['bg_color']}, accent={theme['accent_color']}. "
                        + (f"Yêu cầu người dùng: {clean_prompt}\n" if clean_prompt else "")
                        + 'Trả về DUY NHẤT JSON: {"name": "...", "is_light": true/false, "bg_color": "#RRGGBB", '
                        '"surface_color": "#RRGGBB", "accent_color": "#RRGGBB", "text_color": "#RRGGBB", '
                        '"font_family": "...", "density": "compact|balanced|detailed", "notes": "..."}.'
                    ),
                }
            ]
            for fname, blob in image_files[:3]:
                ext = Path(fname).suffix.lower().lstrip(".")
                mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
                b64 = base64.b64encode(blob).decode("ascii")
                content_parts.append(
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                )

            try:
                style_max_tok = compute_artifact_max_tokens(
                    "style",
                    count=1,
                    user_cap=8192,
                    reasoning_effort=client.reasoning_effort,
                )
                res = await client.chat_completion(
                    messages=[
                        {"role": "system", "content": "Bạn là chuyên gia trích xuất hệ thiết kế trình chiếu. Chỉ trả JSON."},
                        {"role": "user", "content": content_parts},
                    ],
                    model=model,
                    temperature=0.15,
                    max_tokens=style_max_tok,
                    response_format={"type": "json_object"},
                    log_feature="style_reference",
                    log_step="style_vision",
                )
                log_ai_event(
                    feature="style_reference",
                    step="style_vision",
                    model=res.model,
                    status="ok",
                    prompt_tokens=int(res.usage.get("prompt_tokens") or 0),
                    completion_tokens=int(res.usage.get("completion_tokens") or 0),
                    reasoning_tokens=int(res.usage.get("reasoning_tokens") or 0),
                    total_tokens=int(res.usage.get("total_tokens") or 0),
                    duration_ms=res.latency_ms,
                    finish_reason=res.finish_reason,
                    attempt=res.retry_count + 1,
                    summary=f"Phân tích ảnh Style Reference ({len(image_files)} ảnh) bằng Vision API.",
                    api_key=client.api_key,
                    proxy_url=client.proxy_url,
                    extra_headers=client.extra_headers,
                )
                usage = res.usage
                raw = res.content.strip()
                fb, lb = raw.find("{"), raw.rfind("}")
                parsed = json.loads(raw[fb : lb + 1]) if fb != -1 and lb > fb else {}
                if isinstance(parsed, dict):
                    for k in ("name", "bg_color", "surface_color", "accent_color", "text_color", "font_family"):
                        val = parsed.get(k)
                        if isinstance(val, str) and val.strip():
                            theme[k] = val.strip()
                    if "is_light" in parsed:
                        theme["is_light"] = bool(parsed["is_light"])
                    if parsed.get("notes"):
                        theme["style_notes"] = str(parsed["notes"])[:240]
                    vision_used = True
                    ai_refined = True
                    vision_notice = "Đã phân tích ảnh mẫu bằng Vision API + bảng màu Pillow."
            except (AIClientError, json.JSONDecodeError, ValueError) as exc:
                log_ai_event(
                    feature="style_reference",
                    step="style_vision",
                    model=model,
                    status="error",
                    error_code=getattr(exc, "code", "STYLE_VISION_ERROR"),
                    summary=str(exc),
                    api_key=client.api_key if client else "",
                    proxy_url=client.proxy_url if client else "",
                    extra_headers=client.extra_headers if client else None,
                )
                vision_used = False
                vision_notice = (
                    f"API/model hiện tại không nhận ảnh Vision ({exc}); "
                    "đã trích bảng màu tự động bằng Pillow — bạn có thể kiểm tra và chỉnh tay trước khi tạo deck."
                )
        else:
            vision_notice = (
                "Trích bảng màu tự động bằng Pillow (chưa gọi Vision API). "
                "Bạn có thể xem trước và tinh chỉnh màu/font trước khi áp dụng."
            )
        theme = _apply_similarity_level(theme, sim)
        token_diff = compute_theme_token_diff(before_theme, theme)
    else:
        raise ValueError("Chỉ hỗ trợ ảnh (.png/.jpg/.jpeg/.webp), PowerPoint mẫu (.pptx) hoặc tệp .zip chứa ảnh/PPTX.")

    if zip_notes:
        vision_notice = f"[Đọc trực tiếp từ ZIP trong RAM: {', '.join(zip_notes[:3])}] {vision_notice}".strip()

    final_theme = copy.deepcopy(theme)
    final_theme["vision_used"] = vision_used
    final_theme["ai_refined"] = ai_refined
    final_theme["vision_notice"] = vision_notice
    final_theme["ref_hash"] = ref_hash
    final_theme["extraction_report"] = extraction_report

    result = {
        "ok": True,
        "ref_hash": ref_hash,
        "similarity": sim,
        "user_prompt": clean_prompt,
        "source_kind": final_theme.get("source_kind", "pptx_reference"),
        "source_filename": zip_notes[0] if zip_notes else final_theme.get("source_filename", expanded_files[0][0]),
        "vision_used": vision_used,
        "ai_refined": ai_refined,
        "vision_notice": vision_notice,
        "cache_hit": False,
        "theme": final_theme,
        "before_theme": before_theme or copy.deepcopy(final_theme),
        "token_diff": token_diff,
        "extraction_report": extraction_report,
        "theme_json": export_theme_json(final_theme),
        "usage": usage,
    }

    if use_cache:
        cacheable = copy.deepcopy(result)
        set_cached_analysis(ref_hash, cacheable, namespace="style_reference", cache_dir=cache_dir)

    return result


async def create_theme_from_pptx(
    *,
    pptx_bytes: bytes,
    filename: str = "reference.pptx",
    user_prompt: str = "",
    similarity: str = "strict",
    client: Optional[OpenAICompatibleClient] = None,
    model: str = "",
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """API gọn chuyên biệt cho luồng Tạo theme tùy chỉnh từ file PPTX + prompt tùy chọn."""
    return await analyze_style_reference(
        files=[(filename, pptx_bytes)],
        similarity=similarity,
        user_prompt=user_prompt,
        client=client,
        model=model,
        use_vision=False,
        use_cache=use_cache,
        cache_dir=cache_dir,
    )


__all__ = [
    "SIMILARITY_LABELS",
    "VALID_SIMILARITY_LEVELS",
    "analyze_style_reference",
    "compute_theme_token_diff",
    "create_theme_from_pptx",
    "export_theme_json",
    "extract_palette_from_images",
    "extract_pptx_theme_details",
    "extract_theme_from_pptx_bytes",
    "import_theme_json",
    "refine_theme_with_prompt",
]
