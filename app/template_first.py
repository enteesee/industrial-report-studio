"""Template-first Scene Compiler — hướng kiến trúc mới (nghiên cứu 29/12/2026).

Trí tuệ thẩm mỹ nằm trong thư viện layout/exhibit do app thiết kế sẵn;
model yếu (Qwen Flash) chỉ làm 4 việc: (a) ghost deck + action title,
(b) chọn layout ID từ shortlist rule-based, (c) điền slot theo ngân sách
ký tự/dòng/số mục cứng, (d) chọn icon/asset ID từ thư viện local.
Đóng băng freeform: không tọa độ/màu/font/CSS/SVG tự do từ model.
Một scene duy nhất (app.graphics.compile_scene) cho live view + PPTX native.
"""
from __future__ import annotations

import copy
import re
from typing import Any

# ---------------------------------------------------------------- thư viện
# Ngân sách slot cứng theo layout: validator cắt/từ chối, không patch thẩm mỹ.
_SLOT = {"title": 92, "conclusion": 150, "bullets": 6, "bullet_chars": 96,
         "kpis": 4, "steps": 5, "milestones": 5, "table_rows": 8,
         "table_cols": 8, "chart_cats": 8, "chart_series": 4}

LAYOUT_LIBRARY: dict[str, dict[str, Any]] = {
    "cover":          {"role": "cover", "name": "Bìa full-bleed", "slots": {**_SLOT, "title": 84, "bullets": 4, "bullet_chars": 56}},
    "agenda":         {"role": "agenda", "name": "Mục lục editorial", "slots": {**_SLOT, "bullets": 5, "bullet_chars": 88}},
    "section":        {"role": "section", "name": "Chuyển phần số lớn", "slots": {**_SLOT, "title": 68, "bullets": 4, "bullet_chars": 82}},
    "kpi":            {"role": "executive", "name": "KPI typographic + sparkline", "slots": {**_SLOT, "bullets": 3}},
    "chart":          {"role": "exhibit", "name": "Exhibit biểu đồ nhãn trực tiếp", "slots": {**_SLOT, "bullets": 5, "bullet_chars": 84}},
    "table":          {"role": "exhibit", "name": "Bảng exhibit", "slots": {**_SLOT, "bullets": 3}},
    "two-col":        {"role": "analysis", "name": "Hai cột bất đối xứng", "slots": {**_SLOT, "bullets": 5}},
    "comparison":     {"role": "analysis", "name": "So sánh A/B", "slots": {**_SLOT, "bullets": 5}},
    "process":        {"role": "diagram", "name": "Quy trình chevron", "slots": _SLOT},
    "timeline":       {"role": "diagram", "name": "Timeline/Gantt mốc", "slots": _SLOT},
    "risk-action":    {"role": "exhibit", "name": "Rủi ro & hành động", "slots": {**_SLOT, "bullets": 2}},
    "image-caption":  {"role": "exhibit", "name": "Ảnh + callout đánh số", "slots": _SLOT},
    "code":           {"role": "technical", "name": "Code + giải thích", "slots": {**_SLOT, "bullets": 5}},
    "conclusion":     {"role": "decision", "name": "Kết luận khối quyết định", "slots": {**_SLOT, "bullets": 5, "bullet_chars": 110}},
    "appendix":       {"role": "appendix", "name": "Phụ lục hai cột", "slots": {**_SLOT, "bullets": 8}},
    "spec-sheet":     {"role": "technical", "name": "Spec sheet nameplate", "slots": _SLOT},
    "system-diagram": {"role": "diagram", "name": "Sơ đồ hệ thống", "slots": _SLOT},
    "measurement":    {"role": "technical", "name": "Đo kiểm dung sai", "slots": _SLOT},
    "tolerance-table": {"role": "technical", "name": "Bảng dung sai", "slots": _SLOT},
    "fmea":           {"role": "technical", "name": "FMEA", "slots": _SLOT},
    "tech-conclusion": {"role": "decision", "name": "Kết luận kỹ thuật", "slots": _SLOT},
    "graphic":        {"role": "diagram", "name": "Sơ đồ cấu trúc (kind khóa)", "slots": _SLOT},
}
LAYOUT_IDS = tuple(LAYOUT_LIBRARY)

# Icon/asset local: model chỉ chọn ID, app vẽ. Asset = chất liệu tiền render
# bằng primitive (pattern/duotone panel), không ảnh mạng, chạy offline.
ICON_LIBRARY = ("factory", "gauge", "gear", "bolt", "shield", "check", "warning",
                "chart", "wrench", "sensor", "motor", "valve", "thermo", "press",
                "drop", "clock", "brain", "cpu", "database", "cloud", "api",
                "server", "network", "code", "lens", "camera", "plc", "robot")
ASSET_LIBRARY = {
    "ink-panel": "Panel mực full-bleed + vòng contour",
    "blueprint-grid": "Lưới bản vẽ CAD",
    "dot-matrix": "Ma trận điểm kỹ thuật",
    "duotone-bands": "Dải duotone thương hiệu",
    "editorial-rules": "Đường kẻ tạp chí",
    "data-ticks": "Vạch dữ liệu terminal",
    "swiss-blocks": "Khối Swiss",
}
_ROLE_ASSET = {"cover": "ink-panel", "section": "duotone-bands",
               "technical": "blueprint-grid", "diagram": "dot-matrix",
               "exhibit": "editorial-rules", "executive": "data-ticks"}


def shortlist_layouts(slide: dict[str, Any], index: int = 0, total: int = 1) -> list[str]:
    """Rule-based thu hẹp 2–3 layout/slide theo vai trò + hình dạng dữ liệu."""
    s = slide if isinstance(slide, dict) else {}
    if index == 0:
        return ["cover"]
    if index == total - 1 and total > 3:
        return ["conclusion", "tech-conclusion", "appendix"]
    out: list[str] = []
    if s.get("kpis"):
        out += ["kpi", "chart"]
    if isinstance(s.get("chart"), dict) and s["chart"].get("series"):
        out += ["chart", "kpi"]
    if isinstance(s.get("table"), dict) and s["table"].get("rows"):
        out += ["table", "risk-action"]
    if s.get("steps"):
        out += ["process", "timeline"]
    if s.get("milestones"):
        out += ["timeline", "process"]
    if s.get("risks"):
        out += ["risk-action", "table"]
    if s.get("code_block") or s.get("code"):
        out += ["code"]
    if s.get("spec_groups"):
        out += ["spec-sheet", "tolerance-table"]
    if s.get("measurements"):
        out += ["measurement", "tolerance-table"]
    if s.get("fmea_items"):
        out += ["fmea", "risk-action"]
    if s.get("diagram") or s.get("graphic_spec"):
        out += ["graphic", "system-diagram"]
    if s.get("left_bullets") or s.get("right_bullets"):
        out += ["comparison", "two-col"]
    if s.get("callouts") or s.get("vision_boxes") or s.get("image_caption") or s.get("image_path"):
        out += ["image-caption", "spec-sheet"]
    role = str(s.get("role") or "").lower()
    if role in ("section", "chuyển phần"):
        out = ["section", "agenda"]
    if role in ("agenda", "mục lục"):
        out = ["agenda", "section"]
    if not out:
        if s.get("bullets"):
            out = ["two-col", "agenda", "conclusion"]
        else:
            out = ["conclusion", "two-col", "agenda"]
    seen: list[str] = []
    for x in out:
        if x in LAYOUT_LIBRARY and x not in seen:
            seen.append(x)
    return seen[:3]


def _clip(text: Any, limit: int) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    return (cut or t[:limit]) + "…"


def enforce_slot_budgets(slide: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Cắt slot vượt ngân sách cứng; trả (slide, danh sách sửa)."""
    s = copy.deepcopy(slide)
    layout = str(s.get("layout") or "agenda").lower()
    budget = LAYOUT_LIBRARY.get(layout, LAYOUT_LIBRARY["agenda"])["slots"]
    fixes: list[str] = []
    for field in ("title", "conclusion"):
        if len(str(s.get(field) or "")) > budget[field]:
            s[field] = _clip(s[field], budget[field]); fixes.append(f"{field} cắt còn {budget[field]} ký tự")
    for field in ("bullets", "left_bullets", "right_bullets"):
        items = [str(b) for b in (s.get(field) or []) if str(b).strip()]
        clipped = [_clip(b, budget["bullet_chars"]) for b in items[:budget["bullets"]]]
        if clipped != items:
            fixes.append(f"{field} giới hạn {budget['bullets']} mục × {budget['bullet_chars']} ký tự")
        if field in s or clipped:
            s[field] = clipped
    for field, key in (("kpis", "kpis"), ("steps", "steps"), ("milestones", "milestones")):
        if isinstance(s.get(field), list) and len(s[field]) > budget[key]:
            s[field] = s[field][:budget[key]]; fixes.append(f"{field} giới hạn {budget[key]}")
    chart = s.get("chart")
    if isinstance(chart, dict):
        cats = list(chart.get("categories") or [])[:budget["chart_cats"]]
        chart["categories"] = cats
        chart["series"] = [dict(sr, values=list(sr.get("values") or [])[:len(cats)])
                           for sr in (chart.get("series") or [])[:budget["chart_series"]] if isinstance(sr, dict)]
    table = s.get("table")
    if isinstance(table, dict):
        table["headers"] = list(table.get("headers") or [])[:budget["table_cols"]]
        table["rows"] = [list(r)[:budget["table_cols"]] for r in (table.get("rows") or [])[:budget["table_rows"]]]
    return s, fixes


def _has_layout_payload(slide: dict[str, Any], layout: str) -> bool:
    """Kiểm tra slide có dữ liệu thật để render layout đó không — tránh tạo slide rỗng."""
    if layout == "kpi":
        return bool(slide.get("kpis"))
    if layout == "chart":
        ch = slide.get("chart")
        return isinstance(ch, dict) and bool(ch.get("series"))
    if layout == "table":
        tb = slide.get("table")
        return isinstance(tb, dict) and bool(tb.get("headers") or tb.get("rows"))
    if layout == "process":
        return bool(slide.get("steps"))
    if layout == "timeline":
        return bool(slide.get("milestones"))
    if layout == "risk-action":
        return bool(slide.get("risks") or (isinstance(slide.get("table"), dict) and slide["table"].get("rows")))
    if layout == "code":
        return bool(slide.get("code_block") or slide.get("code"))
    if layout == "spec-sheet":
        return bool(slide.get("spec_groups") or slide.get("spec_meta"))
    if layout == "measurement":
        return bool(slide.get("measurements"))
    if layout == "tolerance-table":
        return bool(slide.get("tolerances") or (isinstance(slide.get("table"), dict) and slide["table"].get("rows")))
    if layout == "fmea":
        return bool(slide.get("fmea_items") or slide.get("risks"))
    if layout == "system-diagram":
        return bool(slide.get("diagram") or slide.get("graphic_spec"))
    if layout == "graphic":
        return isinstance(slide.get("graphic_spec"), dict) and bool(slide["graphic_spec"].get("kind"))
    if layout in ("two-col", "comparison"):
        return bool(slide.get("left_bullets") or slide.get("right_bullets") or slide.get("bullets"))
    if layout == "image-caption":
        return bool(slide.get("callouts") or slide.get("vision_boxes") or slide.get("image_caption") or slide.get("image_path") or slide.get("bullets"))
    return True


def _ensure_layout_content_ready(slide: dict[str, Any], layout: str) -> None:
    """Bảo đảm không bao giờ mất nội dung khi layout là two-col/comparison/conclusion."""
    if layout in ("two-col", "comparison"):
        if not slide.get("left_bullets") and not slide.get("right_bullets") and slide.get("bullets"):
            items = [str(b).strip() for b in slide["bullets"] if str(b).strip()]
            if len(items) >= 2:
                mid = (len(items) + 1) // 2
                slide["left_bullets"] = items[:mid]
                slide["right_bullets"] = items[mid:]
                if not slide.get("left_title"):
                    slide["left_title"] = "Điểm chính" if layout == "two-col" else "Hiện trạng / Phương án A"
                if not slide.get("right_title"):
                    slide["right_title"] = "Phân tích & tác động" if layout == "two-col" else "Đề xuất / Phương án B"
            elif len(items) == 1:
                slide["left_bullets"] = items
                if slide.get("conclusion") and not slide.get("right_bullets"):
                    slide["right_bullets"] = [str(slide["conclusion"])]
    elif layout == "conclusion":
        if not slide.get("bullets") and slide.get("recommendations"):
            slide["bullets"] = list(slide["recommendations"])


def apply_template_first_single(
    raw: dict[str, Any],
    *,
    index: int = 0,
    total: int = 1,
    prev_layouts: list[str] | None = None,
    section_no: int = 0,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Áp template-first + cầu nối visual_intent cho ĐÚNG 1 slide với chỉ số thực
    (dùng chung cho cả realtime streaming từng slide lẫn batch cả deck)."""
    prev = list(prev_layouts or [])
    s = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    fixes: list[str] = []
    freeform_dropped = 0
    if s.pop("graphics", None):
        freeform_dropped = 1
    for banned in ("css", "svg", "coordinates", "custom_colors", "custom_fonts"):
        s.pop(banned, None)

    shortlist = shortlist_layouts(s, index, total)
    layout = str(s.get("layout") or "").lower()
    if layout not in LAYOUT_LIBRARY or not _has_layout_payload(s, layout):
        new_layout = next((cand for cand in shortlist if _has_layout_payload(s, cand)), shortlist[0])
        if new_layout != layout:
            fixes.append(f"slide {index + 1}: layout {layout or '∅'} → {new_layout} (shortlist)")
        layout = new_layout

    # Nhịp: không 3 slide liên tiếp cùng layout nội dung (nhưng chỉ đổi sang layout có đủ dữ liệu).
    if len(prev) >= 2 and layout not in ("cover", "section") and prev[-1] == layout == prev[-2]:
        alt = next((x for x in shortlist if x != layout and _has_layout_payload(s, x)), None)
        if not alt and s.get("bullets"):
            alt = "two-col" if layout != "two-col" else "agenda"
        if alt:
            fixes.append(f"slide {index + 1}: đổi nhịp {layout} → {alt}")
            layout = alt

    if isinstance(s.get("visual_intent"), dict):
        comp = compile_visual_intent({**s, "layout": layout}, index, total)
        if comp["intent"].get("hero_visual") in _COMPOSITE_HERO_KINDS and not isinstance(s.get("graphic_spec"), dict):
            if s.get("bullets") or s.get("steps"):
                s["graphic_spec"] = {"kind": comp["intent"]["hero_visual"]}
        if index > 0 and _has_layout_payload(s, comp["layout"]):
            layout = comp["layout"]
        s["visual_intent"] = comp["intent"]
        if comp["variant"]:
            s["variant"] = comp["variant"]
        s["accent_role"] = comp["accent_role"]
        s["density"] = comp["density"]
        s["_intent_rationale"] = comp["rationale"]
        if not s.get("asset_id"):
            s["asset_id"] = comp["asset_id"]

    _ensure_layout_content_ready(s, layout)
    s["layout"] = layout
    if layout == "section":
        s.setdefault("section_number", max(1, section_no or 1))
    role = LAYOUT_LIBRARY[layout]["role"]
    s["role"] = role
    icon = str(s.get("icon_id") or s.get("icon") or "").lower()
    s["icon_id"] = icon if icon in ICON_LIBRARY else ("factory" if layout == "cover" else "gauge")
    asset = str(s.get("asset_id") or "").lower()
    s["asset_id"] = asset if asset in ASSET_LIBRARY else _ROLE_ASSET.get(role, "editorial-rules")
    s, slot_fixes = enforce_slot_budgets(s)
    fixes.extend(f"slide {index + 1}: {f}" for f in slot_fixes)
    return s, {"fixes": fixes, "shortlist": shortlist, "freeform_dropped": freeform_dropped}


def apply_template_first(slides: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ép deck vào thư viện: layout shortlist, slot cứng, icon/asset ID,
    đóng băng freeform, nhịp không lặp layout quá 2 slide liên tiếp."""
    out: list[dict[str, Any]] = []
    report: dict[str, Any] = {"fixes": [], "shortlists": [], "freeform_dropped": 0}
    total = len(slides)
    section_no = 0
    prev_layouts: list[str] = []
    for i, raw in enumerate(slides):
        if isinstance(raw, dict) and str(raw.get("layout") or "").lower() == "section":
            section_no += 1
        s, rep = apply_template_first_single(
            raw, index=i, total=total, prev_layouts=prev_layouts,
            section_no=section_no or 1,
        )
        if s.get("layout") == "section" and not (isinstance(raw, dict) and str(raw.get("layout") or "").lower() == "section"):
            section_no += 1
            s["section_number"] = section_no
        report["fixes"].extend(rep["fixes"])
        report["shortlists"].append(rep["shortlist"])
        report["freeform_dropped"] += rep["freeform_dropped"]
        prev_layouts.append(str(s.get("layout") or ""))
        out.append(s)
    return out, report


def ghost_deck_prompt(brief_text: str, slide_count: int) -> str:
    """Prompt ghost deck: model chỉ dàn ý action title + vai trò + exhibit."""
    return (
        "GHOST DECK — chỉ dàn ý, chưa viết nội dung slide. Trả JSON "
        '{"slides":[{"role":"cover|agenda|section|executive|exhibit|analysis|diagram|technical|decision|appendix",'
        '"action_title":"câu kết luận có động từ + con số/danh từ cụ thể, ≤92 ký tự",'
        '"exhibit":"kpi|chart|table|diagram|process|timeline|comparison|none",'
        '"evidence_ids":["F01"],"icon_id":"một ID trong thư viện"}]}. '
        f"Đúng {slide_count} slide. Đọc riêng các action_title phải thành mạch lập luận. "
        f"Icon ID được phép: {', '.join(ICON_LIBRARY)}. Cấm tọa độ/màu/font/CSS.\n"
        f"BRIEF:\n{brief_text}"
    )


def designer_slot_prompt() -> str:
    """Khối chỉ dẫn Designer template-first + cầu nối sáng tạo chèn vào pipeline."""
    lines = ["TEMPLATE-FIRST (đóng băng freeform): bạn sáng tạo thông điệp, câu chuyện, "
             "dữ kiện và ý đồ thị giác (`visual_intent`), còn app thực hiện hoá thành hình học/lưới chính xác. "
             "Mỗi slide: (1) viết action title có kết luận cụ thể, (2) chọn `layout` khớp dữ liệu thật, "
             "(3) điền đủ slot của layout đó (đặc biệt `left_bullets`/`right_bullets` cho `two-col`/`comparison`, "
             "`categories`+`series` cho `chart`, `steps` cho `process`, `milestones` cho `timeline`), "
             "(4) chọn `icon_id`/`asset_id` và `visual_intent`. "
             "Cấm tọa độ/kích thước/màu/font/CSS/SVG/`graphics` tự do."]
    for lid, meta in LAYOUT_LIBRARY.items():
        b = meta["slots"]
        lines.append(f"- {lid} ({meta['name']}): title ≤{b['title']} ký tự, conclusion ≤{b['conclusion']}, "
                     f"bullets ≤{b['bullets']}×{b['bullet_chars']} ký tự")
    lines.append(f"icon_id ∈ {{{', '.join(ICON_LIBRARY)}}}; asset_id ∈ {{{', '.join(ASSET_LIBRARY)}}}.")
    lines.append("Đồ họa AutoShape PowerPoint chuẩn (khi cần sơ đồ/infographic, KHÔNG vẽ tọa độ tự do): "
                 "chọn `layout:'graphic'` + `graphic_spec.kind` ∈ {`chevron_process`, `cycle_diagram`, "
                 "`funnel_diagram`, `pyramid_diagram`, `hub_spoke`, `matrix_2x2`, `pillars_diagram`, "
                 "`system_diagram`, `architecture_diagram`, `ai_architecture`, `software_architecture`, "
                 "`code_flowchart`, `sequence_diagram`, `cross_section`, `donut_infographic`, `bar_infographic`}.")
    lines.append(visual_intent_prompt())
    lines.append("Nhịp deck: bìa → mục lục/kết luận điều hành → exhibit dày → chuyển phần số lớn → "
                 "sơ đồ/bảng → kết luận quyết định; không 3 slide liên tiếp cùng layout.")
    return "\n".join(lines)


def sample_mature_deck(theme_id: str = "editorial-executive") -> dict[str, Any]:
    """Deck mẫu trưởng thành kỹ thuật + doanh nghiệp (dữ kiện mẫu ghi rõ).

    Nội dung viết như báo cáo thật: action title có số, exhibit chứng minh
    tiêu đề, nguồn/chân trang, nhịp bìa→mục lục→KPI→exhibit→chuyển phần→
    sơ đồ→đo kiểm→bảng→kết luận. Dùng để soi thẩm mỹ, không phải bằng
    chứng chất lượng model yếu.
    """
    src = "Nguồn: dữ kiện mẫu minh họa · kỳ T12/2026"
    slides: list[dict[str, Any]] = [
        {"layout": "cover", "icon_id": "press", "asset_id": "ink-panel",
         "title": "Nghiệm thu dây chuyền ép 250T: đạt 86% hạng mục ngay lần đầu",
         "conclusion": "Ba nút thắt còn lại nằm ở song song đầu ép, liên động an toàn và đào tạo vận hành ca 2.",
         "bullets": ["Lực ép 250T", "Song song 0,04 mm", "OEE 78,4%", "Hoàn vốn 14 tháng"],
         "source": src, "notes": "Mở bằng kết luận và ba nút thắt, không đọc mục lục."},
        {"layout": "agenda", "title": "Quyết định hôm nay: phê duyệt khắc phục 3 nút thắt trước 15/01",
         "conclusion": "Bốn phần: kết quả nghiệm thu, nguyên nhân, chi phí khắc phục, mốc cam kết.",
         "bullets": ["Kết quả nghiệm thu theo hạng mục", "Nguyên nhân gốc của 14% chưa đạt",
                     "Chi phí và thời gian khắc phục", "Mốc cam kết và chủ trì"],
         "source": src, "notes": "Nêu quyết định cần phê duyệt ngay đầu buổi."},
        {"layout": "kpi", "title": "OEE 78,4% vượt mục tiêu 75% nhờ giảm dừng máy 31%",
         "conclusion": "Chất lượng giữ 99,1%; tổn thất lớn nhất chuyển sang chờ phôi đầu ca.",
         "kpis": [
             {"label": "OEE dây chuyền", "value": "78,4", "unit": "%", "delta": "+6,2 điểm vs T11",
              "target": "Mục tiêu ≥ 75%", "rag": "green", "progress": 92,
              "sparkline": [68, 70, 69, 72, 74, 73, 76, 78.4]},
             {"label": "Hạng mục đạt lần đầu", "value": "86", "unit": "%", "delta": "43/50 hạng mục",
              "target": "Mục tiêu ≥ 90%", "rag": "amber", "progress": 86,
              "sparkline": [72, 75, 79, 81, 83, 86]},
             {"label": "Dừng máy ngoài kế hoạch", "value": "11,5", "unit": "giờ/tuần", "delta": "−31% vs T11",
              "target": "Mục tiêu ≤ 10 giờ", "rag": "amber", "progress": 78,
              "sparkline": [18, 17, 16, 15, 13, 11.5]},
             {"label": "Tai nạn lao động", "value": "0", "unit": "vụ", "delta": "120 ngày an toàn",
              "target": "Mục tiêu 0 vụ", "rag": "green", "progress": 100,
              "sparkline": [0, 0, 0, 0, 0, 0]}],
         "bullets": ["Chờ phôi đầu ca chiếm 38% thời gian dừng còn lại",
                     "Ca 2 có tỉ lệ phế phẩm cao gấp 1,8 lần ca 1"],
         "source": src, "notes": "Đọc OEE trước, rồi chỉ rõ tổn thất đã chuyển đi đâu."},
        {"layout": "chart", "title": "Phế phẩm giảm từ 3,8% xuống 0,9% sau khi thay cảm biến lực",
         "conclusion": "Điểm gãy nằm ở tuần 47 — đúng mốc thay cảm biến và hiệu chuẩn lại ramp lực.",
         "chart": {"type": "column", "title": "Tỉ lệ phế phẩm theo tuần (%)", "unit": "%",
                   "categories": ["T43", "T44", "T45", "T46", "T47", "T48", "T49", "T50"],
                   "series": [{"name": "Phế phẩm %", "values": [3.8, 3.6, 3.9, 3.4, 1.8, 1.2, 1.0, 0.9]}],
                   "target_value": 1.0, "target_label": "Mục tiêu ≤ 1,0%",
                   "annotation": "T47: thay cảm biến lực + hiệu chuẩn ramp"},
         "bullets": ["Giảm 2,9 điểm phần trăm trong 4 tuần", "Tiết kiệm ước 186 triệu đồng/tháng phế phẩm",
                     "Ca 2 vẫn cao hơn ca 1 do thao tác cấp phôi"],
         "source": src, "notes": "Chỉ điểm gãy T47 và bằng chứng đi kèm."},
        {"layout": "section", "section_number": 2,
         "title": "Nguyên nhân gốc của 14% hạng mục chưa đạt",
         "conclusion": "Ba nguyên nhân chiếm 82% số hạng mục chưa đạt; không phải lỗi thiết kế máy.",
         "bullets": ["Song song đầu ép lệch 0,04 mm", "Liên động cửa chưa khóa hai kênh",
                     "Vận hành ca 2 chưa qua đào tạo chuẩn"],
         "source": src, "notes": "Chuyển phần: từ kết quả sang nguyên nhân."},
        {"layout": "graphic", "title": "PLC điều phối vòng kín lực ép, E-stop cắt độc lập khỏi PLC",
         "conclusion": "Phản hồi lực/vị trí khép vòng điều khiển; an toàn không phụ thuộc phần mềm.",
         "graphic_spec": {"kind": "system_diagram", "nodes": [
             {"id": "HMI", "code": "HMI-01", "label": "Màn hình vận hành", "sub": "Đặt lực · xem đồ thị", "icon": "chart"},
             {"id": "PLC", "code": "PLC-01", "label": "Bộ điều khiển PLC", "sub": "Chu trình ép tự động", "icon": "gear"},
             {"id": "PUMP", "code": "PMP-01", "label": "Bơm thủy lực 45 kW", "sub": "Áp suất tối đa 315 bar", "icon": "motor"},
             {"id": "VALVE", "code": "VLV-01", "label": "Van tỉ lệ", "sub": "Điều tiết lưu lượng", "icon": "valve"},
             {"id": "PRESS", "code": "PRS-01", "label": "Xy lanh ép 250T", "sub": "Hành trình 400 mm", "icon": "press"},
             {"id": "SENSOR", "code": "SEN-01", "label": "Cảm biến lực + vị trí", "sub": "Phản hồi vòng kín", "icon": "sensor"}],
             "edges": [{"from": "HMI", "to": "PLC", "label": "Ethernet"},
                       {"from": "PLC", "to": "PUMP", "label": "Khởi động"},
                       {"from": "PUMP", "to": "VALVE", "label": "315 bar"},
                       {"from": "VALVE", "to": "PRESS", "label": "Dầu áp lực"},
                       {"from": "PRESS", "to": "SENSOR", "label": "Lực · vị trí"},
                       {"from": "SENSOR", "to": "PLC", "label": "Phản hồi"}]},
         "source": src, "notes": "Đi theo luồng điều khiển, nhấn E-stop độc lập."},
        {"layout": "measurement", "title": "4/5 đặc tính đo nằm trong dung sai, song song sát giới hạn trên",
         "conclusion": "Song song đầu ép 0,04 mm so với USL 0,05 mm — cần căn chỉnh trước nghiệm thu lại.",
         "measurements": [
             {"name": "Lực ép tối đa", "value": 248, "lsl": 240, "usl": 260, "unit": "T", "rag": "green", "status": "ĐẠT"},
             {"name": "Song song đầu ép", "value": 0.04, "lsl": 0, "usl": 0.05, "unit": "mm/m", "rag": "amber", "status": "CẢNH BÁO", "note": "Căn chỉnh nêm trước 10/01"},
             {"name": "Độ lặp vị trí", "value": 0.02, "lsl": 0, "usl": 0.05, "unit": "mm", "rag": "green", "status": "ĐẠT"},
             {"name": "Áp suất hệ thủy lực", "value": 302, "lsl": 280, "usl": 315, "unit": "bar", "rag": "green", "status": "ĐẠT"},
             {"name": "Thời gian chu trình", "value": 37, "lsl": 32, "usl": 42, "unit": "s", "rag": "green", "status": "ĐẠT"}],
         "source": src, "notes": "Chỉ đặc tính sát USL và hành động căn chỉnh."},
        {"layout": "table", "title": "Khắc phục 3 nút thắt tốn 420 triệu, hoàn vốn trong 14 tháng",
         "conclusion": "Chi phí lớn nhất là liên động hai kênh; lợi ích chính từ giảm phế phẩm và dừng máy.",
         "table": {"headers": ["Hạng mục", "Chi phí (tr.đ)", "Thời gian", "Lợi ích/tháng (tr.đ)", "Chủ trì"],
                   "rows": [["Căn chỉnh song song đầu ép", "85", "3 ngày", "12", "Bảo trì"],
                            ["Liên động cửa hai kênh", "240", "10 ngày", "— (an toàn)", "Điện tự động"],
                            ["Đào tạo chuẩn ca 2", "35", "2 tuần", "9", "Sản xuất"],
                            ["Dự phòng cảm biến lực", "60", "5 ngày", "9", "Bảo trì"],
                            ["Tổng", "420", "—", "30", "—"]],
                   "highlight_rows": [4]},
         "bullets": ["Hoàn vốn 14 tháng chỉ tính phế phẩm + dừng máy, chưa tính an toàn"],
         "source": src, "notes": "Đọc hàng tổng và giả định hoàn vốn."},
        {"layout": "timeline", "title": "Khắc phục xong trước 15/01, nghiệm thu lại trong 2 ngày",
         "conclusion": "Đường găng là liên động hai kênh; đào tạo ca 2 chạy song song không chờ máy dừng.",
         "milestones": [
             {"date": "05/01", "title": "Căn chỉnh song song", "detail": "Đo lại 3 điểm, biên bản kèm ảnh", "rag": "green"},
             {"date": "08/01", "title": "Lắp liên động hai kênh", "detail": "Thử cắt độc lập 10 lần", "rag": "amber"},
             {"date": "12/01", "title": "Đào tạo chuẩn ca 2", "detail": "Đánh giá thao tác cấp phôi", "rag": "amber"},
             {"date": "15/01", "title": "Nghiệm thu lại", "detail": "50 hạng mục, mục tiêu đạt ≥ 95%", "rag": "green"}],
         "source": src, "notes": "Nêu đường găng và tiêu chí nghiệm thu lại."},
        {"layout": "conclusion", "variant": "editorial",
         "title": "Phê duyệt 420 triệu hôm nay để giữ mốc nghiệm thu 15/01",
         "conclusion": "Chậm phê duyệt 1 tuần sẽ đẩy nghiệm thu qua Tết và mất cửa sổ dừng máy.",
         "bullets": ["Phê duyệt ngân sách khắc phục 420 triệu đồng",
                     "Giao Bảo trì chủ trì căn chỉnh, xong 05/01",
                     "Điện tự động cam kết liên động hai kênh 08/01",
                     "Nghiệm thu lại 15/01 với mục tiêu đạt ≥ 95%"],
         "source": src, "notes": "Kết bằng quyết định, chủ trì và hạn."},
    ]
    slides, _report = apply_template_first(slides)
    return {"title": "Nghiệm thu dây chuyền ép 250T", "subtitle": "Dữ kiện mẫu minh họa",
            "theme": theme_id, "slides": slides}


# ------------------------------------------------- cầu nối sáng tạo Qwen
# Qwen sáng tạo bằng NGÔN NGỮ THỊ GIÁC có cấu trúc, app biên dịch thành
# bố cục thật. Không khóa chết (ý tưởng lạ vẫn diễn đạt được qua tổ hợp
# điểm nhấn/nhịp/tương phản/hình chính/quan hệ khối), không tọa độ mù.
VISUAL_INTENT_SCHEMA = {
    "focal": ("hero_number", "action_title", "chart", "diagram", "photo",
              "decision", "comparison", "table"),
    "rhythm": ("breathing", "balanced", "dense", "editorial", "terminal"),
    "contrast": ("soft", "balanced", "bold", "dramatic"),
    "hero_visual": ("kpi_sparkline", "ranked_chart", "system_diagram",
                    "process_flow", "chevron_process", "cycle_diagram",
                    "funnel_diagram", "pyramid_diagram", "hub_spoke",
                    "matrix_2x2", "pillars_diagram", "timeline",
                    "measurement_bar", "callout_photo", "big_number", "none"),
    "block_relation": ("single_focus", "evidence_rail", "asymmetric_60_40",
                       "symmetric_compare", "numbered_rows", "grid_metrics",
                       "decision_block"),
    "density": ("sparse", "balanced", "dense"),
    "emphasis": ("positive", "warning", "neutral", "critical"),
    "mood": ("executive", "technical", "editorial", "urgent", "calm"),
}
_HERO_LAYOUT = {"kpi_sparkline": "kpi", "ranked_chart": "chart",
                "system_diagram": "graphic", "process_flow": "process",
                "chevron_process": "graphic", "cycle_diagram": "graphic",
                "funnel_diagram": "graphic", "pyramid_diagram": "graphic",
                "hub_spoke": "graphic", "matrix_2x2": "graphic",
                "pillars_diagram": "graphic", "timeline": "timeline",
                "measurement_bar": "measurement", "callout_photo": "image-caption",
                "big_number": "kpi"}
_COMPOSITE_HERO_KINDS = frozenset({
    "chevron_process", "cycle_diagram", "funnel_diagram", "pyramid_diagram",
    "hub_spoke", "matrix_2x2", "pillars_diagram",
})
_RELATION_VARIANT = {"asymmetric_60_40": "editorial", "numbered_rows": "editorial",
                     "decision_block": "editorial", "symmetric_compare": "symmetric",
                     "evidence_rail": "editorial", "grid_metrics": "cards"}


def normalize_visual_intent(raw: Any) -> dict[str, str]:
    """Chuẩn hóa ý tưởng thị giác Qwen đề xuất về enum hợp lệ (lạ → mặc định)."""
    raw = raw if isinstance(raw, dict) else {}
    defaults = {"focal": "action_title", "rhythm": "balanced",
                "contrast": "balanced", "hero_visual": "none",
                "block_relation": "single_focus", "density": "balanced",
                "emphasis": "neutral", "mood": "executive"}
    return {k: (str(raw.get(k) or "").lower()
                if str(raw.get(k) or "").lower() in allowed else defaults[k])
            for k, allowed in VISUAL_INTENT_SCHEMA.items()}


def compile_visual_intent(slide: dict[str, Any], index: int = 0,
                          total: int = 1) -> dict[str, Any]:
    """Biên dịch ý tưởng thị giác → layout/variant/asset/accent thật + lý do.

    Ý tưởng chỉ thắng khi khớp dữ liệu thật của slide (hero chart cần chart,
    KPI cần kpis...); không khớp thì app chọn layout shortlist gần nhất và
    ghi rõ trong rationale để Qwen vòng sau hiểu vì sao bị đổi.
    """
    intent = normalize_visual_intent(slide.get("visual_intent"))
    shortlist = shortlist_layouts(slide, index, total)
    wanted = _HERO_LAYOUT.get(intent["hero_visual"], "")
    payload = {"kpi": "kpis", "chart": "chart", "process": "steps",
               "timeline": "milestones", "measurement": "measurements",
               "graphic": "graphic_spec", "image-caption": "callouts"}
    rationale: list[str] = []
    if wanted and (
        wanted not in payload
        or slide.get(payload[wanted])
        or (intent["hero_visual"] in _COMPOSITE_HERO_KINDS and (slide.get("bullets") or slide.get("steps")))
    ):
        layout = wanted
        rationale.append(f"hero_visual={intent['hero_visual']} → layout {layout}")
    else:
        layout = str(slide.get("layout") or "").lower()
        if layout not in LAYOUT_LIBRARY:
            layout = shortlist[0]
        if wanted:
            rationale.append(
                f"hero_visual={intent['hero_visual']} thiếu dữ liệu {payload.get(wanted, '')}"
                f" → giữ layout {layout} (shortlist {shortlist})")
    if intent["focal"] == "decision" and index == total - 1 and total > 3:
        layout = "conclusion"
        rationale.append("focal=decision ở slide cuối → conclusion khối quyết định")
    variant = _RELATION_VARIANT.get(intent["block_relation"], "")
    if layout == "kpi" and intent["focal"] == "hero_number":
        variant = "hero_split"
        rationale.append("focal=hero_number trên KPI → nổi bật KPI #1 làm khối hero trái")
    elif layout == "chart" and intent["block_relation"] == "single_focus":
        variant = "focus_chart"
        rationale.append("block_relation=single_focus trên chart → biểu đồ toàn rộng + dải nhận định đáy")
    elif layout == "conclusion" and intent["block_relation"] == "grid_metrics":
        variant = "cards"
    asset = {"technical": "blueprint-grid", "editorial": "editorial-rules",
             "urgent": "duotone-bands", "executive": "ink-panel",
             "calm": "editorial-rules"}[intent["mood"]]
    if layout == "cover":
        asset = "ink-panel"
    accent_role = {"positive": "positive", "warning": "warning",
                   "critical": "warning", "neutral": "neutral"}[intent["emphasis"]]
    rationale.append(
        f"nhịp {intent['rhythm']} · tương phản {intent['contrast']} · "
        f"quan hệ khối {intent['block_relation']} → variant {variant or 'mặc định'}")
    return {"intent": intent, "layout": layout, "variant": variant,
            "asset_id": asset, "accent_role": accent_role,
            "density": intent["density"], "rationale": rationale}


def scene_feedback_for_model(slides: list[dict[str, Any]],
                             scenes: list[dict[str, Any]] | None = None) -> str:
    """Mô tả kết quả biên dịch + chẩn đoán hình học thực tế để Qwen 'nhìn thấy'
    bố cục và tinh chỉnh vòng sau (cả nội dung lẫn visual_intent)."""
    lines = ["KẾT QUẢ BIÊN DỊCH BỐ CỤC (bạn thấy hình học thực tế để tinh chỉnh nội dung & visual_intent, "
             "không trả tọa độ):"]
    for i, s in enumerate(slides):
        comp = compile_visual_intent(s, i, len(slides))
        scene = (scenes or [None] * len(slides))[i] if scenes else None
        qc = ""
        tips: list[str] = []
        if isinstance(scene, dict):
            issues = (scene.get("qc") or {}).get("issues") or []
            aes = scene.get("aesthetic") or {}
            score = aes.get("score")
            reasons = aes.get("reasons") or []
            prims = scene.get("primitives") or []
            texts = [p for p in prims if p.get("text")]
            qc = f" · thẩm mỹ {score}/100 · {len(prims)} khối ({len(texts)} hộp chữ)"
            if issues:
                qc += f" · lỗi hình học: {'; '.join(issues[:3])}"
                tips.append("rút ngắn chữ bị tràn hoặc giảm số mục để vừa khung")
            elif reasons:
                qc += f" · góp ý: {'; '.join(reasons[:2])}"
            else:
                qc += " · QC đạt"
            if s.get("layout") == "chart" and len(s.get("bullets") or []) < 2:
                tips.append("cột nhận định bên biểu đồ đang thưa → thêm 2–3 nhận định có số hoặc đổi visual_intent.block_relation='single_focus'")
            if s.get("layout") == "kpi" and len(s.get("kpis") or []) == 3 and comp["intent"]["focal"] != "hero_number":
                tips.append("có 3 KPI → có thể đặt visual_intent.focal='hero_number' để làm nổi bật KPI chủ lực")
        lines.append(
            f"Slide {i+1} [{comp['layout']}/{s.get('variant') or comp['variant'] or 'mặc định'}] "
            f"focal={comp['intent']['focal']} hero={comp['intent']['hero_visual']} "
            f"nhịp={comp['intent']['rhythm']} tương_phản={comp['intent']['contrast']}{qc}")
        lines.extend(f"  - {r}" for r in comp["rationale"])
        lines.extend(f"  * Gợi ý bố cục: {t}" for t in tips)
    lines.append(
        "Thao tác tinh chỉnh được phép: rút gọn slot tràn, bổ sung dữ kiện thiếu, hoặc đổi "
        "focal/hero_visual/block_relation/rhythm/contrast/density/emphasis/mood trong visual_intent từng slide; "
        "app biên dịch lại và kiểm tra hình học.")
    return "\n".join(lines)


def visual_intent_prompt() -> str:
    fields = "; ".join(f"{k}: {'|'.join(v)}" for k, v in VISUAL_INTENT_SCHEMA.items())
    return (
        "CẦU NỐI SÁNG TẠO: bạn là người đề xuất ý tưởng bố cục, app là người "
        "thực hiện hoá. Mỗi slide kèm `visual_intent` bằng ngôn ngữ thị giác: "
        + fields + ". Nghĩ như nhà thiết kế: điểm nhấn là gì, nhịp thở hay dày, "
        "tương phản mạnh/yếu, hình chính nào chứng minh tiêu đề, các khối quan "
        "hệ ra sao. App biên dịch thành bố cục thật và trả mô tả kết quả để "
        "bạn tinh chỉnh; không bao giờ trả tọa độ/màu/font.")
