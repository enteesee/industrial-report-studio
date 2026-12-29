"""Generator scene cho MỌI layout thường/kỹ thuật — một nguồn dựng duy nhất.

Trước đây chỉ slide graphic đi qua scene; slide thường preview QML vẽ một
kiểu, PPTX vẽ một kiểu nên live view lệch file xuất. Nay mọi layout biên
dịch thành primitive scene (1600x900) và QML/PNG/PPTX cùng đọc scene đó.
"""
from __future__ import annotations

import math
from typing import Any

from app.graphics import _footer, _gen_cover, _gen_process, _gen_system, _gen_timeline, _header, _p

X, W, TOP, BOT = 72.0, 1456.0, 258.0, 838.0
RAG = {"green": "#147236", "amber": "#8C5200", "red": "#B91C1C"}
RAG_BG = {"green": "#E5F6EC", "amber": "#FEF3D6", "red": "#FDE7E7"}
RAG_LABEL = {"green": "ĐẠT", "amber": "CẢNH BÁO", "red": "NGUY CƠ"}


def _rag(v: Any) -> str:
    s = str(v or "amber").strip().lower()
    if s in ("green", "đạt", "đạt chuẩn", "pass", "ok", "thấp"):
        return "green"
    if s in ("red", "nguy cơ", "không đạt", "fail", "critical", "cao"):
        return "red"
    return "amber"


def _txt(prims, x, y, w, h, text, size=15, **kw):
    prims.append(_p("text", x, y, w, h, text=str(text or ""), font_size=size, **kw))


def _card(prims, x, y, w, h, fill="$surface", line="$border", radius=14):
    prims.append(_p("round_rect", x, y, w, h, fill=fill, line=line, line_width=1.2, radius=radius))


def _bullets(prims, items, x, y, w, h, size=16, max_items=6, color="$text"):
    items = [str(i) for i in (items or []) if str(i).strip()][:max_items]
    if not items:
        return
    row = h / len(items)
    for i, item in enumerate(items):
        cy = y + i * row
        prims.append(_p("ellipse", x, cy + 9, 11, 11, fill="$accent"))
        _txt(prims, x + 30, cy, w - 30, row - 4, item, size, color=color, line_spacing=1.18)


def _chip(prims, x, y, rag, label=""):
    r = _rag(rag)
    prims.append(_p("round_rect", x, y, 132, 34, fill=RAG_BG[r], radius=17))
    _txt(prims, x, y + 4, 132, 26, str(label or RAG_LABEL[r]).upper(), 12, bold=True, color=RAG[r], align="center", valign="middle")


def _base(slide, theme, kicker):
    prims: list[dict] = []
    motif = str(theme.get("motif") or "")
    if "blueprint" in motif or str(theme.get("design_language") or "") == "blueprint":
        for gx in range(100, 1600, 100):
            prims.append(_p("line", gx, 0, 1, 900, points=[[gx, 0], [gx, 900]],
                            line="$border", line_width=0.7, alpha=0.35))
        for gy in range(100, 900, 100):
            prims.append(_p("line", 0, gy, 1600, 1, points=[[0, gy], [1600, gy]],
                            line="$border", line_width=0.7, alpha=0.35))
    elif "tick" in motif or str(theme.get("design_language") or "") == "data_journalism":
        for gx in range(72, 1528, 72):
            prims.append(_p("rect", gx, 872, 22, 4, fill="$border", alpha=0.8))
    _header(prims, slide, theme, kicker)
    return prims


def _section(slide, theme):
    """Chuyển phần số lớn: band mực trái + số phần khổng lồ + hàng nội dung."""
    prims: list[dict] = []
    light = bool(theme.get("is_light", True))
    ink = "#14181F" if light else "$surface_alt"
    on_ink = "#FFFFFF" if light else "$text"
    num = int(slide.get("section_number") or 1)
    prims.append(_p("rect", 0, 0, 520, 900, fill=ink))
    prims.append(_p("polygon", 0, 0, 0, 0, points=[[0, 900], [520, 900], [520, 640]],
                    fill="$accent", alpha=0.92))
    for i, r in enumerate((280, 205, 135)):
        prims.append(_p("ellipse", 400 - r, 300 - r, r * 2, r * 2, fill="",
                        line="$accent", line_width=1.5, alpha=0.5 - i * 0.1))
    prims.append(_p("text", 72, 150, 400, 40, text="PHẦN", font="Consolas",
                    font_size=15, bold=True, color="$accent"))
    prims.append(_p("text", 64, 196, 430, 300, text=f"{num:02d}", font_size=210,
                    bold=True, color=on_ink, line_spacing=0.95))
    prims.append(_p("text", 72, 560, 390, 90,
                    text=str(slide.get("conclusion") or ""), font_size=15.5,
                    color=on_ink, line_spacing=1.3))
    prims.append(_p("rect", 600, 128, 72, 9, fill="$accent"))
    title = str(slide.get("title") or "")
    prims.append(_p("text", 600, 162, 880, 230, text=title,
                    font_size=46 if len(title) <= 56 else 40, bold=True,
                    color="$text", line_spacing=1.08))
    items = [str(i) for i in (slide.get("bullets") or [])][:4]
    y = 452.0
    for i, item in enumerate(items):
        _txt(prims, 600, y, 90, 52, f"{num}.{i+1}", 17, bold=True,
             color="$accent", font="Consolas", valign="middle")
        _txt(prims, 706, y, 770, 64, item, 20, bold=True, color="$text",
             line_spacing=1.18, valign="middle")
        if i < len(items) - 1:
            prims.append(_p("line", 600, y + 76, 880, 1.5,
                            points=[[600, y + 76], [1480, y + 76]],
                            line="$border", line_width=1.2))
        y += 92
    return prims


def _agenda(slide, theme):
    prims = _base(slide, theme, "Mục lục / Chuyển phần")
    items = [str(i) for i in (slide.get("bullets") or [])][:5]
    if items:
        # Editorial mặc định: số lớn bên trái, hàng chữ có đường kẻ.
        prims.append(_p("rect", X, TOP, 10, BOT - TOP, fill="$accent"))
        row = (BOT - TOP) / len(items)
        for i, item in enumerate(items):
            y = TOP + i * row
            _txt(prims, X + 44, y + 6, 150, row - 12, f"{i+1:02d}", 44, bold=True,
                 color="$accent", valign="middle")
            _txt(prims, X + 224, y + 6, W - 260, row - 12, item, 21, bold=True,
                 color="$text", line_spacing=1.2, valign="middle")
            if i < len(items) - 1:
                prims.append(_p("line", X + 44, y + row, W - 44, 1.5,
                                points=[[X + 44, y + row], [X + W, y + row]],
                                line="$border", line_width=1.2))
        return prims
    if not items:
        items = ["Tổng quan", "Phân tích", "Giải pháp", "Quyết định"]
    n = len(items)
    cols = 2 if n > 3 else n
    rows = math.ceil(n / cols)
    gw, gh = (W - 28 * (cols - 1)) / cols, (BOT - TOP - 24 * (rows - 1)) / rows
    for i, item in enumerate(items):
        r, c = divmod(i, cols)
        x, y = X + c * (gw + 28), TOP + r * (gh + 24)
        _card(prims, x, y, gw, gh)
        prims.append(_p("ellipse", x + 28, y + 28, 64, 64, fill="$accent"))
        _txt(prims, x + 28, y + 42, 64, 40, f"{i+1:02d}", 24, bold=True, color="#FFFFFF", align="center", valign="middle")
        _txt(prims, x + 122, y + 26, gw - 152, gh - 52, item, 17, bold=True, color="$text", line_spacing=1.22, valign="middle")
    return prims


def _kpi(slide, theme):
    prims = _base(slide, theme, "KPI điều hành")
    kpis = [k for k in (slide.get("kpis") or []) if isinstance(k, dict)][:4]
    if not kpis:
        _bullets(prims, slide.get("bullets"), X, TOP + 20, W, 520, 19)
        return prims
    n = len(kpis)
    gap = 24.0
    cw = (W - gap * (n - 1)) / n
    ch = 430.0 if slide.get("bullets") else 560.0
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    for i, k in enumerate(kpis):
        x = X + i * (cw + gap)
        r = _rag(k.get("rag"))
        # Typographic, không hộp thẻ đều: rule màu trên + hairline ngăn cột.
        prims.append(_p("rect", x, TOP, cw, 8, fill=RAG[r]))
        if i:
            prims.append(_p("line", x - gap / 2, TOP + 24, 1.5, ch - 24,
                            points=[[x - gap / 2, TOP + 24], [x - gap / 2, TOP + ch]],
                            line="$border", line_width=1.2))
        _txt(prims, x + 26, TOP + 34, cw - 196, 58, str(k.get("label") or "KPI"), 15, bold=True, color="$muted", line_spacing=1.15)
        val = f"{k.get('value', '—')} {k.get('unit', '')}".strip()
        _txt(prims, x + 26, TOP + 104, cw - 52, 92, val, 52 if len(val) <= 8 else (44 if len(val) <= 11 else 34), bold=True, color="$text", valign="middle")
        if k.get("delta"):
            _txt(prims, x + 26, TOP + 208, cw - 52, 40, str(k["delta"]), 14, bold=True, color=RAG[r], font="Consolas")
        if k.get("target"):
            _txt(prims, x + 26, TOP + 250, cw - 52, 40, str(k["target"]), 13.5, color="$muted")
        spark = [float(v) for v in (k.get("sparkline") or []) if isinstance(v, (int, float))]
        if len(spark) >= 2 and not k.get("reason"):
            lo, hi = min(spark), max(spark)
            bw = (cw - 52) / len(spark)
            spark_base = TOP + ch - 56
            for j, v in enumerate(spark):
                bh = 12 + 34 * ((v - lo) / (hi - lo) if hi > lo else 0.5)
                prims.append(_p("rect", x + 26 + j * bw + 3, spark_base - bh, bw - 6, bh,
                                fill=palette[i % len(palette)], alpha=0.35 + 0.65 * (j + 1) / len(spark)))
        prog = k.get("progress")
        if isinstance(prog, (int, float)) and len(spark) < 2:
            prims.append(_p("round_rect", x + 26, TOP + ch - 92, cw - 52, 14, fill="$surface_alt", radius=7))
            prims.append(_p("round_rect", x + 26, TOP + ch - 92, max(14.0, (cw - 52) * min(100.0, float(prog)) / 100.0), 14, fill=RAG[r], radius=7))
        if k.get("reason"):
            _txt(prims, x + 26, TOP + ch - 66, cw - 52, 56, str(k["reason"]), 12.5, color="$muted", line_spacing=1.15)
        _chip(prims, x + cw - 158, TOP + 30, r)
    if slide.get("bullets"):
        _card(prims, X, TOP + ch + 24, W, BOT - TOP - ch - 24, fill="$surface_alt")
        _bullets(prims, slide.get("bullets"), X + 30, TOP + ch + 40, W - 60, BOT - TOP - ch - 56, 15, max_items=3)
    return prims


def _chart(slide, theme):
    prims = _base(slide, theme, "Biểu đồ & nhận định")
    chart = slide.get("chart") if isinstance(slide.get("chart"), dict) else {}
    cats = [str(c) for c in (chart.get("categories") or [])][:8]
    series = [s for s in (chart.get("series") or []) if isinstance(s, dict)][:4]
    bullets = slide.get("bullets") or []
    chart_w = 980.0 if bullets else W
    _card(prims, X, TOP, chart_w, BOT - TOP)
    _txt(prims, X + 30, TOP + 22, chart_w - 60, 40, str(chart.get("title") or "Biểu đồ"), 17, bold=True, color="$text")
    palette = theme.get("chart_palette") or ["#B5381A", "#1E4D5C", "#8A6216", "#2E6B4E"]
    ctype = str(chart.get("type") or "column").lower()
    prims.append(_p("chart", X + 24, TOP + 104, chart_w - 48, BOT - TOP - 128,
                    chart={"type": ctype, "categories": cats,
                           "series": [{"name": str(sr.get("name") or f"Chuỗi {i+1}"),
                                       "values": [float(v or 0) for v in (sr.get("values") or [])]}
                                      for i, sr in enumerate(series)],
                           "palette": palette}))
    target = chart.get("target_value")
    if isinstance(target, (int, float)) and ctype != "pie" and series:
        vals = [float(v) for sr in series for v in (sr.get("values") or []) if isinstance(v, (int, float))]
        vmax = max(vals + [float(target), 1.0]) * 1.12
        plot_y, plot_h = TOP + 150, BOT - TOP - 260
        ty = plot_y + plot_h - plot_h * float(target) / vmax
        prims.append(_p("line", X + 90, ty, chart_w - 150, 2,
                        points=[[X + 90, ty], [X + chart_w - 60, ty]],
                        line="$accent", line_width=2.4, dash="dash"))
        _txt(prims, X + 96, ty - 34, 340, 30,
             str(chart.get("target_label") or f"Mục tiêu {target:g}"), 12.5,
             bold=True, color="$accent", align="left")
    if chart.get("annotation"):
        _txt(prims, X + 30, TOP + 66, chart_w - 60, 36, str(chart["annotation"]), 13.5, bold=True, color="$accent")
    if bullets:
        bx = X + chart_w + 28
        prims.append(_p("rect", bx, TOP, W - chart_w - 28, BOT - TOP, fill="$surface_alt"))
        prims.append(_p("rect", bx, TOP, 10, BOT - TOP, fill="$accent"))
        _txt(prims, bx + 34, TOP + 24, W - chart_w - 90, 40, "NHẬN ĐỊNH", 15, bold=True, color="$accent")
        _bullets(prims, bullets, bx + 28, TOP + 88, W - chart_w - 84, BOT - TOP - 116, 15, max_items=5)
    return prims


def _table_grid(prims, headers, rows, x, y, w, h, highlight=()):
    headers = [str(v) for v in headers][:8]
    rows = [[str(c) for c in r] for r in rows][:8]
    if headers:
        prims.append(_p("table", x, y, w, min(h, (len(rows) + 1) * 64.0), headers=headers, rows=rows,
                        highlight_rows=sorted(highlight)))


def _table(slide, theme):
    prims = _base(slide, theme, "Bảng số liệu")
    table = slide.get("table") if isinstance(slide.get("table"), dict) else {}
    bullets = slide.get("bullets") or []
    th = 440.0 if bullets else BOT - TOP
    _table_grid(prims, table.get("headers") or [], table.get("rows") or [], X, TOP, W, th,
                highlight=set(table.get("highlight_rows") or []))
    if bullets:
        _card(prims, X, TOP + th + 24, W, BOT - TOP - th - 24, fill="$surface_alt")
        _bullets(prims, bullets, X + 30, TOP + th + 40, W - 60, BOT - TOP - th - 56, 15, max_items=3)
    return prims


def _two_col(slide, theme, kicker="Phân tích hai cột"):
    prims = _base(slide, theme, kicker)
    widths = [(W - 28) / 2] * 2 if str(slide.get("variant") or "") == "symmetric" else [W * 0.58 - 14, W * 0.42 - 14]
    xs = [X, X + widths[0] + 28]
    for i, (title, items) in enumerate([
        (slide.get("left_title") or "Cột trái", slide.get("left_bullets") or []),
        (slide.get("right_title") or "Cột phải", slide.get("right_bullets") or []),
    ]):
        x, cw = xs[i], widths[i]
        _card(prims, x, TOP, cw, BOT - TOP)
        prims.append(_p("rect", x, TOP, cw, 12, fill="$accent" if i == 0 else "$accent2"))
        _txt(prims, x + 30, TOP + 34, cw - 60, 76, str(title), 20, bold=True, color="$text", line_spacing=1.15)
        _bullets(prims, items, x + 30, TOP + 132, cw - 60, BOT - TOP - 164, 16, max_items=5)
    return prims


def _risk(slide, theme):
    prims = _base(slide, theme, "Rủi ro & hành động")
    risks = [r for r in (slide.get("risks") or []) if isinstance(r, dict)][:6]
    headers = ["Rủi ro", "Tác động", "Mức", "Hành động", "Chủ trì", "Hạn"]
    rows = [[r.get("risk", ""), r.get("impact", ""), RAG_LABEL[_rag(r.get("rag"))],
             r.get("action", ""), r.get("owner", ""), r.get("deadline", "")] for r in risks]
    counts = {k: sum(1 for r in risks if _rag(r.get("rag")) == k) for k in ("red", "amber", "green")}
    labels = {"red": "NGUY CƠ", "amber": "CẢNH BÁO", "green": "ĐẠT"}
    cw = (W - 48) / 3
    for i, k in enumerate(("red", "amber", "green")):
        x = X + i * (cw + 24)
        _card(prims, x, TOP, cw, 74, fill="$surface")
        prims.append(_p("ellipse", x + 24, TOP + 20, 34, 34, fill=RAG[k]))
        _txt(prims, x + 74, TOP + 14, cw - 98, 48, f"{counts[k]} · {labels[k]}", 17,
             bold=True, color="$text", valign="middle")
    _table_grid(prims, headers, rows, X, TOP + 98, W, 380,
                highlight={i for i, r in enumerate(risks) if _rag(r.get("rag")) == "red"})
    bullets = slide.get("bullets") or []
    if bullets:
        _card(prims, X, BOT - 76, W, 76, fill="$surface_alt")
        prims.append(_p("rect", X, BOT - 76, 10, 76, fill="$accent"))
        _txt(prims, X + 30, BOT - 64, 170, 52, "KIỂM SOÁT", 14, bold=True, color="$accent", valign="middle")
        _txt(prims, X + 210, BOT - 64, W - 240, 52, " · ".join(str(b) for b in bullets[:2]),
             14.5, color="$text", valign="middle", line_spacing=1.2)
    return prims


def _code(slide, theme):
    prims = _base(slide, theme, "Hướng dẫn & mã nguồn")
    block = slide.get("code_block") if isinstance(slide.get("code_block"), dict) else {}
    code = str(block.get("code") or slide.get("code") or "")
    lines = code.splitlines()[:16]
    cw = 920.0
    _card(prims, X, TOP, cw, BOT - TOP, fill="#111827", line="#111827")
    _txt(prims, X + 28, TOP + 20, cw - 56, 36,
         f"{block.get('filename') or 'code'}  //  {str(block.get('language') or '').upper()}",
         13, bold=True, color="#FBBF24", font="Consolas")
    _txt(prims, X + 28, TOP + 72, cw - 56, BOT - TOP - 96, "\n".join(lines), 14.5,
         color="#E5E7EB", font="Consolas", line_spacing=1.28)
    bx = X + cw + 28
    _card(prims, bx, TOP, W - cw - 28, BOT - TOP, fill="$surface_alt")
    _txt(prims, bx + 28, TOP + 24, W - cw - 84, 70, str(slide.get("right_title") or "Tham số & luồng xử lý"),
         18, bold=True, color="$text", line_spacing=1.15)
    _bullets(prims, slide.get("bullets"), bx + 28, TOP + 112, W - cw - 84, BOT - TOP - 140, 15, max_items=5)
    return prims


def _image_caption(slide, theme):
    prims = _base(slide, theme, "Ảnh & chú thích")
    callouts = [c for c in (slide.get("callouts") or []) if isinstance(c, dict)][:6]
    iw = 900.0
    _card(prims, X, TOP, iw, BOT - TOP, fill="$surface_alt")
    prims.append(_p("icon", X + iw / 2 - 90, TOP + 150, 180, 180, name="factory", line="$accent", line_width=2.4))
    _txt(prims, X + 50, BOT - 92, iw - 100, 72, str(slide.get("image_caption") or "Ảnh hiện trường"),
         17, bold=True, color="$muted", align="center", line_spacing=1.25)
    for i, c in enumerate(callouts):
        cx = X + iw * min(95.0, max(5.0, float(c.get("x") or 50))) / 100.0
        cy = TOP + (BOT - TOP) * min(92.0, max(8.0, float(c.get("y") or 50))) / 100.0
        r = _rag(c.get("rag"))
        prims.append(_p("ellipse", cx - 24, cy - 24, 48, 48, fill=RAG[r]))
        _txt(prims, cx - 24, cy - 15, 48, 32, str(c.get("num") or i + 1), 17, bold=True, color="#FFFFFF", align="center", valign="middle")
    bx = X + iw + 28
    _card(prims, bx, TOP, W - iw - 28, BOT - TOP)
    _txt(prims, bx + 28, TOP + 24, W - iw - 84, 66, str(slide.get("caption_title") or "Chú thích"),
         18, bold=True, color="$text", line_spacing=1.15)
    if callouts:
        items = [f"{c.get('num') or i+1}. {c.get('part','')} — {c.get('spec','')} [{c.get('status','')}]"
                 for i, c in enumerate(callouts)]
        _bullets(prims, items, bx + 28, TOP + 108, W - iw - 84, BOT - TOP - 136, 14.5, max_items=6)
    else:
        _bullets(prims, slide.get("bullets"), bx + 28, TOP + 108, W - iw - 84, BOT - TOP - 136, 15, max_items=5)
    return prims


def _conclusion(slide, theme, kicker="Kết luận & quyết định"):
    prims = _base(slide, theme, kicker)
    items = [str(i) for i in (slide.get("bullets") or slide.get("recommendations") or [])][:5]
    if items and str(slide.get("variant") or "") != "cards":
        prims.append(_p("rect", X, TOP, 560, BOT - TOP, fill="$accent"))
        _txt(prims, X + 40, TOP + 44, 480, 60, "QUYẾT ĐỊNH", 15, bold=True, color="#FFFFFF")
        _txt(prims, X + 40, TOP + 116, 480, BOT - TOP - 170,
             str(slide.get("conclusion") or items[0]), 30, bold=True,
             color="#FFFFFF", line_spacing=1.18)
        bx = X + 604
        row = (BOT - TOP) / max(1, len(items))
        for i, item in enumerate(items):
            y = TOP + i * row
            prims.append(_p("ellipse", bx, y + 10, 52, 52, fill="$accent"))
            _txt(prims, bx, y + 20, 52, 34, str(i + 1), 20, bold=True,
                 color="#FFFFFF", align="center", valign="middle")
            _txt(prims, bx + 76, y + 4, W - 604 - 76, row - 10, item, 17,
                 bold=True, color="$text", line_spacing=1.22, valign="middle")
        return prims
    if not items:
        items = [str(slide.get("conclusion") or "")]
    n = len(items)
    gap = 24.0
    cw = (W - gap * (n - 1)) / n if n <= 3 else (W - gap) / 2
    rows = 1 if n <= 3 else math.ceil(n / 2)
    ch = (BOT - TOP - gap * (rows - 1)) / rows
    for i, item in enumerate(items):
        r, c = divmod(i, n if n <= 3 else 2)
        x, y = X + c * (cw + gap), TOP + r * (ch + gap)
        _card(prims, x, y, cw, ch, fill="$surface_alt" if i % 2 else "$surface")
        prims.append(_p("ellipse", x + 28, y + 28, 58, 58, fill="$accent"))
        _txt(prims, x + 28, y + 40, 58, 36, str(i + 1), 24, bold=True, color="#FFFFFF", align="center", valign="middle")
        _txt(prims, x + 28, y + 112, cw - 56, ch - 140, item, 17, bold=True, color="$text", line_spacing=1.28)
    return prims


def _appendix(slide, theme):
    prims = _base(slide, theme, "Phụ lục & tham chiếu")
    items = [str(i) for i in (slide.get("bullets") or []) if str(i).strip()][:8]
    if len(items) > 3:
        half = (len(items) + 1) // 2
        for c, part in enumerate((items[:half], items[half:])):
            x = X + c * ((W - 28) / 2 + 28)
            _card(prims, x, TOP, (W - 28) / 2, BOT - TOP)
            _bullets(prims, part, x + 32, TOP + 34, (W - 28) / 2 - 64,
                     BOT - TOP - 68, 16, max_items=4)
        return prims
    _card(prims, X, TOP, W, BOT - TOP)
    _bullets(prims, items, X + 36, TOP + 34, W - 72, BOT - TOP - 68, 16.5, max_items=8)
    return prims


def _spec(slide, theme):
    prims = _base(slide, theme, "Thông số kỹ thuật")
    meta = slide.get("spec_meta") if isinstance(slide.get("spec_meta"), dict) else {}
    if meta:
        _card(prims, X, TOP, W, 76, fill="$surface_alt")
        _txt(prims, X + 28, TOP + 14, W - 56, 52,
             "   ·   ".join(f"{k}: {v}" for k, v in meta.items()), 14.5, bold=True, color="$text", valign="middle")
    groups = [g for g in (slide.get("spec_groups") or []) if isinstance(g, dict)][:3]
    y0 = TOP + (100 if meta else 0)
    if not groups:
        _bullets(prims, slide.get("bullets"), X, y0 + 10, W, BOT - y0 - 20, 17)
        return prims
    gap = 24.0
    gw = (W - gap * (len(groups) - 1)) / len(groups)
    for gi, group in enumerate(groups):
        x = X + gi * (gw + gap)
        _card(prims, x, y0, gw, BOT - y0)
        prims.append(_p("rect", x, y0, gw, 12, fill="$accent"))
        _txt(prims, x + 26, y0 + 30, gw - 52, 58, str(group.get("group") or f"Nhóm {gi+1}"),
             18, bold=True, color="$text", line_spacing=1.15)
        items = [i for i in (group.get("items") or []) if isinstance(i, dict)][:6]
        iy = y0 + 108
        row = (BOT - iy - 16) / max(1, len(items))
        for item in items:
            _txt(prims, x + 26, iy, gw - 52, 28, str(item.get("name") or ""), 13, color="$muted")
            val = f"{item.get('value','')} {item.get('unit','')}".strip()
            _txt(prims, x + 26, iy + 26, min(320.0, gw - 52), 34, val, 19, bold=True, color="$text")
            if item.get("note"):
                _txt(prims, x + 356, iy + 30, gw - 382, 30, str(item["note"]), 11.5, color="$muted")
            iy += row
    return prims


def _measurement(slide, theme):
    prims = _base(slide, theme, "Kết quả đo & dung sai")
    items = [m for m in (slide.get("measurements") or []) if isinstance(m, dict)][:6]
    if not items:
        _bullets(prims, slide.get("bullets"), X, TOP + 10, W, 520, 17)
        return prims
    row = (BOT - TOP) / len(items)
    for i, m in enumerate(items):
        y = TOP + i * row
        r = _rag(m.get("rag") or m.get("status"))
        _card(prims, X, y, W, row - 14)
        _txt(prims, X + 28, y + 16, 430, row - 32, str(m.get("name") or ""), 16, bold=True, color="$text", valign="middle", line_spacing=1.15)
        val, lsl, usl = float(m.get("value") or 0), float(m.get("lsl") or 0), float(m.get("usl") or 0)
        lo, hi = min(lsl, val), max(usl, val)
        span = (hi - lo) or 1.0
        bx, bw = X + 500, 560.0
        prims.append(_p("round_rect", bx, y + row / 2 - 13, bw, 26, fill="$surface_alt", radius=13))
        gx = bx + bw * (lsl - lo) / span
        gw = max(10.0, bw * (usl - lsl) / span)
        prims.append(_p("round_rect", gx, y + row / 2 - 13, gw, 26, fill="#BFE8CF", radius=13))
        vx = bx + bw * (val - lo) / span
        prims.append(_p("ellipse", vx - 17, y + row / 2 - 17, 34, 34, fill=RAG[r], line="#FFFFFF", line_width=2.5))
        _txt(prims, bx, y + row - 42, bw, 28, f"LSL {lsl:g}        {val:g} {m.get('unit','')}        USL {usl:g}",
             12, bold=True, color="$muted", align="center", font="Consolas")
        _chip(prims, X + W - 330, y + 18, r, str(m.get("status") or ""))
        if m.get("note"):
            _txt(prims, X + W - 330, y + 62, 300, row - 76, str(m["note"]), 12.5, color="$muted", line_spacing=1.15)
    return prims


def _tolerance(slide, theme):
    prims = _base(slide, theme, "Bảng đặc tính & dung sai")
    items = [t for t in (slide.get("tolerances") or []) if isinstance(t, dict)][:8]
    headers = ["Mã · Đặc tính", "Danh định", "LSL", "USL", "Thực đo", "Lệch", "Đơn vị", "Trạng thái"]
    rows = [[f"{t.get('code','')} · {t.get('feature','')}", t.get("nominal", ""), t.get("lsl", ""),
             t.get("usl", ""), t.get("actual", ""), t.get("deviation", ""), t.get("unit", ""),
             t.get("status", "")] for t in items]
    _table_grid(prims, headers, rows, X, TOP, W, BOT - TOP,
                highlight={i for i, t in enumerate(items) if _rag(t.get("rag") or t.get("status")) == "red"})
    return prims


def _fmea(slide, theme):
    prims = _base(slide, theme, "FMEA — rủi ro & biện pháp")
    items = [f for f in (slide.get("fmea_items") or []) if isinstance(f, dict)][:6]
    headers = ["Mã", "Dạng lỗi", "Nguyên nhân", "Mức độ", "Biện pháp", "Chủ trì"]
    rows = [[f.get("id", ""), f.get("failure", ""), f.get("cause", ""), f.get("severity", ""),
             f.get("mitigation", ""), f.get("owner", "")] for f in items]
    _table_grid(prims, headers, rows, X, TOP, W, BOT - TOP,
                highlight={i for i, f in enumerate(items) if _rag(f.get("rag")) == "red"})
    return prims


def _tech_conclusion(slide, theme):
    prims = _base(slide, theme, "Kết luận kỹ thuật")
    verdict = slide.get("tech_verdict") if isinstance(slide.get("tech_verdict"), dict) else {}
    r = _rag(verdict.get("rag") or verdict.get("status"))
    _card(prims, X, TOP, 560, 300, fill=RAG_BG[r], line=RAG[r])
    _txt(prims, X + 32, TOP + 30, 496, 70, str(verdict.get("status") or "KẾT LUẬN").upper(), 30, bold=True, color=RAG[r])
    _txt(prims, X + 32, TOP + 112, 496, 60, str(verdict.get("score_label") or ""), 16, bold=True, color="$text", line_spacing=1.2)
    _txt(prims, X + 32, TOP + 182, 496, 100, str(verdict.get("summary") or slide.get("conclusion") or ""),
         14.5, color="$text", line_spacing=1.25)
    bx = X + 592
    _card(prims, bx, TOP, W - 592, 300)
    _txt(prims, bx + 30, TOP + 24, W - 652, 40, "Khuyến nghị bắt buộc", 18, bold=True, color="$text")
    _bullets(prims, slide.get("recommendations"), bx + 30, TOP + 82, W - 652, 200, 14.5, max_items=4)
    _card(prims, X, TOP + 328, W, BOT - TOP - 328, fill="$surface_alt")
    _txt(prims, X + 30, TOP + 350, W - 60, 40, "GIỚI HẠN ÁP DỤNG", 18, bold=True, color="$text")
    _bullets(prims, slide.get("limitations"), X + 30, TOP + 404, W - 60, BOT - TOP - 440, 15, max_items=4)
    if verdict.get("signoff"):
        _txt(prims, X + 30, BOT - 44, W - 60, 32, str(verdict["signoff"]), 12, bold=True, color="$muted", font="Consolas")
    return prims


def compile_layout_scene(slide: dict, theme: dict, number: int = 1, total: int = 1) -> list[dict]:
    """Biên dịch mọi layout thường/kỹ thuật thành primitive scene 1600x900."""
    layout = str(slide.get("layout") or "agenda").lower()
    if layout == "cover":
        cover_slide = dict(slide); cover_slide["bullets"] = []
        return _gen_cover(slide, theme, {})
    if layout == "section":
        prims = _section(slide, theme)
        if slide.get("source"):
            _txt(prims, 72, 852, 400, 30, str(slide["source"]), 10.5,
                 color="#FFFFFF" if theme.get("is_light", True) else "$muted")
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
        prims = _base(slide, theme, layout)
        _bullets(prims, slide.get("bullets"), X + 10, TOP + 20, W - 20, 520, 19, max_items=7)
    _footer(prims, slide, number, total)
    return prims
