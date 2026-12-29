"""Template-first Scene Compiler + live view realtime (29/12/2026)."""
import json

from app.graphics import compile_scene
from app.live_stream import SlideStreamExtractor, changed_blocks
from app.pipeline import normalize_slide, normalize_slide_plan
from app.template_first import (
    ASSET_LIBRARY, ICON_LIBRARY, LAYOUT_LIBRARY, apply_template_first,
    designer_slot_prompt, enforce_slot_budgets, ghost_deck_prompt,
    sample_mature_deck, shortlist_layouts,
)
from app.templates import resolve_theme


def test_layout_library_and_shortlist():
    assert len(LAYOUT_LIBRARY) >= 18
    assert shortlist_layouts({}, 0, 10) == ["cover"]
    assert shortlist_layouts({"kpis": [{"label": "x"}]}, 2, 10)[0] == "kpi"
    assert shortlist_layouts({"chart": {"series": [1]}}, 2, 10)[0] == "chart"
    assert shortlist_layouts({"role": "section"}, 3, 10)[0] == "section"
    assert "factory" in ICON_LIBRARY and "ink-panel" in ASSET_LIBRARY


def test_slot_budgets_hard():
    slide = {"layout": "kpi", "title": "x" * 200, "conclusion": "y" * 300,
             "bullets": ["z" * 200] * 9, "kpis": [{}] * 7}
    out, fixes = enforce_slot_budgets(slide)
    assert len(out["title"]) <= 93 and len(out["conclusion"]) <= 151
    assert len(out["bullets"]) == 3 and all(len(b) <= 97 for b in out["bullets"])
    assert len(out["kpis"]) == 4 and fixes


def test_freeform_frozen_and_rhythm():
    slides = [{"layout": "cover", "title": "Bìa", "graphics": [{"type": "rect"}]}] + [
        {"layout": "agenda", "title": f"Mục {i}", "bullets": ["a", "b"],
         "icon_id": "khong-co", "asset_id": "la"} for i in range(4)]
    out, report = apply_template_first(slides)
    assert report["freeform_dropped"] == 1
    assert all("graphics" not in s for s in out)
    assert all(s["icon_id"] in ICON_LIBRARY for s in out)
    assert all(s["asset_id"] in ASSET_LIBRARY for s in out)
    layouts = [s["layout"] for s in out[1:]]
    assert not (layouts[0] == layouts[1] == layouts[2] == layouts[3])


def test_normalize_drops_model_graphics_keeps_user_blocks():
    s = normalize_slide({"layout": "kpi", "title": "T",
                         "graphics": [{"type": "rect", "x": 1}],
                         "scene_added": [{"type": "text", "text": "tay"}],
                         "icon_id": "gauge", "asset_id": "ink-panel"}, 1)
    assert "graphics" not in s
    assert s["scene_added"] and s["icon_id"] == "gauge"


def test_sample_mature_deck_scenes_qc():
    deck = sample_mature_deck()
    theme = resolve_theme(deck["theme"])
    assert len(deck["slides"]) == 10
    layouts = [s["layout"] for s in deck["slides"]]
    assert layouts[0] == "cover" and "section" in layouts and layouts[-1] == "conclusion"
    for i, s in enumerate(deck["slides"], 1):
        scene = compile_scene(s, theme, number=i, total=10)
        assert scene["qc"]["passed"], (i, scene["qc"])
        assert scene["primitives"]


def test_prompts_template_first():
    assert "GHOST DECK" in ghost_deck_prompt("brief", 8)
    prompt = designer_slot_prompt()
    assert "đóng băng freeform" in prompt and "icon_id" in prompt


def test_stream_extractor_incremental_slides():
    deck = sample_mature_deck()
    payload = json.dumps({"slides": deck["slides"][:4]}, ensure_ascii=False)
    ex = SlideStreamExtractor()
    seen, partials = [], []
    for i in range(0, len(payload), 37):  # stream chậm từng mẩu nhỏ
        got = ex.feed(payload[i:i + 37])
        seen.extend(got["slides"])
        if got["partial"].get("blocks"):
            partials.append(got["partial"])
    assert [s["layout"] for s in seen] == ["cover", "agenda", "kpi", "chart"]
    assert partials and partials[0]["slide_index"] == 0
    # Slide hoàn chỉnh đầu tiên phải xuất hiện TRƯỚC khi stream kết thúc.
    ex2 = SlideStreamExtractor()
    first_at = None
    for i in range(0, len(payload), 37):
        if ex2.feed(payload[i:i + 37])["slides"]:
            first_at = i
            break
    assert first_at is not None and first_at < len(payload) * 0.6


def test_changed_blocks():
    before = {"title": "Cũ", "bullets": ["a"]}
    after = {"title": "Mới", "bullets": ["a"], "kpis": [{"label": "x"}]}
    assert changed_blocks(before, after) == ["Tiêu đề", "KPI"]


def test_normalize_plan_applies_template_first():
    plan = normalize_slide_plan({"title": "T", "slides": [
        {"layout": "cover", "title": "Bìa " + "x" * 120},
        {"layout": "khong-ton-tai", "title": "Slide 2", "bullets": ["a"]}]})
    assert len(plan["slides"][0]["title"]) <= 93
    assert plan["slides"][1]["layout"] in LAYOUT_LIBRARY


def test_visual_intent_bridge_compiles_and_feedback():
    from app.template_first import (
        compile_visual_intent, normalize_visual_intent, scene_feedback_for_model,
        visual_intent_prompt,
    )
    slide = {"layout": "agenda", "title": "Phế phẩm giảm 2,9 điểm",
             "chart": {"series": [{"name": "x", "values": [1]}]},
             "visual_intent": {"focal": "chart", "hero_visual": "ranked_chart",
                               "block_relation": "evidence_rail",
                               "contrast": "dramatic", "mood": "technical",
                               "rhythm": "dense", "density": "dense",
                               "emphasis": "warning"}}
    comp = compile_visual_intent(slide, 2, 8)
    assert comp["layout"] == "chart" and comp["variant"] == "editorial"
    assert comp["asset_id"] == "blueprint-grid" and comp["rationale"]
    # Ý tưởng thiếu dữ liệu: app đổi layout và giải thích cho Qwen hiểu.
    bad = compile_visual_intent(
        {"title": "T", "visual_intent": {"hero_visual": "kpi_sparkline"}}, 2, 8)
    assert bad["layout"] != "kpi" and "thiếu dữ liệu" in " ".join(bad["rationale"])
    assert normalize_visual_intent({"focal": "la"})["focal"] == "action_title"
    deck = sample_mature_deck()
    fb = scene_feedback_for_model(deck["slides"])
    assert "KẾT QUẢ BIÊN DỊCH" in fb and "visual_intent" in fb
    assert "CẦU NỐI SÁNG TẠO" in visual_intent_prompt()
    out, _ = apply_template_first([{"layout": "cover", "title": "Bìa"}, slide])
    assert out[1]["layout"] == "chart" and out[1]["visual_intent"]["focal"] == "chart"
