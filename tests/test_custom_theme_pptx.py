"""Tests tính năng Custom Theme từ file PPTX + prompt tùy chọn, WCAG auto-fix, CRUD thư viện & xuất PPTX khớp preview."""

from __future__ import annotations

import ast
import asyncio
import io
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt
from PySide6.QtGui import QGuiApplication

from app.ai_client import OpenAICompatibleClient
from app.design_system import (
    contrast_ratio,
    delete_custom_theme,
    duplicate_custom_theme,
    ensure_theme_wcag_contrast,
    export_theme_json,
    get_custom_theme,
    import_theme_json,
    list_all_themes,
    list_custom_themes,
    save_custom_theme,
)
from app.pptx_export import export_pptx_bytes
from app.style_reference import (
    create_theme_from_pptx,
    extract_pptx_theme_details,
)
from app.templates import THEME_PRESETS, build_demo_slide_plan, resolve_theme
from app.ui.bridge import StudioBridge


def _make_logo_png_bytes() -> bytes:
    im = Image.new("RGBA", (64, 32), (20, 184, 166, 255))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _patch_pptx_theme_xml(
    prs: Presentation,
    *,
    clr_overrides: dict[str, str],
    major_font: str,
    minor_font: str,
) -> None:
    """Ghi Theme XML (a:clrScheme + a:fontScheme) tùy biến thật vào Slide Master của Presentation."""
    ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    ET.register_namespace("a", ns_a)
    for rel in prs.slide_master.part.rels.values():
        if "theme" in str(rel.reltype).lower():
            root = ET.fromstring(rel.target_part.blob)
            root.attrib["name"] = "BotanicalEmeraldCustom"
            clr_scheme = root.find(f".//{{{ns_a}}}clrScheme")
            if clr_scheme is not None:
                for tag, hex_val in clr_overrides.items():
                    el = clr_scheme.find(f"{{{ns_a}}}{tag}")
                    if el is not None:
                        el.clear()
                        srgb = ET.SubElement(el, f"{{{ns_a}}}srgbClr")
                        srgb.attrib["val"] = hex_val.lstrip("#").upper()
            font_scheme = root.find(f".//{{{ns_a}}}fontScheme")
            if font_scheme is not None:
                maj = font_scheme.find(f"{{{ns_a}}}majorFont/{{{ns_a}}}latin")
                if maj is not None:
                    maj.attrib["typeface"] = major_font
                mn = font_scheme.find(f"{{{ns_a}}}minorFont/{{{ns_a}}}latin")
                if mn is not None:
                    mn.attrib["typeface"] = minor_font
            rel.target_part._blob = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            break


def _build_unusual_custom_pptx() -> bytes:
    """Tạo file PPTX mẫu có theme lạ hoàn toàn (màu rừng xanh đậm, font riêng, biểu đồ, logo góc trên phải, footer trái, bo góc)."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    _patch_pptx_theme_xml(
        prs,
        clr_overrides={
            "dk1": "0D221B",
            "lt1": "E6F4EF",
            "dk2": "143127",
            "lt2": "D2EAE1",
            "accent1": "14B8A6",
            "accent2": "F59E0B",
            "accent3": "A78BFA",
            "accent4": "FB7185",
            "accent5": "38BDF8",
            "accent6": "34D399",
            "hlink": "22D3EE",
        },
        major_font="IBM Plex Sans",
        minor_font="Source Sans 3",
    )

    logo_bytes = _make_logo_png_bytes()
    blank = prs.slide_layouts[6]

    for idx in range(2):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor(0x0D, 0x22, 0x1B)

        # Logo lặp lại góc trên phải
        slide.shapes.add_picture(io.BytesIO(logo_bytes), Inches(11.6), Inches(0.22), width=Inches(1.1), height=Inches(0.45))

        # Thanh accent nhấn trên cùng
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
        bar.fill.solid()
        bar.fill.fore_color.rgb = RGBColor(0x14, 0xB8, 0xA6)
        bar.line.fill.background()

        # Tiêu đề 24pt IBM Plex Sans
        tb_title = slide.shapes.add_textbox(Inches(0.6), Inches(0.3), Inches(9.5), Inches(0.6))
        p_t = tb_title.text_frame.paragraphs[0]
        r_t = p_t.add_run()
        r_t.text = f"Báo cáo Năng lượng Xanh #{idx + 1}"
        r_t.font.name = "IBM Plex Sans"
        r_t.font.size = Pt(24)
        r_t.font.bold = True
        r_t.font.color.rgb = RGBColor(0xE6, 0xF4, 0xEF)

        # Thẻ bo góc (surface #143127)
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.6), Inches(1.2), Inches(5.8), Inches(4.5))
        card.adjustments[0] = 0.08
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0x14, 0x31, 0x27)
        card.line.color.rgb = RGBColor(0x28, 0x52, 0x43)

        # Nội dung 14pt Source Sans 3
        tb_body = slide.shapes.add_textbox(Inches(0.9), Inches(1.6), Inches(5.2), Inches(3.2))
        p_b = tb_body.text_frame.paragraphs[0]
        r_b = p_b.add_run()
        r_b.text = "Hiệu suất turbine tăng 4.2% sau bảo dưỡng định kỳ quý 4."
        r_b.font.name = "Source Sans 3"
        r_b.font.size = Pt(14)
        r_b.font.color.rgb = RGBColor(0xE6, 0xF4, 0xEF)

        # Badge accent phụ
        pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(4.8), Inches(2.0), Inches(0.45))
        pill.fill.solid()
        pill.fill.fore_color.rgb = RGBColor(0x14, 0xB8, 0xA6)
        pill.line.fill.background()

        # Biểu đồ native ở slide 0 với màu series riêng
        if idx == 0:
            cd = CategoryChartData()
            cd.categories = ["Q1", "Q2", "Q3"]
            cd.add_series("Thực tế", [82.0, 86.0, 91.5])
            cd.add_series("Kế hoạch", [80.0, 85.0, 88.0])
            ch_shape = slide.shapes.add_chart(
                XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(6.7), Inches(1.2), Inches(6.0), Inches(4.5), cd
            )
            ch_shape.chart.series[0].format.fill.solid()
            ch_shape.chart.series[0].format.fill.fore_color.rgb = RGBColor(0x14, 0xB8, 0xA6)
            ch_shape.chart.series[1].format.fill.solid()
            ch_shape.chart.series[1].format.fill.fore_color.rgb = RGBColor(0xF5, 0x9E, 0x0B)

        # Footer bên trái phía dưới
        tb_ft = slide.shapes.add_textbox(Inches(0.6), Inches(6.9), Inches(4.2), Inches(0.35))
        r_f = tb_ft.text_frame.paragraphs[0].add_run()
        r_f.text = "GreenPlant Internal · 2026"
        r_f.font.name = "Source Sans 3"
        r_f.font.size = Pt(9)
        r_f.font.color.rgb = RGBColor(0x94, 0xB8, 0xAA)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _build_low_contrast_pptx() -> bytes:
    """Tạo file PPTX có độ tương phản kém (chữ xám nhạt & accent vàng nhạt trên nền trắng) để kiểm WCAG auto-fix."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # Hình nhấn vàng sáng chói (tương phản cực thấp trên nền trắng)
    acc = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(0.2), Inches(3.0), Inches(0.4))
    acc.fill.solid()
    acc.fill.fore_color.rgb = RGBColor(0xFA, 0xCC, 0x15)
    acc.line.fill.background()

    # Chữ xám rất nhạt (#D4D4D8 trên #FFFFFF -> contrast ~1.48:1 < 4.5)
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(1.2), Inches(8.0), Inches(1.5))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = "Văn bản có độ tương phản cực thấp cần tự động sửa WCAG AA."
    r.font.name = "Arial"
    r.font.size = Pt(14)
    r.font.color.rgb = RGBColor(0xD4, 0xD4, 0xD8)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_pptx_unusual_theme_extract_save_restart_apply_and_export(tmp_path: Path, monkeypatch) -> None:
    """Luồng đầy đủ: PPTX theme lạ -> trích xuất 0 token -> lưu ngoài repo -> giả lập khởi động lại -> áp dụng -> xuất PPTX khớp màu/font/bo góc."""
    cfg_dir = tmp_path / "user_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))

    pptx_bytes = _build_unusual_custom_pptx()
    details = extract_pptx_theme_details(pptx_bytes, filename="green_plant_template.pptx")
    theme = details["theme"]
    report = details["extraction_report"]

    # 1. Xác nhận trích xuất chính xác màu, font, cỡ chữ, chart palette, bo góc, footer & logo
    assert theme["bg_color"] == "#0D221B"
    assert theme["surface_color"] == "#143127"
    assert theme["accent_color"] == "#14B8A6"
    assert theme["is_light"] is False
    assert theme["font_family"] == "Calibri"  # Source Sans 3 ánh xạ Windows an toàn
    assert theme["title_font_family"] == "Calibri"  # IBM Plex Sans ánh xạ Windows an toàn
    assert theme["base_font_size"] == 14
    assert theme["title_font_size"] == 24
    assert theme["corner_radius"] >= 4
    assert theme["footer_position"] == "bottom-left"
    assert theme["logo_position"] == "top-right"
    assert "#14B8A6" in theme["chart_palette"]
    assert "#F59E0B" in theme["chart_palette"]
    assert len(report["extracted"]) >= 6

    # 2. Lưu ngoài repo & kiểm tra sống qua khởi động lại
    theme["name"] = "Nhà máy Xanh Emerald"
    saved = save_custom_theme(theme)
    stored_file = cfg_dir / "design_system" / "themes" / f"{saved['id']}.theme.json"
    assert stored_file.exists()

    # Giả lập khởi động lại: resolve_theme theo string ID phải tìm đúng theme tùy chỉnh từ đĩa!
    reloaded = resolve_theme(saved["id"])
    assert reloaded["id"] == saved["id"]
    assert reloaded["bg_color"] == "#0D221B"
    assert reloaded["accent_color"] == "#14B8A6"
    assert reloaded["font_family"] == "Calibri"
    assert reloaded["title_font_family"] == "Calibri"
    assert reloaded["corner_radius"] == saved["corner_radius"]

    # 3. Áp dụng vào deck & xuất PPTX -> mở lại kiểm màu nền, màu nhấn, font & bo góc
    deck = build_demo_slide_plan(template_id="production", slide_count=5, theme=saved["id"])
    exported_bytes = export_pptx_bytes(deck, settings={"theme_id": saved["id"]})
    out_prs = Presentation(io.BytesIO(exported_bytes))

    assert f"#{out_prs.slides[0].background.fill.fore_color.rgb}" == "#0D221B"
    found_fonts: set[str] = set()
    found_fills: set[str] = set()
    found_rounded = False
    for sl in out_prs.slides:
        for sh in sl.shapes:
            try:
                if sh.shape_type == 1 and sh.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
                    found_rounded = True
            except Exception:
                pass
            try:
                if sh.fill.type is not None and sh.fill.fore_color and sh.fill.fore_color.rgb:
                    found_fills.add(f"#{sh.fill.fore_color.rgb}".upper())
            except Exception:
                pass
            if getattr(sh, "has_text_frame", False):
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.name:
                            found_fonts.add(r.font.name)

    assert "#14B8A6" in found_fills
    assert "#143127" in found_fills
    assert "Calibri" in found_fonts  # font mẫu lạ ánh xạ Windows an toàn, không nhúng
    assert found_fonts <= {"Calibri", "Consolas", "Segoe UI"}
    assert found_rounded is True


def test_empty_prompt_zero_tokens_and_zero_api_calls() -> None:
    """Khi prompt trống, trích xuất PPTX chạy hoàn toàn offline: 0 token và 0 lần gọi API."""
    calls = {"count": 0}

    async def should_not_be_called(_req: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        raise AssertionError("Không được gọi API khi prompt trống!")

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-should-not-call",
        transport=httpx.MockTransport(should_not_be_called),
        backoff_base=0.0,
    )
    pptx_bytes = _build_unusual_custom_pptx()
    res = asyncio.run(
        create_theme_from_pptx(
            pptx_bytes=pptx_bytes,
            filename="offline_zero_token.pptx",
            user_prompt="",
            client=client,
            model="qwen3.8-flash",
            use_cache=False,
        )
    )
    assert res["ok"] is True
    assert calls["count"] == 0
    assert res["ai_refined"] is False
    assert res["usage"]["total_tokens"] == 0
    assert res["token_diff"] == []
    assert res["theme"]["bg_color"] == "#0D221B"


def test_prompt_with_mock_api_token_patch_diff_and_counter(tmp_path: Path, monkeypatch) -> None:
    """Có prompt + API: chỉ gửi tóm tắt token (không gửi file), validate JSON patch, preview trước/sau, đếm vào bộ đếm token."""
    monkeypatch.setenv("IRS_CONFIG_DIR", str(tmp_path / "cfg_ai"))
    seen = {"calls": 0, "payload_len": 0, "had_raw_zip_header": False}

    async def mock_refine_handler(request: httpx.Request) -> httpx.Response:
        seen["calls"] += 1
        raw_body = request.content.decode("utf-8")
        seen["payload_len"] = len(raw_body)
        if "PK\\u0003\\u0004" in raw_body or "word/document" in raw_body or len(raw_body) > 8000:
            seen["had_raw_zip_header"] = True
        body = json.loads(raw_body)
        assert "đổi sang nền sáng" in body["messages"][1]["content"].lower()
        patch = {
            "name": "Phòng Họp Xanh Lam Sáng",
            "is_light": True,
            "bg_color": "#F5F7FA",
            "surface_color": "#FFFFFF",
            "accent_color": "#1D4ED8",
            "corner_radius": 10,
            "font_family": "Be Vietnam Pro",
            "notes": "Đã chuyển nền sáng và đổi màu nhấn sang xanh dương kỹ thuật.",
        }
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": json.dumps(patch, ensure_ascii=False)}}],
                "usage": {"prompt_tokens": 115, "completion_tokens": 58, "total_tokens": 173},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-theme-ai-test",
        transport=httpx.MockTransport(mock_refine_handler),
        backoff_base=0.0,
    )
    pptx_bytes = _build_unusual_custom_pptx()
    res = asyncio.run(
        create_theme_from_pptx(
            pptx_bytes=pptx_bytes,
            filename="dark_template.pptx",
            user_prompt="Đổi sang nền sáng, màu nhấn xanh lam đậm và bo góc 10px",
            client=client,
            model="qwen3.8-flash",
            use_cache=False,
        )
    )
    assert seen["calls"] == 1
    assert seen["had_raw_zip_header"] is False
    assert seen["payload_len"] < 4000
    assert res["ai_refined"] is True
    assert res["before_theme"]["bg_color"] == "#0D221B"
    assert res["theme"]["bg_color"] == "#F5F7FA"
    assert res["theme"]["accent_color"] == "#1D4ED8"
    assert res["theme"]["corner_radius"] == 10
    assert res["theme"]["is_light"] is True
    assert res["usage"]["total_tokens"] == 173
    assert any(d["field"] == "accent_color" for d in res["token_diff"])
    assert contrast_ratio(res["theme"]["text_color"], res["theme"]["bg_color"]) >= 4.5
    assert contrast_ratio(res["theme"]["accent_color"], res["theme"]["bg_color"]) >= 4.5

    # Kiểm tra bộ đếm token trong StudioBridge cập nhật liveUsage & usageHistory
    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()
    bridge._on_style_ok(json.dumps(res, ensure_ascii=False))
    assert bridge.liveUsage["total_tokens"] == 173
    assert bridge.liveUsage["prompt_tokens"] == 115
    assert any(u.get("mode") == "custom_theme_pptx" and u.get("total_tokens") == 173 for u in bridge.usageHistory)

    # Kiểm tra fallback offline khi có prompt nhưng không có API key -> không lỗi, 0 token
    res_no_api = asyncio.run(
        create_theme_from_pptx(
            pptx_bytes=pptx_bytes,
            filename="dark_template.pptx",
            user_prompt="Đổi màu nhấn xanh lam",
            client=None,
            model="",
            use_cache=False,
        )
    )
    assert res_no_api["ok"] is True
    assert res_no_api["ai_refined"] is False
    assert res_no_api["usage"]["total_tokens"] == 0
    assert res_no_api["theme"]["bg_color"] == "#0D221B"


def test_wcag_low_contrast_auto_repair_from_pptx_and_direct() -> None:
    """Tương phản chữ/nền & accent/nền fail phải được tự động sửa đạt WCAG AA >= 4.5:1 kèm báo cáo rõ ràng."""
    bad_pptx = _build_low_contrast_pptx()
    details = extract_pptx_theme_details(bad_pptx, filename="low_contrast.pptx")
    theme = details["theme"]
    fixes = details["extraction_report"]["contrast_fixes"]

    assert len(fixes) >= 2
    assert contrast_ratio(theme["text_color"], theme["bg_color"]) >= 4.5
    assert contrast_ratio(theme["text_color"], theme["surface_color"]) >= 4.5
    assert contrast_ratio(theme["muted_color"], theme["surface_color"]) >= 4.5
    assert contrast_ratio(theme["accent_color"], theme["bg_color"]) >= 4.5
    assert contrast_ratio(theme["accent_color"], theme["surface_color"]) >= 4.5

    # Kiểm trực tiếp trường hợp tối trên tối
    dark_fail = {
        "id": "dark_bad",
        "name": "Dark Bad",
        "is_light": False,
        "bg_color": "#11151B",
        "surface_color": "#181E27",
        "text_color": "#262D38",
        "muted_color": "#212730",
        "accent_color": "#2B3240",
        "chart_palette": ["#2B3240", "#1E242D"],
    }
    fixed, direct_fixes = ensure_theme_wcag_contrast(dark_fail)
    assert len(direct_fixes) >= 3
    assert contrast_ratio(fixed["text_color"], fixed["bg_color"]) >= 4.5
    assert contrast_ratio(fixed["muted_color"], fixed["surface_color"]) >= 4.5
    assert contrast_ratio(fixed["accent_color"], fixed["bg_color"]) >= 4.5


def test_custom_theme_crud_duplicate_delete_and_json_export_import(tmp_path: Path, monkeypatch) -> None:
    """Nhân bản / sửa / xóa / xuất-nhập theme.json đầy đủ token mở rộng & bảo vệ theme tích hợp."""
    cfg_dir = tmp_path / "crud_cfg"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(cfg_dir))

    custom = {
        "id": "plant_alpha_dark",
        "name": "Xưởng Alpha Đêm",
        "tagline": "Theme vận hành ca đêm",
        "is_light": False,
        "bg_color": "#101923",
        "surface_color": "#182534",
        "surface_alt_color": "#203144",
        "border_color": "#2F455E",
        "text_color": "#EDF4FA",
        "muted_color": "#94ABC2",
        "accent_color": "#38BDF8",
        "chart_palette": ["#38BDF8", "#F59E0B", "#34D399", "#FB7185", "#A78BFA"],
        "font_family": "Be Vietnam Pro",
        "title_font_family": "Inter",
        "mono_font": "JetBrains Mono",
        "base_font_size": 14,
        "title_font_size": 23,
        "corner_radius": 10,
        "footer_position": "bottom-center",
        "logo_position": "top-left",
    }
    saved = save_custom_theme(custom)
    assert saved["id"] == "plant_alpha_dark"
    assert len(list_custom_themes()) == 1

    # Nhân bản theme tùy chỉnh & nhân bản theme tích hợp
    dup_custom = duplicate_custom_theme(saved["id"])
    assert dup_custom["id"] != saved["id"]
    assert "Bản sao" in dup_custom["name"]
    assert dup_custom["corner_radius"] == 10

    dup_builtin = duplicate_custom_theme("engineering-navy")
    assert dup_builtin["id"] not in THEME_PRESETS
    assert dup_builtin["custom"] is True
    assert len(list_custom_themes()) == 3
    assert len(list_all_themes()) == len(THEME_PRESETS) + 3

    # Xuất & Nhập theme.json round-trip
    raw_json = export_theme_json(saved)
    json_path = tmp_path / "plant_alpha_dark.theme.json"
    json_path.write_text(raw_json, encoding="utf-8")
    reimported = import_theme_json(json_path.read_text(encoding="utf-8"))
    assert reimported["bg_color"] == "#101923"
    assert reimported["accent_color"] == "#38BDF8"
    assert reimported["corner_radius"] == 10
    assert reimported["title_font_size"] == 23
    assert reimported["title_font_family"] == "Segoe UI"  # Inter ánh xạ font Windows an toàn
    assert reimported["footer_position"] == "bottom-center"
    assert reimported["logo_position"] == "top-left"

    # Xóa custom được, xóa built-in bị chặn
    assert delete_custom_theme(dup_custom["id"]) is True
    assert get_custom_theme(dup_custom["id"]) is None
    assert delete_custom_theme("industrial-steel-dark") is False

    # Kiểm qua StudioBridge CRUD + live edit + persistence qua Bridge mới (giả lập restart)
    _app = QGuiApplication.instance() or QGuiApplication([])
    b1 = StudioBridge()
    b1.loadThemeForEditing(saved["id"])
    b1.updateExtractedStyleField("corner_radius", "14")
    b1.updateExtractedStyleField("accent_color", "#22D3EE")
    b1.saveExtractedStyleAsTheme("Xưởng Alpha Đêm v2")
    b1.applyExtractedStyle()
    assert b1.activeSlideTheme["corner_radius"] == 14
    assert b1.activeSlideTheme["accent_color"] == "#22D3EE"

    # Restart simulation: tạo StudioBridge mới đọc lại project & custom theme từ đĩa
    b2 = StudioBridge()
    assert any(t["id"] == saved["id"] and t["corner_radius"] == 14 for t in b2.customThemesList)
    assert b2.activeSlideTheme["accent_color"] == "#22D3EE"
    assert len(b2.themePreviewSlides) == 3
    assert [s["layout"] for s in b2.themePreviewSlides] == ["kpi", "chart", "table"]


def test_modified_modules_comply_with_python_311_ast() -> None:
    """Đảm bảo các file vừa thêm/sửa tuân thủ chặt cú pháp Python 3.11."""
    repo = Path(__file__).resolve().parent.parent
    targets = [
        repo / "app" / "style_reference.py",
        repo / "app" / "design_system.py",
        repo / "app" / "templates.py",
        repo / "app" / "pptx_export.py",
        repo / "app" / "ui" / "bridge.py",
        repo / "tests" / "test_custom_theme_pptx.py",
    ]
    for path in targets:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 11))
