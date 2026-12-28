"""Quản lý cấu hình local an toàn (lưu ngoài repo, không lộ API key) kèm setting mặc định & ngân sách token."""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.8-flash"
DEFAULT_TEMPERATURE = 0.25
DEFAULT_MAX_TOKENS = 4096
DEFAULT_TIMEOUT_SECONDS = 90.0
DEFAULT_OPTIMIZATION_MODE = "balanced"  # economy | balanced | quality
DEFAULT_CREATIVITY_LEVEL = "balanced"   # strict | balanced | creative
DEFAULT_UI_THEME = "dark"  # dark | light

SUGGESTED_MODELS = [
    "qwen3.8-flash",
    "qwen-plus",
    "qwen-max",
    "qwen-turbo",
    "gpt-4o-mini",
    "gpt-4.1-mini",
    "deepseek-chat",
]


def get_config_dir() -> Path:
    """Thư mục cấu hình ngoài repo: ~/.industrial-report-studio (hoặc IRS_CONFIG_DIR)."""
    override = os.environ.get("IRS_CONFIG_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".industrial-report-studio"


def get_config_path() -> Path:
    """Đường dẫn file config.json local ngoài repo."""
    override = os.environ.get("IRS_CONFIG_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return get_config_dir() / "config.json"


def mask_api_key(api_key: str) -> str:
    """Che API key, chỉ hiển thị trạng thái và tối đa 4 ký tự cuối."""
    cleaned = (api_key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 4:
        return "••••"
    return f"••••••••{cleaned[-4:]}"


def scrub_secret(text: str, secret: str) -> str:
    """Xóa sạch API key nếu vô tình xuất hiện trong thông báo lỗi/log."""
    if not text or not secret:
        return text
    cleaned = secret.strip()
    if len(cleaned) < 4:
        return text
    return text.replace(cleaned, "[REDACTED_API_KEY]")


def _chmod_600_safe(path: Path) -> None:
    """Đặt quyền 600 cho file chứa secret trên hệ thống hỗ trợ POSIX."""
    if os.name == "nt":
        return
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


@dataclass
class AppConfig:
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""
    model: str = DEFAULT_MODEL
    cheap_model: str = ""  # Model phụ giá rẻ tùy chọn cho model routing (SPEC 14)
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int = DEFAULT_MAX_TOKENS
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    api_key_source: str = "none"  # "config" | "env" | "none"
    optimization_mode: str = DEFAULT_OPTIMIZATION_MODE
    creativity_level: str = DEFAULT_CREATIVITY_LEVEL
    enable_vision_qa: bool = False
    ui_theme: str = DEFAULT_UI_THEME
    budget: dict[str, Any] = field(default_factory=dict)
    default_report_settings: dict[str, Any] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_public_dict(self) -> dict[str, Any]:
        """Trả cấu hình an toàn cho UI — KHÔNG bao giờ trả full API key."""
        has_key = bool(self.api_key.strip())
        return {
            "base_url": self.base_url,
            "model": self.model,
            "cheap_model": self.cheap_model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout_seconds": self.timeout_seconds,
            "has_api_key": has_key,
            "api_key_masked": mask_api_key(self.api_key) if has_key else "",
            "api_key_source": self.api_key_source if has_key else "none",
            "optimization_mode": self.optimization_mode,
            "creativity_level": self.creativity_level,
            "enable_vision_qa": self.enable_vision_qa,
            "ui_theme": self.ui_theme,
            "budget": dict(self.budget),
            "default_report_settings": dict(self.default_report_settings),
            "config_path": str(get_config_path()),
            "suggested_models": list(SUGGESTED_MODELS),
        }


def load_config(config_path: Optional[Path] = None) -> AppConfig:
    """Đọc cấu hình từ file local ngoài repo, fallback sang biến môi trường."""
    path = config_path or get_config_path()
    data: dict[str, Any] = {}
    if path.exists() and path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = raw
        except (OSError, json.JSONDecodeError):
            data = {}

    env_base = (
        os.environ.get("IRS_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or ""
    ).strip()
    env_key = (
        os.environ.get("IRS_API_KEY")
        or os.environ.get("DASHSCOPE_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or ""
    ).strip()
    env_model = (os.environ.get("IRS_MODEL") or "").strip()

    file_key = str(data.get("api_key", "") or "").strip()
    if file_key:
        api_key = file_key
        key_source = "config"
    elif env_key:
        api_key = env_key
        key_source = "env"
    else:
        api_key = ""
        key_source = "none"

    base_url = str(data.get("base_url") or env_base or DEFAULT_BASE_URL).strip()
    model = str(data.get("model") or env_model or DEFAULT_MODEL).strip()

    try:
        temperature = float(data.get("temperature", DEFAULT_TEMPERATURE))
    except (TypeError, ValueError):
        temperature = DEFAULT_TEMPERATURE
    temperature = max(0.0, min(2.0, temperature))

    try:
        max_tokens = int(data.get("max_tokens", DEFAULT_MAX_TOKENS))
    except (TypeError, ValueError):
        max_tokens = DEFAULT_MAX_TOKENS
    max_tokens = max(256, min(32768, max_tokens))

    try:
        timeout_seconds = float(data.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS))
    except (TypeError, ValueError):
        timeout_seconds = DEFAULT_TIMEOUT_SECONDS
    timeout_seconds = max(5.0, min(300.0, timeout_seconds))

    opt_mode = str(data.get("optimization_mode") or DEFAULT_OPTIMIZATION_MODE).strip().lower()
    if opt_mode not in ("economy", "balanced", "quality"):
        opt_mode = DEFAULT_OPTIMIZATION_MODE

    crea_lvl = str(data.get("creativity_level") or DEFAULT_CREATIVITY_LEVEL).strip().lower()
    if crea_lvl not in ("strict", "balanced", "creative"):
        crea_lvl = DEFAULT_CREATIVITY_LEVEL

    cheap_model = str(data.get("cheap_model") or os.environ.get("IRS_CHEAP_MODEL") or "").strip()
    enable_vision_qa = bool(data.get("enable_vision_qa", False))

    ui_theme = str(data.get("ui_theme") or DEFAULT_UI_THEME).strip().lower()
    if ui_theme not in ("dark", "light"):
        ui_theme = DEFAULT_UI_THEME

    budget = data.get("budget") if isinstance(data.get("budget"), dict) else {}
    default_report_settings = (
        data.get("default_report_settings")
        if isinstance(data.get("default_report_settings"), dict)
        else {}
    )

    return AppConfig(
        base_url=base_url,
        api_key=api_key,
        model=model,
        cheap_model=cheap_model,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
        api_key_source=key_source,
        optimization_mode=opt_mode,
        creativity_level=crea_lvl,
        enable_vision_qa=enable_vision_qa,
        ui_theme=ui_theme,
        budget=budget,
        default_report_settings=default_report_settings,
    )


def save_config(
    *,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    clear_api_key: bool = False,
    model: Optional[str] = None,
    cheap_model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    timeout_seconds: Optional[float] = None,
    optimization_mode: Optional[str] = None,
    creativity_level: Optional[str] = None,
    enable_vision_qa: Optional[bool] = None,
    ui_theme: Optional[str] = None,
    budget: Optional[dict[str, Any]] = None,
    default_report_settings: Optional[dict[str, Any]] = None,
    config_path: Optional[Path] = None,
) -> AppConfig:
    """Lưu cấu hình ra file ngoài repo với quyền chmod 600."""
    path = config_path or get_config_path()
    current = load_config(path)

    new_base = (base_url if base_url is not None else current.base_url).strip()
    if not new_base:
        new_base = DEFAULT_BASE_URL

    new_model = (model if model is not None else current.model).strip()
    if not new_model:
        new_model = DEFAULT_MODEL

    # Giữ nguyên key cũ nếu UI không gửi key mới hoặc gửi chuỗi mask
    file_existing_key = ""
    if path.exists():
        try:
            existing_raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(existing_raw, dict):
                file_existing_key = str(existing_raw.get("api_key", "") or "").strip()
        except (OSError, json.JSONDecodeError):
            file_existing_key = ""

    if clear_api_key:
        stored_key = ""
    elif api_key is not None:
        trimmed = api_key.strip()
        if not trimmed or trimmed.startswith("••••"):
            stored_key = file_existing_key
        else:
            stored_key = trimmed
    else:
        stored_key = file_existing_key

    new_temp = current.temperature if temperature is None else max(0.0, min(2.0, float(temperature)))
    new_max_tokens = current.max_tokens if max_tokens is None else max(256, min(32768, int(max_tokens)))
    new_timeout = (
        current.timeout_seconds
        if timeout_seconds is None
        else max(5.0, min(300.0, float(timeout_seconds)))
    )
    new_opt = (
        optimization_mode.strip().lower()
        if isinstance(optimization_mode, str) and optimization_mode.strip().lower() in ("economy", "balanced", "quality")
        else current.optimization_mode
    )
    new_crea = (
        creativity_level.strip().lower()
        if isinstance(creativity_level, str) and creativity_level.strip().lower() in ("strict", "balanced", "creative")
        else current.creativity_level
    )
    new_cheap_model = current.cheap_model if cheap_model is None else str(cheap_model).strip()
    new_vision_qa = current.enable_vision_qa if enable_vision_qa is None else bool(enable_vision_qa)
    new_ui_theme = (
        ui_theme.strip().lower()
        if isinstance(ui_theme, str) and ui_theme.strip().lower() in ("dark", "light")
        else current.ui_theme
    )
    new_budget = dict(budget) if isinstance(budget, dict) else dict(current.budget)
    new_settings = (
        dict(default_report_settings)
        if isinstance(default_report_settings, dict)
        else dict(current.default_report_settings)
    )

    payload = {
        "base_url": new_base,
        "api_key": stored_key,
        "model": new_model,
        "cheap_model": new_cheap_model,
        "temperature": new_temp,
        "max_tokens": new_max_tokens,
        "timeout_seconds": new_timeout,
        "optimization_mode": new_opt,
        "creativity_level": new_crea,
        "enable_vision_qa": new_vision_qa,
        "ui_theme": new_ui_theme,
        "budget": new_budget,
        "default_report_settings": new_settings,
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(path.parent, stat.S_IRWXU)
        except OSError:
            pass

    # Ghi nguyên tử rồi đặt quyền 600
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _chmod_600_safe(tmp_path)
    tmp_path.replace(path)
    _chmod_600_safe(path)

    return load_config(path)
