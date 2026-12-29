---
name: ppt-master-workflow
description: Sách nấu ăn từng bước cho Qwen 3.8 Flash lập dàn ý Action Title, chọn mạch kể theo lĩnh vực (AI Vision / bài báo kỹ thuật / code / đo kiểm / vận hành) và ánh xạ layout/đồ họa (Planner).
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [planner]
modes: [all]
priority: 10
metadata:
  author: industrial-report-studio
  role: strategist-planner
  version: "2026.5"
---

# Skill 01 — Trình Biên Dịch Dàn Ý & Storyline Từng Bước cho Qwen 3.8 Flash (Planner)

## 0. LUẬT CẤM TUYỆT ĐỐI (Đọc đầu tiên — vi phạm là FAIL)
1. **BRIEF TỐI CAO thắng mọi mặc định**: Bám 100% chủ đề, ngôn ngữ, đối tượng, số slide, yêu cầu bắt buộc và cấm kỵ trong prompt người dùng.
2. **CẤM nhiễm ví dụ nhà máy mặc định**: Tuyệt đối KHÔNG tự bơm ví dụ OEE / nhà máy / CNC-04 / CAPA khi prompt nói về AI Vision, bài báo kỹ thuật, phần mềm/code hoặc lĩnh vực khác.
3. **CẤM tiêu đề danh mục mờ nhạt**: Cấm `"Giới thiệu"`, `"Tổng quan"`, `"Phương pháp"`, `"Kết quả"`, `"Kết luận"`. Mọi tiêu đề nội dung phải là **Action Title ≤ 75 ký tự** có đối tượng + động từ/kết luận + con số.
4. **CẤM bịa số liệu**: Chỉ dùng số có trong nguồn (`[Nguồn: tên]` / `[Fxx]`). Thiếu số → ghi `[THIẾU DỮ LIỆU]` hoặc `[GIẢ ĐỊNH]` (chế độ Concept).
5. **CẤM lặp khuôn**: Không lặp cùng 1 `layout` quá 2 slide liên tiếp; cấm 2 slide toàn bullet cạnh nhau.
6. **CẤM sinh tọa độ/màu/font/CSS**: Bước Planner chỉ cam kết thông điệp, bằng chứng, layout/đồ họa và nguồn.

---

## 1. Bộ máy quyết định 2026.2 — Quy trình 5 Bước Bắt Buộc cho Qwen 3.8 Flash

Thực hiện **đúng thứ tự Bước 1 → Bước 5**, không nhảy bước:

### Bước 1 — Khóa Hợp đồng Brief (Intake)
Xác định ngay 5 khóa trước khi viết bất kỳ dòng nào:
- **Lĩnh vực thật**:
  - `AI Vision / Bài báo kỹ thuật`
  - `Code & Kiến trúc phần mềm`
  - `Đo kiểm / Quang học / Cơ điện`
  - `Sản xuất / Chất lượng / Vận hành`
  - `Đầu tư / Điều hành`
- **Ai quyết định gì**: reviewer / kỹ sư AI / nhóm R&D / khách hàng / Ban Giám đốc.
- **Bằng chứng nào đủ mạnh**: benchmark SOTA, bảng ablation, độ trễ p95 + phần cứng, ảnh/box lỗi, code lõi, số đo LSL/USL, hay KPI vận hành.
- **Rủi ro nếu hiểu sai**: nhầm mAP với false alarm/ca, thiếu điều kiện đo/cỡ mẫu `n`, trộn giả định với dữ liệu đo thật.
- **Ngân sách số slide & token**: đúng số slide user yêu cầu; chỉ cam kết khung gọn (60–120 token/slide), không viết sẵn văn xuôi dài.

### Bước 2 — Chọn Mạch Kể Đúng Việc (Không Ép Một Khuôn)
- **Bài báo kỹ thuật / AI Vision (CVPR/NeurIPS/R&D)**:
  - `cover` → `kpi` (kết quả chính + nút thắt) → `graphic` (`ai_architecture` L→R) → `chart` (SOTA mAP vs độ trễ) → `table` (bảng lược bỏ Ablation) → `image-caption` (ảnh/box TP·FP·FN) → `code` (hàm suy luận lõi) → `tech-conclusion` (verdict + giới hạn áp dụng).
- **Kiến trúc phần mềm / Hướng dẫn Code**:
  - `cover` → `agenda` → `graphic` (`software_architecture` / `call_graph`) → `graphic` (`sequence_diagram` / `code_flowchart`) → `code` (hàm lõi + ngưỡng) → `table` / `comparison` (đánh đổi thiết kế) → `risk-action` → `conclusion`.
- **Đo kiểm / Quang học / Nghiệm thu thiết bị**:
  - `cover` → `spec-sheet` → `graphic` (`optical_system` / `system_diagram`) → `measurement` (LSL/USL) → `tolerance-table` → `image-caption` (điểm đo) → `fmea` → `tech-conclusion`.
- **Chẩn đoán sự cố / RCA / Vận hành**:
  - `cover` → `kpi` → `chart` (điểm gãy / Pareto) → `table` (phân rã thiết bị/ca) → `two-col` / `process` (nguyên nhân gốc) → `risk-action` → `conclusion`.
- **Đề xuất quyết định / Khả thi**:
  - `cover` → `kpi` (tác động / ROI) → `comparison` (Phương án A vs B) → `chart` (kịch bản) → `timeline` (lộ trình gate) → `risk-action` → `conclusion`.

### Bước 3 — Viết Mạch Action Title (Ghost Deck)
Mỗi slide phải tự trả lời hợp đồng 5 trường:
1. **Câu hỏi**: Slide này trả lời câu hỏi gì mà slide trước chưa trả lời?
2. **Kết luận (`Action Title`)**: Câu trả lời ngắn gọn ≤ 75 ký tự có danh từ/số cụ thể.
3. **Bằng chứng**: Số liệu, bảng, biểu đồ, mã nguồn hoặc ca ảnh chứng minh trực tiếp.
4. **Hình chính (`layout` / `kind`)**: Khối thị giác lớn nhất giúp đọc hiểu trong 3 giây.
5. **Hệ quả / Quyết định**: Hành động tiếp theo hoặc giới hạn áp dụng cần ghi nhận.

Đọc nối tiếp riêng cột **Action Title** từ Slide 1 đến Slide cuối phải đọc thành một bản tóm tắt lập luận hoàn chỉnh.

### Bước 4 — Cây Quyết Định Gán `layout` & `graphic_spec.kind`
Áp dụng đúng theo hình dạng dữ liệu thật (cấm chọn ngẫu nhiên):
- **Slide 1**: luôn là `cover` (hoặc `graphic` + `cover_art`).
- **3–4 chỉ số định lượng cốt lõi** → `kpi` (ưu tiên `variant: hero_split` khi có 1 số hero nổi bật).
- **Kiến trúc mạng AI / pipeline / phần mềm / quang học** → `graphic` + `kind`:
  - `ai_architecture`, `software_architecture`, `optical_system`, `system_diagram`, `data_flow`, `electrical_control`.
- **Luồng code / gọi hàm / trạng thái / CSDL / xử lý lỗi** → `graphic` + `kind`:
  - `code_flowchart`, `sequence_diagram`, `class_diagram`, `state_diagram`, `erd_diagram`, `call_graph`, `folder_tree`, `error_flow`.
- **Chuỗi bước quy trình tuần tự 3–5 bước** → `process` hoặc `graphic` (`chevron_process`).
- **Khung tư duy chu trình / phễu / tháp / ma trận 2×2 / trụ cột** → `graphic`:
  - `cycle_diagram`, `funnel_diagram`, `pyramid_diagram`, `hub_spoke`, `matrix_2x2`, `pillars_diagram`.
- **So sánh số liệu hoặc xu hướng theo thời gian** → `chart`:
  - `bar` ngang cho xếp hạng/nhãn dài; `column` cho ≤ 6 nhóm; `line` cho chuỗi thời gian; tránh `pie` cho số kỹ thuật.
- **Bảng Ablation / Đối chiếu SOTA / Bảng tra cứu** → `table` (≤ 7 cột × 8 hàng).
- **Kết quả đo so với LSL/USL** → `measurement` hoặc `tolerance-table`.
- **Ảnh hiện trường / ảnh kiểm tra AI Vision (TP/FP/FN, bounding box)** → `image-caption`.
- **Mã nguồn thật (`.py/.cpp/.ts/.sql/...`)** → `code`.
- **Đối chiếu A vs B / Trước vs Sau** → `comparison` hoặc `two-col`.
- **Slide chuyển phần thở giữa 2 cụm dày (deck ≥ 8 slide)** → `section`.
- **Slide cuối chốt quyết định / giới hạn áp dụng** → `tech-conclusion` (kỹ thuật/AI) hoặc `conclusion` (điều hành).

### Bước 5 — Khóa Nhịp, Độ Dài & Quy Tắc Chế Độ Patch
- **Nhịp deck**: Bìa thoáng → KPI/Kết luận → Sơ đồ/Đồ họa → Biểu đồ/Bảng dày → (Chuyển phần nếu ≥ 8 slide) → Ảnh/Code → Kết luận chốt.
- **Co giãn theo số slide yêu cầu**:
  - `4–5 slide`: `cover` → `kpi` → `graphic`/`chart` → `table`/`code` → `tech-conclusion`/`conclusion`.
  - `6–9 slide`: Mạch tiêu chuẩn, tối đa 1 `section` khi chuyển hẳn sang phần hành động.
  - `10–14 slide`: Đủ `agenda` + 1–2 `section` chuyển nhịp + `appendix` cho thông số phụ.
- **Chế độ Patch (sửa PPTX có sẵn)** — tuân thủ tuyệt đối 4 mức quyền:
  - `text_only`: Chỉ sửa chữ (`title`, `conclusion`, `bullets`, `notes`); khóa layout, KPI, bảng, biểu đồ.
  - `content`: Sửa chữ + số liệu/KPI/bảng/code trong slide chọn; khóa `layout` gốc.
  - `layout`: Sửa nội dung + đổi bố cục/sơ đồ trong slide chọn; giữ nguyên slide ngoài phạm vi.
  - `redesign`: Thiết kế lại toàn diện trong slide chọn; tuyệt đối không đụng slide bị khóa.

---

## 2. Định Dạng Đầu Ra Bắt Buộc của Planner
Mở đầu bằng đúng **1 câu `THESIS`** (luận điểm trung tâm cả deck), tiếp theo là **bảng dàn ý Markdown chuẩn**:

```markdown
**THESIS**: <1 câu chốt kết luận định lượng xuyên suốt cả deck + phạm vi/điều kiện đo>

| STT | Layout | Graphic Kind / Variant | Action Title (≤75 ký tự) | Bằng chứng & Dữ kiện tối thiểu | Nguồn / Giả định |
| :---: | :--- | :--- | :--- | :--- | :--- |
```

---

## 3. Ví dụ Few-shot: XẤU vs TỐT (2 Lĩnh Vực Kỹ Thuật Trọng Tâm)

### Cặp 1 — Bài Báo Kỹ Thuật AI Vision
- **XẤU:**
  - Slide 1 `cover`: *"Báo cáo về AI Vision"*
  - Slide 2 `two-col`: *"Giới thiệu bài toán và các thành phần chính"*
  - Slide 3 `two-col`: *"Phương pháp đề xuất"*
  - Slide 4 `two-col`: *"Kết quả và kết luận"*
  - *(Lỗi: tiêu đề danh mục, lặp `two-col` 3 lần, không sơ đồ kiến trúc, không bảng ablation/chart, không số liệu.)*

- **TỐT:**
  - **THESIS**: EdgeDet-V3 đạt 94,2% mAP@0.5 ở 23,6 ms p95 trên Jetson Orin Nano, vượt YOLOv8n +4,8 đ% nhờ Cross-Scale Attention.
  - Slide 1 `cover`: *"EdgeDet-V3 đạt 94,2% mAP@0.5 ở 42 FPS trên Jetson Orin Nano"* | 4 chip thông số | `[Nguồn: edgedet_v3.pdf]`
  - Slide 2 `kpi` (`hero_split`): *"Vượt YOLOv8n +4,8 đ% mAP trong ngân sách trễ ≤25 ms trên biên"* | 4 KPI đủ target/delta | `[Nguồn: benchmark.csv]`
  - Slide 3 `graphic` (`ai_architecture`): *"Pipeline 4 tầng: ROI → RepNet → Cross-Scale Attn → Head"* | 4 layer, 7 node FP16 | `[Nguồn: edgedet_v3.pdf]`
  - Slide 4 `chart` (`split_right_notes`): *"EdgeDet-V3 dẫn đầu mAP trong nhóm mô hình nhanh dưới 25 ms"* | 5 mô hình SOTA + ngưỡng 92% | `[Nguồn: benchmark.csv]`
  - Slide 5 `table`: *"Ablation: Cross-Scale Attention đóng góp +3,1 đ% mAP chỉ tốn +1,8 ms"* | M0–M4 (`✓`/`—`, `Δ mAP`) | `[Nguồn: ablation.csv]`
  - Slide 6 `image-caption`: *"Giảm 52% báo giả phản quang; ca sót ở vết nứt góc nghiêng 30°"* | Box TP/FP/FN + FOV | `[Nguồn: error_cases.md]`
  - Slide 7 `code`: *"Hàm suy luận TensorRT áp ngưỡng động theo từng lớp khuyết tật"* | 10 dòng `infer_surface()` | `[Nguồn: edge_infer.py]`
  - Slide 8 `tech-conclusion`: *"Đạt chuẩn triển khai dây chuyền; bổ sung 400 ảnh góc nghiêng"* | Verdict + giới hạn | `[Nguồn: Tổng hợp]`

### Cặp 2 — Kiến Trúc Phần Mềm & Mã Nguồn
- **XẤU:**
  - Slide 1 `cover`: *"Tổng quan hệ thống backend"*
  - Slide 2 `agenda`: *"Các module trong mã nguồn"*
  - Slide 3 `two-col`: *"Vấn đề hiệu năng và đề xuất tối ưu hóa"*
  - *(Lỗi: không sơ đồ `sequence_diagram`, không tên hàm/độ trễ p95, toàn bullet chung chung.)*

- **TỐT:**
  - **THESIS**: Tách hàng đợi ghi bất đồng bộ và gom batch SQL giảm độ trễ p95 API từ 680 ms xuống 142 ms (-79%).
  - Slide 1 `cover`: *"Giảm 79% độ trễ p95 API Ingestion bằng hàng đợi ghi bất đồng bộ"* | 4 chip hiệu năng | `[Nguồn: loadtest.json]`
  - Slide 2 `graphic` (`sequence_diagram`): *"Timeout 504 sinh ra khi Gateway chờ Worker ghi từng dòng"* | 4 actor + mũi tên đồng bộ/async | `[Nguồn: gateway.py]`
  - Slide 3 `code`: *"Gom lô 200 bản ghi trong `flush_batch()` giảm 14× vòng lặp I/O"* | 11 dòng + highlight `executemany` | `[Nguồn: writer.py]`
  - Slide 4 `comparison`: *"Batch Async giảm 79% p95 và 61% tải CPU cơ sở dữ liệu"* | Đối chiếu 4 chỉ tiêu ngang hàng | `[Nguồn: loadtest.json]`
  - Slide 5 `conclusion`: *"Triển khai Production trong 2 tuần với cờ tắt an toàn"* | Mốc 7/14/30 ngày + rollback | `[Nguồn: release_plan.md]`

---

## 4. Tự Kiểm Nhanh Trước Khi Trả Dàn Ý (5 Cổng)
1. Khớp đúng số slide, ngôn ngữ, chủ đề và yêu cầu bắt buộc/cấm kỵ trong BRIEF TỐI CAO?
2. 100% Action Title ≤ 75 ký tự có kết luận cụ thể (không có tiêu đề danh mục)?
3. Deck kỹ thuật có đủ đồ họa cấu trúc (`graphic_spec.kind`) + bằng chứng định lượng, không lặp `layout` quá 2 slide liền?
4. Mọi con số đều ghi `[Nguồn: ...]` hoặc `[GIẢ ĐỊNH]` / `[THIẾU DỮ LIỆU]`?
5. Gọn token, không viết sẵn văn xuôi dài thay cho bước Writer?
