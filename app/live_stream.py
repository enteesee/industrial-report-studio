"""Live view realtime: bóc slide từ JSON stream dở dang của Designer.

Trước đây slide_progress chỉ phát SAU khi Designer trả xong toàn bộ JSON
(kèm delay giả) nên người dùng chỉ thấy kết quả cuối. Nay mỗi chunk stream
được quét: object slide nào đóng ngoặc hoàn chỉnh thì phát ngay slide đó;
slide đang dở phát tiêu đề/layout/khối đã thấy để live view hiện quá trình.
"""
from __future__ import annotations

import json
import re
from typing import Any


def _scan_objects(text: str, start: int) -> list[tuple[int, int]]:
    """Các khoảng [đầu, cuối) của object cấp 1 trong mảng, tôn trọng chuỗi."""
    out: list[tuple[int, int]] = []
    i, n = start, len(text)
    while i < n:
        if text[i] in " \t\r\n,":
            i += 1
            continue
        if text[i] == "]":
            break
        if text[i] != "{":
            i += 1
            continue
        depth, in_str, esc, j = 0, False, False, i
        while j < n:
            c = text[j]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    out.append((i, j + 1))
                    i = j + 1
                    break
            j += 1
        else:
            break  # object dở dang ở cuối stream
    return out


class SlideStreamExtractor:
    """Nuôi từng chunk, trả slide hoàn chỉnh mới + trạng thái slide đang dở."""

    def __init__(self) -> None:
        self._buf = ""
        self._emitted = 0
        self._array_at: int | None = None

    def feed(self, chunk: str) -> dict[str, Any]:
        self._buf += chunk or ""
        if self._array_at is None:
            m = re.search(r'"(?:slides|pages|slide_list)"\s*:\s*\[', self._buf)
            if not m:
                # Mảng slide trần ở đầu phản hồi.
                stripped = self._buf.lstrip("`json \n\r\t")
                if stripped.startswith("["):
                    self._array_at = self._buf.index("[") + 1
                else:
                    return {"slides": [], "partial": self._partial()}
            else:
                self._array_at = m.end()
        spans = _scan_objects(self._buf, self._array_at)
        new: list[dict[str, Any]] = []
        for a, b in spans[self._emitted:]:
            try:
                obj = json.loads(self._buf[a:b])
            except ValueError:
                continue
            if isinstance(obj, dict):
                new.append(obj)
        self._emitted = max(self._emitted, len(spans))
        return {"slides": new, "partial": self._partial(spans)}

    @staticmethod
    def _unescape_json_str(raw: str) -> str:
        try:
            return json.loads(f'"{raw}"')
        except ValueError:
            return raw.replace('\\"', '"').replace("\\n", " ")

    def _partial(self, spans: list[tuple[int, int]] | None = None) -> dict[str, Any]:
        """Slide đang dựng dở: chỉ số, layout/tiêu đề/khối + bản nháp dựng trực tiếp trên live view."""
        if self._array_at is None:
            return {"slide_index": 0, "chars": len(self._buf), "blocks": [], "draft_slide": None}
        spans = spans if spans is not None else _scan_objects(self._buf, self._array_at)
        tail_start = spans[-1][1] if spans else self._array_at
        tail = self._buf[tail_start:]
        blocks = [k for k in ("title", "conclusion", "bullets", "left_bullets", "right_bullets",
                              "kpis", "chart", "table", "steps", "milestones", "risks",
                              "graphic_spec", "code_block", "spec_groups",
                              "measurements", "diagram", "visual_intent")
                  if f'"{k}"' in tail]
        title_m = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.)*)', tail)
        layout_m = re.search(r'"layout"\s*:\s*"([^"]*)', tail)
        concl_m = re.search(r'"conclusion"\s*:\s*"((?:[^"\\]|\\.)*)', tail)
        title_s = self._unescape_json_str(title_m.group(1))[:92] if title_m else ""
        layout_s = (layout_m.group(1) if layout_m else "").strip().lower()
        concl_s = self._unescape_json_str(concl_m.group(1))[:150] if concl_m else ""

        # Bóc nhanh các bullet, cột trái/phải, code, KPI đang mọc ra trong buffer stream!
        def _extract_str_array(key: str, limit: int = 5) -> list[str]:
            out_arr: list[str] = []
            am = re.search(rf'"{key}"\s*:\s*\[([^\]]*)', tail)
            if am:
                for item_m in re.finditer(r'"((?:[^"\\]|\\.)+)"', am.group(1)):
                    val = self._unescape_json_str(item_m.group(1)).strip()
                    if val:
                        out_arr.append(val)
                    if len(out_arr) >= limit:
                        break
            return out_arr

        draft_bullets = _extract_str_array("bullets", 5)
        draft_left = _extract_str_array("left_bullets", 4)
        draft_right = _extract_str_array("right_bullets", 4)
        left_t_m = re.search(r'"left_title"\s*:\s*"((?:[^"\\]|\\.)*)', tail)
        right_t_m = re.search(r'"right_title"\s*:\s*"((?:[^"\\]|\\.)*)', tail)
        code_m = re.search(r'"code"\s*:\s*"((?:[^"\\]|\\.)*)', tail)
        fname_m = re.search(r'"filename"\s*:\s*"((?:[^"\\]|\\.)*)', tail)
        lang_m = re.search(r'"language"\s*:\s*"([^"]*)', tail)

        # Bóc nhanh các object KPI hoàn chỉnh đầu tiên đang stream tới
        draft_kpis: list[dict[str, Any]] = []
        km = re.search(r'"kpis"\s*:\s*\[', tail)
        if km:
            for ka, kb in _scan_objects(tail, km.end())[:4]:
                try:
                    ko = json.loads(tail[ka:kb])
                    if isinstance(ko, dict) and (ko.get("label") or ko.get("value")):
                        draft_kpis.append(ko)
                except ValueError:
                    continue

        draft_slide: dict[str, Any] | None = None
        if title_s or concl_s or draft_bullets or draft_left or draft_right or draft_kpis or code_m:
            eff_layout = "agenda"
            if layout_s in ("cover", "agenda", "section", "conclusion"):
                eff_layout = layout_s
            elif layout_s in ("two-col", "comparison") and (draft_left or draft_right):
                eff_layout = layout_s
            elif layout_s == "kpi" and draft_kpis:
                eff_layout = "kpi"
            elif layout_s == "code" and code_m and code_m.group(1).strip():
                eff_layout = "code"
            draft_slide = {
                "layout": eff_layout,
                "title": title_s or f"Đang dựng Slide {len(spans) + 1}…",
                "conclusion": concl_s,
                "bullets": draft_bullets or (["Đang hoàn thiện các khối: " + ", ".join(blocks[:4])] if blocks else []),
                "_streaming_draft": True,
            }
            if eff_layout in ("two-col", "comparison"):
                draft_slide["left_title"] = self._unescape_json_str(left_t_m.group(1))[:48] if left_t_m else "Cột trái"
                draft_slide["right_title"] = self._unescape_json_str(right_t_m.group(1))[:48] if right_t_m else "Cột phải"
                draft_slide["left_bullets"] = draft_left
                draft_slide["right_bullets"] = draft_right
            elif eff_layout == "kpi":
                draft_slide["kpis"] = draft_kpis
            elif eff_layout == "code" and code_m:
                draft_slide["code_block"] = {
                    "filename": self._unescape_json_str(fname_m.group(1))[:48] if fname_m else "snippet.py",
                    "language": (lang_m.group(1) if lang_m else "python")[:16],
                    "code": self._unescape_json_str(code_m.group(1))[:1400],
                }
        return {
            "slide_index": len(spans),
            "layout": layout_s,
            "title": title_s,
            "conclusion": concl_s,
            "blocks": blocks,
            "chars": len(self._buf),
            "draft_slide": draft_slide,
        }


def extract_stream_headlines(text: str, limit: int = 8) -> list[str]:
    """Bóc nhanh tiêu đề/mục slide đang xuất hiện trong stream Planner/Writer để Live View hiện sống."""
    out: list[str] = []
    seen: set[str] = set()
    for line in (text or "").splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^(?:#{1,3}\s*|\-\s*|\*\s*)?(?:slide|trang)\s*\d+\s*[:\-–|]\s*(.+)$", s, flags=re.IGNORECASE)
        cand = ""
        if m:
            cand = m.group(1).strip(" *|`")
        elif re.match(r"^\d{1,2}[\.\)]\s+\S+", s):
            cand = re.sub(r"^\d{1,2}[\.\)]\s+", "", s).strip(" *|`")
        elif s.startswith("|") and s.count("|") >= 4:
            cols = [c.strip(" *`") for c in s.strip("|").split("|")]
            if cols and cols[0].isdigit() and len(cols) >= 4:
                cand = cols[3] or cols[2]
        if cand and len(cand) >= 6 and cand.lower() not in seen and not cand.startswith("---"):
            seen.add(cand.lower())
            out.append(cand[:78])
            if len(out) >= limit:
                break
    return out


_BLOCK_LABELS = {
    "title": "Tiêu đề", "conclusion": "Kết luận", "bullets": "Ý chính",
    "left_bullets": "Cột trái", "right_bullets": "Cột phải", "kpis": "KPI",
    "chart": "Biểu đồ", "table": "Bảng", "steps": "Quy trình",
    "milestones": "Mốc thời gian", "risks": "Rủi ro", "graphic_spec": "Sơ đồ",
    "code_block": "Code", "spec_groups": "Thông số",
    "measurements": "Đo kiểm", "diagram": "Sơ đồ hệ thống", "layout": "Bố cục",
}


def changed_blocks(before: dict[str, Any] | None, after: dict[str, Any]) -> list[str]:
    """Khối vừa thêm/sửa giữa hai bản slide — để live view đánh dấu."""
    before = before or {}
    out = []
    for key, label in _BLOCK_LABELS.items():
        if after.get(key) and after.get(key) != before.get(key):
            out.append(label)
    return out
