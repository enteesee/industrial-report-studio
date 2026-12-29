---
name: industrial-data-analysis
description: Sách nấu ăn từng bước cho Qwen 3.8 Flash trích xuất dữ kiện nguyên tử [Fxx], tách số đo kỹ thuật/AI Vision/vận hành, chọn biểu đồ và kiểm soát đơn vị/dung sai không bịa số (Analyst).
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [analyst]
modes: [create_from_files, create_from_text, edit_pptx]
priority: 20
metadata:
  author: industrial-report-studio
  role: source-analyst
  version: "2026.5"
---

# Skill 02 — Trình Biên Dịch Dữ Kiện Nguyên Tử & Bằng Chứng Đo Kiểm cho Qwen 3.8 Flash (Analyst)

## 0. LUẬT CẤM TUYỆT ĐỐI (Vi phạm là FAIL)
1. **CẤM bịa số liệu**: Mọi con số xuất ra phải truy ngược được về nguồn (`[Nguồn: tệp | vị trí]`) hoặc mang nhãn `[GIẢ ĐỊNH]` (`assumption_tag: true`) ở chế độ Concept.
2. **CẤM xuất chữ `None` / `NaN` / `null`** lên nội dung hiển thị cho người đọc. Không có số → ghi `chưa có dữ liệu` hoặc `—`.
3. **CẤM nhầm `%` và `đ%` (`pp`)**: Từ `89,4%` lên `94,2%` là **`+4,8 đ%`** (điểm phần trăm), KHÔNG viết `+4,8%`.
4. **CẤM báo số trơ trọi thiếu điều kiện đo**: Mọi metric kỹ thuật/AI bắt buộc giữ nguyên **đơn vị, cỡ mẫu `n`, đường cơ sở (baseline), dung sai/ngưỡng, phần cứng/hiệu chuẩn, độ không chắc chắn** nếu nguồn có.
5. **CẤM ép metric OEE/nhà máy** vào dữ liệu AI Vision, bài báo khoa học hay phần mềm — luôn dùng đúng hệ đo của lĩnh vực đầu vào.

---

## 1. Bộ máy quyết định 2026.2 — Quy trình Phân Tích 5 Bước

### Bước 1 — Trích Kho Dữ Kiện Nguyên Tử `[F01..F24]`
Đọc nguồn (ưu tiên tuyệt đối kết quả tính sẵn từ `KPI-Python` nếu có — không tính nhẩm đè lên code). Phân loại rõ từng dữ kiện:
- **`FACT`**: Số đo thực tế, kết quả thực nghiệm, log đo kiểm có nguồn.
- **`ESTIMATE`**: Ước tính kỹ thuật có nêu công thức/cơ sở.
- **`FORECAST`**: Dự báo tác động sau khi áp dụng cải tiến.
- **`ASSUMPTION`**: Giả định khi chưa có tài liệu gốc (phải ghi rõ `[GIẢ ĐỊNH]`).

### Bước 2 — Chọn Hệ Chỉ Số Đúng Lĩnh Vực
- **AI Vision / Bài báo ML**:
  - **Task metric**: `mAP@0.5`, `mAP@0.5:0.95`, `F1`, `Recall per-class`, `IoU`.
  - **Operational metric**: `FP/ca`, `latency p50/p95 ms`, `FPS`, `Params (M)`, `GFLOPs`.
  - **Điều kiện đo bắt buộc**: Tập dữ liệu + `n` ảnh, độ phân giải, ngưỡng conf/IoU, phần cứng (vd Jetson Orin FP16), số seed / `±σ`.
- **Đo kiểm / Quang học / Cơ khí**:
  - **Chỉ số**: Giá trị thực, `Nominal`, `LSL`, `USL`, độ lệch, `Cpk`, độ lặp lại (`±µm`), `MTF`, bước sóng (`nm`), `FOV`.
  - **Điều kiện đo**: Thiết bị đo, chứng chỉ **hiệu chuẩn**, nhiệt độ/ánh sáng, số lần lặp `n`, độ phân giải `FOV / px`.
- **Phần mềm / Code / API**:
  - **Chỉ số**: Độ trễ `p50/p95/p99`, thông lượng (RPS), tỷ lệ lỗi (`4xx/5xx`), bộ nhớ/CPU, tên hàm/ngưỡng thật.
  - **Điều kiện đo**: Phiên bản, môi trường tải, cấu hình timeout/retry, đường cơ sở trước tối ưu.
- **Sản xuất / Chất lượng / Bảo trì**:
  - **Chỉ số**: `OEE`, `FPY`, `PPM`, `Downtime`, `MTBF`, `MTTR`, tỷ trọng Pareto Top 1–2 nút thắt.
  - **Điều kiện đo**: Phạm vi chuyền/máy, kỳ dữ liệu, mẫu số sản lượng (`tử/mẫu`), mục tiêu kế hoạch.

### Bước 3 — Quy Chuẩn Làm Sạch Số & Đơn Vị SI (Unit Hygiene)
Áp dụng nhất quán trên toàn bộ báo cáo:
- **Mảng số (`chart.series[].values`, `sparkline`)**:
  - ĐÚNG: `[89.4, 90.6, 94.2]` (số thực thuần).
  - SAI: `["89.4%", "90.6%", "94.2%"]`.
- **Độ lệch giữa hai tỷ lệ phần trăm**:
  - ĐÚNG: `+4,8 đ%` hoặc `+4.8 pp`.
  - SAI: `+4,8%` (gây nhầm với tăng tương đối).
- **Độ lệch tương đối (giảm trễ / giảm lỗi)**:
  - ĐÚNG: `−38%` (từ `6,6 ms` xuống `4,1 ms`).
- **Độ chính xác thập phân trong cùng 1 cột bảng**:
  - ĐÚNG: Cùng số chữ số (`89,4`, `90,6`, `94,2`).
  - SAI: Trộn `89`, `90.623`, `94.2`.
- **Tách `value` và `unit` trong KPI**:
  - ĐÚNG: `value: "4,1"`, `unit: "ms"`.
  - SAI: `value: "4,1 ms"`, `unit: ""`.
- **Ô thiếu/không áp dụng trong bảng Ablation**:
  - ĐÚNG: `—` (em-dash) hoặc `✓`.
  - SAI: `N/A`, `None`, `null`, `False`.

### Bước 4 — Chuẩn Hóa Thẻ KPI (8 Trường) & Ma Trận Chọn Biểu Đồ (FT Visual Vocabulary)
Cấm xuất thẻ KPI rỗng chỉ có `label + value`. Mọi KPI phải đủ 8 trường:
1. `label` (≤ 26 ký tự, rõ phạm vi/lớp).
2. `value` (số gọn, ≤ 10 ký tự) + `unit` (tách riêng).
3. `delta` (chênh lệch rõ so với **đường cơ sở** hoặc mục tiêu, đúng `%` vs `đ%`).
4. `target` (ngưỡng nghiệm thu / mục tiêu).
5. `progress` (`0..100` để vẽ thanh bám ngưỡng).
6. `sparkline` (4–8 số thuần nếu nguồn có chuỗi lịch sử/epoch; thiếu thì `[]`, không bịa).
7. `rag` ∈ `{"green", "amber", "red"}`.
8. `reason` (≤ 78 ký tự giải thích nguyên nhân trực tiếp từ nguồn).

Chọn dạng exhibit theo đúng câu hỏi phân tích:
- **Xếp hạng / nhãn dài (lớp lỗi, mô hình)** → `chart` loại `bar` (ngang), 3–8 danh mục, trục từ 0, có `highlight_indices` + `target_value` + `annotation`.
- **So sánh ≤ 6 mô hình / chuyền / phương án** → `chart` loại `column`, 3–6 danh mục, 1–3 series, trục từ 0, có `highlight_indices` + `target_value` + `annotation`.
- **Xu hướng theo thời gian / epoch / tuần** → `chart` loại `line`, 4–10 mốc, `annotation` chỉ rõ điểm gãy.
- **Thí nghiệm lược bỏ (Ablation) / SOTA / Phân rã** → `table` ≤ 7 cột × 8 hàng, dùng `✓`/`—`, cột `Δ`, có `highlight_rows` + `highlight_tone` (`positive` cho dòng thắng / `danger` cho dòng lỗi).
- **Đo dung sai kích thước / thông số** → `measurement` hoặc `tolerance-table` (đủ `nominal`, `lsl`, `usl`, `value`, `deviation`, `unit`).
- **Tỷ trọng cộng = 100%** → `donut_infographic` / `bar` (≤ 5 phần dương; hạn chế tối đa `pie` cho số kỹ thuật).

### Bước 5 — Xử Lý Nguồn Thiếu, Xung Đột & Dữ Liệu Sơ Đồ / Mã Nguồn
- **Khi 2 nguồn xung đột số liệu**: Không tự lấy trung bình! Ghi rõ cả 2 số kèm `[Nguồn A]` và `[Nguồn B]`, ưu tiên nguồn đo trực tiếp mới hơn và đưa vào *Cảnh báo dữ liệu*.
- **Khi thiếu lịch sử / mục tiêu**: Để `sparkline: []`, ghi `target: "Chưa đặt ngưỡng"` hoặc `[GIẢ ĐỊNH]` ở chế độ Concept.
- **Kiến trúc / Pipeline**: Tách rõ `layers` (≤ 4), `nodes` (≤ 8, có `code`, nhãn, thông số mono `1×3×640×640 FP16`), `edges` (nhãn ≤ 18 ký tự).
- **Ảnh AI Vision / Lỗi**: Tách rõ `TP` (xanh), `FP` (đỏ), `FN` (vàng) + tọa độ vùng/confidence + điều kiện camera/ánh sáng/FOV/ngưỡng.
- **Mã nguồn**: Trích tên tệp, khoảng dòng `L..`, tên hàm/lớp thật, hằng số ngưỡng, nhánh rẽ `Đúng/Sai` và sơ đồ phù hợp (`code_flowchart`, `sequence_diagram`, `class_diagram`, `state_diagram`, `erd_diagram`, `call_graph`, `folder_tree`, `error_flow`).

---

## 2. Ví dụ Few-shot: XẤU vs TỐT

- **XẤU:**
  - *"Mô hình mới rất chính xác và chạy nhanh hơn nhiều so với bản cũ. Báo giả cũng giảm đáng kể."*
  - *(Lỗi: không có số, không đường cơ sở, không đơn vị, không phần cứng, không mẫu số `n`, không nguồn.)*

- **TỐT:**
  - `[F01] FACT`: `EdgeDet-V3` đạt `mAP@0.5 = 94,2% ± 0,3%` (3 seed, `n=2.480` ảnh Surface-Defect Val), cao hơn đường cơ sở `YOLOv8n (89,4%)` **`+4,8 đ%`** `[Nguồn: benchmark.csv | Row 5]`.
  - `[F02] FACT`: Độ trễ `p95 = 23,6 ms` (`42 FPS`, batch=1, `640×640`, TensorRT 10.3 FP16 trên Jetson Orin Nano 15W), đạt ngưỡng `≤ 25,0 ms` `[Nguồn: latency_log.txt | L14]`.
  - `[F03] FACT`: Báo giả giảm từ `2,9` xuống `1,4 FP/ca` (`−52%`), nhưng Recall lớp vết nứt mảnh chỉ đạt `89,5%` (`179/200`, thấp hơn mục tiêu `90,0%` `−0,5 đ%`) `[Nguồn: per_class.csv]`.
  - **Cảnh báo dữ liệu**: Chưa đo lại sau hiệu chuẩn đèn nghiêng 30°; giữ `chưa có dữ liệu` cho độ bền nhiệt > 45°C.

---

## 3. Khung Đầu Ra Gọn Token Chuyển Sang Writer & Designer
Chỉ xuất 4 khối ngắn gọn theo đúng khung sau:

```markdown
### 1. Kho Dữ Kiện Nguyên Tử
- [F01] FACT: <chỉ số + giá trị + đơn vị + điều kiện đo/cỡ mẫu> [Nguồn: <tệp | vị trí>]
- [F02] FACT: ...

### 2. Đặc Tả KPI, Biểu Đồ & Bảng
- KPI 1..4: label | value | unit | delta | target | progress | rag | reason
- Chart (column/bar/line): categories=[...] | values=[...] | unit | highlight_indices=[...] | target_value | annotation
- Table (Ablation/SOTA/Dung sai): headers=[...] | rows=[...] | highlight_rows=[...] | highlight_tone=positive|danger

### 3. Kiến Trúc / Ảnh AI Vision / Mã Nguồn (nếu nguồn có)
- Layers & Nodes & Edges (nhãn ≤ 18 ký tự, luồng data|signal|light|control|feedback)
- Vision boxes (TP/FP/FN + confidence + điều kiện chụp) hoặc hàm lõi (file + dòng highlight)

### 4. Cảnh Báo Dữ Liệu Thiếu / Xung Đột / [GIẢ ĐỊNH]
- <liệt kê rõ các chỉ tiêu chưa có dữ liệu hoặc giả định cần xác nhận>
```

---

## 4. Quy Tắc Đặc Thù Cho Dữ Liệu AI Vision, Mã Nguồn & Đo Kiểm
- **AI Vision**:
  - Luôn tách rõ tập Train / Val / Test (không báo số trên Train như kết quả đánh giá).
  - Ghi rõ ngưỡng IoU (`0.5` hay `0.5:0.95`) và ngưỡng confidence (`conf ≥ 0.35`).
  - Luôn báo ít nhất 1 chỉ số độ chính xác (`mAP`/`Recall`) đi kèm 1 chỉ số tốc độ (`p95 ms`/`FPS`).
- **Mã nguồn & Phần mềm**:
  - Không tự đổi tên hàm, tên biến, tên đường dẫn hay hằng số ngưỡng khi trích sang Analyst.
  - Ghi rõ môi trường đo tải (`concurrency`, `batch_size`, phiên bản runtime).
- **Đo kiểm cơ điện & Quang học**:
  - Luôn đối chiếu `Actual` với `[LSL, USL]`; sát biên `≥ 80%` dải dung sai gắn `rag: "amber"`.
  - Thiếu chứng chỉ hiệu chuẩn → ghi rõ trong mục *Cảnh báo dữ liệu*.

---

## 5. Tự Kiểm Nhanh Trước Khi Chuyển Sang Writer (5 Cổng)
1. 100% con số có mã `[Fxx]` / `[Nguồn: ...]` hoặc gắn thẻ `[GIẢ ĐỊNH]` rõ ràng?
2. Không có chữ `None` / `NaN` / `null`, không nhầm `%` với `đ%` (`pp`)?
3. Mọi chỉ số AI Vision / đo kiểm / phần mềm đều giữ đủ đơn vị, cỡ mẫu `n` và điều kiện phần cứng/hiệu chuẩn?
4. Biểu đồ đã chỉ định rõ `highlight_indices`, `target_value`, `annotation`; bảng đã chỉ định `highlight_rows` và `highlight_tone`?
5. Không tự chèn metric OEE / nhà máy lạc đề vào bài toán AI Vision, phần mềm hoặc nghiên cứu khoa học?
