"""Công cụ kỹ thuật local đi kèm video: game huấn luyện, kiểm tra lỗi bằng ảnh,
trạng thái dashboard realtime. Qwen chỉ xuất JSON ngắn (câu hỏi), phần còn lại
chạy local tất định — không gửi ảnh/dữ liệu ra ngoài, không khẳng định quá mức.
"""

from __future__ import annotations

import html
import io
import json
import math
import re
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageStat

from app.video_studio import _clip, _font, reference_text_from_references


# ---------------------------------------------------------- game huấn luyện
def normalize_quiz(raw: Any) -> dict[str, Any]:
    if isinstance(raw, list):
        raw = {"questions": raw}
    if not isinstance(raw, dict):
        raw = {}
    questions = []
    for q in (raw.get("questions") or [])[:8]:
        if not isinstance(q, dict):
            continue
        choices = [_clip(c, 90) for c in (q.get("choices") or []) if _clip(c, 90)][:4]
        text = _clip(q.get("q") or q.get("question"), 180)
        if not text or len(choices) < 3:
            continue
        try:
            answer = int(q.get("answer", 0))
        except (TypeError, ValueError):
            answer = 0
        questions.append({"q": text, "choices": choices,
                          "answer": max(0, min(len(choices) - 1, answer)),
                          "why": _clip(q.get("why") or q.get("explain"), 120)})
    return {"title": _clip(raw.get("title"), 70) or "Game huấn luyện kỹ thuật",
            "questions": questions}


def parse_quiz_text(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"```(?:json)?", "", str(text or "")).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Model không trả JSON câu hỏi hợp lệ.")
    quiz = normalize_quiz(json.loads(cleaned[start:end + 1]))
    if not quiz["questions"]:
        raise ValueError("JSON câu hỏi trống hoặc sai schema.")
    return quiz


def build_quiz_messages(prompt: str, reference_text: str = "") -> list[dict[str, str]]:
    system = (
        "Chỉ trả MỘT JSON, không markdown. Game huấn luyện kỹ thuật/an toàn: "
        '{"title":"...","questions":[{"q":"tình huống cụ thể","choices":["..","..",".."],'
        '"answer":0,"why":"giải thích nguyên nhân <=90 ký tự"}]}. 6 câu, mỗi câu 3-4 lựa chọn, '
        "đáp án sai plausible nhưng sai rõ. "
        + ("Chỉ bám dữ kiện tham chiếu, cấm bịa quy định/số điều khoản."
           if reference_text.strip() else
           "Không tham chiếu: tình huống chung, cấm bịa quy định/số điều khoản cụ thể."))
    user = f"Chủ đề huấn luyện: {_clip(prompt, 800) or 'An toàn vận hành dây chuyền'}"
    if reference_text.strip():
        user += f"\n\nTham chiếu:\n{reference_text}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def fallback_quiz(prompt: str = "") -> dict[str, Any]:
    topic = _clip(prompt, 60) or "vận hành dây chuyền"
    return normalize_quiz({"title": f"Huấn luyện: {topic}", "questions": [
        {"q": "Camera AI Vision báo FAIL liên tục một vị trí, việc đầu tiên nên làm?",
         "choices": ["Tắt cảnh báo để chạy tiếp", "Dừng kiểm tra mẫu thật và ống kính/tham số",
                     "Tăng tốc dây chuyền"], "answer": 1,
         "why": "FAIL lặp một chỗ thường do bẩn ống kính, lệch sáng hoặc tham số, cần xác nhận mẫu thật."},
        {"q": "Trước khi vệ sinh máy đang có nguồn điện, nguyên tắc đúng là?",
         "choices": ["Chỉ cần bấm dừng mềm", "Cô lập nguồn, khóa/gắn thẻ, xả năng lượng tồn",
                     "Đeo găng tay là đủ"], "answer": 1,
         "why": "Dừng mềm không loại trừ khởi động bất ngờ; phải cô lập và kiểm chứng hết năng lượng."},
        {"q": "KPI dashboard nhảy bất thường nhưng sản phẩm vẫn đạt, nên kết luận?",
         "choices": ["Chắc chắn máy hỏng", "Kiểm tra cảm biến/dữ liệu trước khi kết luận máy",
                     "Bỏ qua mọi cảnh báo"], "answer": 1,
         "why": "Số liệu bất thường có thể do cảm biến hoặc đường truyền, cần đối chiếu thực tế."},
        {"q": "Phát hiện sản phẩm lỗi lọt qua khâu kiểm tra, hành động đúng?",
         "choices": ["Để lô sau bù", "Cách ly lô liên quan và truy vết thời điểm bắt đầu lỗi",
                     "Chỉ ghi vào sổ cuối ca"], "answer": 1,
         "why": "Cách ly + truy vết ngăn lỗi lan tới khách hàng và khoanh đúng phạm vi."},
        {"q": "Thay đổi tham số máy để tăng sản lượng, điều bắt buộc kèm theo?",
         "choices": ["Không cần ghi", "Ghi lại thay đổi và kiểm tra chất lượng mẫu đầu",
                     "Chỉ báo miệng ca sau"], "answer": 1,
         "why": "Thay đổi không ghi chép làm mất truy vết khi chất lượng biến động."},
    ]})


def build_training_game_html(quiz: dict[str, Any]) -> str:
    """Game HTML tự chứa, offline, không tài nguyên ngoài — mở bằng trình duyệt."""
    data = json.dumps(quiz, ensure_ascii=False).replace("</", "<\\/")
    title = html.escape(quiz.get("title") or "Game huấn luyện")
    return f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
body{{font-family:system-ui,sans-serif;background:#0b1220;color:#ebf2fc;margin:0;padding:24px}}
main{{max-width:760px;margin:auto}} .card{{background:#142036;border-radius:16px;padding:24px}}
button{{display:block;width:100%;text-align:left;margin:10px 0;padding:14px;border-radius:10px;
border:1px solid #2b4066;background:#1a2a47;color:#ebf2fc;font-size:16px;cursor:pointer}}
button:hover{{border-color:#2dd4bf}} .ok{{border-color:#2dd4bf!important;background:#0d3b34!important}}
.bad{{border-color:#f87171!important;background:#4a1620!important}} #bar{{height:8px;background:#22365a;border-radius:4px}}
#fill{{height:8px;background:#2dd4bf;border-radius:4px;width:0}} .muted{{color:#94aac6}}
</style></head><body><main><h1>{title}</h1><div id="bar"><div id="fill"></div></div>
<p class="muted" id="meta"></p><div class="card" id="card"></div></main>
<script>const QUIZ={data};let i=0,score=0;
function render(){{const card=document.getElementById('card');
document.getElementById('fill').style.width=(i/QUIZ.questions.length*100)+'%';
if(i>=QUIZ.questions.length){{document.getElementById('meta').textContent='Hoàn thành';
card.innerHTML='<h2>Điểm: '+score+'/'+QUIZ.questions.length+'</h2><p>'+(score===QUIZ.questions.length?'Xuất sắc.':'Xem lại các câu sai và thử lại.')+'</p><button onclick="i=0;score=0;render()">Chơi lại</button>';return;}}
const q=QUIZ.questions[i];document.getElementById('meta').textContent='Câu '+(i+1)+'/'+QUIZ.questions.length+' · Điểm '+score;
card.innerHTML='<h2>'+q.q+'</h2>'+q.choices.map((c,j)=>'<button onclick="pick(this,'+j+')">'+c+'</button>').join('')+'<p id="why" class="muted"></p>';}}
function pick(btn,j){{const q=QUIZ.questions[i];const btns=document.querySelectorAll('#card button');
btns.forEach(b=>b.disabled=true);btns[q.answer].classList.add('ok');
if(j===q.answer)score++;else btn.classList.add('bad');
document.getElementById('why').textContent=q.why;
const next=document.createElement('button');next.textContent='Câu tiếp theo';
next.onclick=()=>{{i++;render();}};document.getElementById('card').appendChild(next);}}
render();</script></body></html>"""


async def generate_quiz(client: Any, model: str, prompt: str,
                        references: Optional[list[dict[str, Any]]] = None,
                        cancel_event: Optional[Any] = None) -> dict[str, Any]:
    ref_text = reference_text_from_references(references)
    result = await client.chat_completion(
        messages=build_quiz_messages(prompt, ref_text), model=model,
        temperature=0.4, max_tokens=1536, cancel_event=cancel_event,
        log_feature="create_video", log_step="training_game")
    return parse_quiz_text(getattr(result, "content", "") or "")


# ------------------------------------------------------- kiểm tra lỗi bằng ảnh
def inspect_image_bytes(data: bytes, grid: int = 8) -> dict[str, Any]:
    """Sàng lọc sơ bộ local: vùng tối/sáng bất thường + mật độ cạnh theo lưới.

    KHÔNG phải phán quyết chất lượng: chỉ khoanh vùng nghi ngờ để người kiểm tra.
    Trả report + ảnh chú thích (PNG bytes) trong khóa `annotated_png`.
    """
    img = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = img.size
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    cells = []
    cw, ch = max(1, w // grid), max(1, h // grid)
    means, edge_means = [], []
    for gy in range(grid):
        for gx in range(grid):
            box = (gx * cw, gy * ch, min(w, (gx + 1) * cw), min(h, (gy + 1) * ch))
            means.append(ImageStat.Stat(gray.crop(box)).mean[0])
            edge_means.append(ImageStat.Stat(edges.crop(box)).mean[0])
    med = sorted(means)[len(means) // 2]
    emed = sorted(edge_means)[len(edge_means) // 2]
    annotated = img.copy()
    draw = ImageDraw.Draw(annotated)
    font = _font(max(14, w // 48), bold=True, mono=True)
    suspects = []
    for idx, (mean, emean) in enumerate(zip(means, edge_means)):
        gx, gy = idx % grid, idx // grid
        reasons = []
        if mean < med - 45:
            reasons.append("vùng tối bất thường")
        if mean > med + 55:
            reasons.append("vùng sáng/chói bất thường")
        if emean > max(28.0, emed * 2.6):
            reasons.append("mật độ cạnh cao (nứt/xước/vật lạ?)")
        if reasons:
            box = (gx * cw, gy * ch, min(w, (gx + 1) * cw), min(h, (gy + 1) * ch))
            draw.rectangle(box, outline=(248, 113, 113), width=max(3, w // 320))
            draw.text((box[0] + 6, box[1] + 4), f"#{len(suspects) + 1}", font=font,
                      fill=(248, 113, 113))
            suspects.append({"id": len(suspects) + 1, "cell": [gx, gy],
                             "box": list(box), "mean": round(mean, 1),
                             "edge": round(emean, 1), "reasons": reasons})
    buf = io.BytesIO()
    annotated.save(buf, format="PNG")
    return {
        "width": w, "height": h,
        "brightness_mean": round(stat.mean[0], 1),
        "contrast_std": round(stat.stddev[0], 1),
        "suspects": suspects,
        "verdict": ("Có vùng nghi ngờ — cần người kiểm tra xác nhận."
                    if suspects else "Không thấy vùng bất thường rõ theo ngưỡng sàng lọc."),
        "disclaimer": "Sàng lọc sơ bộ bằng thống kê ảnh local, không thay thế kiểm tra chất lượng.",
        "annotated_png": buf.getvalue(),
    }


def inspect_image_file(path: Path) -> dict[str, Any]:
    return inspect_image_bytes(Path(path).read_bytes())


# ------------------------------------------------------------- dashboard sống
def dashboard_state(t: float, metrics: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Trạng thái dashboard tại t (mô phỏng tất định quanh giá trị gốc đã cấp)."""
    base = metrics or [{"label": "OEE", "value": 86, "unit": "%"},
                       {"label": "Sản lượng", "value": 1240, "unit": "/h"},
                       {"label": "Tỉ lệ lỗi", "value": 1.8, "unit": "%"}]
    out = []
    for i, m in enumerate(base[:4]):
        try:
            value = float(str(m.get("value", 0)).replace(",", "."))
        except ValueError:
            value = 0.0
        live = value * (1 + 0.02 * math.sin(t * 2 + i * 1.7))
        out.append({"label": _clip(m.get("label"), 30), "value": round(live, 2),
                    "unit": _clip(m.get("unit"), 10),
                    "series": [round(value * (1 + 0.03 * math.sin((t - k * 0.12) * 1.9 + i * 2.1)), 2)
                               for k in range(20, -1, -1)]})
    return {"t": round(t, 2), "metrics": out}
