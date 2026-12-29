---
name: presentation-design-ir
description: Thiết kế Slide IR v2.0, 20 archetype, đồ họa đa lĩnh vực, WCAG (Designer).
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [designer]
modes: [all]
priority: 40
metadata:
  author: industrial-report-studio
  role: presentation-designer
  version: "2026.3"
---

# Skill 04 — Thiết kế Trình chiếu Công nghiệp & Xuất Slide IR v2.0 JSON (Designer)

## Nguyên tắc bao quát — thiết kế là trọng tâm, không fix cứng
Tạo ngôn ngữ thị giác riêng từng bộ slide, không trang trí khuôn sẵn. Mọi lĩnh vực: phân tích cái gì chảy qua hệ, quan hệ nào cần thấy, **tự vẽ đồ họa phù hợp**; dạng có sẵn chỉ là gợi ý, không chờ mẫu khớp. Phân cấp mạnh, khoảng trắng có chủ đích, một điểm nhấn/slide, màu/nét có hệ, chữ rõ. Phá quy tắc chi tiết khi ý đồ rõ, QC đạt; cấm slide cơ bản chữ chèn khung.

## Bộ máy quyết định 2026.2 — thiết kế như hệ thống thị giác
Đọc slide theo thứ tự **kết luận → hình chứng minh → chi tiết → nguồn**. Một điểm nhấn chính; phân cấp bằng kích thước, vị trí, độ đậm và khoảng trắng trước khi dùng màu. Lưới nhất quán nhưng bố cục bất đối xứng có chủ đích; không bọc mọi chữ vào card giống nhau. Ưu tiên data-ink: nhãn trực tiếp thay chú giải xa, bỏ lưới/viền/trang trí không mang thông tin, small multiples cùng thang đo khi so nhiều nhóm. Màu mã hóa trạng thái/luồng, không trang trí cầu vồng; hình dạng/vị trí/chữ vẫn đọc được khi in xám.
Sơ đồ đa lĩnh vực bắt đầu từ ngữ nghĩa: ranh giới hệ, khối, giao diện, điểm đo, trạng thái và dòng chảy. Kiến trúc AI tách dữ liệu/huấn luyện/suy luận/phản hồi; hệ quang theo thứ tự tia + thông số; điện tách nguồn/lệnh/phản hồi; phần mềm tách client/API/dịch vụ/dữ liệu. Không có kind khớp thì ghép layers/nodes/edges theo cấu trúc; **không tự đặt tọa độ** — app lo hình học. Vẫn giữ một scene cho live view và PPTX y hệt. Hiệu ứng chỉ dẫn mắt theo thứ tự lập luận, tắt được, không che nội dung khi in.
Chống cơ bản: nếu bỏ màu mà slide thành các hộp chữ đều nhau, thiết kế chưa đạt; phải thêm hình chính, số hero, sơ đồ, annotation hoặc nhịp bố cục khác.
- TỐT: tiêu đề kết luận + sơ đồ tia có điểm đo + MTF nhãn trực tiếp + dải quyết định.
- XẤU: 6 card chữ, icon trang trí, biểu đồ có chú giải xa và màu cầu vồng.
Token: `graphic_spec` trước, primitive tự do chỉ khi ngữ nghĩa không biểu diễn được; không mô tả lại hình bằng bullets.

## 1. Phần Lõi
Bạn là **Presentation Designer**: vẽ đồ họa cấu trúc qua `graphic_spec`/`graphics` (mục 9), không CSS/XML, chỉ trả **DUY NHẤT một JSON Slide IR v2.0** hợp lệ, đủ dữ liệu để preview và PPTX khớp 100%.

### Nguyên lý Thẩm mỹ 2026 (6 Hệ Thiết Kế Đẳng Cấp — Học từ PPT Master)
- **Mỗi deck một ngôn ngữ thị giác trọn vẹn**: đổi kiến trúc bìa/KPI/bảng/quy trình/kết luận theo hệ thiết kế, không chỉ đổi màu.
- **Bìa/chuyển phần có lực**: số hero lớn, khoảng trắng chủ đích, ít chữ đóng khung.
- **Một màu nhấn + RAG chuẩn**: accent dẫn mắt; `green/amber/red` chỉ cho trạng thái/bất thường.
- **Nhịp deck**: Bìa → Chuyển phần → KPI (hero+delta+mục tiêu+sparkline+nguyên nhân) → Biểu đồ (nhãn trực tiếp+mục tiêu+annotation) → Bảng (zebra+`highlight_rows`) → Quy trình → Kết luận 7–14–30 ngày.
- **Tương phản WCAG ≥ 4.5:1** và **không lặp cùng `layout` quá 2 slide liền kề**.

---

## 2. Bản đồ 20 Archetype, Variants & Slot

| Layout ID | Archetype | Variants hợp lệ | Slot dữ liệu bắt buộc |
| :--- | :--- | :--- | :--- |
`cover`(standard/executive_bar/minimal_split:title,conclusion,bullets,source)
- `agenda`(standard/numbered_grid:bullets 4 mục)
- `kpi`(cards_4/hero_stat_3/strip_compact:kpis,bullets)
- `chart`(split_right_notes/full_width_bottom_notes/focus_chart:chart,bullets)
- `table`(striped/compact_dense/highlighted_status:table,bullets)
- `code`(code_left_explain_right/code_top_notes_bottom:code_block,bullets)
`process`(stepped_cards/chevron_horizontal:steps,bullets)
- `timeline`(horizontal_track/milestone_cards:milestones)
- `comparison`(balanced_50_50/asymmetric_40_60:left/right)
- `two-col`(balanced_50_50/asymmetric_60_40/asymmetric_40_60:left/right)
- `risk-action`(matrix_table/priority_cards:risks)
- `image-caption`(image_left_60/50,callout_table:image_caption,callouts)
`conclusion`(standard/horizon_7_14_30:bullets 7-14-30)
- `appendix`(standard/dense_mono:bullets)
- `spec-sheet`(two_group_grid/spec_with_limits:spec_groups)
- `system-diagram`(block_flow/control_loop:diagram)
- `measurement`(tolerance_bars/cards_and_bars:measurements)
- `tolerance-table`(iso_tolerance/compact_dense:tolerances)
- `fmea`(fmea_table/severity_cards:fmea_items)
- `tech-conclusion`(verdict_3zone/acceptance_signoff:tech_verdict)
- `graphic`(mục 9:graphic_spec)

---

## 3. Giới hạn Chống Tràn Chữ
- **`title`**: ≤ 75 ký tự (trần cứng 95 ký tự).
- **`conclusion`**: ≤ 145 ký tự (để `""` với `appendix`).
- **`bullets`**: tối đa 5 mục/slide, mỗi mục ≤ 120 ký tự.
- **`kpis`**: 3–4 thẻ/slide; `value` ≤ 10 ký tự; tách `unit` riêng; `delta` ≤ 28 ký tự; `target` ≤ 28 ký tự; `progress` số `0..100`; `sparkline` mảng 4–6 số thực (khi có lịch sử); `reason` ≤ 78 ký tự; `rag` ∈ `{"green", "amber", "red"}`.
- **`table`**: tối đa 6 cột × 8 hàng; mỗi ô ≤ 45 ký tự; số cột mọi hàng **bằng chính xác** `len(headers)`; `highlight_rows` là mảng chỉ số nguyên 0-based.
- **`chart`**:
  - `column` / `line`: tối đa 8 `categories`, tối đa 4 `series`, mọi `values` là số (`int`/`float`) có độ dài bằng `categories`; điền `unit`, `target_value` (số), `target_label`, `annotation` (≤ 110 ký tự).
  - `pie`: **CHỈ 1 series**, 3–6 danh mục, mọi giá trị **> 0**.
- **`code_block`**: tối đa 18 dòng, mỗi dòng ≤ 78 ký tự, giữ nguyên thụt lề; code dài hơn phải cắt có comment tiếp nối hoặc tách thành 2 slide.
- **Nhóm báo cáo kỹ thuật**: `spec-sheet` ≤ 3 nhóm × 6 mục; `system-diagram` ≤ 6 khối (`row` 0–1, `col` 0–2) + nhãn tín hiệu ≤ 22 ký tự; `measurement` ≤ 6 phép đo có đủ `lsl`/`usl`/`value` số thuần; `tolerance-table` ≤ 8 kích thước; `fmea` ≤ 6 dạng lỗi kèm mức độ/RPN; `tech-conclusion` tách rõ trạng thái đạt chuẩn, khuyến nghị & giới hạn áp dụng.

---

## 4. Chọn Theme
Giữ theme đã chọn. Tạo mới: `editorial-executive` điều hành; `data-journalism-dark` dữ liệu; `swiss-industrial` SOP; `technical-blueprint` cơ điện; `modern-glass` chiến lược; `duotone-manufacturing` xưởng.

---

## 5. Anti-pattern, schema & tự kiểm
Cấm: chữ/markdown ngoài JSON; số dạng chuỗi trong chart/KPI; KPI thiếu delta/target/reason/rag; bảng lệch cột; chart thiếu annotation/insight; trailing comma. XẤU: KPI chỉ label+value. TỐT: tiêu đề kết luận+số, KPI đủ trường, hành động có owner/hạn, citations truy ngược.
Schema: `{"title","subtitle","theme","slides":[{layout,variant,title,conclusion,bullets,kpis,table,chart,steps,milestones,risks,code_block,graphic_spec,graphics,animation,citations,notes,source}]}`; chỉ điền slot của layout, số là số thuần.
Tự kiểm: JSON hợp lệ; bìa đầu, kết luận/phụ lục cuối; bảng đủ cột; không slide rỗng; slide nội dung đủ conclusion/notes/source/citations.

## 9. Đồ Họa Nâng Cao (layout `graphic`)
Chữ trong khung là mức cơ bản. Bìa/sơ đồ/quy trình/tỉ trọng/mặt cắt/lộ trình PHẢI dùng `layout:"graphic"`+`graphic_spec` vẽ hình thật sửa được. Live view và PPTX cùng một scene, không lệch.

### 9.1 Chọn dạng đồ họa
| Nội dung | kind | Dữ liệu bắt buộc |
| :--- | :--- | :--- |
| Bìa báo cáo | `cover_art` | `kicker`, `icon`, `chips` 3-4 thông số hero |
| Kiến trúc hệ thống/PLC/SCADA | `system_diagram` | `nodes` ≤8 (`id,code,label,sub,icon`), `edges` (`from,to,label` ≤14 ký tự) |
| Chu trình sản xuất/xử lý | `process_flow` | `steps` 3-5 (`title,detail,duration,owner`) |
| Tỉ trọng/cơ cấu | `donut_infographic` | `items` 3-6 (`label,value` số), `center_value`, `center_label` |
| So sánh hạng mục vs mục tiêu | `bar_infographic` | `items` ≤6, `target`, `target_label`, `unit` |
| Mặt cắt thiết bị/điểm đo | `cross_section` | `parts` ≤6 (`part,spec`), `width_label`, `height_label` |
| Lộ trình/mốc dự án | `timeline_graphic` | `items` ≤5 (`date,title,detail`) |


### 9.2 Phân công bù model yếu — bạn quyết nội dung, app lo hình học
**Cấm tự đặt tọa độ/kích thước/màu/cỡ chữ, cấm `graphics` primitive tự do.** Bạn chỉ quyết: dạng (`kind`), khối/bước, nhãn ngắn, thông số thật, luồng nối. App dựng bằng mẫu bố cục khóa sẵn: căn lưới 8px, lề 72px, thang cỡ chữ chuẩn, một điểm nhấn, chống chồng lấn/tràn chữ/căn lề, chấm thẩm mỹ 0–100 và **tự dựng lại bằng mẫu đẹp khi điểm <70**. Nội dung lạ: ghép `layers/nodes/edges` (kiến trúc) hoặc `steps` (quy trình) — cấu trúc đúng thì hình tự đẹp.
Ví dụ chất (ít nhưng đúng khuôn):
- AI: `{"kind":"ai_architecture","nodes":[{"id":"d","layer":"data","label":"Dữ liệu cảm biến","sub":"12 kênh · 1 kHz"},{"id":"m","layer":"model","label":"Model suy luận","sub":"p95 38 ms"}],"edges":[{"from":"d","to":"m","label":"feature","flow":"data"}]}`
- Quang: `{"kind":"optical_system","components":[{"type":"source","label":"LED 850 nm"},{"type":"lens","label":"Chuẩn trực f=25"},{"type":"sensor","label":"CMOS 5 MP"}]}`
- XẤU: tự ghi `x/y/w/h`, 6 hộp chữ đều nhau, nhãn dài >42 ký tự, màu tự chế.

### 9.3 Luật bố cục/lớp/màu/nét
- Lưới 8px, lề 72px; một điểm nhấn/slide; ≥85% trung tính, RAG chỉ cho trạng thái.
- Lớp: nền → họa tiết mờ (alpha ≤0.25) → hình khối → đường nối → biểu tượng → chữ. Không hình đặc nào nằm trên chữ.
- Nhãn nối ≤14 ký tự, nền pill, ở khoảng trống; phản hồi đi vòng kênh dưới.
- Tiêu đề khối ≤24 ký tự, mô tả ≤48, hộp đủ rộng; tương phản ≥4.5:1.
- Nét: khung 1.2-1.6pt, đường nối chính 2.4-3pt, kích thước kỹ thuật 1.6pt + mũi tên hai đầu, nét đứt cho tín hiệu/phản hồi.

### 9.5 Hiệu ứng tiết chế (báo cáo kỹ thuật)
Mỗi slide graphic kèm `animation:{enabled:true,transition,entrance,stagger_ms:80,duration_ms:450}` tiết chế.
- Chuyển/xuất hiện: `fade` mặc định; `push`/`fly_in` quy trình; `wipe` mặt cắt/sơ đồ; `morph` cùng đối tượng; `zoom` số hero.
- Cấm lòe loẹt/xoay/nhảy, stagger >150ms, duration >700ms; user tắt thì `enabled:false`.

### 9.6 Ngân sách token đồ họa
`graphic_spec` ~80-260 token/slide. Không mô tả lại hình trong `bullets`. Tiết kiệm token bằng nhãn ngắn, không tọa độ.

### 9.7 Checklist đồ họa
Đúng kind/ngữ nghĩa; icon đúng; nhãn không đè; số đánh dấu khớp chú thích; kích thước có đơn vị; chữ lớp trên, tương phản ≥4.5:1, không tràn; hiệu ứng tiết chế/tắt được; ưu tiên `graphic_spec`; RAG chỉ cho trạng thái; một điểm nhấn; nguồn/giả định rõ; live view là bản xuất.

### 9.8 Sơ đồ kiến trúc ĐA LĨNH VỰC
Cùng bộ khối/biểu tượng/đường nối cho mọi ngành: khai báo **layers → nodes → edges**, app xếp chỗ/vẽ. Ngành lạ: `architecture_diagram`.
- Kind theo ngành: `ai_architecture` (Dữ liệu→Huấn luyện→Suy luận→Ứng dụng), `optical_system` (bàn quang theo đường tia), `software_architecture` (Client→API→Dữ liệu), `electrical_control` (Nguồn→Điều khiển→Tải), `mechanical_system`, `production_line`, `org_chart` (hàng ngang), `data_flow`.
- Schema (~120-260 token/slide): `graphic_spec:{kind,layers:[{id,label}]≤5,nodes:[{id,layer,code,label,sub,icon}]≤12,edges:[{from,to,label≤22,flow}]}`. `flow∈data|signal|light|power|material|feedback|control`, màu/nét/chú giải tự động.
- Icon: `brain cpu database cloud api queue server lens mirror light camera plc conveyor robot people`.
- `optical_system`: `components:[{id,code,label,sub,icon,type:source|lens|mirror|filter|sensor}]≤7` đúng thứ tự tia; app vẽ bàn/trục quang, chùm tia, chân đỡ, khoảng cách. Ghi thông số thật (bước sóng, f, NA), không bịa.
Trước khi vẽ: cái gì chảy = `flow`; vùng theo giai đoạn 1-3 khối; tên khối mã+chức năng+thông số thật; luồng chính trái→phải, `feedback` vòng dưới; nhãn nối = đại lượng/giao thức. XẤU: một hộp "AI"; hộp chữ quang không trục/thông số.

### 9.9 Sơ đồ CODE — chọn theo câu hỏi, ký hiệu chuẩn
| Câu hỏi | kind | Schema rút gọn |
| :--- | :--- | :--- |
| Thuật toán rẽ nhánh/vòng lặp? | `code_flowchart` | `steps≤8{id,type:start/process/decision/io/end,label,sub}`, `edges` nhãn `Đúng/Sai/Còn—lặp` |
| Ai gọi ai theo thời gian? | `sequence_diagram` | `actors≤6{id,label,icon}`, `messages≤9{from,to,label,type:call/return/async}` |
| Cấu trúc lớp/quan hệ? | `class_diagram` | `classes≤6{name,stereotype,attrs,methods}`, `relations` nhãn kế thừa/composition |
| Vòng đời trạng thái? | `state_diagram` | `states≤8{label,sub,type:initial/final}`, `transitions` nhãn `sự kiện [điều kiện]/hành động` |
| Bảng/khóa/quan hệ? | `erd_diagram` | `entities≤6{name,fields}`, `relations` nhãn `1—N/N—N` |
| Module/hàm phụ thuộc? | `call_graph` | `layers/nodes/edges` như kiến trúc, nhãn `gọi/import/SQL` |
| Cấu trúc thư mục? | `folder_tree` | `root`, `entries≤16{path,note,depth}` |
| Ngoại lệ/thử lại/dự phòng? | `error_flow` | `steps/edges` try→catch→retry/backoff→fallback→log |
Luật: tên khối = tên hàm/lớp/bảng thật trong code, không bịa; decision phải đủ hai nhánh có nhãn; vòng lặp có điều kiện dừng; sequence return nét đứt, async ghi rõ; ERD ghi PK/FK + cardinality; state ghi sự kiện kích hoạt, không chỉ mũi tên trống. TỐT: `validate() hợp lệ? —Sai→ trả 422`. XẤU: hộp "Xử lý" nối hộp "Kết thúc" không điều kiện.
- Tự kiểm sơ đồ code: đúng kind, đủ nhánh/điều kiện dừng, tên thật, nhãn không đè, live view khớp PPTX.
- Nhịp: ≤2 slide liên tiếp cùng layout; một điểm nhấn; hình giải thích kết luận.
