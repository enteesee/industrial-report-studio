"""Tests Project + Snapshot phiên bản, JobManager hủy tác vụ, kiểm toán Python 3.11 và PySide6/QML offscreen UI QC."""

from __future__ import annotations

import ast
import asyncio
import json
import os
import re
from pathlib import Path

import httpx
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication

from app.ai_client import OpenAICompatibleClient
from app.pipeline import JobManager, run_pipeline
from app.projects import (
    append_usage_history,
    create_project,
    delete_project,
    get_project,
    list_projects,
    list_snapshots,
    rename_project,
    restore_snapshot,
    save_project,
    save_snapshot,
)
from app.templates import build_demo_slide_plan
from app.ui.bridge import StudioBridge
from app.ui.desktop import create_desktop_engine


def _build_mock_pipeline_transport(*, delay_seconds: float = 0.0, try_touch_unselected: bool = False):
    async def handler(request: httpx.Request) -> httpx.Response:
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)
        body = json.loads(request.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"]

        if "Skill 01" in sys_msg:
            content = "## Dàn ý\n- Slide 1: Cover [Nguồn: oee.csv]\n- Slide 2: KPI OEE [Nguồn: oee.csv]"
        elif "Skill 02" in sys_msg:
            content = "## Phân tích\nOEE Chuyền 1 đạt 84.2%, Chuyền 2 đạt 71.5% [Nguồn: oee.csv]."
        elif "Skill 03" in sys_msg:
            content = "## Bản thảo\nSlide 1: Bìa\nSlide 2: OEE toàn xưởng 79.4%."
        elif "Skill 04" in sys_msg:
            slides = [
                {
                    "original_slide_index": 0,
                    "layout": "cover",
                    "title": "AI_CO_TINH_SUA_SLIDE_0" if try_touch_unselected else "Báo cáo OEE Xưởng A",
                    "conclusion": "",
                    "bullets": ["Kỳ báo cáo: Tháng 11"],
                    "notes": "Mở đầu báo cáo.",
                    "source": "[Nguồn: oee.csv]",
                },
                {
                    "original_slide_index": 1,
                    "layout": "kpi",
                    "title": "Chỉ số OEE cốt lõi (AI cập nhật)",
                    "conclusion": "Chuyền 2 kéo OEE xưởng xuống dưới mục tiêu 82%.",
                    "kpis": [
                        {"label": "OEE Chuyền 1", "value": "84.2", "unit": "%", "delta": "+2.2đ%", "rag": "green"},
                        {"label": "OEE Chuyền 2", "value": "71.5", "unit": "%", "delta": "-10.5đ%", "rag": "red"},
                    ],
                    "notes": "Nhấn mạnh điểm đỏ Chuyền 2.",
                    "source": "[Nguồn: oee.csv]",
                },
            ]
            content = json.dumps(
                {"title": "Báo cáo OEE Xưởng A", "subtitle": "Tháng 11", "theme": "industrial-steel-dark", "slides": slides},
                ensure_ascii=False,
            )
        else:
            revised_slides = [
                {
                    "original_slide_index": 0,
                    "layout": "cover",
                    "title": "QA_CO_TINH_SUA_SLIDE_0" if try_touch_unselected else "Báo cáo OEE Xưởng A",
                    "conclusion": "",
                    "bullets": ["Kỳ báo cáo: Tháng 11"],
                    "notes": "Mở đầu báo cáo (đã QA).",
                    "source": "[Nguồn: oee.csv]",
                },
                {
                    "original_slide_index": 1,
                    "layout": "kpi",
                    "title": "Chỉ số OEE cốt lõi (QA duyệt)",
                    "conclusion": "Chuyền 2 kéo OEE xưởng xuống dưới mục tiêu 82% — cần thay cảm biến.",
                    "kpis": [
                        {"label": "OEE Chuyền 1", "value": "84.2", "unit": "%", "delta": "+2.2đ%", "rag": "green"},
                        {"label": "OEE Chuyền 2", "value": "71.5", "unit": "%", "delta": "-10.5đ%", "rag": "red"},
                    ],
                    "notes": "Nhấn mạnh điểm đỏ Chuyền 2.",
                    "source": "[Nguồn: oee.csv]",
                },
            ]
            content = json.dumps(
                {
                    "passed": True,
                    "score": 95,
                    "summary": "Số liệu khớp nguồn oee.csv.",
                    "issues": [],
                    "checklist": [{"item": "Số liệu khớp nguồn", "ok": True}],
                    "revised_slide_plan": {
                        "title": "Báo cáo OEE Xưởng A",
                        "subtitle": "Tháng 11",
                        "theme": "industrial-steel-dark",
                        "slides": revised_slides,
                    },
                },
                ensure_ascii=False,
            )

        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200},
            },
        )

    return httpx.MockTransport(handler)


def test_pipeline_quality_mode_a_lock_and_job_cancel() -> None:
    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-mock-1234",
        transport=_build_mock_pipeline_transport(try_touch_unselected=True),
        backoff_base=0.0,
    )

    existing_plan = {
        "title": "Deck Gốc",
        "subtitle": "Gốc",
        "source_pptx_name": "goc.pptx",
        "slides": [
            {"original_slide_index": 0, "layout": "cover", "title": "GIU_NGUYEN_SLIDE_0", "bullets": ["Khóa"], "notes": "N0", "edited": False},
            {"original_slide_index": 1, "layout": "agenda", "title": "Slide 1 cũ", "bullets": ["Cũ"], "notes": "", "edited": False},
        ],
    }

    res = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            mode="edit_pptx",
            optimization_mode="quality",
            existing_slide_plan=existing_plan,
            selected_slide_indices=[1],
            ai_permission="text_and_layout",
            edit_instructions="Cập nhật slide 2 bằng KPI OEE.",
        )
    )
    assert res["ok"] is True
    assert res["slide_plan"]["slides"][0]["title"] == "GIU_NGUYEN_SLIDE_0"
    assert res["slide_plan"]["slides"][0]["edited"] is False
    assert res["slide_plan"]["slides"][1]["title"] == "Chỉ số OEE cốt lõi (QA duyệt)"
    assert res["slide_plan"]["slides"][1]["edited"] is True

    # Test hủy job nền
    async def _test_cancel() -> None:
        mgr = JobManager()
        slow_client = OpenAICompatibleClient(
            base_url="https://mock.local/v1",
            api_key="sk-mock-1234",
            transport=_build_mock_pipeline_transport(delay_seconds=0.3),
        )

        async def _runner(cancel_event, emit_cb):
            return await run_pipeline(
                client=slow_client,
                model="qwen3.8-flash",
                optimization_mode="quality",
                free_text="Test hủy job",
                cancel_event=cancel_event,
                emit_cb=emit_cb,
            )

        job = mgr.start_job(_runner)
        await asyncio.sleep(0.06)
        snap = await mgr.cancel_job(job.id)
        assert snap is not None
        assert snap["status"] == "cancelled"

    asyncio.run(_test_cancel())


def test_project_crud_snapshots_and_usage_history(tmp_path: Path) -> None:
    pdir = tmp_path / "projects"
    demo1 = build_demo_slide_plan(template_id="maintenance", slide_count=5)

    prj = create_project(
        name="Báo cáo Bảo trì Q4",
        mode="create_from_files",
        template_id="maintenance",
        theme={"id": "engineering-navy", "base_font_size": 14},
        slide_plan=demo1,
        report_settings={"export_format": "zip", "slide_size": "16:10"},
        projects_dir=pdir,
    )
    pid = prj["id"]

    snap1 = save_snapshot(pid, label="Bản trước sửa", projects_dir=pdir)
    assert len(list_snapshots(pid, projects_dir=pdir)) == 1

    # Thay đổi slide plan sang 3 slide rồi khôi phục lại snapshot 5 slide
    demo2 = build_demo_slide_plan(template_id="production", slide_count=3)
    save_project(pid, {"slide_plan": demo2}, projects_dir=pdir)
    assert len(get_project(pid, projects_dir=pdir)["slide_plan"]["slides"]) == 3

    restored = restore_snapshot(pid, snap1["id"], projects_dir=pdir)
    assert len(restored["slide_plan"]["slides"]) == 5
    # Đã tự sao lưu bản trước khi khôi phục -> hiện có 2 snapshot
    assert len(list_snapshots(pid, projects_dir=pdir)) == 2

    # Lưu lịch sử usage
    append_usage_history(pid, {"run_id": "run_1", "model": "qwen3.8-flash", "total_tokens": 520}, projects_dir=pdir)
    reopened = get_project(pid, projects_dir=pdir)
    assert len(reopened["usage_history"]) == 1
    assert reopened["report_settings"]["export_format"] == "zip"

    rename_project(pid, "Bảo trì Q4 Final", projects_dir=pdir)
    assert list_projects(projects_dir=pdir)[0]["name"] == "Bảo trì Q4 Final"
    assert delete_project(pid, projects_dir=pdir) is True


def test_python_311_compatibility_and_no_fastapi_in_core() -> None:
    """Rà soát cú pháp Python 3.11 và xác nhận đã bỏ hoàn toàn FastAPI/web khỏi app/."""
    root = Path(__file__).resolve().parent.parent
    py_files = list((root / "app").rglob("*.py")) + [root / "run.py"]
    assert py_files
    assert not (root / "app" / "main.py").exists()
    assert not (root / "app" / "static").exists()

    forbidden_patterns = [
        (r"\bdatetime\.UTC\b", "datetime.UTC chỉ có từ 3.12+; dùng timezone.utc"),
        (r"^\s*type\s+[A-Za-z_][A-Za-z0-9_]*\s*=", "PEP 695 type alias chỉ có từ 3.12+"),
        (r"\bbatched\s*\(", "itertools.batched chỉ có từ 3.12+"),
        (r"\bimport\s+fastapi\b|\bfrom\s+fastapi\b|\bimport\s+uvicorn\b", "Không còn dùng FastAPI/uvicorn"),
    ]
    for path in py_files:
        src = path.read_text(encoding="utf-8")
        ast.parse(src, filename=str(path), feature_version=(3, 11))
        for pat, desc in forbidden_patterns:
            assert not re.search(pat, src, flags=re.MULTILINE), f"{path}: {desc}"


def test_pyside6_qml_desktop_offscreen_live_view_and_screenshots(tmp_path: Path, monkeypatch) -> None:
    """SPEC 12.1: Chạy app PySide6/QML thật offscreen, test live view worker mock, drag-drop, undo, chụp màn hình."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"
    monkeypatch.setenv("IRS_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("IRS_PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setenv("IRS_UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("IRS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("IRS_PRESETS_PATH", str(tmp_path / "presets.json"))

    app = QGuiApplication.instance() or QGuiApplication([])
    bridge = StudioBridge()
    bridge.saveApiConfig("https://mock.local/v1", "sk-mock-ui-1234", "qwen3.8-flash", 0.2, 2048)
    bridge.set_mock_transport(_build_mock_pipeline_transport(delay_seconds=0.01))

    engine, studio = create_desktop_engine(bridge=bridge)
    root_win = engine.rootObjects()[0]
    assert root_win is not None

    # Test moveSlide (drag-and-drop) + undo/redo
    initial_title_0 = studio.slidesList[0]["title"]
    initial_title_1 = studio.slidesList[1]["title"]
    studio.moveSlide(0, 1)
    assert studio.slidesList[1]["title"] == initial_title_0
    assert studio.slidesList[0]["title"] == initial_title_1
    assert studio.canUndo is True
    studio.undo()
    assert studio.slidesList[0]["title"] == initial_title_0
    assert studio.canRedo is True

    # Chạy live view pipeline worker mock trên QThread thật và chờ hoàn tất mà không đơ UI
    loop = QEventLoop()
    done_flag = {"ok": False}

    def _check_done() -> None:
        if not studio.isRunning and studio.currentStep in ("done", "error", "cancelled", "budget_stopped"):
            done_flag["ok"] = True
            loop.quit()

    studio.runStateChanged.connect(_check_done)
    QTimer.singleShot(8000, loop.quit)
    studio.setOptimizationMode("quality")
    studio.startPipeline(False, False)
    assert studio.isRunning is True
    loop.exec()
    assert done_flag["ok"] is True
    assert studio.currentStep == "done"
    assert len(studio.liveLogs) > 0
    assert len(studio.liveDiff) > 0
    assert studio.liveUsage.get("total_tokens", 0) > 0

    # Chụp màn hình các kích thước cửa sổ offscreen để nghiệm thu trực quan
    shots_dir = Path(os.environ.get("IRS_SCREENSHOT_DIR", str(tmp_path / "shots")))
    shots_dir.mkdir(parents=True, exist_ok=True)

    def _grab(filename: str, w: int, h: int, theme: str = "dark", slide_idx: int = 1) -> Path:
        studio.setUiTheme(theme)
        studio.selectSlide(slide_idx)
        root_win.setWidth(w)
        root_win.setHeight(h)
        for _ in range(8):
            QCoreApplication.processEvents()
        img = root_win.grabWindow()
        out = shots_dir / filename
        assert not img.isNull()
        assert img.save(str(out))
        assert out.exists() and out.stat().st_size > 5000
        return out

    _grab("desktop_wide_dark_1360x820.png", 1360, 820, "dark", 1)
    _grab("desktop_wide_light_1360x820.png", 1360, 820, "light", 1)
    _grab("desktop_compact_900x600.png", 900, 600, "dark", 0)
    _grab("desktop_narrow_760x560.png", 760, 560, "dark", 1)
    _grab("desktop_1366x768_dark.png", 1366, 768, "dark", 1)
    _grab("desktop_1366x768_light.png", 1366, 768, "light", 1)
    _grab("desktop_1920x1080_dark.png", 1920, 1080, "dark", 1)
    _grab("desktop_1920x1080_light.png", 1920, 1080, "light", 1)

    # Chụp thêm tab Cài đặt & Thư viện 6 Theme Preview + biểu đồ native
    studio.generateDemoPlan()
    left_dock = root_win.findChild(object, "leftDock")
    if left_dock is not None:
        left_dock.setProperty("activeTab", 3)
    _grab("desktop_settings_themes_chart_1360x820.png", 1360, 820, "dark", 3)

    root_win.close()
    engine.clearComponentCache()
    del engine
    QCoreApplication.processEvents()
