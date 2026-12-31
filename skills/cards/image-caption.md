## THẺ `image-caption` (ảnh camera + kết quả)
Bắt buộc: `image_ref` = đúng tên một tệp trong mục ẢNH CÓ SẴN. Không có ảnh thì KHÔNG dùng layout này.
CẤM viết `vision_boxes`, `callouts` có tọa độ: khung phát hiện do ứng dụng vẽ từ tệp detection.
{"layout":"image-caption","image_ref":"<tên tệp>","title":"<điều người xem thấy trên ảnh>","conclusion":"<nguyên nhân hoặc hành động>","image_caption":"<camera · độ phân giải · ngưỡng>","bullets":["<quan sát>"],"source":"<tệp>"}
