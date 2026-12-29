"""OpenAI-compatible AI client (gateway nội bộ / Qwen DashScope / OpenRouter / OpenAI / proxy) hỗ trợ chuẩn hóa URL, proxy hệ thống/thủ công, CA nội bộ, header phụ, streaming & chẩn đoán chi tiết."""

from __future__ import annotations

import asyncio
import fnmatch
import html as html_lib
import ipaddress
import json
import os
import re
import ssl
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urljoin, urlsplit

import httpx

from app.config import (
    DEFAULT_CONTEXT_WINDOW,
    DEFAULT_MODEL,
    DEFAULT_PROXY_MODE,
    DEFAULT_REASONING_EFFORT,
    MAX_CONTEXT_WINDOW,
    MIN_CONTEXT_WINDOW,
    VALID_PROXY_MODES,
    VALID_REASONING_EFFORTS,
    sanitize_proxy_url,
    scrub_secret,
    scrub_url,
    validate_extra_headers,
)
from app.token_budget import extract_usage_from_response

# Tương thích gần với Cline / OpenAI SDK qua WAF/gateway công ty:
# - OpenAI Python SDK gửi `User-Agent: OpenAI/Python <ver>` (kèm X-Stainless-*), Cline (OpenAI JS SDK) gửi `OpenAI/JS <ver>`.
# - UA tùy chế cũ (`IndustrialReportStudio/1.0 (+local desktop)`) dễ bị WAF/proxy công ty chặn do chuỗi lạ/dấu ngoặc.
# - Chọn UA trung thực theo thư viện HTTP thực sự đang gọi (`python-httpx/<ver>`): tương thích WAF tốt hơn,
#   không giả mạo SDK hay trình duyệt, và KHÔNG gửi bất kỳ header phụ mặc định nào (không X-Stainless-*).
USER_AGENT = f"python-httpx/{httpx.__version__}"

_ENDPOINT_SUFFIXES = (
    "/chat/completions",
    "/completions",
    "/models",
)
_VERSION_SUFFIX_RE = re.compile(r"/v\d+(?:beta\d*)?$", re.IGNORECASE)

# Allowlist header phản hồi hữu ích cho chẩn đoán (tuyệt đối KHÔNG lấy set-cookie / cookie / auth)
_USEFUL_RESPONSE_HEADERS = (
    "server",
    "content-type",
    "location",
    "x-request-id",
    "request-id",
    "x-correlation-id",
    "x-amzn-requestid",
    "cf-ray",
    "via",
    "proxy-authenticate",
    "www-authenticate",
    "x-cache",
    "x-kong-upstream-status",
    "x-envoy-upstream-service-time",
)

_REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
_REDIRECT_SENSITIVE_QUERY_RE = re.compile(
    r"([?&](?:api_key|apikey|key|token|access_token|id_token|refresh_token|secret|client_secret|"
    r"auth|authorization|bearer|jwt|password|passwd|pwd|credential|session|session_id|sid|"
    r"ticket|code|samlrequest|samlresponse|sig|signature)=)(?!\[REDACTED)([^&#\s\"']+)",
    re.IGNORECASE,
)

_HTML_SKIP_TAGS = frozenset({"script", "style", "noscript", "template", "svg"})
_HTML_BLOCK_TAGS = frozenset({
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt",
    "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4",
    "h5", "h6", "header", "hr", "li", "main", "nav", "ol", "p", "pre", "section",
    "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul", "label", "button",
    "option",
})
_RAW_HTML_BOILERPLATE_RE = re.compile(
    r"<!DOCTYPE[^>]*>|<\s*/?\s*(?:html|head|body|meta|script|style|noscript|link|title)\b[^>]*>",
    re.IGNORECASE,
)

_PROXY_AUTH_TEXT_RE = re.compile(
    r"\b(?:proxy\s+authentication\s+required|proxy\s+auth(?:entication|orization)?|cache\s+access\s+denied)\b",
    re.IGNORECASE,
)
_SSO_TEXT_RE = re.compile(
    r"(?:\b(?:log\s*in|sign\s*in|sign-in|logon|sso|single\s+sign[- ]on|saml|oauth2?|openid|oidc|"
    r"password|passcode|username|adfs|okta|keycloak|microsoftonline|captive\s+portal)\b|"
    r"đăng\s+nhập|dang\s+nhap|mật\s+khẩu|mat\s+khau|xác\s+thực\s+người\s+dùng)",
    re.IGNORECASE,
)
_SSO_URL_RE = re.compile(
    r"(?:^|[/:._\-?&])(login|logon|signin|sign-in|sso|saml|oauth2?|auth|authenticate|"
    r"adfs|okta|keycloak|cas|dang-nhap)(?:$|[/:._\-?&])",
    re.IGNORECASE,
)
_FIREWALL_TEXT_RE = re.compile(
    r"(?:\b(?:blocked|access\s+denied|forbidden|firewall|policy|waf|web\s+filter|url\s+filter(?:ing)?|"
    r"fortiguard|zscaler|palo\s*alto|websense|forcepoint|bluecoat|symantec|sophos|cloudflare|"
    r"imperva|incapsula|barracuda|request\s+rejected|security\s+violation|denied\s+by|restricted)\b|"
    r"bị\s+chặn|bi\s+chan|tường\s+lửa|tuong\s+lua|từ\s+chối\s+truy\s+cập|tu\s+choi\s+truy\s+cap|"
    r"không\s+có\s+quyền|khong\s+co\s+quyen)",
    re.IGNORECASE,
)
_HOMEPAGE_TEXT_RE = re.compile(
    r"(?:\b(?:welcome|home|homepage|dashboard|portal|documentation|swagger|openapi|index\s+of|getting\s+started)\b|"
    r"trang\s+chủ|trang\s+chu)",
    re.IGNORECASE,
)

_PUBLIC_HOST_KEYWORDS = (
    "dashscope.aliyuncs.com",
    "dashscope-intl.aliyuncs.com",
    "dashscope-us.aliyuncs.com",
    "cn-hongkong.dashscope.aliyuncs.com",
    "openrouter.ai",
    "api.openai.com",
)


@dataclass
class ProxyResolution:
    mode: str  # "system" | "manual" | "off"
    proxy_url: Optional[str] = None
    proxy_display: str = ""
    source: str = "direct"
    bypassed: bool = False
    bypass_reason: str = ""

    def describe(self) -> str:
        if self.proxy_url and self.proxy_display:
            return f"Qua proxy {self.proxy_display} (chế độ: {self.mode}, nguồn: {self.source})"
        if self.bypassed:
            reason = self.bypass_reason or "NO_PROXY"
            return f"Đi thẳng (bỏ qua proxy theo {reason}, chế độ: {self.mode})"
        if self.mode == "off":
            return "Đi thẳng (chế độ proxy: off)"
        return f"Đi thẳng (không phát hiện proxy hệ thống, chế độ: {self.mode})"


@dataclass
class SSLResolution:
    verify: bool | str
    mode: str  # "default" | "custom_ca" | "disabled"
    summary: str


def _normalize_proxy_entry(raw_entry: str, default_scheme: str = "http") -> Optional[str]:
    cleaned = (raw_entry or "").strip()
    if not cleaned:
        return None
    if "://" not in cleaned:
        cleaned = f"{default_scheme}://{cleaned}"
    parsed = urlsplit(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https", "socks5", "socks5h"):
        return None
    if not parsed.hostname:
        return None
    try:
        _ = parsed.port
    except ValueError:
        return None
    return cleaned


def normalize_proxy_url(proxy_url: str) -> str:
    """Chuẩn hóa và kiểm định URL proxy nhập tay (vd http://host:port hoặc http://user:pass@host:port)."""
    cleaned = (proxy_url or "").strip()
    if not cleaned:
        raise AIClientError(
            code="INVALID_PROXY_URL",
            message="Chế độ proxy thủ công yêu cầu nhập URL proxy (ví dụ: http://proxy.corp.local:8080).",
            hint="Nhập URL proxy hợp lệ hoặc chuyển chế độ proxy sang 'Hệ thống' / 'Tắt'.",
        )
    if any(ch.isspace() for ch in cleaned):
        raise AIClientError(
            code="INVALID_PROXY_URL",
            message="URL proxy không được chứa khoảng trắng.",
            hint="Kiểm tra lại địa chỉ proxy (vd: http://proxy.corp.local:8080).",
        )
    candidate = cleaned if "://" in cleaned else f"http://{cleaned}"
    parsed = urlsplit(candidate)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https", "socks5", "socks5h"):
        raise AIClientError(
            code="INVALID_PROXY_URL",
            message=f"Giao thức proxy không được hỗ trợ: '{scheme}'. Chỉ hỗ trợ http://, https://, socks5://.",
            hint="Ví dụ hợp lệ: http://proxy.corp.local:8080 hoặc http://user:pass@proxy.corp.local:8080.",
        )
    if not parsed.hostname:
        raise AIClientError(
            code="INVALID_PROXY_URL",
            message="URL proxy thiếu tên máy chủ (host).",
            hint="Ví dụ hợp lệ: http://proxy.corp.local:8080.",
        )
    try:
        _ = parsed.port
    except ValueError as exc:
        raise AIClientError(
            code="INVALID_PROXY_URL",
            message="Cổng (port) trong URL proxy không hợp lệ.",
            hint="Cổng proxy phải là số nguyên từ 1 đến 65535 (vd: :8080 hoặc :3128).",
        ) from exc
    return candidate


def parse_windows_proxy_server(proxy_server: str, target_scheme: str = "https") -> Optional[str]:
    """
    Hàm thuần phân tích chuỗi `ProxyServer` trong Windows Registry Internet Settings.
    Hỗ trợ cả 2 định dạng chuẩn Windows:
    - Dạng đơn: `proxy.corp.local:8080` hoặc `http://proxy.corp.local:8080` (áp cho cả http & https)
    - Dạng theo giao thức: `http=proxy1:8080;https=proxy2:8443;ftp=ftp-proxy:21`
    """
    raw = (proxy_server or "").strip()
    if not raw:
        return None
    scheme = (target_scheme or "https").strip().lower()

    if "=" not in raw:
        return _normalize_proxy_entry(raw, default_scheme="http")

    mapping: dict[str, str] = {}
    for segment in raw.split(";"):
        part = segment.strip()
        if not part or "=" not in part:
            continue
        proto, val = part.split("=", 1)
        proto_key = proto.strip().lower()
        val_clean = val.strip()
        if not proto_key or not val_clean:
            continue
        default_proto = "socks5" if proto_key.startswith("socks") else "http"
        normalized = _normalize_proxy_entry(val_clean, default_scheme=default_proto)
        if normalized:
            mapping[proto_key] = normalized

    if scheme in mapping:
        return mapping[scheme]
    if "all" in mapping:
        return mapping["all"]
    if "*" in mapping:
        return mapping["*"]
    return None


def parse_macos_scutil_proxy(scutil_output: str, target_scheme: str = "https") -> tuple[Optional[str], str]:
    """
    Hàm thuần phân tích đầu ra của `scutil --proxy` trên macOS.
    Trả về `(proxy_url_or_None, exceptions_csv)`.
    """
    if not scutil_output:
        return None, ""
    values: dict[str, str] = {}
    exceptions: list[str] = []
    in_exceptions = False

    for line in scutil_output.splitlines():
        stripped = line.strip()
        if stripped.startswith("ExceptionsList"):
            in_exceptions = True
            continue
        if in_exceptions:
            if stripped.startswith("}"):
                in_exceptions = False
                continue
            if ":" in stripped:
                _, exc_val = stripped.split(":", 1)
                exc_clean = exc_val.strip()
                if exc_clean:
                    exceptions.append(exc_clean)
            continue
        if ":" in stripped:
            k, v = stripped.split(":", 1)
            values[k.strip()] = v.strip()

    scheme = (target_scheme or "https").strip().lower()
    proxy_url: Optional[str] = None
    if scheme == "https" and values.get("HTTPSEnable") == "1" and values.get("HTTPSProxy"):
        host = values["HTTPSProxy"]
        port = values.get("HTTPSPort", "").strip()
        proxy_url = _normalize_proxy_entry(f"{host}:{port}" if port else host, default_scheme="http")
    elif scheme == "http" and values.get("HTTPEnable") == "1" and values.get("HTTPProxy"):
        host = values["HTTPProxy"]
        port = values.get("HTTPPort", "").strip()
        proxy_url = _normalize_proxy_entry(f"{host}:{port}" if port else host, default_scheme="http")

    return proxy_url, ",".join(exceptions)


def _extract_host_and_port(host_or_url: str) -> tuple[str, Optional[int]]:
    raw = (host_or_url or "").strip()
    if not raw:
        return "", None
    candidate = raw if "://" in raw else f"http://{raw}"
    try:
        parsed = urlsplit(candidate)
        hostname = (parsed.hostname or "").strip().lower().rstrip(".")
        try:
            port = parsed.port
        except ValueError:
            port = None
        return hostname, port
    except Exception:
        return raw.lower().rstrip("."), None


def should_bypass_proxy(host: str, no_proxy: str) -> bool:
    """
    Hàm thuần kiểm tra host (hoặc URL) có khớp danh sách NO_PROXY / ProxyOverride hay không.
    Hỗ trợ:
    - Phân tách bằng dấu phẩy `,` hoặc chấm phẩy `;`
    - `*` (bỏ qua mọi host)
    - `<local>` (host không có dấu chấm, localhost, 127.0.0.1, ::1)
    - Wildcard `*.domain.local`, `gw-*.corp.local`, `10.*`
    - Hậu tố tên miền `corp.local` hoặc `.corp.local` (không khớp nhầm `notcorp.local`)
    - Kèm cổng `host:8080` và dải IP CIDR `10.0.0.0/8`
    """
    hostname, host_port = _extract_host_and_port(host)
    if not hostname or not (no_proxy or "").strip():
        return False

    try:
        ip_obj: Optional[ipaddress.IPv4Address | ipaddress.IPv6Address] = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    tokens = re.split(r"[,;\s]+", no_proxy.strip())
    for raw_token in tokens:
        rule = raw_token.strip().lower()
        if not rule:
            continue
        if rule == "*":
            return True
        if rule == "<local>":
            if "." not in hostname or hostname in ("localhost", "127.0.0.1", "::1"):
                return True
            continue

        # Dải CIDR (vd 10.0.0.0/8, 192.168.0.0/16)
        if "/" in rule and ip_obj is not None:
            try:
                net = ipaddress.ip_network(rule, strict=False)
                if ip_obj in net:
                    return True
            except ValueError:
                pass
            continue

        # Bỏ scheme nếu người dùng lỡ ghi http://host trong NO_PROXY
        if "://" in rule:
            rule = rule.split("://", 1)[1].split("/", 1)[0]

        # Tách cổng tùy chọn trên rule (hỗ trợ IPv6 [::1]:8080)
        rule_host = rule
        rule_port: Optional[int] = None
        if rule.startswith("["):
            if "]:" in rule:
                h_part, p_part = rule.rsplit("]:", 1)
                rule_host = h_part.lstrip("[")
                if p_part.isdigit():
                    rule_port = int(p_part)
            else:
                rule_host = rule.strip("[]")
        elif rule.count(":") == 1:
            h_part, p_part = rule.rsplit(":", 1)
            if p_part.isdigit():
                rule_host = h_part
                rule_port = int(p_part)

        rule_host = rule_host.strip().rstrip(".")
        if not rule_host:
            continue
        if rule_port is not None:
            if host_port is None or host_port != rule_port:
                continue

        # Wildcard glob (*.domain.com, 10.*, gw-*.corp.local)
        if "*" in rule_host or "?" in rule_host:
            if fnmatch.fnmatchcase(hostname, rule_host):
                return True
            continue

        # Hậu tố tên miền (.corp.local hoặc corp.local)
        suffix = rule_host.lstrip(".")
        if not suffix:
            continue
        if hostname == suffix or hostname.endswith(f".{suffix}"):
            return True

    return False


def _read_windows_registry_proxy() -> tuple[bool, str, str]:
    """Đọc cấu hình proxy Windows từ HKCU\\...\\Internet Settings qua stdlib `winreg`."""
    try:
        import winreg  # type: ignore[import-not-found]
    except ImportError:
        return False, "", ""

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            try:
                enabled_val, _ = winreg.QueryValueEx(key, "ProxyEnable")
                enabled = bool(int(enabled_val))
            except (OSError, ValueError, TypeError):
                enabled = False
            if not enabled:
                return False, "", ""
            try:
                server_val, _ = winreg.QueryValueEx(key, "ProxyServer")
                proxy_server = str(server_val or "").strip()
            except OSError:
                proxy_server = ""
            try:
                override_val, _ = winreg.QueryValueEx(key, "ProxyOverride")
                proxy_override = str(override_val or "").strip()
            except OSError:
                proxy_override = ""
            return enabled, proxy_server, proxy_override
    except OSError:
        return False, "", ""


def _read_macos_scutil_proxy() -> str:
    """Đọc proxy hệ thống macOS qua lệnh `scutil --proxy` (không cần thư viện ngoài)."""
    try:
        proc = subprocess.run(
            ["scutil", "--proxy"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        return proc.stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _combine_no_proxy(*parts: str) -> str:
    items = [p.strip() for p in parts if p and p.strip()]
    return ",".join(items)


def _lookup_env_proxy(env: Mapping[str, str], target_scheme: str) -> tuple[Optional[str], str]:
    scheme = (target_scheme or "https").lower()
    if scheme == "https":
        order = ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")
    else:
        order = ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")
    for var_name in order:
        val = str(env.get(var_name, "") or "").strip()
        if val:
            norm = _normalize_proxy_entry(val, default_scheme="http")
            if norm:
                return norm, f"env ({var_name})"
    return None, ""


def resolve_proxy_for_url(
    target_url: str,
    *,
    proxy_mode: str = DEFAULT_PROXY_MODE,
    manual_proxy_url: str = "",
    no_proxy: str = "",
    env: Optional[Mapping[str, str]] = None,
    platform_name: Optional[str] = None,
) -> ProxyResolution:
    """
    Xác định đường đi proxy cho URL đích (Base URL người dùng nhập):
    - `off`: luôn đi thẳng (không proxy).
    - `manual`: dùng `manual_proxy_url`, tôn trọng NO_PROXY/no_proxy.
    - `system`: tôn trọng NO_PROXY/no_proxy; đọc env HTTP_PROXY/HTTPS_PROXY/ALL_PROXY,
      và tự đọc Windows Registry (`winreg`) trên Windows / `scutil --proxy` trên macOS.
    """
    mode = (proxy_mode or DEFAULT_PROXY_MODE).strip().lower()
    if mode not in VALID_PROXY_MODES:
        mode = DEFAULT_PROXY_MODE

    if mode == "off":
        return ProxyResolution(mode="off", proxy_url=None, proxy_display="", source="off")

    effective_env: Mapping[str, str] = os.environ if env is None else env
    env_no_proxy = _combine_no_proxy(
        str(effective_env.get("NO_PROXY", "") or ""),
        str(effective_env.get("no_proxy", "") or ""),
        no_proxy,
    )
    parsed_target = urlsplit(target_url)
    target_scheme = (parsed_target.scheme or "https").lower()

    if mode == "manual":
        norm_manual = normalize_proxy_url(manual_proxy_url)
        if should_bypass_proxy(target_url, env_no_proxy):
            return ProxyResolution(
                mode="manual",
                proxy_url=None,
                proxy_display="",
                source="bypassed",
                bypassed=True,
                bypass_reason="NO_PROXY",
            )
        return ProxyResolution(
            mode="manual",
            proxy_url=norm_manual,
            proxy_display=sanitize_proxy_url(norm_manual),
            source="manual",
        )

    # Chế độ system
    if should_bypass_proxy(target_url, env_no_proxy):
        return ProxyResolution(
            mode="system",
            proxy_url=None,
            proxy_display="",
            source="bypassed",
            bypassed=True,
            bypass_reason="NO_PROXY",
        )

    env_proxy, env_source = _lookup_env_proxy(effective_env, target_scheme)
    if env_proxy:
        return ProxyResolution(
            mode="system",
            proxy_url=env_proxy,
            proxy_display=sanitize_proxy_url(env_proxy),
            source=env_source,
        )

    plat = (platform_name or sys.platform).lower()
    if plat.startswith("win"):
        enabled, proxy_server, proxy_override = _read_windows_registry_proxy()
        if enabled and proxy_server:
            combined_override = _combine_no_proxy(env_no_proxy, proxy_override)
            if should_bypass_proxy(target_url, combined_override):
                return ProxyResolution(
                    mode="system",
                    proxy_url=None,
                    proxy_display="",
                    source="bypassed",
                    bypassed=True,
                    bypass_reason="Windows ProxyOverride / NO_PROXY",
                )
            win_proxy = parse_windows_proxy_server(proxy_server, target_scheme=target_scheme)
            if win_proxy:
                return ProxyResolution(
                    mode="system",
                    proxy_url=win_proxy,
                    proxy_display=sanitize_proxy_url(win_proxy),
                    source="windows_registry",
                )
    elif plat == "darwin":
        scutil_out = _read_macos_scutil_proxy()
        mac_proxy, mac_exceptions = parse_macos_scutil_proxy(scutil_out, target_scheme=target_scheme)
        if mac_proxy:
            combined_mac_exc = _combine_no_proxy(env_no_proxy, mac_exceptions)
            if should_bypass_proxy(target_url, combined_mac_exc):
                return ProxyResolution(
                    mode="system",
                    proxy_url=None,
                    proxy_display="",
                    source="bypassed",
                    bypassed=True,
                    bypass_reason="macOS ExceptionsList / NO_PROXY",
                )
            return ProxyResolution(
                mode="system",
                proxy_url=mac_proxy,
                proxy_display=sanitize_proxy_url(mac_proxy),
                source="macos_scutil",
            )

    return ProxyResolution(mode="system", proxy_url=None, proxy_display="", source="system_none")


def resolve_ssl_verify(*, ca_bundle_path: str = "", verify_ssl: bool = True) -> SSLResolution:
    """
    Thứ tự ưu tiên xác minh SSL:
    1. Tắt xác minh SSL (`verify_ssl=False` do user chủ động bật) -> `verify=False`
    2. Chứng chỉ CA nội bộ (`ca_bundle_path`) -> kiểm tra file tồn tại, lỗi rõ nếu thiếu -> `verify=<path>`
    3. Mặc định hệ thống/httpx -> `verify=True`
    """
    if not verify_ssl:
        return SSLResolution(
            verify=False,
            mode="disabled",
            summary="Tắt xác minh SSL (KHÔNG AN TOÀN — chỉ nên dùng tạm để chẩn đoán)",
        )
    cleaned_ca = (ca_bundle_path or "").strip()
    if cleaned_ca:
        ca_path = Path(cleaned_ca).expanduser()
        if not ca_path.exists() or not ca_path.is_file():
            raise AIClientError(
                code="CA_BUNDLE_NOT_FOUND",
                message=f"Không tìm thấy file chứng chỉ CA nội bộ: {cleaned_ca}",
                hint=(
                    "Kiểm tra lại đường dẫn file chứng chỉ CA (.pem/.crt) hoặc bấm 'Chọn file CA' "
                    "để trỏ tới file hợp lệ. Ứng dụng không âm thầm bỏ qua file CA bị thiếu."
                ),
            )
        return SSLResolution(
            verify=str(ca_path),
            mode="custom_ca",
            summary=f"CA nội bộ ({ca_path.name})",
        )
    return SSLResolution(
        verify=True,
        mode="default",
        summary="Mặc định (httpx/certifi)",
    )


def _scrub_text_strict(
    text: str,
    *,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> str:
    """Scrub toàn diện: API key, mật khẩu proxy, giá trị header phụ, Bearer token và query nhạy cảm."""
    if not text:
        return ""
    cleaned = scrub_secret(text, api_key, proxy_url=proxy_url, extra_headers=extra_headers)
    cleaned = _REDIRECT_SENSITIVE_QUERY_RE.sub(r"\1[REDACTED_SECRET]", cleaned)
    return scrub_secret(cleaned, api_key, proxy_url=proxy_url, extra_headers=extra_headers)


def _scrub_redirect_url(
    url: str,
    *,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> str:
    """Scrub URL / đích Location redirect: che userinfo, bí mật và mọi tham số query nhạy cảm."""
    if not url:
        return ""
    safe = scrub_url(url, api_key, proxy_url=proxy_url, extra_headers=extra_headers)
    safe = _REDIRECT_SENSITIVE_QUERY_RE.sub(r"\1[REDACTED_SECRET]", safe)
    return scrub_secret(safe, api_key, proxy_url=proxy_url, extra_headers=extra_headers)


def _safe_response_text(response: httpx.Response) -> str:
    try:
        return response.text or ""
    except Exception:
        return ""


def _get_response_url(response: httpx.Response, fallback_url: str = "") -> str:
    try:
        if response.request is not None and response.url is not None:
            return str(response.url)
    except RuntimeError:
        pass
    return fallback_url


def _is_redirect_status(status_code: int) -> bool:
    return status_code in _REDIRECT_STATUS_CODES or (300 <= status_code < 400)


class _HTMLTextExtractor(HTMLParser):
    """Trích <title> và nội dung văn bản chính của trang HTML bằng stdlib html.parser (bỏ script/style/noscript)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._in_title: bool = False
        self.title_parts: list[str] = []
        self.body_parts: list[str] = []
        self.has_password_input: bool = False
        self.form_actions: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = (tag or "").lower()
        if t in _HTML_SKIP_TAGS:
            self._skip_stack.append(t)
            return
        if self._skip_stack:
            return
        if t == "title":
            self._in_title = True
            return
        if t == "input":
            attr_map = {(k or "").lower(): (v or "").lower() for k, v in attrs}
            if attr_map.get("type") == "password":
                self.has_password_input = True
        elif t == "form":
            for k, v in attrs:
                if (k or "").lower() == "action" and v:
                    self.form_actions.append(v.strip())
        if t in _HTML_BLOCK_TAGS:
            self.body_parts.append(" ")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = (tag or "").lower()
        if self._skip_stack:
            return
        if t == "input":
            attr_map = {(k or "").lower(): (v or "").lower() for k, v in attrs}
            if attr_map.get("type") == "password":
                self.has_password_input = True
        if t in _HTML_BLOCK_TAGS:
            self.body_parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        t = (tag or "").lower()
        if t in _HTML_SKIP_TAGS and self._skip_stack:
            for idx in range(len(self._skip_stack) - 1, -1, -1):
                if self._skip_stack[idx] == t:
                    del self._skip_stack[idx:]
                    break
            return
        if t == "title":
            self._in_title = False
            return
        if not self._skip_stack and t in _HTML_BLOCK_TAGS:
            self.body_parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_stack or not data:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.body_parts.append(data)


def is_html_response(response: httpx.Response, raw_text: Optional[str] = None) -> bool:
    """Nhận diện phản hồi là trang HTML/XHTML dựa trên Content-Type hoặc cấu trúc mở đầu nội dung."""
    content_type = (response.headers.get("content-type") or "").lower()
    if "text/html" in content_type or "application/xhtml" in content_type:
        return True
    text = raw_text if raw_text is not None else _safe_response_text(response)
    stripped = text.lstrip()
    if not stripped:
        return False
    head = stripped[:512].lower()
    if head.startswith(("<!doctype html", "<!doctype xhtml", "<html", "<head", "<body", "<title")):
        return True
    if head.startswith("<?xml") and ("<html" in head or "xhtml" in head or "<!doctype" in head):
        return True
    if not head.startswith(("{", "[", "data:")) and re.search(
        r"<\s*(?:!doctype\b|html\b|head\b|body\b|title\b|meta\b|script\b|style\b)",
        head,
    ):
        return True
    return False


def parse_html_page(raw_html: str, *, max_length: int = 300) -> dict[str, Any]:
    """
    Parse tiêu đề (<title>) và nội dung văn bản chính của trang HTML bằng stdlib html.parser:
    - Bỏ script/style/noscript/template/svg
    - Giải mã HTML entity, gộp khoảng trắng, cắt gọn ~max_length (~300 ký tự)
    - Loại bỏ hoàn toàn DOCTYPE/thẻ HTML thô
    """
    parser = _HTMLTextExtractor()
    sample = (raw_html or "")[:262144]
    try:
        parser.feed(sample)
        parser.close()
    except Exception:
        pass

    raw_title = html_lib.unescape("".join(parser.title_parts))
    raw_body = html_lib.unescape("".join(parser.body_parts))

    title = re.sub(r"\s+", " ", _RAW_HTML_BOILERPLATE_RE.sub(" ", raw_title)).strip()
    body_full = re.sub(r"\s+", " ", _RAW_HTML_BOILERPLATE_RE.sub(" ", raw_body)).strip()

    limit = max(80, int(max_length))
    title_limit = min(100, limit // 2)
    title_cut = title[:title_limit].rstrip() + ("…" if len(title) > title_limit else "")
    body_cut = body_full[:limit].rstrip() + ("…" if len(body_full) > limit else "")

    if title_cut and body_full:
        if body_full.lower() == title.lower():
            excerpt = f"Tiêu đề: {title_cut}"
        else:
            prefix = f"Tiêu đề: {title_cut} | Nội dung: "
            rem = max(60, limit - len(prefix))
            b_part = body_full[:rem].rstrip() + ("…" if len(body_full) > rem else "")
            excerpt = f"{prefix}{b_part}"
    elif title_cut:
        excerpt = f"Tiêu đề: {title_cut}"
    elif body_cut:
        excerpt = body_cut
    else:
        excerpt = "(trang HTML không có nội dung văn bản hiển thị)"

    return {
        "title": title_cut,
        "body_text": body_cut,
        "body_full": body_full[:2000],
        "excerpt": excerpt,
        "has_password_input": parser.has_password_input,
        "form_actions": parser.form_actions[:5],
    }


@dataclass
class NonJSONResponseDiagnosis:
    category: str  # "proxy_auth" | "sso_login" | "firewall_blocked" | "wrong_path_homepage" | "redirect" | "html_error"
    category_label: str
    status_code: int
    content_type: str
    request_url: str
    final_url: str
    redirect_location: str
    is_html: bool
    is_redirect: bool
    title: str
    body_text: str
    excerpt: str
    error_code: str
    message: str
    hint: str
    server_detail: str
    attempt_detail: str
    response_headers: dict[str, str]


def _should_diagnose_non_json(response: httpx.Response) -> bool:
    if _is_redirect_status(response.status_code):
        return True
    if response.status_code == 407 or bool((response.headers.get("proxy-authenticate") or "").strip()):
        return True
    return is_html_response(response)


def diagnose_html_or_redirect_response(
    response: httpx.Response,
    *,
    endpoint: str,
    request_url: str,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> NonJSONResponseDiagnosis:
    """
    Phân tích và phân loại phản hồi HTML / Redirect (3xx) / Proxy Auth (407):
    (d) Proxy yêu cầu xác thực 407 (status 407 hoặc header Proxy-Authenticate)
    (a) Trang đăng nhập SSO / proxy auth (login/sign in/đăng nhập/sso/saml/oauth/password hoặc Location login/sso/auth)
    (b) Trang chặn tường lửa / WAF / proxy (blocked/access denied/forbidden/firewall/policy hoặc 403 HTML)
    (c) Sai đường dẫn gateway trả trang chủ (welcome/home/trang chủ hoặc HTML 200/404 không dấu hiệu trên)
    """
    scrub_kw = {
        "api_key": api_key,
        "proxy_url": proxy_url,
        "extra_headers": extra_headers,
    }
    status_code = response.status_code
    content_type_raw = (response.headers.get("content-type") or "").strip()
    content_type = _scrub_text_strict(content_type_raw, **scrub_kw) if content_type_raw else ""
    ct_disp = content_type or "(không khai báo)"
    proxy_auth_hdr = (response.headers.get("proxy-authenticate") or "").strip()

    resp_url_raw = _get_response_url(response, fallback_url=request_url)
    safe_req_url = _scrub_redirect_url(request_url, **scrub_kw)
    safe_resp_url = _scrub_redirect_url(resp_url_raw, **scrub_kw)

    location_raw = (response.headers.get("location") or "").strip()
    redirect_location = ""
    if location_raw:
        resolved_loc = urljoin(resp_url_raw or request_url, location_raw)
        redirect_location = _scrub_redirect_url(resolved_loc, **scrub_kw)

    is_redirect = _is_redirect_status(status_code)
    raw_text = _safe_response_text(response)
    is_html = is_html_response(response, raw_text)

    if is_html:
        parsed = parse_html_page(raw_text, max_length=300)
        title = _scrub_text_strict(parsed["title"], **scrub_kw)
        body_text = _scrub_text_strict(parsed["body_text"], **scrub_kw)
        excerpt = _scrub_text_strict(parsed["excerpt"], **scrub_kw)
        classify_text = f"{parsed['title']} {parsed['body_full']}".strip()
        has_password_input = bool(parsed["has_password_input"])
        form_actions = list(parsed["form_actions"])
    else:
        title = ""
        compact_plain = re.sub(r"\s+", " ", raw_text).strip()
        body_text = _scrub_text_strict(
            compact_plain[:300].rstrip() + ("…" if len(compact_plain) > 300 else ""),
            **scrub_kw,
        )
        excerpt = body_text
        classify_text = compact_plain[:2000]
        has_password_input = False
        form_actions = []

    final_url = redirect_location or safe_resp_url or safe_req_url
    url_signals = " ".join(x for x in (location_raw, redirect_location, safe_resp_url, *form_actions) if x)

    # Thứ tự phân loại ưu tiên: (d) 407 Proxy Auth -> (a) SSO Login -> (b) Firewall Block -> (c) Wrong Path Homepage -> Fallback
    if status_code == 407 or proxy_auth_hdr or _PROXY_AUTH_TEXT_RE.search(classify_text):
        category = "proxy_auth"
        category_label = "Proxy yêu cầu xác thực (407 Proxy Authentication Required)"
        error_code = "PROXY_ERROR"
        hint = (
            "Proxy công ty yêu cầu xác thực trước khi ra gateway/internet. "
            "(1) Kiểm tra cấu hình proxy hệ thống (chế độ 'Hệ thống'), hoặc chuyển sang 'Thủ công' nếu IT cấp tài khoản proxy "
            "(http://user:pass@proxy:port), hoặc thêm tên miền gateway nội bộ vào NO_PROXY / chọn 'Tắt (đi thẳng)' nếu nằm trong LAN; "
            "(2) Kiểm tra máy đã đăng nhập mạng nội bộ / VPN công ty chưa; "
            "(3) Xin bộ phận IT cung cấp đúng Base URL API (phân biệt URL trang web với URL API thường kết thúc bằng /v1); "
            "(4) Không nhập mật khẩu SSO vào ứng dụng."
        )
    elif (
        has_password_input
        or _SSO_TEXT_RE.search(classify_text)
        or _SSO_URL_RE.search(url_signals)
    ):
        category = "sso_login"
        category_label = "Trang đăng nhập SSO / xác thực proxy (SSO / Proxy Auth)"
        error_code = "INVALID_JSON" if 200 <= status_code < 300 else f"HTTP_{status_code}"
        hint = (
            "Gateway hoặc proxy đang yêu cầu đăng nhập SSO/web (ứng dụng chủ động không tự theo chuyển hướng đăng nhập "
            "và không gửi cookie trình duyệt hay API key sang trang login). "
            "(1) Kiểm tra máy đã kết nối và đăng nhập mạng nội bộ / VPN công ty chưa; "
            "(2) Kiểm tra cấu hình proxy hệ thống (Hệ thống / Thủ công / NO_PROXY); "
            "(3) Xin bộ phận IT cung cấp đúng Base URL API nội bộ hỗ trợ API key (phân biệt URL trang web/portal với URL API /v1); "
            "(4) Tuyệt đối không nhập mật khẩu SSO vào ứng dụng."
        )
    elif _FIREWALL_TEXT_RE.search(classify_text) or (status_code == 403 and is_html):
        category = "firewall_blocked"
        category_label = "Trang chặn tường lửa / WAF / Proxy công ty"
        error_code = "INVALID_JSON" if 200 <= status_code < 300 else f"HTTP_{status_code}"
        hint = (
            "Kết nối bị tường lửa / WAF / chính sách proxy công ty chặn và trả về trang HTML. "
            "(1) Kiểm tra cấu hình proxy hệ thống (thử chế độ 'Hệ thống', cấu hình 'Thủ công', hoặc thêm host nội bộ vào NO_PROXY / 'Tắt'); "
            "(2) Kiểm tra máy đã đăng nhập mạng nội bộ / VPN công ty chưa; "
            "(3) Xin bộ phận IT xác nhận đúng Base URL API (phân biệt URL trang web với URL API /v1) và mở quyền truy cập cho API key; "
            "(4) Không nhập mật khẩu SSO vào ứng dụng."
        )
    elif (
        _HOMEPAGE_TEXT_RE.search(classify_text)
        or (200 <= status_code < 300 and is_html)
        or (status_code == 404 and is_html)
    ):
        category = "wrong_path_homepage"
        category_label = "Sai đường dẫn API — gateway/máy chủ trả trang chủ / trang web HTML"
        error_code = "INVALID_JSON" if 200 <= status_code < 300 else f"HTTP_{status_code}"
        hint = (
            "Có thể bạn đang dán URL trang web/trang chủ thay vì endpoint OpenAI-compatible API. "
            "(1) Xin bộ phận IT cung cấp đúng Base URL API (phân biệt URL trang web/portal với URL API thường có hậu tố /v1 hoặc /api/v1); "
            "(2) Kiểm tra cấu hình proxy hệ thống và NO_PROXY; "
            "(3) Kiểm tra đã đăng nhập mạng nội bộ / VPN công ty chưa; "
            "(4) Không nhập mật khẩu SSO vào ứng dụng."
        )
    elif is_redirect:
        category = "redirect"
        category_label = "Chuyển hướng HTTP (Redirect) — không tự theo để tránh rò API key"
        error_code = f"HTTP_{status_code}"
        hint = (
            "Máy chủ trả mã chuyển hướng (3xx); ứng dụng chủ động không tự follow redirect để tránh gửi nhầm Authorization / API key sang host khác. "
            "(1) Kiểm tra cấu hình proxy hệ thống (Hệ thống / Thủ công / NO_PROXY); "
            "(2) Kiểm tra máy đã đăng nhập mạng nội bộ / VPN công ty chưa; "
            "(3) Xin bộ phận IT cung cấp đúng Base URL API đích (phân biệt URL trang web với URL API /v1); "
            "(4) Không nhập mật khẩu SSO vào ứng dụng."
        )
    else:
        category = "html_error"
        category_label = "Máy chủ / Gateway trả trang HTML lỗi thay vì JSON API"
        error_code = "INVALID_JSON" if 200 <= status_code < 300 else f"HTTP_{status_code}"
        hint = (
            "Máy chủ trả về trang HTML lỗi thay vì JSON chuẩn OpenAI API. "
            "(1) Kiểm tra cấu hình proxy hệ thống (Hệ thống / Thủ công / NO_PROXY); "
            "(2) Kiểm tra máy đã đăng nhập mạng nội bộ / VPN công ty chưa; "
            "(3) Xin bộ phận IT cung cấp đúng Base URL API (phân biệt URL trang web với URL API /v1); "
            "(4) Không nhập mật khẩu SSO vào ứng dụng."
        )

    safe_headers = extract_safe_response_headers(response, **scrub_kw)
    if redirect_location and "location" not in safe_headers:
        safe_headers["location"] = redirect_location

    excerpt_suffix = f" Nội dung trang: {excerpt}" if excerpt else ""
    if is_redirect and redirect_location:
        message = (
            f"Endpoint {endpoint} trả về chuyển hướng HTTP {status_code} "
            f"(Phân loại: {category_label}; Content-Type: {ct_disp}; "
            f"Đích chuyển hướng / URL cuối: {redirect_location}). "
            f"Ứng dụng không tự theo chuyển hướng để tránh rò API key.{excerpt_suffix}"
        )
    else:
        message = (
            f"Endpoint {endpoint} trả về trang HTML thay vì JSON "
            f"(HTTP {status_code} — Phân loại: {category_label}; "
            f"Content-Type: {ct_disp}; URL cuối: {final_url}).{excerpt_suffix}"
        )

    server_detail_parts: list[str] = [f"Phân loại: {category_label}"]
    if content_type:
        server_detail_parts.append(f"Content-Type: {content_type}")
    if is_redirect and redirect_location:
        server_detail_parts.append(f"Đích chuyển hướng: {redirect_location}")
    if excerpt:
        server_detail_parts.append(excerpt)
    server_detail = " | ".join(server_detail_parts)

    short_preview = excerpt[:160].rstrip() + ("…" if len(excerpt) > 160 else "") if excerpt else ""
    if is_redirect and redirect_location:
        attempt_detail = f"[{category_label}] Location -> {redirect_location}"
        if short_preview:
            attempt_detail = f"{attempt_detail} ({short_preview})"
    elif short_preview:
        attempt_detail = f"[{category_label}] {short_preview}"
    else:
        attempt_detail = f"[{category_label}] Content-Type: {ct_disp}"

    return NonJSONResponseDiagnosis(
        category=category,
        category_label=category_label,
        status_code=status_code,
        content_type=content_type,
        request_url=safe_req_url,
        final_url=final_url,
        redirect_location=redirect_location,
        is_html=is_html,
        is_redirect=is_redirect,
        title=title,
        body_text=body_text,
        excerpt=excerpt,
        error_code=error_code,
        message=_scrub_text_strict(message, **scrub_kw),
        hint=_scrub_text_strict(hint, **scrub_kw),
        server_detail=_scrub_text_strict(server_detail, **scrub_kw),
        attempt_detail=_scrub_text_strict(attempt_detail, **scrub_kw),
        response_headers=safe_headers,
    )


def _build_error_from_diagnosis(
    diag: NonJSONResponseDiagnosis,
    *,
    attempts: Optional[list[dict[str, Any]]] = None,
    network_info: Optional[dict[str, Any]] = None,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> AIClientError:
    return AIClientError(
        code=diag.error_code,
        status_code=diag.status_code,
        url=diag.request_url,
        final_url=diag.final_url,
        content_type=diag.content_type or "(không khai báo)",
        html_category=diag.category,
        html_classification=diag.category_label,
        attempts=attempts,
        server_detail=diag.server_detail,
        response_headers=diag.response_headers,
        network_info=network_info,
        message=diag.message,
        hint=diag.hint,
        api_key=api_key,
        proxy_url=proxy_url,
        extra_headers=extra_headers,
    )


def extract_safe_response_headers(
    response: httpx.Response,
    *,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Lọc các header phản hồi hữu ích cho chẩn đoán (không bao giờ lấy set-cookie hay header bí mật)."""
    safe: dict[str, str] = {}
    for key in _USEFUL_RESPONSE_HEADERS:
        val = response.headers.get(key)
        if val:
            raw_val = str(val).strip()
            if key == "location":
                safe[key] = _scrub_redirect_url(
                    raw_val[:400],
                    api_key=api_key,
                    proxy_url=proxy_url,
                    extra_headers=extra_headers,
                )
            else:
                safe[key] = _scrub_text_strict(
                    raw_val[:200],
                    api_key=api_key,
                    proxy_url=proxy_url,
                    extra_headers=extra_headers,
                )
    return safe


def build_diagnostic_text(
    *,
    code: str,
    message: str,
    hint: str = "",
    status_code: Optional[int] = None,
    url: str = "",
    final_url: str = "",
    content_type: str = "",
    html_classification: str = "",
    attempts: Optional[list[dict[str, Any]]] = None,
    server_detail: str = "",
    response_headers: Optional[dict[str, str]] = None,
    network_info: Optional[dict[str, Any]] = None,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> str:
    """Tạo chuỗi chẩn đoán lỗi sẵn sao chép, luôn scrub sạch API key, mật khẩu proxy, query token và giá trị header phụ."""
    def _scrub(s: str) -> str:
        return _scrub_text_strict(s, api_key=api_key, proxy_url=proxy_url, extra_headers=extra_headers)

    def _scrub_u(u: str) -> str:
        return _scrub_redirect_url(u, api_key=api_key, proxy_url=proxy_url, extra_headers=extra_headers)

    lines = ["[Industrial Report Studio — Chẩn đoán API]"]
    status_part = f" (HTTP {status_code})" if status_code is not None else ""
    lines.append(f"Mã lỗi: {code}{status_part}")
    if html_classification:
        lines.append(f"Phân loại: {_scrub(html_classification)}")
    if url:
        lines.append(f"URL gọi: {_scrub_u(url)}")
    if final_url:
        lines.append(f"URL cuối / đích redirect: {_scrub_u(final_url)}")
    if content_type:
        lines.append(f"Content-Type: {_scrub(content_type)}")

    if isinstance(network_info, dict) and network_info:
        route_summary = str(network_info.get("route_summary") or "").strip()
        proxy_mode = str(network_info.get("proxy_mode") or "").strip()
        ssl_summary = str(network_info.get("ssl_summary") or "").strip()
        header_names = network_info.get("extra_header_names")
        if route_summary:
            lines.append(f"Đường đi mạng: {_scrub(route_summary)}")
        if proxy_mode:
            lines.append(f"Chế độ proxy: {proxy_mode}")
        if ssl_summary:
            lines.append(f"Xác minh SSL / CA: {_scrub(ssl_summary)}")
        if isinstance(header_names, list) and header_names:
            names_joined = ", ".join(str(n) for n in header_names if str(n).strip())
            if names_joined:
                lines.append(f"Header phụ đã gửi: {names_joined} (giá trị được ẩn vì nhạy cảm)")

    if attempts:
        lines.append("Các URL đã thử:")
        for idx, item in enumerate(attempts, start=1):
            a_url = _scrub_u(str(item.get("url") or ""))
            a_status = item.get("status_code")
            a_detail = _scrub(str(item.get("detail") or ""))
            status_lbl = f"HTTP {a_status}" if a_status is not None else str(item.get("code") or "ERROR")
            detail_part = f" — {a_detail}" if a_detail else ""
            lines.append(f"  {idx}. {a_url} -> {status_lbl}{detail_part}")

    if server_detail:
        lines.append(f"Phản hồi server: {_scrub(server_detail)}")

    if isinstance(response_headers, dict) and response_headers:
        hdr_parts = []
        for k, v in response_headers.items():
            if k.lower() in _USEFUL_RESPONSE_HEADERS and v:
                val_fmt = _scrub_u(str(v)) if k.lower() == "location" else _scrub(str(v))
                hdr_parts.append(f"{k}={val_fmt}")
        if hdr_parts:
            lines.append(f"Header phản hồi: {'; '.join(hdr_parts)}")

    if message:
        lines.append(f"Chi tiết: {_scrub(message)}")
    if hint:
        lines.append(f"Gợi ý: {_scrub(hint)}")
    return _scrub("\n".join(lines))


class AIClientError(Exception):
    """Lỗi có cấu trúc kèm mã lỗi, URL thực gọi, chi tiết server, đường đi mạng/SSL và chẩn đoán đã scrub."""

    def __init__(
        self,
        code: str,
        message: str,
        hint: str = "",
        status_code: Optional[int] = None,
        url: str = "",
        attempts: Optional[list[dict[str, Any]]] = None,
        server_detail: str = "",
        response_headers: Optional[dict[str, str]] = None,
        network_info: Optional[dict[str, Any]] = None,
        diagnostic: str = "",
        final_url: str = "",
        content_type: str = "",
        html_category: str = "",
        html_classification: str = "",
        *,
        api_key: str = "",
        proxy_url: str = "",
        extra_headers: Optional[dict[str, str]] = None,
    ) -> None:
        def _scrub(s: str) -> str:
            return _scrub_text_strict(s, api_key=api_key, proxy_url=proxy_url, extra_headers=extra_headers)

        def _scrub_u(u: str) -> str:
            return _scrub_redirect_url(u, api_key=api_key, proxy_url=proxy_url, extra_headers=extra_headers)

        safe_message = _scrub(message)
        safe_hint = _scrub(hint)
        safe_url = _scrub_u(url) if url else ""
        safe_final_url = _scrub_u(final_url) if final_url else ""
        safe_content_type = _scrub(content_type) if content_type else ""
        safe_html_category = str(html_category or "").strip()
        safe_html_classification = _scrub(html_classification) if html_classification else ""
        safe_server_detail = _scrub(server_detail) if server_detail else ""
        safe_headers: dict[str, str] = {}
        if isinstance(response_headers, dict):
            for hk, hv in response_headers.items():
                lk = hk.lower()
                if lk in _USEFUL_RESPONSE_HEADERS and hv:
                    safe_headers[lk] = _scrub_u(str(hv)) if lk == "location" else _scrub(str(hv))

        safe_network: dict[str, Any] = {}
        if isinstance(network_info, dict):
            for nk, nv in network_info.items():
                if isinstance(nv, str):
                    safe_network[nk] = _scrub(nv)
                elif isinstance(nv, list):
                    safe_network[nk] = [_scrub(str(x)) for x in nv]
                else:
                    safe_network[nk] = nv

        safe_attempts: list[dict[str, Any]] = []
        for item in attempts or []:
            if not isinstance(item, dict):
                continue
            entry: dict[str, Any] = {
                "url": _scrub_u(str(item.get("url") or "")),
                "status_code": item.get("status_code"),
            }
            if item.get("code"):
                entry["code"] = str(item["code"])
            if item.get("detail"):
                entry["detail"] = _scrub(str(item["detail"]))
            safe_attempts.append(entry)

        super().__init__(safe_message)
        self.code = code
        self.message = safe_message
        self.hint = safe_hint
        self.status_code = status_code
        self.url = safe_url
        self.final_url = safe_final_url
        self.content_type = safe_content_type
        self.html_category = safe_html_category
        self.html_classification = safe_html_classification
        self.attempts = safe_attempts
        self.server_detail = safe_server_detail
        self.response_headers = safe_headers
        self.network_info = safe_network
        self.diagnostic = (
            _scrub(diagnostic)
            if diagnostic
            else build_diagnostic_text(
                code=code,
                message=safe_message,
                hint=safe_hint,
                status_code=status_code,
                url=safe_url,
                final_url=safe_final_url,
                content_type=safe_content_type,
                html_classification=safe_html_classification,
                attempts=safe_attempts,
                server_detail=safe_server_detail,
                response_headers=safe_headers,
                network_info=safe_network,
                api_key=api_key,
                proxy_url=proxy_url,
                extra_headers=extra_headers,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "status_code": self.status_code,
            "message": self.message,
            "hint": self.hint,
            "url": self.url,
            "final_url": self.final_url,
            "content_type": self.content_type,
            "html_category": self.html_category,
            "html_classification": self.html_classification,
            "attempts": list(self.attempts),
            "server_detail": self.server_detail,
            "response_headers": dict(self.response_headers),
            "network_info": dict(self.network_info),
            "diagnostic": self.diagnostic,
        }


@dataclass
class ChatResult:
    content: str
    model: str
    usage: dict[str, Any] = field(default_factory=dict)
    latency_ms: int = 0
    used_max_completion_tokens: bool = False
    used_streaming: bool = False
    stream_options_fallback: bool = False
    reasoning_effort_fallback: bool = False
    finish_reason: str = ""
    reasoning_content: str = ""
    retry_count: int = 0
    retry_log: list[dict[str, Any]] = field(default_factory=list)


def _extract_text_blocks(raw_val: Any) -> tuple[str, str]:
    """Tách văn bản content và reasoning nếu provider trả dạng list blocks (không trộn reasoning vào content)."""
    if raw_val is None:
        return "", ""
    if isinstance(raw_val, str):
        return raw_val, ""
    if isinstance(raw_val, list):
        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        for part in raw_val:
            if isinstance(part, str):
                content_parts.append(part)
            elif isinstance(part, dict):
                ptype = str(part.get("type") or "").strip().lower()
                text_val = part.get("text") or part.get("content") or part.get("reasoning") or ""
                if not text_val:
                    continue
                if ptype in ("reasoning", "thinking", "thought", "reasoning_content"):
                    reasoning_parts.append(str(text_val))
                else:
                    content_parts.append(str(text_val))
        return "\n".join(content_parts), "\n".join(reasoning_parts)
    return str(raw_val), ""


def _extract_message_content_and_reasoning(message_obj: Any) -> tuple[str, str]:
    """Đọc riêng `content` và `reasoning_content` / `reasoning` / `thinking` từ choice.message."""
    if not isinstance(message_obj, dict):
        return "", ""
    content, block_reasoning = _extract_text_blocks(message_obj.get("content"))
    reasoning_parts: list[str] = []
    if block_reasoning:
        reasoning_parts.append(block_reasoning)
    for rkey in ("reasoning_content", "reasoning", "thinking"):
        rval = message_obj.get(rkey)
        if rval:
            r_txt, r_extra = _extract_text_blocks(rval)
            if r_txt:
                reasoning_parts.append(r_txt)
            if r_extra:
                reasoning_parts.append(r_extra)
    return content, "\n".join(p for p in reasoning_parts if p)


def _extract_delta_content_and_reasoning(delta_obj: Any) -> tuple[str, str]:
    """Đọc riêng `delta.content` và `delta.reasoning_content` / `delta.reasoning` / `delta.thinking` trong SSE stream."""
    if not isinstance(delta_obj, dict):
        return "", ""
    content, block_reasoning = _extract_text_blocks(delta_obj.get("content"))
    reasoning_parts: list[str] = []
    if block_reasoning:
        reasoning_parts.append(block_reasoning)
    for rkey in ("reasoning_content", "reasoning", "thinking"):
        rval = delta_obj.get(rkey)
        if rval:
            r_txt, r_extra = _extract_text_blocks(rval)
            if r_txt:
                reasoning_parts.append(r_txt)
            if r_extra:
                reasoning_parts.append(r_extra)
    return content, "".join(p for p in reasoning_parts if p)


def _extract_finish_reason(choice_obj: Any) -> str:
    if not isinstance(choice_obj, dict):
        return ""
    fr = choice_obj.get("finish_reason")
    return str(fr).strip().lower() if fr is not None else ""


def _compute_retry_budget(
    initial_max_tokens: int,
    cur_max_tokens: int,
    retry_idx: int,
    ceiling: int,
    cur_reasoning: Optional[str],
) -> tuple[int, Optional[str]]:
    """Tính ngân sách cho lượt thử lại: tăng max_tokens (x2, x4 có trần) và hạ reasoning_effort xuống low."""
    mult = 2 if retry_idx == 0 else 4
    min_floor = 512 if retry_idx == 0 else 2048
    target = max(int(initial_max_tokens) * mult, int(cur_max_tokens) * 2, min_floor)
    next_max = min(max(int(initial_max_tokens), int(ceiling)), target)
    next_reasoning = "low" if cur_reasoning in ("high", "medium") else cur_reasoning
    return next_max, next_reasoning


TRANSIENT_HTTP_STATUSES = (429, 500, 502, 503, 504)
_STREAM_DROP_MARKERS = (
    "peer closed connection", "incomplete chunked read", "incomplete read",
    "connection reset", "connection aborted", "broken pipe", "server disconnected",
    "remote protocol error", "eof occurred", "connection closed",
)


def _is_stream_drop_text(text: str) -> bool:
    low = (text or "").lower()
    return any(m in low for m in _STREAM_DROP_MARKERS)


def _is_transient_ai_error(err: "AIClientError") -> bool:
    """Lỗi tạm thời của gateway/mạng: đáng thử lại với tải nhẹ hơn thay vì chết cả tác vụ."""
    if err.status_code in TRANSIENT_HTTP_STATUSES:
        return True
    if err.code in ("TIMEOUT", "CONNECTION_ERROR", "STREAM_INTERRUPTED", "HTTP_429", "HTTP_500", "HTTP_502", "HTTP_503", "HTTP_504"):
        return True
    return _is_stream_drop_text(f"{err.message} {err.server_detail}")


def _transient_reason(err: "AIClientError") -> str:
    if err.status_code in TRANSIENT_HTTP_STATUSES:
        return f"gateway_{err.status_code}"
    if err.code == "STREAM_INTERRUPTED" or _is_stream_drop_text(f"{err.message} {err.server_detail}"):
        return "stream_interrupted"
    if err.code == "TIMEOUT":
        return "timeout"
    return "connection_error"


def _format_token_summary(usage: dict[str, Any]) -> str:
    p_tok = int(usage.get("prompt_tokens") or 0)
    c_tok = int(usage.get("completion_tokens") or 0)
    r_tok = int(usage.get("reasoning_tokens") or 0)
    parts = [f"{p_tok:,} vào", f"{c_tok:,} ra"]
    if r_tok > 0:
        parts.append(f"trong đó {r_tok:,} token suy luận (reasoning)")
    if usage.get("is_estimated"):
        parts.append("ước tính")
    return ", ".join(parts)


def _build_empty_or_truncated_error(
    *,
    content: str,
    reasoning_content: str,
    finish_reason: str,
    usage: dict[str, Any],
    attempts_tried: int,
    last_max_tokens: int,
    used_streaming: bool,
    status_code: int,
    url: str,
    attempts: Optional[list[dict[str, Any]]],
    network_info: Optional[dict[str, Any]],
    retry_log: list[dict[str, Any]],
    scrub_kw: dict[str, Any],
) -> AIClientError:
    """Tạo lỗi chẩn đoán rõ nguyên nhân (hết token vì reasoning / cắt cụt length / bộ lọc / model trả rỗng) kèm số token đã dùng."""
    fr = (finish_reason or "").strip().lower()
    r_tok = int(usage.get("reasoning_tokens") or 0)
    has_reasoning = bool((reasoning_content or "").strip()) or r_tok > 0
    tok_summary = _format_token_summary(usage)
    retry_note = f"; đã tự thử lại {attempts_tried - 1} lần tới max_tokens={last_max_tokens:,}" if attempts_tried > 1 else f"; max_tokens={last_max_tokens:,}"
    stream_lbl = " streaming" if used_streaming else ""

    if fr == "content_filter":
        code = "CONTENT_FILTERED"
        message = (
            f"Phản hồi{stream_lbl} bị bộ lọc nội dung của máy chủ/model chặn (finish_reason=content_filter; "
            f"token: {tok_summary})."
        )
        hint = "Kiểm tra lại nội dung đầu vào có chứa từ khóa nhạy cảm hoặc chính sách lọc của gateway nội bộ."
    elif has_reasoning and (not content.strip() or fr == "length"):
        code = "EMPTY_CONTENT" if not content.strip() else "OUTPUT_TRUNCATED"
        message = (
            f"Mô hình AI hết ngân sách token đầu ra do quá trình suy luận (reasoning) nên "
            f"{'chưa kịp xuất nội dung cuối' if not content.strip() else 'nội dung JSON/đầu ra bị cắt cụt'} "
            f"(finish_reason={fr or 'length'}; token: {tok_summary}{retry_note})."
        )
        hint = (
            "Tăng 'Max tokens' trong Cài đặt API (khuyến nghị 8192–16384), đặt Reasoning Effort sang 'low', "
            "hoặc giảm số slide / rút gọn tài liệu tham chiếu."
        )
    elif fr == "length":
        code = "EMPTY_CONTENT" if not content.strip() else "OUTPUT_TRUNCATED"
        message = (
            f"Phản hồi{stream_lbl} từ mô hình AI bị cắt cụt do chạm giới hạn max_tokens "
            f"(finish_reason=length; token: {tok_summary}{retry_note})."
        )
        hint = "Tăng 'Max tokens' (khuyến nghị 8192–16384) hoặc giảm số lượng slide mỗi lượt chạy."
    else:
        code = "EMPTY_CONTENT"
        message = (
            f"Mô hình AI trả về nội dung{stream_lbl} rỗng "
            f"(finish_reason={fr or 'không khai báo'}; token: {tok_summary}{retry_note})."
        )
        hint = (
            "Kiểm tra model có hỗ trợ chat completions / JSON mode / streaming không, "
            "thử giảm Reasoning Effort xuống 'low' hoặc tăng max_tokens (8192–16384)."
        )

    detail_parts = [
        f"finish_reason={fr or 'none'}",
        f"tokens=({tok_summary})",
        f"reasoning_content_chars={len(reasoning_content or '')}",
        f"attempts={attempts_tried}",
    ]
    if retry_log:
        detail_parts.append(
            "retries=" + " | ".join(
                f"#{r.get('attempt')}:{r.get('reason')}->{r.get('next_max_tokens')}" for r in retry_log
            )
        )

    return AIClientError(
        code=code,
        status_code=status_code,
        url=url,
        attempts=attempts,
        server_detail="; ".join(detail_parts),
        network_info=network_info,
        message=message,
        hint=hint,
        **scrub_kw,
    )


def normalize_base_url(base_url: str) -> str:
    """
    Chuẩn hóa Base URL thông minh:
    - Trim khoảng trắng, cắt fragment (#...) và query (?...) thừa (tránh hỏng path hoặc rò query key).
    - Gộp dấu / lặp và cắt dấu / cuối.
    - Tự cắt hậu tố endpoint người dùng hay dán nhầm: /chat/completions, /completions, /models.
    """
    cleaned = (base_url or "").strip()
    if not cleaned:
        raise AIClientError(
            code="INVALID_BASE_URL",
            message="Base URL đang trống.",
            hint="Nhập Base URL hợp lệ, ví dụ: https://ai-gateway.corp.local/v1 hoặc https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        )
    if not (cleaned.lower().startswith("http://") or cleaned.lower().startswith("https://")):
        raise AIClientError(
            code="INVALID_BASE_URL",
            message=f"Base URL phải bắt đầu bằng http:// hoặc https:// ({scrub_url(cleaned)}).",
            hint="Kiểm tra lại địa chỉ endpoint OpenAI-compatible của gateway nội bộ hoặc nhà cung cấp.",
        )

    parsed = urlsplit(cleaned)
    scheme = (parsed.scheme or "").lower()
    netloc = (parsed.netloc or "").strip()
    if scheme not in ("http", "https") or not netloc:
        raise AIClientError(
            code="INVALID_BASE_URL",
            message=f"Base URL không hợp lệ ({scrub_url(cleaned)}).",
            hint="Nhập đủ giao thức và tên miền, ví dụ: https://ai-gateway.corp.local/v1",
        )

    path = re.sub(r"/{2,}", "/", parsed.path or "").rstrip("/")

    # Lặp cắt các hậu tố endpoint thường dán nhầm từ tài liệu / curl
    changed = True
    while changed and path:
        changed = False
        lowered = path.lower()
        for suffix in _ENDPOINT_SUFFIXES:
            if lowered.endswith(suffix):
                path = path[: len(path) - len(suffix)].rstrip("/")
                changed = True
                break

    return f"{scheme}://{netloc}{path}"


def candidate_base_urls(base_url: str) -> list[str]:
    """
    Trả danh sách các ứng viên Base URL hợp lý theo thứ tự ưu tiên (đã dedupe).
    - CHỈ sinh biến thể path trên CÙNG scheme + host/port (tuyệt đối không tự đổi region/domain).
    - Nếu thiếu `/v1` (và chưa kết thúc bằng `/v<N>`), thêm ứng viên `/v1`.
    - Nếu cùng host DashScope/OpenRouter nhưng dán thiếu path chuẩn, thêm biến thể path cùng host.
    """
    primary = normalize_base_url(base_url)
    parsed = urlsplit(primary)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    path = (parsed.path or "").rstrip("/")
    lowered_path = path.lower()
    host = (parsed.hostname or "").lower()

    candidates: list[str] = [primary]

    has_version = bool(_VERSION_SUFFIX_RE.search(lowered_path))
    has_compatible_mode = "compatible-mode" in lowered_path

    if not has_version:
        if not path and "dashscope" in host and host.endswith(".aliyuncs.com"):
            candidates.append(f"{origin}/compatible-mode/v1")
            candidates.append(f"{origin}/v1")
        elif not path and host == "openrouter.ai":
            candidates.append(f"{origin}/api/v1")
            candidates.append(f"{origin}/v1")
        elif has_compatible_mode:
            if lowered_path.endswith("/compatible-mode"):
                candidates.append(f"{primary}/v1")
        else:
            candidates.append(f"{primary}/v1")

    # Dedupe giữ nguyên thứ tự và đảm bảo 100% cùng origin (không bao giờ đổi host/region)
    deduped: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        item_clean = item.rstrip("/")
        item_parsed = urlsplit(item_clean)
        item_origin = f"{item_parsed.scheme}://{item_parsed.netloc}"
        if item_origin != origin:
            continue
        if item_clean not in seen:
            seen.add(item_clean)
            deduped.append(item_clean)
    return deduped


def _extract_error_info(
    response: httpx.Response,
    *,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> tuple[str, str, dict[str, str]]:
    """Trích chi tiết phản hồi lỗi từ server (JSON error message/code/type hoặc text sạch từ HTML) và header hữu ích, đã scrub."""
    def _scrub(s: str) -> str:
        return _scrub_text_strict(s, api_key=api_key, proxy_url=proxy_url, extra_headers=extra_headers)

    safe_headers = extract_safe_response_headers(
        response,
        api_key=api_key,
        proxy_url=proxy_url,
        extra_headers=extra_headers,
    )

    raw_text = _safe_response_text(response).strip()
    if is_html_response(response, raw_text):
        parsed = parse_html_page(raw_text, max_length=300)
        excerpt = _scrub(parsed["excerpt"])
        return excerpt[:240], excerpt, safe_headers

    summary = ""
    parts: list[str] = []
    raw_snippet = ""
    if raw_text:
        compact_text = re.sub(r"\s+", " ", raw_text)
        raw_snippet = compact_text[:320] + ("…" if len(compact_text) > 320 else "")

    try:
        body = response.json()
        if isinstance(body, dict):
            err = body.get("error")
            err_msg = ""
            err_code = ""
            err_type = ""
            if isinstance(err, dict):
                err_msg = str(err.get("message") or "").strip()
                err_code = str(err.get("code") or "").strip()
                err_type = str(err.get("type") or "").strip()
            elif isinstance(err, str):
                err_msg = err.strip()

            if not err_msg and body.get("message"):
                err_msg = str(body.get("message") or "").strip()
            if not err_msg and body.get("detail"):
                err_msg = str(body.get("detail") or "").strip()
            if not err_code and body.get("code"):
                err_code = str(body.get("code") or "").strip()
            if not err_type and body.get("type"):
                err_type = str(body.get("type") or "").strip()

            if err_code:
                parts.append(f"code={err_code}")
            if err_type:
                parts.append(f"type={err_type}")
            if err_msg:
                parts.append(f"message={err_msg}")
            summary = err_msg or err_code or err_type
    except Exception:
        pass

    if not summary and raw_snippet:
        summary = raw_snippet[:240]

    server_detail = "; ".join(parts)
    if raw_snippet and (not server_detail or len(server_detail) < 16):
        server_detail = f"{server_detail} | body: {raw_snippet}" if server_detail else raw_snippet

    return _scrub(summary), _scrub(server_detail), safe_headers


def _extract_error_detail(
    response: httpx.Response,
    api_key: str,
    *,
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> str:
    summary, _, _ = _extract_error_info(
        response,
        api_key=api_key,
        proxy_url=proxy_url,
        extra_headers=extra_headers,
    )
    return summary


def _needs_max_completion_tokens(status_code: int, detail: str) -> bool:
    if status_code not in (400, 422):
        return False
    lowered = detail.lower()
    if "max_completion_tokens" in lowered:
        return True
    if "max_tokens" in lowered and any(
        kw in lowered
        for kw in ("unsupported", "not supported", "invalid", "deprecated", "use ", "instead")
    ):
        return True
    return False


def _rejects_stream_options(status_code: int, detail: str) -> bool:
    if status_code not in (400, 422):
        return False
    lowered = detail.lower()
    return "stream_options" in lowered or "include_usage" in lowered


def _rejects_reasoning_effort(status_code: int, detail: str) -> bool:
    if status_code not in (400, 422):
        return False
    lowered = (detail or "").lower()
    if "reasoning_effort" in lowered or "reasoning effort" in lowered:
        return True
    if any(
        other in lowered
        for other in ("max_tokens", "max_completion_tokens", "stream_options", "include_usage", "response_format")
    ):
        return False
    if any(
        kw in lowered
        for kw in (
            "unsupported",
            "not supported",
            "unrecognized",
            "unknown field",
            "extra inputs are not permitted",
            "extra_forbidden",
            "unexpected keyword",
        )
    ):
        return True
    return False


def _should_fallback_models_to_chat_ping(err: AIClientError) -> bool:
    """Cho phép fallback sang chat ping khi /models bị chặn/lỗi HTML/403/404/405/redirect hoặc trả non-JSON."""
    if err.code in (
        "MISSING_API_KEY",
        "CA_BUNDLE_NOT_FOUND",
        "SSL_ERROR",
        "PROXY_ERROR",
        "TIMEOUT",
        "CONNECTION_ERROR",
        "HTTP_401",
    ):
        return False
    if err.html_category == "proxy_auth":
        return False
    if err.status_code in (403, 404, 405):
        return True
    if err.status_code is not None and _is_redirect_status(err.status_code):
        return True
    if err.code in ("INVALID_JSON", "INVALID_MODELS_RESPONSE"):
        return True
    if bool(err.html_category):
        return True
    return False


def _is_ssl_exception(exc: Exception) -> bool:
    cur: Optional[BaseException] = exc
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, ssl.SSLError):
            return True
        msg = str(cur).lower()
        if any(
            kw in msg
            for kw in (
                "certificate_verify_failed",
                "self signed certificate",
                "self-signed certificate",
                "unable to get local issuer certificate",
                "ssl:",
                "[ssl:",
                "tls handshake",
                "x509",
            )
        ):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


def _is_proxy_exception(exc: Exception, proxy_res: Optional[ProxyResolution]) -> bool:
    if isinstance(exc, httpx.ProxyError):
        return True
    cur: Optional[BaseException] = exc
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, httpx.ProxyError):
            return True
        msg = str(cur).lower()
        if any(
            kw in msg
            for kw in (
                "proxyerror",
                "proxy authentication required",
                "407 proxy",
                "tunnel connection failed",
                "cannot connect to proxy",
            )
        ):
            return True
        if proxy_res is not None and proxy_res.proxy_url and "proxy" in msg:
            return True
        cur = cur.__cause__ or cur.__context__
    return False


def _is_public_provider_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == kw or host.endswith(f".{kw}") for kw in _PUBLIC_HOST_KEYWORDS)


def _map_http_error(
    status_code: int,
    detail: str,
    endpoint: str,
    model: str = "",
    *,
    url: str = "",
    attempts: Optional[list[dict[str, Any]]] = None,
    server_detail: str = "",
    response_headers: Optional[dict[str, str]] = None,
    network_info: Optional[dict[str, Any]] = None,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> AIClientError:
    safe_detail = scrub_secret(detail, api_key, proxy_url=proxy_url, extra_headers=extra_headers)
    safe_url = (
        scrub_url(url, api_key, proxy_url=proxy_url, extra_headers=extra_headers) if url else ""
    )
    url_note = f" [{safe_url}]" if safe_url else ""
    suffix = f" Chi tiết từ server: {safe_detail}" if safe_detail else ""
    common_kwargs: dict[str, Any] = {
        "url": safe_url,
        "attempts": attempts,
        "server_detail": server_detail or safe_detail,
        "response_headers": response_headers,
        "network_info": network_info,
        "api_key": api_key,
        "proxy_url": proxy_url,
        "extra_headers": extra_headers,
    }

    if status_code == 401:
        return AIClientError(
            code="HTTP_401",
            status_code=401,
            message=f"Xác thực API thất bại (401 — API key sai hoặc đã hết hạn){url_note}.{suffix}",
            hint=(
                "Kiểm tra lại API key đã sao chép đúng, chưa hết hạn và khớp vùng (region) hoặc gateway nội bộ. "
                "Thử xóa khoảng trắng đầu/cuối hoặc tạo API key mới."
            ),
            **common_kwargs,
        )
    if status_code == 403:
        if _is_public_provider_url(safe_url):
            hint = (
                "API key có thể vẫn đúng nhưng: (1) sai vùng (region) Base URL — với Qwen DashScope, "
                "key tạo ở Beijing / Singapore / US Virginia / Hong Kong chỉ dùng được đúng Base URL của region đó; "
                "(2) tài khoản/key chưa được cấp quyền cho endpoint hoặc model này; "
                "(3) bị WAF / tường lửa / proxy công ty chặn (thử chỉnh chế độ Proxy hoặc CA nội bộ); "
                "hoặc (4) nếu bạn đang dùng Gateway nội bộ công ty, chọn preset 'Tùy chỉnh' và dán Base URL nội bộ."
            )
        else:
            hint = (
                "Gateway nội bộ / máy chủ từ chối truy cập (403). Kiểm tra theo thứ tự: "
                "(1) Máy có đang kết nối mạng nội bộ / VPN công ty không; "
                "(2) Chế độ Proxy — thử 'Hệ thống' (đọc proxy Windows/macOS/env), nhập tay proxy công ty, "
                "hoặc thêm host nội bộ vào NO_PROXY / chuyển 'Tắt (đi thẳng)' nếu gateway nằm trong LAN không đi qua proxy; "
                "(3) Quyền của API key đối với endpoint /models hoặc tên model đang chọn; "
                "(4) Gateway có yêu cầu Header phụ (vd X-Api-Version / tenant header) trong mục 'Header phụ (JSON)' không; "
                "(5) Nếu dùng DashScope công cộng thay vì gateway nội bộ, kiểm tra đúng region Base URL."
            )
        return AIClientError(
            code="HTTP_403",
            status_code=403,
            message=f"Truy cập API bị từ chối (403 — gateway nội bộ, mạng/proxy, quyền key/model hoặc sai region){url_note}.{suffix}",
            hint=hint,
            **common_kwargs,
        )
    if status_code == 407:
        return AIClientError(
            code="PROXY_ERROR",
            status_code=407,
            message=f"Proxy yêu cầu xác thực (407 Proxy Authentication Required){url_note}.{suffix}",
            hint=(
                "Proxy công ty yêu cầu tài khoản đăng nhập. Chuyển chế độ proxy sang 'Thủ công' và nhập "
                "URL kèm user:pass (vd http://user:pass@proxy.corp.local:8080), hoặc bỏ qua proxy cho host nội bộ qua NO_PROXY."
            ),
            **common_kwargs,
        )
    if status_code == 404:
        model_note = f" hoặc model '{model}' không tồn tại" if model else ""
        return AIClientError(
            code="HTTP_404",
            status_code=404,
            message=f"Không tìm thấy endpoint {endpoint}{model_note} (404){url_note}.{suffix}",
            hint=(
                "Kiểm tra lại đường dẫn Base URL đã đúng `/v1` hoặc `/compatible-mode/v1` chưa "
                "(không cần dán `/chat/completions`), và thử bấm 'Tải danh sách model' để kiểm tra tên model hợp lệ."
            ),
            **common_kwargs,
        )
    if status_code == 429:
        return AIClientError(
            code="HTTP_429",
            status_code=429,
            message=f"Vượt giới hạn tốc độ gọi API hoặc hết hạn mức (429){url_note}.{suffix}",
            hint="Chờ vài giây rồi thử lại, giảm tần suất gọi hoặc kiểm tra quota tài khoản API.",
            **common_kwargs,
        )
    if status_code >= 500:
        return AIClientError(
            code=f"HTTP_{status_code}",
            status_code=status_code,
            message=f"Máy chủ AI đang gặp lỗi tạm thời ({status_code}){url_note}.{suffix}",
            hint="Hệ thống đã thử lại tự động nhưng máy chủ vẫn lỗi. Thử lại sau ít phút hoặc kiểm tra trạng thái gateway.",
            **common_kwargs,
        )
    return AIClientError(
        code=f"HTTP_{status_code}",
        status_code=status_code,
        message=f"Yêu cầu API bị từ chối ({status_code}){url_note}.{suffix}",
        hint="Kiểm tra lại tên model, tham số temperature/max_tokens, header phụ hoặc tài liệu gateway.",
        **common_kwargs,
    )


def _concat_messages_text(messages: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        if isinstance(c, list):
            for p in c:
                if isinstance(p, dict) and p.get("type") == "text":
                    parts.append(str(p.get("text") or ""))
                elif isinstance(p, dict) and p.get("type") == "image_url":
                    parts.append("[IMAGE_INPUT]")
        else:
            parts.append(str(c or ""))
    return "\n".join(parts)


class OpenAICompatibleClient:
    """Client gọi endpoint OpenAI-compatible hỗ trợ proxy hệ thống/thủ công/tắt, CA nội bộ, header phụ, retry & streaming."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout_seconds: float = 90.0,
        max_retries: int = 2,
        backoff_base: float = 0.6,
        calibration_factor: float = 1.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        proxy_mode: str = DEFAULT_PROXY_MODE,
        proxy_url: str = "",
        no_proxy: str = "",
        ca_bundle_path: str = "",
        verify_ssl: bool = True,
        extra_headers: Optional[dict[str, str]] = None,
        context_window: int = DEFAULT_CONTEXT_WINDOW,
        reasoning_effort: Optional[str] = DEFAULT_REASONING_EFFORT,
        env: Optional[Mapping[str, str]] = None,
        platform_name: Optional[str] = None,
    ) -> None:
        self.base_url = normalize_base_url(base_url)
        self.resolved_base_url: str = self.base_url
        self.api_key = (api_key or "").strip()
        self.timeout_seconds = float(timeout_seconds)
        self.max_retries = max(0, int(max_retries))
        self.backoff_base = max(0.0, float(backoff_base))
        self.calibration_factor = float(calibration_factor or 1.0)
        self._transport = transport

        try:
            cw_int = int(context_window) if context_window is not None else DEFAULT_CONTEXT_WINDOW
        except (TypeError, ValueError):
            cw_int = DEFAULT_CONTEXT_WINDOW
        self.context_window: int = max(MIN_CONTEXT_WINDOW, min(MAX_CONTEXT_WINDOW, cw_int))

        if reasoning_effort is None:
            self.reasoning_effort: Optional[str] = None
        else:
            re_clean = str(reasoning_effort).strip().lower()
            if not re_clean:
                self.reasoning_effort = None
            elif re_clean in VALID_REASONING_EFFORTS:
                self.reasoning_effort = re_clean
            else:
                self.reasoning_effort = DEFAULT_REASONING_EFFORT
        self.last_reasoning_effort_fallback: bool = False

        mode_clean = (proxy_mode or DEFAULT_PROXY_MODE).strip().lower()
        self.proxy_mode = mode_clean if mode_clean in VALID_PROXY_MODES else DEFAULT_PROXY_MODE
        self.proxy_url = (proxy_url or "").strip()
        self.no_proxy = (no_proxy or "").strip()
        self.ca_bundle_path = (ca_bundle_path or "").strip()
        self.verify_ssl = bool(verify_ssl)
        self._env = env
        self._platform_name = platform_name
        self._active_clients: set[httpx.AsyncClient] = set()
        self._active_responses: set[httpx.Response] = set()

        try:
            self.extra_headers: dict[str, str] = validate_extra_headers(extra_headers)
        except ValueError as exc:
            raise AIClientError(
                code="INVALID_EXTRA_HEADERS",
                message=str(exc),
                hint='Nhập JSON object hợp lệ dạng {"X-Api-Version": "2024-10"} và không ghi đè Authorization/Host/Content-Length.',
            ) from exc

    def _active_base_url(self) -> str:
        return self.resolved_base_url or self.base_url

    async def aclose_active(self) -> None:
        """Đóng ngay lập tức mọi stream/connection httpx.AsyncClient đang chạy khi người dùng bấm Dừng."""
        for resp in list(self._active_responses):
            try:
                await resp.aclose()
            except Exception:
                pass
        self._active_responses.clear()
        for cl in list(self._active_clients):
            try:
                await cl.aclose()
            except Exception:
                pass
        self._active_clients.clear()

    def _ordered_candidates(self) -> list[str]:
        raw = [self.resolved_base_url] + candidate_base_urls(self.base_url)
        ordered: list[str] = []
        for item in raw:
            if item and item not in ordered:
                ordered.append(item)
        return ordered

    def _headers(self, *, has_json_body: bool = False, accept_sse: bool = False) -> dict[str, str]:
        headers: dict[str, str] = {
            "Accept": "text/event-stream, application/json" if accept_sse else "application/json",
            "User-Agent": USER_AGENT,
        }
        if has_json_body:
            headers["Content-Type"] = "application/json"
        # Áp header phụ (mặc định rỗng; chỉ gửi khi user chủ động cấu hình, cấm Authorization/Host/Content-Length)
        for hk, hv in self.extra_headers.items():
            headers[hk] = hv
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _network_info(
        self,
        proxy_res: Optional[ProxyResolution] = None,
        ssl_res: Optional[SSLResolution] = None,
    ) -> dict[str, Any]:
        info: dict[str, Any] = {
            "proxy_mode": self.proxy_mode,
            "proxy_used": proxy_res.proxy_display if proxy_res else "",
            "proxy_source": proxy_res.source if proxy_res else "",
            "route_summary": proxy_res.describe() if proxy_res else f"Chế độ proxy: {self.proxy_mode}",
            "ssl_mode": ssl_res.mode if ssl_res else ("disabled" if not self.verify_ssl else ("custom_ca" if self.ca_bundle_path else "default")),
            "ssl_summary": ssl_res.summary if ssl_res else ("Tắt xác minh SSL" if not self.verify_ssl else (f"CA nội bộ ({Path(self.ca_bundle_path).name})" if self.ca_bundle_path else "Mặc định (httpx/certifi)")),
            "extra_header_names": list(self.extra_headers.keys()),
        }
        return info

    def build_client_kwargs(
        self,
        target_url: str,
        *,
        has_json_body: bool = False,
        accept_sse: bool = False,
    ) -> tuple[dict[str, Any], ProxyResolution, SSLResolution]:
        """
        Dựng tham số cho `httpx.AsyncClient` ứng với `target_url`:
        - Luôn đặt `trust_env=False` để không nhân đôi/xung đột với logic proxy tự quản lý.
        - Truyền `proxy=...` (httpx 0.28) khi có proxy hợp lệ sau khi kiểm tra NO_PROXY.
        - Truyền `verify=<ca_path | False | True>` theo đúng thứ tự ưu tiên SSL/CA.
        """
        proxy_res = resolve_proxy_for_url(
            target_url,
            proxy_mode=self.proxy_mode,
            manual_proxy_url=self.proxy_url,
            no_proxy=self.no_proxy,
            env=self._env,
            platform_name=self._platform_name,
        )
        ssl_res = resolve_ssl_verify(
            ca_bundle_path=self.ca_bundle_path,
            verify_ssl=self.verify_ssl,
        )
        kwargs: dict[str, Any] = {
            "timeout": httpx.Timeout(connect=20.0, read=min(600.0, max(self.timeout_seconds, 300.0)), write=60.0, pool=30.0),
            "headers": self._headers(has_json_body=has_json_body, accept_sse=accept_sse),
            "verify": ssl_res.verify,
            "trust_env": False,
            "follow_redirects": False,
        }
        if proxy_res.proxy_url:
            kwargs["proxy"] = proxy_res.proxy_url
        return kwargs, proxy_res, ssl_res

    def _build_client(
        self,
        target_url: str,
        *,
        has_json_body: bool = False,
        accept_sse: bool = False,
    ) -> tuple[httpx.AsyncClient, ProxyResolution, SSLResolution]:
        kwargs, proxy_res, ssl_res = self.build_client_kwargs(
            target_url,
            has_json_body=has_json_body,
            accept_sse=accept_sse,
        )
        client_kwargs = dict(kwargs)
        if self._transport is not None:
            # httpx 0.28 tạo mount AsyncHTTPTransport(proxy=...) ưu tiên hơn `transport`,
            # nên khi inject transport (MockTransport), tách `proxy` khỏi mount nhưng giữ nguyên
            # kết quả resolve/validation trong `proxy_res` và `build_client_kwargs()`.
            client_kwargs.pop("proxy", None)
            client_kwargs["transport"] = self._transport
        try:
            client = httpx.AsyncClient(**client_kwargs)
        except (ssl.SSLError, OSError) as exc:
            net_info = self._network_info(proxy_res, ssl_res)
            safe_err = scrub_secret(
                str(exc),
                self.api_key,
                proxy_url=proxy_res.proxy_url or self.proxy_url,
                extra_headers=self.extra_headers,
            )
            raise AIClientError(
                code="SSL_ERROR",
                url=target_url,
                network_info=net_info,
                message=f"Không thể nạp chứng chỉ CA / khởi tạo SSL: {safe_err}",
                hint=(
                    "Kiểm tra file chứng chỉ CA nội bộ có đúng định dạng PEM (.pem/.crt) và chứa chứng chỉ gốc hợp lệ không."
                ),
                api_key=self.api_key,
                proxy_url=proxy_res.proxy_url or self.proxy_url,
                extra_headers=self.extra_headers,
            ) from exc
        return client, proxy_res, ssl_res

    def _scrub_ctx(self, proxy_res: Optional[ProxyResolution] = None) -> dict[str, Any]:
        active_proxy = (proxy_res.proxy_url if proxy_res and proxy_res.proxy_url else "") or self.proxy_url
        return {
            "api_key": self.api_key,
            "proxy_url": active_proxy,
            "extra_headers": self.extra_headers,
        }

    def _scrub_text(self, text: str, proxy_res: Optional[ProxyResolution] = None) -> str:
        active_proxy = (proxy_res.proxy_url if proxy_res and proxy_res.proxy_url else "") or self.proxy_url
        return scrub_secret(
            text,
            self.api_key,
            proxy_url=active_proxy,
            extra_headers=self.extra_headers,
        )

    def _scrub_req_url(self, url: str, proxy_res: Optional[ProxyResolution] = None) -> str:
        active_proxy = (proxy_res.proxy_url if proxy_res and proxy_res.proxy_url else "") or self.proxy_url
        return scrub_url(
            url,
            self.api_key,
            proxy_url=active_proxy,
            extra_headers=self.extra_headers,
        )

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        json_body: Optional[dict[str, Any]] = None,
        *,
        accept_sse: bool = False,
        attempts_log: Optional[list[dict[str, Any]]] = None,
        cancel_event: Optional[Any] = None,
    ) -> tuple[httpx.Response, ProxyResolution, SSLResolution]:
        last_exc: Optional[Exception] = None
        has_body = json_body is not None and method.upper() != "GET"

        if cancel_event is not None and cancel_event.is_set():
            raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.")

        client_obj, proxy_res, ssl_res = self._build_client(
            url,
            has_json_body=has_body,
            accept_sse=accept_sse,
        )
        scrub_kw = self._scrub_ctx(proxy_res)
        net_info = self._network_info(proxy_res, ssl_res)
        safe_url = self._scrub_req_url(url, proxy_res)

        self._active_clients.add(client_obj)
        try:
            async with client_obj as client:
                for attempt in range(self.max_retries + 1):
                    if cancel_event is not None and cancel_event.is_set():
                        raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.")
                    try:
                        if has_body:
                            response = await client.request(method, url, json=json_body)
                        else:
                            response = await client.request(method, url)
                    except asyncio.CancelledError:
                        raise
                    except httpx.TimeoutException as exc:
                        if cancel_event is not None and cancel_event.is_set():
                            raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.") from exc
                        last_exc = exc
                        if attempt < self.max_retries:
                            await asyncio.sleep(self.backoff_base * (2**attempt))
                            continue
                        fail_attempts = list(attempts_log or []) + [
                            {
                                "url": safe_url,
                                "status_code": None,
                                "code": "TIMEOUT",
                                "detail": f"Timeout {self.timeout_seconds:.0f}s",
                            }
                        ]
                        raise AIClientError(
                            code="TIMEOUT",
                            url=safe_url,
                            attempts=fail_attempts,
                            network_info=net_info,
                            message=f"Hết thời gian chờ phản hồi từ máy chủ AI sau {self.timeout_seconds:.0f}s [{safe_url}].",
                            hint=(
                                "Kiểm tra kết nối mạng/VPN công ty, đường đi proxy (thử chuyển Hệ thống / Tắt hoặc cấu hình NO_PROXY), "
                                "hoặc tăng timeout."
                            ),
                            **scrub_kw,
                        ) from exc
                    except (httpx.RequestError, ssl.SSLError, RuntimeError) as exc:
                        if cancel_event is not None and cancel_event.is_set():
                            raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.") from exc
                        if isinstance(exc, RuntimeError):
                            raise
                        last_exc = exc
                        is_ssl = _is_ssl_exception(exc)
                        is_proxy = _is_proxy_exception(exc, proxy_res)
                        # Lỗi chứng chỉ SSL không tự khỏi khi retry -> dừng sớm để phản hồi nhanh
                        if not is_ssl and attempt < self.max_retries:
                            await asyncio.sleep(self.backoff_base * (2**attempt))
                            continue
                        safe_err = self._scrub_text(str(exc), proxy_res)
                        if is_ssl:
                            code = "SSL_ERROR"
                            msg = f"Lỗi xác minh chứng chỉ SSL/TLS khi kết nối [{safe_url}]: {safe_err}"
                            hint = (
                                "Chứng chỉ SSL của gateway/proxy công ty không nằm trong kho chứng chỉ mặc định của Python/httpx. "
                                "Xuất chứng chỉ Root CA công ty (.pem/.crt) và chọn ở mục 'Chứng chỉ CA nội bộ'. "
                                "Chỉ tắt xác minh SSL tạm thời khi cần chẩn đoán."
                            )
                        elif is_proxy:
                            code = "PROXY_ERROR"
                            proxy_lbl = proxy_res.proxy_display or "proxy đã cấu hình"
                            msg = f"Không thể kết nối qua {proxy_lbl} tới [{safe_url}]: {safe_err}"
                            hint = (
                                "Kiểm tra lại địa chỉ/cổng proxy, tài khoản proxy (nếu yêu cầu xác thực 407), "
                                "hoặc thêm tên miền gateway nội bộ vào NO_PROXY / chuyển chế độ proxy sang 'Tắt (đi thẳng)'."
                            )
                        elif _is_stream_drop_text(str(exc)):
                            code = "STREAM_INTERRUPTED"
                            msg = f"Kết nối tới máy chủ AI bị ngắt giữa chừng [{safe_url}]: {safe_err}"
                            hint = "Gateway đóng kết nối khi đang truyền dữ liệu; app sẽ tự thử lại với tải nhẹ hơn."
                        else:
                            code = "CONNECTION_ERROR"
                            msg = f"Không thể kết nối tới máy chủ AI [{safe_url}]: {safe_err}"
                            hint = (
                                "Kiểm tra Base URL, kết nối mạng nội bộ/VPN công ty, chế độ Proxy (Hệ thống / Thủ công / Tắt) "
                                "hoặc tường lửa."
                            )
                        fail_attempts = list(attempts_log or []) + [
                            {"url": safe_url, "status_code": None, "code": code, "detail": safe_err}
                        ]
                        raise AIClientError(
                            code=code,
                            url=safe_url,
                            attempts=fail_attempts,
                            network_info=net_info,
                            message=msg,
                            hint=hint,
                            **scrub_kw,
                        ) from exc

                    if response.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                        retry_after = response.headers.get("Retry-After")
                        delay = self.backoff_base * (2**attempt)
                        if retry_after:
                            try:
                                delay = min(5.0, max(delay, float(retry_after)))
                            except ValueError:
                                pass
                        await asyncio.sleep(delay)
                        continue
                    return response, proxy_res, ssl_res
        finally:
            self._active_clients.discard(client_obj)

        raise AIClientError(
            code="UNKNOWN_ERROR",
            url=safe_url,
            attempts=attempts_log,
            network_info=net_info,
            message=f"Không thể hoàn tất yêu cầu API [{safe_url}]: {self._scrub_text(str(last_exc), proxy_res)}",
            hint="Thử lại sau vài giây.",
            **scrub_kw,
        )

    async def list_models(self) -> tuple[list[str], int]:
        """
        Gọi GET {base}/models để lấy danh sách model ID khả dụng.
        Tự thử lần lượt các ứng viên path cùng host khi gặp 403/404 hoặc lỗi parse phản hồi,
        rồi ghi nhớ endpoint thành công vào `self.resolved_base_url`.
        """
        candidates = self._ordered_candidates()
        attempts: list[dict[str, Any]] = []
        errors: list[AIClientError] = []
        last_scrub_kw: dict[str, Any] = self._scrub_ctx()
        t0 = time.perf_counter()

        for idx, cand_base in enumerate(candidates):
            url = f"{cand_base}/models"
            has_more = idx < len(candidates) - 1

            response, proxy_res, ssl_res = await self._request_with_retry(
                "GET", url, attempts_log=attempts
            )
            scrub_kw = self._scrub_ctx(proxy_res)
            last_scrub_kw = scrub_kw
            net_info = self._network_info(proxy_res, ssl_res)
            safe_url = self._scrub_req_url(url, proxy_res)
            latency_ms = int((time.perf_counter() - t0) * 1000)

            if _should_diagnose_non_json(response):
                diag = diagnose_html_or_redirect_response(
                    response,
                    endpoint="/models",
                    request_url=url,
                    **scrub_kw,
                )
                attempts.append(
                    {
                        "url": safe_url,
                        "status_code": response.status_code,
                        "code": diag.error_code,
                        "detail": diag.attempt_detail,
                    }
                )
                err = _build_error_from_diagnosis(
                    diag,
                    attempts=attempts,
                    network_info=net_info,
                    **scrub_kw,
                )
                errors.append(err)
                if (
                    has_more
                    and diag.category != "proxy_auth"
                    and (
                        response.status_code in (200, 403, 404)
                        or _is_redirect_status(response.status_code)
                    )
                ):
                    continue
                break

            if response.status_code >= 400:
                summary, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                attempts.append(
                    {
                        "url": safe_url,
                        "status_code": response.status_code,
                        "detail": summary,
                    }
                )
                err = _map_http_error(
                    response.status_code,
                    summary,
                    "/models",
                    url=safe_url,
                    attempts=attempts,
                    server_detail=server_detail,
                    response_headers=resp_headers,
                    network_info=net_info,
                    **scrub_kw,
                )
                errors.append(err)
                if response.status_code in (403, 404) and has_more:
                    continue
                break

            try:
                payload = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                _, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                attempts.append(
                    {
                        "url": safe_url,
                        "status_code": response.status_code,
                        "code": "INVALID_JSON",
                        "detail": "Phản hồi không phải JSON hợp lệ",
                    }
                )
                err = AIClientError(
                    code="INVALID_JSON",
                    status_code=response.status_code,
                    url=safe_url,
                    attempts=attempts,
                    server_detail=server_detail,
                    response_headers=resp_headers,
                    network_info=net_info,
                    message=f"Phản hồi từ /models không phải JSON hợp lệ [{safe_url}].",
                    hint="Kiểm tra lại Base URL hoặc proxy — có thể server/proxy đang trả về trang HTML đăng nhập/chặn.",
                    **scrub_kw,
                )
                errors.append(err)
                if has_more:
                    continue
                raise err from exc

            raw_models = payload.get("data") if isinstance(payload, dict) else payload
            if not isinstance(raw_models, list):
                _, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                attempts.append(
                    {
                        "url": safe_url,
                        "status_code": response.status_code,
                        "code": "INVALID_MODELS_RESPONSE",
                        "detail": "Thiếu danh sách 'data'",
                    }
                )
                err = AIClientError(
                    code="INVALID_MODELS_RESPONSE",
                    status_code=response.status_code,
                    url=safe_url,
                    attempts=attempts,
                    server_detail=server_detail,
                    response_headers=resp_headers,
                    network_info=net_info,
                    message=f"Phản hồi /models thiếu danh sách trường 'data' [{safe_url}].",
                    hint="Gateway có thể không chuẩn OpenAI /models — bạn vẫn có thể nhập tay Model ID.",
                    **scrub_kw,
                )
                errors.append(err)
                if has_more:
                    continue
                raise err

            model_ids: list[str] = []
            for item in raw_models:
                if isinstance(item, dict) and item.get("id"):
                    model_ids.append(str(item["id"]))
                elif isinstance(item, str) and item.strip():
                    model_ids.append(item.strip())

            self.resolved_base_url = cand_base
            unique_sorted = sorted(set(model_ids))
            return unique_sorted, latency_ms

        # Tất cả ứng viên đều thất bại — ưu tiên lỗi xác thực (401/403) nếu ứng viên sau chỉ 404
        chosen = errors[-1]
        if chosen.status_code == 404:
            for prev in errors:
                if prev.status_code in (401, 403):
                    chosen = prev
                    break
        raise AIClientError(
            code=chosen.code,
            status_code=chosen.status_code,
            url=chosen.url,
            final_url=chosen.final_url,
            content_type=chosen.content_type,
            html_category=chosen.html_category,
            html_classification=chosen.html_classification,
            attempts=attempts,
            server_detail=chosen.server_detail,
            response_headers=chosen.response_headers,
            network_info=chosen.network_info,
            message=chosen.message,
            hint=chosen.hint,
            **last_scrub_kw,
        )

    def _combine_models_and_chat_errors(
        self,
        models_err: AIClientError,
        chat_err: AIClientError,
        ping_model: str,
    ) -> AIClientError:
        """Gộp chẩn đoán khi cả GET /models lẫn fallback chat ping POST /chat/completions đều thất bại."""
        scrub_kw = self._scrub_ctx()
        combined_attempts = list(models_err.attempts) + list(chat_err.attempts)
        merged_headers = dict(models_err.response_headers)
        merged_headers.update(chat_err.response_headers)
        net_info = chat_err.network_info or models_err.network_info

        # Ưu tiên mã lỗi cụ thể từ chat ping nếu /models chỉ báo 404 (chưa bật /models)
        if models_err.status_code == 404 and chat_err.status_code not in (None, 404):
            chosen = chat_err
        else:
            chosen = models_err

        combined_message = (
            f"Cả GET /models lẫn fallback chat ping POST /chat/completions (model '{ping_model}') đều thất bại. "
            f"[1. /models]: {models_err.message} | [2. /chat/completions]: {chat_err.message}"
        )
        hint_parts = [h for h in (models_err.hint, chat_err.hint) if h]
        combined_hint = " | ".join(dict.fromkeys(hint_parts))
        combined_diag = "\n\n".join(
            [
                f"=== [1] Kiểm tra GET /models ({models_err.code}) ===\n{models_err.diagnostic}",
                f"=== [2] Fallback chat ping POST /chat/completions (model: {ping_model}, {chat_err.code}) ===\n{chat_err.diagnostic}",
            ]
        )
        return AIClientError(
            code=chosen.code,
            status_code=chosen.status_code,
            url=models_err.url or chat_err.url,
            final_url=chat_err.final_url or models_err.final_url,
            content_type=chat_err.content_type or models_err.content_type,
            html_category=chat_err.html_category or models_err.html_category,
            html_classification=chat_err.html_classification or models_err.html_classification,
            attempts=combined_attempts,
            server_detail=f"/models: {models_err.server_detail} | /chat/completions: {chat_err.server_detail}".strip(" |"),
            response_headers=merged_headers,
            network_info=net_info,
            message=combined_message,
            hint=combined_hint,
            diagnostic=combined_diag,
            **scrub_kw,
        )

    async def _fallback_chat_ping(
        self,
        *,
        models_err: AIClientError,
        model: str = "",
    ) -> dict[str, Any]:
        """Fallback bằng chat ping tối thiểu POST /chat/completions khi /models lỗi HTML/403/404/redirect."""
        ping_model = (model or "").strip() or DEFAULT_MODEL
        try:
            res = await self.chat_completion(
                messages=[{"role": "user", "content": "ping"}],
                model=ping_model,
                temperature=0.0,
                max_tokens=32,
                max_empty_retries=2,
                log_feature="connection",
                log_step="chat_ping",
            )
        except AIClientError as chat_err:
            raise self._combine_models_and_chat_errors(models_err, chat_err, ping_model) from chat_err

        models_err_label = f"HTTP {models_err.status_code}" if models_err.status_code else models_err.code
        fallback_note = " (tự bỏ reasoning_effort do provider không hỗ trợ)" if res.reasoning_effort_fallback else ""
        return {
            "ok": True,
            "method": "POST /chat/completions (fallback)",
            "models_fallback": True,
            "models_error_code": models_err.code,
            "models_error_status": models_err.status_code,
            "models_error_summary": models_err.message,
            "base_url": self.resolved_base_url,
            "resolved_base_url": self.resolved_base_url,
            "latency_ms": res.latency_ms,
            "models_count": 1,
            "models": [ping_model],
            "models_preview": [ping_model],
            "selected_model": ping_model,
            "selected_model_found": True,
            "reasoning_effort_fallback": res.reasoning_effort_fallback,
            "message": (
                f"Endpoint /models không dùng được nhưng chat chạy với model '{ping_model}' "
                f"({res.latency_ms} ms; lỗi /models: {models_err_label}){fallback_note}. "
                "Đã giữ model này trong danh sách để dùng ngay."
            ),
        }

    async def fetch_models_with_fallback(self, model: str = "") -> dict[str, Any]:
        """
        Luồng Tải danh sách model: gọi GET /models trước; nếu /models lỗi HTML/403/404/redirect,
        tự fallback sang chat ping tối thiểu để không chặn người dùng dùng app.
        """
        if not self.api_key:
            raise AIClientError(
                code="MISSING_API_KEY",
                url=f"{self._active_base_url()}/models",
                network_info=self._network_info(),
                message="Chưa nhập API key.",
                hint="Nhập API key vào ô cấu hình (hoặc thiết lập biến môi trường IRS_API_KEY) rồi thử lại.",
                **self._scrub_ctx(),
            )
        try:
            models, latency_ms = await self.list_models()
            from app.ai_log import log_ai_event

            log_ai_event(
                feature="connection",
                step="list_models",
                model=model or "",
                status="ok",
                duration_ms=latency_ms,
                summary=f"Tải danh sách model thành công ({len(models)} model).",
                **self._scrub_ctx(),
            )
            return {
                "ok": True,
                "method": "GET /models",
                "models_fallback": False,
                "base_url": self.resolved_base_url,
                "resolved_base_url": self.resolved_base_url,
                "latency_ms": latency_ms,
                "models_count": len(models),
                "models": models,
                "models_preview": models[:20],
                "message": f"Đã tải {len(models)} model ({latency_ms} ms).",
            }
        except AIClientError as err:
            if _should_fallback_models_to_chat_ping(err):
                return await self._fallback_chat_ping(models_err=err, model=model)
            from app.ai_log import log_ai_event

            log_ai_event(
                feature="connection",
                step="list_models",
                model=model or "",
                status="error",
                error_code=err.code,
                summary=err.message,
                **self._scrub_ctx(),
            )
            raise

    async def test_connection(self, model: str = "") -> dict[str, Any]:
        """Kiểm tra kết nối nhanh qua GET /models; tự fallback chat ping tối thiểu nếu /models lỗi HTML/403/404/redirect."""
        if not self.api_key:
            raise AIClientError(
                code="MISSING_API_KEY",
                url=f"{self._active_base_url()}/models",
                network_info=self._network_info(),
                message="Chưa nhập API key.",
                hint="Nhập API key vào ô cấu hình (hoặc thiết lập biến môi trường IRS_API_KEY) rồi thử lại.",
                **self._scrub_ctx(),
            )
        try:
            models, latency_ms = await self.list_models()
            model_found = (model in models) if (model and models) else None
            from app.ai_log import log_ai_event

            log_ai_event(
                feature="connection",
                step="test_connection",
                model=model or "",
                status="ok",
                duration_ms=latency_ms,
                summary=f"Kiểm tra kết nối thành công ({len(models)} model, {latency_ms} ms).",
                **self._scrub_ctx(),
            )
            return {
                "ok": True,
                "method": "GET /models",
                "models_fallback": False,
                "base_url": self.resolved_base_url,
                "resolved_base_url": self.resolved_base_url,
                "latency_ms": latency_ms,
                "models_count": len(models),
                "models": models,
                "models_preview": models[:20],
                "selected_model_found": model_found,
                "message": f"Kết nối thành công ({latency_ms} ms, tìm thấy {len(models)} model).",
            }
        except AIClientError as err:
            if _should_fallback_models_to_chat_ping(err):
                return await self._fallback_chat_ping(models_err=err, model=model)
            from app.ai_log import log_ai_event

            log_ai_event(
                feature="connection",
                step="test_connection",
                model=model or "",
                status="error",
                error_code=err.code,
                summary=err.message,
                **self._scrub_ctx(),
            )
            raise

    async def chat_completion(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float = 0.25,
        max_tokens: int = 16384,
        response_format: Optional[dict[str, Any]] = None,
        reasoning_effort: Optional[str] = None,
        stream: bool = False,
        on_chunk: Optional[Callable[[str], None]] = None,
        on_reasoning_chunk: Optional[Callable[[str], None]] = None,
        on_retry: Optional[Callable[[dict[str, Any]], None]] = None,
        on_reset: Optional[Callable[[], None]] = None,
        budget_guard: Optional[Callable[[int, int, int], None]] = None,
        max_empty_retries: int = 2,
        max_tokens_ceiling: Optional[int] = None,
        cancel_event: Optional[Any] = None,
        log_feature: Optional[str] = None,
        log_step: Optional[str] = None,
    ) -> ChatResult:
        """
        Gọi POST {resolved_base}/chat/completions:
        - Đọc `finish_reason`, `reasoning_content` và `usage.completion_tokens_details.reasoning_tokens`.
        - KHÔNG bao giờ dùng `reasoning_content` làm nội dung cuối thay cho `content`.
        - Khi `finish_reason == "length"` hoặc `content` rỗng (trừ `content_filter`): tự thử lại tối đa 2 lần,
          tăng `max_tokens` (x2, x4 có trần) và giảm `reasoning_effort` xuống `low`, ghi log từng lần thử.
        - Gửi `reasoning_effort` (low/medium/high) khi được cấu hình; tự bỏ nếu provider từ chối (400/422).
        - Tự fallback `max_tokens` -> `max_completion_tokens` và `stream_options` khi provider yêu cầu.
        - Không gửi `context_window` hay trường không chuẩn lên API.
        """
        if not self.api_key:
            raise AIClientError(
                code="MISSING_API_KEY",
                url=f"{self._active_base_url()}/chat/completions",
                network_info=self._network_info(),
                message="Chưa cấu hình API key nên không thể gọi mô hình AI.",
                hint="Nhập API key và lưu cấu hình, hoặc dùng chế độ 'Tạo khung báo cáo mẫu' để thử nghiệm offline.",
                **self._scrub_ctx(),
            )
        selected_model = (model or "").strip()
        if not selected_model:
            raise AIClientError(
                code="MISSING_MODEL",
                url=f"{self._active_base_url()}/chat/completions",
                network_info=self._network_info(),
                message="Chưa chọn Model ID.",
                hint="Chọn model từ danh sách hoặc nhập tay (ví dụ: qwen3.8-flash).",
                **self._scrub_ctx(),
            )

        if reasoning_effort is not None:
            re_clean = str(reasoning_effort).strip().lower()
            eff_reasoning: Optional[str] = re_clean if re_clean in VALID_REASONING_EFFORTS else None
        else:
            eff_reasoning = self.reasoning_effort

        initial_max = max(16, int(max_tokens))
        default_ceiling = min(65536, max(16384, initial_max * 4, self.context_window // 4))
        ceiling = max(initial_max, min(self.context_window // 2, int(max_tokens_ceiling or default_ceiling)))
        total_allowed_retries = max(0, min(2, int(max_empty_retries)))

        cur_max = initial_max
        cur_reasoning = eff_reasoning
        retry_log: list[dict[str, Any]] = []
        total_latency_ms = 0
        transient_retries = 0
        max_transient_retries = 3
        cur_stream = stream
        spent_tokens = 0  # token đã tiêu/reserve ở các lượt thử trước trong cùng lời gọi
        agg_usage: dict[str, Any] = {}
        est_prompt_tokens = max(1, len(_concat_messages_text(messages)) // 3)

        for retry_idx in range(total_allowed_retries + 1):
            if cancel_event is not None and cancel_event.is_set():
                raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.")

            # Lỗi tạm thời (504/502/503, đứt stream incomplete chunked read, timeout):
            # thử lại tối đa 3 lần, mỗi lần nhẹ hơn — giảm max_tokens, hạ reasoning,
            # streaming đứt thì fallback non-streaming. Không chết cả tác vụ vì 1 lượt đứt.
            while True:
                if budget_guard is not None:
                    budget_guard(est_prompt_tokens, cur_max, spent_tokens)
                try:
                    if cur_stream:
                        outcome = await self._chat_completion_stream_once(
                            messages=messages,
                            model=selected_model,
                            temperature=temperature,
                            max_tokens=cur_max,
                            response_format=response_format,
                            reasoning_effort=cur_reasoning,
                            on_chunk=on_chunk,
                            on_reasoning_chunk=on_reasoning_chunk,
                            cancel_event=cancel_event,
                        )
                    else:
                        outcome = await self._chat_completion_once(
                            messages=messages,
                            model=selected_model,
                            temperature=temperature,
                            max_tokens=cur_max,
                            response_format=response_format,
                            reasoning_effort=cur_reasoning,
                            cancel_event=cancel_event,
                        )
                    break
                except AIClientError as err:
                    if not _is_transient_ai_error(err) or transient_retries >= max_transient_retries:
                        raise
                    transient_retries += 1
                    spent_tokens += est_prompt_tokens + cur_max
                    prev_max, prev_reasoning, prev_stream = cur_max, cur_reasoning, cur_stream
                    cur_max = max(4096, cur_max // 2)
                    if cur_reasoning in ("high", "medium"):
                        cur_reasoning = "low"
                    # Lần thử lại thứ 2 trở đi: bỏ streaming (gateway hay cắt chunked)
                    if transient_retries >= 2:
                        cur_stream = False
                    reason = _transient_reason(err)
                    retry_msg = (
                        f"Thử lại kết nối #{transient_retries}/{max_transient_retries} do {reason} "
                        f"({err.code}: {err.message[:160]}) → max_tokens {prev_max:,}→{cur_max:,}"
                        + (f", reasoning {prev_reasoning}→{cur_reasoning}" if cur_reasoning != prev_reasoning else "")
                        + (", chuyển streaming→non-streaming" if prev_stream and not cur_stream else "")
                    )
                    entry = {
                        "attempt": transient_retries,
                        "reason": reason,
                        "error_code": err.code,
                        "status_code": err.status_code,
                        "prev_max_tokens": prev_max,
                        "next_max_tokens": cur_max,
                        "prev_reasoning_effort": prev_reasoning or "",
                        "next_reasoning_effort": cur_reasoning or "",
                        "prev_stream": prev_stream,
                        "next_stream": cur_stream,
                        "message": retry_msg,
                    }
                    retry_log.append(entry)
                    if log_feature:
                        try:
                            from app.ai_log import log_ai_event
                            log_ai_event(
                                feature=log_feature,
                                step=f"{log_step or 'chat'} (thử lại kết nối #{transient_retries})",
                                model=selected_model, status="retry", error_code=err.code,
                                attempt=transient_retries, summary=retry_msg, **self._scrub_ctx(),
                            )
                        except Exception:
                            pass
                    if on_retry is not None:
                        try:
                            on_retry(dict(entry))
                        except Exception:
                            pass
                    if prev_stream and on_reset is not None:
                        try:
                            on_reset()
                        except Exception:
                            pass
                    if cancel_event is not None and cancel_event.is_set():
                        raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.")
                    await asyncio.sleep(self.backoff_base * (2 ** (transient_retries - 1)))

            total_latency_ms += outcome["latency_ms"]
            for _uk, _uv in (outcome["usage"] or {}).items():
                if isinstance(_uv, bool):
                    agg_usage[_uk] = bool(agg_usage.get(_uk) or _uv)
                elif isinstance(_uv, (int, float)):
                    agg_usage[_uk] = agg_usage.get(_uk, 0) + _uv
                elif _uk not in agg_usage:
                    agg_usage[_uk] = _uv
            spent_tokens += int((outcome["usage"] or {}).get("total_tokens") or 0)
            content = outcome["content"]
            reasoning_content = outcome["reasoning_content"]
            finish_reason = outcome["finish_reason"]
            usage = outcome["usage"]
            has_content = bool(content.strip())
            has_reasoning = bool(reasoning_content.strip()) or int(usage.get("reasoning_tokens") or 0) > 0

            # Bộ lọc nội dung -> báo lỗi rõ ngay, không retry tăng token vô ích
            if finish_reason == "content_filter" and not has_content:
                raise _build_empty_or_truncated_error(
                    content=content,
                    reasoning_content=reasoning_content,
                    finish_reason=finish_reason,
                    usage=dict(agg_usage),
                    attempts_tried=retry_idx + 1,
                    last_max_tokens=cur_max,
                    used_streaming=cur_stream,
                    status_code=outcome["status_code"],
                    url=outcome["safe_url"],
                    attempts=outcome.get("attempts"),
                    network_info=outcome.get("network_info"),
                    retry_log=retry_log,
                    scrub_kw=outcome["scrub_kw"],
                )

            # Kiểm tra điều kiện cần tự thử lại: content rỗng HOẶC finish_reason == "length"
            needs_retry = (not has_content) or (finish_reason == "length")
            if not needs_retry:
                return ChatResult(
                    content=content,
                    model=outcome["returned_model"],
                    usage=dict(agg_usage),
                    latency_ms=total_latency_ms,
                    used_max_completion_tokens=outcome["used_fallback"],
                    used_streaming=cur_stream,
                    stream_options_fallback=outcome.get("stream_opts_fallback", False),
                    reasoning_effort_fallback=outcome["reasoning_fallback"],
                    finish_reason=finish_reason,
                    reasoning_content=reasoning_content,
                    retry_count=retry_idx + transient_retries,
                    retry_log=list(retry_log),
                )

            # Nếu vẫn còn lượt thử lại -> tăng max_tokens (x2, x4 có trần) & hạ reasoning_effort -> low
            if retry_idx < total_allowed_retries:
                next_max, next_reasoning = _compute_retry_budget(
                    initial_max, cur_max, retry_idx, ceiling, cur_reasoning
                )
                reason_code = (
                    "reasoning_exhausted"
                    if (has_reasoning and (not has_content or finish_reason == "length"))
                    else ("finish_reason_length" if finish_reason == "length" else "empty_content")
                )
                retry_msg = (
                    f"Thử lại #{retry_idx + 1}/{total_allowed_retries} do "
                    f"{'hết token vì reasoning' if reason_code == 'reasoning_exhausted' else ('cắt cụt finish_reason=length' if reason_code == 'finish_reason_length' else 'nội dung rỗng')} "
                    f"(token: {_format_token_summary(usage)}) → tăng max_tokens {cur_max:,}→{next_max:,}"
                    + (f", hạ reasoning_effort {cur_reasoning}→{next_reasoning}" if next_reasoning != cur_reasoning else "")
                )
                retry_entry = {
                    "attempt": retry_idx + 1,
                    "next_attempt": retry_idx + 2,
                    "reason": reason_code,
                    "finish_reason": finish_reason,
                    "had_reasoning_content": bool(reasoning_content.strip()),
                    "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                    "completion_tokens": int(usage.get("completion_tokens") or 0),
                    "reasoning_tokens": int(usage.get("reasoning_tokens") or 0),
                    "prev_max_tokens": cur_max,
                    "next_max_tokens": next_max,
                    "prev_reasoning_effort": cur_reasoning or "",
                    "next_reasoning_effort": next_reasoning or "",
                    "duration_ms": outcome["latency_ms"],
                    "message": retry_msg,
                }
                retry_log.append(retry_entry)

                if log_feature:
                    try:
                        from app.ai_log import log_ai_event

                        log_ai_event(
                            feature=log_feature,
                            step=f"{log_step or 'chat'} (thử lại #{retry_idx + 1})",
                            model=outcome["returned_model"],
                            status="retry",
                            prompt_tokens=int(usage.get("prompt_tokens") or 0),
                            completion_tokens=int(usage.get("completion_tokens") or 0),
                            reasoning_tokens=int(usage.get("reasoning_tokens") or 0),
                            total_tokens=int(usage.get("total_tokens") or 0),
                            duration_ms=outcome["latency_ms"],
                            finish_reason=finish_reason,
                            attempt=retry_idx + 1,
                            summary=retry_msg,
                            **outcome["scrub_kw"],
                        )
                    except Exception:
                        pass

                if on_retry is not None:
                    try:
                        on_retry(dict(retry_entry))
                    except Exception:
                        pass

                if stream and has_content and on_reset is not None:
                    try:
                        on_reset()
                    except Exception:
                        pass

                cur_max = next_max
                cur_reasoning = next_reasoning
                continue

            # Đã hết lượt thử lại:
            # - Nếu content vẫn rỗng HOẶC yêu cầu JSON bị cắt cụt -> ném lỗi rõ nguyên nhân + số token đã dùng
            if (not has_content) or (response_format is not None and finish_reason == "length"):
                raise _build_empty_or_truncated_error(
                    content=content,
                    reasoning_content=reasoning_content,
                    finish_reason=finish_reason,
                    usage=dict(agg_usage),
                    attempts_tried=retry_idx + 1,
                    last_max_tokens=cur_max,
                    used_streaming=cur_stream,
                    status_code=outcome["status_code"],
                    url=outcome["safe_url"],
                    attempts=outcome.get("attempts"),
                    network_info=outcome.get("network_info"),
                    retry_log=retry_log,
                    scrub_kw=outcome["scrub_kw"],
                )

            # Văn bản tự do (không JSON) có content không rỗng sau khi đã thử lại -> trả kết quả kèm finish_reason="length"
            return ChatResult(
                content=content,
                model=outcome["returned_model"],
                usage=dict(agg_usage),
                latency_ms=total_latency_ms,
                used_max_completion_tokens=outcome["used_fallback"],
                used_streaming=cur_stream,
                stream_options_fallback=outcome.get("stream_opts_fallback", False),
                reasoning_effort_fallback=outcome["reasoning_fallback"],
                finish_reason=finish_reason,
                reasoning_content=reasoning_content,
                retry_count=retry_idx + transient_retries,
                retry_log=list(retry_log),
            )

        raise AIClientError(
            code="EMPTY_CONTENT",
            url=f"{self._active_base_url()}/chat/completions",
            network_info=self._network_info(),
            message="Mô hình AI trả về nội dung rỗng sau nhiều lần thử lại.",
            hint="Tăng max_tokens hoặc hạ Reasoning Effort xuống 'low'.",
            **self._scrub_ctx(),
        )

    async def _chat_completion_once(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float,
        max_tokens: int,
        response_format: Optional[dict[str, Any]],
        reasoning_effort: Optional[str],
        cancel_event: Optional[Any] = None,
    ) -> dict[str, Any]:
        """Thực thi 1 lượt gọi non-streaming POST /chat/completions và trích đầy đủ content/reasoning/finish_reason/usage."""
        candidates = self._ordered_candidates()
        attempts: list[dict[str, Any]] = []
        last_err: Optional[AIClientError] = None

        for idx, cand_base in enumerate(candidates):
            if cancel_event is not None and cancel_event.is_set():
                raise asyncio.CancelledError("Đã dừng yêu cầu AI theo yêu cầu người dùng.")
            has_more = idx < len(candidates) - 1
            url = f"{cand_base}/chat/completions"
            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": int(max_tokens),
            }
            if reasoning_effort:
                payload["reasoning_effort"] = reasoning_effort
            if response_format:
                payload["response_format"] = response_format

            active_payload = dict(payload)
            used_fallback = False
            reasoning_fallback = False
            rf_dropped = False
            t0 = time.perf_counter()
            response, proxy_res, ssl_res = await self._request_with_retry(
                "POST", url, json_body=active_payload, attempts_log=attempts, cancel_event=cancel_event
            )
            scrub_kw = self._scrub_ctx(proxy_res)
            net_info = self._network_info(proxy_res, ssl_res)
            safe_url = self._scrub_req_url(url, proxy_res)

            for _ in range(3):
                if response.status_code not in (400, 422) or _should_diagnose_non_json(response):
                    break
                detail = _extract_error_detail(response, **scrub_kw)
                changed = False
                if (
                    not used_fallback
                    and "max_tokens" in active_payload
                    and _needs_max_completion_tokens(response.status_code, detail)
                ):
                    used_fallback = True
                    active_payload.pop("max_tokens", None)
                    active_payload["max_completion_tokens"] = int(max_tokens)
                    changed = True
                if (
                    not reasoning_fallback
                    and "reasoning_effort" in active_payload
                    and _rejects_reasoning_effort(response.status_code, detail)
                ):
                    reasoning_fallback = True
                    self.last_reasoning_effort_fallback = True
                    active_payload.pop("reasoning_effort", None)
                    changed = True
                if (
                    not rf_dropped
                    and "response_format" in active_payload
                    and "response_format" in detail.lower()
                ):
                    rf_dropped = True
                    active_payload.pop("response_format", None)
                    changed = True
                if not changed:
                    break
                response, proxy_res, ssl_res = await self._request_with_retry(
                    "POST", url, json_body=active_payload, attempts_log=attempts, cancel_event=cancel_event
                )

            latency_ms = int((time.perf_counter() - t0) * 1000)

            if _should_diagnose_non_json(response):
                diag = diagnose_html_or_redirect_response(
                    response,
                    endpoint="/chat/completions",
                    request_url=url,
                    **scrub_kw,
                )
                attempts.append(
                    {
                        "url": safe_url,
                        "status_code": response.status_code,
                        "code": diag.error_code,
                        "detail": diag.attempt_detail,
                    }
                )
                last_err = _build_error_from_diagnosis(
                    diag,
                    attempts=attempts,
                    network_info=net_info,
                    **scrub_kw,
                )
                if (
                    has_more
                    and diag.category != "proxy_auth"
                    and (
                        response.status_code in (200, 403, 404)
                        or _is_redirect_status(response.status_code)
                    )
                ):
                    continue
                raise last_err

            if response.status_code >= 400:
                summary, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                attempts.append({"url": safe_url, "status_code": response.status_code, "detail": summary})
                last_err = _map_http_error(
                    response.status_code,
                    summary,
                    "/chat/completions",
                    model,
                    url=safe_url,
                    attempts=attempts,
                    server_detail=server_detail,
                    response_headers=resp_headers,
                    network_info=net_info,
                    **scrub_kw,
                )
                if response.status_code in (403, 404) and has_more:
                    continue
                raise last_err

            try:
                body = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                _, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                attempts.append(
                    {
                        "url": safe_url,
                        "status_code": response.status_code,
                        "code": "INVALID_JSON",
                        "detail": "Phản hồi không phải JSON hợp lệ",
                    }
                )
                last_err = AIClientError(
                    code="INVALID_JSON",
                    status_code=response.status_code,
                    url=safe_url,
                    attempts=attempts,
                    server_detail=server_detail,
                    response_headers=resp_headers,
                    network_info=net_info,
                    message=f"Phản hồi từ /chat/completions không phải JSON hợp lệ [{safe_url}].",
                    hint="Kiểm tra Base URL hoặc proxy có trả về đúng định dạng OpenAI API không.",
                    **scrub_kw,
                )
                if has_more:
                    continue
                raise last_err from exc

            choices = body.get("choices") if isinstance(body, dict) else None
            if not isinstance(choices, list) or not choices:
                raise AIClientError(
                    code="EMPTY_CHOICES",
                    status_code=response.status_code,
                    url=safe_url,
                    attempts=attempts,
                    network_info=net_info,
                    message="Máy chủ AI trả về danh sách 'choices' rỗng.",
                    hint="Thử tăng max_tokens hoặc kiểm tra nội dung đầu vào có bị bộ lọc từ chối không.",
                    **scrub_kw,
                )

            choice0 = choices[0] if isinstance(choices[0], dict) else {}
            message_obj = choice0.get("message")
            content, reasoning_content = _extract_message_content_and_reasoning(message_obj)
            finish_reason = _extract_finish_reason(choice0)

            self.resolved_base_url = cand_base
            raw_usage = body.get("usage") if isinstance(body, dict) else None
            usage = extract_usage_from_response(
                raw_usage,
                prompt_text=_concat_messages_text(messages),
                completion_text=content or reasoning_content,
                calibration=self.calibration_factor,
            )

            return {
                "content": content,
                "reasoning_content": reasoning_content,
                "finish_reason": finish_reason,
                "returned_model": str(body.get("model") or model),
                "usage": usage,
                "latency_ms": latency_ms,
                "used_fallback": used_fallback,
                "reasoning_fallback": reasoning_fallback,
                "status_code": response.status_code,
                "safe_url": safe_url,
                "attempts": attempts,
                "network_info": net_info,
                "scrub_kw": scrub_kw,
            }

        assert last_err is not None
        raise last_err

    async def _chat_completion_stream_once(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float,
        max_tokens: int,
        response_format: Optional[dict[str, Any]],
        reasoning_effort: Optional[str] = None,
        on_chunk: Optional[Callable[[str], None]] = None,
        on_reasoning_chunk: Optional[Callable[[str], None]] = None,
        cancel_event: Optional[Any] = None,
    ) -> dict[str, Any]:
        """Gọi streaming SSE thực sự từng dòng với `stream_options.include_usage=True`, parse cả delta.content & delta.reasoning_content."""
        url = f"{self._active_base_url()}/chat/completions"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": int(max_tokens),
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort
        if response_format:
            payload["response_format"] = response_format

        active_payload = dict(payload)
        used_fallback = False
        stream_opts_fallback = False
        reasoning_fallback = False
        rf_dropped = False
        t0 = time.perf_counter()

        client_obj, proxy_res, ssl_res = self._build_client(
            url,
            has_json_body=True,
            accept_sse=True,
        )
        scrub_kw = self._scrub_ctx(proxy_res)
        net_info = self._network_info(proxy_res, ssl_res)
        safe_url = self._scrub_req_url(url, proxy_res)

        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        raw_usage: Optional[dict[str, Any]] = None
        returned_model = model
        finish_reason = ""
        status_code = 200

        self._active_clients.add(client_obj)
        try:
            async with client_obj as client:
                for _param_try in range(4):
                    if cancel_event is not None and cancel_event.is_set():
                        raise asyncio.CancelledError("Đã dừng streaming theo yêu cầu người dùng.")
                    try:
                        async with client.stream("POST", url, json=active_payload) as response:
                            self._active_responses.add(response)
                            try:
                                status_code = response.status_code

                                # Xử lý lỗi HTTP / redirect / HTML / 400-422 fallback bằng cách đọc body đầy đủ
                                ct_low = (response.headers.get("content-type") or "").lower()
                                is_pre_html = (
                                    _is_redirect_status(status_code)
                                    or status_code == 407
                                    or bool((response.headers.get("proxy-authenticate") or "").strip())
                                    or "text/html" in ct_low
                                    or "application/xhtml" in ct_low
                                )

                                if status_code in (400, 422) and not is_pre_html:
                                    await response.aread()
                                    if _should_diagnose_non_json(response):
                                        diag = diagnose_html_or_redirect_response(
                                            response,
                                            endpoint="/chat/completions",
                                            request_url=url,
                                            **scrub_kw,
                                        )
                                        attempts = [
                                            {
                                                "url": safe_url,
                                                "status_code": status_code,
                                                "code": diag.error_code,
                                                "detail": diag.attempt_detail,
                                            }
                                        ]
                                        raise _build_error_from_diagnosis(
                                            diag, attempts=attempts, network_info=net_info, **scrub_kw
                                        )
                                    detail = _extract_error_detail(response, **scrub_kw)
                                    changed = False
                                    if (
                                        not stream_opts_fallback
                                        and "stream_options" in active_payload
                                        and _rejects_stream_options(status_code, detail)
                                    ):
                                        active_payload.pop("stream_options", None)
                                        stream_opts_fallback = True
                                        changed = True
                                    if (
                                        not used_fallback
                                        and "max_tokens" in active_payload
                                        and _needs_max_completion_tokens(status_code, detail)
                                    ):
                                        active_payload.pop("max_tokens", None)
                                        active_payload["max_completion_tokens"] = int(max_tokens)
                                        used_fallback = True
                                        changed = True
                                    if (
                                        not reasoning_fallback
                                        and "reasoning_effort" in active_payload
                                        and _rejects_reasoning_effort(status_code, detail)
                                    ):
                                        active_payload.pop("reasoning_effort", None)
                                        reasoning_fallback = True
                                        self.last_reasoning_effort_fallback = True
                                        changed = True
                                    if (
                                        not rf_dropped
                                        and "response_format" in active_payload
                                        and "response_format" in detail.lower()
                                    ):
                                        active_payload.pop("response_format", None)
                                        rf_dropped = True
                                        changed = True
                                    if changed:
                                        continue
                                    summary, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                                    attempts = [{"url": safe_url, "status_code": status_code, "detail": summary}]
                                    raise _map_http_error(
                                        status_code,
                                        summary,
                                        "/chat/completions",
                                        model,
                                        url=safe_url,
                                        attempts=attempts,
                                        server_detail=server_detail,
                                        response_headers=resp_headers,
                                        network_info=net_info,
                                        **scrub_kw,
                                    )

                                if is_pre_html or status_code >= 400:
                                    await response.aread()
                                    if _should_diagnose_non_json(response):
                                        diag = diagnose_html_or_redirect_response(
                                            response,
                                            endpoint="/chat/completions",
                                            request_url=url,
                                            **scrub_kw,
                                        )
                                        attempts = [
                                            {
                                                "url": safe_url,
                                                "status_code": status_code,
                                                "code": diag.error_code,
                                                "detail": diag.attempt_detail,
                                            }
                                        ]
                                        raise _build_error_from_diagnosis(
                                            diag, attempts=attempts, network_info=net_info, **scrub_kw
                                        )
                                    summary, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                                    attempts = [{"url": safe_url, "status_code": status_code, "detail": summary}]
                                    raise _map_http_error(
                                        status_code,
                                        summary,
                                        "/chat/completions",
                                        model,
                                        url=safe_url,
                                        attempts=attempts,
                                        server_detail=server_detail,
                                        response_headers=resp_headers,
                                        network_info=net_info,
                                        **scrub_kw,
                                    )

                                # Đọc SSE tăng dần theo từng dòng
                                raw_non_sse_lines: list[str] = []
                                saw_sse = False
                                saw_done = False
                                async for line in response.aiter_lines():
                                    if cancel_event is not None and cancel_event.is_set():
                                        raise asyncio.CancelledError("Đã dừng streaming theo yêu cầu người dùng.")
                                    stripped = line.strip()
                                    if not stripped:
                                        continue
                                    if not stripped.startswith("data:"):
                                        if not saw_sse:
                                            raw_non_sse_lines.append(line)
                                        continue
                                    saw_sse = True
                                    data_str = stripped[5:].strip()
                                    if data_str == "[DONE]":
                                        saw_done = True
                                        break
                                    try:
                                        chunk = json.loads(data_str)
                                    except json.JSONDecodeError:
                                        continue
                                    if not isinstance(chunk, dict):
                                        continue
                                    if chunk.get("model"):
                                        returned_model = str(chunk["model"])
                                    if isinstance(chunk.get("usage"), dict):
                                        raw_usage = chunk["usage"]
                                    choices = chunk.get("choices")
                                    if isinstance(choices, list) and choices:
                                        ch0 = choices[0] if isinstance(choices[0], dict) else {}
                                        fr_chunk = _extract_finish_reason(ch0)
                                        if fr_chunk:
                                            finish_reason = fr_chunk
                                        delta = ch0.get("delta")
                                        c_piece, r_piece = _extract_delta_content_and_reasoning(delta)
                                        if r_piece:
                                            reasoning_parts.append(r_piece)
                                            if on_reasoning_chunk is not None:
                                                try:
                                                    on_reasoning_chunk(r_piece)
                                                except Exception:
                                                    pass
                                        if c_piece:
                                            content_parts.append(c_piece)
                                            if on_chunk is not None:
                                                try:
                                                    on_chunk(c_piece)
                                                except Exception:
                                                    pass

                                # Nếu server trả 200 HTML/JSON thường không có tiền tố data:
                                if not saw_sse and raw_non_sse_lines:
                                    joined_raw = "\n".join(raw_non_sse_lines)
                                    if is_html_response(response, joined_raw):
                                        fake_resp = httpx.Response(
                                            status_code=status_code,
                                            headers=response.headers,
                                            text=joined_raw,
                                            request=response.request,
                                        )
                                        diag = diagnose_html_or_redirect_response(
                                            fake_resp,
                                            endpoint="/chat/completions",
                                            request_url=url,
                                            **scrub_kw,
                                        )
                                        attempts = [
                                            {
                                                "url": safe_url,
                                                "status_code": status_code,
                                                "code": diag.error_code,
                                                "detail": diag.attempt_detail,
                                            }
                                        ]
                                        raise _build_error_from_diagnosis(
                                            diag, attempts=attempts, network_info=net_info, **scrub_kw
                                        )
                                    # Một số gateway bỏ qua stream=true và trả 1 JSON object chuẩn OpenAI
                                    try:
                                        body_obj = json.loads(joined_raw)
                                        if isinstance(body_obj, dict) and isinstance(body_obj.get("choices"), list) and body_obj["choices"]:
                                            ch0 = body_obj["choices"][0] if isinstance(body_obj["choices"][0], dict) else {}
                                            c_txt, r_txt = _extract_message_content_and_reasoning(ch0.get("message"))
                                            fr_val = _extract_finish_reason(ch0)
                                            if fr_val:
                                                finish_reason = fr_val
                                            if r_txt:
                                                reasoning_parts.append(r_txt)
                                            if c_txt:
                                                content_parts.append(c_txt)
                                                if on_chunk is not None:
                                                    try:
                                                        on_chunk(c_txt)
                                                    except Exception:
                                                        pass
                                            if isinstance(body_obj.get("usage"), dict):
                                                raw_usage = body_obj["usage"]
                                            if body_obj.get("model"):
                                                returned_model = str(body_obj["model"])
                                    except json.JSONDecodeError:
                                        pass
                                if saw_sse and not saw_done and not finish_reason:
                                    raise AIClientError(
                                        code="STREAM_INTERRUPTED",
                                        url=safe_url,
                                        network_info=net_info,
                                        message="Luồng streaming bị cắt cụt: máy chủ đóng kết nối trước khi gửi dấu kết thúc [DONE]/finish_reason.",
                                        hint="App sẽ tự thử lại nhẹ hơn hoặc chuyển non-streaming.",
                                        **scrub_kw,
                                    )
                                break
                            finally:
                                self._active_responses.discard(response)
                    except asyncio.CancelledError:
                        raise
                    except httpx.TimeoutException as exc:
                        if cancel_event is not None and cancel_event.is_set():
                            raise asyncio.CancelledError("Đã dừng streaming theo yêu cầu người dùng.") from exc
                        raise AIClientError(
                            code="TIMEOUT",
                            url=safe_url,
                            network_info=net_info,
                            message=f"Hết thời gian chờ phản hồi streaming từ máy chủ AI sau {self.timeout_seconds:.0f}s [{safe_url}].",
                            hint="Kiểm tra kết nối mạng/VPN công ty, proxy hoặc tăng timeout.",
                            **scrub_kw,
                        ) from exc
                    except (httpx.RequestError, ssl.SSLError, RuntimeError) as exc:
                        if cancel_event is not None and cancel_event.is_set():
                            raise asyncio.CancelledError("Đã dừng streaming theo yêu cầu người dùng.") from exc
                        if isinstance(exc, RuntimeError):
                            raise
                        is_ssl = _is_ssl_exception(exc)
                        is_proxy = _is_proxy_exception(exc, proxy_res)
                        safe_err = self._scrub_text(str(exc), proxy_res)
                        code = "SSL_ERROR" if is_ssl else ("PROXY_ERROR" if is_proxy else ("STREAM_INTERRUPTED" if _is_stream_drop_text(str(exc)) else "CONNECTION_ERROR"))
                        raise AIClientError(
                            code=code,
                            url=safe_url,
                            network_info=net_info,
                            message=f"Lỗi kết nối streaming tới [{safe_url}]: {safe_err}",
                            hint="Kiểm tra Base URL, chứng chỉ CA nội bộ hoặc cấu hình proxy.",
                            **scrub_kw,
                        ) from exc
        finally:
            self._active_clients.discard(client_obj)

        latency_ms = int((time.perf_counter() - t0) * 1000)
        content = "".join(content_parts)
        reasoning_content = "".join(reasoning_parts)

        usage = extract_usage_from_response(
            raw_usage,
            prompt_text=_concat_messages_text(messages),
            completion_text=content or reasoning_content,
            calibration=self.calibration_factor,
        )

        return {
            "content": content,
            "reasoning_content": reasoning_content,
            "finish_reason": finish_reason,
            "returned_model": returned_model,
            "usage": usage,
            "latency_ms": latency_ms,
            "used_fallback": used_fallback,
            "stream_opts_fallback": stream_opts_fallback,
            "reasoning_fallback": reasoning_fallback,
            "status_code": status_code,
            "safe_url": safe_url,
            "attempts": [],
            "network_info": net_info,
            "scrub_kw": scrub_kw,
        }
