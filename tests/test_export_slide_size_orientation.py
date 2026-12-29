"""Khổ xuất/live view: orientation cũ không hoán đổi, scene không méo."""
import io
import zipfile
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches

from app.design_system import resolve_theme
from app.graphics import compile_scene, render_scene_png_bytes
from app.pptx_export import export_pptx_bytes, export_pptx_to_zip_bytes
from app.settings import SLIDE_SIZE_PRESETS, ReportSettings
from app.templates import build_demo_slide_plan

SIZES = ["16:9", "4:3", "16:10", "a4_landscape", "a4_portrait"]
PLAN = {
    "title": "Kiểm tra khổ",
    "theme": "editorial-executive",
    "slides": [build_demo_slide_plan()["slides"][2]],
}


def _dims(raw: bytes) -> tuple[float, float]:
    prs = Presentation(io.BytesIO(raw))
    return prs.slide_width / Inches(1), prs.slide_height / Inches(1)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("stale", ["portrait", "landscape"])
def test_stale_orientation_never_swaps_preset_pptx_and_zip(size, stale):
    # Tái hiện lỗi thật: chọn A4 dọc để lại orientation=portrait, rồi chuyển
    # sang 16:9/A4 ngang vẫn xuất dọc.
    settings = ReportSettings.from_dict({"slide_size": size, "orientation": stale})
    exp = SLIDE_SIZE_PRESETS[size]
    assert settings.get_slide_dimensions_inches() == pytest.approx(
        (exp["width"], exp["height"]), abs=0.01)
    assert settings.orientation == ("portrait" if exp["height"] > exp["width"] else "landscape")

    w, h = _dims(export_pptx_bytes(PLAN, settings=settings))
    assert (w, h) == pytest.approx((exp["width"], exp["height"]), abs=0.02)

    zb, _name = export_pptx_to_zip_bytes(PLAN, settings=settings)
    with zipfile.ZipFile(io.BytesIO(zb)) as z:
        inner = [n for n in z.namelist() if n.endswith(".pptx")][0]
        w, h = _dims(z.read(inner))
    assert (w, h) == pytest.approx((exp["width"], exp["height"]), abs=0.02)


def test_switching_from_a4_portrait_to_landscape_sizes():
    cur = ReportSettings.from_dict({"slide_size": "a4_portrait"}).to_dict()
    assert cur["orientation"] == "portrait"
    for size in ("16:9", "a4_landscape"):
        cur = ReportSettings.from_dict({**cur, "slide_size": size}).to_dict()
        exp = SLIDE_SIZE_PRESETS[size]
        assert cur["orientation"] == "landscape"
        assert ReportSettings.from_dict(cur).get_slide_dimensions_inches() == pytest.approx(
            (exp["width"], exp["height"]), abs=0.01)


@pytest.mark.parametrize("data,exp", [
    ({"slide_size": "custom", "custom_width": 30, "custom_height": 20,
      "custom_unit": "cm", "orientation": "portrait"}, (30 / 2.54, 20 / 2.54)),
    ({"slide_size": "custom", "custom_width": 20, "custom_height": 30,
      "custom_unit": "cm", "orientation": "landscape"}, (20 / 2.54, 30 / 2.54)),
    ({"slide_size": "custom", "custom_width": 12, "custom_height": 9,
      "custom_unit": "in", "orientation": "portrait"}, (12, 9)),
])
def test_custom_width_height_are_authoritative(data, exp):
    settings = ReportSettings.from_dict(data)
    assert settings.get_slide_dimensions_inches() == pytest.approx(exp, abs=0.01)
    assert _dims(export_pptx_bytes(PLAN, settings=settings)) == pytest.approx(exp, abs=0.02)


@pytest.mark.parametrize("size", SIZES + ["custom"])
def test_live_scene_uniform_fit_no_distortion(size):
    data = {"slide_size": size, "orientation": "portrait"}
    if size == "custom":
        data.update(custom_width=24, custom_height=30, custom_unit="cm")
    settings = ReportSettings.from_dict(data)
    slide_w, slide_h = settings.get_slide_dimensions_inches()
    theme = resolve_theme(PLAN["theme"])
    base = compile_scene(PLAN["slides"][0], theme, number=1, total=1)
    scene = compile_scene(PLAN["slides"][0], theme, number=1, total=1,
                          slide_w_in=slide_w, slide_h_in=slide_h)
    assert scene["canvas"] == {"w": round(slide_w * 120, 2), "h": round(slide_h * 120, 2)}
    fit = scene["fit"]
    if slide_h > slide_w * 1.05:
        # Khổ dọc (A4 portrait / custom dọc): biên dịch bố cục dọc riêng lấp đầy trang, không co bé lơ lửng giữa trang.
        assert fit.get("mode") == "portrait"
        assert fit["scale"] == pytest.approx(1.0, abs=0.01)
        assert scene["qc"]["passed"], scene["qc"]
        ys = [p["y"] + p["h"] for p in scene["primitives"] if p.get("text")]
        assert max(ys) >= scene["canvas"]["h"] * 0.72
    else:
        assert fit["scale"] == pytest.approx(min(slide_w / 13.333, slide_h / 7.5), abs=0.01)
        # Mọi khối nội dung giữ nguyên tỉ lệ w/h và cỡ chữ co cùng một hệ số (trừ nền/dải bleed phủ chạm mép).
        base_by_id = {p["id"]: p for p in base["primitives"]}
        for p in scene["primitives"]:
            b = base_by_id[p["id"]]
            if (b["w"] >= 1596 and b["h"] >= 896) or b.get("bleed"):
                continue
            assert p["w"] / p["h"] == pytest.approx(b["w"] / b["h"], rel=0.01)
            if b.get("font_size"):
                assert p["font_size"] == pytest.approx(b["font_size"] * fit["scale"], rel=0.12)
    # PNG live view đúng tỉ lệ khổ xuất.
    from PIL import Image
    img = Image.open(io.BytesIO(render_scene_png_bytes(scene, width=800)))
    assert img.width / img.height == pytest.approx(slide_w / slide_h, rel=0.01)


def test_source_pptx_export_uses_selected_size():
    src = Presentation()
    src.slide_width, src.slide_height = Inches(10), Inches(7.5)
    slide = src.slides.add_slide(src.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text_frame.text = "Gốc"
    buf = io.BytesIO(); src.save(buf)
    plan = {"title": "Sửa", "theme": "editorial-executive", "slides": [
        {"layout": "cover", "title": "Gốc", "original_slide_index": 0, "edited": False}]}
    settings = ReportSettings.from_dict({"slide_size": "a4_landscape", "orientation": "portrait"})
    assert _dims(export_pptx_bytes(
        plan, source_pptx_bytes=buf.getvalue(), settings=settings)) == pytest.approx(
            (11.693, 8.268), abs=0.02)


def test_qml_live_view_uniform_mapping_and_actual_ratio():
    qml = Path("app/ui/qml/SlidePreview.qml").read_text(encoding="utf-8")
    main = Path("app/ui/qml/Main.qml").read_text(encoding="utf-8")
    assert "var sFit = Math.min(width / cw, height / ch)" in qml
    assert "var sx = sFit, sy = sFit" in qml
    assert "slide_aspect_ratio" in main
