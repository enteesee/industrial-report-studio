"""Tests tối ưu token (SPEC 10.2 & 12.4): ước tính nguồn, chặn ngân sách, sửa 1 slide không gửi cả deck, cache hit, 3 chế độ, CSV."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.ai_client import OpenAICompatibleClient
from app.pipeline import run_pipeline
from app.token_budget import (
    BudgetConfig,
    BudgetExceededError,
    calculate_cost,
    estimate_run_tokens,
    export_usage_history_csv,
)


def test_pre_run_token_estimate_by_source_and_optional_cost() -> None:
    refs = [
        {"name": "oee.csv", "content": "Chuyen 1,84.2%\nChuyen 2,71.5%\n", "enabled": True},
        {"name": "log.txt", "content": "Sự cố cảm biến cấp phôi lặp lại 3 lần trong tuần.\n" * 20, "enabled": True},
        {"name": "off.txt", "content": "Nội dung tắt không được tính " * 100, "enabled": False},
    ]

    # Mặc định không có đơn giá -> không bịa giá (cost_estimate is None)
    est_no_price = estimate_run_tokens(
        references=refs,
        free_text="Tóm tắt thêm từ trưởng ca.",
        slide_count=8,
        optimization_mode="balanced",
        budget=BudgetConfig(total_budget_tokens=50000),
    )
    assert est_no_price["cost_estimate"] is None
    sum_sources = sum(s["estimated_tokens"] for s in est_no_price["per_source"] if s["enabled"])
    assert sum_sources == est_no_price["sources_tokens"]
    assert est_no_price["per_source"][2]["estimated_tokens"] == 0  # nguồn tắt = 0

    # Có nhập đơn giá tay (1M) -> tính chi phí chính xác
    est_priced = estimate_run_tokens(
        references=refs,
        slide_count=8,
        optimization_mode="economy",
        budget=BudgetConfig(input_price=0.5, output_price=1.5, price_unit="1M", currency="USD", total_budget_tokens=100),
    )
    assert est_priced["cost_estimate"] is not None
    assert est_priced["cost_estimate"]["total_cost"] > 0
    assert est_priced["exceeds_budget"] is True
    assert len(est_priced["warnings"]) >= 1

    # Kiểm tra đơn vị 1K
    c1k = calculate_cost(1000, 500, input_price=0.01, output_price=0.02, price_unit="1K", currency="USD")
    assert c1k is not None
    assert c1k["total_cost"] == pytest.approx(0.02)


def test_budget_cap_blocks_pipeline_safely() -> None:
    """SPEC 10.2: Vượt trần ngân sách -> dừng an toàn với BudgetExceededError."""
    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [{"message": {"content": "Plan ok"}}],
                "usage": {"prompt_tokens": 500, "completion_tokens": 300, "total_tokens": 800},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    with pytest.raises(BudgetExceededError) as exc_info:
        asyncio.run(
            run_pipeline(
                client=client,
                model="qwen3.8-flash",
                free_text="Dữ liệu sản xuất xưởng A",
                budget_config=BudgetConfig(total_budget_tokens=400, allow_over_budget=False),
            )
        )
    assert exc_info.value.code in ("TOTAL_BUDGET_EXCEEDED", "INPUT_TOKEN_CAP_EXCEEDED")
    assert calls["n"] == 0  # Chặn ngay trước khi gọi bước đầu tiên!


def test_edit_single_slide_payload_does_not_contain_full_deck() -> None:
    """SPEC 12.4: Sửa 1 slide trong bộ 6 slide -> payload gửi AI KHÔNG chứa nội dung toàn deck!"""
    captured_payloads: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        raw_body = request.content.decode("utf-8")
        captured_payloads.append(raw_body)
        body = json.loads(raw_body)
        sys_msg = body["messages"][0]["content"]
        if "Skill 04" in sys_msg:
            content = json.dumps(
                {
                    "title": "Deck Nhà Máy",
                    "slides": [
                        {
                            "original_slide_index": 3,
                            "layout": "kpi",
                            "title": "Slide 4 đã cập nhật OEE",
                            "conclusion": "OEE tăng lên 85.1%.",
                            "kpis": [{"label": "OEE", "value": "85.1", "unit": "%", "delta": "+3%", "rag": "green"}],
                            "notes": "Ghi chú mới",
                            "source": "oee.csv",
                        }
                    ],
                },
                ensure_ascii=False,
            )
        else:
            content = "Dàn ý sửa riêng Slide 4."
        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 60, "total_tokens": 180},
            },
        )

    deck = {
        "title": "Deck Nhà Máy 6 Slide",
        "slides": [
            {"original_slide_index": 0, "layout": "cover", "title": "Bìa", "bullets": ["SECRET_SLIDE_0_PAYLOAD_DO_NOT_SEND"], "notes": "N0"},
            {"original_slide_index": 1, "layout": "agenda", "title": "Mục lục", "bullets": ["SECRET_SLIDE_1_PAYLOAD_DO_NOT_SEND"], "notes": "N1"},
            {"original_slide_index": 2, "layout": "table", "title": "Bảng kề trước", "bullets": ["SECRET_SLIDE_2_BODY_NOT_SENT"], "notes": "N2"},
            {"original_slide_index": 3, "layout": "agenda", "title": "Slide 4 cần sửa", "bullets": ["TARGET_SLIDE_3_CONTENT"], "notes": "N3"},
            {"original_slide_index": 4, "layout": "chart", "title": "Biểu đồ kề sau", "bullets": ["SECRET_SLIDE_4_BODY_NOT_SENT"], "notes": "N4"},
            {"original_slide_index": 5, "layout": "conclusion", "title": "Kết luận", "bullets": ["SECRET_SLIDE_5_PAYLOAD_DO_NOT_SEND"], "notes": "N5"},
        ],
    }

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    res = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            mode="edit_pptx",
            optimization_mode="economy",
            existing_slide_plan=deck,
            selected_slide_indices=[3],
            edit_instructions="Đổi Slide 4 sang thẻ KPI OEE 85.1%.",
        )
    )
    assert len(captured_payloads) == 2  # economy: planner + designer (code QC 0 token)
    all_sent = "\n".join(captured_payloads)
    # Nội dung slide được chọn có mặt
    assert "TARGET_SLIDE_3_CONTENT" in all_sent
    # Nội dung các slide không chọn TUYỆT ĐỐI không xuất hiện trong payload!
    assert "SECRET_SLIDE_0_PAYLOAD_DO_NOT_SEND" not in all_sent
    assert "SECRET_SLIDE_1_PAYLOAD_DO_NOT_SEND" not in all_sent
    assert "SECRET_SLIDE_2_BODY_NOT_SENT" not in all_sent
    assert "SECRET_SLIDE_4_BODY_NOT_SENT" not in all_sent
    assert "SECRET_SLIDE_5_PAYLOAD_DO_NOT_SEND" not in all_sent
    # Chỉ slide 3 được sửa, 5 slide kia nguyên vẹn
    assert res["slide_plan"]["slides"][3]["edited"] is True
    assert res["slide_plan"]["slides"][3]["title"] == "Slide 4 đã cập nhật OEE"
    assert res["slide_plan"]["slides"][0]["bullets"] == ["SECRET_SLIDE_0_PAYLOAD_DO_NOT_SEND"]
    assert res["slide_plan"]["slides"][5]["bullets"] == ["SECRET_SLIDE_5_PAYLOAD_DO_NOT_SEND"]


def test_optimization_modes_outline_approval_chunk_cache_and_csv(tmp_path: Path) -> None:
    """Kiểm tra 3 chế độ tối ưu, duyệt dàn ý trước khi viết, cache chunk lần 2 & xuất CSV usage."""
    call_log: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"]
        if "bộ trích xuất dữ liệu công nghiệp" in sys_msg:
            call_log.append("chunk")
            content = "Tóm tắt chunk: OEE=84.2%, Downtime=6h."
        elif "Skill 01" in sys_msg:
            call_log.append("planner")
            content = "## Dàn ý duyệt trước\n- Slide 1: Cover\n- Slide 2: Kết luận"
        elif "Skill 02" in sys_msg:
            call_log.append("analyst")
            content = "Phân tích KPI"
        elif "Skill 03" in sys_msg:
            call_log.append("writer")
            content = "Bản thảo"
        elif "Skill 04" in sys_msg:
            call_log.append("designer")
            content = json.dumps(
                {
                    "title": "Báo cáo OEE",
                    "slides": [
                        {"layout": "cover", "title": "Báo cáo OEE", "bullets": ["Tháng 12"], "notes": "Mở đầu", "source": "oee.csv"},
                        {"layout": "conclusion", "title": "Kết luận", "conclusion": "Đạt 84.2%.", "bullets": ["Duy trì"], "notes": "Chốt", "source": "oee.csv"},
                    ],
                },
                ensure_ascii=False,
            )
        else:
            call_log.append("qa")
            content = json.dumps({"passed": True, "score": 96, "summary": "AI QA OK", "issues": [], "checklist": []}, ensure_ascii=False)

        return httpx.Response(
            200,
            json={
                "model": "qwen3.8-flash",
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-test-1234",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )

    # 1. Duyệt dàn ý trước (`stop_after_outline=True`) rồi tiếp tục
    r_outline = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            optimization_mode="economy",
            stop_after_outline=True,
            free_text="OEE đạt 84.2%",
        )
    )
    assert r_outline["awaiting_outline_approval"] is True
    assert "Dàn ý duyệt trước" in r_outline["outline"]
    assert call_log == ["planner"]

    # Tiếp tục với dàn ý đã duyệt ở chế độ economy -> chỉ gọi designer (không gọi lại planner hay AI QA!)
    call_log.clear()
    r_resume = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            optimization_mode="economy",
            approved_outline=r_outline["outline"] + "\n- Bổ sung từ user",
            free_text="OEE đạt 84.2%",
        )
    )
    assert call_log == ["designer"]
    assert r_resume["qa"]["engine"] == "code_qc"

    # 2. Chế độ quality chạy đủ 5 bước (bao gồm AI QA), và lần 2 trên cùng nguồn dài đạt chunk CACHE HIT!
    long_text = ("Nhật ký vận hành Chuyền 1 đạt OEE 84.2% sản lượng 4120 sp.\n" * 220)
    call_log.clear()
    r_q1 = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            optimization_mode="quality",
            free_text=long_text,
            cache_dir=tmp_path / "chunk_cache",
            use_cache=True,
        )
    )
    assert "qa" in call_log
    chunk_calls_run1 = call_log.count("chunk")
    assert chunk_calls_run1 >= 2
    assert r_q1["chunk_cache_hits"] == 0

    call_log.clear()
    r_q2 = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            optimization_mode="quality",
            free_text=long_text,
            cache_dir=tmp_path / "chunk_cache",
            use_cache=True,
        )
    )
    assert call_log.count("chunk") == 0  # 100% cache hit cho mọi chunk!
    assert r_q2["chunk_cache_hits"] >= 2

    # 3. Xuất CSV lịch sử usage
    csv_out = export_usage_history_csv([r_q2["usage"]], project_name="Xưởng A")
    assert "prompt_tokens" in csv_out
    assert "qwen3.8-flash" in csv_out
    assert "Xưởng A" in csv_out
