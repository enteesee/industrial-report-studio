# REDESIGN 2026 — Industrial Report Studio

Phê bình user 03:47 29/12/2026: UI quá cổ/xấu như 2020, font xấu, slide mẫu xấu ít chi tiết, skill yếu.
Nhiệm vụ: chứng minh PySide6/Qt Quick làm đẹp chuẩn desktop 2026. Giữ nguyên mọi tính năng.

## Nghiên cứu (Muse, 29/12/2026)
- Linear/Raycast: Inter, weight 400/500/600, heading tracking âm nhẹ, spacing bội 4/8, radius 6/8/12, nền phân lớp bằng chênh sáng tinh tế thay viền cứng, border alpha thấp (rgba trắng 8%), motion 120-200ms ease-out, hover/pressed rõ, accent tiết chế một màu.
- Desktop utility 2026: body 13-14px, label 11-12px, title 18-24px, mono cho số/token/code; mật độ cao nhưng thoáng nhờ grouping + whitespace có chủ đích.
- Qt Quick: Theme singleton design token, custom component từ Item/Rectangle + handler thay control mặc định, Behavior/Transition cho state, MultiEffect/RectangularShadow tiết chế (tắt khi software renderer), SVG icon, logical pixel HiDPI.
- Font/icon license: Inter SIL OFL 1.1, JetBrains Mono SIL OFL 1.1, Lucide ISC (một phần Feather MIT) — đóng gói kèm file license.
- Data storytelling: action title nêu kết luận, KPI card = giá trị + so sánh mục tiêu/kỳ trước + sparkline + trạng thái, annotation trả lời thay đổi gì/vì sao, insight kèm bằng chứng + hành động/chủ sở hữu/thời hạn, footer nguồn + thời điểm dữ liệu.

## Root cause bản cũ
1. Không đóng gói font: máy thiếu Inter rơi về DejaVu Sans xấu, mono rơi DejaVu Sans Mono.
2. ComboBox/ScrollBar Qt mặc định: mũi tên thô, popup cổ.
3. Panel phẳng, viền cứng mọi nơi, không phân lớp sáng, không shadow/hover tinh.
4. Khoảng trống thừa: cột phải rỗng nửa dưới, slide preview letterbox lớn.
5. KPI card cao rỗng: chỉ giá trị + delta, thiếu mục tiêu/tiến độ/sparkline/nguyên nhân.
6. Skill 34-84 dòng/skill: quá mỏng, thiếu mật độ tối thiểu, ví dụ, rubric đo được.
7. Slide mẫu ít chi tiết: thiếu annotation, insight rail, bảng nhấn mạnh, footer nguồn giàu ngữ cảnh.

## Yêu cầu redesign UI (QML)
- Đóng gói font thật vào repo `app/ui/assets/fonts/` (Inter Regular/Medium/SemiBold/Bold + JetBrains Mono Regular/Medium, tải từ nguồn chính thức, kèm OFL license), nạp FontLoader, dùng mọi nơi, tiếng Việt đủ dấu. Test asset tồn tại + license tồn tại.
- Icon SVG đơn sắc nét mảnh nhất quán `app/ui/assets/icons/` (Lucide ISC kèm license, hoặc tự vẽ), thay glyph chữ/ký tự. Test asset.
- Design token tập trung (màu sáng/tối, spacing 4/8, radius 8/10/12, typography scale, motion 140ms): nền phân lớp chênh sáng, border alpha thấp, shadow mềm tiết chế, hover/pressed/focus mượt, chuyển cảnh nhẹ.
- Custom control hoàn toàn: dropdown/combo custom (popup bo góc, shadow, check icon, hover), segmented control, chip, nút primary/secondary/ghost, input focus ring, thanh cuộn mảnh tự ẩn, tooltip, toggle/switch đẹp. Không còn mũi tên combo mặc định.
- Bố cục thoáng tinh: header gọn, cột trái/phải cân đối không rỗng, slide canvas là trung tâm, prompt bar hiện đại, token meter tinh. Sáng + tối đều đẹp. 900x600 không tràn, không cắt chữ.
- Không vibe AI: không gradient tím/xanh, không glow, không sparkle/robot. Accent cam công nghiệp tiết chế giữ nhận diện.
- Giữ nguyên tính năng: 4 chế độ, nguồn, prompt tự do, token, setting, skill manager, theme picker, live view, diff, xuất.

## Yêu cầu redesign slide + skill
- Viết lại/mở rộng 5 skill sâu hơn hẳn (mục tiêu mỗi skill 150-300 dòng chất lượng, không phình rỗng): phân cấp thị giác, mật độ chi tiết tối thiểu từng archetype, data storytelling (context-tension-evidence-recommendation), action title, annotation biểu đồ, KPI giàu ngữ cảnh, bảng heat/nhấn mạnh, timeline/risk/matrix đầy đặn, insight rail bằng chứng, footer nguồn, anti-pattern, ví dụ tốt/xấu, rubric QC đo được, giới hạn ký tự slot. Skill vẫn nạp progressive disclosure, ngon-bổ-rẻ ít token: phần lõi gọn + chi tiết theo bước.
- Renderer/archetype: KPI card giàu ngữ cảnh (giá trị, delta, mục tiêu, thanh tiến độ hoặc sparkline vẽ native shape, trạng thái, nguyên nhân ngắn), không card rỗng cao, không khoảng trống chết; chart có annotation + nhãn trực tiếp; bảng có nhấn mạnh hàng/cột quan trọng + heat nhẹ; insight rail; footer nguồn + trang. Cả QML preview và PPTX export phải khớp nhau về mật độ/chi tiết.
- 6 theme làm lại tinh hơn (bảng màu hài hòa, tương phản WCAG, chart palette phân biệt), 14 archetype kiểm chứng từng cái bằng golden sample.
- Golden sample báo cáo công nghiệp giàu chi tiết (dữ liệu mẫu ghi rõ): ít nhất 8 slide đa archetype, xuất PPTX thật mở lại kiểm tra.

## Kiểm chứng bắt buộc
- Chụp UI thật offscreen: tối, sáng, gọn 900x600, settings/skills, theme picker; chụp slide mẫu từng theme (6) + archetype chính; thay ảnh README.
- Tự soi ảnh như user: font đẹp chưa, control còn cổ không, khoảng trống chết không, slide giàu chi tiết chưa. Sửa lặp tới khi đạt.
- pytest toàn bộ pass + test mới font/icon asset + license. Secret scan sạch. Không push, chỉ commit local.
- Python 3.11 tương thích, requirements khớp import, PyInstaller spec đóng gói cả font/icon asset.

## Bổ sung 03:56 29/12/2026 — lỗi tương phản light mode
User chụp light mode: nút/mục đang chọn nền xám đậm mà chữ đen, tương phản kém khó đọc. Audit tương phản MỌI trạng thái sáng/tối (thường/hover/pressed/selected/disabled/focus) đạt WCAG AA cho chữ (4.5:1 chữ thường, 3:1 chữ lớn/icon), chụp cận cảnh light mode kiểm chứng, thêm test tự động kiểm tra cặp màu token chính (text/background, text/surface, selected, primary button, muted) đạt ngưỡng.

## Bổ sung 04:02 29/12/2026 — guide GPT/Gemini + nguồn tài liệu
Khi parent chuyển guide GPT/Gemini: đọc các nguồn tài liệu được dẫn (không chỉ bản tổng hợp), áp dụng vào redesign UI/slide/skill, ghi nguồn đã đọc trong docs/RESEARCH.md, phân biệt ý đã áp dụng/chưa áp dụng + lý do.
