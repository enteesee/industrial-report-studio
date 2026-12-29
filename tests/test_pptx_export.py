"""Tests xuất PPTX native 13 layout, 6 theme, đa kích thước, Preset & ZIP thuần RAM không ghi .pptx xuống đĩa."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from app.ingest import ingest_file, resolve_source_pptx_bytes
from app.pptx_export import (
    export_html,
    export_markdown,
    export_pptx_bytes,
    export_pptx_to_zip_bytes,
    export_report_to_disk,
)
from app.settings import (
    ReportSettings,
    delete_preset,
    get_preset,
    list_presets,
    rename_preset,
    save_preset,
)
from app.templates import VALID_LAYOUTS, build_demo_slide_plan, list_themes


def _collect_slide_text(slide) -> str:
    parts = []
    for sh in slide.shapes:
        if sh.has_text_frame:
            parts.append(sh.text_frame.text)
        if sh.has_table:
            for row in sh.table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts)


def test_export_demo_pptx_native_charts_tables_and_notes() -> None:
    for tpl_id in ("production", "quality", "maintenance", "progress"):
        plan = build_demo_slide_plan(template_id=tpl_id, slide_count=8)
        raw = export_pptx_bytes(plan)
        assert len(raw) > 20000

        prs = Presentation(io.BytesIO(raw))
        assert len(prs.slides) == 8

        has_native_chart = False
        has_native_table = False
        notes_count = 0

        for slide in prs.slides:
            for sh in slide.shapes:
                if sh.has_chart:
                    has_native_chart = True
                    assert len(sh.chart.plots) >= 1
                    assert len(sh.chart.plots[0].series) >= 1
                if sh.has_table:
                    has_native_table = True
                    assert len(sh.table.rows) >= 2
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
                notes_count += 1

        assert has_native_chart is True
        assert has_native_table is True
        assert notes_count == 8

    plan = build_demo_slide_plan(template_id="production", slide_count=8)
    md = export_markdown(plan)
    assert "# " in md and "DỮ LIỆU MẪU" in md
    html_doc = export_html(plan)
    assert "@media print" in html_doc and "DỮ LIỆU MẪU" in html_doc


def test_zip_export_zero_pptx_on_disk_and_roundtrip_read(tmp_path: Path) -> None:
    """SPEC 11.2: Chế độ ZIP dựng PPTX thuần RAM -> đúng 1 entry .pptx, đọc lại khớp, 0 file .pptx trên đĩa!"""
    plan = build_demo_slide_plan(template_id="production", slide_count=6)
    out_dir = tmp_path / "out_zip_only"
    settings = ReportSettings(
        export_format="zip",
        filename_pattern="BaoCao_{title}_{date}",
        date_text="20261228",
        confidentiality_label="Nội bộ",
    )

    # 1. Test BytesIO ZIP trực tiếp
    zip_bytes, inner_name = export_pptx_to_zip_bytes(plan, settings=settings)
    assert inner_name.endswith(".pptx")
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        assert len(names) == 1
        assert names[0] == inner_name
        inner_pptx_bytes = zf.read(names[0])

    prs_ram = Presentation(io.BytesIO(inner_pptx_bytes))
    assert len(prs_ram.slides) == 6
    assert "DỮ LIỆU MẪU" in _collect_slide_text(prs_ram.slides[0]).upper()

    # 2. Test xuất xuống đĩa ở chế độ `zip` -> QUÉT TOÀN BỘ tmp_path KHÔNG CÓ BẤT KỲ FILE .pptx NÀO!
    res = export_report_to_disk(out_dir, plan, settings=settings)
    assert res["format"] == "zip"
    assert Path(res["zip_path"]).exists()
    assert Path(res["zip_path"]).suffix == ".zip"

    all_pptx_on_disk = list(tmp_path.rglob("*.pptx"))
    assert all_pptx_on_disk == [], f"Phát hiện file .pptx rò rỉ xuống đĩa ở zip mode: {all_pptx_on_disk}"

    # Đọc lại file .zip trên đĩa khớp slide và nội dung
    with zipfile.ZipFile(res["zip_path"], "r") as zf:
        assert len(zf.namelist()) == 1
        prs_disk = Presentation(io.BytesIO(zf.read(zf.namelist()[0])))
        assert len(prs_disk.slides) == 6

    # 3. Test chế độ `both` xuất cả .pptx và .zip
    both_dir = tmp_path / "out_both"
    both_settings = ReportSettings(export_format="both", date_text="20261228")
    res_both = export_report_to_disk(both_dir, plan, settings=both_settings)
    assert Path(res_both["pptx_path"]).exists()
    assert Path(res_both["zip_path"]).exists()


def test_slide_sizes_logo_and_settings_fidelity(tmp_path: Path) -> None:
    """SPEC 11.1: Kiểm tra kích thước slide 16:9, 4:3, 16:10, A4 ngang/dọc, Custom cm + logo + tắt speaker notes."""
    plan = build_demo_slide_plan(template_id="technical", slide_count=4)

    # Tạo ảnh logo PNG thật
    logo_file = tmp_path / "logo.png"
    Image.new("RGB", (120, 40), color=(232, 106, 23)).save(logo_file)

    size_cases = [
        ("16:9", {}, 13.333, 7.5),
        ("4:3", {}, 10.0, 7.5),
        ("16:10", {}, 12.8, 8.0),
        ("a4_landscape", {}, 11.693, 8.268),
        ("a4_portrait", {}, 8.268, 11.693),
        ("custom", {"custom_width": 25.4, "custom_height": 19.05, "custom_unit": "cm"}, 10.0, 7.5),
    ]
    for size_key, extra, exp_w, exp_h in size_cases:
        cfg = ReportSettings(
            slide_size=size_key,
            logo_path=str(logo_file),
            company_name="Nhà máy Tự động hóa A",
            confidentiality_label="Nội bộ",
            speaker_notes_enabled=False,
            **extra,
        )
        raw = export_pptx_bytes(plan, settings=cfg)
        prs = Presentation(io.BytesIO(raw))
        assert abs(prs.slide_width / Inches(1) - exp_w) < 0.02
        assert abs(prs.slide_height / Inches(1) - exp_h) < 0.02
        # Tắt speaker notes -> không có ghi chú nào được ghi
        for slide in prs.slides:
            if slide.has_notes_slide:
                assert slide.notes_slide.notes_text_frame.text.strip() == ""
        # Có logo picture shape trên bìa
        has_picture = any(getattr(sh, "shape_type", None) == 13 for sh in prs.slides[0].shapes)
        assert has_picture is True


def test_all_13_layouts_and_6_themes_render_cleanly() -> None:
    """SPEC 12.3: Kiểm tra dựng PPTX đủ 13 layout và 6 theme công nghiệp."""
    themes = list_themes()
    assert len(themes) >= 6

    slides = []
    for idx, layout in enumerate(VALID_LAYOUTS):
        slides.append(
            {
                "layout": layout,
                "title": f"Slide {idx + 1} — Layout {layout}",
                "conclusion": "" if layout == "cover" else f"Kết luận kiểm chứng bố cục {layout}.",
                "bullets": ["Điểm 1: OEE 84.2%", "Điểm 2: Downtime 6.0h", "Điểm 3: Hành động khắc phục"],
                "left_title": "Trước cải tiến",
                "left_bullets": ["Chu kỳ 42s", "Phế phẩm 2.4%"],
                "right_title": "Sau cải tiến",
                "right_bullets": ["Chu kỳ 35.9s", "Phế phẩm 1.2%"],
                "kpis": [
                    {"label": "OEE", "value": "84.2", "unit": "%", "delta": "+2.2%", "rag": "green"},
                    {"label": "MTTR", "value": "38", "unit": "p", "delta": "-5p", "rag": "amber"},
                ],
                "table": {"headers": ["Máy", "OEE", "Trạng thái"], "rows": [["CNC-01", "84.2%", "ĐẠT"]]},
                "chart": {
                    "type": "column",
                    "title": "OEE",
                    "categories": ["C1", "C2"],
                    "series": [{"name": "Thực tế", "values": [84.2, 71.5]}],
                },
                "steps": [
                    {"step": "01", "title": "Tiếp nhận", "detail": "Đo kiểm", "rag": "green"},
                    {"step": "02", "title": "Xử lý", "detail": "Hiệu chuẩn", "rag": "amber"},
                ],
                "milestones": [
                    {"date": "T11", "title": "M&E", "detail": "Lắp tủ", "rag": "amber"},
                    {"date": "T12", "title": "SAT", "detail": "Nghiệm thu", "rag": "green"},
                ],
                "risks": [
                    {"risk": "Quá nhiệt", "impact": "Dừng máy", "rag": "red", "action": "Thay quạt", "owner": "Bảo trì", "deadline": "T12"}
                ],
                "image_caption": "Sơ đồ bố trí cảm biến Chuyền 2",
                "notes": f"Speaker note cho {layout}",
                "source": "Nguồn: Kiểm thử nội bộ",
            }
        )

    plan = {"title": "Bộ kiểm thử 13 layout", "subtitle": "Tất cả bố cục", "theme": themes[1]["id"], "slides": slides}
    raw = export_pptx_bytes(plan)
    prs = Presentation(io.BytesIO(raw))
    assert len(prs.slides) == len(VALID_LAYOUTS) == 13


def test_presets_save_rename_reopen_delete(tmp_path: Path) -> None:
    """SPEC 11.1: Preset lưu/mở lại/đổi tên/xóa hoạt động chuẩn."""
    presets_file = tmp_path / "presets.json"
    initial = list_presets(presets_path=presets_file)
    assert len(initial) >= 3  # 3 preset mặc định

    created = save_preset(
        "Ca đêm Xưởng B (ZIP)",
        ReportSettings(slide_size="4:3", export_format="zip", company_name="Xưởng B"),
        presets_path=presets_file,
    )
    loaded = get_preset(created["id"], presets_path=presets_file)
    assert loaded is not None
    assert loaded["settings"]["slide_size"] == "4:3"
    assert loaded["settings"]["export_format"] == "zip"

    renamed = rename_preset(created["id"], "Ca đêm Xưởng B v2", presets_path=presets_file)
    assert renamed["name"] == "Ca đêm Xưởng B v2"

    assert delete_preset(created["id"], presets_path=presets_file) is True
    assert get_preset(created["id"], presets_path=presets_file) is None


def test_edit_existing_pptx_preserves_unselected_slides_and_original_file(
    tmp_path: Path, monkeypatch
) -> None:
    """SPEC 9.6: Sửa slide 2 trong file .pptx 3 slide -> slide 1 & 3 giữ nguyên, file gốc không đổi."""
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(tmp_path / "cache"))

    prs_orig = Presentation()
    prs_orig.slide_width = Inches(13.333)
    prs_orig.slide_height = Inches(7.5)

    s1 = prs_orig.slides.add_slide(prs_orig.slide_layouts[1])
    s1.shapes.title.text = "SLIDE_1_GOC_KHONG_DUOC_SUA"
    s1.placeholders[1].text = "Thông tin cố định của nhà máy Bắc Ninh"
    s1.notes_slide.notes_text_frame.text = "NOTE_SLIDE_1_NGUYEN_BAN"

    s2 = prs_orig.slides.add_slide(prs_orig.slide_layouts[1])
    s2.shapes.title.text = "SLIDE_2_CU_CAN_CAP_NHAT"
    s2.placeholders[1].text = "Số liệu cũ OEE = 70%"
    s2.notes_slide.notes_text_frame.text = "Note cũ slide 2"

    s3 = prs_orig.slides.add_slide(prs_orig.slide_layouts[5])
    s3.shapes.title.text = "SLIDE_3_BANG_GOC_GIU_NGUYEN"
    tbl_shape = s3.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(6), Inches(2))
    tbl_shape.table.cell(0, 0).text = "May"
    tbl_shape.table.cell(0, 1).text = "TrangThai"
    tbl_shape.table.cell(1, 0).text = "CNC-99"
    tbl_shape.table.cell(1, 1).text = "ON_DINH"
    s3.notes_slide.notes_text_frame.text = "NOTE_SLIDE_3_NGUYEN_BAN"

    orig_buf = io.BytesIO()
    prs_orig.save(orig_buf)
    orig_bytes = orig_buf.getvalue()

    orig_pptx_file = tmp_path / "factory_deck.pptx"
    orig_pptx_file.write_bytes(orig_bytes)
    orig_sha256 = hashlib.sha256(orig_pptx_file.read_bytes()).hexdigest()

    ing = ingest_file("factory_deck.pptx", orig_bytes, persist=True, source_path=str(orig_pptx_file))
    slide_plan = ing["parsed_pptx"]
    assert len(slide_plan["slides"]) == 3
    # Không copy file gốc vào uploads/ (kể cả .bin)
    assert not (tmp_path / "uploads").exists() or list((tmp_path / "uploads").iterdir()) == []

    resolved_bytes, err_msg = resolve_source_pptx_bytes(
        {"source_path": str(orig_pptx_file), "filename": "factory_deck.pptx", "source_id": ing["source_id"]}
    )
    assert err_msg == ""
    assert resolved_bytes == orig_bytes

    slide_plan["slides"][0]["edited"] = False
    slide_plan["slides"][2]["edited"] = False
    slide_plan["slides"][1]["edited"] = True
    slide_plan["slides"][1]["layout"] = "kpi"
    slide_plan["slides"][1]["title"] = "SLIDE_2_DA_CAP_NHAT_OEE_Q4"
    slide_plan["slides"][1]["conclusion"] = "OEE quý 4 tăng lên 84.6%."
    slide_plan["slides"][1]["kpis"] = [
        {"label": "OEE Quý 4", "value": "84.6", "unit": "%", "delta": "+4.6đ%", "rag": "green"}
    ]
    slide_plan["slides"][1]["notes"] = "Ghi chú mới cho slide 2 sau khi cập nhật."

    out_bytes = export_pptx_bytes(slide_plan, source_pptx_bytes=resolved_bytes)
    assert hashlib.sha256(orig_pptx_file.read_bytes()).hexdigest() == orig_sha256

    prs_out = Presentation(io.BytesIO(out_bytes))
    assert len(prs_out.slides) == 3

    t1 = _collect_slide_text(prs_out.slides[0])
    assert "SLIDE_1_GOC_KHONG_DUOC_SUA" in t1
    assert prs_out.slides[0].notes_slide.notes_text_frame.text == "NOTE_SLIDE_1_NGUYEN_BAN"

    t2 = _collect_slide_text(prs_out.slides[1])
    assert "SLIDE_2_DA_CAP_NHAT_OEE_Q4" in t2
    assert "84.6" in t2
    assert "SLIDE_2_CU_CAN_CAP_NHAT" not in t2

    t3 = _collect_slide_text(prs_out.slides[2])
    assert "SLIDE_3_BANG_GOC_GIU_NGUYEN" in t3
    assert "CNC-99" in t3
    assert prs_out.slides[2].notes_slide.notes_text_frame.text == "NOTE_SLIDE_3_NGUYEN_BAN"
