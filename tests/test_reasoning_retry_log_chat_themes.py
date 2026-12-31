"""Tests toàn diện cho mục 1–4: ngân sách reasoning & auto-retry, Nhật ký AI, Chat AI streaming, và 6 theme doanh nghiệp WCAG."""

from __future__ import annotations

import ast
import asyncio
import io
import json
import os
import stat
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from PySide6.QtCore import QCoreApplication, QObject
from PySide6.QtGui import QGuiApplication

from app.ai_client import AIClientError, OpenAICompatibleClient
from app.ai_log import AIActivityLogger, FEATURE_LABELS, get_ai_logger
from app.config import DEFAULT_MAX_TOKENS, save_config
from app.design_system import contrast_ratio, ensure_theme_wcag_contrast
from app.pipeline import PipelineParseError, run_pipeline
from app.pptx_export import export_pptx_bytes
from app.style_reference import create_theme_from_pptx, extract_pptx_theme_details
from app.templates import DEFAULT_THEME_ID, THEME_PRESETS, _THEME_ALIASES, build_demo_slide_plan, resolve_theme
from app.token_budget import BudgetConfig, compute_artifact_max_tokens
from app.translate import translate_pptx_deck
from app.ui.bridge import StudioBridge
from app.ui.desktop import create_desktop_engine


# ==================== MỤC 1: NGÂN SÁCH TOKEN, REASONING & AUTO-RETRY ====================


def test_artifact_max_tokens_reasoning_headroom_and_user_cap() -> None:
    """Kiểm tra ngân sách token đủ lớn cho mọi tác vụ + dự phòng reasoning, vẫn tôn trọng trần user."""
    assert DEFAULT_MAX_TOKENS >= 8192
    assert BudgetConfig().max_output_tokens >= 8192

    for art in ("outline", "content", "design", "translate", "style", "theme", "qc", "chat"):
        tok_med = compute_artifact_max_tokens(art, count=6, user_cap=16384, reasoning_effort="medium")
        tok_low = compute_artifact_max_tokens(art, count=6, user_cap=16384, reasoning_effort="low")
        tok_high = compute_artifact_max_tokens(art, count=6, user_cap=16384, reasoning_effort="high")
        tok_none = compute_artifact_max_tokens(art, count=6, user_cap=16384, reasoning_effort="")
        assert tok_med >= 3000, f"Artifact {art} quá nhỏ cho model reasoning: {tok_med}"
        assert tok_none < tok_low < tok_med < tok_high

    # Vẫn tôn trọng trần người dùng đặt
    assert compute_artifact_max_tokens("design", count=10, user_cap=2048, reasoning_effort="high") == 2048
    assert compute_artifact_max_tokens("outline", count=8, user_cap=4096, reasoning_effort="medium") == 4096


def test_empty_content_only_reasoning_content_retries_and_recovers() -> None:
    """Content rỗng + chỉ có reasoning_content + finish_reason=length -> KHÔNG dùng reasoning làm JSON, tự retry x2 & hạ effort=low."""
    seen_bodies: list[dict[str, Any]] = []
    retry_events: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        seen_bodies.append(body)
        if len(seen_bodies) == 1:
            return httpx.Response(
                200,
                json={
                    "model": "qwen3.8-flash",
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "reasoning_content": '{"fake_json_in_reasoning": true} phân tích dài hết token...',
                            },
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 500,
                        "completion_tokens": 2048,
                        "total_tokens": 2548,
                        "completion_tokens_details": {"reasoning_tokens": 2048},
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": '{"ok": true, "slides": []}',
                            "reasoning_content": "suy luận ngắn",
                        },
                    }
                ],
                "usage": {
                    "prompt_tokens": 500,
                    "completion_tokens": 320,
                    "total_tokens": 820,
                    "completion_tokens_details": {"reasoning_tokens": 180},
                },
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-reasoning-test-1234",
        reasoning_effort="medium",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )
    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "Trả về JSON"}],
            model="qwen3.8-flash",
            max_tokens=2048,
            response_format={"type": "json_object"},
            on_retry=retry_events.append,
        )
    )
    assert len(seen_bodies) == 2
    assert seen_bodies[0]["max_tokens"] == 2048
    assert seen_bodies[0]["reasoning_effort"] == "medium"
    assert seen_bodies[1]["max_tokens"] == 4096  # x2
    assert seen_bodies[1]["reasoning_effort"] == "low"  # hạ effort
    assert res.content == '{"ok": true, "slides": []}'
    assert "fake_json_in_reasoning" not in res.content
    assert res.retry_count == 1
    assert len(retry_events) == 1
    assert retry_events[0]["reason"] == "reasoning_exhausted"
    assert res.usage["reasoning_tokens"] == 2228  # tổng mọi lượt thử (2048 + 180), không chỉ lượt cuối


def test_finish_reason_length_recovers_on_second_retry_x4_tokens() -> None:
    """finish_reason=length 2 lần liên tiếp -> tăng max_tokens x2 rồi x4 (có trần) -> thành công ở lần thứ 3."""
    seen_max: list[int] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        seen_max.append(int(body["max_tokens"]))
        if len(seen_max) < 3:
            return httpx.Response(
                200,
                json={
                    "model": "qwen3.8-flash",
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {"content": '{"partial": '},
                        }
                    ],
                    "usage": {"prompt_tokens": 300, "completion_tokens": body["max_tokens"], "total_tokens": 300 + body["max_tokens"]},
                },
            )
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"partial": "complete"}'},
                    }
                ],
                "usage": {"prompt_tokens": 300, "completion_tokens": 650, "total_tokens": 950},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-retry-x4-1234",
        reasoning_effort="high",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
        env={},
    )
    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "JSON"}],
            model="qwen3.8-flash",
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
    )
    assert seen_max == [1024, 2048, 4096]
    assert res.retry_count == 2
    assert json.loads(res.content) == {"partial": "complete"}


def test_empty_content_failure_causes_and_token_reporting() -> None:
    """Kiểm tra thông báo lỗi cuối rõ nguyên nhân + số token đã dùng cho: reasoning cạn token, content_filter, rỗng thuần."""
    # 1. Cạn token do reasoning cả 3 lần
    calls_r = {"n": 0}

    def handler_reasoning(_req: httpx.Request) -> httpx.Response:
        calls_r["n"] += 1
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "thinking..."}}],
                "usage": {
                    "prompt_tokens": 410,
                    "completion_tokens": 1024,
                    "total_tokens": 1434,
                    "completion_tokens_details": {"reasoning_tokens": 1024},
                },
            },
        )

    c_r = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-fail-r-1234",
        transport=httpx.MockTransport(handler_reasoning),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_r:
        asyncio.run(c_r.chat_completion(messages=[{"role": "user", "content": "hi"}], model="qwen3.8-flash", max_tokens=1024))
    assert calls_r["n"] == 3  # 1 gốc + 2 retry
    assert exc_r.value.code == "EMPTY_CONTENT"
    assert "suy luận (reasoning)" in exc_r.value.message
    assert "3,072" in exc_r.value.message  # tổng token suy luận mọi lượt thử
    assert "1,230" in exc_r.value.message  # tổng token vào mọi lượt thử (410 x 3)

    # 2. Bộ lọc nội dung -> dừng ngay (không retry vô ích) và báo rõ bộ lọc
    calls_f = {"n": 0}

    def handler_filter(_req: httpx.Request) -> httpx.Response:
        calls_f["n"] += 1
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [{"finish_reason": "content_filter", "message": {"content": ""}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 0, "total_tokens": 120},
            },
        )

    c_f = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-fail-f-1234",
        transport=httpx.MockTransport(handler_filter),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_f:
        asyncio.run(c_f.chat_completion(messages=[{"role": "user", "content": "hi"}], model="qwen3.8-flash"))
    assert calls_f["n"] == 1
    assert exc_f.value.code == "CONTENT_FILTERED"
    assert "bộ lọc" in exc_f.value.message.lower()
    assert "120" in exc_f.value.message

    # 3. Trả content rỗng với finish_reason=stop -> retry đủ 2 lần rồi báo rõ
    calls_e = {"n": 0}

    def handler_empty(_req: httpx.Request) -> httpx.Response:
        calls_e["n"] += 1
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [{"finish_reason": "stop", "message": {"content": "   "}}],
                "usage": {"prompt_tokens": 88, "completion_tokens": 2, "total_tokens": 90},
            },
        )

    c_e = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-fail-e-1234",
        transport=httpx.MockTransport(handler_empty),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_e:
        asyncio.run(c_e.chat_completion(messages=[{"role": "user", "content": "hi"}], model="qwen3.8-flash"))
    assert calls_e["n"] == 3
    assert exc_e.value.code == "EMPTY_CONTENT"
    assert "finish_reason=stop" in exc_e.value.message
    assert "264" in exc_e.value.message  # tổng token vào mọi lượt thử (88 x 3)


def test_streaming_reasoning_only_retry_and_empty_stream() -> None:
    """Streaming: chỉ delta.reasoning_content + length -> tự retry rồi stream đúng delta.content; stream rỗng báo lỗi rõ."""
    attempt_n = {"n": 0}
    got_content_chunks: list[str] = []
    got_reasoning_chunks: list[str] = []

    def handler_stream_recover(req: httpx.Request) -> httpx.Response:
        attempt_n["n"] += 1
        body = json.loads(req.content.decode("utf-8"))
        if attempt_n["n"] == 1:
            sse = (
                'data: {"model":"qwen3.8-flash","choices":[{"delta":{"reasoning_content":"Bước suy nghĩ 1..."}}]}\n\n'
                'data: {"model":"qwen3.8-flash","choices":[{"delta":{},"finish_reason":"length"}],"usage":{"prompt_tokens":150,"completion_tokens":512,"total_tokens":662,"completion_tokens_details":{"reasoning_tokens":512}}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=sse)

        assert body["max_tokens"] > 512
        assert body["reasoning_effort"] == "low"
        sse = (
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"reasoning_content":"Ngắn gọn"}}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"Xin chào "}}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"nhà máy!"},"finish_reason":"stop"}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[],"usage":{"prompt_tokens":150,"completion_tokens":45,"total_tokens":195,"completion_tokens_details":{"reasoning_tokens":20}}}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=sse)

    client = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-stream-test-1234",
        reasoning_effort="medium",
        transport=httpx.MockTransport(handler_stream_recover),
        backoff_base=0.0,
        env={},
    )
    res = asyncio.run(
        client.chat_completion(
            messages=[{"role": "user", "content": "Chào"}],
            model="qwen3.8-flash",
            max_tokens=512,
            stream=True,
            on_chunk=got_content_chunks.append,
            on_reasoning_chunk=got_reasoning_chunks.append,
        )
    )
    assert attempt_n["n"] == 2
    assert res.content == "Xin chào nhà máy!"
    assert "".join(got_content_chunks) == "Xin chào nhà máy!"
    assert len(got_reasoning_chunks) >= 2
    assert res.usage["reasoning_tokens"] == 532  # tổng mọi lượt thử (512 + 20)
    assert res.retry_count == 1

    # Stream hoàn toàn rỗng cả 3 lần -> báo lỗi rõ ràng
    c_empty_stream = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-stream-empty-1234",
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(
                200,
                headers={"Content-Type": "text/event-stream"},
                text='data: {"model":"qwen3.8-flash","choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n',
            )
        ),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(AIClientError) as exc_es:
        asyncio.run(
            c_empty_stream.chat_completion(
                messages=[{"role": "user", "content": "test"}],
                model="qwen3.8-flash",
                stream=True,
            )
        )
    assert exc_es.value.code == "EMPTY_CONTENT"
    assert "streaming" in exc_es.value.message.lower()


def test_all_ai_flows_recover_from_reasoning_empty_and_broken_json(tmp_path: Path, monkeypatch) -> None:
    """Kiểm chứng Tạo từ mô tả, Dịch, Theme từ PPTX có prompt, và chat ping đều tự phục hồi sau lượt reasoning rỗng; JSON hỏng báo rõ."""
    monkeypatch.setenv("IRS_AI_LOG_PATH", str(tmp_path / "all_flows.jsonl"))
    counts = {"designer": 0, "translate": 0, "theme": 0, "ping": 0}

    def multi_handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(403, headers={"Content-Type": "text/html"}, text="<html><title>403</title></html>")
        body = json.loads(req.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"] if body["messages"] else ""
        usr_msg = body["messages"][-1]["content"] if body["messages"] else ""

        if usr_msg == "ping":
            counts["ping"] += 1
            if counts["ping"] == 1:
                return httpx.Response(
                    200,
                    json={
                        "model": "qwen3.8-flash",
                        "choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "thinking ping"}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 32, "total_tokens": 42, "completion_tokens_details": {"reasoning_tokens": 32}},
                    },
                )
            return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "stop", "message": {"content": "pong"}}]})

        if "Skill 04" in sys_msg:
            counts["designer"] += 1
            if counts["designer"] == 1:
                return httpx.Response(
                    200,
                    json={
                        "model": "qwen3.8-flash",
                        "choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "Lên khung JSON..."}}],
                        "usage": {"prompt_tokens": 400, "completion_tokens": 4000, "total_tokens": 4400, "completion_tokens_details": {"reasoning_tokens": 4000}},
                    },
                )
            plan = {
                "title": "Báo cáo OEE từ mô tả",
                "slides": [
                    {"layout": "cover", "title": "Báo cáo OEE", "bullets": ["[GIẢ ĐỊNH] Q4/2026"], "notes": "Mở đầu", "source": "Mô tả"},
                    {"layout": "conclusion", "title": "Kết luận", "conclusion": "Đạt mục tiêu 82%.", "bullets": ["Hành động 1"], "notes": "Chốt", "source": "Mô tả"},
                ],
            }
            return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(plan, ensure_ascii=False)}}], "usage": {"prompt_tokens": 400, "completion_tokens": 300, "total_tokens": 700}})

        if "dịch thuật kỹ thuật" in sys_msg.lower():
            counts["translate"] += 1
            if counts["translate"] == 1:
                return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "dịch thử..."}}]})
            # Trả bản dịch khớp id đầu tiên
            return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"translations": {"s0_sh0_p0": "Translated Slide"}})}}]})

        if "hệ thống theme" in sys_msg.lower():
            counts["theme"] += 1
            if counts["theme"] == 1:
                return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "chọn màu..."}}]})
            return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"accent_color": "#1D4ED8", "notes": "OK"})}}]})

        return httpx.Response(200, json={"model": "qwen3.8-flash", "choices": [{"finish_reason": "stop", "message": {"content": "## Dàn ý\n- Slide 1: Cover\n- Slide 2: Kết luận"}}], "usage": {"prompt_tokens": 200, "completion_tokens": 120, "total_tokens": 320}})

    client = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-allflows-secret-1234",
        reasoning_effort="medium",
        transport=httpx.MockTransport(multi_handler),
        backoff_base=0.0,
        env={},
    )

    # 1. Tạo từ mô tả (Designer phục hồi từ reasoning empty!)
    res_pipe = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            mode="create_from_text",
            optimization_mode="economy",
            title="Báo cáo OEE Xưởng A",
            objective="Phân tích OEE quý 4",
            slide_count=4,
        )
    )
    assert res_pipe["ok"] is True
    assert counts["designer"] == 2
    assert len(res_pipe["slide_plan"]["slides"]) == 2

    # 2. Dịch PPTX trong RAM (0 file .pptx trên đĩa!)
    sample_pptx = export_pptx_bytes(build_demo_slide_plan(template_id="production", slide_count=2))
    res_tr = asyncio.run(
        translate_pptx_deck(
            pptx_bytes=sample_pptx,
            filename="in_memory.pptx",
            client=client,
            model="qwen3.8-flash",
            target_lang="en",
            use_cache=False,
        )
    )
    assert res_tr["ok"] is True
    assert counts["translate"] >= 2

    # 3. Theme từ PPTX có prompt
    res_th = asyncio.run(
        create_theme_from_pptx(
            pptx_bytes=sample_pptx,
            filename="in_memory.pptx",
            user_prompt="Đổi accent xanh lam",
            client=client,
            model="qwen3.8-flash",
            use_cache=False,
        )
    )
    assert res_th["ai_refined"] is True
    assert counts["theme"] == 2

    # 4. Chat ping fallback (model reasoning hết 32 token lượt đầu -> tự tăng token & ok!)
    res_ping = asyncio.run(client.test_connection(model="qwen3.8-flash"))
    assert res_ping["ok"] is True
    assert counts["ping"] == 2

    # 5. JSON hỏng từ Designer -> ném PipelineParseError rõ ràng
    bad_json_client = OpenAICompatibleClient(
        base_url="https://gw.corp.local/v1",
        api_key="sk-badjson-1234",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "model": "qwen3.8-flash",
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "content": "{not valid json!!!"
                                if "Skill 04" in json.loads(req.content.decode("utf-8"))["messages"][0]["content"]
                                else "Dàn ý OK"
                            },
                        }
                    ],
                },
            )
        ),
        backoff_base=0.0,
        env={},
    )
    with pytest.raises(PipelineParseError) as exc_pj:
        asyncio.run(
            run_pipeline(
                client=bad_json_client,
                model="qwen3.8-flash",
                mode="create_from_text",
                optimization_mode="economy",
                objective="Test JSON hỏng",
            )
        )
    assert exc_pj.value.step == "designer"


# ==================== MỤC 2: NHẬT KÝ AI (PERSIST, SCRUB, FILTER, ROTATE) ====================


def test_ai_activity_logger_persistence_scrubbing_filtering_and_rotation(tmp_path: Path) -> None:
    """Kiểm tra lưu .jsonl an toàn chmod 600, scrub sạch bí mật, đọc lại sau restart, lọc theo chức năng, rotate & xóa."""
    log_file = tmp_path / "ai_activity.jsonl"
    logger = AIActivityLogger(log_path=log_file, max_entries=25, max_bytes=10_000)

    api_key = "sk-super-secret-log-99887766"
    proxy_pwd = "CorpProxyPass!42"
    proxy_url = f"http://emp:{proxy_pwd}@proxy.corp.local:8080"
    hdr_val = "TenantSecretToken7788"

    logger.record(
        feature="create_from_text",
        step="designer",
        model="qwen3.8-flash",
        status="ok",
        prompt_tokens=1200,
        completion_tokens=850,
        reasoning_tokens=300,
        duration_ms=1450,
        summary="Tạo 8 slide thành công.",
    )
    logger.record(
        feature="chat",
        step="chat_stream",
        model="qwen3.8-flash",
        status="error",
        error_code="HTTP_403",
        duration_ms=210,
        summary=f"Denied key={api_key}, proxy={proxy_url}, hdr={hdr_val}, bearer Bearer abcdefgh12345678",
        api_key=api_key,
        proxy_url=proxy_url,
        extra_headers={"X-Tenant": hdr_val},
    )

    assert log_file.exists()
    if os.name != "nt":
        assert stat.S_IMODE(log_file.stat().st_mode) == 0o600

    raw_disk = log_file.read_text(encoding="utf-8")
    for secret_str in (api_key, proxy_pwd, hdr_val, "abcdefgh12345678"):
        assert secret_str not in raw_disk

    # Giả lập mở lại app: khởi tạo logger mới đọc đúng dữ liệu cũ
    reloaded = AIActivityLogger(log_path=log_file)
    all_items = reloaded.list_entries(limit=50)
    assert len(all_items) == 2
    assert all_items[0]["feature"] == "chat"
    assert all_items[0]["feature_label"] == FEATURE_LABELS["chat"]
    assert all_items[1]["feature"] == "create_from_text"
    assert all_items[1]["reasoning_tokens"] == 300

    # Lọc theo chức năng
    chat_only = reloaded.list_entries(feature="chat")
    assert len(chat_only) == 1
    assert chat_only[0]["status"] == "error"

    # Kiểm tra rotate khi vượt dung lượng/số dòng
    for idx in range(45):
        logger.record(
            feature="connection",
            step=f"ping_{idx}",
            model="qwen3.8-flash",
            status="ok",
            summary=f"Ping #{idx} " + ("x" * 160),
        )
    assert log_file.stat().st_size <= 10_500
    assert len(logger.list_entries(limit=100)) <= 25

    # Xóa log
    logger.clear()
    assert logger.list_entries() == []


# ==================== MỤC 3: CHAT AI STREAMING + QML PANELS ====================


def test_chat_ai_streaming_history_error_scrubbing_and_qml(tmp_path: Path, monkeypatch) -> None:
    """Chat AI gửi qua đúng Base URL/model/key, stream từng phần, hiện token/thời lượng, scrub lỗi, ghi vào Nhật ký AI, QML mount sạch."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"

    cfg_dir = tmp_path / "chat_cfg"
    cfg_path = cfg_dir / "config.json"
    log_path = cfg_dir / "ai_activity.jsonl"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_path))
    monkeypatch.setenv("IRS_AI_LOG_PATH", str(log_path))

    secret_key = "sk-chat-secret-55667788"
    save_config(
        base_url="https://internal-gw.corp.local/v1",
        api_key=secret_key,
        model="qwen3.8-flash",
        reasoning_effort="medium",
        config_path=cfg_path,
    )

    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()
    bridge.clearAiLog()

    seen_urls: list[str] = []

    def chat_handler(req: httpx.Request) -> httpx.Response:
        seen_urls.append(str(req.url))
        body = json.loads(req.content.decode("utf-8"))
        user_txt = body["messages"][-1]["content"]
        if "trigger-error" in user_txt:
            return httpx.Response(
                403,
                json={"error": {"message": f"Blocked key {secret_key} on gateway"}},
            )
        sse = (
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"reasoning_content":"Đang suy luận..."}}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"OEE = A × P × Q. "}}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[{"delta":{"content":"Mục tiêu ≥ 82%."},"finish_reason":"stop"}]}\n\n'
            'data: {"model":"qwen3.8-flash","choices":[],"usage":{"prompt_tokens":95,"completion_tokens":42,"total_tokens":137,"completion_tokens_details":{"reasoning_tokens":18}}}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=sse)

    bridge.set_mock_transport(httpx.MockTransport(chat_handler))
    bridge.sendChatMessage("Giải thích ngắn công thức OEE")

    deadline = time.time() + 5.0
    while bridge.isChatStreaming and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    assert seen_urls == ["https://internal-gw.corp.local/v1/chat/completions"]
    assert len(bridge.chatMessages) == 2
    assert bridge.chatMessages[0]["role"] == "user"
    assert bridge.chatMessages[1]["role"] == "assistant"
    assert "OEE = A × P × Q." in bridge.chatMessages[1]["content"]
    assert bridge.chatMessages[1]["prompt_tokens"] == 95
    assert bridge.chatMessages[1]["completion_tokens"] == 42
    assert bridge.chatMessages[1]["reasoning_tokens"] == 18

    # Kiểm tra đã ghi vào Nhật ký AI dưới chức năng Chat
    bridge.setAiLogFilter("chat")
    assert any(e.get("feature") == "chat" and e.get("status") == "ok" for e in bridge.aiLogEntries)

    # Kiểm tra lỗi 403 trong Chat AI -> scrub sạch secret
    bridge.sendChatMessage("trigger-error")
    deadline = time.time() + 5.0
    while bridge.isChatStreaming and time.time() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()

    err_msg = bridge.chatMessages[-1]
    assert err_msg["role"] == "error"
    assert secret_key not in json.dumps(err_msg, ensure_ascii=False)
    assert secret_key not in log_path.read_text(encoding="utf-8")

    # Kiểm tra QML ChatAiPanel & AiLogPanel nạp sạch với đủ control
    engine, _ = create_desktop_engine(bridge=bridge)
    root = engine.rootObjects()[0]
    for obj_name in ("aiLogPanel", "chatAiPanel", "topChatAiBtn", "topAiLogBtn", "chatInputArea", "chatSendBtn", "clearChatBtn", "clearAiLogBtn"):
        assert root.findChild(QObject, obj_name) is not None, f"Thiếu QML control: {obj_name}"

    bridge.clearChatHistory()
    assert bridge.chatMessages == []
    del engine


# ==================== MỤC 4: 6 THEME HỆ THIẾT KẾ MỚI & TƯƠNG PHẢN WCAG ====================


def test_enterprise_themes_light_dominant_best_for_wcag_and_pptx_parity() -> None:
    """Bộ 6 theme hệ thiết kế mới: đủ token kiến trúc riêng biệt, WCAG AA/AAA, alias cũ an toàn, render 14 archetype không tràn."""
    from app.design_system import export_theme_json, import_theme_json
    from app.qc_code import run_code_qc

    expected_new_ids = {
        "vision-lab",
        "editorial-executive",
        "data-journalism-dark",
        "swiss-industrial",
        "technical-blueprint",
        "modern-glass",
        "duotone-manufacturing",
    }
    assert set(THEME_PRESETS.keys()) == expected_new_ids
    assert DEFAULT_THEME_ID == "vision-lab"

    # Đảm bảo 6 theme cơ bản cũ đã bị bỏ khỏi danh sách preset mới nhưng vẫn được map an toàn trong _THEME_ALIASES
    retired_ids = (
        "executive-light",
        "industrial-steel",
        "corporate-navy",
        "safety-amber-light",
        "minimal-white",
        "presentation-dark",
    )
    for rid in retired_ids:
        assert rid not in THEME_PRESETS
        assert rid in _THEME_ALIASES
        assert resolve_theme(rid)["id"] in expected_new_ids

    # Đảm bảo 6 theme thực sự mang 6 ngôn ngữ thiết kế khác nhau (không chỉ đổi màu)
    langs = {t.get("design_language") for t in THEME_PRESETS.values()}
    cover_styles = {t.get("cover_style") for t in THEME_PRESETS.values()}
    kpi_styles = {t.get("kpi_style") for t in THEME_PRESETS.values()}
    table_styles = {t.get("table_style_variant") for t in THEME_PRESETS.values()}
    process_styles = {t.get("process_style") for t in THEME_PRESETS.values()}
    conclusion_styles = {t.get("conclusion_style") for t in THEME_PRESETS.values()}
    assert len(langs) == 6
    assert len(cover_styles) == 6
    assert len(kpi_styles) == 6
    assert len(table_styles) == 6
    assert len(process_styles) == 6
    assert len(conclusion_styles) == 6

    required_tokens = (
        "best_for",
        "category",
        "tagline",
        "design_language",
        "bg_color",
        "bg_gradient_end",
        "surface_color",
        "surface_alt_color",
        "border_color",
        "text_color",
        "muted_color",
        "accent_color",
        "accent_secondary",
        "chart_palette",
        "font_family",
        "title_font_family",
        "mono_font",
        "base_font_size",
        "title_font_size",
        "type_scale",
        "spacing",
        "corner_radius",
        "cover_style",
        "section_style",
        "kpi_style",
        "chart_style",
        "table_style_variant",
        "process_style",
        "conclusion_style",
        "motif",
    )

    golden_path = Path(__file__).resolve().parent / "golden_samples" / "golden_industrial_deck.json"
    golden = json.loads(golden_path.read_text(encoding="utf-8"))

    for tid, theme in THEME_PRESETS.items():
        for tok in required_tokens:
            assert tok in theme and theme[tok] not in (None, ""), f"Theme {tid} thiếu token {tok}"
        assert len(theme["best_for"]) >= 15, f"Theme {tid} thiếu mô tả best_for"
        assert theme["font_family"] == "Calibri"
        assert theme["base_font_size"] >= 13
        assert theme["title_font_size"] >= 20
        assert contrast_ratio(theme["text_color"], theme["bg_color"]) >= 7.0
        assert contrast_ratio(theme["text_color"], theme["surface_color"]) >= 7.0
        assert contrast_ratio(theme["text_color"], theme["surface_alt_color"]) >= 4.5
        assert contrast_ratio(theme["muted_color"], theme["bg_color"]) >= 4.5
        assert contrast_ratio(theme["muted_color"], theme["surface_color"]) >= 4.5
        assert contrast_ratio(theme["accent_color"], theme["bg_color"]) >= 4.5
        assert contrast_ratio(theme["accent_color"], theme["surface_color"]) >= 4.5

        # Kiểm tra roundtrip theme.json giữ nguyên design_language & style tokens
        rt = import_theme_json(export_theme_json(theme))
        assert rt["design_language"] == theme["design_language"]
        assert rt["cover_style"] == theme["cover_style"]
        assert rt["motif"] == theme["motif"]

        # Render toàn bộ 14 archetype trong RAM (0 file .pptx ghi ra đĩa) + QC không lỗi tràn
        plan = dict(golden, theme=tid)
        qc = run_code_qc(plan)
        assert qc["passed"] is True, f"QC fail cho theme {tid}: {qc.get('issues')}"
        pptx_bytes = export_pptx_bytes(plan, settings={"theme_id": tid})
        prs = Presentation(io.BytesIO(pptx_bytes))
        assert len(prs.slides) == 14
        assert f"#{prs.slides[0].background.fill.fore_color.rgb}".upper() == theme["bg_color"].upper()
        # Đảm bảo không có shape nào vượt biên slide
        slide_w_in = prs.slide_width / 914400.0
        slide_h_in = prs.slide_height / 914400.0
        for s_idx, sl in enumerate(prs.slides):
            for sh in sl.shapes:
                if getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip():
                    left_in = sh.left / 914400.0
                    top_in = sh.top / 914400.0
                    right_in = (sh.left + sh.width) / 914400.0
                    bottom_in = (sh.top + sh.height) / 914400.0
                    assert left_in >= -0.05 and right_in <= slide_w_in + 0.08, (
                        f"Text tràn ngang ở theme={tid}, slide={s_idx + 1}: [{left_in:.2f}, {right_in:.2f}] > {slide_w_in:.2f}"
                    )
                    assert top_in >= -0.05 and bottom_in <= slide_h_in + 0.08, (
                        f"Text tràn dọc ở theme={tid}, slide={s_idx + 1}: [{top_in:.2f}, {bottom_in:.2f}] > {slide_h_in:.2f}"
                    )

    # Tương thích ngược toàn bộ alias cũ
    for old_id, new_id in _THEME_ALIASES.items():
        assert resolve_theme(old_id)["id"] == new_id

    # Theme trích từ PPTX có nền phụ & cỡ chữ quá nhỏ phải tự sửa đạt chuẩn đọc rõ
    prs_bad = Presentation()
    prs_bad.slide_width = Inches(13.333)
    prs_bad.slide_height = Inches(7.5)
    sl = prs_bad.slides.add_slide(prs_bad.slide_layouts[6])
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    tb = sl.shapes.add_textbox(Inches(0.5), Inches(1.0), Inches(8.0), Inches(1.0))
    run = tb.text_frame.paragraphs[0].add_run()
    run.text = "Chữ quá nhỏ và quá nhạt"
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0xCC, 0xCC, 0xCC)
    buf = io.BytesIO()
    prs_bad.save(buf)

    extracted = extract_pptx_theme_details(buf.getvalue(), filename="bad_tiny.pptx")["theme"]
    assert contrast_ratio(extracted["text_color"], extracted["bg_color"]) >= 4.5
    assert contrast_ratio(extracted["accent_color"], extracted["surface_color"]) >= 4.5
    assert extracted["base_font_size"] >= 12


def test_python_311_ast_compliance_all_modified_files() -> None:
    """Đảm bảo 100% file Python vừa tạo/sửa tuân thủ chặt cú pháp Python 3.11."""
    repo = Path(__file__).resolve().parent.parent
    targets = [
        repo / "app" / "ai_log.py",
        repo / "app" / "ai_client.py",
        repo / "app" / "config.py",
        repo / "app" / "token_budget.py",
        repo / "app" / "pipeline.py",
        repo / "app" / "translate.py",
        repo / "app" / "style_reference.py",
        repo / "app" / "templates.py",
        repo / "app" / "design_system.py",
        repo / "app" / "settings.py",
        repo / "app" / "pptx_export.py",
        repo / "app" / "ui" / "workers.py",
        repo / "app" / "ui" / "bridge.py",
        repo / "tests" / "test_reasoning_retry_log_chat_themes.py",
    ]
    for path in targets:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 11))
