"""Tests đọc file đa định dạng, tính KPI bằng Python, cache SHA-256, chunking & truy hồi đoạn liên quan."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook
from pptx import Presentation

from app.ingest import (
    IngestError,
    build_reference_chunks,
    ingest_file,
    retrieve_relevant_chunks,
)


def _make_xlsx_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "OEE_Thang11"
    ws.append(["DayChuyen", "SanLuong", "OEE"])
    ws.append(["Chuyen 1", 4120, 84.2])
    ws.append(["Chuyen 2", 3210, 71.5])
    ws.append(["Chuyen 3", 3890, 81.8])
    ws.append(["Chuyen 4", 3600, 80.1])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("Biên bản vận hành xưởng A", level=1)
    doc.add_paragraph("Chuyền 2 dừng 19.5 giờ do lỗi cảm biến cấp phôi.")
    tbl = doc.add_table(rows=2, cols=3)
    tbl.rows[0].cells[0].text = "Thiết bị"
    tbl.rows[0].cells[1].text = "Sự cố"
    tbl.rows[0].cells[2].text = "Hạn xử lý"
    tbl.rows[1].cells[0].text = "CNC-04"
    tbl.rows[1].cells[1].text = "Rung trục chính"
    tbl.rows[1].cells[2].text = "15/12"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_sample_pptx_bytes() -> bytes:
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = "Báo cáo gốc tháng 11"
    s1.placeholders[1].text = "Phạm vi: Phân xưởng A"
    s1.notes_slide.notes_text_frame.text = "Ghi chú slide bìa gốc."
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_ingest_csv_xlsx_docx_pptx_kpi_and_sha256_cache(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(tmp_path / "cache"))

    # CSV + kiểm tra tính KPI bằng Python khớp chính xác số liệu (SPEC 12.4)
    csv_bytes = (
        "DayChuyen,SanLuong,OEE,Scrap\n"
        "Chuyen 1,4000,84.0%,1.0%\n"
        "Chuyen 2,3000,70.0%,3.2%\n"
        "Chuyen 3,4100,83.0%,1.1%\n"
        "Chuyen 4,4100,83.0%,1.1%\n"
    ).encode("utf-8")
    res_csv = ingest_file("oee.csv", csv_bytes)
    assert res_csv["tables_count"] == 1
    assert res_csv["cache_hit"] is False
    assert res_csv["kpi_digest"] is not None
    metrics = {m["column"]: m for m in res_csv["kpi_digest"]["metrics"]}
    assert metrics["SanLuong"]["sum"] == pytest.approx(15200.0)
    assert metrics["SanLuong"]["mean"] == pytest.approx(3800.0)
    assert metrics["OEE"]["mean"] == pytest.approx(80.0)
    assert metrics["OEE"]["min"] == pytest.approx(70.0)
    assert metrics["OEE"]["min_label"] == "Chuyen 2"
    assert metrics["OEE"]["max"] == pytest.approx(84.0)
    # Chuyền 2 có OEE thấp bất thường & Scrap cao bất thường -> phát hiện anomaly
    assert res_csv["kpi_digest"]["anomalies_count"] >= 1
    assert "Chuyen 2" in res_csv["compact_digest"]

    # Lần nạp thứ 2 cùng nội dung -> CACHE HIT theo SHA-256!
    res_csv_2 = ingest_file("oee_copy.csv", csv_bytes)
    assert res_csv_2["cache_hit"] is True
    assert res_csv_2["sha256"] == res_csv["sha256"]
    assert res_csv_2["kpi_digest"]["metrics"][0]["sum"] == pytest.approx(15200.0)

    # XLSX
    res_xlsx = ingest_file("sanluong.xlsx", _make_xlsx_bytes())
    assert res_xlsx["tables_count"] == 1
    assert "OEE_Thang11" in res_xlsx["text"]
    assert res_xlsx["kpi_digest"]["metrics_count"] == 2

    # DOCX
    res_docx = ingest_file("bienban.docx", _make_docx_bytes())
    assert res_docx["tables_count"] == 1
    assert "CNC-04" in res_docx["text"]

    # PPTX
    res_pptx = ingest_file("goc.pptx", _make_sample_pptx_bytes())
    assert res_pptx["kind"] == "pptx"
    assert res_pptx["parsed_pptx"] is not None
    assert len(res_pptx["parsed_pptx"]["slides"]) == 1
    assert res_pptx["parsed_pptx"]["slides"][0]["notes"] == "Ghi chú slide bìa gốc."

    # Lỗi định dạng không hỗ trợ & file rỗng
    with pytest.raises(IngestError):
        ingest_file("binary.exe", b"MZ\x90\x00")
    with pytest.raises(IngestError):
        ingest_file("empty.txt", b"")


def test_multi_file_priority_very_long_text_chunking_and_retrieval(
    tmp_path: Path, monkeypatch
) -> None:
    """SPEC 9.6 & 12.4: Nhiều file + ưu tiên + text cực dài -> chunking đầy đủ, cảnh báo context, truy hồi đoạn liên quan."""
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(tmp_path / "cache"))

    up1 = ingest_file("oee.csv", b"Line,OEE\nL1,84.2\nL2,71.5\n")
    up2 = ingest_file("sanluong.xlsx", _make_xlsx_bytes())
    up3 = ingest_file("bienban.docx", _make_docx_bytes())

    paragraphs = [
        f"Mục nhật ký #{i:03d}: Dây chuyền {(i % 4) + 1} ghi nhận OEE = {75 + (i % 15)}.{i % 10}%, "
        f"sản lượng đạt {3000 + i * 5} sản phẩm, thời gian dừng ngoài kế hoạch {i % 7}.5 giờ."
        for i in range(520)
    ]
    # Chèn 1 đoạn đặc thù về máy nén khí ở giữa để test truy hồi
    paragraphs[260] = "Sự cố đặc thù: Máy nén khí AC-99 tăng nhiệt độ dầu lên 98°C, cần thay bộ làm mát khẩn cấp."
    very_long_text = "\n".join(paragraphs)
    assert len(very_long_text) > 60000

    references = [
        {"name": up1["filename"], "kind": up1["kind"], "content": up1["text"], "compact_digest": up1["compact_digest"], "enabled": True, "priority": 3},
        {"name": up2["filename"], "kind": up2["kind"], "content": up2["text"], "compact_digest": up2["compact_digest"], "enabled": True, "priority": 1},
        {"name": up3["filename"], "kind": up3["kind"], "content": up3["text"], "enabled": True, "priority": 2},
        {"name": "bi_tat.txt", "kind": "document", "content": "Nội dung không được dùng", "enabled": False, "priority": 1},
    ]

    report = build_reference_chunks(
        references,
        free_text=very_long_text,
        chunk_size_chars=6000,
        context_warn_tokens=12000,
    )
    assert len(report.used_sources) == 4
    assert all(src["name"] != "bi_tat.txt" for src in report.used_sources)
    # Nguồn priority=1 (sanluong.xlsx) phải đứng trước priority=3 (oee.csv)
    names_order = [s["name"] for s in report.used_sources]
    assert names_order.index("sanluong.xlsx") < names_order.index("oee.csv")
    assert report.chunk_count >= 10
    assert report.needs_chunk_summary is True
    assert report.context_warning is not None
    assert "Cảnh báo giới hạn context" in report.context_warning

    combined_chunks = "\n".join(c["text"] for c in report.chunks)
    assert "Mục nhật ký #000:" in combined_chunks
    assert "Mục nhật ký #519:" in combined_chunks

    # Truy hồi đoạn liên quan theo từ khóa "AC-99 nhiệt độ dầu làm mát"
    top_chunks = retrieve_relevant_chunks(report.chunks, "Máy nén khí AC-99 nhiệt độ dầu làm mát", top_k=2)
    assert len(top_chunks) == 2
    assert any("AC-99" in c["text"] for c in top_chunks)
