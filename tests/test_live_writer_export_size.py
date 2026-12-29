"""Live/writer-504/export-size/skill-toggle/prompt-height (user 29/12/2026)."""
import asyncio, io, zipfile
import pytest
from pptx import Presentation
from pptx.util import Inches
from app.config import load_config, save_config
from app.pptx_export import export_pptx_bytes, export_pptx_to_zip_bytes
from app.settings import SLIDE_SIZE_PRESETS, ReportSettings
from app.templates import build_demo_slide_plan

@pytest.mark.parametrize("size", ["16:9", "4:3", "16:10", "a4_landscape", "a4_portrait"])
def test_export_slide_size_matches_selection(size):
    plan = build_demo_slide_plan()
    settings = ReportSettings(slide_size=size)
    raw = export_pptx_bytes(plan, settings=settings)
    prs = Presentation(io.BytesIO(raw))
    exp = SLIDE_SIZE_PRESETS[size]
    assert abs(prs.slide_width / Inches(1) - exp["width"]) < 0.02
    assert abs(prs.slide_height / Inches(1) - exp["height"]) < 0.02
    zb, name = export_pptx_to_zip_bytes(plan, settings=settings)
    with zipfile.ZipFile(io.BytesIO(zb)) as z:
        inner = [n for n in z.namelist() if n.endswith(".pptx")][0]
        prs2 = Presentation(io.BytesIO(z.read(inner)))
    assert abs(prs2.slide_width / Inches(1) - exp["width"]) < 0.02

def test_prompt_height_persisted(tmp_path):
    cfg = tmp_path / "config.json"
    save_config(prompt_height=140, config_path=cfg) if False else None
    try:
        save_config(prompt_height=140, path=cfg)
    except TypeError:
        save_config(prompt_height=140, config_path=cfg)
    assert load_config(cfg).prompt_height == 140

def test_writer_chunked_and_skill_skip(monkeypatch):
    from app import pipeline
    calls = []
    class FakeRes:
        def __init__(self, content): self.content=content; self.model="m"; self.usage={"prompt_tokens":10,"completion_tokens":20,"total_tokens":30}; self.latency_ms=5; self.finish_reason="stop"; self.retry_count=0
    class FakeClient:
        reasoning_effort="medium"; proxy_url=""; extra_headers={}; api_key=""
        async def chat_completion(self, **kw):
            calls.append(kw)
            user = kw["messages"][-1]["content"]
            if "CHỈ soạn slide" in user:
                return FakeRes("nội dung nhóm")
            if "JSON" in user or "slides" in user:
                return FakeRes('{"title":"T","theme":"editorial-executive","slides":[{"layout":"cover","title":"Bìa"},{"layout":"kpi","title":"KPI"}]}')
            return FakeRes("bước xong")
    monkeypatch.setattr(pipeline, "is_step_skill_disabled", lambda step, **kw: step == "analyst")
    events = []
    async def emit(t, d): events.append((t, d))
    result = asyncio.run(pipeline.run_pipeline(
        client=FakeClient(), model="m", slide_count=8, mode="create_from_text",
        title="Báo cáo", user_prompt="prompt dài", emit_cb=emit, use_streaming=True))
    writer_calls = [c for c in calls if "CHỈ soạn slide" in c["messages"][-1]["content"]]
    assert len(writer_calls) == 3  # 8 slide -> 3 nhóm
    assert any(t == "step_skipped" and d.get("step") == "analyst" for t, d in events)
    assert result["slide_plan"]["slides"]

def test_cs_file_hash_path_and_zip(tmp_path):
    from app.ingest import ingest_file, normalize_local_path, read_file_bytes_safe
    d = tmp_path / "C# Project"; d.mkdir()
    f = d / "Program.cs"; f.write_text("using System;\nclass P { static void Main() {} }", encoding="utf-8")
    url = "file://" + str(f).replace("#", "%23").replace(" ", "%20")
    name, content, _ = read_file_bytes_safe(url)
    assert name == "Program.cs"
    assert normalize_local_path("file:///C:/C#/Program.cs").endswith("C#/Program.cs") or "C#" in normalize_local_path("file:///C:/C#/Program.cs")
    r = ingest_file(name, content, use_cache=False)
    assert r["kind"] == "code"
    # trong ZIP
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("src/Program.cs", "class P {}")
    from app.ingest import ingest_zip
    res = ingest_zip("code.zip", buf.getvalue())
    files = res["files"] if isinstance(res, dict) else res
    assert any(x.get("kind") == "code" for x in files)

def test_qt6_file_url_to_local_path():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QUrl
    from app.ui.bridge import _url_to_local_path
    for raw in ["file:///C:/Users/a/B%C3%A1o%20c%C3%A1o/Program.cs",
                QUrl("file:///C:/C%23/P.cs"),
                "PySide6.QtCore.QUrl('file:///C:/a/b.zip')"]:
        out = _url_to_local_path(raw)
        assert "file:" not in out and "QUrl" not in out
    assert _url_to_local_path("file://server/share/f.xlsx").replace("\\", "/").endswith("server/share/f.xlsx")

def test_prompt_drag_handle_top_edge_and_send_bottom_right():
    from pathlib import Path
    qml = Path("app/ui/qml/Main.qml").read_text(encoding="utf-8")
    handle = qml.index('objectName: "promptDragHandle"')
    prompt = qml.index('id: freePromptInput')
    assert handle < prompt  # tay kéo nằm trên ô prompt
    # kéo lên (globalY giảm) -> chiều cao tăng; tọa độ toàn cục tránh vòng phản hồi
    assert "startH + (startGlobalY - globalY)" in qml
    assert "mapToItem(null, mouse.x, mouse.y)" in qml
    assert "Qt.SizeVerCursor" in qml
    assert "Math.max(38, Math.min(240" in qml
    assert "studio.setPromptHeight(dragH)" in qml  # nhớ chiều cao khi thả
    send = qml[qml.index('objectName: "promptSendBtn"'):]
    assert "Layout.alignment: Qt.AlignBottom | Qt.AlignRight" in send[:400]
