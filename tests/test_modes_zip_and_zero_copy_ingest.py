"""Tests cho chính sách KHÔNG copy file gốc (zero-copy, không .bin, không Office/CSV trong thư mục app),
đọc tại chỗ / trong RAM, báo lỗi rõ khi file PPTX gốc bị dời/xóa, đường dẫn tiếng Việt/UNC,
ZIP ingest đa định dạng + chống zip bomb/path traversal, ZIP cho Sửa/Dịch/Theme,
bộ lọc file đa dạng và phân biệt + validate 4 chế độ làm việc."""

from __future__ import annotations

import asyncio
import errno
import io
import os
import zipfile
from pathlib import Path
from urllib.parse import quote

import pytest
from docx import Document
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation
from pypdf import PdfWriter
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication

from app.ingest import (
    MAX_ZIP_FILES,
    IngestError,
    build_pptx_or_zip_file_filters,
    build_reference_file_filters,
    build_style_ref_file_filters,
    check_source_pptx_status,
    clear_session_pptx_bytes,
    extract_single_pptx_from_bytes,
    format_os_error_vi,
    ingest_any,
    ingest_file,
    ingest_zip,
    normalize_local_path,
    read_file_bytes_safe,
    resolve_source_pptx_bytes,
)
from app.pptx_export import export_pptx_bytes
from app.slide_ir import upgrade_plan_to_ir
from app.source_registry import get_mode_role_label
from app.style_reference import analyze_style_reference
from app.ui.bridge import StudioBridge

FORBIDDEN_APP_DATA_EXTS = {
    ".pptx", ".ppt", ".xlsx", ".xls", ".docx", ".doc", ".csv", ".bin",
    ".py", ".js", ".ts", ".zip", ".png", ".jpg", ".jpeg", ".webp", ".pdf",
}
SAFE_APP_DATA_EXTS = {".json", ".txt", ".md", ".db", ".db-wal", ".db-shm", ".db-journal"}


def _make_xlsx_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "OEE_T11"
    ws.append(["DayChuyen", "SanLuong", "OEE"])
    ws.append(["Chuyen 1", 4120, 84.2])
    ws.append(["Chuyen 2", 3210, 71.5])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_docx_bytes() -> bytes:
    doc = Document()
    doc.add_paragraph("Biên bản vận hành phân xưởng A — cảm biến CNC-04.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pptx_bytes(title: str = "Báo cáo OEE Tháng 11") -> bytes:
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = title
    s1.placeholders[1].text = "Phân xưởng A — Dây chuyền 1-4"
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "Phân tích dừng máy Chuyền 2"
    s2.placeholders[1].text = "Dừng 19.5 giờ do cảm biến cấp phôi."
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _make_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=400)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_png_bytes(color: tuple[int, int, int] = (20, 40, 80)) -> bytes:
    img = Image.new("RGB", (64, 48), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_zip_bytes(entries: dict[str, bytes], compress: int = zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compress) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _assert_app_data_dir_zero_office_zero_copy(app_data_dir: Path) -> None:
    """Quét đệ quy toàn bộ thư mục dữ liệu app: tuyệt đối không sinh file Office/CSV/.bin/copy gốc."""
    uploads = app_data_dir / "uploads"
    assert not uploads.exists() or list(uploads.rglob("*")) == [], (
        f"Thư mục uploads/ không được phép chứa bản sao tệp gốc: {list(uploads.rglob('*'))}"
    )
    if not app_data_dir.exists():
        return
    for p in app_data_dir.rglob("*"):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        assert ext not in FORBIDDEN_APP_DATA_EXTS, (
            f"Phát hiện tệp cấm trong thư mục dữ liệu app: {p} (ext={ext})"
        )
        assert ext in SAFE_APP_DATA_EXTS, (
            f"Phát hiện tệp ngoài định dạng an toàn (.json/.txt/.md/.db) trong thư mục dữ liệu app: {p}"
        )


def test_zero_copy_all_file_types_and_zip_no_office_or_bin_in_app_data(tmp_path: Path, monkeypatch) -> None:
    """Nạp đủ mọi loại tài liệu + ZIP: chỉ lưu metadata + hash + nội dung trích xuất .json, KHÔNG copy file gốc (kể cả .bin)."""
    app_data = tmp_path / "app_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(app_data / "projects"))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))

    user_docs = tmp_path / "user_docs"
    user_docs.mkdir(parents=True)

    samples: list[tuple[str, bytes, str]] = [
        ("san_luong.xlsx", _make_xlsx_bytes(), "data"),
        ("erp_export.xls", b"<table><tr><th>Line</th><th>OEE</th></tr><tr><td>L1</td><td>83.5</td></tr></table>", "data"),
        ("oee.csv", b"Line,OEE\nL1,84.0\nL2,71.2\n", "data"),
        ("controller.py", b"def calc_oee(a, p, q):\n    return a * p * q\n", "code"),
        ("ui.js", b"export function renderKpi(v) { return v + '%'; }\n", "code"),
        ("types.ts", b"export interface KpiRow { line: string; oee: number; }\n", "code"),
        ("report.html", b"<html><body><h1>Report</h1></body></html>", "code"),
        ("style.css", b".kpi { color: #f08024; }\n", "code"),
        ("notes.md", "# Ghi chú ca trực\nChuyền 2 cần thay cảm biến.\n".encode("utf-8"), "primary"),
        ("log.txt", "Nhật ký vận hành ca đêm.\n".encode("utf-8"), "primary"),
        ("config.json", b'{"line": 2, "target_oee": 82.0}', "code"),
        ("deploy.yaml", b"plant: Xuong_A\nlines: [1, 2, 3, 4]\n", "code"),
        ("settings.toml", b"[oee]\ntarget = 82.0\n", "code"),
        ("query.sql", b"SELECT line, AVG(oee) FROM prod GROUP BY line;\n", "code"),
        ("sync.sh", b"#!/bin/bash\necho 'sync oee'\n", "code"),
        ("scan.pdf", _make_pdf_bytes(), "primary"),
        ("bien_ban.docx", _make_docx_bytes(), "primary"),
        ("deck_goc.pptx", _make_pptx_bytes(), "content_pptx"),
        ("mau_slide.png", _make_png_bytes(), "style_reference"),
    ]

    for fname, raw, expected_role in samples:
        src_file = user_docs / fname
        src_file.write_bytes(raw)
        res = ingest_file(fname, raw, persist=True, use_cache=True, source_path=str(src_file))
        assert res["filename"] == fname
        assert res["original_filename"] == fname
        assert res["extension"] == Path(fname).suffix.lower()
        assert res["role"] == expected_role
        assert res["file_id"] == ""
        assert res["saved_path"] == ""
        assert res["source_path"] == str(src_file)

    # Nạp thêm 1 gói ZIP tổng hợp
    bundle_zip = user_docs / "tong_hop_nha_may.zip"
    bundle_zip.write_bytes(
        _make_zip_bytes(
            {
                "data/oee_q4.xlsx": _make_xlsx_bytes(),
                "data/raw.csv": b"May,OEE\nM1,82.1\n",
                "docs/bien_ban.docx": _make_docx_bytes(),
                "slides/deck_q4.pptx": _make_pptx_bytes("Deck Q4"),
                "src/plc.py": b"def run(): return 1\n",
            }
        )
    )
    z_out = ingest_any(bundle_zip.name, bundle_zip.read_bytes(), persist=True, use_cache=True, source_path=str(bundle_zip))
    assert len(z_out["files"]) == 5
    for item in z_out["files"]:
        assert item["file_id"] == ""
        assert item["saved_path"] == ""
        assert item["archive_path"] == str(bundle_zip)

    # Cache phải có file .json an toàn
    cache_jsons = list((app_data / "cache").rglob("*.json"))
    assert len(cache_jsons) >= len(samples)

    # Quét toàn bộ thư mục dữ liệu app: 0 file Office/CSV/.bin/copy gốc!
    _assert_app_data_dir_zero_office_zero_copy(app_data)

    # File .xls nhị phân cũ (OLE2) báo lỗi tiếng Việt rõ ràng hướng dẫn chuyển đổi / nén zip
    with pytest.raises(IngestError) as exc_info:
        ingest_file("legacy.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64)
    assert "legacy.xls" in exc_info.value.message
    assert ".zip" in exc_info.value.message


def test_vietnamese_paths_unc_and_clear_vi_os_errors(tmp_path: Path, monkeypatch) -> None:
    """Đường dẫn tiếng Việt, khoảng trắng, UNC Windows & thông báo lỗi tiếng Việt rõ ràng (không copy file)."""
    app_data = tmp_path / "app_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))

    vn_dir = tmp_path / "Báo cáo Tháng 11 (Xưởng A)"
    vn_dir.mkdir(parents=True)
    vn_file = vn_dir / "Số liệu OEE chuyền 2.xlsx"
    vn_file.write_bytes(_make_xlsx_bytes())

    encoded_url = "file://" + quote(str(vn_file))
    dname, raw, resolved_p = read_file_bytes_safe(encoded_url)
    assert dname == "Số liệu OEE chuyền 2.xlsx"
    assert resolved_p == vn_file
    out = ingest_any(dname, raw, persist=True, source_path=str(resolved_p))
    assert len(out["files"]) == 1
    assert out["files"][0]["file_id"] == ""
    assert out["files"][0]["source_path"] == str(vn_file)
    _assert_app_data_dir_zero_office_zero_copy(app_data)

    # Chuẩn hóa đường dẫn Windows & UNC
    assert normalize_local_path("file:///C:/Users/K%E1%BB%B9%20s%C6%B0/B%C3%A1o%20c%C3%A1o.xlsx").endswith(
        "C:/Users/Kỹ sư/Báo cáo.xlsx"
    )
    unc_norm = normalize_local_path("file://fileserver/share/B%C3%A1o%20c%C3%A1o%20Q4.xlsx")
    assert "fileserver" in unc_norm and "Báo cáo Q4.xlsx" in unc_norm
    assert unc_norm.startswith("//") or unc_norm.startswith("\\\\")

    # Thông báo lỗi tiếng Việt rõ ràng cho từng mã lỗi hệ điều hành
    msg_einval = format_os_error_vi(OSError(errno.EINVAL, "Invalid argument"), "oee.xlsx")
    assert "oee.xlsx" in msg_einval and "Invalid argument" in msg_einval and ".zip" in msg_einval

    msg_perm = format_os_error_vi(PermissionError(errno.EACCES, "Permission denied"), "bao_cao.pptx")
    assert "bao_cao.pptx" in msg_perm and "quyền" in msg_perm.lower()

    msg_busy = format_os_error_vi(OSError(errno.EBUSY, "Resource busy"), "du_lieu.xlsx")
    assert "du_lieu.xlsx" in msg_busy and "khóa" in msg_busy.lower()

    with pytest.raises(IngestError) as missing_exc:
        read_file_bytes_safe(str(tmp_path / "khong_ton_tai.xlsx"))
    assert "khong_ton_tai.xlsx" in missing_exc.value.message


def test_unified_diverse_file_filters() -> None:
    """Bộ lọc file đa dạng dùng chung chứa đủ định dạng + .zip."""
    ref_filters = " ".join(build_reference_file_filters())
    for ext in (
        "*.pptx", "*.xlsx", "*.xls", "*.csv", "*.docx", "*.pdf", "*.md", "*.txt",
        "*.py", "*.js", "*.ts", "*.html", "*.css", "*.json", "*.yaml", "*.toml", "*.sql", "*.sh",
        "*.png", "*.jpg", "*.webp", "*.zip",
    ):
        assert ext in ref_filters, f"Thiếu {ext} trong referenceFileFilters"

    pptx_filters = " ".join(build_pptx_or_zip_file_filters())
    assert "*.pptx" in pptx_filters and "*.zip" in pptx_filters

    style_filters = " ".join(build_style_ref_file_filters())
    for ext in ("*.png", "*.jpg", "*.webp", "*.pptx", "*.zip"):
        assert ext in style_filters


def test_zip_ingest_multi_types_in_memory_and_zero_office_files_on_disk(tmp_path: Path, monkeypatch) -> None:
    """Nạp ZIP đa định dạng trong RAM, tách nguồn con ghi rõ 'trong file.zip', bỏ qua __MACOSX/ẩn, 0 file Office/bin trên đĩa."""
    app_data = tmp_path / "app_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))

    zbytes = _make_zip_bytes(
        {
            "data/oee_t11.xlsx": _make_xlsx_bytes(),
            "docs/bien_ban.docx": _make_docx_bytes(),
            "slides/mau_bao_cao.pptx": _make_pptx_bytes(),
            "src/plc_alarm.py": b"def check_alarm(temp):\n    return temp > 90\n",
            "assets/style_ref.png": _make_png_bytes(),
            "__MACOSX/._oee_t11.xlsx": b"junk macos resource fork",
            ".DS_Store": b"junk ds store",
            ".hidden/secret.txt": b"hidden dotfile",
        }
    )

    out = ingest_zip("ho_so_xuong_A.zip", zbytes, persist=True)
    files = out["files"]
    assert len(files) == 5

    orig_names = {f["original_filename"] for f in files}
    assert orig_names == {"oee_t11.xlsx", "bien_ban.docx", "mau_bao_cao.pptx", "plc_alarm.py", "style_ref.png"}

    for item in files:
        assert item["from_zip"] is True
        assert item["archive_name"] == "ho_so_xuong_A.zip"
        assert item["origin_label"] == "trong ho_so_xuong_A.zip"
        assert "(trong ho_so_xuong_A.zip)" in item["filename"]
        assert item["file_id"] == ""
        assert item["saved_path"] == ""

    xlsx_item = next(f for f in files if f["original_filename"] == "oee_t11.xlsx")
    assert xlsx_item["tables_count"] == 1
    assert xlsx_item["kpi_digest"] is not None

    _assert_app_data_dir_zero_office_zero_copy(app_data)


def test_zip_security_path_traversal_and_zip_bomb_blocked(tmp_path: Path, monkeypatch) -> None:
    """Chặn path traversal, zip bomb (tỉ lệ nén, số file, tổng dung lượng giải nén)."""
    app_data = tmp_path / "app_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))

    evil_traversal = _make_zip_bytes({"../../etc/passwd.txt": b"root:x:0:0"})
    with pytest.raises(IngestError) as e1:
        ingest_zip("evil.zip", evil_traversal)
    assert "path traversal" in e1.value.message.lower()

    evil_abs = _make_zip_bytes({"/tmp/pwn.txt": b"bad"})
    with pytest.raises(IngestError) as e2:
        ingest_zip("abs.zip", evil_abs)
    assert "path traversal" in e2.value.message.lower()

    evil_win = _make_zip_bytes({"C:\\Windows\\win.txt": b"bad"})
    with pytest.raises(IngestError) as e3:
        ingest_zip("win.zip", evil_win)
    assert "path traversal" in e3.value.message.lower()

    too_many = _make_zip_bytes({f"f_{i:03d}.txt": b"ok" for i in range(MAX_ZIP_FILES + 5)})
    with pytest.raises(IngestError) as e4:
        ingest_zip("many.zip", too_many)
    assert str(MAX_ZIP_FILES) in e4.value.message

    bomb_payload = b"0" * (2 * 1024 * 1024)
    bomb_zip = _make_zip_bytes({"bomb.txt": bomb_payload}, compress=zipfile.ZIP_DEFLATED)
    with pytest.raises(IngestError) as e5:
        ingest_zip("bomb.zip", bomb_zip)
    assert "zip bomb" in e5.value.message.lower()


def test_zip_with_single_pptx_for_edit_translate_and_theme(tmp_path: Path, monkeypatch) -> None:
    """ZIP chứa đúng 1 PPTX dùng được cho Sửa slide, Dịch tài liệu và Tạo theme (0 copy, 0 ghi .pptx/.bin)."""
    app_data = tmp_path / "app_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))

    pptx_raw = _make_pptx_bytes("Deck Công ty Xưởng B")
    single_zip = _make_zip_bytes(
        {
            "__MACOSX/._deck.pptx": b"junk",
            "bao_cao/deck_xuong_B.pptx": pptx_raw,
        }
    )

    display, extracted_bytes, meta = extract_single_pptx_from_bytes("goi_pptx.zip", single_zip)
    assert "deck_xuong_B.pptx" in display
    assert "trong goi_pptx.zip" in display
    assert meta["from_zip"] is True
    assert extracted_bytes == pptx_raw

    two_pptx_zip = _make_zip_bytes({"a.pptx": pptx_raw, "b.pptx": pptx_raw})
    with pytest.raises(IngestError) as e_two:
        extract_single_pptx_from_bytes("two.zip", two_pptx_zip)
    assert "2" in e_two.value.message

    no_pptx_zip = _make_zip_bytes({"note.txt": b"hello"})
    with pytest.raises(IngestError) as e_zero:
        extract_single_pptx_from_bytes("empty_pptx.zip", no_pptx_zip)
    assert ".pptx" in e_zero.value.message

    theme_res = asyncio.run(
        analyze_style_reference(
            files=[("goi_pptx.zip", single_zip)],
            similarity="strict",
            use_cache=False,
        )
    )
    assert theme_res["ok"] is True
    assert theme_res["usage"]["total_tokens"] == 0
    assert "goi_pptx.zip" in theme_res["vision_notice"]
    assert isinstance(theme_res["theme"], dict)
    _assert_app_data_dir_zero_office_zero_copy(app_data)


def test_in_place_pptx_and_moved_deleted_file_reports_clear_error(tmp_path: Path, monkeypatch) -> None:
    """Sửa slide / Dịch đọc tại chỗ từ đường dẫn gốc (hoặc ZIP tại chỗ) + báo lỗi rõ yêu cầu chọn lại nếu file gốc bị xóa/dời."""
    app_data = tmp_path / "app_data"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(app_data / "projects"))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))
    monkeypatch.setenv("IRS_PRESETS_PATH", str(app_data / "presets.json"))
    clear_session_pptx_bytes()

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()

    # 1. Nạp PPTX trực tiếp từ đường dẫn gốc (KHÔNG copy vào app_data)
    user_dir = tmp_path / "user_files"
    user_dir.mkdir(parents=True)
    orig_pptx = user_dir / "bao_cao_goc.pptx"
    orig_pptx.write_bytes(_make_pptx_bytes("Báo cáo Gốc Xưởng C"))

    loop = QEventLoop()
    bridge.slidesChanged.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    bridge.loadExistingPptx(str(orig_pptx))
    loop.exec()

    assert bridge.reportMode == "edit_pptx"
    assert bridge.validateCurrentMode()["valid"] is True
    src_meta = bridge.currentProject["source_pptx"]
    assert src_meta["source_path"] == str(orig_pptx)
    _assert_app_data_dir_zero_office_zero_copy(app_data)

    # Patch & xuất ZIP khi file gốc vẫn tồn tại -> thành công hoàn toàn trong RAM
    resolved_bytes, err = resolve_source_pptx_bytes(src_meta)
    assert err == ""
    assert resolved_bytes is not None
    patched_bytes = export_pptx_bytes(bridge.currentProject["slide_plan"], source_pptx_bytes=resolved_bytes)
    assert len(patched_bytes) > 0

    # 2. Giả lập người dùng xóa / di chuyển file PPTX gốc -> báo lỗi rõ yêu cầu chọn lại!
    orig_pptx.unlink()
    ok, missing_err, _disp = check_source_pptx_status(src_meta)
    assert ok is False
    assert "di chuyển hoặc xóa" in missing_err
    assert "chọn lại" in missing_err

    val_after_delete = bridge.validateCurrentMode()
    assert val_after_delete["valid"] is False
    assert "chọn lại" in val_after_delete["message"].lower()

    # Thử export khi file gốc đã bị xóa -> chặn với toast lỗi rõ ràng, không sinh file rác
    toasts: list[tuple[str, str]] = []
    bridge.toastEmitted.connect(lambda lvl, msg: toasts.append((lvl, msg)))
    out_dir = tmp_path / "exports_after_delete"
    bridge.exportReport(str(out_dir))
    assert any(lvl == "error" and "chọn lại" in msg.lower() for lvl, msg in toasts)
    assert not out_dir.exists()

    # 3. Nạp ZIP chứa 1 PPTX -> đọc tại chỗ trong RAM -> xóa file ZIP gốc -> báo lỗi rõ yêu cầu chọn lại
    zip_file = user_dir / "goi_bao_cao.zip"
    zip_file.write_bytes(_make_zip_bytes({"sub/deck_c.pptx": _make_pptx_bytes("Deck Trong ZIP")}))
    loop2 = QEventLoop()
    bridge.slidesChanged.connect(loop2.quit)
    QTimer.singleShot(5000, loop2.quit)
    bridge.loadExistingPptx(str(zip_file))
    loop2.exec()

    zip_src_meta = bridge.currentProject["source_pptx"]
    assert zip_src_meta["from_zip"] is True
    assert zip_src_meta["archive_path"] == str(zip_file)
    z_bytes, z_err = resolve_source_pptx_bytes(zip_src_meta)
    assert z_err == "" and z_bytes is not None

    zip_file.unlink()
    z_bytes_after, z_err_after = resolve_source_pptx_bytes(zip_src_meta)
    assert z_bytes_after is None
    assert "di chuyển hoặc xóa" in z_err_after and "chọn lại" in z_err_after

    # 4. In-memory only (không source_path): dùng RAM phiên, xóa RAM phiên -> báo chọn lại
    mem_ing = ingest_file("in_ram.pptx", _make_pptx_bytes("RAM Deck"), persist=False)
    mem_meta = {"source_id": mem_ing["source_id"], "sha256": mem_ing["sha256"], "filename": "in_ram.pptx"}
    b_ram, err_ram = resolve_source_pptx_bytes(mem_meta)
    assert err_ram == "" and b_ram is not None
    clear_session_pptx_bytes()
    b_ram2, err_ram2 = resolve_source_pptx_bytes(mem_meta)
    assert b_ram2 is None and "chọn lại" in err_ram2.lower()

    _assert_app_data_dir_zero_office_zero_copy(app_data)
    QCoreApplication.processEvents()


def test_four_modes_validation_roles_and_bridge_zip_load_zero_copy(tmp_path: Path, monkeypatch) -> None:
    """4 chế độ phân biệt rõ nhãn chạy, validate riêng, vai trò nguồn theo chế độ & nạp ZIP qua Bridge (0 copy)."""
    app_data = tmp_path / "app_data"
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(app_data))
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(app_data / "projects"))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(app_data / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(app_data / "cache"))
    monkeypatch.setenv("IRS_PRESETS_PATH", str(app_data / "presets.json"))

    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()

    assert any("*.zip" in f for f in bridge.referenceFileFilters)
    assert any("*.zip" in f for f in bridge.pptxOrZipFileFilters)
    assert any("*.zip" in f for f in bridge.styleRefFileFilters)
    assert ".zip" in bridge.corporateZipHint

    # 1. Chế độ Tạo từ mô tả (create_from_text)
    bridge.setReportMode("create_from_text")
    assert bridge.modeMeta["run_label"] == "Tạo từ mô tả"
    assert bridge.modeValidation["valid"] is True
    bridge.updateReportMetaField("objective", "")
    bridge.updateReportMetaField("title", "")
    bridge.setUserPrompt("")
    bridge.setFreeText("")
    val_text_empty = bridge.validateCurrentMode()
    assert val_text_empty["valid"] is False
    assert "mục tiêu" in val_text_empty["message"].lower()

    bridge.updateReportMetaField("objective", "Đề xuất tự động hóa đóng gói xưởng B")
    bridge.updateReportMetaField("tone", "Đề xuất đầu tư")
    bridge.updateReportMetaField("slide_count", "10")
    assert bridge.validateCurrentMode()["valid"] is True
    assert bridge.reportSettings["target_slide_count"] == 10

    plan_ir = upgrade_plan_to_ir(
        {
            "title": "Đề xuất",
            "slides": [
                {
                    "layout": "kpi",
                    "title": "Ước tính ROI",
                    "source": "[GIẢ ĐỊNH] Sản lượng tăng 12% sau tự động hóa",
                }
            ],
        }
    )
    cit = plan_ir["slides"][0]["citations"][0]
    assert cit["claim_type"] == "assumption"
    assert cit["assumption_tag"] is True

    # 2. Chế độ Tạo từ file (create_from_files)
    bridge.setReportMode("create_from_files")
    assert bridge.modeMeta["run_label"] == "Tạo báo cáo từ file"
    val_files_empty = bridge.validateCurrentMode()
    assert val_files_empty["valid"] is False
    assert "nguồn dữ kiện" in val_files_empty["message"].lower()

    # Nạp đồng thời nhiều file thường + file ZIP qua bridge
    user_dir = tmp_path / "user_inputs"
    user_dir.mkdir(parents=True)
    csv_file = user_dir / "san_luong.csv"
    csv_file.write_bytes(b"DayChuyen,OEE\nL1,84.2\nL2,71.5\n")
    docx_file = user_dir / "bien_ban.docx"
    docx_file.write_bytes(_make_docx_bytes())
    zip_data_path = user_dir / "du_lieu_oee.zip"
    zip_data_path.write_bytes(
        _make_zip_bytes(
            {
                "oee.xlsx": _make_xlsx_bytes(),
                "alarm.py": b"def alarm(): return True\n",
                "mau.png": _make_png_bytes(),
            }
        )
    )
    loop1 = QEventLoop()
    bridge.referencesChanged.connect(loop1.quit)
    QTimer.singleShot(5000, loop1.quit)
    bridge.addReferenceFiles([str(csv_file), str(docx_file), str(zip_data_path)])
    loop1.exec()

    assert len(bridge.referencesList) == 5
    assert bridge.validateCurrentMode()["valid"] is True
    assert bridge.validateCurrentMode()["factual_sources_count"] == 4
    zip_refs = [r for r in bridge.referencesList if r.get("from_zip")]
    assert len(zip_refs) == 3
    assert all("trong du_lieu_oee.zip" in str(r.get("origin_label")) for r in zip_refs)

    assert get_mode_role_label("data", "create_from_files") != get_mode_role_label("data", "create_from_text")
    assert bridge.getModeRoleLabelForMode("code", "edit_pptx") == "Code đối chiếu"

    # 3. Chế độ Sửa slide (edit_pptx)
    bridge.setReportMode("edit_pptx")
    assert bridge.modeMeta["run_label"] == "Sửa slide đã chọn"
    assert bridge.validateCurrentMode()["valid"] is False

    zip_pptx_path = user_dir / "deck_xuong_A.zip"
    zip_pptx_path.write_bytes(_make_zip_bytes({"bao_cao_A.pptx": _make_pptx_bytes("Deck Xưởng A")}))
    loop2 = QEventLoop()
    bridge.slidesChanged.connect(loop2.quit)
    QTimer.singleShot(5000, loop2.quit)
    bridge.loadExistingPptx(str(zip_pptx_path))
    loop2.exec()

    assert bridge.reportMode == "edit_pptx"
    assert bridge.validateCurrentMode()["valid"] is True
    assert bridge.currentProject["source_pptx"]["from_zip"] is True
    assert len(bridge.slidesList) == 2

    # 4. Chế độ Dịch tài liệu (translate_pptx)
    bridge.setReportMode("translate_pptx")
    assert bridge.modeMeta["run_label"] == "Dịch PPTX"
    assert bridge.validateCurrentMode()["valid"] is True
    bridge.setTranslateLanguages("auto", "")
    assert bridge.validateCurrentMode()["valid"] is False
    bridge.setTranslateLanguages("vi", "en")
    assert bridge.validateCurrentMode()["valid"] is True

    # Quét toàn bộ thư mục dữ liệu app: 0 file Office/CSV/.bin!
    _assert_app_data_dir_zero_office_zero_copy(app_data)
    QCoreApplication.processEvents()
