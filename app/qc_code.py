"""QC bằng code trước khi gọi AI QC: kiểm tràn chữ, schema, số liệu, kết luận (SPEC mục 12.4)."""

from __future__ import annotations

import copy
import re
from typing import Any, Optional

from app.design_system import Grid12, contrast_ratio, resolve_archetype_and_layout
from app.templates import ALL_LAYOUTS, VALID_RAG, resolve_theme

_NUM_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")


def _extract_number_tokens(text: str) -> set[str]:
    found: set[str] = set()
    for m in _NUM_RE.findall(text or ""):
        norm = m.replace(",", "")
        if len(norm) >= 2 or "." in norm:
            found.add(norm)
    return found


def run_code_qc(
    slide_plan: dict[str, Any],
    *,
    source_texts: Optional[list[str]] = None,
    speaker_notes_enabled: bool = True,
    slide_w: float = 13.333,
    slide_h: float = 7.5,
    margin_inches: float = 0.55,
    min_font_pt: float = 9.0,
) -> dict[str, Any]:
    """
    Kiểm định chất lượng Slide Plan hoàn toàn bằng Python (0 token AI — SPEC 12.4, 14, 21):
    - Kiểm tra layout/archetype hợp lệ (gồm `code`), tràn chữ, cấu trúc bảng/biểu đồ/mã nguồn.
    - Kiểm tra hình học trên lưới 12 cột: biên canvas, chồng lấn shape, cỡ chữ tối thiểu, độ tương phản theme.
    - Đối chiếu số liệu với kho nguồn & kiểm tra thiếu kết luận/notes/nguồn/citations.
    - Trả về `failed_slide_indices` để AI chỉ sửa slide fail (tối đa 1–2 vòng).
    """
    plan = copy.deepcopy(slide_plan or {})
    slides = plan.get("slides")
    if not isinstance(slides, list):
        slides = []
        plan["slides"] = slides

    if len(slides) == 0:
        empty_issue = {
            "slide_index": 0,
            "severity": "high",
            "category": "schema",
            "message": "Bộ slide rỗng (0 slide) — không thể báo hoàn tất báo cáo.",
            "fixed": False,
        }
        return {
            "engine": "code_qc",
            "passed": False,
            "score": 0,
            "auto_fixed_count": 0,
            "failed_slide_indices": [],
            "summary": "QC Code lỗi: Bộ slide rỗng (0 slide) — không có slide để hiển thị hoặc xuất.",
            "issues": [empty_issue],
            "checklist": [
                {"item": "Có ít nhất 1 slide hợp lệ", "ok": False},
            ],
            "revised_slide_plan": plan,
        }

    issues: list[dict[str, Any]] = []
    auto_fixed = 0
    is_demo = bool(plan.get("is_demo")) or ("DỮ LIỆU MẪU" in str(plan.get("title", "")).upper())
    grid = Grid12(slide_w=slide_w, slide_h=slide_h, margin=margin_inches)
    theme = resolve_theme(plan.get("theme"))
    theme_contrast = contrast_ratio(theme["text_color"], theme["bg_color"])
    if theme_contrast < 4.5:
        issues.append(
            {
                "slide_index": 0,
                "severity": "high",
                "category": "geometry",
                "message": f"Độ tương phản chữ/nền của theme thấp ({theme_contrast}:1 < 4.5:1) — khó đọc trên máy chiếu.",
                "fixed": False,
            }
        )
    if float(theme.get("base_font_size", 13)) < min_font_pt:
        issues.append(
            {
                "slide_index": 0,
                "severity": "high",
                "category": "geometry",
                "message": f"Cỡ chữ cơ bản ({theme.get('base_font_size')}pt) nhỏ hơn ngưỡng an toàn ({min_font_pt}pt).",
                "fixed": False,
            }
        )

    # Guide Gemini: không để None/NaN lọt lên slide; số giả định phải gắn assumption_tag
    import json as _json
    _raw = _json.dumps(slides, ensure_ascii=False, default=str)
    for _bad in ("None", "NaN"):
        if f'"{_bad}"' in _raw:
            issues.append({"slide_index": 0, "severity": "high", "category": "data",
                           "message": f"Phát hiện giá trị {_bad} trong slide plan — phải thay bằng null + assumption_tag hoặc bỏ trường.",
                           "fixed": False})
    for _i, _s in enumerate(slides):
        if isinstance(_s, dict):
            for _c in _s.get("citations") or []:
                if isinstance(_c, dict) and _c.get("claim_type") == "assumption" and not _c.get("assumption_tag"):
                    issues.append({"slide_index": _i, "severity": "medium", "category": "data",
                                   "message": "Citation giả định chưa gắn assumption_tag.", "fixed": False})

    combined_source = "\n".join(t for t in (source_texts or []) if t).strip()
    source_numbers = _extract_number_tokens(combined_source) if combined_source else set()

    has_cover = bool(slides and str(slides[0].get("layout", "")).lower() == "cover")
    has_conclusion = bool(
        slides and any(str(s.get("layout", "")).lower() in ("conclusion", "tech-conclusion") for s in slides)
    )
    if slides and not has_cover:
        issues.append(
            {
                "slide_index": 0,
                "severity": "low",
                "category": "schema",
                "message": "Slide đầu tiên chưa dùng layout 'cover'.",
                "fixed": False,
            }
        )
    if slides and not has_conclusion:
        issues.append(
            {
                "slide_index": max(0, len(slides) - 1),
                "severity": "medium",
                "category": "conclusion",
                "message": "Bộ slide chưa có slide kết luận ('conclusion').",
                "fixed": False,
            }
        )

    overflow_ok = True
    data_ok = True
    notes_ok = True
    chart_table_ok = True

    for idx, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        raw_layout = str(slide.get("layout") or "agenda").strip().lower()
        if raw_layout not in ALL_LAYOUTS:
            # Hỗ trợ tự ánh xạ tên archetype (exec_kpi -> kpi, code_guide -> code, ...)
            _arch, mapped_layout = resolve_archetype_and_layout(raw_layout)
            if mapped_layout in ALL_LAYOUTS and raw_layout != "agenda":
                layout = mapped_layout
                slide["layout"] = layout
            else:
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "schema",
                        "message": f"Slide {idx + 1}: layout '{raw_layout}' không thuộc danh sách hỗ trợ — đã chuyển về 'agenda'.",
                        "fixed": True,
                    }
                )
                slide["layout"] = "agenda"
                layout = "agenda"
                auto_fixed += 1
        else:
            layout = raw_layout

        # 0. Kiểm tra hình học lưới 12 cột (vượt biên / chồng shape nếu có custom_boxes)
        custom_boxes = slide.get("boxes")
        if isinstance(custom_boxes, list):
            placed: list[tuple[float, float, float, float]] = []
            for b_idx, box in enumerate(custom_boxes):
                if not isinstance(box, dict):
                    continue
                bx = float(box.get("left", margin_inches))
                by = float(box.get("top", 1.2))
                bw = float(box.get("width", 4.0))
                bh = float(box.get("height", 2.0))
                if not grid.box_in_bounds(bx, by, bw, bh):
                    overflow_ok = False
                    issues.append(
                        {
                            "slide_index": idx,
                            "severity": "high",
                            "category": "geometry",
                            "message": f"Slide {idx + 1}: khối #{b_idx + 1} vượt ngoài biên an toàn canvas ({slide_w}×{slide_h} in).",
                            "fixed": False,
                        }
                    )
                for px, py, pw, ph in placed:
                    if (bx < px + pw - 0.05) and (bx + bw > px + 0.05) and (by < py + ph - 0.05) and (by + bh > py + 0.05):
                        overflow_ok = False
                        issues.append(
                            {
                                "slide_index": idx,
                                "severity": "high",
                                "category": "geometry",
                                "message": f"Slide {idx + 1}: khối #{b_idx + 1} bị chồng lấn lên khối khác.",
                                "fixed": False,
                            }
                        )
                        break
                placed.append((bx, by, bw, bh))

        # 1. Tràn chữ tiêu đề / kết luận / bullets
        title = str(slide.get("title") or "").strip()
        if len(title) > 95:
            overflow_ok = False
            issues.append(
                {
                    "slide_index": idx,
                    "severity": "medium",
                    "category": "overflow",
                    "message": f"Slide {idx + 1}: tiêu đề dài {len(title)} ký tự (>95), đã rút gọn an toàn.",
                    "fixed": True,
                }
            )
            slide["title"] = title[:92].rstrip() + "…"
            auto_fixed += 1

        conclusion = str(slide.get("conclusion") or "").strip()
        if layout not in ("cover", "agenda", "appendix") and not conclusion:
            issues.append(
                {
                    "slide_index": idx,
                    "severity": "medium",
                    "category": "conclusion",
                    "message": f"Slide {idx + 1} ('{title}'): thiếu câu kết luận điều hành (conclusion).",
                    "fixed": False,
                }
            )
        elif len(conclusion) > 180:
            overflow_ok = False
            issues.append(
                {
                    "slide_index": idx,
                    "severity": "low",
                    "category": "overflow",
                    "message": f"Slide {idx + 1}: câu kết luận dài {len(conclusion)} ký tự (>180).",
                    "fixed": False,
                }
            )

        bullets = slide.get("bullets") or []
        if isinstance(bullets, list) and len(bullets) > 7:
            overflow_ok = False
            issues.append(
                {
                    "slide_index": idx,
                    "severity": "medium",
                    "category": "overflow",
                    "message": f"Slide {idx + 1}: có {len(bullets)} bullet (>7), có nguy cơ tràn chữ.",
                    "fixed": False,
                }
            )

        # 2. Kiểm tra KPIs & RAG
        for kpi in slide.get("kpis") or []:
            if not isinstance(kpi, dict):
                continue
            rag = str(kpi.get("rag") or "amber").lower()
            if rag not in VALID_RAG:
                kpi["rag"] = "amber"
                auto_fixed += 1
            if source_numbers and not is_demo:
                val_nums = _extract_number_tokens(str(kpi.get("value", "")))
                unmatched = [n for n in val_nums if n not in source_numbers]
                if unmatched:
                    data_ok = False
                    issues.append(
                        {
                            "slide_index": idx,
                            "severity": "medium",
                            "category": "data",
                            "message": (
                                f"Slide {idx + 1}: KPI '{kpi.get('label')}' có số {unmatched} "
                                "không thấy trực tiếp trong văn bản nguồn — cần đối chiếu."
                            ),
                            "fixed": False,
                        }
                    )

        # 3. Kiểm tra bảng
        tbl = slide.get("table")
        if isinstance(tbl, dict) and tbl.get("headers"):
            col_n = len(tbl["headers"])
            fixed_rows = []
            ragged = False
            for row in tbl.get("rows") or []:
                if not isinstance(row, list):
                    ragged = True
                    continue
                if len(row) != col_n:
                    ragged = True
                    if len(row) < col_n:
                        row = list(row) + [""] * (col_n - len(row))
                    else:
                        row = list(row[:col_n])
                fixed_rows.append(row)
            if ragged:
                chart_table_ok = False
                tbl["rows"] = fixed_rows
                auto_fixed += 1
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "low",
                        "category": "schema",
                        "message": f"Slide {idx + 1}: bảng có dòng lệch số cột — đã tự cân chỉnh về {col_n} cột.",
                        "fixed": True,
                    }
                )
            if col_n > 8:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: bảng có {col_n} cột (>8), nên rút gọn để đọc rõ.",
                        "fixed": False,
                    }
                )

        # 4. Kiểm tra biểu đồ native
        ch = slide.get("chart")
        if isinstance(ch, dict) and ch.get("categories"):
            cat_len = len(ch["categories"])
            ctype = str(ch.get("type") or "column").lower()
            for ser in ch.get("series") or []:
                if not isinstance(ser, dict):
                    continue
                vals = ser.get("values") or []
                if len(vals) != cat_len:
                    chart_table_ok = False
                    if len(vals) < cat_len:
                        ser["values"] = list(vals) + [0.0] * (cat_len - len(vals))
                    else:
                        ser["values"] = list(vals[:cat_len])
                    auto_fixed += 1
                    issues.append(
                        {
                            "slide_index": idx,
                            "severity": "medium",
                            "category": "schema",
                            "message": f"Slide {idx + 1}: chuỗi biểu đồ '{ser.get('name')}' lệch số danh mục — đã cân bằng.",
                            "fixed": True,
                        }
                    )
                if ctype == "pie" and any(float(v) < 0 for v in ser.get("values") or []):
                    ser["values"] = [abs(float(v)) for v in ser.get("values") or []]
                    auto_fixed += 1

        # 4b. Kiểm tra khối code (layout `code` — SPEC 17)
        code_block = slide.get("code_block")
        if layout == "code" or isinstance(code_block, dict):
            code_str = (
                str(code_block.get("code") or "")
                if isinstance(code_block, dict)
                else str(slide.get("code") or "")
            )
            code_lines = code_str.splitlines()
            if len(code_lines) > 22:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: khối code dài {len(code_lines)} dòng (>22), nên cắt nối tiếp hoặc tách sang 2 slide.",
                        "fixed": False,
                    }
                )
            long_lines = [ln for ln in code_lines if len(ln) > 92]
            if long_lines:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "low",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: khối code có {len(long_lines)} dòng dài >92 ký tự có thể bị xuống dòng gãy thụt lề.",
                        "fixed": False,
                    }
                )

        # 4c. Kiểm tra các layout kỹ thuật mở rộng (chống tràn / thiếu dữ kiện)
        if layout == "spec-sheet":
            sgs = slide.get("spec_groups") or []
            if len(sgs) > 3:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: spec-sheet có {len(sgs)} nhóm (>3), nên gộp về 2–3 nhóm.",
                        "fixed": False,
                    }
                )
        elif layout == "system-diagram":
            dgm = slide.get("diagram")
            if isinstance(dgm, dict):
                nodes = dgm.get("nodes") or []
                if len(nodes) > 8:
                    overflow_ok = False
                    issues.append(
                        {
                            "slide_index": idx,
                            "severity": "medium",
                            "category": "overflow",
                            "message": f"Slide {idx + 1}: system-diagram có {len(nodes)} khối (>8), nên rút gọn ≤6 khối.",
                            "fixed": False,
                        }
                    )
        elif layout == "measurement":
            meas = slide.get("measurements") or []
            if len(meas) > 7:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: measurement có {len(meas)} phép đo (>7), có nguy cơ tràn dọc.",
                        "fixed": False,
                    }
                )
        elif layout == "tolerance-table":
            tols = slide.get("tolerances") or []
            if len(tols) > 9:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: tolerance-table có {len(tols)} dòng (>9), có nguy cơ tràn dọc.",
                        "fixed": False,
                    }
                )
        elif layout == "fmea":
            fmeas = slide.get("fmea_items") or slide.get("risks") or []
            if len(fmeas) > 7:
                overflow_ok = False
                issues.append(
                    {
                        "slide_index": idx,
                        "severity": "medium",
                        "category": "overflow",
                        "message": f"Slide {idx + 1}: fmea có {len(fmeas)} dạng lỗi (>7), nên tách nhóm mức độ.",
                        "fixed": False,
                    }
                )

        # 5. Speaker notes & source / citations
        if speaker_notes_enabled and not str(slide.get("notes") or "").strip():
            notes_ok = False
            issues.append(
                {
                    "slide_index": idx,
                    "severity": "low",
                    "category": "notes",
                    "message": f"Slide {idx + 1}: thiếu ghi chú diễn giả (speaker notes).",
                    "fixed": False,
                }
            )
        has_citation = bool(slide.get("citations")) or bool(str(slide.get("source") or "").strip())
        if not has_citation:
            issues.append(
                {
                    "slide_index": idx,
                    "severity": "low",
                    "category": "data",
                    "message": f"Slide {idx + 1}: thiếu nhãn trích dẫn nguồn (source/citations).",
                    "fixed": False,
                }
            )

    # Tính điểm QC xác định
    penalty = 0
    for iss in issues:
        if iss.get("fixed"):
            penalty += 2
        elif iss.get("severity") == "high":
            penalty += 15
        elif iss.get("severity") == "medium":
            penalty += 7
        else:
            penalty += 3
    score = max(0, min(100, 100 - penalty))
    unfixed_high = [i for i in issues if not i.get("fixed") and i.get("severity") == "high"]
    failed_slide_indices = sorted(
        {
            int(i["slide_index"])
            for i in issues
            if not i.get("fixed") and i.get("severity") in ("high", "medium") and i.get("slide_index") is not None
        }
    )

    checklist = [
        {"item": "Cấu trúc bố cục & schema hợp lệ (20 layout gồm code & kỹ thuật)", "ok": True},
        {"item": "Không tràn chữ / lưới 12 cột & bảng biểu cân đối", "ok": overflow_ok},
        {"item": "Số liệu đối chiếu nguồn / không có cờ lỗi cao", "ok": data_ok},
        {"item": "Biểu đồ & bảng hợp lệ cho PPTX native", "ok": chart_table_ok},
        {"item": "Đầy đủ speaker notes & kết luận điều hành/kỹ thuật", "ok": notes_ok and has_conclusion},
    ]

    summary = (
        f"QC bằng code hoàn tất: điểm {score}/100, phát hiện {len(issues)} mục "
        f"(tự động sửa {auto_fixed} lỗi kỹ thuật, 0 token AI)."
    )
    return {
        "engine": "code_qc",
        "passed": len(unfixed_high) == 0 and score >= 70,
        "score": score,
        "summary": summary,
        "issues": issues,
        "failed_slide_indices": failed_slide_indices,
        "checklist": checklist,
        "auto_fixed_count": auto_fixed,
        "revised_slide_plan": plan,
    }


def format_qa_report_markdown(
    qa_report: Optional[dict[str, Any]],
    slide_plan: Optional[dict[str, Any]] = None,
    *,
    extra_notes: Optional[list[str]] = None,
) -> str:
    """Sinh báo cáo `qa_report.md` đóng gói kèm trong ZIP xuất báo cáo (SPEC 14)."""
    rep = qa_report if isinstance(qa_report, dict) else run_code_qc(slide_plan or {})
    title = str((slide_plan or {}).get("title") or "Báo cáo Công nghiệp")
    lines = [
        f"# QA Report — {title}",
        "",
        f"- **Engine**: `{rep.get('engine', 'code_qc')}`",
        f"- **Trạng thái**: {'ĐẠT (PASSED)' if rep.get('passed') else 'CẦN RÀ SOÁT'}",
        f"- **Điểm chất lượng**: `{rep.get('score', 0)}/100`",
        f"- **Tóm tắt**: {rep.get('summary', '')}",
        "",
        "## Checklist kiểm định",
    ]
    for item in rep.get("checklist") or []:
        mark = "x" if item.get("ok") else " "
        lines.append(f"- [{mark}] {item.get('item', '')}")

    issues = rep.get("issues") or []
    lines.append("")
    lines.append(f"## Danh sách vấn đề phát hiện ({len(issues)})")
    if not issues:
        lines.append("- Không phát hiện vấn đề đáng chú ý.")
    else:
        for iss in issues:
            s_idx = int(iss.get("slide_index", 0)) + 1
            sev = str(iss.get("severity", "low")).upper()
            cat = str(iss.get("category", "general"))
            fixed = " (đã tự sửa)" if iss.get("fixed") else ""
            lines.append(f"- **[Slide {s_idx} | {sev} | {cat}]** {iss.get('message', '')}{fixed}")

    if extra_notes:
        lines.append("")
        lines.append("## Lưu ý kỹ thuật & cảnh báo")
        for note in extra_notes:
            lines.append(f"- {note}")

    lines.append("")
    lines.append(
        "> Lưu ý `python-pptx`: Khi sửa PPTX có sẵn, thư viện không bảo toàn đầy đủ SmartArt, "
        "hiệu ứng animation phức tạp, nhóm shape lồng nhau sâu hoặc đối tượng OLE nhúng."
    )
    return "\n".join(lines).strip() + "\n"
