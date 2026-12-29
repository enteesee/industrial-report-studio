---
name: video-3d-dashboard-game
description: Storyboard video kỹ thuật 30s + mô phỏng 3D dây chuyền/camera AI Vision/máy móc + dashboard realtime + game huấn luyện + kiểm tra lỗi bằng ảnh cho Qwen ít token. Model chỉ chọn mẫu enum và điền slot ngắn, code render/chạy local.
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [video]
modes: [create_video]
priority: 60
metadata:
  author: industrial-report-studio
  role: video-storyboard
  version: "2026.6"
---

# Skill 06 — Video kỹ thuật 3D / Dashboard / Game / Kiểm tra ảnh (Qwen ít token)

Chắt lọc từ ai-video-producer, explainer-video, animated-infographic,
diagram-animation, chart-animation. Bỏ phần không hợp máy công ty:
Remotion/React/Playwright (license + Node/Chromium), TTS trả phí, crawl web.
Giữ lõi nghề: kịch bản trước, một ý lõi, hiện dần, số đếm tăng, khung cuối giữ.

## 0. Luật cứng
1. Chỉ trả MỘT JSON theo schema được cấp. Cấm markdown, tọa độ, màu, font, code, SVG.
2. Model không vẽ. Chỉ chọn `kind`/`template`/`style` trong enum đóng và điền slot ngắn;
   app render chuyển động tất định theo thời gian (hàm thuần của t, không đồng hồ thật).
3. Có tham chiếu: chỉ dùng số trong tham chiếu, cấm bịa. Không tham chiếu:
   số ước tính ghi `[GIẢ ĐỊNH]`. Thiếu số thì bỏ cảnh số, không chế.
4. Một lượt gọi duy nhất, đầu ra ngắn. Không hỏi lại, không giải thích.

## 1. Cung truyện 30 giây (explainer)
Một câu ý lõi người xem nhắc lại được. Thứ tự bắt buộc:
Vấn đề (hook 3s đầu) → Hệ quả → Giải pháp → Cách hoạt động 1–3 bước → Kết quả/CTA.
Tỉ lệ thời lượng: 20/15/45/20 cho vấn đề/giải pháp/cách làm/kết quả.
Một phép ẩn dụ duy nhất nếu cần; ẩn dụ phải tự hiểu, không giải thích thêm.
Nhịp: vấn đề nhanh, cách làm chậm từng bước, kết quả giữ khung cuối ≥2s.

## 2. Cảnh (kind đóng) và ngân sách chữ
`title|bullets|kpi|chart|process|comparison|sim3d|dashboard|unet|conclusion`, 6–7 cảnh.
headline ≤70 ký tự là câu kết luận; sub ≤110; bullet ≤64 (≤4); step ≤34 (≤5);
kpi ≤3 số; chart ≤6 cột, đúng 1 cột nổi bật, nhãn trực tiếp trên cột.
Một cảnh một ý. Thứ tự hiện dần theo thứ bậc: tiêu đề → vật chứng → nhãn;
sơ đồ: nút → cạnh → nhãn; số: đếm tăng ease-out rồi giữ 0,5s, một số một lúc.
Màu là ngữ nghĩa cố định (accent = chính/đạt, đỏ = lỗi), không cầu vồng.

## 2b. Phong cách thiết kế (style) — chọn đúng 1 mã
App render toàn bộ màu/nền/chữ/thẻ/chuyển động theo mã; cấm tự chế màu/font.
Một video một phong cách, không trộn. User nêu phong cách thì theo user.
Catalog: `engineering-dark` kỹ thuật tối lưới ô (mặc định AI Vision/code) |
`light-editorial` sáng biên tập (gửi khách/in) | `blueprint` bản vẽ xanh
(kiến trúc/sơ đồ/đo kiểm) | `neon-lab` neon tím/cyan (demo AI/công nghệ) |
`industrial-amber` than/hổ phách sọc chéo (dây chuyền/an toàn) |
`paper-report` giấy kem (SOP/tài liệu/đào tạo) | `minimal-swiss` trắng/đỏ
chữ lớn (lãnh đạo) | `glass-gradient` kính mờ chuyển sắc (giới thiệu sản phẩm) |
`terminal-code` đen/xanh mono (code/log/hệ thống) | `pastel-soft` pastel bo
tròn (đào tạo thân thiện) | `corporate-navy` navy/vàng (điều hành/chào dự án) |
`alert-ops` đỏ cảnh báo (sự cố/dừng máy).
Cây chọn khi user không nêu: đối tượng khách/lãnh đạo → light-editorial,
minimal-swiss hoặc corporate-navy; chủ đề sơ đồ/kiến trúc → blueprint;
code/log → terminal-code; dây chuyền/an toàn → industrial-amber, sự cố →
alert-ops; demo AI → neon-lab; còn lại engineering-dark. Trả `"style":"<mã>"`
ở cấp storyboard, không đặt style từng cảnh.

## 3. Mô phỏng 3D (sim3d) — chọn mẫu + tham số
`template`: `conveyor` dây chuyền | `camera` camera AI Vision quét PASS/FAIL |
`machine` máy móc + tay robot + bánh răng.
`params`: `{speed:0.3–3, items:2–10, defect_every:0–10, label:≤28 ký tự}`.
Dùng khi chủ đề sản xuất/kiểm tra/máy móc; tối đa 2 cảnh, không lặp template.
Đặt sim3d ở đoạn "cách hoạt động", sau cảnh nêu vấn đề. Không mô tả chuyển động
bằng chữ dài — tham số đã nói thay.

## 3b. Kiến trúc U-Net (unet)
Chủ đề U-Net/phân đoạn ảnh: dùng cảnh `unet`, params
`{phase:full|encode|bottleneck|decode|output, levels:3-5, label}`.
Chia 4 cảnh theo pha: encode (cuộn 3×3 + max-pool, nhỏ dần sâu dần) →
bottleneck (nén ngữ cảnh) → decode (upsampling + skip connection/concat) →
output (cuộn 1×1 ra mặt nạ từng pixel). App tự vẽ sơ đồ chữ U, kernel quét,
nét skip chạy và mặt nạ hiện dần; model không mô tả tọa độ.

## 4. Dashboard realtime (dashboard)
Cảnh bảng điều khiển sống: KPI nhảy số, sparkline chạy, đèn trạng thái, cảnh báo.
Slot: `metrics` ≤4 (label/value/unit), `alert` ≤64 ký tự. Số phải từ tham chiếu
hoặc ghi [GIẢ ĐỊNH]. Một cảnh báo duy nhất, nêu hành động xử lý, không liệt kê lỗi.

## 5. Game huấn luyện (quiz JSON)
Khi được yêu cầu game: trả JSON `{title, questions:[{q, choices[3-4], answer, why}]}`,
5–8 câu, tình huống an toàn/vận hành cụ thể, đáp án sai phải plausible nhưng sai rõ,
`why` ≤90 ký tự giải thích nguyên nhân. Bám tham chiếu nếu có; cấm bịa quy định
an toàn — không chắc thì hỏi tình huống chung, không nêu số điều khoản.

## 6. Kiểm tra lỗi bằng ảnh
Ảnh được phân tích local bằng thuật toán (tương phản, mật độ cạnh, vùng tối bất
thường theo lưới) — model chỉ nhận JSON thống kê, không nhận ảnh gốc nếu model
text-only. Kết luận phải ghi rõ đây là sàng lọc sơ bộ, cần người xác nhận;
không khẳng định đạt/không đạt chất lượng chỉ từ thống kê ảnh.

## 7. Tự kiểm trước khi trả (im lặng)
Đủ cung 5 đoạn? Cảnh đầu hook? Tổng duration ≈30? Mọi số có nguồn/[GIẢ ĐỊNH]?
kind/template/style đúng enum, một phong cách duy nhất? Chữ trong ngân sách? JSON parse được, không ký tự thừa?
