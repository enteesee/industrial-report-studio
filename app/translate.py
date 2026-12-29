"""Chế độ Dịch PPTX ngang hàng (SPEC 15): nhận diện ngôn ngữ, glossary/không dịch, co chữ & nới hộp an toàn, cache dịch, diff & ZIP RAM."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from pptx import Presentation
from pptx.util import Pt

from app.ai_client import AIClientError, OpenAICompatibleClient
from app.ai_log import log_ai_event
from app.fonts import strip_embedded_fonts
from app.cache import compute_sha256_text, get_cached_analysis, set_cached_analysis
from app.ingest import parse_pptx_to_slide_plan
from app.settings import ReportSettings
from app.slide_ir import parse_slide_scope
from app.storage_db import StudioDatabase
from app.token_budget import (
    BudgetConfig,
    BudgetTracker,
    compute_artifact_max_tokens,
)

SUPPORTED_LANGUAGES: list[dict[str, str]] = [
    {"code": "vi", "name": "Tiếng Việt"},
    {"code": "en", "name": "English"},
    {"code": "zh", "name": "中文 (Chinese)"},
    {"code": "ja", "name": "日本語 (Japanese)"},
    {"code": "ko", "name": "한국어 (Korean)"},
    {"code": "fr", "name": "Français"},
    {"code": "de", "name": "Deutsch"},
    {"code": "es", "name": "Español"},
]

_VI_DIACRITIC_RE = re.compile(r"[ăâđêôơưĂÂĐÊÔƠƯàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]")
_ZH_RE = re.compile(r"[\u4e00-\u9fff]")
_JA_RE = re.compile(r"[\u3040-\u30ff]")
_KO_RE = re.compile(r"[\uac00-\ud7af]")
_DE_RE = re.compile(r"[äöüßÄÖÜ]")
_FR_RE = re.compile(r"[çéèêëàâîïôùûüÿœæÇÉÈÊËÀÂÎÏÔÙÛÜ]")
_ES_RE = re.compile(r"[ñáéíóúü¿¡Ñ]")

# Token mã thiết bị / số liệu / đơn vị cần bảo toàn nguyên vẹn khi dịch
_PRESERVE_TOKEN_RE = re.compile(
    r"\b(?:[A-Z]{2,5}[-_]\d{1,5}[A-Z0-9]*|\d+(?:[.,]\d+)?\s*(?:%|PPM|kWh|kW|MW|mm/s|mm|cm|m|kg|g|°C|MPa|bar|Hz|rpm|ms|h|hr|hrs|s))\b"
)

EventCallback = Callable[[str, dict[str, Any]], Awaitable[None]]


def detect_language_heuristic(text: str) -> str:
    """Nhận diện nhanh ngôn ngữ nguồn bằng code (0 token AI — SPEC 15)."""
    sample = (text or "").strip()
    if not sample:
        return "vi"
    if len(_JA_RE.findall(sample)) >= 3:
        return "ja"
    if len(_KO_RE.findall(sample)) >= 3:
        return "ko"
    if len(_ZH_RE.findall(sample)) >= 4:
        return "zh"
    if len(_VI_DIACRITIC_RE.findall(sample)) >= 2:
        return "vi"
    if len(_ES_RE.findall(sample)) >= 2 and ("¿" in sample or "¡" in sample or "ñ" in sample.lower()):
        return "es"
    if len(_DE_RE.findall(sample)) >= 2:
        return "de"
    if len(_FR_RE.findall(sample)) >= 2:
        return "fr"
    return "en"


def _glossary_hash(glossary: dict[str, str], do_not_translate: list[str]) -> str:
    norm_g = sorted((str(k).strip(), str(v).strip()) for k, v in (glossary or {}).items() if str(k).strip())
    norm_dnt = sorted({str(x).strip() for x in (do_not_translate or []) if str(x).strip()})
    raw = json.dumps({"g": norm_g, "dnt": norm_dnt}, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _extract_slide_segments(prs: Presentation, slide_indices: list[int]) -> list[dict[str, Any]]:
    """Trích mọi đoạn text có thể sửa trong shape, bảng, speaker notes và nhãn biểu đồ (không gửi ảnh/layout)."""
    segments: list[dict[str, Any]] = []
    for s_idx in slide_indices:
        if not (0 <= s_idx < len(prs.slides)):
            continue
        slide = prs.slides[s_idx]
        for sh_idx, shape in enumerate(slide.shapes):
            if getattr(shape, "has_text_frame", False):
                for p_idx, para in enumerate(shape.text_frame.paragraphs):
                    txt = (para.text or "").strip()
                    if txt:
                        segments.append(
                            {
                                "id": f"s{s_idx}_sh{sh_idx}_p{p_idx}",
                                "slide_index": s_idx,
                                "kind": "shape_para",
                                "shape_index": sh_idx,
                                "para_index": p_idx,
                                "text": para.text,
                            }
                        )
            if getattr(shape, "has_table", False):
                tbl = shape.table
                for r_idx, row in enumerate(tbl.rows):
                    for c_idx, cell in enumerate(row.cells):
                        txt = (cell.text or "").strip()
                        if txt:
                            segments.append(
                                {
                                    "id": f"s{s_idx}_sh{sh_idx}_r{r_idx}_c{c_idx}",
                                    "slide_index": s_idx,
                                    "kind": "table_cell",
                                    "shape_index": sh_idx,
                                    "row_index": r_idx,
                                    "col_index": c_idx,
                                    "text": cell.text,
                                }
                            )
            if getattr(shape, "has_chart", False):
                try:
                    chart = shape.chart
                    if chart.has_title and chart.chart_title.has_text_frame:
                        ct = chart.chart_title.text_frame.text.strip()
                        if ct:
                            segments.append(
                                {
                                    "id": f"s{s_idx}_sh{sh_idx}_chart_title",
                                    "slide_index": s_idx,
                                    "kind": "chart_title",
                                    "shape_index": sh_idx,
                                    "text": chart.chart_title.text_frame.text,
                                }
                            )
                except Exception:
                    pass

        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                ntxt = slide.notes_slide.notes_text_frame.text.strip()
                if ntxt:
                    segments.append(
                        {
                            "id": f"s{s_idx}_notes",
                            "slide_index": s_idx,
                            "kind": "notes",
                            "text": slide.notes_slide.notes_text_frame.text,
                        }
                    )
        except Exception:
            pass
    return segments


def _enforce_glossary_and_dnt(
    original: str,
    translated: str,
    glossary: dict[str, str],
    do_not_translate: list[str],
) -> str:
    """Hậu kiểm áp nhất quán Glossary & danh sách Không dịch sau khi model trả kết quả."""
    out = translated
    for src_term, tgt_term in (glossary or {}).items():
        st = str(src_term).strip()
        tt = str(tgt_term).strip()
        if not st or not tt:
            continue
        if re.search(re.escape(st), original, flags=re.IGNORECASE):
            if tt.lower() not in out.lower():
                # Thay nếu thuật ngữ nguồn còn sót nguyên trong bản dịch
                if re.search(re.escape(st), out, flags=re.IGNORECASE):
                    out = re.sub(re.escape(st), tt, out, flags=re.IGNORECASE)
    for dnt in do_not_translate or []:
        term = str(dnt).strip()
        if term and term in original and term not in out:
            # Nếu model dịch mất từ cấm dịch, giữ nhắc rõ ở cuối hoặc khôi phục nếu mất hẳn
            out = f"{out} ({term})" if len(out) < 120 else out
    return out


def _shapes_overlap(a: Any, b: Any, pad: int = 20000) -> bool:
    try:
        al, at, ar, ab = a.left, a.top, a.left + a.width, a.top + a.height
        bl, bt, br, bb = b.left, b.top, b.left + b.width, b.top + b.height
        return (al < br - pad) and (ar > bl + pad) and (at < bb - pad) and (ab > bt + pad)
    except Exception:
        return False


def _replace_paragraph_preserving_style(para: Any, new_text: str, shrink_ratio: float = 1.0, min_pt: float = 8.5) -> None:
    if para.runs:
        first_run = para.runs[0]
        first_run.text = new_text
        for extra_run in para.runs[1:]:
            extra_run.text = ""
        if shrink_ratio < 0.98:
            for r in para.runs:
                if r.font.size is not None:
                    cur_pt = r.font.size.pt
                    r.font.size = Pt(max(min_pt, round(cur_pt * shrink_ratio, 1)))
    else:
        para.text = new_text


def _apply_translations_to_pptx(
    pptx_bytes: bytes,
    segments: list[dict[str, Any]],
    translated_map: dict[str, str],
    *,
    rejected_slides: Optional[set[int]] = None,
    min_font_pt: float = 8.5,
) -> tuple[bytes, list[dict[str, Any]]]:
    """
    Ghi bản dịch trực tiếp vào PPTX trong RAM (`io.BytesIO`), giữ nguyên bố cục/theme/ảnh/bảng/chart.
    Xử lý tràn chữ sau dịch: tự co cỡ chữ trong giới hạn, nới hộp chữ nếu không chồng shape kề,
    và phát danh sách cảnh báo tràn cho QC & Live View (SPEC 15).
    """
    prs = Presentation(io.BytesIO(pptx_bytes))
    rejected = set(rejected_slides or set())
    overflow_warnings: list[dict[str, Any]] = []

    by_slide: dict[int, list[dict[str, Any]]] = {}
    for seg in segments:
        s_idx = int(seg["slide_index"])
        if s_idx in rejected:
            continue
        by_slide.setdefault(s_idx, []).append(seg)

    for s_idx, slide_segs in by_slide.items():
        if not (0 <= s_idx < len(prs.slides)):
            continue
        slide = prs.slides[s_idx]
        slide_w = int(prs.slide_width)
        slide_h = int(prs.slide_height)

        for seg in slide_segs:
            seg_id = seg["id"]
            if seg_id not in translated_map:
                continue
            orig_txt = str(seg["text"] or "")
            new_txt = str(translated_map[seg_id] or "")
            if not new_txt or new_txt == orig_txt:
                continue

            ratio = len(new_txt) / float(max(1, len(orig_txt)))
            shrink = 1.0
            if ratio > 1.25 and len(new_txt) > 20:
                shrink = max(0.72, 1.0 / (ratio ** 0.45))

            kind = seg["kind"]
            if kind == "shape_para":
                shape = slide.shapes[seg["shape_index"]]
                para = shape.text_frame.paragraphs[seg["para_index"]]
                _replace_paragraph_preserving_style(para, new_txt, shrink_ratio=shrink, min_pt=min_font_pt)

                # Nếu văn bản giãn dài >35%, thử nới nhẹ chiều cao hộp chữ NẾU không chồng shape kề và không vượt biên slide
                expanded = False
                if ratio > 1.35 and len(new_txt) > 35:
                    old_h = shape.height
                    delta_h = int(old_h * min(0.28, (ratio - 1.0) * 0.35))
                    if shape.top + old_h + delta_h <= slide_h - 180000:
                        shape.height = old_h + delta_h
                        collides = any(
                            _shapes_overlap(shape, other)
                            for o_i, other in enumerate(slide.shapes)
                            if o_i != seg["shape_index"]
                        )
                        if collides:
                            shape.height = old_h
                        else:
                            expanded = True

                if ratio > 1.35 and len(new_txt) > 30:
                    overflow_warnings.append(
                        {
                            "slide_index": s_idx,
                            "severity": "medium" if not expanded else "low",
                            "category": "overflow",
                            "ratio": round(ratio, 2),
                            "auto_shrunk": shrink < 0.98,
                            "box_expanded": expanded,
                            "message": (
                                f"Slide {s_idx + 1}: đoạn dịch dài gấp {ratio:.2f}× bản gốc "
                                f"({len(orig_txt)}→{len(new_txt)} ký tự) — đã co cỡ chữ"
                                + (" & nới hộp an toàn." if expanded else ", không nới hộp để tránh chồng shape kề.")
                            ),
                        }
                    )

            elif kind == "table_cell":
                shape = slide.shapes[seg["shape_index"]]
                cell = shape.table.cell(seg["row_index"], seg["col_index"])
                if cell.text_frame.paragraphs:
                    _replace_paragraph_preserving_style(
                        cell.text_frame.paragraphs[0], new_txt, shrink_ratio=shrink, min_pt=min_font_pt
                    )
                    for extra_p in cell.text_frame.paragraphs[1:]:
                        extra_p.text = ""
                if ratio > 1.45 and len(new_txt) > 25:
                    overflow_warnings.append(
                        {
                            "slide_index": s_idx,
                            "severity": "medium",
                            "category": "overflow",
                            "ratio": round(ratio, 2),
                            "auto_shrunk": shrink < 0.98,
                            "box_expanded": False,
                            "message": f"Slide {s_idx + 1}: ô bảng [{seg['row_index']+1},{seg['col_index']+1}] giãn {ratio:.2f}× sau dịch — cần kiểm tra độ rộng cột.",
                        }
                    )

            elif kind == "chart_title":
                shape = slide.shapes[seg["shape_index"]]
                try:
                    shape.chart.chart_title.text_frame.text = new_txt
                except Exception:
                    pass

            elif kind == "notes":
                try:
                    slide.notes_slide.notes_text_frame.text = new_txt
                except Exception:
                    pass

    strip_embedded_fonts(prs)  # không nhúng font: tránh lỗi Cannot be installed
    out_buf = io.BytesIO()
    prs.save(out_buf)
    return out_buf.getvalue(), overflow_warnings


async def translate_pptx_deck(
    *,
    pptx_bytes: bytes,
    filename: str = "deck.pptx",
    client: OpenAICompatibleClient,
    model: str,
    source_lang: str = "auto",
    target_lang: str = "en",
    selected_slide_indices: Optional[list[int]] = None,
    scope_expr: str = "",
    locked_slide_indices: Optional[list[int]] = None,
    glossary: Optional[dict[str, str]] = None,
    do_not_translate: Optional[list[str]] = None,
    user_prompt: str = "",
    budget_config: Optional[BudgetConfig | dict[str, Any]] = None,
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
    emit_cb: Optional[EventCallback] = None,
    cancel_event: Optional[Any] = None,
) -> dict[str, Any]:
    """
    Chạy luồng Dịch PPTX hoàn chỉnh (SPEC 15):
    - Trích text bằng code (shape/bảng/notes/chart title), không gửi ảnh/layout.
    - Nhận diện ngôn ngữ nguồn nếu `source_lang == "auto"`.
    - Cache bản dịch theo SHA-256(text + cặp ngôn ngữ + hash glossary + user_prompt) -> CACHE HIT 0 API call.
    - Trả về `translated_pptx_bytes`, `before_plan`, `after_plan`, `diff`, `overflow_warnings`, `usage`, `cache_hits`.
    """
    prs = Presentation(io.BytesIO(pptx_bytes))
    total_slides = len(prs.slides)
    if selected_slide_indices is not None:
        locked_set = set(locked_slide_indices or [])
        target_indices = sorted({int(i) for i in selected_slide_indices if 0 <= int(i) < total_slides and int(i) not in locked_set})
    elif scope_expr:
        target_indices = parse_slide_scope(scope_expr, total_slides, locked_indices=locked_slide_indices)
    else:
        target_indices = [i for i in range(total_slides) if i not in set(locked_slide_indices or [])]

    segments = _extract_slide_segments(prs, target_indices)
    sample_text = "\n".join(s["text"] for s in segments[:25])
    detected_src = detect_language_heuristic(sample_text) if (not source_lang or source_lang == "auto") else source_lang.strip().lower()
    tgt = (target_lang or "en").strip().lower()

    gloss = dict(glossary or {})
    dnt = [str(x).strip() for x in (do_not_translate or []) if str(x).strip()]
    g_hash = _glossary_hash(gloss, dnt)
    prompt_sig = compute_sha256_text(user_prompt or "")[:12]

    bcfg = (
        budget_config
        if isinstance(budget_config, BudgetConfig)
        else BudgetConfig.from_dict(budget_config if isinstance(budget_config, dict) else {})
    )
    tracker = BudgetTracker(config=bcfg, run_id=f"tr_{g_hash[:8]}", model=model)

    translated_map: dict[str, str] = {}
    uncached_segments: list[dict[str, Any]] = []
    cache_hits = 0

    for seg in segments:
        txt = str(seg["text"] or "")
        # Đoạn chỉ gồm số / đơn vị / mã thiết bị -> giữ nguyên 0 token!
        if re.fullmatch(r"[\d\s.,+\-/%°A-Z_:()]+", txt.strip()) and not any(ch.islower() for ch in txt):
            translated_map[seg["id"]] = txt
            continue

        seg_key = compute_sha256_text(f"{detected_src}->{tgt}|{g_hash}|{prompt_sig}|{txt}")
        if use_cache:
            cached = get_cached_analysis(seg_key, namespace="translate", cache_dir=cache_dir)
            if isinstance(cached, dict) and isinstance(cached.get("translated"), str):
                translated_map[seg["id"]] = cached["translated"]
                cache_hits += 1
                continue
        seg["_cache_key"] = seg_key
        uncached_segments.append(seg)

    # Gom theo nhóm slide (2–3 slide/lượt) để tiết kiệm token overhead
    batches: list[list[dict[str, Any]]] = []
    cur_batch: list[dict[str, Any]] = []
    cur_chars = 0
    for seg in uncached_segments:
        if cur_batch and (len(cur_batch) >= 24 or cur_chars + len(seg["text"]) > 2800):
            batches.append(cur_batch)
            cur_batch = []
            cur_chars = 0
        cur_batch.append(seg)
        cur_chars += len(seg["text"])
    if cur_batch:
        batches.append(cur_batch)

    sys_prompt = (
        "Bạn là chuyên gia dịch thuật kỹ thuật & báo cáo công nghiệp.\n"
        f"Dịch chính xác từ `{detected_src}` sang `{tgt}`.\n"
        "LUẬT CỨNG:\n"
        "1. GIỮ NGUYÊN 100% số liệu, đơn vị đo, mã thiết bị (VD: CNC-04, PR-02, OEE, PPM, PLC-01) và tên riêng.\n"
        "2. Áp dụng chính xác Glossary và KHÔNG dịch các cụm trong Do-Not-Translate.\n"
        "3. Dịch súc tích, không làm giãn độ dài quá mức để tránh tràn khung slide.\n"
        "4. Trả về DUY NHẤT JSON dạng {\"translations\": {\"<id>\": \"<bản dịch>\"}}."
    )

    api_calls = 0
    for b_idx, batch in enumerate(batches, start=1):
        if cancel_event is not None and cancel_event.is_set():
            log_ai_event(
                feature="translate_pptx",
                step=f"translate_{b_idx}",
                model=model,
                status="cancelled",
                summary="Đã dừng dịch PPTX theo yêu cầu người dùng.",
                api_key=client.api_key,
                proxy_url=client.proxy_url,
                extra_headers=client.extra_headers,
            )
            raise RuntimeError("Đã dừng tác vụ dịch theo yêu cầu người dùng.")
        items_payload = {s["id"]: s["text"] for s in batch}
        user_msg_parts = [
            f"Cặp ngôn ngữ: {detected_src} -> {tgt}",
        ]
        if gloss:
            user_msg_parts.append("Glossary bắt buộc: " + json.dumps(gloss, ensure_ascii=False))
        if dnt:
            user_msg_parts.append("Danh sách KHÔNG DỊCH: " + json.dumps(dnt, ensure_ascii=False))
        if user_prompt.strip():
            user_msg_parts.append(f"Chỉ đạo ưu tiên từ người dùng: {user_prompt.strip()}")
        user_msg_parts.append("Các đoạn cần dịch (JSON id -> text):\n" + json.dumps(items_payload, ensure_ascii=False))
        user_msg = "\n\n".join(user_msg_parts)

        max_tok = compute_artifact_max_tokens(
            "translate",
            count=max(1, len(batch) // 4),
            user_cap=bcfg.max_output_tokens,
            reasoning_effort=client.reasoning_effort,
        )
        est_in = tracker.check_before_call(f"translate_batch_{b_idx}", sys_prompt + "\n" + user_msg, max_output_tokens=max_tok)
        try:
            res = await client.chat_completion(
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_msg},
                ],
                model=model,
                temperature=0.1,
                max_tokens=max_tok,
                response_format={"type": "json_object"},
                budget_guard=tracker.make_guard(f"translate_batch_{b_idx}"),
                cancel_event=cancel_event,
                log_feature="translate_pptx",
                log_step=f"translate_{b_idx}/{len(batches)}",
            )
        except AIClientError as err:
            log_ai_event(
                feature="translate_pptx",
                step=f"translate_{b_idx}/{len(batches)}",
                model=model,
                status="error",
                error_code=err.code,
                summary=err.message,
                api_key=client.api_key,
                proxy_url=client.proxy_url,
                extra_headers=client.extra_headers,
            )
            raise
        log_ai_event(
            feature="translate_pptx",
            step=f"translate_{b_idx}/{len(batches)}",
            model=res.model,
            status="ok",
            prompt_tokens=int(res.usage.get("prompt_tokens") or 0),
            completion_tokens=int(res.usage.get("completion_tokens") or 0),
            reasoning_tokens=int(res.usage.get("reasoning_tokens") or 0),
            total_tokens=int(res.usage.get("total_tokens") or 0),
            duration_ms=res.latency_ms,
            finish_reason=res.finish_reason,
            attempt=res.retry_count + 1,
            summary=f"Dịch lô {b_idx}/{len(batches)} ({len(batch)} đoạn, {detected_src}→{tgt}).",
            api_key=client.api_key,
            proxy_url=client.proxy_url,
            extra_headers=client.extra_headers,
        )
        api_calls += 1
        tracker.record_call(
            step=f"translate_{b_idx}",
            model=res.model,
            usage=res.usage,
            latency_ms=res.latency_ms,
            estimated_prompt_tokens=est_in,
        )

        # Parse JSON trả về chịu lỗi
        raw = res.content.strip()
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            fb, lb = raw.find("{"), raw.rfind("}")
            parsed = json.loads(raw[fb : lb + 1]) if fb != -1 and lb > fb else {}
        tr_dict = parsed.get("translations") if isinstance(parsed, dict) and isinstance(parsed.get("translations"), dict) else parsed

        for seg in batch:
            sid = seg["id"]
            cand = str(tr_dict.get(sid) or seg["text"]) if isinstance(tr_dict, dict) else seg["text"]
            final_txt = _enforce_glossary_and_dnt(seg["text"], cand, gloss, dnt)
            translated_map[sid] = final_txt
            if use_cache and seg.get("_cache_key"):
                set_cached_analysis(
                    seg["_cache_key"],
                    {"translated": final_txt, "src": detected_src, "tgt": tgt},
                    namespace="translate",
                    cache_dir=cache_dir,
                )

        if emit_cb is not None:
            await emit_cb(
                "log",
                {"step": "translate", "message": f"Đã dịch lô {b_idx}/{len(batches)} ({len(batch)} đoạn, {detected_src}→{tgt})."},
            )

    out_pptx_bytes, overflow_warnings = _apply_translations_to_pptx(
        pptx_bytes, segments, translated_map
    )

    before_plan = parse_pptx_to_slide_plan(pptx_bytes, filename=filename)
    after_plan = parse_pptx_to_slide_plan(out_pptx_bytes, filename=f"{Path(filename).stem}_{tgt}.pptx")

    # Diff trước/sau theo từng slide
    diff: list[dict[str, Any]] = []
    for s_idx in range(total_slides):
        b_s = before_plan["slides"][s_idx]
        a_s = after_plan["slides"][s_idx]
        changed = s_idx in target_indices and (b_s.get("raw_text") != a_s.get("raw_text") or b_s.get("notes") != a_s.get("notes"))
        a_s["edited"] = changed
        diff.append(
            {
                "slide_index": s_idx,
                "status": "modified" if changed else "unchanged",
                "title": a_s.get("title", f"Slide {s_idx + 1}"),
                "before_title": b_s.get("title", ""),
                "after_title": a_s.get("title", ""),
                "summary": (
                    f"Slide {s_idx + 1}: dịch {detected_src.upper()}→{tgt.upper()}"
                    if changed
                    else f"Slide {s_idx + 1}: giữ nguyên"
                ),
            }
        )

    return {
        "ok": True,
        "source_lang": detected_src,
        "target_lang": tgt,
        "selected_slide_indices": target_indices,
        "segments_total": len(segments),
        "cache_hits": cache_hits,
        "api_calls": api_calls,
        "overflow_warnings": overflow_warnings,
        "translated_pptx_bytes": out_pptx_bytes,
        "before_plan": before_plan,
        "after_plan": after_plan,
        "slide_plan": after_plan,
        "diff": diff,
        "segments": segments,
        "translated_map": translated_map,
        "user_prompt": user_prompt,
        "usage": tracker.to_summary(),
    }


def rebuild_translated_pptx_with_decisions(
    original_pptx_bytes: bytes,
    translation_result: dict[str, Any],
    decisions: dict[int, str],
) -> bytes:
    """Áp dụng Accept/Reject từng slide sau khi dịch để xuất PPTX cuối cùng (SPEC 15)."""
    rejected = {idx for idx, dec in (decisions or {}).items() if str(dec).lower() == "reject"}
    out_bytes, _warns = _apply_translations_to_pptx(
        original_pptx_bytes,
        translation_result.get("segments") or [],
        translation_result.get("translated_map") or {},
        rejected_slides=rejected,
    )
    return out_bytes


def export_translated_zip_bytes(
    translated_pptx_bytes: bytes,
    *,
    base_stem: str,
    target_lang: str,
    manifest: Optional[dict[str, Any]] = None,
    qa_report_md: Optional[str] = None,
) -> tuple[bytes, str]:
    """Xuất bản dịch ra `.zip` thuần RAM kèm mã ngôn ngữ đích trong tên file (SPEC 15)."""
    clean_stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", (base_stem or "translated_deck")).strip("._")
    lang_tag = re.sub(r"[^a-zA-Z0-9_-]+", "", (target_lang or "en").lower())[:12] or "en"
    inner_name = f"{clean_stem}_{lang_tag}.pptx"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(inner_name, translated_pptx_bytes)
        if manifest is not None:
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        if qa_report_md is not None:
            zf.writestr("qa_report.md", qa_report_md)
    return buf.getvalue(), inner_name


def save_app_glossary(entries: dict[str, str], do_not_translate: list[str], *, db_path: Optional[Path] = None) -> None:
    StudioDatabase(db_path).save_glossary("app_global", entries, do_not_translate)


def load_app_glossary(*, db_path: Optional[Path] = None) -> tuple[dict[str, str], list[str]]:
    return StudioDatabase(db_path).load_glossary("app_global")
