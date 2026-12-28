"""Tests kiểm chứng tài nguyên Redesign 2026: font Inter/JetBrains Mono + OFL, icon Lucide SVG + ISC, 6 theme WCAG, 5 skill sâu, PyInstaller spec & PPTX parity."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path

from pptx import Presentation
from PySide6.QtCore import QSize
from PySide6.QtGui import QFontDatabase, QGuiApplication

from app.design_system import ARCHETYPE_MAP, contrast_ratio
from app.pptx_export import export_pptx_bytes
from app.skills_loader import parse_agent_skill_markdown
from app.templates import THEME_PRESETS, build_demo_slide_plan
from app.ui.desktop import (
    ICON_NAME_ALIASES,
    LucideIconProvider,
    get_assets_dir,
    register_bundled_fonts,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = REPO_ROOT / "app" / "ui" / "assets" / "fonts"
ICONS_DIR = REPO_ROOT / "app" / "ui" / "assets" / "icons"
SKILLS_DIR = REPO_ROOT / "skills"


def test_bundled_fonts_and_ofl_licenses_exist_and_load() -> None:
    """Đảm bảo Inter & JetBrains Mono đóng gói thật (TTF hợp lệ) kèm đủ file license SIL OFL 1.1."""
    required_fonts = [
        "Inter-Regular.ttf",
        "Inter-Medium.ttf",
        "Inter-SemiBold.ttf",
        "Inter-Bold.ttf",
        "JetBrainsMono-Regular.ttf",
        "JetBrainsMono-Medium.ttf",
        "JetBrainsMono-SemiBold.ttf",
        "JetBrainsMono-Bold.ttf",
    ]
    for fname in required_fonts:
        fpath = FONTS_DIR / fname
        assert fpath.exists(), f"Thiếu font đóng gói: {fpath}"
        raw = fpath.read_bytes()
        assert len(raw) > 50_000, f"Font quá nhỏ bất thường: {fname}"
        assert raw[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"), f"Header TTF/OTF không hợp lệ: {fname}"

    for lic_name in ("OFL-Inter.txt", "OFL-JetBrainsMono.txt"):
        lic_path = FONTS_DIR / lic_name
        assert lic_path.exists(), f"Thiếu file license font: {lic_name}"
        lic_txt = lic_path.read_text(encoding="utf-8")
        assert "SIL OPEN FONT LICENSE Version 1.1" in lic_txt

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    _app = QGuiApplication.instance() or QGuiApplication([])
    loaded = register_bundled_fonts()
    assert "Inter" in loaded
    assert "JetBrains Mono" in loaded
    all_families = set(QFontDatabase.families())
    assert "Inter" in all_families
    assert "JetBrains Mono" in all_families


def test_bundled_lucide_svg_icons_and_isc_license() -> None:
    """Đảm bảo toàn bộ icon SVG Lucide trong ICON_NAME_ALIASES đều tồn tại, hợp lệ và có LICENSE-Lucide.txt."""
    lic_path = ICONS_DIR / "LICENSE-Lucide.txt"
    assert lic_path.exists(), "Thiếu LICENSE-Lucide.txt"
    lic_txt = lic_path.read_text(encoding="utf-8")
    assert "ISC License" in lic_txt

    svg_files = list(ICONS_DIR.glob("*.svg"))
    assert len(svg_files) >= 35

    for alias, target_name in ICON_NAME_ALIASES.items():
        svg_path = ICONS_DIR / f"{target_name}.svg"
        assert svg_path.exists(), f"Alias '{alias}' trỏ tới SVG thiếu: {svg_path.name}"
        content = svg_path.read_text(encoding="utf-8")
        assert "<svg" in content and "</svg>" in content

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    _app = QGuiApplication.instance() or QGuiApplication([])
    provider = LucideIconProvider(ICONS_DIR)
    for icon_key in ("edit", "file", "chat", "translate", "chevron-down", "check", "export", "settings", "sun", "moon"):
        img = provider.requestImage(f"{icon_key}?color=%23F08024&sw=1.75", QSize(), QSize(32, 32))
        assert not img.isNull()
        assert img.width() == 32 and img.height() == 32


def test_six_themes_wcag_contrast_chart_palettes_and_bundled_fonts() -> None:
    """Kiểm định cả 6 theme: tương phản WCAG >= 4.5:1, chart_palette phân biệt, mặc định Inter + JetBrains Mono."""
    assert len(THEME_PRESETS) == 6
    for tid, theme in THEME_PRESETS.items():
        bg_ratio = contrast_ratio(theme["text_color"], theme["bg_color"])
        surf_ratio = contrast_ratio(theme["text_color"], theme["surface_color"])
        assert bg_ratio >= 7.0, f"Theme {tid} tương phản text/bg chưa đủ sắc ({bg_ratio}:1)"
        assert surf_ratio >= 7.0, f"Theme {tid} tương phản text/surface chưa đủ sắc ({surf_ratio}:1)"
        palette = theme.get("chart_palette") or []
        assert len(palette) >= 5, f"Theme {tid} thiếu chart_palette ≥ 5 màu"
        assert len(set(palette)) == len(palette), f"Theme {tid} có màu trùng trong chart_palette"
        assert theme["font_family"] == "Inter"
        assert theme["mono_font"] == "JetBrains Mono"


def test_five_redesigned_skills_depth_structure_and_zero_warnings() -> None:
    """5 skill viết lại sâu (≥150 dòng/skill), hợp lệ YAML frontmatter, 0 lỗi, 0 cảnh báo."""
    skill_files = sorted(SKILLS_DIR.glob("0[1-5]-*.md"))
    assert len(skill_files) == 5
    for p in skill_files:
        raw = p.read_text(encoding="utf-8")
        line_count = len(raw.splitlines())
        assert 150 <= line_count <= 320, f"{p.name} có {line_count} dòng (ngoài dải mục tiêu 150-300)"
        parsed = parse_agent_skill_markdown(raw, p.name)
        assert parsed["valid"] is True, f"{p.name} lỗi: {parsed['errors']}"
        assert parsed["has_frontmatter"] is True
        assert parsed["warnings"] == [], f"{p.name} còn cảnh báo: {parsed['warnings']}"


def test_rich_golden_deck_and_demo_pptx_parity_all_14_archetypes() -> None:
    """Kiểm chứng Golden Deck 14 archetype và khung mẫu giàu chi tiết xuất PPTX native đầy đủ shape KPI/Chart/Table."""
    golden_path = REPO_ROOT / "tests" / "golden_samples" / "golden_industrial_deck.json"
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    slides = golden["slides"]
    assert len(slides) == 14

    seen_layouts = {s["layout"] for s in slides}
    expected_layouts = {spec["layout"] for spec in ARCHETYPE_MAP.values()}
    assert seen_layouts == expected_layouts

    # Kiểm KPI giàu ngữ cảnh (target, progress, sparkline, reason)
    kpi_slide = next(s for s in slides if s["layout"] == "kpi")
    for kpi in kpi_slide["kpis"]:
        assert kpi.get("target")
        assert kpi.get("reason")
        assert isinstance(kpi.get("sparkline"), list) and len(kpi["sparkline"]) >= 4
        assert kpi.get("progress") is not None

    # Kiểm Chart giàu ngữ cảnh (annotation, target_value, >=3 insight bullets)
    chart_slide = next(s for s in slides if s["layout"] == "chart")
    assert chart_slide["chart"].get("annotation")
    assert chart_slide["chart"].get("target_value") is not None
    assert len(chart_slide.get("bullets") or []) >= 3

    # Xuất PPTX thật và mở lại xác nhận KPI slide có nhiều shape (sparkline + progress + cards) & chart có data_labels
    pptx_bytes = export_pptx_bytes(golden)
    prs = Presentation(io.BytesIO(pptx_bytes))
    assert len(prs.slides) == 14
    assert len(prs.slides[2].shapes) >= 35, "Slide KPI phải có đủ shape native (sparkline, progress, RAG, lý do)"
    chart_shapes = [sh for sh in prs.slides[3].shapes if getattr(sh, "has_chart", False)]
    assert len(chart_shapes) == 1
    assert chart_shapes[0].chart.plots[0].has_data_labels is True

    # Kiểm demo plan offline cũng có KPI giàu ngữ cảnh
    demo = build_demo_slide_plan(template_id="production", slide_count=8)
    demo_kpi = next(s for s in demo["slides"] if s["layout"] == "kpi")
    assert all(k.get("target") and k.get("reason") and k.get("sparkline") for k in demo_kpi["kpis"])


def test_pyinstaller_spec_bundles_assets_and_qtsvg() -> None:
    """PyInstaller spec phải đóng gói `app/ui/assets` (font + Lucide SVG + licenses) và `PySide6.QtSvg`."""
    spec_text = (REPO_ROOT / "industrial_report_studio.spec").read_text(encoding="utf-8")
    assert "app/ui/assets" in spec_text
    assert "PySide6.QtSvg" in spec_text
    assert get_assets_dir().exists()
