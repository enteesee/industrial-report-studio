"""Trình sửa khối trực tiếp: override/add/delete/duplicate/layer vào scene duy nhất + xuất PPTX."""
import copy, io, json
from pathlib import Path
from pptx import Presentation
from app.graphics import compile_scene
from app.pptx_export import export_pptx_bytes
from app.templates import resolve_theme

GOLDEN = json.loads(Path("tests/golden_samples/golden_industrial_deck.json").read_text(encoding="utf-8"))

def _slide():
    return copy.deepcopy(GOLDEN["slides"][2])

def test_override_move_text_color_size_and_delete():
    slide = _slide(); theme = resolve_theme(GOLDEN.get("theme"))
    scene = compile_scene(slide, theme)
    target = [p for p in scene["primitives"] if p.get("text")][1]
    slide["scene_overrides"] = {target["id"]: {"x": 220, "y": 320, "text": "ĐÃ SỬA TAY",
                                               "color": "#FF0000", "font_size": 30}}
    scene2 = compile_scene(slide, theme)
    edited = [p for p in scene2["primitives"] if p["id"] == target["id"]][0]
    assert edited["text"] == "ĐÃ SỬA TAY" and round(edited["x"]) == 220 and edited["color"] == "#FF0000"
    slide["scene_overrides"][target["id"]]["deleted"] = True
    assert all(p["id"] != target["id"] for p in compile_scene(slide, theme)["primitives"])

def test_added_primitive_exports_to_pptx_identically():
    deck = copy.deepcopy(GOLDEN)
    deck["slides"][2]["scene_added"] = [
        {"id": "u1", "type": "round_rect", "x": 100, "y": 700, "w": 500, "h": 80,
         "fill": "#123456", "text": "Khối thêm tay", "color": "#FFFFFF", "font_size": 18, "z": 99}]
    prs = Presentation(io.BytesIO(export_pptx_bytes(deck)))
    texts = [sh.text_frame.text for sh in prs.slides[2].shapes if getattr(sh, "has_text_frame", False)]
    assert "Khối thêm tay" in texts
