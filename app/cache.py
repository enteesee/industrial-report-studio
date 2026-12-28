"""Cache phân tích nguồn theo mã băm SHA-256 trên đĩa local (SPEC mục 12.4)."""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_cache_dir() -> Path:
    override = os.environ.get("IRS_CACHE_DIR", "").strip()
    base = Path(override).expanduser() if override else (get_config_dir() / "cache")
    base.mkdir(parents=True, exist_ok=True)
    return base


def compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def compute_analysis_cache_key(
    *,
    input_hash: str,
    prompt_hash: str = "",
    schema_version: str = "2.0",
    model: str = "",
    extra_key: str = "",
) -> str:
    """Khóa cache tầng 2 (SPEC 14): kết hợp input_hash + prompt_hash + schema_version + model."""
    raw = f"{input_hash}|{prompt_hash}|{schema_version}|{model}|{extra_key}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_tiered_cache(
    *,
    namespace: str,
    input_hash: str,
    prompt_hash: str = "",
    schema_version: str = "2.0",
    model: str = "",
    extra_key: str = "",
    cache_dir: Optional[Path] = None,
) -> Optional[dict[str, Any]]:
    """Đọc cache tầng 2 theo (input_hash, prompt_hash, schema_version, model)."""
    key = compute_analysis_cache_key(
        input_hash=input_hash,
        prompt_hash=prompt_hash,
        schema_version=schema_version,
        model=model,
        extra_key=extra_key,
    )
    return get_cached_analysis(key, namespace=namespace, cache_dir=cache_dir)


def set_tiered_cache(
    payload: dict[str, Any],
    *,
    namespace: str,
    input_hash: str,
    prompt_hash: str = "",
    schema_version: str = "2.0",
    model: str = "",
    extra_key: str = "",
    cache_dir: Optional[Path] = None,
) -> tuple[str, Path]:
    """Ghi cache tầng 2 kèm metadata phục vụ invalidation từng phần theo input_hash/model."""
    key = compute_analysis_cache_key(
        input_hash=input_hash,
        prompt_hash=prompt_hash,
        schema_version=schema_version,
        model=model,
        extra_key=extra_key,
    )
    wrapped = {
        "_meta": {
            "tier": "tier2_analysis",
            "input_hash": input_hash,
            "prompt_hash": prompt_hash,
            "schema_version": schema_version,
            "model": model,
            "extra_key": extra_key,
        },
        "data": payload,
    }
    path = set_cached_analysis(key, wrapped, namespace=namespace, cache_dir=cache_dir)
    return key, path


def invalidate_cache_by_part(
    *,
    namespace: Optional[str] = None,
    input_hash: Optional[str] = None,
    model: Optional[str] = None,
    cache_dir: Optional[Path] = None,
) -> int:
    """Xóa chọn lọc cache theo phần thay đổi (input_hash / model / namespace) — SPEC 14."""
    root = cache_dir or get_cache_dir()
    target = (root / _safe_namespace(namespace)) if namespace else root
    if not target.exists():
        return 0
    removed = 0
    for f in target.rglob("*.json"):
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            payload = raw.get("payload") if isinstance(raw, dict) else None
            meta = payload.get("_meta") if isinstance(payload, dict) else {}
            match = True
            if input_hash and raw.get("hash") != input_hash and meta.get("input_hash") != input_hash:
                match = False
            if model and meta.get("model") != model:
                match = False
            if match:
                f.unlink()
                removed += 1
        except (OSError, json.JSONDecodeError):
            continue
    return removed


def _safe_namespace(namespace: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", (namespace or "source").strip())
    return cleaned[:32] or "source"


def _cache_path(content_hash: str, namespace: str = "source", cache_dir: Optional[Path] = None) -> Path:
    safe_hash = re.sub(r"[^a-fA-F0-9]+", "", content_hash or "")[:64]
    if len(safe_hash) < 8:
        raise ValueError("Mã băm cache không hợp lệ.")
    ns = _safe_namespace(namespace)
    root = cache_dir or get_cache_dir()
    sub = root / ns
    sub.mkdir(parents=True, exist_ok=True)
    return sub / f"{safe_hash}.json"


def get_cached_analysis(
    content_hash: str,
    *,
    namespace: str = "source",
    cache_dir: Optional[Path] = None,
) -> Optional[dict[str, Any]]:
    """Đọc kết quả phân tích đã cache theo SHA-256; trả None nếu miss."""
    try:
        path = _cache_path(content_hash, namespace=namespace, cache_dir=cache_dir)
    except ValueError:
        return None
    if not path.exists() or not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("hash") == content_hash:
            return raw.get("payload")
    except (OSError, json.JSONDecodeError):
        return None
    return None


def set_cached_analysis(
    content_hash: str,
    payload: dict[str, Any],
    *,
    namespace: str = "source",
    cache_dir: Optional[Path] = None,
) -> Path:
    """Lưu kết quả phân tích/tóm tắt nguồn vào cache local (ghi nguyên tử)."""
    path = _cache_path(content_hash, namespace=namespace, cache_dir=cache_dir)
    wrapper = {
        "hash": content_hash,
        "namespace": _safe_namespace(namespace),
        "cached_at": _utc_now_iso(),
        "payload": payload,
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(wrapper, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def clear_cache(
    *,
    namespace: Optional[str] = None,
    cache_dir: Optional[Path] = None,
) -> int:
    """Xóa cache (toàn bộ hoặc theo namespace); trả số file đã xóa."""
    root = cache_dir or get_cache_dir()
    removed = 0
    target = (root / _safe_namespace(namespace)) if namespace else root
    if not target.exists():
        return 0
    for f in target.rglob("*.json"):
        try:
            f.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def get_cache_stats(cache_dir: Optional[Path] = None) -> dict[str, Any]:
    root = cache_dir or get_cache_dir()
    count = 0
    size_bytes = 0
    if root.exists():
        for f in root.rglob("*.json"):
            try:
                size_bytes += f.stat().st_size
                count += 1
            except OSError:
                continue
    return {
        "cache_dir": str(root),
        "entries": count,
        "size_bytes": size_bytes,
    }
