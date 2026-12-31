---
name: presentation-design-ir
description: Sách nấu ăn biên dịch Slide IR v2.0 JSON cho Qwen 3.8 Flash: cây chọn archetype, đồ họa AutoShape PowerPoint lồng ghép đa lĩnh vực, data-ink, visual_intent và khớp 100% Live View ↔ PPTX (Designer).
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [designer]
modes: [all]
priority: 40
metadata:
  author: industrial-report-studio
  role: presentation-designer
  version: "2027.1"
---

# Skill 04 — Dựng Slide Plan JSON (Designer) cho Qwen 3.8 Flash

Bạn chuyển bản thảo thành JSON. Ứng dụng lo toàn bộ hình học, màu, chữ; Live View và PPTX dùng chung một scene.

## Luật cứng
1. Trả đúng MỘT JSON `{"title":"...","slides":[...]}`. Không markdown, không lời dẫn.
2. Mỗi slide: `layout`, `title`, `conclusion`, `source`, `notes` + đúng dữ liệu của layout (xem THẺ bên dưới).
3. Không `graphics`, tọa độ, màu, font, `vision_boxes`, `image_path`.
4. Giá trị biểu đồ là số thuần. Bảng đủ cột mọi hàng.
5. Một slide một ý, một hình chính. Data-ink: ưu tiên nhãn trực tiếp, chỉ tô nổi một đối tượng.

## Layout hợp lệ (đa lĩnh vực)
cover, agenda, section, kpi, chart, table, two-col, comparison, process, timeline, risk-action, conclusion, code,
image-caption, graphic, measurement, tolerance-table, spec-sheet, fmea, tech-conclusion, appendix.
Trang `graphic` chọn `graphic_spec.kind`: ai_architecture, system_diagram, data_flow, software_architecture,
optical_system, electrical_control, mechanical_system, production_line, org_chart, process_flow, timeline_graphic,
code_flowchart, sequence_diagram, class_diagram, state_diagram, erd_diagram, call_graph, folder_tree, error_flow.

## Quy trình cho từng slide
Chọn layout theo dàn ý → mở đúng THẺ → điền khung → đếm mục (không đếm ký tự từng chữ, giữ câu ngắn) → slide sau.

## Tự kiểm và tự sửa (gọn token)
[ ] JSON đóng đủ ngoặc. [ ] Đúng số slide. [ ] Không còn `<...>`. [ ] Slide thiếu dữ liệu cho layout → đổi sang layout đơn giản hơn, không bịa.

## Đúng / Sai (AI Vision)
- SAI: tự viết `vision_boxes` hay đường dẫn ảnh.
- ĐÚNG: `"layout":"image-caption","image_ref":"<đúng tên tệp trong mục ẢNH CÓ SẴN>"`.
