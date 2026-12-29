"""Brief tối cao từ prompt người dùng: trích yêu cầu bắt buộc, kiểm tra cuối deck.

Gốc lỗi "không hiểu prompt": prompt từng bị chôn sau mặc định mẫu/mục tiêu/
đối tượng, không ai kiểm tra deck cuối có thỏa prompt hay không. Module này
trích yêu cầu cứng (chủ đề, đối tượng, số slide, phong cách, điểm nhấn,
cấm kỵ, cụm bắt buộc trong ngoặc kép) thành checklist đặt ĐẦU mọi bước và
đối chiếu deck cuối; thiếu là báo rõ + sửa tất định phần sửa được.
"""
from __future__ import annotations

import re
from typing import Any

_GENERIC_FILLER = (
    "tổng quan chung", "nâng cao hiệu quả", "tối ưu hóa quy trình",
    "đảm bảo chất lượng", "tăng cường phối hợp", "cải thiện hiệu suất",
    "đẩy mạnh triển khai", "nâng cao năng lực", "hướng tới mục tiêu",
    "trong thời gian tới", "cần được chú trọng", "đóng vai trò quan trọng",
)
_STYLE_WORDS = ("tối giản", "hiện đại", "kỹ thuật", "điều hành", "sáng tạo",
                "phá cách", "ấn tượng", "trang trọng", "thực tế", "chi tiết",
                "ít chữ", "nhiều hình", "sơ đồ", "biểu đồ", "số liệu")

_VISUAL_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("chart", ("biểu đồ", "đồ thị", "chart", "bar chart", "line chart", "xu hướng theo")),
    ("table", ("bảng số liệu", "bảng so sánh", "bảng tổng hợp", "bảng lược bỏ", "ablation", "table", "ma trận", "benchmark")),
    ("diagram", ("sơ đồ", "kiến trúc", "kiến trúc mạng", "luồng xử lý", "pipeline", "diagram", "flowchart", "sequence", "erd", "call graph")),
    ("timeline", ("lộ trình", "timeline", "gantt", "các mốc", "tiến độ theo tuần", "tiến độ theo tháng")),
    ("process", ("quy trình", "các bước", "workflow", "process")),
    ("kpi", ("kpi", "chỉ số cốt lõi", "chỉ số chính", "scorecard")),
    ("comparison", ("so sánh", "so sánh sota", "đối chiếu", "trước và sau", "trước/sau", "phương án a", "vs ")),
    ("code", ("mã nguồn", "đoạn code", "hàm ", "api ", "plc", "pytorch", "python", "tensorrt", "pseudocode")),
    ("image", ("bounding box", "tp/fp", "ảnh kiểm tra", "phân tích lỗi ảnh", "trực quan lỗi")),
)

_THEME_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("technical-blueprint", ("blueprint", "bản vẽ cad", "bản vẽ kỹ thuật")),
    ("swiss-industrial", ("swiss", "tối giản trắng đen", "lưới swiss")),
    ("modern-glass", ("glass", "kính mờ", "hiện đại tối")),
    ("duotone-manufacturing", ("duotone", "in ấn xưởng")),
    ("data-journalism-dark", ("nền tối", "chủ đề tối", "dark theme", "dark mode", "bloomberg")),
    ("editorial-executive", ("editorial", "tạp chí", "nền sáng", "light theme")),
)

_PRESERVED_VARIANTS = frozenset({
    "editorial", "cards", "symmetric", "asymmetric_60_40", "asymmetric_40_60",
    "hero_split", "hero_stat_3", "cards_4", "strip_compact",
    "focus_chart", "evidence_rail", "split_right_notes", "full_width_bottom_notes",
    "numbered_rows", "decision_block", "horizon_7_14_30",
    "compact_dense", "highlighted_status", "breathing", "bold_panel",
})


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip(" .;,-\"“”«»")


def extract_brief(prompt: str, *, title: str = "", objective: str = "",
                  audience: str = "", tone: str = "",
                  slide_count: int | None = None) -> dict[str, Any]:
    """Trích yêu cầu bắt buộc từ prompt + trường cấu hình. Prompt thắng tất cả."""
    text = (prompt or "").strip()
    low = text.lower()
    must: list[str] = []
    # Cụm trong ngoặc kép = bắt buộc nguyên văn.
    for m in re.finditer(r"[\"“«]([^\"”»]{2,80})[\"”»]", text):
        before = text[max(0, m.start() - 24):m.start()].lower()
        if re.search(r"(không|đừng|cấm|tránh)\s+(dùng\s+|nhắc\s+)?$", before):
            continue  # ngoặc kép sau phủ định là cấm kỵ, không phải bắt buộc
        q = _clean(m.group(1))
        if q and q not in must:
            must.append(q)
    # "nhấn mạnh/tập trung/bắt buộc/phải có/ưu tiên X"
    for m in re.finditer(
            r"(?:nhấn mạnh|tập trung(?: vào)?|bắt buộc(?: có)?|phải có|ưu tiên|chú trọng)"
            r"\s+(?:vào\s+)?([^.;\n]{3,90}?)(?=,?\s+(?:không|đừng|cấm|tránh)\b|[.;\n]|$)", low):
        item = _clean(m.group(1))
        if item and item not in must:
            must.append(item)
    forbidden: list[str] = []
    for m in re.finditer(
            r"(?:không|đừng|cấm|tránh|loại bỏ)\s+(?:dùng\s+|nhắc\s+|đưa\s+|có\s+)?"
            r"([^.;\n]{2,60})", low):
        item = _clean(m.group(1))
        # Bỏ phủ định về số lượng/sáng tạo đã xử lý riêng.
        if item and not re.match(r"^(quá|đổi|thay đổi|quên|được|nên|cần|chỉ)\b", item):
            if item not in forbidden:
                forbidden.append(item)
    styles = [w for w in _STYLE_WORDS if w in low]
    if tone and tone.strip().lower() not in styles:
        styles.append(tone.strip().lower())
    language = "vi"
    if re.search(r"song ngữ|bilingual|việt\s*[-–/]\s*anh|anh\s*[-–/]\s*việt", low):
        language = "bilingual"
    elif re.search(r"bằng tiếng anh|viết tiếng anh|in english|english deck|english report", low):
        language = "en"
    requested_visuals: list[str] = []
    for vkey, kws in _VISUAL_HINTS:
        if any(kw in low for kw in kws):
            # Không đưa vào yêu cầu nếu ngay trước nó là phủ định ("không dùng bảng")
            neg = any(re.search(rf"(?:không|đừng|cấm|tránh)\s+(?:dùng\s+|vẽ\s+|tạo\s+|có\s+)?{re.escape(kw)}", low) for kw in kws)
            if not neg and vkey not in requested_visuals:
                requested_visuals.append(vkey)
    theme_hint = ""
    for tid, kws in _THEME_HINTS:
        if any(kw in low for kw in kws):
            theme_hint = tid
            break
    inferred_audience = _clean(audience)
    m_aud = re.search(
        r"(?:trình bày\s+cho|gửi|dành cho|báo cáo\s+cho|cho)\s+"
        r"(ban giám đốc|lãnh đạo|khách hàng|đội kỹ thuật|team kỹ thuật|nhóm r&d|kỹ sư ai|kỹ sư phần mềm|kỹ sư|nhà nghiên cứu|hội đồng khoa học|reviewer|developer|nhà đầu tư|hội đồng quản trị|quản lý vận hành|nhân sự mới|hội nghị)",
        low,
    )
    if m_aud:
        inferred_audience = m_aud.group(1).strip()
    # Chủ đề: câu đầu prompt hoặc tiêu đề/mục tiêu cấu hình.
    topic = _clean(re.split(r"[.;\n]", text)[0]) if text else ""
    if len(topic) > 140:
        topic = topic[:140].rstrip() + "…"
    return {
        "raw_prompt": text,
        "topic": topic or _clean(title) or _clean(objective),
        "objective": _clean(objective),
        "audience": inferred_audience,
        "slide_count": slide_count,
        "language": language,
        "requested_visuals": requested_visuals[:6],
        "theme_hint": theme_hint,
        "style": styles[:6],
        "must_include": must[:10],
        "forbidden": forbidden[:10],
    }


def brief_block(brief: dict[str, Any]) -> str:
    """Khối brief đặt ĐẦU prompt mọi bước — thắng mẫu/mặc định/mạch chung."""
    if not brief.get("raw_prompt") and not brief.get("topic"):
        return ""
    lines = ["=== BRIEF TỐI CAO TỪ NGƯỜI DÙNG (thắng mẫu, mặc định và mạch chung) ==="]
    if brief.get("raw_prompt"):
        lines.append(f"Prompt gốc nguyên văn: {brief['raw_prompt']}")
    if brief.get("topic"):
        lines.append(f"Chủ đề phải bám 100%: {brief['topic']}")
    if brief.get("audience"):
        lines.append(f"Đối tượng đọc: {brief['audience']} — chọn độ sâu/ngôn ngữ cho đúng người này.")
    if brief.get("slide_count"):
        lines.append(f"Số slide bắt buộc: ĐÚNG {brief['slide_count']} slide.")
    if brief.get("language") == "en":
        lines.append("Ngôn ngữ bắt buộc: TIẾNG ANH toàn bộ nội dung slide.")
    elif brief.get("language") == "bilingual":
        lines.append("Ngôn ngữ bắt buộc: SONG NGỮ Việt – Anh rõ ràng.")
    if brief.get("requested_visuals"):
        lines.append("Dạng trực quan người dùng yêu cầu có trong deck: " + ", ".join(brief["requested_visuals"]) + ".")
    if brief.get("style"):
        lines.append(f"Phong cách yêu cầu: {', '.join(brief['style'])}.")
    if brief.get("must_include"):
        lines.append("Bắt buộc xuất hiện & được nhấn: " + "; ".join(brief["must_include"]) + ".")
    if brief.get("forbidden"):
        lines.append("Cấm kỵ — tuyệt đối không đưa vào: " + "; ".join(brief["forbidden"]) + ".")
    lines.append(
        "TUYỆT ĐỐI bám đúng lĩnh vực/chủ đề của prompt trên — KHÔNG tự chèn ví dụ OEE/xưởng/CNC-04 mặc định nếu prompt nói về lĩnh vực khác. "
        "Mỗi slide: một câu hỏi riêng → một kết luận riêng có danh từ/số cụ thể từ dữ kiện "
        "→ bằng chứng → hình chính giải thích đúng kết luận đó → hệ quả/quyết định. "
        "Cấm chữ mẫu chung chung ('nâng cao hiệu quả', 'tổng quan chung'...) không gắn dữ kiện. "
        "Cuối deck sẽ bị đối chiếu từng yêu cầu trên; thiếu yêu cầu nào là fail.")
    return "\n".join(lines)


def _deck_text(plan: dict[str, Any]) -> str:
    parts: list[str] = [str(plan.get("title") or ""), str(plan.get("subtitle") or "")]
    for s in plan.get("slides") or []:
        if not isinstance(s, dict):
            continue
        for k in ("title", "conclusion", "notes", "left_title", "right_title", "image_caption", "caption_title", "source"):
            parts.append(str(s.get(k) or ""))
        for k in ("bullets", "left_bullets", "right_bullets", "recommendations", "limitations"):
            parts.extend(str(b) for b in (s.get(k) or []))
        for kpi in s.get("kpis") or []:
            if isinstance(kpi, dict):
                parts.append(f"{kpi.get('label','')} {kpi.get('value','')} {kpi.get('unit','')} {kpi.get('delta','')} {kpi.get('target','')} {kpi.get('reason','')}")
        tbl = s.get("table")
        if isinstance(tbl, dict):
            parts.extend(str(h) for h in (tbl.get("headers") or []))
            for row in tbl.get("rows") or []:
                if isinstance(row, list):
                    parts.extend(str(c) for c in row)
        ch = s.get("chart")
        if isinstance(ch, dict):
            parts.append(f"{ch.get('title','')} {ch.get('annotation','')} {ch.get('target_label','')}")
            parts.extend(str(c) for c in (ch.get("categories") or []))
            for sr in ch.get("series") or []:
                if isinstance(sr, dict):
                    parts.append(str(sr.get("name") or ""))
        cb = s.get("code_block")
        if isinstance(cb, dict):
            parts.append(f"{cb.get('filename','')} {cb.get('language','')} {cb.get('code','')}")
        elif s.get("code"):
            parts.append(str(s.get("code") or ""))
        gs = s.get("graphic_spec")
        if isinstance(gs, dict):
            parts.append(str(gs.get("kind") or ""))
            for lk in ("layers", "nodes", "edges", "steps", "components", "parts", "items", "messages", "actors"):
                for item in gs.get(lk) or []:
                    if isinstance(item, dict):
                        parts.append(" ".join(str(v) for v in item.values() if isinstance(v, (str, int, float))))
                        if isinstance(item.get("nodes"), list):
                            for sub_n in item["nodes"]:
                                if isinstance(sub_n, dict):
                                    parts.append(" ".join(str(v) for v in sub_n.values() if isinstance(v, (str, int, float))))
                    elif isinstance(item, str):
                        parts.append(item)
        for seq_k in ("steps", "milestones", "measurements", "tolerances", "fmea_items", "callouts", "vision_boxes", "risks"):
            for item in s.get(seq_k) or []:
                if isinstance(item, dict):
                    parts.append(" ".join(str(v) for v in item.values() if isinstance(v, (str, int, float))))
        for sg in s.get("spec_groups") or []:
            if isinstance(sg, dict):
                parts.append(str(sg.get("group") or ""))
                for it in sg.get("items") or []:
                    if isinstance(it, dict):
                        parts.append(" ".join(str(v) for v in it.values() if isinstance(v, (str, int, float))))
        tv = s.get("tech_verdict")
        if isinstance(tv, dict):
            parts.append(" ".join(str(v) for v in tv.values() if isinstance(v, str)))
    return "\n".join(parts).lower()


def _term_covered(term: str, deck_text: str) -> bool:
    term = term.lower().strip()
    if term in deck_text:
        return True
    words = [w for w in re.findall(r"[\wÀ-ỹ]+", term) if len(w) >= 3]
    if not words:
        return True
    hit = sum(1 for w in words if w in deck_text)
    return hit >= (len(words) if len(words) <= 2 else max(2, round(len(words) * 0.6)))


def verify_deck_brief(plan: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    """Đối chiếu deck cuối với brief: số slide, bắt buộc, cấm kỵ, chữ mẫu,
    trùng tiêu đề/kết luận, lặp khuôn layout. Trả điểm + danh sách thiếu."""
    slides = [s for s in (plan.get("slides") or []) if isinstance(s, dict)]
    text = _deck_text(plan)
    checks: list[dict[str, Any]] = []
    missing: list[str] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"item": name, "ok": bool(ok), "detail": detail})
        if not ok:
            missing.append(f"{name}: {detail}" if detail else name)

    want = brief.get("slide_count")
    if want:
        add("Số slide đúng brief", len(slides) == int(want),
            f"brief {want}, deck {len(slides)}")
    for term in brief.get("must_include") or []:
        add(f"Bắt buộc: {term}", _term_covered(term, text), "chưa thấy trong deck")
    for term in brief.get("forbidden") or []:
        add(f"Cấm kỵ: {term}", not _term_covered(term, text), "vẫn xuất hiện trong deck")
    filler = [f for f in _GENERIC_FILLER if f in text]
    add("Không chữ mẫu chung chung", len(filler) <= 1,
        f"gặp {len(filler)} cụm mẫu: {', '.join(filler[:4])}")
    titles = [str(s.get("title") or "").strip().lower() for s in slides]
    dup_t = len(titles) - len(set(titles))
    add("Tiêu đề không trùng", dup_t == 0, f"{dup_t} tiêu đề trùng")
    concl = [str(s.get("conclusion") or "").strip().lower()
             for s in slides if str(s.get("conclusion") or "").strip()]
    dup_c = len(concl) - len(set(concl))
    add("Kết luận riêng từng slide", dup_c == 0, f"{dup_c} kết luận trùng")
    layouts = [str(s.get("layout") or "") for s in slides]
    run = best = 1
    for a, b in zip(layouts, layouts[1:]):
        run = run + 1 if a == b else 1
        best = max(best, run)
    add("Nhịp layout đa dạng", best <= 2, f"{best} slide liên tiếp cùng layout")
    content = [s for s in slides if str(s.get("layout")) not in ("cover", "agenda", "section")]
    no_concl = sum(1 for s in content if not str(s.get("conclusion") or "").strip())
    add("Slide nội dung có kết luận", no_concl == 0, f"{no_concl} slide thiếu kết luận")
    # Kiểm tra các dạng trực quan người dùng yêu cầu có thực sự xuất hiện trong deck không
    req_vis = brief.get("requested_visuals") or []
    if req_vis:
        lay_set = set(layouts)
        kinds_set = {
            str((s.get("graphic_spec") or {}).get("kind") or "").lower()
            for s in slides if isinstance(s.get("graphic_spec"), dict)
        }
        vis_matchers = {
            "chart": lambda: "chart" in lay_set or bool(kinds_set & {"bar_infographic", "donut_infographic"}),
            "table": lambda: bool(lay_set & {"table", "tolerance-table", "risk-action", "fmea"}),
            "diagram": lambda: bool(lay_set & {"graphic", "system-diagram"}) or bool(kinds_set),
            "code": lambda: "code" in lay_set or any(isinstance(s.get("code_block"), dict) for s in slides),
            "kpi": lambda: "kpi" in lay_set or any(s.get("kpis") for s in slides),
            "comparison": lambda: bool(lay_set & {"comparison", "two-col", "chart", "table"}),
            "process": lambda: "process" in lay_set or bool(kinds_set & {"chevron_process", "process_flow"}),
            "timeline": lambda: "timeline" in lay_set or "timeline_graphic" in kinds_set,
            "image": lambda: "image-caption" in lay_set or any(s.get("vision_boxes") or s.get("image_path") for s in slides),
        }
        for vkey in req_vis:
            fn = vis_matchers.get(vkey)
            if fn is not None:
                add(f"Trực quan yêu cầu: {vkey}", fn(), f"chưa có slide/khối '{vkey}'")
    if brief.get("language") == "en" and slides:
        vi_markers = ("tổng quan", "kết luận", "nguyên nhân", "hiệu suất", "đề xuất", "phân tích", "chỉ số")
        vi_hits = sum(1 for mk in vi_markers if mk in text)
        add("Đúng ngôn ngữ tiếng Anh", vi_hits <= 1, f"còn {vi_hits} cụm tiếng Việt khi yêu cầu tiếng Anh")
    ok = sum(1 for c in checks if c["ok"])
    score = round(100 * ok / len(checks)) if checks else 100
    return {"score": score, "passed": not missing, "checks": checks,
            "missing": missing, "filler": filler}


def repair_deck_brief(plan: dict[str, Any], brief: dict[str, Any]) -> list[str]:
    """Sửa tất định phần sửa được: gỡ cụm cấm kỵ khỏi chữ slide, gán variant
    nhịp thị giác cho slide lặp khuôn. Không bịa nội dung còn thiếu."""
    actions: list[str] = []
    forbidden = [f for f in (brief.get("forbidden") or []) if len(f) >= 3]
    for s in plan.get("slides") or []:
        if not isinstance(s, dict):
            continue
        for k in ("title", "conclusion", "notes"):
            v = str(s.get(k) or "")
            for f in forbidden:
                if f.lower() in v.lower():
                    v = re.sub(re.escape(f), "", v, flags=re.IGNORECASE)
                    actions.append(f"gỡ cụm cấm '{f}' khỏi slide '{s.get('title','')}'")
            s[k] = re.sub(r"\s{2,}", " ", v).strip(" ,;")
        for k in ("bullets", "left_bullets", "right_bullets"):
            if isinstance(s.get(k), list):
                s[k] = [b for b in s[k]
                        if not any(f.lower() in str(b).lower() for f in forbidden)]
    # Nhịp thị giác: slide cùng layout lặp lại nhận variant khác nhau,
    # NHƯNG bảo toàn variant có nghĩa đã biên dịch từ visual_intent!
    seen: dict[str, int] = {}
    for s in plan.get("slides") or []:
        if not isinstance(s, dict):
            continue
        lay = str(s.get("layout") or "")
        cur_var = str(s.get("variant") or "").strip().lower()
        seen[lay] = seen.get(lay, 0) + 1
        if seen[lay] > 1:
            if not cur_var or cur_var in ("std", "alt", "standard"):
                s["variant"] = "alt" if seen[lay] % 2 == 0 else "std"
                actions.append(f"đổi nhịp thị giác slide '{s.get('title','')}' ({lay})")
        elif not cur_var:
            s["variant"] = "std"
    return actions
