"""Video 3D/dashboard/game/kiểm tra ảnh: JSON cảnh ít token, render local tất định."""
import io
import json

from PIL import Image, ImageDraw

from app.industrial_tools import (
    build_training_game_html, dashboard_state, fallback_quiz, inspect_image_bytes,
    normalize_quiz, parse_quiz_text,
)
from app.video_studio import (
    STYLES, build_video_messages, detect_style, fallback_storyboard,
    normalize_storyboard, normalize_style, parse_storyboard_text,
    reference_text_from_references, render_frame, render_gif, render_poster,
)


def test_storyboard_normalize_clamps_and_total_30s():
    board = normalize_storyboard({"title": "X", "theme": "neon", "scenes": [
        {"kind": "camera", "headline": "Quét lỗi", "duration": 99,
         "params": {"speed": 99, "items": 99, "defect_every": -1}},
        {"kind": "lạ", "headline": "Ý chính", "bullets": ["a"] * 9},
        {"kind": "dashboard", "headline": "Realtime",
         "metrics": [{"label": "OEE", "value": "86", "unit": "%"}] * 6, "alert": "x" * 200},
    ]})
    assert board["theme"] == "dark"
    assert abs(sum(s["duration"] for s in board["scenes"]) - 30.0) < 0.01
    sim = board["scenes"][0]
    assert sim["kind"] == "sim3d" and sim["template"] == "camera"
    assert sim["params"]["speed"] == 3.0 and sim["params"]["items"] == 10
    assert board["scenes"][1]["kind"] == "bullets"
    assert len(board["scenes"][1]["bullets"]) == 4
    assert len(board["scenes"][2]["metrics"]) == 4
    assert len(board["scenes"][2]["alert"]) == 64


def test_parse_and_prompt_grounded_low_token():
    board = parse_storyboard_text('```json\n{"title":"T","scenes":[{"kind":"title","headline":"H"}]}\n```')
    assert board["scenes"][0]["headline"] == "H"
    msgs = build_video_messages("camera kiểm tra lỗi", "[Nguồn: a] lỗi 1,8%")
    assert "cấm bịa" in msgs[0]["content"] and "sim3d" in msgs[0]["content"]
    assert "dashboard" in msgs[0]["content"]
    assert len(msgs[0]["content"]) < 2600  # prompt hệ thống gọn, ít token
    msgs2 = build_video_messages("giới thiệu máy")
    assert "[GIẢ ĐỊNH]" in msgs2[0]["content"]


def test_reference_text_capped():
    refs = [{"filename": "a.txt", "text": "x" * 9000}, {"filename": "b.txt", "text": "y"}]
    assert len(reference_text_from_references(refs, limit=1000)) <= 1000


def test_fallback_and_frames_all_kinds():
    board = fallback_storyboard("Camera AI Vision kiểm tra lỗi dây chuyền. Giảm lỗi lọt.")
    assert any(s["kind"] == "sim3d" and s["template"] == "camera" for s in board["scenes"])
    kinds = ["title", "bullets", "kpi", "chart", "process", "comparison",
             "dashboard", "conclusion"]
    scenes = [{"kind": k, "headline": f"Cảnh {k}", "bullets": ["ý 1", "ý 2"],
               "steps": ["A", "B", "C"],
               "metrics": [{"label": "OEE", "value": "86", "unit": "%"}],
               "bars": [{"label": "Trước", "value": 3.2}, {"label": "Sau", "value": 1.8}],
               "left": {"title": "Cũ", "items": ["chậm"]},
               "right": {"title": "Mới", "items": ["nhanh"]},
               "alert": "Kiểm tra trạm 2", "duration": 3} for k in kinds]
    scenes += [{"kind": "sim3d", "template": t, "headline": t, "duration": 3,
                "params": {"speed": 1, "items": 6, "defect_every": 3, "label": "AI Vision"}}
               for t in ("conveyor", "camera", "machine")]
    full = normalize_storyboard({"title": "Đủ cảnh", "scenes": scenes}, duration=33)
    t = 0.0
    for scene in full["scenes"]:
        img = render_frame(full, t + scene["duration"] * 0.6, (640, 360))
        assert img.size == (640, 360)
        t += scene["duration"]
    # tất định: cùng t cho cùng khung
    assert render_frame(full, 5.0, (320, 180)).tobytes() == \
        render_frame(full, 5.0, (320, 180)).tobytes()


def test_gif_and_poster(tmp_path):
    board = fallback_storyboard("Dây chuyền đóng gói", duration=10)
    gif = render_gif(board, tmp_path / "v.gif", fps=5, size=(320, 180))
    assert gif.stat().st_size > 1000
    poster = render_poster(board, tmp_path / "p.png", size=(640, 360))
    assert Image.open(poster).size == (640, 360)


def test_quiz_game_html_offline():
    quiz = parse_quiz_text(json.dumps({"title": "An toàn", "questions": [
        {"q": "Hỏi?", "choices": ["a", "b", "c"], "answer": 9, "why": "vì"}]}))
    assert quiz["questions"][0]["answer"] == 2
    html = build_training_game_html(fallback_quiz("dây chuyền"))
    assert "http://" not in html and "https://" not in html
    assert "Điểm" in html
    assert normalize_quiz({"questions": [{"q": "", "choices": []}]})["questions"] == []


def test_inspect_image_finds_dark_defect():
    img = Image.new("RGB", (400, 400), (200, 200, 200))
    draw = ImageDraw.Draw(img)
    draw.rectangle([210, 210, 290, 290], fill=(10, 10, 10))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    report = inspect_image_bytes(buf.getvalue())
    assert report["suspects"], report
    assert "không thay thế" in report["disclaimer"]
    assert Image.open(io.BytesIO(report["annotated_png"])).size == (400, 400)
    clean = io.BytesIO()
    Image.new("RGB", (200, 200), (190, 190, 190)).save(clean, format="PNG")
    assert inspect_image_bytes(clean.getvalue())["suspects"] == []


def test_dashboard_state_deterministic():
    a, b = dashboard_state(3.0), dashboard_state(3.0)
    assert a == b and len(a["metrics"]) == 3 and len(a["metrics"][0]["series"]) == 21


def test_unet_scene_normalize_fallback_and_frames():
    board = normalize_storyboard({"title": "U", "scenes": [
        {"kind": "u-net", "headline": "Encode", "duration": 6,
         "params": {"phase": "lạ", "levels": 99}}]})
    scene = board["scenes"][0]
    assert scene["kind"] == "unet"
    assert scene["params"] == {"phase": "full", "levels": 5, "label": ""}
    fb = fallback_storyboard("video kiến trúc U-Net encode decode upsampling input output")
    phases = [s.get("params", {}).get("phase") for s in fb["scenes"] if s["kind"] == "unet"]
    assert phases == ["encode", "bottleneck", "decode", "output"]
    assert abs(sum(s["duration"] for s in fb["scenes"]) - 30.0) < 0.01
    for t in (6.0, 12.0, 18.0, 25.0):
        assert render_frame(fb, t, (640, 360)).size == (640, 360)
    assert "unet" in build_video_messages("U-Net")[0]["content"]


def test_video_styles_catalog_qwen_chooses_app_renders():
    assert len(STYLES) >= 12
    # Qwen chọn mã/alias, mã lạ về mặc định, theme cũ vẫn tương thích
    assert normalize_style("neon") == "neon-lab"
    assert normalize_style("phong cách lạ") == "engineering-dark"
    board = normalize_storyboard({"style": "terminal-code", "scenes": [
        {"kind": "title", "headline": "H"}]})
    assert board["style"] == "terminal-code" and board["theme"] == "dark"
    assert normalize_storyboard({"theme": "blueprint", "scenes": [
        {"kind": "title", "headline": "H"}]})["style"] == "blueprint"
    # prompt dạy Qwen chọn style, vẫn gọn token
    msgs = build_video_messages("demo AI", "[Nguồn: a] x")
    assert "neon-lab" in msgs[0]["content"] and '"style"' in msgs[0]["content"]
    assert len(msgs[0]["content"]) < 2600
    # offline tự chọn theo từ khóa
    assert detect_style("video an toàn dây chuyền") == "industrial-amber"
    assert fallback_storyboard("kiến trúc U-Net encode decode")["style"] == "blueprint"
    # mỗi phong cách render khác nhau thật (không chỉ đổi tên), vẫn tất định
    frames = {}
    for name in STYLES:
        b = normalize_storyboard({"style": name, "scenes": [
            {"kind": "bullets", "headline": "Kiểm tra lỗi bề mặt",
             "bullets": ["Camera quét", "PASS/FAIL"], "duration": 5}]})
        frames[name] = render_frame(b, 2.0, (640, 360)).tobytes()
        assert frames[name] == render_frame(b, 2.0, (640, 360)).tobytes()
    assert len(set(frames.values())) == len(STYLES)
