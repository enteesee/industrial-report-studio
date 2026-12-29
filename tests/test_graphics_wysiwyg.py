"""Bộ máy đồ họa nâng cao + WYSIWYG một scene + hiệu ứng PPTX thật."""
import io
import zipfile

from pptx import Presentation
from pptx.util import Inches

from app.graphics import (
    compile_scene, normalize_animation, render_scene_png_bytes,
    sample_technical_deck, validate_graphics,
)
from app.pipeline import normalize_slide
from app.pptx_export import export_pptx_bytes
from app.templates import resolve_theme


def _deck_scenes():
    deck = sample_technical_deck()
    theme = resolve_theme(deck["theme"])
    return deck, [compile_scene(s, theme, number=i + 1, total=len(deck["slides"]))
                  for i, s in enumerate(deck["slides"])]


def test_sample_deck_scenes_qc_pass():
    _, scenes = _deck_scenes()
    assert [s["kind"] for s in scenes] == [
        "cover_art", "system_diagram", "cross_section", "donut_infographic", "process_flow"]
    for scene in scenes:
        assert scene["qc"]["passed"], scene["qc"]
        assert len(scene["primitives"]) >= 20


def test_wysiwyg_pptx_geometry_matches_scene():
    deck, scenes = _deck_scenes()
    prs = Presentation(io.BytesIO(export_pptx_bytes(deck)))
    assert len(prs.slides) == len(scenes)
    for slide, scene in zip(prs.slides, scenes):
        # Mọi primitive chữ trong scene có textbox đúng tọa độ trong PPTX.
        texts = [p for p in scene["primitives"] if p.get("text")]
        boxes = [sh for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        assert len(boxes) >= len(texts) - 2
        for p in texts[:6]:
            expect_x = p["x"] / 120.0
            assert any(abs(sh.left / Inches(1) - expect_x) < 0.03 for sh in boxes), p


def test_animation_xml_transition_and_timing():
    deck, _ = _deck_scenes()
    z = zipfile.ZipFile(io.BytesIO(export_pptx_bytes(deck)))
    xml = z.read("ppt/slides/slide2.xml").decode()
    assert "p:transition" in xml and "p:fade" in xml
    assert "p:timing" in xml and "animEffect" in xml and "mainSeq" in xml


def test_animation_disabled_and_morph():
    deck = sample_technical_deck()
    deck["slides"] = deck["slides"][:1]
    deck["slides"][0]["animation"] = {"enabled": False, "transition": "morph", "entrance": "fly_in"}
    z = zipfile.ZipFile(io.BytesIO(export_pptx_bytes(deck)))
    xml = z.read("ppt/slides/slide1.xml").decode()
    assert "p:transition" not in xml and "p:timing" not in xml
    deck["slides"][0]["animation"] = {"enabled": True, "transition": "morph", "entrance": "fly_in"}
    z = zipfile.ZipFile(io.BytesIO(export_pptx_bytes(deck)))
    xml = z.read("ppt/slides/slide1.xml").decode()
    assert "morph" in xml and "animMotion" in xml
    assert normalize_animation({"transition": "spin"})["transition"] == "fade"


def test_freeform_primitives_validate_and_qc_autofix():
    theme = resolve_theme("technical-blueprint")
    prims, issues = validate_graphics([
        {"type": "polygon", "points": [[0, 0], [400, 0], [200, 300]], "fill": "$accent"},
        {"type": "bogus", "x": 0, "y": 0},
        {"type": "text", "x": 1500, "y": 850, "w": 300, "h": 40, "text": "Chữ tràn khung kiểm tra QC",
         "font_size": 20, "color": "#FFFFFF"},
    ], theme)
    assert len(prims) == 2 and issues
    slide = {"layout": "graphic", "title": "Tự do", "graphics": [
        {"type": "rect", "x": 0, "y": 0, "w": 1600, "h": 900, "fill": "$bg"},
        {"type": "text", "x": 1500, "y": 850, "w": 300, "h": 40, "text": "Chữ tràn khung kiểm tra QC",
         "font_size": 20, "color": "#FFFFFF"},
    ]}
    scene = compile_scene(slide, theme)
    assert scene["kind"] == "freeform"
    assert scene["qc"]["fixes"]  # kẹp vào khung / sửa tương phản
    assert render_scene_png_bytes(scene)[:8] == b"\x89PNG\r\n\x1a\n"


def test_pipeline_preserves_graphics_and_animation():
    slide = normalize_slide({
        "layout": "graphic", "title": "Sơ đồ",
        "graphic_spec": {"kind": "system_diagram", "nodes": []},
        "animation": {"enabled": True, "transition": "wipe", "entrance": "fly_in"},
    }, 1)
    assert slide["layout"] == "graphic"
    assert slide["graphic_spec"]["kind"] == "system_diagram"
    assert slide["animation"]["transition"] == "wipe"


def test_all_generators_compile():
    theme = resolve_theme("swiss-industrial")
    for kind in ("cover_art", "system_diagram", "process_flow", "donut_infographic",
                 "bar_infographic", "cross_section", "timeline_graphic"):
        scene = compile_scene({"layout": "graphic", "title": "Mẫu", "conclusion": "Kết luận",
                               "graphic_spec": {"kind": kind}}, theme)
        assert scene and scene["primitives"], kind


def test_multidomain_architecture_kinds_compile_qc():
    from app.graphics import GRAPHIC_KINDS
    theme = resolve_theme("technical-blueprint")
    for kind in GRAPHIC_KINDS:
        scene = compile_scene({"layout": "graphic", "title": "Mẫu", "conclusion": "Kết luận",
                               "graphic_spec": {"kind": kind}}, theme)
        assert scene and scene["qc"]["passed"], (kind, scene["qc"])


def test_multidomain_deck_wysiwyg_export():
    from app.graphics import sample_multidomain_deck
    deck = sample_multidomain_deck()
    theme = resolve_theme(deck["theme"])
    scenes = [compile_scene(s, theme, number=i + 1, total=3)
              for i, s in enumerate(deck["slides"])]
    assert [s["kind"] for s in scenes] == [
        "ai_architecture", "optical_system", "software_architecture"]
    assert all(s["qc"]["passed"] for s in scenes)
    prs = Presentation(io.BytesIO(export_pptx_bytes(deck)))
    assert len(prs.slides) == 3
    for slide, scene in zip(prs.slides, scenes):
        texts = [p for p in scene["primitives"] if p.get("text")]
        boxes = [sh for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        assert len(boxes) >= len(texts) - 2


def test_architecture_custom_domain_composable():
    """Lĩnh vực lạ: tự đặt vùng/khối/luồng bằng bộ dùng chung, không cần mẫu cứng."""
    theme = resolve_theme("swiss-industrial")
    scene = compile_scene({"layout": "graphic", "title": "Hệ xử lý nước", "conclusion": "Tuần hoàn",
        "graphic_spec": {"kind": "architecture_diagram",
            "layers": [{"id": "in", "label": "Đầu vào"}, {"id": "treat", "label": "Xử lý"}],
            "nodes": [
                {"id": "TANK", "layer": "in", "code": "TK", "label": "Bể chứa", "icon": "drop"},
                {"id": "PUMP", "layer": "treat", "code": "P1", "label": "Bơm lọc", "icon": "motor"}],
            "edges": [{"from": "TANK", "to": "PUMP", "label": "nước thô", "flow": "material"}]}}, theme)
    assert scene["qc"]["passed"], scene["qc"]
