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


def _assert_no_raw_html(err: AIClientError) -> None:
    """Đảm bảo không còn DOCTYPE hay thẻ HTML thô trong diagnostic, message, server_detail và attempts."""
    fields = [
        err.diagnostic,
        err.message,
        err.server_detail,
        *[str(a.get("detail") or "") for a in err.attempts],
    ]
    raw_markers = (
        "<!doctype",
        "doctype xhtml",
        "<html",
        "<head",
        "<meta",
        "<script",
        "<style",
        "<noscript",
        "<body",
        "<title>",
        "</html>",
    )
    for text in fields:
        lowered = text.lower()
        for marker in raw_markers:
            assert marker not in lowered, f"Phát hiện mã HTML thô '{marker}' trong: {text!r}"


def test_html_403_xhtml_firewall_block_page_diagnosis_and_scrub() -> None:
    """Case thực tế: /models trả HTML 403 DOCTYPE XHTML 1.0 Transitional từ tường lửa/proxy công ty."""
    api_key = "sk-corp-html403-secret-1122"
    proxy_pwd = "ProxyPassHtml403!99"
    proxy_url = f"http://corpuser:{proxy_pwd}@proxy.corp.local:8080"
    hdr_secret = "HdrSecretHtml403!88"
    long_filler = " ".join(["Corporate security enforcement notice."] * 20)

    xhtml_403 = f"""<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"
    "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
  <title>403 Forbidden &amp; Corporate Firewall</title>
  <style type="text/css">body {{ font-family: Arial; background: #fff; }}</style>
  <script type="text/javascript">var secretScriptMarker = "DO_NOT_SHOW_SCRIPT";</script>
  <noscript>DO_NOT_SHOW_NOSCRIPT</noscript>
</head>
<body>
  <h1>Access Denied</h1>
  <p>Your request was   blocked   by corporate firewall &amp; web policy.
     Leak test: {api_key} / {proxy_url} / {hdr_secret}. {long_filler}</p>
</body>
</html>"""

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            headers={
                "Content-Type": "text/html; charset=utf-8",
                "Server": "Corp-Proxy-WAF",
                "Set-Cookie": "corp_sid=COOKIE_SECRET_403; HttpOnly",
            },
            text=xhtml_403,
        )

    client = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        proxy_mode="manual",
        proxy_url=proxy_url,
        extra_headers={"X-Corp-Token": hdr_secret},
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )

    with pytest.raises(AIClientError) as exc_info:
        asyncio.run(client.list_models())

    err = exc_info.value
    assert err.code == "HTTP_403"
    assert err.status_code == 403
    assert err.html_category == "firewall_blocked"
    assert "tường lửa" in err.html_classification.lower() or "proxy" in err.html_classification.lower()
    assert err.content_type == "text/html; charset=utf-8"
    assert err.final_url == "https://ai-gateway.corp.local/v1/models"

    _assert_no_raw_html(err)
    assert "DO_NOT_SHOW_SCRIPT" not in err.diagnostic
    assert "DO_NOT_SHOW_NOSCRIPT" not in err.diagnostic
    assert "font-family" not in err.diagnostic

    # Có title & text chính đã giải mã entity (&amp; -> &), cắt gọn ~300 ký tự
    assert "403 Forbidden & Corporate Firewall" in err.diagnostic
    assert "Access Denied" in err.diagnostic
    assert "blocked by corporate firewall & web policy" in err.diagnostic
    assert "text/html; charset=utf-8" in err.diagnostic
    assert "https://ai-gateway.corp.local/v1/models" in err.diagnostic
    assert len(err.server_detail) < 500
    assert len(err.attempts) == 1
    assert "tường lửa" in err.attempts[0]["detail"].lower()

    # Hint tiếng Việt đầy đủ
    hint_low = err.hint.lower()
    assert "proxy" in hint_low
    assert "vpn" in hint_low
    assert "/v1" in err.hint
    assert "không nhập mật khẩu sso" in hint_low

    # Scrub tuyệt đối mọi secret
    dumped = json.dumps(err.to_dict(), ensure_ascii=False)
    for secret_val in (api_key, proxy_pwd, hdr_secret, "COOKIE_SECRET_403"):
        assert secret_val not in dumped


def test_html_200_sso_login_and_wrong_path_homepage() -> None:
    """HTTP 200 trả trang HTML đăng nhập SSO (a) và trang chủ sai đường dẫn (c)."""
    api_key = "sk-corp-sso200-secret-3344"

    sso_html = """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Company SSO - Sign In</title>
  <script>window.__sso = "hidden_js";</script>
</head>
<body>
  <h1>Đăng nhập SSO nội bộ</h1>
  <form action="/sso/authenticate" method="post">
    <input type="text" name="user" />
    <input type="password" name="pwd" />
    <p>Please sign in with your corporate account &amp; password.</p>
  </form>
</body>
</html>"""

    client_sso = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                headers={"Content-Type": "text/html; charset=utf-8"},
                text=sso_html,
            )
        ),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_sso:
        asyncio.run(client_sso.list_models())

    err_sso = exc_sso.value
    assert err_sso.code == "INVALID_JSON"
    assert err_sso.status_code == 200
    assert err_sso.html_category == "sso_login"
    assert "sso" in err_sso.html_classification.lower()
    assert err_sso.content_type == "text/html; charset=utf-8"
    assert err_sso.final_url == "https://ai-gateway.corp.local/v1/models"
    _assert_no_raw_html(err_sso)
    assert "hidden_js" not in err_sso.diagnostic
    assert "Company SSO - Sign In" in err_sso.diagnostic
    assert "Đăng nhập SSO nội bộ" in err_sso.diagnostic
    assert "text/html; charset=utf-8" in err_sso.diagnostic
    assert "sso" in err_sso.attempts[0]["detail"].lower()
    assert "không nhập mật khẩu sso" in err_sso.hint.lower()
    assert api_key not in json.dumps(err_sso.to_dict(), ensure_ascii=False)

    # HTTP 200 HTML trang chủ không dấu hiệu SSO/chặn -> phân loại sai đường dẫn gateway (c)
    home_html = """<!DOCTYPE html>
<html><head><title>Welcome - Internal AI Portal</title></head>
<body><h1>Trang chủ cổng AI</h1><p>Chào mừng bạn tới hệ thống nội bộ.</p></body></html>"""

    client_home = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                headers={"Content-Type": "text/html; charset=utf-8"},
                text=home_html,
            )
        ),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_home:
        asyncio.run(client_home.list_models())

    err_home = exc_home.value
    assert err_home.code == "INVALID_JSON"
    assert err_home.status_code == 200
    assert err_home.html_category == "wrong_path_homepage"
    assert "sai đường dẫn" in err_home.html_classification.lower()
    _assert_no_raw_html(err_home)
    assert "Welcome - Internal AI Portal" in err_home.diagnostic
    assert "Trang chủ cổng AI" in err_home.diagnostic


def test_redirect_302_to_login_no_follow_scrubs_location_and_no_key_leak() -> None:
    """302 Location tới trang login: KHÔNG follow (follow_redirects=False), không rò key/token query, phân loại SSO."""
    api_key = "sk-corp-redir-secret-5566"
    proxy_pwd = "ProxyRedirPwd!77"
    proxy_url = f"http://dev:{proxy_pwd}@proxy.corp.local:8080"
    hdr_secret = "RedirHdrSecret!66"
    query_token = "sso-ephemeral-token-9988"
    query_ticket = "ST-ticket-secret-4433"

    seen_requests: list[tuple[str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((str(request.url), {k.lower(): v for k, v in request.headers.items()}))
        return httpx.Response(
            302,
            headers={
                "Location": (
                    f"https://sso.corp.local/login?next=https://ai-gateway.corp.local/v1/models"
                    f"&token={query_token}&ticket={query_ticket}&api_key={api_key}"
                ),
                "Content-Type": "text/html; charset=utf-8",
                "Set-Cookie": "sso_state=SECRET_REDIR_COOKIE; Path=/",
            },
            text=(
                "<!DOCTYPE html><html><head><title>302 Found</title></head>"
                "<body><p>Redirecting to corporate login page.</p></body></html>"
            ),
        )

    client = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        proxy_mode="manual",
        proxy_url=proxy_url,
        extra_headers={"X-Corp-Auth": hdr_secret},
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )

    # Tường minh follow_redirects=False trên AsyncClient kwargs
    kwargs, _, _ = client.build_client_kwargs("https://ai-gateway.corp.local/v1/models")
    assert kwargs["follow_redirects"] is False

    with pytest.raises(AIClientError) as exc_info:
        asyncio.run(client.list_models())

    # Tuyệt đối chỉ gửi 1 request tới gateway gốc, KHÔNG tự follow sang sso.corp.local
    assert len(seen_requests) == 1
    assert seen_requests[0][0] == "https://ai-gateway.corp.local/v1/models"

    err = exc_info.value
    assert err.code == "HTTP_302"
    assert err.status_code == 302
    assert err.html_category == "sso_login"
    assert "sso" in err.html_classification.lower()
    assert err.final_url.startswith("https://sso.corp.local/login?")
    assert "https://sso.corp.local/login" in err.diagnostic
    assert "text/html; charset=utf-8" in err.diagnostic
    assert "302 Found" in err.diagnostic
    assert "Redirecting to corporate login page." in err.diagnostic
    assert "location" in err.response_headers
    assert "https://sso.corp.local/login" in err.response_headers["location"]
    assert "set-cookie" not in err.response_headers
    _assert_no_raw_html(err)

    dumped = json.dumps(err.to_dict(), ensure_ascii=False)
    for secret_val in (
        api_key,
        proxy_pwd,
        hdr_secret,
        query_token,
        query_ticket,
        "SECRET_REDIR_COOKIE",
    ):
        assert secret_val not in dumped


def test_html_407_proxy_auth_diagnosis_and_scrub() -> None:
    """HTTP 407 trả HTML yêu cầu xác thực proxy + header Proxy-Authenticate."""
    api_key = "sk-corp-407-secret-7788"
    proxy_pwd = "Proxy407Pwd!55"
    proxy_url = f"http://user:{proxy_pwd}@proxy.corp.local:3128"

    html_407 = f"""<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"
    "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html>
<head>
  <meta charset="utf-8" />
  <title>ERROR: Cache Access Denied</title>
  <style>h1 {{ color: red; }}</style>
</head>
<body>
  <h1>407 Proxy Authentication Required</h1>
  <p>You must authenticate with corporate proxy {proxy_url} before accessing this URL.</p>
</body>
</html>"""

    client = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        proxy_mode="manual",
        proxy_url=proxy_url,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                407,
                headers={
                    "Content-Type": "text/html; charset=utf-8",
                    "Proxy-Authenticate": 'Basic realm="CorpProxy"',
                },
                text=html_407,
            )
        ),
        backoff_base=0.0,
        env={},
    )

    with pytest.raises(AIClientError) as exc_info:
        asyncio.run(client.list_models())

    err = exc_info.value
    assert err.code == "PROXY_ERROR"
    assert err.status_code == 407
    assert err.html_category == "proxy_auth"
    assert "proxy yêu cầu xác thực" in err.html_classification.lower()
    assert err.content_type == "text/html; charset=utf-8"
    assert err.final_url == "https://ai-gateway.corp.local/v1/models"
    assert err.response_headers.get("proxy-authenticate") == 'Basic realm="CorpProxy"'
    _assert_no_raw_html(err)
    assert "ERROR: Cache Access Denied" in err.diagnostic
    assert "407 Proxy Authentication Required" in err.diagnostic
    assert "proxy yêu cầu xác thực" in err.attempts[0]["detail"].lower()

    dumped = json.dumps(err.to_dict(), ensure_ascii=False)
    for secret_val in (api_key, proxy_pwd):
        assert secret_val not in dumped


def test_chat_completion_and_streaming_html_and_redirect_responses() -> None:
    """Chat non-streaming và streaming trả HTML (403/200) hoặc 302 redirect đều parse sạch & phân loại đúng."""
    api_key = "sk-corp-chat-html-secret-9900"

    # 1. Non-streaming chat trả 403 HTML trang chặn
    chat_403_html = """<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"
    "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html><head><meta charset="utf-8"/><title>Gateway Access Blocked</title>
<script>alert("secret_chat_js");</script></head>
<body><h1>Forbidden</h1><p>Chat endpoint blocked by firewall policy.</p></body></html>"""

    client_chat = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                403,
                headers={"Content-Type": "text/html; charset=utf-8"},
                text=chat_403_html,
            )
        ),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_chat:
        asyncio.run(
            client_chat.chat_completion(
                messages=[{"role": "user", "content": "Phân tích OEE"}],
                model="qwen3.8-flash",
                stream=False,
            )
        )
    err_chat = exc_chat.value
    assert err_chat.code == "HTTP_403"
    assert err_chat.status_code == 403
    assert err_chat.html_category == "firewall_blocked"
    assert err_chat.content_type == "text/html; charset=utf-8"
    assert err_chat.final_url == "https://ai-gateway.corp.local/v1/chat/completions"
    _assert_no_raw_html(err_chat)
    assert "secret_chat_js" not in err_chat.diagnostic
    assert "Gateway Access Blocked" in err_chat.diagnostic
    assert "Chat endpoint blocked by firewall policy." in err_chat.diagnostic
    assert api_key not in json.dumps(err_chat.to_dict(), ensure_ascii=False)

    # 2. Streaming chat trả 200 HTML trang đăng nhập SSO (không bị nhầm sang EMPTY_CONTENT)
    stream_sso_html = """<!DOCTYPE html>
<html><head><title>Corp SAML SSO Login</title><style>div{display:none}</style></head>
<body><h2>Sign in required</h2><p>Vui lòng đăng nhập tài khoản SSO công ty.</p></body></html>"""

    client_stream = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                headers={"Content-Type": "text/html; charset=utf-8"},
                text=stream_sso_html,
            )
        ),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_stream:
        asyncio.run(
            client_stream.chat_completion(
                messages=[{"role": "user", "content": "Phân tích OEE"}],
                model="qwen3.8-flash",
                stream=True,
            )
        )
    err_stream = exc_stream.value
    assert err_stream.code == "INVALID_JSON"
    assert err_stream.status_code == 200
    assert err_stream.html_category == "sso_login"
    assert err_stream.content_type == "text/html; charset=utf-8"
    assert err_stream.final_url == "https://ai-gateway.corp.local/v1/chat/completions"
    _assert_no_raw_html(err_stream)
    assert "Corp SAML SSO Login" in err_stream.diagnostic
    assert "Vui lòng đăng nhập tài khoản SSO công ty." in err_stream.diagnostic
    assert api_key not in json.dumps(err_stream.to_dict(), ensure_ascii=False)

    # 3. Streaming chat trả 302 Location tới /oauth2/authorize kèm query token nhạy cảm
    stream_token = "stream-oauth-secret-12345"
    stream_calls: list[str] = []

    def stream_302_handler(request: httpx.Request) -> httpx.Response:
        stream_calls.append(str(request.url))
        return httpx.Response(
            302,
            headers={"Location": f"/oauth2/login?access_token={stream_token}&next=/v1/chat/completions"},
            text="",
        )

    client_stream_302 = OpenAICompatibleClient(
        base_url="https://ai-gateway.corp.local/v1",
        api_key=api_key,
        transport=httpx.MockTransport(stream_302_handler),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_s302:
        asyncio.run(
            client_stream_302.chat_completion(
                messages=[{"role": "user", "content": "hi"}],
                model="qwen3.8-flash",
                stream=True,
            )
        )
    assert len(stream_calls) == 1
    err_s302 = exc_s302.value
    assert err_s302.code == "HTTP_302"
    assert err_s302.html_category == "sso_login"
    assert err_s302.final_url.startswith("https://ai-gateway.corp.local/oauth2/login?")
    dumped_s302 = json.dumps(err_s302.to_dict(), ensure_ascii=False)
    assert stream_token not in dumped_s302
    assert api_key not in dumped_s302


def test_models_html_403_fallback_chat_ping_succeeds_and_keeps_model() -> None:
    """/models trả HTML 403 + chat ping JSON thành công -> test_connection & fetch_models ok, giữ model & resolved_base_url."""
    seen: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        seen.append((request.method, str(request.url), body))
        if request.url.path.endswith("/models"):
            return httpx.Response(
                403,
                headers={"Content-Type": "text/html; charset=utf-8"},
                text="<!DOCTYPE html><html><head><title>403 Forbidden</title></head><body>Blocked /models</body></html>",
            )
        if request.url.path == "/v1/chat/completions":
            assert body is not None
            assert body["model"] == "qwen3.8-flash"
            assert body["max_tokens"] <= 32
            assert body["messages"] == [{"role": "user", "content": "ping"}]
            assert "context_window" not in body
            return httpx.Response(
                200,
                json={"model": "qwen3.8-flash", "choices": [{"message": {"content": "pong"}}]},
            )
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    # 1. test_connection với model rỗng -> tự dùng mặc định qwen3.8-flash và lưu resolved_base_url (/v1)
    client = OpenAICompatibleClient(
        base_url="https://corp-gw.local",
        api_key="sk-corp-ping-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )
    res = asyncio.run(client.test_connection(model=""))
    assert res["ok"] is True
    assert res["models_fallback"] is True
    assert "/models không dùng được nhưng chat chạy" in res["message"]
    assert res["models"] == ["qwen3.8-flash"]
    assert res["selected_model"] == "qwen3.8-flash"
    assert res["resolved_base_url"] == "https://corp-gw.local/v1"
    assert client.resolved_base_url == "https://corp-gw.local/v1"

    # 2. Luồng Tải model (fetch_models_with_fallback) với model đang chọn -> không bị chặn, giữ model đang chọn
    client2 = OpenAICompatibleClient(
        base_url="https://corp-gw.local/v1",
        api_key="sk-corp-ping-1234",
        transport=httpx.MockTransport(
            lambda req: (
                httpx.Response(
                    403,
                    headers={"Content-Type": "text/html"},
                    text="<html><title>403 Forbidden</title><body>No list models</body></html>",
                )
                if req.url.path.endswith("/models")
                else httpx.Response(
                    200,
                    json={"model": "corp-qwen-250k", "choices": [{"message": {"content": "ok"}}]},
                )
            )
        ),
        backoff_base=0.0,
        env={},
    )
    fm_res = asyncio.run(client2.fetch_models_with_fallback(model="corp-qwen-250k"))
    assert fm_res["ok"] is True
    assert fm_res["models_fallback"] is True
    assert "/models không dùng được nhưng chat chạy" in fm_res["message"]
    assert fm_res["models"] == ["corp-qwen-250k"]
    assert fm_res["resolved_base_url"] == "https://corp-gw.local/v1"


def test_models_404_and_redirect_fallback_chat_ping_succeeds() -> None:
    """/models trả 404 hoặc 302 redirect nhưng chat ping thành công -> test_connection ok."""
    for status_code, extra_headers in (
        (404, {"Content-Type": "application/json"}),
        (302, {"Location": "https://sso.corp.local/login", "Content-Type": "text/html"}),
    ):
        def _make_handler(code: int, hdrs: dict[str, str]):
            def handler(request: httpx.Request) -> httpx.Response:
                if request.url.path.endswith("/models"):
                    return httpx.Response(code, headers=hdrs, text='{"error":{"message":"Not Found"}}' if code == 404 else "<html>Redirect</html>")
                if request.url.path.endswith("/chat/completions"):
                    body = json.loads(request.content.decode("utf-8"))
                    assert body["model"] == "my-internal-model"
                    return httpx.Response(
                        200,
                        json={"model": "my-internal-model", "choices": [{"message": {"content": "pong"}}]},
                    )
                return httpx.Response(404)
            return handler

        client = OpenAICompatibleClient(
            base_url="https://corp-gw.local/v1",
            api_key="sk-corp-404-1234",
            transport=httpx.MockTransport(_make_handler(status_code, extra_headers)),
            backoff_base=0.0,
            env={},
        )
        res = asyncio.run(client.test_connection(model="my-internal-model"))
        assert res["ok"] is True
        assert res["models_fallback"] is True
        assert "/models không dùng được nhưng chat chạy" in res["message"]
        assert res["models"] == ["my-internal-model"]
        assert res["resolved_base_url"] == "https://corp-gw.local/v1"


def test_models_and_chat_ping_both_fail_reports_combined_diagnostics() -> None:
    """Cả /models (HTML 403) lẫn chat ping (HTTP 403/500) đều lỗi -> báo lỗi kèm chẩn đoán cả hai và scrub secret."""
    secret = "sk-both-fail-secret-4242"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                403,
                headers={"Content-Type": "text/html; charset=utf-8", "Server": "Corp-WAF"},
                text=f"<!DOCTYPE html><html><head><title>403 Blocked</title></head><body>Models blocked {secret}</body></html>",
            )
        return httpx.Response(
            403,
            headers={"Content-Type": "application/json", "X-Request-Id": "req-chat-fail-99"},
            json={"error": {"code": "CHAT_DENIED", "message": f"Chat forbidden for {secret}"}},
        )

    client = OpenAICompatibleClient(
        base_url="https://corp-gw.local/v1",
        api_key=secret,
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_info:
        asyncio.run(client.test_connection(model="qwen3.8-flash"))

    err = exc_info.value
    assert err.status_code == 403
    assert "/models" in err.diagnostic
    assert "/chat/completions" in err.diagnostic
    assert "403 Blocked" in err.diagnostic
    assert "CHAT_DENIED" in err.diagnostic
    assert "req-chat-fail-99" in err.diagnostic
    assert len(err.attempts) >= 2
    assert any(a["url"].endswith("/models") for a in err.attempts)
    assert any(a["url"].endswith("/chat/completions") for a in err.attempts)
    dumped = json.dumps(err.to_dict(), ensure_ascii=False)
    assert secret not in dumped


def test_reasoning_effort_payload_and_400_retry_fallback_non_stream_and_stream() -> None:
    """Gửi reasoning_effort (mặc định medium), không gửi context_window; provider 400 từ chối -> bỏ và retry đúng 1 lần."""
    # 1. Non-stream: gửi reasoning_effort='medium' thành công ngay, không gửi context_window
    ok_bodies: list[dict[str, Any]] = []

    def handler_ok(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        ok_bodies.append(body)
        return httpx.Response(
            200,
            json={"model": body["model"], "choices": [{"message": {"content": "OK reasoning"}}]},
        )

    client_ok = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-re-1234",
        context_window=250000,
        reasoning_effort="medium",
        transport=httpx.MockTransport(handler_ok),
        backoff_base=0.0,
        env={},
    )
    assert client_ok.context_window == 250000
    assert client_ok.reasoning_effort == "medium"
    res_ok = asyncio.run(
        client_ok.chat_completion(
            messages=[{"role": "user", "content": "hello"}],
            model="qwen3.8-flash",
        )
    )
    assert len(ok_bodies) == 1
    assert ok_bodies[0]["reasoning_effort"] == "medium"
    assert "context_window" not in ok_bodies[0]
    assert res_ok.reasoning_effort_fallback is False

    # 2. Non-stream: provider 400 từ chối reasoning_effort -> retry 1 lần không có reasoning_effort thành công
    retry_bodies: list[dict[str, Any]] = []

    def handler_reject_re(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        retry_bodies.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(
                400,
                json={"error": {"message": "Unsupported parameter: 'reasoning_effort' is not supported by this model"}},
            )
        return httpx.Response(
            200,
            json={"model": body["model"], "choices": [{"message": {"content": "OK without reasoning_effort"}}]},
        )

    client_fb = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-re-1234",
        reasoning_effort="medium",
        transport=httpx.MockTransport(handler_reject_re),
        backoff_base=0.0,
        env={},
    )
    res_fb = asyncio.run(
        client_fb.chat_completion(
            messages=[{"role": "user", "content": "hello"}],
            model="qwen3.8-flash",
        )
    )
    assert len(retry_bodies) == 2
    assert retry_bodies[0].get("reasoning_effort") == "medium"
    assert "reasoning_effort" not in retry_bodies[1]
    assert res_fb.content == "OK without reasoning_effort"
    assert res_fb.reasoning_effort_fallback is True
    assert client_fb.last_reasoning_effort_fallback is True

    # 3. Stream: gửi reasoning_effort='high', provider 422 từ chối -> retry 1 lần không có reasoning_effort thành công
    stream_bodies: list[dict[str, Any]] = []

    def handler_stream_reject_re(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        stream_bodies.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(
                422,
                json={"error": {"message": "Extra inputs are not permitted: reasoning_effort"}},
            )
        sse_body = (
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"Stream OK"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=sse_body, headers={"content-type": "text/event-stream"})

    client_stream = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-re-1234",
        reasoning_effort="high",
        transport=httpx.MockTransport(handler_stream_reject_re),
        backoff_base=0.0,
        env={},
    )
    res_s = asyncio.run(
        client_stream.chat_completion(
            messages=[{"role": "user", "content": "stream"}],
            model="qwen3.8-flash",
            stream=True,
        )
    )
    assert len(stream_bodies) == 2
    assert stream_bodies[0].get("reasoning_effort") == "high"
    assert "reasoning_effort" not in stream_bodies[1]
    assert "context_window" not in stream_bodies[0]
    assert res_s.content == "Stream OK"
    assert res_s.reasoning_effort_fallback is True


def test_cline_compatible_headers_no_default_extra_headers_and_context_warning() -> None:
    """So khớp Cline/OpenAI SDK: UA chuẩn python-httpx (không UA riêng dễ bị WAF chặn), không gửi header phụ mặc định."""
    assert USER_AGENT.startswith("python-httpx/")
    assert "IndustrialReportStudio" not in USER_AGENT

    seen_headers: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append({k.lower(): v for k, v in request.headers.items()})
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "qwen3.8-flash"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient(
        base_url="https://corp-gw.local/v1",
        api_key="sk-cline-align-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )
    asyncio.run(client.list_models())
    asyncio.run(client.chat_completion(messages=[{"role": "user", "content": "hi"}], model="qwen3.8-flash"))

    assert len(seen_headers) == 2
    for hdrs in seen_headers:
        assert hdrs["user-agent"] == USER_AGENT
        assert hdrs["accept"] == "application/json"
        assert hdrs["authorization"] == "Bearer sk-cline-align-1234"
        # Không tự gửi X-Stainless-* hay header phụ mặc định
        assert not any(k.startswith("x-stainless") for k in hdrs)
        assert "http-referer" not in hdrs
        assert "x-title" not in hdrs

    # Context window làm ngưỡng cảnh báo trong estimate_run_tokens
    from app.token_budget import estimate_run_tokens

    big_text = "OEE line A đạt 84.2% tuần 46. " * 2500
    est = estimate_run_tokens(free_text=big_text, context_window=4096)
    assert est["context_window"] == 4096
    assert est["exceeds_context_window"] is True
    assert any("Context Window" in w for w in est["warnings"])


def test_bridge_and_qml_models_403_chat_ping_fallback_and_context_reasoning_ui(tmp_path: Path, monkeypatch) -> None:
    """Bridge + QML: /models HTML 403 + chat ok không chặn dùng app; lưu resolved_base_url, context_window, reasoning_effort."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"

    cfg_dir = tmp_path / "irs_bridge_fallback"
    cfg_path = cfg_dir / "config.json"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_path))
    monkeypatch.delenv("IRS_API_KEY", raising=False)

    from PySide6.QtCore import QCoreApplication, QObject
    from PySide6.QtGui import QGuiApplication

    from app.ui.bridge import StudioBridge
    from app.ui.desktop import create_desktop_engine

    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(
                403,
                headers={"Content-Type": "text/html; charset=utf-8"},
                text="<html><head><title>403 Forbidden</title></head><body>Models endpoint disabled</body></html>",
            )
        if req.url.path == "/v1/chat/completions":
            body = json.loads(req.content.decode("utf-8"))
            assert body.get("reasoning_effort") == "high"
            assert "context_window" not in body
            return httpx.Response(
                200,
                json={"model": body["model"], "choices": [{"message": {"content": "pong"}}]},
            )
        return httpx.Response(404)

    bridge.set_mock_transport(httpx.MockTransport(handler))
    bridge.fetchModelsWithConfig(
        json.dumps(
            {
                "base_url": "https://corp-gw.local",
                "api_key": "sk-bridge-fallback-9999",
                "model": "",
                "context_window": 180000,
                "reasoning_effort": "high",
            }
        )
    )
    deadline = time.time() + 5.0
    while bridge.isApiBusy and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    assert bridge.apiDiagnostic == ""
    assert "/models không dùng được nhưng chat chạy" in bridge.statusMessage
    assert "qwen3.8-flash" in bridge.availableModels
    reloaded = load_config(cfg_path)
    assert reloaded.base_url == "https://corp-gw.local/v1"
    assert reloaded.model == "qwen3.8-flash"
    assert reloaded.context_window == 180000
    assert reloaded.reasoning_effort == "high"

    # Kiểm tra QML SettingsDrawer hiện đúng 2 control mới
    engine, _ = create_desktop_engine(bridge=bridge)
    root = engine.rootObjects()[0]
    drawer = root.findChild(QObject, "settingsDrawer")
    assert drawer is not None
    drawer.open()
    drawer.setProperty("activeSection", 2)
    QCoreApplication.processEvents()

    cw_field = drawer.findChild(QObject, "apiContextWindowField")
    re_seg = drawer.findChild(QObject, "apiReasoningEffortSegmented")
    assert cw_field is not None
    assert re_seg is not None
    assert cw_field.property("text") == "180000"
    assert drawer.property("reasoningEffortSelected") == "high"

    engine.deleteLater()
    QCoreApplication.processEvents()
