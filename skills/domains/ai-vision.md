# LĨNH VỰC: AI VISION

Mạch kể gợi ý (bỏ bước nào không có dữ liệu): bài toán & tiêu chí nghiệm thu → hệ camera/chiếu sáng → pipeline →
kết quả chính → ví dụ ảnh đúng/sai → phân tích lỗi → giới hạn → quyết định.

Một kết quả chỉ đủ nghĩa khi kèm: tập đánh giá và cỡ mẫu `n`, ngưỡng conf/IoU, độ phân giải, phần cứng chạy.
Thiếu mục nào thì ghi `chưa có dữ liệu` cho đúng mục đó.

Phân biệt: `mAP/precision/recall` (trên tập ảnh) khác `tỉ lệ bắt lỗi/báo giả trên dây chuyền`. Không đổi tên lẫn nhau.
Không gọi mô hình là "đạt" nếu nguồn không nêu ngưỡng nghiệm thu.
