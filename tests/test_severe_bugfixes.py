"""Hồi quy nhóm lỗi nặng: đè dữ liệu khi AI chạy, glossary, ZIP, commit ô sửa,
live/export, stream cắt cụt, ngân sách retry, sheet ẩn, config hỏng."""
from __future__ import annotations

import asyncio
import io
import json
import os
from pathlib import Path

import httpx
import pytest

from app.ai_client import AIClientError, OpenAICompatibleClient
from app.config import load_config, save_config
from app.ingest import ingest_file
from app.pipeline import normalize_slide
from app.pptx_export import export_report_to_disk
from app.settings import ReportSettings
from app.token_budget import BudgetConfig, BudgetExceededError, BudgetTracker


def _client(handler):
    return OpenAICompatibleClient(
        base_url="https://mock.local/v1", api_key="sk-test",
        transport=httpx.MockTransport(handler), backoff_base=0.0,
    )


def test_truncated_stream_is_not_success():
    calls = {"n": 0}
    def handler(request):
        calls["n"] += 1
        body = json.loads(request.content.decode("utf-8"))
        if body.get("stream"):
            payload = 'data: {"choices":[{"delta":{"content":"một phần"}}]}\n\n'
            return httpx.Response(200, content=payload.encode(),
                                  headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={
            "model": "m",
            "choices": [{"message": {"content": "đầy đủ"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})
    res = asyncio.run(_client(handler).chat_completion(
        messages=[{"role": "user", "content": "hi"}], model="m",
        max_tokens=1024, stream=True, max_empty_retries=0))
    # Nội dung một phần từ stream cắt cụt không được nhận; phải thử lại và lấy bản đầy đủ.
    assert res.content == "đầy đủ"
    assert calls["n"] >= 2


def test_retry_usage_aggregated_and_budget_guard_blocks():
    calls = {"n": 0}
    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(200, json={
                "model": "m",
                "choices": [{"message": {"content": ""}, "finish_reason": "length"}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 900, "total_tokens": 1000}})
        return httpx.Response(200, json={
            "model": "m",
            "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}})
    res = asyncio.run(_client(handler).chat_completion(
        messages=[{"role": "user", "content": "hi"}], model="m", max_tokens=1024))
    assert res.usage["total_tokens"] == 1150  # cộng cả lượt retry

    tracker = BudgetTracker(config=BudgetConfig(total_budget_tokens=1200))
    calls["n"] = 0
    with pytest.raises(BudgetExceededError):
        asyncio.run(_client(handler).chat_completion(
            messages=[{"role": "user", "content": "hi"}], model="m", max_tokens=1024,
            budget_guard=tracker.make_guard("writer")))


def test_hidden_excel_sheets_not_ingested():
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active; ws.title = "Visible"; ws["A1"] = "du-lieu-hien"
    h = wb.create_sheet("Hidden"); h["A1"] = "BI-MAT-AN"; h.sheet_state = "hidden"
    v = wb.create_sheet("VeryHidden"); v["A1"] = "BI-MAT-RAT-AN"; v.sheet_state = "veryHidden"
    buf = io.BytesIO(); wb.save(buf)
    out = ingest_file("bang.xlsx", buf.getvalue(), persist=False, use_cache=False)
    text = json.dumps(out, ensure_ascii=False)
    assert "du-lieu-hien" in text
    assert "BI-MAT-AN" not in text and "BI-MAT-RAT-AN" not in text


def test_corrupt_config_backed_up_and_key_salvaged(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text('{"api_key": "sk-giu-lai-1234", "proxy_url": "http://proxy.local:8080", "custom_field": 7, BROKEN', encoding="utf-8")
    save_config(base_url="https://gw.local/v1", model="m", config_path=cfg)
    backups = list(tmp_path.glob("config.json.corrupt-*.bak"))
    assert backups and "sk-giu-lai-1234" in backups[0].read_text(encoding="utf-8")
    assert load_config(cfg).api_key == "sk-giu-lai-1234"
    # unknown field của config hợp lệ được giữ
    data = json.loads(cfg.read_text(encoding="utf-8")); data["custom_field"] = 7
    cfg.write_text(json.dumps(data), encoding="utf-8")
    save_config(model="m2", config_path=cfg)
    assert json.loads(cfg.read_text(encoding="utf-8"))["custom_field"] == 7


def test_default_export_zip_and_write_error_clear(tmp_path):
    assert ReportSettings().export_format == "zip"
    assert ReportSettings.from_dict({"export_format": "sai"}).export_format == "zip"
    plan = {"title": "T", "slides": [{"layout": "title", "title": "T", "bullets": []}]}
    blocker = tmp_path / "blocker"; blocker.write_text("x")
    with pytest.raises(OSError) as ei:
        export_report_to_disk(blocker / "sub", plan, settings=ReportSettings())
    assert "ZIP" in str(ei.value) or "thư mục" in str(ei.value)


def test_live_export_caps_normalized():
    slide = normalize_slide({
        "layout": "table", "title": "T",
        "table": {"headers": [f"C{i}" for i in range(10)],
                  "rows": [[str(j) for j in range(10)] for _ in range(12)]},
        "risks": [{"risk": f"r{i}"} for i in range(10)],
        "milestones": [{"title": f"m{i}"} for i in range(8)],
        "code_block": {"language": "python", "code": "\n".join(f"x{i}=1" for i in range(30))},
    }, 0)
    assert len(slide["table"]["headers"]) == 8
    assert len(slide["table"]["rows"]) == 8 and all(len(r) == 8 for r in slide["table"]["rows"])
    assert len(slide["risks"]) == 7
    assert len(slide["milestones"]) == 5
    assert len(slide["code_block"]["code"].splitlines()) <= 16


def test_qml_glossary_binding_and_button_focus_commit():
    root = Path(__file__).resolve().parents[1]
    drawer = (root / "app/ui/qml/SettingsDrawer.qml").read_text(encoding="utf-8")
    assert "text: studio.glossaryText" in drawer
    assert "text: studio.doNotTranslateText" in drawer
    btn = (root / "app/ui/qml/StudioButton.qml").read_text(encoding="utf-8")
    assert "onPressed" in btn and "forceActiveFocus()" in btn
    assert btn.index("forceActiveFocus()") < btn.index("onClicked")


def test_bridge_guards_while_running_and_glossary_autosave(tmp_path, monkeypatch):
    app_data = tmp_path / "app_data"
    for k, v in [("IRS_CONFIG_DIR", app_data), ("IRS_PROJECTS_DIR", app_data / "projects"),
                 ("IRS_UPLOADS_DIR", app_data / "uploads"), ("IRS_CACHE_DIR", app_data / "cache"),
                 ("IRS_PRESETS_PATH", app_data / "presets.json")]:
        monkeypatch.setenv(k, str(v))
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtGui import QGuiApplication
    _app = QGuiApplication.instance() or QGuiApplication([])
    from app.ui.bridge import StudioBridge
    bridge = StudioBridge()
    bridge.saveGlossaryConfig("OEE = Hiệu suất thiết bị", "Qwen\nSAP", True)
    assert "OEE" in bridge.glossaryText and "Qwen" in bridge.doNotTranslateText
    bridge.prepareShutdown()
    pid = bridge.currentProject["id"]
    from app.projects import get_project
    saved = get_project(pid)
    assert saved["glossary"].get("OEE") and "Qwen" in saved["do_not_translate"]

    # Đang chạy: đổi project/mode/sửa slide bị chặn, dữ liệu không đổi
    bridge._is_running = True
    mode_before = bridge.reportMode
    title_before = bridge.currentProject["slide_plan"]["slides"][0]["title"]
    bridge.setReportMode("translate_pptx")
    bridge.updateCurrentSlideField("title", "ĐÈ DỮ LIỆU")
    bridge.createNewProject("Project đè")
    assert bridge.reportMode == mode_before
    assert bridge.currentProject["id"] == pid
    assert bridge.currentProject["slide_plan"]["slides"][0]["title"] == title_before
    bridge._is_running = False
