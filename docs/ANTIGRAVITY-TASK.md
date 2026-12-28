# ANTIGRAVITY TASK — Industrial Report Studio

Bạn là Antigravity, triển khai code trong thư mục project này. Muse guide + QC.
Đọc `docs/SPEC.md` và `docs/RESEARCH.md` trước khi code. Làm trọn gói, không hỏi.

## Luật cứng
- Python 3.11+, FastAPI, HTML/CSS/JS thuần (không Node build, không CDN — app
  phải chạy offline trừ gọi API AI user cấu hình).
- KHÔNG chép code/skill của hugohe3/ppt-master; tự viết skill trong `skills/`.
- KHÔNG hardcode API key; key lưu `~/.industrial-report-studio/config.json`
  ngoài repo, không log, không trả full key về UI. `.gitignore` chặt.
- Chỉ thư viện free/open-source; ghim phiên bản hợp lý trong requirements.txt.
  Gợi ý: fastapi, uvicorn, httpx, python-multipart, python-pptx, openpyxl,
  python-docx, pypdf. Test: pytest (+ httpx TestClient). Tránh thư viện nặng.
- RAM máy chật: không chạy việc nặng song song; test gọn.
- Dữ liệu mẫu ghi rõ "DỮ LIỆU MẪU".

## Việc phải làm
1. Cấu trúc: `app/` (main.py, ai_client.py, config.py, ingest.py, pipeline.py,
   pptx_export.py, templates.py hoặc tương đương), `app/static/` (index.html,
   style.css, app.js), `skills/01..05*.md`, `tests/`, `README.md` (tiếng Việt),
   `requirements.txt`, `.gitignore`, `run.py`.
2. API backend:
   - `GET /api/health`, `GET/POST /api/config` (key mask), 
     `POST /api/test-connection`, `POST /api/models`,
     `POST /api/upload` (txt/md/csv/xlsx/docx/pdf/pptx → text + bảng),
     `POST /api/pipeline` (chạy từng bước hoặc trọn gói, trả log từng bước +
     slide plan JSON + usage), `POST /api/export/pptx` (nhận slide plan → file),
     `POST /api/export/markdown`, `GET /api/skills`, `GET /api/templates`,
     `POST /api/demo-plan` (khung mẫu không cần AI).
   - ai_client: OpenAI-compatible, timeout, retry backoff 429/5xx, lỗi có mã +
     gợi ý sửa; fallback `max_tokens`→`max_completion_tokens` khi provider đòi.
3. Pipeline 5 bước Planner→Analyst→Writer→Designer→QA, mỗi bước nạp skill .md
   tương ứng làm system prompt, Designer trả slide plan JSON đúng schema SPEC
   (parse JSON chịu lỗi: bóc code fence, báo lỗi rõ nếu hỏng). QA trả danh sách
   vấn đề + bản slide plan đã sửa nếu có.
4. PPTX export python-pptx 16:9: theme industrial (nền thép/xanh đậm, accent
   cam #FF7A1A / cyan #22D3EE), layout cover/agenda/kpi/two-col/table/chart/
   risk-action/conclusion, chart native (COLUMN_CLUSTERED/LINE/PIE), bảng native,
   KPI card bằng shape, RAG chip, speaker notes, footer + số trang. Chữ không
   tràn: giới hạn bullet/dòng, tự giảm cỡ chữ khi dài.
5. UI tiếng Việt: cột cấu hình API (Base URL, key, test, tải model, dropdown +
   nhập tay, temperature, max tokens), đầu vào (tiêu đề/mục tiêu/đối tượng/số
   slide/mẫu, dán text, upload), nút chạy pipeline + log tiến độ, xem/sửa slide
   plan (danh sách slide + JSON editor), preview từng slide, tải PPTX/MD/HTML.
   Responsive 390px không tràn ngang.
6. Mẫu báo cáo 6 loại (sản xuất/chất lượng/bảo trì/tiến độ/điều hành/kỹ thuật):
   cấu trúc slide + KPI gợi ý trong code/templates, dùng cho demo-plan + prompt.
7. Tests pytest: mock OpenAI server bằng httpx MockTransport hoặc app phụ;
   test models/chat/401/JSON hỏng/max_tokens fallback; PPTX export mở lại kiểm
   slide/text/table/chart/notes; ingest csv/xlsx/docx tự tạo; config mask key.
8. README tiếng Việt: clone, venv, pip install, chạy, cấu hình Qwen
   (Base URL ví dụ DashScope compatible-mode, model qwen3.8-flash), build .exe
   PyInstaller (lệnh cụ thể Windows), cấu trúc skill, thêm skill/mẫu mới,
   giấy phép thư viện.

## Tiêu chí nghiệm thu
- `python -m pytest -q` pass toàn bộ.
- App chạy `python run.py` mở được UI, demo-plan → export PPTX tải được,
  mở lại bằng python-pptx thấy chart + table native.
- Không secret trong repo (grep), key không xuất hiện trong log/response.
- UI desktop + 390px không tràn ngang, chữ đọc rõ.
- Báo cáo cuối của bạn: file đã tạo, test đã chạy + kết quả, giới hạn còn lại.

## BỔ SUNG BẮT BUỘC (user 23:07 28/12/2026) — đọc SPEC mục 9, thắng phần mâu thuẫn
1. Python **3.11** + `python-pptx==1.0.2`; pyproject requires-python >=3.11;
   không cú pháp 3.12+; dependency tương thích 3.11; README ghi rõ môi trường
   công ty + giới hạn máy test chỉ có 3.12.
2. UI kiểu phần mềm vận hành/SCADA/editor (ISA-101): xám thép đậm không đen
   tuyền, panel viền mảnh phân lớp độ sáng, 1 màu nhấn cam an toàn, màu bão hòa
   chỉ cho RAG/cảnh báo, mono cho số/mã, mật độ cao, thanh trạng thái, phím tắt,
   light/dark. CẤM gradient tím/xanh AI, glow, icon robot/sparkle, chữ marketing.
   Theme PPTX cùng hướng (bỏ cyan/gradient nếu đã làm).
3. Project management local (tạo/mở/lưu/autosave/xóa), tùy biến theme/màu/font/
   cỡ chữ, sửa trực tiếp từng slide (tiêu đề/kết luận/bullet/bảng/KPI/notes),
   kéo thả + nút lên/xuống đổi thứ tự, thêm/nhân bản/xóa slide, undo/redo.
4. Live view: job nền + SSE `GET /api/jobs/{id}/events` (bước/log/slide đang xử
   lý highlight/nội dung hiện dần/diff tóm tắt/usage/lỗi) + nút Dừng hủy job.
5. Hai chế độ ngang hàng: (A) sửa .pptx có sẵn — đọc cấu trúc slide/text/bảng/
   ảnh/notes, chọn slide sửa, giữ nguyên phần không chọn, xuất file mới không
   ghi đè gốc; (B) tạo mới từ nhiều file tham chiếu hoặc text tự do.
   Kho tham chiếu chung: nhiều file + text không giới hạn ký tự phía app,
   bật/tắt/xóa từng nguồn, trích dẫn nguồn, chunking + tóm tắt chunk cho nội
   dung dài kèm cảnh báo context, không cắt cụt im lặng.
6. Tests bổ sung: sửa pptx mẫu (slide không sửa nguyên vẹn), nhiều file + text
   rất dài chunking, SSE live view mock + hủy job, project lưu/mở lại.
   Nghiệm thu thêm: chụp UI dark/light desktop + 390px không vibe AI.

## BỔ SUNG 23:11 — UI hiện đại + đếm token (SPEC mục 10, bắt buộc)
1. UI phần mềm kỹ thuật thế hệ mới: mượt, sắc, transition nhẹ có mục đích,
   typography hiện đại, panel thép/kính tiết chế, trạng thái sống động.
   Không vibe AI đại trà, nhưng TUYỆT ĐỐI không cổ kiểu WinForms/SCADA cũ.
2. Đếm token: ước tính trước chạy theo từng nguồn + tổng; trần in/out + ngân
   sách lượt chạy, cảnh báo/dừng khi vượt; live view cộng dồn in/out theo
   bước/slide qua SSE; sau chạy báo cáo usage thật (prompt/completion/total,
   cached/reasoning nếu có) tách bước/model/lượt, lưu lịch sử project, xuất
   CSV; streaming xin stream_options.include_usage, fallback khi không hỗ trợ;
   không usage thì ghi rõ "ước tính"; đơn giá nhập tay tùy chọn mặc định trống.
3. Test mock token: usage thường, streaming chunk cuối, không usage, vượt trần.

## BỔ SUNG 23:15 — setting/preset + xuất zip không ghi .pptx xuống đĩa (SPEC mục 11)
1. Setting báo cáo + preset lưu/mở lại: size slide 16:9/4:3/16:10/A4 ngang/dọc/
   custom inch-cm, hướng, lề, theme/màu/font/cỡ chữ, ngôn ngữ, số slide, mật
   độ, header/footer, số trang, ngày, công ty/tác giả, logo, nhãn bảo mật,
   kiểu chart/bảng, notes bật/tắt, mẫu tên file. Theo project + mặc định app.
2. Export format setting pptx|zip|both, nhớ lựa chọn. Chế độ zip: PPTX dựng
   trong io.BytesIO, zipfile ghi entry <tên>.pptx vào .zip; KHÔNG ghi file
   .pptx tạm xuống đĩa bất kỳ đâu. Tên zip theo mẫu tên báo cáo.
3. Test: zip 1 entry đọc lại khớp, không file .pptx mới trên đĩa khi zip mode,
   size slide các loại, preset lưu/mở lại.

## ĐỔI KIẾN TRÚC 23:20 — PySide6/QML desktop (SPEC mục 12, thắng hướng web)
- Tái dùng core đã có (ai_client/config/ingest/pipeline/pptx_export/projects/
  templates/skills, 16 test đang pass), BỎ lớp FastAPI/web khỏi đường chạy
  chính. UI mới: PySide6 + Qt Quick/QML hiện đại công nghệ không vibe AI
  không cổ; core tách package; worker thread + Signal/Slot, live view không
  đơ UI, nút dừng, diff trước/sau.
- Gồm toàn bộ bổ sung 23:07/23:11/23:15: Python 3.11 + pptx 1.0.2, project,
  sửa trực tiếp/kéo thả/undo, hai chế độ + kho tham chiếu chunking, đếm token
  + ngân sách + usage thật/ước tính + CSV, setting/preset, xuất zip không ghi
  .pptx xuống đĩa, size slide đa dạng.
- Ba cách làm báo cáo + phạm vi sửa/mức quyền AI, dàn ý duyệt trước, phiên bản.
- Thư viện bố cục phong phú (process/timeline/so sánh/ma trận/ảnh...) × nhiều
  theme, chọn theme bằng preview trực quan.
- Tối ưu token: KPI bằng code, chunk/tóm tắt phân cấp/truy hồi đoạn liên quan,
  sửa slide chỉ gửi slide chọn, cache hash nguồn, QC code trước AI, 3 chế độ
  tiết kiệm/cân bằng/chất lượng, test chứng minh.
- PyInstaller .exe (spec + README build Windows tại công ty). QC: pytest pass,
  app offscreen chụp màn hình rộng + nhỏ, không tràn, live view mock.

## BỔ SUNG 23:23 — repo public + chất lượng thiết kế
Repo sẽ public: không secret/dữ liệu thật, .gitignore chặt, LICENSE MIT,
README có ảnh chụp app + từng theme, giấy phép thư viện (PySide6 LGPL ghi chú
đóng gói), nguồn tham khảo rõ. Thiết kế đẹp là tiêu chí nghiệm thu: chụp
kiểm chứng mỗi theme mẫu, skill viết kỹ, không giao diện tạm bợ.

## GUIDE GPT/GEMINI — SPEC mục 14 bắt buộc
Slide IR + renderer duy nhất, patch có phạm vi/bản gốc immutable, Source
Registry, quyền sửa 4 mức + khóa + diff Accept/Reject, QC code trước AI sửa
slide fail 1–2 vòng, ngưỡng token + cache 3 tầng + max_tokens theo artifact +
model routing, theme.json/grid 12 cột/8–10 archetype, skill theo bước một
orchestrator, ba luồng Patch/Grounded/Concept, ZIP kèm manifest+qa_report,
SQLite nếu hợp lý, hoãn tính năng sau MVP như SPEC.

## DỊCH TÀI LIỆU 23:25 — SPEC mục 15 bắt buộc
Chế độ Translate ngang hàng: PPTX vào, nhận diện/chọn ngôn ngữ nguồn-đích,
phạm vi slide, chỉ thay text shape/bảng/notes/nhãn chart giữ layout/số/mã/
tên riêng, glossary + không-dịch sửa được, co chữ/nới hộp/cảnh báo tràn,
diff Accept/Reject/undo, xuất PPTX/ZIP tên kèm mã ngôn ngữ, cache dịch theo
hash text+cặp ngôn ngữ+glossary, đếm token. Test mock VI↔EN đầy đủ mục 15.

## STYLE REFERENCE 23:27 — SPEC mục 16 bắt buộc
Ảnh mẫu (nhiều ảnh) hoặc PPTX mẫu + prompt → deck mới giống phong cách, áp
cho deck có sẵn được. Trích theme bằng code (PPTX theme/master; ảnh palette
Pillow) + vision image_url base64 nếu API hỗ trợ, không thì palette + chỉnh
tay báo rõ. Preview theme duyệt/chỉnh, lưu preset, xuất/nhập theme.json,
mức giống chặt/cảm hứng/chỉ màu, cache theme theo hash, ảnh gửi 1 lần.
Test mẫu PPTX + ảnh tự tạo, màu trích đúng, cache hit.

## SỬA LINH HOẠT + CODE 23:32 — SPEC mục 17
Patch: deck cũ + prompt tự do + nguồn ảnh/code đủ đuôi/tài liệu/Excel/PPTX
mẫu/text, vai trò từng nguồn bật/tắt theo slide; layout code (mono, giữ thụt
lề, cắt/chia đoạn dài), mẫu lệnh sửa sẵn + prompt preset, thêm/xóa/gộp/tách
slide theo prompt, trích đoạn code liên quan bằng code trước khi gọi AI.
Test ca deck cũ + .py viết doc hướng dẫn + ca ảnh đổi phong cách.

## UI GỌN 23:33 — SPEC mục 18
Một việc chính một màn hình, giảm chữ phụ, nâng cao thu vào panel mở rộng,
icon đơn sắc nét mảnh nhất quán, font Inter/IBM Plex Sans + JetBrains/IBM
Plex Mono (đóng gói OFL hoặc fallback rõ, đủ tiếng Việt). Chụp kiểm chứng
gọn thoáng, không rối chữ.

## PROMPT TỰ DO 23:33 — SPEC mục 19
Mọi tính năng có ô prompt tự do tùy chọn hiện rõ khu chính; trống = mặc định
không hỏi lại; có nhập = chỉ đạo ưu tiên trong khóa/phạm vi; ghi nhật ký +
manifest. Theo demo v2: ~/workspace/industrial-report-studio-demo/ui-demo-desktop-v2.png

## SKILL MANAGER 23:35 — SPEC mục 20, đóng băng tính năng
Settings quản lý skill .md Agent Skills frontmatter, import nhiều file/kéo
thả, không frontmatter vẫn nhận, bật/tắt/sửa/nhân bản/xóa/xuất, ưu tiên,
kiểm lỗi + cảnh báo dài, progressive disclosure + ước tính token, skill user
lưu ngoài repo, không chạy code trong skill. Test import/export vòng tròn.
Không thêm tính năng ngoài spec; tập trung skill + thiết kế ngon.

## BÙ MODEL YẾU 23:42 — SPEC mục 21, nghiệm thu trung tâm
Model chỉ chọn archetype + điền slot; renderer/design system tất định; skill
sách nấu ăn giới hạn đo được + few-shot tốt/xấu + anti-pattern + checklist;
bước nhỏ validate JSON sửa 1–2 vòng; QC code trước critic rubric; temp thấp
cấu trúc/dịch/số; golden samples + test ca khó. Ghi triết lý README/RESEARCH.

## CÂN BẰNG 23:43 — SPEC mục 22
Guardrail khung an toàn không phải lồng: model đề xuất variant trong hệ thiết
kế, renderer validate rồi áp, variant đẹp lưu archetype/theme; prompt user
thắng mặc định; mức sáng tạo Chặt chẽ/Cân bằng/Sáng tạo; ngon-bổ-rẻ.

## REQUIREMENTS 23:47 — SPEC mục 23
requirements.txt đủ mọi import thật ghim 3.11, requirements-dev.txt tách
pytest/pyinstaller, README venv + lệnh cài + kiểm tra nhanh + lỗi thường gặp.
