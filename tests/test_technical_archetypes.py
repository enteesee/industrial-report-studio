"""Tests toàn diện cho 6 archetype kỹ thuật mở rộng, callout thiết bị, mật độ slide process & deck mẫu kỹ thuật 9 slide."""

from __future__ import annotations

import ast
import io
import json
import os
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches
from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle

from app.design_system import (
    ARCHETYPE_MAP,
    CORE_ARCHETYPE_IDS,
    TECHNICAL_ARCHETYPE_IDS,
    resolve_archetype_and_layout,
    validate_variant,
)
from app.pipeline import normalize_slide_plan
from app.pptx_export import export_html, export_markdown, export_pptx_bytes
from app.qc_code import run_code_qc
from app.slide_ir import upgrade_plan_to_ir
from app.templates import (
    ALL_LAYOUTS,
    LAYOUT_CATALOG,
    TECH_LAYOUTS,
    THEME_PRESETS,
    build_demo_slide_plan,
    build_technical_demo_slide_plan,
    resolve_theme,
)
from app.ui.bridge import StudioBridge
from app.ui.desktop import LucideIconProvider, get_assets_dir, get_qml_dir, register_bundled_fonts

REPO_ROOT = Path(__file__).resolve().parent.parent
GOLDEN_TECH_PATH = REPO_ROOT / "tests" / "golden_samples" / "golden_technical_deck.json"


def _slide_text(slide) -> str:
    chunks: list[str] = []
    for sh in slide.shapes:
        if getattr(sh, "has_text_frame", False):
            chunks.append(sh.text_frame.text)
        if getattr(sh, "has_table", False):
            for row in sh.table.rows:
                chunks.append(" | ".join(c.text for c in row.cells))
    return "\n".join(chunks)


def _assert_no_shape_overflow(prs: Presentation, slide_w_in: float = 13.333, slide_h_in: float = 7.5) -> None:
    """Xác nhận mọi shape (trừ họa tiết nền oval trang trí của Glass) nằm trong biên slide, không tràn chữ/khung."""
    tol = 0.20
    for s_idx, slide in enumerate(prs.slides):
        for sh in slide.shapes:
            # Bỏ qua các quả cầu gradient trang trí góc của theme Glass (shape_type == AUTO_SHAPE + OVAL rộng > 3.5")
            w_in = sh.width / Inches(1)
            h_in = sh.height / Inches(1)
            l_in = sh.left / Inches(1)
            t_in = sh.top / Inches(1)
            if w_in > 3.5 and h_in > 2.5 and not getattr(sh, "has_text_frame", False) and not getattr(sh, "has_table", False):
                continue
            if getattr(sh, "has_text_frame", False) and not sh.text_frame.text.strip() and w_in > 3.5 and h_in > 2.5:
                continue
            assert l_in >= -tol, f"Slide {s_idx + 1} shape vượt mép trái: left={l_in:.2f}"
            assert t_in >= -tol, f"Slide {s_idx + 1} shape vượt mép trên: top={t_in:.2f}"
            assert (l_in + w_in) <= slide_w_in + tol, f"Slide {s_idx + 1} shape tràn mép phải: {l_in + w_in:.2f} > {slide_w_in}"
            assert (t_in + h_in) <= slide_h_in + tol, f"Slide {s_idx + 1} shape tràn mép dưới: {t_in + h_in:.2f} > {slide_h_in}"


def test_technical_archetypes_registered_and_backward_compatible() -> None:
    """20 archetype (14 cũ + 6 kỹ thuật), không phá archetype cũ, ánh xạ & validate_variant chuẩn."""
    assert len(CORE_ARCHETYPE_IDS) == 14
    assert len(TECHNICAL_ARCHETYPE_IDS) == 6
    assert len(ARCHETYPE_MAP) == 20
    assert set(TECH_LAYOUTS) == {
        "spec-sheet",
        "system-diagram",
        "measurement",
        "tolerance-table",
        "fmea",
        "tech-conclusion",
    }
    for layout in TECH_LAYOUTS:
        assert layout in ALL_LAYOUTS
        assert any(item["id"] == layout for item in LAYOUT_CATALOG)
        arch_id, canon = resolve_archetype_and_layout(layout)
        assert canon == layout
        assert arch_id in TECHNICAL_ARCHETYPE_IDS
        v_res = validate_variant(arch_id, ARCHETYPE_MAP[arch_id]["default_variant"], creativity="balanced")
        assert v_res["accepted"] is True and v_res["fallback"] is False


def test_technical_golden_and_demo_deck_render_all_6_themes_no_overflow() -> None:
    """Deck mẫu kỹ thuật 9 slide (DỮ LIỆU MẪU) qua QC >=90, normalize/IR giữ đủ dữ kiện và render PPTX sạch trên cả 6 theme."""
    golden = json.loads(GOLDEN_TECH_PATH.read_text(encoding="utf-8"))
    assert len(golden["slides"]) >= 8
    assert "DỮ LIỆU MẪU" in golden["title"].upper()

    # Đủ toàn bộ 6 archetype kỹ thuật + image-caption callouts + process có cấu trúc
    layouts = [s["layout"] for s in golden["slides"]]
    for required in ("cover", "spec-sheet", "system-diagram", "measurement", "tolerance-table", "image-caption", "process", "fmea", "tech-conclusion"):
        assert required in layouts, f"Deck kỹ thuật thiếu layout {required}"

    # Pipeline normalize + Slide IR v2.0 giữ nguyên toàn bộ trường kỹ thuật
    norm = normalize_slide_plan(golden)
    ir_plan = upgrade_plan_to_ir(norm)
    assert len(ir_plan["slides"]) == len(golden["slides"])
    spec_s = next(s for s in ir_plan["slides"] if s["layout"] == "spec-sheet")
    assert len(spec_s.get("spec_groups") or []) == 2
    dgm_s = next(s for s in ir_plan["slides"] if s["layout"] == "system-diagram")
    assert len((dgm_s.get("diagram") or {}).get("nodes") or []) == 6
    assert len((dgm_s.get("diagram") or {}).get("edges") or []) == 6
    meas_s = next(s for s in ir_plan["slides"] if s["layout"] == "measurement")
    assert len(meas_s.get("measurements") or []) == 6
    tol_s = next(s for s in ir_plan["slides"] if s["layout"] == "tolerance-table")
    assert len(tol_s.get("tolerances") or []) == 7
    img_s = next(s for s in ir_plan["slides"] if s["layout"] == "image-caption")
    assert len(img_s.get("callouts") or []) == 5
    fmea_s = next(s for s in ir_plan["slides"] if s["layout"] == "fmea")
    assert len(fmea_s.get("fmea_items") or []) == 5
    concl_s = next(s for s in ir_plan["slides"] if s["layout"] == "tech-conclusion")
    assert concl_s["tech_verdict"]["status"] == "ĐẠT CÓ ĐIỀU KIỆN"

    # QC code pass & score >= 90
    qc = run_code_qc(ir_plan)
    assert qc["passed"] is True, f"QC fail: {qc['issues']}"
    assert qc["score"] >= 90, f"QC score thấp: {qc['score']} ({qc['issues']})"

    # Render PPTX native trên TẤT CẢ 6 THEME trong RAM (không ghi .pptx ra đĩa!)
    for tid, theme_obj in THEME_PRESETS.items():
        deck_t = dict(ir_plan)
        deck_t["theme"] = tid
        raw = export_pptx_bytes(deck_t)
        assert len(raw) > 25_000
        prs = Presentation(io.BytesIO(raw))
        assert len(prs.slides) == len(golden["slides"])
        assert f"#{prs.slides[0].background.fill.fore_color.rgb}" == theme_obj["bg_color"]
        _assert_no_shape_overflow(prs)

        # Kiểm nội dung thực trong từng slide kỹ thuật
        assert "HP-250T-CNC" in _slide_text(prs.slides[1])
        assert "PUMP-01" in _slide_text(prs.slides[2]) and "Lệnh PID" in _slide_text(prs.slides[2])
        assert "248.5" in _slide_text(prs.slides[3]) and "KHÔNG ĐẠT" in _slide_text(prs.slides[3])
        assert any(getattr(sh, "has_table", False) for sh in prs.slides[4].shapes)
        assert "0.042" in _slide_text(prs.slides[4])
        assert "Xi-lanh chính 250T" in _slide_text(prs.slides[5])
        # Slide process: có thông tin cấu trúc VÀO/RA/CHỦ TRÌ và dải KIỂM SOÁT QUY TRÌNH
        proc_txt = _slide_text(prs.slides[6])
        assert "VÀO" in proc_txt and "RA" in proc_txt and "CHỦ TRÌ" in proc_txt and "KIỂM SOÁT QUY TRÌNH" in proc_txt
        assert any(getattr(sh, "has_table", False) for sh in prs.slides[7].shapes)
        assert "FM-01" in _slide_text(prs.slides[7])
        concl_txt = _slide_text(prs.slides[8])
        assert "ĐẠT CÓ ĐIỀU KIỆN" in concl_txt and "GIỚI HẠN ÁP DỤNG" in concl_txt

    # Demo offline template `technical` trả bộ deck kỹ thuật giàu dữ kiện + Markdown/HTML sạch
    demo_tech = build_demo_slide_plan(template_id="technical", slide_count=9)
    assert len(demo_tech["slides"]) == 9
    assert "DỮ LIỆU MẪU" in demo_tech["title"].upper()
    assert run_code_qc(demo_tech)["passed"] is True
    md = export_markdown(demo_tech)
    assert "HP-250T-CNC" in md and "FM-01" in md and "ĐẠT CÓ ĐIỀU KIỆN" in md
    html_out = export_html(demo_tech)
    assert "DỮ LIỆU MẪU" in html_out

    # Test build_technical_demo_slide_plan slide_count gọn (4 slide)
    short_tech = build_technical_demo_slide_plan(slide_count=4)
    assert len(short_tech["slides"]) == 4


def test_technical_and_process_png_assets_and_qml_preview_render() -> None:
    """Xác nhận toàn bộ 21 ảnh PNG kỹ thuật (3 theme × 7 loại) + 6 ảnh process tồn tại hợp lệ và QML Preview nạp 0 lỗi."""
    img_dir = REPO_ROOT / "docs" / "images"
    for tid in THEME_PRESETS:
        p = img_dir / f"theme2-{tid}-process.png"
        assert p.exists(), f"Thiếu ảnh process đã sửa mật độ: {p.name}"
        with Image.open(p) as im:
            assert im.size == (1280, 720)

    for short_t in ("blueprint", "swiss", "data"):
        for slug in ("spec", "diagram", "measurement", "tolerance", "callout", "fmea", "conclusion"):
            p = img_dir / f"tech-{short_t}-{slug}.png"
            assert p.exists(), f"Thiếu ảnh kỹ thuật: {p.name}"
            with Image.open(p) as im:
                assert im.size == (1280, 720)

    # Kiểm chứng QML SlidePreview nạp sạch 0 lỗi với slide kỹ thuật
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"
    QQuickStyle.setStyle("Basic")
    _app = QGuiApplication.instance() or QGuiApplication([])
    register_bundled_fonts()
    bridge = StudioBridge()
    view = QQuickView()
    qml_dir = get_qml_dir()
    assets_dir = get_assets_dir()
    view.engine().addImportPath(str(qml_dir))
    view.engine().addImageProvider("lucide", LucideIconProvider(assets_dir / "icons"))
    view.engine().rootContext().setContextProperty("studio", bridge)
    view.setSource(QUrl.fromLocalFile(str(qml_dir / "SlidePreview.qml")))
    assert view.status() == QQuickView.Status.Ready, f"Lỗi QML SlidePreview: {[e.toString() for e in view.errors()]}"

    golden = json.loads(GOLDEN_TECH_PATH.read_text(encoding="utf-8"))
    root = view.rootObject()
    root.setProperty("slideTheme", resolve_theme("technical-blueprint"))
    root.setProperty("totalSlides", len(golden["slides"]))
    for idx, sl in enumerate(golden["slides"]):
        root.setProperty("slideIndex", idx)
        root.setProperty("slideData", sl)
        QCoreApplication.processEvents()
    view.close()


def test_modified_python_files_compatible_with_python_311_ast() -> None:
    """Bảo đảm mã nguồn Python tuân thủ cú pháp Python 3.11 (không dùng cú pháp 3.12+)."""
    for py_path in (REPO_ROOT / "app").rglob("*.py"):
        src = py_path.read_text(encoding="utf-8")
        ast.parse(src, filename=str(py_path), feature_version=(3, 11))
