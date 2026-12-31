"""Hồi quy: dữ kiện đến được model, số/ảnh/box bịa không lên được slide."""

import asyncio
import json

from PIL import Image

from app.ai_client import ChatResult
from app.evidence_guard import apply_evidence_guard, merge_reports, numbers_in
from app.pipeline import normalize_slide_plan, run_pipeline
from app.skill_pack import compose_system_prompt
from app.skills_loader import (
    DEFAULT_SKILL_ASSIGNMENTS,
    get_skill_for_step,
    import_skill_markdown,
)

SECRET = "987,65"


class FakeAI:
    api_key = "x"
    proxy_url = ""
    extra_headers: dict = {}
    reasoning_effort = "low"

    def __init__(self, qa_text: str = "") -> None:
        self.calls: list = []
        self.qa_text = qa_text

    async def chat_completion(self, messages, **kw):
        step = kw.get("log_step")
        self.calls.append((step, messages))
        if step == "designer":
            text = json.dumps({"slides": [
                {"layout": "cover", "title": "Bìa", "conclusion": "x"},
                {"layout": "kpi", "title": "Recall đạt 99,9%", "conclusion": "Đạt",
                 "kpis": [{"label": "Recall", "value": "99,9", "unit": "%"}]},
            ]})
        elif step == "qa":
            text = self.qa_text
        else:
            text = "THESIS: x\n| 1 | cover |\n| 2 | kpi |"
        return ChatResult(content=text, model="fake", usage={"total_tokens": 1}, latency_ms=1)


def _run(client, tmp_path, mode="balanced"):
    return asyncio.run(run_pipeline(
        client=client, model="m", mode="create_from_files", optimization_mode=mode,
        slide_count=2, objective="Báo cáo AI Vision", use_cache=False, user_skills_dir=tmp_path,
        references=[{"name": "data.txt", "text": f"Recall đo được {SECRET} %", "enabled": True}],
    ))


def test_writer_and_designer_receive_source_and_fabrication_is_masked(tmp_path):
    client = FakeAI()
    result = _run(client, tmp_path)
    for step in ("planner", "writer", "designer"):
        user = next(m[-1]["content"] for s, m in client.calls if s == step)
        assert SECRET in user, step
    assert "99,9" not in json.dumps(result["slide_plan"], ensure_ascii=False)
    assert result["qa"]["passed"] is False
    assert any(i["category"] == "evidence" for i in result["qa"]["issues"])


def test_broken_ai_qa_json_keeps_deck(tmp_path):
    result = _run(FakeAI(qa_text="không phải JSON"), tmp_path, mode="quality")
    assert len(result["slide_plan"]["slides"]) == 2
    assert result["qa"]["passed"] is False


def test_ai_qa_cannot_erase_code_findings():
    code = {"issues": [{"slide_index": 1, "severity": "medium", "category": "data", "message": "m1"}]}
    bad = [{"slide_index": 1, "severity": "high", "category": "evidence", "message": "m2"}]
    out = merge_reports({"passed": True, "score": 95, "issues": []}, code, bad)
    assert [i["message"] for i in out["issues"]] == ["m1", "m2"]
    assert out["passed"] is False and out["score"] < 70


def test_vietnamese_and_english_number_formats():
    assert 99.9 in numbers_in("99,9 %") and 999.0 not in numbers_in("99,9 %")
    assert 2480.0 in numbers_in("n=2.480 ảnh")
    assert 1234.5 in numbers_in("1.234,5") and 1234.5 in numbers_in("1,234.5")
    assert numbers_in("mAP@0.5 F01 FP16") == set()


def test_correct_difference_is_allowed_but_new_value_is_not():
    plan = {"slides": [{"layout": "two-col", "title": "Recall +4,8 đ%", "conclusion": "Đạt 97,3%"}]}
    refs = [{"name": "a.txt", "text": "cũ 89,4% mới 94,2%", "enabled": True}]
    apply_evidence_guard(plan, references=refs, user_texts=[], mode="create_from_files")
    assert plan["slides"][0]["title"] == "Recall +4,8 đ%"
    assert plan["slides"][0]["conclusion"] == "Đạt [?]%"


def test_images_and_boxes_come_only_from_user_files(tmp_path):
    photo = tmp_path / "cam01.png"
    Image.new("RGB", (1000, 500), "black").save(photo)
    det = tmp_path / "det.csv"
    det.write_text("image,x,y,w,h,label,kind,score\ncam01.png,100,50,200,100,scratch,TP,0.93\n", encoding="utf-8")
    refs = [{"name": "cam01.png", "source_path": str(photo), "text": "", "enabled": True},
            {"name": "det.csv", "source_path": str(det), "text": "", "enabled": True}]
    plan = {"slides": [{
        "layout": "image-caption", "title": "Vết xước", "image_path": "/etc/passwd",
        "vision_boxes": [{"x": 1, "y": 1, "w": 9, "h": 9, "kind": "FP"}],
    }]}
    apply_evidence_guard(plan, references=refs, user_texts=[], mode="create_from_files")
    slide = plan["slides"][0]
    assert slide["image_path"] == str(photo)
    box = slide["vision_boxes"][0]
    assert (box["x"], box["y"], box["w"], box["h"], box["kind"]) == (10.0, 10.0, 20.0, 20.0, "TP")
    kept = normalize_slide_plan(plan)["slides"][0]["vision_boxes"][0]
    assert kept["space"] == "image" and kept["x"] == 10.0

    from app.graphics import compile_scene
    from app.templates import resolve_theme
    scene = compile_scene(normalize_slide_plan(plan)["slides"][0], resolve_theme("editorial-executive"))
    img = next(p for p in scene["primitives"] if p["type"] == "image")
    scale = min(img["w"] / 1000, img["h"] / 500)
    left = img["x"] + (img["w"] - 1000 * scale) / 2
    rect = next(p for p in scene["primitives"] if p["type"] == "rect" and p.get("line") == "#22C55E")
    fit = (scene.get("fit") or {}).get("scale", 1.0)
    assert abs(rect["x"] - (left + 100 * scale)) < 2 / max(fit, 0.1)


def test_user_skill_still_applies_when_slot_is_default(tmp_path):
    import_skill_markdown(
        "house.md", "---\nname: house\nsteps: [designer]\n---\nQUY-TAC-NHA-MAY-X\n", user_skills_dir=tmp_path)
    skill = get_skill_for_step(
        "designer", user_skills_dir=tmp_path, skill_assignments=dict(DEFAULT_SKILL_ASSIGNMENTS))
    assert "QUY-TAC-NHA-MAY-X" in skill.content


def test_designer_prompt_loads_only_needed_cards():
    prompt = compose_system_prompt("designer", "SKILL", outline="| 1 | cover |\n| 2 | image-caption | AI Vision")
    assert "THẺ `image-caption`" in prompt and "THẺ `cover`" in prompt
    assert "THẺ `timeline`" not in prompt and "LĨNH VỰC: AI VISION" in prompt
    assert "LUẬT LÕI" in compose_system_prompt("writer", "SKILL")


def test_small_measurements_are_not_rounded_away():
    from app.graphics import _fmt_num
    assert [_fmt_num(v) for v in (0.04, 0.05, 23.6, 12.0)] == ["0.04", "0.05", "23.6", "12"]


def test_speaker_notes_are_checked_too():
    plan = {"slides": [{"layout": "two-col", "title": "Kết quả", "notes": "Recall 97,3%"}]}
    refs = [{"name": "a.txt", "text": "Recall 90%", "enabled": True}]
    apply_evidence_guard(plan, references=refs, user_texts=[], mode="create_from_files")
    assert plan["slides"][0]["notes"] == "Recall [?]%"


def test_export_zip_has_no_local_paths_and_never_overwrites(tmp_path):
    import io
    import zipfile

    from app.pptx_export import export_report_to_disk

    photo = tmp_path / "thu-muc-rieng" / "cam01.png"
    photo.parent.mkdir()
    Image.new("RGB", (64, 48), "black").save(photo)
    plan = normalize_slide_plan({"title": "T", "slides": [
        {"layout": "image-caption", "title": "Ảnh", "image_path": str(photo)}]})
    out = tmp_path / "out"
    first = export_report_to_disk(out, plan)["files"]
    second = export_report_to_disk(out, plan)["files"]
    assert first != second
    with zipfile.ZipFile(first[0]) as z:
        for name in z.namelist():
            blobs = [z.read(name)]
            if name.endswith(".pptx"):
                with zipfile.ZipFile(io.BytesIO(blobs[0])) as inner:
                    blobs = [inner.read(n) for n in inner.namelist()]
            assert not any(b"thu-muc-rieng" in blob for blob in blobs), name
