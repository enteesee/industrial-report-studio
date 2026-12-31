"""Quản lý Skill .md chuẩn Agent Skills (YAML frontmatter, import/export, progressive disclosure, an toàn không chạy code) — SPEC 20 & 21."""

from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir
from app.token_budget import estimate_tokens_heuristic

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILLS_DIR = PROJECT_ROOT / "skills"

SKILL_WARN_TOKENS = 3600

STEP_TO_SKILL_PREFIX = {
    "planner": "01-",
    "analyst": "02-",
    "writer": "03-",
    "designer": "04-",
    "qa": "05-",
    "video": "06-",
}

# 5 khe chọn kỹ năng gọn theo loại slide / chức năng trong UI
SKILL_SLOTS: tuple[dict[str, Any], ...] = (
    {
        "key": "planner",
        "label": "Dàn ý / Bìa",
        "short_label": "Dàn ý",
        "slide_types": ("cover", "agenda", "section"),
        "default_skill_id": "01-ppt-master-workflow",
        "hint": "Áp dụng cho bước lập dàn ý & slide bìa/mục lục",
    },
    {
        "key": "analyst",
        "label": "Số liệu / KPI / Biểu đồ",
        "short_label": "Số liệu",
        "slide_types": ("kpi", "chart", "table", "measurement", "tolerance-table"),
        "default_skill_id": "02-data-analysis",
        "hint": "Áp dụng cho phân tích số liệu & slide KPI, biểu đồ, bảng, đo kiểm",
    },
    {
        "key": "writer",
        "label": "Nội dung / Kỹ thuật",
        "short_label": "Nội dung",
        "slide_types": (
            "two-col",
            "comparison",
            "process",
            "timeline",
            "risk-action",
            "conclusion",
            "code",
            "spec-sheet",
            "system-diagram",
            "callout",
            "fmea",
            "tech-conclusion",
            "appendix",
        ),
        "default_skill_id": "03-industrial-report-writing",
        "hint": "Áp dụng cho biên tập nội dung, quy trình, kỹ thuật, rủi ro & kết luận",
    },
    {
        "key": "designer",
        "label": "Thiết kế / Bố cục",
        "short_label": "Thiết kế",
        "slide_types": ("all",),
        "default_skill_id": "04-presentation-design",
        "hint": "Áp dụng khi dựng JSON Slide IR & bố cục trực quan cho mọi slide",
    },
    {
        "key": "video",
        "label": "Video 3D / Dashboard / Game",
        "short_label": "Video",
        "slide_types": ("video",),
        "default_skill_id": "06-video-3d-dashboard-game",
        "hint": "Storyboard video kỹ thuật, mô phỏng 3D, dashboard, game huấn luyện",
    },
    {
        "key": "qa",
        "label": "Kiểm định QC",
        "short_label": "QC",
        "slide_types": ("qa",),
        "default_skill_id": "05-qc-review",
        "hint": "Áp dụng cho bước kiểm định & rà soát chất lượng slide",
    },
)

DEFAULT_SKILL_ASSIGNMENTS: dict[str, str] = {
    slot["key"]: str(slot["default_skill_id"]) for slot in SKILL_SLOTS
}

SKILL_SHORT_LABELS: dict[str, str] = {
    "01-ppt-master-workflow": "01 · Dàn ý & Storytelling",
    "02-data-analysis": "02 · Phân tích KPI & Dữ liệu",
    "03-industrial-report-writing": "03 · Biên tập Điều hành & Kỹ thuật",
    "04-presentation-design": "04 · Thiết kế Slide IR & Bố cục",
    "05-qc-review": "05 · Kiểm định QC & Rubric",
    "06-video-3d-dashboard-game": "06 · Video 3D & Dashboard",
}

ALL_SKILL_STEPS = ("planner", "analyst", "writer", "designer", "qa", "translate", "style", "video", "all")
ALL_SKILL_MODES = ("create_from_text", "create_from_files", "edit_pptx", "translate_pptx", "create_video", "all")


def get_user_skills_dir(user_skills_dir: Optional[Path] = None) -> Path:
    if user_skills_dir is not None:
        base = Path(user_skills_dir)
    else:
        override = os.environ.get("IRS_USER_SKILLS_DIR", "").strip()
        base = Path(override).expanduser() if override else (get_config_dir() / "skills")
    base.mkdir(parents=True, exist_ok=True)
    return base


def _get_state_path(user_skills_dir: Optional[Path] = None) -> Path:
    return get_user_skills_dir(user_skills_dir) / "_skills_state.json"


def _load_state(user_skills_dir: Optional[Path] = None) -> dict[str, dict[str, Any]]:
    path = _get_state_path(user_skills_dir)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_state(state: dict[str, dict[str, Any]], user_skills_dir: Optional[Path] = None) -> None:
    path = _get_state_path(user_skills_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def parse_agent_skill_markdown(raw_text: str, fallback_filename: str = "skill.md") -> dict[str, Any]:
    """
    Phân tích file skill `.md` chuẩn Agent Skills (YAML frontmatter `--- ... ---` + thân Markdown).
    - Không có frontmatter vẫn nhận bình thường, tự suy `name` và `description`.
    - Kiểm tra lỗi định dạng và cảnh báo skill quá dài (> SKILL_WARN_TOKENS).
    - TUYỆT ĐỐI không thực thi bất kỳ đoạn mã/script nào trong skill (SPEC 20).
    """
    text = (raw_text or "").replace("\r\n", "\n")
    frontmatter: dict[str, Any] = {}
    body = text
    has_frontmatter = False
    errors: list[str] = []
    warnings: list[str] = []

    if text.startswith("---\n") or text.strip().startswith("---\n"):
        stripped = text.lstrip("\ufeff")
        if stripped.startswith("---\n"):
            end_idx = stripped.find("\n---\n", 4)
            end_eof = stripped.endswith("\n---") and end_idx == -1
            if end_idx != -1 or end_eof:
                has_frontmatter = True
                fm_block = stripped[4:end_idx] if end_idx != -1 else stripped[4:-4]
                body = stripped[end_idx + 5 :] if end_idx != -1 else ""
                cur_nested_key: Optional[str] = None
                for ln_no, raw_line in enumerate(fm_block.splitlines(), start=2):
                    line = raw_line.rstrip()
                    if not line.strip() or line.strip().startswith("#"):
                        continue
                    if line.startswith("  ") and cur_nested_key:
                        sub = line.strip()
                        if sub.startswith("- "):
                            val = sub[2:].strip().strip("\"'")
                            if not isinstance(frontmatter.get(cur_nested_key), list):
                                frontmatter[cur_nested_key] = []
                            frontmatter[cur_nested_key].append(val)
                        elif ":" in sub:
                            sk, sv = sub.split(":", 1)
                            if not isinstance(frontmatter.get(cur_nested_key), dict):
                                frontmatter[cur_nested_key] = {}
                            frontmatter[cur_nested_key][sk.strip()] = sv.strip().strip("\"'")
                        continue
                    cur_nested_key = None
                    if ":" not in line:
                        errors.append(f"Dòng {ln_no} frontmatter sai cú pháp YAML (`thiếu dấu ':'`): {line[:60]}")
                        continue
                    k, v = line.split(":", 1)
                    key = k.strip()
                    val_str = v.strip()
                    if not key:
                        errors.append(f"Dòng {ln_no} frontmatter thiếu tên trường.")
                        continue
                    if val_str == "":
                        frontmatter[key] = {}
                        cur_nested_key = key
                    elif val_str.startswith("[") and val_str.endswith("]"):
                        inner = val_str[1:-1].strip()
                        frontmatter[key] = [
                            x.strip().strip("\"'") for x in inner.split(",") if x.strip()
                        ]
                    elif val_str.lower() in ("true", "false"):
                        frontmatter[key] = val_str.lower() == "true"
                    else:
                        cleaned_v = val_str.strip("\"'")
                        if re.fullmatch(r"-?\d+", cleaned_v):
                            frontmatter[key] = int(cleaned_v)
                        else:
                            frontmatter[key] = cleaned_v
            else:
                errors.append("Mở frontmatter '---' nhưng thiếu dấu đóng '---'.")

    if not body.strip():
        errors.append("Nội dung chỉ dẫn Markdown của skill đang trống.")

    inferred_title, inferred_desc = _extract_title_and_summary(body, Path(fallback_filename).stem)
    name = str(frontmatter.get("name") or inferred_title).strip() or Path(fallback_filename).stem
    description = str(frontmatter.get("description") or inferred_desc or f"Skill hướng dẫn {name}").strip()
    license_str = str(frontmatter.get("license") or "").strip()
    compatibility = str(frontmatter.get("compatibility") or "").strip()
    metadata = frontmatter.get("metadata") if isinstance(frontmatter.get("metadata"), dict) else {}

    # Bước & chế độ áp dụng
    raw_steps = frontmatter.get("steps") or frontmatter.get("step")
    if isinstance(raw_steps, list) and raw_steps:
        steps = [str(s).strip().lower() for s in raw_steps if str(s).strip()]
    elif isinstance(raw_steps, str) and raw_steps.strip():
        steps = [s.strip().lower() for s in raw_steps.split(",") if s.strip()]
    else:
        guessed = _guess_step(fallback_filename)
        steps = [guessed] if guessed != "custom" else ["all"]

    raw_modes = frontmatter.get("modes") or frontmatter.get("mode")
    if isinstance(raw_modes, list) and raw_modes:
        modes = [str(m).strip().lower() for m in raw_modes if str(m).strip()]
    elif isinstance(raw_modes, str) and raw_modes.strip():
        modes = [m.strip().lower() for m in raw_modes.split(",") if m.strip()]
    else:
        modes = ["all"]

    try:
        priority = int(frontmatter.get("priority", 50))
    except (TypeError, ValueError):
        priority = 50
    priority = max(1, min(999, priority))

    est_tokens = estimate_tokens_heuristic(body)
    if est_tokens > SKILL_WARN_TOKENS:
        warnings.append(
            f"Skill khá dài (~{est_tokens:,} token > ngưỡng khuyến nghị {SKILL_WARN_TOKENS:,}); "
            "nên rút gọn để tránh tốn token mỗi lượt gọi."
        )
    if not has_frontmatter:
        warnings.append("Không có YAML frontmatter chuẩn Agent Skills — đã tự suy tên & mô tả (vẫn dùng bình thường).")

    return {
        "name": name,
        "description": description,
        "license": license_str,
        "compatibility": compatibility,
        "metadata": metadata,
        "steps": steps,
        "modes": modes,
        "priority": priority,
        "has_frontmatter": has_frontmatter,
        "body": body.strip(),
        "raw_markdown": text,
        "estimated_tokens": est_tokens,
        "errors": errors,
        "warnings": warnings,
        "valid": len(errors) == 0,
    }


def validate_skill_markdown(raw_text: str, filename: str = "skill.md") -> dict[str, Any]:
    parsed = parse_agent_skill_markdown(raw_text, fallback_filename=filename)
    return {
        "valid": parsed["valid"],
        "errors": parsed["errors"],
        "warnings": parsed["warnings"],
        "has_frontmatter": parsed["has_frontmatter"],
        "estimated_tokens": parsed["estimated_tokens"],
        "name": parsed["name"],
        "description": parsed["description"],
    }


def _extract_title_and_summary(content: str, fallback_name: str) -> tuple[str, str]:
    title = fallback_name
    summary_lines: list[str] = []
    for line in (content or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("# ") and title == fallback_name:
            title = stripped[2:].strip()
            continue
        if stripped.startswith("#"):
            continue
        summary_lines.append(stripped)
        if len(summary_lines) >= 2:
            break
    summary = " ".join(summary_lines)[:220]
    return title, summary


def _guess_step(filename: str) -> str:
    for step, prefix in STEP_TO_SKILL_PREFIX.items():
        if filename.startswith(prefix):
            return step
    return "custom"


@dataclass
class SkillInfo:
    id: str
    filename: str
    step: str
    title: str
    summary: str
    content: str
    path: str
    name: str = ""
    description: str = ""
    source: str = "builtin"  # "builtin" | "user"
    enabled: bool = True
    priority: int = 50
    steps: list[str] = field(default_factory=list)
    modes: list[str] = field(default_factory=lambda: ["all"])
    license: str = ""
    compatibility: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    estimated_tokens: int = 0
    has_frontmatter: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    raw_markdown: str = ""

    def to_dict(self, include_content: bool = True) -> dict[str, Any]:
        """Hỗ trợ progressive disclosure: `include_content=False` chỉ trả metadata nhẹ (name + description + token)."""
        data: dict[str, Any] = {
            "id": self.id,
            "filename": self.filename,
            "step": self.step,
            "steps": list(self.steps),
            "modes": list(self.modes),
            "name": self.name or self.title,
            "title": self.title,
            "description": self.description or self.summary,
            "summary": self.summary,
            "source": self.source,
            "source_label": "Tích hợp sẵn" if self.source == "builtin" else "Người dùng nạp",
            "enabled": self.enabled,
            "priority": self.priority,
            "license": self.license,
            "compatibility": self.compatibility,
            "metadata": dict(self.metadata),
            "path": self.path,
            "chars": len(self.content),
            "estimated_tokens": self.estimated_tokens,
            "has_frontmatter": self.has_frontmatter,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "valid": len(self.errors) == 0,
        }
        if include_content:
            data["content"] = self.content
            data["raw_markdown"] = self.raw_markdown or self.content
        return data


_SKILL_PARSE_CACHE: dict[str, tuple[int, int, str, dict[str, Any]]] = {}


def _build_skill_info(
    md_file: Path,
    *,
    source: str,
    state: dict[str, dict[str, Any]],
) -> SkillInfo:
    # Cache parse theo (mtime, size): skillsList trong QML được đọc lại mỗi
    # lần binding cập nhật, không đọc+parse lại toàn bộ .md từ đĩa mỗi lần.
    cache_key = str(md_file)
    stat = md_file.stat()
    cached = _SKILL_PARSE_CACHE.get(cache_key)
    if cached is not None and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
        raw, parsed = cached[2], cached[3]
    else:
        raw = md_file.read_text(encoding="utf-8", errors="replace")
        parsed = parse_agent_skill_markdown(raw, fallback_filename=md_file.name)
        _SKILL_PARSE_CACHE[cache_key] = (stat.st_mtime_ns, stat.st_size, raw, parsed)
    sid = f"user_{md_file.stem}" if source == "user" else md_file.stem
    st = state.get(sid) or {}

    enabled = bool(st.get("enabled", True))
    priority = int(st.get("priority", parsed["priority"]))
    steps = parsed["steps"]
    primary_step = steps[0] if steps else _guess_step(md_file.name)
    body = parsed["body"] or raw

    return SkillInfo(
        id=sid,
        filename=md_file.name,
        step=primary_step,
        title=parsed["name"],
        summary=parsed["description"],
        content=body,
        path=str(md_file),
        name=parsed["name"],
        description=parsed["description"],
        source=source,
        enabled=enabled,
        priority=priority,
        steps=steps,
        modes=parsed["modes"],
        license=parsed["license"],
        compatibility=parsed["compatibility"],
        metadata=parsed["metadata"],
        estimated_tokens=parsed["estimated_tokens"],
        has_frontmatter=parsed["has_frontmatter"],
        errors=parsed["errors"],
        warnings=parsed["warnings"],
        raw_markdown=raw,
    )


def list_skills(
    skills_dir: Optional[Path] = None,
    *,
    user_skills_dir: Optional[Path] = None,
    include_user: bool = True,
) -> list[SkillInfo]:
    """Đọc toàn bộ skill tích hợp (`skills/*.md`) + skill user nạp ngoài repo, sắp theo thứ tự ưu tiên."""
    state = _load_state(user_skills_dir)
    skills: list[SkillInfo] = []

    directory = skills_dir or DEFAULT_SKILLS_DIR
    if directory.exists():
        for md_file in sorted(directory.glob("*.md")):
            try:
                skills.append(_build_skill_info(md_file, source="builtin", state=state))
            except OSError:
                continue  # 1 file hỏng không được làm sập toàn bộ thư viện skill

    if include_user:
        u_dir = get_user_skills_dir(user_skills_dir)
        if u_dir.exists():
            for md_file in sorted(u_dir.glob("*.md")):
                try:
                    skills.append(_build_skill_info(md_file, source="user", state=state))
                except OSError:
                    continue

    skills.sort(key=lambda s: (s.priority, 0 if s.source == "builtin" else 1, s.filename))
    return skills


def list_skills_metadata(
    skills_dir: Optional[Path] = None,
    *,
    user_skills_dir: Optional[Path] = None,
) -> list[dict[str, Any]]:
    """Progressive disclosure (SPEC 20): chỉ trả danh sách metadata nhẹ (name + description + token), không nạp thân."""
    return [
        sk.to_dict(include_content=False)
        for sk in list_skills(skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    ]


def get_skill_by_id(
    skill_id: str,
    *,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> Optional[SkillInfo]:
    for sk in list_skills(skills_dir=skills_dir, user_skills_dir=user_skills_dir):
        if sk.id == skill_id:
            return sk
    return None


def get_skill_for_step(
    step: str,
    skills_dir: Optional[Path] = None,
    *,
    user_skills_dir: Optional[Path] = None,
    mode: str = "all",
    skill_assignments: Optional[dict[str, str]] = None,
) -> SkillInfo:
    """
    Lấy skill cho một bước trong pipeline (progressive disclosure: chỉ nạp thân skill của bước đang chạy).
    Ưu tiên lựa chọn người dùng trong `skill_assignments[step]`; nếu có skill user bổ sung bật cho cùng bước/chế độ,
    tự động ghép theo thứ tự ưu tiên.
    """
    step_low = step.lower()
    prefix = STEP_TO_SKILL_PREFIX.get(step_low)
    all_skills = list_skills(skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    by_id = {sk.id: sk for sk in all_skills}

    # 1. Nếu người dùng chọn tường minh 1 kỹ năng cho khe bước này -> áp dụng thật vào prompt!
    assigned_id = ""
    if isinstance(skill_assignments, dict):
        assigned_id = str(skill_assignments.get(step_low) or "").strip()

    # Gán đúng bằng mặc định nghĩa là "tự động": không được che mất skill người dùng thêm vào cùng bước.
    if assigned_id == DEFAULT_SKILL_ASSIGNMENTS.get(step_low):
        assigned_id = ""
    if assigned_id and assigned_id != "auto" and assigned_id in by_id:
        chosen = by_id[assigned_id]
        # Với bước xuất JSON bắt buộc (designer/qa), nếu người dùng chọn kỹ năng khác (vd 02-data-analysis),
        # đặt kỹ năng người dùng chọn lên đầu ưu tiên và giữ lại khung schema JSON lõi của bước để không vỡ output.
        default_id = DEFAULT_SKILL_ASSIGNMENTS.get(step_low, "")
        if step_low in ("designer", "qa") and assigned_id != default_id and default_id in by_id:
            schema_sk = by_id[default_id]
            combined = (
                f"<!-- Kỹ năng ưu tiên do người dùng chọn: {chosen.name} ({chosen.filename}) -->\n"
                f"{chosen.content}\n\n---\n\n"
                f"<!-- Chuẩn đầu ra JSON bắt buộc ({schema_sk.filename}) -->\n"
                f"{schema_sk.content}"
            )
            merged = copy.deepcopy(chosen)
            merged.content = combined
            merged.estimated_tokens = estimate_tokens_heuristic(combined)
            return merged
        return copy.deepcopy(chosen)

    matched: list[SkillInfo] = []
    for sk in all_skills:
        if not sk.enabled or not sk.content.strip():
            continue
        step_match = (step_low in sk.steps) or ("all" in sk.steps) or (prefix is not None and sk.filename.startswith(prefix))
        mode_match = ("all" in sk.modes) or (mode in sk.modes) or (mode == "all")
        if step_match and mode_match:
            matched.append(sk)

    if not matched and prefix:
        # Fallback tìm skill tích hợp theo prefix nếu user tắt nhầm toàn bộ
        for sk in all_skills:
            if sk.filename.startswith(prefix):
                return sk

    if not matched:
        raise FileNotFoundError(
            f"Không tìm thấy file skill cho bước '{step}' trong thư mục {skills_dir or DEFAULT_SKILLS_DIR}"
        )

    primary = matched[0]
    if len(matched) == 1:
        return primary

    combined_body = "\n\n---\n\n".join(
        f"<!-- Skill: {s.name} ({s.source}) -->\n{s.content}" for s in matched
    )
    merged = copy.deepcopy(primary)
    merged.content = combined_body
    merged.estimated_tokens = estimate_tokens_heuristic(combined_body)
    return merged


def get_skill_display_label(skill_id: str, skills: Optional[list[SkillInfo]] = None) -> str:
    """Tên ngắn gọn tiếng Việt của kỹ năng để hiện gọn trên UI và Nhật ký."""
    sid = str(skill_id or "").strip()
    if sid in SKILL_SHORT_LABELS:
        return SKILL_SHORT_LABELS[sid]
    if skills:
        for sk in skills:
            if sk.id == sid:
                return sk.name or sk.filename
    return sid or "Tự động"


def resolve_slot_for_layout(layout: str) -> str:
    """Ánh xạ layout slide về khe chức năng tương ứng (planner | analyst | writer)."""
    low = str(layout or "agenda").strip().lower()
    for slot in SKILL_SLOTS:
        key = str(slot["key"])
        if key in ("planner", "analyst", "writer") and low in slot["slide_types"]:
            return key
    return "writer"


def resolve_skills_for_slide(
    layout: str,
    *,
    skill_assignments: Optional[dict[str, str]] = None,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Xác định kỹ năng đang áp dụng cho một slide cụ thể (dùng cho prompt Designer & Log từng slide)."""
    all_skills = list_skills(skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    slot_key = resolve_slot_for_layout(layout)
    assign = dict(DEFAULT_SKILL_ASSIGNMENTS)
    if isinstance(skill_assignments, dict):
        for k, v in skill_assignments.items():
            if k in assign and str(v or "").strip() and str(v).strip() != "auto":
                assign[k] = str(v).strip()

    content_skill_id = assign.get(slot_key, DEFAULT_SKILL_ASSIGNMENTS[slot_key])
    design_skill_id = assign.get("designer", DEFAULT_SKILL_ASSIGNMENTS["designer"])
    content_label = get_skill_display_label(content_skill_id, all_skills)
    design_label = get_skill_display_label(design_skill_id, all_skills)
    if content_skill_id == design_skill_id:
        combined_label = content_label
    else:
        combined_label = f"{content_label} + {design_label}"
    return {
        "slot_key": slot_key,
        "content_skill_id": content_skill_id,
        "design_skill_id": design_skill_id,
        "content_skill_label": content_label,
        "design_skill_label": design_label,
        "display_label": combined_label,
    }


def build_slide_type_skill_guidance(
    skill_assignments: Optional[dict[str, str]] = None,
    *,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> str:
    """Tạo khối chỉ dẫn ngắn gọn (ít token) ánh xạ kỹ năng theo loại slide để đưa thật vào prompt Designer."""
    all_skills = list_skills(skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    by_id = {sk.id: sk for sk in all_skills}
    assign = dict(DEFAULT_SKILL_ASSIGNMENTS)
    if isinstance(skill_assignments, dict):
        for k, v in skill_assignments.items():
            if k in assign and str(v or "").strip() and str(v).strip() != "auto":
                assign[k] = str(v).strip()

    lines = ["=== KỸ NĂNG ÁP DỤNG THEO LOẠI SLIDE / CHỨC NĂNG (NGƯỜI DÙNG CHỌN) ==="]
    for slot in SKILL_SLOTS:
        key = str(slot["key"])
        sid = assign.get(key, str(slot["default_skill_id"]))
        sk = by_id.get(sid)
        sk_name = get_skill_display_label(sid, all_skills)
        sk_desc = (sk.description if sk else "")[:140]
        lines.append(f"- {slot['label']} → [{sk_name}] ({sid}): {sk_desc}")
    return "\n".join(lines)


def list_skill_slots_with_selection(
    skill_assignments: Optional[dict[str, str]] = None,
    *,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> list[dict[str, Any]]:
    """Trả về 5 khe chọn kỹ năng kèm kỹ năng đang chọn & danh sách lựa chọn gọn cho UI."""
    all_skills = list_skills(skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    options = [
        {
            "id": sk.id,
            "label": get_skill_display_label(sk.id, all_skills),
            "name": sk.name,
            "filename": sk.filename,
            "enabled": sk.enabled,
        }
        for sk in all_skills
    ]
    assign = dict(DEFAULT_SKILL_ASSIGNMENTS)
    if isinstance(skill_assignments, dict):
        for k, v in skill_assignments.items():
            if k in assign and str(v or "").strip() and str(v).strip() != "auto":
                assign[k] = str(v).strip()

    result: list[dict[str, Any]] = []
    for slot in SKILL_SLOTS:
        key = str(slot["key"])
        sel_id = assign.get(key, str(slot["default_skill_id"]))
        result.append(
            {
                "key": key,
                "label": str(slot["label"]),
                "short_label": str(slot["short_label"]),
                "hint": str(slot["hint"]),
                "selected_skill_id": sel_id,
                "selected_skill_label": get_skill_display_label(sel_id, all_skills),
                "default_skill_id": str(slot["default_skill_id"]),
                "options": options,
            }
        )
    return result


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _safe_skill_filename(name: str) -> str:
    stem = Path(name or "custom-skill").stem
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._").lower()
    cleaned = cleaned[:60] or "custom-skill"
    return f"{cleaned}.md"


def import_skill_markdown(
    filename: str,
    raw_markdown: str,
    *,
    user_skills_dir: Optional[Path] = None,
    overwrite: bool = False,
) -> SkillInfo:
    """Import 1 file skill `.md` vào thư mục user ngoài repo (SPEC 20)."""
    parsed = parse_agent_skill_markdown(raw_markdown, fallback_filename=filename)
    if not parsed["body"].strip():
        raise ValueError("File skill rỗng, không thể import.")
    u_dir = get_user_skills_dir(user_skills_dir)
    target_name = _safe_skill_filename(filename or parsed["name"])
    dest = u_dir / target_name
    if dest.exists() and not overwrite:
        stem = dest.stem
        idx = 2
        while (u_dir / f"{stem}-{idx}.md").exists():
            idx += 1
        dest = u_dir / f"{stem}-{idx}.md"

    _atomic_write(dest, raw_markdown)
    state = _load_state(user_skills_dir)
    return _build_skill_info(dest, source="user", state=state)


def import_skill_files(
    paths: list[str | Path],
    *,
    user_skills_dir: Optional[Path] = None,
) -> tuple[list[SkillInfo], list[str]]:
    imported: list[SkillInfo] = []
    errors: list[str] = []
    for raw_p in paths:
        p = Path(raw_p)
        if p.suffix.lower() != ".md":
            errors.append(f"{p.name}: chỉ hỗ trợ import file Markdown (.md).")
            continue
        try:
            text = p.read_text(encoding="utf-8")
            sk = import_skill_markdown(p.name, text, user_skills_dir=user_skills_dir)
            imported.append(sk)
        except Exception as exc:
            errors.append(f"{p.name}: {exc}")
    return imported, errors


def save_skill_edit(
    skill_id: str,
    raw_markdown: str,
    *,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> SkillInfo:
    """Sửa nội dung skill trong app (skill user ghi thẳng; sửa skill tích hợp tạo bản sao user override)."""
    existing = get_skill_by_id(skill_id, skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    if existing is None:
        raise FileNotFoundError(f"Không tìm thấy skill '{skill_id}'.")
    parsed = parse_agent_skill_markdown(raw_markdown, fallback_filename=existing.filename)
    if not parsed["body"].strip():
        raise ValueError("Nội dung skill không được để trống.")

    if existing.source == "user":
        path = Path(existing.path)
        _atomic_write(path, raw_markdown)
        return _build_skill_info(path, source="user", state=_load_state(user_skills_dir))

    # Không ghi đè file tích hợp trong repo nếu cần giữ nguyên; tạo bản sao user & tắt bản gốc
    u_dir = get_user_skills_dir(user_skills_dir)
    dest = u_dir / existing.filename
    _atomic_write(dest, raw_markdown)
    state = _load_state(user_skills_dir)
    state.setdefault(existing.id, {})["enabled"] = False
    _save_state(state, user_skills_dir)
    return _build_skill_info(dest, source="user", state=state)


def duplicate_skill(
    skill_id: str,
    *,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> SkillInfo:
    existing = get_skill_by_id(skill_id, skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    if existing is None:
        raise FileNotFoundError(f"Không tìm thấy skill '{skill_id}'.")
    copy_name = f"{Path(existing.filename).stem}-copy.md"
    return import_skill_markdown(copy_name, existing.raw_markdown or existing.content, user_skills_dir=user_skills_dir)


def delete_skill(
    skill_id: str,
    *,
    user_skills_dir: Optional[Path] = None,
) -> bool:
    """Chỉ xóa skill người dùng nạp (không bao giờ xóa skill tích hợp trong repo)."""
    existing = get_skill_by_id(skill_id, user_skills_dir=user_skills_dir)
    if existing is None or existing.source != "user":
        return False
    try:
        Path(existing.path).unlink()
        state = _load_state(user_skills_dir)
        if skill_id in state:
            state.pop(skill_id, None)
            _save_state(state, user_skills_dir)
        return True
    except OSError:
        return False


def export_skill_markdown(
    skill_id: str,
    *,
    skills_dir: Optional[Path] = None,
    user_skills_dir: Optional[Path] = None,
) -> tuple[str, str]:
    """Xuất nguyên văn file `.md` (khớp nội dung vòng tròn khi import lại — SPEC 20)."""
    existing = get_skill_by_id(skill_id, skills_dir=skills_dir, user_skills_dir=user_skills_dir)
    if existing is None:
        raise FileNotFoundError(f"Không tìm thấy skill '{skill_id}'.")
    return existing.filename, (existing.raw_markdown or existing.content)


def set_skill_enabled(
    skill_id: str,
    enabled: bool,
    *,
    user_skills_dir: Optional[Path] = None,
) -> None:
    state = _load_state(user_skills_dir)
    state.setdefault(skill_id, {})["enabled"] = bool(enabled)
    _save_state(state, user_skills_dir)


def set_skill_priority(
    skill_id: str,
    priority: int,
    *,
    user_skills_dir: Optional[Path] = None,
) -> None:
    state = _load_state(user_skills_dir)
    state.setdefault(skill_id, {})["priority"] = max(1, min(999, int(priority)))
    _save_state(state, user_skills_dir)


def is_step_skill_disabled(step: str, *, skills_dir=None, user_skills_dir=None, skill_assignments=None) -> bool:
    """True khi kỹ năng được gán cho bước đang tắt (user chủ động tắt bước)."""
    step_low = str(step or "").strip().lower()
    assigned = str((skill_assignments or {}).get(step_low) or DEFAULT_SKILL_ASSIGNMENTS.get(step_low) or "").strip()
    if not assigned:
        return False
    for sk in list_skills(skills_dir, user_skills_dir=user_skills_dir):
        if sk.id == assigned:
            return not sk.enabled
    return False
