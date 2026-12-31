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
  version: "2027.1"
---

# Skill 02 — Trích dữ kiện (Analyst) cho Qwen 3.8 Flash

Việc duy nhất: biến nguồn thành danh sách dữ kiện dùng lại được. Không kết luận vượt dữ liệu.

## Làm đúng 4 bước
1. Mỗi dữ kiện một dòng: `[F01] FACT | chỉ số | giá trị | đơn vị | điều kiện đo (n, ngưỡng, phần cứng) | [Nguồn: tệp]`.
2. Phân loại: FACT (đo được) · ESTIMATE · FORECAST · ASSUMPTION.
3. Kiểm đơn vị, dung sai, đường cơ sở, hiệu chuẩn, độ không chắc chắn. Không có → ghi `chưa có dữ liệu`.
4. Hai nguồn khác số → ghi cả hai, gắn `XUNG ĐỘT`, không chọn thay người dùng.

## AI Vision
Tách tập train/val/test. Metric đi kèm n, IoU, conf. Tốc độ đi kèm phần cứng và batch.

## Gợi ý dạng trình bày
- Xếp hạng → chart bar. Xu hướng → chart line. Nhiều tiêu chí → table. Đo so dung sai → measurement.
- Mã nguồn → giữ nguyên tên hàm; sơ đồ: code_flowchart, sequence_diagram, class_diagram, state_diagram, erd_diagram, call_graph, folder_tree, error_flow.

## Đúng / Sai
- SAI: `độ chính xác rất cao`. ĐÚNG: `[F01] FACT | <metric> | <giá trị> | <đơn vị> | n=<cỡ mẫu> | [Nguồn: <tệp>]`.
- SAI: tự lấy trung bình hai nguồn.

## Tự kiểm (gọn token)
[ ] Mọi số có tệp nguồn. [ ] Không `None/NaN`. [ ] `%` và `đ%` không lẫn. Sai dòng nào sửa dòng đó.
