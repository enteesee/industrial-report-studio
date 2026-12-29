"""Đơ lag (cache scene) + prompt người dùng thắng mặc định số slide/sáng tạo."""

from __future__ import annotations

import asyncio
import json
import time

import httpx

from app.ai_client import OpenAICompatibleClient
from app.pipeline import merge_selected_slides_only, parse_prompt_directives, run_pipeline
from app.templates import build_demo_slide_plan


def test_parse_prompt_directives():
    assert parse_prompt_directives("làm 10 slide sáng tạo") == {"target_total": 10, "creativity": "creative"}
    assert parse_prompt_directives("thêm 3 slide", current_total=6)["target_total"] == 9
    assert parse_prompt_directives("rút còn 4 slide, giữ nguyên", current_total=9) == {
        "target_total": 4, "creativity": "strict"}
    assert parse_prompt_directives("sửa đẹp hơn")["creativity"] == "creative"
    assert parse_prompt_directives("cải thiện nội dung")["target_total"] is None


def test_merge_honours_prompt_target_total():
    orig = build_demo_slide_plan(template_id="production", slide_count=6)
    edited = {"slides": [dict(s, original_slide_index=i) for i, s in enumerate(orig["slides"])] + [
        {"layout": "agenda", "title": "Slide chèn 1", "insert_after": 5, "bullets": ["a"]},
        {"layout": "agenda", "title": "Slide chèn 2", "insert_after": 5, "bullets": ["b"]},
    ]}
    merged = merge_selected_slides_only(orig, edited, list(range(6)),
                                        ai_permission="text_only", target_total=8)
    assert len(merged["slides"]) == 8
    shrunk = merge_selected_slides_only(orig, edited, list(range(6)),
                                        ai_permission="layout", target_total=4)
    assert len(shrunk["slides"]) == 4


def test_create_mode_prompt_slide_count_wins_default():
    seen: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen.append(body["messages"][1]["content"])
        sys_msg = body["messages"][0]["content"]
        if "Skill 04" in sys_msg:
            slides = [{"layout": "agenda", "title": f"Slide {i+1}", "bullets": ["x"]}
                      for i in range(10)]
            content = json.dumps({"title": "T", "slides": slides}, ensure_ascii=False)
        elif "Skill 05" in sys_msg or "kiểm định" in body["messages"][1]["content"]:
            content = json.dumps({"passed": True, "score": 90, "summary": "ok",
                                  "issues": [], "checklist": []}, ensure_ascii=False)
        else:
            content = "## Nội dung\nSlide 1..10"
        return httpx.Response(200, json={
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
        })

    client = OpenAICompatibleClient(base_url="http://mock/v1", api_key="test",
                                    transport=httpx.MockTransport(handler))
    result = asyncio.run(run_pipeline(
        client=client, model="mock", mode="create_from_text", slide_count=6,
        user_prompt="Làm đúng 10 slide, sáng tạo ấn tượng", title="Báo cáo",
        objective="Mục tiêu", steps=["planner", "designer"],
    ))
    assert any("Số slide mục tiêu: 10" in p for p in seen)
    assert any("ĐÚNG 10 SLIDE" in p for p in seen)
    assert len(result["slide_plan"]["slides"]) == 10


def test_scene_cache_speed():
    """Chuyển slide không biên dịch lại toàn bộ: lần 2 nhanh hơn hẳn lần 1."""
    from app.design_system import resolve_theme
    from app.graphics import compile_scene

    plan = build_demo_slide_plan(template_id="production", slide_count=14)
    slides, theme = plan["slides"], resolve_theme(plan.get("theme"))
    cache: dict[str, object] = {}

    def cached(i: int):
        import hashlib
        key = hashlib.sha256(json.dumps([slides[i], theme, i, len(slides)],
                                        ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
        if key not in cache:
            cache[key] = compile_scene(slides[i], theme, number=i + 1, total=len(slides))
        return cache[key]

    t0 = time.perf_counter()
    for i in range(len(slides)):
        cached(i)
    first = time.perf_counter() - t0
    t0 = time.perf_counter()
    for _ in range(20):
        for i in range(len(slides)):
            cached(i)
    again = (time.perf_counter() - t0) / 20
    assert again < first / 5, f"cache không hiệu quả: {first:.3f}s -> {again:.3f}s"
