"""Style Reference (SPEC 16): trích hệ thiết kế từ ảnh mẫu (Pillow + vision image_url tùy chọn) hoặc PPTX mẫu, cache theo hash, theme.json."""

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

from app.ai_client import AIClientError, OpenAICompatibleClient
from app.cache import get_cached_analysis, set_cached_analysis
from app.design_system import contrast_ratio, export_theme_json, import_theme_json, relative_luminance
from app.templates import DEFAULT_THEME_ID, resolve_theme

VALID_SIMILARITY_LEVELS = ("strict", "inspired", "colors_only")

SIMILARITY_LABELS: dict[str, str] = {
    "strict": "Giống chặt (bảng màu + nền + font + mật độ)",
    "inspired": "Lấy cảm hứng (giữ tinh thần màu & tỷ lệ, tối ưu đọc rõ)",
    "colors_only": "Chỉ lấy màu (giữ cấu trúc & font chuẩn công nghiệp)",
}


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, int(c))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    c = (hex_color or "#1B2027").strip().lstrip("#")
    if len(c) != 6:
        return (27, 32, 39)
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def _adjust_brightness(hex_color: str, delta: float) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    return _rgb_to_hex((int(r + delta), int(g + delta), int(b + delta)))


def _saturation(rgb: tuple[int, int, int]) -> float:
    _h, _l, s = colorsys.rgb_to_hls(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    return s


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
                # Gom nhẹ lượng tử để ổn định cụm màu
                bucket = (px[0] // 4 * 4, px[1] // 4 * 4, px[2] // 4 * 4)
                color_counts[bucket] += 1
                y, x = divmod(idx, w)
                if x < 6 or x >= w - 6 or y < 6 or y >= h - 6:
                    edge_counts[bucket] += 1

    # Màu nền ưu tiên màu phổ biến nhất ở viền ảnh
    bg_rgb = (edge_counts.most_common(1)[0][0] if edge_counts else color_counts.most_common(1)[0][0])
    bg_hex = _rgb_to_hex(bg_rgb)
    bg_lum = relative_luminance(bg_hex)
    is_light = bg_lum > 0.42

    # Tìm màu nhấn có độ bão hòa nổi bật và khác nền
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

    # Bảo đảm chữ luôn đọc rõ (WCAG >= 4.5)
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


def extract_theme_from_pptx_bytes(pptx_bytes: bytes, filename: str = "reference.pptx") -> dict[str, Any]:
    """Đọc theme XML / slide background / font / kích thước / header-footer từ file PPTX mẫu bằng code (0 token AI)."""
    prs = Presentation(io.BytesIO(pptx_bytes))
    bg_counter: Counter[str] = Counter()
    fill_counter: Counter[str] = Counter()
    font_counter: Counter[str] = Counter()
    font_sizes: list[float] = []

    # 1. Đọc màu từ Theme XML (a:clrScheme) nếu có
    scheme_colors: dict[str, str] = {}
    try:
        for rel in prs.slide_master.part.rels.values():
            if "theme" in str(rel.reltype).lower():
                root = ET.fromstring(rel.target_part.blob)
                ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
                clr_scheme = root.find(".//a:clrScheme", ns)
                if clr_scheme is not None:
                    for tag in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2"):
                        el = clr_scheme.find(f"a:{tag}", ns)
                        if el is not None:
                            srgb = el.find("a:srgbClr", ns)
                            sys_clr = el.find("a:sysClr", ns)
                            val = (
                                srgb.attrib.get("val")
                                if srgb is not None
                                else (sys_clr.attrib.get("lastClr") if sys_clr is not None else None)
                            )
                            if val and len(val) == 6:
                                scheme_colors[tag] = f"#{val.upper()}"
    except Exception:
        pass

    # 2. Quét thực tế các slide (background, shape fill, font)
    for slide in list(prs.slides)[:10]:
        try:
            fill = slide.background.fill
            if fill.type is not None and fill.fore_color and fill.fore_color.rgb:
                bg_counter[f"#{fill.fore_color.rgb}"] += 1
        except Exception:
            pass
        for sh in slide.shapes:
            try:
                if sh.fill.type is not None and sh.fill.fore_color and sh.fill.fore_color.rgb:
                    hx = f"#{sh.fill.fore_color.rgb}"
                    fill_counter[hx] += 1
            except Exception:
                pass
            if getattr(sh, "has_text_frame", False):
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.name:
                            font_counter[r.font.name] += 1
                        if r.font.size is not None:
                            font_sizes.append(round(r.font.size.pt, 1))

    bg_hex = (
        bg_counter.most_common(1)[0][0]
        if bg_counter
        else scheme_colors.get("lt1", "#1B2027")
    )
    is_light = relative_luminance(bg_hex) > 0.42

    # Chọn accent từ shape fill bão hòa xuất hiện lặp lại xuyên suốt slide (tránh nhầm chip RAG nhỏ)
    accent_hex = scheme_colors.get("accent1", "#E86A17")
    best_score = -1.0
    for hx, cnt in fill_counter.most_common(12):
        if hx.upper() == bg_hex.upper():
            continue
        rgb = _hex_to_rgb(hx)
        sat = _saturation(rgb)
        if sat >= 0.35:
            score = sat * (1.0 + math.log1p(cnt))
            if score > best_score:
                best_score = score
                accent_hex = hx

    surface_hex = "#FFFFFF" if is_light else _adjust_brightness(bg_hex, 12)
    surface_alt_hex = _adjust_brightness(bg_hex, -10) if is_light else _adjust_brightness(bg_hex, 22)
    border_hex = _adjust_brightness(bg_hex, -34) if is_light else _adjust_brightness(bg_hex, 36)
    text_hex = "#18212B" if is_light else "#E8EEF5"
    muted_hex = "#52606F" if is_light else "#9BA7B4"
    font_family = font_counter.most_common(1)[0][0] if font_counter else "Inter"
    base_pt = 13
    if font_sizes:
        body_sizes = [s for s in font_sizes if 9.5 <= s <= 16.0]
        if body_sizes:
            base_pt = int(round(sum(body_sizes) / len(body_sizes)))

    stem = Path(filename).stem[:32] or "pptx_ref"
    return {
        "id": f"ref_{stem.lower().replace(' ', '_')}",
        "name": f"Phong cách: {stem}",
        "tagline": f"Trích trực tiếp từ PPTX mẫu ({filename})",
        "is_light": is_light,
        "bg_color": bg_hex.upper(),
        "surface_color": surface_hex.upper(),
        "surface_alt_color": surface_alt_hex.upper(),
        "border_color": border_hex.upper(),
        "text_color": text_hex.upper(),
        "muted_color": muted_hex.upper(),
        "accent_color": accent_hex.upper(),
        "font_family": font_family,
        "mono_font": "JetBrains Mono",
        "base_font_size": max(10, min(18, base_pt)),
        "slide_width_inches": round(prs.slide_width / 914400.0, 3),
        "slide_height_inches": round(prs.slide_height / 914400.0, 3),
        "source_kind": "pptx_reference",
        "vision_used": False,
        "note": "Trích xuất bằng code từ cấu trúc Theme XML & shape của PPTX mẫu (0 token AI).",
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
        out["mono_font"] = base["mono_font"]
        out["base_font_size"] = base["base_font_size"]
    elif sim == "inspired":
        # Đảm bảo tương phản dễ đọc và font an toàn nếu không xác định chắc
        if contrast_ratio(out["text_color"], out["bg_color"]) < 4.5:
            out["text_color"] = "#18212B" if out.get("is_light") else "#E8EEF5"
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
    Phân tích 1 hoặc nhiều ảnh mẫu / PPTX mẫu -> trả `theme` + `theme_json` + trạng thái cache/vision (SPEC 16).
    - Ảnh gửi tối đa 1 lần (chỉ ở bước này), sau đó cache theo SHA-256 -> lần sau CACHE HIT 0 token!
    - Nếu API không hỗ trợ vision `image_url`, fallback sang bảng màu Pillow + báo rõ giới hạn (không giả vờ đã xem ảnh).
    """
    if not files:
        raise ValueError("Chưa cung cấp ảnh hoặc file PPTX mẫu phong cách.")

    sim = similarity if similarity in VALID_SIMILARITY_LEVELS else "inspired"
    hasher = hashlib.sha256()
    hasher.update(sim.encode("utf-8"))
    for fname, blob in sorted(files, key=lambda x: x[0]):
        hasher.update(fname.encode("utf-8"))
        hasher.update(hashlib.sha256(blob).digest())
    ref_hash = hasher.hexdigest()

    if use_cache:
        cached = get_cached_analysis(ref_hash, namespace="style_reference", cache_dir=cache_dir)
        if isinstance(cached, dict) and isinstance(cached.get("theme"), dict):
            res = copy.deepcopy(cached)
            res["cache_hit"] = True
            return res

    pptx_files = [(n, b) for n, b in files if Path(n).suffix.lower() == ".pptx"]
    image_files = [(n, b) for n, b in files if Path(n).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]

    vision_used = False
    vision_notice = ""
    usage: dict[str, Any] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "is_estimated": False}

    if pptx_files:
        fname, blob = pptx_files[0]
        theme = extract_theme_from_pptx_bytes(blob, filename=fname)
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
            "font_family": "Inter",
            "mono_font": "JetBrains Mono",
            "base_font_size": 13,
            "palette_swatches": palette["palette_swatches"],
            "source_kind": "image_reference",
        }

        # Gửi ảnh 1 lần cho vision model nếu client + model có cấu hình
        if use_vision and client is not None and model and client.api_key:
            content_parts: list[dict[str, Any]] = [
                {
                    "type": "text",
                    "text": (
                        "Phân tích phong cách thiết kế của ảnh slide mẫu dưới đây (KHÔNG sao chép nội dung chữ hay logo). "
                        f"Bảng màu sơ bộ đo bằng Pillow: bg={theme['bg_color']}, accent={theme['accent_color']}. "
                        + (f"Yêu cầu người dùng: {user_prompt.strip()}\n" if user_prompt.strip() else "")
                        + "Trả về DUY NHẤT JSON: {\"name\": \"...\", \"is_light\": true/false, \"bg_color\": \"#RRGGBB\", "
                        "\"surface_color\": \"#RRGGBB\", \"accent_color\": \"#RRGGBB\", \"text_color\": \"#RRGGBB\", "
                        "\"font_family\": \"...\", \"density\": \"compact|balanced|detailed\", \"notes\": \"...\"}."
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
                res = await client.chat_completion(
                    messages=[
                        {"role": "system", "content": "Bạn là chuyên gia trích xuất hệ thiết kế trình chiếu. Chỉ trả JSON."},
                        {"role": "user", "content": content_parts},
                    ],
                    model=model,
                    temperature=0.15,
                    max_tokens=500,
                    response_format={"type": "json_object"},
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
                    vision_notice = "Đã phân tích ảnh mẫu bằng Vision API + bảng màu Pillow."
            except (AIClientError, json.JSONDecodeError, ValueError) as exc:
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
    else:
        raise ValueError("Chỉ hỗ trợ ảnh (.png/.jpg/.jpeg/.webp) hoặc PowerPoint mẫu (.pptx).")

    final_theme = _apply_similarity_level(theme, sim)
    final_theme["vision_used"] = vision_used
    final_theme["vision_notice"] = vision_notice
    final_theme["ref_hash"] = ref_hash

    result = {
        "ok": True,
        "ref_hash": ref_hash,
        "similarity": sim,
        "vision_used": vision_used,
        "vision_notice": vision_notice,
        "cache_hit": False,
        "theme": final_theme,
        "theme_json": export_theme_json(final_theme),
        "usage": usage,
    }

    if use_cache:
        cacheable = copy.deepcopy(result)
        set_cached_analysis(ref_hash, cacheable, namespace="style_reference", cache_dir=cache_dir)

    return result


__all__ = [
    "SIMILARITY_LABELS",
    "VALID_SIMILARITY_LEVELS",
    "analyze_style_reference",
    "export_theme_json",
    "extract_palette_from_images",
    "extract_theme_from_pptx_bytes",
    "import_theme_json",
]
