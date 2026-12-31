"""Ghép system prompt theo từng bước: luật lõi + skill của bước + đúng các thẻ layout cần dùng.

Thêm layout/lĩnh vực mới = thêm một tệp .md trong `skills/cards/` hoặc `skills/domains/`,
không sửa mã. Thay model chỉ cần đổi cấu hình; skill và cổng kiểm giữ nguyên.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.templates import ALL_LAYOUTS

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"
DEFAULT_CARD_LAYOUTS = ("cover", "kpi", "chart", "table", "graphic", "image-caption", "tech-conclusion")
MAX_LAYOUT_CARDS = 9
_DOMAIN_HINTS = {
    "ai-vision": ("ai vision", "camera", "detection", "mAP", "bounding", "khuyết tật", "lỗi ngoại quan", "inference", "yolo"),
}


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def layouts_in(text: str) -> list[str]:
    """Các layout xuất hiện trong dàn ý, theo thứ tự gặp đầu tiên."""
    low = (text or "").lower()
    found = []
    for layout in ALL_LAYOUTS:
        m = re.search(rf"(?<![\w-]){re.escape(layout)}(?![\w-])", low)
        if m:
            found.append((m.start(), layout))
    return [name for _, name in sorted(found)]


def domains_in(text: str) -> list[str]:
    low = (text or "").lower()
    return [d for d, words in _DOMAIN_HINTS.items() if any(w.lower() in low for w in words)]


def compose_system_prompt(step: str, skill_body: str, *, outline: str = "",
                          skills_dir: Path = SKILLS_DIR) -> str:
    parts = [_read(skills_dir / "core" / "rules.md"), skill_body.strip()]
    for domain in domains_in(outline):
        parts.append(_read(skills_dir / "domains" / f"{domain}.md"))
    if step == "designer":
        wanted = layouts_in(outline) or list(DEFAULT_CARD_LAYOUTS)
        cards = [_read(skills_dir / "cards" / f"{name}.md") for name in wanted]
        parts.extend([c for c in cards if c][:MAX_LAYOUT_CARDS])
    return "\n\n---\n\n".join(p for p in parts if p)
