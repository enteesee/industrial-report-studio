"""Mẫu lệnh sửa sẵn & lưu Prompt Preset người dùng (SPEC 17 & 19)."""

from __future__ import annotations

import copy
import json
import os
import uuid
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir

BUILTIN_PROMPT_PRESETS: list[dict[str, Any]] = [
    {
        "id": "cmd_update_numbers",
        "name": "Cập nhật số liệu",
        "mode": "edit_pptx",
        "prompt": "Cập nhật toàn bộ số liệu KPI, bảng và biểu đồ theo nguồn dữ liệu mới nhất; giữ nguyên bố cục và ghi rõ nguồn trích dẫn.",
        "builtin": True,
    },
    {
        "id": "cmd_rewrite_clear",
        "name": "Viết lại dễ hiểu",
        "mode": "edit_pptx",
        "prompt": "Viết lại nội dung súc tích, rõ kết luận điều hành, bỏ câu rườm rà nhưng giữ nguyên 100% số liệu và mã thiết bị.",
        "builtin": True,
    },
    {
        "id": "cmd_code_guide",
        "name": "Hướng dẫn từ code",
        "mode": "edit_pptx",
        "prompt": "Đọc mã nguồn tham chiếu, giải thích mục đích, tham số chính, luồng xử lý và ví dụ sử dụng; trình bày bằng layout `code` giữ đúng thụt lề và thêm sơ đồ luồng `process` nếu cần.",
        "builtin": True,
    },
    {
        "id": "cmd_apply_style",
        "name": "Đổi phong cách theo mẫu",
        "mode": "edit_pptx",
        "prompt": "Áp dụng phong cách thị giác từ ảnh/PPTX mẫu tham chiếu (bảng màu, tương phản, mật độ) nhưng giữ nguyên toàn bộ nội dung và số liệu gốc.",
        "builtin": True,
    },
    {
        "id": "cmd_shorten",
        "name": "Rút gọn súc tích",
        "mode": "edit_pptx",
        "prompt": "Rút gọn văn bản xuống tối đa 4 bullet ngắn/slide để tránh tràn chữ, đưa chi tiết giải thích xuống speaker notes.",
        "builtin": True,
    },
    {
        "id": "cmd_expand_detail",
        "name": "Mở rộng chi tiết kỹ thuật",
        "mode": "edit_pptx",
        "prompt": "Bổ sung phân tích nguyên nhân gốc 4M1E, thông số kỹ thuật đối chiếu từ tài liệu nguồn và kế hoạch hành động kèm Owner/Deadline.",
        "builtin": True,
    },
    {
        "id": "cmd_glossary_fix",
        "name": "Chuẩn hóa thuật ngữ",
        "mode": "translate_pptx",
        "prompt": "Chuẩn hóa toàn bộ thuật ngữ kỹ thuật theo Glossary đã cấu hình, không dịch mã thiết bị và đơn vị đo.",
        "builtin": True,
    },
    {
        "id": "cmd_split_slide",
        "name": "Tách slide dài",
        "mode": "edit_pptx",
        "prompt": "Tách slide đang quá dày thành 2 slide cân đối, mỗi slide có câu kết luận riêng và không tràn chữ.",
        "builtin": True,
    },
]


def get_prompt_presets_path() -> Path:
    override = os.environ.get("IRS_PROMPT_PRESETS_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return get_config_dir() / "prompt_presets.json"


def _load_custom(path: Optional[Path] = None) -> list[dict[str, Any]]:
    p = path or get_prompt_presets_path()
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, dict) and x.get("id")]
    except (OSError, json.JSONDecodeError):
        return []
    return []


def _write_custom(items: list[dict[str, Any]], path: Optional[Path] = None) -> None:
    p = path or get_prompt_presets_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def list_prompt_presets(*, mode: str = "", path: Optional[Path] = None) -> list[dict[str, Any]]:
    all_items = copy.deepcopy(BUILTIN_PROMPT_PRESETS) + _load_custom(path)
    if mode:
        return [it for it in all_items if it.get("mode") in ("", "all", mode)]
    return all_items


def save_prompt_preset(
    name: str,
    prompt: str,
    *,
    mode: str = "all",
    preset_id: Optional[str] = None,
    path: Optional[Path] = None,
) -> dict[str, Any]:
    clean_name = (name or "").strip()[:80]
    clean_prompt = (prompt or "").strip()
    if not clean_name or not clean_prompt:
        raise ValueError("Tên mẫu lệnh và nội dung prompt không được để trống.")
    items = _load_custom(path)
    pid = (preset_id or "").strip()
    if pid:
        for it in items:
            if it.get("id") == pid:
                it["name"] = clean_name
                it["prompt"] = clean_prompt
                it["mode"] = mode or "all"
                _write_custom(items, path)
                return it
    new_item = {
        "id": pid or f"ppr_{uuid.uuid4().hex[:8]}",
        "name": clean_name,
        "mode": mode or "all",
        "prompt": clean_prompt,
        "builtin": False,
    }
    items.append(new_item)
    _write_custom(items, path)
    return new_item


def delete_prompt_preset(preset_id: str, *, path: Optional[Path] = None) -> bool:
    items = _load_custom(path)
    kept = [it for it in items if it.get("id") != preset_id]
    if len(kept) == len(items):
        return False
    _write_custom(kept, path)
    return True
