"""Tests OpenAI-compatible AI client: models, chat, 401, JSON hỏng, max_tokens fallback, streaming & usage."""

from __future__ import annotations

import asyncio
import json
import os
import ssl
import stat
import sys
import time
import types
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest

import app.ai_client as ai_client_mod
from app.ai_client import (
    USER_AGENT,
    AIClientError,
    OpenAICompatibleClient,
    candidate_base_urls,
    normalize_base_url,
    parse_macos_scutil_proxy,
    parse_windows_proxy_server,
    resolve_proxy_for_url,
    resolve_ssl_verify,
    should_bypass_proxy,
)
from app.config import (
    API_PROVIDER_PRESETS,
    PRIVACY_NOTICE,
    load_config,
    mask_proxy_url,
    sanitize_proxy_url,
    save_config,
    validate_extra_headers,
)
from app.pipeline import PipelineParseError, extract_json_object


def test_list_models_and_chat_with_detailed_usage() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={"data": [{"id": "qwen3.8-flash"}, {"id": "qwen-plus"}]},
            )
        if request.url.path.endswith("/chat/completions"):
            body = json.loads(request.content.decode("utf-8"))
            assert body["model"] == "qwen3.8-flash"
            assert body["max_tokens"] == 1024
            return httpx.Response(
                200,
                json={
                    "model": "qwen3.8-flash",
                    "choices": [{"message": {"content": "Phân tích OEE hoàn tất."}}],
                    "usage": {
                        "prompt_tokens": 100,
                        "completion_tokens": 50,
                        "total_tokens": 150,
                        "prompt_tokens_details": {"cached_tokens": 40},
                        "completion_tokens_details": {"reasoning_tokens": 12},
                    },
                },
            )
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-mock-key-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    models, latency = asyncio.run(client.list_models())
    assert models == ["qwen-plus", "qwen3.8-flash"]
    assert latency >= 0

    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "Xin chào"}],
            model="qwen3.8-flash",
            max_tokens=1024,
        )
    )
    assert res.content == "Phân tích OEE hoàn tất."
    assert res.usage["total_tokens"] == 150
    assert res.usage["cached_tokens"] == 40
    assert res.usage["reasoning_tokens"] == 12
    assert res.usage["is_estimated"] is False
    assert res.used_max_completion_tokens is False


def test_streaming_usage_final_chunk_and_stream_options_fallback() -> None:
    """SPEC 10.2: Streaming gửi stream_options.include_usage, đọc usage ở chunk cuối & tự fallback khi bị từ chối."""
    seen_bodies: list[dict] = []

    def handler_with_usage(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_bodies.append(body)
        assert body["stream"] is True
        assert body["stream_options"] == {"include_usage": True}
        sse_body = (
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"OEE đạt "}}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"84.2%."}}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[],"usage":{"prompt_tokens":88,"completion_tokens":22,"total_tokens":110,"prompt_tokens_details":{"cached_tokens":30}}}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=sse_body, headers={"content-type": "text/event-stream"})

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler_with_usage),
        backoff_base=0.0,
    )
    chunks: list[str] = []
    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "stream test"}],
            model="qwen3.8-flash",
            stream=True,
            on_chunk=chunks.append,
        )
    )
    assert res.content == "OEE đạt 84.2%."
    assert chunks == ["OEE đạt ", "84.2%."]
    assert res.used_streaming is True
    assert res.usage["total_tokens"] == 110
    assert res.usage["cached_tokens"] == 30
    assert res.usage["is_estimated"] is False

    # Test fallback khi provider từ chối stream_options + không trả usage -> ước tính minh bạch
    fallback_calls: list[dict] = []

    def handler_reject_stream_opts(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        fallback_calls.append(body)
        if "stream_options" in body:
            return httpx.Response(
                400, json={"error": {"message": "Unknown field 'stream_options' is not supported"}}
            )
        sse_no_usage = (
            'data: {"choices":[{"delta":{"content":"Nội dung streaming không kèm usage."}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=sse_no_usage, headers={"content-type": "text/event-stream"})

    client2 = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler_reject_stream_opts),
        backoff_base=0.0,
    )
    res2 = asyncio.run(
        client2.chat_completion(
            messages=[{"role": "user", "content": "Phân tích dây chuyền sản xuất A"}],
            model="qwen3.8-flash",
            stream=True,
        )
    )
    assert len(fallback_calls) == 2
    assert "stream_options" not in fallback_calls[1]
    assert res2.stream_options_fallback is True
    assert res2.usage["is_estimated"] is True
    assert "ước tính" in res2.usage.get("note", "")
    assert res2.usage["total_tokens"] > 0


def test_missing_usage_non_streaming_marks_estimated() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Phản hồi không có trường usage."}}]},
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )
    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "Tính tổng sản lượng tuần 46"}],
            model="qwen3.8-flash",
        )
    )
    assert res.usage["is_estimated"] is True
    assert res.usage["prompt_tokens"] > 0
    assert res.usage["completion_tokens"] > 0
    assert res.usage["total_tokens"] == res.usage["prompt_tokens"] + res.usage["completion_tokens"]


def test_http_401_error_and_secret_scrub() -> None:
    secret = "sk-ultra-secret-9999"

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"error": {"message": f"Invalid key {secret} for region"}},
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key=secret,
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    with pytest.raises(AIClientError) as exc_info:
        asyncio.run(client.list_models())

    err = exc_info.value
    assert err.code == "HTTP_401"
    assert secret not in err.message
    assert "region" in err.hint.lower() or "region" in err.message.lower()


def test_broken_json_response_from_server() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>Not JSON</html>")

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    with pytest.raises(AIClientError) as exc_info:
        asyncio.run(
            client.chat_completion(
                messages=[{"role": "user", "content": "hi"}],
                model="qwen3.8-flash",
            )
        )
    assert exc_info.value.code == "INVALID_JSON"


def test_max_tokens_fallback_to_max_completion_tokens() -> None:
    calls: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        calls.append(body)
        if "max_tokens" in body:
            return httpx.Response(
                400,
                json={
                    "error": {
                        "message": "Unsupported parameter: 'max_tokens' is not supported with this model. Use 'max_completion_tokens' instead."
                    }
                },
            )
        assert body["max_completion_tokens"] == 2048
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": "OK fallback"}}],
                "usage": {"total_tokens": 42},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "test"}],
            model="qwen3.8-flash",
            max_tokens=2048,
        )
    )
    assert len(calls) == 2
    assert res.used_max_completion_tokens is True
    assert res.content == "OK fallback"


def test_retry_on_429_then_succeed() -> None:
    attempts = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] < 2:
            return httpx.Response(429, json={"error": {"message": "Rate limited"}})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Recovered after 429"}}]},
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        max_retries=2,
        backoff_base=0.01,
    )

    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "retry"}],
            model="qwen3.8-flash",
        )
    )
    assert attempts["n"] == 2
    assert res.content == "Recovered after 429"


def test_extract_json_object_tolerant_and_broken() -> None:
    fenced = 'Đây là kết quả:\n```json\n{"title": "OEE", "slides": []}\n```\nHết.'
    parsed = extract_json_object(fenced, step="designer")
    assert parsed["title"] == "OEE"

    with pytest.raises(PipelineParseError):
        extract_json_object('{"title": "Thiếu ngoặc', step="designer")


def test_normalize_base_url_and_candidates_same_host_only() -> None:
    # Cắt /chat/completions, /models, /completions, query, fragment và dấu / thừa
    assert (
        normalize_base_url("  https://api.openai.com/v1/chat/completions/  ")
        == "https://api.openai.com/v1"
    )
    assert (
        normalize_base_url("https://dashscope-intl.aliyuncs.com/compatible-mode/v1/models?api_key=sk-leak#top")
        == "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    )
    assert (
        normalize_base_url("https://openrouter.ai/api/v1/completions/")
        == "https://openrouter.ai/api/v1"
    )
    assert (
        normalize_base_url("https://proxy.local:8080///")
        == "https://proxy.local:8080"
    )

    # Thiếu /v1 -> ứng viên tự thêm /v1, dedupe, giữ nguyên thứ tự
    assert candidate_base_urls("https://proxy.local:8080") == [
        "https://proxy.local:8080",
        "https://proxy.local:8080/v1",
    ]
    assert candidate_base_urls("https://proxy.local:8080/models") == [
        "https://proxy.local:8080",
        "https://proxy.local:8080/v1",
    ]
    # Đã có /v1 hoặc /compatible-mode/v1 -> không nhân bản thừa
    assert candidate_base_urls("https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions") == [
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
    ]
    # DashScope dán thiếu path -> chỉ thử biến thể path trên CÙNG host/region (tuyệt đối không nhảy sang region khác)
    ds_intl_cands = candidate_base_urls("https://dashscope-intl.aliyuncs.com")
    assert ds_intl_cands == [
        "https://dashscope-intl.aliyuncs.com",
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "https://dashscope-intl.aliyuncs.com/v1",
    ]
    for c in ds_intl_cands:
        assert urlsplit(c).netloc == "dashscope-intl.aliyuncs.com"

    assert candidate_base_urls("https://dashscope-us.aliyuncs.com/compatible-mode") == [
        "https://dashscope-us.aliyuncs.com/compatible-mode",
        "https://dashscope-us.aliyuncs.com/compatible-mode/v1",
    ]


def test_models_403_fallback_to_v1_remembers_resolved_base_url_and_headers() -> None:
    seen_requests: list[tuple[str, str, dict[str, str], bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(
            (
                request.method,
                str(request.url),
                {k.lower(): v for k, v in request.headers.items()},
                bytes(request.content or b""),
            )
        )
        if request.url.path == "/models":
            return httpx.Response(403, json={"error": {"message": "Forbidden at root /models"}})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "qwen3.8-flash"}, {"id": "qwen-max"}]})
        if request.url.path == "/v1/chat/completions":
            return httpx.Response(
                200,
                json={"model": "qwen3.8-flash", "choices": [{"message": {"content": "pong"}}]},
            )
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    client = OpenAICompatibleClient(
        base_url="https://mock-gateway.local",
        api_key="sk-header-check-4321",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    test_res = asyncio.run(client.test_connection())
    assert test_res["ok"] is True
    assert client.resolved_base_url == "https://mock-gateway.local/v1"
    assert test_res["base_url"] == "https://mock-gateway.local/v1"
    assert test_res["models"] == ["qwen-max", "qwen3.8-flash"]

    # Chat completion sau đó phải dùng thẳng resolved_base_url (/v1/chat/completions)
    chat_res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "ping"}],
            model="qwen3.8-flash",
        )
    )
    assert chat_res.content == "pong"

    # Kiểm tra header chuẩn: GET không Content-Type/body, có User-Agent + Accept + Authorization; POST mới có Content-Type
    assert len(seen_requests) == 3
    m0, u0, h0, b0 = seen_requests[0]
    assert m0 == "GET" and u0 == "https://mock-gateway.local/models"
    assert "content-type" not in h0
    assert b0 == b""
    assert h0["user-agent"] == USER_AGENT
    assert h0["accept"] == "application/json"
    assert h0["authorization"] == "Bearer sk-header-check-4321"

    m1, u1, h1, b1 = seen_requests[1]
    assert m1 == "GET" and u1 == "https://mock-gateway.local/v1/models"
    assert "content-type" not in h1
    assert b1 == b""

    m2, u2, h2, b2 = seen_requests[2]
    assert m2 == "POST" and u2 == "https://mock-gateway.local/v1/chat/completions"
    assert "application/json" in h2["content-type"]
    assert h2["user-agent"] == USER_AGENT
    assert h2["authorization"] == "Bearer sk-header-check-4321"
    assert len(b2) > 0


def test_http_403_and_404_diagnostics_scrub_secrets_completely() -> None:
    secret = "sk-super-secret-region-8877"

    def handler_403(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            json={
                "error": {
                    "message": (
                        f"Access denied for Bearer {secret} at "
                        f"https://dashscope.aliyuncs.com/compatible-mode/v1/models?api_key={secret}"
                    )
                }
            },
        )

    client403 = OpenAICompatibleClient(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key=secret,
        transport=httpx.MockTransport(handler_403),
        backoff_base=0.0,
    )
    with pytest.raises(AIClientError) as exc403:
        asyncio.run(client403.list_models())
    err403 = exc403.value
    assert err403.code == "HTTP_403"
    assert err403.url == "https://dashscope.aliyuncs.com/compatible-mode/v1/models"
    assert len(err403.attempts) == 1
    assert "region" in err403.hint.lower()
    assert "waf" in err403.hint.lower() or "tường lửa" in err403.hint.lower()
    dumped = json.dumps(err403.to_dict(), ensure_ascii=False)
    assert secret not in dumped
    assert "[REDACTED_API_KEY]" in err403.diagnostic
    assert err403.url in err403.diagnostic

    def handler_404(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    client404 = OpenAICompatibleClient(
        base_url="https://proxy.example.local",
        api_key=secret,
        transport=httpx.MockTransport(handler_404),
        backoff_base=0.0,
    )
    with pytest.raises(AIClientError) as exc404:
        asyncio.run(client404.list_models())
    err404 = exc404.value
    assert err404.code == "HTTP_404"
    assert len(err404.attempts) == 2
    assert "/v1" in err404.hint
    assert "https://proxy.example.local/models" in err404.diagnostic
    assert "https://proxy.example.local/v1/models" in err404.diagnostic


def test_provider_region_presets_and_privacy_notice(tmp_path: Path, monkeypatch) -> None:
    cfg_path = tmp_path / "cfg" / "config.json"
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_path))
    monkeypatch.delenv("IRS_API_KEY", raising=False)

    cfg = load_config(cfg_path)
    pub = cfg.to_public_dict()
    presets = pub["provider_presets"]
    assert len(presets) == len(API_PROVIDER_PRESETS) == 7

    urls_by_id = {p["id"]: p["base_url"] for p in presets}
    assert urls_by_id["dashscope_beijing"] == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    assert urls_by_id["dashscope_intl"] == "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    assert urls_by_id["dashscope_us"] == "https://dashscope-us.aliyuncs.com/compatible-mode/v1"
    assert urls_by_id["dashscope_hk"] == "https://cn-hongkong.dashscope.aliyuncs.com/compatible-mode/v1"
    assert urls_by_id["openrouter"] == "https://openrouter.ai/api/v1"
    assert urls_by_id["openai"] == "https://api.openai.com/v1"
    assert urls_by_id["custom"] == ""
    assert pub["privacy_notice"] == PRIVACY_NOTICE
    assert "Không public thông tin ra ngoài" in pub["privacy_notice"]


def test_bridge_live_fields_fetch_models_autosave_and_diagnostic_copy(tmp_path: Path, monkeypatch) -> None:
    """Kiểm thử sửa lỗi gốc: gõ Base URL + API key mới chưa bấm Lưu -> fetchModels gọi đúng field mới, tự chuẩn hóa & tự lưu."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"

    cfg_dir = tmp_path / "irs_bridge_test"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_dir / "config.json"))
    monkeypatch.delenv("IRS_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)

    # Lưu sẵn cấu hình CŨ sai (mô phỏng bug gốc gây 403)
    save_config(
        base_url="https://old-wrong-region.local/v1",
        api_key="sk-old-wrong-key-0000",
        model="old-model",
    )

    from PySide6.QtCore import QCoreApplication
    from PySide6.QtGui import QGuiApplication

    from app.ui.bridge import StudioBridge

    _app = QGuiApplication.instance() or QGuiApplication([])

    seen_urls: list[str] = []
    seen_auths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        seen_auths.append(request.headers.get("authorization", ""))
        if request.url.host == "old-wrong-region.local":
            return httpx.Response(403, json={"error": {"message": "Wrong region"}})
        if request.url.path == "/models":
            return httpx.Response(403, json={"error": {"message": "Use /v1/models"}})
        if request.url.path == "/v1/models":
            if request.headers.get("authorization") == "Bearer sk-new-live-key-5566":
                return httpx.Response(
                    200,
                    json={"data": [{"id": "qwen3.8-flash"}, {"id": "qwen-plus-latest"}]},
                )
            return httpx.Response(403, json={"error": {"message": "Invalid key"}})
        return httpx.Response(404)

    bridge = StudioBridge()
    bridge.set_mock_transport(httpx.MockTransport(handler))

    # Gọi fetchModels với field MỚI (chưa bấm Lưu, model trống!)
    bridge.fetchModels("https://new-region.local/chat/completions", "sk-new-live-key-5566", "")
    deadline = time.time() + 5.0
    while bridge.isApiBusy and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    assert not bridge.isApiBusy
    # Phải gọi đúng host mới, KHÔNG gọi old-wrong-region.local
    assert seen_urls == [
        "https://new-region.local/models",
        "https://new-region.local/v1/models",
    ]
    assert seen_auths == [
        "Bearer sk-new-live-key-5566",
        "Bearer sk-new-live-key-5566",
    ]
    # Tự lưu cấu hình với endpoint chuẩn hóa thành công & tải list model
    reloaded = load_config(cfg_dir / "config.json")
    assert reloaded.base_url == "https://new-region.local/v1"
    assert reloaded.api_key == "sk-new-live-key-5566"
    assert "qwen-plus-latest" in bridge.availableModels
    assert "qwen3.8-flash" in bridge.availableModels
    assert bridge.apiDiagnostic == ""

    # Gọi tiếp testApiConnection với ô key để trống (hoặc mask) -> phải dùng key vừa lưu
    seen_urls.clear()
    seen_auths.clear()
    bridge.testApiConnection("https://new-region.local/v1", "••••••••5566", "")
    deadline = time.time() + 5.0
    while bridge.isApiBusy and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    assert seen_urls == ["https://new-region.local/v1/models"]
    assert seen_auths == ["Bearer sk-new-live-key-5566"]
    assert "Đã kết nối" in bridge.connectionStatus

    # Mô phỏng lỗi 403 -> hiện chẩn đoán, scrub key mới gõ & sao chép clipboard
    bad_key = "sk-wrong-region-secret-9988"
    bridge.fetchModels("https://old-wrong-region.local/v1", bad_key, "")
    deadline = time.time() + 5.0
    while bridge.isApiBusy and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    assert "HTTP_403" in bridge.apiDiagnostic
    assert "https://old-wrong-region.local/v1/models" in bridge.apiDiagnostic
    assert bad_key not in bridge.apiDiagnostic
    assert "sk-new-live-key-5566" not in bridge.apiDiagnostic
    assert bridge.copyApiDiagnostic() is True
    cb = QGuiApplication.clipboard()
    if cb is not None:
        assert "HTTP_403" in cb.text()
        assert bad_key not in cb.text()


def test_qml_settings_drawer_api_preset_and_live_wiring(tmp_path: Path, monkeypatch) -> None:
    """Kiểm thử QML SettingsDrawer nạp sạch không lỗi, chọn preset chỉ đổi Base URL (không ghi đè key/model)."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"

    cfg_dir = tmp_path / "irs_qml_api_test"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_dir / "config.json"))
    monkeypatch.delenv("IRS_API_KEY", raising=False)

    from PySide6.QtCore import QCoreApplication, QObject
    from PySide6.QtGui import QGuiApplication

    from app.ui.bridge import StudioBridge
    from app.ui.desktop import create_desktop_engine

    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()
    engine, _ = create_desktop_engine(bridge=bridge)
    root = engine.rootObjects()[0]
    drawer = root.findChild(QObject, "settingsDrawer")
    assert drawer is not None

    drawer.setProperty("activeSection", 2)
    QCoreApplication.processEvents()

    base_field = drawer.findChild(QObject, "apiBaseUrlField")
    key_field = drawer.findChild(QObject, "apiKeyField")
    model_field = drawer.findChild(QObject, "apiModelField")
    preset_dd = drawer.findChild(QObject, "apiProviderPresetDropdown")
    assert all(x is not None for x in (base_field, key_field, model_field, preset_dd))

    key_field.setProperty("text", "sk-user-typed-keep-me")
    model_field.setProperty("text", "custom-model-keep-me")
    # Kích hoạt preset Singapore (index 1)
    preset_dd.activated.emit(1)
    QCoreApplication.processEvents()

    assert base_field.property("text") == "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    # Chọn preset KHÔNG được ghi đè API key hay Model
    assert key_field.property("text") == "sk-user-typed-keep-me"
    assert model_field.property("text") == "custom-model-keep-me"

    engine.deleteLater()
    QCoreApplication.processEvents()


def test_parse_windows_proxy_server_and_macos_scutil() -> None:
    # Dạng đơn host:port hoặc kèm scheme
    assert parse_windows_proxy_server("proxy.corp.local:8080", "https") == "http://proxy.corp.local:8080"
    assert parse_windows_proxy_server("proxy.corp.local:8080", "http") == "http://proxy.corp.local:8080"
    assert parse_windows_proxy_server("http://proxy.corp.local:3128", "https") == "http://proxy.corp.local:3128"
    assert parse_windows_proxy_server("https://secure-proxy.corp:8443", "https") == "https://secure-proxy.corp:8443"

    # Dạng theo giao thức http=...;https=...
    win_map = "http=http-proxy.corp:8080; https=https-proxy.corp:8443; ftp=ftp.corp:21"
    assert parse_windows_proxy_server(win_map, "http") == "http://http-proxy.corp:8080"
    assert parse_windows_proxy_server(win_map, "https") == "http://https-proxy.corp:8443"
    assert parse_windows_proxy_server("HTTP=http://p1:8080;HTTPS=https://p2:8443", "https") == "https://p2:8443"
    assert parse_windows_proxy_server("http=only-http.corp:8080", "https") is None
    assert parse_windows_proxy_server("   ", "https") is None

    # macOS scutil --proxy
    scutil_sample = """<dictionary> {
  ExceptionsList : <array> {
    0 : *.local
    1 : 169.254/16
    2 : intranet.corp.local
  }
  HTTPEnable : 1
  HTTPPort : 8080
  HTTPProxy : mac-http.corp.local
  HTTPSEnable : 1
  HTTPSPort : 8443
  HTTPSProxy : mac-https.corp.local
}"""
    https_proxy, exc_list = parse_macos_scutil_proxy(scutil_sample, "https")
    http_proxy, _ = parse_macos_scutil_proxy(scutil_sample, "http")
    assert https_proxy == "http://mac-https.corp.local:8443"
    assert http_proxy == "http://mac-http.corp.local:8080"
    assert "*.local" in exc_list and "intranet.corp.local" in exc_list


def test_should_bypass_proxy_rules() -> None:
    rules = "localhost, 127.0.0.1, *.corp.local, .internal.vn, partner.example.com, 10.0.0.0/8, gw.local:8443"
    assert should_bypass_proxy("localhost", rules) is True
    assert should_bypass_proxy("127.0.0.1", rules) is True
    assert should_bypass_proxy("ai.corp.local", rules) is True
    assert should_bypass_proxy("sub.ai.corp.local", rules) is True
    assert should_bypass_proxy("corp.local", "*.corp.local") is False
    assert should_bypass_proxy("notcorp.local", rules) is False

    # Hậu tố domain (.internal.vn và partner.example.com)
    assert should_bypass_proxy("gateway.internal.vn", rules) is True
    assert should_bypass_proxy("internal.vn", rules) is True
    assert should_bypass_proxy("notinternal.vn", rules) is False
    assert should_bypass_proxy("api.partner.example.com", rules) is True
    assert should_bypass_proxy("partner.example.com", rules) is True
    assert should_bypass_proxy("evilpartner.example.com", rules) is False

    # CIDR, cổng cụ thể, Windows ProxyOverride (<local>, ;) và *
    assert should_bypass_proxy("https://10.24.5.10/v1/models", rules) is True
    assert should_bypass_proxy("https://192.168.1.5/v1/models", rules) is False
    assert should_bypass_proxy("https://gw.local:8443/v1", rules) is True
    assert should_bypass_proxy("https://gw.local:9000/v1", rules) is False
    assert should_bypass_proxy("intranet", "*.corp.local;<local>") is True
    assert should_bypass_proxy("public.example.org", "*.corp.local;<local>") is False
    assert should_bypass_proxy("anything.example.org", "*") is True


def test_proxy_modes_resolution_and_httpx_client_kwargs(monkeypatch) -> None:
    target = "https://ai-gateway.corp.local/v1/models"

    # 1. Manual proxy (kèm user:pass) -> truyền đúng proxy= vào kwargs, trust_env=False, che pass ở proxy_display
    manual_proxy = "http://alice:CorpProxyPass!99@proxy.corp.local:8080"
    client_manual = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        proxy_mode="manual",
        proxy_url=manual_proxy,
        env={},
    )
    kwargs, pres, sres = client_manual.build_client_kwargs(target)
    assert kwargs["proxy"] == manual_proxy
    assert kwargs["trust_env"] is False
    assert kwargs["verify"] is True
    assert pres.proxy_display == "http://proxy.corp.local:8080"
    assert "CorpProxyPass!99" not in pres.proxy_display
    assert sres.mode == "default"

    # Manual proxy vẫn tôn trọng NO_PROXY
    client_manual_bypass = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        proxy_mode="manual",
        proxy_url=manual_proxy,
        no_proxy="*.corp.local",
        env={},
    )
    kw_bypass, pres_bypass, _ = client_manual_bypass.build_client_kwargs(target)
    assert "proxy" not in kw_bypass
    assert kw_bypass["trust_env"] is False
    assert pres_bypass.bypassed is True

    # Manual proxy rỗng báo lỗi rõ
    client_manual_empty = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        proxy_mode="manual",
        proxy_url="",
        env={},
    )
    with pytest.raises(AIClientError) as exc_bad_proxy:
        client_manual_empty.build_client_kwargs(target)
    assert exc_bad_proxy.value.code == "INVALID_PROXY_URL"

    # 2. System mode trên Linux: đọc env HTTPS_PROXY / HTTP_PROXY / ALL_PROXY và tôn trọng NO_PROXY
    client_sys_linux = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        proxy_mode="system",
        env={"HTTPS_PROXY": "http://env-proxy.corp:3128"},
        platform_name="linux",
    )
    kw_sys, pres_sys, _ = client_sys_linux.build_client_kwargs(target)
    assert kw_sys["proxy"] == "http://env-proxy.corp:3128"
    assert kw_sys["trust_env"] is False
    assert "HTTPS_PROXY" in pres_sys.source

    res_sys_bypass = resolve_proxy_for_url(
        target,
        proxy_mode="system",
        env={"HTTPS_PROXY": "http://env-proxy.corp:3128", "NO_PROXY": "corp.local"},
        platform_name="linux",
    )
    assert res_sys_bypass.proxy_url is None
    assert res_sys_bypass.bypassed is True

    # 3. System mode trên Windows (mock winreg module stdlib)
    fake_winreg = types.ModuleType("winreg")
    fake_winreg.HKEY_CURRENT_USER = object()  # type: ignore[attr-defined]

    class _FakeKey:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    reg_values = {
        "ProxyEnable": (1, 4),
        "ProxyServer": ("http=win-http.corp:8080;https=win-https.corp:8443", 1),
        "ProxyOverride": ("localhost;*.direct.local;<local>", 1),
    }
    fake_winreg.OpenKey = lambda _root, _path: _FakeKey()  # type: ignore[attr-defined]
    fake_winreg.QueryValueEx = lambda _key, name: reg_values[name]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    res_win = resolve_proxy_for_url(
        "https://ai-gateway.corp.local/v1/models",
        proxy_mode="system",
        env={},
        platform_name="win32",
    )
    assert res_win.proxy_url == "http://win-https.corp:8443"
    assert res_win.source == "windows_registry"

    res_win_bypass = resolve_proxy_for_url(
        "https://api.direct.local/v1/models",
        proxy_mode="system",
        env={},
        platform_name="win32",
    )
    assert res_win_bypass.proxy_url is None
    assert res_win_bypass.bypassed is True

    # 4. System mode trên macOS (mock scutil --proxy)
    monkeypatch.setattr(
        ai_client_mod,
        "_read_macos_scutil_proxy",
        lambda: "HTTPSEnable : 1\nHTTPSProxy : mac-gw.corp\nHTTPSPort : 8888\n",
    )
    res_mac = resolve_proxy_for_url(target, proxy_mode="system", env={}, platform_name="darwin")
    assert res_mac.proxy_url == "http://mac-gw.corp:8888"
    assert res_mac.source == "macos_scutil"

    # 5. Off mode -> KHÔNG proxy kể cả khi env có HTTPS_PROXY
    client_off = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        proxy_mode="off",
        proxy_url="http://should-not-use:8080",
        env={"HTTPS_PROXY": "http://env-should-not-use:3128"},
        platform_name="linux",
    )
    kw_off, pres_off, _ = client_off.build_client_kwargs(target)
    assert "proxy" not in kw_off
    assert kw_off["trust_env"] is False
    assert pres_off.source == "off"


def test_ca_bundle_ssl_priority_and_missing_file_error(tmp_path: Path) -> None:
    ca_file = tmp_path / "corp-root-ca.pem"
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n", encoding="utf-8")

    # 1. File CA tồn tại -> truyền verify=<path>
    client_ca = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        ca_bundle_path=str(ca_file),
        verify_ssl=True,
        env={},
    )
    kw_ca, _, ssl_ca = client_ca.build_client_kwargs("https://ai-gateway.corp.local/v1/models")
    assert kw_ca["verify"] == str(ca_file)
    assert ssl_ca.mode == "custom_ca"
    assert "corp-root-ca.pem" in ssl_ca.summary

    # 2. File CA không tồn tại -> báo lỗi rõ TRƯỚC khi gọi mạng (0 request)
    missing_ca = tmp_path / "does-not-exist-ca.pem"
    called = {"n": 0}

    def _never_called(_req: httpx.Request) -> httpx.Response:
        called["n"] += 1
        return httpx.Response(200, json={"data": []})

    client_missing_ca = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        ca_bundle_path=str(missing_ca),
        verify_ssl=True,
        transport=httpx.MockTransport(_never_called),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_missing:
        asyncio.run(client_missing_ca.list_models())
    assert exc_missing.value.code == "CA_BUNDLE_NOT_FOUND"
    assert called["n"] == 0

    # 3. Tắt SSL (verify_ssl=False) có độ ưu tiên cao nhất (> CA nội bộ > mặc định)
    ssl_disabled = resolve_ssl_verify(ca_bundle_path=str(missing_ca), verify_ssl=False)
    assert ssl_disabled.verify is False
    assert ssl_disabled.mode == "disabled"

    client_no_ssl = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-1234",
        ca_bundle_path=str(missing_ca),
        verify_ssl=False,
        env={},
    )
    kw_no_ssl, _, _ = client_no_ssl.build_client_kwargs("https://ai-gateway.corp.local/v1/models")
    assert kw_no_ssl["verify"] is False


def test_extra_headers_validation_injection_and_secret_scrubbing() -> None:
    # Validation hợp lệ
    assert validate_extra_headers('{"X-Api-Version": "2024-10", "X-Tenant": "factory-01"}') == {
        "X-Api-Version": "2024-10",
        "X-Tenant": "factory-01",
    }
    assert validate_extra_headers("") == {}
    assert validate_extra_headers({}) == {}

    # Validation từ chối JSON lỗi, không phải object, giá trị không phải string, và header cấm
    for bad in (
        "{not-json",
        '["a", "b"]',
        '{"X-Count": 123}',
        '{"X-Flag": true}',
        '{"Authorization": "Bearer evil"}',
        '{"authorization": "Bearer evil"}',
        '{"Host": "evil.com"}',
        '{"Content-Length": "10"}',
        '{"X-Bad": "line1\\nline2"}',
    ):
        with pytest.raises(ValueError):
            validate_extra_headers(bad)

    with pytest.raises(AIClientError) as exc_forbid:
        OpenAICompatibleClient(
            base_url="https://ai-gateway.corp.local/v1",
            api_key="sk-corp-1234",
            extra_headers={"Authorization": "Bearer override"},
        )
    assert exc_forbid.value.code == "INVALID_EXTRA_HEADERS"

    # Áp header phụ vào cả /models và /chat/completions
    seen_headers: list[dict[str, str]] = []
    hdr_secret = "corp-internal-hdr-secret-9090"

    def handler_ok(request: httpx.Request) -> httpx.Response:
        seen_headers.append({k.lower(): v for k, v in request.headers.items()})
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "corp-qwen"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-auth-5555",
        extra_headers={"X-Api-Version": "2025-01", "X-Gateway-Token": hdr_secret},
        transport=httpx.MockTransport(handler_ok),
        backoff_base=0.0,
        env={},
    )
    asyncio.run(client.list_models())
    asyncio.run(client.chat_completion(messages=[{"role": "user", "content": "hi"}], model="corp-qwen"))
    assert len(seen_headers) == 2
    for hdrs in seen_headers:
        assert hdrs["x-api-version"] == "2025-01"
        assert hdrs["x-gateway-token"] == hdr_secret
        assert hdrs["authorization"] == "Bearer sk-corp-auth-5555"


def test_rich_diagnostics_403_ssl_proxy_and_full_secret_scrub(tmp_path: Path) -> None:
    api_key = "sk-internal-gateway-key-7744"
    proxy_pwd = "MyCorpProxyPwd!88"
    proxy_url = f"http://engineer:{proxy_pwd}@proxy.corp.local:8080"
    hdr_secret = "tenant-secret-token-6633"
    ca_file = tmp_path / "corp-ca.pem"
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----\n", encoding="utf-8")

    # 1. Lỗi 403 gateway nội bộ: kiểm tra server detail, filtered headers (không lấy set-cookie), proxy che pass, scrub mọi secret
    def handler_403(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            headers={
                "Server": "Corp-Kong-Gateway/3.6",
                "Content-Type": "application/json",
                "X-Request-Id": "req-corp-403-abc",
                "CF-Ray": "8a1b2c3d4e-SIN",
                "Set-Cookie": "sessionid=SUPER_PRIVATE_COOKIE_DO_NOT_LOG; HttpOnly",
            },
            json={
                "error": {
                    "code": "CORP_POLICY_DENIED",
                    "type": "gateway_access_denied",
                    "message": (
                        f"Denied for key {api_key}, proxy {proxy_url}, header X-Gateway-Token: {hdr_secret}"
                    ),
                }
            },
        )

    client_403 = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        proxy_mode="manual",
        proxy_url=proxy_url,
        ca_bundle_path=str(ca_file),
        verify_ssl=True,
        extra_headers={"X-Gateway-Token": hdr_secret, "X-Api-Version": "2025-01"},
        transport=httpx.MockTransport(handler_403),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_403:
        asyncio.run(client_403.list_models())
    err = exc_403.value
    assert err.code == "HTTP_403"
    assert err.status_code == 403
    assert err.url == "https://ai-gateway.corp.local/v1/models"
    assert "CORP_POLICY_DENIED" in err.server_detail
    assert "gateway_access_denied" in err.server_detail

    # Header hữu ích được lọc, tuyệt đối không lấy set-cookie
    assert err.response_headers.get("server") == "Corp-Kong-Gateway/3.6"
    assert err.response_headers.get("x-request-id") == "req-corp-403-abc"
    assert err.response_headers.get("cf-ray") == "8a1b2c3d4e-SIN"
    assert "set-cookie" not in err.response_headers

    # Đường đi mạng hiện proxy đã che mật khẩu (chỉ scheme://host:port), chế độ proxy, SSL/CA
    assert "http://proxy.corp.local:8080" in err.diagnostic
    assert "Chế độ proxy: manual" in err.diagnostic
    assert "corp-ca.pem" in err.diagnostic
    assert "VPN" in err.hint or "nội bộ" in err.hint.lower()

    # Scrub sạch toàn bộ bí mật (API key, mật khẩu proxy, giá trị header phụ, cookie)
    full_dump = json.dumps(err.to_dict(), ensure_ascii=False)
    for secret_val in (api_key, proxy_pwd, hdr_secret, "SUPER_PRIVATE_COOKIE_DO_NOT_LOG"):
        assert secret_val not in full_dump

    # 2. Lỗi SSL/Certificate -> mã SSL_ERROR + gợi ý chọn CA nội bộ
    def handler_ssl_fail(_request: httpx.Request) -> httpx.Response:
        cause = ssl.SSLCertVerificationError("[SSL: CERTIFICATE_VERIFY_FAILED] self signed certificate in certificate chain")
        raise httpx.ConnectError("SSL handshake failed") from cause

    client_ssl = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        proxy_mode="off",
        transport=httpx.MockTransport(handler_ssl_fail),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_ssl:
        asyncio.run(client_ssl.list_models())
    assert exc_ssl.value.code == "SSL_ERROR"
    assert "CA nội bộ" in exc_ssl.value.hint

    # 3. Lỗi kết nối Proxy -> mã PROXY_ERROR + che mật khẩu proxy + gợi ý xử lý proxy
    def handler_proxy_fail(_request: httpx.Request) -> httpx.Response:
        raise httpx.ProxyError(f"407 Proxy Authentication Required via {proxy_url}")

    client_proxy_err = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        proxy_mode="manual",
        proxy_url=proxy_url,
        transport=httpx.MockTransport(handler_proxy_fail),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_proxy:
        asyncio.run(client_proxy_err.list_models())
    assert exc_proxy.value.code == "PROXY_ERROR"
    assert proxy_pwd not in exc_proxy.value.diagnostic
    assert proxy_pwd not in exc_proxy.value.message
    assert "http://proxy.corp.local:8080" in exc_proxy.value.diagnostic
    assert "NO_PROXY" in exc_proxy.value.hint


def test_config_and_bridge_proxy_ca_extra_headers_security_and_qml(tmp_path: Path, monkeypatch) -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"

    cfg_dir = tmp_path / "irs_corp_cfg"
    cfg_path = cfg_dir / "config.json"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_path))
    monkeypatch.delenv("IRS_API_KEY", raising=False)

    ca_file = tmp_path / "company-root.crt"
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nFAKE\n-----END CERTIFICATE-----\n", encoding="utf-8")

    proxy_secret = "SuperProxySecret77!"
    raw_proxy = f"http://corpuser:{proxy_secret}@proxy.corp.local:8080"
    hdr_secret = "HeaderSecretVal99!"

    saved = save_config(
        base_url="https://ai-gateway.corp.local/v1",
        api_key="sk-corp-secret-1122",
        proxy_mode="manual",
        proxy_url=raw_proxy,
        no_proxy="localhost,*.lan",
        ca_bundle_path=str(ca_file),
        verify_ssl=True,
        extra_headers={"X-Corp-Key": hdr_secret, "X-Api-Version": "2025-01"},
        config_path=cfg_path,
    )
    assert cfg_path.exists()
    if os.name != "nt":
        assert stat.S_IMODE(cfg_path.stat().st_mode) == 0o600

    # to_public_dict KHÔNG được lộ key, mật khẩu proxy hay giá trị header phụ
    pub = saved.to_public_dict()
    pub_str = json.dumps(pub, ensure_ascii=False)
    assert "sk-corp-secret-1122" not in pub_str
    assert proxy_secret not in pub_str
    assert hdr_secret not in pub_str
    assert pub["proxy_mode"] == "manual"
    assert pub["proxy_url"] == mask_proxy_url(raw_proxy)
    assert pub["proxy_url_display"] == sanitize_proxy_url(raw_proxy) == "http://proxy.corp.local:8080"
    assert pub["has_proxy_password"] is True
    assert pub["has_extra_headers"] is True
    assert set(pub["extra_header_keys"]) == {"X-Corp-Key", "X-Api-Version"}

    # Lưu lại với proxy_url dạng mask phải giữ nguyên mật khẩu proxy cũ
    resaved = save_config(proxy_url=pub["proxy_url"], model="qwen-plus", config_path=cfg_path)
    assert resaved.proxy_url == raw_proxy

    # Kiểm thử QML SettingsDrawer có đầy đủ mục Proxy / CA / SSL warning / Extra headers
    from PySide6.QtCore import QCoreApplication, QObject
    from PySide6.QtGui import QGuiApplication

    from app.ui.bridge import StudioBridge
    from app.ui.desktop import create_desktop_engine

    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()
    engine, _ = create_desktop_engine(bridge=bridge)
    root = engine.rootObjects()[0]
    root.show()
    drawer = root.findChild(QObject, "settingsDrawer")
    assert drawer is not None
    drawer.open()
    drawer.setProperty("activeSection", 2)
    QCoreApplication.processEvents()

    for obj_name in (
        "apiNetworkCard",
        "apiProxyModeSegmented",
        "apiProxyUrlField",
        "apiNoProxyField",
        "apiCaBundleField",
        "browseCaBundleBtn",
        "apiDisableSslSwitch",
        "apiSslDangerWarning",
        "apiExtraHeadersField",
    ):
        assert drawer.findChild(QObject, obj_name) is not None, f"Thiếu control QML: {obj_name}"

    # Mặc định xác minh SSL đang BẬT -> cảnh báo đỏ ẩn; khi bật công tắc tắt SSL -> cảnh báo đỏ hiện
    warn_box = drawer.findChild(QObject, "apiSslDangerWarning")
    assert warn_box is not None
    assert drawer.property("verifySslEnabled") is True
    assert warn_box.property("visible") is False

    drawer.setProperty("verifySslEnabled", False)
    QCoreApplication.processEvents()
    assert warn_box.property("visible") is True

    # Test end-to-end Bridge fetchModelsWithConfig -> lỗi 403 -> copyApiDiagnostic scrub cả 3 bí mật
    live_key = "sk-live-bridge-key-4455"
    live_proxy_pwd = "BridgeProxyPwd!99"
    live_proxy = f"http://dev:{live_proxy_pwd}@proxy.corp.local:8080"
    live_hdr_val = "BridgeSecretHeaderVal88"

    def bridge_403_handler(req: httpx.Request) -> httpx.Response:
        assert req.headers.get("x-corp-trace") == live_hdr_val
        return httpx.Response(
            403,
            headers={
                "Server": "Corp-Gateway",
                "X-Request-Id": "req-bridge-403",
                "Set-Cookie": "sid=SECRET_COOKIE_999",
            },
            json={
                "error": {
                    "code": "GATEWAY_FORBIDDEN",
                    "message": f"Denied {live_key} / {live_proxy} / {live_hdr_val}",
                }
            },
        )

    bridge.set_mock_transport(httpx.MockTransport(bridge_403_handler))
    bridge.fetchModelsWithConfig(
        json.dumps(
            {
                "base_url": "https://ai-gateway.corp.local/v1",
                "api_key": live_key,
                "model": "qwen3.8-flash",
                "proxy_mode": "manual",
                "proxy_url": live_proxy,
                "no_proxy": "",
                "ca_bundle_path": str(ca_file),
                "verify_ssl": True,
                "extra_headers_json": json.dumps({"X-Corp-Trace": live_hdr_val}),
            }
        )
    )
    deadline = time.time() + 5.0
    while bridge.isApiBusy and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    assert "HTTP_403" in bridge.apiDiagnostic
    assert "http://proxy.corp.local:8080" in bridge.apiDiagnostic
    assert "req-bridge-403" in bridge.apiDiagnostic
    for secret_val in (live_key, live_proxy_pwd, live_hdr_val, "SECRET_COOKIE_999"):
        assert secret_val not in bridge.apiDiagnostic
    assert bridge.copyApiDiagnostic() is True
    cb = QGuiApplication.clipboard()
    if cb is not None:
        cb_text = cb.text()
        assert "HTTP_403" in cb_text
        for secret_val in (live_key, live_proxy_pwd, live_hdr_val, "SECRET_COOKIE_999"):
            assert secret_val not in cb_text

    engine.deleteLater()
    QCoreApplication.processEvents()
