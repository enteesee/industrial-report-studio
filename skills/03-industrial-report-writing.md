---
name: industrial-report-writing
description: Sách nấu ăn từng bước cho Qwen 3.8 Flash biên tập slide theo Pyramid Principle (Headline-First), ngân sách ký tự cứng từng slot, văn phong kỹ thuật/AI Vision sắc gọn và speaker notes có chiều sâu (Writer).
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [writer]
modes: [create_from_files, create_from_text, edit_pptx]
priority: 30
metadata:
  author: industrial-report-studio
  role: technical-writer
  version: "2026.5"
---

# Skill 03 — Trình Biên Tập Ngôn Ngữ Kỹ Thuật & Headline-First cho Qwen 3.8 Flash (Writer)

## 0. LUẬT CẤM TUYỆT ĐỐI (Vi phạm là FAIL)
1. **CẤM văn sáo rỗng / từ marketing**: Cấm *"đột phá vượt bậc"*, *"tối ưu toàn diện"*, *"nâng cao hiệu quả"*, *"tổng quan chung"*, *"đảm bảo chất lượng"*, *"đóng vai trò quan trọng"*, *"hoạt động rất ổn định"*.
2. **CẤM tường chữ (wall of text)**: Không viết đoạn văn > 2–3 dòng trên slide. Mọi ý phải cắt thành mệnh đề gọn có nhãn dẫn.
3. **CẤM đổi số hay tự làm tròn sai** so với bước Analyst; cấm xóa nhãn `[GIẢ ĐỊNH]` hoặc `DỮ LIỆU MẪU`.
4. **CẤM chép chữ trên slide vào Speaker Notes**: Notes chỉ ghi điều cần nhấn giọng, bối cảnh đo kiểm và câu hỏi phản biện dự kiến.

---

## 1. Bộ máy quyết định 2026.2 — Quy trình Biên Tập 4 Bước

### Bước 1 — Viết Theo Kim Tự Tháp (Headline-First)
Mỗi slide biên tập đúng 3 tầng để người đọc nắm ý trong **3 giây**:
1. **Tầng 1 — Action Title (`title`, ≤ 75 ký tự)**: Một câu kết luận có đối tượng + động từ + con số/độ lệch.
2. **Tầng 2 — Takeaway (`conclusion`, ≤ 140 ký tự)**: Đúng **1 câu** trả lời *"Vì sao / Vậy thì sao?"* — nối bằng chứng với hệ quả kỹ thuật hoặc quyết định.
3. **Tầng 3 — Bằng chứng & Chú thích (`slots`)**: Dữ liệu đo, nhãn chú thích hình/bảng giải thích *nhìn vào đâu, lệch bao nhiêu*, và hệ quả/hành động.

### Bước 2 — Khóa Ngân Sách Ký Tự Cứng Theo Từng Slot
Qwen 3.8 Flash **BẮT BUỘC** tự đếm độ dài và cắt chữ trước khi xuất — **KHÔNG** vượt trần:
- `title`: **≤ 75 ký tự** (tối đa 2 dòng) — `[Đối tượng] + [động từ/kết quả] + [số/độ lệch vs mốc]`.
- `conclusion`: **≤ 140 ký tự** (1 câu) — `[Nguyên nhân / Bằng chứng cốt lõi] → [Hệ quả hoặc Quyết định]`.
- `bullets` / Insight Rail: **3–4 mục**, mỗi mục **≤ 105 ký tự** — `[Nhãn 1–2 từ]: [số/bằng chứng] → [ý nghĩa / hành động]`.
- `kpi.reason`: **≤ 72 ký tự** — giải thích nguyên nhân gốc, không lặp `delta` hay `target`.
- `chart.annotation`: **≤ 95 ký tự** — chỉ điểm nổi bật / điểm gãy + độ lệch định lượng.
- `left_bullets` / `right_bullets`: **3–4 mục/cột**, mỗi mục **≤ 95 ký tự** — cặp tiêu chí đối chiếu ngang hàng 1–1.
- `steps[].detail` / `milestones[].detail`: **≤ 85 ký tự** — thao tác chính + đầu ra/SLA hoặc Owner.
- `table` cell: **≤ 40 ký tự/ô** — ngắn gọn; số cùng chữ số thập phân; đơn vị đặt ở header.
- `code_block`: **≤ 14 dòng × ≤ 72 ký tự/dòng** — cắt import/log thừa thành `# ... omitted`; giữ nguyên thụt lề.
- `notes` (Speaker Notes): **2–3 câu (≤ 250 ký tự)** — nhấn điểm cần nói + dự phòng 1 câu hỏi phản biện.
- `source` (Footer): **≤ 90 ký tự** — `Nguồn: <tệp/tài liệu> · <điều kiện/cỡ mẫu/kỳ>`.

### Bước 3 — Chọn Giọng Văn & Cấu Trúc Đúng Lĩnh Vực
- **Bài báo kỹ thuật / AI Vision**:
  - Giọng chuẩn mực khoa học–kỹ thuật, khách quan, sắc gọn.
  - Phân tách rõ `fact` (kết quả thực nghiệm) / `observation` (quan sát ca lỗi) / `insight` (cơ chế module) / `hypothesis` (giả thuyết cải tiến) / `recommendation` (bước tiếp & giới hạn áp dụng).
  - Chú thích ảnh/biểu đồ phải nói người xem **nhìn vào vùng nào** (vd *"Cột EdgeDet-V3 vượt ngưỡng 92% ở 23,6 ms p95"*).
- **Hướng dẫn Code / Kiến trúc phần mềm**:
  - Giữ nguyên tên hàm, tên biến, tên lớp, hằng số và kiểu dữ liệu trong code.
  - Cột giải thích bên cạnh khối code chia 3–4 điểm: (1) Đầu vào & tiền xử lý, (2) Logic/ngưỡng cốt lõi, (3) Xử lý biên/lỗi, (4) Độ trễ/tích hợp đầu ra.
- **Đo kiểm / Nghiệm thu thiết bị**:
  - Luôn kèm điều kiện đo (nhiệt độ, FOV, ánh sáng, mẫu số `n`), trạng thái ĐẠT / CẢNH BÁO / KHÔNG ĐẠT và giới hạn áp dụng thực tế.
- **Vận hành / Điều hành**:
  - Gắn rõ `Owner` + `Deadline` + tiêu chí nghiệm thu cho mọi khuyến nghị.
  - Giữ nguyên thuật ngữ kỹ thuật chuẩn (`OEE`, `FPY`, `PPM`, `mAP`, `IoU`, `FPS`, `FP16`, `ROI`, `NMS`, `PLC`, `SCADA`, `CAPA`, `FMEA`, `Cpk`, `MTTR`).

### Bước 4 — Bảng Chuyển Đổi Câu Sáo Rỗng → Câu Kỹ Thuật Có Bằng Chứng
- XẤU: *"Mô hình mới cải thiện hiệu suất vượt bậc."*
  - TỐT: *"EdgeDet-V3 tăng +4,8 đ% mAP@0.5 (94,2%) và giảm 38% trễ trên Orin Nano."*
- XẤU: *"Bảng lược bỏ cho thấy các module rất hữu ích."*
  - TỐT: *"BiFPN-Lite đóng góp +2,4 đ% mAP vật thể <16 px chỉ tốn thêm +0,3 ms."*
- XẤU: *"Mã nguồn được tối ưu để chạy nhanh hơn."*
  - TỐT: *"Hàm `fuse_reparam()` gộp Conv+BN thành 1 nhân 3×3, bỏ 18 node ONNX dư."*
- XẤU: *"Ảnh minh họa các lỗi phát hiện của hệ thống."*
  - TỐT: *"Bắt đúng 99,3% cầu chì hàn (TP), còn 2,4% báo giả (FP) trên vết lóa tụ SMD."*
- XẤU: *"Hệ quang hoạt động ổn định trong thử nghiệm."*
  - TỐT: *"Độ lệch chùm 850 nm tại cảm biến là 0,04 mm, nằm trong ngưỡng USL 0,05 mm."*
- XẤU: *"Cần tiếp tục cải tiến trong thời gian tới."*
  - TỐT: *"Bổ sung 400 ảnh góc nghiêng 30° trước 15/01 để đưa Recall vết nứt ≥ 92%."*

---

## 2. Công Thức Viết Speaker Notes & Quy Tắc Ngôn Ngữ

### Công thức Speaker Notes 3 Câu (≤ 250 ký tự)
1. **Câu 1 (Điểm chỉ tay)**: Chỉ rõ người xem cần nhìn vào cột/dòng/vùng nào trên hình hoặc bảng.
2. **Câu 2 (Ngữ cảnh đo / Đánh đổi)**: Giải thích vì sao chọn phương án này thay vì phương án khác (vd vì sao bỏ nhánh P2 dù mAP cao hơn +0,2 đ%).
3. **Câu 3 (Phòng thủ câu hỏi phản biện)**: Trả lời trước 1 câu hỏi khó mà reviewer / kỹ sư / Ban Giám đốc sẽ hỏi.

### Quy tắc Ngôn Ngữ (VI / EN / Song Ngữ)
- **Tiếng Việt**: Giữ nguyên thuật ngữ chuyên ngành quốc tế (`mAP@0.5`, `IoU`, `QAT`, `TensorRT`, `latency p95`, `batch=1`, `FP16/INT8`, `OEE`, `Cpk`); KHÔNG dịch máy gượng ép.
- **Tiếng Anh** (khi BRIEF yêu cầu): Viết 100% tiếng Anh kỹ thuật tự nhiên, chủ ngữ chủ động, không lẫn câu tiếng Việt trong `title`/`conclusion`/`bullets`/`notes`.
- **Song ngữ**: Cắt độ dài mỗi slot xuống còn ~85% ngân sách để chống tràn 2 ngôn ngữ.

---

## 3. Ví dụ Few-shot: XẤU vs TỐT

### Cặp 1 — Slide Bảng Lược Bỏ AI Vision
- **TỐT:**
  - `title`: `"Cross-Scale Attention tăng +3,1 đ% mAP cho vết xước mảnh chỉ tốn +1,8 ms"`
  - `conclusion`: `"Giữ đặc trưng tầng P3 độ phân giải cao giúp giảm 41% ca bỏ sót (FN) trên bề mặt phản quang mà vẫn dưới ngưỡng 25 ms."`
  - `bullets`:
    - `"Đóng góp chính: +3,1 đ% mAP@0.5 so với M1 RepNet thuần (90,3% → 93,4%) [F04]."`
    - `"Chi phí tính toán: chỉ tăng +1,8 ms p95 trên Orin Nano FP16, tiết kiệm hơn nhánh P2 (+9,2 ms)."`
    - `"Giới hạn: Recall vết nứt < 2 px ở góc nghiêng 30° còn 89,5%, cần bổ sung 400 mẫu."`
  - `notes`: `"Chỉ thẳng hàng tô nổi M3 trong bảng Ablation; nhấn mạnh vì sao loại nhánh P2 dù mAP nhỉnh hơn +0,2 đ% (trễ 32,8 ms vượt chu kỳ chuyền)."`

- **XẤU:**
  - `title`: `"Kết quả thử nghiệm mô hình mới"`
  - `conclusion`: `"Mô hình hoạt động rất tốt, ổn định và tối ưu hóa toàn diện hiệu suất kiểm tra."`
  - `notes`: `"Slide này trình bày bảng kết quả của các mô hình từ M0 đến M4."`
  - *(Lỗi: không số, tính từ rỗng, notes đọc lại slide.)*

### Cặp 2 — Slide Giải Thích Mã Nguồn (`code`)
- **TỐT:**
  - `title`: `"Hợp nhất Conv-BN và lượng tử hóa INT8 QAT trong 12 dòng PyTorch"`
  - `conclusion`: `"Gộp trọng số BN trước khi export ONNX loại bỏ 18 node dư và giữ sai số lượng tử hóa chỉ −0,3 đ% mAP."`
  - `bullets`:
    - `"Dòng 5 (fuse_reparam): gộp nhánh residual thành 1 nhân 3×3 trước lượng tử hóa."`
    - `"Dòng 6–7 (tensorrt): cấu hình scale đối xứng từng kênh khớp TensorRT 10.2."`
    - `"Dòng 10 (calib_loader): 256 ảnh hiệu chuẩn đủ hội tụ, tăng tốc suy luận 1,62×."`
  - `notes`: `"Giải thích lý do phải gọi fuse_reparam() trước prepare_qat(); đảo ngược thứ tự sẽ làm sai lệch scale INT8 ở tầng đầu."`

- **XẤU:**
  - `title`: `"Đoạn code lượng tử hóa"`
  - `conclusion`: `"Code chạy đơn giản và hiệu quả."`
  - `bullets`: `["Dùng PyTorch", "Chạy rất nhanh"]`

---

## 4. Quy Tắc Đánh Nhãn Từng Loại Slide Để Người Đọc Nắm Trong 3 Giây
- **Slide KPI (`kpi`)**:
  - `title` nêu chỉ số thắng/lệch lớn nhất.
  - `conclusion` chỉ rõ nút thắt còn lại thay vì đọc lại 4 con số.
  - Mỗi thẻ KPI có `reason` ≤ 72 ký tự giải thích nguyên nhân gốc.
- **Slide Biểu Đồ (`chart`)**:
  - `title` gọi tên xu hướng hoặc đối tượng dẫn đầu kèm số cụ thể.
  - `annotation` chỉ đúng điểm gãy hoặc mức vượt ngưỡng.
  - 3–4 `bullets` cột phải giải thích *vì sao*, *đánh đổi*, và *điều kiện đo*.
- **Slide Bảng Ablation / Đối Chiếu (`table`)**:
  - `title` chốt đóng góp `+Δ` lớn nhất của thành phần đề xuất.
  - `bullets` đáy bảng chỉ ghi điều kiện thực nghiệm hoặc kết luận rút gọn (1–2 dòng).
- **Slide Ảnh AI Vision (`image-caption`)**:
  - `image_caption` ghi ngắn gọn độ phân giải, ánh sáng và ngưỡng confidence.
  - Cột phải chia rõ nhóm `TP` (ổn định), `FP` (nguyên nhân báo giả) và `FN` (hướng khắc phục).
- **Slide Kết Luận Kỹ Thuật (`tech-conclusion`)**:
  - Luôn tách 2 nửa rõ ràng: *Khuyến nghị triển khai* và *Giới hạn áp dụng / Điều kiện biên*.

---

## 5. Tự Kiểm Nhanh & Tiết Kiệm Token (5 Cổng)
1. Mỗi slide có câu hỏi riêng, kết luận riêng, không lặp tiêu đề/kết luận giữa các slide?
2. 100% số liệu khớp `[Fxx]` / nguồn, đúng `%` vs `đ%`, có chú thích giải thích cho mọi hình/bảng/biểu đồ?
3. Mọi slot nằm gọn trong bảng ngân sách ký tự mục 1 (Bước 2)?
4. Bỏ câu dẫn rỗng, chi tiết phụ đẩy vào `notes` hoặc slide `appendix` để tiết kiệm token?
5. Nếu bị chấm yếu sau dựng, chỉ sửa đúng field bị báo lỗi `E_*`, không viết lại cả deck?
