# Industrial Report Studio

Ứng dụng desktop chạy cục bộ (**Python 3.11+ · PySide6 / Qt Quick QML**) để lập mới, sửa có phạm vi, dịch và áp phong cách báo cáo công nghiệp, kỹ thuật, AI Vision và phần mềm/mã nguồn bằng agent AI qua API OpenAI-compatible (định hướng mặc định cho **Qwen 3.8 Flash** — `qwen3.8-flash`).

> **Hiện trạng mã nguồn (commit `225190c`)**: Kiến trúc **Template-first Scene Compiler** một nguồn dựng duy nhất (Live View QML ↔ PPTX native), **5 chế độ làm việc (thêm Video kỹ thuật 3D 30s)**, **6 theme hệ thiết kế**, **22 layout/archetype**, **31 loại sơ đồ ghép từ 23 AutoShape PowerPoint native**, **Live View realtime từng slide/khối**, **bộ 6 skill Qwen 3.8 Flash bản `2026.5`**, **xuất ZIP thuần RAM mặc định**, **chỉ dùng 8 font cơ bản Windows (không nhúng font)** và hỗ trợ đầy đủ **Gateway nội bộ / Proxy / Root CA**.
>
> **Lưu ý quan trọng về kiểm thử**: Xem mục [9. Giới hạn thực tế hiện tại](#9-giới-hạn-thực-tế-hiện-tại) — dự án **chưa được kiểm thử trực tiếp trên Qwen / Gateway nội bộ thật và chưa mở kiểm chứng trực tiếp trên Microsoft PowerPoint Windows**.

---

## Mục lục nhanh

1. [Tính năng nổi bật](#1-tính-năng-nổi-bật)
2. [4 Chế độ làm việc & Nạp `.zip` Zero-Copy](#2-4-chế-độ-làm-việc--nạp-zip-zero-copy)
3. [Live View Realtime & Đồng nhất WYSIWYG](#3-live-view-realtime--đồng-nhất-wysiwyg)
4. [Thư viện Shape PowerPoint sẵn có (AutoShape Native)](#4-thư-viện-shape-powerpoint-sẵn-có-autoshape-native)
5. [Hệ Skill định hướng Qwen 3.8 Flash & Bù model yếu](#5-hệ-skill-định-hướng-qwen-38-flash--bù-model-yếu)
6. [Xuất ZIP mặc định & Font Windows cơ bản](#6-xuất-zip-mặc-định--font-windows-cơ-bản)
7. [Cài đặt Python 3.11, chạy `python run.py` & Đóng gói `.exe`](#7-cài-đặt-python-311-chạy-python-runpy--đóng-gói-exe)
8. [Riêng tư, Gateway nội bộ, Proxy & Chứng chỉ CA](#8-riêng-tư-gateway-nội-bộ-proxy--chứng-chỉ-ca)
9. [Giới hạn thực tế hiện tại](#9-giới-hạn-thực-tế-hiện-tại)
10. [Lỗi thường gặp & Cách khắc phục](#10-lỗi-thường-gặp--cách-khắc-phục)
11. [Cấu trúc thư mục](#11-cấu-trúc-thư-mục)
12. [Nguồn tham khảo & Giấy phép mã nguồn mở](#12-nguồn-tham-khảo--giấy-phép-mã-nguồn-mở)

---

## 1. Tính năng nổi bật

| Hạng mục | Hiện trạng tại commit `225190c` |
| --- | --- |
| **4 Chế độ làm việc** | Sửa slide có sẵn (`edit_pptx`), Tạo từ kho file (`create_from_files`), Tạo từ mô tả (`create_from_text`), Dịch PPTX (`translate_pptx`) |
| **Hệ thiết kế & Bố cục** | **6 theme** (Editorial · Data Journalism · Swiss · Blueprint · Glass · Duotone) + tạo Theme tùy chỉnh từ PPTX/ảnh + **22 layout** |
| **Đồ họa PowerPoint native** | **31 loại `graphic_spec.kind`** dựng từ **23 AutoShape PowerPoint native** + đường nối trực giao + **40 icon vector** (chỉnh sửa từng khối) |
| **Live View realtime** | Stream từng chunk JSON → hiện bản nháp slide/khối ngay khi đang chạy; sửa trực tiếp từng khối (`Sửa khối` + bảng Lớp/Khối) |
| **Lĩnh vực hỗ trợ ngang hàng** | Công nghiệp/vận hành/đo kiểm, bài báo kỹ thuật **AI Vision** (bounding box TP/FP/FN, bảng Ablation, SOTA), **Kiến trúc phần mềm & Mã nguồn** |
| **Khổ slide** | **6 khổ**: `16:9`, `4:3`, `16:10`, `A4 ngang`, `A4 dọc`, `Tùy chỉnh` (inch/cm) — khóa đúng chiều rộng × cao, không méo khối |
| **Xuất mặc định & Font** | Mặc định **ZIP chứa PPTX dựng thuần RAM** (`export_format="zip"`); slide chỉ dùng **8 font cơ bản Windows**, không nhúng font |
| **Quản trị & Tối ưu AI** | **5 Skill `.md` v2026.5** định hướng Qwen 3.8 Flash, Brief tối cao, chấm từng slide 0 token + tự sửa JSON Patch 1 vòng, **Chat AI**, **Nhật ký AI** |
| **Lưu trữ & Riêng tư** | Local-first (0 telemetry), SQLite (`studio.db`) + JSON project, Zero-Copy ingest, nạp `.zip` trong RAM, lưu key ngoài repo (`chmod 600`) |

### Giao diện ứng dụng & Công cụ tích hợp (toàn bộ 27 ảnh chụp lại từ bản mới nhất `225190c`)

> Toàn bộ ảnh giao diện desktop (`PySide6/QML`), sơ đồ AutoShape, đối chiếu WYSIWYG (Scene ↔ PPTX render qua LibreOffice), bảng 6 khổ slide và tiến trình Live View realtime trong README này đều được chụp mới trực tiếp từ mã nguồn hiện tại (`225190c`), thể hiện đồng nhất định dạng xuất mặc định `ZIP (PPTX)`, bảng gán **Kỹ năng `v2026.5`**, ngân sách `1.000.000` token và bộ 6 theme / AutoShape PowerPoint native mới nhất.

| Giao diện chính: Live View + Sửa khối trực tiếp + Bảng Lớp/Khối + Xuất ZIP mặc định | Bộ 10 slide mẫu Template-first (`Editorial Điều Hành` — dữ kiện mẫu minh họa) |
| :---: | :---: |
| ![Scene Editor & Layer Panel](docs/images/scene-editor-layer-panel.png) | ![Template-First Mature Deck](docs/images/template-first-deck-mau.png) |

| Thư viện 6 Theme Hệ Thiết Kế & Danh mục bố cục | Tạo Theme tùy chỉnh từ PPTX (trích xuất 0 token offline + WCAG AA `12.4:1` + font Windows) |
| :---: | :---: |
| ![Themes Grid](docs/images/app-themes-grid.png) | ![Custom Theme from PPTX](docs/images/app-custom-theme-pptx-dark.png) |

| Nhật ký AI realtime (theo dõi từng bước, token vào/ra, reasoning & retry) | Chat AI tích hợp (kiểm tra nhanh gateway & hỏi đáp ngữ cảnh) |
| :---: | :---: |
| ![AI Activity Log](docs/images/app-ai-log-running.png) | ![Chat AI Panel](docs/images/app-chat-ai.png) |

| Đối chiếu 6 khổ slide (`16:9`, `4:3`, `16:10`, `A4 ngang`, `A4 dọc` & `Tùy chỉnh` bố cục dọc tự nhiên — không hoán đổi khổ) |
| :---: |
| ![6 Slide Sizes Contact Sheet](docs/images/live-size-contact-sheet.png) |

---

### Video kỹ thuật 3D, dashboard, game huấn luyện, kiểm tra ảnh

Chế độ **Video 3D 30s**: mô tả prompt (+ tham chiếu tùy chọn) → AI viết **một JSON
storyboard** (ít token, enum đóng, ngân sách chữ cứng) → app render local video
30 giây 1280×720: mô phỏng 3D isometric **dây chuyền / camera AI Vision quét
PASS-FAIL / máy móc + tay robot**, **dashboard realtime** (KPI sống, sparkline,
cảnh báo), KPI đếm số, biểu đồ cột, quy trình, so sánh. Chưa cấu hình API vẫn
dựng storyboard offline 0 token. Xuất MP4 H.264 khi máy có `ffmpeg` (hoặc
`pip install imageio-ffmpeg`); không có thì GIF dự phòng + poster + storyboard JSON.
Không dùng Remotion: license trả phí cho công ty trên 3 người và cần Node/Chromium,
không hợp máy công ty Python/offline — renderer Pillow tất định theo thời gian.
Kèm theo trong cùng chế độ: **Game huấn luyện** xuất HTML offline tự chứa
(AI sinh câu hỏi JSON hoặc bộ câu dự phòng) và **Kiểm tra lỗi bằng ảnh** sàng lọc
local khoanh vùng nghi ngờ + ảnh chú thích (không thay thế phán quyết chất lượng,
cần người xác nhận). Skill định hướng: `skills/06-video-3d-dashboard-game.md`.
**12 phong cách thiết kế video** (Qwen chọn 1 mã theo đối tượng/chủ đề, app render
toàn bộ màu/nền/chữ/thẻ/chuyển động): engineering-dark, light-editorial, blueprint,
neon-lab, industrial-amber, paper-report, minimal-swiss, glass-gradient,
terminal-code, pastel-soft, corporate-navy, alert-ops. Nêu phong cách trong prompt
(vd "phong cách blueprint") là app theo; offline tự chọn theo từ khóa.

![12 phong cách thiết kế video](docs/images/video-styles-contact.png)

![Cảnh mô phỏng 3D camera AI Vision](docs/images/video-3d-camera-mau.png)


## 2. 4 Chế độ làm việc & Nạp `.zip` Zero-Copy

Mỗi chế độ có thanh điều khiển riêng, nhãn nút chạy riêng, bộ kiểm tra đầu vào riêng và nhãn vai trò nguồn thích ứng theo ngữ cảnh. Ô **Prompt tự do** đặt cố định phía dưới Live View áp dụng cho mọi chế độ — yêu cầu trong prompt (**Brief tối cao**) luôn thắng các giá trị mặc định.

### 1. Sửa slide có sẵn (`edit_pptx` — PATCH)
- **Đầu vào bắt buộc**: 1 file `.pptx` gốc (hoặc `.zip` chứa đúng 1 `.pptx`) và tối thiểu 1 slide đích (`1,3-5`, `all`, chọn chip slide hoặc khóa slide không cho đụng).
- **4 mức quyền sửa**: `Chỉ sửa chữ` → `Nội dung & Số liệu` → `Nội dung + Bố cục` → `Thiết kế lại`, kết hợp khóa logo/footer/header/màu/master và chọn **mức sáng tạo** (`Chặt chẽ / Cân bằng / Sáng tạo`) ngay trong chế độ sửa.
- **Kết hợp đa nguồn đối chiếu**: Nạp thêm Excel/CSV, Word, PDF, ảnh mẫu, `.zip` và **file mã nguồn** (`.py/.js/.ts/.java/.c/.cpp/.cs/.sql/.sh/.json/.yaml...` — Python tự lập chỉ mục hàm/lớp 0 token và dựng slide `code` có số dòng + `highlight_lines`).
- **Kiểm soát thay đổi**: Hỗ trợ chèn/xóa/gộp/tách slide, mẫu lệnh sửa sẵn + lưu prompt preset, xem Diff trước/sau và **Accept / Reject từng slide**. Bản gốc giữ nguyên không bị ghi đè.

### 2. Tạo báo cáo từ kho file (`create_from_files` — GROUNDED)
- **Đầu vào bắt buộc**: Tối thiểu 1 nguồn dữ kiện đang bật (`.xlsx/.xls`, `.csv`, `.docx`, `.pdf`, `.pptx`, mã nguồn, văn bản thuần hoặc gói `.zip`).
- **Source Registry**: Quản lý `source_id`, mã băm SHA-256, vai trò từng nguồn (`Dữ kiện chính`, `Dữ kiện KPI/Bảng`, `Dữ kiện mã nguồn`, `Chỉ lấy phong cách`...), ưu tiên theo slide, nút **Lập dàn ý** trực tiếp và bắt buộc trích dẫn truy ngược `[Nguồn: tên]` / `[Fxx]`.
- **Tối ưu token từ gốc**: Tính chỉ số KPI và trích dữ kiện nguyên tử bằng Python (0 token) trước khi gọi AI; cache 3 tầng theo SHA-256.

### 3. Tạo báo cáo từ mô tả tự do (`create_from_text` — CONCEPT)
- **Không bắt buộc file**: Điền trực tiếp Mục tiêu/Chủ đề, Đối tượng đọc, Số slide và Tông báo cáo ngay trên thanh chế độ (tệp bên cột trái chỉ là tham chiếu bổ sung tùy chọn).
- **Minh bạch giả định**: Mọi con số ước tính khi chưa có dữ liệu gốc đều gắn thẻ **`[GIẢ ĐỊNH]`** (`[ASSUMPTION]`) và tách rõ `FACT / ESTIMATE / FORECAST / ASSUMPTION`. Khi chưa có API key, nút **Khung mẫu** cho phép tạo deck `DỮ LIỆU MẪU` offline để thử bố cục và xuất file ngay.

### 4. Dịch tài liệu PPTX (`translate_pptx` — TRANSLATE)
- **Đầu vào bắt buộc**: 1 file `.pptx` gốc (hoặc `.zip` chứa đúng 1 `.pptx`) và ngôn ngữ đích (`VI / EN / ZH / JA / KO / FR / DE / ES` hoặc mã tùy ý).
- **Giữ nguyên cấu trúc**: Giữ nguyên bố cục, ảnh, bảng, biểu đồ, số liệu, đơn vị, mã thiết bị và tên riêng; hỗ trợ **Glossary thuật ngữ** (theo project + toàn app) và danh sách **Không dịch (DNT)**.
- **Chống tràn & Cache**: Tự co cỡ chữ an toàn khi bản dịch dài hơn gốc kèm cảnh báo tràn; cache đoạn dịch theo SHA-256 (chạy lại 0 API call); gỡ toàn bộ font nhúng trước khi xuất.

| Sửa slide có sẵn (`edit_pptx`) | Tạo báo cáo từ kho file (`create_from_files`) |
| :---: | :---: |
| ![Mode Edit](docs/images/app-mode-edit.png) | ![Mode From Files](docs/images/app-mode-from-files.png) |

| Tạo báo cáo từ mô tả (`create_from_text`) | Dịch tài liệu PPTX (`translate_pptx`) |
| :---: | :---: |
| ![Mode From Description](docs/images/app-mode-from-description.png) | ![Mode Translate](docs/images/app-mode-translate.png) |

### Chính sách Zero-Copy & Nạp `.zip` trực tiếp trong RAM
- **Tuyệt đối không copy tệp gốc vào ổ C / thư mục dữ liệu app**: Nhiều máy công ty chặn ghi đuôi `.pptx/.xlsx/.docx/.csv` (lỗi DLP `OSError: [Errno 22]`). Ứng dụng đọc trực tiếp tại chỗ từ đường dẫn người dùng chọn (hỗ trợ tiếng Việt, khoảng trắng, `file://` QUrl và đường dẫn mạng UNC Windows) và chỉ lưu metadata + SHA-256 + văn bản trích xuất dạng `.json`/SQLite.
- **Nạp gói `.zip` trong bộ nhớ (`zipfile` + `io.BytesIO`)**: Kéo thả hoặc chọn `.zip` ở mọi điểm nạp (Cột trái, Tạo từ file, Sửa slide, Dịch tài liệu, Tạo theme từ PPTX). Tự tách tệp con hợp lệ, bỏ `__MACOSX`/`.DS_Store`, chống **path traversal** (`../`) và **zip bomb** (giới hạn tối đa 60 tệp/ZIP, 50 MB nén, 100 MB giải nén, tỉ lệ nén ≤ 100:1).

| Nạp gói `.zip` đa định dạng trực tiếp trong RAM (0 copy file gốc ra đĩa, xuất mặc định `ZIP (PPTX)`) |
| :---: |
| ![ZIP Ingest](docs/images/app-zip-ingest.png) |

---

## 3. Live View Realtime & Đồng nhất WYSIWYG

### Live View realtime từng slide và từng khối khi AI đang stream
Trước đây Live View chỉ hiện sau khi AI trả xong toàn bộ JSON. Hiện tại, `SlideStreamExtractor` (`app/live_stream.py`) xử lý trực tiếp từng chunk SSE stream theo thời gian thực:
- **Giai đoạn Planner / Writer**: `extract_stream_headlines` bóc các tiêu đề/mục dàn ý đang xuất hiện để hiển thị sống tiến độ lập dàn ý.
- **Giai đoạn Designer (slide đang stream dở)**: Ngay khi JSON của một slide đang chạy dở, bộ bóc phát hiện các khối đang mọc (`title`, `conclusion`, `bullets`, `left_bullets`/`right_bullets`, `kpis`, `chart`, `table`, `graphic_spec`, `code_block`, `measurements`...) và dựng **bản nháp trực tiếp (`draft_slide`)** lên `SlidePreview.qml` kèm thanh tiến độ % và filmstrip placeholder (`chờ` → `đang dựng` → `xong`).
- **Slide vừa đóng ngoặc hoàn chỉnh**: Biên dịch ngay qua `apply_template_first_single` → `compile_scene` (canvas 1600×900) để hiện slide hoàn chỉnh trên Live View ngay lập tức mà không chờ hết deck.

| Live View realtime qua các mốc stream (8% → 22% → 46% → 100%) với trạng thái từng khối & filmstrip placeholder |
| :---: |
| ![Live View Realtime Stream](docs/images/live-stream-milestones.png) |

### Một Scene duy nhất (WYSIWYG) + Sửa khối trực tiếp + Hiệu ứng tiết chế
- **Một nguồn dựng duy nhất (`app/graphics.py` + `app/scene_layouts.py`)**: Toàn bộ **22 layout** đều biên dịch về một danh sách primitive trên canvas chuẩn `1600×900`. Live View QML, renderer PNG kiểm chứng và renderer PPTX native đều đọc đúng scene này — chung tọa độ, màu sắc, cỡ chữ, lề, thứ tự lớp và đường ngưỡng biểu đồ.
- **Sửa khối trực tiếp trên Live View**: Bấm **Sửa khối** để chọn, kéo di chuyển, đổi cỡ, sửa chữ trực tiếp, thêm chữ/hình/tròn/biểu tượng/đường, đổi màu, nâng/hạ lớp trong bảng **Lớp / Khối** và hoàn tác Undo/Redo.
- **Hiệu ứng tiết chế**: Hỗ trợ chuyển slide (`fade`, `push`, `wipe`, `morph`) và hiệu ứng xuất hiện (`fade`, `fly_in`, `wipe`, `zoom`) có thể bật/tắt (`animation.enabled`); Live View hiển thị rõ nhãn hiệu ứng sẽ chạy khi xuất PPTX.

| Đối chiếu 1 Scene duy nhất — Scene Live View (`kpi`) | File `.pptx` xuất ra render lại bằng LibreOffice (`kpi`) |
| :---: | :---: |
| ![WYSIWYG KPI Live](docs/images/wysiwyg-kpi-live.png) | ![WYSIWYG KPI PPTX](docs/images/wysiwyg-kpi-pptx.png) |

---

## 4. Thư viện Shape PowerPoint sẵn có (AutoShape Native)

Thay vì để model yếu tự bịa tọa độ/SVG dễ vỡ hình, kiến trúc **Template-first** đóng băng hoàn toàn freeform từ AI (`graphics`, tọa độ, màu hex, CSS, SVG tự do bị loại bỏ). AI chỉ khai báo ngữ nghĩa (`layout` + `graphic_spec` + `visual_intent`), còn ứng dụng ghép hoàn toàn bằng **shape PowerPoint native chỉnh sửa được từng khối** (không xuất thành ảnh bitmap phẳng):

- **23 loại AutoShape PowerPoint native (`MSO_SHAPE`)** được ánh xạ trực tiếp trong `app/graphics.py`:
  - Khối cơ bản & bo góc: `rect`, `round_rect`, `ellipse`, `triangle`, `diamond`, `hexagon`, `pentagon`, `octagon`, `snip_rect`, `folded_corner`, `parallelogram`, `trapezoid`, `inv_trapezoid`.
  - Mũi tên & quy trình: `chevron`, `home_plate`, `arrow`, `callout`.
  - Infographic & kỹ thuật: `donut` (`BLOCK_ARC`), `pie`, `ring` (`DONUT`), `can` (CSDL/bồn chứa), `cube` (module/khối 3D), `cloud` (đám mây/mạng).
  - Kết hợp thêm đường nối trực giao (`line`, `connector`, `polyline`, `polygon`), **40 biểu tượng vector đơn sắc**, `text`, `chart` native, `table` native và `image` (tổng 32 kiểu primitive).
- **Lồng ghép có kỷ luật & Khớp DrawingML**:
  - Sơ đồ kiến trúc đi **trái → phải**, lồng ghép tối đa **3 tầng AutoShape** (container vùng nét đứt ⊃ thẻ khối bo góc ⊃ biểu tượng ngữ nghĩa + chip mã mono) cùng mũi tên trực giao theo **7 kiểu luồng** (`data`, `signal`, `light`, `power`, `material`, `feedback`, `control`).
  - Gỡ bóng mặc định Office 2007 trên mọi AutoShape/Connector (`a:effectRef idx="0"` + `<a:effectLst/>`), tắt `MSO_AUTO_SIZE` trên hộp chữ, khóa padding ô bảng và dùng `c:manualLayout` cho biểu đồ để Live View khớp file xuất.
- **31 loại sơ đồ dựng sẵn (`GRAPHIC_KINDS`)**:
  - **SmartArt & Infographic AutoShape (13)**: `chevron_process`, `process_flow`, `cycle_diagram`, `funnel_diagram`, `pyramid_diagram`, `hub_spoke`, `matrix_2x2`, `pillars_diagram`, `timeline_graphic`, `donut_infographic`, `bar_infographic`, `cross_section`, `cover_art`.
  - **Kiến trúc đa lĩnh vực (10)**: `ai_architecture`, `software_architecture`, `architecture_diagram`, `system_diagram`, `optical_system`, `electrical_control`, `mechanical_system`, `production_line`, `org_chart`, `data_flow`.
  - **Sơ đồ mã nguồn (8)**: `code_flowchart`, `sequence_diagram`, `class_diagram`, `state_diagram`, `erd_diagram`, `call_graph`, `folder_tree`, `error_flow`.
- **Trực quan hóa AI Vision & Mã nguồn chuyên sâu**:
  - Slide `image-caption`: hỗ trợ ảnh thật hoặc khung kiểm định AI Vision có lớp **bounding box native** `TP` (xanh) / `FP` (đỏ) / `FN` (vàng nét đứt), chip confidence và callout đánh số.
  - Slide `table` (Ablation/SOTA): hỗ trợ `highlight_tone` (`positive` cho dòng đề xuất / `danger` cho dòng nguy cơ / `accent`), tự canh tỉ lệ cột và ngắt dòng sạch.
  - Slide `chart`: làm nổi bật cột/series mục tiêu (`highlight_indices`) trên nền cột ngữ cảnh, nhãn trực tiếp và đường ngưỡng `target_value`.
  - Slide `code`: thanh số dòng, thẻ tên file + ngôn ngữ, giữ đúng thụt lề và dải nhấn `highlight_lines`.

| Kiến trúc AI (`ai_architecture`) — Live View | Kiến trúc AI (`ai_architecture`) — PPTX render lại |
| :---: | :---: |
| ![AI Architecture Live](docs/images/graphic-ai-architecture.png) | ![AI Architecture PPTX](docs/images/graphic-pptx-ai-architecture.png) |

| Kiến trúc phần mềm (`software_architecture`) — Live View | Kiến trúc phần mềm (`software_architecture`) — PPTX render lại |
| :---: | :---: |
| ![Software Architecture Live](docs/images/graphic-software-architecture.png) | ![Software Architecture PPTX](docs/images/graphic-pptx-software-architecture.png) |

| Quy trình Chevron AutoShape (`process_flow` / `chevron_process`) | Hệ quang học (`optical_system`) |
| :---: | :---: |
| ![Process AutoShape](docs/images/graphic-live-process.png) | ![Optical System](docs/images/graphic-optical-system.png) |

| Lưu đồ thuật toán (`code_flowchart`) | Sơ đồ tuần tự (`sequence_diagram`) |
| :---: | :---: |
| ![Code Flowchart](docs/images/graphic-code-flowchart.png) | ![Code Sequence](docs/images/graphic-code-sequence.png) |

---

## 5. Hệ Skill định hướng Qwen 3.8 Flash & Bù model yếu

Với model nhẹ/nhanh như **Qwen 3.8 Flash**, prompt mơ hồ dễ dẫn tới slide toàn bullet, bịa số, lặp khuôn hoặc phá bố cục. Commit `225190c` nâng cấp toàn diện cả **5 file skill hướng dẫn** lẫn **tầng kiểm soát bằng code Python 0 token**:

### Bộ 5 Skill `.md` phiên bản `2026.5` (chuẩn Agent Skills + Progressive Disclosure)
Mỗi skill (~151–156 dòng) được viết theo cấu trúc **trình biên dịch từng bước**: *Luật cấm tuyệt đối → Quy trình đánh số → Cây quyết định đa lĩnh vực → Ngân sách ký tự cứng → Khung JSON copy-paste + ví dụ XẤU/TỐT → Cổng tự kiểm*. Ứng dụng chỉ nạp metadata để chọn, chỉ nạp thân skill của bước đang chạy, cho phép nhân bản/tùy biến lưu ngoài repo và **tuyệt đối không thực thi mã/script trong skill**.

| File Skill | Bước | Vai trò định hướng Qwen 3.8 Flash |
| --- | :---: | --- |
| [`skills/01-ppt-master-workflow.md`](skills/01-ppt-master-workflow.md) | `planner` | Khóa Hợp đồng Brief, chọn 1 trong 5 mạch kể đa lĩnh vực (AI Vision / Code / Đo kiểm-Quang học / RCA-Vận hành / Điều hành — loại bỏ thiên lệch ví dụ OEE mặc định), viết Ghost Deck Action Title ≤ 75 ký tự, ánh xạ 22 layout & 31 `graphic_spec.kind`. |
| [`skills/02-data-analysis.md`](skills/02-data-analysis.md) | `analyst` | Trích kho dữ kiện nguyên tử `[F01..F24]`, tách `FACT / ESTIMATE / FORECAST / ASSUMPTION`, cấm nhầm `%` vs `đ%`, giữ nguyên đơn vị/cỡ mẫu `n`/phần cứng/ngưỡng đo. |
| [`skills/03-industrial-report-writing.md`](skills/03-industrial-report-writing.md) | `writer` | Biên tập theo Pyramid Principle (Headline-First 3 tầng), ép trần ký tự từng slot, cấm từ sáo rỗng, tách Speaker Notes khỏi văn bản trên slide. |
| [`skills/04-presentation-design.md`](skills/04-presentation-design.md) | `designer` | Biên dịch Slide IR v2.0 JSON thuần (cấm markdown thừa, cấm freeform tọa độ/màu/font), dùng **cầu nối sáng tạo `visual_intent`** 8 chiều (`focal`, `rhythm`, `contrast`, `hero_visual`, `block_relation`, `density`, `emphasis`, `mood`). |
| [`skills/05-qc-review.md`](skills/05-qc-review.md) | `qa` | Soi 4 cổng (Brief tối cao, Truy ngược dữ liệu, Cổng thẩm mỹ & Live View ↔ PPTX, Bảng sửa triệu chứng→hành động), chấm Rubric 100 điểm (5×20) và chỉ sửa tối thiểu slide fail. |

### Tầng bù model yếu bằng code Python (0 token)
1. **Brief tối cao (`app/brief.py`)**: Trích chủ đề, đối tượng, số slide, ngôn ngữ, dạng trực quan yêu cầu (`biểu đồ`, `sơ đồ`, `bảng ablation`, `code`, `bounding box`...), cụm bắt buộc trong ngoặc kép và cụm cấm kỵ → đặt đầu mọi bước, kiểm tra cuối deck (`verify_deck_brief`) và tự gỡ cụm cấm/điều chỉnh nhịp lặp (`repair_deck_brief`).
2. **Template-first Scene Compiler (`app/template_first.py`)**: Thu hẹp shortlist còn 2–3 layout khớp payload thật cho mỗi slide, cắt slot vượt trần ký tự cứng, biên dịch `visual_intent` thành layout/variant/asset thật và tạo phản hồi hình học (`scene_feedback_for_model`) để model tinh chỉnh nếu có vòng sau.
3. **Chấm tất định từng slide + Tự phản biện JSON Patch 1 vòng (`app/weak_model.py`)**:
   - Xây Claim-Evidence Graph đối chiếu kết luận với dữ kiện nguyên tử `[F01..F24]`.
   - Chấm điểm 0–100 cho từng slide bằng code (0 token). Chỉ những slide yếu (`score < 75` hoặc có lỗi cứng) mới gọi AI sửa từng slide một theo định dạng `{"patch": {...}}` (tối đa **1 vòng**).
   - **Chống làm tệ hơn (`candidate_is_better`)**: Chỉ nhận bản sửa nếu điểm tất định tăng rõ rệt (`≥ +5` điểm) và không phát sinh lỗi cứng mới.
4. **Kiểm soát ngân sách & Tối ưu token**: Hỗ trợ 3 chế độ **Tiết kiệm / Cân bằng / Chất lượng** (mặc định **Cân bằng**: gộp Planner+Analyst để giảm số lượt gọi; **Chất lượng** giữ đủ 5 bước), hỗ trợ `cheap_model` tùy chọn, ngân sách mặc định 1.000.000 token và giới hạn đầu ra theo từng artifact.

| Trình quản lý Kỹ năng `.md` bản `2026.5` (Qwen 3.8 Flash) & gán kỹ năng theo bước |
| :---: |
| ![Skills Manager](docs/images/app-settings-skills.png) |

---

## 6. Xuất ZIP mặc định & Font Windows cơ bản

### 6.1 Xuất ZIP chứa PPTX thuần RAM là mặc định (`export_format = "zip"`)
- **Mặc định toàn ứng dụng**: `ReportSettings.export_format = "zip"` (cả 3 preset tích hợp sẵn đều mặc định `zip`; người dùng có thể chuyển sang `pptx` hoặc `both` bất cứ lúc nào ở cột phải mục **Xuất file**).
- **Lý do thiết kế**: Nhiều máy tính doanh nghiệp bật chính sách DLP / Endpoint Security chặn ghi trực tiếp file `.pptx` xuống ổ đĩa.
- **Cơ chế thuần RAM**: Ứng dụng dựng toàn bộ file `.pptx` trong bộ nhớ (`io.BytesIO`) rồi nén thẳng vào file `.zip` — **tuyệt đối không tạo bất kỳ file `.pptx` tạm nào xuống đĩa**.
- **Thành phần trong gói `.zip`**:
  - `<ten_bao_cao>.pptx` — file PowerPoint native chỉnh sửa được.
  - `manifest.json` — siêu dữ liệu kiểm toán (mã băm SHA-256 nguồn, model, thống kê token, diff, prompt người dùng — **không chứa nội dung tài liệu nội bộ gốc**).
  - `qa_report.md` — báo cáo kiểm định chất lượng (QC hình học, đối chiếu Brief, cảnh báo nếu có).

### 6.2 Chỉ dùng 8 Font cơ bản Windows cho Slide — Tuyệt đối không nhúng font
- **Luật cứng chống lỗi mở file trên PowerPoint công ty (`app/fonts.py`)**: Nhúng font TrueType vào `.pptx` thường gây lỗi *"Cannot be installed"* hoặc *"Some of your fonts cannot be saved"* trên máy doanh nghiệp không có quyền cài font. Do đó:
  - Slide, Live View và file PPTX xuất ra **chỉ sử dụng 8 font cơ bản có sẵn trên Windows**:
    `Calibri`, `Arial`, `Times New Roman`, `Consolas`, `Courier New`, `Segoe UI`, `Tahoma`, `Verdana` *(mặc định `Calibri` cho chữ thường/tiêu đề và `Consolas` cho số liệu/mã nguồn)*.
  - Hàm `strip_embedded_fonts()` chạy tự động trên **mọi đường xuất PPTX và dịch PPTX** để gỡ sạch thẻ `p:embeddedFontLst` / `embedTrueTypeFonts`.
  - Mọi tên font lạ (từ project cũ, PPTX mẫu hay hệ thống ngoài) được ánh xạ tự động sang font Windows an toàn gần nhất ở cả Live View lẫn file xuất.
- **Cập nhật tức thì**: Đổi font chính / font tiêu đề / font mono, cỡ chữ cơ sở (`10–18 pt`) hoặc hệ số phóng chữ slide (`0.80×–1.40×`) trong **Cài đặt → Theme** sẽ vẽ lại Live View ngay lập tức.
- **Tách biệt với font giao diện ứng dụng**: Riêng giao diện phần mềm (nút bấm, menu, bảng điều khiển) nạp bộ font đóng gói **Be Vietnam Pro**, **Inter**, **JetBrains Mono** (SIL OFL 1.1) + bộ icon **Lucide SVG** (ISC) để hiển thị tiếng Việt sắc nét trên cả Windows và Linux mà **không ghi các font này vào slide PPTX**.

| Đổi font & cỡ chữ slide trên Live View — Trước (`Calibri`, 100%, xuất `ZIP (PPTX)`) | Sau khi đổi sang `Times New Roman`, phóng chữ `140%` (vẽ lại tức thì) |
| :---: | :---: |
| ![Live Font Before Calibri](docs/images/font-live-before-calibri.png) | ![Live Font After Times 140](docs/images/font-live-after-times-140.png) |

---

## 7. Cài đặt Python 3.11, chạy `python run.py` & Đóng gói `.exe`

### Yêu cầu môi trường
- **Môi trường mục tiêu doanh nghiệp**: **Python 3.11** (Windows 10/11 64-bit) — cũng tương thích Python 3.11+ trên Linux.
- **Thư viện ghim phiên bản trong [`requirements.txt`](requirements.txt)**:
  `PySide6==6.8.3`, `httpx==0.28.1`, `python-pptx==1.0.2`, `openpyxl==3.1.5`, `python-docx==1.1.2`, `pypdf==5.1.0`, `Pillow==13.0.0`.
- Toàn bộ mã nguồn tuân thủ cú pháp Python 3.11 (`requires-python = ">=3.11"`, không dùng cú pháp chỉ có ở 3.12+ như `datetime.UTC` hay PEP 695 `type X = ...`).

### Cài đặt & chạy trên Windows (PowerShell — Python 3.11)

```powershell
git clone https://github.com/enteesee/industrial-report-studio.git
cd industrial-report-studio

# 1. Tạo và kích hoạt môi trường ảo Python 3.11
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 2. Cài thư viện chạy ứng dụng
pip install -r requirements.txt

# 3. (Tùy chọn: chạy kiểm thử hoặc đóng gói .exe)
pip install -r requirements-dev.txt

# 4. Khởi chạy ứng dụng desktop
python run.py
# hoặc:
python -m app
```

### Cài đặt & chạy trên Linux (Python 3.11+)

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

# Tùy chọn phát triển / kiểm thử:
pip install -r requirements-dev.txt

# Khởi chạy ứng dụng
python run.py
```

### Kiểm tra nhanh sau cài đặt

```bash
# 1. Kiểm tra import các module lõi (không cần mở giao diện)
python -c "import PySide6.QtQml, pptx, PIL, openpyxl, docx, pypdf, httpx; import app.pipeline, app.graphics, app.template_first, app.translate; print('OK')"

# 2. Chạy bộ kiểm thử tự động offscreen (34 tệp test)
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software pytest -q
```

### Đóng gói `.exe` Windows (PyInstaller & Tuân thủ LGPLv3)

Trong `.venv` Python 3.11 Windows đã cài `requirements-dev.txt`:

```powershell
pyinstaller --clean --noconfirm industrial_report_studio.spec
```

File thực thi tạo tại `dist\IndustrialReportStudio\IndustrialReportStudio.exe`.

> **Tuân thủ giấy phép LGPLv3 của PySide6 / Qt 6**: File [`industrial_report_studio.spec`](industrial_report_studio.spec) dùng chế độ **thư mục rời (`COLLECT` / `--onedir`)**, không dùng `--onefile`, để các thư viện động Qt (`Qt6*.dll`, `PySide6`) nằm tách biệt cho phép người dùng cuối thay thế thư viện Qt tương thích theo đúng yêu cầu LGPLv3. Khi phân phối bản đóng gói, đính kèm [`LICENSE`](LICENSE) và thông báo LGPLv3 của Qt.

---

## 8. Riêng tư, Gateway nội bộ, Proxy & Chứng chỉ CA

### Cam kết riêng tư (Local-first, không telemetry)
- **Không gửi dữ liệu ra ngoài ngoài ý muốn**: Ứng dụng chỉ gửi nội dung tới đúng **Base URL** bạn cấu hình khi bạn chủ động bấm chạy (đi thẳng hoặc qua proxy do hệ thống/bạn chọn).
- **Không telemetry, không analytics, không gửi crash report, không tự kiểm tra cập nhật ra internet**.
- **Bảo vệ bí mật cục bộ**: API Key, mật khẩu proxy và giá trị Header phụ chỉ lưu **ngoài repo** tại `~/.industrial-report-studio/config.json` (quyền `chmod 600` trên POSIX; sao lưu tự động nếu file config bị lỗi cú pháp). Hỗ trợ thêm biến môi trường `IRS_API_KEY`, `DASHSCOPE_API_KEY`, `OPENAI_API_KEY`, `IRS_BASE_URL`, `IRS_MODEL`.
- **Che & làm sạch tuyệt đối**: Không bao giờ trả API key/mật khẩu proxy/giá trị header phụ dạng thô về UI (`••••••••xxxx`); tự động xóa sạch (`[REDACTED_...]`) khỏi mọi log, thông báo lỗi và nút **Sao chép chẩn đoán**.

### Kết nối Gateway nội bộ doanh nghiệp & Mạng công ty
Mở **Cài đặt → API**:
1. **Preset nhà cung cấp / Gateway**:
   - **Tùy chỉnh (Gateway nội bộ / Tự host)**: Dán Base URL nội bộ (ví dụ `https://ai-gateway.corp.local/v1`, LiteLLM, vLLM, Ollama).
   - **Qwen DashScope công cộng** (4 region riêng biệt: Bắc Kinh, Singapore/Intl, Mỹ Virginia, Hồng Kông), **OpenRouter**, **OpenAI**.
2. **Proxy, Chứng chỉ CA nội bộ & Header phụ**:
   - **Proxy** (mặc định **Hệ thống**):
     - `Hệ thống (tự động)`: tự đọc Windows Registry (`HKCU\...\Internet Settings` qua `winreg`), macOS (`scutil --proxy`) hoặc biến môi trường Linux (`HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY`); tôn trọng `NO_PROXY` (wildcard `*.domain`, hậu tố domain, `<local>`, CIDR).
     - `Thủ công`: nhập `http://host:port` hoặc `http://user:pass@host:port` (mật khẩu tự che).
     - `Tắt (đi thẳng)`: kết nối trực tiếp bỏ qua proxy hệ thống.
   - **Chứng chỉ CA nội bộ (`ca_bundle_path`)**: Trỏ tới file `.pem` / `.crt` Root CA của công ty khi gateway/proxy ký TLS bằng CA nội bộ (báo lỗi rõ nếu file không tồn tại, không âm thầm bỏ qua).
   - **Xác minh SSL (`verify_ssl`)**: Mặc định **BẬT**; chỉ có công tắc tắt tạm khi chẩn đoán sự cố mạng.
   - **Header phụ (`extra_headers`)**: JSON object `string → string` (cấm ghi đè `Authorization`, `Host`, `Content-Length`), giá trị được xem là bí mật và bị scrub khỏi mọi log/chẩn đoán.
3. **Tương thích hành vi Gateway / WAF doanh nghiệp**:
   - `follow_redirects=False`: Tuyệt đối không tự động chuyển hướng mang theo `Authorization` sang host khác hay trang đăng nhập SSO.
   - `User-Agent: python-httpx/<version>` trung thực, **không gửi header lạ mặc định** (`X-Stainless-*`...).
   - Tự chuẩn hóa Base URL (cắt `/chat/completions`, `/models`, thử thêm `/v1` trên **cùng host**).
   - **Tự fallback chat ping khi `/models` bị chặn**: Nếu gateway trả 403/404/HTML cho `GET /models` nhưng cho phép `POST /chat/completions`, nút **Test kết nối** và **Tải danh sách model** tự ping nhẹ `POST /chat/completions` (`max_tokens=16`) để xác nhận kết nối và cho dùng ngay.
   - `context_window` (mặc định `250000`) chỉ dùng tính ngân sách cục bộ, không gửi trường lạ lên API; `reasoning_effort` (`low`/`medium`/`high`, mặc định `medium`) tự động bỏ và thử lại 1 lần nếu provider không hỗ trợ.
   - Bảng chẩn đoán lỗi hiển thị mã HTTP, URL thực gọi, phản hồi server đã scrub, đường đi mạng (trực tiếp / proxy đã che mật khẩu) và nút **Sao chép chẩn đoán** an toàn.

| Cài đặt API — Gateway nội bộ (`Tùy chỉnh`), Context 250k, Reasoning Effort, Proxy hệ thống / `NO_PROXY` & Chứng chỉ CA |
| :---: |
| ![API Settings Gateway Proxy CA](docs/images/app-api-settings.png) |

---

## 9. Giới hạn thực tế hiện tại

Các điểm dưới đây phản ánh đúng trạng thái kiểm chứng ở commit `225190c` để người dùng và nhóm triển khai chủ động kiểm tra trước khi đưa vào sử dụng rộng rãi:

1. **Chưa kiểm thử end-to-end trên Qwen 3.8 Flash / Gateway nội bộ thật**:
   - Toàn bộ 34 tệp kiểm thử tự động trong `tests/` hiện chạy bằng mock/fixture và kịch bản mô phỏng model yếu (`tests/test_weak_model_critique.py`, `tests/test_ai_vision_technical_upgrade.py`...).
   - Chưa có số liệu benchmark đo thực tế trên Qwen 3.8 Flash hoặc gateway doanh nghiệp thật (tỉ lệ JSON hợp lệ vòng đầu, số token thực tế/slide, chất lượng viết nội dung hay độ ổn định SSE dài).
   - Các bộ slide mẫu đi kèm (`DỮ LIỆU MẪU`, `template-first-deck-mau.png`) được dựng offline/tất định để kiểm tra bộ biên dịch scene và giao diện — **không phải** bằng chứng chất lượng sinh nội dung thực tế của Qwen.
2. **Chưa mở và kiểm chứng trực tiếp trên Microsoft PowerPoint (Windows)**:
   - Toàn bộ bộ test, ảnh chụp UI (`PySide6` offscreen) và đối chiếu PPTX hiện được chạy trên **Linux (Python 3.12.3)** (kèm kiểm toán cú pháp AST Python 3.11 và dựng kiểm chứng bằng Pillow / LibreOffice).
   - Chưa mở file xuất thực tế trên **Microsoft PowerPoint Windows 10/11** để xác nhận 100% các chi tiết nhỏ như độ rộng ngắt dòng thực của `Calibri`/`Times New Roman` trên Windows, hiển thị AutoShape lồng ghép, biểu đồ native hay hiệu ứng chuyển slide (`morph`/`fade`/`fly_in`).
3. **Chưa kiểm thử trực tiếp trên môi trường máy công ty Windows Python 3.11 có DLP / Proxy / Root CA thật**:
   - Khi triển khai lần đầu tại máy Windows Python 3.11 mục tiêu, nên chạy lại `pytest -q`, thử kết nối gateway thật qua **Test kết nối / Chat AI** và mở thử một gói `.zip` → `.pptx` trực tiếp trong PowerPoint Windows.
4. **Giới hạn kỹ thuật đã biết khác**:
   - **Chế độ sửa PPTX có sẵn (`edit_pptx`)**: Do giới hạn thư viện `python-pptx`, những slide được vẽ lại có thể làm mất SmartArt, animation phức tạp hoặc đối tượng OLE gốc. Khuyến nghị chỉ chọn đúng slide cần sửa (các slide không chọn được giữ nguyên).
   - **Chính sách Zero-Copy**: Vì ứng dụng không copy tệp gốc vào ổ C, nếu file `.pptx` hoặc `.zip` gốc bị đổi tên/di chuyển/xóa sau khi nạp, người dùng cần chọn lại đường dẫn tệp.
   - **Style Reference ảnh mẫu**: Nếu model/gateway không hỗ trợ ảnh Vision (`image_url`), ứng dụng tự fallback sang trích bảng màu cục bộ bằng Pillow.

---

## 10. Lỗi thường gặp & Cách khắc phục

| Hiện tượng / Lỗi | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Máy công ty chặn ghi `.pptx` / `.xlsx` / `.docx` / `.csv` (`OSError: Invalid argument`) | Chính sách DLP / Endpoint Security chặn đuôi Office | Giữ nguyên định dạng xuất mặc định **ZIP chứa PPTX** (dựng PPTX thuần RAM, 0 file `.pptx` ghi đĩa). Nếu bị chặn cả khi nạp file lẻ, nén tài liệu vào `.zip` rồi nạp trực tiếp trong RAM. |
| PowerPoint báo *"Cannot be installed"* hoặc lỗi font khi mở file | Font nhúng hoặc font không có sẵn trên Windows | Ở bản `225190c`, ứng dụng đã khóa chỉ dùng **8 font cơ bản Windows** cho slide và tự gỡ font nhúng (`strip_embedded_fonts`) trên mọi đường xuất/dịch. Hãy xuất lại từ bản mới nhất. |
| Lỗi `401 / 403 / 404` khi gọi Gateway nội bộ hoặc API công cộng | `401`: sai/hết hạn key; `403`: chưa bật VPN, sai Proxy/`NO_PROXY`, thiếu quyền model, thiếu Header phụ hoặc sai region DashScope; `404`: sai path `/v1` hoặc tên model | Chọn đúng preset **Tùy chỉnh (Gateway nội bộ)** hoặc đúng region DashScope, kiểm tra chế độ Proxy (`Hệ thống`/`Thủ công`/`Tắt` + `NO_PROXY`) và Header phụ. Bấm **Sao chép chẩn đoán** (đã ẩn toàn bộ bí mật) để xem chi tiết. |
| `SSL_ERROR` / `CERTIFICATE_VERIFY_FAILED` hoặc `PROXY_ERROR` / `407` | Python/httpx không tự dùng kho chứng chỉ gốc Windows khi mạng công ty có Root CA riêng, hoặc proxy đòi xác thực | Xuất Root CA công ty (`.pem`/`.crt`) và chọn tại mục **Chứng chỉ CA nội bộ** (chỉ tắt xác minh SSL tạm khi chẩn đoán). Nếu gặp `407`, điền `http://user:pass@host:port` ở chế độ Proxy **Thủ công** hoặc thêm host nội bộ vào `NO_PROXY`. |
| Báo thiếu tệp `.pptx` gốc khi Sửa slide / Dịch tài liệu | Tệp gốc đã bị di chuyển, đổi tên hoặc xóa sau khi nạp | Do chính sách Zero-Copy không sao lưu tệp gốc lên ổ C, bấm **Đổi PPTX / ZIP** để trỏ lại tệp gốc. |
| `ImportError: libEGL.so.1` trên Linux tối giản / container | Thiếu runtime thư viện đồ họa EGL cho `PySide6.QtGui` | Cài `sudo apt-get update && sudo apt-get install -y libegl1 libegl-mesa0 libopengl0 libxcb-cursor0` và chạy test với `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software pytest -q`. |

---

## 11. Cấu trúc thư mục

```text
industrial-report-studio/
├── LICENSE                         # Giấy phép MIT của dự án
├── README.md                       # Tài liệu hiện trạng mới nhất
├── run.py                          # Điểm khởi chạy ứng dụng desktop (`python run.py`)
├── industrial_report_studio.spec   # Spec PyInstaller (--onedir tuân thủ LGPLv3)
├── requirements.txt                # Runtime dependencies (ghim Python 3.11+)
├── requirements-dev.txt            # Dev/Test/Packaging dependencies
├── pyproject.toml
├── app/
│   ├── __main__.py                 # Khởi động desktop PySide6/QML
│   ├── config.py                   # Cấu hình cục bộ ngoài repo (chmod 600, mask & scrub secret)
│   ├── ai_client.py                # OpenAI-compatible client (gateway nội bộ, proxy, CA, SSE, fallback chat ping)
│   ├── ai_log.py                   # Nhật ký hoạt động AI realtime (token, reasoning, retry, scrub)
│   ├── brief.py                    # Brief tối cao từ prompt, kiểm tra & sửa tất định cuối deck
│   ├── template_first.py           # Template-first Scene Compiler, shortlist layout, cầu nối visual_intent
│   ├── weak_model.py               # Bù model yếu: dữ kiện [Fxx], chấm slide 0 token, JSON Patch 1 vòng
│   ├── graphics.py                 # Scene compiler 1600×900, 23 AutoShape PowerPoint native, 31 graphic_spec.kind, hiệu ứng
│   ├── scene_layouts.py            # Generator scene cho toàn bộ 22 layout & 6 ngôn ngữ thiết kế
│   ├── live_stream.py              # SlideStreamExtractor bóc slide/khối realtime từ JSON stream
│   ├── fonts.py                    # 8 font cơ bản Windows + ánh xạ font an toàn + strip_embedded_fonts
│   ├── pipeline.py                 # Pipeline điều phối 3 chế độ tối ưu token, streaming, patch & QA
│   ├── pptx_export.py              # Xuất PPTX native & ZIP thuần RAM mặc định (+ manifest.json, qa_report.md)
│   ├── translate.py                # Dịch PPTX giữ layout, glossary/DNT, chống tràn, cache SHA-256, ZIP RAM
│   ├── settings.py                 # Cài đặt báo cáo (export_format="zip" mặc định, 6 khổ slide) & Preset CRUD
│   ├── templates.py                # 6 theme hệ thiết kế, 22 layout, khung mẫu offline (DỮ LIỆU MẪU)
│   ├── design_system.py            # Lưới 12 cột, kiểm định WCAG AA, mức sáng tạo, quản lý theme.json
│   ├── style_reference.py          # Tạo theme từ PPTX (Theme XML 0 token + AI tinh chỉnh) & ảnh mẫu (Pillow/Vision)
│   ├── slide_ir.py                 # Slide IR v2.0 (slide_id, citations, 4 quyền sửa, locks, diff Accept/Reject)
│   ├── source_registry.py          # Source Registry (SHA-256, vai trò nguồn, lọc theo slide)
│   ├── ingest.py                   # Đọc đa định dạng Zero-Copy & nạp .zip trong RAM (chống traversal/zip bomb)
│   ├── code_context.py             # Chỉ mục AST/regex mã nguồn 0 token, trích đoạn & định dạng khối code
│   ├── kpi_engine.py               # Tính KPI & phát hiện bất thường bằng Python (0 token)
│   ├── token_budget.py             # Ước lượng token, 5 ngưỡng nguồn, trần output theo artifact, routing
│   ├── cache.py                    # Cache SHA-256 nhiều tầng & invalidation từng phần
│   ├── qc_code.py                  # QC hình học/schema/số liệu 0 token + tạo qa_report.md
│   ├── prompt_presets.py           # Mẫu lệnh sửa sẵn & lưu prompt preset tùy biến
│   ├── projects.py                 # Quản lý project, snapshot phiên bản, lịch sử usage
│   ├── storage_db.py               # Kho SQLite cục bộ (~/.industrial-report-studio/studio.db)
│   ├── skills_loader.py            # Quản lý Skill .md chuẩn Agent Skills (Progressive Disclosure)
│   ├── benchmark.py                # Khung đánh giá bộ prompt chuẩn
│   └── ui/
│       ├── desktop.py              # QQmlApplicationEngine, nạp font giao diện & LucideIconProvider
│       ├── bridge.py               # StudioBridge (QObject / Property / Signal / Slot)
│       ├── workers.py              # QThread workers (Pipeline / Translate / StyleRef / Chat / API / Ingest / Export)
│       ├── assets/
│       │   ├── fonts/              # Be Vietnam Pro, Inter, JetBrains Mono (chỉ cho UI chrome) + OFL
│       │   └── icons/              # 40+ Lucide SVG đơn sắc nét mảnh + LICENSE-Lucide.txt (ISC)
│       └── qml/                    # Main, LeftDock, RightInspector, SlidePreview, SlideEditor, SettingsDrawer, AiLogPanel, ChatAiPanel, ThemePreviewCard & custom controls
├── skills/                         # 01..05*.md v2026.5 định hướng Qwen 3.8 Flash
├── docs/                           # SPEC.md, RESEARCH.md, images/ (ảnh chụp thật)
└── tests/                          # 34 tệp kiểm thử pytest + tests/golden_samples/
```

---

## 12. Nguồn tham khảo & Giấy phép mã nguồn mở

Mã nguồn của dự án phát hành theo giấy phép **MIT** (xem [`LICENSE`](LICENSE)). Dự án tham khảo kiến trúc và nguyên tắc thiết kế (không sao chép mã nguồn) từ:
- **ISA-101 High-Performance HMI**: giao diện kỹ thuật ít nhiễu, nền phân lớp, màu bão hòa dành cho cảnh báo/ngữ nghĩa.
- **PPT Master** (`hugohe3/ppt-master`, MIT): tách dàn ý/thiết kế → dựng slide native editable → speaker notes → QC.
- **Presenton** (`presenton/presenton`, Apache-2.0): layout theo schema, chọn theme trực quan, BYOK OpenAI-compatible.
- **PPTAgent** (`icip-cas/PPTAgent`, MIT): quy trình plan → implement → reflect/QC.
- **Chuẩn trực quan hóa dữ liệu & bài báo kỹ thuật** (Tufte / FT Visual Vocabulary / IBM Carbon / CVPR-NeurIPS): ghi chú chi tiết trong [`docs/RESEARCH.md`](docs/RESEARCH.md).

### Danh sách thư viện & tài nguyên bên thứ ba

| Thư viện / Tài nguyên | Phiên bản | Mục đích | Giấy phép |
| --- | --- | --- | --- |
| PySide6 (Qt for Python) | `6.8.3` | Giao diện desktop Qt 6 / QML | LGPLv3 / GPLv2+ |
| python-pptx | `1.0.2` | Đọc / sửa / dựng PPTX native editable | MIT |
| Pillow | `13.0.0` | Trích màu Style Reference & dựng PNG kiểm chứng | MIT-CMU (HPND) |
| httpx | `0.28.1` | HTTP client async OpenAI-compatible + streaming + proxy/CA | BSD-3-Clause |
| openpyxl | `3.1.5` | Đọc bảng tính Excel `.xlsx` | MIT |
| python-docx | `1.1.2` | Đọc tài liệu Word `.docx` | MIT |
| pypdf | `5.1.0` | Trích văn bản từ `.pdf` | BSD-3-Clause |
| pytest (dev) | `8.3.4` | Kiểm thử tự động | MIT |
| PyInstaller (dev) | `>=6.10.0,<7.0` | Đóng gói `.exe` Windows (`--onedir`) | GPLv2+ (with bootloader exception) |
| Be Vietnam Pro | — | Font giao diện UI tiếng Việt (`app/ui/assets/fonts/`) | SIL OFL 1.1 (`OFL-BeVietnamPro.txt`) |
| Inter Font (`rsms/inter`) | `v4.1` | Font giao diện UI bổ sung (`app/ui/assets/fonts/`) | SIL OFL 1.1 (`OFL-Inter.txt`) |
| JetBrains Mono | `v2.304` | Font monospace giao diện UI (`app/ui/assets/fonts/`) | SIL OFL 1.1 (`OFL-JetBrainsMono.txt`) |
| Lucide Icons | — | Bộ icon SVG đơn sắc cho giao diện UI (`app/ui/assets/icons/`) | ISC (`LICENSE-Lucide.txt`) |

Toàn bộ dữ liệu mẫu đi kèm đều gắn nhãn **DỮ LIỆU MẪU**; ứng dụng không chứa API key hay thông tin công ty thật và không gửi dữ liệu ra ngoài ngoại trừ Base URL API do người dùng cấu hình.
