"""Bù model yếu (Qwen Flash): chia nhỏ quyết định, chấm tất định từng slide,
vòng tự phản biện viết lại đúng slide yếu.

Nguyên tắc tiết kiệm token: app chấm bằng code (0 token) theo brief/nội dung/
thiết kế; chỉ slide yếu mới gọi AI, mỗi lượt đúng MỘT slide, schema chặt,
lựa chọn giới hạn, kèm ví dụ TỐT/XẤU ngắn đúng lĩnh vực và lý do lỗi cụ thể.
Ứng viên sửa chỉ được nhận khi điểm tất định cải thiện thật — model yếu không
thể làm deck tệ đi. App lo hình học/bố cục; model chỉ quyết nội dung + dạng.
"""
from __future__ import annotations

import re
from typing import Any

from app.brief import _GENERIC_FILLER, _term_covered
from app.templates import ALL_LAYOUTS

WEAK_THRESHOLD = 75
# Slot bị ràng buộc cứng: model chỉ chọn trong enum, Python kiểm tra tất định.
ARCHETYPES = ("hero-number", "evidence-chart", "diagram", "comparison",
              "table-dense", "process", "decision", "narrative")
DENSITIES = ("low", "medium", "high")
ACCENT_ROLES = ("primary", "danger", "success", "neutral")
# Scorecard: 70% luật tất định (module này), 30% còn lại là thẩm mỹ scene.
RULE_SCORE_WEIGHT = 0.7
MAX_CRITIQUE_ROUNDS = 1  # JSON Patch 1 vòng (tư vấn Gemini 29/12/2026)

_DOMAIN_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ai", ("ai ", "trí tuệ nhân tạo", "ai vision", "computer vision", "thị giác máy tính", "bài báo", "paper",
            "yolo", "transformer", "detection", "segmentation", "ablation", "map@", "cnn", "vit",
            "deep learning", "machine learning", "dataset", "benchmark", "tensorrt", "jetson",
            "quantization", "qat", "fp16", "int8", "mô hình", "dữ liệu huấn luyện")),
    ("code", ("code", "mã nguồn", "phần mềm", "api", "hàm", "module", "kiến trúc hệ thống", "python", "pytorch", "c++")),
    ("optical", ("quang", "thấu kính", "cảm biến", "laser", "bước sóng")),
    ("quality", ("chất lượng", "lỗi", "ppm", "capa", "fmea", "dung sai", "kiểm tra")),
    ("maintenance", ("bảo trì", "bảo dưỡng", "sự cố", "dừng máy", "mtbf", "mttr")),
    ("safety", ("an toàn", "lao động", "tai nạn", "rủi ro cháy")),
    ("project", ("dự án", "tiến độ", "mốc", "triển khai", "nghiệm thu")),
    ("production", ("sản xuất", "oee", "chuyền", "sản lượng", "năng suất", "xưởng")),
)

# Ví dụ ngắn: bắt chước CẤU TRÚC (kết luận có số → bằng chứng → hệ quả),
# cấm chép nội dung/số liệu của ví dụ vào bài.
_EXAMPLES: dict[str, tuple[str, str]] = {
    "production": (
        "TỐT: title='Chuyền 2 hụt OEE 6,2 điểm do dừng chờ khuôn' conclusion='OEE Chuyền 2 đạt 71,8%, thấp hơn mục tiêu 78% vì 3 lần dừng chờ khuôn tổng 94 phút [Nguồn: báo cáo ca].' bullets=['Dừng chờ khuôn: 94 phút/3 lần', 'Quyết định: dự trữ 1 bộ khuôn tại chuyền từ tuần sau']",
        "XẤU: title='Tổng quan sản xuất' conclusion='Nâng cao hiệu quả sản xuất trong thời gian tới.' (không số, không nguyên nhân, chữ mẫu)"),
    "quality": (
        "TỐT: title='Lỗi xước bề mặt chiếm 58% phế phẩm tuần 42' conclusion='Phế phẩm 1.240 ppm, riêng xước bề mặt 719 ppm tập trung ở máy M3 [Nguồn: QC tuần 42].' bullets=['M3: 719/1.240 ppm', 'CAPA: thay chổi quét M3, đo lại sau 3 ca']",
        "XẤU: title='Đảm bảo chất lượng' conclusion='Cần tăng cường kiểm tra để cải thiện hiệu suất.' (không đo, không vị trí lỗi)"),
    "code": (
        "TỐT: layout='graphic' graphic_spec.kind='sequence_diagram' title='Timeout 504 sinh ở gateway chờ writer' conclusion='Writer nhóm 3 slide vượt 60 giây khiến gateway cắt kết nối; chia 1 slide/lượt khi lỗi.'",
        "XẤU: title='Kiến trúc hệ thống' bullets=['Hệ thống gồm nhiều thành phần phối hợp hiệu quả'] (không luồng, không điểm lỗi)"),
    "ai": (
        "TỐT: layout='graphic' graphic_spec.kind='ai_architecture' title='EdgeDet-V3 đạt 94,2% mAP@0.5 ở 4,1 ms trên Jetson Orin' conclusion='BiFPN-Lite + INT8 QAT tăng +4,8 đ% mAP so với YOLOv8n và giảm 38% độ trễ trên tập 1.800 ảnh [Nguồn: benchmark.csv].'",
        "XẤU: title='Ứng dụng AI Vision' conclusion='Mô hình AI giúp tối ưu hóa quy trình và nâng cao hiệu quả vượt bậc.' (chữ mẫu, không có mAP/độ trễ/phần cứng)"),
    "optical": (
        "TỐT: layout='graphic' graphic_spec.kind='optical_system' title='Chùm 850 nm lệch tâm 0,4 mm tại cảm biến' conclusion='Gương gập lệch 0,2° làm vệt sáng dịch 0,4 mm; căn lại gương trước khi đo MTF.'",
        "XẤU: title='Hệ quang' bullets=['Hệ thống quang học hoạt động ổn định'] (không thông số, không điều kiện đo)"),
    "generic": (
        "TỐT: title='<Đối tượng> đạt <số+đơn vị>, lệch <số> so với <mốc>' conclusion='<Kết luận một câu có số, nguyên nhân, nguồn>.' bullets=['<Bằng chứng đo được>', '<Quyết định/hành động + hạn>']",
        "XẤU: title='Tổng quan chung' conclusion='Nâng cao hiệu quả trong thời gian tới.' (không số, không đối tượng, chữ mẫu)"),
}
_EXAMPLES["maintenance"] = _EXAMPLES["production"]
_EXAMPLES["safety"] = _EXAMPLES["quality"]
_EXAMPLES["project"] = _EXAMPLES["generic"]


def detect_domain(text: str) -> str:
    low = f" {(text or '').lower()} "
    for domain, words in _DOMAIN_KEYWORDS:
        if any(w in low for w in words):
            return domain
    return "generic"


def few_shot_block(domain: str) -> str:
    good, bad = _EXAMPLES.get(domain, _EXAMPLES["generic"])
    return ("VÍ DỤ CẤU TRÚC (bắt chước cách viết, TUYỆT ĐỐI không chép số/nội dung ví dụ):\n"
            f"{good}\n{bad}")


def _slide_text(slide: dict[str, Any]) -> str:
    parts = [str(slide.get(k) or "") for k in
             ("title", "conclusion", "notes", "left_title", "right_title")]
    for k in ("bullets", "left_bullets", "right_bullets", "recommendations"):
        parts.extend(str(b) for b in (slide.get(k) or []))
    for kpi in slide.get("kpis") or []:
        if isinstance(kpi, dict):
            parts.append(f"{kpi.get('label','')} {kpi.get('value','')}")
    spec = slide.get("graphic_spec")
    if isinstance(spec, dict):
        parts.append(str(spec.get("kind") or ""))
    return "\n".join(parts)


def _has_number(text: str) -> bool:
    return bool(re.search(r"\d", text or ""))


def _visual_payload_ok(slide: dict[str, Any]) -> tuple[bool, str]:
    layout = str(slide.get("layout") or "")
    if layout == "kpi" and not (slide.get("kpis") or []):
        return False, "layout kpi nhưng không có kpis"
    if layout == "chart" and not (slide.get("chart") or slide.get("chart_data")):
        return False, "layout chart nhưng không có dữ liệu biểu đồ"
    if layout in ("table", "tolerance-table") and not (slide.get("rows") or slide.get("table")):
        return False, "layout bảng nhưng không có rows"
    if layout == "graphic":
        spec = slide.get("graphic_spec")
        if not isinstance(spec, dict) or not spec.get("kind"):
            return False, "layout graphic nhưng thiếu graphic_spec.kind"
    if layout == "process" and not (slide.get("steps") or slide.get("bullets")):
        return False, "layout process nhưng không có steps"
    if layout == "code":
        cb = slide.get("code_block")
        has_cb = isinstance(cb, dict) and bool(str(cb.get("code") or "").strip())
        if not has_cb and not str(slide.get("code") or "").strip():
            return False, "layout code nhưng không có code"
    return True, ""


def score_slide(slide: dict[str, Any], *, brief: dict[str, Any],
                deck_slides: list[dict[str, Any]], index: int) -> dict[str, Any]:
    """Chấm tất định 0-100 một slide: brief / nội dung / thiết kế. 0 token."""
    issues: list[str] = []
    hard: list[str] = []
    score = 100
    layout = str(slide.get("layout") or "")
    title = str(slide.get("title") or "").strip()
    conclusion = str(slide.get("conclusion") or "").strip()
    text = _slide_text(slide)
    low = text.lower()
    is_content = layout not in ("cover", "agenda", "section")

    for term in brief.get("forbidden") or []:
        if _term_covered(term, low):
            hard.append(f"chứa cấm kỵ '{term}'")
            score -= 30
    if layout not in ALL_LAYOUTS:
        hard.append(f"layout '{layout}' không hợp lệ")
        score -= 20
    if not title:
        hard.append("thiếu tiêu đề")
        score -= 20
    filler = [f for f in _GENERIC_FILLER if f in low]
    if filler:
        issues.append(f"chữ mẫu chung chung: {', '.join(filler[:3])}")
        score -= min(24, 8 * len(filler))
    if is_content:
        if not conclusion:
            issues.append("thiếu kết luận riêng")
            score -= 18
        elif not _has_number(conclusion) and not re.search(r"[A-ZÀ-Ỹ][\wÀ-ỹ]+", conclusion):
            issues.append("kết luận không có số/đối tượng cụ thể")
            score -= 12
        if title and not _has_number(title) and len(title.split()) <= 3:
            issues.append("tiêu đề chung chung, không phải kết luận cụ thể")
            score -= 8
        bullets = [str(b) for b in (slide.get("bullets") or []) if str(b).strip()]
        has_payload = bool(bullets or slide.get("kpis") or slide.get("rows") or slide.get("table")
                           or slide.get("chart") or slide.get("graphic_spec")
                           or slide.get("steps") or slide.get("milestones")
                           or slide.get("code_block") or slide.get("code")
                           or slide.get("vision_boxes") or slide.get("callouts")
                           or slide.get("left_bullets") or slide.get("right_bullets")
                           or slide.get("measurements") or slide.get("tolerances")
                           or slide.get("spec_groups") or slide.get("fmea_items")
                           or slide.get("tech_verdict"))
        if not has_payload:
            issues.append("không có bằng chứng/hình chính")
            score -= 15
        if len(bullets) > 6:
            issues.append(f"quá dày chữ ({len(bullets)} bullet)")
            score -= 8
        # Số liệu phải có nguồn hoặc thẻ giả định.
        if _has_number(text) and "[nguồn" not in low and "[giả định]" not in low \
                and "[assumption]" not in low and "nguồn:" not in low \
                and not re.search(r"\[F\d+\]", text) \
                and not (slide.get("evidence_ids") or []):
            issues.append("có số liệu nhưng thiếu [Nguồn: ...] hoặc [GIẢ ĐỊNH]")
            score -= 12
    # Slot enum + chống lặp archetype với slide kề trước.
    for field, allowed in (("archetype", ARCHETYPES), ("density", DENSITIES),
                           ("accent_role", ACCENT_ROLES)):
        val = str(slide.get(field) or "")
        if val and val not in allowed:
            issues.append(f"{field} '{val}' ngoài enum cho phép")
            score -= 8
    arch = str(slide.get("archetype") or "")
    if arch and index > 0 and arch == str(deck_slides[index - 1].get("archetype") or ""):
        issues.append(f"archetype '{arch}' lặp slide kề trước")
        score -= 8
    if str(slide.get("density") or "") == "low" and len(slide.get("bullets") or []) > 3:
        issues.append("density=low nhưng quá 3 bullet")
        score -= 6
    ok_payload, payload_issue = _visual_payload_ok(slide)
    if not ok_payload:
        issues.append(payload_issue)
        score -= 15
    # Trùng lặp với slide khác.
    for j, other in enumerate(deck_slides):
        if j == index or not isinstance(other, dict):
            continue
        if title and title.lower() == str(other.get("title") or "").strip().lower():
            issues.append(f"tiêu đề trùng slide {j + 1}")
            score -= 12
            break
    for j, other in enumerate(deck_slides):
        if j == index or not isinstance(other, dict):
            continue
        oc = str(other.get("conclusion") or "").strip().lower()
        if conclusion and oc and conclusion.lower() == oc:
            issues.append(f"kết luận trùng slide {j + 1}")
            score -= 12
            break
    # Nhịp thiết kế: kẹp giữa hai slide cùng layout.
    if 0 < index < len(deck_slides) - 1:
        prev_l = str(deck_slides[index - 1].get("layout") or "")
        next_l = str(deck_slides[index + 1].get("layout") or "")
        if layout and layout == prev_l == next_l:
            issues.append("3 slide liên tiếp cùng layout (lặp khuôn)")
            score -= 8
    score = max(0, min(100, score))
    return {"index": index, "title": title, "layout": layout, "score": score,
            "issues": issues, "hard_issues": hard,
            "error_codes": [_error_code(i) for i in hard + issues],
            "weak": bool(hard) or score < WEAK_THRESHOLD}


_ERROR_CODES = (
    ("cấm kỵ", "E_BRIEF_FORBIDDEN"), ("layout", "E_LAYOUT"), ("tiêu đề", "E_HEADLINE"),
    ("kết luận", "E_CONCLUSION"), ("chữ mẫu", "E_FILLER"), ("nguồn", "E_EVIDENCE"),
    ("trùng", "E_DUPLICATE"), ("archetype", "E_ARCHETYPE"), ("density", "E_DENSITY"),
    ("enum", "E_SLOT_ENUM"), ("bằng chứng", "E_EVIDENCE"), ("dày chữ", "E_DENSITY"),
)


def _error_code(issue: str) -> str:
    low = issue.lower()
    for key, code in _ERROR_CODES:
        if key in low:
            return code
    return "E_CONTENT"


CLAIM_TYPES = ("fact", "observation", "insight", "hypothesis", "recommendation")


def classify_claim(text: str) -> str:
    low = (text or "").lower()
    if any(w in low for w in ("đề xuất", "khuyến nghị", "cần ", "nên ", "quyết định")):
        return "recommendation"
    if any(w in low for w in ("có thể do", "giả thuyết", "nghi ngờ", "ước tính", "[giả định]")):
        return "hypothesis"
    if any(w in low for w in ("cho thấy", "chứng tỏ", "nguyên nhân", "do ", "vì ")):
        return "insight"
    if any(w in low for w in ("quan sát", "ghi nhận", "phát hiện")):
        return "observation"
    return "fact"


def build_claim_evidence_graph(plan: dict[str, Any],
                               facts: list[dict[str, str]]) -> dict[str, Any]:
    """Claim-Evidence Graph: mỗi kết luận slide là một claim, nối tới evidence
    ID [Fxx]/evidence_ids; claim có số mà không nối được evidence là unsupported."""
    fact_ids = {f["id"] for f in facts}
    claims, unsupported = [], []
    for i, slide in enumerate(plan.get("slides") or []):
        if not isinstance(slide, dict):
            continue
        concl = str(slide.get("conclusion") or "").strip()
        if not concl:
            continue
        refs = [r for r in re.findall(r"\[(F\d+)\]", _slide_text(slide)) if r in fact_ids]
        refs += [str(x) for x in (slide.get("evidence_ids") or []) if str(x) in fact_ids]
        claim = {"slide_index": i, "claim": concl[:240],
                 "type": classify_claim(concl), "evidence_ids": sorted(set(refs))}
        claims.append(claim)
        if _has_number(concl) and not claim["evidence_ids"] \
                and "[nguồn" not in concl.lower() and "[giả định]" not in concl.lower():
            unsupported.append(claim)
    return {"facts": facts, "claims": claims, "unsupported_claims": unsupported}


def score_deck(plan: dict[str, Any], brief: dict[str, Any]) -> list[dict[str, Any]]:
    slides = [s for s in (plan.get("slides") or []) if isinstance(s, dict)]
    return [score_slide(s, brief=brief, deck_slides=slides, index=i)
            for i, s in enumerate(slides)]


def allowed_layouts_for(slide: dict[str, Any]) -> list[str]:
    """Lựa chọn giới hạn cho model yếu: giữ layout hiện tại + vài dạng thay thế
    hợp nội dung, không đưa cả danh mục 21 layout."""
    cur = str(slide.get("layout") or "two-col")
    alts = ["two-col", "kpi", "chart", "table", "graphic", "conclusion"]
    out = [cur] + [a for a in alts if a != cur]
    return [a for a in out if a in ALL_LAYOUTS][:6]


def extract_atomic_facts(source_text: str, limit: int = 24) -> list[dict[str, str]]:
    """Tách dữ kiện nguyên tử có số từ nguồn, gán ID F01.. để model trích dẫn
    thay vì bịa số. Tất định, 0 token."""
    facts: list[dict[str, str]] = []
    seen: set[str] = set()
    for raw in re.split(r"[\n;]+", source_text or ""):
        line = re.sub(r"\s+", " ", raw).strip(" -•|")
        if len(line) < 8 or not _has_number(line) or line.lower() in seen:
            continue
        seen.add(line.lower())
        facts.append({"id": f"F{len(facts) + 1:02d}", "text": line[:220], "type": classify_claim(line)})
        if len(facts) >= limit:
            break
    return facts


def facts_block(facts: list[dict[str, str]]) -> str:
    if not facts:
        return ""
    return ("DỮ KIỆN NGUYÊN TỬ (chỉ dùng số ở đây, trích dẫn [Fxx] và điền "
            "evidence_ids; số ngoài danh sách = bịa, bị chấm fail):\n"
            + "\n".join(f"[{f['id']}] {f['text']}" for f in facts))


def build_slide_repair_prompt(*, slide: dict[str, Any], verdict: dict[str, Any],
                              brief_text: str, domain: str,
                              neighbor_titles: list[str],
                              source_excerpt: str = "", facts: list[dict[str, str]] | None = None,
                              must_missing: list[str] | None = None,
                              scene_feedback: str = "") -> str:
    """Một lượt = một slide = một quyết định. Schema chặt + phản hồi hình học thực tế."""
    problems = verdict.get("hard_issues", []) + verdict.get("issues", [])
    lines = [
        "NHIỆM VỤ DUY NHẤT: viết lại đúng MỘT slide dưới đây cho hết các lỗi nội dung và hình học đã chấm. "
        "Không đổi số slide, không viết slide khác.",
        brief_text,
        few_shot_block(domain),
        f"ĐIỂM HIỆN TẠI: {verdict.get('score')}/100. LỖI PHẢI SỬA: "
        + ("; ".join(problems) if problems else "nội dung còn chung chung"),
    ]
    if scene_feedback:
        lines.append(scene_feedback)
    if must_missing:
        lines.append("Yêu cầu brief còn thiếu trong deck (đưa vào slide này nếu hợp nội dung): "
                     + "; ".join(must_missing))
    if neighbor_titles:
        lines.append("Tiêu đề slide kề (không trùng): " + " | ".join(neighbor_titles))
    if facts:
        lines.append(facts_block(facts))
    elif source_excerpt.strip():
        lines.append("DỮ KIỆN NGUỒN (chỉ dùng số ở đây, ghi [Nguồn: tên]; không có số thì ghi [GIẢ ĐỊNH]):\n"
                     + source_excerpt.strip()[:1600])
    lines.append(
        "SCHEMA BẮT BUỘC — trả DUY NHẤT JSON Patch {\"patch\": {...}} CHỈ chứa "
        "field cần sửa trong: layout, archetype, density, accent_role, visual_intent, "
        "icon_id, asset_id, title, conclusion, bullets (tối đa 5), left_title, left_bullets, "
        "right_title, right_bullets, notes, evidence_ids; thêm kpis/table/chart/"
        "graphic_spec/steps/milestones/code_block CHỈ khi layout cần. "
        f"archetype chỉ chọn: {', '.join(ARCHETYPES)} (không lặp slide kề); "
        f"density: {', '.join(DENSITIES)}; accent_role: {', '.join(ACCENT_ROLES)}. "
        f"layout chỉ được chọn trong: {', '.join(allowed_layouts_for(slide))}. "
        "title là kết luận cụ thể có đối tượng/số; conclusion một câu có số hoặc "
        "đối tượng cụ thể + nguyên nhân/hệ quả; cấm chữ mẫu chung chung. "
        "TUYỆT ĐỐI không tọa độ/kích thước/màu/font, không `graphics` primitive — "
        "bạn quyết nội dung và ý đồ bố cục (`visual_intent`), app lo hình học.")
    import json as _json
    lines.append("SLIDE HIỆN TẠI:\n" + _json.dumps(slide, ensure_ascii=False)[:3000])
    return "\n\n".join(x for x in lines if x)


def candidate_is_better(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """Chỉ nhận ứng viên khi điểm cải thiện rõ và không thêm lỗi cứng."""
    if new.get("hard_issues") and not old.get("hard_issues"):
        return False
    if old.get("hard_issues") and not new.get("hard_issues"):
        return True
    return int(new.get("score", 0)) >= int(old.get("score", 0)) + 5
