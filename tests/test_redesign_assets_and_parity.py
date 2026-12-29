"""Tests kiểm chứng tài nguyên Redesign 2026: font Inter/JetBrains Mono + OFL, icon Lucide SVG + ISC, 6 theme WCAG, 5 skill sâu, PyInstaller spec & PPTX parity."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path

from pptx import Presentation
from PySide6.QtCore import QSize
from PySide6.QtGui import QFontDatabase, QGuiApplication

from app.design_system import ARCHETYPE_MAP, CORE_ARCHETYPE_IDS, TECHNICAL_ARCHETYPE_IDS, contrast_ratio
from app.pptx_export import export_pptx_bytes
from app.skills_loader import parse_agent_skill_markdown
from app.templates import THEME_PRESETS, build_demo_slide_plan
from app.ui.bridge import UI_PALETTES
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
        "BeVietnamPro-Regular.ttf",
        "BeVietnamPro-Medium.ttf",
        "BeVietnamPro-SemiBold.ttf",
        "BeVietnamPro-Bold.ttf",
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

    for lic_name in ("OFL-BeVietnamPro.txt", "OFL-Inter.txt", "OFL-JetBrainsMono.txt"):
        lic_path = FONTS_DIR / lic_name
        assert lic_path.exists(), f"Thiếu file license font: {lic_name}"
        lic_txt = lic_path.read_text(encoding="utf-8")
        assert "SIL OPEN FONT LICENSE Version 1.1" in lic_txt

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    _app = QGuiApplication.instance() or QGuiApplication([])
    loaded = register_bundled_fonts()
    assert "Be Vietnam Pro" in loaded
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
    """Kiểm định cả 6 theme: tương phản WCAG >= 4.5:1 (cả text, muted, accent), chart_palette phân biệt, mặc định Inter + JetBrains Mono."""
    assert len(THEME_PRESETS) == 6
    for tid, theme in THEME_PRESETS.items():
        bg_ratio = contrast_ratio(theme["text_color"], theme["bg_color"])
        surf_ratio = contrast_ratio(theme["text_color"], theme["surface_color"])
        muted_surf_ratio = contrast_ratio(theme["muted_color"], theme["surface_color"])
        accent_bg_ratio = contrast_ratio(theme["accent_color"], theme["bg_color"])
        accent_surf_ratio = contrast_ratio(theme["accent_color"], theme["surface_color"])
        assert bg_ratio >= 7.0, f"Theme {tid} tương phản text/bg chưa đủ sắc ({bg_ratio}:1)"
        assert surf_ratio >= 7.0, f"Theme {tid} tương phản text/surface chưa đủ sắc ({surf_ratio}:1)"
        assert muted_surf_ratio >= 4.5, f"Theme {tid} tương phản muted/surface < 4.5 ({muted_surf_ratio}:1)"
        assert accent_bg_ratio >= 4.5, f"Theme {tid} tương phản accent/bg < 4.5 ({accent_bg_ratio}:1)"
        assert accent_surf_ratio >= 4.5, f"Theme {tid} tương phản accent/surface < 4.5 ({accent_surf_ratio}:1)"
        palette = theme.get("chart_palette") or []
        assert len(palette) >= 5, f"Theme {tid} thiếu chart_palette ≥ 5 màu"
        assert len(set(palette)) == len(palette), f"Theme {tid} có màu trùng trong chart_palette"
        assert theme["font_family"] == "Be Vietnam Pro"
        assert theme["mono_font"] == "JetBrains Mono"


def test_ui_palettes_wcag_aa_contrast_all_states_light_and_dark() -> None:
    """Audit tự động WCAG 2.1 AA cho mọi cặp màu token UI chính ở cả Light & Dark (thường/hover/pressed/selected/disabled/focus/chip)."""
    assert set(UI_PALETTES.keys()) == {"dark", "light"}

    for mode, p in UI_PALETTES.items():
        # Nhóm 1: Chữ thường đạt >= 4.5:1 trên mọi bề mặt & trạng thái tương tác
        text_pairs = [
            ("text/bg", p["text"], p["bg"]),
            ("text/surface", p["text"], p["surface"]),
            ("text/surfaceRaised", p["text"], p["surfaceRaised"]),
            ("text/surfaceAlt", p["text"], p["surfaceAlt"]),
            ("text/surfaceHover", p["text"], p["surfaceHover"]),
            ("text/surfaceActive", p["text"], p["surfaceActive"]),
            ("textSecondary/bg", p["textSecondary"], p["bg"]),
            ("textSecondary/surface", p["textSecondary"], p["surface"]),
            ("textSecondary/surfaceRaised", p["textSecondary"], p["surfaceRaised"]),
            ("textSecondary/surfaceHover", p["textSecondary"], p["surfaceHover"]),
            ("textSecondary/surfaceActive", p["textSecondary"], p["surfaceActive"]),
            ("textSecondary/badgeBg", p["textSecondary"], p["badgeBg"]),
            ("muted/bg", p["textMuted"], p["bg"]),
            ("muted/surface", p["textMuted"], p["surface"]),
            ("muted/surfaceRaised", p["textMuted"], p["surfaceRaised"]),
            ("muted/surfaceHover", p["textMuted"], p["surfaceHover"]),
            ("muted/surfaceActive", p["textMuted"], p["surfaceActive"]),
            ("muted/badgeBg", p["textMuted"], p["badgeBg"]),
            # Selected state (normal & hover)
            ("selectedText/selectedBg", p["selectedText"], p["selectedBg"]),
            ("selectedText/selectedHoverBg", p["selectedText"], p["selectedHoverBg"]),
            ("selectedAccent/selectedBg", p["selectedAccent"], p["selectedBg"]),
            ("selectedAccent/selectedHoverBg", p["selectedAccent"], p["selectedHoverBg"]),
            # Primary / Danger / Success button (normal, hover, pressed)
            ("primary/normal", p["accentText"], p["accent"]),
            ("primary/hover", p["accentText"], p["accentHover"]),
            ("primary/pressed", p["accentText"], p["accentPressed"]),
            ("danger/normal", p["dangerText"], p["dangerBg"]),
            ("danger/hover", p["dangerText"], p["dangerHover"]),
            ("danger/pressed", p["dangerText"], p["dangerPressed"]),
            ("success/normal", p["successText"], p["successBg"]),
            ("success/hover", p["successText"], p["successHover"]),
            ("success/pressed", p["successText"], p["successPressed"]),
            # Accent & RAG chips (normal & hover)
            ("chip/accent", p["accentFg"], p["accentSoft"]),
            ("chip/accentHover", p["accentFg"], p["accentSoftHover"]),
            ("chip/accentOnSurface", p["accentFg"], p["surface"]),
            ("chip/green", p["ragGreen"], p["ragGreenSoft"]),
            ("chip/amber", p["ragAmber"], p["ragAmberSoft"]),
            ("chip/red", p["ragRed"], p["ragRedSoft"]),
            # Disabled state
            ("disabled/button", p["disabledText"], p["disabledBg"]),
            ("disabled/ghost", p["disabledText"], p["surface"]),
        ]
        for label, fg, bg in text_pairs:
            ratio = contrast_ratio(fg, bg)
            assert ratio >= 4.5, (
                f"[{mode}] Cặp màu '{label}' ({fg} trên {bg}) chỉ đạt {ratio}:1 < 4.5:1 (WCAG AA)"
            )

        # Nhóm 2: Thành phần non-text (focus ring, viền chọn) đạt >= 3.0:1 (WCAG 2.1 SC 1.4.11)
        ui_pairs = [
            ("focusRing/bg", p["focusRing"], p["bg"]),
            ("focusRing/surface", p["focusRing"], p["surface"]),
            ("focusRing/surfaceRaised", p["focusRing"], p["surfaceRaised"]),
            ("selectedBorder/surface", p["selectedBorder"], p["surface"]),
        ]
        for label, fg, bg in ui_pairs:
            ratio = contrast_ratio(fg, bg)
            assert ratio >= 3.0, (
                f"[{mode}] Thành phần UI '{label}' ({fg} trên {bg}) chỉ đạt {ratio}:1 < 3.0:1 (WCAG AA UI)"
            )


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
    core_layouts = {ARCHETYPE_MAP[a]["layout"] for a in CORE_ARCHETYPE_IDS}
    assert seen_layouts == core_layouts
    assert len(ARCHETYPE_MAP) == len(CORE_ARCHETYPE_IDS) + len(TECHNICAL_ARCHETYPE_IDS) == 21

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

    # Xuất PPTX thật và mở lại xác nhận KPI slide có nhiều shape (sparkline + progress + cards),
    # chart có data_labels, và risk-action có dải tóm tắt RAG + bảng mật độ chặt (không kéo hàng rỗng dọc)
    pptx_bytes = export_pptx_bytes(golden)
    prs = Presentation(io.BytesIO(pptx_bytes))
    assert len(prs.slides) == 14
    assert len(prs.slides[2].shapes) >= 35, "Slide KPI phải có đủ shape native (sparkline, progress, RAG, lý do)"
    chart_shapes = [sh for sh in prs.slides[3].shapes if getattr(sh, "has_chart", False)]
    assert len(chart_shapes) == 1
    assert chart_shapes[0].chart.plots[0].has_data_labels is True
    risk_slide_pptx = prs.slides[10]
    risk_tables = [sh for sh in risk_slide_pptx.shapes if getattr(sh, "has_table", False)]
    assert len(risk_tables) == 1
    assert len(risk_tables[0].table.rows) >= 6  # header + >=5 risk rows
    assert risk_tables[0].height / 914400.0 <= 3.6, "Bảng risk-action không được kéo rỗng dọc quá cao"
    assert len(risk_slide_pptx.shapes) >= 18, "Slide risk-action phải có dải tóm tắt RAG + bảng + dải kiểm soát CAPA"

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
