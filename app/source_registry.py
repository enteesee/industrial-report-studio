"""Source Registry: quản lý nguồn tham chiếu có source_id, SHA-256, vai trò, ưu tiên, bật/tắt theo slide & trích dẫn truy ngược (SPEC 14 & 17)."""

from __future__ import annotations

import copy
import hashlib
from typing import Any, Optional

SOURCE_ROLES: dict[str, str] = {
    "primary": "Nội dung chính",
    "data": "Số liệu / KPI",
    "technical": "Tài liệu kỹ thuật",
    "code": "Mã nguồn cần giải thích",
    "style_reference": "Mẫu thiết kế (Style Reference)",
    "content_pptx": "PPTX nội dung",
    "regulation": "Quy định / Tiêu chuẩn",
}


def infer_source_role(filename: str, kind: str = "", explicit_role: str = "") -> str:
    """Suy luận vai trò nguồn hợp lý nếu người dùng chưa chọn tay."""
    if explicit_role and explicit_role in SOURCE_ROLES:
        return explicit_role
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in (filename or "") else ""
    if kind == "code" or ext in (
        ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".h", ".cpp", ".hpp",
        ".cs", ".go", ".rs", ".html", ".css", ".json", ".yaml", ".yml", ".toml",
        ".sql", ".sh", ".bash", ".ps1",
    ):
        return "code"
    if kind == "image" or ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "style_reference"
    if ext in (".csv", ".xlsx"):
        return "data"
    if ext == ".pptx":
        return "content_pptx"
    return "primary"


def normalize_source_entry(raw: dict[str, Any], index: int = 0) -> dict[str, Any]:
    """Chuẩn hóa 1 mục nguồn vào Source Registry (bảo toàn mọi trường cũ)."""
    entry = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    name = str(entry.get("name") or entry.get("filename") or f"Nguồn {index + 1}").strip()
    content = str(entry.get("content") or entry.get("text") or "")
    sha = str(entry.get("sha256") or "").strip()
    if not sha:
        sha = hashlib.sha256(f"{name}:{content}".encode("utf-8")).hexdigest()

    sid = str(entry.get("source_id") or "").strip() or f"src_{sha[:10]}"
    role = infer_source_role(name, kind=str(entry.get("kind") or ""), explicit_role=str(entry.get("role") or ""))

    try:
        prio = max(1, min(3, int(entry.get("priority", 2))))
    except (TypeError, ValueError):
        prio = 2

    # Bật/tắt theo slide: None = áp dụng mọi slide; list[int] = chỉ bật cho các slide chỉ định
    enabled_slides = entry.get("enabled_slides")
    if isinstance(enabled_slides, list):
        clean_slides: list[int] = []
        for s_idx in enabled_slides:
            try:
                clean_slides.append(int(s_idx))
            except (TypeError, ValueError):
                continue
        enabled_slides = sorted(set(i for i in clean_slides if i >= 0))
    else:
        enabled_slides = None

    entry["source_id"] = sid
    entry["name"] = name
    entry["sha256"] = sha
    entry["role"] = role
    entry["role_label"] = SOURCE_ROLES.get(role, "Nội dung chính")
    entry["priority"] = prio
    entry["enabled"] = entry.get("enabled", True) is not False
    entry["enabled_slides"] = enabled_slides
    entry.setdefault("locators", _extract_locators(entry))
    return entry


def _extract_locators(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Trích chỉ mục vị trí (page / sheet / slide / line_range) để truy ngược trích dẫn."""
    locators: list[dict[str, Any]] = []
    name = str(entry.get("name") or entry.get("filename") or "")
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""

    tables = entry.get("tables")
    if isinstance(tables, list):
        for tbl in tables[:12]:
            if isinstance(tbl, dict):
                rows_n = int(tbl.get("total_rows") or len(tbl.get("rows") or []))
                cols_n = len(tbl.get("headers") or [])
                locators.append(
                    {
                        "type": "sheet" if ext == ".xlsx" else "table",
                        "label": str(tbl.get("name") or "Bảng"),
                        "range": f"R1C1:R{rows_n + 1}C{max(1, cols_n)}",
                    }
                )
    text = str(entry.get("content") or entry.get("text") or "")
    if ext == ".pdf" and "--- Trang " in text:
        pages = [line.strip("- ").strip() for line in text.splitlines() if line.startswith("--- Trang ")]
        for pg in pages[:50]:
            locators.append({"type": "page", "label": pg})
    elif ext == ".pptx" and "### Slide " in text:
        slides = [line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("### Slide ")]
        for sl in slides[:50]:
            locators.append({"type": "slide", "label": sl})
    elif entry.get("role") == "code" and text:
        total_lines = len(text.splitlines())
        locators.append({"type": "line_range", "label": f"L1-L{total_lines}"})
    return locators


def filter_sources_for_slide(
    sources: list[dict[str, Any]],
    slide_index: Optional[int] = None,
    *,
    exclude_roles: tuple[str, ...] = ("style_reference",),
) -> list[dict[str, Any]]:
    """
    Lọc nguồn tham chiếu theo trạng thái bật/tắt dự án, theo slide cụ thể và tách biệt
    PPTX/ảnh mẫu thiết kế (`style_reference`) khỏi nguồn nội dung (SPEC 14 & 17).
    """
    out: list[dict[str, Any]] = []
    for idx, raw in enumerate(sources or []):
        if not isinstance(raw, dict):
            continue
        norm = normalize_source_entry(raw, idx)
        if not norm["enabled"]:
            continue
        if norm["role"] in exclude_roles:
            continue
        if slide_index is not None and norm["enabled_slides"] is not None:
            if slide_index not in norm["enabled_slides"]:
                continue
        out.append(norm)
    out.sort(key=lambda x: (x["priority"], x["name"].lower()))
    return out


def build_source_manifest_entries(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tạo danh sách metadata nguồn gọn cho `manifest.json` (KHÔNG chứa nội dung tài liệu nhạy cảm)."""
    entries: list[dict[str, Any]] = []
    for idx, raw in enumerate(sources or []):
        if not isinstance(raw, dict):
            continue
        norm = normalize_source_entry(raw, idx)
        entries.append(
            {
                "source_id": norm["source_id"],
                "name": norm["name"],
                "sha256": norm["sha256"],
                "role": norm["role"],
                "priority": norm["priority"],
                "enabled": norm["enabled"],
                "enabled_slides": norm["enabled_slides"],
            }
        )
    return entries
