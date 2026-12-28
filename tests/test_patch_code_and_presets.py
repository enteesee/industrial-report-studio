"""Tests SPEC 17 & 19: Patch deck + file code .py + prompt tự do viết slide hướng dẫn, khối code giữ thụt lề, prompt presets & slide ops."""

from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path

import httpx
from pptx import Presentation

from app.ai_client import OpenAICompatibleClient
from app.code_context import (
    detect_code_language,
    extract_relevant_code_segments,
    format_code_block_for_slide,
    index_code_symbols,
)
from app.ingest import ingest_file
from app.pipeline import delete_slide_at, insert_slide_at, merge_slides, run_pipeline, split_slide
from app.pptx_export import export_pptx_bytes
from app.prompt_presets import delete_prompt_preset, list_prompt_presets, save_prompt_preset
from app.style_reference import analyze_style_reference
from app.templates import build_demo_slide_plan

SAMPLE_PY_CODE = '''"""Module hiệu chuẩn cảm biến nhiệt độ lò sấy."""


def helper_unrelated(x: int) -> int:
    return x + 1


def calibrate_sensor(raw_mv: float, offset: float = 0.0, gain: float = 1.05) -> dict:
    """Chuyển điện áp mV sang độ C và gắn cờ RAG an toàn."""
    temp_c = round((raw_mv * gain) + offset, 2)
    if temp_c > 85.0:
        status = "red"
    elif temp_c > 75.0:
        status = "amber"
    else:
        status = "green"
    return {"temp_c": temp_c, "rag": status}
'''


def test_code_context_indexing_slicing_and_formatting() -> None:
    assert detect_code_language("plc_guard.py") == "python"
    assert detect_code_language("schema.sql") == "sql"

    symbols = index_code_symbols(SAMPLE_PY_CODE, "sensor_cal.py")
    names = [s["name"] for s in symbols]
    assert "calibrate_sensor" in names and "helper_unrelated" in names

    # Mở rộng code dài để test trích đoạn liên quan theo từ khóa prompt
    long_code = ("# padding\n" * 180) + "\n" + SAMPLE_PY_CODE
    sliced = extract_relevant_code_segments(long_code, "hướng dẫn hàm calibrate_sensor", filename="sensor_cal.py", max_chars=900)
    assert sliced["sliced"] is True
    assert "calibrate_sensor" in sliced["symbols"]
    assert "def calibrate_sensor" in sliced["excerpt"]
    assert sliced["locator"].startswith("L")

    # Giữ thụt lề + dấu nối tiếp khi dài > max_lines
    many_lines = "\n".join(f"    x_{i} = {i}" for i in range(25))
    fmt = format_code_block_for_slide(many_lines, language="python", max_lines=15)
    assert fmt["truncated"] is True
    assert fmt["should_split"] is True
    assert fmt["code"].startswith("    x_0 = 0")
    assert "tiếp slide sau" in fmt["code"]


def test_patch_existing_deck_with_py_code_and_free_prompt(tmp_path: Path) -> None:
    # Tạo deck gốc 2 slide; chỉ chọn sửa slide 1, giữ nguyên slide 0
    base_plan = {
        "title": "Tài liệu Vận hành Lò Sấy",
        "subtitle": "Phiên bản 1.0",
        "theme": "industrial-steel-dark",
        "slides": [
            {
                "original_slide_index": 0,
                "layout": "cover",
                "title": "SLIDE_0_KHONG_DUOC_SUA",
                "bullets": ["Giữ nguyên 100%"],
                "notes": "Ghi chú gốc slide 0",
                "edited": False,
            },
            {
                "original_slide_index": 1,
                "layout": "agenda",
                "title": "Slide 2 cũ chờ bổ sung hướng dẫn code",
                "bullets": ["Nội dung cũ"],
                "notes": "",
                "edited": False,
            },
        ],
    }
    orig_pptx_path = tmp_path / "deck_goc.pptx"
    orig_pptx_path.write_bytes(export_pptx_bytes(base_plan))

    code_ref = ingest_file("sensor_cal.py", SAMPLE_PY_CODE.encode("utf-8"), persist=False, use_cache=False)
    assert code_ref["kind"] == "code"
    assert code_ref["role"] == "code"
    assert "calibrate_sensor" in code_ref["code_symbols"]

    captured_prompts: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        user_msg = body["messages"][1]["content"]
        captured_prompts.append(user_msg)
        sys_msg = body["messages"][0]["content"]
        if "Skill 01" in sys_msg:
            content = "Slide 2 | code | Hướng dẫn calibrate_sensor | [Nguồn: sensor_cal.py]"
        else:
            content = json.dumps(
                {
                    "title": "Tài liệu Vận hành Lò Sấy",
                    "theme": "industrial-steel-dark",
                    "slides": [
                        {
                            "original_slide_index": 1,
                            "layout": "code",
                            "variant": "code_left_explain_right",
                            "title": "Hướng dẫn dùng hàm calibrate_sensor",
                            "conclusion": "Hàm quy đổi điện áp mV sang °C và cảnh báo RAG khi vượt 75°C / 85°C.",
                            "code_block": {
                                "language": "python",
                                "filename": "sensor_cal.py",
                                "code": (
                                    "def calibrate_sensor(raw_mv, offset=0.0, gain=1.05):\n"
                                    "    temp_c = round((raw_mv * gain) + offset, 2)\n"
                                    "    if temp_c > 85.0:\n"
                                    "        return {\"temp_c\": temp_c, \"rag\": \"red\"}\n"
                                    "    return {\"temp_c\": temp_c, \"rag\": \"green\"}"
                                ),
                            },
                            "bullets": [
                                "Tham số `raw_mv`: tín hiệu cảm biến trước hiệu chuẩn.",
                                "Ngưỡng cảnh báo: >75°C mức amber, >85°C mức red.",
                            ],
                            "notes": "Giải thích rõ công thức gain và offset cho kỹ thuật viên.",
                            "source": "[Nguồn: sensor_cal.py]",
                        }
                    ],
                },
                ensure_ascii=False,
            )
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 110, "completion_tokens": 90, "total_tokens": 200},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-code-patch",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    res = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            mode="edit_pptx",
            optimization_mode="economy",
            existing_slide_plan=base_plan,
            selected_slide_indices=[1],
            ai_permission="layout",
            references=[
                {
                    "name": code_ref["filename"],
                    "kind": code_ref["kind"],
                    "role": code_ref["role"],
                    "content": code_ref["text"],
                    "enabled": True,
                }
            ],
            user_prompt="Đọc hàm calibrate_sensor và viết slide hướng dẫn chi tiết bằng layout code.",
            use_cache=False,
        )
    )
    assert res["ok"] is True
    assert any("calibrate_sensor" in p for p in captured_prompts)

    # Slide 0 giữ nguyên; Slide 1 là layout `code` giữ thụt lề
    out_slides = res["slide_plan"]["slides"]
    assert out_slides[0]["title"] == "SLIDE_0_KHONG_DUOC_SUA"
    assert out_slides[0]["edited"] is False
    assert out_slides[1]["layout"] == "code"
    assert "    temp_c = round" in out_slides[1]["code_block"]["code"]

    # Xuất PPTX kiểm chứng giữ nguyên file gốc & slide code có nội dung thụt lề
    out_bytes = export_pptx_bytes(res["slide_plan"], source_pptx_path=orig_pptx_path)
    prs_out = Presentation(io.BytesIO(out_bytes))
    s0_all = "\n".join(sh.text_frame.text for sh in prs_out.slides[0].shapes if getattr(sh, "has_text_frame", False))
    s1_all = "\n".join(sh.text_frame.text for sh in prs_out.slides[1].shapes if getattr(sh, "has_text_frame", False))
    assert "SLIDE_0_KHONG_DUOC_SUA" in s0_all
    assert "def calibrate_sensor" in s1_all
    assert "    temp_c = round" in s1_all


def test_slide_insert_delete_merge_split_and_prompt_presets(tmp_path: Path) -> None:
    plan = build_demo_slide_plan(template_id="production", slide_count=4)
    plan["locks"] = {"locked_slide_indices": [0]}

    # Insert slide at pos 2
    p_ins = insert_slide_at(plan, {"layout": "code", "title": "Chèn mới", "code": "a = 1\nb = 2\nc = 3\nd = 4"}, index=2)
    assert len(p_ins["slides"]) == 5
    assert p_ins["slides"][2]["title"] == "Chèn mới"

    # Split slide 2 (code) -> 6 slides
    p_split = split_slide(p_ins, 2)
    assert len(p_split["slides"]) == 6
    assert "(1/2)" in p_split["slides"][2]["title"]
    assert "(2/2)" in p_split["slides"][3]["title"]

    # Merge slide 2 & 3 -> 5 slides
    p_merged = merge_slides(p_split, 2, 3)
    assert len(p_merged["slides"]) == 5
    assert p_merged["slides"][2]["layout"] == "two-col"

    # Delete unlocked slide works; locked slide 0 raises ValueError
    p_del = delete_slide_at(p_merged, 2)
    assert len(p_del["slides"]) == 4
    try:
        delete_slide_at(p_del, 0)
        assert False, "Slide bị khóa phải chặn xóa"
    except ValueError:
        pass

    # Prompt presets CRUD
    pp_path = tmp_path / "prompt_presets.json"
    builtins = list_prompt_presets(path=pp_path)
    assert len(builtins) >= 6
    saved = save_prompt_preset("Hướng dẫn PLC", "Viết slide hướng dẫn mã PLC theo chuẩn SOP", mode="edit_pptx", path=pp_path)
    assert any(p["id"] == saved["id"] for p in list_prompt_presets(mode="edit_pptx", path=pp_path))
    assert delete_prompt_preset(saved["id"], path=pp_path) is True
