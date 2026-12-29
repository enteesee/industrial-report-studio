"""OpenAI-compatible AI client (gateway nội bộ / Qwen DashScope / OpenRouter / OpenAI / proxy) hỗ trợ chuẩn hóa URL, proxy hệ thống/thủ công, CA nội bộ, header phụ, streaming & chẩn đoán chi tiết."""

from __future__ import annotations

import asyncio
import fnmatch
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
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

import httpx

from app.config import (
    DEFAULT_PROXY_MODE,
    VALID_PROXY_MODES,
    sanitize_proxy_url,
    scrub_secret,
    scrub_url,
    validate_extra_headers,
)
from app.token_budget import extract_usage_from_response

USER_AGENT = "IndustrialReportStudio/1.0 (+local desktop)"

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
            safe[key] = scrub_secret(
                str(val).strip()[:200],
                api_key,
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
    attempts: Optional[list[dict[str, Any]]] = None,
    server_detail: str = "",
    response_headers: Optional[dict[str, str]] = None,
    network_info: Optional[dict[str, Any]] = None,
    api_key: str = "",
    proxy_url: str = "",
    extra_headers: Optional[dict[str, str]] = None,
) -> str:
    """Tạo chuỗi chẩn đoán lỗi sẵn sao chép, luôn scrub sạch API key, mật khẩu proxy và giá trị header phụ."""
    def _scrub(s: str) -> str:
        return scrub_secret(s, api_key, proxy_url=proxy_url, extra_headers=extra_headers)

    lines = ["[Industrial Report Studio — Chẩn đoán API]"]
    status_part = f" (HTTP {status_code})" if status_code is not None else ""
    lines.append(f"Mã lỗi: {code}{status_part}")
    if url:
        lines.append(
            f"URL gọi: {scrub_url(url, api_key, proxy_url=proxy_url, extra_headers=extra_headers)}"
        )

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
            a_url = scrub_url(
                str(item.get("url") or ""),
                api_key,
                proxy_url=proxy_url,
                extra_headers=extra_headers,
            )
            a_status = item.get("status_code")
            a_detail = _scrub(str(item.get("detail") or ""))
            status_lbl = f"HTTP {a_status}" if a_status is not None else str(item.get("code") or "ERROR")
            detail_part = f" — {a_detail}" if a_detail else ""
            lines.append(f"  {idx}. {a_url} -> {status_lbl}{detail_part}")

    if server_detail:
        lines.append(f"Phản hồi server: {_scrub(server_detail)}")

    if isinstance(response_headers, dict) and response_headers:
        hdr_parts = [
            f"{k}={_scrub(str(v))}"
            for k, v in response_headers.items()
            if k.lower() in _USEFUL_RESPONSE_HEADERS and v
        ]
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
        *,
        api_key: str = "",
        proxy_url: str = "",
        extra_headers: Optional[dict[str, str]] = None,
    ) -> None:
        def _scrub(s: str) -> str:
            return scrub_secret(s, api_key, proxy_url=proxy_url, extra_headers=extra_headers)

        safe_message = _scrub(message)
        safe_hint = _scrub(hint)
        safe_url = (
            scrub_url(url, api_key, proxy_url=proxy_url, extra_headers=extra_headers) if url else ""
        )
        safe_server_detail = _scrub(server_detail) if server_detail else ""
        safe_headers: dict[str, str] = {}
        if isinstance(response_headers, dict):
            for hk, hv in response_headers.items():
                if hk.lower() in _USEFUL_RESPONSE_HEADERS and hv:
                    safe_headers[hk.lower()] = _scrub(str(hv))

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
                "url": scrub_url(
                    str(item.get("url") or ""),
                    api_key,
                    proxy_url=proxy_url,
                    extra_headers=extra_headers,
                ),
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
    """Trích chi tiết phản hồi lỗi từ server (JSON error message/code/type + text rút gọn) và header hữu ích, đã scrub."""
    def _scrub(s: str) -> str:
        return scrub_secret(s, api_key, proxy_url=proxy_url, extra_headers=extra_headers)

    safe_headers = extract_safe_response_headers(
        response,
        api_key=api_key,
        proxy_url=proxy_url,
        extra_headers=extra_headers,
    )

    summary = ""
    parts: list[str] = []
    raw_snippet = ""
    try:
        raw_text = (response.text or "").strip()
        if raw_text:
            compact_text = re.sub(r"\s+", " ", raw_text)
            raw_snippet = compact_text[:320] + ("…" if len(compact_text) > 320 else "")
    except Exception:
        raw_snippet = ""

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

        mode_clean = (proxy_mode or DEFAULT_PROXY_MODE).strip().lower()
        self.proxy_mode = mode_clean if mode_clean in VALID_PROXY_MODES else DEFAULT_PROXY_MODE
        self.proxy_url = (proxy_url or "").strip()
        self.no_proxy = (no_proxy or "").strip()
        self.ca_bundle_path = (ca_bundle_path or "").strip()
        self.verify_ssl = bool(verify_ssl)
        self._env = env
        self._platform_name = platform_name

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

    def _ordered_candidates(self) -> list[str]:
        raw = [self.resolved_base_url] + candidate_base_urls(self.base_url)
        ordered: list[str] = []
        for item in raw:
            if item and item not in ordered:
                ordered.append(item)
        return ordered

    def _headers(self, *, has_json_body: bool = False, accept_sse: bool = False) -> dict[str, str]:
        headers: dict[str, str] = {
            "Accept": "text/event-stream" if accept_sse else "application/json",
            "User-Agent": USER_AGENT,
        }
        if has_json_body:
            headers["Content-Type"] = "application/json"
        # Áp header phụ (đã validate không chứa Authorization/Host/Content-Length)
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
            "timeout": httpx.Timeout(self.timeout_seconds),
            "headers": self._headers(has_json_body=has_json_body, accept_sse=accept_sse),
            "verify": ssl_res.verify,
            "trust_env": False,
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
    ) -> tuple[httpx.Response, ProxyResolution, SSLResolution]:
        last_exc: Optional[Exception] = None
        has_body = json_body is not None and method.upper() != "GET"

        client_obj, proxy_res, ssl_res = self._build_client(
            url,
            has_json_body=has_body,
            accept_sse=accept_sse,
        )
        scrub_kw = self._scrub_ctx(proxy_res)
        net_info = self._network_info(proxy_res, ssl_res)
        safe_url = self._scrub_req_url(url, proxy_res)

        async with client_obj as client:
            for attempt in range(self.max_retries + 1):
                try:
                    if has_body:
                        response = await client.request(method, url, json=json_body)
                    else:
                        response = await client.request(method, url)
                except httpx.TimeoutException as exc:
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
                except (httpx.RequestError, ssl.SSLError) as exc:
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
        t0 = time.perf_counter()

        for idx, cand_base in enumerate(candidates):
            url = f"{cand_base}/models"
            has_more = idx < len(candidates) - 1

            response, proxy_res, ssl_res = await self._request_with_retry(
                "GET", url, attempts_log=attempts
            )
            scrub_kw = self._scrub_ctx(proxy_res)
            net_info = self._network_info(proxy_res, ssl_res)
            safe_url = self._scrub_req_url(url, proxy_res)
            latency_ms = int((time.perf_counter() - t0) * 1000)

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
            attempts=attempts,
            server_detail=chosen.server_detail,
            response_headers=chosen.response_headers,
            network_info=chosen.network_info,
            message=chosen.message,
            hint=chosen.hint,
            **self._scrub_ctx(),
        )

    async def test_connection(self, model: str = "") -> dict[str, Any]:
        """Kiểm tra kết nối nhanh qua GET /models (tự thử ứng viên cùng host; fallback chat ping nếu 404)."""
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
            return {
                "ok": True,
                "method": "GET /models",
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
            if err.code == "HTTP_404" and model:
                res = await self.chat_completion(
                    messages=[{"role": "user", "content": "ping"}],
                    model=model,
                    temperature=0.0,
                    max_tokens=16,
                )
                return {
                    "ok": True,
                    "method": "POST /chat/completions",
                    "base_url": self.resolved_base_url,
                    "resolved_base_url": self.resolved_base_url,
                    "latency_ms": res.latency_ms,
                    "models_count": 0,
                    "models": [],
                    "models_preview": [],
                    "selected_model_found": True,
                    "message": (
                        f"Endpoint /models không bật, nhưng chat với '{model}' thành công ({res.latency_ms} ms)."
                    ),
                }
            raise

    async def chat_completion(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float = 0.25,
        max_tokens: int = 4096,
        response_format: Optional[dict[str, Any]] = None,
        stream: bool = False,
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> ChatResult:
        """
        Gọi POST {resolved_base}/chat/completions:
        - Tự fallback `max_tokens` -> `max_completion_tokens` khi provider yêu cầu.
        - Khi `stream=True`: gửi `stream_options: {"include_usage": True}`, đọc usage ở chunk cuối,
          và tự fallback không gửi `stream_options` nếu provider từ chối.
        - Nếu API không trả `usage`: ước tính token và đánh dấu `is_estimated=True` rõ ràng.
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

        if stream:
            return await self._chat_completion_stream(
                messages=messages,
                model=selected_model,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                on_chunk=on_chunk,
            )

        candidates = self._ordered_candidates()
        attempts: list[dict[str, Any]] = []
        last_err: Optional[AIClientError] = None

        for idx, cand_base in enumerate(candidates):
            has_more = idx < len(candidates) - 1
            url = f"{cand_base}/chat/completions"
            payload: dict[str, Any] = {
                "model": selected_model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": int(max_tokens),
            }
            if response_format:
                payload["response_format"] = response_format

            used_fallback = False
            t0 = time.perf_counter()
            response, proxy_res, ssl_res = await self._request_with_retry(
                "POST", url, json_body=payload, attempts_log=attempts
            )
            scrub_kw = self._scrub_ctx(proxy_res)
            net_info = self._network_info(proxy_res, ssl_res)
            safe_url = self._scrub_req_url(url, proxy_res)

            if response.status_code >= 400:
                detail = _extract_error_detail(response, **scrub_kw)
                if _needs_max_completion_tokens(response.status_code, detail):
                    used_fallback = True
                    retry_payload = dict(payload)
                    retry_payload.pop("max_tokens", None)
                    retry_payload["max_completion_tokens"] = int(max_tokens)
                    response, proxy_res, ssl_res = await self._request_with_retry(
                        "POST", url, json_body=retry_payload, attempts_log=attempts
                    )

            if response.status_code in (400, 422) and "response_format" in payload:
                detail_rf = _extract_error_detail(response, **scrub_kw)
                if "response_format" in detail_rf.lower():
                    retry_payload = dict(payload)
                    retry_payload.pop("response_format", None)
                    if used_fallback:
                        retry_payload.pop("max_tokens", None)
                        retry_payload["max_completion_tokens"] = int(max_tokens)
                    response, proxy_res, ssl_res = await self._request_with_retry(
                        "POST", url, json_body=retry_payload, attempts_log=attempts
                    )

            latency_ms = int((time.perf_counter() - t0) * 1000)

            if response.status_code >= 400:
                summary, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
                attempts.append({"url": safe_url, "status_code": response.status_code, "detail": summary})
                last_err = _map_http_error(
                    response.status_code,
                    summary,
                    "/chat/completions",
                    selected_model,
                    url=safe_url,
                    attempts=attempts,
                    server_detail=server_detail,
                    response_headers=resp_headers,
                    network_info=net_info,
                    **scrub_kw,
                )
                if response.status_code == 404 and has_more:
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

            message_obj = choices[0].get("message") if isinstance(choices[0], dict) else None
            content = ""
            if isinstance(message_obj, dict):
                raw_content = message_obj.get("content", "")
                if isinstance(raw_content, list):
                    parts = [
                        str(part.get("text", ""))
                        for part in raw_content
                        if isinstance(part, dict) and part.get("text")
                    ]
                    content = "\n".join(parts)
                else:
                    content = str(raw_content or "")
            if not content.strip():
                raise AIClientError(
                    code="EMPTY_CONTENT",
                    status_code=response.status_code,
                    url=safe_url,
                    attempts=attempts,
                    network_info=net_info,
                    message="Mô hình AI trả về nội dung rỗng.",
                    hint="Tăng max_tokens (ví dụ 4096–8192) hoặc kiểm tra model có hỗ trợ chat completions không.",
                    **scrub_kw,
                )

            self.resolved_base_url = cand_base
            raw_usage = body.get("usage") if isinstance(body, dict) else None
            usage = extract_usage_from_response(
                raw_usage,
                prompt_text=_concat_messages_text(messages),
                completion_text=content,
                calibration=self.calibration_factor,
            )

            return ChatResult(
                content=content,
                model=str(body.get("model") or selected_model),
                usage=usage,
                latency_ms=latency_ms,
                used_max_completion_tokens=used_fallback,
                used_streaming=False,
            )

        assert last_err is not None
        raise last_err

    async def _chat_completion_stream(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float,
        max_tokens: int,
        response_format: Optional[dict[str, Any]],
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> ChatResult:
        """Gọi streaming SSE với `stream_options.include_usage=True`, fallback khi provider không hỗ trợ."""
        url = f"{self._active_base_url()}/chat/completions"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": int(max_tokens),
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if response_format:
            payload["response_format"] = response_format

        used_fallback = False
        stream_opts_fallback = False
        t0 = time.perf_counter()
        response, proxy_res, ssl_res = await self._request_with_retry(
            "POST", url, json_body=payload, accept_sse=True
        )
        scrub_kw = self._scrub_ctx(proxy_res)
        net_info = self._network_info(proxy_res, ssl_res)
        safe_url = self._scrub_req_url(url, proxy_res)

        # Fallback stream_options nếu provider không hỗ trợ
        if response.status_code >= 400:
            detail = _extract_error_detail(response, **scrub_kw)
            retry_payload = dict(payload)
            changed = False
            if _rejects_stream_options(response.status_code, detail):
                retry_payload.pop("stream_options", None)
                stream_opts_fallback = True
                changed = True
            if _needs_max_completion_tokens(response.status_code, detail):
                retry_payload.pop("max_tokens", None)
                retry_payload["max_completion_tokens"] = int(max_tokens)
                used_fallback = True
                changed = True
            if changed:
                response, proxy_res, ssl_res = await self._request_with_retry(
                    "POST", url, json_body=retry_payload, accept_sse=True
                )

        latency_ms = int((time.perf_counter() - t0) * 1000)

        if response.status_code >= 400:
            summary, server_detail, resp_headers = _extract_error_info(response, **scrub_kw)
            attempts = [{"url": safe_url, "status_code": response.status_code, "detail": summary}]
            raise _map_http_error(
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

        content_parts: list[str] = []
        raw_usage: Optional[dict[str, Any]] = None
        returned_model = model

        for line in response.text.splitlines():
            stripped = line.strip()
            if not stripped or not stripped.startswith("data:"):
                continue
            data_str = stripped[5:].strip()
            if data_str == "[DONE]":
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
                delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
                if isinstance(delta, dict) and delta.get("content"):
                    piece = str(delta["content"])
                    content_parts.append(piece)
                    if on_chunk is not None:
                        try:
                            on_chunk(piece)
                        except Exception:
                            pass

        content = "".join(content_parts)
        if not content.strip():
            raise AIClientError(
                code="EMPTY_CONTENT",
                status_code=response.status_code,
                url=safe_url,
                network_info=net_info,
                message="Phản hồi streaming từ mô hình AI không có nội dung.",
                hint="Kiểm tra provider có hỗ trợ stream=true đúng chuẩn SSE OpenAI không.",
                **scrub_kw,
            )

        usage = extract_usage_from_response(
            raw_usage,
            prompt_text=_concat_messages_text(messages),
            completion_text=content,
            calibration=self.calibration_factor,
        )

        return ChatResult(
            content=content,
            model=returned_model,
            usage=usage,
            latency_ms=latency_ms,
            used_max_completion_tokens=used_fallback,
            used_streaming=True,
            stream_options_fallback=stream_opts_fallback,
        )
