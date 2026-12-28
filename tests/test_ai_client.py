"""Tests OpenAI-compatible AI client: models, chat, 401, JSON hỏng, max_tokens fallback, streaming & usage."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from app.ai_client import AIClientError, OpenAICompatibleClient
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
