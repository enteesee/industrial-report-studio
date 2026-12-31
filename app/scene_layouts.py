"""Generator scene trưởng thành cho MỌI layout — một nguồn dựng duy nhất cho Live View + PNG + PPTX.

Khôi phục & nâng cấp đầy đủ 6 ngôn ngữ thiết kế (Editorial · Data Journalism ·
Swiss · Blueprint · Glass · Duotone), thực thi cầu nối `visual_intent` của Qwen,
hỗ trợ bảng màu RAG thích ứng sáng/tối, bảng tỉ lệ cột tự ngắt dòng, biểu đồ
khớp trục chuẩn và bố cục dọc native cho A4 dọc / khổ đứng.
"""
from __future__ import annotations

import math
import re
from typing import Any

from app.graphics import (
    CANVAS_W,
    PT_TO_PX,
    _color,
    _draw_theme_chrome,
    _fmt_num,
    _footer,
    _font,
    _gen_cover,
    _gen_process,
    _gen_system,
    _gen_timeline,
    _header,
    _lang,
    _on_color,
    _p,
    _rag_palette,
    _theme_radius,
    wrap_text_lines,
)

X, W, BOT = 72.0, 1456.0, 830.0
RAG_LABEL = {"green": "ĐẠT", "amber": "CẢNH BÁO", "red": "NGUY CƠ"}


def _rag(v: Any) -> str:
    s = str(v or "amber").strip().lower()
    if s in ("green", "đạt", "đạt chuẩn", "pass", "ok", "thấp"):
        return "green"
    if s in ("red", "nguy cơ", "không đạt", "fail", "critical", "cao"):
        return "red"
    return "amber"


def _txt(prims: list, x: float, y: float, w: float, h: float, text: Any, size: float = 15, **kw: Any) -> None:
    prims.append(_p("text", x, y, w, h, text=str(text or ""), font_size=size, **kw))


def _card(prims: list, theme: dict, x: float, y: float, w: float, h: float,
          fill: str = "$surface", line: str = "$border", line_width: float = 1.1) -> None:
    lang = _lang(theme)
    rad = _theme_radius(theme, 8.0)
    alpha = 0.80 if (lang == "glass" and fill in ("$surface", "$surface_alt")) else 1.0
    ptype = "rect" if rad <= 0.5 else "round_rect"
    prims.append(_p(ptype, x, y, w, h, fill=fill, line=line, line_width=line_width, radius=rad, alpha=alpha))


def _bullets(prims: list, items: Any, x: float, y: float, w: float, h: float,
             size: float = 15.5, max_items: int = 6, color: str = "$text") -> None:
    clean = [str(i).strip() for i in (items or []) if str(i).strip()][:max_items]
    if not clean:
        return
    row = h / len(clean)
    for i, item in enumerate(clean):
        cy = y + i * row
        prims.append(_p("rect", x, cy + 10, 8, 8, fill="$accent"))
        _txt(prims, x + 22, cy, w - 22, max(28.0, row - 6), item, size, color=color, line_spacing=1.20)


def _numbered_insights(prims: list, theme: dict, items: Any, x: float, y: float, w: float, h: float,
                       max_items: int = 5, size: float = 14.5) -> None:
    """Dải nhận định kiểu tư vấn (01, 02, 03...) có đường kẻ mảnh ngăn hàng — thay thế 3 chấm tròn thưa."""
    clean = [str(i).strip() for i in (items or []) if str(i).strip()][:max_items]
    if not clean:
        return
    row = h / len(clean)
    if theme.get("quiet"):
        row = min(row, 104.0)  # ghi chú xếp liền từ trên, không giãn đều theo chiều cao
    for i, item in enumerate(clean):
        cy = y + i * row
        _txt(prims, x, cy + 4, 38, 30, f"{i + 1:02d}", 13, bold=True, color="$accent", font="Consolas")
        _txt(prims, x + 44, cy + 2, w - 46, max(36.0, row - 10), item, size, color="$text", line_spacing=1.22)
        if i < len(clean) - 1:
            prims.append(_p("line", x, cy + row - 4, w, 1,
                            points=[[x, cy + row - 4], [x + w, cy + row - 4]],
                            line="$border", line_width=0.9, alpha=0.65))


def _chip(prims: list, theme: dict, x: float, y: float, rag: Any, label: str = "", w: float = 118.0) -> None:
    r = _rag(rag)
    fg_map, bg_map, bd_map = _rag_palette(theme)
    rad = 0.0 if _lang(theme) == "swiss" else 13.0
    ptype = "rect" if rad <= 0.5 else "round_rect"
    prims.append(_p(ptype, x, y, w, 28, fill=bg_map[r], line=bd_map[r], line_width=0.9, radius=rad))
    _txt(prims, x + 4, y + 3, w - 8, 22, str(label or RAG_LABEL[r]).upper(),
         10.5, bold=True, color=fg_map[r], align="center", valign="middle", font="Consolas")


def _base(slide: dict, theme: dict, kicker: str, *, show_conclusion: bool = True) -> tuple[list[dict], float]:
    prims: list[dict] = []
    top_y = _header(prims, slide, theme, kicker, show_conclusion=show_conclusion)
    return prims, top_y


def _fit_value_font(val_text: str, font_name: str, max_w: float, start_pt: float = 46.0, min_pt: float = 24.0) -> float:
    """Tính cỡ chữ tối ưu cho số KPI để 100% nằm gọn 1 dòng — không bao giờ gãy xuống đè delta."""
    pt = start_pt
    while pt > min_pt:
        if len(wrap_text_lines(val_text, font_name, True, pt, max_w)) <= 1:
            return pt
        pt -= 2.5
    return min_pt


def _section(slide: dict, theme: dict) -> list[dict]:
    """Chuyển phần số lớn theo ngôn ngữ theme: dải mực trái sạch, số khổng lồ, không vòng tròn cắt ngang chữ."""
    prims: list[dict] = []
    lang = _lang(theme)
    light = bool(theme.get("is_light", True))
    num = int(slide.get("section_number") or 1)
    if lang == "swiss":
        panel_fill = _color("$accent", theme)
    elif lang == "duotone":
        panel_fill = _color("$accent2", theme)
    elif light:
        panel_fill = "#14181F"
    else:
        panel_fill = _color("$surface_alt", theme)
    on_panel = _on_color(panel_fill)
    accent_hex = _color("$accent", theme)
    kicker_on_panel = accent_hex if (lang != "swiss" and contrast_ratio_safe(accent_hex, panel_fill) >= 4.5) else on_panel

    prims.append(_p("rect", 0, 0, 520, 900, fill=panel_fill, bleed=True))
    if lang != "swiss":
        prims.append(_p("rect", 0, 740, 520, 160, fill="$accent", bleed=True))
    prims.append(_p("text", 72, 118, 380, 34, text="PHẦN CHUYỂN TIẾP", font="Consolas",
                    font_size=13.5, bold=True, color=kicker_on_panel))
    prims.append(_p("text", 64, 166, 400, 250, text=f"{num:02d}", font_size=178,
                    bold=True, color=on_panel, line_spacing=0.95))
    prims.append(_p("line", 72, 444, 220, 2, points=[[72, 444], [292, 444]], line=on_panel, line_width=2.0, alpha=0.55))
    if slide.get("conclusion"):
        prims.append(_p("text", 72, 474, 388, 220,
                        text=str(slide["conclusion"]), font_size=16.5,
                        color=on_panel, line_spacing=1.32))
    prims.append(_p("rect", 600, 124, 72, 8, fill="$accent"))
    title = str(slide.get("title") or "")
    t_font = _font(theme.get("title_font_family") or theme.get("font_family"))[0]
    tsize = 44 if len(title) <= 48 else (38 if len(title) <= 72 else 33)
    prims.append(_p("text", 600, 156, 880, 220, text=title, font_size=tsize, bold=True,
                    color="$text", line_spacing=1.10, font=t_font))
    items = [str(i) for i in (slide.get("bullets") or []) if str(i).strip()][:4]
    y = 432.0
    for i, item in enumerate(items):
        _txt(prims, 600, y, 86, 56, f"{num}.{i + 1}", 17, bold=True,
             color="$accent", font="Consolas", valign="middle")
        _txt(prims, 698, y, 782, 68, item, 19.5, bold=True, color="$text",
             line_spacing=1.20, valign="middle")
        if i < len(items) - 1:
            prims.append(_p("line", 600, y + 78, 880, 1.2,
                            points=[[600, y + 78], [1480, y + 78]],
                            line="$border", line_width=1.1))
        y += 94.0
    return prims


def contrast_ratio_safe(a: str, b: str) -> float:
    from app.graphics import contrast_ratio
    try:
        return contrast_ratio(a, b)
    except Exception:
        return 1.0


def _agenda(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Mục lục & cấu trúc báo cáo")
    items = [str(i).strip() for i in (slide.get("bullets") or []) if str(i).strip()][:5]
    if not items:
        items = ["Bối cảnh & mục tiêu", "Phân tích dữ liệu trọng tâm", "Phương án kỹ thuật", "Quyết định & mốc thực hiện"]
    intent = slide.get("visual_intent") if isinstance(slide.get("visual_intent"), dict) else {}
    use_grid = (str(slide.get("variant") or "") == "numbered_grid"
                or intent.get("block_relation") == "grid_metrics")
    avail_h = BOT - top_y
    if not use_grid:
        # Editorial typographic rows: số chương khổ lớn + vạch accent dọc, không bọc hộp thừa
        prims.append(_p("rect", X, top_y, 8, avail_h, fill="$accent"))
        row = avail_h / len(items)
        for i, item in enumerate(items):
            y = top_y + i * row
            _txt(prims, X + 40, y + 6, 136, row - 12, f"{i + 1:02d}", 42, bold=True,
                 color="$accent", font="Consolas", valign="middle")
            _txt(prims, X + 196, y + 6, W - 220, row - 12, item, 20.5, bold=True,
                 color="$text", line_spacing=1.22, valign="middle")
            if i < len(items) - 1:
                prims.append(_p("line", X + 40, y + row, W - 40, 1.2,
                                points=[[X + 40, y + row], [X + W, y + row]],
                                line="$border", line_width=1.1))
        return prims

    n = len(items)
    cols = 2 if n > 3 else n
    rows = math.ceil(n / cols)
    gw = (W - 26 * (cols - 1)) / cols
    gh = (avail_h - 22 * (rows - 1)) / rows
    on_acc = _on_color(_color("$accent", theme))
    for i, item in enumerate(items):
        r, c = divmod(i, cols)
        x, y = X + c * (gw + 26), top_y + r * (gh + 22)
        _card(prims, theme, x, y, gw, gh)
        prims.append(_p("rect", x, y, 8, gh, fill="$accent"))
        prims.append(_p("ellipse", x + 28, y + (gh - 58) / 2, 58, 58, fill="$accent"))
        _txt(prims, x + 28, y + (gh - 36) / 2, 58, 36, f"{i + 1:02d}", 20, bold=True,
             color=on_acc, align="center", valign="middle", font="Consolas")
        _txt(prims, x + 108, y + 20, gw - 132, gh - 40, item, 17.5, bold=True,
             color="$text", line_spacing=1.22, valign="middle")
    return prims


def _draw_sparkline_or_progress(prims: list, theme: dict, k: dict, x: float, y: float, w: float,
                                bar_color: str, rag_color: str) -> None:
    """Vẽ sparkline mượt (khi có chuỗi lịch sử) hoặc thanh tiến độ — KHÔNG bao giờ ẩn sparkline vì có reason!"""
    spark = [float(v) for v in (k.get("sparkline") or []) if isinstance(v, (int, float))]
    if len(spark) >= 2:
        lo, hi = min(spark), max(spark)
        bw = w / len(spark)
        base_y = y + 42.0
        for j, v in enumerate(spark):
            bh = 10.0 + 30.0 * ((v - lo) / (hi - lo) if hi > lo else 0.55)
            prims.append(_p("rect", x + j * bw + 2, base_y - bh, max(4.0, bw - 5), bh,
                            fill=bar_color, alpha=0.32 + 0.68 * (j + 1) / len(spark)))
        return
    prog = k.get("progress")
    if isinstance(prog, (int, float)):
        rad = 0.0 if _lang(theme) == "swiss" else 6.0
        prims.append(_p("round_rect", x, y + 16, w, 12, fill="$surface_alt", radius=rad))
        prims.append(_p("round_rect", x, y + 16, max(12.0, w * min(100.0, max(4.0, float(prog))) / 100.0), 12,
                        fill=rag_color, radius=rad))


def _kpi(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "KPI điều hành")
    kpis = [k for k in (slide.get("kpis") or []) if isinstance(k, dict)][:4]
    if not kpis:
        _bullets(prims, slide.get("bullets"), X, top_y + 12, W, BOT - top_y - 24, 18)
        return prims

    lang = _lang(theme)
    rag_fg, _, _ = _rag_palette(theme)
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    bullets = [str(b).strip() for b in (slide.get("bullets") or []) if str(b).strip()]
    strip_h = 92.0 if bullets else 0.0
    area_h = BOT - top_y - (strip_h + 18.0 if bullets else 0.0)
    intent = slide.get("visual_intent") if isinstance(slide.get("visual_intent"), dict) else {}
    use_hero_split = (
        len(kpis) >= 3
        and (str(slide.get("variant") or "") in ("hero_split", "hero_stat_3")
             or intent.get("focal") == "hero_number")
    )
    body_font = _font(theme.get("font_family"))[0]

    if use_hero_split:
        # Bố cục Hero Split: KPI #1 làm khối tiêu điểm lớn 42% trái, các KPI còn lại xếp gọn 58% phải
        hero_w = W * 0.41
        right_x = X + hero_w + 26.0
        right_w = W - hero_w - 26.0
        k0 = kpis[0]
        r0 = _rag(k0.get("rag"))
        _card(prims, theme, X, top_y, hero_w, area_h, fill="$surface")
        prims.append(_p("rect", X, top_y, hero_w, 10, fill=rag_fg[r0]))
        _txt(prims, X + 28, top_y + 28, hero_w - 176, 48, str(k0.get("label") or "KPI CHỦ LỰC"), 16, bold=True, color="$muted")
        _chip(prims, theme, X + hero_w - 144, top_y + 26, r0)
        val0 = f"{k0.get('value', '—')} {k0.get('unit', '')}".strip()
        vsize0 = _fit_value_font(val0, body_font, hero_w - 60, start_pt=56.0, min_pt=30.0)
        _txt(prims, X + 28, top_y + 92, hero_w - 56, 100, val0, vsize0, bold=True, color="$text", valign="middle")
        if k0.get("delta"):
            _txt(prims, X + 28, top_y + 200, hero_w - 56, 36, str(k0["delta"]), 15, bold=True, color=rag_fg[r0], font="Consolas")
        if k0.get("target"):
            _txt(prims, X + 28, top_y + 238, hero_w - 56, 34, str(k0["target"]), 13.5, color="$muted")
        _draw_sparkline_or_progress(prims, theme, k0, X + 28, top_y + 286, hero_w - 56, palette[0], rag_fg[r0])
        if k0.get("reason"):
            prims.append(_p("line", X + 28, top_y + area_h - 92, hero_w - 56, 1,
                            points=[[X + 28, top_y + area_h - 92], [X + hero_w - 28, top_y + area_h - 92]],
                            line="$border", line_width=0.9, alpha=0.7))
            _txt(prims, X + 28, top_y + area_h - 82, hero_w - 56, 70, str(k0["reason"]), 13.5, color="$muted", line_spacing=1.22)

        rest = kpis[1:]
        row_gap = 16.0
        rh = (area_h - row_gap * (len(rest) - 1)) / len(rest)
        for idx_r, kr in enumerate(rest):
            ry = top_y + idx_r * (rh + row_gap)
            rr = _rag(kr.get("rag"))
            _card(prims, theme, right_x, ry, right_w, rh, fill="$surface")
            prims.append(_p("rect", right_x, ry, 8, rh, fill=rag_fg[rr]))
            _txt(prims, right_x + 26, ry + 14, right_w - 170, 32, str(kr.get("label") or "KPI"), 14.5, bold=True, color="$muted")
            _chip(prims, theme, right_x + right_w - 138, ry + 12, rr)
            val_r = f"{kr.get('value', '—')} {kr.get('unit', '')}".strip()
            vsize_r = _fit_value_font(val_r, body_font, 290.0, start_pt=36.0, min_pt=22.0)
            _txt(prims, right_x + 26, ry + 48, 300, 56, val_r, vsize_r, bold=True, color="$text", valign="middle")
            meta_txt = " · ".join(x for x in (str(kr.get("delta") or ""), str(kr.get("target") or "")) if x)
            if meta_txt:
                _txt(prims, right_x + 340, ry + 52, right_w - 364, 34, meta_txt, 13, bold=True, color=rag_fg[rr], font="Consolas")
            if kr.get("reason"):
                _txt(prims, right_x + 340, ry + 86, right_w - 364, max(32.0, rh - 96), str(kr["reason"]), 12.5, color="$muted", line_spacing=1.18)
    else:
        if theme.get("quiet"):
            tall = any(k.get("reason") or k.get("sparkline") for k in kpis)
            area_h = min(area_h, 380.0 if tall else 290.0)
        n = len(kpis)
        gap = 22.0
        cw = (W - gap * (n - 1)) / n
        for i, k in enumerate(kpis):
            x = X + i * (cw + gap)
            r = _rag(k.get("rag"))
            # Editorial / Swiss: cột thoáng typographic có hairline ngăn cột; Glass / Blueprint / Data / Duotone: thẻ hệ thống
            if lang == "editorial":
                prims.append(_p("rect", x, top_y, cw, 6, fill=rag_fg[r]))
                if i:
                    prims.append(_p("line", x - gap / 2, top_y + 18, 1.2, area_h - 18,
                                    points=[[x - gap / 2, top_y + 18], [x - gap / 2, top_y + area_h]],
                                    line="$border", line_width=1.0))
            else:
                _card(prims, theme, x, top_y, cw, area_h, fill="$surface")
                prims.append(_p("rect", x, top_y, cw, 7, fill=rag_fg[r]))

            pad = 22.0
            _txt(prims, x + pad, top_y + 22, cw - 148, 52, str(k.get("label") or "KPI"), 14.5, bold=True, color="$muted", line_spacing=1.16)
            _chip(prims, theme, x + cw - 126, top_y + 22, r, w=110.0)

            val = f"{k.get('value', '—')} {k.get('unit', '')}".strip()
            vsize = _fit_value_font(val, body_font, cw - 2 * pad - 6, start_pt=46.0, min_pt=24.0)
            _txt(prims, x + pad, top_y + 88, cw - 2 * pad, 82, val, vsize, bold=True, color="$text", valign="middle")

            y_meta = top_y + 178.0
            if k.get("delta"):
                _txt(prims, x + pad, y_meta, cw - 2 * pad, 34, str(k["delta"]), 13.5, bold=True, color=rag_fg[r], font="Consolas")
                y_meta += 36.0
            if k.get("target"):
                _txt(prims, x + pad, y_meta, cw - 2 * pad, 32, str(k["target"]), 13.0, color="$muted")
                y_meta += 36.0

            # Luôn hiển thị sparkline/progress ở vùng giữa + nguyên nhân (reason) tách biệt gọn phía đáy!
            spark_y = max(y_meta + 6.0, top_y + area_h - (140.0 if k.get("reason") else 64.0))
            _draw_sparkline_or_progress(prims, theme, k, x + pad, spark_y, cw - 2 * pad, palette[i % len(palette)], rag_fg[r])

            if k.get("reason"):
                prims.append(_p("line", x + pad, top_y + area_h - 86, cw - 2 * pad, 1,
                                points=[[x + pad, top_y + area_h - 86], [x + cw - pad, top_y + area_h - 86]],
                                line="$border", line_width=0.9, alpha=0.65))
                _txt(prims, x + pad, top_y + area_h - 76, cw - 2 * pad, 68, str(k["reason"]), 12.5, color="$muted", line_spacing=1.20)

    if bullets:
        sy = top_y + area_h + 18.0
        _card(prims, theme, X, sy, W, strip_h, fill="$surface_alt")
        prims.append(_p("rect", X, sy, 8, strip_h, fill="$accent"))
        _bullets(prims, bullets, X + 28, sy + 12, W - 52, strip_h - 20, 14.2, max_items=2)
    return prims


def _chart(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Biểu đồ & nhận định")
    chart = slide.get("chart") if isinstance(slide.get("chart"), dict) else {}
    cats = [str(c) for c in (chart.get("categories") or [])][:8]
    series = [s for s in (chart.get("series") or []) if isinstance(s, dict)][:4]
    bullets = [str(b).strip() for b in (slide.get("bullets") or []) if str(b).strip()]
    intent = slide.get("visual_intent") if isinstance(slide.get("visual_intent"), dict) else {}
    focus_full = (not bullets) or str(slide.get("variant") or "") == "focus_chart" or intent.get("block_relation") == "single_focus"
    avail_h = BOT - top_y
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    ctype = str(chart.get("type") or "column").lower()

    if focus_full:
        strip_h = 84.0 if bullets else 0.0
        ch_h = avail_h - (strip_h + 16.0 if bullets else 0.0)
        chart_w = W
    else:
        ch_h = avail_h
        chart_w = 950.0

    _card(prims, theme, X, top_y, chart_w, ch_h, fill="$surface")
    has_target = isinstance(chart.get("target_value"), (int, float))
    title_w_ch = chart_w - (296.0 if has_target else 52.0)
    _txt(prims, X + 26, top_y + 18, title_w_ch, 34, str(chart.get("title") or (series[0].get("name") if series else "") or ""), 16.5, bold=True, color="$text")
    if has_target:
        t_lbl = str(chart.get("target_label") or f"Mục tiêu {_fmt_num(float(chart['target_value']))}")
        rad_t = 0.0 if _lang(theme) == "swiss" else 8.0
        prims.append(_p("round_rect", X + chart_w - 252, top_y + 16, 228, 32,
                        fill="$surface_alt", line="$accent", line_width=1.2, radius=rad_t))
        _txt(prims, X + chart_w - 246, top_y + 19, 216, 26, t_lbl[:24], 11.5, bold=True,
             color="$accent", font="Consolas", align="center", valign="middle")
    plot_top = top_y + 56.0
    if chart.get("annotation"):
        prims.append(_p("rect", X + 26, plot_top, 5, 30, fill="$accent"))
        _txt(prims, X + 40, plot_top, chart_w - 66, 34, str(chart["annotation"]), 13.0, bold=True, color="$accent", valign="middle")
        plot_top += 42.0

    chart_payload: dict[str, Any] = {
        "type": ctype,
        "categories": cats,
        "series": [{"name": str(sr.get("name") or f"Chuỗi {i + 1}"),
                    "values": [float(v or 0) for v in (sr.get("values") or [])]}
                   for i, sr in enumerate(series)],
        "palette": palette,
        "unit": str(chart.get("unit") or ""),
    }
    if isinstance(chart.get("highlight_indices"), list):
        chart_payload["highlight_indices"] = [int(i) for i in chart["highlight_indices"] if isinstance(i, (int, float))]
    if isinstance(chart.get("target_value"), (int, float)):
        chart_payload["target_value"] = float(chart["target_value"])
        chart_payload["target_label"] = str(chart.get("target_label") or f"Mục tiêu {_fmt_num(float(chart['target_value']))}")
    prims.append(_p("chart", X + 18, plot_top, chart_w - 36, (top_y + ch_h) - plot_top - 14, chart=chart_payload))

    if bullets:
        if focus_full:
            sy = top_y + ch_h + 16.0
            _card(prims, theme, X, sy, W, strip_h, fill="$surface_alt")
            prims.append(_p("rect", X, sy, 8, strip_h, fill="$accent"))
            _bullets(prims, bullets, X + 28, sy + 10, W - 52, strip_h - 16, 14.0, max_items=2)
        else:
            bx = X + chart_w + 26.0
            bw = W - chart_w - 26.0
            lang = _lang(theme)
            if lang == "editorial":
                prims.append(_p("line", bx, top_y, 2, ch_h, points=[[bx, top_y], [bx, top_y + ch_h]], line="$border", line_width=1.4))
                prims.append(_p("rect", bx, top_y, 6, 42, fill="$accent"))
                _txt(prims, bx + 22, top_y + 8, bw - 30, 32, "NHẬN ĐỊNH & HÀNH ĐỘNG", 13.5, bold=True, color="$accent", font="Consolas")
                _numbered_insights(prims, theme, bullets, bx + 22, top_y + 58, bw - 26, ch_h - 70, max_items=5, size=14.2)
            else:
                _card(prims, theme, bx, top_y, bw, ch_h, fill="$surface_alt")
                prims.append(_p("rect", bx, top_y, bw, 6, fill="$accent"))
                _txt(prims, bx + 22, top_y + 20, bw - 44, 32, "NHẬN ĐỊNH & HÀNH ĐỘNG", 13.5, bold=True, color="$accent", font="Consolas")
                _numbered_insights(prims, theme, bullets, bx + 22, top_y + 66, bw - 44, ch_h - 82, max_items=5, size=14.2)
    return prims


def _table_grid(prims: list, headers: list, rows: list, x: float, y: float, w: float, h: float,
                highlight=(), highlight_tone: str = "") -> None:
    headers = [str(v) for v in headers][:8]
    rows = [[str(c) for c in r] for r in rows][:8]
    if headers:
        prims.append(_p("table", x, y, w, h, headers=headers, rows=rows,
                        highlight_rows=sorted(highlight), highlight_tone=highlight_tone))


def _table(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Bảng số liệu")
    table = slide.get("table") if isinstance(slide.get("table"), dict) else {}
    bullets = [str(b).strip() for b in (slide.get("bullets") or []) if str(b).strip()]
    avail_h = BOT - top_y
    rows_n = len(table.get("rows") or [])
    est_tbl_h = min(avail_h - (104.0 if bullets else 0.0), max(210.0, (rows_n + 1) * 60.0 + 18.0))
    # Chống khoảng trắng chết dưới bảng gọn: tính chiều cao strip sát với số bullet thật!
    strip_h = max(92.0, min(148.0, 56.0 + len(bullets) * 42.0)) if bullets else 0.0
    th = avail_h - (strip_h + 20.0 if bullets else 0.0)
    _table_grid(prims, table.get("headers") or [], table.get("rows") or [], X, top_y, W, th,
                highlight=set(table.get("highlight_rows") or []),
                highlight_tone=str(table.get("highlight_tone") or ""))
    if bullets:
        sy = min(BOT - strip_h, top_y + est_tbl_h + 28.0)
        sh = min(strip_h + 16.0, max(86.0, BOT - sy))
        _card(prims, theme, X, sy, W, sh, fill="$surface_alt")
        prims.append(_p("rect", X, sy, 8, sh, fill="$accent"))
        _txt(prims, X + 28, sy + 12, 220, 26, "NHẬN ĐỊNH TỪ BẢNG", 11.5, bold=True, color="$accent", font="Consolas")
        _bullets(prims, bullets, X + 28, sy + 42, W - 52, sh - 50, 14.5, max_items=3)
    return prims


def _two_col(slide: dict, theme: dict, kicker: str = "Phân tích hai cột") -> list[dict]:
    prims, top_y = _base(slide, theme, kicker)
    avail_h = BOT - top_y
    intent = slide.get("visual_intent") if isinstance(slide.get("visual_intent"), dict) else {}
    var = str(slide.get("variant") or "").lower()
    is_cmp = kicker == "So sánh"
    is_sym = (var in ("symmetric", "balanced_50_50") or intent.get("block_relation") == "symmetric_compare" or is_cmp)
    widths = [(W - 28.0) / 2] * 2 if is_sym else [W * 0.57 - 14.0, W * 0.43 - 14.0]
    xs = [X, X + widths[0] + 28.0]

    left_items = list(slide.get("left_bullets") or [])
    right_items = list(slide.get("right_bullets") or [])
    if not left_items and not right_items and slide.get("bullets"):
        all_b = [str(b).strip() for b in slide["bullets"] if str(b).strip()]
        mid = max(1, (len(all_b) + 1) // 2)
        left_items, right_items = all_b[:mid], all_b[mid:]

    left_t = str(slide.get("left_title") or ("Hiện trạng / Baseline" if is_cmp else "Phân tích trọng tâm"))
    right_t = str(slide.get("right_title") or ("Đề xuất / Sau cải tiến" if is_cmp else "Tác động & giải pháp"))
    lang = _lang(theme)

    for i, (title, items) in enumerate([(left_t, left_items), (right_t, right_items)]):
        x, cw = xs[i], widths[i]
        # So sánh A vs B: cột trái trung tính (Baseline), cột phải nổi bật bằng accent (Đề xuất)
        accent_tok = ("$muted" if i == 0 else "$accent") if is_cmp else ("$accent" if i == 0 else "$accent2")
        if is_cmp:
            card_fill = "$surface_alt" if i == 0 else "$surface"
            bdr_tok = "$border" if i == 0 else "$accent"
            _card(prims, theme, x, top_y, cw, avail_h, fill=card_fill, line=bdr_tok, line_width=1.0 if i == 0 else 1.8)
            prims.append(_p("rect", x, top_y, cw, 62, fill=accent_tok if i == 1 else "$border", alpha=1.0 if i == 1 else 0.35))
            hdr_fg = _on_color(_color("$accent", theme)) if i == 1 else "$text"
            tag_s = "PHƯƠNG ÁN ĐỀ XUẤT" if i == 1 else "HIỆN TRẠNG / BASELINE"
            _txt(prims, x + 26, top_y + 8, cw - 52, 20, tag_s, 9.8, bold=True, color=hdr_fg, font="Consolas")
            _txt(prims, x + 26, top_y + 28, cw - 52, 28, title, 16.5, bold=True, color=hdr_fg)
            _numbered_insights(prims, theme, items, x + 26, top_y + 80, cw - 52, avail_h - 96, max_items=5, size=15.0)
        elif lang == "editorial":
            prims.append(_p("rect", x, top_y, cw, 6, fill=accent_tok))
            if i == 1:
                prims.append(_p("line", x - 14, top_y + 12, 1.2, avail_h - 12,
                                points=[[x - 14, top_y + 12], [x - 14, top_y + avail_h]],
                                line="$border", line_width=1.0))
            _txt(prims, x + 8, top_y + 22, cw - 16, 62, title, 20, bold=True, color="$text", line_spacing=1.16)
            _numbered_insights(prims, theme, items, x + 8, top_y + 98, cw - 16, avail_h - 108, max_items=5, size=15.5)
        else:
            _card(prims, theme, x, top_y, cw, avail_h, fill="$surface")
            prims.append(_p("rect", x, top_y, cw, 8, fill=accent_tok))
            _txt(prims, x + 28, top_y + 24, cw - 56, 64, title, 19.5, bold=True, color="$text", line_spacing=1.16)
            prims.append(_p("line", x + 28, top_y + 94, cw - 56, 1,
                            points=[[x + 28, top_y + 94], [x + cw - 28, top_y + 94]],
                            line="$border", line_width=0.9, alpha=0.7))
            _numbered_insights(prims, theme, items, x + 28, top_y + 112, cw - 56, avail_h - 128, max_items=5, size=15.2)
    return prims


def _risk(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Rủi ro & hành động")
    rag_fg, _, _ = _rag_palette(theme)
    risks = [r for r in (slide.get("risks") or []) if isinstance(r, dict)][:6]
    headers = ["Rủi ro", "Tác động", "Mức", "Hành động", "Chủ trì", "Hạn"]
    rows = [[r.get("risk", ""), r.get("impact", ""), RAG_LABEL[_rag(r.get("rag"))],
             r.get("action", ""), r.get("owner", ""), r.get("deadline", "")] for r in risks]
    counts = {k: sum(1 for r in risks if _rag(r.get("rag")) == k) for k in ("red", "amber", "green")}
    labels = {"red": "NGUY CƠ", "amber": "CẢNH BÁO", "green": "ĐẠT"}
    cw = (W - 44.0) / 3
    for i, k in enumerate(("red", "amber", "green")):
        x = X + i * (cw + 22.0)
        _card(prims, theme, x, top_y, cw, 64, fill="$surface")
        prims.append(_p("rect", x, top_y, 8, 64, fill=rag_fg[k]))
        prims.append(_p("ellipse", x + 24, top_y + 17, 30, 30, fill=rag_fg[k]))
        _txt(prims, x + 68, top_y + 10, cw - 86, 44, f"{counts[k]} · {labels[k]}", 16.5,
             bold=True, color="$text", valign="middle")
    bullets = [str(b).strip() for b in (slide.get("bullets") or []) if str(b).strip()]
    tbl_y = top_y + 82.0
    tbl_max_h = min(380.0, (BOT - (86.0 if bullets else 0.0)) - tbl_y)
    _table_grid(prims, headers, rows, X, tbl_y, W, tbl_max_h,
                highlight={i for i, r in enumerate(risks) if _rag(r.get("rag")) == "red"})
    if bullets:
        sy = BOT - 72.0
        _card(prims, theme, X, sy, W, 72, fill="$surface_alt")
        prims.append(_p("rect", X, sy, 8, 72, fill="$accent"))
        _txt(prims, X + 28, sy + 10, 166, 52, "KIỂM SOÁT", 13, bold=True, color="$accent", valign="middle", font="Consolas")
        _txt(prims, X + 204, sy + 10, W - 228, 52, " · ".join(bullets[:2]),
             14.0, color="$text", valign="middle", line_spacing=1.2)
    return prims


def _code(slide: dict, theme: dict) -> list[dict]:
    """Slide mã nguồn trưởng thành: thanh số dòng, tô sáng dòng trọng tâm (`highlight_lines`),
    nhãn ngôn ngữ/số dòng và cột phân tích tham số lồng ghép AutoShape PowerPoint chuẩn."""
    prims, top_y = _base(slide, theme, "Hướng dẫn & mã nguồn")
    avail_h = BOT - top_y
    block = slide.get("code_block") if isinstance(slide.get("code_block"), dict) else {}
    code = str(block.get("code") or slide.get("code") or "")
    lines = code.splitlines()[:18]
    hl_lines = {int(n) for n in (block.get("highlight_lines") or slide.get("highlight_lines") or [])
                if isinstance(n, (int, float)) and 1 <= int(n) <= len(lines)}
    cw = 928.0
    rad = _theme_radius(theme, 10.0)
    prims.append(_p("round_rect" if rad > 0.5 else "rect", X, top_y, cw, avail_h,
                    fill="#0F172A", line="#334155", line_width=1.2, radius=rad))
    prims.append(_p("rect", X, top_y, cw, 46, fill="#1E293B"))
    prims.append(_p("rect", X, top_y, cw, 4, fill="$accent"))
    fname = str(block.get("filename") or "module.py")
    lang_tag = str(block.get("language") or "CODE").upper()
    _txt(prims, X + 22, top_y + 10, cw - 220, 28, fname, 13.0, bold=True, color="#F8FAFC", font="Consolas", valign="middle")
    # Badge ngôn ngữ + số dòng góc phải header
    prims.append(_p("round_rect", X + cw - 196, top_y + 11, 92, 24, fill="#334155", radius=6))
    _txt(prims, X + cw - 194, top_y + 12, 88, 22, lang_tag[:10], 10.2, bold=True, color="#38BDF8",
         font="Consolas", align="center", valign="middle")
    prims.append(_p("round_rect", X + cw - 94, top_y + 11, 74, 24, fill="#1E293B", line="#475569", line_width=0.8, radius=6))
    _txt(prims, X + cw - 92, top_y + 12, 70, 22, f"{len(lines)} dòng", 9.8, bold=True, color="#94A3B8",
         font="Consolas", align="center", valign="middle")

    # Cột số dòng (gutter) + từng dòng code neo tọa độ y tuyệt đối (KHÔNG bao giờ lệch dải highlight giữa Live View và PPTX/LibreOffice!)
    gutter_w = 54.0
    code_y0 = top_y + 58.0
    code_h = avail_h - 70.0
    n_lines = max(1, len(lines))
    row_h = min(34.0, max(22.0, code_h / max(n_lines, 10)))
    c_pt = 13.0 if row_h >= 29.0 else (12.0 if row_h >= 25.0 else 11.0)
    prims.append(_p("rect", X + 2, top_y + 46, gutter_w, avail_h - 48, fill="#131C2E"))
    prims.append(_p("line", X + gutter_w + 2, top_y + 46, 1, avail_h - 48,
                    points=[[X + gutter_w + 2, top_y + 46], [X + gutter_w + 2, top_y + avail_h - 2]],
                    line="#334155", line_width=0.9))
    for idx_l, raw_ln in enumerate(lines, start=1):
        ry_l = code_y0 + (idx_l - 1) * row_h
        if ry_l + row_h > top_y + avail_h - 4:
            break
        is_hl = idx_l in hl_lines
        if is_hl:
            prims.append(_p("rect", X + gutter_w + 3, ry_l, cw - gutter_w - 5, row_h,
                            fill="$accent", alpha=0.22))
            prims.append(_p("rect", X + gutter_w + 3, ry_l, 5, row_h, fill="$accent"))
        _txt(prims, X + 6, ry_l, gutter_w - 12, row_h, f"{idx_l:02d}", c_pt,
             bold=is_hl, color="#F8FAFC" if is_hl else "#64748B", font="Consolas", align="right", valign="middle")
        _txt(prims, X + gutter_w + 16, ry_l, cw - gutter_w - 30, row_h, raw_ln[:78], c_pt,
             bold=is_hl, color="#FFFFFF" if is_hl else "#E2E8F0", font="Consolas", valign="middle")

    bx = X + cw + 24.0
    bw = W - cw - 24.0
    _card(prims, theme, bx, top_y, bw, avail_h, fill="$surface")
    prims.append(_p("rect", bx, top_y, bw, 6, fill="$accent"))
    _txt(prims, bx + 24, top_y + 20, bw - 48, 56, str(slide.get("right_title") or "Tham số & luồng xử lý"),
         17.0, bold=True, color="$text", line_spacing=1.15)
    _numbered_insights(prims, theme, slide.get("bullets"), bx + 24, top_y + 86, bw - 48, avail_h - 100, max_items=5, size=14.0)
    return prims


def _image_caption(slide: dict, theme: dict) -> list[dict]:
    """Khung kiểm định ảnh AI Vision & Chú thích kỹ thuật:
    - Nếu có `image_path` hợp lệ → hiển thị ảnh thật (khớp Live View + PNG + PPTX native).
    - Nếu có `vision_boxes` (TP/FP/FN + confidence) → phủ khung bounding box + chip nhãn native PowerPoint.
    - Không còn vẽ icon nhà máy mặc định to thô trong khung xám!"""
    from pathlib import Path as _Path
    prims, top_y = _base(slide, theme, "Ảnh kiểm định & chú thích")
    avail_h = BOT - top_y
    rag_fg, rag_bg, _ = _rag_palette(theme)
    callouts = [c for c in (slide.get("callouts") or []) if isinstance(c, dict)][:6]
    vboxes = [b for b in (slide.get("vision_boxes") or []) if isinstance(b, dict)][:10]
    img_path = str(slide.get("image_path") or "").strip()
    has_real_img = bool(img_path and _Path(img_path).is_file())
    iw = 900.0
    cap_bar_h = 54.0
    stage_h = avail_h - cap_bar_h
    rad = _theme_radius(theme, 10.0)

    # Khung viewport quang học / ảnh kiểm tra (lồng ghép AutoShape PowerPoint chuẩn)
    stage_bg = "#0F172A" if (vboxes or not has_real_img) else "$surface_alt"
    prims.append(_p("round_rect" if rad > 0.5 else "rect", X, top_y, iw, avail_h,
                    fill="$surface", line="$border", line_width=1.2, radius=rad))
    prims.append(_p("rect", X + 2, top_y + 2, iw - 4, stage_h - 2, fill=stage_bg))

    if has_real_img:
        prims.append(_p("image", X + 8, top_y + 8, iw - 16, stage_h - 16, path=img_path, fit="contain"))
    else:
        # Lưới tọa độ quang học mờ + khung vùng ROI mẫu khi chưa đính ảnh thật (AI Vision / kỹ thuật)
        for gx in range(1, 8):
            lx = X + gx * (iw / 8.0)
            prims.append(_p("line", lx, top_y + 12, 1, stage_h - 24,
                            points=[[lx, top_y + 12], [lx, top_y + stage_h - 12]],
                            line="#334155", line_width=0.7, alpha=0.5))
        for gy in range(1, 5):
            ly = top_y + gy * (stage_h / 5.0)
            prims.append(_p("line", X + 12, ly, iw - 24, 1,
                            points=[[X + 12, ly], [X + iw - 12, ly]],
                            line="#334155", line_width=0.7, alpha=0.5))
        # Khung ROI trung tâm + 4 góc ngắm kỹ thuật
        rx0, ry0, rw0, rh0 = X + 52, top_y + 46, iw - 104, stage_h - 68
        prims.append(_p("rect", rx0, ry0, rw0, rh0, fill="#1E293B", alpha=0.45, line="#475569", line_width=1.2, dash="dash"))
        for cx_k, cy_k, dx_k, dy_k in ((rx0, ry0, 1, 1), (rx0 + rw0, ry0, -1, 1), (rx0, ry0 + rh0, 1, -1), (rx0 + rw0, ry0 + rh0, -1, -1)):
            prims.append(_p("rect", cx_k if dx_k > 0 else cx_k - 22, cy_k - 1.5, 22, 3, fill="#38BDF8"))
            prims.append(_p("rect", cx_k - 1.5, cy_k if dy_k > 0 else cy_k - 22, 3, 22, fill="#38BDF8"))
        _txt(prims, X + 18, top_y + 12, 280, 22, "Chưa có ảnh camera", 10.0, bold=True, color="#94A3B8", font="Consolas")
        if not vboxes and not callouts:
            prims.append(_p("icon", X + iw / 2 - 44, top_y + stage_h / 2 - 44, 88, 88,
                            name=str(slide.get("icon_id") or "camera"), line="#38BDF8", line_width=2.0))

    # Vẽ lớp Bounding Box AI Vision native (TP xanh / FP đỏ / FN vàng nét đứt + chip confidence phía trên-trái)
    kind_style = {
        "TP": ("#22C55E", "solid"),
        "FP": ("#EF4444", "solid"),
        "FN": ("#F59E0B", "dash"),
    }
    from app.graphics import measure_text_width as _mtw
    # Ảnh thật được đặt kiểu "contain": box từ tệp detection phải bám đúng khung ảnh hiển thị.
    img_rect = None
    if has_real_img:
        try:
            from PIL import Image as _Img
            with _Img.open(img_path) as _im:
                px_w, px_h = _im.size
            area_w, area_h = iw - 16, stage_h - 16
            k = min(area_w / px_w, area_h / px_h)
            img_rect = (X + 8 + (area_w - px_w * k) / 2, top_y + 8 + (area_h - px_h * k) / 2, px_w * k, px_h * k)
        except (OSError, ValueError, ZeroDivisionError):
            img_rect = None
    for vb in vboxes:
        exact = vb.get("space") == "image" and img_rect is not None
        if exact:
            ox, oy, ow, oh = img_rect
            bx_v = ox + ow * float(vb.get("x") or 0) / 100.0
            by_v = oy + oh * float(vb.get("y") or 0) / 100.0
            bw_v = ow * float(vb.get("w") or 0) / 100.0
            bh_v = oh * float(vb.get("h") or 0) / 100.0
        else:
            bx_v = X + iw * min(78.0, max(7.0, float(vb.get("x") or 20))) / 100.0
            by_v = max(top_y + 74.0, top_y + stage_h * min(78.0, max(16.0, float(vb.get("y") or 24))) / 100.0)
            bw_v = iw * min(56.0, max(16.0, float(vb.get("w") or 22))) / 100.0
            bh_v = min(top_y + stage_h - 14.0 - by_v, stage_h * min(52.0, max(16.0, float(vb.get("h") or 18))) / 100.0)
        k_up = str(vb.get("kind") or "TP").strip().upper()
        col_v, dash_v = kind_style.get(k_up, ("#38BDF8", "solid"))
        bh_real = bh_v if exact else max(44.0, bh_v)
        prims.append(_p("rect", bx_v, by_v, bw_v, bh_real, fill=col_v, alpha=0.16))
        prims.append(_p("rect", bx_v, by_v, bw_v, bh_real, fill=None, line=col_v, line_width=2.4, dash=dash_v))
        raw_lbl = str(vb.get("label") or "").strip()
        lbl_v = (raw_lbl if raw_lbl.upper().startswith(k_up) else f"{k_up} · {raw_lbl}")[:26]
        chip_w = min(iw - (bx_v - X) - 16.0, max(138.0, _mtw(lbl_v, "Consolas", True, 9.6) + 28.0))
        chip_y = max(top_y + 42.0, by_v - 28.0)
        prims.append(_p("round_rect", bx_v, chip_y, chip_w, 26, fill=col_v, radius=5))
        _txt(prims, bx_v + 6, chip_y + 2, chip_w - 12, 22, lbl_v, 9.6, bold=True,
             color=_on_color(col_v), font="Consolas", valign="middle")

    # Vẽ chú giải nhỏ TP/FP/FN ở góc phải trên viewport nếu có vision_boxes
    if vboxes:
        lx_v = X + iw - 236
        for tag_k, (col_v, _) in kind_style.items():
            prims.append(_p("round_rect", lx_v, top_y + 12, 68, 22, fill="#1E293B", line=col_v, line_width=1.2, radius=6))
            _txt(prims, lx_v + 4, top_y + 13, 60, 20, tag_k, 9.8, bold=True, color=col_v, font="Consolas", align="center", valign="middle")
            lx_v += 76

    # Chốt callout đánh số nếu có (và không trùng lên giữa vision_boxes)
    if callouts and not vboxes:
        for i, c in enumerate(callouts):
            cx = X + iw * min(90.0, max(10.0, float(c.get("x") or (22 + i * 14)))) / 100.0
            cy = top_y + stage_h * min(84.0, max(16.0, float(c.get("y") or (32 + (i % 2) * 32)))) / 100.0
            r = _rag(c.get("rag"))
            prims.append(_p("ellipse", cx - 20, cy - 20, 40, 40, fill=rag_fg[r], line="#FFFFFF", line_width=2.0))
            _txt(prims, cx - 20, cy - 13, 40, 26, str(c.get("num") or i + 1), 14.5, bold=True,
                 color=_on_color(rag_fg[r]), align="center", valign="middle", font="Consolas")

    # Dải caption thông số quang học / điều kiện chụp ở đáy viewport
    prims.append(_p("rect", X + 2, top_y + stage_h, iw - 4, cap_bar_h - 2, fill="$surface_alt"))
    prims.append(_p("rect", X + 2, top_y + stage_h, 6, cap_bar_h - 2, fill="$accent"))
    _txt(prims, X + 20, top_y + stage_h + 6, iw - 36, cap_bar_h - 12,
         str(slide.get("image_caption") or "Điều kiện chụp: chưa có dữ liệu"),
         12.2, bold=True, color="$text", font="Consolas", valign="middle")

    bx = X + iw + 24.0
    bw = W - iw - 24.0
    _card(prims, theme, bx, top_y, bw, avail_h, fill="$surface")
    prims.append(_p("rect", bx, top_y, bw, 6, fill="$accent"))
    _txt(prims, bx + 24, top_y + 20, bw - 48, 52, str(slide.get("caption_title") or "Điểm kiểm tra & phân tích"),
         17.0, bold=True, color="$text", line_spacing=1.15)
    if callouts:
        items = [
            f"{c.get('part', '')} — {c.get('spec', '')}" + (f" [{c.get('status')}]" if c.get("status") else "")
            for c in callouts
        ]
        items = [it.strip(" —") for it in items]
        _numbered_insights(prims, theme, items, bx + 24, top_y + 82, bw - 48, avail_h - 96, max_items=6, size=13.8)
    elif slide.get("bullets"):
        _numbered_insights(prims, theme, slide.get("bullets"), bx + 24, top_y + 82, bw - 48, avail_h - 96, max_items=5, size=14.0)
    elif vboxes:
        vb_items = [f"[{str(vb.get('kind') or 'BOX').upper()}] {vb.get('label') or 'Vùng phát hiện'}" for vb in vboxes[:5]]
        _numbered_insights(prims, theme, vb_items, bx + 24, top_y + 82, bw - 48, avail_h - 96, max_items=5, size=14.0)
    return prims


def _conclusion(slide: dict, theme: dict, kicker: str = "Kết luận & quyết định") -> list[dict]:
    items = [str(i).strip() for i in (slide.get("bullets") or slide.get("recommendations") or []) if str(i).strip()][:5]
    concl = str(slide.get("conclusion") or "").strip()
    use_decision_block = bool(items) and str(slide.get("variant") or "") != "cards"
    # KHÔNG lặp lại nguyên văn câu conclusion vừa ở header vừa ở khối Quyết định bên dưới!
    prims, top_y = _base(slide, theme, kicker, show_conclusion=not (use_decision_block and bool(concl)))
    avail_h = BOT - top_y
    acc_hex = _color("$accent", theme)
    on_acc = _on_color(acc_hex)

    if use_decision_block:
        rad = _theme_radius(theme, 8.0)
        prims.append(_p("rect" if rad <= 0.5 else "round_rect", X, top_y, 540, avail_h, fill=acc_hex, radius=rad))
        _txt(prims, X + 36, top_y + 34, 468, 36, "QUYẾT ĐỊNH TRỌNG TÂM", 13.5, bold=True, color=on_acc, font="Consolas")
        prims.append(_p("line", X + 36, top_y + 78, 120, 2, points=[[X + 36, top_y + 78], [X + 156, top_y + 78]],
                        line=on_acc, line_width=2.0, alpha=0.6))
        hero_txt = concl or items[0]
        h_size = 28.0 if len(hero_txt) <= 95 else 23.0
        _txt(prims, X + 36, top_y + 104, 468, avail_h - 140, hero_txt, h_size, bold=True,
             color=on_acc, line_spacing=1.22)
        bx = X + 576.0
        bw = W - 576.0
        row = avail_h / max(1, len(items))
        for i, item in enumerate(items):
            y = top_y + i * row
            # Nhận diện mốc thời gian đầu dòng (7 ngày / 14 ngày / 30 ngày) để nhấn badge kỹ thuật
            m_hor = re.match(r"^((?:\d+\s*ngày|tuần\s*\d+|tháng\s*\d+|q[1-4]|\d{2}/\d{2}))\s*[:\-–]\s*(.+)$", item, flags=re.IGNORECASE)
            if m_hor:
                badge, body = m_hor.group(1).upper(), m_hor.group(2).strip()
                prims.append(_p("round_rect" if rad > 0.5 else "rect", bx, y + (row - 36) / 2, 114, 36, fill=acc_hex, radius=min(rad, 8.0)))
                _txt(prims, bx + 4, y + (row - 26) / 2, 106, 26, badge, 11.5, bold=True, color=on_acc, align="center", valign="middle", font="Consolas")
                _txt(prims, bx + 132, y + 6, bw - 134, row - 12, body, 16.5, bold=True, color="$text", line_spacing=1.22, valign="middle")
            else:
                prims.append(_p("ellipse", bx, y + (row - 46) / 2, 46, 46, fill=acc_hex))
                _txt(prims, bx, y + (row - 30) / 2, 46, 30, f"{i + 1:02d}", 15.5, bold=True,
                     color=on_acc, align="center", valign="middle", font="Consolas")
                _txt(prims, bx + 64, y + 6, bw - 68, row - 12, item, 16.5, bold=True,
                     color="$text", line_spacing=1.22, valign="middle")
            if i < len(items) - 1:
                prims.append(_p("line", bx, y + row - 2, bw, 1,
                                points=[[bx, y + row - 2], [bx + bw, y + row - 2]],
                                line="$border", line_width=0.9, alpha=0.65))
        return prims

    if not items:
        items = [concl or "Đề xuất triển khai theo kế hoạch"]
    n = len(items)
    gap = 22.0
    cols = n if n <= 3 else 2
    rows = 1 if n <= 3 else math.ceil(n / 2)
    cw = (W - gap * (cols - 1)) / cols
    ch = (avail_h - gap * (rows - 1)) / rows
    for i, item in enumerate(items):
        r, c = divmod(i, cols)
        x, y = X + c * (cw + gap), top_y + r * (ch + gap)
        _card(prims, theme, x, y, cw, ch, fill="$surface_alt" if i % 2 else "$surface")
        prims.append(_p("rect", x, y, cw, 7, fill="$accent"))
        prims.append(_p("ellipse", x + 26, y + 26, 52, 52, fill=acc_hex))
        _txt(prims, x + 26, y + 36, 52, 32, f"{i + 1:02d}", 18, bold=True, color=on_acc, align="center", valign="middle", font="Consolas")
        _txt(prims, x + 26, y + 98, cw - 52, ch - 120, item, 16.5, bold=True, color="$text", line_spacing=1.26)
    return prims


def _appendix(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Phụ lục & tham chiếu")
    avail_h = BOT - top_y
    items = [str(i).strip() for i in (slide.get("bullets") or []) if str(i).strip()][:8]
    if len(items) > 3:
        half = (len(items) + 1) // 2
        cw = (W - 26.0) / 2
        for c, part in enumerate((items[:half], items[half:])):
            x = X + c * (cw + 26.0)
            _card(prims, theme, x, top_y, cw, avail_h, fill="$surface")
            _numbered_insights(prims, theme, part, x + 26, top_y + 24, cw - 52, avail_h - 48, max_items=4, size=14.8)
        return prims
    _card(prims, theme, X, top_y, W, avail_h, fill="$surface")
    _numbered_insights(prims, theme, items, X + 28, top_y + 24, W - 56, avail_h - 48, max_items=8, size=15.5)
    return prims


def _spec(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Thông số kỹ thuật")
    meta = slide.get("spec_meta") if isinstance(slide.get("spec_meta"), dict) else {}
    y0 = top_y
    if meta:
        _card(prims, theme, X, y0, W, 62, fill="$surface_alt")
        prims.append(_p("rect", X, y0, 8, 62, fill="$accent"))
        _txt(prims, X + 26, y0 + 10, W - 52, 42,
             "   ·   ".join(f"{k}: {v}" for k, v in meta.items()), 13.5, bold=True, color="$text", valign="middle", font="Consolas")
        y0 += 80.0
    groups = [g for g in (slide.get("spec_groups") or []) if isinstance(g, dict)][:3]
    if not groups:
        _bullets(prims, slide.get("bullets"), X, y0 + 8, W, BOT - y0 - 16, 16)
        return prims
    gap = 22.0
    gw = (W - gap * (len(groups) - 1)) / len(groups)
    gh = BOT - y0
    for gi, group in enumerate(groups):
        x = X + gi * (gw + gap)
        _card(prims, theme, x, y0, gw, gh, fill="$surface")
        prims.append(_p("rect", x, y0, gw, 8, fill="$accent"))
        _txt(prims, x + 24, y0 + 22, gw - 48, 48, str(group.get("group") or f"Nhóm {gi + 1}"),
             17.5, bold=True, color="$text", line_spacing=1.15)
        items = [i for i in (group.get("items") or []) if isinstance(i, dict)][:6]
        iy = y0 + 86.0
        row = (BOT - iy - 14.0) / max(1, len(items))
        for ii, item in enumerate(items):
            _txt(prims, x + 24, iy, gw - 48, 24, str(item.get("name") or ""), 12.2, color="$muted")
            val = f"{item.get('value', '')} {item.get('unit', '')}".strip()
            _txt(prims, x + 24, iy + 24, min(280.0, gw - 48), 32, val, 17.5, bold=True, color="$text", font="Consolas")
            if item.get("note") and gw > 380:
                _txt(prims, x + 312, iy + 26, gw - 336, 28, str(item["note"]), 11.2, color="$muted")
            if ii < len(items) - 1:
                prims.append(_p("line", x + 24, iy + row - 4, gw - 48, 1,
                                points=[[x + 24, iy + row - 4], [x + gw - 24, iy + row - 4]],
                                line="$border", line_width=0.8, alpha=0.55))
            iy += row
    return prims


def _measurement(slide: dict, theme: dict) -> list[dict]:
    """Thanh đo kiểm dung sai kỹ thuật: tách rõ LSL / Giá trị thực / USL + vạch danh định, thích ứng sáng/tối."""
    prims, top_y = _base(slide, theme, "Kết quả đo & dung sai")
    rag_fg, _, _ = _rag_palette(theme)
    items = [m for m in (slide.get("measurements") or []) if isinstance(m, dict)][:6]
    if not items:
        _bullets(prims, slide.get("bullets"), X, top_y + 10, W, BOT - top_y - 20, 16)
        return prims
    is_light = bool(theme.get("is_light", True))
    band_ok = "#BEE8CE" if is_light else "#144734"
    avail_h = BOT - top_y
    row = avail_h / len(items)
    for i, m in enumerate(items):
        y = top_y + i * row
        rh = row - 12.0
        r = _rag(m.get("rag") or m.get("status"))
        _card(prims, theme, X, y, W, rh, fill="$surface")
        prims.append(_p("rect", X, y, 7, rh, fill=rag_fg[r]))
        _txt(prims, X + 24, y + 10, 390, rh - 20, str(m.get("name") or ""), 15.5, bold=True, color="$text", valign="middle", line_spacing=1.15)
        val, lsl, usl = float(m.get("value") or 0), float(m.get("lsl") or 0), float(m.get("usl") or 0)
        lo, hi = min(lsl, val), max(usl, val)
        span = (hi - lo) or 1.0
        bx, bw = X + 440.0, 610.0
        bar_y = y + rh * 0.54
        rad = 0.0 if _lang(theme) == "swiss" else 9.0
        prims.append(_p("round_rect" if rad > 0 else "rect", bx, bar_y - 9, bw, 18, fill="$surface_alt", radius=rad))
        gx = bx + bw * (lsl - lo) / span
        gw = max(10.0, bw * (usl - lsl) / span)
        prims.append(_p("round_rect" if rad > 0 else "rect", gx, bar_y - 9, gw, 18, fill=band_ok, radius=rad))
        # Vạch danh định giữa LSL-USL
        nom_x = gx + gw / 2
        prims.append(_p("line", nom_x, bar_y - 14, 1.5, 28, points=[[nom_x, bar_y - 14], [nom_x, bar_y + 14]],
                        line="$muted", line_width=1.4, dash="dash"))
        vx = bx + bw * (val - lo) / span
        prims.append(_p("ellipse", vx - 14, bar_y - 14, 28, 28, fill=rag_fg[r], line="$bg", line_width=2.4))
        # Nhãn tách bạch: LSL trái, Thực đo đậm phía trên, USL phải — không dính chùm!
        val_lbl = f"{_fmt_num(val)} {m.get('unit', '')}".strip()
        _txt(prims, bx, y + 6, bw, 26, val_lbl, 13.5, bold=True, color=rag_fg[r], align="center", font="Consolas")
        _txt(prims, bx, bar_y + 16, 170, 24, f"LSL {_fmt_num(lsl)}", 11.2, bold=True, color="$muted", align="left", font="Consolas")
        _txt(prims, bx + bw - 170, bar_y + 16, 170, 24, f"USL {_fmt_num(usl)}", 11.2, bold=True, color="$muted", align="right", font="Consolas")
        _chip(prims, theme, X + W - 360, y + 12, r, str(m.get("status") or ""), w=122.0)
        if m.get("note"):
            _txt(prims, X + W - 360, y + 46, 336, max(26.0, rh - 52), str(m["note"]), 12.0, color="$muted", line_spacing=1.16)
    return prims


def _tolerance(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "Bảng đặc tính & dung sai")
    items = [t for t in (slide.get("tolerances") or []) if isinstance(t, dict)][:8]
    headers = ["Mã · Đặc tính", "Danh định", "LSL", "USL", "Thực đo", "Lệch", "Đơn vị", "Trạng thái"]
    rows = [[f"{t.get('code', '')} · {t.get('feature', '')}".strip(" ·"), t.get("nominal", ""), t.get("lsl", ""),
             t.get("usl", ""), t.get("actual", ""), t.get("deviation", ""), t.get("unit", ""),
             t.get("status", "")] for t in items]
    _table_grid(prims, headers, rows, X, top_y, W, BOT - top_y,
                highlight={i for i, t in enumerate(items) if _rag(t.get("rag") or t.get("status")) == "red"})
    return prims


def _fmea(slide: dict, theme: dict) -> list[dict]:
    prims, top_y = _base(slide, theme, "FMEA — rủi ro kỹ thuật & phòng ngừa")
    items = [f for f in (slide.get("fmea_items") or []) if isinstance(f, dict)][:6]
    headers = ["Mã", "Dạng lỗi", "Nguyên nhân", "Mức độ", "Biện pháp", "Chủ trì"]
    rows = [[f.get("id", ""), f.get("failure", ""), f.get("cause", ""), f.get("severity", ""),
             f.get("mitigation", ""), f.get("owner", "")] for f in items]
    _table_grid(prims, headers, rows, X, top_y, W, BOT - top_y,
                highlight={i for i, f in enumerate(items) if _rag(f.get("rag")) == "red"})
    return prims


def _tech_conclusion(slide: dict, theme: dict) -> list[dict]:
    verdict = slide.get("tech_verdict") if isinstance(slide.get("tech_verdict"), dict) else {}
    hide_top_concl = bool(verdict.get("summary"))
    prims, top_y = _base(slide, theme, "Kết luận kỹ thuật", show_conclusion=not hide_top_concl)
    rag_fg, rag_bg, rag_bd = _rag_palette(theme)
    avail_h = BOT - top_y
    top_h = avail_h * 0.54
    bot_h = avail_h - top_h - 22.0
    r = _rag(verdict.get("rag") or verdict.get("status"))
    rad = _theme_radius(theme, 8.0)
    prims.append(_p("rect" if rad <= 0.5 else "round_rect", X, top_y, 556, top_h,
                    fill=rag_bg[r], line=rag_bd[r], line_width=1.4, radius=rad))
    prims.append(_p("rect", X, top_y, 10, top_h, fill=rag_fg[r]))
    _txt(prims, X + 32, top_y + 24, 496, 56, str(verdict.get("status") or "KẾT LUẬN").upper(), 28, bold=True, color=rag_fg[r])
    _txt(prims, X + 32, top_y + 92, 496, 48, str(verdict.get("score_label") or ""), 15.5, bold=True, color="$text", line_spacing=1.2)
    _txt(prims, X + 32, top_y + 150, 496, max(80.0, top_h - 170), str(verdict.get("summary") or slide.get("conclusion") or ""),
         14.2, color="$text", line_spacing=1.24)

    bx = X + 584.0
    bw = W - 584.0
    _card(prims, theme, bx, top_y, bw, top_h, fill="$surface")
    prims.append(_p("rect", bx, top_y, bw, 6, fill="$accent"))
    _txt(prims, bx + 26, top_y + 20, bw - 52, 36, "KHUYẾN NGHỊ BẮT BUỘC", 14.5, bold=True, color="$accent", font="Consolas")
    _numbered_insights(prims, theme, slide.get("recommendations") or slide.get("bullets"),
                       bx + 26, top_y + 66, bw - 52, top_h - 80, max_items=4, size=14.2)

    by = top_y + top_h + 22.0
    _card(prims, theme, X, by, W, bot_h, fill="$surface_alt")
    prims.append(_p("rect", X, by, 8, bot_h, fill="$accent2"))
    _txt(prims, X + 28, by + 18, W - 56, 32, "GIỚI HẠN ÁP DỤNG & ĐIỀU KIỆN NGHIỆM THU", 14, bold=True, color="$accent2", font="Consolas")
    _bullets(prims, slide.get("limitations"), X + 28, by + 58, W - 56, bot_h - (96 if verdict.get("signoff") else 68), 14.2, max_items=4)
    if verdict.get("signoff"):
        _txt(prims, X + 28, BOT - 36, W - 56, 28, str(verdict["signoff"]), 11.5, bold=True, color="$muted", font="Consolas")
    return prims


def compile_layout_scene(slide: dict, theme: dict, number: int = 1, total: int = 1) -> list[dict]:
    """Biên dịch mọi layout thường/kỹ thuật thành primitive scene 1600x900."""
    layout = str(slide.get("layout") or "agenda").lower()
    if layout == "cover":
        return _gen_cover(slide, theme, {})
    if layout == "section":
        prims = _section(slide, theme)
        if slide.get("source"):
            _txt(prims, 72, 850, 420, 28, str(slide["source"]), 10.5,
                 color=_on_color(_color("$accent", theme)) if _lang(theme) != "swiss" else _on_color(_color("$accent", theme)))
        _footer(prims, {**slide, "source": ""}, number, total)
        return prims
    if layout in ("agenda", "title"):
        prims = _agenda(slide, theme)
    elif layout == "kpi":
        prims = _kpi(slide, theme)
    elif layout == "chart":
        prims = _chart(slide, theme)
    elif layout == "table":
        prims = _table(slide, theme)
    elif layout in ("two-col", "comparison"):
        prims = _two_col(slide, theme, "So sánh" if layout == "comparison" else "Phân tích hai cột")
    elif layout == "risk-action":
        prims = _risk(slide, theme)
    elif layout == "code":
        prims = _code(slide, theme)
    elif layout == "process":
        prims = _gen_process(slide, theme, {})
    elif layout == "timeline":
        prims = _gen_timeline(slide, theme, {})
    elif layout == "image-caption":
        prims = _image_caption(slide, theme)
    elif layout == "conclusion":
        prims = _conclusion(slide, theme)
    elif layout == "appendix":
        prims = _appendix(slide, theme)
    elif layout == "spec-sheet":
        prims = _spec(slide, theme)
    elif layout == "system-diagram":
        prims = _gen_system(slide, theme, {})
    elif layout == "measurement":
        prims = _measurement(slide, theme)
    elif layout == "tolerance-table":
        prims = _tolerance(slide, theme)
    elif layout == "fmea":
        prims = _fmea(slide, theme)
    elif layout == "tech-conclusion":
        prims = _tech_conclusion(slide, theme)
    else:
        prims, top_y = _base(slide, theme, layout)
        _bullets(prims, slide.get("bullets"), X + 10, top_y + 12, W - 20, BOT - top_y - 24, 18, max_items=7)
    _footer(prims, slide, number, total)
    return prims


# -------------------------------------------- Bố cục dọc native (A4 dọc / khổ đứng)
def compile_portrait_scene(
    slide: dict,
    theme: dict,
    canvas_w: float,
    canvas_h: float,
    *,
    number: int = 1,
    total: int = 1,
) -> list[dict] | None:
    """Bố cục dọc native cho A4 dọc và khổ đứng tùy chỉnh — dùng trọn diện tích trang,
    chữ đọc sắc nét, không thu nhỏ 16:9 thành dải mảnh ở giữa trang."""
    layout = str(slide.get("layout") or "agenda").lower()
    m = 56.0
    cw = canvas_w - 2 * m
    bot = canvas_h - 68.0
    rag_fg, _, _ = _rag_palette(theme)
    prims: list[dict] = []

    # Thanh accent đỉnh toàn chiều rộng
    prims.append(_p("rect", 0, 0, canvas_w, 12, fill="$accent"))
    if layout == "cover":
        # Bìa dọc chuẩn tài liệu điều hành / kỹ thuật A4
        band_h = canvas_h * 0.30
        ink = "#14181F" if bool(theme.get("is_light", True)) else "$surface_alt"
        on_ink = _on_color(_color(ink, theme))
        prims.append(_p("rect", 0, 0, canvas_w, band_h, fill=ink))
        prims.append(_p("rect", 0, band_h - 10, canvas_w, 10, fill="$accent"))
        prims.append(_p("icon", m, 76, 84, 84, name=str(slide.get("icon_id") or "factory"), line="$accent", line_width=2.4))
        _txt(prims, m + 110, 92, cw - 120, 48, "BÁO CÁO ĐIỀU HÀNH · KỸ THUẬT", 14, bold=True, color=on_ink, font="Consolas")
        t_font = _font(theme.get("title_font_family") or theme.get("font_family"))[0]
        _txt(prims, m, band_h + 54, cw, 250, str(slide.get("title") or ""), 38, bold=True, color="$text", line_spacing=1.10, font=t_font)
        if slide.get("conclusion"):
            _txt(prims, m, band_h + 324, cw, 160, str(slide["conclusion"]), 18, color="$muted", line_spacing=1.32)
        chips = [str(c) for c in (slide.get("bullets") or []) if str(c).strip()][:4]
        if chips:
            cy = band_h + 520
            prims.append(_p("line", m, cy, cw, 2, points=[[m, cy], [m + cw, cy]], line="$border", line_width=1.4))
            for ci, ch_txt in enumerate(chips):
                r, c = divmod(ci, 2)
                bx = m + c * (cw / 2 + 12)
                by = cy + 28 + r * 92
                prims.append(_p("rect", bx, by, 32, 5, fill="$accent" if ci == 0 else "$accent2"))
                _txt(prims, bx, by + 14, cw / 2 - 20, 62, ch_txt, 15.5, bold=True, color="$text", line_spacing=1.2)
        if slide.get("source"):
            _txt(prims, m, canvas_h - 48, cw, 28, str(slide["source"]), 11, color="$muted")
        return prims

    # Đầu trang dọc chuẩn A4
    kicker = layout.upper()
    prims.append(_p("rect", m, 34, 38, 5, fill="$accent"))
    _txt(prims, m + 50, 26, cw - 160, 28, kicker, 12, bold=True, color="$accent", font="Consolas")
    _txt(prims, m + cw - 110, 26, 110, 28, f"{number:02d} / {total:02d}", 11.5, bold=True, color="$muted", align="right", font="Consolas")
    t_font = _font(theme.get("title_font_family") or theme.get("font_family"))[0]
    title = str(slide.get("title") or "")
    tsize = 26.0 if len(title) <= 56 else 22.5
    t_lines = wrap_text_lines(title, t_font, True, tsize, cw - 10)
    th = max(48.0, math.ceil(len(t_lines) * tsize * PT_TO_PX * 1.24) + 12.0)
    _txt(prims, m, 64, cw, th, title, tsize, bold=True, color="$text", line_spacing=1.08, font=t_font)
    cur_y = 64.0 + th + 8.0
    concl = str(slide.get("conclusion") or "").strip()
    if concl and layout != "conclusion":
        prims.append(_p("rect", m, cur_y + 2, 5, 52, fill="$accent"))
        _txt(prims, m + 16, cur_y, cw - 16, 58, concl, 14, color="$muted", line_spacing=1.2)
        cur_y += 66.0
    prims.append(_p("line", m, cur_y, cw, 1.4, points=[[m, cur_y], [m + cw, cur_y]], line="$border", line_width=1.2))
    top_y = cur_y + 20.0
    avail_h = bot - top_y
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]

    if layout == "kpi" and slide.get("kpis"):
        kpis = [k for k in slide["kpis"] if isinstance(k, dict)][:4]
        bullets = [str(b) for b in (slide.get("bullets") or []) if str(b).strip()]
        grid_h = avail_h - (160.0 if bullets else 0.0)
        cols = 2 if len(kpis) > 1 else 1
        rows = math.ceil(len(kpis) / cols)
        gw = (cw - 20.0 * (cols - 1)) / cols
        gh = (grid_h - 20.0 * (rows - 1)) / rows
        bf = _font(theme.get("font_family"))[0]
        for i, k in enumerate(kpis):
            r_idx, c_idx = divmod(i, cols)
            kx = m + c_idx * (gw + 20.0)
            ky = top_y + r_idx * (gh + 20.0)
            rk = _rag(k.get("rag"))
            _card(prims, theme, kx, ky, gw, gh, fill="$surface")
            prims.append(_p("rect", kx, ky, gw, 7, fill=rag_fg[rk]))
            _txt(prims, kx + 20, ky + 20, gw - 140, 44, str(k.get("label") or "KPI"), 14, bold=True, color="$muted")
            _chip(prims, theme, kx + gw - 122, ky + 18, rk, w=104.0)
            val = f"{k.get('value', '—')} {k.get('unit', '')}".strip()
            vs = _fit_value_font(val, bf, gw - 44, start_pt=40.0, min_pt=24.0)
            _txt(prims, kx + 20, ky + 76, gw - 40, 76, val, vs, bold=True, color="$text", valign="middle")
            if k.get("delta"):
                _txt(prims, kx + 20, ky + 162, gw - 40, 32, str(k["delta"]), 13.5, bold=True, color=rag_fg[rk], font="Consolas")
            if k.get("target"):
                _txt(prims, kx + 20, ky + 196, gw - 40, 30, str(k["target"]), 12.8, color="$muted")
            _draw_sparkline_or_progress(prims, theme, k, kx + 20, ky + gh - (116 if k.get("reason") else 56), gw - 40, palette[i % len(palette)], rag_fg[rk])
            if k.get("reason"):
                _txt(prims, kx + 20, ky + gh - 64, gw - 40, 56, str(k["reason"]), 12.2, color="$muted", line_spacing=1.18)
        if bullets:
            sy = top_y + grid_h + 20.0
            _card(prims, theme, m, sy, cw, bot - sy, fill="$surface_alt")
            prims.append(_p("rect", m, sy, 8, bot - sy, fill="$accent"))
            _numbered_insights(prims, theme, bullets, m + 24, sy + 16, cw - 44, bot - sy - 28, max_items=3, size=14)
    elif layout == "chart" and isinstance(slide.get("chart"), dict):
        ch = slide["chart"]
        bullets = [str(b) for b in (slide.get("bullets") or []) if str(b).strip()]
        ch_h = avail_h * (0.58 if bullets else 0.96)
        _card(prims, theme, m, top_y, cw, ch_h, fill="$surface")
        _txt(prims, m + 22, top_y + 16, cw - 44, 34, str(ch.get("title") or "Biểu đồ"), 16, bold=True, color="$text")
        py = top_y + 54.0
        if ch.get("annotation"):
            _txt(prims, m + 22, py, cw - 44, 34, str(ch["annotation"]), 12.5, bold=True, color="$accent")
            py += 38.0
        cp = {
            "type": str(ch.get("type") or "column").lower(),
            "categories": [str(c) for c in (ch.get("categories") or [])][:8],
            "series": [{"name": str(sr.get("name") or f"Chuỗi {i+1}"), "values": [float(v or 0) for v in (sr.get("values") or [])]}
                       for i, sr in enumerate(ch.get("series") or []) if isinstance(sr, dict)][:4],
            "palette": palette,
        }
        if isinstance(ch.get("target_value"), (int, float)):
            cp["target_value"] = float(ch["target_value"])
            cp["target_label"] = str(ch.get("target_label") or f"Mục tiêu {_fmt_num(float(ch['target_value']))}")
        prims.append(_p("chart", m + 16, py, cw - 32, (top_y + ch_h) - py - 14, chart=cp))
        if bullets:
            iy = top_y + ch_h + 22.0
            _card(prims, theme, m, iy, cw, bot - iy, fill="$surface_alt")
            prims.append(_p("rect", m, iy, cw, 6, fill="$accent"))
            _txt(prims, m + 24, iy + 18, cw - 48, 30, "NHẬN ĐỊNH & HÀNH ĐỘNG", 13.5, bold=True, color="$accent", font="Consolas")
            _numbered_insights(prims, theme, bullets, m + 24, iy + 58, cw - 48, bot - iy - 70, max_items=5, size=14)
    elif layout == "table" and isinstance(slide.get("table"), dict):
        tbl = slide["table"]
        bullets = [str(b) for b in (slide.get("bullets") or []) if str(b).strip()]
        th_p = avail_h * (0.72 if bullets else 0.96)
        _table_grid(prims, tbl.get("headers") or [], tbl.get("rows") or [], m, top_y, cw, th_p,
                    highlight=set(tbl.get("highlight_rows") or []))
        if bullets:
            sy = top_y + th_p + 20.0
            _card(prims, theme, m, sy, cw, bot - sy, fill="$surface_alt")
            prims.append(_p("rect", m, sy, 8, bot - sy, fill="$accent"))
            _numbered_insights(prims, theme, bullets, m + 24, sy + 16, cw - 44, bot - sy - 28, max_items=3, size=14)
    elif layout in ("two-col", "comparison"):
        left_b = list(slide.get("left_bullets") or [])
        right_b = list(slide.get("right_bullets") or [])
        if not left_b and not right_b and slide.get("bullets"):
            all_b = [str(b) for b in slide["bullets"] if str(b).strip()]
            mid = max(1, (len(all_b) + 1) // 2)
            left_b, right_b = all_b[:mid], all_b[mid:]
        half_h = (avail_h - 22.0) / 2
        for idx_p, (t_lbl, items_p, acc) in enumerate([
            (str(slide.get("left_title") or "Phần 1"), left_b, "$accent"),
            (str(slide.get("right_title") or "Phần 2"), right_b, "$accent2"),
        ]):
            py = top_y + idx_p * (half_h + 22.0)
            _card(prims, theme, m, py, cw, half_h, fill="$surface")
            prims.append(_p("rect", m, py, cw, 7, fill=acc))
            _txt(prims, m + 24, py + 20, cw - 48, 42, t_lbl, 18, bold=True, color="$text")
            _numbered_insights(prims, theme, items_p, m + 24, py + 72, cw - 48, half_h - 86, max_items=5, size=14.5)
    elif layout == "conclusion":
        acc_hex = _color("$accent", theme)
        on_acc = _on_color(acc_hex)
        hero_h = avail_h * 0.28
        prims.append(_p("round_rect" if _theme_radius(theme) > 0 else "rect", m, top_y, cw, hero_h, fill=acc_hex, radius=_theme_radius(theme)))
        _txt(prims, m + 28, top_y + 22, cw - 56, 32, "QUYẾT ĐỊNH TRỌNG TÂM", 13, bold=True, color=on_acc, font="Consolas")
        _txt(prims, m + 28, top_y + 62, cw - 56, hero_h - 82, concl or title, 22, bold=True, color=on_acc, line_spacing=1.24)
        items = [str(i) for i in (slide.get("bullets") or slide.get("recommendations") or []) if str(i).strip()][:5]
        _numbered_insights(prims, theme, items, m + 8, top_y + hero_h + 28, cw - 16, avail_h - hero_h - 36, max_items=5, size=16)
    else:
        # Fallback gọn cho các layout dọc khác (agenda, process, timeline, appendix...)
        items = [str(i) for i in (slide.get("bullets") or []) if str(i).strip()]
        if not items and slide.get("steps"):
            items = [f"{s.get('title', '')} — {s.get('detail', '')}".strip(" —") for s in slide["steps"] if isinstance(s, dict)]
        if not items and slide.get("milestones"):
            items = [f"{ms.get('date', '')}: {ms.get('title', '')} — {ms.get('detail', '')}".strip(" :—") for ms in slide["milestones"] if isinstance(ms, dict)]
        if not items:
            return None  # dùng uniform scale an toàn cho layout kỹ thuật chuyên biệt (system-diagram, measurement, fmea...)
        _card(prims, theme, m, top_y, cw, avail_h, fill="$surface")
        _numbered_insights(prims, theme, items, m + 26, top_y + 24, cw - 52, avail_h - 48, max_items=7, size=15.5)

    # Chân trang dọc
    prims.append(_p("line", m, canvas_h - 52, cw, 1, points=[[m, canvas_h - 52], [m + cw, canvas_h - 52]], line="$border", line_width=0.9))
    _txt(prims, m, canvas_h - 42, cw - 100, 26, str(slide.get("source") or ""), 10.5, color="$muted")
    _txt(prims, m + cw - 96, canvas_h - 42, 96, 26, f"{number:02d} / {total:02d}", 10.5, bold=True, color="$muted", align="right", font="Consolas")
    return prims
