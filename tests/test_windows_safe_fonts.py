"""Font Windows an toàn, không nhúng font, đổi font live view đổi ngay.

Hồi quy lỗi user 29/12/2026: xuất file 'Cannot be installed' không mở
được (font nhúng) + chỉnh font live view không thay đổi.
"""
import io
import json
import zipfile

from pptx import Presentation

from app.fonts import WINDOWS_SAFE_FONTS, safe_font_name
from app.graphics import compile_scene
from app.pptx_export import export_pptx_bytes
from app.settings import ReportSettings
from app.templates import THEME_PRESETS, apply_settings_to_theme, resolve_theme

SLIDE = {"layout": "kpi", "title": "Hiệu suất dây chuyền",
         "conclusion": "OEE đạt mục tiêu kỳ đo.",
         "kpis": [{"label": "OEE", "value": "87,4%", "delta": "+2,1"}]}


def test_safe_font_mapping():
    assert safe_font_name("Calibri") == "Calibri"
    assert safe_font_name("times new roman") == "Times New Roman"
    assert safe_font_name("Be Vietnam Pro") == "Calibri"
    assert safe_font_name("Inter") == "Segoe UI"
    assert safe_font_name("JetBrains Mono", "mono") == "Consolas"
    assert safe_font_name("Font La XYZ") == "Calibri"
    assert safe_font_name("", "mono") == "Consolas"


def test_all_themes_windows_safe():
    for theme in THEME_PRESETS.values():
        assert theme["font_family"] in WINDOWS_SAFE_FONTS
        assert theme["mono_font"] in WINDOWS_SAFE_FONTS
    custom = resolve_theme({"id": "x", "font_family": "Be Vietnam Pro",
                            "title_font_family": "Inter",
                            "mono_font": "JetBrains Mono"})
    assert (custom["font_family"], custom["title_font_family"],
            custom["mono_font"]) == ("Calibri", "Segoe UI", "Consolas")


def test_export_no_embedded_font_and_safe_names_only():
    settings = ReportSettings(font_family="Be Vietnam Pro",
                              title_font_family="Inter",
                              mono_font="JetBrains Mono")
    # Lựa chọn cũ tự ánh xạ ngay ở settings
    assert (settings.font_family, settings.title_font_family,
            settings.mono_font) == ("Calibri", "Segoe UI", "Consolas")
    plan = {"title": "Báo cáo", "theme": "editorial-executive",
            "slides": [SLIDE]}
    data = export_pptx_bytes(plan, settings=settings)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert not any(n.startswith("ppt/fonts/") for n in z.namelist())
        assert "fntdata" not in z.read("[Content_Types].xml").decode()
        pres = z.read("ppt/presentation.xml").decode()
        assert "embeddedFontLst" not in pres
        assert "embedTrueTypeFonts" not in pres
    prs = Presentation(io.BytesIO(data))  # mở lại được
    names = {r.font.name for sh in prs.slides[0].shapes if sh.has_text_frame
             for para in sh.text_frame.paragraphs for r in para.runs
             if r.text.strip() and r.font.name}
    assert names and names <= set(WINDOWS_SAFE_FONTS)


def test_scene_fonts_safe_and_change_with_settings():
    def fonts_of(settings):
        theme = apply_settings_to_theme(
            resolve_theme("editorial-executive"), settings)
        scene = compile_scene(SLIDE, theme)
        return {p.get("font") for p in scene["primitives"] if p.get("text")}
    before = fonts_of({})
    after = fonts_of({"font_family": "Times New Roman",
                      "title_font_family": "Times New Roman",
                      "mono_font": "Courier New"})
    assert before <= set(WINDOWS_SAFE_FONTS)
    assert "Times New Roman" in after and "Courier New" in after
    assert before != after


def test_bridge_font_list_and_live_revision():
    qml = open("app/ui/qml/SlidePreview.qml", encoding="utf-8").read()
    assert "onSceneRevisionChanged: requestPaint()" in qml
    src = open("app/ui/bridge.py", encoding="utf-8").read()
    assert "WINDOWS_SAFE_FONTS" in src and "Windows có sẵn" in src
    assert "self._scene_cache.clear()" in src
    assert "self._scene_revision += 1" in src


def test_bridge_update_font_changes_selected_slide_scene(tmp_path, monkeypatch):
    monkeypatch.setenv("IRS_CONFIG_DIR", str(tmp_path))
    from app.ui.bridge import StudioBridge
    bridge = StudioBridge()
    bridge._project["slide_plan"] = {
        "title": "T", "theme": "editorial-executive", "slides": [dict(SLIDE)]}
    bridge._selected_slide_index = 0
    before = bridge.selectedSlide
    rev_before = before.get("scene_revision", 0)
    fonts_before = {p.get("font") for p in before["scene"]["primitives"]
                    if p.get("text")}
    bridge.updateReportSettings(json.dumps(
        {"font_family": "Times New Roman",
         "title_font_family": "Times New Roman",
         "mono_font": "Courier New", "slide_font_scale": 1.3}))
    after = bridge.selectedSlide
    fonts_after = {p.get("font") for p in after["scene"]["primitives"]
                   if p.get("text")}
    assert after["scene_revision"] > rev_before
    assert "Times New Roman" in fonts_after
    assert fonts_before != fonts_after
    sizes_before = max(p["font_size"] for p in before["scene"]["primitives"]
                       if p.get("text"))
    sizes_after = max(p["font_size"] for p in after["scene"]["primitives"]
                      if p.get("text"))
    assert sizes_after > sizes_before
    listed = {f["id"] for f in bridge.fontFamilies if f["id"]}
    assert listed == set(WINDOWS_SAFE_FONTS)
