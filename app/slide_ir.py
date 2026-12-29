"""Slide IR chuẩn hóa phiên bản 2.0 (version, slide_id/element_id ổn định, citations, locks, overflow_policy, diff Accept/Reject) — SPEC 14."""

from __future__ import annotations

import copy
import hashlib
import re
import uuid
from typing import Any, Optional

from app.design_system import resolve_archetype_and_layout, validate_variant

SLIDE_IR_VERSION = "2.0"

VALID_OVERFLOW_POLICIES = ("auto_shrink", "expand_safe", "warn", "strict")

# 4 mức quyền sửa chuẩn theo Guide GPT + Gemini (SPEC 14) + alias tương thích ngược
PERMISSION_LEVELS: dict[str, dict[str, Any]] = {
    "text_only": {
        "id": "text_only",
        "label": "Chỉ sửa chữ",
        "rank": 1,
        "can_edit_text": True,
        "can_edit_data": False,
        "can_edit_layout": False,
        "can_redesign": False,
    },
    "content": {
        "id": "content",
        "label": "Nội dung & Số liệu",
        "rank": 2,
        "can_edit_text": True,
        "can_edit_data": True,
        "can_edit_layout": False,
        "can_redesign": False,
    },
    "layout": {
        "id": "layout",
        "label": "Nội dung + Bố cục",
        "rank": 3,
        "can_edit_text": True,
        "can_edit_data": True,
        "can_edit_layout": True,
        "can_redesign": False,
    },
    "redesign": {
        "id": "redesign",
        "label": "Thiết kế lại",
        "rank": 4,
        "can_edit_text": True,
        "can_edit_data": True,
        "can_edit_layout": True,
        "can_redesign": True,
    },
}

_PERMISSION_ALIASES = {
    "text_and_layout": "layout",
    "full": "redesign",
}

DEFAULT_DECK_LOCKS: dict[str, Any] = {
    "lock_logo": True,
    "lock_footer": False,
    "lock_header": False,
    "lock_colors": False,
    "lock_master": True,
    "locked_slide_indices": [],
}


def normalize_permission(permission: str) -> str:
    raw = (permission or "layout").strip().lower()
    raw = _PERMISSION_ALIASES.get(raw, raw)
    return raw if raw in PERMISSION_LEVELS else "layout"


def normalize_locks(locks: Optional[dict[str, Any]]) -> dict[str, Any]:
    base = copy.deepcopy(DEFAULT_DECK_LOCKS)
    if not isinstance(locks, dict):
        return base
    for k in ("lock_logo", "lock_footer", "lock_header", "lock_colors", "lock_master"):
        if k in locks:
            base[k] = bool(locks[k])
    raw_idx = locks.get("locked_slide_indices")
    if isinstance(raw_idx, list):
        clean_idx: list[int] = []
        for x in raw_idx:
            try:
                clean_idx.append(int(x))
            except (TypeError, ValueError):
                continue
        base["locked_slide_indices"] = sorted(set(i for i in clean_idx if i >= 0))
    return base


def parse_slide_scope(scope_expr: str, total_slides: int, *, locked_indices: Optional[list[int]] = None) -> list[int]:
    """
    Phân tích chuỗi chọn phạm vi slide (1-based thân thiện người dùng):
    - `"all"` / `""` -> toàn bộ slide
    - `"2"` -> `[1]`
    - `"1,3-5"` -> `[0, 2, 3, 4]`
    Tự động loại bỏ các slide bị khóa (`locked_indices`, vd mẫu không sửa).
    """
    if total_slides <= 0:
        return []
    locked_set = set(locked_indices or [])
    expr = (scope_expr or "").strip().lower()
    if not expr or expr in ("all", "toàn bộ", "*"):
        indices = list(range(total_slides))
    else:
        found: set[int] = set()
        for part in re.split(r"[,;\s]+", expr):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                bounds = part.split("-", 1)
                try:
                    a = max(1, int(bounds[0].strip()))
                    b = min(total_slides, int(bounds[1].strip()))
                    if a <= b:
                        for n in range(a, b + 1):
                            found.add(n - 1)
                except ValueError:
                    continue
            else:
                try:
                    n = int(part)
                    if 1 <= n <= total_slides:
                        found.add(n - 1)
                except ValueError:
                    continue
        indices = sorted(found)
    return [i for i in indices if i not in locked_set]


def _stable_id(prefix: str, seed: str) -> str:
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}_{digest}"


def upgrade_slide_to_ir(
    slide: dict[str, Any],
    index: int = 0,
    *,
    theme: Optional[dict[str, Any]] = None,
    creativity: str = "balanced",
) -> dict[str, Any]:
    """
    Gắn đầy đủ siêu dữ liệu Slide IR v2.0 lên một slide (tương thích ngược 100% với slide plan cũ):
    - `ir_version`, `slide_id` ổn định, `archetype`, `variant` (đã qua kiểm định)
    - `element_id` cho KPI / risk / step / milestone / table / chart / code_block
    - `citations` chuẩn truy ngược nguồn
    - `locks` (khóa đối tượng cấp slide) và `overflow_policy`
    """
    s = copy.deepcopy(slide) if isinstance(slide, dict) else {}
    raw_layout = str(s.get("layout") or s.get("archetype") or ("cover" if index == 0 else "agenda"))
    arch_id, canonical_layout = resolve_archetype_and_layout(raw_layout)
    s["layout"] = canonical_layout
    s["archetype"] = arch_id
    s["ir_version"] = SLIDE_IR_VERSION

    if not s.get("slide_id"):
        seed = f"{index}:{s.get('original_slide_index', index)}:{s.get('title', '')[:40]}"
        s["slide_id"] = _stable_id("sld", seed)

    # Kiểm định variant trong hệ thiết kế
    v_res = validate_variant(arch_id, s.get("variant"), theme=theme, creativity=creativity)
    s["variant"] = v_res["variant"]
    if v_res["fallback"]:
        s["variant_validation_note"] = v_res["reason"]

    # Gán element_id ổn định cho các thành phần con
    sid = s["slide_id"]
    for idx_k, kpi in enumerate(s.get("kpis") or []):
        if isinstance(kpi, dict) and not kpi.get("element_id"):
            kpi["element_id"] = _stable_id("el_kpi", f"{sid}:{idx_k}:{kpi.get('label', '')}")
    for idx_r, r in enumerate(s.get("risks") or []):
        if isinstance(r, dict) and not r.get("element_id"):
            r["element_id"] = _stable_id("el_rsk", f"{sid}:{idx_r}:{r.get('risk', '')[:30]}")
    for idx_st, st in enumerate(s.get("steps") or []):
        if isinstance(st, dict) and not st.get("element_id"):
            st["element_id"] = _stable_id("el_stp", f"{sid}:{idx_st}:{st.get('title', '')}")
    for idx_ms, ms in enumerate(s.get("milestones") or []):
        if isinstance(ms, dict) and not ms.get("element_id"):
            ms["element_id"] = _stable_id("el_ms", f"{sid}:{idx_ms}:{ms.get('title', '')}")
    if isinstance(s.get("table"), dict) and not s["table"].get("element_id"):
        s["table"]["element_id"] = _stable_id("el_tbl", f"{sid}:table")
    if isinstance(s.get("chart"), dict) and not s["chart"].get("element_id"):
        s["chart"]["element_id"] = _stable_id("el_cht", f"{sid}:chart")
    if isinstance(s.get("code_block"), dict) and not s["code_block"].get("element_id"):
        s["code_block"]["element_id"] = _stable_id("el_cod", f"{sid}:code")
    if isinstance(s.get("diagram"), dict) and not s["diagram"].get("element_id"):
        s["diagram"]["element_id"] = _stable_id("el_dgm", f"{sid}:diagram")
    for idx_m, meas in enumerate(s.get("measurements") or []):
        if isinstance(meas, dict) and not meas.get("element_id"):
            meas["element_id"] = _stable_id("el_msr", f"{sid}:{idx_m}:{meas.get('name', '')}")
    for idx_t, tol in enumerate(s.get("tolerances") or []):
        if isinstance(tol, dict) and not tol.get("element_id"):
            tol["element_id"] = _stable_id("el_tol", f"{sid}:{idx_t}:{tol.get('feature', '')}")
    for idx_c, co in enumerate(s.get("callouts") or []):
        if isinstance(co, dict) and not co.get("element_id"):
            co["element_id"] = _stable_id("el_cal", f"{sid}:{idx_c}:{co.get('part', '')}")
    for idx_f, fm in enumerate(s.get("fmea_items") or []):
        if isinstance(fm, dict) and not fm.get("element_id"):
            fm["element_id"] = _stable_id("el_fma", f"{sid}:{idx_f}:{fm.get('failure', '')[:30]}")
    for idx_sg, sg in enumerate(s.get("spec_groups") or []):
        if isinstance(sg, dict) and not sg.get("element_id"):
            sg["element_id"] = _stable_id("el_spc", f"{sid}:{idx_sg}:{sg.get('group', '')}")

    # Chuẩn hóa citations truy ngược
    raw_cits = s.get("citations")
    citations: list[dict[str, str]] = []
    if isinstance(raw_cits, list):
        for c in raw_cits:
            if isinstance(c, dict):
                citations.append(
                    {
                        "source_id": str(c.get("source_id") or "").strip(),
                        "source_name": str(c.get("source_name") or c.get("source") or "").strip(),
                        "locator": str(c.get("locator") or "").strip(),
                        "claim_type": str(c.get("claim_type") or "fact").strip(),  # fact | estimate | forecast | assumption
                        "assumption_tag": bool(c.get("assumption_tag")) or str(c.get("claim_type") or "").strip() == "assumption",
                    }
                )
            elif isinstance(c, str) and c.strip():
                citations.append({"source_id": "", "source_name": c.strip(), "locator": "", "claim_type": "fact"})
    if not citations and s.get("source"):
        src_str = str(s["source"]).strip()
        upper_src = src_str.upper()
        is_assump = ("[ASSUMPTION]" in upper_src) or ("[GIẢ ĐỊNH]" in upper_src) or ("[GIA DINH]" in upper_src)
        citations.append(
            {
                "source_id": "",
                "source_name": src_str,
                "locator": "",
                "claim_type": "assumption" if is_assump else "fact",
                "assumption_tag": is_assump,
            }
        )
    s["citations"] = citations

    # Khóa đối tượng cấp slide & chính sách tràn chữ
    raw_locks = s.get("locks")
    if not isinstance(raw_locks, dict):
        s["locks"] = {"locked": False, "locked_elements": []}
    else:
        s["locks"] = {
            "locked": bool(raw_locks.get("locked", False)),
            "locked_elements": list(raw_locks.get("locked_elements") or []),
        }

    policy = str(s.get("overflow_policy") or "auto_shrink").strip().lower()
    s["overflow_policy"] = policy if policy in VALID_OVERFLOW_POLICIES else "auto_shrink"
    return s


def upgrade_plan_to_ir(
    plan: dict[str, Any],
    *,
    creativity: str = "balanced",
    deck_locks: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Chuẩn hóa toàn bộ Slide Plan lên Slide IR v2.0."""
    out = copy.deepcopy(plan) if isinstance(plan, dict) else {"title": "Báo cáo", "slides": []}
    out["ir_version"] = SLIDE_IR_VERSION
    if not out.get("deck_id"):
        out["deck_id"] = f"deck_{uuid.uuid4().hex[:10]}"
    out["locks"] = normalize_locks(deck_locks if deck_locks is not None else out.get("locks"))
    theme = out.get("theme")
    raw_slides = out.get("slides") if isinstance(out.get("slides"), list) else []
    out["slides"] = [
        upgrade_slide_to_ir(s, idx, theme=theme, creativity=creativity)
        for idx, s in enumerate(raw_slides)
    ]
    return out


def apply_slide_diff_decisions(
    before_plan: dict[str, Any],
    proposed_plan: dict[str, Any],
    decisions: dict[int, str],
) -> dict[str, Any]:
    """
    Áp dụng quyết định Accept / Reject cho từng slide (SPEC 14 & 15):
    - `decisions`: map `{slide_index: "accept" | "reject"}` (mặc định chưa chọn = `"accept"`).
    - Slide `"reject"` giữ nguyên bản `before_plan`, slide `"accept"` lấy bản `proposed_plan`.
    """
    before_slides = copy.deepcopy((before_plan or {}).get("slides") or [])
    after_slides = copy.deepcopy((proposed_plan or {}).get("slides") or [])

    result_slides: list[dict[str, Any]] = []
    max_len = max(len(before_slides), len(after_slides))
    for idx in range(max_len):
        decision = str(decisions.get(idx, "accept")).strip().lower()
        if decision == "reject":
            if idx < len(before_slides):
                kept = copy.deepcopy(before_slides[idx])
                kept["edited"] = False
                kept["diff_decision"] = "rejected"
                result_slides.append(kept)
        else:
            if idx < len(after_slides):
                taken = copy.deepcopy(after_slides[idx])
                taken["diff_decision"] = "accepted"
                result_slides.append(taken)
            elif idx < len(before_slides):
                result_slides.append(copy.deepcopy(before_slides[idx]))

    merged = copy.deepcopy(proposed_plan or before_plan or {})
    merged["slides"] = result_slides
    return merged
