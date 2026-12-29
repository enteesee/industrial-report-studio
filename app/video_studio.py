"""Tạo video 30 giây từ prompt (+ tham chiếu tùy chọn) — Qwen chỉ xuất JSON cảnh.

Kiến trúc ít token, không Remotion (license trả phí cho công ty >3 người,
cần Node/Chromium — không hợp máy công ty Python 3.11/offline):
  prompt + tham chiếu -> 1 lời gọi model -> JSON storyboard (enum đóng)
  -> renderer Pillow tất định theo thời gian (mọi chuyển động là hàm của t)
  -> ffmpeg (nếu có) đóng MP4 H.264; không có ffmpeg thì GIF + poster.

Cảnh mô phỏng 3D (isometric, vẽ bằng code): dây chuyền, camera AI Vision,
máy móc/robot. Model chỉ chọn `template` + tham số số đã kẹp biên.
Riêng tư: không gửi gì ngoài Base URL user cấu hình; render hoàn toàn local.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Optional

from PIL import Image, ImageDraw, ImageFont

SCENE_KINDS = (
    "title", "bullets", "kpi", "chart", "process", "comparison",
    "sim3d", "dashboard", "conclusion",
)
SIM_TEMPLATES = ("conveyor", "camera", "machine")
THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "dark": {"bg": (11, 18, 32), "panel": (20, 32, 54), "ink": (235, 242, 252),
             "muted": (148, 170, 198), "accent": (45, 212, 191), "accent2": (96, 165, 250),
             "warn": (248, 113, 113), "grid": (28, 44, 70)},
    "light": {"bg": (244, 247, 251), "panel": (255, 255, 255), "ink": (15, 30, 52),
              "muted": (92, 112, 140), "accent": (13, 148, 136), "accent2": (37, 99, 235),
              "warn": (220, 38, 38), "grid": (219, 228, 240)},
    "blueprint": {"bg": (10, 42, 84), "panel": (16, 58, 112), "ink": (230, 242, 255),
                  "muted": (150, 190, 230), "accent": (125, 211, 252), "accent2": (253, 224, 71),
                  "warn": (252, 165, 165), "grid": (24, 76, 138)},
}
DEFAULT_DURATION = 30.0
_ASSETS = Path(__file__).resolve().parent / "ui" / "assets" / "fonts"


class VideoRenderError(RuntimeError):
    pass


# ---------------------------------------------------------------- storyboard
def _clip(text: Any, limit: int) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s[:limit].rstrip()


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).replace(",", ".").replace("%", "").strip())
    except (TypeError, ValueError):
        return default


def _str_list(value: Any, limit: int, chars: int) -> list[str]:
    if isinstance(value, str):
        value = re.split(r"[\n;•]+", value)
    if not isinstance(value, (list, tuple)):
        return []
    return [_clip(v, chars) for v in value if _clip(v, chars)][:limit]


def _normalize_scene(raw: dict[str, Any]) -> Optional[dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    kind = _clip(raw.get("kind") or raw.get("type") or "bullets", 20).lower()
    aliases = {"hero": "title", "cover": "title", "points": "bullets", "list": "bullets",
               "metrics": "kpi", "stats": "kpi", "bars": "chart", "bar": "chart",
               "steps": "process", "flow": "process", "compare": "comparison",
               "sim": "sim3d", "simulation": "sim3d", "3d": "sim3d",
               "conveyor": "sim3d", "camera": "sim3d", "machine": "sim3d",
               "closing": "conclusion", "cta": "conclusion", "realtime": "dashboard", "monitor": "dashboard"}
    template_hint = kind if kind in SIM_TEMPLATES else ""
    kind = aliases.get(kind, kind)
    if kind not in SCENE_KINDS:
        kind = "bullets"
    scene: dict[str, Any] = {
        "kind": kind,
        "headline": _clip(raw.get("headline") or raw.get("title") or raw.get("heading"), 70),
        "sub": _clip(raw.get("sub") or raw.get("subtitle") or raw.get("caption"), 110),
        "duration": max(2.0, min(12.0, _num(raw.get("duration") or raw.get("seconds"), 5.0))),
        "bullets": _str_list(raw.get("bullets") or raw.get("points") or raw.get("items"), 4, 64),
        "steps": _str_list(raw.get("steps") or raw.get("process"), 5, 34),
        "metrics": [], "bars": [], "alert": _clip(raw.get("alert"), 64),
    }
    for m in (raw.get("metrics") or raw.get("kpis") or [])[:4]:
        if isinstance(m, dict):
            scene["metrics"].append({
                "label": _clip(m.get("label") or m.get("name"), 30),
                "value": _clip(m.get("value"), 16),
                "unit": _clip(m.get("unit"), 10)})
    for b in (raw.get("bars") or raw.get("chart") or raw.get("data") or [])[:6]:
        if isinstance(b, dict):
            scene["bars"].append({"label": _clip(b.get("label") or b.get("name"), 24),
                                   "value": _num(b.get("value"))})
    for side in ("left", "right"):
        v = raw.get(side)
        if isinstance(v, dict):
            scene[side] = {"title": _clip(v.get("title"), 34),
                           "items": _str_list(v.get("items") or v.get("bullets"), 4, 48)}
    if kind == "sim3d":
        tpl = _clip(raw.get("template") or template_hint or "conveyor", 20).lower()
        scene["template"] = tpl if tpl in SIM_TEMPLATES else "conveyor"
        p = raw.get("params") if isinstance(raw.get("params"), dict) else {}
        scene["params"] = {
            "speed": max(0.3, min(3.0, _num(p.get("speed"), 1.0))),
            "items": int(max(2, min(10, _num(p.get("items"), 6)))),
            "defect_every": int(max(0, min(10, _num(p.get("defect_every"), 4)))),
            "label": _clip(p.get("label") or raw.get("label"), 28),
        }
    if not scene["headline"] and not scene["bullets"] and kind != "sim3d":
        return None
    if not scene["headline"]:
        scene["headline"] = {"conveyor": "Dây chuyền sản xuất", "camera": "Camera AI Vision kiểm tra",
                             "machine": "Máy móc vận hành"}.get(scene.get("template", ""), "Mô phỏng 3D")
    return scene


def normalize_storyboard(raw: Any, duration: float = DEFAULT_DURATION) -> dict[str, Any]:
    """Chuẩn hóa JSON model (chịu lỗi) -> storyboard hợp lệ, tổng đúng `duration` giây."""
    if isinstance(raw, list):
        raw = {"scenes": raw}
    if not isinstance(raw, dict):
        raw = {}
    scenes = [s for s in (_normalize_scene(x) for x in (raw.get("scenes") or [])[:8]) if s]
    if not scenes:
        scenes = [_normalize_scene({"kind": "title", "headline": _clip(raw.get("title"), 70) or "Video kỹ thuật"})]
    target = max(10.0, min(60.0, float(duration or DEFAULT_DURATION)))
    total = sum(s["duration"] for s in scenes) or 1.0
    for s in scenes:
        s["duration"] = round(s["duration"] * target / total, 3)
    scenes[-1]["duration"] = round(target - sum(s["duration"] for s in scenes[:-1]), 3)
    theme = _clip(raw.get("theme"), 20).lower()
    return {
        "title": _clip(raw.get("title"), 70) or scenes[0]["headline"],
        "theme": theme if theme in THEMES else "dark",
        "duration": target,
        "scenes": scenes,
    }


def parse_storyboard_text(text: str, duration: float = DEFAULT_DURATION) -> dict[str, Any]:
    cleaned = re.sub(r"```(?:json)?", "", str(text or "")).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise VideoRenderError("Model không trả JSON storyboard hợp lệ.")
    return normalize_storyboard(json.loads(cleaned[start:end + 1]), duration)


def reference_text_from_references(references: Optional[list[dict[str, Any]]], limit: int = 6000) -> str:
    """Gom text tham chiếu đã nạp (zero-copy, đọc tại chỗ từ ingest) — cắt cứng để ít token."""
    parts: list[str] = []
    used = 0
    for ref in references or []:
        if not isinstance(ref, dict):
            continue
        text = str(ref.get("compact_digest") or ref.get("text") or "").strip()
        if not text:
            continue
        name = _clip(ref.get("filename") or ref.get("original_filename") or "tham chiếu", 60)
        chunk = f"[Nguồn: {name}]\n{text}"
        if used + len(chunk) > limit:
            chunk = chunk[: max(0, limit - used)]
        if chunk.strip():
            parts.append(chunk)
            used += len(chunk)
        if used >= limit:
            break
    return "\n\n".join(parts)


def build_video_messages(prompt: str, reference_text: str = "",
                         duration: float = DEFAULT_DURATION) -> list[dict[str, str]]:
    """Prompt 1 lượt, JSON đóng — chắt lọc từ explainer/infographic/diagram/chart skill.

    Nguyên tắc: 1 ý lõi; cung Problem->Stakes->Solution->How->Payoff;
    1 ý/cảnh; hiện dần theo thứ bậc; số đếm tăng dần; nút->cạnh->nhãn;
    giữ khung cuối. Model KHÔNG vẽ, chỉ chọn kind/template + điền slot ngắn.
    """
    grounded = bool(reference_text.strip())
    system = (
        "Bạn là bộ biên dịch storyboard video kỹ thuật. Chỉ trả MỘT JSON, không markdown, "
        "không giải thích. Cấm tọa độ/màu/font/code. App tự render chuyển động.\n"
        f"Video {duration:.0f} giây, 6-7 cảnh, 1 ý lõi duy nhất, cung: vấn đề -> hệ quả -> "
        "giải pháp -> cách hoạt động (1-3 bước) -> kết quả/CTA. Cảnh đầu là hook nêu vấn đề "
        "trong 3 giây đầu; cảnh cuối kết luận + 1 hành động.\n"
        "kind chỉ thuộc: title|bullets|kpi|chart|process|comparison|sim3d|dashboard|conclusion. Bảng điều khiển sống/KPI realtime=dashboard (metrics tối đa 4 + alert 1 câu). "
        "Chọn kind theo nội dung: số liệu nổi bật=kpi (tối đa 3), so sánh số=chart (tối đa 6 cột), "
        "quy trình=process (tối đa 5 bước), hai phương án=comparison, mô phỏng dây chuyền/"
        "camera AI Vision/máy móc=sim3d với template conveyor|camera|machine và params "
        "{speed:0.3-3, items:2-10, defect_every:0-10, label}. Dùng sim3d khi chủ đề là sản xuất/"
        "kiểm tra/máy móc; tối đa 2 cảnh sim3d, không lặp template.\n"
        "Ngân sách chữ cứng: headline<=70 ký tự là câu kết luận, sub<=110, bullet<=64 (tối đa 4), "
        "step<=34. Một cảnh một ý, không nhồi. duration mỗi cảnh 3-7 giây, tổng xấp xỉ "
        f"{duration:.0f} giây.\n"
        + ("CHỈ dùng số liệu có trong tham chiếu; thiếu số thì bỏ, cấm bịa.\n" if grounded
           else "Không có tham chiếu: số ước tính phải ghi [GIẢ ĐỊNH] trong sub.\n")
        + 'Schema: {"title":"...","theme":"dark|light|blueprint","scenes":[{"kind":"title",'
          '"headline":"...","sub":"...","duration":4},{"kind":"sim3d","template":"camera",'
          '"headline":"...","params":{"speed":1,"items":6,"defect_every":4,"label":"AI Vision"},'
          '"duration":6},{"kind":"kpi","headline":"...","metrics":[{"label":"...","value":"98.5",'
          '"unit":"%"}],"duration":5},{"kind":"conclusion","headline":"...","sub":"...",'
          '"duration":4}]}'
    )
    user = f"Mô tả video: {_clip(prompt, 1200) or 'Giới thiệu kỹ thuật ngắn'}"
    if grounded:
        user += f"\n\nTham chiếu (chỉ dùng dữ kiện trong đây):\n{reference_text}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def fallback_storyboard(prompt: str, reference_text: str = "",
                        duration: float = DEFAULT_DURATION) -> dict[str, Any]:
    """Storyboard offline tất định khi chưa có API — vẫn ra video xem được, 0 token."""
    text = _clip(prompt, 400) or "Giới thiệu kỹ thuật"
    sentences = [s.strip() for s in re.split(r"[.!?\n]+", text) if len(s.strip()) > 8]
    title = (sentences[0] if sentences else text)[:70]
    points = sentences[1:5] or ["Vấn đề cần giải quyết", "Giải pháp đề xuất",
                                "Cách hoạt động", "Kết quả kỳ vọng"]
    low = text.lower()
    template = "camera" if any(k in low for k in ("camera", "vision", "kiểm tra", "lỗi")) else \
        "machine" if any(k in low for k in ("máy", "robot", "động cơ")) else "conveyor"
    scenes: list[dict[str, Any]] = [
        {"kind": "title", "headline": title, "sub": "Video kỹ thuật 30 giây", "duration": 4},
        {"kind": "bullets", "headline": "Điểm chính", "bullets": points[:4], "duration": 7},
        {"kind": "sim3d", "template": template, "headline": "Mô phỏng vận hành",
         "params": {"speed": 1.0, "items": 6, "defect_every": 4, "label": "AI Vision"},
         "duration": 8},
        {"kind": "process", "headline": "Quy trình", "steps": points[:4], "duration": 6},
        {"kind": "conclusion", "headline": "Kết luận",
         "sub": "[GIẢ ĐỊNH] Cần số liệu thật để chốt phương án." if not reference_text else "Bám dữ kiện tham chiếu đã nạp.",
         "duration": 5},
    ]
    return normalize_storyboard({"title": title, "theme": "dark", "scenes": scenes}, duration)


async def generate_storyboard(client: Any, model: str, prompt: str,
                              references: Optional[list[dict[str, Any]]] = None,
                              duration: float = DEFAULT_DURATION,
                              cancel_event: Optional[Any] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """1 lời gọi model duy nhất (max_tokens nhỏ) -> storyboard. Trả (board, usage)."""
    ref_text = reference_text_from_references(references)
    result = await client.chat_completion(
        messages=build_video_messages(prompt, ref_text, duration),
        model=model, temperature=0.4, max_tokens=2048,
        cancel_event=cancel_event, log_feature="create_video", log_step="storyboard",
    )
    board = parse_storyboard_text(getattr(result, "content", "") or "", duration)
    return board, dict(getattr(result, "usage", None) or {})


# ------------------------------------------------------------------- renderer
_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    name = ("JetBrainsMono-Bold.ttf" if bold else "JetBrainsMono-Regular.ttf") if mono else \
        ("BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-Regular.ttf")
    key = (name, size)
    if key not in _FONT_CACHE:
        try:
            _FONT_CACHE[key] = ImageFont.truetype(str(_ASSETS / name), size)
        except OSError:
            _FONT_CACHE[key] = ImageFont.load_default()  # type: ignore[assignment]
    return _FONT_CACHE[key]


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: Any, width: int) -> list[str]:
    lines, cur = [], ""
    for word in str(text).split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _shade(color: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(c * f))) for c in color)  # type: ignore[return-value]


def _iso(x: float, y: float, z: float, ox: float, oy: float, s: float) -> tuple[float, float]:
    """Chiếu isometric: x dọc dây chuyền, y ngang, z cao."""
    return (ox + (x - y) * 0.866 * s, oy + (x + y) * 0.5 * s - z * s)


def _box3d(draw: ImageDraw.ImageDraw, x: float, y: float, z: float,
           dx: float, dy: float, dz: float, ox: float, oy: float, s: float,
           color: tuple[int, int, int]) -> None:
    p = lambda a, b, c: _iso(a, b, c, ox, oy, s)  # noqa: E731
    top = [p(x, y, z + dz), p(x + dx, y, z + dz), p(x + dx, y + dy, z + dz), p(x, y + dy, z + dz)]
    left = [p(x, y + dy, z), p(x + dx, y + dy, z), p(x + dx, y + dy, z + dz), p(x, y + dy, z + dz)]
    right = [p(x + dx, y, z), p(x + dx, y + dy, z), p(x + dx, y + dy, z + dz), p(x + dx, y, z + dz)]
    draw.polygon(left, fill=_shade(color, 0.62))
    draw.polygon(right, fill=_shade(color, 0.82))
    draw.polygon(top, fill=_shade(color, 1.12))


def _draw_sim3d(img: Image.Image, scene: dict[str, Any], t: float, pal: dict[str, Any],
                box: tuple[int, int, int, int]) -> None:
    """Mô phỏng 3D isometric: conveyor / camera AI Vision / machine. Hàm thuần của t."""
    draw = ImageDraw.Draw(img, "RGBA")
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    s = min(w / 10.6, h / 9.4)
    ox, oy = x0 + w * 0.5 - 2.95 * s, y0 + h * 0.52 - 1.05 * s
    params = scene.get("params") or {}
    speed, items = float(params.get("speed", 1.0)), int(params.get("items", 6))
    defect_every = int(params.get("defect_every", 4))
    template = scene.get("template", "conveyor")
    belt_len, belt_w = 9.0, 2.2
    # sàn + băng tải
    _box3d(draw, -0.4, -0.6, -0.25, belt_len + 0.8, belt_w + 1.2, 0.25, ox, oy, s, pal["panel"])
    _box3d(draw, 0, 0, 0, belt_len, belt_w, 0.35, ox, oy, s, _shade(pal["muted"], 0.55))
    # vạch băng tải chạy
    offset = (t * speed * 1.6) % 0.9
    for i in range(12):
        bx = i * 0.9 - offset
        if 0 <= bx <= belt_len:
            a = _iso(bx, 0.08, 0.36, ox, oy, s)
            b = _iso(bx, belt_w - 0.08, 0.36, ox, oy, s)
            draw.line([a, b], fill=(*pal["accent"], 110), width=max(2, int(s * 0.05)))
    # kiện hàng chạy + trạng thái PASS/FAIL khi qua vùng quét x=4.5
    scan_x = 4.5
    passed = failed = 0
    for i in range(items):
        pos = ((i * (belt_len + 2.0) / items) + t * speed * 1.6) % (belt_len + 2.0) - 1.0
        if not (-0.8 <= pos <= belt_len):
            continue
        is_defect = defect_every > 0 and (i % defect_every == defect_every - 1)
        color = pal["warn"] if (is_defect and pos > scan_x) else pal["accent2"]
        _box3d(draw, pos, 0.45, 0.35, 1.05, 1.3, 0.95, ox, oy, s, color)
        if template == "camera" and pos > scan_x:
            cx, cy = _iso(pos + 0.52, 1.1, 1.55, ox, oy, s)
            tag = "FAIL" if is_defect else "PASS"
            col = pal["warn"] if is_defect else pal["accent"]
            draw.rounded_rectangle([cx - s * 0.62, cy - s * 0.34, cx + s * 0.62, cy + s * 0.1],
                                   radius=int(s * 0.12), outline=(*col, 255), width=max(2, int(s * 0.05)))
            f = _font(max(11, int(s * 0.34)), bold=True, mono=True)
            draw.text((cx, cy - s * 0.3), tag, font=f, fill=col, anchor="ma")
        if pos > scan_x:
            failed += 1 if is_defect else 0
            passed += 0 if is_defect else 1
    if template in ("camera", "conveyor"):
        # cổng quét / camera trên cao
        for gy in (-0.35, belt_w + 0.35):
            _box3d(draw, scan_x - 0.12, gy, 0, 0.24, 0.24, 3.1, ox, oy, s, pal["muted"])
        _box3d(draw, scan_x - 0.3, -0.5, 3.1, 0.6, belt_w + 1.0, 0.35, ox, oy, s, pal["panel"])
        cam = _iso(scan_x, belt_w / 2, 3.0, ox, oy, s)
        draw.ellipse([cam[0] - s * 0.3, cam[1] - s * 0.3, cam[0] + s * 0.3, cam[1] + s * 0.3],
                     fill=pal["accent"], outline=pal["ink"], width=2)
        # nón quét + vạch quét dao động
        cone = [cam, _iso(scan_x - 1.1, 0, 0.4, ox, oy, s), _iso(scan_x + 1.1, 0, 0.4, ox, oy, s),
                _iso(scan_x + 1.1, belt_w, 0.4, ox, oy, s), _iso(scan_x - 1.1, belt_w, 0.4, ox, oy, s)]
        draw.polygon(cone, fill=(*pal["accent"], 42))
        sweep = scan_x + math.sin(t * 2.4 * speed) * 0.95
        a, b = _iso(sweep, 0, 0.42, ox, oy, s), _iso(sweep, belt_w, 0.42, ox, oy, s)
        draw.line([a, b], fill=(*pal["accent"], 230), width=max(2, int(s * 0.07)))
        label = params.get("label") or "AI Vision"
        f = _font(max(12, int(s * 0.42)), bold=True)
        draw.text((cam[0], cam[1] - s * 0.95), label, font=f, fill=pal["ink"], anchor="ma")
        if template == "camera":
            f2 = _font(max(12, int(s * 0.44)), bold=True, mono=True)
            draw.text((x0 + w * 0.04, y1 - h * 0.1), f"PASS {passed}", font=f2, fill=pal["accent"])
            draw.text((x0 + w * 0.2, y1 - h * 0.1), f"FAIL {failed}", font=f2, fill=pal["warn"])
    if template == "machine":
        # thân máy + bánh răng quay + tay robot 2 khớp
        _box3d(draw, 5.6, -0.9, 0, 2.6, 1.1, 2.4, ox, oy, s, pal["panel"])
        gx, gy = _iso(6.9, 0.25, 1.5, ox, oy, s)
        r = s * 0.85
        for k in range(8):
            ang = t * speed * 1.8 + k * math.pi / 4
            draw.line([(gx, gy), (gx + math.cos(ang) * r, gy + math.sin(ang) * r * 0.62)],
                      fill=pal["accent"], width=max(3, int(s * 0.14)))
        draw.ellipse([gx - r * 0.32, gy - r * 0.2, gx + r * 0.32, gy + r * 0.2], fill=pal["accent2"])
        base = _iso(2.2, -0.7, 0, ox, oy, s)
        _box3d(draw, 1.9, -1.0, 0, 0.7, 0.7, 1.5, ox, oy, s, pal["muted"])
        shoulder = (base[0], base[1] - s * 1.55)
        a1 = -0.7 + math.sin(t * speed * 1.3) * 0.55
        elbow = (shoulder[0] + math.cos(a1) * s * 1.9, shoulder[1] + math.sin(a1) * s * 1.9)
        a2 = a1 + 1.15 + math.sin(t * speed * 1.3 + 1.2) * 0.5
        wrist = (elbow[0] + math.cos(a2) * s * 1.55, elbow[1] + math.sin(a2) * s * 1.55)
        for p1, p2 in ((shoulder, elbow), (elbow, wrist)):
            draw.line([p1, p2], fill=pal["accent2"], width=max(4, int(s * 0.24)))
        for p in (shoulder, elbow, wrist):
            draw.ellipse([p[0] - s * 0.2, p[1] - s * 0.2, p[0] + s * 0.2, p[1] + s * 0.2],
                         fill=pal["accent"], outline=pal["ink"], width=2)
        draw.line([wrist, (wrist[0] - s * 0.3, wrist[1] + s * 0.45)], fill=pal["ink"], width=3)
        draw.line([wrist, (wrist[0] + s * 0.3, wrist[1] + s * 0.45)], fill=pal["ink"], width=3)


def render_frame(board: dict[str, Any], t: float, size: tuple[int, int] = (1280, 720)) -> Image.Image:
    """Khung hình tại thời gian t — tất định, không đồng hồ/ngẫu nhiên."""
    pal = THEMES.get(board.get("theme", "dark"), THEMES["dark"])
    w, h = size
    img = Image.new("RGB", (w, h), pal["bg"])
    draw = ImageDraw.Draw(img, "RGBA")
    step = max(24, w // 32)
    for gx in range(0, w, step):
        draw.line([(gx, 0), (gx, h)], fill=(*pal["grid"], 90), width=1)
    for gy in range(0, h, step):
        draw.line([(0, gy), (w, gy)], fill=(*pal["grid"], 90), width=1)
    scenes = board["scenes"]
    starts, acc = [], 0.0
    for sc in scenes:
        starts.append(acc)
        acc += sc["duration"]
    idx = max(i for i, st in enumerate(starts) if t >= st - 1e-9)
    scene, local = scenes[idx], t - starts[idx]
    p = local / max(0.1, scene["duration"])
    enter = _ease(local / 0.55)
    margin = int(w * 0.07)
    # vệt accent chạy nền
    for i in range(3):
        cx = ((t * 40 + i * w / 3) % (w + 300)) - 150
        draw.ellipse([cx, -120, cx + 260, 140], fill=(*pal["accent"], 16))
    kind = scene["kind"]
    head_font = _font(int(h * (0.085 if kind in ("title", "conclusion") else 0.062)), bold=True)
    sub_font = _font(int(h * 0.034))
    body_font = _font(int(h * 0.04))
    hy = int(h * (0.34 if kind in ("title", "conclusion") else 0.1)) + int((1 - enter) * 26)
    draw.rectangle([margin, hy - int(h * 0.02), margin + int(w * 0.055 * enter), hy - int(h * 0.008)],
                   fill=pal["accent"])
    lines = _wrap(draw, scene["headline"], head_font, w - 2 * margin)[:2]
    for i, line in enumerate(lines):
        draw.text((margin, hy + i * int(h * 0.085)), line, font=head_font, fill=pal["ink"])
    content_y = hy + len(lines) * int(h * 0.085) + int(h * 0.03)
    if scene.get("sub") and kind in ("title", "conclusion", "bullets"):
        for i, line in enumerate(_wrap(draw, scene["sub"], sub_font, w - 2 * margin)[:2]):
            draw.text((margin, content_y + i * int(h * 0.045)), line, font=sub_font, fill=pal["muted"])
        content_y += int(h * 0.1)
    if kind == "bullets":
        for i, bullet in enumerate(scene["bullets"]):
            e = _ease((local - 0.35 - i * 0.45) / 0.5)
            if e <= 0:
                continue
            y = content_y + i * int(h * 0.115)
            draw.rounded_rectangle([margin + int((1 - e) * 40), y, w - margin, y + int(h * 0.095)],
                                   radius=int(h * 0.02), fill=(*pal["panel"], int(235 * e)))
            draw.ellipse([margin + int(w * 0.02), y + int(h * 0.032),
                          margin + int(w * 0.02) + int(h * 0.032), y + int(h * 0.064)], fill=pal["accent"])
            draw.text((margin + int(w * 0.055), y + int(h * 0.026)), bullet, font=body_font, fill=pal["ink"])
    elif kind == "kpi":
        metrics = scene["metrics"] or [{"label": "Chỉ số", "value": "0", "unit": ""}]
        cw = (w - 2 * margin - int(w * 0.03) * (len(metrics) - 1)) // len(metrics)
        for i, m in enumerate(metrics):
            e = _ease((local - 0.3 - i * 0.5) / 1.1)
            x = margin + i * (cw + int(w * 0.03))
            y = content_y + int((1 - e) * 30)
            draw.rounded_rectangle([x, y, x + cw, y + int(h * 0.34)], radius=int(h * 0.025),
                                   fill=(*pal["panel"], 240), outline=(*pal["accent"], int(200 * e)), width=2)
            raw = _num(m["value"], float("nan"))
            shown = f"{raw * e:.1f}".rstrip("0").rstrip(".") if raw == raw else m["value"]
            draw.text((x + cw // 2, y + int(h * 0.07)), f"{shown}{m['unit']}",
                      font=_font(int(h * 0.085), bold=True, mono=True), fill=pal["accent"], anchor="ma")
            draw.text((x + cw // 2, y + int(h * 0.22)), m["label"], font=sub_font,
                      fill=pal["muted"], anchor="ma")
    elif kind == "chart":
        bars = scene["bars"] or [{"label": "A", "value": 1.0}]
        vmax = max(abs(b["value"]) for b in bars) or 1.0
        base_y, top_y = int(h * 0.82), content_y + int(h * 0.04)
        bw = (w - 2 * margin) // len(bars)
        draw.line([(margin, base_y), (w - margin, base_y)], fill=pal["muted"], width=2)
        best = max(range(len(bars)), key=lambda i: bars[i]["value"])
        for i, b in enumerate(bars):
            e = _ease((local - 0.3 - i * 0.25) / 0.9)
            bh = (base_y - top_y) * abs(b["value"]) / vmax * e
            x = margin + i * bw + int(bw * 0.18)
            col = pal["accent"] if i == best else _shade(pal["muted"], 0.8)
            draw.rounded_rectangle([x, base_y - bh, x + int(bw * 0.64), base_y],
                                   radius=6, fill=col)
            draw.text((x + int(bw * 0.32), base_y - bh - int(h * 0.05)),
                      f"{b['value'] * e:g}", font=_font(int(h * 0.036), bold=True, mono=True),
                      fill=pal["ink"], anchor="ma")
            draw.text((x + int(bw * 0.32), base_y + int(h * 0.015)), b["label"],
                      font=sub_font, fill=pal["muted"], anchor="ma")
    elif kind == "process":
        steps = scene["steps"] or scene["bullets"] or ["Bước 1"]
        active = min(len(steps) - 1, int(p * len(steps)))
        sw = (w - 2 * margin) // len(steps)
        cy = int(h * 0.52)
        draw.line([(margin + sw // 2, cy), (w - margin - sw // 2, cy)], fill=pal["grid"], width=4)
        prog_x = margin + sw // 2 + (w - 2 * margin - sw) * _ease(p)
        draw.line([(margin + sw // 2, cy), (prog_x, cy)], fill=pal["accent"], width=4)
        for i, step_text in enumerate(steps):
            cx = margin + i * sw + sw // 2
            r = int(h * (0.055 if i == active else 0.042))
            col = pal["accent"] if i <= active else pal["panel"]
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col,
                         outline=pal["accent"], width=2)
            draw.text((cx, cy - int(h * 0.026)), str(i + 1),
                      font=_font(int(h * 0.045), bold=True, mono=True),
                      fill=pal["bg"] if i <= active else pal["muted"], anchor="ma")
            for j, line in enumerate(_wrap(draw, step_text, sub_font, sw - 16)[:3]):
                draw.text((cx, cy + int(h * 0.085) + j * int(h * 0.042)), line,
                          font=sub_font, fill=pal["ink"] if i == active else pal["muted"], anchor="ma")
    elif kind == "comparison":
        for i, side_key in enumerate(("left", "right")):
            side = scene.get(side_key) or {"title": "Phương án " + ("A" if i == 0 else "B"), "items": scene["bullets"][:3]}
            e = _ease((local - 0.3 - i * 0.4) / 0.6)
            pw = (w - 2 * margin - int(w * 0.03)) // 2
            x = margin + i * (pw + int(w * 0.03)) + int((1 - e) * (60 if i == 0 else -60) * -1)
            draw.rounded_rectangle([x, content_y, x + pw, int(h * 0.84)], radius=int(h * 0.025),
                                   fill=(*pal["panel"], 240),
                                   outline=(*pal["accent"], 220) if i == 1 else (*pal["grid"], 255), width=2)
            draw.text((x + int(w * 0.025), content_y + int(h * 0.03)), side["title"],
                      font=_font(int(h * 0.045), bold=True), fill=pal["accent"] if i == 1 else pal["ink"])
            for j, item in enumerate(side["items"]):
                draw.text((x + int(w * 0.025), content_y + int(h * 0.13) + j * int(h * 0.085)),
                          f"• {item}", font=body_font, fill=pal["muted"])
    elif kind == "dashboard":
        metrics = scene["metrics"] or [{"label": "OEE", "value": "86", "unit": "%"}]
        cw = (w - 2 * margin - int(w * 0.02) * (len(metrics) - 1)) // len(metrics)
        for i, m in enumerate(metrics):
            x = margin + i * (cw + int(w * 0.02))
            draw.rounded_rectangle([x, content_y, x + cw, content_y + int(h * 0.3)],
                                   radius=int(h * 0.02), fill=(*pal["panel"], 240))
            raw = _num(m["value"], float("nan"))
            live = raw * (1 + 0.02 * math.sin(local * 2 + i * 1.7)) if raw == raw else 0
            shown = f"{live:.1f}".rstrip("0").rstrip(".") if raw == raw else m["value"]
            blink = pal["accent"] if int(local * 2) % 2 == 0 else _shade(pal["accent"], 0.4)
            draw.ellipse([x + int(w * 0.015), content_y + int(h * 0.025),
                          x + int(w * 0.015) + int(h * 0.022), content_y + int(h * 0.047)], fill=blink)
            draw.text((x + int(w * 0.04), content_y + int(h * 0.018)), m["label"],
                      font=sub_font, fill=pal["muted"])
            draw.text((x + int(w * 0.015), content_y + int(h * 0.09)), f"{shown}{m['unit']}",
                      font=_font(int(h * 0.07), bold=True, mono=True), fill=pal["ink"])
            pts = []
            for k in range(41):
                tt = local - (40 - k) * 0.12
                v = 0.5 + 0.32 * math.sin(tt * 1.9 + i * 2.1) + 0.12 * math.sin(tt * 4.7 + i)
                pts.append((x + int(w * 0.015) + k * (cw - int(w * 0.03)) / 40,
                            content_y + int(h * 0.27) - v * int(h * 0.09)))
            draw.line(pts, fill=pal["accent"], width=3)
        alert = scene.get("alert") or "Hệ thống ổn định — tiếp tục theo dõi"
        ay = content_y + int(h * 0.36)
        warn = bool(scene.get("alert"))
        draw.rounded_rectangle([margin, ay, w - margin, ay + int(h * 0.11)],
                               radius=int(h * 0.02),
                               fill=(*(pal["warn"] if warn else pal["accent"]), 36),
                               outline=pal["warn"] if warn else pal["accent"], width=2)
        draw.text((margin + int(w * 0.025), ay + int(h * 0.032)), alert,
                  font=body_font, fill=pal["warn"] if warn else pal["accent"])
    elif kind == "sim3d":
        _draw_sim3d(img, scene, local, pal, (margin // 2, content_y, w - margin // 2, int(h * 0.9)))
        draw = ImageDraw.Draw(img, "RGBA")
    # thanh tiến trình + số cảnh
    draw.rectangle([0, h - 6, w, h], fill=pal["grid"])
    draw.rectangle([0, h - 6, int(w * t / max(0.1, board["duration"])), h], fill=pal["accent"])
    draw.text((w - margin, int(h * 0.045)), f"{idx + 1}/{len(scenes)}",
              font=_font(int(h * 0.032), mono=True), fill=pal["muted"], anchor="ra")
    # mờ vào/ra cảnh
    fade = min(1.0, local / 0.35, max(0.0, (scene["duration"] - local) / 0.35))
    if fade < 1.0:
        img = Image.blend(Image.new("RGB", (w, h), pal["bg"]), img, max(0.0, fade))
    return img


def find_ffmpeg() -> Optional[str]:
    """ffmpeg hệ thống, biến môi trường IRS_FFMPEG, hoặc gói tùy chọn imageio-ffmpeg."""
    env = os.environ.get("IRS_FFMPEG", "").strip()
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore[import-not-found]
        return str(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        return None


def render_video(board: dict[str, Any], out_path: Path, fps: int = 24,
                 size: tuple[int, int] = (1280, 720),
                 progress_cb: Optional[Callable[[int, int], None]] = None,
                 cancel_event: Optional[threading.Event] = None) -> Path:
    """Render MP4 H.264 (+ track lặng AAC cho tương thích trình phát). Cần ffmpeg."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise VideoRenderError(
            "Máy chưa có ffmpeg để đóng MP4. Cài ffmpeg hoặc `pip install imageio-ffmpeg`, "
            "hoặc dùng bản GIF dự phòng.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total_frames = max(1, int(round(board["duration"] * fps)))
    cmd = [ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
           "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    try:
        assert proc.stdin is not None
        for frame in range(total_frames):
            if cancel_event is not None and cancel_event.is_set():
                proc.kill()
                raise VideoRenderError("Đã dừng render video theo yêu cầu.")
            img = render_frame(board, frame / fps, size)
            proc.stdin.write(img.tobytes())
            if progress_cb and (frame % fps == 0 or frame == total_frames - 1):
                progress_cb(frame + 1, total_frames)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.wait(timeout=120) != 0:
            raise VideoRenderError(f"ffmpeg đóng MP4 thất bại: {err[-400:]}")
    except BrokenPipeError as exc:
        raise VideoRenderError("ffmpeg ngắt giữa chừng khi render video.") from exc
    return out_path


def render_gif(board: dict[str, Any], out_path: Path, fps: int = 10,
               size: tuple[int, int] = (640, 360),
               progress_cb: Optional[Callable[[int, int], None]] = None,
               cancel_event: Optional[threading.Event] = None) -> Path:
    """Dự phòng không cần ffmpeg: GIF động (nhẹ hơn MP4 về tương thích, nặng hơn về dung lượng)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total = max(1, int(round(board["duration"] * fps)))
    frames = []
    for i in range(total):
        if cancel_event is not None and cancel_event.is_set():
            raise VideoRenderError("Đã dừng render video theo yêu cầu.")
        frames.append(render_frame(board, i / fps, size).convert("P", palette=Image.ADAPTIVE))
        if progress_cb and i % fps == 0:
            progress_cb(i + 1, total)
    frames[0].save(out_path, save_all=True, append_images=frames[1:],
                   duration=int(1000 / fps), loop=0, optimize=True)
    return out_path


def render_poster(board: dict[str, Any], out_path: Path,
                  size: tuple[int, int] = (1280, 720)) -> Path:
    """Ảnh bìa: khung giữa cảnh sim3d đầu tiên (hoặc cảnh 2) đã ổn định."""
    starts, acc = [], 0.0
    for sc in board["scenes"]:
        starts.append(acc)
        acc += sc["duration"]
    pick = next((i for i, sc in enumerate(board["scenes"]) if sc["kind"] == "sim3d"),
                min(1, len(board["scenes"]) - 1))
    t = starts[pick] + board["scenes"][pick]["duration"] * 0.6
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    render_frame(board, t, size).save(out_path)
    return out_path
