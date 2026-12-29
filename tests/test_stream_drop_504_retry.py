"""Lỗi gateway nội bộ: đứt stream (incomplete chunked read) + 504 -> tự thử lại nhẹ hơn, fallback non-streaming."""
from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from app.ai_client import OpenAICompatibleClient, _is_transient_ai_error, AIClientError


def _ok_json(content: str = "Nội dung OK") -> httpx.Response:
    return httpx.Response(200, json={
        "model": "qwen3.8-flash",
        "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    })


def _client(handler: Any) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        "https://gateway.corp.local/v1", "test-key",
        transport=httpx.MockTransport(handler), backoff_base=0.0,
        reasoning_effort="medium",
    )


def test_stream_drop_retries_then_fallback_non_stream() -> None:
    bodies: list[dict[str, Any]] = []
    retries: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        bodies.append(body)
        if body.get("stream"):
            raise httpx.RemoteProtocolError(
                "peer closed connection without sending complete message body (incomplete chunked read)",
                request=req,
            )
        return _ok_json("Fallback non-stream OK")

    res = asyncio.run(_client(handler).chat_completion(
        messages=[{"role": "user", "content": "soạn slide"}],
        model="qwen3.8-flash", max_tokens=16384, stream=True,
        on_retry=retries.append,
    ))
    assert res.content == "Fallback non-stream OK"
    assert res.used_streaming is False
    assert [bool(b.get("stream")) for b in bodies] == [True, True, False]
    # Mỗi lần thử lại nhẹ hơn: max_tokens giảm, reasoning hạ low
    assert bodies[0]["max_tokens"] == 16384
    assert bodies[1]["max_tokens"] == 8192
    assert bodies[2]["max_tokens"] == 4096
    assert bodies[1]["reasoning_effort"] == "low"
    assert res.retry_count == 2
    assert [r["reason"] for r in retries] == ["stream_interrupted", "stream_interrupted"]


def test_stream_504_then_success() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        bodies.append(body)
        if len(bodies) <= 2:
            return httpx.Response(504, json={"error": {"message": "gateway timeout"}})
        return _ok_json("Sau 504 OK")

    res = asyncio.run(_client(handler).chat_completion(
        messages=[{"role": "user", "content": "soạn slide"}],
        model="qwen3.8-flash", max_tokens=16384, stream=True,
    ))
    assert res.content == "Sau 504 OK"
    assert res.retry_count == 2
    assert any(r["reason"] == "gateway_504" for r in res.retry_log)


def test_non_stream_504_exhausts_inner_retry_then_reduced_retry() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(req.content.decode("utf-8")))
        if len(bodies) <= 3:  # lượt đầu + 2 retry nội bộ của _request_with_retry
            return httpx.Response(504, json={"error": {"message": "gateway timeout"}})
        return _ok_json("Non-stream sau 504 OK")

    res = asyncio.run(_client(handler).chat_completion(
        messages=[{"role": "user", "content": "soạn slide"}],
        model="qwen3.8-flash", max_tokens=16384, stream=False,
    ))
    assert res.content == "Non-stream sau 504 OK"
    assert bodies[-1]["max_tokens"] == 8192
    assert bodies[-1]["reasoning_effort"] == "low"


def test_transient_classification() -> None:
    assert _is_transient_ai_error(AIClientError(code="HTTP_504", status_code=504, message="x"))
    assert _is_transient_ai_error(AIClientError(code="STREAM_INTERRUPTED", message="incomplete chunked read"))
    assert not _is_transient_ai_error(AIClientError(code="HTTP_401", status_code=401, message="x"))
    assert not _is_transient_ai_error(AIClientError(code="HTTP_403", status_code=403, message="x"))
