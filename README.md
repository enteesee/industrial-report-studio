# Industrial Report Studio

Ứng dụng desktop chạy cục bộ (**Python 3.11+ · PySide6 / Qt Quick QML**) để lập, sửa có phạm vi, dịch và áp phong cách báo cáo công nghiệp/kỹ thuật nhiều chi tiết bằng agent AI qua API OpenAI-compatible (mặc định gợi ý **Qwen 3.8 Flash** — `qwen3.8-flash`), xuất **PPTX native chỉnh sửa được** hoặc **ZIP chứa PPTX dựng thuần RAM** (không ghi bất kỳ file `.pptx` nào xuống đĩa).

---

## 1. Ảnh chụp giao diện & Thư viện Theme công nghiệp

### Giao diện Desktop chuẩn 2026 (Custom QML Controls · Be Vietnam Pro + JetBrains Mono · Lucide SVG)

| Chế độ Tối (1360×820 — KPI Sparkline & Prompt tự do) | Chế độ Sáng (1360×820 — Biểu đồ + Target Line + Insight Rail) |
| :---: | :---: |
| ![Desktop Dark](docs/images/app-desktop-dark.png) | ![Desktop Light](docs/images/app-desktop-light.png) |

| Slide Mã nguồn & Hướng dẫn (`code`) | Cửa sổ gọn (900×600 — Bảng nhấn hàng nguy cơ, không tràn chữ) |
| :---: | :---: |
| ![Code Slide](docs/images/app-code-slide.png) | ![Compact 900x600](docs/images/app-compact-900x600.png) |

| Quản lý Kỹ năng `.md` (5 Skill sâu 150+ dòng) | Style Reference, 6 Theme WCAG & 14 Archetype |
| :---: | :---: |
| ![Skills Manager](docs/images/app-settings-skills.png) | ![Themes and Archetypes](docs/images/app-settings-themes-archetypes.png) |

| Tạo Theme từ PPTX — Trích xuất 0 token & Preview KPI (Tối) | Tạo Theme từ PPTX — Tinh chỉnh bằng Prompt AI & Diff Trước/Sau (Sáng) |
| :---: | :---: |
| ![Custom Theme PPTX Dark](docs/images/app-custom-theme-pptx-dark.png) | ![Custom Theme PPTX Light Chart](docs/images/app-custom-theme-pptx-light-chart.png) |

### 4 Chế độ làm việc phân biệt rõ & Nạp gói `.zip` trực tiếp trong RAM

| Sửa slide có sẵn (`edit_pptx` — PATCH) | Tạo báo cáo từ kho file (`create_from_files` — GROUNDED) |
| :---: | :---: |
| ![Mode Edit](docs/images/app-mode-edit.png) | ![Mode From Files](docs/images/app-mode-from-files.png) |

| Tạo báo cáo từ mô tả (`create_from_text` — CONCEPT, không bắt buộc file) | Dịch tài liệu PPTX (`translate_pptx` — hỗ trợ mở `.zip` chứa 1 PPTX) |
| :---: | :---: |
| ![Mode From Description](docs/images/app-mode-from-description.png) | ![Mode Translate](docs/images/app-mode-translate.png) |

| Nạp gói `.zip` đa định dạng trực tiếp trong RAM (0 copy tệp gốc ra đĩa) |
| :---: |
| ![ZIP Ingest](docs/images/app-zip-ingest.png) |

| Cài đặt API — Gateway nội bộ, Proxy, CA nội bộ, Header phụ & Chẩn đoán 403 |
| :---: |
| ![API Settings Proxy CA Diagnostics](docs/images/app-api-settings.png) |

### Thư viện 6 Theme Hệ Thiết Kế Mới (Editorial · Data Journalism · Swiss · Blueprint · Glass · Duotone)

| Lưới 6 Theme Hệ Thiết Kế & 14 Archetype chụp trực tiếp từ giao diện Desktop |
| :---: |
| ![Themes Grid](docs/images/app-themes-grid.png) |

| Editorial Điều Hành — Bìa Tạp chí | Editorial Điều Hành — KPI Không Khung Hộp | Data Journalism Tối — Biểu đồ & Target Line |
| :---: | :---: | :---: |
| ![Editorial Cover](docs/images/theme2-editorial-executive-cover.png) | ![Editorial KPI](docs/images/theme2-editorial-executive-kpi.png) | ![Data Journalism Chart](docs/images/theme2-data-journalism-dark-chart.png) |

| Swiss Công Nghiệp — Bìa Poster Lưới | Swiss Công Nghiệp — Mục lục Số Khổng Lồ | Blueprint Kỹ Thuật — Bìa Bản vẽ CAD |
| :---: | :---: | :---: |
| ![Swiss Cover](docs/images/theme2-swiss-industrial-cover.png) | ![Swiss Section](docs/images/theme2-swiss-industrial-section.png) | ![Blueprint Cover](docs/images/theme2-technical-blueprint-cover.png) |

| Blueprint Kỹ Thuật — Quy trình Schematic | Glass Hiện Đại — Kết luận Khối Quyết Định | Duotone Sản Xuất — Bảng Zebra & Quy trình Chevron |
| :---: | :---: | :---: |
| ![Blueprint Process](docs/images/theme2-technical-blueprint-process.png) | ![Glass Conclusion](docs/images/theme2-modern-glass-conclusion.png) | ![Duotone Table](docs/images/theme2-duotone-manufacturing-table.png) |

> Toàn bộ 42 ảnh kiểm thử (`6 theme × 7 loại slide`: `cover`, `section`, `kpi`, `chart`, `table`, `process`, `conclusion`) được dựng trực tiếp từ `SlidePreview.qml` (offscreen) kèm dữ liệu mẫu ghi rõ tại `docs/images/theme2-<theme-id>-<loai>.png`. Slide `process` đã tối ưu mật độ với thông tin cấu trúc (**Vào / Ra / Thời lượng / Chủ trì**) và dải kiểm soát SLA phía dưới. Các ID theme cũ tự động map qua alias sang theme mới gần nhất để project cũ không vỡ.

### Bộ Archetype & Deck Mẫu Báo cáo Kỹ thuật (Nghiệm thu Thiết bị — DỮ LIỆU MẪU)

Mở rộng hệ 14 archetype điều hành thêm **6 archetype báo cáo kỹ thuật chuyên sâu** (`spec-sheet`, `system-diagram`, `measurement`, `tolerance-table`, `fmea`, `tech-conclusion`) cùng nâng cấp `image-caption` hỗ trợ **callout đánh số + bảng chú thích kỹ thuật** (tổng **20 archetype**, tương thích ngược 100%, khớp giữa PPTX native và QML Preview trên cả 6 theme). Deck mẫu 9 slide nghiệm thu máy ép thủy lực CNC 250T (`HP-250T-CNC`, ghi rõ `DỮ LIỆU MẪU`) tích hợp sẵn ở chế độ Khung mẫu `Kỹ thuật` và `tests/golden_samples/golden_technical_deck.json`.

| Blueprint Kỹ Thuật — Thông số (`spec-sheet`) | Blueprint Kỹ Thuật — Sơ đồ hệ thống (`system-diagram`) | Blueprint Kỹ Thuật — Biểu đồ dung sai (`measurement`) |
| :---: | :---: | :---: |
| ![Blueprint Spec](docs/images/tech-blueprint-spec.png) | ![Blueprint Diagram](docs/images/tech-blueprint-diagram.png) | ![Blueprint Measurement](docs/images/tech-blueprint-measurement.png) |

| Blueprint Kỹ Thuật — Bảng dung sai (`tolerance-table`) | Blueprint Kỹ Thuật — Thiết bị & Callout (`image-caption`) | Blueprint Kỹ Thuật — Kết luận kỹ thuật (`tech-conclusion`) |
| :---: | :---: | :---: |
| ![Blueprint Tolerance](docs/images/tech-blueprint-tolerance.png) | ![Blueprint Callout](docs/images/tech-blueprint-callout.png) | ![Blueprint Conclusion](docs/images/tech-blueprint-conclusion.png) |

| Swiss Công Nghiệp — Thông số (`spec-sheet`) | Swiss Công Nghiệp — Sơ đồ khối (`system-diagram`) | Data Journalism Tối — Biểu đồ dung sai (`measurement`) |
| :---: | :---: | :---: |
| ![Swiss Spec](docs/images/tech-swiss-spec.png) | ![Swiss Diagram](docs/images/tech-swiss-diagram.png) | ![Data Measurement](docs/images/tech-data-measurement.png) |

| Data Journalism Tối — Sơ đồ vòng điều khiển (`system-diagram`) | Data Journalism Tối — FMEA-lite (`fmea`) | Swiss Công Nghiệp — Kết luận kỹ thuật (`tech-conclusion`) |
| :---: | :---: | :---: |
| ![Data Diagram](docs/images/tech-data-diagram.png) | ![Data FMEA](docs/images/tech-data-fmea.png) | ![Swiss Conclusion](docs/images/tech-swiss-conclusion.png) |

> Đủ 21 ảnh kiểm thử báo cáo kỹ thuật (`3 theme Blueprint / Swiss / Data Journalism × 7 loại`: `spec`, `diagram`, `measurement`, `tolerance`, `callout`, `fmea`, `conclusion`) tại `docs/images/tech-<theme>-<loai>.png`.

---

## 2. Tính năng cốt lõi & Triết lý thiết kế

### Bốn chế độ làm việc phân biệt rõ ràng + Prompt tự do mọi tính năng
Mỗi chế độ có dải điều khiển riêng, nhãn nút chạy riêng, bộ kiểm tra điều kiện đầu vào (`validate`) riêng và nhãn vai trò nguồn thích ứng theo ngữ cảnh:
1. **Sửa slide có sẵn (`edit_pptx` — PATCH · nút `Sửa slide đã chọn`)**:
   - **Bắt buộc** nạp file PPTX gốc (hoặc file `.zip` chứa đúng 1 `.pptx`) và chọn ít nhất 1 slide đích (`1,3-5`, `all`, chip slide, khóa slide không sửa); 4 mức quyền (`Chỉ sửa chữ` → `Nội dung & Số liệu` → `Nội dung + Bố cục` → `Thiết kế lại`), khóa logo/footer/header/màu/master.
   - Bản gốc immutable — đọc tại chỗ từ đường dẫn người dùng chọn (hoặc trong RAM khi nạp từ `.zip`), kết hợp đồng thời deck cũ + **file mã nguồn** (`.py/.js/.ts/.java/.c/.cpp/.cs/.sql/.sh/.json/.yaml...`) + Excel/CSV/tài liệu + ảnh mẫu + `.zip`. Tự lập chỉ mục hàm/lớp bằng Python (0 token), trích đoạn code liên quan và dựng layout `code` giữ đúng thụt lề.
   - Hỗ trợ chèn/xóa/gộp/tách slide, mẫu lệnh sửa sẵn + lưu prompt preset, diff trước/sau kèm **Accept / Reject từng slide**.
2. **Tạo mới từ kho nhiều file (`create_from_files` — GROUNDED · nút `Tạo báo cáo từ file`)**:
   - **Bắt buộc** ít nhất 1 nguồn dữ kiện đang bật (Excel `.xlsx/.xls`, CSV, Word `.docx`, PDF, PPTX, mã nguồn, văn bản hoặc `.zip`); có nút **Lập dàn ý** trực tiếp từ dữ kiện.
   - Source Registry quản lý `source_id`, SHA-256, vai trò thích ứng chế độ (`Dữ kiện chính`, `Dữ kiện KPI/Bảng`, `Dữ kiện mã nguồn`, `Chỉ lấy phong cách`...), độ ưu tiên, bật/tắt theo slide và bắt buộc trích dẫn truy ngược `[Nguồn: tên]`.
3. **Tạo mới từ mô tả tự do (`create_from_text` — CONCEPT · nút `Tạo từ mô tả`)**:
   - **Không bắt buộc file**; điền trực tiếp Mục tiêu/Chủ đề, Đối tượng đọc, Số slide (6–16) và Tông báo cáo ngay trên thanh chế độ (file bên cột trái chỉ là tham chiếu bổ sung tùy chọn).
   - Mọi con số ước tính/giả định khi chưa có tài liệu gốc được gắn thẻ **`[GIẢ ĐỊNH]`** (`[ASSUMPTION]`) và tách rõ `fact / estimate / forecast`; chuyển thẳng sang Patch khi bổ sung dữ liệu thật.
4. **Dịch tài liệu PPTX (`translate_pptx` — TRANSLATE · nút `Dịch PPTX`)**:
   - **Bắt buộc** nạp file PPTX gốc (hoặc `.zip` chứa đúng 1 `.pptx`) và chọn ngôn ngữ đích (VI/EN/ZH/JA/KO/FR/DE/ES hoặc nhập mã tùy ý); giữ nguyên bố cục/ảnh/bảng/biểu đồ, giữ nguyên số liệu/đơn vị/mã thiết bị/tên riêng.
   - Glossary thuật ngữ (theo project + toàn app) + danh sách **Không dịch**; tự co cỡ chữ & nới hộp an toàn khi văn bản giãn dài + phát cảnh báo tràn; cache bản dịch theo SHA-256 (chạy lại 0 API call); xuất PPTX/ZIP kèm mã ngôn ngữ đích.

### Nạp đa định dạng, hỗ trợ `.zip` trong bộ nhớ & Chính sách KHÔNG copy tệp gốc (Zero-Copy)
- **Không copy tệp tham chiếu gốc vào ổ C / thư mục dữ liệu app**: nhiều máy công ty áp chính sách DLP/Endpoint chặn ghi file `.pptx/.xlsx/.docx/.csv` vào ổ C (gây lỗi `OSError: [Errno 22] Invalid argument`). Ứng dụng **tuyệt đối không copy tệp tham chiếu gốc** vào thư mục dữ liệu app (kể cả đổi đuôi `.bin`):
  - Đọc trực tiếp **tại chỗ** từ đường dẫn người dùng chọn (hỗ trợ đầy đủ đường dẫn tiếng Việt, khoảng trắng, `file://` percent-encoded và đường dẫn mạng UNC Windows).
  - Chỉ lưu **metadata + mã băm SHA-256 + nội dung trích xuất** dưới định dạng an toàn `.json` / `.txt` (và SQLite `studio.db`) trong thư mục dữ liệu app.
  - Không ghi bất kỳ file `.pptx/.xlsx/.docx/.csv` nào ra đĩa ở mọi luồng nạp/lưu tạm (trừ khi người dùng chủ động chọn xuất định dạng `.pptx` hoặc xuất lịch sử `.csv`).
  - Với **Sửa slide** và **Dịch tài liệu**, ứng dụng giữ đường dẫn gốc và đọc lại tại chỗ (hoặc giải nén từ `.zip` trong RAM / giữ bytes trong RAM phiên làm việc) khi patch/dịch/xuất; nếu tệp gốc bị di chuyển hoặc xóa, ứng dụng báo lỗi tiếng Việt rõ ràng yêu cầu chọn lại.
- **Hỗ trợ nạp gói `.zip` trực tiếp trong bộ nhớ (`zipfile` + `io.BytesIO`)**:
  - Kéo thả hoặc chọn `.zip` ở mọi điểm nạp tài liệu (Cột trái, Tạo từ file, Sửa slide, Dịch tài liệu, Tạo theme từ PPTX và Style Reference).
  - Tự động tách từng tệp con hợp lệ thành nguồn độc lập kèm nhãn `trong <tên_file>.zip`, bỏ qua `__MACOSX` / `.DS_Store` / file ẩn; tích hợp lớp bảo vệ chống **path traversal** (`../`, đường dẫn tuyệt đối) và **zip bomb** (giới hạn tối đa 60 tệp/ZIP, 50 MB nén, 100 MB giải nén, tỉ lệ nén tối đa 100:1).
  - Khi máy công ty chặn chọn/đọc trực tiếp đuôi Office, chỉ cần nén tài liệu vào `.zip` rồi nạp thẳng vào ứng dụng.

- **Prompt tự do tùy chọn hiện rõ dưới slide**: áp dụng cho mọi tính năng (Sửa, Tạo mới, Dịch, Style Reference). Bỏ trống sẽ chạy theo mặc định không hỏi lại; có nhập sẽ ưu tiên áp dụng trong phạm vi khóa và ghi lại trong nhật ký chạy + `manifest.json`.

### Tạo Theme tùy chỉnh từ file PPTX & Style Reference
- **Luồng Tạo theme từ PPTX (`+ Từ PPTX` ở cột phải hoặc `Cài đặt → Style & Theme`)**:
  - **Prompt trống (0 token, chạy hoàn toàn offline)**: đọc trực tiếp **Theme XML** (`dk1/lt1/dk2/lt2/accent1–6/hlink`, `majorFont/minorFont`), Slide Master/Layouts và các slide thực tế (nền, màu fill & màu chữ theo tần suất, palette biểu đồ native, cỡ chữ tiêu đề/nội dung, bo góc thẻ, vị trí footer/logo, kích thước slide). Tự kiểm tra & sửa mọi cặp màu fail **WCAG AA (>= 4.5:1)** và báo rõ phần trích được / không trích được.
  - **Có prompt tùy chọn + API**: chỉ gửi tóm tắt token JSON trích xuất kèm yêu cầu tinh chỉnh (không gửi file PPTX), nhận patch token có kiểm định schema, kiểm tra WCAG, so sánh trực tiếp **Sau AI / Gốc PPTX** kèm chip diff và đếm token vào bộ đếm hiện có; khi chưa có API key vẫn chạy trọn vẹn offline.
  - **Xem trước trực tiếp & Thư viện theme tùy chỉnh**: preview live trên 3 slide mẫu thật (**KPI / Biểu đồ / Bảng**), đặt tên, chỉnh trực tiếp màu nền/bề mặt/chữ/accent/font/cỡ chữ/bo góc, lưu ngoài repo (`~/.industrial-report-studio/design_system/themes/`), nhân bản, xóa, xuất/nhập `theme.json`, áp dụng ngay cho mọi chế độ và xuất PPTX khớp preview qua các lần khởi động lại.
- **Ảnh mẫu (Style Reference)**: tiếp tục hỗ trợ trích bảng màu chủ đạo bằng **Pillow** (0 token) từ 1 hoặc nhiều ảnh mẫu, gửi Vision (`image_url`) tối đa 1 lần rồi cache theo SHA-256 (tự động fallback sang Pillow nếu API từ chối ảnh).

### Bù model yếu & Cân bằng sáng tạo (Qwen 3.8 Flash)
- **Model không tự viết tọa độ hay XML**: chỉ chọn **archetype** (14 nhóm bố cục) + điền **Slide IR v2.0 JSON** chặt; Python renderer tất định + lưới 12 cột quyết định độ sắc nét và tỷ lệ tương phản WCAG.
- **Skill kiểu sách nấu ăn (`skills/*.md`)**: giới hạn ký tự đo được cho từng slot, ví dụ Tốt/Xấu few-shot, anti-pattern cấm, checklist tự kiểm JSON, Critic Rubric 5 tiêu chí.
- **Quản lý Skill `.md` chuẩn Agent Skills**: hỗ trợ YAML frontmatter (`name`, `description`, `license`, `compatibility`, `steps`, `modes`, `priority`, `metadata`) lẫn file không frontmatter; **Progressive Disclosure** (chỉ nạp metadata để chọn, chỉ nạp thân skill của bước đang chạy); lưu skill user ngoài repo; **tuyệt đối không chạy code/script trong skill**.
- **Guardrail là khung, không phải lồng**: chỉnh mức sáng tạo **Chặt chẽ / Cân bằng / Sáng tạo**; model được đề xuất biến thể (`variant`) hợp lệ, renderer kiểm định lưới & tương phản trước khi áp dụng.
- **Kiểm soát & Tối ưu Token**: tính KPI bằng Python trước AI (`app/kpi_engine.py`), cache 3 tầng (hash file, hash phân tích theo prompt/model, provider cache), phân tầng 5 ngưỡng nguồn (`<20k` → `>1M`), `max_tokens` theo artifact, model routing (model rẻ tùy chọn), QC hình học bằng code 0 token trước -> chỉ gọi AI sửa slide fail tối đa 1–2 vòng; bộ **Golden Samples** (`tests/golden_samples/`) hồi quy 14 archetype × 6 theme.

### Xuất PPTX / ZIP thuần RAM + SQLite cục bộ
- Setting định dạng `pptx` | `zip` | `both`, hỗ trợ kích thước `16:9`, `4:3`, `16:10`, `A4 ngang`, `A4 dọc`, `Tùy chỉnh` (inch/cm), header/footer/số trang/logo/nhãn bảo mật/speaker notes.
- Chế độ **`zip`**: dựng `.pptx` hoàn toàn trong `io.BytesIO` và đóng thẳng vào `.zip` kèm `manifest.json` (hash nguồn, model, token, diff, user prompt — không chứa tài liệu nội bộ) + `qa_report.md` — **tuyệt đối không ghi file `.pptx` tạm xuống đĩa**.
- Lưu trữ cục bộ kết hợp JSON project + SQLite (`~/.industrial-report-studio/studio.db`).

---

## 3. Yêu cầu môi trường & Cài đặt (Python 3.11)

- **Môi trường mục tiêu công ty**: **Python 3.11** (Windows 10/11 64-bit), ghim cứng `python-pptx==1.0.2`, `PySide6==6.8.3`, `Pillow==13.0.0`.
- Mã nguồn tuân thủ chặt cú pháp Python 3.11 (`requires-python = ">=3.11"`, không dùng `datetime.UTC`, không PEP 695 `type X = ...`, kiểm định tự động bằng `ast.parse(..., feature_version=(3, 11))`).
- **Lưu ý giới hạn môi trường kiểm thử**: Bộ test và ảnh chụp offscreen hiện chạy trên **Python 3.12.3 (Linux)** kèm kiểm toán AST 3.11 và kiểm metadata `Requires-Python` của mọi dependency. Khi triển khai tại máy công ty chạy Python 3.11 Windows, chạy lại `pytest -q` 1 lần để xác nhận cuối.

### Cài đặt trên Windows (PowerShell — Python 3.11)

```powershell
git clone https://github.com/enteesee/industrial-report-studio.git
cd industrial-report-studio

# 1. Tạo và kích hoạt môi trường ảo Python 3.11
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 2. Cài dependency chạy ứng dụng
pip install -r requirements.txt

# 3. (Tùy chọn cho test & đóng gói .exe) Cài dependency phát triển
pip install -r requirements-dev.txt

# 4. Chạy ứng dụng desktop
python run.py
# hoặc:
python -m app
```

### Cài đặt trên Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

# Nếu chạy test/build:
pip install -r requirements-dev.txt

python run.py
```

### Kiểm tra nhanh sau cài đặt

```bash
# 1. Kiểm tra import mọi module chính & thư viện (không cần mở cửa sổ)
python -c "import PySide6.QtQml, pptx, PIL, openpyxl, docx, pypdf, httpx; import app.pipeline, app.translate, app.style_reference; print('OK')"

# 2. Chạy toàn bộ bộ kiểm thử tự động (offscreen)
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software pytest -q
```

---

## 4. Cấu hình API OpenAI-compatible, Gateway nội bộ, Proxy, CA & Riêng tư

### Cam kết riêng tư (Local-first, không telemetry)
- **Không public thông tin ra ngoài**: ứng dụng chỉ gửi nội dung tới đúng **Base URL** bạn nhập khi bạn bấm chạy (qua proxy hệ thống hoặc proxy bạn cấu hình nếu bật). Proxy chỉ dùng để đi tới Base URL của bạn, không gửi dữ liệu tới bất kỳ đích nào khác.
- **Không telemetry, không analytics, không crash report, không tự kiểm tra cập nhật ra ngoài**.
- **API Key, mật khẩu proxy và giá trị Header phụ** chỉ lưu cục bộ **ngoài repo** tại `~/.industrial-report-studio/config.json` (quyền `chmod 600` trên POSIX), không ghi log, không trả giá trị thô về UI (`••••••••xxxx`) và tự động xóa sạch (`[REDACTED_...]`) khỏi mọi thông báo lỗi / chẩn đoán / clipboard. Hỗ trợ thêm biến môi trường `IRS_API_KEY` / `DASHSCOPE_API_KEY` / `OPENAI_API_KEY`.

### Gateway nội bộ công ty & Preset Nhà cung cấp / Region
Mở hộp thoại **Cài đặt → API & Token**:
1. **Chọn nhanh Preset nhà cung cấp / Region** (chỉ điền sẵn Base URL, không ghi đè API key hay Model):
   - **Gateway nội bộ công ty / Tự host**: chọn **Tùy chỉnh (Gateway nội bộ / Tự host)** rồi dán Base URL nội bộ đã có `/v1` (ví dụ `https://ai-gateway.corp.local/v1`, LiteLLM, vLLM, Ollama).
   - **Qwen DashScope công cộng** (key gắn cố định theo region): Bắc Kinh (`dashscope.aliyuncs.com`), Singapore (`dashscope-intl.aliyuncs.com`), Mỹ Virginia (`dashscope-us.aliyuncs.com`), Hồng Kông (`cn-hongkong.dashscope.aliyuncs.com`).
   - **OpenRouter** (`https://openrouter.ai/api/v1`) và **OpenAI** (`https://api.openai.com/v1`).
2. **Cấu hình Mạng công ty — Proxy, Chứng chỉ CA nội bộ & Header phụ**:
   - **Chế độ Proxy** (mặc định **Hệ thống**):
     - **Hệ thống (tự động)**: tự đọc proxy hệ thống trên **Windows** (Registry `HKCU\...\Internet Settings`: `ProxyEnable`, `ProxyServer`, `ProxyOverride` qua `winreg` stdlib), **macOS** (`scutil --proxy`) và **Linux** (biến môi trường `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY`). Tôn trọng `NO_PROXY` / `no_proxy` (gồm wildcard `*.domain`, hậu tố domain, `<local>`, CIDR).
     - **Thủ công**: nhập URL proxy `http://host:port` (có thể kèm `http://user:pass@host:port`, mật khẩu tự che khi hiển thị và lưu `chmod 600`), vẫn tôn trọng `NO_PROXY`.
     - **Tắt (đi thẳng)**: kết nối trực tiếp tới Base URL, bỏ qua mọi proxy hệ thống/môi trường.
   - **Chứng chỉ CA nội bộ (`ca_bundle_path`)**: khi gateway hoặc proxy công ty ký TLS bằng Root CA riêng (Python/httpx không tự dùng kho chứng chỉ Windows), bấm **Chọn file CA** để trỏ tới file `.pem` / `.crt` của công ty (báo lỗi rõ ngay trước khi gọi nếu file không tồn tại, không âm thầm bỏ qua).
   - **Xác minh SSL (`verify_ssl`)**: mặc định **BẬT**. Chỉ bật công tắc tắt xác minh SSL tạm thời để chẩn đoán (có cảnh báo đỏ rủi ro bảo mật). Thứ tự ưu tiên: **Tắt SSL (người dùng chủ động bật) > CA nội bộ > mặc định httpx/certifi**.
   - **Header phụ (`extra_headers`, tùy chọn)**: nhập JSON object `string → string` (ví dụ `{"X-Api-Version": "2025-01"}`) để áp vào mọi request; cấm ghi đè `Authorization`, `Host`, `Content-Length`. Giá trị header phụ được coi là nhạy cảm, lưu `chmod 600` và không bao giờ hiện trong chẩn đoán/log.
3. **Bấm `Tải danh sách model` hoặc `Test kết nối` ngay (kiểu Cline — không bị chặn khi `/models` lỗi)**:
   - Dùng trực tiếp Base URL, API key, Context Window (mặc định `250000`), Reasoning Effort (`low`/`medium`/`high`, mặc định `medium`), Proxy, CA/SSL và Header phụ đang gõ trên form (không cần bấm Lưu trước).
   - Tự chuẩn hóa Base URL (cắt `/chat/completions`, `/models`, tự thử `/v1` trên **cùng host** khi thiếu `/v1` — không bao giờ tự đổi domain/region) và tự lưu khi kết nối thành công.
   - **Tự fallback chat ping khi `/models` bị chặn/lỗi HTML/403/404/redirect**: nếu gateway chặn hoặc không hỗ trợ `GET /models` nhưng vẫn cho `POST /chat/completions`, cả **Test kết nối** lẫn **Tải danh sách model** sẽ tự ping tối thiểu `POST /chat/completions` (`max_tokens=16`, model đang chọn hoặc mặc định `qwen3.8-flash`). Nếu chat ping thành công, ứng dụng báo rõ `/models không dùng được nhưng chat chạy`, giữ model đang chọn/mặc định trong danh sách để dùng ngay và lưu `resolved_base_url`. Chỉ khi cả hai đều lỗi mới báo lỗi kèm chẩn đoán đầy đủ cả hai bước.
   - **Context Window & Reasoning Effort**: `context_window` (mặc định `250000`) chỉ dùng cục bộ cho ngưỡng cảnh báo/ngân sách token, **không gửi trường lạ lên API**. `reasoning_effort` (mặc định `medium`) được gửi trong payload chat (cả non-stream và stream); nếu provider từ chối (HTTP `400`/`422` nhắc `reasoning_effort`/`unsupported`), client tự bỏ trường này và thử lại 1 lần rồi ghi nhận fallback.
   - **Tương thích hành vi Cline / OpenAI SDK**:
     - Đường dẫn chuẩn `{base}/models` và `{base}/chat/completions`, `Accept: application/json`, chỉ gửi `Content-Type: application/json` cho `POST`, mặc định dùng proxy hệ thống (`proxy_mode="system"`).
     - `User-Agent`: OpenAI SDK gửi `OpenAI/Python ...` (hoặc `OpenAI/JS ...` ở Cline) kèm các header `X-Stainless-*`. Để tránh bị WAF/proxy công ty chặn bởi chuỗi UA tùy chế cũ (`IndustrialReportStudio/1.0 (+local desktop)`) mà vẫn trung thực (không giả mạo SDK/trình duyệt), client gửi `User-Agent: python-httpx/<version>` đúng với thư viện HTTP đang chạy và **không gửi bất kỳ header phụ mặc định nào** (không gửi `X-Stainless-*`).
     - Redirect: đặt `follow_redirects=False` để tuyệt đối không tự chuyển hướng kèm `Authorization` / API key sang host khác hoặc trang đăng nhập SSO.
4. **Chẩn đoán lỗi chi tiết & Sao chép chẩn đoán**:
   - Hiển thị rõ: mã trạng thái HTTP/mã lỗi, URL thực gọi, danh sách URL đã thử, **chi tiết phản hồi server đã scrub** (JSON `error.message`/`code`/`type` + text rút gọn), **header phản hồi hữu ích đã lọc** (`server`, `content-type`, `x-request-id`, `cf-ray` — tuyệt đối không lấy `set-cookie`), **đường đi mạng** (đi thẳng hay qua proxy `scheme://host:port` đã che mật khẩu), chế độ proxy, trạng thái CA/SSL và gợi ý riêng cho từng nhóm lỗi (`403` gateway nội bộ vs sai region, `SSL_ERROR`, `PROXY_ERROR`, `CA_BUNDLE_NOT_FOUND`).
   - Nút **Sao chép chẩn đoán** đã scrub sạch toàn bộ **API key**, **mật khẩu proxy** và **giá trị header phụ**.
- Khi chưa có API key, bấm **Khung mẫu** để tạo báo cáo `DỮ LIỆU MẪU` offline và test xuất PPTX/ZIP ngay.

---

## 5. Đóng gói `.exe` Windows (PyInstaller & Lưu ý LGPLv3)

Trong `.venv` Python 3.11 Windows đã cài `requirements-dev.txt`:

```powershell
pyinstaller --clean --noconfirm industrial_report_studio.spec
```

File thực thi xuất ra tại `dist\IndustrialReportStudio\IndustrialReportStudio.exe`.

> **Lưu ý tuân thủ giấy phép LGPLv3 của PySide6 / Qt 6**: Spec mặc định sử dụng chế độ **thư mục rời (`COLLECT` / `--onedir`, không đóng gói `--onefile`)** để các thư viện động Qt (`Qt6*.dll`, `PySide6`) nằm tách biệt, giúp người dùng cuối có thể tự thay thế thư viện Qt tương thích theo đúng yêu cầu của LGPLv3. Khi phân phối bản đóng gói, cần đính kèm file `LICENSE` của dự án và thông báo giấy phép LGPLv3 của Qt.

---

## 6. Lỗi thường gặp & Cách khắc phục

| Hiện tượng / Lỗi | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `ImportError: libEGL.so.1: cannot open shared object file` (Linux headless / container / CI) | Máy Linux tối giản chưa cài thư viện EGL runtime mà `PySide6.QtGui` cần liên kết động | Cài runtime hệ thống: `sudo apt-get update && sudo apt-get install -y libegl1 libegl-mesa0 libopengl0 libxcb-cursor0` rồi chạy test với `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software pytest -q`. |
| Lỗi `401 / 403` khi gọi Qwen DashScope | Sai vùng (region) Base URL so với nơi tạo API key (Beijing vs Singapore/Intl) | Đổi đúng Base URL theo region của key rồi bấm **Test kết nối**. |
| Máy công ty chặn ghi file Office / `.csv` lên ổ C (`OSError: Invalid argument`) | Chính sách DLP / Endpoint Security chặn ghi đuôi `.pptx/.xlsx/.docx/.csv` | Ứng dụng đã chuyển sang **đọc tại chỗ / trong RAM và KHÔNG copy tệp gốc** vào thư mục app (chỉ lưu metadata/trích xuất `.json`). Nếu chính sách chặn cả khi mở file Office lẻ, hãy nén các tệp vào `.zip` rồi nạp; khi xuất báo cáo chọn định dạng **ZIP chứa PPTX** (dựng PPTX thuần RAM, 0 file `.pptx` ghi ra đĩa). |
| Báo thiếu tệp PPTX gốc khi Sửa slide / Dịch tài liệu | Tệp `.pptx` hoặc `.zip` gốc đã bị di chuyển, đổi tên hoặc xóa sau khi nạp | Do ứng dụng không copy tệp gốc vào ổ C, hãy bấm **Đổi PPTX / ZIP** để chọn lại tệp gốc ở vị trí mới. |

| Lỗi `401 / 403 / 404` khi gọi Gateway nội bộ hoặc API công cộng | `401`: API key sai/hết hạn; `403`: chưa kết nối mạng/VPN công ty, sai chế độ proxy/NO_PROXY, thiếu quyền key/model, thiếu header phụ, hoặc sai region Base URL (DashScope công cộng); `404`: sai path `/v1` hoặc tên model | Với **Gateway nội bộ**, chọn preset **Tùy chỉnh**, dán Base URL nội bộ, kiểm tra VPN/mạng công ty, thử chế độ Proxy (**Hệ thống** / **Thủ công** / **Tắt** + `NO_PROXY`) và thêm **Header phụ** nếu gateway yêu cầu. Bấm **Sao chép chẩn đoán** (đã ẩn mọi bí mật) để xem chi tiết server, header phản hồi và đường đi mạng. |
| Lỗi chứng chỉ SSL / `CERTIFICATE_VERIFY_FAILED` (`SSL_ERROR`) hoặc lỗi kết nối proxy (`PROXY_ERROR` / `407`) | Python/httpx không tự dùng kho chứng chỉ gốc của Windows khi mạng công ty dùng Root CA riêng; hoặc proxy yêu cầu xác thực / cần bỏ qua proxy cho host nội bộ | Xuất file chứng chỉ Root CA công ty (`.pem`/`.crt`) và chọn ở mục **Chứng chỉ CA nội bộ** (chỉ bật tắt xác minh SSL tạm thời để chẩn đoán). Nếu gặp `PROXY_ERROR` / `407`, nhập URL proxy kèm `user:pass` ở chế độ **Thủ công** hoặc thêm host nội bộ vào **NO_PROXY** / chọn **Tắt (đi thẳng)**. |
| Máy công ty chặn ghi file `.pptx` lên ổ đĩa | Chính sách DLP / Endpoint Security chặn đuôi `.pptx` | Ở cột phải mục **Xuất file**, chọn **ZIP chứa PPTX**. Ứng dụng dựng PPTX hoàn toàn trong RAM (`io.BytesIO`) và chỉ ghi file `.zip`. |
| Style Reference báo API không nhận ảnh Vision | Model hoặc proxy hiện tại không hỗ trợ `image_url` | Ứng dụng tự động dùng bảng màu trích từ Pillow; kiểm tra và tinh chỉnh màu/font trực tiếp trong khung xem trước trước khi bấm **Áp phong cách**. |
| Sửa file `.pptx` có sẵn bị mất SmartArt / animation / đối tượng OLE | Giới hạn của thư viện `python-pptx` trên các slide được vẽ lại | Chỉ chọn sửa các slide cần thay đổi (slide không chọn giữ nguyên; deck không sửa gì trả nguyên byte gốc). Cảnh báo cũng được ghi rõ trong `manifest.json` và `qa_report.md`. |
| Font giao diện khác máy mẫu | Máy chưa cài font giao diện | Đã đóng gói sẵn bộ font chính thức **Be Vietnam Pro** (ưu tiên tiếng Việt), **Inter** và **JetBrains Mono** (SIL OFL 1.1) ngay trong `app/ui/assets/fonts/` cùng bộ icon SVG **Lucide** (ISC) — tự nạp lúc khởi động, đầy đủ dấu tiếng Việt trên mọi máy. |

---

## 7. Cấu trúc thư mục

```text
industrial-report-studio/
├── LICENSE                         # Giấy phép MIT của dự án
├── run.py                          # Điểm khởi chạy ứng dụng desktop
├── industrial_report_studio.spec   # Spec PyInstaller (--onedir tuân thủ LGPLv3)
├── requirements.txt                # Runtime dependencies (ghim Python 3.11+)
├── requirements-dev.txt            # Dev/Test/Packaging dependencies
├── pyproject.toml
├── app/
│   ├── __main__.py                 # Khởi động desktop PySide6/QML
│   ├── config.py                   # Cấu hình cục bộ ngoài repo (mask key, chmod 600)
│   ├── ai_client.py                # OpenAI-compatible, retry, streaming usage, vision image_url
│   ├── token_budget.py             # Ước lượng token, 5 ngưỡng nguồn, artifact max_tokens, routing, CSV
│   ├── cache.py                    # Cache SHA-256 + cache tầng 2 + invalidation từng phần
│   ├── kpi_engine.py               # Tính KPI & phát hiện bất thường bằng Python (0 token)
│   ├── code_context.py             # Chỉ mục AST/regex mã nguồn, trích đoạn & format khối code
│   ├── design_system.py            # Grid 12 cột, 14 archetype, variant validator WCAG, mức sáng tạo, theme.json
│   ├── slide_ir.py                 # Slide IR v2.0 (slide_id, citations, 4 quyền sửa, locks, diff Accept/Reject)
│   ├── source_registry.py          # Source Registry (SHA-256, vai trò, ưu tiên, lọc theo slide)
│   ├── storage_db.py               # Kho SQLite cục bộ (projects, sources, slides, versions, ai_runs, cache, glossaries)
│   ├── style_reference.py          # Trích phong cách từ ảnh (Pillow + Vision) & PPTX mẫu
│   ├── translate.py                # Dịch PPTX giữ layout, glossary/DNT, chống tràn chữ, cache dịch, ZIP RAM
│   ├── prompt_presets.py           # Mẫu lệnh sửa sẵn & lưu prompt preset tùy biến
│   ├── qc_code.py                  # QC hình học/schema/số liệu 0 token + qa_report.md
│   ├── ingest.py                   # Đọc đa định dạng (tài liệu, bảng, PPTX, code, ảnh) & chunking
│   ├── settings.py                 # Setting báo cáo đa kích thước + Preset CRUD
│   ├── templates.py                # 9 mẫu báo cáo, 14 layout, 6 theme công nghiệp, khung mẫu offline
│   ├── projects.py                 # Quản lý project, snapshot phiên bản, usage history (đồng bộ SQLite)
│   ├── pipeline.py                 # Pipeline tối ưu token (3 luồng, sửa slide fail có trần, merge/split)
│   ├── pptx_export.py              # Xuất PPTX native & ZIP thuần RAM (+ manifest.json, qa_report.md)
│   ├── skills_loader.py            # Quản lý Skill .md chuẩn Agent Skills (progressive disclosure)
│   └── ui/
│       ├── desktop.py              # Khởi chạy QQmlApplicationEngine, nạp font Be Vietnam Pro/Inter/JetBrains Mono & LucideIconProvider
│       ├── bridge.py               # StudioBridge (QObject / Property / Signal / Slot + UI_PALETTES 2026)
│       ├── workers.py              # QThread workers (Pipeline / Translate / StyleRef / API / Ingest / Export)
│       ├── assets/
│       │   ├── fonts/              # Be Vietnam Pro, Inter & JetBrains Mono TTF chính thức + OFL từng bộ
│       │   └── icons/              # 40+ Lucide SVG đơn sắc nét mảnh + LICENSE-Lucide.txt (ISC)
│       └── qml/                    # DesignTokens, StudioDropdown/Button/Switch/Segmented/TextField/ScrollBar/Chip, Main, LeftDock, RightInspector, SlidePreview, SlideEditor, SettingsDrawer, ThemePreviewCard
├── skills/                         # 01..05*.md chuẩn Agent Skills (YAML frontmatter + cookbook rules)
├── docs/                           # SPEC.md, RESEARCH.md, images/
└── tests/                          # Bộ kiểm thử pytest + tests/golden_samples/
```

---

### Đồ họa nâng cao + WYSIWYG + hiệu ứng
Slide `layout:"graphic"` + `graphic_spec` (cover_art / system_diagram / process_flow / donut_infographic / bar_infographic / cross_section / timeline_graphic / kiến trúc đa lĩnh vực ai_architecture, optical_system, software_architecture, electrical_control, mechanical_system, production_line, org_chart, data_flow / sơ đồ code code_flowchart, sequence_diagram, class_diagram, state_diagram, erd_diagram, call_graph, folder_tree, error_flow) hoặc `graphics` primitive tự do được biên dịch thành một scene duy nhất (canvas 1600x900). Live view QML, renderer kiểm chứng và PPTX native cùng đọc scene đó: tọa độ/màu/font/cỡ chữ/lớp y hệt, hình khối sửa được trong PowerPoint. Font slide chỉ dùng font cơ bản Windows có sẵn (Calibri/Arial/Times New Roman/Consolas/Courier New/Segoe UI/Tahoma/Verdana), **không nhúng font vào PPTX** (nhúng gây lỗi "Cannot be installed" trên máy công ty); đổi font/cỡ trong Cài đặt cập nhật live view ngay. Hiệu ứng tiết chế: chuyển slide fade/push/wipe/morph, xuất hiện fade/fly_in/wipe/zoom, bật/tắt bằng `animation.enabled`, live view ghi rõ hiệu ứng sẽ chạy. Ảnh đối chiếu live view ↔ file PPTX render lại: `docs/images/graphic-live-*.png` và `docs/images/graphic-pptx-*.png`.

## 8. Nguồn tham khảo & Giấy phép mã nguồn mở

Mã nguồn của dự án này phát hành theo giấy phép **MIT** (xem [LICENSE](LICENSE)). Dự án học hỏi kiến trúc và quy trình (không sao chép mã nguồn) từ:
- **ISA-101 High-Performance HMI**: nguyên tắc thiết kế giao diện kỹ thuật ít nhiễu, nền xám phân lớp, màu bão hòa dành cho cảnh báo.
- **PPT Master** (`hugohe3/ppt-master`, MIT): quy trình tách dàn ý/design spec → dựng slide native editable → speaker notes → QC.
- **Presenton** (`presenton/presenton`, Apache-2.0): layout theo schema, chọn theme bằng preview trực quan, BYOK OpenAI-compatible.
- **PPTAgent** (`icip-cas/PPTAgent`, MIT): pipeline plan → implement → reflect/QC.
- **Nova**: dự án tham khảo người dùng nêu trong spec (đã ghi chú trong `docs/RESEARCH.md`, không sao chép tài nguyên hay mã nguồn).

### Danh sách thư viện bên thứ ba

| Thư viện | Phiên bản | Mục đích | Giấy phép |
| --- | --- | --- | --- |
| PySide6 (Qt for Python) | `6.8.3` | Giao diện desktop Qt 6 / QML | LGPLv3 / GPLv2+ |
| python-pptx | `1.0.2` | Đọc / sửa / dựng PPTX native editable | MIT |
| Pillow | `13.0.0` | Trích bảng màu từ ảnh mẫu Style Reference | MIT-CMU (HPND) |
| httpx | `0.28.1` | HTTP client async OpenAI-compatible + streaming | BSD-3-Clause |
| openpyxl | `3.1.5` | Đọc bảng tính Excel `.xlsx` | MIT |
| python-docx | `1.1.2` | Đọc tài liệu Word `.docx` | MIT |
| pypdf | `5.1.0` | Trích văn bản từ `.pdf` | BSD-3-Clause |
| pytest (dev) | `8.3.4` | Kiểm thử tự động | MIT |
| PyInstaller (dev) | `>=6.10.0,<7.0` | Đóng gói `.exe` Windows | GPLv2+ (with bootloader exception) |
| Inter Font (rsms/inter) | `v4.1` | Font giao diện & trình chiếu hỗ trợ đầy đủ tiếng Việt (`app/ui/assets/fonts/`) | SIL OFL 1.1 (`OFL-Inter.txt`) |
| JetBrains Mono | `v2.304` | Font monospace cho số liệu, bảng, KPI & mã nguồn (`app/ui/assets/fonts/`) | SIL OFL 1.1 (`OFL-JetBrainsMono.txt`) |
| Lucide Icons | `latest` | Bộ icon SVG đơn sắc nét mảnh (`app/ui/assets/icons/`) | ISC (`LICENSE-Lucide.txt`, gồm phần Feather MIT) |

Toàn bộ dữ liệu mẫu đi kèm đều gắn nhãn **DỮ LIỆU MẪU**; ứng dụng không chứa API key hay thông tin công ty thật và không gửi dữ liệu ra ngoài ngoại trừ Base URL API do người dùng cấu hình.
