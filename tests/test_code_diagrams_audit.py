"""Sơ đồ code (flow) + rà soát đồng bộ kind/prompt/skill/design-system."""
import io
from pathlib import Path

from pptx import Presentation

from app.design_system import ARCHETYPE_MAP
from app.graphics import GRAPHIC_KINDS, compile_scene, sample_code_deck
from app.pptx_export import export_pptx_bytes
from app.templates import resolve_theme

CODE_KINDS = ("code_flowchart", "sequence_diagram", "class_diagram",
              "state_diagram", "erd_diagram", "call_graph", "folder_tree",
              "error_flow")
ROOT = Path(__file__).resolve().parent.parent


def _scene(kind, spec=None):
    theme = resolve_theme("technical-blueprint")
    slide = {"layout": "graphic", "title": f"Mẫu {kind}",
             "conclusion": "Kiểm tra bố cục mặc định",
             "graphic_spec": {"kind": kind, **(spec or {})}, "source": "Mẫu"}
    return compile_scene(slide, theme)


def test_all_code_diagram_kinds_qc_pass_with_defaults():
    for kind in CODE_KINDS:
        assert kind in GRAPHIC_KINDS
        scene = _scene(kind)
        assert scene["kind"] == kind
        assert scene["qc"]["passed"], (kind, scene["qc"])
        assert len(scene["primitives"]) >= 15


def test_code_diagram_custom_data_and_branch_labels():
    scene = _scene("code_flowchart", {
        "steps": [
            {"id": "A", "type": "start", "label": "Bắt đầu"},
            {"id": "B", "type": "decision", "label": "Còn mục?"},
            {"id": "C", "type": "process", "label": "handle(item)"},
            {"id": "D", "type": "end", "label": "Kết thúc"}],
        "edges": [
            {"from": "A", "to": "B", "label": "", "flow": "control"},
            {"from": "B", "to": "C", "label": "Còn", "flow": "control"},
            {"from": "C", "to": "B", "label": "lặp", "flow": "feedback"},
            {"from": "B", "to": "D", "label": "Hết", "flow": "control"}]})
    texts = [p.get("text") or "" for p in scene["primitives"]]
    assert scene["qc"]["passed"], scene["qc"]
    assert any("handle(item)" in t for t in texts)
    assert any(t == "Hết" for t in texts)


def test_sample_code_deck_wysiwyg_pptx():
    deck = sample_code_deck()
    theme = resolve_theme(deck["theme"])
    scenes = [compile_scene(s, theme, number=i + 1, total=3)
              for i, s in enumerate(deck["slides"])]
    assert [s["kind"] for s in scenes] == [
        "code_flowchart", "sequence_diagram", "erd_diagram"]
    assert all(s["qc"]["passed"] for s in scenes)
    prs = Presentation(io.BytesIO(export_pptx_bytes(deck)))
    assert len(prs.slides) == 3
    for slide, scene in zip(prs.slides, scenes):
        texts = [p for p in scene["primitives"] if p.get("text")]
        boxes = [sh for sh in slide.shapes
                 if sh.has_text_frame and sh.text_frame.text.strip()]
        assert len(boxes) >= len(texts) - 2


def test_code_kinds_synced_across_app_skill_and_prompt():
    variants = ARCHETYPE_MAP["graphic_art"]["variants"]
    pipeline = (ROOT / "app" / "pipeline.py").read_text(encoding="utf-8")
    design_skill = (ROOT / "skills" / "04-presentation-design.md").read_text(encoding="utf-8")
    analysis_skill = (ROOT / "skills" / "02-data-analysis.md").read_text(encoding="utf-8")
    for kind in CODE_KINDS:
        assert kind in variants, kind
        assert kind in pipeline, kind
        assert kind in design_skill, kind
        assert kind in analysis_skill, kind
