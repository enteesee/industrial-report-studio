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

---

## Redesign Desktop 2026 — Nghiên cứu UI, Root Cause & Nguồn đã đọc (29/12/2026)

### 1. Phân tích nguyên nhân gốc (Root Cause) bản cũ
1. **Không đóng gói font trong repo:** máy đích thiếu Inter/JetBrains Mono rơi về
   DejaVu Sans / DejaVu Sans Mono nên chữ thiếu tinh tế, khoảng cách số lệch.
2. **Dùng control Qt mặc định:** `ComboBox`, `CheckBox`, `ScrollBar` mặc định có
   mũi tên thô, popup cũ kiểu 2020, thiếu trạng thái hover/pressed/focus mượt.
3. **Bề mặt phẳng & thiếu phân tầng sáng:** lạm dụng viền cứng đồng đều mọi chỗ
   thay vì phân lớp `bg → surface → surfaceRaised` bằng chênh sáng tinh tế.
4. **Khoảng trống chết & mất cân đối bố cục:** cột phải rỗng nửa dưới; slide
   preview letterbox lớn; bảng `risk-action` / `table` ít hàng bị kéo giãn dọc
   tạo hàng cao rỗng.
5. **Thẻ KPI & Slide mẫu mỏng thông tin:** KPI chỉ có số + delta thiếu mục tiêu,
   sparkline, mức bám ngưỡng, nguyên nhân; biểu đồ thiếu annotation & nhãn trực
   tiếp; skill chỉ 34–84 dòng thiếu tiêu chuẩn mật độ và rubric đo được.
6. **Lỗi tương phản Light Mode & trạng thái tương tác (QC lượt 1→2):** nút/mục
   đang chọn hoặc màu cam/vàng RAG trên nền sáng rơi xuống dưới ngưỡng WCAG AA
   4.5:1 (ví dụ `#FFFFFF` trên `#D95D14` chỉ 3.80:1, `#CA8A04` trên `#FEF9E7`
   chỉ 2.79:1, chữ disabled dùng `opacity: 0.5` làm giảm tương phản xuống ~2:1).

### 2. Nguồn tài liệu đã đọc & tham chiếu kỹ thuật
- **Linear & Raycast Design System / Design Tokens (Desktop Utility 2026):**
  - Nguồn tham chiếu: https://linear.app/method , https://linear.style ,
    https://www.raycast.com/blog , nguyên lý phân lớp bề mặt (surface elevation),
    hệ lưới spacing bội 4/8px, bo góc nhất quán 6/8/10/12px, typography Inter
    400/500/600 với heading tracking âm nhẹ, một màu nhấn tiết chế, motion ngắn
    120–180ms ease-out, hover/pressed/selected/focus rõ ràng.
- **Qt Quick / PySide6 Custom Controls & Styling:**
  - Nguồn tham chiếu: https://doc.qt.io/qt-6/qtquickcontrols-customize.html ,
    https://doc.qt.io/qt-6/qtquick-visualcanvas-topic.html ,
    https://doc.qt.io/qt-6/qquickimageprovider.html — xây dựng `DesignTokens`
    singleton, custom component từ `Item`/`Rectangle`/`MouseArea`/`Popup` thay
    hoàn toàn control mặc định, `QQuickImageProvider` kết hợp `QSvgRenderer`
    render icon SVG đơn sắc nét ở mọi mức HiDPI, và chiến lược đổ bóng nhẹ bằng
    lớp `Rectangle` alpha tương thích 100% cả software renderer offscreen.
- **Typography nguồn mở đóng gói kèm giấy phép (SIL OFL 1.1):**
  - **Inter** (Rasmus Andersson — SIL Open Font License 1.1):
    https://rsms.me/inter/ · https://github.com/rsms/inter — đóng gói 4 weight
    (`Regular`, `Medium`, `SemiBold`, `Bold`) đủ dấu tiếng Việt tại
    `app/ui/assets/fonts/` kèm `OFL-Inter.txt`.
  - **JetBrains Mono** (JetBrains — SIL Open Font License 1.1):
    https://www.jetbrains.com/lp/mono/ · https://github.com/JetBrains/JetBrainsMono
    — đóng gói 4 weight cho số liệu, bảng, mã PLC, token meter kèm
    `OFL-JetBrainsMono.txt`.
- **Bộ biểu tượng đơn sắc Lucide (ISC License):**
  - Nguồn: https://lucide.dev · https://github.com/lucide-icons/lucide (ISC
    License, kế thừa Feather Icons MIT) — đóng gói 38+ file SVG nét mảnh 1.75px
    tại `app/ui/assets/icons/` kèm `LICENSE-Lucide.txt`, thay toàn bộ ký tự/glyph
    chữ thô trong giao diện.
- **Data Storytelling & Thiết kế KPI / Biểu đồ / Bảng điều hành:**
  - Nguồn tham chiếu: Cole Nussbaumer Knaflic (*Storytelling with Data*,
    https://www.storytellingwithdata.com/blog ), Stephen Few (*Information
    Dashboard Design* — bullet graph, sparkline, bảng mật độ cao,
    https://www.perceptualedge.com/ ), nguyên tắc Kim tự tháp (Action Title nêu
    kết luận định lượng trước, chứng cứ theo sau) kết hợp ISA-101 High-Performance
    HMI (màu bão hòa chỉ dùng cho ngoại lệ/RAG).
- **Chuẩn tương phản WCAG 2.1 AA (W3C):**
  - Nguồn: https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html
    (SC 1.4.3: chữ thường ≥ 4.5:1, chữ lớn ≥ 3.0:1) và
    https://www.w3.org/WAI/WCAG21/Understanding/non-text-contrast.html
    (SC 1.4.11: focus ring, viền chọn & thành phần UI ≥ 3.0:1).

### 3. Phân biệt ý đã áp dụng vs chưa áp dụng (+ lý do)

| Nhóm | Ý tưởng / Kỹ thuật | Trạng thái | Lý do / Ghi chú triển khai |
|---|---|---|---|
| Design Tokens | Singleton `DesignTokens.qml` (spacing 4/8, radius 6/8/10/12, type scale, motion 90–180ms) + bảng màu `UI_PALETTES` tách riêng token trạng thái (`selected*`, `disabled*`, `accentFg`, `focusRing`, `danger*`, `success*`) | **Đã áp dụng** | Đảm bảo nhất quán toàn app và kiểm định WCAG AA tự động bằng pytest cho mọi cặp màu sáng/tối. |
| Font & Icon | Đóng gói Inter + JetBrains Mono (SIL OFL 1.1) + 38 SVG Lucide (ISC), nạp qua `QFontDatabase` + `FontLoader` + `LucideIconProvider`, đóng gói kèm trong PyInstaller spec | **Đã áp dụng** | Loại bỏ hoàn toàn lỗi fallback DejaVu Sans trên máy công ty không cài font ngoài. |
| Custom Controls | Thay hoàn toàn ComboBox, Switch, Button, Chip, Segmented, TextField, ScrollBar bằng component QML riêng kèm hover/pressed/selected/disabled/focus ring | **Đã áp dụng** | Loại bỏ giao diện Qt cũ; đạt WCAG AA ở cả hai chế độ sáng/tối và kiểm chứng bằng ảnh cận cảnh. |
| Data Storytelling | Action Title, KPI card giàu ngữ cảnh (giá trị + delta + mục tiêu + sparkline + thanh bám ngưỡng + nguyên nhân), biểu đồ có annotation + đường mục tiêu + nhãn trực tiếp + insight rail, bảng/risk-action mật độ chặt có dải tóm tắt RAG + thẻ kiểm soát CAPA | **Đã áp dụng** | Đồng nhất mật độ giữa `SlidePreview.qml` và `app/pptx_export.py` (native editable shapes/charts/tables). |
| Agent Skills | Viết lại 5 skill `.md` sâu 150–300 dòng/skill theo progressive disclosure (lõi gọn + chi tiết từng bước, ví dụ tốt/xấu, rubric QC đo được) | **Đã áp dụng** | Giúp model yếu (Qwen 3.8 Flash) tạo slide giàu ngữ cảnh mà vẫn tiết kiệm token. |
| Hiệu ứng GPU nặng (`MultiEffect` / Backdrop Blur / Glassmorphism) | Làm mờ nền kiểu acrylic/glass phía sau popup/panel | **Chưa áp dụng** | Tắt có chủ đích để giữ tốc độ mượt và tương thích 100% khi chạy offscreen (`QT_QUICK_BACKEND=software`) hoặc máy tính xưởng/VDI không có GPU rời; thay bằng đổ bóng mềm phân lớp nhẹ. |
| Command Palette (`Ctrl+K`) kiểu Raycast | Hộp tìm lệnh toàn cục dạng modal overlay | **Chưa áp dụng (Hoãn)** | Prompt Bar trung tâm + thanh công cụ gọn + phím tắt `Ctrl+S/Z/Y/Enter` đã phủ 100% luồng chính; thêm `Ctrl+K` lúc này gây dư thừa UI so với quy mô tính năng. |
| Nhúng font TTF trực tiếp vào file `.pptx` | Font embedding trong OOXML để máy không cài Inter vẫn giữ đúng hình chữ | **Chưa áp dụng (Hoãn)** | `python-pptx 1.0.2` chưa hỗ trợ native font subset embedding và tăng dung lượng file; hiện gán `Inter` / `JetBrains Mono` chuẩn trong XML và giữ dự phòng bố cục co chữ an toàn khi PowerPoint fallback sang Calibri/Segoe UI. |
| Slide Animation / Transition phức tạp trong PPTX | Hiệu ứng bay chữ/biểu đồ trong PowerPoint | **Chưa áp dụng** | Báo cáo công nghiệp ưu tiên đọc nhanh, in PDF và họp phòng điều hành; animation gây rối và nằm ngoài phạm vi MVP. |

### 4. Guide GPT / Gemini đợt Redesign 2026 *(đã áp dụng 29/12/2026)*
- Guide gốc: ChatGPT https://chatgpt.com/c/6b32d40b-b8e0-83ec-8190-a45d424845c0 ; Gemini https://gemini.google.com/app/9a4645aee49161e4 .
- **Truy cập trực tiếp:** không đọc được từ môi trường này (ChatGPT không trích được text, Gemini đòi đăng nhập) — ghi rõ, không bịa nội dung guide. Đã áp dụng bản tổng hợp guide parent chuyển + đọc nguồn chính thức tương đương:
  - Qt Quick Controls customization: https://doc.qt.io/qt-6.8/qtquickcontrols-customize.html (custom control thay implementation mặc định, style riêng + qmldir).
  - Qt Quick Controls styles: https://doc.qt.io/qt-6.8/qtquickcontrols-styles.html (Basic nhẹ nhất, FluentWinUI3 cho Windows 11).
  - Fluent 2 tokens (spacing lưới 4, motion duration 100/150/200ms, respect reduced-motion): fluent2.microsoft.design/design-tokens.
  - Be Vietnam Pro: SIL OFL 1.1, thiết kế cho tiếng Việt (dấu chồng), github.com/bettergui/BeVietnamPro — đã tải 4 weight từ google/fonts kèm OFL-BeVietnamPro.txt, nạp ưu tiên trước Inter.
  - Lucide ISC, stroke 1.75 (đã có từ redesign lượt 1); WCAG contrast >=4.5:1 (test tự động đã có).
- **Đã áp dụng:** Be Vietnam Pro ưu tiên UI+slide/PPTX; số KPI hero chuyển mono→sans hết giãn "79 . 4" (preview + PPTX); motion tokens hover 120/press 100/dropdown 170/dialog 200ms + reduce-motion (`IRS_REDUCE_MOTION=1`); radius thêm 14/16; `assumption_tag` chuẩn hóa trong Slide IR + QC chặn None/NaN/null dạng chữ và citation giả định thiếu thẻ; skill bổ sung pp vs %, Fact/Interpretation/Recommendation, cấm bịa số (null+assumption_tag), cấm CSS/XML/tọa độ thô, patch-only ops, >=90% trung tính, token dùng chung UI+PPTX, ngân sách ký tự cứng, cổng app>=85/slide>=90, checklist empty/error/running; screenshot QA thêm 1366x768 + 1920x1080 sáng/tối.
- **Chưa áp dụng + lý do:** IBM Plex Mono thay JetBrains Mono (JetBrains đã đóng gói + đủ dấu, đổi không thêm giá trị); design system 5 lớp tách file riêng (token singleton hiện tại đủ gọn, tránh phình scope); lộ trình 18-30 ngày của guide (user chốt gọn, ngon bổ rẻ); FluentWinUI3 style (custom control hiện tại đã đạt, đổi style rủi ro lệch sáng/tối).

---

## Redesign Bộ 6 Theme Hệ Thiết Kế — Phân tích Mẫu PPT Master (29/12/2026)

### Nguồn tham khảo (chỉ học nguyên tắc, không chép code/tài nguyên/ảnh mẫu)
- **PPT Master**: https://github.com/hugohe3/ppt-master (MIT)
- **PPT Master Examples**: https://github.com/hugohe3/ppt-master-examples
- **Thư viện trưng bày mẫu (Gallery)**: https://hugohe3.github.io/ppt-master-examples

### 5 Nguyên tắc cốt lõi tạo nên đẳng cấp thị giác
1. **Mỗi deck mang một ngôn ngữ thị giác trọn vẹn (không chỉ đổi bảng màu):**
   - *Editorial Magazine*: giấy ấm, lưới tạp chí typographic điềm tĩnh, tiêu đề serif/sans cỡ lớn, đường kẻ mảnh, cột bất đối xứng.
   - *Data Journalism* (kiểu Bloomberg/FT): nền mực đậm, biểu đồ dẫn dắt câu chuyện, nhãn dữ liệu trực tiếp, accent vàng/cyan tiết chế, mật độ số liệu cao.
   - *Swiss Grid* (International Typographic Style): lưới module nghiêm khắc, trắng/đen + đúng 1 màu nhấn đỏ/cam, chữ grotesk đậm, khối màu phẳng không bo góc, số chương khổng lồ.
   - *Glassmorphism*: lớp kính mờ chồng lớp tạo chiều sâu trên nền gradient sâu tiết chế (tránh tím AI đại trà), bo góc lớn, bóng mềm và viền sáng mảnh.
   - *Memphis / Risograph Duotone*: hai tông màu in ấn tương phản mạnh, hình học lớn (khối băng, hình bán nguyệt/góc cắt), bìa poster ấn tượng, bảng zebra đậm.
2. **Bìa & chuyển phần full-bleed có lực, phân cấp chữ cực mạnh, ít chữ đóng khung:**
   - Số hero và tiêu đề chương cỡ rất lớn; tỷ lệ văn bản đóng khung hộp kín giữ rất thấp (0–3% diện tích chữ) thay vì bọc mọi dòng chữ vào card bo góc đều nhau; sử dụng khoảng trắng chủ đích và đường kẻ mảnh tạo nhịp thở.
3. **Biểu đồ & bảng native dẫn dữ liệu trực tiếp:**
   - Nhãn giá trị trực tiếp trên cột/điểm, đường chuẩn mục tiêu có tag, annotation chỉ thẳng điểm bất thường; bảng dùng header đậm + sọc zebra có tiết chế + nhấn rõ hàng nguy cơ.
4. **Hệ hình khối trang trí có cấu trúc:**
   - Dùng hình học bản sắc (đường kẻ mảnh Editorial, lưới tọa độ & góc ngắm Blueprint, khối phẳng & số khổng lồ Swiss, lớp bán trong suốt Glass, khối hình học in ấn Duotone, vạch ticker Data Journalism) thay cho mô-típ card bo góc lặp lại nhàm chán.
5. **Nhịp điệu deck có cao trào:**
   - Bìa ấn tượng → Mục lục / Chuyển phần số lớn → Nội dung phân tích dày dữ liệu (KPI / Biểu đồ / Bảng / Quy trình) → Kết luận & Quyết định khối lớn; tránh hai slide kế tiếp giống hệt khung hình.

### Áp dụng thành 6 Theme Hệ Thiết Kế Mới trong Industrial Report Studio
Bỏ toàn bộ 6 theme cơ bản cũ (`executive-light`, `industrial-steel`, `corporate-navy`, `safety-amber-light`, `minimal-white`, `presentation-dark` — giữ alias tự động map sang theme mới gần nhất để project cũ không vỡ) và dựng 6 hệ thiết kế riêng biệt cả trên **PPTX Native Renderer (`app/pptx_export.py`)** lẫn **QML Live Preview (`app/ui/qml/SlidePreview.qml`)**:
1. **`editorial-executive` — Editorial Điều Hành** *(mặc định)*: giấy ấm, lưới tạp chí, tiêu đề serif/sans lớn (`Noto Serif` + `Be Vietnam Pro`), đường kẻ mảnh, số hero, cột bất đối xứng.
2. **`data-journalism-dark` — Data Journalism Tối**: nền mực đậm, biểu đồ dẫn dắt, nhãn trực tiếp, accent vàng hổ phách + cyan tiết chế, mật độ số liệu cao.
3. **`swiss-industrial` — Swiss Công Nghiệp**: lưới module nghiêm, trắng/đen + 1 accent đỏ tín hiệu, khối phẳng không bo góc (`radius: 0`), số phần khổng lồ.
4. **`technical-blueprint` — Blueprint Kỹ Thuật**: nền xanh bản vẽ CAD, lưới grid mảnh, dấu ngắm góc & đường đo kích thước, font mono cho mã số và chỉ số kỹ thuật.
5. **`modern-glass` — Glass Hiện Đại**: nền xanh vịnh sâu gradient tiết chế (không tím AI), các lớp kính bán trong suốt (PPTX native dùng `a:alpha` trong OOXML), bo góc lớn (`14px`), bóng mềm.
6. **`duotone-manufacturing` — Duotone Sản Xuất**: giấy kem in ấn + cặp màu xanh dầu đậm & cam công nghiệp, hình học poster lớn, bảng zebra đậm nhấn hàng nguy cơ.

## Cải tiến Skill 2026.2 — bộ máy quyết định (29/12/2026)
- PPT Master: design spec/khóa ràng buộc trước khi dựng, tác giả từng trang, đầu ra native editable, kiểm chứng trước bàn giao; học nguyên tắc, không chép skill/code. Nguồn: https://github.com/hugohe3/ppt-master
- Báo cáo kỹ thuật: kết luận phải truy ngược tới bằng chứng, điều kiện đo, cấu hình, đơn vị/dung sai và giới hạn áp dụng; phân biệt dữ liệu gốc/tính toán/quan sát/suy luận/khuyến nghị. Tham chiếu tinh thần NASA technical reporting: https://llis.nasa.gov/lesson/1406
- Trực quan hóa: tối đa hóa data-ink, bỏ chartjunk, nhãn trực tiếp, small multiples cùng thang đo, so sánh với đường cơ sở/mục tiêu. Tham chiếu nguyên tắc Tufte qua bản tóm tắt công khai: https://github.com/sandbornm/agent-kit/blob/HEAD/tufte-data-viz/SKILL.md
- Agent Skills: progressive disclosure, thân skill gọn dưới ngưỡng cảnh báo 3.600 token, ví dụ tốt/xấu và checklist đo được để bù model yếu mà không phình token. Tham chiếu: https://github.com/brodyautomates/founders-kit/blob/HEAD/operating-system-skills/skills/os-optimizer/references/progressive-disclosure.md
- Áp dụng: cả 5 skill thêm “Bộ máy quyết định 2026.2” (chọn mạch theo việc, đo đúng, viết để kiểm chứng, thiết kế hệ thống thị giác đa lĩnh vực, QC truy ngược), nén phần trùng lặp để mọi skill vẫn dưới ngưỡng token. Kiểm chứng mô phỏng tất định trong `tests/test_skill_quality_2026_2.py`; chưa đo trực tiếp Qwen/gateway nội bộ.

## Bù model yếu — tư vấn Gemini 29/12/2026
- Nguồn: https://gemini.google.com/app/a386b030ab570303 (user chia sẻ). Ý chính: biến model thành bộ điền slot bị ràng buộc cứng, Python QC/scoring; giới hạn archetype/density/accent_role + chống lặp archetype; kiểm tra tất định content/layout; schema + evidence ID dữ kiện nguyên tử F01...; gộp pipeline 5 xuống 3 lượt gọi; few-shot xấu→tốt ngắn; scorecard luật tất định chiếm trọng số chính; viết lại dạng JSON Patch chỉ field lỗi, tối đa 1 vòng.
- Áp dụng phần hợp lý: `app/weak_model.py` (slot enum, evidence F01.., chấm từng slide, patch 1 vòng, chỉ nhận ứng viên cải thiện thật), chế độ Cân bằng còn 3 lượt gọi (planner gộp analyst, writer, designer; QA tất định + tự phản biện). Chế độ Chất lượng giữ đủ 5 bước. Kiểm chứng mô phỏng model yếu trong `tests/test_weak_model_critique.py`; chưa đo Qwen/gateway thật, deck mẫu của Muse không phải bằng chứng chất lượng Qwen.

## Constrained Editorial Pipeline — tư vấn ChatGPT 29/12/2026
- Nguồn: https://chatgpt.com/c/6b33a10e-2a48-83ec-9745-4765eeb6bb71 (user chia sẻ; thử mở trực tiếp từ VM 29/12/2026 không trích được nội dung, nên áp dụng bản tóm tắt user/parent gửi, chưa đọc được nguồn GPT dẫn trong đó).
- Áp dụng: Evidence Store + Claim-Evidence Graph (`extract_atomic_facts` F01.., `build_claim_evidence_graph`, phân loại fact/observation/insight/hypothesis/recommendation, claim có số không evidence bị liệt unsupported), Headline-first Writer + thesis xuyên suốt ở planner, Layout Catalog qua slot archetype/density/accent_role (designer chỉ chọn intent ngữ nghĩa, app lo hình học), Deterministic QC rubric 100 điểm Python tính + mã lỗi E_* cho critique, targeted JSON Patch tối đa 1 vòng, context theo nhiệm vụ (một slide/lượt sửa), benchmark 24 prompt (`docs/benchmark_prompts.json` + `app/benchmark.py` đo token/slide đạt khi chạy model thật).
- Chưa làm: benchmark chưa chạy với Qwen nội bộ nên chưa có số token/slide đạt thật; Python tính số dẫn xuất mới ở mức trích dữ kiện nguyên tử, chưa có bộ tính KPI dẫn xuất riêng.

## Template-first Scene Compiler + cầu nối sáng tạo + live realtime (29/12/2026)

Nghiên cứu `research_notes/ai-pptx-beautiful-workflow-20261229-1214/report.md`:
đóng băng freeform, thư viện layout/exhibit trưởng thành do app thiết kế sẵn
(`app/template_first.py`), Qwen chỉ ghost deck/action title, chọn layout ID
shortlist, điền slot ngân sách cứng, chọn icon/asset ID local. Cầu nối sáng
tạo: Qwen đề xuất `visual_intent` (focal/rhythm/contrast/hero_visual/
block_relation/density/emphasis/mood), app biên dịch thành layout/variant/
asset thật và trả mô tả scene để Qwen tinh chỉnh — không khóa chết sáng tạo,
không tọa độ mù. Live view realtime (`app/live_stream.py`): bóc slide hoàn
chỉnh từ JSON stream Designer ngay khi đóng ngoặc, phát slide/khối đang dựng,
filmstrip placeholder thêm dần; trước đây chỉ phát sau khi JSON xong toàn bộ.
Deck mẫu trưởng thành 10 slide: `docs/images/template-first-deck-mau.png`;
mốc stream chậm: `docs/images/live-stream-milestones.png`.

---

## Nâng cấp Kỹ thuật AI Vision / Code & Skill Qwen 3.8 Flash (29/12/2026 — Đợt 2)

### Nguồn sàng lọc mới (đọc + kiểm chứng chéo)
- **Hệ phong cách 4 lớp cho báo cáo AI Vision / kỹ thuật / code** (tổng hợp từ `research_notes/ai-vision-technical-slide-styles-20261229-1310/report.md` & `research_notes/ai-pptx-beautiful-workflow-20261229-1214/report.md`):
  1. `CORE-LIGHT` (70%): nền sáng mực đậm, một accent ngữ nghĩa, Action Title + 1 exhibit chứng minh + annotation tại chỗ + footer nguồn/điều kiện đo.
  2. `DARK-DEMO` (15%): nền tối navy/slate cho bìa, section divider, demo AI Vision, closing — không dùng cho bảng dày.
  3. `BLUEPRINT-ANN` (10%): lưới CAD/dimension/callout chỉ dùng trong vùng sơ đồ hoặc theme Blueprint, **tuyệt đối không** phủ tràn lên slide Editorial/Swiss.
  4. `OPS-DARK` (5%): monitoring/appendix.
- **Chuẩn bài báo AI Vision (CVPR / NeurIPS) & Kỹ thuật (Tufte / Swiss / IBM Carbon / FT Visual Vocabulary)**:
  - Kiến trúc mạng đi **trái → phải** kèm kích thước tensor (`1×3×640×640 FP16`), nhóm màu theo chức năng, lồng ghép tối đa 3 tầng AutoShape PowerPoint native (`container vùng ⊃ thẻ khối ⊃ biểu tượng ngữ nghĩa can/hexagon/cube/cloud/parallelogram/octagon`), đường nối trực giao trong hành lang trống không cắt chữ.
  - Bảng Ablation dùng `✓`/`—`, cột `Δ`, tô nổi hàng đề xuất bằng sắc thái tích cực (`positive`) thay vì chỉ đỏ báo lỗi; bỏ kẻ dọc dày kiểu bảng tính thô.
  - Biểu đồ áp nguyên tắc Tufte/FT: làm nổi bật đúng cột/series mục tiêu (`highlight_indices`) trên nền cột xám ngữ cảnh, nhãn trực tiếp, đường ngưỡng `target_value` khớp 1-1 giữa Live View và PPTX native (`c:manualLayout` trong OOXML).
  - Ảnh kiểm tra AI Vision (`image-caption`): hỗ trợ ảnh thật hoặc khung trực quan hóa kiểm định có lớp bounding box native `TP` (xanh) / `FP` (đỏ) / `FN` (vàng nét đứt) + chip confidence + thông số camera/ánh sáng/FOV/ngưỡng.
  - Slide mã nguồn (`code`): thanh số dòng, dải nhấn dòng trọng tâm (`highlight_lines`), đầu thẻ tên file + ngôn ngữ, giữ thụt lề chính xác.
- **Khớp PowerPoint ↔ LibreOffice ↔ Live View (DrawingML Parity)**:
  - Gỡ bóng mặc định Office 2007 trên mọi AutoShape/Connector (`a:effectRef idx="0"` + `<a:effectLst/>`), tắt `MSO_AUTO_SIZE` trên textbox, khóa padding ô bảng (`margin_left/right/top/bottom`), vẽ nét đứt đồng bộ cả Pillow PNG/QML/PPTX, chỉ xuất font Windows cơ bản (`Calibri/Segoe UI/Arial/Consolas/...`) không nhúng font, và dùng font fallback đủ bộ ký tự (`Inter`/`Liberation Sans` có đủ tiếng Việt + `✓✗Δ→↑↓▪`) cho đo chữ/live view Linux.
- **Sách nấu ăn từng bước cho Qwen 3.8 Flash**:
  - Viết lại toàn bộ 5 skill (`skills/01..05*.md`) theo cấu trúc trình biên dịch: Luật cấm → Quy trình đánh số từng bước → Cây quyết định layout/exhibit đa lĩnh vực (ưu tiên AI Vision / bài báo kỹ thuật / code ngang hàng công nghiệp, loại bỏ thiên lệch OEE/CNC-04) → Ngân sách ký tự cứng → Khung JSON mẫu chuẩn + cặp XẤU/TỐT → Cổng tự kiểm & bảng sửa triệu chứng→hành động.

