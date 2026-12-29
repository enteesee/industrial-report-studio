"""Mọi đường nạp/xuất tệp phải qua một hàm chuẩn hóa duy nhất.

Mô phỏng đúng dạng QML/Qt6 trả về trên Windows: QUrl thật trong QVariantList
(selectedFiles/drop.urls), chuỗi file URL percent-encoded (String(selectedFile)),
repr QUrl do str() hóa, file://localhost, UNC/ổ mạng, tên tiếng Việt + khoảng
trắng + dấu # + nháy đơn. Gốc lỗi cũ: analyzeStyleReferenceFiles truyền thẳng
str(QUrl) (repr) vào đọc file; regex bóc repr gãy với nháy đơn; QUrl(chuỗi)
cắt dấu # chưa encode thành fragment.
"""

from __future__ import annotations

import io
import json
import os
import time
import zipfile
from pathlib import Path
from urllib.parse import quote

import pytest
from PIL import Image
from pptx import Presentation
from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtGui import QGuiApplication

from app.ingest import IngestError, ingest_any, normalize_local_path, read_file_bytes_safe
from app.ui.bridge import StudioBridge, _url_list_to_local_paths, _url_to_local_path


def _pptx_bytes(title: str = "Báo cáo gốc") -> bytes:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = title
    slide.placeholders[1].text = "Nội dung slide một"
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _file_url(path: Path) -> str:
    """file URL percent-encoded như Qt sinh ra (khoảng trắng/# /tiếng Việt đều encode)."""
    return "file://" + quote(str(path))


def _wait_until(predicate, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    app = QCoreApplication.instance()
    while time.time() < deadline:
        if predicate():
            return True
        if app is not None:
            app.processEvents()
        time.sleep(0.02)
    return predicate()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Windows percent-encoded đầy đủ
        (
            "file:///C:/Users/K%E1%BB%B9%20s%C6%B0/C%23/B%C3%A1o%20c%C3%A1o%20%231.xlsx",
            "C:/Users/Kỹ sư/C#/Báo cáo #1.xlsx",
        ),
        # Dấu # / ? / khoảng trắng CHƯA encode không được cắt thành fragment/query
        ("file:///C:/C#/Báo cáo ?.xlsx", "C:/C#/Báo cáo ?.xlsx"),
        # file://localhost phải về ổ đĩa thật, không phải /C:/ (gốc ổ hiện tại)
        ("file://localhost/C:/Báo cáo.xlsx", "C:/Báo cáo.xlsx"),
        ("file://localhost/home/x/Báo.txt", "/home/x/Báo.txt"),
        # UNC / ổ mạng mọi dạng
        ("file://fileserver/share/B%C3%A1o%20c%C3%A1o.xlsx", "//fileserver/share/Báo cáo.xlsx"),
        ("file:////fileserver/share/Báo.xlsx", "//fileserver/share/Báo.xlsx"),
        (r"\\fileserver\share\Báo cáo.xlsx", r"\\fileserver\share\Báo cáo.xlsx"),
        # Dạng file: rút gọn + ổ đĩa kiểu C|
        ("file:C:/a/Báo.xlsx", "C:/a/Báo.xlsx"),
        ("file:/C:/a/Báo.xlsx", "C:/a/Báo.xlsx"),
        ("file:///C|/a/Báo.xlsx", "C:/a/Báo.xlsx"),
        ("file://C:/a/Báo.xlsx", "C:/a/Báo.xlsx"),
        # Copy-as-path của Explorer (nháy kép bao) + nháy đơn trong tên
        ('"C:\\Users\\Kỹ sư\\Báo cáo #1.xlsx"', "C:\\Users\\Kỹ sư\\Báo cáo #1.xlsx"),
        ("'C:\\Users\\O\\'Brien\\Báo.xlsx'".replace("\\'", "'"), "C:\\Users\\O'Brien\\Báo.xlsx"),
        # repr QUrl do str() hóa, kể cả tên chứa nháy đơn (regex cũ gãy ở đây)
        (
            "PySide6.QtCore.QUrl('file:///C:/Users/O\\'Brien/B%C3%A1o%20%231.xlsx')",
            "C:/Users/O'Brien/Báo #1.xlsx",
        ),
        ('PySide6.QtCore.QUrl("file:///C:/a b/Báo.xlsx")', "C:/a b/Báo.xlsx"),
        # Đường dẫn thường giữ nguyên, %20 literal trong tên KHÔNG bị giải mã
        ("/home/x/giam%20sat.txt", "/home/x/giam%20sat.txt"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_local_path_windows_matrix(raw, expected) -> None:
    out = normalize_local_path(raw)
    if os.name == "nt" and expected.startswith("//"):
        expected = "\\\\" + expected[2:].replace("/", "\\")
    elif os.name == "nt" and expected.startswith("C:/"):
        expected = expected.replace("/", "\\")
    assert out == expected
    assert _url_to_local_path(raw) == out


def test_normalize_qurl_objects_and_str_repr() -> None:
    qurl = QUrl("file:///C:/Users/K%E1%BB%B9%20s%C6%B0/C%23/O'Brien%20B%C3%A1o%20%231.xlsx")
    assert _url_to_local_path(qurl) == "C:/Users/Kỹ sư/C#/O'Brien Báo #1.xlsx" or _url_to_local_path(
        qurl
    ) == "C:\\Users\\Kỹ sư\\C#\\O'Brien Báo #1.xlsx"
    # str(QUrl) là repr — đường nạp nhiều tệp cũ chết ở đây
    assert _url_to_local_path(str(qurl)) == _url_to_local_path(qurl)
    unc = QUrl("file://fileserver/share/B%C3%A1o%20c%C3%A1o.xlsx")
    assert _url_to_local_path(unc).replace("\\", "/") == "//fileserver/share/Báo cáo.xlsx"
    assert _url_list_to_local_paths([qurl, "", None, unc]) == [
        _url_to_local_path(qurl),
        _url_to_local_path(unc),
    ]


def test_read_file_bytes_safe_real_vietnamese_hash_apostrophe_and_zip(tmp_path: Path) -> None:
    folder = tmp_path / "C# Kỹ sư O'Brien"
    folder.mkdir(parents=True)
    txt = folder / "Báo cáo #1 chuyền 2.txt"
    txt.write_text("nội dung báo cáo", encoding="utf-8")

    for raw in (
        _file_url(txt),  # percent-encoded
        "file://" + str(txt),  # # và khoảng trắng chưa encode
        QUrl.fromLocalFile(str(txt)),  # QUrl thật
        str(QUrl.fromLocalFile(str(txt))),  # repr QUrl
        f'"{txt}"',  # copy-as-path
    ):
        name, content, resolved = read_file_bytes_safe(raw)
        assert name == txt.name
        assert content.decode("utf-8") == "nội dung báo cáo"
        assert resolved == txt

    # ZIP tên tiếng Việt/# nạp qua URL encode + QUrl
    zip_path = folder / "Gói báo cáo #2.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Báo cáo trong zip.txt", "dữ liệu trong zip")
    for raw in (_file_url(zip_path), QUrl.fromLocalFile(str(zip_path))):
        name, content, resolved = read_file_bytes_safe(raw)
        assert resolved == zip_path
        out = ingest_any(name, content, persist=False, source_path=str(resolved))
        assert any("dữ liệu trong zip" in (f.get("text") or "") for f in out["files"])

    # Lỗi nêu đường dẫn ĐÃ HIỂU (giải mã) + nguyên nhân, không nêu chuỗi URL thô
    missing = folder / "Không có tệp này #9.txt"
    with pytest.raises(IngestError) as exc_info:
        read_file_bytes_safe(_file_url(missing))
    assert str(missing) in exc_info.value.message
    assert "%" not in exc_info.value.message.split("Đường dẫn đã hiểu:")[1]


def test_bridge_every_import_export_path_with_qurl(tmp_path: Path, monkeypatch) -> None:
    app_data = tmp_path / "app_data"
    for var, sub in (
        ("IRS_CONFIG_DIR", ""),
        ("IRS_PROJECTS_DIR", "projects"),
        ("IRS_UPLOADS_DIR", "uploads"),
        ("IRS_CACHE_DIR", "cache"),
        ("IRS_USER_SKILLS_DIR", "user_skills"),
    ):
        monkeypatch.setenv(var, str(app_data / sub) if sub else str(app_data))
    monkeypatch.setenv("IRS_PRESETS_PATH", str(app_data / "presets.json"))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    _app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()
    toasts: list[tuple[str, str]] = []
    bridge.toastEmitted.connect(lambda lvl, msg: toasts.append((lvl, msg)))

    folder = tmp_path / "Thư mục C# O'Brien"
    folder.mkdir(parents=True)

    # 1) Tham chiếu: QVariantList chứa QUrl thật (selectedFiles)
    ref = folder / "Số liệu #1.csv"
    ref.write_text("chuyen,oee\n1,85\n", encoding="utf-8")
    bridge.addReferenceFiles([QUrl.fromLocalFile(str(ref))])
    assert _wait_until(lambda: len(bridge.currentProject.get("references") or []) == 1)
    assert bridge.currentProject["references"][0]["source_path"] == str(ref)

    # 2) Kéo thả: drop.urls là QUrl thật
    drop_txt = folder / "Ghi chú thả vào.txt"
    drop_txt.write_text("ghi chú kéo thả", encoding="utf-8")
    bridge.handleDroppedUrls([QUrl.fromLocalFile(str(drop_txt))])
    assert _wait_until(lambda: len(bridge.currentProject.get("references") or []) == 2)

    # 3) Sửa slide: loadExistingPptx nhận chuỗi file URL encode (Slot str từ QML)
    pptx_path = folder / "Báo cáo gốc #3.pptx"
    pptx_path.write_bytes(_pptx_bytes())
    bridge.setReportMode("edit_pptx")
    bridge.loadExistingPptx(_file_url(pptx_path))
    assert _wait_until(
        lambda: (bridge.currentProject.get("source_pptx") or {}).get("source_path") == str(pptx_path)
    )

    # 4) Dịch tài liệu: cùng loadExistingPptx, giữ chế độ translate, nạp ZIP chứa PPTX
    zip_pptx = folder / "Gói dịch #4.zip"
    with zipfile.ZipFile(zip_pptx, "w") as zf:
        zf.writestr("deck.pptx", _pptx_bytes("Deck dịch"))
    bridge.setReportMode("translate_pptx")
    bridge.loadExistingPptx(_file_url(zip_pptx))
    assert _wait_until(
        lambda: (bridge.currentProject.get("source_pptx") or {}).get("archive_path") == str(zip_pptx)
    )
    assert bridge.reportMode == "translate_pptx"
    bridge.setReportMode("edit_pptx")
    bridge.loadExistingPptx(_file_url(pptx_path))
    assert _wait_until(
        lambda: (bridge.currentProject.get("source_pptx") or {}).get("source_path") == str(pptx_path)
    )

    # 5) Style reference nhiều tệp: QUrl thật (đường cũ chết vì str(QUrl) repr)
    img = folder / "Ảnh mẫu #5.png"
    Image.new("RGB", (64, 36), (20, 60, 120)).save(img)
    bridge.analyzeStyleReferenceFiles([QUrl.fromLocalFile(str(img))], "inspired")
    assert _wait_until(lambda: bool(bridge.extractedStyle.get("theme")) and not bridge.isAnalyzingStyle)

    # 6) Theme từ PPTX: đường dẫn đã chuẩn hóa ở QML + cả dạng URL encode
    bridge.analyzeThemeFromPptx(bridge.normalizeLocalFilePath(QUrl.fromLocalFile(str(pptx_path))), "", "strict")
    assert _wait_until(lambda: not bridge.isAnalyzingStyle and bool(bridge.extractedStyle.get("theme")))
    bridge.analyzeThemeFromPptx(_file_url(zip_pptx), "", "strict")
    assert _wait_until(lambda: not bridge.isAnalyzingStyle and bool(bridge.extractedStyle.get("theme")))

    # 7) Skill: import QUrl thật, export qua URL encode vào thư mục #/tiếng Việt
    skill = folder / "Kỹ năng báo cáo.md"
    skill.write_text("# Kỹ năng báo cáo\n\nNội dung kỹ năng kiểm thử.\n", encoding="utf-8")
    bridge.importSkillPaths([QUrl.fromLocalFile(str(skill))])
    assert any(lvl == "ok" and "Import thành công" in msg for lvl, msg in toasts)

    # 8) Theme JSON: export rồi import lại qua URL encode
    theme_out = folder / "Theme xuất #6.json"
    bridge.exportThemeByIdTo("", _file_url(theme_out))
    assert theme_out.exists()
    bridge.importThemeJsonFrom(_file_url(theme_out))
    assert bridge.extractedStyle.get("source_kind") == "theme_json"

    # 9) CA: normalizeLocalFilePath nhận thẳng QUrl; lưu config qua URL encode
    ca = folder / "corp root ca #7.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n", encoding="utf-8")
    assert bridge.normalizeLocalFilePath(QUrl.fromLocalFile(str(ca))) == str(ca)
    bridge.saveFullApiConfig(json.dumps({"ca_bundle_path": _file_url(ca), "verify_ssl": True}))
    assert bridge.appConfig.get("ca_bundle_path") == str(ca)

    # 10) Export file: CSV/Markdown/HTML qua URL encode
    for slot, fname in (
        (bridge.exportUsageCsvTo, "Lịch sử token #8.csv"),
        (bridge.exportMarkdownTo, "Báo cáo #8.md"),
        (bridge.exportHtmlTo, "Báo cáo #8.html"),
    ):
        target = folder / fname
        slot(_file_url(target))
        assert target.exists() and target.stat().st_size > 0

    # 11) Export folder: FolderDialog URL encode, thư mục tiếng Việt/#
    out_dir = tmp_path / "Thư mục xuất #9"
    out_dir.mkdir()
    bridge.exportReport(_file_url(out_dir))
    assert _wait_until(lambda: any(out_dir.iterdir()), timeout=30)

    # 12) Lỗi nêu đường dẫn đã hiểu + nguyên nhân thật
    toasts.clear()
    missing_theme = folder / "Theme không có #10.json"
    bridge.importThemeJsonFrom(_file_url(missing_theme))
    assert any(lvl == "error" and str(missing_theme) in msg for lvl, msg in toasts)

    toasts.clear()
    bridge.exportUsageCsvTo(_file_url(folder))  # đích là thư mục
    assert any(lvl == "error" and str(folder) in msg for lvl, msg in toasts)

    toasts.clear()
    missing_img = folder / "Ảnh không có #11.png"
    bridge.analyzeStyleReferenceFiles([QUrl.fromLocalFile(str(missing_img))], "inspired")
    assert any(lvl == "warn" and str(missing_img) in msg for lvl, msg in toasts)
