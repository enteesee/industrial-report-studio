"""Quản lý cấu hình local an toàn (lưu ngoài repo, không lộ API key) kèm setting mặc định & ngân sách token."""

from __future__ import annotations

import json
import os
import re
import stat
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, unquote, urlsplit, urlunsplit

DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.8-flash"
DEFAULT_TEMPERATURE = 0.25
DEFAULT_MAX_TOKENS = 16384
MAX_OUTPUT_TOKENS = 65536
DEFAULT_TOTAL_BUDGET_TOKENS = 1_000_000
DEFAULT_CONTEXT_WINDOW = 250000
MIN_CONTEXT_WINDOW = 4096
MAX_CONTEXT_WINDOW = 2_000_000
DEFAULT_REASONING_EFFORT = "medium"  # low | medium | high
VALID_REASONING_EFFORTS = ("low", "medium", "high")
DEFAULT_TIMEOUT_SECONDS = 90.0
DEFAULT_OPTIMIZATION_MODE = "balanced"  # economy | balanced | quality
DEFAULT_CREATIVITY_LEVEL = "balanced"   # strict | balanced | creative
DEFAULT_UI_THEME = "dark"  # dark | light
DEFAULT_PROXY_MODE = "system"  # system | manual | off
VALID_PROXY_MODES = ("system", "manual", "off")
FORBIDDEN_EXTRA_HEADERS = frozenset({"authorization", "host", "content-length"})

SUGGESTED_MODELS = [
    "qwen3.8-flash",
    "qwen-plus",
    "qwen-max",
    "qwen-turbo",
    "gpt-4o-mini",
    "gpt-4.1-mini",
    "deepseek-chat",
]

PRIVACY_NOTICE = (
    "Không public thông tin ra ngoài: app chỉ gửi nội dung tới Base URL bạn nhập "
    "khi bạn bấm chạy (qua proxy hệ thống hoặc proxy bạn cấu hình nếu bật); không telemetry."
)

# Preset nhà cung cấp / region OpenAI-compatible (key region nào phải dùng đúng Base URL region đó)
API_PROVIDER_PRESETS: list[dict[str, str]] = [
    {
        "id": "dashscope_beijing",
        "label": "Qwen DashScope — Bắc Kinh (China)",
        "region": "Beijing",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "note": "Dùng cho API key tạo tại Alibaba Cloud China (Beijing).",
    },
    {
        "id": "dashscope_intl",
        "label": "Qwen DashScope — Singapore (Quốc tế)",
        "region": "Singapore / Intl",
        "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "note": "Dùng cho API key tạo tại Alibaba Cloud International (Singapore).",
    },
    {
        "id": "dashscope_us",
        "label": "Qwen DashScope — Mỹ (Virginia)",
        "region": "US (Virginia)",
        "base_url": "https://dashscope-us.aliyuncs.com/compatible-mode/v1",
        "note": "Dùng cho API key tạo tại Alibaba Cloud US (Virginia).",
    },
    {
        "id": "dashscope_hk",
        "label": "Qwen DashScope — Hồng Kông",
        "region": "Hong Kong",
        "base_url": "https://cn-hongkong.dashscope.aliyuncs.com/compatible-mode/v1",
        "note": "Dùng cho API key tạo tại Alibaba Cloud Hong Kong.",
    },
    {
        "id": "openrouter",
        "label": "OpenRouter",
        "region": "Global",
        "base_url": "https://openrouter.ai/api/v1",
        "note": "Endpoint OpenAI-compatible của OpenRouter.",
    },
    {
        "id": "openai",
        "label": "OpenAI",
        "region": "Global",
        "base_url": "https://api.openai.com/v1",
        "note": "Endpoint chính thức OpenAI API.",
    },
    {
        "id": "custom",
        "label": "Tùy chỉnh (Gateway nội bộ / Tự host)",
        "region": "Custom / Nội bộ",
        "base_url": "",
        "note": "Dùng cho Gateway nội bộ công ty (chọn mục này và dán Base URL nội bộ), LiteLLM, vLLM hoặc Ollama.",
    },
]

_SENSITIVE_QUERY_RE = re.compile(
    r"([?&](?:api_key|apikey|key|token|access_token|secret|auth)=)([^&#\s\"']+)",
    re.IGNORECASE,
)
_BEARER_TOKEN_RE = re.compile(r"(Bearer\s+)([A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_URL_USERINFO_RE = re.compile(
    r"((?:https?|socks5h?)://)(?!\[REDACTED\]@)([^@\s/]+)@",
    re.IGNORECASE,
)
_HEADER_NAME_RE = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")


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


def extract_proxy_password(proxy_url: str) -> str:
    """Trích mật khẩu từ URL proxy (nếu có) để phục vụ scrub/che bí mật."""
    cleaned = (proxy_url or "").strip()
    if not cleaned:
        return ""
    candidate = cleaned if "://" in cleaned else f"http://{cleaned}"
    try:
        parsed = urlsplit(candidate)
        return parsed.password or ""
    except Exception:
        return ""


def has_proxy_password(proxy_url: str) -> bool:
    """Kiểm tra URL proxy có chứa mật khẩu hay không."""
    return bool(extract_proxy_password(proxy_url))


def sanitize_proxy_url(proxy_url: str) -> str:
    """Trả URL proxy sạch chỉ gồm scheme://host[:port], loại bỏ hoàn toàn user:pass."""
    cleaned = (proxy_url or "").strip()
    if not cleaned:
        return ""
    candidate = cleaned if "://" in cleaned else f"http://{cleaned}"
    try:
        parsed = urlsplit(candidate)
        scheme = (parsed.scheme or "http").lower()
        hostname = parsed.hostname or ""
        if not hostname:
            return ""
        host_fmt = f"[{hostname}]" if ":" in hostname and not hostname.startswith("[") else hostname
        try:
            port = parsed.port
        except ValueError:
            port = None
        if port is not None:
            return f"{scheme}://{host_fmt}:{port}"
        return f"{scheme}://{host_fmt}"
    except Exception:
        return ""


def mask_proxy_url(proxy_url: str) -> str:
    """Che mật khẩu trong URL proxy khi hiển thị về UI (không bao giờ trả password thật)."""
    cleaned = (proxy_url or "").strip()
    if not cleaned:
        return ""
    candidate = cleaned if "://" in cleaned else f"http://{cleaned}"
    try:
        parsed = urlsplit(candidate)
        scheme = (parsed.scheme or "http").lower()
        hostname = parsed.hostname or ""
        if not hostname:
            return ""
        host_fmt = f"[{hostname}]" if ":" in hostname and not hostname.startswith("[") else hostname
        try:
            port = parsed.port
        except ValueError:
            port = None
        hostport = f"{host_fmt}:{port}" if port is not None else host_fmt
        if parsed.password is not None:
            user = parsed.username or ""
            return f"{scheme}://{user}:••••@{hostport}"
        if parsed.username:
            return f"{scheme}://{parsed.username}@{hostport}"
        return f"{scheme}://{hostport}"
    except Exception:
        return ""


def validate_extra_headers(raw: Any) -> dict[str, str]:
    """
    Kiểm định header phụ: bắt buộc JSON object string -> string,
    cấm ghi đè Authorization / Host / Content-Length và cấm ký tự xuống dòng.
    """
    if raw is None:
        return {}
    data: Any = raw
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return {}
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(
                'Header phụ không phải JSON hợp lệ. Nhập dạng JSON object, ví dụ: {"X-Api-Version": "2024-10"}.'
            ) from exc

    if not isinstance(data, dict):
        raise ValueError(
            'Header phụ phải là JSON object dạng {"Tên-Header": "Giá-trị"} (string -> string).'
        )

    cleaned: dict[str, str] = {}
    for raw_key, raw_val in data.items():
        if not isinstance(raw_key, str) or not raw_key.strip():
            raise ValueError("Tên header phụ phải là chuỗi không rỗng.")
        key = raw_key.strip()
        if not _HEADER_NAME_RE.match(key):
            raise ValueError(f"Tên header phụ không hợp lệ: '{key}'.")
        if key.lower() in FORBIDDEN_EXTRA_HEADERS:
            raise ValueError(
                f"Không được phép ghi đè header '{key}' (cấm Authorization, Host, Content-Length)."
            )
        if not isinstance(raw_val, str):
            raise ValueError(
                f"Giá trị header '{key}' phải là chuỗi (string), không chấp nhận kiểu {type(raw_val).__name__}."
            )
        if "\r" in raw_val or "\n" in raw_val:
            raise ValueError(f"Giá trị header '{key}' không được chứa ký tự xuống dòng.")
        cleaned[key] = raw_val
    return cleaned


def scrub_secret(
    text: str,
    secret: str = "",
    *,
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
    extra_secrets: Optional[Iterable[str]] = None,
) -> str:
    """
    Xóa sạch mọi bí mật (API key, mật khẩu proxy, giá trị header phụ, query param nhạy cảm, Bearer token)
    khỏi thông báo lỗi/chẩn đoán/log.
    """
    if not text:
        return text
    result = str(text)

    # 1. Scrub API key
    cleaned = (secret or "").strip()
    if len(cleaned) >= 4:
        result = result.replace(cleaned, "[REDACTED_API_KEY]")
        encoded = quote(cleaned, safe="")
        if encoded and encoded != cleaned:
            result = result.replace(encoded, "[REDACTED_API_KEY]")

    # 2. Scrub mật khẩu proxy (kể cả URL-encoded / unquoted) và userinfo trong mọi URL
    proxy_pwd = extract_proxy_password(proxy_url)
    if proxy_pwd:
        candidates = {proxy_pwd, unquote(proxy_pwd), quote(proxy_pwd, safe="")}
        for cand in sorted(candidates, key=len, reverse=True):
            if len(cand) >= 4:
                result = result.replace(cand, "[REDACTED_SECRET]")
    result = _URL_USERINFO_RE.sub(r"\1[REDACTED]@", result)

    # 3. Scrub các bí mật bổ sung tùy ý
    if extra_secrets:
        for item in extra_secrets:
            s_val = str(item or "").strip()
            if len(s_val) >= 4:
                result = result.replace(s_val, "[REDACTED_SECRET]")
                enc = quote(s_val, safe="")
                if enc and enc != s_val:
                    result = result.replace(enc, "[REDACTED_SECRET]")

    # 4. Scrub giá trị header phụ (luôn coi là nhạy cảm)
    if isinstance(extra_headers, dict):
        for h_name, h_val in extra_headers.items():
            val_str = str(h_val or "")
            if not val_str:
                continue
            if h_name:
                pair_re = re.compile(
                    rf"({re.escape(str(h_name))}\s*[:=]\s*){re.escape(val_str)}",
                    re.IGNORECASE,
                )
                result = pair_re.sub(r"\1[REDACTED_HEADER]", result)
            stripped_val = val_str.strip()
            if len(stripped_val) >= 4:
                result = result.replace(stripped_val, "[REDACTED_HEADER]")
                enc_val = quote(stripped_val, safe="")
                if enc_val and enc_val != stripped_val:
                    result = result.replace(enc_val, "[REDACTED_HEADER]")

    result = _SENSITIVE_QUERY_RE.sub(r"\1[REDACTED_API_KEY]", result)
    result = _BEARER_TOKEN_RE.sub(r"\1[REDACTED_API_KEY]", result)
    return result


def scrub_url(url: str, secret: str = "", *, proxy_url: str = "", extra_headers: Optional[dict[str, str]] = None) -> str:
    """Làm sạch URL trước khi hiển thị/ghi chẩn đoán: ẩn userinfo và mọi tham số nhạy cảm trong query."""
    if not url:
        return ""
    safe = scrub_secret(str(url), secret, proxy_url=proxy_url, extra_headers=extra_headers)
    try:
        parts = urlsplit(safe)
        netloc = parts.netloc
        if "@" in netloc:
            _, hostpart = netloc.rsplit("@", 1)
            netloc = f"[REDACTED]@{hostpart}"
        safe_query = _SENSITIVE_QUERY_RE.sub(r"\1[REDACTED_API_KEY]", parts.query)
        rebuilt = urlunsplit((parts.scheme, netloc, parts.path, safe_query, ""))
        return scrub_secret(rebuilt, secret, proxy_url=proxy_url, extra_headers=extra_headers)
    except Exception:
        return safe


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
    context_window: int = DEFAULT_CONTEXT_WINDOW
    reasoning_effort: str = DEFAULT_REASONING_EFFORT
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    api_key_source: str = "none"  # "config" | "env" | "none"
    proxy_mode: str = DEFAULT_PROXY_MODE  # "system" | "manual" | "off"
    proxy_url: str = ""
    no_proxy: str = ""
    ca_bundle_path: str = ""
    verify_ssl: bool = True
    extra_headers: dict[str, str] = field(default_factory=dict)
    optimization_mode: str = DEFAULT_OPTIMIZATION_MODE
    creativity_level: str = DEFAULT_CREATIVITY_LEVEL
    enable_vision_qa: bool = False
    ui_theme: str = DEFAULT_UI_THEME
    budget: dict[str, Any] = field(default_factory=dict)
    default_report_settings: dict[str, Any] = field(default_factory=dict)
    skill_assignments: dict[str, str] = field(default_factory=dict)
    prompt_height: int = 42
    extra: dict[str, Any] = field(default_factory=dict)

    def to_public_dict(self) -> dict[str, Any]:
        """Trả cấu hình an toàn cho UI — KHÔNG bao giờ trả full API key, mật khẩu proxy hay giá trị header phụ."""
        has_key = bool(self.api_key.strip())
        masked_proxy = mask_proxy_url(self.proxy_url)
        return {
            "base_url": self.base_url,
            "model": self.model,
            "cheap_model": self.cheap_model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "context_window": self.context_window,
            "reasoning_effort": self.reasoning_effort,
            "timeout_seconds": self.timeout_seconds,
            "has_api_key": has_key,
            "api_key_masked": mask_api_key(self.api_key) if has_key else "",
            "api_key_source": self.api_key_source if has_key else "none",
            "proxy_mode": self.proxy_mode,
            "proxy_url": masked_proxy,
            "proxy_url_masked": masked_proxy,
            "proxy_url_display": sanitize_proxy_url(self.proxy_url),
            "has_proxy_password": has_proxy_password(self.proxy_url),
            "no_proxy": self.no_proxy,
            "ca_bundle_path": self.ca_bundle_path,
            "verify_ssl": self.verify_ssl,
            "has_extra_headers": bool(self.extra_headers),
            "extra_header_keys": list(self.extra_headers.keys()),
            "extra_headers_count": len(self.extra_headers),
            "extra_headers_masked": {k: "••••" for k in self.extra_headers},
            "optimization_mode": self.optimization_mode,
            "creativity_level": self.creativity_level,
            "enable_vision_qa": self.enable_vision_qa,
            "ui_theme": self.ui_theme,
            "budget": dict(self.budget),
            "default_report_settings": dict(self.default_report_settings),
            "skill_assignments": dict(self.skill_assignments),
            "prompt_height": self.prompt_height,
            "max_output_tokens_ceiling": MAX_OUTPUT_TOKENS,
            "default_max_tokens": DEFAULT_MAX_TOKENS,
            "default_total_budget_tokens": DEFAULT_TOTAL_BUDGET_TOKENS,
            "config_path": str(get_config_path()),
            "suggested_models": list(SUGGESTED_MODELS),
            "provider_presets": [dict(p) for p in API_PROVIDER_PRESETS],
            "privacy_notice": PRIVACY_NOTICE,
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
    max_tokens = max(256, min(MAX_OUTPUT_TOKENS, max_tokens))

    raw_context = data.get("context_window")
    if raw_context is None:
        raw_context = os.environ.get("IRS_CONTEXT_WINDOW")
    try:
        context_window = int(raw_context) if raw_context not in (None, "") else DEFAULT_CONTEXT_WINDOW
    except (TypeError, ValueError):
        context_window = DEFAULT_CONTEXT_WINDOW
    context_window = max(MIN_CONTEXT_WINDOW, min(MAX_CONTEXT_WINDOW, context_window))

    raw_reasoning = data.get("reasoning_effort")
    if raw_reasoning is None:
        raw_reasoning = os.environ.get("IRS_REASONING_EFFORT")
    reasoning_effort = str(raw_reasoning or DEFAULT_REASONING_EFFORT).strip().lower()
    if reasoning_effort not in VALID_REASONING_EFFORTS:
        reasoning_effort = DEFAULT_REASONING_EFFORT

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

    proxy_mode = str(data.get("proxy_mode") or DEFAULT_PROXY_MODE).strip().lower()
    if proxy_mode not in VALID_PROXY_MODES:
        proxy_mode = DEFAULT_PROXY_MODE
    proxy_url = str(data.get("proxy_url") or "").strip()
    no_proxy = str(data.get("no_proxy") or "").strip()
    ca_bundle_path = str(data.get("ca_bundle_path") or "").strip()
    raw_verify_ssl = data.get("verify_ssl", True)
    verify_ssl = True if raw_verify_ssl is None else bool(raw_verify_ssl)

    extra_headers: dict[str, str] = {}
    if data.get("extra_headers") is not None:
        try:
            extra_headers = validate_extra_headers(data.get("extra_headers"))
        except ValueError:
            extra_headers = {}

    budget = data.get("budget") if isinstance(data.get("budget"), dict) else {}
    default_report_settings = (
        data.get("default_report_settings")
        if isinstance(data.get("default_report_settings"), dict)
        else {}
    )
    raw_skills = data.get("skill_assignments")
    skill_assignments: dict[str, str] = {}
    if isinstance(raw_skills, dict):
        for sk_k, sk_v in raw_skills.items():
            k_clean = str(sk_k or "").strip().lower()
            v_clean = str(sk_v or "").strip()
            if k_clean and v_clean:
                skill_assignments[k_clean] = v_clean

    return AppConfig(
        base_url=base_url,
        api_key=api_key,
        model=model,
        cheap_model=cheap_model,
        temperature=temperature,
        max_tokens=max_tokens,
        context_window=context_window,
        reasoning_effort=reasoning_effort,
        timeout_seconds=timeout_seconds,
        api_key_source=key_source,
        proxy_mode=proxy_mode,
        proxy_url=proxy_url,
        no_proxy=no_proxy,
        ca_bundle_path=ca_bundle_path,
        verify_ssl=verify_ssl,
        extra_headers=extra_headers,
        optimization_mode=opt_mode,
        creativity_level=crea_lvl,
        enable_vision_qa=enable_vision_qa,
        ui_theme=ui_theme,
        budget=budget,
        default_report_settings=default_report_settings,
        skill_assignments=skill_assignments,
        prompt_height=max(38, min(240, int(data.get('prompt_height') or 42))),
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
    context_window: Optional[int] = None,
    reasoning_effort: Optional[str] = None,
    timeout_seconds: Optional[float] = None,
    proxy_mode: Optional[str] = None,
    proxy_url: Optional[str] = None,
    no_proxy: Optional[str] = None,
    ca_bundle_path: Optional[str] = None,
    verify_ssl: Optional[bool] = None,
    extra_headers: Optional[Any] = None,
    clear_extra_headers: bool = False,
    optimization_mode: Optional[str] = None,
    creativity_level: Optional[str] = None,
    enable_vision_qa: Optional[bool] = None,
    ui_theme: Optional[str] = None,
    budget: Optional[dict[str, Any]] = None,
    default_report_settings: Optional[dict[str, Any]] = None,
    skill_assignments: Optional[dict[str, str]] = None,
    prompt_height: Optional[int] = None,
    config_path: Optional[Path] = None,
) -> AppConfig:
    """Lưu cấu hình ra file ngoài repo với quyền chmod 600 (gồm API key, mật khẩu proxy & header phụ)."""
    path = config_path or get_config_path()
    current = load_config(path)

    new_base = (base_url if base_url is not None else current.base_url).strip()
    if not new_base:
        new_base = DEFAULT_BASE_URL

    new_model = (model if model is not None else current.model).strip()
    if not new_model:
        new_model = DEFAULT_MODEL

    # Giữ nguyên key và mật khẩu proxy cũ nếu UI không gửi mới hoặc gửi chuỗi mask.
    # Config hỏng: sao lưu nguyên bản trước khi ghi đè + cố cứu key/proxy, không mất trắng.
    file_existing_key = ""
    file_existing_proxy = ""
    existing_unknown: dict[str, Any] = {}
    if path.exists():
        raw_text = ""
        try:
            raw_text = path.read_text(encoding="utf-8")
            existing_raw = json.loads(raw_text)
            if not isinstance(existing_raw, dict):
                raise ValueError("config root is not an object")
            file_existing_key = str(existing_raw.get("api_key", "") or "").strip()
            file_existing_proxy = str(existing_raw.get("proxy_url", "") or "").strip()
            existing_unknown = dict(existing_raw)
        except (OSError, ValueError):
            if raw_text.strip():
                try:
                    from datetime import datetime, timezone
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
                    backup = path.with_name(f"{path.name}.corrupt-{stamp}.bak")
                    if not backup.exists():
                        backup.write_text(raw_text, encoding="utf-8")
                        _chmod_600_safe(backup)
                except OSError:
                    pass
                for field_name in ("api_key", "proxy_url"):
                    m = re.search(rf'"{field_name}"\s*:\s*"((?:[^"\\]|\\.)*)"', raw_text)
                    if m:
                        try:
                            salvaged = json.loads(f'"{m.group(1)}"')
                        except ValueError:
                            salvaged = m.group(1)
                        if field_name == "api_key":
                            file_existing_key = str(salvaged).strip()
                        else:
                            file_existing_proxy = str(salvaged).strip()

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

    new_proxy_mode = (
        proxy_mode.strip().lower()
        if isinstance(proxy_mode, str) and proxy_mode.strip().lower() in VALID_PROXY_MODES
        else current.proxy_mode
    )

    if proxy_url is not None:
        trimmed_proxy = proxy_url.strip()
        if not trimmed_proxy:
            stored_proxy = ""
        elif "••••" in trimmed_proxy and file_existing_proxy and trimmed_proxy == mask_proxy_url(file_existing_proxy):
            stored_proxy = file_existing_proxy
        else:
            stored_proxy = trimmed_proxy
    else:
        stored_proxy = file_existing_proxy

    new_no_proxy = current.no_proxy if no_proxy is None else str(no_proxy).strip()
    new_ca_bundle = current.ca_bundle_path if ca_bundle_path is None else str(ca_bundle_path).strip()
    new_verify_ssl = current.verify_ssl if verify_ssl is None else bool(verify_ssl)

    if clear_extra_headers:
        stored_extra_headers: dict[str, str] = {}
    elif extra_headers is not None:
        stored_extra_headers = validate_extra_headers(extra_headers)
    else:
        stored_extra_headers = dict(current.extra_headers)

    new_temp = current.temperature if temperature is None else max(0.0, min(2.0, float(temperature)))
    new_max_tokens = current.max_tokens if max_tokens is None else max(256, min(MAX_OUTPUT_TOKENS, int(max_tokens)))
    if context_window is None:
        new_context_window = current.context_window
    else:
        try:
            new_context_window = max(MIN_CONTEXT_WINDOW, min(MAX_CONTEXT_WINDOW, int(context_window)))
        except (TypeError, ValueError):
            new_context_window = current.context_window
    new_reasoning_effort = (
        reasoning_effort.strip().lower()
        if isinstance(reasoning_effort, str) and reasoning_effort.strip().lower() in VALID_REASONING_EFFORTS
        else current.reasoning_effort
    )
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
    if isinstance(skill_assignments, dict):
        new_skill_assignments = {
            str(k).strip().lower(): str(v).strip()
            for k, v in skill_assignments.items()
            if str(k).strip() and str(v).strip()
        }
    else:
        new_skill_assignments = dict(current.skill_assignments)

    payload = {
        **existing_unknown,
        "base_url": new_base,
        "api_key": stored_key,
        "model": new_model,
        "cheap_model": new_cheap_model,
        "temperature": new_temp,
        "max_tokens": new_max_tokens,
        "context_window": new_context_window,
        "reasoning_effort": new_reasoning_effort,
        "timeout_seconds": new_timeout,
        "proxy_mode": new_proxy_mode,
        "proxy_url": stored_proxy,
        "no_proxy": new_no_proxy,
        "ca_bundle_path": new_ca_bundle,
        "verify_ssl": new_verify_ssl,
        "extra_headers": stored_extra_headers,
        "optimization_mode": new_opt,
        "creativity_level": new_crea,
        "enable_vision_qa": new_vision_qa,
        "ui_theme": new_ui_theme,
        "budget": new_budget,
        "default_report_settings": new_settings,
        "skill_assignments": new_skill_assignments,
        "prompt_height": max(38, min(240, int(prompt_height))) if prompt_height is not None else current.prompt_height,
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
