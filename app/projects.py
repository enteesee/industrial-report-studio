"""Quản lý project local (CRUD, autosave, phiên bản snapshot, lịch sử token usage, setting báo cáo)."""

from __future__ import annotations

import copy
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir
from app.settings import ReportSettings
from app.storage_db import StudioDatabase
from app.templates import DEFAULT_THEME_ID, resolve_theme

VALID_MODES = ("create", "create_from_text", "create_from_files", "edit_pptx", "translate_pptx", "create_video")


def _utc_now_iso() -> str:
    """Trả thời gian UTC dạng ISO-8601 dùng timezone.utc (tương thích Python 3.11)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_projects_dir() -> Path:
    override = os.environ.get("IRS_PROJECTS_DIR", "").strip()
    base = Path(override).expanduser() if override else (get_config_dir() / "projects")
    base.mkdir(parents=True, exist_ok=True)
    return base


def _validate_project_id(project_id: str) -> str:
    cleaned = (project_id or "").strip()
    if not cleaned or not re.fullmatch(r"[A-Za-z0-9_-]{4,64}", cleaned):
        raise ValueError("Mã project không hợp lệ.")
    return cleaned


def _project_file(project_id: str, projects_dir: Optional[Path] = None) -> Path:
    safe_id = _validate_project_id(project_id)
    base = projects_dir or get_projects_dir()
    base.mkdir(parents=True, exist_ok=True)
    return base / f"{safe_id}.json"


def _write_atomic_json(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def _sync_sqlite(project: Optional[dict[str, Any]] = None, *, delete_id: str = "", projects_dir: Optional[Path] = None) -> None:
    """Đồng bộ nhẹ vào SQLite (`studio.db`) mà không ảnh hưởng tương thích ngược của thư mục JSON."""
    try:
        db_file = (projects_dir.parent / "studio.db") if projects_dir is not None else None
        db = StudioDatabase(db_file)
        if delete_id:
            db.delete_project(delete_id)
        elif project is not None:
            db.upsert_project(project)
    except Exception:
        pass


def default_project_payload(
    *,
    name: str = "Báo cáo mới",
    mode: str = "create_from_text",
    template_id: str = "production",
    theme: Any = DEFAULT_THEME_ID,
    slide_plan: Optional[dict[str, Any]] = None,
    references: Optional[list[dict[str, Any]]] = None,
    free_text: str = "",
    report_meta: Optional[dict[str, Any]] = None,
    report_settings: Optional[dict[str, Any]] = None,
    source_pptx: Optional[dict[str, Any]] = None,
    optimization_mode: str = "balanced",
    creativity_level: str = "balanced",
) -> dict[str, Any]:
    now = _utc_now_iso()
    project_id = f"prj_{uuid.uuid4().hex[:12]}"
    norm_mode = mode if mode in VALID_MODES else "create_from_text"
    resolved_theme = resolve_theme(theme)
    settings_dict = ReportSettings.from_dict(report_settings).to_dict()
    if not report_settings:
        settings_dict["theme_id"] = resolved_theme["id"]

    return {
        "id": project_id,
        "name": (name or "Báo cáo mới").strip()[:120],
        "mode": norm_mode,
        "template_id": template_id or "production",
        "optimization_mode": optimization_mode if optimization_mode in ("economy", "balanced", "quality") else "balanced",
        "creativity_level": creativity_level if creativity_level in ("strict", "balanced", "creative") else "balanced",
        "theme": resolved_theme,
        "report_settings": settings_dict,
        "report_meta": report_meta
        or {
            "title": "",
            "objective": "",
            "audience": "Ban Giám đốc & Quản lý vận hành",
            "tone": "Điều hành / Ngắn gọn",
            "slide_count": 8,
            "edit_instructions": "",
            "user_prompt": "",
            "selected_slide_indices": [],
            "slide_scope_expr": "",
            "edit_regions": ["title", "conclusion", "bullets", "kpis", "table", "chart", "notes"],
            "ai_permission": "layout",
            "deck_locks": {
                "lock_logo": True,
                "lock_footer": False,
                "lock_header": False,
                "lock_colors": False,
                "lock_master": True,
                "locked_slide_indices": [],
            },
            "translate_source_lang": "auto",
            "translate_target_lang": "en",
            "style_similarity": "inspired",
            "outline_draft": "",
        },
        "slide_plan": slide_plan,
        "references": references or [],
        "free_text": free_text or "",
        "source_pptx": source_pptx,
        "glossary": {},
        "do_not_translate": [],
        "last_qa": None,
        "last_usage": {},
        "usage_history": [],
        "snapshots": [],
        "created_at": now,
        "updated_at": now,
    }


_LIST_PROJECTS_CACHE: dict[str, tuple[int, int, dict[str, Any]]] = {}


def list_projects(projects_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    """Liệt kê project: cache metadata theo (mtime, size) — không parse lại
    toàn bộ JSON (references/slide_plan nặng) mỗi lần autosave/chuyển menu."""
    base = projects_dir or get_projects_dir()
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for file_path in base.glob("*.json"):
        cache_key = str(file_path)
        seen.add(cache_key)
        try:
            stat = file_path.stat()
        except OSError:
            continue
        cached = _LIST_PROJECTS_CACHE.get(cache_key)
        if cached is not None and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            items.append(dict(cached[2]))
            continue
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not data.get("id"):
                continue
            slide_plan = data.get("slide_plan")
            slides_count = (
                len(slide_plan.get("slides", []))
                if isinstance(slide_plan, dict) and isinstance(slide_plan.get("slides"), list)
                else 0
            )
            refs = data.get("references")
            refs_count = len(refs) if isinstance(refs, list) else 0
            snaps = data.get("snapshots")
            entry = {
                    "id": data["id"],
                    "name": data.get("name", "Không tên"),
                    "mode": data.get("mode", "create_from_text"),
                    "template_id": data.get("template_id", "production"),
                    "optimization_mode": data.get("optimization_mode", "balanced"),
                    "slides_count": slides_count,
                    "references_count": refs_count,
                    "snapshots_count": len(snaps) if isinstance(snaps, list) else 0,
                    "created_at": data.get("created_at", ""),
                    "updated_at": data.get("updated_at", ""),
                }
            _LIST_PROJECTS_CACHE[cache_key] = (stat.st_mtime_ns, stat.st_size, dict(entry))
            items.append(entry)
        except (OSError, json.JSONDecodeError):
            continue
    for stale in [k for k in _LIST_PROJECTS_CACHE if k.startswith(str(base)) and k not in seen]:
        _LIST_PROJECTS_CACHE.pop(stale, None)
    items.sort(key=lambda x: str(x.get("updated_at", "")), reverse=True)
    return items


def create_project(
    *,
    name: str = "Báo cáo mới",
    mode: str = "create_from_text",
    template_id: str = "production",
    theme: Any = DEFAULT_THEME_ID,
    slide_plan: Optional[dict[str, Any]] = None,
    references: Optional[list[dict[str, Any]]] = None,
    free_text: str = "",
    report_meta: Optional[dict[str, Any]] = None,
    report_settings: Optional[dict[str, Any]] = None,
    source_pptx: Optional[dict[str, Any]] = None,
    optimization_mode: str = "balanced",
    projects_dir: Optional[Path] = None,
) -> dict[str, Any]:
    payload = default_project_payload(
        name=name,
        mode=mode,
        template_id=template_id,
        theme=theme,
        slide_plan=slide_plan,
        references=references,
        free_text=free_text,
        report_meta=report_meta,
        report_settings=report_settings,
        source_pptx=source_pptx,
        optimization_mode=optimization_mode,
    )
    path = _project_file(payload["id"], projects_dir)
    _write_atomic_json(path, payload)
    _sync_sqlite(payload, projects_dir=projects_dir)
    return payload


def get_project(project_id: str, projects_dir: Optional[Path] = None) -> Optional[dict[str, Any]]:
    path = _project_file(project_id, projects_dir)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        # Bảo đảm các trường mới luôn có mặt khi mở project cũ
        if "report_settings" not in data or not isinstance(data["report_settings"], dict):
            data["report_settings"] = ReportSettings().to_dict()
        if "usage_history" not in data or not isinstance(data["usage_history"], list):
            data["usage_history"] = []
        if "snapshots" not in data or not isinstance(data["snapshots"], list):
            data["snapshots"] = []
        if "optimization_mode" not in data:
            data["optimization_mode"] = "balanced"
        return data
    except (OSError, json.JSONDecodeError):
        return None


def save_project(
    project_id: str,
    updates: dict[str, Any],
    projects_dir: Optional[Path] = None,
) -> dict[str, Any]:
    existing = get_project(project_id, projects_dir)
    if existing is None:
        raise FileNotFoundError(f"Không tìm thấy project '{project_id}'.")

    merged = dict(existing)
    allowed_fields = (
        "name",
        "mode",
        "template_id",
        "optimization_mode",
        "creativity_level",
        "theme",
        "report_settings",
        "report_meta",
        "slide_plan",
        "references",
        "free_text",
        "source_pptx",
        "glossary",
        "do_not_translate",
        "last_qa",
        "last_usage",
        "usage_history",
        "snapshots",
    )
    for key in allowed_fields:
        if key in updates:
            if key == "theme":
                merged["theme"] = resolve_theme(updates["theme"])
            elif key == "report_settings":
                merged["report_settings"] = ReportSettings.from_dict(updates["report_settings"]).to_dict()
            elif key == "name" and isinstance(updates["name"], str):
                cleaned_name = updates["name"].strip()[:120]
                if cleaned_name:
                    merged["name"] = cleaned_name
            elif key == "mode" and updates["mode"] in VALID_MODES:
                merged["mode"] = updates["mode"]
            else:
                merged[key] = updates[key]

    merged["id"] = existing["id"]
    merged["created_at"] = existing.get("created_at") or _utc_now_iso()
    merged["updated_at"] = _utc_now_iso()

    path = _project_file(project_id, projects_dir)
    _write_atomic_json(path, merged)
    _sync_sqlite(merged, projects_dir=projects_dir)
    return merged


def rename_project(
    project_id: str,
    new_name: str,
    projects_dir: Optional[Path] = None,
) -> dict[str, Any]:
    cleaned = (new_name or "").strip()[:120]
    if not cleaned:
        raise ValueError("Tên project mới không được để trống.")
    return save_project(project_id, {"name": cleaned}, projects_dir=projects_dir)


def delete_project(project_id: str, projects_dir: Optional[Path] = None) -> bool:
    path = _project_file(project_id, projects_dir)
    if not path.exists():
        return False
    try:
        path.unlink()
        _sync_sqlite(delete_id=project_id, projects_dir=projects_dir)
        return True
    except OSError:
        return False


def save_snapshot(
    project_id: str,
    label: str = "",
    *,
    max_snapshots: int = 25,
    projects_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Lưu snapshot phiên bản của project (slide_plan, theme, report_settings, report_meta)."""
    prj = get_project(project_id, projects_dir)
    if prj is None:
        raise FileNotFoundError(f"Không tìm thấy project '{project_id}'.")

    snap_id = f"snap_{uuid.uuid4().hex[:10]}"
    now = _utc_now_iso()
    slides_count = (
        len(prj["slide_plan"].get("slides", []))
        if isinstance(prj.get("slide_plan"), dict)
        else 0
    )
    snap = {
        "id": snap_id,
        "label": (label or f"Phiên bản {now}").strip()[:90],
        "created_at": now,
        "slides_count": slides_count,
        "theme": copy.deepcopy(prj.get("theme")),
        "report_settings": copy.deepcopy(prj.get("report_settings")),
        "report_meta": copy.deepcopy(prj.get("report_meta")),
        "slide_plan": copy.deepcopy(prj.get("slide_plan")),
    }
    snaps = list(prj.get("snapshots") or [])
    snaps.insert(0, snap)
    snaps = snaps[:max_snapshots]
    save_project(project_id, {"snapshots": snaps}, projects_dir=projects_dir)
    return snap


def list_snapshots(project_id: str, projects_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    prj = get_project(project_id, projects_dir)
    if prj is None:
        return []
    return [
        {
            "id": s.get("id", ""),
            "label": s.get("label", ""),
            "created_at": s.get("created_at", ""),
            "slides_count": s.get("slides_count", 0),
        }
        for s in (prj.get("snapshots") or [])
        if isinstance(s, dict)
    ]


def restore_snapshot(
    project_id: str,
    snapshot_id: str,
    *,
    auto_backup_current: bool = True,
    projects_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Khôi phục project về một snapshot trước đó (tự sao lưu bản hiện tại trước khi khôi phục)."""
    prj = get_project(project_id, projects_dir)
    if prj is None:
        raise FileNotFoundError(f"Không tìm thấy project '{project_id}'.")

    target = None
    for s in prj.get("snapshots") or []:
        if isinstance(s, dict) and s.get("id") == snapshot_id:
            target = copy.deepcopy(s)
            break
    if target is None:
        raise FileNotFoundError(f"Không tìm thấy phiên bản '{snapshot_id}'.")

    if auto_backup_current and prj.get("slide_plan") is not None:
        save_snapshot(project_id, label=f"Tự sao lưu trước khi khôi phục ({target.get('label', '')})", projects_dir=projects_dir)

    return save_project(
        project_id,
        {
            "slide_plan": target.get("slide_plan"),
            "theme": target.get("theme"),
            "report_settings": target.get("report_settings"),
            "report_meta": target.get("report_meta"),
        },
        projects_dir=projects_dir,
    )


def append_usage_history(
    project_id: str,
    usage_summary: dict[str, Any],
    *,
    max_runs: int = 100,
    projects_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Lưu lịch sử token usage theo từng lượt chạy vào project."""
    prj = get_project(project_id, projects_dir)
    if prj is None:
        raise FileNotFoundError(f"Không tìm thấy project '{project_id}'.")
    entry = copy.deepcopy(usage_summary)
    entry.setdefault("timestamp", _utc_now_iso())
    history = list(prj.get("usage_history") or [])
    history.insert(0, entry)
    history = history[:max_runs]
    return save_project(
        project_id,
        {"last_usage": entry, "usage_history": history},
        projects_dir=projects_dir,
    )
