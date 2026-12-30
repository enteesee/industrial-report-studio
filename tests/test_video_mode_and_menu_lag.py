"""Hồi quy: menu Video 3D 30s không mở được + lag chuyển menu.

Gốc lỗi video: setReportMode allowlist thiếu create_video và
projects.VALID_MODES thiếu create_video nên bấm menu bị nuốt im lặng,
kể cả khi set được cũng không lưu được mode.
Gốc lag: autosave đồng bộ ghi toàn bộ project + list_projects parse lại
mọi JSON + QML đọc currentProject (vài MB) ở ~25 binding mỗi lần đổi menu.
"""

from __future__ import annotations

import os
from pathlib import Path

from app.projects import VALID_MODES, create_project, get_project, list_projects, save_project

ROOT = Path(__file__).resolve().parent.parent


def test_create_video_is_valid_mode_and_persists(tmp_path, monkeypatch):
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(tmp_path / "projects"))
    assert "create_video" in VALID_MODES
    prj = create_project(name="Video", mode="create_video")
    assert prj["mode"] == "create_video"
    save_project(prj["id"], {"mode": "create_from_text"})
    save_project(prj["id"], {"mode": "create_video"})
    assert get_project(prj["id"])["mode"] == "create_video"
    listed = {p["id"]: p for p in list_projects()}
    assert listed[prj["id"]]["mode"] == "create_video"


def test_set_report_mode_uses_mode_specs_not_stale_allowlist():
    src = (ROOT / "app/ui/bridge.py").read_text(encoding="utf-8")
    assert '"create_video": {' in src  # MODE_SPECS có video
    assert "if mode in MODE_SPECS" in src
    assert 'mode in ("create_from_text", "create_from_files", "edit_pptx", "translate_pptx")' not in src


def test_menu_switch_does_not_autosave_synchronously():
    src = (ROOT / "app/ui/bridge.py").read_text(encoding="utf-8")
    # Đổi chế độ chỉ hẹn giờ lưu (debounce), không ghi đĩa đồng bộ trên UI thread
    mode_fn = src.split("def setReportMode", 1)[1].split("def ", 1)[0]
    assert "_schedule_autosave()" in mode_fn
    assert "self._autosave()" not in mode_fn
    # Ước tính token (quét references) cũng debounce
    assert "_token_timer" in src
    # QML không còn đọc currentProject nặng, dùng projectMeta nhẹ
    for qml in (ROOT / "app/ui/qml").glob("*.qml"):
        text = qml.read_text(encoding="utf-8")
        assert "studio.currentProject." not in text, qml.name


def test_list_projects_cache_and_invalidation(tmp_path, monkeypatch):
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(tmp_path / "projects"))
    prj = create_project(name="A", mode="create_from_text")
    first = list_projects()
    assert first[0]["name"] == "A"
    # Lần 2 dùng cache (không parse lại) nhưng kết quả như nhau
    assert list_projects() == first
    save_project(prj["id"], {"name": "B"})
    assert list_projects()[0]["name"] == "B"


def test_references_list_strips_heavy_content():
    src = (ROOT / "app/ui/bridge.py").read_text(encoding="utf-8")
    refs_fn = src.split("def referencesList", 1)[1].split("def ", 1)[0]
    assert '"content"' in refs_fn and "heavy" in refs_fn


def test_bridge_video_mode_if_qt_available(tmp_path, monkeypatch):
    """Chạy thật bridge nếu môi trường có QtGui (máy thiếu libEGL thì bỏ qua)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(tmp_path / "projects"))
    try:
        from PySide6.QtWidgets import QApplication  # noqa: F401
        from app.ui.bridge import StudioBridge
    except Exception:
        import pytest

        pytest.skip("QtGui không khả dụng trong môi trường này (libEGL)")
    app = QApplication.instance() or QApplication([])
    bridge = StudioBridge()
    bridge.setReportMode("create_video")
    assert bridge.reportMode == "create_video"
    assert bridge.modeMeta["id"] == "create_video"
    assert bridge.projectMeta["mode"] == "create_video"
    bridge._flush_autosave()
    assert get_project(bridge.currentProjectId)["mode"] == "create_video"
    bridge.setReportMode("create_from_text")
    assert bridge.reportMode == "create_from_text"
    app.processEvents()
