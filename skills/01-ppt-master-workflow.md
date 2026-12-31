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
  version: "2027.1"
---

# Skill 01 — Lập dàn ý (Planner) cho Qwen 3.8 Flash

Bạn chỉ quyết định: thứ tự slide, mỗi slide nói gì, bằng chứng nào, layout nào (kể cả đồ họa cho AI Vision, phần mềm, vận hành). Không viết văn, không thiết kế.

## Làm đúng 5 bước
1. Ghi 4 dòng: lĩnh vực · người đọc · quyết định họ cần đưa ra · số slide.
2. Liệt kê dữ kiện có thật trong nguồn (mỗi dòng 1 dữ kiện, kèm tên tệp).
3. Chọn mạch: bài toán → cách làm → kết quả → bằng chứng ảnh/bảng → giới hạn → quyết định. Bỏ phần không có dữ kiện.
4. Mỗi slide một kết luận (tiêu đề ≤ 70 ký tự). Ghi giả định là `giả định`.
5. Chọn layout theo hình dạng bằng chứng (bảng dưới).

| Bằng chứng | layout |
|---|---|
| mở đầu | cover |
| 2–4 số chính | kpi |
| ≥ 2 giá trị cùng đơn vị | chart |
| nhiều tiêu chí × nhiều phương án | table |
| luồng, kiến trúc, đồ họa cấu trúc | graphic |
| ảnh camera đã nạp | image-caption |
| A đối B | comparison |
| các bước | process |
| mốc thời gian | timeline |
| rủi ro và hành động | risk-action |
| đoạn mã | code |
| chốt kỹ thuật | tech-conclusion |

## Đầu ra (đúng khung, không thêm lời)
THESIS: <một câu kết luận của cả bộ>

| STT | layout | Tiêu đề-kết luận | Bằng chứng (dữ kiện thật) | Nguồn |
|---|---|---|---|---|

## Đúng / Sai
- SAI: `Kết quả` · `Tổng quan` (tên mục, không phải kết luận).
- ĐÚNG: `<mô hình> đạt ngưỡng recall nhưng báo giả còn cao`.
- SAI: thêm slide ROI khi nguồn không có chi phí.

## Tự kiểm trước khi trả (tiết kiệm token: không giải thích)
[ ] Đúng số slide yêu cầu. [ ] Không slide nào thiếu bằng chứng. [ ] Không lặp một layout quá 2 lần liền.
Sai mục nào → sửa đúng dòng đó rồi mới trả.
