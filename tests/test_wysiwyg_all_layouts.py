"""WYSIWYG một scene cho MỌI layout + nhúng font (lỗi user 17:25 29/12/2026)."""
import io
import json
import zipfile
from pathlib import Path

from pptx import Presentation

from app.graphics import compile_scene, render_scene_png_bytes
from app.pptx_export import export_pptx_bytes
from app.settings import ReportSettings
from app.templates import resolve_theme

GOLDEN = ["tests/golden_samples/golden_industrial_deck.json",
          "tests/golden_samples/golden_technical_deck.json"]


def _decks():
    return [json.loads(Path(f).read_text(encoding="utf-8")) for f in GOLDEN]


def test_every_layout_compiles_to_scene_qc_pass():
    for deck in _decks():
        theme = resolve_theme(deck.get("theme"))
        for i, slide in enumerate(deck["slides"]):
            scene = compile_scene(slide, theme, number=i + 1, total=len(deck["slides"]))
            assert scene["primitives"], slide["layout"]
            assert scene["qc"]["passed"], (slide["layout"], scene["qc"]["issues"])


def test_export_text_matches_scene_text_every_slide():
    for deck in _decks():
        theme = resolve_theme(deck.get("theme"))
        prs = Presentation(io.BytesIO(export_pptx_bytes(deck)))
        assert len(prs.slides) == len(deck["slides"])
        for i, (slide, pptx_slide) in enumerate(zip(deck["slides"], prs.slides)):
            scene = compile_scene(slide, theme, number=i + 1, total=len(deck["slides"]))
            scene_texts = sorted(p["text"].replace("\n", " ") for p in scene["primitives"] if p.get("text"))
            pptx_texts = sorted(
                sh.text_frame.text.replace("\n", " ").replace("\x0b", " ")
                for sh in pptx_slide.shapes if sh.has_text_frame and sh.text_frame.text)
            # PPTX giữ đúng các dòng đã ngắt trong scene (_lines)
            expected = sorted(" ".join(p.get("_lines") or [p["text"]]) for p in scene["primitives"] if p.get("text"))
            assert pptx_texts == expected, slide["layout"]


def test_scene_canvas_follows_slide_size():
    slide = {"layout": "kpi", "title": "KPI", "kpis": [{"label": "OEE", "value": "80", "unit": "%"}]}
    theme = resolve_theme(None)
    for w, h in [(13.333, 7.5), (10.0, 7.5), (8.268, 11.693)]:
        scene = compile_scene(slide, theme, slide_w_in=w, slide_h_in=h)
        assert abs(scene["canvas"]["w"] - w * 120) < 1
        assert abs(scene["canvas"]["h"] - h * 120) < 1
        assert render_scene_png_bytes(scene)[:8] == b"\x89PNG\r\n\x1a\n"
    deck = {"title": "T", "slides": [slide]}
    prs = Presentation(io.BytesIO(export_pptx_bytes(
        deck, settings=ReportSettings(slide_size="4:3"))))
    assert abs(prs.slide_width / 914400 - 10.0) < 0.01


def test_no_embedded_fonts_in_pptx():
    # Nhúng font gây 'Cannot be installed' trên máy công ty: cấm tuyệt đối.
    deck = _decks()[0]
    z = zipfile.ZipFile(io.BytesIO(export_pptx_bytes(deck)))
    assert not [n for n in z.namelist() if n.startswith("ppt/fonts/")]
    pres = z.read("ppt/presentation.xml").decode()
    assert "embeddedFontLst" not in pres and "embedTrueTypeFonts" not in pres
    assert "fntdata" not in z.read("[Content_Types].xml").decode()
