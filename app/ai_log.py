"""Nhật ký hoạt động AI dùng chung cho mọi luồng (lưu cục bộ .jsonl an toàn, scrub bí mật, giới hạn dung lượng/rotate)."""

from __future__ import annotations

import json
import os
import re
import stat
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from app.config import get_config_dir, load_config, scrub_secret

FEATURE_LABELS: dict[str, str] = {
    "edit_pptx": "Sửa slide",
    "create_from_files": "Tạo từ file",
    "create_from_text": "Tạo từ mô tả",
    "translate_pptx": "Dịch",
    "style_reference": "Style",
    "custom_theme": "Theme",
    "chat": "Chat",
    "connection": "Kết nối",
    "create_video": "Video",
}

VALID_STATUSES = ("running", "ok", "retry", "error", "cancelled")

MAX_LOG_FILE_BYTES = 1_000_000  # 1 MB
MAX_LOG_ENTRIES = 500
MAX_SUMMARY_CHARS = 280

_GENERIC_SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_\-]{10,}\b"),
    re.compile(r"\b(?:ghp|gho|glpat|xoxb|xoxp|AIza)[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"(Bearer\s+)([A-Za-z0-9._\-]{8,})", re.IGNORECASE),
)


def get_ai_log_path(log_path: Optional[Path] = None) -> Path:
    """Đường dẫn file ai_activity.jsonl cục bộ ngoài repo (hỗ trợ IRS_AI_LOG_PATH cho kiểm thử)."""
    if log_path is not None:
        return Path(log_path)
    override = os.environ.get("IRS_AI_LOG_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return get_config_dir() / "ai_activity.jsonl"


def normalize_feature_key(feature: str) -> str:
    raw = (feature or "").strip().lower()
    aliases = {
        "create": "create_from_text",
        "concept": "create_from_text",
        "grounded": "create_from_files",
        "patch": "edit_pptx",
        "translate": "translate_pptx",
        "style": "style_reference",
        "theme": "custom_theme",
        "custom_theme_pptx": "custom_theme",
        "ping": "connection",
        "models": "connection",
        "test_connection": "connection",
    }
    key = aliases.get(raw, raw)
    return key if key in FEATURE_LABELS else "create_from_text"


def feature_label_for(feature: str) -> str:
    return FEATURE_LABELS.get(normalize_feature_key(feature), "AI")


def _chmod_600_safe(path: Path) -> None:
    if os.name == "nt":
        return
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def scrub_log_text(
    text: str,
    *,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
    max_chars: int = MAX_SUMMARY_CHARS,
) -> str:
    """Scrub toàn diện mọi API key, mật khẩu proxy, header phụ & mẫu bí mật trước khi lưu/hiển thị log."""
    if not text:
        return ""
    cleaned = scrub_secret(
        str(text),
        api_key,
        proxy_url=proxy_url,
        extra_headers=extra_headers,
    )
    # Cố đọc thêm secret hiện tại trong config nếu caller không truyền vào
    if not api_key:
        try:
            cfg = load_config()
            cleaned = scrub_secret(
                cleaned,
                cfg.api_key,
                proxy_url=cfg.proxy_url,
                extra_headers=cfg.extra_headers,
            )
        except Exception:
            pass
    cleaned = _GENERIC_SECRET_PATTERNS[0].sub("[REDACTED_API_KEY]", cleaned)
    cleaned = _GENERIC_SECRET_PATTERNS[1].sub("[REDACTED_SECRET]", cleaned)
    cleaned = _GENERIC_SECRET_PATTERNS[2].sub(r"\1[REDACTED_API_KEY]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if max_chars > 0 and len(cleaned) > max_chars:
        cleaned = cleaned[: max_chars - 1].rstrip() + "…"
    return cleaned


def _now_timestamps() -> tuple[str, str]:
    now_local = datetime.now().astimezone()
    iso = now_local.replace(microsecond=0).isoformat()
    disp = now_local.strftime("%H:%M:%S")
    return iso, disp


class AIActivityLogger:
    """Kho Nhật ký AI cục bộ dạng JSONL: an toàn (chỉ metadata + tóm tắt đã scrub), thread-safe, tự rotate."""

    def __init__(
        self,
        log_path: Optional[Path] = None,
        *,
        max_entries: int = MAX_LOG_ENTRIES,
        max_bytes: int = MAX_LOG_FILE_BYTES,
    ) -> None:
        self._explicit_path = Path(log_path) if log_path is not None else None
        self._max_entries = max(20, int(max_entries))
        self._max_bytes = max(8192, int(max_bytes))
        self._lock = threading.Lock()
        self._listeners: list[Callable[[dict[str, Any]], None]] = []

    @property
    def path(self) -> Path:
        return self._explicit_path if self._explicit_path is not None else get_ai_log_path()

    def subscribe(self, listener: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if listener not in self._listeners:
                self._listeners.append(listener)

    def unsubscribe(self, listener: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def record(
        self,
        *,
        feature: str,
        step: str,
        model: str = "",
        status: str = "ok",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        reasoning_tokens: int = 0,
        total_tokens: Optional[int] = None,
        duration_ms: int = 0,
        summary: str = "",
        finish_reason: str = "",
        attempt: int = 1,
        error_code: str = "",
        api_key: str = "",
        proxy_url: str = "",
        extra_headers: Optional[dict[str, str]] = None,
        persist: bool = True,
    ) -> dict[str, Any]:
        """Ghi 1 dòng nhật ký AI đã scrub bí mật (chỉ lưu metadata + tóm tắt ngắn)."""
        feat_key = normalize_feature_key(feature)
        st = status if status in VALID_STATUSES else "ok"
        p_tok = max(0, int(prompt_tokens or 0))
        c_tok = max(0, int(completion_tokens or 0))
        r_tok = max(0, int(reasoning_tokens or 0))
        t_tok = max(0, int(total_tokens)) if total_tokens is not None else (p_tok + c_tok)
        dur = max(0, int(duration_ms or 0))
        iso_ts, time_disp = _now_timestamps()

        scrub_kw = {
            "api_key": api_key,
            "proxy_url": proxy_url,
            "extra_headers": extra_headers,
        }
        entry: dict[str, Any] = {
            "id": f"log_{uuid.uuid4().hex[:10]}",
            "timestamp": iso_ts,
            "time_display": time_disp,
            "feature": feat_key,
            "feature_label": FEATURE_LABELS[feat_key],
            "step": scrub_log_text(step or feat_key, max_chars=96, **scrub_kw),
            "model": scrub_log_text(model or "", max_chars=80, **scrub_kw),
            "status": st,
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "reasoning_tokens": r_tok,
            "total_tokens": t_tok,
            "duration_ms": dur,
            "finish_reason": scrub_log_text(finish_reason or "", max_chars=32, **scrub_kw),
            "attempt": max(1, int(attempt or 1)),
            "error_code": scrub_log_text(error_code or "", max_chars=48, **scrub_kw),
            "summary": scrub_log_text(summary or "", max_chars=MAX_SUMMARY_CHARS, **scrub_kw),
        }

        if persist:
            with self._lock:
                self._append_and_rotate_locked(entry)

        listeners_copy: list[Callable[[dict[str, Any]], None]]
        with self._lock:
            listeners_copy = list(self._listeners)
        for fn in listeners_copy:
            try:
                fn(dict(entry))
            except Exception:
                pass
        return entry

    def _append_and_rotate_locked(self, entry: dict[str, Any]) -> None:
        log_file = self.path
        log_file.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            try:
                os.chmod(log_file.parent, stat.S_IRWXU)
            except OSError:
                pass

        line = json.dumps(entry, ensure_ascii=False) + "\n"
        try:
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(line)
            _chmod_600_safe(log_file)
        except OSError:
            return

        # Kiểm tra rotate theo dung lượng hoặc số dòng
        try:
            size = log_file.stat().st_size
        except OSError:
            return
        if size > self._max_bytes:
            self._rotate_locked(log_file)
        else:
            # Kiểm tra nhẹ số dòng khi file lớn hơn 40% giới hạn
            if size > int(self._max_bytes * 0.4):
                self._rotate_locked(log_file)

    def _rotate_locked(self, log_file: Path) -> None:
        if not log_file.exists():
            return
        try:
            raw_lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return

        valid_lines: list[str] = []
        for ln in raw_lines:
            s = ln.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    valid_lines.append(json.dumps(obj, ensure_ascii=False))
            except json.JSONDecodeError:
                continue

        # Giữ tối đa `_max_entries` mục mới nhất và tổng kích thước <= `_max_bytes`
        kept = valid_lines[-self._max_entries :]
        while len(kept) > 1:
            encoded = ("\n".join(kept) + "\n").encode("utf-8")
            if len(encoded) <= self._max_bytes:
                break
            kept = kept[max(1, len(kept) // 5) :]

        tmp = log_file.with_suffix(".jsonl.tmp")
        try:
            tmp.write_text(("\n".join(kept) + "\n") if kept else "", encoding="utf-8")
            _chmod_600_safe(tmp)
            tmp.replace(log_file)
            _chmod_600_safe(log_file)
        except OSError:
            pass

    def list_entries(
        self,
        *,
        feature: str = "",
        limit: int = 200,
        newest_first: bool = True,
    ) -> list[dict[str, Any]]:
        """Đọc danh sách log từ đĩa local (tự phục hồi khi mở lại app), hỗ trợ lọc theo chức năng."""
        log_file = self.path
        if not log_file.exists():
            return []
        feat_filter = normalize_feature_key(feature) if (feature or "").strip() and feature.lower() != "all" else ""
        with self._lock:
            try:
                raw_lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                return []

        items: list[dict[str, Any]] = []
        for ln in raw_lines:
            s = ln.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if feat_filter and obj.get("feature") != feat_filter:
                continue
            items.append(obj)

        if newest_first:
            items.reverse()
        return items[: max(1, int(limit))]

    def clear(self) -> None:
        """Xóa sạch file Nhật ký AI cục bộ."""
        with self._lock:
            log_file = self.path
            try:
                if log_file.exists():
                    log_file.write_text("", encoding="utf-8")
                    _chmod_600_safe(log_file)
            except OSError:
                pass

    def get_stats(self) -> dict[str, Any]:
        log_file = self.path
        size = 0
        count = 0
        if log_file.exists():
            try:
                size = log_file.stat().st_size
                count = sum(1 for ln in log_file.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip())
            except OSError:
                pass
        return {
            "path": str(log_file),
            "size_bytes": size,
            "max_bytes": self._max_bytes,
            "entries_count": count,
            "max_entries": self._max_entries,
        }


_GLOBAL_LOGGER = AIActivityLogger()


def get_ai_logger() -> AIActivityLogger:
    """Trả về instance Nhật ký AI dùng chung toàn ứng dụng."""
    return _GLOBAL_LOGGER


def log_ai_event(**kwargs: Any) -> dict[str, Any]:
    """API chung một dòng để mọi luồng AI ghi Nhật ký AI."""
    return _GLOBAL_LOGGER.record(**kwargs)
