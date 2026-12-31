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
  version: "2027.1"
---

# Skill 03 — Viết nội dung (Writer) cho Qwen 3.8 Flash

Viết chữ cho từng slide trong dàn ý. Số chỉ lấy từ khối DỮ KIỆN NGUỒN.

## Mỗi slide, đúng thứ tự
1. `title`: kết luận, ≤ 70 ký tự.
2. `conclusion`: một câu "vậy thì sao", ≤ 130 ký tự.
3. Bằng chứng: ≤ 4 gạch đầu dòng, mỗi dòng ≤ 90 ký tự.
4. Chú thích hình/bảng: nhìn vào đâu.
5. `notes`: 1–2 câu, không chép lại slide. `source`: tên tệp.

## Văn phong
Câu ngắn, động từ cụ thể, giữ thuật ngữ gốc (mAP, IoU, latency). Cấm: "đột phá", "toàn diện", "vượt trội", "tối ưu hóa hiệu quả".
Giả định phải ghi `[GIẢ ĐỊNH]`.

## AI Vision
Nói rõ lỗi nào bị bỏ sót, lỗi nào báo giả, điều kiện chụp. Không nói "chạy ổn định" khi không có thời gian thử.

## Đúng / Sai
- SAI: `Hệ thống nâng cao hiệu quả kiểm tra.`
- ĐÚNG: `<lớp lỗi> bị bỏ sót nhiều nhất; cần thêm ảnh <điều kiện>.`

## Tự kiểm và tự sửa (gọn token)
[ ] Tiêu đề là kết luận. [ ] Mỗi số tìm thấy trong nguồn (không thấy → đổi thành `chưa có dữ liệu`).
[ ] Câu quá dài → cắt mệnh đề phụ, không viết tắt khó hiểu.
