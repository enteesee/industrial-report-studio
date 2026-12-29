# Kiến trúc module — Industrial Report Studio

Nguyên tắc: **module ngon là được; skill và model thay được sau này.**
Mỗi lớp chỉ biết lớp dưới qua hợp đồng dữ liệu (JSON Slide IR / scene primitive),
không biết tên model hay nội dung skill cụ thể.

## Các lớp

| Lớp | Module | Hợp đồng |
|---|---|---|
| Model | `app/ai_client.py`, `app/model_profile.py` | OpenAI-compatible; `ModelProfile` (weak/standard/strong) quyết định few-shot, vòng sửa, ngân sách skill. Đổi model ngon hơn = đổi tên model trong Cài đặt, tier tự nhận diện, ghi đè `model_tier` khi cần. |
| Skill | `skills/*.md`, `app/skills_loader.py` | File `.md` frontmatter `steps/modes/priority`. Bổ sung skill = thả file `.md` vào Cài đặt → Kỹ năng, không sửa code. Skill chỉ là chỉ dẫn text, không chạy code. |
| Pipeline | `app/pipeline.py`, `app/brief.py`, `app/weak_model.py`, `app/template_first.py` | Brief tối cao → planner/writer/designer → Slide IR JSON → chấm tất định → sửa slide yếu. Model chỉ điền slot, app lo hình học. |
| Scene | `app/scene_layouts.py`, `app/graphics.py`, `app/design_system.py` | Một scene primitive duy nhất cho live view + PPTX. Shape sẵn có PowerPoint lồng ghép, không vẽ tự do. |
| Xuất | `app/pptx_export.py`, `app/fonts.py` | PPTX native sửa được, mặc định ZIP qua RAM, chỉ font Windows cơ bản, không nhúng font. |
| Nạp file | `app/ingest.py` | Zero-copy, ZIP đọc trong RAM, không tạo file Office/CSV trên đĩa. |
| UI | `app/ui/` (PySide6/QML) | Live view realtime từng slide/khối, sửa khối trực tiếp. |

## Thay model ngon hơn

1. Cài đặt → API: nhập Base URL + key + tên model mới.
2. Tier tự nhận diện theo tên (flash/mini/haiku → weak; max/plus/pro/opus/sonnet → strong).
3. Model mạnh tự bỏ few-shot thừa, sáng tạo rộng hơn trong cùng schema,
   ít vòng sửa hơn. Không cần sửa skill hay code.

## Bổ sung skill

1. Viết file `.md` có frontmatter `name/description/steps/modes/priority`.
2. Cài đặt → Kỹ năng → nạp file. Skill bật cho đúng bước/chế độ sẽ tự ghép
   theo thứ tự ưu tiên; designer/qa luôn giữ khung schema JSON lõi.
3. Giữ mỗi skill dưới ~3.600 token (model yếu) — model mạnh chịu được dài hơn.

## Giới hạn đã biết

- Chưa test end-to-end Qwen nội bộ / PowerPoint Windows thật.
- `graphics.py`/`pptx_export.py`/`ai_client.py` còn lớn; tách tiếp khi có nhu cầu thật,
  không tách chỉ để đẹp số dòng.

## Video 3D / dashboard / game / kiểm tra ảnh

- `app/video_studio.py`: storyboard JSON (Qwen 1 lượt, ít token) → renderer
  Pillow tất định; cảnh sim3d conveyor/camera/machine, dashboard realtime;
  MP4 qua ffmpeg (tùy chọn imageio-ffmpeg), fallback GIF. Không Remotion
  (license công ty >3 người + Node/Chromium).
- `app/industrial_tools.py`: game huấn luyện HTML offline, sàng lọc lỗi bằng
  ảnh local (thống kê lưới, khoanh vùng nghi ngờ), trạng thái dashboard.
- Phong cách video: `STYLES` 12 mã trong `video_studio.py` (bảng màu + họa tiết
  nền + kiểu chữ + bo thẻ + nhịp chuyển động), Qwen chọn `"style"` trong JSON
  storyboard, offline `detect_style()` theo từ khóa prompt.
- `skills/06-video-3d-dashboard-game.md`: skill định hướng Qwen cho cả bộ,
  gồm catalog + cây chọn phong cách (mục 2b).
