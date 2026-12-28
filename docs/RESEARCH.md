# Nghiên cứu nền — Industrial Report Studio

## PPT Master (hugohe3/ppt-master)
- Repo: https://github.com/hugohe3/ppt-master — skill cho AI agent + script
  Python, giấy phép MIT (theo trang giới thiệu skill). Quy trình: nguồn
  (PDF/DOCX/URL/Markdown/chủ đề) → chọn route → **design spec xác nhận trước**
  → AI viết từng trang dạng SVG ràng buộc → script hậu xử lý biên dịch SVG
  thành DrawingML → PPTX gồm shape/text/chart/bảng **native chỉnh sửa được**,
  kèm speaker notes; có route tạo template và sửa PPTX native.
- Bài học áp dụng (tự viết lại, không chép code/skill): tách bước dàn ý/design
  spec khỏi bước dựng slide; slide plan có cấu trúc rõ trước khi xuất file;
  đầu ra native editable thay vì ảnh chụp; speaker notes là một pha riêng;
  QC kiểm tra trước bàn giao.
- Khác biệt có chủ đích: app này dùng python-pptx dựng trực tiếp shape/table/
  chart native từ slide plan JSON (đơn giản, ổn định khi clone về công ty,
  không cần pipeline SVG→DrawingML đầy đủ của PPT Master).

## python-pptx
- Thư viện Python (MIT) tạo/sửa .pptx: slide 16:9, shape, text frame, bảng,
  biểu đồ native có dữ liệu nhúng (cột/đường/tròn...), speaker notes.
  Đủ cho báo cáo công nghiệp nhiều bảng/KPI/biểu đồ và vẫn sửa tay được
  trong PowerPoint/WPS/LibreOffice.

## Qwen qua API OpenAI-compatible
- Alibaba Cloud Model Studio (DashScope/Bailian) cung cấp endpoint tương thích
  OpenAI: chỉ đổi API key + Base URL + tên model so với code OpenAI.
  Ví dụ Base URL Beijing: `https://dashscope.aliyuncs.com/compatible-mode/v1`
  (còn domain theo workspace/region; key gắn region, dùng sai region bị 401).
  Gọi `POST {base}/chat/completions`, liệt kê model `GET {base}/models`.
- Model user dùng: Qwen 3.8 Flash → model id mặc định gợi ý `qwen3.8-flash`,
  app cho tải danh sách model + nhập tay để đổi khi nhà cung cấp đổi tên.
- Lưu ý tương thích: một số provider Qwen mới đòi `max_completion_tokens`
  thay `max_tokens`; client tự thử lại với tên trường mới khi bị từ chối.
- Tài liệu: https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope

## Vì sao Python, không C#
- Hệ sinh thái PPTX/dữ liệu/tài liệu (python-pptx, openpyxl, python-docx, pypdf)
  và quy trình skill kiểu PPT Master đều là Python; xử lý csv/xlsx/docx/pdf
  ngắn gọn; FastAPI chạy local nhẹ; clone về công ty tạo venv là chạy,
  đóng gói .exe bằng PyInstaller khi cần. C# mạnh cho desktop Windows nhưng
  dựng PPTX native + pipeline AI/data sẽ dài hơn và khó mượn quy trình skill.

## UI/UX công nghiệp không "vibe AI" — ISA-101 High-Performance HMI
- Chuẩn ISA-101.01 (HMI cho hệ tự động hóa quá trình) và triết lý
  High-Performance HMI: nền xám trung tính (không đen tuyền, không trắng gắt)
  để giảm mỏi mắt ca dài; trạng thái bình thường vẽ trung tính/xám, **màu bão
  hòa chỉ dành cho bất thường/cảnh báo** theo mức ưu tiên; phân cấp thông tin
  tổng quan → chi tiết; không trang trí, không hiệu ứng thừa; trạng thái không
  chỉ dựa vào màu (kèm chữ/hình/vị trí) để người mù màu vẫn đọc được.
  Nguồn: https://hmilibrary.com/standards/isa-101 ,
  https://www.currycontrols.com/controls/scada-hmi/hmi-design/high-performance-hmi/ ,
  https://zentaengineering.com/automation-robotics/hmi-design-best-practices/
- Kết luận áp dụng cho app + PPTX: xám thép đậm phân lớp panel bằng độ sáng +
  viền mảnh, một màu nhấn cam an toàn dùng tiết chế cho hành động chính/
  lựa chọn, đỏ/vàng/xanh chỉ cho RAG, font mono cho số liệu/mã, mật độ cao
  kiểu công cụ vận hành, thanh trạng thái, phím tắt, light/dark. Cấm gradient
  tím/xanh, glow, icon robot/sparkle và ngôn ngữ marketing — đây là dấu hiệu
  "vibe AI" user yêu cầu tránh. (Nghiên cứu web ngoài; không hỏi GPT/Gemini
  lượt này vì subagent không có live browser — parent có thể cross-check sau,
  quyết định UI đã đủ căn cứ từ ISA-101.)

## Môi trường công ty
- Python 3.11 + python-pptx 1.0.2 là chuẩn tại công ty user; ghim cứng
  python-pptx, requires-python >=3.11, tránh cú pháp 3.12+. Máy triển khai
  hiện chỉ có Python 3.12 nên test chạy trên 3.12 + rà soát tương thích 3.11;
  cần user chạy thử trên máy công ty 3.11 để xác nhận cuối.

## Project tham khảo thiết kế/agent (học ý tưởng, không chép code)
- **Presenton** (presenton/presenton, Apache-2.0): layout là component + schema,
  AI điền nội dung theo schema; preview chọn template; BYOK nhiều provider
  OpenAI-compatible; tạo từ prompt/tài liệu/PPTX mẫu; xuất PPTX editable.
  Áp dụng: slide plan schema chặt, thư viện layout/theme chọn bằng preview,
  ba cách tạo/sửa. https://github.com/presenton/presenton
- **PPTAgent** (icip-cas/PPTAgent, MIT): pipeline plan → implement → reflect,
  tự rà soát bản dựng rồi sửa; template + freeform. Áp dụng: dàn ý duyệt trước,
  bước QC/reflection, diff trước/sau. https://github.com/icip-cas/PPTAgent
- **PPT Master**: design spec xác nhận trước, native editable, speaker notes
  pha riêng (đã ghi trên). Anthropic PPTX skill / MiniMax style recipes /
  frontend-slides: ý tưởng chọn style bằng preview trực quan, recipe theme
  nhất quán — chỉ học quy trình, kiểm giấy phép trước khi dùng tài nguyên.
- **Nova**: chưa xác định chính xác project user nhắc; không bịa — chờ user/
  parent làm rõ nếu cần, không chặn triển khai.
- Guide GPT/Gemini cho ba cách làm báo cáo: parent đang hỏi, sẽ bổ sung phần
  lấy từ mỗi nguồn vào đây khi nhận.

## Kiến trúc desktop PySide6/QML
- Qt Quick/QML cho chuyển động mượt + giao diện hiện đại, Python giữ toàn bộ
  logic/core test độc lập; worker thread tránh đơ UI; PyInstaller đóng .exe.
  Đổi từ web local theo lệnh user 23:20 — core/skill/test tái dùng, bỏ lớp web.

## Guide ChatGPT + Gemini (parent hỏi 23:21–23:24 28/12/2026)
- ChatGPT: https://chatgpt.com/c/6b328ca0-fb7c-83ec-8f3b-b52770220c42
- Gemini: https://gemini.google.com/app/1609ad0b4011d4d6
- Điểm trùng cả hai, đã đưa vào SPEC mục 14: một engine patch có phạm vi +
  bản gốc immutable; Slide IR JSON có version/id ổn định/citations, renderer
  Python duy nhất, agent chọn archetype+slot không viết tọa độ/XML; Source
  Registry hash/vai trò/ưu tiên/trích dẫn truy ngược; quyền sửa 4 mức + khóa
  đối tượng + diff Accept/Reject từng slide; QC hình học bằng code trước, AI
  sửa slide fail tối đa 1–2 vòng; ngưỡng token theo kích thước nguồn, cache
  3 tầng, max_tokens theo artifact, model routing rẻ/chính; theme.json tách
  layout, grid 12 cột, 8–10 archetype công nghiệp; skill module theo bước một
  orchestrator; ba luồng Patch/Grounded/Concept; ZIP kèm manifest+qa_report;
  SQLite; hoãn marketplace/cộng tác/animation/batch nâng cao sau MVP.

## Triết lý bù model yếu (user 23:42 28/12/2026)
Model đích Qwen 3.8 Flash yếu hơn Muse/GPT/Gemini, nên vẻ đẹp không phó mặc
model: model chỉ chọn archetype + điền slot schema chặt, renderer/design
system tất định quyết định bố cục/màu/chữ; skill viết như sách nấu ăn với
giới hạn đo được, few-shot tốt/xấu, anti-pattern, checklist; bước nhỏ validate
JSON bằng code sửa tối đa 1–2 vòng; QC code 0 token trước critic Qwen chấm
rubric chỉ sửa slide điểm thấp; temperature thấp cho cấu trúc/dịch/số liệu;
golden samples hồi quy renderer/theme.
