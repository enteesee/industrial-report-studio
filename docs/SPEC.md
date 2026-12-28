# Industrial Report Studio — SPEC

Ứng dụng local làm báo cáo công nghiệp/công nghệ nhiều chi tiết, agent AI qua API
OpenAI-compatible, xuất PPTX 16:9 native editable. Source: **Python 3.11+**
(FastAPI + giao diện web local HTML/CSS/JS thuần, không cần Node).

## 1. Cấu hình API (tiên quyết)
- Nhập Base URL + API key (mask) + chọn model: nút Test kết nối, nút Tải model
  (`GET {base}/models`), dropdown + nhập tay model id. Mặc định gợi ý
  `qwen3.8-flash` (Qwen 3.8 Flash), đổi model khác được.
- Temperature / max tokens tùy chọn. Gọi `POST {base}/chat/completions`.
- Xử lý lỗi rõ: 401/403 (key/region), 404 (base/model), 429, timeout, JSON hỏng.
  Retry có backoff cho lỗi tạm thời (429/5xx/timeout). Nếu provider từ chối
  `max_tokens` và đòi `max_completion_tokens` thì tự thử lại với tên trường đó.
- Hiển thị token usage nếu API trả `usage`.
- API key lưu local NGOÀI repo: `~/.industrial-report-studio/config.json`
  (chmod 600 nơi hỗ trợ) hoặc biến môi trường; `.env` gitignored. Không log key,
  không trả key đầy đủ về giao diện (chỉ trạng thái đã lưu + 4 ký tự cuối).

## 2. Đầu vào
- Dán text/Markdown; upload `.txt/.md/.csv/.xlsx/.docx/.pdf/.pptx` (đọc text/bảng,
  giới hạn dung lượng, báo lỗi rõ file không đọc được).
- Tiêu đề, mục tiêu, đối tượng đọc, số slide mong muốn, mẫu báo cáo:
  sản xuất / chất lượng / bảo trì / tiến độ dự án / điều hành / kỹ thuật.
- Dữ liệu mẫu demo ghi rõ "DỮ LIỆU MẪU", không bịa số công ty thật.

## 3. Skill modules (`skills/*.md`, app nạp làm system prompt, sửa được)
1. `01-ppt-master-workflow.md` — nguồn → dàn ý → design spec → bố cục từng
   slide → PPTX native editable + speaker notes (học quy trình PPT Master,
   tự viết, không chép code/skill gốc).
2. `02-data-analysis.md` — KPI, xu hướng, bất thường, so sánh kỳ; không bịa số,
   mọi số truy về nguồn, thiếu dữ liệu thì ghi "chưa có dữ liệu".
3. `03-industrial-report-writing.md` — tổng quan → số liệu → nguyên nhân →
   rủi ro → hành động/owner/deadline; RAG status.
4. `04-presentation-design.md` — hệ màu industrial-tech, typography, mật độ
   chi tiết, chọn bảng/biểu đồ đúng loại, giới hạn chữ mỗi slide.
5. `05-qc-review.md` — tràn chữ, số khớp nguồn, slide thiếu kết luận, kiểm tra
   render, checklist trước xuất file.

## 4. Pipeline agent nhiều bước
Planner → Analyst → Writer → Designer (slide plan JSON có schema rõ) → QA reviewer.
- Mỗi bước hiện tiến độ/log trong giao diện; lỗi bước nào báo bước đó.
- Cho sửa dàn ý/slide plan (JSON hoặc form) trước khi xuất file.
- Chế độ không cần AI: "Tạo khung báo cáo mẫu" dựng slide plan từ mẫu + dữ liệu
  dán vào để test xuất PPTX khi chưa có key (ghi rõ là khung mẫu).
- Slide plan JSON: `{title, subtitle, theme, slides:[{layout, title, conclusion,
  bullets[], kpis[{label,value,unit,delta,rag}], table{headers,rows},
  chart{type,categories,series[{name,values}]}, notes, source}]}`.
  Layout: cover / agenda / kpi / two-col / table / chart / risk-action / conclusion.

## 5. Đầu ra
- PPTX 16:9 bằng python-pptx: shape/text/table/chart NATIVE chỉnh sửa được
  (không ảnh chụp slide), speaker notes, số trang, footer nguồn.
  Bìa, tổng quan KPI, nội dung 2 cột, bảng, biểu đồ native (cột/đường/tròn),
  rủi ro & hành động, kết luận.
- Kèm xuất Markdown + HTML xem trước trong app; PDF qua in HTML (print CSS)
  nếu không thêm thư viện nặng.
- Xem trước dàn ý + nội dung từng slide trước khi tải.

## 6. Giao diện
Industrial-tech: nền thép/xanh đậm, lưới kỹ thuật mảnh, accent cam/cyan,
KPI card, bảng dày đọc rõ, chip RAG (đỏ/vàng/xanh), biểu đồ preview bằng
canvas/SVG thuần. Desktop + mobile 390px không tràn ngang. Tiếng Việt.

## 7. Bảo mật / vận hành
- Chạy local `127.0.0.1`, cổng mặc định 8765. Không gửi dữ liệu đi đâu ngoài
  Base URL user cấu hình. Upload lưu thư mục tạm local, xóa được.
- Chỉ thư viện free/open-source, ghi giấy phép trong README.
- Clone về công ty: venv + `pip install -r requirements.txt` + `python -m app`
  (hoặc `run.py`); đóng gói .exe bằng PyInstaller theo README.

## 8. Kiểm thử (bắt buộc trước bàn giao)
- pytest: mock server OpenAI-compatible (`/models`, `/chat/completions`,
  401, JSON hỏng, max_tokens→max_completion_tokens), xuất PPTX mở lại bằng
  python-pptx kiểm số slide/text/bảng/chart/notes, upload csv/xlsx/docx mẫu,
  config không lộ key.
- Chạy app thật, chụp desktop + 390px bằng chrome-headless-shell, không tràn ngang.

## 9. BỔ SUNG BẮT BUỘC (user 23:07 28/12/2026) — thắng mọi mục mâu thuẫn ở trên

### 9.1 Môi trường công ty
- **Python 3.11**, **python-pptx==1.0.2** ghim cứng. `pyproject.toml`
  `requires-python = ">=3.11"`. Không cú pháp/thư viện chỉ có ở 3.12+
  (không `type X = ...`, không `datetime.UTC` dùng thay bằng `timezone.utc`, v.v.).
  Mọi dependency chọn bản chạy trên 3.11. Máy test hiện chỉ có Python 3.12 →
  phải rà soát tương thích 3.11 (grep cú pháp 3.12, kiểm metadata requires-python
  của dependency) và ghi rõ giới hạn này trong README/báo cáo.

### 9.2 UI/UX — kỹ thuật công nghiệp, KHÔNG vibe AI
- Cấm: gradient tím/xanh kiểu AI, bóng đổ phát sáng/glow, icon robot/sparkle,
  chữ marketing rỗng, bo góc quá mềm kiểu app tiêu dùng.
- Hướng: phần mềm vận hành/SCADA/editor chuyên nghiệp theo tinh thần ISA-101
  High-Performance HMI: nền xám thép đậm (không đen tuyền), panel phân lớp bằng
  độ sáng + viền mảnh 1px, **một** màu nhấn tiết chế (cam an toàn công nghiệp),
  màu bão hòa chỉ cho trạng thái/cảnh báo RAG, trạng thái thường trung tính.
- Số liệu/mã/model id dùng font mono, căn cột số phải; mật độ thông tin cao
  nhưng phân cấp rõ; thanh trạng thái dưới cùng (kết nối/model/project/trạng thái
  chạy); phím tắt (Ctrl+S lưu project, Ctrl+Enter chạy, Ctrl+Z hoàn tác...);
  light/dark toggle lưu lựa chọn. Icon: hình học đơn giản tự vẽ SVG nét mảnh
  (folder, file, play, stop, save) — không emoji trang trí.
- PPTX theme cũng theo hướng này: xám thép + cam nhấn, không gradient.

### 9.3 Quản lý project + chỉnh sửa linh hoạt
- Project: tạo/mở/đổi tên/xóa/lưu local (thư mục `~/.industrial-report-studio/projects/`
  hoặc `projects/` gitignored), tự lưu (autosave) + Ctrl+S, mở lại nguyên trạng
  gồm slide plan, theme, kho tham chiếu (metadata), cấu hình mẫu.
- Tùy biến: mẫu báo cáo, theme (màu nhấn/nền/font/cỡ chữ cơ bản), bố cục từng
  slide, thứ tự slide (kéo thả HTML5 + nút lên/xuống), sửa trực tiếp
  tiêu đề/kết luận/bullet/bảng/KPI/notes từng slide, thêm/nhân bản/xóa slide,
  hoàn tác/làm lại (undo/redo stack phía client), xuất PPTX + Markdown/HTML.

### 9.4 Live view xem AI sửa
- Pipeline chạy nền theo job; giao diện cập nhật trực tiếp qua **SSE**
  (`GET /api/jobs/{id}/events`) hoặc polling nếu SSE phức tạp — ưu tiên SSE.
  Sự kiện: bước bắt đầu/kết thúc, log, slide đang xử lý (highlight trong danh
  sách + preview), nội dung slide hiện dần khi Designer/QA trả từng phần,
  diff tóm tắt thay đổi mỗi bước, token usage, lỗi, nút **Dừng** hủy job.
- Hiện theo từng bước/từng slide là đạt; không hứa realtime từng token.

### 9.5 Hai chế độ ngang hàng + kho tham chiếu chung
- **Chế độ A — Sửa bộ slide có sẵn:** upload `.pptx`, app đọc cấu trúc từng
  slide (text, bảng, ảnh, notes, layout đoán) thành slide plan; user chọn slide
  hoặc cả bộ + viết yêu cầu sửa; AI chỉ sửa phần được chọn, **giữ nguyên phần
  không yêu cầu sửa**, xuất file mới không ghi đè gốc. Khi xuất lại: slide
  không sửa giữ nội dung nguyên vẹn (text/bảng/notes), slide sửa áp nội dung mới.
- **Chế độ B — Tạo mới:** từ nhiều file tham chiếu hoặc chỉ mô tả text tự do.
- **Kho tham chiếu chung:** thêm nhiều file (.pptx/.docx/.pdf/.xlsx/.csv/.md/.txt,
  ảnh .png/.jpg nếu hỗ trợ lưu + ghi chú — không OCR thì nói rõ) và/hoặc
  **text tham chiếu không giới hạn ký tự phía app** (textarea không maxlength);
  bật/tắt/xóa từng nguồn, thấy nguồn nào đang dùng cho lượt chạy; trích dẫn
  nguồn `[Nguồn: tên]` trong dàn ý/QC. Text/file rất dài: chia chunk + tóm tắt
  theo chunk trước khi đưa vào pipeline, **cảnh báo giới hạn context của model**,
  không cắt cụt im lặng; log số chunk/ký tự đã xử lý.

### 9.6 QC bổ sung
- Test sửa .pptx mẫu tự tạo: slide không chọn giữ nguyên text, slide chọn sửa
  đúng, file gốc không đổi. Test nhiều file tham chiếu + text rất dài
  (chunking, cảnh báo context, không crash). Test live view: mock agent phát
  sự kiện SSE theo bước/slide, client nhận đúng thứ tự, nút dừng hủy được.
- Chụp UI desktop + 390px: không vibe AI, không tràn ngang, tương phản đọc được,
  cả dark và light nếu có.

## 10. BỔ SUNG BẮT BUỘC (user 23:11 28/12/2026)
### 10.1 UI hiện đại, không cổ
- "Không vibe AI" ≠ cổ. Tinh thần phần mềm kỹ thuật thế hệ mới: mượt, sắc nét,
  chuyển động nhẹ có mục đích (transition 120–200ms, highlight slide đang xử lý,
  skeleton/progress tinh tế), typography hiện đại (font hệ thống + mono cho số),
  panel thép/kính tiết chế (nền phân lớp, viền mảnh, blur nhẹ chỉ ở thanh trên/
  hộp thoại nếu không hại hiệu năng), trạng thái sống động rõ ràng.
- Chỉ tránh ngôn ngữ thị giác AI đại trà: gradient tím/xanh, glow phát sáng,
  sparkle/robot, bong bóng chat làm trung tâm, chữ marketing.
- Cấm ngược lại: giao diện kiểu WinForms/SCADA cổ, nút xám nổi 3D, font cũ,
  bảng kẻ ô dày đặc không phân cấp. Chuẩn tham chiếu tinh thần: editor/IDE
  hiện đại + công cụ vận hành kỹ thuật mới, mật độ cao nhưng thoáng thở.

### 10.2 Đếm token đầu vào/đầu ra, kiểm soát ngân sách (bắt buộc)
- **Trước khi chạy:** ước tính token đầu vào theo từng nguồn tham chiếu + prompt
  hệ thống/skill + tổng; hiện rõ trong UI. Cho đặt trần token đầu vào, trần
  đầu ra (max tokens) và ngân sách token cả lượt; cảnh báo khi ước tính sắp
  vượt, chặn/dừng khi vượt trần user đặt (có lựa chọn tiếp tục nếu user xác nhận
  trong UI — mặc định dừng an toàn).
- Ước tính không dùng thư viện tokenizer nặng: heuristic ký tự/token theo ngôn
  ngữ (ghi rõ là ước tính), hiệu chỉnh hệ số nếu lịch sử usage thật lệch nhiều.
- **Trong khi chạy (live view):** cộng dồn token in/out theo từng bước agent
  và từng slide, cập nhật realtime qua SSE; hiện ngân sách còn lại.
- **Sau khi chạy:** báo cáo token thật từ `usage` API
  (prompt_tokens/completion_tokens/total_tokens; cached/reasoning tokens nếu
  nhà cung cấp trả, ví dụ prompt_tokens_details.cached_tokens,
  completion_tokens_details.reasoning_tokens), tách theo bước/model/lượt chạy,
  lưu lịch sử theo project, xuất CSV. Streaming: gửi
  `stream_options: {include_usage: true}` và đọc usage ở chunk cuối; nhà cung
  cấp không hỗ trợ thì fallback không stream_options. API không trả usage →
  hiện số ước tính, ghi rõ "ước tính", không trình bày như số thật.
- Đơn giá token vào/ra nhập tay tùy chọn (theo 1K hoặc 1M token, chọn đơn vị),
  mặc định trống, không bịa giá; có giá mới hiện chi phí ước tính.
- Test mock: usage thường, usage streaming chunk cuối, không usage, vượt trần
  ngân sách dừng đúng, ước tính theo nguồn cộng đúng tổng.

## 11. BỔ SUNG BẮT BUỘC (user 23:15 28/12/2026) — setting + định dạng xuất
### 11.1 Setting báo cáo + preset
- Lưu preset dùng lại (tạo/đổi tên/xóa/chọn), setting theo project + mặc định
  toàn app, sửa trong UI và file config local.
- Mục setting: kích thước slide (16:9 mặc định, 4:3, 16:10, A4 ngang, A4 dọc,
  tùy chỉnh rộng×cao inch/cm), hướng, lề, theme/màu nhấn/nền, font, cỡ chữ cơ
  bản, ngôn ngữ báo cáo, số slide mục tiêu, mật độ chi tiết (gọn/vừa/chi tiết),
  header/footer bật-tắt + nội dung, số trang, ngày tháng, tên công ty/tác giả,
  logo (upload ảnh, chèn bìa/footer), nhãn bảo mật (vd "Nội bộ"), kiểu biểu đồ
  mặc định, kiểu bảng, speaker notes bật/tắt, mẫu tên file xuất
  (vd `{title}_{date}`).
- Export tôn trọng setting: kích thước slide thật trong PPTX, font/cỡ, footer/
  số trang/nhãn bảo mật/logo, notes bật/tắt.

### 11.2 Định dạng xuất là setting: pptx / zip / cả hai
- Máy công ty user chặn ghi file `.pptx` ở mọi ổ đĩa → chế độ **zip**:
  dựng PPTX hoàn toàn trong bộ nhớ `io.BytesIO` (python-pptx save vào BytesIO),
  dùng `zipfile` ghi bytes thành entry `<tên>.pptx` trong file `.zip` trả về.
  **Tuyệt đối không ghi file .pptx tạm xuống đĩa ở bất kỳ bước nào** khi chế độ
  zip (temp/cache/project/output). Giải nén zip ra .pptx dùng bình thường.
- Settings chọn `pptx` | `zip` | `both`, nhớ lựa chọn theo project + mặc định
  app; nút tải tôn trọng setting; tên zip theo mẫu tên báo cáo. Chế độ pptx
  cũng trả bytes qua HTTP download, không cần ghi đĩa phía server.
- QC: test zip (1 entry .pptx, đọc lại python-pptx từ BytesIO khớp slide/nội
  dung, quét thư mục làm việc không xuất hiện file .pptx mới khi chế độ zip),
  test size 16:9/4:3/A4/custom, preset lưu/mở lại.

## 12. ĐỔI KIẾN TRÚC (user 23:20 28/12/2026) — thắng hướng web trước đó
### 12.1 Desktop PySide6 + Qt Quick/QML
- App desktop native: **PySide6 (Qt 6) + Qt Quick/QML**, Python toàn bộ logic.
  Bỏ lớp FastAPI/web local (tái dùng core: ai_client/config/ingest/pipeline/
  pptx_export/projects/templates/skills/tests; xóa hoặc cách ly app/main.py +
  app/static khỏi đường chạy chính, ghi rõ trong báo cáo).
- Core engine tách package test được không cần UI. QML chỉ trình bày, gọi Python
  qua QObject/Signal/Slot/ListModel. Việc nặng (API, ingest, render, export)
  chạy worker thread (QThread/QRunnable) + signal về UI, không chặn main thread;
  live view cập nhật từng bước/slide, nút dừng, diff trước/sau.
- Python 3.11 + python-pptx==1.0.2; PySide6 ghim bản tương thích 3.11.
  Đóng gói .exe Windows bằng PyInstaller (spec file + lệnh trong README;
  pyside6-deploy chỉ nếu chứng minh tốt hơn). README clone/build tại công ty.
- QC UI: chạy app thật offscreen (`QT_QPA_PLATFORM=offscreen`), chụp màn hình
  trạng thái chính (cửa sổ rộng + nhỏ ~900×600 và hẹp), không tràn/cắt chữ,
  live view mock không đơ UI.

### 12.2 Ba cách làm báo cáo + khung linh hoạt (chờ guide GPT/Gemini từ parent)
1. Sửa PPTX có sẵn + nhiều nguồn tham chiếu. 2. Tạo mới từ file. 3. Tạo mới
từ mô tả text. Khung: quản lý nguồn (thêm/xóa/bật-tắt/ưu tiên), chọn phạm vi
sửa (slide/vùng/mức độ AI được phép sửa: chỉ chữ / chữ+bố cục / toàn quyền),
xem trước dàn ý duyệt trước khi viết, diff trước/sau từng slide, hoàn tác/
phiên bản (lưu snapshot project), preset setting/theme. Nhận guide GPT/Gemini
thì tích hợp phần hợp lý, ghi nguồn vào docs/RESEARCH.md.

### 12.3 Thư viện thiết kế đa dạng
- Bố cục: bìa, mục lục, KPI, bảng dày, biểu đồ, quy trình (process), timeline,
  so sánh, rủi ro/ma trận, ảnh+chú thích, hai cột, kết luận/hành động, phụ lục.
- Nhiều theme công nghiệp/công nghệ (vd Thép Cam, Xanh Kỹ Thuật, Than Chì,
  Sáng Phòng Điều Hành, An Toàn Vàng...) chọn bằng xem trước trực quan (preview
  vẽ bằng QML/canvas từ token theme), nhất quán trong một bộ, PPTX native.
- Học ý tưởng PPT Master / Presenton (layout schema, preview chọn template,
  BYOK) / PPTAgent (plan→implement→reflect/QC) / Anthropic PPTX skill /
  style recipes / frontend-slides (chọn style bằng preview). Không chép code/
  tài nguyên khi chưa kiểm giấy phép; ghi nguồn RESEARCH.md.

### 12.4 Tối ưu token — không đốt token
- Code trích xuất/làm sạch trước AI: Excel/CSV tính KPI bằng Python, chỉ gửi
  bảng tóm tắt + bất thường. Tài liệu dài: chunk + tóm tắt phân cấp, chỉ gửi
  đoạn liên quan slide đang làm (truy hồi theo từ khóa/tiêu đề slide).
- Sửa slide: chỉ gửi slide được chọn + ngữ cảnh tối thiểu (tiêu đề bộ, slide
  kề tóm tắt 1 dòng), không gửi cả deck mỗi lượt.
- Cache phân tích nguồn theo hash file (sha256) trên đĩa local; chạy lại cùng
  nguồn dùng cache, hiện trạng thái cache.
- Dàn ý duyệt trước viết chi tiết; giới hạn output từng bước, JSON gọn;
  QC bằng code trước (số/tràn/bố cục), AI QC chỉ khi cần/chế độ chất lượng.
- Chế độ Tiết kiệm / Cân bằng / Chất lượng cao đổi số bước + độ dài context +
  QC AI; ước tính token + chi phí trước mỗi lượt, ngân sách chặn vượt trần.
- Test: sửa 1 slide payload không chứa toàn deck; cache hit lần hai; ngân sách
  chặn; KPI CSV tính bằng code khớp số.

## 13. BỔ SUNG (user 23:23 28/12/2026) — chất lượng + repo public
- Repo GitHub `enteesee/industrial-report-studio` sẽ **public**. Rà soát toàn bộ
  trước bàn giao: không API key/secret/token/thông tin công ty thật/dữ liệu mẫu
  nhạy cảm; .gitignore chặt; README có ảnh chụp giao diện; LICENSE rõ ràng
  (chọn MIT cho code của project, ghi rõ); nguồn tham khảo PPT Master/Nova/
  Presenton/PPTAgent + giấy phép thư viện (PySide6 LGPLv3 — đóng gói .exe phải
  giữ khả năng thay thư viện Qt theo LGPL, ghi chú trong README; python-pptx
  MIT; httpx BSD; openpyxl MIT; python-docx MIT; pypdf BSD).
- Chất lượng thiết kế là tiêu chí nghiệm thu: nhiều theme/bố cục đẹp thật,
  skill viết kỹ, chụp kiểm chứng từng theme mẫu (ít nhất mỗi theme 1 ảnh
  preview slide + ảnh app), không giao giao diện tạm bợ.

## 14. GUIDE GPT + GEMINI (parent hỏi 23:21–23:24 28/12/2026) — điểm trùng bắt buộc
Nguồn: ChatGPT https://chatgpt.com/c/6b328ca0-fb7c-83ec-8f3b-b52770220c42 ;
Gemini https://gemini.google.com/app/1609ad0b4011d4d6 . Áp dụng:
- **Một engine, sửa = patch có phạm vi:** bản gốc immutable + working copy, chỉ
  patch slide đích, giữ nguyên slide không đổi; không tái tạo cả deck.
  python-pptx không bảo toàn đầy đủ SmartArt/animation/group/OLE → cảnh báo
  trong UI/docs, tránh load-save vô điều kiện khi không sửa gì.
- **Slide IR:** AI sinh JSON trung gian có version, slide_id/element_id ổn
  định, layout, nội dung, data, citations, khóa đối tượng, chính sách tràn chữ.
  Một Python renderer duy nhất dựng native shape/text/table/chart. Agent chọn
  layout/archetype + slot schema, không tự viết tọa độ/XML. Native trước;
  SVG/PNG chỉ sơ đồ/minh họa phức tạp, không bake slide thành ảnh.
- **Source Registry:** source_id, SHA-256, loại/vai trò (chính/số liệu/kỹ
  thuật/mẫu thiết kế), ưu tiên, bật/tắt theo project + theo slide, trích dẫn
  truy ngược page/chunk/sheet/cell. Phân biệt PPTX mẫu thiết kế (Reference
  Deck) với PPTX nội dung.
- **Phạm vi + quyền sửa:** chọn slide lẻ/nhiều/khoảng/toàn bộ/mẫu không sửa;
  4 mức Text only → Content → Layout → Redesign; khóa logo/footer/header/màu/
  master; duyệt outline + diff trước khi áp, Accept/Reject từng slide,
  undo/redo, snapshot delta/version, autosave/resume.
- **Pipeline:** ingest/trích xuất/QC hình học bằng code 0 token trước;
  outline → facts → spec → render → QC. QC code: tràn chữ/ngoài canvas/chồng
  shape/font nhỏ/bảng vượt biên/thiếu nguồn; chỉ gọi AI sửa slide fail, tối đa
  1–2 vòng; vision chỉ slide cảnh báo/phức tạp (nếu model hỗ trợ, tùy chọn).
- **Token:** ngưỡng cấu hình được (<20k gửi thẳng; 20–100k trích/lọc;
  100–300k chia chương; 300k–1M index+truy xuất; >1M phân tầng) + quy tắc
  Excel/log/PDF dài; facts/master summary + chunk theo slide; patch-only với
  slide_digest/deck_summary; prefix cố định tận dụng prompt cache; cache 3 tầng
  (file hash; analysis theo input hash+prompt/schema/model; provider cache) +
  invalidation theo phần thay đổi; max_tokens theo artifact (summary
  300–800/chương, outline 50–150/slide, content 150–400/slide, design
  50–120/slide, QC chỉ lỗi/vị trí/cách sửa), JSON compact không lặp nguồn;
  model routing: model rẻ (cấu hình phụ tùy chọn) cho phân loại/mapping/
  format/QC đơn giản, model chính cho strategy/outline/viết kỹ thuật/mâu thuẫn
  số liệu/slide điều hành.
- **Design system:** theme.json tách khỏi layout; grid 12 cột, safe margin;
  8–10 archetype công nghiệp trước (cover, exec_kpi, split_diag, data_table,
  chart_insight, timeline_gate, risk_matrix, before_after, appendix_ref,
  section), variant kiểm soát, mở rộng dần 16 nhóm; chọn layout theo bản chất
  nội dung, không ngẫu nhiên.
- **Skill theo bước, một orchestrator:** Source Analyst, Strategist, Writer,
  Designer, PPTX Engineer, Visual QA, Editor, Source Auditor là module prompt
  nạp theo bước, không thành 8 agent/8 lần gọi API.
- **Ba luồng:** Patch (nạp → phạm vi → nguồn → quyền → đề xuất → diff/duyệt →
  apply/export); Grounded (nguồn+vai trò → ingest code → facts trích dẫn →
  outline duyệt → spec nhóm 3–5 slide → render/QC → export; Quick + Guided;
  preset Audit/Incident, Architecture Review, Feasibility); Concept (mô tả →
  outline + [ASSUMPTION], phân biệt fact/estimate/forecast → dựng → chuyển
  Patch gắn tài liệu thật).
- **Export ZIP** qua BytesIO kèm manifest.json (hash nguồn, model, token, diff)
  + qa_report.md, tên file có ngày/version; không đưa tài liệu nội bộ vào ZIP
  mặc định.
- **SQLite** cho projects/sources/chunks/tasks/slides/versions/ai_runs/cache/
  artifacts nếu hợp lý (thay JSON rời). Hoãn sau MVP: marketplace, cộng tác,
  animation/SmartArt, batch edit nâng cao, nghiên cứu web tự động, nhiều worker.

## 15. DỊCH TÀI LIỆU (user 23:25 28/12/2026) — chế độ ngang hàng
- Luồng Translate: đưa PPTX vào, tự nhận diện ngôn ngữ nguồn (heuristic/code,
  cho chọn tay), chọn ngôn ngữ đích (VI/EN/ZH/JA/KO/FR/DE/ES... + nhập mã tùy
  ý), chọn phạm vi slide như Patch.
- Giữ nguyên bố cục/theme/ảnh/bảng/biểu đồ: chỉ thay text trong shape/bảng/
  ghi chú thuyết trình/nhãn biểu đồ nếu truy cập được qua python-pptx; giữ
  nguyên số liệu, đơn vị, mã thiết bị, tên riêng. Glossary thuật ngữ user sửa
  được (lưu theo project + toàn app) + danh sách không dịch, áp nhất quán.
- Tràn chữ sau dịch: tự co cỡ chữ trong giới hạn, nới hộp chữ nếu an toàn
  (không chồng shape kề), cảnh báo slide nguy cơ tràn trong QC + live view;
  không vỡ layout im lặng.
- Diff trước/sau từng slide, Accept/Reject, undo/version như Patch; xuất
  PPTX/ZIP qua BytesIO theo setting, tên file kèm mã ngôn ngữ đích.
- Token: trích text bằng code, gom theo slide/nhóm slide, không gửi ảnh/
  layout; cache bản dịch theo hash đoạn text + cặp ngôn ngữ + hash glossary;
  đếm/ước tính token như chế độ khác. Kiến trúc tái dùng cho DOCX/text nếu
  tiện, PPTX bắt buộc ưu tiên.
- QC mock VI→EN + EN→VI: giữ số/mã/tên riêng, glossary áp dụng, slide không
  chọn không đổi, cảnh báo tràn, xuất ZIP đúng, cache dịch hit không gọi API.

## 16. STYLE REFERENCE (user 23:27 28/12/2026) — bắt buộc
- Đầu vào mẫu: **ảnh** (1 hoặc nhiều ảnh chụp slide/mẫu thiết kế) **hoặc PPTX
  mẫu**, kèm prompt text nội dung/yêu cầu → AI tạo PPTX mới giống phong cách
  tham chiếu + đúng mô tả. Dùng ở tạo mới và áp phong cách cho deck có sẵn.
- Trích hệ thiết kế: bảng màu, màu nhấn, nền sáng/tối, font/gần đúng, cỡ chữ,
  lưới bố cục, mật độ, header/footer/số trang, bo góc/viền, kiểu bảng/biểu
  đồ/KPI. PPTX mẫu đọc theme/master/layout/màu/font bằng code. Ảnh mẫu trích
  palette bằng code (Pillow — thêm dependency tương thích 3.11, giấy phép
  HPND ghi README) + gửi ảnh cho model vision nếu provider/model hỗ trợ
  (Qwen 3.8 Flash vision ở nhiều provider; client hỗ trợ content dạng
  image_url base64 OpenAI-compatible); API không nhận ảnh → palette code +
  user xác nhận/chỉnh tay, báo rõ giới hạn, không giả vờ đã xem ảnh.
- Xem trước theme đã trích (màu/font/bố cục mẫu) duyệt/chỉnh trước khi tạo cả
  bộ; lưu theme/preset dùng lại; xuất/nhập theme.json.
- Mức giống chỉnh được: giống chặt / lấy cảm hứng / chỉ lấy màu. Không sao
  chép nguyên văn nội dung/logo mẫu trừ khi user yêu cầu và mẫu là của họ.
- Token: trích code trước; ảnh gửi một lần bước phân tích phong cách, cache
  theme theo hash ảnh/file; slide sau dùng theme.json gọn, không gửi lại ảnh.
- QC: mẫu PPTX + mẫu ảnh tự tạo, theme trích đúng màu chủ đạo/nền/nhấn, deck
  ra dùng đúng theme, prompt nội dung tôn trọng, cache theme hit.

## 17. SỬA SLIDE LINH HOẠT + CODE (user 23:32 28/12/2026)
- Chế độ Patch kết hợp đồng thời: deck cũ + **prompt tự do** + nhiều nguồn:
  ảnh, **file code** (.py/.js/.ts/.java/.c/.cpp/.cs/.html/.css/.json/.yaml/
  .toml/.sql/.sh/.md...), tài liệu, Excel/CSV, PPTX mẫu phong cách, text dán.
  Mỗi nguồn gắn vai trò (nội dung mới/code cần giải thích/mẫu phong cách/số
  liệu/quy định), bật/tắt theo slide.
- Ca chuẩn: slide cũ + đoạn code + prompt viết tài liệu hướng dẫn → đọc code,
  hiểu chức năng/tham số/luồng, viết slide hướng dẫn (mục đích, cách dùng, ví
  dụ, lưu ý), chèn **khối code** đẹp (mono, nền tương phản, giữ thụt lề, đoạn
  dài cắt có dấu tiếp nối hoặc chia slide; layout `code` trong thư viện),
  sơ đồ luồng (process) nếu prompt yêu cầu.
- Mẫu lệnh sửa sẵn bấm chọn rồi sửa: cập nhật số liệu, viết lại dễ hiểu, thêm
  slide hướng dẫn từ code, đổi phong cách theo ảnh mẫu, rút gọn, mở rộng chi
  tiết, sửa thuật ngữ theo glossary... + prompt tự do; lưu prompt preset.
- Thêm slide mới chèn vị trí chọn, xóa/gộp/tách slide theo prompt; phạm vi/
  mức sửa/khóa/diff như đã chốt.
- Token: code/text dài trích đoạn liên quan bằng code (tìm hàm/từ khóa prompt
  nhắc), ảnh phân tích một lần cache, chỉ gửi slide đích + nguồn liên quan.
- QC: deck cũ + .py + prompt doc hướng dẫn (nội dung đúng code, khối code giữ
  định dạng, slide không chọn không đổi); ảnh tham chiếu + prompt đổi phong cách.

## 18. PHẢN HỒI UI (user 23:33 28/12/2026) — gọn, thoáng, ít chữ
- Demo đầu hơi rối, nhiều text. Bố cục gọn/thoáng: **một việc chính một màn
  hình**, giảm chữ phụ/giải thích dài, chi tiết nâng cao thu vào panel/mục mở
  rộng (collapsible), nhãn ngắn, khoảng trắng thở, phân cấp bằng kích thước/
  độ đậm thay vì thêm chữ. Mật độ cao chỉ ở bảng số liệu/slide list, không
  phủ kín mọi panel.
- Icon: đơn giản, **đơn sắc, nét mảnh nhất quán** (một bộ, stroke ~1.5px, cùng
  lưới 24px), không màu mè, không emoji.
- Font UI công nghệ: **Inter hoặc IBM Plex Sans** giao diện + **JetBrains Mono
  hoặc IBM Plex Mono** số liệu/mã/token; đóng gói font (giấy phép OFL ghi
  README) hoặc fallback hệ thống rõ ràng; hỗ trợ tiếng Việt đầy đủ (kiểm tra
  dấu). Font PPTX mặc định tương ứng/fallback an toàn máy công ty.

## 19. PROMPT TỰ DO MỌI TÍNH NĂNG (user chốt 23:33 28/12/2026)
- **Mọi tính năng đều có ô prompt tự do tùy chọn**: sửa slide, tạo từ file,
  tạo từ mô tả, dịch, áp phong cách mẫu, QC... Ô prompt hiện rõ ở khu vực
  chính (vd dưới slide như demo v2), không giấu trong cài đặt nâng cao.
- Không nhập → chạy mặc định/cài đặt, không bắt buộc, không hỏi lại. Có nhập
  → AI dùng làm chỉ đạo ưu tiên trong giới hạn khóa/phạm vi đã chọn; hiện lại
  prompt đã dùng trong nhật ký chạy + manifest.json xuất kèm.
- Tham chiếu thị giác demo v2 parent đã gửi user:
  `~/workspace/industrial-report-studio-demo/ui-demo-desktop-v2.png`
  (icon đơn sắc nét mảnh, ít chữ, Inter + JetBrains Mono, prompt dưới slide).
  Không chép ảnh demo vào repo public trừ khi cần cho README và đã rà soát.

## 20. QUẢN LÝ SKILL .md + ĐÓNG BĂNG TÍNH NĂNG (user chốt 23:35 28/12/2026)
- **Tính năng đã đủ, không thêm ngoài spec đã giao**; tập trung skill + quy
  trình thiết kế chất lượng.
- Settings → Skill: import .md (kéo thả/chọn, nhiều file) chuẩn Agent Skills:
  YAML frontmatter `name` + `description` (+ license/compatibility/metadata),
  thân Markdown chỉ dẫn. Không frontmatter vẫn nhận, tự suy tên/mô tả, sửa được.
- Danh sách: bật/tắt, sửa trong app, nhân bản, xóa, xuất .md, xem áp dụng chế
  độ/bước nào, thứ tự ưu tiên, kiểm lỗi định dạng, cảnh báo skill quá dài.
- Progressive disclosure: chỉ nạp name+description để chọn, thân chỉ nạp khi
  bước dùng; hiện ước tính token từng skill.
- Skill tích hợp sẵn là .md trong `skills/` cùng cơ chế; skill user nạp lưu
  thư mục dữ liệu người dùng ngoài repo, không ghi đè khi cập nhật app.
- An toàn: skill chỉ là chỉ dẫn AI, **không tự chạy code/script trong skill**;
  hiện nguồn tích hợp sẵn/user nạp.
- QC: import chuẩn/không frontmatter/lỗi định dạng, bật/tắt đúng bước,
  xuất→import vòng tròn khớp nội dung.

## 21. BÙ MODEL YẾU BẰNG SKILL/QUY TRÌNH (user 23:42 28/12/2026) — nghiệm thu trung tâm
Qwen 3.8 Flash yếu hơn Muse/GPT/Gemini; hệ thống phải để model yếu vẫn ra
slide đẹp:
- Model không tự do tọa độ/màu/font: chỉ chọn archetype + điền slot schema
  chặt; renderer + design system tất định (lưới, thang chữ/khoảng cách, bảng
  màu, quy tắc bảng/biểu đồ) quyết định vẻ đẹp.
- Skill kiểu sách nấu ăn: quy tắc cứng đo được (giới hạn ký tự slot, KPI tối
  đa, dòng bảng tối đa, ma trận chọn biểu đồ, mật độ theo loại slide), ví dụ
  tốt/xấu few-shot từng archetype, anti-pattern cấm, checklist tự kiểm JSON.
- Bước nhỏ một việc/lượt gọi; JSON schema validate bằng code, sai trả lỗi cụ
  thể sửa tối đa 1–2 vòng, không vòng lặp đốt token.
- Critic riêng bằng Qwen rubric chấm điểm (kết luận, số khớp nguồn, tràn chữ,
  cân đối, nhất quán theme) chỉ sửa slide điểm thấp; QC code 0 token trước.
- Temperature thấp bước cấu trúc/dịch/số liệu; prompt ngắn tiền tố cố định
  cache; chỉ nạp skill bước đang chạy.
- Golden samples trong repo QC hồi quy renderer/theme; test ca khó số liệu
  nhiều/text dài/code dài/dịch tràn chữ.
- Ghi triết lý này trong RESEARCH.md + README.

## 22. CÂN BẰNG SÁNG TẠO (user 23:43 28/12/2026) — guardrail là khung, không phải lồng
- Không fix cứng bảo thủ: model được đề xuất biến thể bố cục/phong cách mới
  trong hệ thiết kế (variant của archetype, tổ hợp slot hợp lệ, nhấn thị giác
  khác nhau theo nội dung); renderer validate biến thể (lưới/tràn/tương phản)
  rồi mới áp, biến thể đẹp lưu thành archetype/theme dùng tiếp.
- Prompt tự do của user thắng mặc định; mức sáng tạo chỉnh được
  **Chặt chẽ / Cân bằng / Sáng tạo** (đổi temperature, độ tự do variant, số
  phương án đề xuất) theo project/lượt chạy.
- Tiêu chí **ngon – bổ – rẻ**: chất lượng thiết kế/nội dung cao, tính năng đủ
  dùng linh hoạt, token ít nhất có thể (code trước, cache, nạp skill/nguồn
  liên quan, patch từng phần, vòng sửa có trần). Bù model yếu bằng khung an
  toàn + validate, không biến app thành khuôn cứng nhàm chán.

## 23. REQUIREMENTS ĐẦY ĐỦ (user 23:47 28/12/2026)
- `requirements.txt` khớp mọi import thật (kể cả dịch/style reference/skill
  import/ảnh — vd Pillow, PyYAML nếu dùng), ghim bản chạy Python 3.11.
  Tách `requirements-dev.txt` (pytest, pyinstaller) nếu hợp lý; README ghi rõ
  lệnh cài từng file, venv, kiểm tra nhanh sau cài, lỗi thường gặp.
- QC venv sạch: tạo venv mới cài từ requirements (+dev) rồi chạy test + import
  app; ghi kết quả. Không để import nào chỉ chạy nhờ thư viện cài sẵn ngoài list.
