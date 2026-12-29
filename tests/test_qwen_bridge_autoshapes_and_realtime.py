"""Kiểm thử hồi quy toàn diện: Qwen JSON resilience, prompt supremacy, cầu nối sáng tạo,
thư viện AutoShape PowerPoint chuẩn, tương phản 6 theme, Live View realtime và khổ dọc A4."""
from __future__ import annotations

import io
import json
import zipfile

import pytest
from pptx import Presentation

from app.brief import brief_block, extract_brief, repair_deck_brief
from app.design_system import contrast_ratio
from app.graphics import compile_scene, render_scene_png_bytes
from app.live_stream import SlideStreamExtractor, extract_stream_headlines
from app.pipeline import normalize_slide, parse_prompt_directives
from app.pptx_export import export_pptx_bytes
from app.settings import ReportSettings
from app.template_first import (
    apply_template_first,
    apply_template_first_single,
    compile_visual_intent,
    scene_feedback_for_model,
)
from app.templates import THEME_PRESETS, resolve_theme


def test_messy_qwen_json_resilience_no_blank_slides():
    """Các biến thể JSON hay gặp của Qwen Flash đều được chuẩn hóa đủ nội dung, không tạo slide rỗng."""
    # 1. two-col chỉ trả bullets (thiếu left_bullets/right_bullets)
    s_two = normalize_slide({
        "layout": "two-col",
        "title": "So sánh triển khai Camera AI tại 2 kho",
        "bullets": [
            "Kho Bắc: 12 camera cố định, băng thông 1 Gbps",
            "Kho Bắc: phát hiện thiếu mũ bảo hộ đạt 94%",
            "Kho Nam: 18 camera PTZ, xử lý tại Edge Jetson",
            "Kho Nam: độ trễ cảnh báo trung bình 180 ms",
        ],
    }, 2)
    assert len(s_two["left_bullets"]) == 2
    assert len(s_two["right_bullets"]) == 2

    # 2. Chart.js style (labels + datasets + type=bar)
    s_ch = normalize_slide({
        "layout": "chart",
        "title": "Độ chính xác nhận diện lỗi theo ca",
        "chart": {
            "type": "bar",
            "labels": ["Ca 1", "Ca 2", "Ca 3"],
            "datasets": [{"label": "Precision %", "data": [96.2, 91.8, 94.5]}],
            "target": 95.0,
        },
    }, 3)
    assert s_ch["chart"]["type"] == "bar"
    assert s_ch["chart"]["categories"] == ["Ca 1", "Ca 2", "Ca 3"]
    assert s_ch["chart"]["series"][0]["values"] == [96.2, 91.8, 94.5]
    assert s_ch["chart"]["target_value"] == 95.0

    # 3. steps & milestones là mảng chuỗi thay vì mảng object
    s_proc = normalize_slide({
        "layout": "process",
        "title": "Quy trình triển khai 4 giai đoạn",
        "steps": [
            "Khảo sát hiện trường — đo ánh sáng và góc lắp đặt",
            "Lắp đặt Edge Box — cấu hình RTSP và nguồn dự phòng",
            "Huấn luyện tinh chỉnh — gắn nhãn 2.500 ảnh thực tế",
            "Nghiệm thu vận hành — thử tải 72 giờ liên tục",
        ],
    }, 4)
    assert len(s_proc["steps"]) == 4
    assert s_proc["steps"][0]["title"] == "Khảo sát hiện trường"
    assert "ánh sáng" in s_proc["steps"][0]["detail"]

    s_tl = normalize_slide({
        "layout": "timeline",
        "title": "Lộ trình triển khai Q1–Q4",
        "milestones": ["T01: Khảo sát", "T02: Thí điểm", "T03: Nhân rộng"],
    }, 5)
    assert len(s_tl["milestones"]) == 3
    assert s_tl["milestones"][0]["date"] == "T01"

    # 4. conclusion chỉ có recommendations, không có bullets
    s_con = normalize_slide({
        "layout": "conclusion",
        "title": "Phê duyệt ngân sách thí điểm 350 triệu",
        "recommendations": ["Duyệt mua 4 Jetson Orin trong tuần này", "Chốt lịch lắp kho Bắc trước 20/01"],
    }, 6)
    assert len(s_con["bullets"]) == 2
    assert s_con["conclusion"]


def test_prompt_directives_and_brief_anti_oee_contamination():
    """Trích xuất yêu cầu số slide/ngôn ngữ/trực quan chuẩn xác và không dính mẫu OEE."""
    d = parse_prompt_directives("Tạo báo cáo 6-8 slide tiếng Anh về triển khai Camera AI giám sát an toàn kho")
    assert d["target_total"] == 8

    brief = extract_brief(
        prompt="Lập báo cáo 8 slide đề xuất hệ thống Camera AI giám sát an toàn kho hàng, kèm biểu đồ so sánh độ chính xác và sơ đồ kiến trúc",
        title="Báo cáo Hiệu suất Vận hành Xưởng A",
        objective="Tổng hợp OEE, phế phẩm và kế hoạch cải tiến dây chuyền sản xuất",
    )
    blk = brief_block(brief)
    assert "KHÔNG tự chèn ví dụ OEE" in blk
    assert "Báo cáo Hiệu suất Vận hành Xưởng A" not in blk
    assert "chart" in brief["requested_visuals"]
    assert "diagram" in brief["requested_visuals"]

    # repair_deck_brief giữ nguyên semantic variant từ cầu nối visual_intent
    deck = {
        "slides": [
            {"layout": "cover", "title": "Camera AI Kho", "conclusion": "Đề xuất triển khai"},
            {"layout": "kpi", "variant": "hero_split", "title": "Hiệu quả chính", "kpis": [{"label": "Độ chính xác", "value": "96", "unit": "%", "rag": "green"}]},
            {"layout": "chart", "variant": "focus_chart", "title": "Xu hướng cảnh báo", "chart": {"categories": ["T1", "T2"], "series": [{"name": "Lỗi", "values": [10, 4]}]}},
            {"layout": "conclusion", "variant": "editorial", "title": "Quyết định", "bullets": ["Duyệt ngân sách"]},
        ]
    }
    repair_deck_brief(deck, brief)
    assert deck["slides"][1]["variant"] == "hero_split"
    assert deck["slides"][2]["variant"] == "focus_chart"


def test_visual_intent_creative_bridge_changes_real_scene_geometry():
    """visual_intent thực sự thay đổi hình học scene + sinh được AutoShape composite + trả scene feedback."""
    theme = resolve_theme("editorial-executive")
    kpis = [
        {"label": "Độ chính xác", "value": "96,4", "unit": "%", "delta": "+4,2%", "target": "≥ 95%", "rag": "green", "progress": 96},
        {"label": "Độ trễ xử lý", "value": "180", "unit": "ms", "delta": "−40 ms", "target": "≤ 250 ms", "rag": "green", "progress": 88},
        {"label": "Cảnh báo giả", "value": "1,8", "unit": "%", "delta": "−2,1%", "target": "≤ 2,0%", "rag": "amber", "progress": 82},
    ]
    base_kpi, _ = apply_template_first_single({"layout": "kpi", "title": "Chỉ số AI", "kpis": kpis}, index=1, total=5)
    hero_kpi, _ = apply_template_first_single(
        {"layout": "kpi", "title": "Chỉ số AI", "kpis": kpis,
         "visual_intent": {"focal": "hero_number", "hero_visual": "kpi_sparkline"}},
        index=1, total=5,
    )
    assert hero_kpi["variant"] == "hero_split"
    sc_base = compile_scene(base_kpi, theme, number=2, total=5)
    sc_hero = compile_scene(hero_kpi, theme, number=2, total=5)
    assert sc_base["qc"]["passed"] and sc_hero["qc"]["passed"]
    assert len(sc_hero["primitives"]) != len(sc_base["primitives"]) or sc_hero["primitives"][10]["w"] != sc_base["primitives"][10]["w"]

    # Chart single_focus -> focus_chart toàn rộng
    ch_slide, _ = apply_template_first_single({
        "layout": "chart", "title": "Tốc độ xử lý",
        "chart": {"type": "bar", "categories": ["Kho A", "Kho B", "Kho C"], "series": [{"name": "FPS", "values": [28, 24, 30]}], "target_value": 25},
        "bullets": ["Kho C đạt 30 FPS ổn định"],
        "visual_intent": {"focal": "chart", "block_relation": "single_focus"},
    }, index=2, total=5)
    assert ch_slide["variant"] == "focus_chart"
    sc_ch = compile_scene(ch_slide, theme, number=3, total=5)
    chart_prim = next(p for p in sc_ch["primitives"] if p["type"] == "chart")
    assert chart_prim["w"] >= 1350.0

    # visual_intent hero_visual=cycle_diagram -> tự tạo graphic_spec AutoShape chuẩn
    cyc_slide, _ = apply_template_first_single({
        "layout": "agenda", "title": "Chu trình cải tiến mô hình AI",
        "bullets": ["Thu thập ảnh lỗi", "Gắn nhãn chuyên gia", "Huấn luyện lại", "Triển khai Edge"],
        "visual_intent": {"hero_visual": "cycle_diagram", "mood": "technical"},
    }, index=3, total=5)
    assert cyc_slide["layout"] == "graphic"
    assert cyc_slide["graphic_spec"]["kind"] == "cycle_diagram"
    sc_cyc = compile_scene(cyc_slide, theme, number=4, total=5)
    assert sc_cyc["qc"]["passed"]

    fb = scene_feedback_for_model([hero_kpi, ch_slide, cyc_slide], [sc_hero, sc_ch, sc_cyc])
    assert "thẩm mỹ" in fb and "hero_split" in fb and "focus_chart" in fb


@pytest.mark.parametrize("kind", [
    "chevron_process", "cycle_diagram", "funnel_diagram",
    "pyramid_diagram", "hub_spoke", "matrix_2x2", "pillars_diagram",
])
@pytest.mark.parametrize("theme_id", ["editorial-executive", "data-journalism-dark", "technical-blueprint", "swiss-industrial"])
def test_powerpoint_autoshape_composite_graphics_compile_qc_and_export(kind, theme_id):
    """7 dạng đồ họa ghép AutoShape chuẩn PowerPoint chạy sạch trên cả theme sáng lẫn tối và xuất ra MSO_SHAPE thật."""
    theme = resolve_theme(theme_id)
    slide = {
        "layout": "graphic",
        "title": f"Minh họa {kind} trên {theme_id}",
        "conclusion": "Ghép trực tiếp từ các AutoShape chuẩn của PowerPoint, không vẽ tự do méo mó.",
        "graphic_spec": {"kind": kind},
        "source": "Nguồn: kiểm thử tự động",
    }
    scene = compile_scene(slide, theme, number=2, total=5)
    assert scene["qc"]["passed"], (kind, theme_id, scene["qc"])
    png = render_scene_png_bytes(scene, width=800)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"

    pptx_bytes = export_pptx_bytes({"title": "Test", "theme": theme_id, "slides": [slide]})
    prs = Presentation(io.BytesIO(pptx_bytes))
    assert len(prs.slides) == 1
    with zipfile.ZipFile(io.BytesIO(pptx_bytes)) as zf:
        xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
    expected_prst = {
        "chevron_process": ("homePlate", "chevron"),
        "cycle_diagram": ("donut", "ellipse"),
        "funnel_diagram": ("trapezoid",),
        "pyramid_diagram": ("triangle", "trapezoid"),
        "hub_spoke": ("hexagon", "donut"),
        "matrix_2x2": ("roundRect",),
        "pillars_diagram": ("trapezoid", "snip2DiagRect"),
    }[kind]
    for prst in expected_prst:
        assert f'prst="{prst}"' in xml, f"{kind} thiếu PowerPoint AutoShape {prst}"


def test_architecture_uses_user_bullets_instead_of_preset_boilerplate():
    """Khi AI quên điền nodes nhưng có bullets thật, _gen_architecture dùng bullets của user chứ không đổ preset mẫu."""
    theme = resolve_theme("technical-blueprint")
    slide = {
        "layout": "graphic",
        "title": "Kiến trúc hệ thống Camera AI kho lạnh",
        "conclusion": "Xử lý tại biên giúp phản hồi dưới 200 ms.",
        "bullets": [
            "Camera nhiệt IP67 — giám sát cửa kho -20°C",
            "Jetson Orin Edge — chạy mô hình nhận diện sự cố",
            "Cơ sở dữ liệu Historian — lưu nhật ký cảnh báo",
            "Cloud Dashboard — tổng hợp báo cáo toàn quốc",
        ],
        "graphic_spec": {"kind": "architecture_diagram"},
    }
    scene = compile_scene(slide, theme, number=2, total=4)
    assert scene["qc"]["passed"], scene["qc"]
    all_text = " ".join(str(p.get("text") or "") for p in scene["primitives"])
    assert "Camera nhiệt IP67" in all_text
    assert "Jetson Orin Edge" in all_text
    # Kiểm tra AutoShape ngữ nghĩa: có hình trụ database (can) và đám mây (cloud)
    types = {p["type"] for p in scene["primitives"]}
    assert "can" in types and "cloud" in types


def test_all_6_themes_table_contrast_and_windows_safe_fonts():
    """Cả 6 theme đều đạt WCAG >= 4.5:1 cho header + highlight_rows bảng, chỉ dùng font Windows an toàn và mặc định ZIP."""
    assert ReportSettings().export_format == "zip"
    tbl_slide = {
        "layout": "table",
        "title": "Bảng tổng hợp chi phí & hoàn vốn 4 hạng mục",
        "conclusion": "Tổng đầu tư 420 triệu đồng, hoàn vốn sau 14 tháng vận hành.",
        "table": {
            "headers": ["Hạng mục", "Chi phí (tr.đ)", "Trạng thái", "Chủ trì"],
            "rows": [
                ["Camera AI biên", "180", "ĐẠT", "Kỹ thuật"],
                ["Liên động an toàn", "140", "NGUY CƠ", "Điện tự động"],
                ["Đào tạo vận hành", "100", "CẢNH BÁO", "Sản xuất"],
            ],
            "highlight_rows": [1],
        },
        "source": "Nguồn: kiểm thử",
    }
    for tid, tdef in THEME_PRESETS.items():
        theme = resolve_theme(tid)
        assert theme["title_font_family"] != "Noto Serif"
        scene = compile_scene(tbl_slide, theme, number=2, total=4)
        assert scene["qc"]["passed"], (tid, scene["qc"])
        tprim = next(p for p in scene["primitives"] if p["type"] == "table")
        assert contrast_ratio(tprim["header_text_color"], tprim["header_fill"]) >= 4.5, tid
        assert contrast_ratio(tprim["highlight_text_color"], tprim["highlight_fill"]) >= 4.5, tid


def test_realtime_stream_draft_slide_and_headlines():
    """Live stream bóc được tiêu đề Planner/Writer, hỗ trợ khóa pages, và dựng draft_slide ngay khi slide đang stream dở."""
    planner_txt = "1. Tổng quan dự án Camera AI\n2. Kiến trúc triển khai Edge\n- Slide 3: Phân tích chi phí & ROI\n"
    heads = extract_stream_headlines(planner_txt)
    assert len(heads) >= 3

    partial_json = (
        '{"title":"Demo","pages":['
        '{"layout":"cover","title":"Báo cáo Camera AI","conclusion":"Tối ưu an toàn kho"},'
        '{"layout":"kpi","title":"Hiệu quả thí điểm Q4","conclusion":"Giảm 42% sự cố","bullets":["Độ chính xác 96%","Độ trễ 180 ms"'
    )
    stream = SlideStreamExtractor()
    res = stream.feed(partial_json)
    assert len(res["slides"]) == 1
    assert res["partial"] is not None
    assert res["partial"]["slide_index"] == 1
    assert res["partial"]["title"] == "Hiệu quả thí điểm Q4"
    assert res["partial"]["draft_slide"]["title"] == "Hiệu quả thí điểm Q4"
    assert len(res["partial"]["draft_slide"]["bullets"]) >= 1


def test_portrait_native_layout_multiple_archetypes():
    """Khổ dọc A4 biên dịch bố cục dọc tự nhiên cho nhiều layout, đạt QC và phủ trang tốt."""
    theme = resolve_theme("editorial-executive")
    slides = [
        {"layout": "cover", "title": "Báo cáo Kiểm định A4 Dọc", "conclusion": "Tóm tắt điều hành", "bullets": ["Mốc 1", "Mốc 2"]},
        {"layout": "kpi", "title": "KPI tổng hợp", "kpis": [
            {"label": "OEE", "value": "82", "unit": "%", "delta": "+3%", "target": "≥80%", "rag": "green", "progress": 88},
            {"label": "Chất lượng", "value": "99,2", "unit": "%", "delta": "+0,4%", "target": "≥99%", "rag": "green", "progress": 96},
        ]},
        {"layout": "table", "title": "Bảng chi phí", "table": {"headers": ["Mục", "Giá trị"], "rows": [["A", "120"], ["B", "85"]]}},
        {"layout": "conclusion", "title": "Quyết định phê duyệt", "conclusion": "Chốt triển khai ngay", "bullets": ["Bước 1", "Bước 2"]},
    ]
    for idx, sl in enumerate(slides):
        sc = compile_scene(sl, theme, number=idx + 1, total=len(slides), slide_w_in=8.268, slide_h_in=11.693)
        assert sc["fit"]["mode"] == "portrait"
        assert sc["qc"]["passed"], (sl["layout"], sc["qc"])


def test_bridge_live_partial_updates_analysis_and_replaces_stale_demo_slide():
    """StudioBridge._on_worker_live_partial cập nhật tiêu đề đang phân tích và thay ngay slide demo cũ bằng draft_slide."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication
    from app.ui.bridge import StudioBridge

    _app = QCoreApplication.instance() or QCoreApplication([])
    bridge = StudioBridge()
    bridge.setReportMode("create_from_text")
    bridge._is_running = True
    bridge._live_stage_state = "analysis"
    bridge._live_cleared_demo = False
    bridge._live_finalized_indices = set()

    # Bước 1: Planner đang stream tiêu đề
    bridge._on_worker_live_partial(json.dumps({
        "step": "planner", "slide_index": -1, "chars": 420,
        "draft_titles": ["Tổng quan Camera AI", "Kiến trúc Edge Jetson"],
    }))
    assert bridge.liveDraftTitles == ["Tổng quan Camera AI", "Kiến trúc Edge Jetson"]
    assert "420" in bridge.liveStagePreview

    # Bước 2: Designer bắt đầu stream Slide 0 -> xóa slide demo cũ ngay lập tức, hiện draft_slide
    bridge._on_worker_live_partial(json.dumps({
        "step": "designer", "slide_index": 0, "total_slides": 5,
        "layout": "cover", "title": "Triển khai Camera AI Kho Lạnh",
        "blocks": ["title", "conclusion"],
        "draft_slide": {
            "layout": "cover", "title": "Triển khai Camera AI Kho Lạnh",
            "conclusion": "Giảm 45% vi phạm an toàn", "bullets": ["12 camera IP67"],
        },
    }))
    assert bridge.liveStageState == "building"
    assert bridge.slideCount == 1
    assert bridge.selectedSlide["title"] == "Triển khai Camera AI Kho Lạnh"

