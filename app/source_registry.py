"""Source Registry: quản lý nguồn tham chiếu có source_id, SHA-256, vai trò, ưu tiên, bật/tắt theo slide & trích dẫn truy ngược (SPEC 14 & 17)."""

from __future__ import annotations

import copy
import hashlib
from typing import Any, Optional

from app.code_context import CODE_EXTENSIONS

SOURCE_ROLES: dict[str, str] = {
    "primary": "Nội dung chính",
    "data": "Số liệu / KPI",
    "technical": "Tài liệu kỹ thuật",
    "code": "Mã nguồn cần giải thích",
    "style_reference": "Mẫu thiết kế (Style Reference)",
    "content_pptx": "PPTX nội dung",
    "regulation": "Quy định / Tiêu chuẩn",
}

MODE_ROLE_LABELS: dict[str, dict[str, str]] = {
    "edit_pptx": {
        "primary": "Đối chiếu sửa",
        "data": "Số liệu cập nhật",
        "technical": "Kỹ thuật đối chiếu",
        "code": "Code đối chiếu",
        "style_reference": "Ảnh mẫu giao diện",
        "content_pptx": "PPTX đối chiếu",
        "regulation": "Quy chuẩn áp dụng",
    },
    "create_from_files": {
        "primary": "Dữ kiện chính",
        "data": "Dữ kiện KPI/Bảng",
        "technical": "Dữ kiện kỹ thuật",
        "code": "Dữ kiện mã nguồn",
        "style_reference": "Chỉ lấy phong cách",
        "content_pptx": "Dữ kiện slide cũ",
        "regulation": "Tiêu chuẩn trích dẫn",
    },
    "create_from_text": {
        "primary": "Tham chiếu phụ",
        "data": "Số liệu bổ sung",
        "technical": "Gợi ý kỹ thuật",
        "code": "Code bổ sung",
        "style_reference": "Ảnh mẫu phong cách",
        "content_pptx": "Slide tham khảo",
        "regulation": "Chuẩn tham khảo",
    },
    "translate_pptx": {
        "primary": "Đối chiếu thuật ngữ",
        "data": "Bảng số liệu gốc",
        "technical": "Từ điển kỹ thuật",
        "code": "Thuật ngữ mã nguồn",
        "style_reference": "Ảnh tham khảo",
        "content_pptx": "Bản dịch mẫu",
        "regulation": "Quy chuẩn dịch",
    },
}


def get_mode_role_label(role: str, mode: str = "create_from_files") -> str:
    """Trả nhãn vai trò nguồn dễ hiểu theo từng chế độ làm việc."""
    norm_mode = "create_from_text" if mode == "create" else mode
    mode_map = MODE_ROLE_LABELS.get(norm_mode, {})
    return mode_map.get(role) or SOURCE_ROLES.get(role, "Nội dung chính")


def infer_source_role(filename: str, kind: str = "", explicit_role: str = "", extension: str = "") -> str:
    """Suy luận vai trò nguồn hợp lý nếu người dùng chưa chọn tay."""
    if explicit_role and explicit_role in SOURCE_ROLES:
        return explicit_role
    ext = (extension or "").strip().lower()
    if not ext and "." in (filename or ""):
        base = (filename or "").split(" (trong ")[0].strip()
        ext = ("." + base.rsplit(".", 1)[-1].lower()) if "." in base else ""
    if kind == "code" or ext in CODE_EXTENSIONS:
        return "code"
    if kind == "image" or ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "style_reference"
    if ext in (".csv", ".xlsx", ".xls"):
        return "data"
    if ext == ".pptx" or kind == "pptx":
        return "content_pptx"
    return "primary"


def normalize_source_entry(raw: dict[str, Any], index: int = 0) -> dict[str, Any]:
    """Chuẩn hóa 1 mục nguồn vào Source Registry (bảo toàn mọi trường cũ & nguồn gốc ZIP)."""
    entry = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    name = str(entry.get("name") or entry.get("filename") or f"Nguồn {index + 1}").strip()
    orig_name = str(entry.get("original_filename") or name.split(" (trong ")[0].strip() or name).strip()
    ext = str(entry.get("extension") or "").strip().lower()
    if not ext and "." in orig_name:
        ext = "." + orig_name.rsplit(".", 1)[-1].lower()

    content = str(entry.get("content") or entry.get("text") or "")
    sha = str(entry.get("sha256") or "").strip()
    if not sha:
        sha = hashlib.sha256(f"{name}:{content}".encode("utf-8")).hexdigest()

    sid = str(entry.get("source_id") or "").strip() or f"src_{sha[:10]}"
    role = infer_source_role(
        orig_name,
        kind=str(entry.get("kind") or ""),
        explicit_role=str(entry.get("role") or ""),
        extension=ext,
    )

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
    entry["original_filename"] = orig_name
    entry["extension"] = ext
    entry["sha256"] = sha
    entry["role"] = role
    entry["role_label"] = SOURCE_ROLES.get(role, "Nội dung chính")
    entry["priority"] = prio
    entry["enabled"] = entry.get("enabled", True) is not False
    entry["enabled_slides"] = enabled_slides
    entry["from_zip"] = bool(entry.get("from_zip", False))
    entry["archive_name"] = str(entry.get("archive_name") or "")
    entry["archive_path"] = str(entry.get("archive_path") or "")
    entry["source_path"] = str(entry.get("source_path") or "")
    entry["inner_path"] = str(entry.get("inner_path") or "")
    entry["origin_label"] = str(
        entry.get("origin_label") or (f"trong {entry['archive_name']}" if entry["archive_name"] else "")
    )
    entry.setdefault("locators", _extract_locators(entry))
    return entry


def _extract_locators(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Trích chỉ mục vị trí (page / sheet / slide / line_range) để truy ngược trích dẫn."""
    locators: list[dict[str, Any]] = []
    name = str(entry.get("original_filename") or entry.get("name") or entry.get("filename") or "")
    ext = str(entry.get("extension") or "").lower() or (("." + name.rsplit(".", 1)[-1].lower()) if "." in name else "")

    tables = entry.get("tables")
    if isinstance(tables, list):
        for tbl in tables[:12]:
            if isinstance(tbl, dict):
                rows_n = int(tbl.get("total_rows") or len(tbl.get("rows") or []))
                cols_n = len(tbl.get("headers") or [])
                locators.append(
                    {
                        "type": "sheet" if ext in (".xlsx", ".xls") else "table",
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
