"""Bù model yếu: chấm tất định từng slide + vòng tự phản biện viết lại slide yếu.

Mô phỏng model yếu trả deck chán/thiếu prompt; vòng sửa phải cải thiện điểm
thật mới nhận, ứng viên tệ hơn bị từ chối. Đây là mô phỏng, không phải đo Qwen.
"""
import asyncio
import json

import httpx

from app.ai_client import OpenAICompatibleClient
from app.brief import extract_brief
from app.pipeline import run_pipeline
from app.weak_model import (build_slide_repair_prompt, candidate_is_better,
                            detect_domain, extract_atomic_facts, few_shot_block, score_deck)

BORING = {"layout": "two-col", "title": "Tổng quan",
          "conclusion": "Nâng cao hiệu quả trong thời gian tới.",
          "bullets": ["Tối ưu hóa quy trình", "Đảm bảo chất lượng"]}
GOOD = {"layout": "kpi", "title": "Chuyền 2 hụt OEE 6,2 điểm do dừng chờ khuôn",
        "conclusion": "OEE Chuyền 2 đạt 71,8%, thấp hơn mục tiêu 78% vì 3 lần dừng chờ khuôn tổng 94 phút [Nguồn: báo cáo ca].",
        "bullets": ["Dừng chờ khuôn: 94 phút/3 lần [Nguồn: báo cáo ca]",
                    "Quyết định: dự trữ 1 bộ khuôn tại Chuyền 2 từ tuần sau"],
        "kpis": [{"label": "OEE Chuyền 2", "value": "71,8%", "rag": "red"}]}


def test_score_catches_boring_and_unsourced():
    brief = extract_brief("Báo cáo OEE, nhấn mạnh Chuyền 2", slide_count=2)
    verdicts = score_deck({"slides": [BORING, dict(BORING)]}, brief)
    assert all(v["weak"] for v in verdicts)
    assert any("chữ mẫu" in i for i in verdicts[0]["issues"])
    unsourced = score_deck({"slides": [
        {"layout": "two-col", "title": "OEE đạt 71,8% tuần này",
         "conclusion": "OEE đạt 71,8% do dừng máy 94 phút.",
         "bullets": ["Dừng máy 94 phút"]}]}, brief)[0]
    assert any("thiếu [Nguồn" in i for i in unsourced["issues"])


def test_domain_examples_and_repair_prompt_constrained():
    assert detect_domain("Báo cáo OEE chuyền sản xuất") == "production"
    assert detect_domain("Sơ đồ tuần tự API phần mềm") == "code"
    block = few_shot_block("production")
    assert "TỐT:" in block and "XẤU:" in block and "không chép" in block
    brief = extract_brief("Báo cáo OEE, nhấn mạnh Chuyền 2")
    verdict = score_deck({"slides": [BORING]}, brief)[0]
    prompt = build_slide_repair_prompt(
        slide=BORING, verdict=verdict, brief_text="BRIEF", domain="production",
        neighbor_titles=["Bìa"], must_missing=["Bắt buộc: chuyền 2"])
    assert "MỘT slide" in prompt and "LỖI PHẢI SỬA" in prompt
    assert "layout chỉ được chọn trong" in prompt
    assert "không tọa độ" in prompt
    assert candidate_is_better({"score": 40, "hard_issues": []},
                               {"score": 80, "hard_issues": []})
    assert not candidate_is_better({"score": 80, "hard_issues": []},
                                   {"score": 82, "hard_issues": []})


def test_pipeline_critique_repairs_weak_slide():
    calls = {"critique": 0}
    logs: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        user = body["messages"][1]["content"]
        if "NHIỆM VỤ DUY NHẤT" in user:
            calls["critique"] += 1
            content = json.dumps({"patch": GOOD}, ensure_ascii=False)
        elif "Skill 04" in body["messages"][0]["content"]:
            content = json.dumps({"title": "OEE", "slides": [BORING, dict(BORING)]},
                                 ensure_ascii=False)
        else:
            content = "## Dàn ý\nSlide 1-2"
        return httpx.Response(200, json={
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}})

    async def emit(event, data):
        if event == "log":
            logs.append(str(data.get("message") or ""))

    client = OpenAICompatibleClient(base_url="http://mock/v1", api_key="<redacted>",
                                    transport=httpx.MockTransport(handler))
    result = asyncio.run(run_pipeline(
        client=client, model="mock", mode="create_from_text", slide_count=2,
        user_prompt="Báo cáo OEE 2 slide, nhấn mạnh Chuyền 2",
        title="Báo cáo OEE", steps=["planner", "designer"], emit_cb=emit))
    slides = result["slide_plan"]["slides"]
    assert calls["critique"] >= 1
    assert any("Chuyền 2" in str(s.get("title")) for s in slides)
    assert any("Chấm từng slide" in m for m in logs)
    assert result["qa"]["self_critique"]
    assert result["qa"]["slide_scores"]


def test_atomic_facts_and_slot_enums():
    facts = extract_atomic_facts("OEE Chuyền 2 đạt 71,8%\nDừng chờ khuôn 94 phút\nKhông số")
    assert [f["id"] for f in facts] == ["F01", "F02"]
    brief = extract_brief("Báo cáo OEE")
    bad = score_deck({"slides": [
        {"layout": "two-col", "archetype": "hero-number", "title": "A 1",
         "conclusion": "x 1 [F01]", "bullets": ["b"], "evidence_ids": ["F01"]},
        {"layout": "two-col", "archetype": "hero-number", "density": "siêu dày",
         "title": "B 2", "conclusion": "y 2 [F02]", "bullets": ["b"]}]}, brief)
    assert any("lặp slide kề" in i for i in bad[1]["issues"])
    assert any("ngoài enum" in i for i in bad[1]["issues"])


def test_claim_evidence_graph_and_benchmark():
    from app.benchmark import load_benchmark_prompts, score_benchmark_run
    from app.weak_model import build_claim_evidence_graph
    facts = extract_atomic_facts("OEE Chuyền 2 đạt 71,8%")
    plan = {"slides": [GOOD, {"layout": "two-col", "title": "X 9",
            "conclusion": "Sản lượng đạt 9999 sản phẩm.", "bullets": ["b"]}]}
    graph = build_claim_evidence_graph(plan, facts)
    assert graph["claims"] and graph["unsupported_claims"]
    prompts = load_benchmark_prompts()
    assert len(prompts) == 24
    run = score_benchmark_run(prompts[0], {"slides": [GOOD]}, total_tokens=1000)
    assert run["slides_passed"] == 1 and run["tokens_per_passed_slide"] == 1000
