"""Pipeline tạo/sửa báo cáo tối ưu token (3 chế độ, duyệt dàn ý, cache chunk, QC code trước AI, kiểm soát ngân sách)."""

from __future__ import annotations

import asyncio
import copy
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from app.evidence_guard import apply_evidence_guard, image_sources, merge_reports, source_block_for_prompt
from app.skill_pack import compose_system_prompt
from app.brief import brief_block, extract_brief, repair_deck_brief, verify_deck_brief
from app.ai_client import AIClientError, OpenAICompatibleClient, _is_transient_ai_error
from app.ai_log import log_ai_event, normalize_feature_key
from app.cache import compute_sha256_text, get_cached_analysis, set_cached_analysis
from app.code_context import extract_relevant_code_segments, format_code_block_for_slide
from app.design_system import resolve_archetype_and_layout, resolve_creativity_level
from app.ingest import (
    ChunkingReport,
    build_extractive_chunk_digest,
    build_reference_chunks,
    retrieve_relevant_chunks,
)
from app.qc_code import run_code_qc
from app.live_stream import SlideStreamExtractor, changed_blocks, extract_stream_headlines
from app.template_first import (
    apply_template_first,
    apply_template_first_single,
    designer_slot_prompt,
    scene_feedback_for_model,
)
from app.skills_loader import (
    build_slide_type_skill_guidance,
    get_skill_display_label,
    get_skill_for_step,
    is_step_skill_disabled,
    resolve_skills_for_slide,
)
from app.slide_ir import (
    PERMISSION_LEVELS,
    normalize_locks,
    normalize_permission,
    parse_slide_scope,
    upgrade_plan_to_ir,
)
from app.source_registry import filter_sources_for_slide
from app.templates import (
    ALL_LAYOUTS,
    DEFAULT_THEME_ID,
    VALID_LAYOUTS,
    VALID_RAG,
    get_template,
    resolve_theme,
)
from app.model_profile import resolve_model_profile
from app.weak_model import (
    MAX_CRITIQUE_ROUNDS, build_slide_repair_prompt, candidate_is_better,
    build_claim_evidence_graph, detect_domain, extract_atomic_facts, few_shot_block, score_deck, score_slide,
)
from app.token_budget import (
    BudgetConfig,
    BudgetExceededError,
    BudgetTracker,
    classify_token_strategy,
    compute_artifact_max_tokens,
    route_model_for_task,
)

PIPELINE_STEPS = ("planner", "analyst", "writer", "designer", "qa")

# --- Chỉ đạo trong prompt người dùng thắng mặc định (số slide / sáng tạo) ---
_WORD_NUMBERS = {"một": 1, "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6,
                 "bảy": 7, "tám": 8, "chín": 9, "mười": 10, "mươi": 10}


def _num(tok: str) -> Optional[int]:
    tok = tok.strip().lower()
    if tok.isdigit():
        return int(tok)
    return _WORD_NUMBERS.get(tok)


def parse_prompt_directives(prompt: str, *, current_total: int = 0) -> dict[str, Any]:
    """Đọc chỉ đạo cứng từ prompt: tổng số slide / thêm-bớt slide / mức sáng tạo.

    Prompt người dùng là lệnh ưu tiên cao nhất; mặc định chỉ dùng khi prompt không nói.
    Trả {target_total: int|None, creativity: str|None}.
    """
    text = f" {(prompt or '').lower()} "
    target: Optional[int] = None
    num = r"(\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)"
    m = re.search(rf"(?:thêm|tăng|bổ sung|chèn)\s+(?:thêm\s+)?{num}\s*(?:slide|trang)", text)
    if m and current_total:
        target = current_total + (_num(m.group(1)) or 0)
    if target is None:
        m = re.search(rf"(?:bớt|bỏ|xóa|xoá|giảm|rút)\s+(?:bớt\s+)?{num}\s*(?:slide|trang)", text)
        if m and current_total:
            target = max(1, current_total - (_num(m.group(1)) or 0))
    if target is None:
        m = re.search(rf"(\d+)\s*[-–]\s*(\d+)\s*(?:slide|trang)\b", text)
        if m:
            target = _num(m.group(2))
    if target is None:
        m = re.search(
            rf"(?:tổng(?:\s+cộng)?|thành|gồm|có|đúng|chỉ|khoảng|làm|tạo|viết|soạn|rút\s+(?:gọn\s+)?(?:còn|xuống)|còn)\s+{num}\s*(?:slide|trang)",
            text)
        if m:
            target = _num(m.group(1))
    if target is None:
        m = re.search(rf"\b{num}\s*[-–]?\s*(?:slides?|trang)\b", text)
        if m:
            target = _num(m.group(1))
    if target is not None:
        target = max(1, min(60, int(target)))
    creativity: Optional[str] = None
    if re.search(r"sáng tạo|phá cách|đột phá|ấn tượng|đẹp hơn|thiết kế lại", text):
        creativity = "creative"
    elif re.search(r"giữ nguyên|không đổi|chỉ sửa chữ|đừng thay đổi|nguyên bản", text):
        creativity = "strict"
    return {"target_total": target, "creativity": creativity}


VALID_OPTIMIZATION_MODES = ("economy", "balanced", "quality")
VALID_AI_PERMISSIONS = ("text_only", "content", "layout", "redesign", "text_and_layout", "full")

STEP_LABELS = {
    "planner": "Bước 1 — Planner (Lập dàn ý & cấu trúc slide)",
    "analyst": "Bước 2 — Analyst (Phân tích số liệu & KPI)",
    "writer": "Bước 3 — Writer (Soạn nội dung điều hành)",
    "designer": "Bước 4 — Designer (Tạo Slide Plan JSON)",
    "code_qc": "QC Code (Kiểm tra số liệu, tràn chữ & schema bằng Python)",
    "qa": "Bước 5 — QA Reviewer (Kiểm định & hiệu chỉnh bằng AI)",
}

EventCallback = Callable[[str, dict[str, Any]], Awaitable[None]]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class PipelineCancelledError(Exception):
    """Ngoại lệ khi người dùng bấm nút Dừng hủy tác vụ pipeline."""


class PipelineParseError(Exception):
    """Lỗi khi JSON từ Designer hoặc QA bị hỏng không thể phân tích."""

    def __init__(self, step: str, message: str, raw_snippet: str = "") -> None:
        super().__init__(message)
        self.step = step
        self.message = message
        self.raw_snippet = raw_snippet[:500]


def extract_json_object(raw_text: str, step: str = "designer") -> dict[str, Any]:
    """
    Parse JSON chịu lỗi: bóc code fence ```json ... ```, cắt chữ thừa xung quanh,
    hỗ trợ cả JSON array `[ {...}, ... ]` bọc thành `{"slides": ...}`,
    báo lỗi rõ ràng kèm trích đoạn nếu JSON thực sự hỏng.
    """
    text = (raw_text or "").strip()
    if not text:
        raise PipelineParseError(step, f"Bước {step} trả về nội dung rỗng thay vì JSON.")

    def _coerce(parsed: Any) -> Optional[dict[str, Any]]:
        if isinstance(parsed, dict):
            return parsed
        if isinstance(parsed, list) and parsed and all(isinstance(x, dict) for x in parsed):
            return {"slides": parsed}
        return None

    try:
        coerced = _coerce(json.loads(text))
        if coerced is not None:
            return coerced
    except json.JSONDecodeError:
        pass

    fence_matches = re.findall(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    for block in fence_matches:
        candidate = block.strip()
        try:
            coerced = _coerce(json.loads(candidate))
            if coerced is not None:
                return coerced
        except json.JSONDecodeError:
            continue

    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = text[first_brace : last_brace + 1]
        try:
            coerced = _coerce(json.loads(candidate))
            if coerced is not None:
                return coerced
        except json.JSONDecodeError:
            cleaned = re.sub(r",\s*([}\]])", r"\1", candidate)
            try:
                coerced = _coerce(json.loads(cleaned))
                if coerced is not None:
                    return coerced
            except json.JSONDecodeError as exc:
                raise PipelineParseError(
                    step,
                    f"JSON từ bước {step} không hợp lệ ({exc.msg} tại dòng {exc.lineno}, cột {exc.colno}).",
                    raw_snippet=candidate,
                ) from exc

    first_bracket = text.find("[")
    last_bracket = text.rfind("]")
    if first_bracket != -1 and last_bracket > first_bracket:
        candidate_arr = text[first_bracket : last_bracket + 1]
        try:
            coerced = _coerce(json.loads(candidate_arr))
            if coerced is not None:
                return coerced
        except json.JSONDecodeError:
            pass

    raise PipelineParseError(
        step,
        f"Không tìm thấy đối tượng JSON hợp lệ trong phản hồi của bước {step}.",
        raw_snippet=text,
    )


def _unwrap_slide_plan_dict(parsed: dict[str, Any]) -> dict[str, Any]:
    """
    Bóc lớp vỏ thường gặp từ LLM (vd `{"slide_plan": {"slides": [...]}}`, `{"deck": {...}}`, `{"pages": [...]}`)
    để không bao giờ làm rớt danh sách slide hợp lệ.
    """
    if not isinstance(parsed, dict):
        return {}
    if isinstance(parsed.get("slides"), list) and len(parsed["slides"]) > 0:
        return parsed
    for alt_key in ("pages", "items", "cards", "slide_list"):
        val = parsed.get(alt_key)
        if isinstance(val, list) and val and any(isinstance(x, dict) for x in val):
            out = dict(parsed)
            out["slides"] = val
            return out
    for wrap_key in ("slide_plan", "revised_slide_plan", "deck", "presentation", "report", "data", "result"):
        nested = parsed.get(wrap_key)
        if isinstance(nested, dict):
            unwrapped = _unwrap_slide_plan_dict(nested)
            if isinstance(unwrapped.get("slides"), list) and len(unwrapped["slides"]) > 0:
                merged = dict(unwrapped)
                for meta_k in ("title", "subtitle", "theme"):
                    if not merged.get(meta_k) and parsed.get(meta_k):
                        merged[meta_k] = parsed[meta_k]
                return merged
    return parsed


def _summarize_slide_for_live_log(slide: dict[str, Any], idx: int, total: int) -> str:
    """Tạo tóm tắt ngắn gọn nội dung riêng của từng slide cho Live View & Nhật ký AI."""
    layout = str(slide.get("layout") or "agenda").upper()
    title = str(slide.get("title") or f"Slide {idx + 1}").strip()
    detail = str(slide.get("conclusion") or "").strip()
    if not detail:
        kpis = slide.get("kpis") or []
        if kpis and isinstance(kpis[0], dict):
            detail = ", ".join(
                f"{k.get('label', 'KPI')}: {k.get('value', '')}{k.get('unit', '')}"
                for k in kpis[:2]
                if isinstance(k, dict)
            )
    if not detail:
        bullets = slide.get("bullets") or []
        if bullets:
            detail = str(bullets[0]).strip()
    if not detail and isinstance(slide.get("chart"), dict):
        detail = str(slide["chart"].get("title") or "Biểu đồ số liệu")
    if not detail and isinstance(slide.get("table"), dict):
        detail = f"Bảng {len(slide['table'].get('rows') or [])} dòng"
    if not detail and (slide.get("steps") or []):
        detail = f"{len(slide['steps'])} bước quy trình"
    snippet = f" — {detail[:90]}" if detail else ""
    return f"Slide {idx + 1}/{total} [{layout}] {title[:64]}{snippet}"


def _normalize_rag(val: Any) -> str:
    cleaned = str(val or "").strip().lower()
    if cleaned in VALID_RAG:
        return cleaned
    if cleaned in ("đạt", "ok", "xanh", "good", "pass", "low"):
        return "green"
    if cleaned in ("nguy cơ", "đỏ", "cao", "critical", "high", "fail", "error"):
        return "red"
    return "amber"


def _normalize_float(val: Any) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = re.sub(r"[^0-9.\-]", "", str(val or "").replace(",", ""))
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def normalize_slide(slide: dict[str, Any], index: int = 0) -> dict[str, Any]:
    """Chuẩn hóa 1 slide (hỗ trợ đủ 14 layout gồm `code` + Slide IR v2.0) cho UI QML và PPTX native."""
    if not isinstance(slide, dict):
        slide = {}

    raw_layout = str(slide.get("layout") or slide.get("archetype") or "agenda").strip().lower()
    if raw_layout in ALL_LAYOUTS:
        layout = raw_layout
    else:
        _arch, mapped = resolve_archetype_and_layout(raw_layout)
        layout = mapped if raw_layout and mapped in ALL_LAYOUTS else ("cover" if index == 0 else "agenda")

    raw_bullets = slide.get("bullets") or slide.get("points") or slide.get("items") or []
    bullets = [str(b).strip() for b in raw_bullets if str(b).strip()]
    left_title = str(slide.get("left_title") or "").strip()
    right_title = str(slide.get("right_title") or "").strip()
    left_bullets = [str(b).strip() for b in (slide.get("left_bullets") or []) if str(b).strip()]
    right_bullets = [str(b).strip() for b in (slide.get("right_bullets") or []) if str(b).strip()]
    # Chịu biến thể JSON từ Qwen: `left`/`right` dạng object hoặc `columns: [{title, items}, ...]`
    if isinstance(slide.get("left"), dict):
        left_title = left_title or str(slide["left"].get("title") or "").strip()
        if not left_bullets:
            left_bullets = [str(b).strip() for b in (slide["left"].get("bullets") or slide["left"].get("items") or []) if str(b).strip()]
    if isinstance(slide.get("right"), dict):
        right_title = right_title or str(slide["right"].get("title") or "").strip()
        if not right_bullets:
            right_bullets = [str(b).strip() for b in (slide["right"].get("bullets") or slide["right"].get("items") or []) if str(b).strip()]
    if isinstance(slide.get("columns"), list) and len(slide["columns"]) >= 2 and not (left_bullets or right_bullets):
        c0, c1 = slide["columns"][0], slide["columns"][1]
        if isinstance(c0, dict):
            left_title = left_title or str(c0.get("title") or "").strip()
            left_bullets = [str(b).strip() for b in (c0.get("bullets") or c0.get("items") or c0.get("points") or []) if str(b).strip()]
        if isinstance(c1, dict):
            right_title = right_title or str(c1.get("title") or "").strip()
            right_bullets = [str(b).strip() for b in (c1.get("bullets") or c1.get("items") or c1.get("points") or []) if str(b).strip()]
    if layout in ("two-col", "comparison") and not left_bullets and not right_bullets and bullets:
        mid = max(1, (len(bullets) + 1) // 2)
        left_bullets = bullets[:mid]
        right_bullets = bullets[mid:]

    kpis: list[dict[str, Any]] = []
    for item in (slide.get("kpis") or slide.get("metrics") or slide.get("stats") or []):
        if not isinstance(item, dict):
            continue
        raw_val = item.get("value") if item.get("value") is not None else item.get("val")
        kpi_entry: dict[str, Any] = {
            "label": str(item.get("label") or item.get("name") or item.get("title") or "Chỉ số").strip(),
            "value": str(raw_val if raw_val is not None else "—").strip(),
            "unit": str(item.get("unit") or "").strip(),
            "delta": str(item.get("delta") or item.get("change") or "").strip(),
            "rag": _normalize_rag(item.get("rag") or item.get("status")),
        }
        if item.get("target") or item.get("goal"):
            kpi_entry["target"] = str(item.get("target") or item.get("goal")).strip()
        if item.get("reason") or item.get("note") or item.get("detail"):
            kpi_entry["reason"] = str(item.get("reason") or item.get("note") or item.get("detail")).strip()
        if item.get("progress") is not None:
            kpi_entry["progress"] = max(0.0, min(100.0, _normalize_float(item["progress"])))
        raw_spark = item.get("sparkline") or item.get("trend")
        if isinstance(raw_spark, list) and raw_spark:
            kpi_entry["sparkline"] = [_normalize_float(v) for v in raw_spark[:12]]
        kpis.append(kpi_entry)

    steps_norm: list[dict[str, str]] = []
    for i_st, st in enumerate(slide.get("steps") or [], start=1):
        if isinstance(st, str) and st.strip():
            # Chịu biến thể Qwen trả mảng chuỗi cho `steps`
            parts = re.split(r"\s*[—–\-:]\s*", st.strip(), maxsplit=1)
            steps_norm.append({
                "step": f"{i_st:02d}",
                "title": parts[0].strip()[:60] or f"Bước {i_st}",
                "detail": (parts[1].strip() if len(parts) > 1 else ""),
                "rag": "amber",
            })
            continue
        if not isinstance(st, dict):
            continue
        st_entry: dict[str, str] = {
            "step": str(st.get("step") or f"{i_st:02d}").strip(),
            "title": str(st.get("title") or st.get("name") or f"Bước {i_st}").strip(),
            "detail": str(st.get("detail") or st.get("description") or st.get("desc") or "").strip(),
            "rag": _normalize_rag(st.get("rag") or st.get("status")),
        }
        for extra_k, aliases in (
            ("input", ("input",)), ("output", ("output",)),
            ("duration", ("duration", "time", "sla")), ("owner", ("owner", "lead")),
        ):
            val = next((st.get(a) for a in aliases if st.get(a)), None)
            if val:
                st_entry[extra_k] = str(val).strip()
        steps_norm.append(st_entry)

    milestones_norm: list[dict[str, str]] = []
    for i_ms, ms in enumerate((slide.get("milestones") or [])[:5], start=1):
        if isinstance(ms, str) and ms.strip():
            parts = re.split(r"\s*[—–\-:]\s*", ms.strip(), maxsplit=2)
            milestones_norm.append({
                "date": parts[0].strip()[:24] if len(parts) >= 2 else f"Mốc {i_ms}",
                "title": (parts[1].strip() if len(parts) >= 2 else parts[0].strip())[:60],
                "detail": parts[2].strip() if len(parts) >= 3 else "",
                "rag": "amber",
            })
            continue
        if not isinstance(ms, dict):
            continue
        milestones_norm.append(
            {
                "date": str(ms.get("date") or ms.get("time") or ms.get("phase") or ms.get("when") or f"Mốc {i_ms}").strip(),
                "title": str(ms.get("title") or ms.get("name") or f"Giai đoạn {i_ms}").strip(),
                "detail": str(ms.get("detail") or ms.get("description") or "").strip(),
                "rag": _normalize_rag(ms.get("rag") or ms.get("status")),
            }
        )

    table_norm: Optional[dict[str, Any]] = None
    raw_table = slide.get("table")
    if not isinstance(raw_table, dict) and (slide.get("headers") or slide.get("columns") or slide.get("rows")):
        raw_table = {
            "headers": slide.get("headers") or slide.get("columns") or [],
            "rows": slide.get("rows") or [],
            "highlight_rows": slide.get("highlight_rows") or [],
        }
    if isinstance(raw_table, dict):
        headers = [str(h).strip() for h in (raw_table.get("headers") or raw_table.get("columns") or raw_table.get("cols") or []) if str(h).strip()]
        rows_raw = raw_table.get("rows") or raw_table.get("data") or raw_table.get("items") or []
        norm_rows: list[list[str]] = []
        if not headers and rows_raw and isinstance(rows_raw[0], dict):
            headers = [str(k).strip() for k in list(rows_raw[0].keys())[:8]]
        col_count = len(headers)
        for row in rows_raw:
            if isinstance(row, dict) and headers:
                vals = [str(row.get(h) if row.get(h) is not None else "").strip() for h in headers]
            elif isinstance(row, list):
                vals = [str(c if c is not None else "").strip() for c in row]
            else:
                continue
            if col_count == 0 and vals:
                col_count = len(vals)
                headers = [f"Cột {i + 1}" for i in range(col_count)]
            if col_count > 0:
                if len(vals) < col_count:
                    vals.extend([""] * (col_count - len(vals)))
                elif len(vals) > col_count:
                    vals = vals[:col_count]
                norm_rows.append(vals)
        if headers:
            table_norm = {"headers": headers[:8], "rows": [r[:8] for r in norm_rows[:8]]}
            if isinstance(raw_table.get("highlight_rows"), list):
                table_norm["highlight_rows"] = [int(i) for i in raw_table["highlight_rows"] if isinstance(i, int) and i >= 0]
            if isinstance(raw_table.get("highlight_cols"), list):
                table_norm["highlight_cols"] = [int(i) for i in raw_table["highlight_cols"] if isinstance(i, int) and i >= 0]
            raw_htone = str(raw_table.get("highlight_tone") or "").strip().lower()
            if raw_htone in ("positive", "danger", "accent", "good", "bad", "green", "red"):
                table_norm["highlight_tone"] = (
                    "positive" if raw_htone in ("positive", "good", "green")
                    else ("danger" if raw_htone in ("danger", "bad", "red") else "accent")
                )

    chart_norm: Optional[dict[str, Any]] = None
    raw_chart = slide.get("chart") if isinstance(slide.get("chart"), dict) else (
        slide.get("chart_data") if isinstance(slide.get("chart_data"), dict) else None
    )
    if isinstance(raw_chart, dict):
        raw_ctype = str(raw_chart.get("type") or "column").strip().lower()
        ctype_map = {
            "column": "column", "vertical_bar": "column", "col": "column",
            "bar": "bar", "horizontal_bar": "bar", "ranked_bar": "bar",
            "line": "line", "area": "line", "trend": "line",
            "pie": "pie", "donut": "pie", "doughnut": "pie",
        }
        ctype = ctype_map.get(raw_ctype, "column")
        categories = [str(c).strip() for c in (raw_chart.get("categories") or raw_chart.get("labels") or raw_chart.get("x_labels") or raw_chart.get("x") or []) if str(c).strip()]
        series_list: list[dict[str, Any]] = []
        raw_series = raw_chart.get("series") or raw_chart.get("datasets") or []
        if not raw_series and isinstance(raw_chart.get("data"), list) and raw_chart["data"]:
            if isinstance(raw_chart["data"][0], dict):
                categories = categories or [str(it.get("label") or it.get("name") or it.get("category") or f"M{i+1}").strip()
                                            for i, it in enumerate(raw_chart["data"]) if isinstance(it, dict)]
                raw_series = [{"name": str(raw_chart.get("unit") or raw_chart.get("title") or "Giá trị"),
                               "values": [it.get("value") if it.get("value") is not None else it.get("y", 0)
                                          for it in raw_chart["data"] if isinstance(it, dict)]}]
            else:
                raw_series = [{"name": str(raw_chart.get("title") or "Giá trị"), "values": raw_chart["data"]}]
        for s in raw_series:
            if not isinstance(s, dict):
                continue
            raw_vals = s.get("values") if s.get("values") is not None else (s.get("data") if s.get("data") is not None else s.get("y"))
            if not isinstance(raw_vals, list):
                continue
            vals = [_normalize_float(v) for v in raw_vals]
            if ctype == "pie":
                vals = [abs(v) for v in vals]
            series_list.append(
                {
                    "name": str(s.get("name") or s.get("label") or "Chuỗi").strip(),
                    "values": vals,
                }
            )
        if categories and series_list:
            cat_len = len(categories)
            for s in series_list:
                if len(s["values"]) < cat_len:
                    s["values"].extend([0.0] * (cat_len - len(s["values"])))
                elif len(s["values"]) > cat_len:
                    s["values"] = s["values"][:cat_len]
            if ctype == "pie":
                series_list = series_list[:1]
            chart_norm = {
                "type": ctype,
                "title": str(raw_chart.get("title") or "").strip(),
                "categories": categories,
                "series": series_list,
            }
            if raw_chart.get("unit"):
                chart_norm["unit"] = str(raw_chart["unit"]).strip()
            if raw_chart.get("annotation"):
                chart_norm["annotation"] = str(raw_chart["annotation"]).strip()
            raw_target = raw_chart.get("target_value") if raw_chart.get("target_value") is not None else raw_chart.get("target")
            if raw_target is not None:
                chart_norm["target_value"] = _normalize_float(raw_target)
            if raw_chart.get("target_label"):
                chart_norm["target_label"] = str(raw_chart["target_label"]).strip()
            if isinstance(raw_chart.get("highlight_indices"), list):
                hl_idx = [int(i) for i in raw_chart["highlight_indices"]
                          if isinstance(i, (int, float)) and 0 <= int(i) < cat_len]
                if hl_idx:
                    chart_norm["highlight_indices"] = sorted(set(hl_idx))

    risks: list[dict[str, str]] = []
    for r in (slide.get("risks") or slide.get("mitigations") or [])[:7]:
        if not isinstance(r, dict):
            continue
        risks.append(
            {
                "risk": str(r.get("risk") or r.get("title") or r.get("issue") or "").strip(),
                "impact": str(r.get("impact") or r.get("effect") or "").strip(),
                "rag": _normalize_rag(r.get("rag") or r.get("severity") or r.get("level")),
                "action": str(r.get("action") or r.get("mitigation") or "").strip(),
                "owner": str(r.get("owner") or "chưa có dữ liệu").strip(),
                "deadline": str(r.get("deadline") or r.get("due") or "chưa có dữ liệu").strip(),
            }
        )
    if not risks and layout == "risk-action" and isinstance(table_norm, dict) and table_norm.get("rows"):
        for row in table_norm["rows"][:6]:
            padded = list(row) + [""] * max(0, 6 - len(row))
            risks.append({
                "risk": padded[0], "impact": padded[1], "rag": _normalize_rag(padded[2]),
                "action": padded[3], "owner": padded[4] or "chưa có dữ liệu",
                "deadline": padded[5] or "chưa có dữ liệu",
            })

    if layout == "conclusion" and not bullets:
        alt_recs = slide.get("recommendations") or slide.get("actions") or slide.get("decisions") or []
        bullets = [str(x).strip() for x in alt_recs if str(x).strip()][:5]

    concl_val = str(slide.get("conclusion") or "").strip()
    if layout == "conclusion" and not concl_val and bullets:
        concl_val = bullets[0]

    code_block_norm: Optional[dict[str, Any]] = None
    raw_cb = slide.get("code_block")
    if isinstance(raw_cb, dict) and str(raw_cb.get("code") or "").strip():
        fmt_cb = format_code_block_for_slide(
            str(raw_cb.get("code") or ""),
            language=str(raw_cb.get("language") or "python"),
        )
        code_block_norm = {
            "language": fmt_cb["language"],
            "filename": str(raw_cb.get("filename") or "").strip(),
            "code": fmt_cb["code"],
            "line_count": fmt_cb["line_count"],
            "truncated": fmt_cb["truncated"],
            "should_split": fmt_cb["should_split"],
        }
        raw_hl_lines = raw_cb.get("highlight_lines") or slide.get("highlight_lines")
        if isinstance(raw_hl_lines, list):
            hl_ln = [int(i) for i in raw_hl_lines
                     if isinstance(i, (int, float)) and 1 <= int(i) <= max(1, int(fmt_cb["line_count"]))]
            if hl_ln:
                code_block_norm["highlight_lines"] = sorted(set(hl_ln))
    elif layout == "code" and str(slide.get("code") or "").strip():
        fmt_cb = format_code_block_for_slide(str(slide.get("code") or ""), language=str(slide.get("language") or "python"))
        code_block_norm = {
            "language": fmt_cb["language"],
            "filename": str(slide.get("filename") or "").strip(),
            "code": fmt_cb["code"],
            "line_count": fmt_cb["line_count"],
            "truncated": fmt_cb["truncated"],
            "should_split": fmt_cb["should_split"],
        }
        raw_hl_lines = slide.get("highlight_lines")
        if isinstance(raw_hl_lines, list):
            hl_ln = [int(i) for i in raw_hl_lines
                     if isinstance(i, (int, float)) and 1 <= int(i) <= max(1, int(fmt_cb["line_count"]))]
            if hl_ln:
                code_block_norm["highlight_lines"] = sorted(set(hl_ln))

    result: dict[str, Any] = {
        "layout": layout,
        "variant": str(slide.get("variant") or "").strip(),
        "title": str(slide.get("title") or f"Slide {index + 1}").strip(),
        "conclusion": concl_val,
        "bullets": bullets,
        "left_title": left_title,
        "left_bullets": left_bullets,
        "right_title": right_title,
        "right_bullets": right_bullets,
        "kpis": kpis,
        "steps": steps_norm,
        "milestones": milestones_norm,
        "table": table_norm,
        "chart": chart_norm,
        "code_block": code_block_norm,
        "risks": risks,
        "image_path": str(slide.get("image_path") or "").strip(),
        "image_ref": str(slide.get("image_ref") or "").strip(),
        "image_caption": str(slide.get("image_caption") or "").strip(),
        "caption_title": str(slide.get("caption_title") or "").strip(),
        "citations": slide.get("citations") if isinstance(slide.get("citations"), list) else [],
        "locks": slide.get("locks") if isinstance(slide.get("locks"), dict) else {"locked": False, "locked_elements": []},
        "overflow_policy": str(slide.get("overflow_policy") or "auto_shrink").strip(),
        "notes": str(slide.get("notes") or "").strip(),
        "source": str(slide.get("source") or "").strip(),
    }
    if slide.get("slide_id"):
        result["slide_id"] = str(slide["slide_id"])
    if "original_slide_index" in slide and slide["original_slide_index"] is not None:
        result["original_slide_index"] = int(slide["original_slide_index"])
    if "edited" in slide:
        result["edited"] = bool(slide["edited"])
    if "images_count" in slide:
        result["images_count"] = int(slide.get("images_count") or 0)
    if isinstance(slide.get("boxes"), list):
        result["boxes"] = copy.deepcopy(slide["boxes"])
    # Đồ họa nâng cao: giữ nguyên bản vẽ cấu trúc + chịu biến thể key Qwen (blocks/links/stages).
    if isinstance(slide.get("graphic_spec"), dict):
        gs = copy.deepcopy(slide["graphic_spec"])
        kind_s = str(gs.get("kind") or "").lower()
        if kind_s != "optical_system" and not gs.get("nodes"):
            for alt_nk in ("blocks", "items", "components"):
                if isinstance(gs.get(alt_nk), list) and gs[alt_nk] and kind_s not in ("donut_infographic", "bar_infographic", "timeline_graphic"):
                    gs["nodes"] = gs[alt_nk]
                    break
        if not gs.get("edges"):
            for alt_ek in ("links", "connections", "flows"):
                if isinstance(gs.get(alt_ek), list) and gs[alt_ek]:
                    gs["edges"] = gs[alt_ek]
                    break
        if not gs.get("steps") and isinstance(gs.get("stages"), list):
            gs["steps"] = gs["stages"]
        # Chuẩn hóa biến thể Qwen: layers[].nodes lồng nhau và `name` thay vì `label`
        if isinstance(gs.get("layers"), list):
            flat_layers: list[dict[str, Any]] = []
            unpacked_nodes: list[dict[str, Any]] = []
            for li_g, l_obj in enumerate(gs["layers"][:5]):
                if not isinstance(l_obj, dict):
                    continue
                lid_g = str(l_obj.get("id") or f"L{li_g + 1}").strip()
                lbl_g = str(l_obj.get("label") or l_obj.get("name") or l_obj.get("title") or f"Tầng {li_g + 1}").strip()
                flat_layers.append({"id": lid_g, "label": lbl_g})
                if isinstance(l_obj.get("nodes"), list):
                    for nd_g in l_obj["nodes"]:
                        if isinstance(nd_g, dict):
                            nd_copy = dict(nd_g)
                            nd_copy.setdefault("layer", lid_g)
                            unpacked_nodes.append(nd_copy)
            if flat_layers:
                gs["layers"] = flat_layers
            if unpacked_nodes and not gs.get("nodes"):
                gs["nodes"] = unpacked_nodes[:12]
        result["graphic_spec"] = gs
    # Template-first: đóng băng freeform — primitive `graphics` từ model bị
    # loại; khối người dùng tự thêm (scene_added/overrides) giữ nguyên.
    for _k in ("icon_id", "asset_id", "role"):
        if slide.get(_k):
            result[_k] = str(slide[_k])
    if isinstance(slide.get("visual_intent"), dict):
        result["visual_intent"] = copy.deepcopy(slide["visual_intent"])
    if slide.get("section_number"):
        result["section_number"] = int(slide["section_number"])
    if isinstance(slide.get("scene_added"), list):
        result["scene_added"] = copy.deepcopy(slide["scene_added"])
    if isinstance(slide.get("scene_overrides"), dict):
        result["scene_overrides"] = copy.deepcopy(slide["scene_overrides"])
    if isinstance(slide.get("animation"), dict):
        result["animation"] = copy.deepcopy(slide["animation"])

    # Trường dữ liệu cho các archetype kỹ thuật mở rộng (giữ nguyên cấu trúc gọn sạch)
    if isinstance(slide.get("spec_meta"), dict):
        result["spec_meta"] = {str(k): str(v).strip() for k, v in slide["spec_meta"].items() if v is not None}
    if isinstance(slide.get("spec_groups"), list):
        sg_norm: list[dict[str, Any]] = []
        for sg in slide["spec_groups"][:3]:
            if not isinstance(sg, dict):
                continue
            items_norm = []
            for it in (sg.get("items") or [])[:8]:
                if not isinstance(it, dict):
                    continue
                items_norm.append(
                    {
                        "name": str(it.get("name") or "").strip(),
                        "value": str(it.get("value") if it.get("value") is not None else "—").strip(),
                        "unit": str(it.get("unit") or "").strip(),
                        "note": str(it.get("note") or it.get("limit") or "").strip(),
                    }
                )
            if items_norm:
                sg_norm.append({"group": str(sg.get("group") or "Thông số").strip(), "items": items_norm})
        if sg_norm:
            result["spec_groups"] = sg_norm
    if isinstance(slide.get("diagram"), dict):
        raw_d = slide["diagram"]
        nodes_norm = []
        for n_idx, nd in enumerate((raw_d.get("nodes") or [])[:8]):
            if not isinstance(nd, dict):
                continue
            nodes_norm.append(
                {
                    "id": str(nd.get("id") or f"N{n_idx + 1}").strip(),
                    "code": str(nd.get("code") or f"BLK-{n_idx + 1:02d}").strip(),
                    "label": str(nd.get("label") or f"Khối {n_idx + 1}").strip(),
                    "sub": str(nd.get("sub") or "").strip(),
                    "group": str(nd.get("group") or "process").strip().lower(),
                    "rag": _normalize_rag(nd.get("rag", "green")),
                    "row": int(nd.get("row", n_idx // 3)),
                    "col": int(nd.get("col", n_idx % 3)),
                }
            )
        edges_norm = []
        for ed in (raw_d.get("edges") or [])[:12]:
            if not isinstance(ed, dict):
                continue
            if ed.get("from") and ed.get("to"):
                edges_norm.append(
                    {
                        "from": str(ed["from"]).strip(),
                        "to": str(ed["to"]).strip(),
                        "label": str(ed.get("label") or "").strip(),
                        "signal": str(ed.get("signal") or "signal").strip().lower(),
                    }
                )
        if nodes_norm:
            result["diagram"] = {
                "title": str(raw_d.get("title") or "").strip(),
                "nodes": nodes_norm,
                "edges": edges_norm,
            }
    if isinstance(slide.get("measurements"), list):
        meas_norm = []
        for ms in slide["measurements"][:8]:
            if not isinstance(ms, dict):
                continue
            meas_norm.append(
                {
                    "name": str(ms.get("name") or "").strip(),
                    "value": _normalize_float(ms.get("value")),
                    "unit": str(ms.get("unit") or "").strip(),
                    "nominal": _normalize_float(ms.get("nominal")) if ms.get("nominal") is not None else None,
                    "lsl": _normalize_float(ms.get("lsl")) if ms.get("lsl") is not None else 0.0,
                    "usl": _normalize_float(ms.get("usl")) if ms.get("usl") is not None else 100.0,
                    "status": str(ms.get("status") or "ĐẠT").strip().upper(),
                    "rag": _normalize_rag(ms.get("rag", "green")),
                    "note": str(ms.get("note") or "").strip(),
                }
            )
        if meas_norm:
            result["measurements"] = meas_norm
    if isinstance(slide.get("tolerances"), list):
        tol_norm = []
        for tl in slide["tolerances"][:10]:
            if not isinstance(tl, dict):
                continue
            tol_norm.append(
                {
                    "code": str(tl.get("code") or "").strip(),
                    "feature": str(tl.get("feature") or "").strip(),
                    "nominal": str(tl.get("nominal") if tl.get("nominal") is not None else "").strip(),
                    "lsl": str(tl.get("lsl") if tl.get("lsl") is not None else "").strip(),
                    "usl": str(tl.get("usl") if tl.get("usl") is not None else "").strip(),
                    "actual": str(tl.get("actual") if tl.get("actual") is not None else "").strip(),
                    "deviation": str(tl.get("deviation") if tl.get("deviation") is not None else "").strip(),
                    "unit": str(tl.get("unit") or "").strip(),
                    "status": str(tl.get("status") or "ĐẠT").strip().upper(),
                    "rag": _normalize_rag(tl.get("rag", "green")),
                }
            )
        if tol_norm:
            result["tolerances"] = tol_norm
    if isinstance(slide.get("callouts"), list):
        co_norm = []
        for idx_c, co in enumerate(slide["callouts"][:8], start=1):
            if not isinstance(co, dict):
                continue
            co_norm.append(
                {
                    "num": int(co.get("num", idx_c)),
                    "x": max(8.0, min(92.0, _normalize_float(co.get("x", 20 + idx_c * 15)))),
                    "y": max(12.0, min(88.0, _normalize_float(co.get("y", 30 + (idx_c % 2) * 30)))),
                    "part": str(co.get("part") or f"Cụm {idx_c}").strip(),
                    "spec": str(co.get("spec") or "").strip(),
                    "status": str(co.get("status") or "ĐẠT").strip().upper(),
                    "rag": _normalize_rag(co.get("rag", "green")),
                }
            )
        if co_norm:
            result["callouts"] = co_norm
    if isinstance(slide.get("vision_boxes"), list):
        vb_norm: list[dict[str, Any]] = []
        for vb in slide["vision_boxes"][:10]:
            if not isinstance(vb, dict):
                continue
            raw_kind = str(vb.get("kind") or "TP").strip().upper()
            if vb.get("space") == "image":  # box thật từ tệp detection: không kẹp/dịch vị trí
                vb_norm.append({
                    **{k: max(0.0, min(100.0, _normalize_float(vb.get(k, 0)))) for k in ("x", "y", "w", "h")},
                    "label": str(vb.get("label") or "").strip()[:32],
                    "kind": raw_kind if raw_kind in ("TP", "FP", "FN", "GT", "BOX") else "BOX",
                    "space": "image",
                })
                continue
            vb_norm.append({
                "x": max(4.0, min(85.0, _normalize_float(vb.get("x", 20)))),
                "y": max(8.0, min(82.0, _normalize_float(vb.get("y", 22)))),
                "w": max(8.0, min(60.0, _normalize_float(vb.get("w", 22)))),
                "h": max(8.0, min(60.0, _normalize_float(vb.get("h", 18)))),
                "label": str(vb.get("label") or "").strip()[:32],
                "kind": raw_kind if raw_kind in ("TP", "FP", "FN", "GT", "BOX") else "TP",
            })
        if vb_norm:
            result["vision_boxes"] = vb_norm
    if isinstance(slide.get("fmea_items"), list):
        fmea_norm = []
        for idx_f, fm in enumerate(slide["fmea_items"][:8], start=1):
            if not isinstance(fm, dict):
                continue
            fmea_norm.append(
                {
                    "id": str(fm.get("id") or f"FM-{idx_f:02d}").strip(),
                    "failure": str(fm.get("failure") or "").strip(),
                    "cause": str(fm.get("cause") or "").strip(),
                    "severity": str(fm.get("severity") or "").strip(),
                    "rag": _normalize_rag(fm.get("rag", "amber")),
                    "mitigation": str(fm.get("mitigation") or "").strip(),
                    "owner": str(fm.get("owner") or "").strip(),
                }
            )
        if fmea_norm:
            result["fmea_items"] = fmea_norm
    if isinstance(slide.get("tech_verdict"), dict):
        tv = slide["tech_verdict"]
        result["tech_verdict"] = {
            "status": str(tv.get("status") or "ĐẠT CHUẨN").strip().upper(),
            "rag": _normalize_rag(tv.get("rag", "green")),
            "score_label": str(tv.get("score_label") or "").strip(),
            "summary": str(tv.get("summary") or "").strip(),
            "signoff": str(tv.get("signoff") or "").strip(),
        }
    if isinstance(slide.get("recommendations"), list):
        result["recommendations"] = [str(x).strip() for x in slide["recommendations"] if str(x).strip()][:5]
    if isinstance(slide.get("limitations"), list):
        result["limitations"] = [str(x).strip() for x in slide["limitations"] if str(x).strip()][:5]
    return result


def normalize_slide_plan(
    plan: dict[str, Any],
    *,
    default_title: str = "Báo cáo Công nghiệp",
    default_theme: Any = DEFAULT_THEME_ID,
    creativity: str = "balanced",
) -> dict[str, Any]:
    if not isinstance(plan, dict):
        plan = {}
    raw_slides = plan.get("slides")
    if not isinstance(raw_slides, list):
        raw_slides = []

    slides = [normalize_slide(s, idx) for idx, s in enumerate(raw_slides)]
    slides, _tf_report = apply_template_first(slides)
    out: dict[str, Any] = {
        "title": str(plan.get("title") or default_title).strip(),
        "subtitle": str(plan.get("subtitle") or "").strip(),
        "theme": resolve_theme(plan.get("theme") or default_theme),
        "slides": slides,
    }
    for extra_key in ("source_pptx_id", "source_pptx_name", "template_id", "is_demo", "deck_id", "locks"):
        if extra_key in plan and plan[extra_key] is not None:
            out[extra_key] = plan[extra_key]
    return upgrade_plan_to_ir(out, creativity=creativity)


def merge_selected_slides_only(
    original_plan: dict[str, Any],
    edited_plan: dict[str, Any],
    selected_indices: list[int],
    *,
    ai_permission: str = "layout",
    edit_regions: Optional[list[str]] = None,
    deck_locks: Optional[dict[str, Any]] = None,
    target_total: Optional[int] = None,
) -> dict[str, Any]:
    """
    BẢO TOÀN TUYỆT ĐỐI cho Chế độ Patch PPTX (SPEC 14 & 17):
    - Slide KHÔNG được chọn hoặc nằm trong `locked_slide_indices` giữ nguyên 100% (`edited=False`).
    - Hỗ trợ đầy đủ 4 mức quyền: `text_only`, `content`, `layout` (`text_and_layout`), `redesign` (`full`).
    - Tôn trọng khóa đối tượng (`lock_colors`, `lock_footer`, `lock_header`, `lock_logo`, `lock_master`).
    """
    orig_slides = copy.deepcopy(original_plan.get("slides") or [])
    new_slides = edited_plan.get("slides") or []
    locks = normalize_locks(deck_locks if deck_locks is not None else original_plan.get("locks"))
    locked_set = set(locks.get("locked_slide_indices") or [])

    valid_selected = sorted({i for i in selected_indices if 0 <= i < len(orig_slides) and i not in locked_set})
    if not valid_selected and not locked_set:
        valid_selected = list(range(len(orig_slides)))

    by_orig_idx: dict[int, dict[str, Any]] = {}
    extra_inserted_slides: list[dict[str, Any]] = []
    for s in new_slides:
        if isinstance(s, dict) and s.get("original_slide_index") is not None:
            try:
                oidx = int(s["original_slide_index"])
                if oidx not in by_orig_idx:
                    by_orig_idx[oidx] = s
                else:
                    extra_inserted_slides.append(s)
            except (TypeError, ValueError):
                extra_inserted_slides.append(s)
        elif isinstance(s, dict) and s.get("insert_after") is not None:
            extra_inserted_slides.append(s)

    allowed_regions = set(edit_regions) if edit_regions else None
    perm = normalize_permission(ai_permission)
    perm_spec = PERMISSION_LEVELS[perm]

    merged_slides: list[dict[str, Any]] = []
    for idx, orig in enumerate(orig_slides):
        slide_locked = bool((orig.get("locks") or {}).get("locked")) if isinstance(orig.get("locks"), dict) else False
        if idx not in valid_selected or idx in locked_set or slide_locked:
            preserved = copy.deepcopy(orig)
            preserved["edited"] = False
            if "original_slide_index" not in preserved:
                preserved["original_slide_index"] = idx
            merged_slides.append(preserved)
            continue

        candidate: Optional[dict[str, Any]] = None
        if idx in by_orig_idx:
            candidate = by_orig_idx[idx]
        elif len(new_slides) == len(valid_selected):
            pos = valid_selected.index(idx)
            candidate = new_slides[pos]
        elif len(new_slides) == len(orig_slides):
            candidate = new_slides[idx]

        if candidate is not None:
            norm = normalize_slide(candidate, idx)
            final_slide = copy.deepcopy(orig)

            if perm == "text_only":
                text_keys = ("title", "conclusion", "bullets", "left_title", "left_bullets", "right_title", "right_bullets", "notes", "source")
                for k in text_keys:
                    if allowed_regions is None or k in allowed_regions or (k.endswith("_bullets") and "bullets" in allowed_regions):
                        if norm.get(k) not in (None, "", []):
                            final_slide[k] = norm[k]
            elif perm == "content":
                data_keys = (
                    "title", "conclusion", "bullets", "left_title", "left_bullets", "right_title", "right_bullets",
                    "kpis", "table", "chart", "risks", "steps", "milestones", "code_block", "citations", "notes", "source",
                )
                for k in data_keys:
                    if allowed_regions is None or k in allowed_regions or (k.endswith("_bullets") and "bullets" in allowed_regions):
                        if norm.get(k) not in (None, "", []):
                            final_slide[k] = norm[k]
                final_slide["layout"] = orig.get("layout", norm["layout"])
            else:
                if allowed_regions is not None:
                    final_slide["layout"] = norm["layout"]
                    if norm.get("variant"):
                        final_slide["variant"] = norm["variant"]
                    for k in ("title", "conclusion", "bullets", "kpis", "table", "chart", "risks", "steps", "milestones", "code_block", "citations", "notes", "source"):
                        if k in allowed_regions:
                            final_slide[k] = norm[k]
                    if "bullets" in allowed_regions:
                        final_slide["left_title"] = norm["left_title"]
                        final_slide["left_bullets"] = norm["left_bullets"]
                        final_slide["right_title"] = norm["right_title"]
                        final_slide["right_bullets"] = norm["right_bullets"]
                else:
                    final_slide = norm

            if locks.get("lock_footer") and orig.get("source"):
                final_slide["source"] = orig["source"]

            final_slide["original_slide_index"] = orig.get("original_slide_index", idx)
            final_slide["edited"] = True
            if orig.get("slide_id"):
                final_slide["slide_id"] = orig["slide_id"]
            if "images_count" in orig and "images_count" not in final_slide:
                final_slide["images_count"] = orig["images_count"]
            merged_slides.append(final_slide)
        else:
            preserved = copy.deepcopy(orig)
            preserved["edited"] = False
            merged_slides.append(preserved)

    if (perm_spec["can_edit_layout"] or (target_total and target_total > len(orig_slides))) and extra_inserted_slides:
        for ins in extra_inserted_slides:
            norm_ins = normalize_slide(ins, len(merged_slides))
            norm_ins["edited"] = True
            norm_ins.pop("original_slide_index", None)
            pos = ins.get("insert_after")
            if isinstance(pos, int) and 0 <= pos < len(merged_slides):
                merged_slides.insert(pos + 1, norm_ins)
            else:
                merged_slides.append(norm_ins)

    # Prompt yêu cầu tổng số slide khác mặc định: prompt thắng.
    if target_total and target_total > 0:
        if len(merged_slides) > target_total and len(valid_selected) == len(orig_slides):
            merged_slides = merged_slides[:target_total]
    merged = copy.deepcopy(original_plan)
    merged["slides"] = merged_slides
    merged["locks"] = locks
    if edited_plan.get("title") and len(valid_selected) == len(orig_slides):
        merged["title"] = edited_plan["title"]
    if edited_plan.get("subtitle") and len(valid_selected) == len(orig_slides):
        merged["subtitle"] = edited_plan["subtitle"]
    if locks.get("lock_colors") and original_plan.get("theme"):
        merged["theme"] = copy.deepcopy(original_plan["theme"])
    return merged


def insert_slide_at(plan: dict[str, Any], slide_data: dict[str, Any], index: Optional[int] = None) -> dict[str, Any]:
    """Chèn slide mới vào vị trí chọn (SPEC 17)."""
    out = copy.deepcopy(plan)
    slides = list(out.get("slides") or [])
    pos = len(slides) if index is None else max(0, min(len(slides), int(index)))
    norm = normalize_slide(slide_data, pos)
    norm["edited"] = True
    slides.insert(pos, norm)
    out["slides"] = slides
    return upgrade_plan_to_ir(out)


def delete_slide_at(plan: dict[str, Any], index: int) -> dict[str, Any]:
    """Xóa slide tại vị trí chọn, tôn trọng khóa slide (SPEC 17)."""
    out = copy.deepcopy(plan)
    slides = list(out.get("slides") or [])
    locks = normalize_locks(out.get("locks"))
    if len(slides) <= 1 or not (0 <= index < len(slides)):
        return out
    if index in set(locks.get("locked_slide_indices") or []):
        raise ValueError(f"Slide {index + 1} đang bị khóa, không thể xóa.")
    slides.pop(index)
    out["slides"] = slides
    return upgrade_plan_to_ir(out)


def merge_slides(plan: dict[str, Any], index_a: int, index_b: int) -> dict[str, Any]:
    """Gộp 2 slide thành 1 slide hai cột cân đối (SPEC 17)."""
    out = copy.deepcopy(plan)
    slides = list(out.get("slides") or [])
    if not (0 <= index_a < len(slides) and 0 <= index_b < len(slides)) or index_a == index_b:
        return out
    first_i, second_i = sorted((index_a, index_b))
    sa, sb = slides[first_i], slides[second_i]

    merged_slide = copy.deepcopy(sa)
    merged_slide["layout"] = "two-col"
    merged_slide["archetype"] = "split_diag"
    merged_slide["variant"] = "balanced_50_50"
    merged_slide.pop("code_block", None)
    merged_slide["title"] = f"{sa.get('title', 'Phần 1')} & {sb.get('title', 'Phần 2')}"[:75]
    merged_slide["conclusion"] = (
        f"{sa.get('conclusion', '')} {sb.get('conclusion', '')}".strip()[:145]
        or "Tổng hợp hai nội dung liên quan trong cùng một trang trình chiếu."
    )
    merged_slide["left_title"] = str(sa.get("title") or "Phần 1")[:45]
    merged_slide["left_bullets"] = list(sa.get("bullets") or sa.get("left_bullets") or [sa.get("conclusion", "")])[:5]
    merged_slide["right_title"] = str(sb.get("title") or "Phần 2")[:45]
    merged_slide["right_bullets"] = list(sb.get("bullets") or sb.get("right_bullets") or [sb.get("conclusion", "")])[:5]
    merged_slide["notes"] = " | ".join(x for x in (sa.get("notes", ""), sb.get("notes", "")) if x)
    merged_slide["source"] = " · ".join(dict.fromkeys(x for x in (sa.get("source", ""), sb.get("source", "")) if x))
    merged_slide["edited"] = True

    slides[first_i] = merged_slide
    slides.pop(second_i)
    out["slides"] = slides
    return upgrade_plan_to_ir(out)


def split_slide(plan: dict[str, Any], index: int) -> dict[str, Any]:
    """Tách 1 slide dài (bullet, bảng hoặc khối code dài) thành 2 slide cân đối (SPEC 17)."""
    out = copy.deepcopy(plan)
    slides = list(out.get("slides") or [])
    if not (0 <= index < len(slides)):
        return out
    orig = copy.deepcopy(slides[index])
    part1 = copy.deepcopy(orig)
    part2 = copy.deepcopy(orig)
    part2.pop("original_slide_index", None)
    part2.pop("slide_id", None)

    base_title = str(orig.get("title") or f"Slide {index + 1}")
    part1["title"] = f"{base_title} (1/2)"[:75]
    part2["title"] = f"{base_title} (2/2)"[:75]
    part1["edited"] = True
    part2["edited"] = True

    if orig.get("layout") == "code" and isinstance(orig.get("code_block"), dict):
        lines = str(orig["code_block"].get("code") or "").splitlines()
        mid = max(1, len(lines) // 2)
        part1["code_block"]["code"] = "\n".join(lines[:mid])
        part2["code_block"]["code"] = "\n".join(lines[mid:])
    elif isinstance(orig.get("table"), dict) and len(orig["table"].get("rows") or []) >= 2:
        rows = list(orig["table"]["rows"])
        mid = max(1, len(rows) // 2)
        part1["table"]["rows"] = rows[:mid]
        part2["table"]["rows"] = rows[mid:]
    else:
        bullets = list(orig.get("bullets") or [])
        if len(bullets) >= 2:
            mid = max(1, (len(bullets) + 1) // 2)
            part1["bullets"] = bullets[:mid]
            part2["bullets"] = bullets[mid:]

    slides[index] = part1
    slides.insert(index + 1, part2)
    out["slides"] = slides
    return upgrade_plan_to_ir(out)


def compute_plan_diff(
    before_plan: Optional[dict[str, Any]],
    after_plan: Optional[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Tạo tóm tắt diff trước/sau từng slide cho Live View."""
    if not after_plan:
        return []
    after_slides = after_plan.get("slides") or []
    before_slides = (before_plan.get("slides") or []) if isinstance(before_plan, dict) else []

    diffs: list[dict[str, Any]] = []
    for idx, new_s in enumerate(after_slides):
        if idx >= len(before_slides):
            diffs.append(
                {
                    "slide_index": idx,
                    "status": "added",
                    "title": new_s.get("title", f"Slide {idx + 1}"),
                    "before_title": "",
                    "after_title": new_s.get("title", ""),
                    "summary": f"Tạo mới slide {idx + 1} (layout: {new_s.get('layout')})",
                }
            )
            continue

        old_s = before_slides[idx]
        changes: list[str] = []
        if old_s.get("title") != new_s.get("title"):
            changes.append("tiêu đề")
        if old_s.get("layout") != new_s.get("layout"):
            changes.append(f"layout ({old_s.get('layout')}→{new_s.get('layout')})")
        if old_s.get("conclusion") != new_s.get("conclusion"):
            changes.append("kết luận")
        if old_s.get("bullets") != new_s.get("bullets"):
            changes.append("bullet")
        if old_s.get("kpis") != new_s.get("kpis"):
            changes.append("KPI")
        if old_s.get("table") != new_s.get("table"):
            changes.append("bảng")
        if old_s.get("chart") != new_s.get("chart"):
            changes.append("biểu đồ")
        if old_s.get("steps") != new_s.get("steps") or old_s.get("milestones") != new_s.get("milestones"):
            changes.append("quy trình/lộ trình")
        if old_s.get("risks") != new_s.get("risks"):
            changes.append("rủi ro/hành động")
        if old_s.get("notes") != new_s.get("notes"):
            changes.append("speaker notes")

        if changes:
            diffs.append(
                {
                    "slide_index": idx,
                    "status": "modified",
                    "title": new_s.get("title", f"Slide {idx + 1}"),
                    "before_title": old_s.get("title", ""),
                    "after_title": new_s.get("title", ""),
                    "before_conclusion": old_s.get("conclusion", ""),
                    "after_conclusion": new_s.get("conclusion", ""),
                    "summary": f"Slide {idx + 1}: cập nhật {', '.join(changes)}",
                }
            )
        else:
            diffs.append(
                {
                    "slide_index": idx,
                    "status": "unchanged",
                    "title": new_s.get("title", f"Slide {idx + 1}"),
                    "before_title": old_s.get("title", ""),
                    "after_title": new_s.get("title", ""),
                    "summary": f"Slide {idx + 1}: giữ nguyên",
                }
            )
    return diffs


def _check_cancel(cancel_event: Optional[Any]) -> None:
    """Hỗ trợ cả asyncio.Event và threading.Event (cho QThread worker)."""
    if cancel_event is not None and cancel_event.is_set():
        raise PipelineCancelledError("Người dùng đã dừng tác vụ pipeline.")


async def _emit(
    callback: Optional[EventCallback],
    event_type: str,
    payload: dict[str, Any],
) -> None:
    if callback is not None:
        await callback(event_type, payload)


def _build_minimal_edit_context(
    existing_slide_plan: dict[str, Any],
    selected_indices: list[int],
    edit_instructions: str,
    ai_permission: str,
    edit_regions: Optional[list[str]],
    target_total: Optional[int] = None,
) -> str:
    """
    SPEC 12.4: Sửa slide CHỈ gửi các slide được chọn + ngữ cảnh tối thiểu
    (tiêu đề bộ slide + tóm tắt 1 dòng của slide kề trước/sau), TUYỆT ĐỐI không gửi cả deck!
    """
    orig_slides = existing_slide_plan.get("slides") or []
    total = len(orig_slides)
    selected_set = set(selected_indices)

    selected_payload = [
        {
            "original_slide_index": idx,
            "slide_number": idx + 1,
            "slide": orig_slides[idx],
        }
        for idx in selected_indices
    ]

    # Chỉ lấy tóm tắt 1 dòng (tiêu đề + layout) của slide kề liền trước/sau mỗi slide được chọn
    neighbor_indices: set[int] = set()
    for idx in selected_indices:
        if idx - 1 >= 0 and (idx - 1) not in selected_set:
            neighbor_indices.add(idx - 1)
        if idx + 1 < total and (idx + 1) not in selected_set:
            neighbor_indices.add(idx + 1)

    neighbor_lines = [
        f"- Slide kề {n_idx + 1} (chỉ tham khảo ngữ cảnh, KHÔNG sửa): "
        f"[{orig_slides[n_idx].get('layout')}] {str(orig_slides[n_idx].get('title') or '')[:80]}"
        for n_idx in sorted(neighbor_indices)
    ]

    perm = normalize_permission(ai_permission)
    perm_desc = {
        "text_only": "MỨC 1 — CHỈ SỬA CHỮ (khóa layout, KPI, bảng & biểu đồ gốc)",
        "content": "MỨC 2 — NỘI DUNG & SỐ LIỆU (cập nhật chữ/bảng/KPI/code, GIỮ NGUYÊN layout gốc)",
        "layout": "MỨC 3 — NỘI DUNG + BỐ CỤC trong các slide được chọn",
        "redesign": "MỨC 4 — THIẾT KẾ LẠI TOÀN DIỆN trong các slide được chọn",
    }.get(perm, "MỨC 3 — NỘI DUNG + BỐ CỤC")

    region_note = (
        f"Vùng được phép sửa: {', '.join(edit_regions)}"
        if edit_regions
        else "Vùng được phép sửa: toàn bộ trường của slide chọn"
    )

    lines = [
        "=== CHẾ ĐỘ SỬA SLIDE PPTX (NGỮ CẢNH TỐI THIỂU — TỐI ƯU TOKEN) ===",
        f"Bộ slide: {existing_slide_plan.get('title') or existing_slide_plan.get('source_pptx_name', 'deck.pptx')} (Tổng {total} slide)",
        f"Chỉ số slide ĐƯỢC CHỌN SỬA (0-based): {selected_indices}",
        f"Mức quyền AI: {perm_desc} | {region_note}",
        f"Yêu cầu sửa của người dùng:\n{edit_instructions or 'Cải thiện cấu trúc, rõ số liệu và kết luận cho các slide được chọn.'}",
    ]
    if neighbor_lines:
        lines.append("Slide kề (1 dòng ngữ cảnh):\n" + "\n".join(neighbor_lines))
    lines.append(
        "Chi tiết JSON CHỈ các slide cần sửa:\n"
        + json.dumps(selected_payload, ensure_ascii=False, indent=2)
    )
    if target_total and target_total != total:
        lines.append(
            f"CHỈ ĐẠO ƯU TIÊN TUYỆT ĐỐI TỪ PROMPT: tổng số slide sau sửa phải là {target_total} "
            f"(hiện {total}). Slide mới dùng `insert_after` (chỉ số slide đứng trước); "
            "gộp/bỏ slide thừa khi rút gọn. Không dùng số slide mặc định."
        )
    lines.append(
        "LUẬT CỨNG: Prompt người dùng thắng mọi mặc định (số slide, phạm vi, sáng tạo/giữ nguyên). "
        "Trả về mảng `slides` gồm các slide được chọn sửa kèm đúng `original_slide_index`"
        + (" và slide chèn mới nếu prompt yêu cầu thêm slide." if target_total and target_total > total else ".")
    )
    return "\n\n".join(lines)


async def summarize_chunks_if_needed(
    *,
    client: OpenAICompatibleClient,
    model: str,
    temperature: float,
    max_tokens: int,
    chunk_report: ChunkingReport,
    optimization_mode: str = "balanced",
    retrieval_query: str = "",
    cancel_event: Optional[Any] = None,
    emit_cb: Optional[EventCallback] = None,
    budget_tracker: Optional[BudgetTracker] = None,
    cache_dir: Optional[Path] = None,
    use_cache: bool = True,
    log_feature: str = "create_from_files",
) -> tuple[str, int]:
    """
    Tóm tắt phân cấp & truy hồi đoạn liên quan cho tài liệu dài; dùng cache SHA-256 trên đĩa local
    để chạy lại cùng nguồn đạt CACHE HIT (0 token AI). Trả về (text_prepared, cache_hits_count).
    """
    if chunk_report.chunk_count == 0:
        return "", 0

    chunks = list(chunk_report.chunks)
    if retrieval_query and len(chunks) > 4:
        top_k = 3 if optimization_mode == "economy" else (5 if optimization_mode == "balanced" else 8)
        chunks = retrieve_relevant_chunks(chunks, retrieval_query, top_k=top_k)
        await _emit(
            emit_cb,
            "log",
            {
                "step": "chunking",
                "message": f"Truy hồi {len(chunks)}/{chunk_report.chunk_count} chunk liên quan nhất để tiết kiệm token.",
            },
        )

    if not chunk_report.needs_chunk_summary and len(chunks) <= 1:
        return "\n\n".join(c["text"] for c in chunks), 0

    await _emit(
        emit_cb,
        "chunking",
        {
            "message": (
                f"Xử lý {len(chunks)}/{chunk_report.chunk_count} chunk ({chunk_report.total_chars:,} ký tự, "
                f"~{chunk_report.estimated_tokens:,} token ước tính)."
            ),
            "chunk_count": chunk_report.chunk_count,
            "active_chunks": len(chunks),
            "total_chars": chunk_report.total_chars,
            "estimated_tokens": chunk_report.estimated_tokens,
            "context_warning": chunk_report.context_warning,
        },
    )

    digests: list[str] = []
    cache_hits = 0
    ai_summarize_limit = 0 if optimization_mode == "economy" else (3 if optimization_mode == "balanced" else 6)

    for idx, chunk in enumerate(chunks, start=1):
        _check_cancel(cancel_event)
        chunk_text = str(chunk["text"])
        chunk_hash = compute_sha256_text(f"{optimization_mode}::{chunk_text}")

        if use_cache:
            cached = get_cached_analysis(chunk_hash, namespace="chunk_summary", cache_dir=cache_dir)
            if isinstance(cached, dict) and cached.get("digest"):
                cache_hits += 1
                await _emit(
                    emit_cb,
                    "log",
                    {
                        "step": "chunking",
                        "message": f"[CACHE HIT] Chunk {idx}/{len(chunks)} ([Nguồn: {chunk['source_name']}]) — 0 token AI",
                    },
                )
                digests.append(str(cached["digest"]))
                continue

        if idx <= ai_summarize_limit:
            sys_prompt = (
                "Bạn là bộ trích xuất dữ liệu công nghiệp. Tóm tắt ngắn gọn đoạn tài liệu sau "
                "bằng tiếng Việt, GIỮ NGUYÊN MỌI CON SỐ, ĐƠN VỊ, KPI, BẢNG, SỰ CỐ, NGUYÊN NHÂN, "
                "HÀNH ĐỘNG và nhãn `[Nguồn: ...]` ở đầu đoạn. KHÔNG bịa thêm số liệu."
            )
            try:
                est_in = 0
                if budget_tracker is not None:
                    est_in = budget_tracker.check_before_call("chunking", sys_prompt + "\n" + chunk_text, max_output_tokens=max_tokens)
                res = await client.chat_completion(
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": chunk_text},
                    ],
                    model=model,
                    temperature=min(0.2, temperature),
                    max_tokens=max_tokens,
                    cancel_event=cancel_event,
                    budget_guard=budget_tracker.make_guard("chunking") if budget_tracker is not None else None,
                    log_feature=log_feature,
                    log_step=f"chunk_{idx}",
                )
                log_ai_event(
                    feature=log_feature,
                    step=f"chunk_{idx}",
                    model=res.model,
                    status="ok",
                    prompt_tokens=int(res.usage.get("prompt_tokens") or 0),
                    completion_tokens=int(res.usage.get("completion_tokens") or 0),
                    reasoning_tokens=int(res.usage.get("reasoning_tokens") or 0),
                    total_tokens=int(res.usage.get("total_tokens") or 0),
                    duration_ms=res.latency_ms,
                    finish_reason=res.finish_reason,
                    attempt=res.retry_count + 1,
                    summary=f"Tóm tắt chunk {idx}/{len(chunks)} thành công ({len(res.content):,} ký tự).",
                    api_key=client.api_key,
                    proxy_url=client.proxy_url,
                    extra_headers=client.extra_headers,
                )
                if budget_tracker is not None:
                    budget_tracker.record_call(
                        step=f"chunk_{idx}",
                        model=res.model,
                        usage=res.usage,
                        latency_ms=res.latency_ms,
                        estimated_prompt_tokens=est_in,
                    )
                    await _emit(
                        emit_cb,
                        "usage",
                        {"step": f"chunk_{idx}", "step_usage": res.usage, "total_usage": budget_tracker.to_summary()},
                    )
                digest_text = (
                    f"[Nguồn: {chunk['source_name']} | Tóm tắt phần {chunk['part']}/{chunk['parts_total']}]\n"
                    f"{res.content.strip()}"
                )
                if use_cache:
                    set_cached_analysis(chunk_hash, {"digest": digest_text}, namespace="chunk_summary", cache_dir=cache_dir)
                digests.append(digest_text)
                continue
            except AIClientError:
                pass

        # Trích xuất bằng code (0 token AI) và cache lại
        digest_text = build_extractive_chunk_digest(chunk, max_chars=1200)
        if use_cache:
            set_cached_analysis(chunk_hash, {"digest": digest_text}, namespace="chunk_summary", cache_dir=cache_dir)
        digests.append(digest_text)

    return "\n\n".join(digests), cache_hits


async def run_pipeline(
    *,
    client: OpenAICompatibleClient,
    model: str,
    cheap_model: str = "",
    temperature: float = 0.25,
    max_tokens: int = 16384,
    mode: str = "create_from_text",
    optimization_mode: str = "balanced",
    creativity_level: str = "balanced",
    template_id: str = "production",
    title: str = "",
    objective: str = "",
    audience: str = "Ban Giám đốc & Quản lý vận hành",
    tone: str = "",
    slide_count: int = 8,
    theme: Any = DEFAULT_THEME_ID,
    references: Optional[list[dict[str, Any]]] = None,
    free_text: str = "",
    user_prompt: str = "",
    existing_slide_plan: Optional[dict[str, Any]] = None,
    selected_slide_indices: Optional[list[int]] = None,
    scope_expr: str = "",
    edit_instructions: str = "",
    ai_permission: str = "layout",
    edit_regions: Optional[list[str]] = None,
    deck_locks: Optional[dict[str, Any]] = None,
    steps: Optional[list[str]] = None,
    prior_outputs: Optional[dict[str, Any]] = None,
    stop_after_outline: bool = False,
    approved_outline: Optional[str] = None,
    max_repair_rounds: int = 1,
    model_tier: str = "auto",
    budget_config: Optional[BudgetConfig | dict[str, Any]] = None,
    use_streaming: bool = False,
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
    skill_assignments: Optional[dict[str, str]] = None,
    slide_progress_delay: float = 0.0,
    cancel_event: Optional[Any] = None,
    emit_cb: Optional[EventCallback] = None,
) -> dict[str, Any]:
    """
    Chạy pipeline tối ưu token (SPEC 14, 17, 19, 21, 22):
    - Ba luồng: Patch (`edit_pptx`), Grounded (`create_from_files`), Concept (`create_from_text`).
    - 4 mức quyền sửa + khóa đối tượng + trích đoạn code bằng Python trước AI.
    - Prompt tự do người dùng thắng mặc định + mức sáng tạo Chặt chẽ/Cân bằng/Sáng tạo.
    - Model routing (model rẻ cho chunk/format, model chính cho strategy/writing/repair), max_tokens theo artifact.
    - QC bằng code 0 token trước -> chỉ gọi AI sửa các slide fail tối đa 1–2 vòng.
    """
    opt_mode = optimization_mode if optimization_mode in VALID_OPTIMIZATION_MODES else "balanced"
    model_profile = resolve_model_profile(model, model_tier)
    crea = resolve_creativity_level(creativity_level)
    norm_locks = normalize_locks(deck_locks if deck_locks is not None else (existing_slide_plan or {}).get("locks"))
    combined_user_prompt = (user_prompt or "").strip()
    effective_edit_instr = (
        f"{combined_user_prompt}\n{edit_instructions}".strip()
        if combined_user_prompt and edit_instructions and combined_user_prompt != edit_instructions.strip()
        else (combined_user_prompt or edit_instructions or "").strip()
    )

    bcfg = (
        budget_config
        if isinstance(budget_config, BudgetConfig)
        else BudgetConfig.from_dict(budget_config if isinstance(budget_config, dict) else {"max_output_tokens": max_tokens})
    )
    effective_max_tokens = min(int(max_tokens), int(bcfg.max_output_tokens))

    run_id = f"run_{uuid.uuid4().hex[:10]}"
    tracker = BudgetTracker(config=bcfg, run_id=run_id, model=model)

    if steps:
        requested_steps = [s.lower() for s in steps if s.lower() in PIPELINE_STEPS]
    elif stop_after_outline:
        requested_steps = ["planner"]
    elif opt_mode == "economy":
        requested_steps = ["planner", "designer"]
    elif opt_mode == "balanced":
        requested_steps = ["planner", "writer", "designer"]  # cân bằng: 3 lượt gọi, analyst gộp planner, QA tất định
    else:
        requested_steps = list(PIPELINE_STEPS)

    if approved_outline and "planner" in requested_steps and not stop_after_outline:
        requested_steps = [s for s in requested_steps if s != "planner"]

    tpl = get_template(template_id)
    resolved_theme = resolve_theme(theme)

    is_edit_mode = mode == "edit_pptx" and isinstance(existing_slide_plan, dict) and bool(
        existing_slide_plan.get("slides")
    )
    selected_indices: list[int] = []
    if is_edit_mode and existing_slide_plan is not None:
        total_orig = len(existing_slide_plan.get("slides") or [])
        locked_slides = norm_locks.get("locked_slide_indices") or []
        if selected_slide_indices is not None:
            selected_indices = sorted({int(i) for i in selected_slide_indices if 0 <= int(i) < total_orig and int(i) not in set(locked_slides)})
        elif scope_expr:
            selected_indices = parse_slide_scope(scope_expr, total_orig, locked_indices=locked_slides)
        else:
            selected_indices = [i for i in range(total_orig) if i not in set(locked_slides)]
        if not selected_indices and not locked_slides:
            selected_indices = list(range(total_orig))

    # Prompt người dùng thắng mặc định: số slide / mức sáng tạo trong prompt là lệnh cứng.
    _orig_total = len(existing_slide_plan.get("slides") or []) if is_edit_mode and existing_slide_plan else 0
    directives = parse_prompt_directives(effective_edit_instr or combined_user_prompt, current_total=_orig_total)
    prompt_target_total: Optional[int] = directives.get("target_total")
    if directives.get("creativity"):
        crea = resolve_creativity_level(directives["creativity"])
    if prompt_target_total and not is_edit_mode:
        slide_count = int(prompt_target_total)
    brief = extract_brief(
        effective_edit_instr or combined_user_prompt, title=title,
        objective=objective, audience=audience, tone=tone,
        slide_count=(prompt_target_total or (None if is_edit_mode else slide_count)))
    brief_text = brief_block(brief)
    # Prompt có yêu cầu phong cách/theme tường minh (vd "blueprint", "nền tối", "swiss") thắng mặc định khi theme chưa khóa!
    if (
        brief.get("theme_hint")
        and not norm_locks.get("lock_colors")
        and (theme == DEFAULT_THEME_ID or (isinstance(theme, dict) and theme.get("id") == DEFAULT_THEME_ID))
    ):
        resolved_theme = resolve_theme(brief["theme_hint"])

    raw_refs = list(references or [])
    if is_edit_mode and len(selected_indices) == 1:
        active_refs = filter_sources_for_slide(raw_refs, slide_index=selected_indices[0])
    else:
        active_refs = filter_sources_for_slide(raw_refs, slide_index=None)

    code_query = " ".join(x for x in (title, objective, effective_edit_instr, combined_user_prompt) if x)
    processed_refs: list[dict[str, Any]] = []
    for ref in active_refs:
        item = copy.deepcopy(ref)
        if item.get("role") == "code" and str(item.get("content") or item.get("text") or "").strip():
            raw_code = str(item.get("content") or item.get("text") or "")
            sliced = extract_relevant_code_segments(raw_code, code_query, filename=str(item.get("name") or "code.py"))
            item["content"] = (
                f"[MÃ NGUỒN {sliced['filename']} | Ngôn ngữ: {sliced['language']} | Vị trí: {sliced['locator']}]\n"
                f"```{sliced['language']}\n{sliced['excerpt']}\n```"
            )
        processed_refs.append(item)

    chunk_report = build_reference_chunks(
        processed_refs,
        free_text=free_text,
        prefer_compact_kpi=True,
    )
    token_strategy = classify_token_strategy(chunk_report.estimated_tokens)

    step_logs: list[dict[str, Any]] = []
    outputs: dict[str, Any] = copy.deepcopy(prior_outputs or {})
    if approved_outline:
        outputs["planner"] = approved_outline

    for log_line in chunk_report.log_lines:
        await _emit(emit_cb, "log", {"step": "ingest", "message": log_line})
    await _emit(
        emit_cb,
        "log",
        {"step": "strategy", "message": f"Chiến lược nguồn: {token_strategy['label']} | Sáng tạo: {crea['label']}"},
    )
    if combined_user_prompt:
        await _emit(
            emit_cb,
            "log",
            {"step": "user_prompt", "message": f"Prompt tự do ưu tiên: {combined_user_prompt[:200]}"},
        )

    _check_cancel(cancel_event)

    retrieval_query_parts = [title, objective, effective_edit_instr]
    if is_edit_mode and existing_slide_plan is not None:
        for s_idx in selected_indices:
            s_obj = existing_slide_plan["slides"][s_idx]
            retrieval_query_parts.append(str(s_obj.get("title") or ""))
    retrieval_query = " ".join(p for p in retrieval_query_parts if p).strip()

    chunk_model = route_model_for_task("chunk_summary", primary_model=model, cheap_model=cheap_model)
    feature_key = normalize_feature_key("edit_pptx" if is_edit_mode else mode)
    prepared_reference_text, chunk_cache_hits = await summarize_chunks_if_needed(
        client=client,
        model=chunk_model,
        temperature=min(0.15, temperature),
        max_tokens=compute_artifact_max_tokens(
            "summary",
            count=1,
            user_cap=effective_max_tokens,
            optimization_mode=opt_mode,
            reasoning_effort=client.reasoning_effort,
        ),
        chunk_report=chunk_report,
        optimization_mode=opt_mode,
        retrieval_query=retrieval_query,
        cancel_event=cancel_event,
        emit_cb=emit_cb,
        budget_tracker=tracker,
        cache_dir=cache_dir,
        use_cache=use_cache,
        log_feature=feature_key,
    )

    if is_edit_mode and existing_slide_plan is not None:
        mode_header = (brief_text + "\n\n" if brief_text else "") + _build_minimal_edit_context(
            existing_slide_plan=existing_slide_plan,
            selected_indices=selected_indices,
            edit_instructions=effective_edit_instr,
            ai_permission=ai_permission,
            edit_regions=edit_regions,
            target_total=prompt_target_total,
        )
    else:
        is_concept = mode in ("create_from_text", "create")
        is_grounded = mode == "create_from_files"
        mode_label = (
            "LUỒNG GROUNDED — TẠO MỚI TỪ KHO FILE DỮ KIỆN (BẮT BUỘC TRÍCH DẪN NGUỒN)"
            if is_grounded
            else "LUỒNG CONCEPT — TẠO MỚI TỪ MÔ TẢ VĂN BẢN TỰ DO (KHÔNG BẮT BUỘC FILE)"
        )
        source_roles_summary = ""
        if processed_refs:
            role_lines = [
                f"- {r.get('name', 'Nguồn')} [Vai trò: {r.get('role_label') or r.get('role', 'primary')}]"
                for r in processed_refs[:12]
            ]
            source_roles_summary = "\nDanh sách nguồn & vai trò đang bật:\n" + "\n".join(role_lines)
        if is_grounded:
            mode_rule = (
                "\nQUY TẮC GROUNDED (TẠO TỪ FILE): Lập dàn ý và toàn bộ số liệu BẮT BUỘC dựa trên các nguồn dữ kiện đã nạp; "
                "mọi luận điểm/số liệu phải ghi trích dẫn rõ `[Nguồn: <tên tệp>]`; tôn trọng vai trò từng nguồn và tuyệt đối không bịa số liệu ngoài nguồn."
            )
        else:
            mode_rule = (
                "\nQUY TẮC CONCEPT (TẠO TỪ MÔ TẢ): Mọi con số giả định/ước tính chưa có tài liệu gốc BẮT BUỘC gắn thẻ `[GIẢ ĐỊNH]` "
                "(hoặc `[ASSUMPTION]`) và tách rõ phân loại `fact / estimate / forecast`. File đính kèm (nếu có) chỉ đóng vai trò tham chiếu bổ sung."
            )
        tone_line = f"\nTông / Giọng văn báo cáo: {tone.strip()}" if (tone or "").strip() else ""
        user_directive_block = (
            f"\nCHỈ ĐẠO ƯU TIÊN TỪ NGƯỜI DÙNG (THẮNG MẶC ĐỊNH TRONG KHUNG KHÓA):\n{combined_user_prompt}"
            if combined_user_prompt
            else ""
        )
        # Chống nhiễm dữ liệu mẫu mặc định: khi user đã nhập prompt riêng và title/objective
        # vẫn là chuỗi khởi tạo mặc định ("Xưởng A / Tổng hợp OEE"), tuyệt đối không bơm vào prompt!
        _stale_titles = {
            "báo cáo hiệu suất vận hành xưởng a",
            "báo cáo sản xuất — khung mẫu",
        }
        _stale_objs = {
            "tổng hợp oee, phân tích nguyên nhân dừng máy và đề xuất kế hoạch cải tiến dây chuyền",
        }
        eff_title = title
        eff_objective = objective
        if combined_user_prompt:
            if (eff_title or "").strip().lower() in _stale_titles:
                eff_title = brief.get("topic") or ""
            if (eff_objective or "").strip().lower() in _stale_objs:
                eff_objective = ""
        prompt_domain = detect_domain(combined_user_prompt) if combined_user_prompt else ""
        _tpl_domain_match = (
            not combined_user_prompt
            or (template_id == "production" and prompt_domain == "production")
            or (template_id == "quality" and prompt_domain == "quality")
            or (template_id == "maintenance" and prompt_domain == "maintenance")
            or (template_id == "progress" and prompt_domain == "project")
            or (template_id == "architecture_review" and prompt_domain in ("code", "ai"))
            or (template_id == "technical" and prompt_domain in ("optical", "quality", "maintenance", "code", "ai"))
            or (template_id in ("executive", "audit_incident", "feasibility") and prompt_domain == "generic")
        )
        if _tpl_domain_match:
            tpl_block = (
                f"Loại mẫu: {tpl['name']} ({tpl['id']})\n"
                f"Hướng dẫn mẫu: {tpl['prompt_guidance']}\n"
                f"KPI gợi ý: {', '.join(tpl['suggested_kpis'])}\n"
            )
        else:
            tpl_block = (
                "Chế độ tự thích ứng theo BRIEF TỐI CAO: tự chọn cấu trúc, chỉ số và sơ đồ đúng lĩnh vực "
                "của prompt người dùng (KHÔNG dùng khung OEE/nhà máy mặc định).\n"
            )
        _stale_audiences = {"ban giám đốc & quản lý vận hành"}
        eff_audience = brief.get("audience") or audience or "Ban Giám đốc & Quản lý vận hành"
        if combined_user_prompt and eff_audience.strip().lower() in _stale_audiences and prompt_domain in ("ai", "code", "optical"):
            eff_audience = "Kỹ sư kỹ thuật & Nhóm R&D"
        mode_header = (
            (brief_text + "\n\n" if brief_text else "")
            + f"=== {mode_label} (Tối ưu: {opt_mode} | Sáng tạo: {crea['label']}) ===\n"
            + tpl_block
            + f"Tiêu đề mong muốn: {eff_title or '(đề xuất tiêu đề đúng trọng tâm prompt)'}\n"
            + f"Mục tiêu báo cáo: {eff_objective or 'Bám đúng yêu cầu và mục tiêu trong BRIEF TỐI CAO'}\n"
            + f"Đối tượng đọc: {eff_audience}{tone_line}\n"
            + f"Số slide mục tiêu: {slide_count}\n"
            + f"Theme mục tiêu: {resolved_theme['id']}\n"
            + f"Bố cục hợp lệ: {', '.join(ALL_LAYOUTS)}"
            + f"{source_roles_summary}{mode_rule}{user_directive_block}\n"
        )

    before_initial_plan = copy.deepcopy(existing_slide_plan) if is_edit_mode else None

    source_block = (
        prepared_reference_text
        if prepared_reference_text
        else "(Không có file tham chiếu; dựa trên mô tả yêu cầu ở trên và ghi rõ 'chưa có dữ liệu' nếu thiếu số liệu.)"
    )
    if opt_mode == "economy" and len(source_block) > 4500:
        source_block = source_block[:4500] + "\n...[đã rút gọn ngữ cảnh ở chế độ Tiết kiệm]"

    slide_plan: Optional[dict[str, Any]] = (
        copy.deepcopy(existing_slide_plan) if is_edit_mode else copy.deepcopy(outputs.get("slide_plan"))
    )
    qa_report: Optional[dict[str, Any]] = outputs.get("qa")
    code_qc_report: Optional[dict[str, Any]] = None

    if opt_mode == "balanced" and not steps and is_step_skill_disabled(
            "analyst", skills_dir=skills_dir, user_skills_dir=user_skills_dir,
            skill_assignments=skill_assignments):
        _skip = {"step": "analyst", "label": STEP_LABELS.get("analyst", "analyst"),
                 "status": "skipped",
                 "message": "Bỏ qua Phân tích dữ liệu — kỹ năng đang tắt (chế độ Cân bằng gộp analyst vào planner).",
                 "timestamp": _utc_now_iso()}
        step_logs.append(_skip)
        await _emit(emit_cb, "step_skipped", _skip)

    for step in requested_steps:
        _check_cancel(cancel_event)

        # Trước bước QA (hoặc ngay sau Designer): chạy QC bằng code trước (0 token)
        if step == "qa":
            if slide_plan is not None and code_qc_report is None:
                code_qc_report = run_code_qc(
                    slide_plan,
                    source_texts=[source_block] if prepared_reference_text else [],
                )
                slide_plan = code_qc_report["revised_slide_plan"]
                outputs["slide_plan"] = slide_plan
                await _emit(
                    emit_cb,
                    "log",
                    {"step": "code_qc", "message": code_qc_report["summary"]},
                )
                step_logs.append(
                    {
                        "step": "code_qc",
                        "label": STEP_LABELS["code_qc"],
                        "status": "completed",
                        "latency_ms": 1,
                        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "is_estimated": False},
                        "qa_score": code_qc_report["score"],
                        "issues_count": len(code_qc_report["issues"]),
                        "timestamp": _utc_now_iso(),
                    }
                )
                # Ở chế độ `balanced`: nếu Code QC đã đạt >= 88 điểm và không có lỗi nặng, bỏ qua gọi AI QA để tiết kiệm token!
                if opt_mode == "balanced" and not steps and code_qc_report["passed"] and code_qc_report["score"] >= 88:
                    qa_report = {k: v for k, v in code_qc_report.items() if k != "revised_slide_plan"}
                    outputs["qa"] = qa_report
                    await _emit(
                        emit_cb,
                        "log",
                        {
                            "step": "qa",
                            "message": "Chế độ Cân bằng: QC bằng code đạt chuẩn (>=88đ) — bỏ qua bước gọi AI QA để tiết kiệm token.",
                        },
                    )
                    continue

        if step != "designer" and is_step_skill_disabled(
            step, skills_dir=skills_dir, user_skills_dir=user_skills_dir, skill_assignments=skill_assignments
        ):
            skip_entry = {"step": step, "label": STEP_LABELS.get(step, step), "status": "skipped",
                          "message": f"Bỏ qua {STEP_LABELS.get(step, step)} — kỹ năng đang tắt.", "timestamp": _utc_now_iso()}
            step_logs.append(skip_entry)
            await _emit(emit_cb, "step_skipped", skip_entry)
            await _emit(emit_cb, "log", {"step": step, "message": skip_entry["message"]})
            continue
        skill = get_skill_for_step(
            step,
            skills_dir=skills_dir,
            user_skills_dir=user_skills_dir,
            mode=mode,
            skill_assignments=skill_assignments,
        )
        skill_display = get_skill_display_label(skill.id)
        step_label = STEP_LABELS.get(step, step)
        step_phase = "building" if step in ("designer", "qa") else "analysis"

        await _emit(
            emit_cb,
            "step_started",
            {
                "step": step,
                "phase": step_phase,
                "label": step_label,
                "skill": skill.filename,
                "skill_id": skill.id,
                "skill_name": skill_display,
                "timestamp": _utc_now_iso(),
            },
        )
        await _emit(
            emit_cb,
            "log",
            {"step": step, "message": f"Bắt đầu {step_label} · Kỹ năng: {skill_display} ({skill.filename})"},
        )
        log_ai_event(
            feature=feature_key,
            step=step,
            model=model,
            status="running",
            summary=f"Bắt đầu {step_label} · Kỹ năng: {skill_display} ({skill.filename})",
            api_key=client.api_key,
            proxy_url=client.proxy_url,
            extra_headers=client.extra_headers,
        )

        target_slides_n = len(selected_indices) if is_edit_mode else int(slide_count or 8)
        artifact_kind = {
            "planner": "outline",
            "analyst": "content",
            "writer": "content",
            "designer": "design",
            "qa": "qc",
        }.get(step, "design")
        step_max_tokens = compute_artifact_max_tokens(
            artifact_kind,
            count=max(1, target_slides_n),
            user_cap=effective_max_tokens,
            optimization_mode=opt_mode,
            reasoning_effort=client.reasoning_effort,
        )
        step_model = route_model_for_task(
            "simple_qc" if (step == "qa" and opt_mode == "balanced") else step,
            primary_model=model,
            cheap_model=cheap_model,
        )
        step_temp = {
            "planner": crea["temperature_planner"],
            "analyst": min(0.15, temperature),
            "writer": crea["temperature_writer"],
            "designer": crea["temperature_designer"],
            "qa": 0.1,
        }.get(step, temperature)

        if step == "planner":
            user_prompt = (
                f"{mode_header}\n"
                f"=== KHO TÀI LIỆU THAM CHIẾU (TRÍCH DẪN [Nguồn: tên]) ===\n{source_block}\n\n"
                "Hãy lập dàn ý theo đúng BRIEF TỐI CAO, đồng thời trích KPI/bất thường từ nguồn (gộp vai analyst, không bịa số). Mở đầu bằng THESIS một câu (luận điểm xuyên suốt deck). Mỗi slide ghi: câu hỏi riêng, kết luận dự kiến, "
                "bằng chứng, hình chính, layout (nhịp đa dạng, không lặp một khuôn), nguồn `[Nguồn: tên]`."
            )
            response_format = None
        elif step == "analyst":
            user_prompt = (
                f"{mode_header}\n"
                f"=== DÀN Ý TỪ PLANNER ===\n{outputs.get('planner', '(chưa chạy bước Planner)')}\n\n"
                f"=== KHO TÀI LIỆU THAM CHIẾU ===\n{source_block}\n\n"
                "Hãy trích xuất KPI, dữ liệu biểu đồ, bảng số liệu và bất thường. "
                "Tuyệt đối không bịa số; ghi rõ `[Nguồn: tên]` hoặc `chưa có dữ liệu`."
            )
            response_format = None
        elif step == "writer":
            user_prompt = (
                f"{mode_header}\n"
                f"{few_shot_block(detect_domain(brief.get('topic','') + ' ' + combined_user_prompt)) if model_profile.few_shot else ''}\n\n"
                f"=== DÀN Ý TỪ PLANNER ===\n{outputs.get('planner', '')}\n\n"
                f"=== PHÂN TÍCH TỪ ANALYST ===\n{outputs.get('analyst', '')}\n\n"
                f"{source_block_for_prompt(prepared_reference_text and source_block)}\n\n"
                "HEADLINE-FIRST: viết tiêu đề-kết luận từng slide trước, rồi mới bằng chứng. Hãy soạn nội dung từng slide theo đúng BRIEF TỐI CAO và dàn ý — không ép mạch chung. Phân biệt fact/observation/insight/hypothesis/recommendation; số liệu trích [Fxx] nếu có danh sách dữ kiện. "
                "Mỗi slide ghi rõ: câu hỏi riêng | kết luận riêng (danh từ/số cụ thể từ dữ kiện) | bằng chứng | "
                "hình chính giải thích kết luận | hệ quả/quyết định. Cấm chữ mẫu chung chung không gắn dữ kiện. "
                "Kèm speaker notes ngắn và trích dẫn `[Nguồn: tên]`."
            )
            response_format = None
        elif step == "designer":
            edit_json_note = (
                (
                    f"\nLƯU Ý SỬA PPTX: Mảng `slides` chứa các slide được chọn ({selected_indices}) kèm đúng `original_slide_index`."
                    + (f" PROMPT YÊU CẦU TỔNG {prompt_target_total} SLIDE sau sửa — slide mới thêm `insert_after`, rút gọn thì gộp/bỏ thừa; đây là lệnh cứng thắng mặc định."
                       if prompt_target_total else "")
                )
                if is_edit_mode
                else (f"\nPROMPT YÊU CẦU ĐÚNG {prompt_target_total} SLIDE — lệnh cứng, không dùng số mặc định."
                      if prompt_target_total else "")
            )
            draft_source = (
                f"=== BẢN THẢO TỪ WRITER ===\n{outputs.get('writer', '')}\n\n=== PHÂN TÍCH ===\n{outputs.get('analyst', '')}"
                if outputs.get("writer")
                else f"=== DÀN Ý ===\n{outputs.get('planner', '')}\n\n=== NGUỒN DỮ LIỆU ===\n{source_block}"
            )
            evidence_block = source_block_for_prompt(prepared_reference_text and source_block)
            image_names = list(image_sources(references))
            if image_names:
                evidence_block += (
                    "\n=== ẢNH CÓ SẴN (slide image-caption ghi `image_ref` đúng tên tệp; "
                    "KHÔNG tự viết vision_boxes) ===\n" + "\n".join(f"- {n}" for n in image_names[:20])
                )
            draft_source = f"{draft_source}\n\n{evidence_block}"
            skill_routing_note = build_slide_type_skill_guidance(
                skill_assignments,
                skills_dir=skills_dir,
                user_skills_dir=user_skills_dir,
            )
            user_prompt = (
                f"{mode_header}\n"
                f"{skill_routing_note}\n\n"
                f"{draft_source}\n\n"
                "ĐỒ HỌA NÂNG CAO: slide bìa/sơ đồ/quy trình/tỉ trọng/mặt cắt/lộ trình dùng layout `graphic` + "
                "`graphic_spec:{kind: cover_art|system_diagram|process_flow|donut_infographic|bar_infographic|cross_section|timeline_graphic|ai_architecture|optical_system|software_architecture|electrical_control|mechanical_system|production_line|org_chart|data_flow|architecture_diagram|code_flowchart|sequence_diagram|class_diagram|state_diagram|erd_diagram|call_graph|folder_tree|error_flow, ...dữ liệu}` "
                "Sơ đồ code: thuật toán dùng code_flowchart (steps type start/process/decision/io/end + edges nhãn Đúng/Sai/vòng lặp), tương tác theo thời gian sequence_diagram (actors/messages, return nét đứt), cấu trúc lớp class_diagram, trạng thái state_diagram (transitions nhãn sự kiện [điều kiện]/hành động), dữ liệu erd_diagram (fields PK/FK, quan hệ 1-N), phụ thuộc call_graph, cây thư mục folder_tree, ngoại lệ/thử lại error_flow. "
                "Sơ đồ kiến trúc khai báo layers/nodes/edges+flow (data|signal|light|power|material|feedback|control), hệ quang khai báo components theo thứ tự đường tia. "
                "để app vẽ hình khối thật. " + designer_slot_prompt() + " "
                "TUYỆT ĐỐI KHÔNG tự đặt tọa độ/kích thước/màu/cỡ chữ và KHÔNG dùng `graphics` primitive tự do: "
                "bạn chỉ quyết nội dung, dạng sơ đồ, khối, nhãn và luồng; app lo toàn bộ hình học đẹp tất định "
                "(căn lưới, phân cấp, chống chồng/tràn, chấm thẩm mỹ, tự dựng lại khi xấu). "
                "Mỗi slide graphic kèm `animation:{enabled:true,transition:fade|push|wipe|morph,entrance:fade|fly_in|wipe|zoom,stagger_ms:80,duration_ms:450}` tiết chế. "
                "NHỊP THIẾT KẾ: không quá 2 slide liên tiếp cùng layout; xen bìa/mục lục/chuyển phần/nội dung dày/kết luận; "
                "mỗi slide một điểm nhấn thị giác, hình chính phải giải thích đúng kết luận của slide đó, "
                "tiêu đề là kết luận có danh từ/số cụ thể, không tiêu đề chung chung. "
                f"Hãy xuất DUY NHẤT một JSON gọn hợp lệ đúng schema Slide Plan gồm mảng `slides` (không được rỗng, "
                f"mỗi slide có tiêu đề & nội dung riêng biệt không trùng lặp) với `theme: \"{resolved_theme['id']}\"`."
                f"{edit_json_note}"
            )
            response_format = {"type": "json_object"}
        else:  # qa
            # Trong chế độ sửa 1 slide, QA cũng CHỈ kiểm định các slide được chọn!
            if is_edit_mode and slide_plan is not None:
                selected_only_for_qa = {
                    "title": slide_plan.get("title"),
                    "subtitle": slide_plan.get("subtitle"),
                    "theme": slide_plan.get("theme"),
                    "slides": [
                        slide_plan["slides"][i]
                        for i in selected_indices
                        if i < len(slide_plan.get("slides") or [])
                    ],
                }
                plan_for_qa = selected_only_for_qa
            else:
                plan_for_qa = slide_plan or outputs.get("designer_json") or {}

            code_issues_note = (
                f"\n=== CẢNH BÁO TỪ QC CODE ===\n{json.dumps(code_qc_report.get('issues', []), ensure_ascii=False)}"
                if code_qc_report and code_qc_report.get("issues")
                else ""
            )
            user_prompt = (
                f"{mode_header}\n"
                f"=== KHO TÀI LIỆU THAM CHIẾU GỐC ===\n{source_block}\n"
                f"{code_issues_note}\n\n"
                f"=== SLIDE PLAN JSON TỪ DESIGNER ===\n{json.dumps(plan_for_qa, ensure_ascii=False)}\n\n"
                "Hãy kiểm định chất lượng và trả về DUY NHẤT JSON gồm `passed`, `score`, `summary`, `issues`, `checklist`."
            )
            response_format = {"type": "json_object"}

        # Kiểm soát ngân sách TRƯỚC khi gọi AI
        system_prompt = compose_system_prompt(
            step, skill.content,
            outline=str(outputs.get("planner") or "") + "\n" + combined_user_prompt,
        )
        full_prompt_text = system_prompt + "\n" + user_prompt
        est_in = tracker.check_before_call(step, full_prompt_text, max_output_tokens=step_max_tokens)

        retry_notes: list[str] = []

        def _on_step_retry(info: dict[str, Any]) -> None:
            retry_notes.append(str(info.get("message") or ""))

        # --- Live view realtime: phát từng slide/khối + suy luận ngay khi stream về ---
        _live_extractor = SlideStreamExtractor()
        _live_state: dict[str, Any] = {
            "slides": 0, "chars": 0, "reasoning_chars": 0, "last_partial": 0.0,
            "prev": {}, "prev_layouts": [], "section_no": 0, "text_buf": "",
        }
        _loop = asyncio.get_running_loop()

        def _schedule(event_type: str, payload: dict[str, Any]) -> None:
            if emit_cb is not None:
                _loop.create_task(_emit(emit_cb, event_type, payload))

        def _on_reasoning_live(piece: str) -> None:
            _live_state["reasoning_chars"] += len(piece or "")
            now = _loop.time()
            if now - _live_state["last_partial"] >= 0.25:
                _live_state["last_partial"] = now
                _schedule("live_partial", {
                    "step": step,
                    "slide_index": _live_state["slides"] if step == "designer" else -1,
                    "total_slides": target_slides_n,
                    "thinking": True,
                    "reasoning_chars": _live_state["reasoning_chars"],
                    "chars": _live_state["chars"],
                    "blocks": [],
                })

        def _on_live_chunk(chunk: str) -> None:
            _live_state["chars"] += len(chunk or "")
            if step == "designer":
                got = _live_extractor.feed(chunk or "")
                for raw_slide in got["slides"]:
                    idx = _live_state["slides"]
                    _live_state["slides"] += 1
                    norm = normalize_slide(raw_slide, idx)
                    if str(norm.get("layout") or "").lower() == "section":
                        _live_state["section_no"] += 1
                    slide_obj, _tf = apply_template_first_single(
                        norm,
                        index=idx,
                        total=max(target_slides_n, idx + 1),
                        prev_layouts=_live_state["prev_layouts"],
                        section_no=_live_state["section_no"] or 1,
                    )
                    # Live view không được mở tệp cục bộ hay vẽ box do model tự đặt.
                    slide_obj.pop("image_path", None)
                    slide_obj.pop("vision_boxes", None)
                    _live_state["prev_layouts"].append(str(slide_obj.get("layout") or ""))
                    blocks = changed_blocks(_live_state["prev"].get(idx), slide_obj)
                    _live_state["prev"][idx] = slide_obj
                    _schedule("slide_progress", {
                        "step": "designer", "slide_index": idx,
                        "total_slides": max(target_slides_n, idx + 1),
                        "slide": slide_obj, "edited": True, "realtime": True,
                        "changed_blocks": blocks,
                        "summary": _summarize_slide_for_live_log(
                            slide_obj, idx, max(target_slides_n, idx + 1)),
                    })
                partial = got.get("partial") or {}
                now = _loop.time()
                if (partial.get("blocks") or partial.get("title")) and now - _live_state["last_partial"] >= 0.14:
                    _live_state["last_partial"] = now
                    _schedule("live_partial", {
                        "step": step, "total_slides": target_slides_n, **partial})
            else:
                _live_state["text_buf"] += (chunk or "")
                now = _loop.time()
                if now - _live_state["last_partial"] >= 0.22:
                    _live_state["last_partial"] = now
                    headlines = extract_stream_headlines(_live_state["text_buf"], limit=8)
                    tail_preview = re.sub(r"\s+", " ", _live_state["text_buf"][-220:]).strip()
                    _schedule("live_partial", {
                        "step": step, "slide_index": -1,
                        "total_slides": target_slides_n,
                        "chars": _live_state["chars"],
                        "reasoning_chars": _live_state["reasoning_chars"],
                        "draft_titles": headlines,
                        "stage_preview": tail_preview,
                        "blocks": [],
                    })

        try:
            if step == "writer" and target_slides_n > 4:
                # Chống 504: chia writer thành nhóm 3 slide/lượt, checkpoint từng nhóm
                from app.ai_client import ChatResult as _CR
                _done: dict[tuple[int, int], str] = {}
                _usage, _lat, _retries = {}, 0, 0
                _groups = [(i + 1, min(i + 3, target_slides_n)) for i in range(0, target_slides_n, 3)]

                async def _writer_group(_a: int, _b: int) -> None:
                    """Soạn 1 nhóm slide; lỗi tạm thời (504/đứt stream) thì chia nhỏ 2→1 slide/lượt,
                    nhóm đã xong giữ checkpoint trong _done, không mất toàn bộ tác vụ."""
                    nonlocal _lat, _retries
                    if (_a, _b) in _done:
                        return
                    _check_cancel(cancel_event)
                    await _emit(emit_cb, "log", {"step": step, "message": f"Writer slide {_a}–{_b}/{target_slides_n} (chia nhỏ chống 504)."})
                    try:
                        _gres = await client.chat_completion(
                            messages=[{"role": "system", "content": system_prompt},
                                      {"role": "user", "content": user_prompt + f"\n\nCHỈ soạn slide {_a} đến {_b} trong tổng {target_slides_n} slide. Không soạn slide ngoài phạm vi này."}],
                            model=step_model, temperature=step_temp,
                            max_tokens=max(4096, step_max_tokens * (_b - _a + 1) // max(1, target_slides_n)),
                            response_format=response_format, stream=True,
                            on_chunk=_on_live_chunk,
                            on_reasoning_chunk=_on_reasoning_live,
                            on_retry=_on_step_retry, cancel_event=cancel_event,
                            budget_guard=tracker.make_guard(step, extra_spent_fn=lambda: int(_usage.get("total_tokens") or 0)),
                            log_feature=feature_key, log_step=step)
                    except AIClientError as _err:
                        if _is_transient_ai_error(_err) and _b > _a:
                            _mid = _a + (_b - _a) // 2
                            await _emit(emit_cb, "log", {"step": step, "message": f"Writer slide {_a}–{_b} lỗi {_err.code} — chia nhỏ thành {_a}–{_mid} và {_mid+1}–{_b}, giữ checkpoint {len(_done)} nhóm đã xong."})
                            await _writer_group(_a, _mid)
                            await _writer_group(_mid + 1, _b)
                            return
                        if _done:
                            outputs["writer_partial"] = "\n\n".join(_done[k] for k in sorted(_done))
                            await _emit(emit_cb, "log", {"step": step, "message": f"Writer dừng ở slide {_a}–{_b} ({_err.code}); đã giữ checkpoint {len(_done)} nhóm xong trước đó."})
                        raise
                    _done[(_a, _b)] = _gres.content
                    _lat += _gres.latency_ms; _retries += _gres.retry_count
                    for _k, _v in (_gres.usage or {}).items():
                        if isinstance(_v, (int, float)): _usage[_k] = _usage.get(_k, 0) + _v
                    await _emit(emit_cb, "log", {"step": step, "message": f"Writer xong slide {_a}–{_b} — đã giữ checkpoint ({len(_done)} nhóm)."})

                for _a, _b in _groups:
                    await _writer_group(_a, _b)
                res = _CR(content="\n\n".join(_done[k] for k in sorted(_done)), model=step_model, usage=_usage, latency_ms=_lat, retry_count=_retries, used_streaming=True)
            else:
                res = await client.chat_completion(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    model=step_model,
                    temperature=step_temp,
                    max_tokens=step_max_tokens,
                    response_format=response_format,
                    stream=True if step in ("designer", "writer", "planner") else use_streaming,
                    on_chunk=_on_live_chunk,
                    on_reasoning_chunk=_on_reasoning_live,
                    on_retry=_on_step_retry,
                    budget_guard=tracker.make_guard(step),
                    cancel_event=cancel_event,
                    log_feature=feature_key,
                    log_step=step,
                )
        except AIClientError as err:
            log_ai_event(
                feature=feature_key,
                step=step,
                model=step_model,
                status="error",
                error_code=err.code,
                summary=err.message,
                api_key=client.api_key,
                proxy_url=client.proxy_url,
                extra_headers=client.extra_headers,
            )
            entry = {
                "step": step,
                "label": step_label,
                "status": "error",
                "error": err.to_dict(),
                "timestamp": _utc_now_iso(),
            }
            step_logs.append(entry)
            await _emit(emit_cb, "step_error", entry)
            raise

        for rnote in retry_notes:
            await _emit(emit_cb, "log", {"step": step, "message": rnote})

        log_ai_event(
            feature=feature_key,
            step=step,
            model=res.model,
            status="ok",
            prompt_tokens=int(res.usage.get("prompt_tokens") or 0),
            completion_tokens=int(res.usage.get("completion_tokens") or 0),
            reasoning_tokens=int(res.usage.get("reasoning_tokens") or 0),
            total_tokens=int(res.usage.get("total_tokens") or 0),
            duration_ms=res.latency_ms,
            finish_reason=res.finish_reason,
            attempt=res.retry_count + 1,
            summary=(
                f"Hoàn tất {step} · Kỹ năng: {skill_display}"
                + (f" (sau {res.retry_count} lần thử lại)" if res.retry_count > 0 else "")
                + f" — {len(res.content):,} ký tự."
            ),
            api_key=client.api_key,
            proxy_url=client.proxy_url,
            extra_headers=client.extra_headers,
        )

        _check_cancel(cancel_event)

        # Ghi nhận usage thật/ước tính và kiểm soát ngân sách sau cuộc gọi
        tracker.record_call(
            step=step,
            model=res.model,
            usage=res.usage,
            latency_ms=res.latency_ms,
            estimated_prompt_tokens=est_in,
        )
        usage_snapshot = tracker.to_summary()
        await _emit(
            emit_cb,
            "usage",
            {"step": step, "step_usage": res.usage, "total_usage": usage_snapshot},
        )

        if step in ("planner", "analyst", "writer"):
            outputs[step] = res.content
            step_logs.append(
                {
                    "step": step,
                    "label": step_label,
                    "status": "completed",
                    "latency_ms": res.latency_ms,
                    "usage": res.usage,
                    "chars": len(res.content),
                    "preview": res.content[:400],
                    "timestamp": _utc_now_iso(),
                }
            )
            await _emit(
                emit_cb,
                "step_completed",
                {
                    "step": step,
                    "label": step_label,
                    "latency_ms": res.latency_ms,
                    "usage": res.usage,
                    "preview": res.content[:500],
                },
            )
            if step == "planner" and stop_after_outline:
                await _emit(
                    emit_cb,
                    "outline_ready",
                    {"outline": res.content, "usage": usage_snapshot},
                )
                return {
                    "ok": True,
                    "awaiting_outline_approval": True,
                    "outline": res.content,
                    "mode": mode,
                    "optimization_mode": opt_mode,
                    "selected_slide_indices": selected_indices,
                    "chunking": chunk_report.to_dict(include_chunks=False),
                    "chunk_cache_hits": chunk_cache_hits,
                    "steps": step_logs,
                    "outputs": outputs,
                    "slide_plan": slide_plan,
                    "qa": qa_report,
                    "usage": usage_snapshot,
                }

        elif step == "designer":
            parsed_plan = _unwrap_slide_plan_dict(extract_json_object(res.content, step="designer"))
            before_plan = copy.deepcopy(slide_plan)
            normalized = normalize_slide_plan(
                parsed_plan,
                default_title=(brief.get("topic") if combined_user_prompt else "") or title or tpl["name"],
                default_theme=resolved_theme,
                creativity=creativity_level,
            )
            if is_edit_mode and existing_slide_plan is not None:
                normalized = merge_selected_slides_only(
                    existing_slide_plan,
                    normalized,
                    selected_indices,
                    ai_permission=ai_permission,
                    edit_regions=edit_regions,
                    deck_locks=norm_locks,
                    target_total=prompt_target_total,
                )
                if not norm_locks.get("lock_colors"):
                    normalized["theme"] = resolved_theme

            if not (normalized.get("slides") or []):
                raise PipelineParseError(
                    "designer",
                    "Bước Designer trả về 0 slide hợp lệ (mảng `slides` rỗng hoặc thiếu). Không thể hoàn tất báo cáo khi chưa có slide.",
                    raw_snippet=res.content[:500],
                )

            if "qa" not in requested_steps:
                code_qc_report = run_code_qc(
                    normalized,
                    source_texts=[source_block] if prepared_reference_text else [],
                )
                normalized = code_qc_report["revised_slide_plan"]

                repair_rounds_done = 0
                capped_rounds = max(0, min(model_profile.repair_rounds, int(max_repair_rounds) if int(max_repair_rounds) > 1 else model_profile.repair_rounds))
                while (
                    repair_rounds_done < capped_rounds
                    and not code_qc_report["passed"]
                    and code_qc_report.get("failed_slide_indices")
                ):
                    _check_cancel(cancel_event)
                    fail_indices = [
                        fi for fi in code_qc_report["failed_slide_indices"]
                        if fi < len(normalized.get("slides") or [])
                        and (not is_edit_mode or fi in selected_indices)
                    ]
                    if not fail_indices:
                        break
                    repair_rounds_done += 1
                    fail_slides = [{"slide_index": fi, "slide": normalized["slides"][fi]} for fi in fail_indices]
                    fail_issues = [i for i in code_qc_report["issues"] if i.get("slide_index") in fail_indices and not i.get("fixed")]
                    repair_prompt = (
                        "CHỈ sửa các slide fail QC sau đây cho gọn, đúng schema và hết lỗi; trả về DUY NHẤT JSON "
                        "{\"slides\": [{\"slide_index\": <int>, ...}]}:\n"
                        f"Lỗi cần sửa: {json.dumps(fail_issues, ensure_ascii=False)}\n"
                        f"Các slide fail: {json.dumps(fail_slides, ensure_ascii=False)}"
                    )
                    est_rep = tracker.check_before_call(f"repair_r{repair_rounds_done}", repair_prompt, max_output_tokens=effective_max_tokens)
                    rep_res = await client.chat_completion(
                        messages=[
                            {"role": "system", "content": "Bạn là bộ sửa lỗi JSON Slide IR chính xác. Chỉ trả JSON gọn cho các slide fail."},
                            {"role": "user", "content": repair_prompt},
                        ],
                        model=model,
                        temperature=0.1,
                        max_tokens=compute_artifact_max_tokens(
                            "repair",
                            count=len(fail_indices),
                            user_cap=effective_max_tokens,
                            reasoning_effort=client.reasoning_effort,
                        ),
                        response_format={"type": "json_object"},
                        budget_guard=tracker.make_guard(f"repair_r{repair_rounds_done}"),
                        cancel_event=cancel_event,
                        log_feature=feature_key,
                        log_step=f"repair_r{repair_rounds_done}",
                    )
                    log_ai_event(
                        feature=feature_key,
                        step=f"repair_r{repair_rounds_done}",
                        model=rep_res.model,
                        status="ok",
                        prompt_tokens=int(rep_res.usage.get("prompt_tokens") or 0),
                        completion_tokens=int(rep_res.usage.get("completion_tokens") or 0),
                        reasoning_tokens=int(rep_res.usage.get("reasoning_tokens") or 0),
                        total_tokens=int(rep_res.usage.get("total_tokens") or 0),
                        duration_ms=rep_res.latency_ms,
                        finish_reason=rep_res.finish_reason,
                        attempt=rep_res.retry_count + 1,
                        summary=f"Sửa {len(fail_indices)} slide fail QC vòng #{repair_rounds_done}.",
                        api_key=client.api_key,
                        proxy_url=client.proxy_url,
                        extra_headers=client.extra_headers,
                    )
                    tracker.record_call(
                        step=f"repair_r{repair_rounds_done}",
                        model=rep_res.model,
                        usage=rep_res.usage,
                        latency_ms=rep_res.latency_ms,
                        estimated_prompt_tokens=est_rep,
                    )
                    try:
                        rep_json = extract_json_object(rep_res.content, step=f"repair_r{repair_rounds_done}")
                        for fixed_item in rep_json.get("slides") or []:
                            if isinstance(fixed_item, dict) and isinstance(fixed_item.get("slide_index"), int):
                                fidx = fixed_item["slide_index"]
                                if fidx in fail_indices:
                                    cand_s = fixed_item.get("slide") if isinstance(fixed_item.get("slide"), dict) else fixed_item
                                    norm_fixed = normalize_slide(cand_s, fidx)
                                    norm_fixed["edited"] = True
                                    if "original_slide_index" in normalized["slides"][fidx]:
                                        norm_fixed["original_slide_index"] = normalized["slides"][fidx]["original_slide_index"]
                                    normalized["slides"][fidx] = norm_fixed
                    except PipelineParseError:
                        break
                    code_qc_report = run_code_qc(
                        normalized,
                        source_texts=[source_block] if prepared_reference_text else [],
                    )
                    normalized = code_qc_report["revised_slide_plan"]
                    await _emit(
                        emit_cb,
                        "log",
                        {"step": f"repair_r{repair_rounds_done}", "message": f"Vòng sửa AI #{repair_rounds_done} cho {len(fail_indices)} slide fail -> điểm QC mới: {code_qc_report['score']}/100"},
                    )

                qa_report = {k: v for k, v in code_qc_report.items() if k != "revised_slide_plan"}
                qa_report["repair_rounds"] = repair_rounds_done
                outputs["qa"] = qa_report
                await _emit(emit_cb, "log", {"step": "code_qc", "message": code_qc_report["summary"]})

            total_built = len(normalized.get("slides") or [])
            streamed_prev = _live_state.get("prev") or {}
            for idx, s in enumerate(normalized.get("slides") or []):
                _check_cancel(cancel_event)
                slide_sk = resolve_skills_for_slide(
                    str(s.get("layout") or "agenda"),
                    skill_assignments=skill_assignments,
                    skills_dir=skills_dir,
                    user_skills_dir=user_skills_dir,
                )
                slide_summary = _summarize_slide_for_live_log(s, idx, total_built)
                prev_emitted = streamed_prev.get(idx)
                # Tránh phát lại hàng loạt slide đã lên live realtime nếu nội dung không đổi sau QC
                should_emit_live = (
                    not streamed_prev
                    or prev_emitted is None
                    or prev_emitted.get("layout") != s.get("layout")
                    or prev_emitted.get("title") != s.get("title")
                    or prev_emitted.get("conclusion") != s.get("conclusion")
                    or prev_emitted.get("variant") != s.get("variant")
                )
                if should_emit_live:
                    await _emit(
                        emit_cb,
                        "slide_progress",
                        {
                            "step": "designer",
                            "slide_index": idx,
                            "total_slides": total_built,
                            "slide": s,
                            "edited": bool(s.get("edited", True)),
                            "skill_id": slide_sk["content_skill_id"],
                            "skill_label": slide_sk["display_label"],
                            "summary": slide_summary,
                        },
                    )
                    await asyncio.sleep(max(0.0, float(slide_progress_delay or 0.0)))
                await _emit(
                    emit_cb,
                    "log",
                    {
                        "step": "designer",
                        "message": f"[LIVE] {slide_summary} · Kỹ năng: {slide_sk['display_label']}",
                    },
                )
                log_ai_event(
                    feature=feature_key,
                    step=f"slide_{idx + 1}/{total_built}",
                    model=res.model,
                    status="ok",
                    summary=f"{slide_summary} · Kỹ năng: {slide_sk['display_label']}",
                    api_key=client.api_key,
                    proxy_url=client.proxy_url,
                    extra_headers=client.extra_headers,
                )

            diff_items = compute_plan_diff(before_plan, normalized)
            slide_plan = normalized
            outputs["designer"] = res.content
            outputs["designer_json"] = normalized
            outputs["slide_plan"] = normalized

            step_logs.append(
                {
                    "step": step,
                    "label": step_label,
                    "status": "completed",
                    "latency_ms": res.latency_ms,
                    "usage": res.usage,
                    "slides_count": len(normalized.get("slides") or []),
                    "diff": diff_items,
                    "timestamp": _utc_now_iso(),
                }
            )
            await _emit(emit_cb, "diff", {"step": "designer", "changes": diff_items})
            await _emit(
                emit_cb,
                "step_completed",
                {
                    "step": step,
                    "label": step_label,
                    "latency_ms": res.latency_ms,
                    "usage": res.usage,
                    "slide_plan": normalized,
                },
            )

        elif step == "qa":
            try:
                parsed_qa = extract_json_object(res.content, step="qa")
            except PipelineParseError:
                await _emit(emit_cb, "log", {"step": "qa", "message": "AI QA trả về không đúng JSON — giữ deck và dùng kết quả QC bằng code."})
                parsed_qa = {
                    "passed": bool(code_qc_report and code_qc_report["passed"]),
                    "score": code_qc_report["score"] if code_qc_report else 0,
                    "summary": "AI QA không trả JSON hợp lệ; chỉ dùng QC bằng code.",
                }
            before_plan = copy.deepcopy(slide_plan)
            revised = parsed_qa.get("revised_slide_plan")
            if isinstance(revised, dict) and isinstance(revised.get("slides"), list) and revised["slides"]:
                norm_revised = normalize_slide_plan(
                    revised,
                    default_title=(slide_plan or {}).get("title") or title or tpl["name"],
                    default_theme=resolved_theme,
                    creativity=creativity_level,
                )
                if is_edit_mode and existing_slide_plan is not None:
                    norm_revised = merge_selected_slides_only(
                        existing_slide_plan,
                        norm_revised,
                        selected_indices,
                        ai_permission=ai_permission,
                        edit_regions=edit_regions,
                        deck_locks=norm_locks,
                        target_total=prompt_target_total,
                    )
                    if not norm_locks.get("lock_colors"):
                        norm_revised["theme"] = resolved_theme

                total_qa = len(norm_revised.get("slides") or [])
                for idx, s in enumerate(norm_revised.get("slides") or []):
                    _check_cancel(cancel_event)
                    slide_sk = resolve_skills_for_slide(
                        str(s.get("layout") or "agenda"),
                        skill_assignments=skill_assignments,
                        skills_dir=skills_dir,
                        user_skills_dir=user_skills_dir,
                    )
                    qa_skill_lbl = f"{skill_display} · {slide_sk['content_skill_label']}"
                    slide_summary = _summarize_slide_for_live_log(s, idx, total_qa)
                    await _emit(
                        emit_cb,
                        "slide_progress",
                        {
                            "step": "qa",
                            "slide_index": idx,
                            "total_slides": total_qa,
                            "slide": s,
                            "edited": bool(s.get("edited", True)),
                            "skill_id": skill.id,
                            "skill_label": qa_skill_lbl,
                            "summary": slide_summary,
                        },
                    )
                    await _emit(
                        emit_cb,
                        "log",
                        {
                            "step": "qa",
                            "message": f"[QA] {slide_summary} · Kỹ năng: {qa_skill_lbl}",
                        },
                    )
                    await asyncio.sleep(max(0.0, float(slide_progress_delay or 0.0)))

                slide_plan = norm_revised
                outputs["slide_plan"] = norm_revised

            diff_items = compute_plan_diff(before_plan, slide_plan)
            qa_report = {
                "engine": "ai_qa",
                "passed": bool(parsed_qa.get("passed", True)),
                "score": int(parsed_qa.get("score", 90))
                if isinstance(parsed_qa.get("score"), (int, float))
                else 90,
                "summary": str(parsed_qa.get("summary") or "Hoàn tất kiểm định QA.").strip(),
                "issues": parsed_qa.get("issues") if isinstance(parsed_qa.get("issues"), list) else [],
                "checklist": parsed_qa.get("checklist") if isinstance(parsed_qa.get("checklist"), list) else [],
                "code_qc_score": code_qc_report["score"] if code_qc_report else None,
            }
            outputs["qa"] = qa_report

            step_logs.append(
                {
                    "step": step,
                    "label": step_label,
                    "status": "completed",
                    "latency_ms": res.latency_ms,
                    "usage": res.usage,
                    "qa_score": qa_report["score"],
                    "issues_count": len(qa_report["issues"]),
                    "diff": diff_items,
                    "timestamp": _utc_now_iso(),
                }
            )
            await _emit(emit_cb, "diff", {"step": "qa", "changes": diff_items})
            await _emit(
                emit_cb,
                "step_completed",
                {
                    "step": step,
                    "label": step_label,
                    "latency_ms": res.latency_ms,
                    "usage": res.usage,
                    "qa": qa_report,
                    "slide_plan": slide_plan,
                },
            )

    # --- Vòng tự phản biện + phản hồi hình học thực tế (cầu nối sáng tạo Qwen):
    # app biên dịch scene thật (0 token), chấm cả nội dung lẫn hình học/thẩm mỹ;
    # chỉ slide yếu mới gọi AI viết lại đúng slide đó kèm bản đồ scene để Qwen "nhìn thấy" bố cục.
    critique_rounds: list[dict[str, Any]] = []
    if isinstance(slide_plan, dict) and slide_plan.get("slides") and "designer" in requested_steps and opt_mode != "economy":
        from app.graphics import compile_scene as _compile_scene_qc
        _domain = detect_domain((brief.get("topic") or "") + " " + combined_user_prompt)
        _rounds_cap = MAX_CRITIQUE_ROUNDS
        for _round in range(1, _rounds_cap + 1):
            _slides_cur = slide_plan.get("slides") or []
            _scenes_cur = [
                _compile_scene_qc(s, resolved_theme, number=i + 1, total=len(_slides_cur))
                for i, s in enumerate(_slides_cur)
            ]
            _verdicts = score_deck(slide_plan, brief)
            for _v, _sc in zip(_verdicts, _scenes_cur):
                _sc_issues = (_sc.get("qc") or {}).get("issues") or []
                _aes_score = int((_sc.get("aesthetic") or {}).get("score", 100))
                if _sc_issues:
                    _v["issues"].append("hình học scene: " + "; ".join(_sc_issues[:2]))
                    _v["score"] = max(0, _v["score"] - min(18, 6 * len(_sc_issues)))
                elif _aes_score < 78:
                    _v["issues"].append(f"thẩm mỹ scene thấp ({_aes_score}/100)")
                    _v["score"] = max(0, _v["score"] - 8)
                _v["weak"] = bool(_v.get("hard_issues")) or _v["score"] < 75
            _weak = [v for v in _verdicts if v["weak"]
                     and (not is_edit_mode or v["index"] in selected_indices)]
            _scores = ", ".join(f"S{v['index'] + 1}:{v['score']}" for v in _verdicts)
            await _emit(emit_cb, "log", {"step": "self_critique",
                        "message": f"Chấm từng slide + hình học vòng {_round}: {_scores}"
                                   + (f" — {len(_weak)} slide yếu cần tinh chỉnh." if _weak else " — đạt, không gọi AI sửa.")})
            log_ai_event(feature=feature_key, step=f"self_critique_r{_round}", model=model,
                         status="ok", summary=f"Điểm từng slide vòng {_round}: {_scores}",
                         api_key=client.api_key, proxy_url=client.proxy_url,
                         extra_headers=client.extra_headers)
            critique_rounds.append({"round": _round, "scores": _verdicts,
                                    "repaired": []})
            if not _weak:
                break
            _brief_now = verify_deck_brief(slide_plan, brief)
            _must_missing = [m for m in _brief_now.get("missing", [])
                             if m.startswith("Bắt buộc")]
            _improved_any = False
            for _v in _weak:
                _check_cancel(cancel_event)
                _idx = _v["index"]
                _slides_now = slide_plan.get("slides") or []
                if _idx >= len(_slides_now):
                    continue
                _neighbors = [str(_slides_now[j].get("title") or "")
                              for j in (_idx - 1, _idx + 1) if 0 <= j < len(_slides_now)]
                _scene_fb = scene_feedback_for_model(
                    [_slides_now[_idx]],
                    [_scenes_cur[_idx]] if _idx < len(_scenes_cur) else None,
                )
                _prompt = build_slide_repair_prompt(
                    slide=_slides_now[_idx], verdict=_v, brief_text=brief_text,
                    domain=_domain, neighbor_titles=_neighbors,
                    source_excerpt=source_block if prepared_reference_text else "",
                    facts=extract_atomic_facts(source_block) if prepared_reference_text else None,
                    must_missing=_must_missing,
                    scene_feedback=_scene_fb)
                try:
                    _est = tracker.check_before_call(
                        f"critique_r{_round}", _prompt,
                        max_output_tokens=compute_artifact_max_tokens(
                            "repair", count=1, user_cap=effective_max_tokens,
                            reasoning_effort=client.reasoning_effort))
                    _res = await client.chat_completion(
                        messages=[{"role": "system", "content": "Bạn viết lại đúng một slide theo schema chặt và phản hồi hình học. Chỉ trả JSON."},
                                  {"role": "user", "content": _prompt}],
                        model=model, temperature=0.15,
                        max_tokens=compute_artifact_max_tokens(
                            "repair", count=1, user_cap=effective_max_tokens,
                            reasoning_effort=client.reasoning_effort),
                        response_format={"type": "json_object"},
                        budget_guard=tracker.make_guard(f"critique_r{_round}"),
                        cancel_event=cancel_event, log_feature=feature_key,
                        log_step=f"critique_r{_round}")
                except Exception as _err:  # giữ deck gốc, không mất việc vì vòng sửa
                    await _emit(emit_cb, "log", {"step": "self_critique",
                                "message": f"Slide {_idx + 1} vòng {_round}: không sửa được ({type(_err).__name__}), giữ bản gốc."})
                    continue
                tracker.record_call(step=f"critique_r{_round}", model=_res.model,
                                    usage=_res.usage, latency_ms=_res.latency_ms,
                                    estimated_prompt_tokens=_est)
                try:
                    _parsed = extract_json_object(_res.content, step="self_critique")
                    if isinstance(_parsed.get("patch"), dict):
                        _merged = copy.deepcopy(_slides_now[_idx])
                        _merged.update(_parsed["patch"])  # JSON Patch: chỉ field lỗi
                        _cand_raw = _merged
                    else:
                        _cand_raw = _parsed.get("slide") if isinstance(_parsed.get("slide"), dict) else _parsed
                    _cand = normalize_slide(_cand_raw, _idx)
                    for _slot in ("archetype", "density", "accent_role", "evidence_ids"):
                        if isinstance(_cand_raw, dict) and _cand_raw.get(_slot):
                            _cand[_slot] = _cand_raw[_slot]
                    _cand, _ = apply_template_first_single(
                        _cand, index=_idx, total=len(_slides_now),
                        prev_layouts=[str(x.get("layout") or "") for x in _slides_now[:_idx]],
                    )
                except Exception:
                    await _emit(emit_cb, "log", {"step": "self_critique",
                                "message": f"Slide {_idx + 1} vòng {_round}: ứng viên không đúng schema, giữ bản gốc."})
                    continue
                _payload_keys = ("code", "code_block", "graphic_spec", "rows", "table", "chart", "kpis", "vision_boxes")
                if any(_slides_now[_idx].get(k) and not _cand.get(k) for k in _payload_keys):
                    await _emit(emit_cb, "log", {"step": "self_critique",
                                "message": f"Slide {_idx + 1}: ứng viên làm mất dữ liệu hình chính, giữ bản gốc."})
                    continue
                _cand_verdict = score_slide(_cand, brief=brief,
                                            deck_slides=_slides_now, index=_idx)
                _cand_sc = _compile_scene_qc(_cand, resolved_theme, number=_idx + 1, total=len(_slides_now))
                _cand_sc_issues = (_cand_sc.get("qc") or {}).get("issues") or []
                if _cand_sc_issues:
                    _cand_verdict["issues"].append("hình học scene: " + "; ".join(_cand_sc_issues[:2]))
                    _cand_verdict["score"] = max(0, _cand_verdict["score"] - min(18, 6 * len(_cand_sc_issues)))
                if candidate_is_better(_v, _cand_verdict):
                    if "original_slide_index" in _slides_now[_idx]:
                        _cand["original_slide_index"] = _slides_now[_idx]["original_slide_index"]
                    _cand["edited"] = True
                    _slides_now[_idx] = _cand
                    _improved_any = True
                    critique_rounds[-1]["repaired"].append(
                        {"index": _idx, "before": _v["score"], "after": _cand_verdict["score"]})
                    await _emit(emit_cb, "log", {"step": "self_critique",
                                "message": f"Slide {_idx + 1} vòng {_round}: {_v['score']} → {_cand_verdict['score']} điểm, đã nhận bản viết lại."})
                    await _emit(emit_cb, "slide_progress",
                                {"step": "self_critique", "slide_index": _idx,
                                 "total_slides": len(_slides_now), "slide": _cand,
                                 "edited": True, "summary": _summarize_slide_for_live_log(_cand, _idx, len(_slides_now))})
                else:
                    await _emit(emit_cb, "log", {"step": "self_critique",
                                "message": f"Slide {_idx + 1} vòng {_round}: ứng viên {_cand_verdict['score']} điểm không hơn bản gốc {_v['score']}, giữ bản gốc."})
            if not _improved_any:
                break
        outputs["slide_plan"] = slide_plan

    if isinstance(slide_plan, dict) and slide_plan.get("slides"):
        evidence_issues = apply_evidence_guard(
            slide_plan, references=references, mode=mode,
            user_texts=[title, objective, audience, free_text, combined_user_prompt, edit_instructions],
            trusted_plan=existing_slide_plan if is_edit_mode else None,
        )
        outputs["slide_plan"] = slide_plan
        repair_actions = repair_deck_brief(slide_plan, brief)
        brief_check = verify_deck_brief(slide_plan, brief)
        brief_check["repair_actions"] = repair_actions
        if isinstance(qa_report, dict):
            qa_report["brief_check"] = brief_check
            qa_report["self_critique"] = critique_rounds
            qa_report["slide_scores"] = score_deck(slide_plan, brief)
            qa_report["claim_evidence"] = build_claim_evidence_graph(
                slide_plan, extract_atomic_facts(source_block) if prepared_reference_text else [])
        else:
            qa_report = {"engine": "brief_check", "brief_check": brief_check,
                         "passed": brief_check["passed"], "score": brief_check["score"],
                         "summary": "Đối chiếu brief: " + ("đạt" if brief_check["passed"]
                                     else "; ".join(brief_check["missing"][:4])),
                         "issues": [], "checklist": brief_check["checks"]}
        await _emit(emit_cb, "log", {"step": "brief_check",
                    "message": f"Đối chiếu brief {brief_check['score']}/100"
                               + ("" if brief_check["passed"] else " — thiếu: " + "; ".join(brief_check["missing"][:4]))})
        qa_report = merge_reports(qa_report, code_qc_report, evidence_issues)
        for item in evidence_issues:
            await _emit(emit_cb, "log", {"step": "evidence_guard", "message": item["message"]})
    final_slides = (slide_plan.get("slides") or []) if isinstance(slide_plan, dict) else []
    if not final_slides:
        raise PipelineParseError(
            "pipeline",
            "Pipeline kết thúc nhưng bộ slide rỗng (0 slide). Không thể báo hoàn tất khi chưa có slide hiển thị.",
            raw_snippet="",
        )

    final_diff = compute_plan_diff(before_initial_plan, slide_plan) if is_edit_mode else []
    return {
        "ok": True,
        "awaiting_outline_approval": False,
        "mode": "edit_pptx" if is_edit_mode else mode,
        "optimization_mode": opt_mode,
        "creativity_level": crea["id"],
        "user_prompt": combined_user_prompt,
        "token_strategy": token_strategy,
        "skill_assignments": dict(skill_assignments or {}),
        "selected_slide_indices": selected_indices,
        "chunking": chunk_report.to_dict(include_chunks=False),
        "chunk_cache_hits": chunk_cache_hits,
        "steps": step_logs,
        "outputs": {
            "planner": outputs.get("planner", ""),
            "analyst": outputs.get("analyst", ""),
            "writer": outputs.get("writer", ""),
        },
        "before_plan": before_initial_plan,
        "slide_plan": slide_plan,
        "diff": final_diff,
        "qa": qa_report,
        "usage": tracker.to_summary(),
    }


@dataclass
class PipelineJob:
    """Theo dõi trạng thái 1 lượt chạy nền (dùng cho test/worker độc lập UI)."""

    id: str
    status: str = "queued"
    created_at: str = field(default_factory=_utc_now_iso)
    updated_at: str = field(default_factory=_utc_now_iso)
    events: list[dict[str, Any]] = field(default_factory=list)
    result: Optional[dict[str, Any]] = None
    error: Optional[dict[str, Any]] = None
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    task: Optional[asyncio.Task[Any]] = None
    _done: bool = False

    def snapshot(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "events_count": len(self.events),
            "result": self.result,
            "error": self.error,
        }


class JobManager:
    """Quản lý tác vụ chạy nền không phụ thuộc web/FastAPI (dùng cho core + desktop worker)."""

    def __init__(self, max_jobs: int = 30) -> None:
        self._jobs: dict[str, PipelineJob] = {}
        self._max_jobs = max_jobs

    def get_job(self, job_id: str) -> Optional[PipelineJob]:
        return self._jobs.get(job_id)

    async def _publish(self, job: PipelineJob, event_type: str, data: dict[str, Any]) -> None:
        evt = {
            "id": len(job.events) + 1,
            "event": event_type,
            "data": data,
            "timestamp": _utc_now_iso(),
        }
        job.events.append(evt)
        job.updated_at = evt["timestamp"]

    def start_job(
        self,
        runner: Callable[[asyncio.Event, EventCallback], Awaitable[dict[str, Any]]],
    ) -> PipelineJob:
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        job = PipelineJob(id=job_id, status="running")
        self._jobs[job_id] = job

        async def _emit_cb(event_type: str, data: dict[str, Any]) -> None:
            await self._publish(job, event_type, data)

        async def _driver() -> None:
            await self._publish(
                job, "job_started", {"job_id": job.id, "status": "running", "timestamp": _utc_now_iso()}
            )
            try:
                result = await runner(job.cancel_event, _emit_cb)
                if job.cancel_event.is_set():
                    job.status = "cancelled"
                    await self._publish(
                        job, "job_cancelled", {"job_id": job.id, "message": "Đã dừng tác vụ theo yêu cầu người dùng."}
                    )
                else:
                    job.status = "completed"
                    job.result = result
                    await self._publish(
                        job, "job_completed", {"job_id": job.id, "status": "completed", "result": result}
                    )
            except (PipelineCancelledError, asyncio.CancelledError):
                job.status = "cancelled"
                await self._publish(
                    job, "job_cancelled", {"job_id": job.id, "message": "Đã dừng tác vụ theo yêu cầu người dùng."}
                )
            except BudgetExceededError as err:
                job.status = "budget_stopped"
                job.error = err.to_dict()
                await self._publish(job, "budget_exceeded", {"job_id": job.id, "error": job.error})
            except AIClientError as err:
                job.status = "error"
                job.error = err.to_dict()
                await self._publish(job, "job_error", {"job_id": job.id, "error": job.error})
            except PipelineParseError as err:
                job.status = "error"
                job.error = {
                    "code": "INVALID_PIPELINE_JSON",
                    "step": err.step,
                    "message": err.message,
                    "hint": "Thử chạy lại bước này hoặc giảm temperature (0.1–0.2).",
                    "snippet": err.raw_snippet,
                }
                await self._publish(job, "job_error", {"job_id": job.id, "error": job.error})
            except Exception as exc:
                job.status = "error"
                job.error = {"code": "PIPELINE_ERROR", "message": str(exc)}
                await self._publish(job, "job_error", {"job_id": job.id, "error": job.error})
            finally:
                job._done = True

        job.task = asyncio.create_task(_driver())
        return job

    async def cancel_job(self, job_id: str) -> Optional[dict[str, Any]]:
        job = self._jobs.get(job_id)
        if job is None:
            return None
        if job._done:
            return job.snapshot()
        job.cancel_event.set()
        job.status = "cancelled"
        if job.task is not None and not job.task.done():
            job.task.cancel()
            try:
                await job.task
            except asyncio.CancelledError:
                pass
        return job.snapshot()
