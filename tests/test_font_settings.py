"""Cài đặt font: chính/phụ/mono + cỡ cơ sở + phóng chữ, live view = PPTX."""
import io
import zipfile

from pptx import Presentation

from app.graphics import compile_scene
from app.pptx_export import export_pptx_bytes
from app.settings import ReportSettings
from app.templates import apply_settings_to_theme, resolve_theme

SLIDE = {"layout": "kpi", "title": "Hiệu suất dây chuyền",
         "conclusion": "OEE đạt mục tiêu kỳ đo.",
         "kpis": [{"label": "OEE", "value": "87,4%", "delta": "+2,1"}]}


def _theme(settings):
    return apply_settings_to_theme(resolve_theme("editorial-executive"), settings)


def test_settings_roundtrip_and_clamp():
    s = ReportSettings.from_dict({
        "font_family": "Verdana", "title_font_family": "Arial",
        "mono_font": "Consolas", "base_font_size": 16, "slide_font_scale": 9})
    assert (s.font_family, s.title_font_family, s.mono_font) == ("Verdana", "Arial", "Consolas")
    assert s.base_font_size == 16 and s.slide_font_scale == 1.4
    d = ReportSettings.from_dict(s.to_dict())
    assert d.to_dict() == s.to_dict()
    assert ReportSettings().base_font_size == 0  # theo theme
    assert ReportSettings.from_dict({"base_font_size": "x"}).base_font_size == 0


def test_font_overrides_and_scale_in_scene():
    base = compile_scene(SLIDE, _theme({}))
    theme = _theme({"font_family": "Verdana", "title_font_family": "Arial",
                    "mono_font": "Consolas", "base_font_size": 16,
                    "slide_font_scale": 1.2})
    assert theme["font_family"] == "Verdana"
    assert theme["title_font_family"] == "Arial"
    assert theme["mono_font"] == "Consolas"
    assert theme["base_font_size"] == 16
    # theme gốc base 13 -> factor = 16/13 * 1.2
    assert abs(theme["font_size_factor"] - (16 / 13) * 1.2) < 0.001
    scene = compile_scene(SLIDE, theme)
    fonts = {p.get("font") for p in scene["primitives"] if p.get("text")}
    assert "Verdana" in fonts and "Arial" in fonts and "Consolas" in fonts
    assert "JetBrains Mono" not in fonts
    pairs = [(a["font_size"], b["font_size"]) for a, b in
             zip(base["primitives"], scene["primitives"]) if a.get("text")]
    assert all(b >= a for a, b in pairs)
    assert max(b for _, b in pairs) > max(a for a, _ in pairs) * 1.15


def test_export_pptx_uses_chosen_fonts_and_sizes():
    settings = ReportSettings(font_family="Verdana", title_font_family="Arial",
                              mono_font="Consolas", base_font_size=16,
                              slide_font_scale=1.2)
    plan = {"title": "Báo cáo", "theme": "editorial-executive", "slides": [SLIDE]}
    data = export_pptx_bytes(plan, settings=settings)
    prs = Presentation(io.BytesIO(data))
    runs = [(r.text, r.font.name, r.font.size.pt if r.font.size else None)
            for sh in prs.slides[0].shapes if sh.has_text_frame
            for para in sh.text_frame.paragraphs for r in para.runs if r.text.strip()]
    names = {n for _, n, _ in runs}
    assert {"Verdana", "Arial", "Consolas"} <= names
    # KHÔNG nhúng font (lỗi Cannot be installed): không có ppt/fonts/
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert not any(n.startswith("ppt/fonts/") for n in z.namelist())
        pres = z.read("ppt/presentation.xml").decode("utf-8")
        assert "embeddedFontLst" not in pres and "embedTrueTypeFonts" not in pres
    scene = compile_scene(SLIDE, _theme(settings.to_dict()))
    scene_sizes = sorted(round(p["font_size"], 1) for p in scene["primitives"] if p.get("text"))
    pptx_sizes = sorted(round(sz, 1) for _, _, sz in runs if sz)
    assert pptx_sizes == scene_sizes


def test_reset_defaults_factor_one():
    theme = _theme({"font_family": "", "title_font_family": "", "mono_font": "",
                    "base_font_size": 0, "slide_font_scale": 1.0})
    assert theme["font_size_factor"] == 1.0
    assert theme["font_family"] == resolve_theme("editorial-executive")["font_family"]


def test_qml_font_settings_block():
    qml = open("app/ui/qml/SettingsDrawer.qml", encoding="utf-8").read()
    for needle in ("fontSettingsBlock", "fontDropdown_", "fontBaseSizeDropdown",
                   "fontScaleDropdown", "resetFontSettings", "studio.fontFamilies"):
        assert needle in qml


def test_freeform_ugly_rebuilt_deterministic():
    from app.graphics import score_scene_aesthetics
    slide = {"layout": "graphic", "title": "Quy trình kiểm tra",
             "conclusion": "Ba bước khép kín.",
             "graphics": [
                 {"type": "text", "x": 37, "y": 41, "w": 300, "h": 30,
                  "text": "Tiếp nhận mẫu", "font_size": 13.7},
                 {"type": "text", "x": 613, "y": 389, "w": 260, "h": 30,
                  "text": "Đo kiểm dung sai", "font_size": 12.3},
                 {"type": "text", "x": 211, "y": 701, "w": 280, "h": 30,
                  "text": "Kết luận đạt chuẩn", "font_size": 14.9},
                 {"type": "text", "x": 613, "y": 389, "w": 260, "h": 30,
                  "text": "Chữ chồng lên nhau", "font_size": 12.3},
                 {"type": "rect", "x": 901, "y": 123, "w": 333, "h": 211, "fill": "#FF0000"},
                 {"type": "rect", "x": 123, "y": 555, "w": 287, "h": 177, "fill": "#00FF00"},
                 {"type": "rect", "x": 1100, "y": 600, "w": 200, "h": 120, "fill": "#FF00FF"},
                 {"type": "rect", "x": 60, "y": 200, "w": 180, "h": 100, "fill": "#00FFFF"},
             ]}
    scene = compile_scene(slide, _theme({}))
    assert scene["aesthetic"]["score"] >= 70
    assert scene["aesthetic"].get("rebuilt") is True
    texts = " ".join(p.get("text") or "" for p in scene["primitives"])
    assert "Tiếp nhận mẫu" in texts  # giữ nội dung model quyết
    assert score_scene_aesthetics(scene["primitives"])["score"] >= 70
