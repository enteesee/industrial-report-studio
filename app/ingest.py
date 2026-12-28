"""Đọc tài liệu đa định dạng, tính KPI bằng code, cache SHA-256, chunking & truy hồi đoạn liên quan."""

from __future__ import annotations

import csv
import io
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

from app.cache import compute_sha256_bytes, get_cached_analysis, set_cached_analysis
from app.code_context import CODE_EXTENSIONS, detect_code_language, index_code_symbols
from app.config import get_config_dir
from app.kpi_engine import compute_sources_kpi_digest
from app.source_registry import infer_source_role
from app.token_budget import estimate_tokens_heuristic

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB / file
SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".xlsx", ".docx", ".pdf", ".pptx"}
SUPPORTED_CODE_EXTENSIONS = set(CODE_EXTENSIONS)
SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED_EXTENSIONS = SUPPORTED_TEXT_EXTENSIONS | SUPPORTED_CODE_EXTENSIONS | SUPPORTED_IMAGE_EXTENSIONS

DEFAULT_CHUNK_SIZE_CHARS = 6000
DEFAULT_CHUNK_OVERLAP_CHARS = 300
DEFAULT_CONTEXT_WARN_TOKENS = 12000


class IngestError(Exception):
    """Lỗi rõ ràng khi không thể đọc file đầu vào."""

    def __init__(self, message: str, filename: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.filename = filename


def get_uploads_dir() -> Path:
    """Thư mục lưu file tải lên cục bộ (ưu tiên IRS_UPLOADS_DIR hoặc trong thư mục config local)."""
    override = os.environ.get("IRS_UPLOADS_DIR", "").strip()
    base = Path(override).expanduser() if override else (get_config_dir() / "uploads")
    base.mkdir(parents=True, exist_ok=True)
    return base


def save_uploaded_blob(filename: str, content: bytes) -> tuple[str, Path]:
    """Lưu bản sao nguyên gốc cục bộ với ID duy nhất (không bao giờ ghi đè file gốc)."""
    ext = Path(filename or "file").suffix.lower()
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename or "file").stem)[:48] or "file"
    file_id = f"{uuid.uuid4().hex[:12]}_{safe_stem}{ext}"
    dest = get_uploads_dir() / file_id
    dest.write_bytes(content)
    return file_id, dest


def get_uploaded_blob_path(file_id: str) -> Optional[Path]:
    """Tra cứu đường dẫn file đã lưu an toàn (chống path traversal)."""
    if not file_id or "/" in file_id or "\\" in file_id or ".." in file_id:
        return None
    candidate = get_uploads_dir() / file_id
    if candidate.exists() and candidate.is_file():
        return candidate
    return None


def delete_uploaded_blob(file_id: str) -> bool:
    path = get_uploaded_blob_path(file_id)
    if path is None:
        return False
    try:
        path.unlink()
        return True
    except OSError:
        return False


def _decode_text_bytes(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1258", "cp1252", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _table_to_markdown(headers: list[str], rows: list[list[str]], max_rows: int = 80) -> str:
    if not headers and not rows:
        return ""
    col_count = max(len(headers), max((len(r) for r in rows), default=0))
    if col_count == 0:
        return ""
    norm_headers = [
        (headers[i] if i < len(headers) else f"Cột {i + 1}").replace("|", "/").strip()
        for i in range(col_count)
    ]
    lines = [
        "| " + " | ".join(norm_headers) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in rows[:max_rows]:
        padded = [
            (row[i] if i < len(row) else "").replace("|", "/").replace("\n", " ").strip()
            for i in range(col_count)
        ]
        lines.append("| " + " | ".join(padded) + " |")
    if len(rows) > max_rows:
        lines.append(f"... (còn {len(rows) - max_rows} dòng nữa)")
    return "\n".join(lines)


def _extract_csv(content: bytes) -> tuple[str, list[dict[str, Any]]]:
    text = _decode_text_bytes(content)
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    all_rows = [[cell.strip() for cell in row] for row in reader if any(c.strip() for c in row)]
    if not all_rows:
        return "", []
    headers = all_rows[0]
    rows = all_rows[1:]
    table_obj = {"name": "CSV", "headers": headers, "rows": rows[:500], "total_rows": len(rows)}
    md = _table_to_markdown(headers, rows, max_rows=200)
    return md, [table_obj]


def _extract_xlsx(content: bytes) -> tuple[str, list[dict[str, Any]]]:
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except Exception as exc:
        raise IngestError(f"Không thể đọc file Excel (.xlsx): {exc}") from exc

    sections: list[str] = []
    tables: list[dict[str, Any]] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            raw_rows: list[list[str]] = []
            for row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else str(v).strip() for v in row]
                if any(vals):
                    raw_rows.append(vals)
            if not raw_rows:
                continue
            headers = raw_rows[0]
            rows = raw_rows[1:]
            tables.append(
                {
                    "name": sheet_name,
                    "headers": headers,
                    "rows": rows[:500],
                    "total_rows": len(rows),
                }
            )
            sections.append(f"### Sheet: {sheet_name}\n{_table_to_markdown(headers, rows, max_rows=200)}")
    finally:
        wb.close()

    return "\n\n".join(sections), tables


def _extract_docx(content: bytes) -> tuple[str, list[dict[str, Any]]]:
    try:
        doc = Document(io.BytesIO(content))
    except Exception as exc:
        raise IngestError(f"Không thể đọc file Word (.docx): {exc}") from exc

    parts: list[str] = []
    for para in doc.paragraphs:
        txt = para.text.strip()
        if txt:
            parts.append(txt)

    tables: list[dict[str, Any]] = []
    for idx, tbl in enumerate(doc.tables, start=1):
        raw_rows: list[list[str]] = []
        for row in tbl.rows:
            vals = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(vals):
                raw_rows.append(vals)
        if not raw_rows:
            continue
        headers = raw_rows[0]
        rows = raw_rows[1:]
        tables.append(
            {
                "name": f"Bảng {idx}",
                "headers": headers,
                "rows": rows[:200],
                "total_rows": len(rows),
            }
        )
        parts.append(f"\n### Bảng {idx}\n{_table_to_markdown(headers, rows, max_rows=200)}")

    return "\n".join(parts), tables


def _extract_pdf(content: bytes) -> tuple[str, list[dict[str, Any]]]:
    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise IngestError(f"Không thể đọc file PDF: {exc}") from exc

    pages: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            txt = (page.extract_text() or "").strip()
        except Exception:
            txt = ""
        if txt:
            pages.append(f"--- Trang {idx} ---\n{txt}")
    if not pages:
        return (
            "[Cảnh báo: File PDF không trích xuất được lớp văn bản — có thể là PDF scan dạng ảnh; ứng dụng không tích hợp OCR offline.]",
            [],
        )
    return "\n\n".join(pages), []


def _extract_chart_from_shape(shape: Any) -> Optional[dict[str, Any]]:
    try:
        chart = shape.chart
        chart_type_name = str(chart.chart_type).upper()
        if "PIE" in chart_type_name:
            ctype = "pie"
        elif "LINE" in chart_type_name:
            ctype = "line"
        else:
            ctype = "column"

        title_text = ""
        if chart.has_title and chart.chart_title.has_text_frame:
            title_text = chart.chart_title.text_frame.text.strip()

        categories: list[str] = []
        series_list: list[dict[str, Any]] = []
        if chart.plots:
            plot = chart.plots[0]
            try:
                categories = [str(c.label) for c in plot.categories]
            except Exception:
                categories = []
            for s in plot.series:
                vals: list[float] = []
                for v in s.values:
                    try:
                        vals.append(float(v))
                    except (TypeError, ValueError):
                        vals.append(0.0)
                series_list.append({"name": str(s.name or "Chuỗi"), "values": vals})

        if not categories and series_list:
            categories = [f"Mục {i + 1}" for i in range(len(series_list[0]["values"]))]

        if categories and series_list:
            return {
                "type": ctype,
                "title": title_text,
                "categories": categories,
                "series": series_list,
            }
    except Exception:
        return None
    return None


def parse_pptx_to_slide_plan(
    content: bytes,
    filename: str = "uploaded.pptx",
    source_pptx_id: str = "",
) -> dict[str, Any]:
    """Đọc file .pptx có sẵn thành slide plan có cấu trúc để sửa từng slide (Chế độ A)."""
    try:
        prs = Presentation(io.BytesIO(content))
    except Exception as exc:
        raise IngestError(f"Không thể đọc file PowerPoint (.pptx): {exc}", filename=filename) from exc

    slides_data: list[dict[str, Any]] = []
    deck_title = Path(filename).stem
    deck_subtitle = f"Nhập từ file gốc: {filename}"

    for idx, slide in enumerate(prs.slides):
        title = ""
        text_blocks: list[str] = []
        table_data: Optional[dict[str, Any]] = None
        chart_data: Optional[dict[str, Any]] = None
        images_count = 0

        try:
            if slide.shapes.title and slide.shapes.title.has_text_frame:
                title = slide.shapes.title.text_frame.text.strip()
        except Exception:
            title = ""

        for shape in slide.shapes:
            if getattr(shape, "shape_type", None) == 13:
                images_count += 1
            if getattr(shape, "has_table", False) and table_data is None:
                tbl = shape.table
                raw_rows: list[list[str]] = []
                for row in tbl.rows:
                    vals = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                    if any(vals):
                        raw_rows.append(vals)
                if raw_rows:
                    table_data = {"headers": raw_rows[0], "rows": raw_rows[1:]}
            if getattr(shape, "has_chart", False) and chart_data is None:
                chart_data = _extract_chart_from_shape(shape)
            if getattr(shape, "has_text_frame", False):
                lines = [
                    p.text.strip()
                    for p in shape.text_frame.paragraphs
                    if p.text and p.text.strip()
                ]
                if not lines:
                    continue
                joined = "\n".join(lines)
                if title and joined == title:
                    continue
                if not title and idx >= 0 and len(lines[0]) <= 100:
                    title = lines[0]
                    if len(lines) > 1:
                        text_blocks.extend(lines[1:])
                else:
                    text_blocks.extend(lines)

        notes = ""
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            notes = ""

        if idx == 0 and not table_data and not chart_data:
            guessed_layout = "cover"
            if title:
                deck_title = title
            if text_blocks:
                deck_subtitle = text_blocks[0][:140]
        elif chart_data is not None:
            guessed_layout = "chart"
        elif table_data is not None:
            guessed_layout = "table"
        elif idx == len(prs.slides) - 1 and any(
            kw in (title or "").lower() for kw in ("kết luận", "tổng kết", "conclusion", "next step")
        ):
            guessed_layout = "conclusion"
        else:
            guessed_layout = "two-col" if len(text_blocks) >= 6 else "agenda"

        conclusion = ""
        bullets: list[str] = []
        if text_blocks:
            if guessed_layout != "cover" and len(text_blocks) >= 2 and len(text_blocks[0]) <= 150:
                conclusion = text_blocks[0]
                bullets = text_blocks[1:]
            else:
                bullets = text_blocks

        slide_obj: dict[str, Any] = {
            "layout": guessed_layout,
            "title": title or f"Slide {idx + 1}",
            "conclusion": conclusion,
            "bullets": bullets[:12],
            "kpis": [],
            "table": table_data,
            "chart": chart_data,
            "risks": [],
            "notes": notes,
            "source": f"Nguồn: {filename} (Slide {idx + 1})",
            "original_slide_index": idx,
            "edited": False,
            "images_count": images_count,
            "raw_text": "\n".join([title] + text_blocks).strip(),
        }
        if guessed_layout == "two-col" and len(bullets) >= 4:
            mid = len(bullets) // 2
            slide_obj["left_title"] = "Nội dung 1"
            slide_obj["left_bullets"] = bullets[:mid]
            slide_obj["right_title"] = "Nội dung 2"
            slide_obj["right_bullets"] = bullets[mid:]

        slides_data.append(slide_obj)

    return {
        "title": deck_title,
        "subtitle": deck_subtitle,
        "theme": "industrial-steel-dark",
        "source_pptx_id": source_pptx_id,
        "source_pptx_name": filename,
        "slides": slides_data,
    }


def _extract_pptx_text_and_tables(content: bytes, filename: str) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    plan = parse_pptx_to_slide_plan(content, filename=filename)
    sections: list[str] = []
    tables: list[dict[str, Any]] = []

    for idx, slide in enumerate(plan["slides"], start=1):
        lines = [f"### Slide {idx}: {slide['title']}"]
        if slide.get("conclusion"):
            lines.append(f"Kết luận: {slide['conclusion']}")
        for b in slide.get("bullets") or []:
            lines.append(f"- {b}")
        if slide.get("table"):
            tbl = slide["table"]
            tables.append(
                {
                    "name": f"Slide {idx}",
                    "headers": tbl.get("headers", []),
                    "rows": tbl.get("rows", []),
                    "total_rows": len(tbl.get("rows", [])),
                }
            )
            lines.append(_table_to_markdown(tbl.get("headers", []), tbl.get("rows", [])))
        if slide.get("chart"):
            ch = slide["chart"]
            lines.append(
                f"[Biểu đồ {ch.get('type')}: {ch.get('title') or ''} | danh mục={ch.get('categories')} | chuỗi={ch.get('series')}]"
            )
        if slide.get("images_count"):
            lines.append(f"[Có {slide['images_count']} hình ảnh nhúng trong slide gốc]")
        if slide.get("notes"):
            lines.append(f"Ghi chú diễn giả: {slide['notes']}")
        sections.append("\n".join(lines))

    return "\n\n".join(sections), tables, plan


def ingest_file(
    filename: str,
    content: bytes,
    *,
    persist: bool = True,
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """
    Đọc 1 file đầu vào, tính KPI tự động bằng Python cho CSV/XLSX/DOCX,
    và cache kết quả phân tích theo mã băm SHA-256 trên đĩa local (SPEC 12.4).
    """
    if not filename:
        raise IngestError("Thiếu tên file tải lên.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise IngestError(
            f"File '{filename}' vượt quá giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            filename=filename,
        )
    if len(content) == 0:
        raise IngestError(f"File '{filename}' rỗng (0 byte).", filename=filename)

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        supported_str = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise IngestError(
            f"Định dạng '{ext or 'không rõ'}' chưa được hỗ trợ. Hỗ trợ: {supported_str}.",
            filename=filename,
        )

    sha256 = compute_sha256_bytes(content)

    file_id = ""
    saved_path = ""
    if persist:
        file_id, path_obj = save_uploaded_blob(filename, content)
        saved_path = str(path_obj)

    if use_cache:
        cached = get_cached_analysis(sha256, namespace="ingest", cache_dir=cache_dir)
        if isinstance(cached, dict) and cached.get("extension") == ext:
            result = dict(cached)
            result["filename"] = filename
            result["file_id"] = file_id
            result["saved_path"] = saved_path
            result["sha256"] = sha256
            result["cache_hit"] = True
            if isinstance(result.get("parsed_pptx"), dict):
                result["parsed_pptx"] = dict(result["parsed_pptx"])
                result["parsed_pptx"]["source_pptx_id"] = file_id
                result["parsed_pptx"]["source_pptx_name"] = filename
            return result

    tables: list[dict[str, Any]] = []
    warnings: list[str] = []
    parsed_pptx: Optional[dict[str, Any]] = None
    kind = "document"

    code_language = ""
    code_symbols: list[str] = []

    if ext in (".txt", ".md"):
        text = _decode_text_bytes(content)
    elif ext in SUPPORTED_CODE_EXTENSIONS:
        kind = "code"
        text = _decode_text_bytes(content)
        code_language = detect_code_language(filename)
        code_symbols = [s["name"] for s in index_code_symbols(text, filename)]
    elif ext == ".csv":
        text, tables = _extract_csv(content)
    elif ext == ".xlsx":
        text, tables = _extract_xlsx(content)
    elif ext == ".docx":
        text, tables = _extract_docx(content)
    elif ext == ".pdf":
        text, tables = _extract_pdf(content)
        if "không trích xuất được lớp văn bản" in text:
            warnings.append("File PDF không có lớp text (có thể là bản scan ảnh; app không có OCR offline).")
    elif ext == ".pptx":
        text, tables, parsed_pptx = _extract_pptx_text_and_tables(content, filename)
        parsed_pptx["source_pptx_id"] = file_id
        kind = "pptx"
    elif ext in SUPPORTED_IMAGE_EXTENSIONS:
        kind = "image"
        text = (
            f"[Tệp hình ảnh tham chiếu: {filename} ({len(content)} bytes). "
            "Ứng dụng lưu tệp cục bộ kèm ghi chú nhưng KHÔNG chạy OCR offline — hãy thêm mô tả số liệu/bối cảnh vào ô ghi chú nếu muốn AI trích dẫn.]"
        )
        warnings.append(
            "Ảnh tham chiếu đã được lưu cục bộ (không tích hợp OCR offline — bổ sung ghi chú chữ nếu cần AI đọc số liệu)."
        )
    else:
        raise IngestError(f"Không thể xử lý định dạng {ext}.", filename=filename)

    # Tối ưu token: tự động tính KPI + bất thường bằng Python cho bảng CSV/XLSX/DOCX
    kpi_digest: Optional[dict[str, Any]] = None
    compact_digest = ""
    if tables:
        kpi_digest = compute_sources_kpi_digest(tables, source_name=filename)
        compact_digest = kpi_digest.get("compact_summary", "")

    role = infer_source_role(filename, kind=kind)
    result = {
        "source_id": f"src_{sha256[:10]}",
        "file_id": file_id,
        "saved_path": saved_path,
        "filename": filename,
        "extension": ext,
        "kind": kind,
        "role": role,
        "code_language": code_language,
        "code_symbols": code_symbols,
        "size_bytes": len(content),
        "chars": len(text),
        "estimated_tokens": estimate_tokens_heuristic(compact_digest or text),
        "raw_estimated_tokens": estimate_tokens_heuristic(text),
        "text": text,
        "tables": tables,
        "tables_count": len(tables),
        "kpi_digest": kpi_digest,
        "compact_digest": compact_digest,
        "warnings": warnings,
        "parsed_pptx": parsed_pptx,
        "sha256": sha256,
        "cache_hit": False,
    }

    if use_cache:
        cacheable = {
            k: v for k, v in result.items() if k not in ("file_id", "saved_path", "cache_hit")
        }
        set_cached_analysis(sha256, cacheable, namespace="ingest", cache_dir=cache_dir)

    return result


def estimate_tokens(text: str) -> int:
    """Ước lượng số token an toàn (wrapper tương thích ngược)."""
    return estimate_tokens_heuristic(text)


def split_text_into_chunks(
    text: str,
    *,
    chunk_size_chars: int = DEFAULT_CHUNK_SIZE_CHARS,
    overlap_chars: int = DEFAULT_CHUNK_OVERLAP_CHARS,
) -> list[str]:
    """Chia văn bản rất dài thành các đoạn sạch (ưu tiên ngắt đoạn/dòng), không cắt cụt im lặng."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    total = len(cleaned)
    safe_overlap = max(0, min(overlap_chars, chunk_size_chars // 4))

    while start < total:
        end = min(total, start + chunk_size_chars)
        if end < total:
            break_pos = cleaned.rfind("\n\n", start + chunk_size_chars // 2, end)
            if break_pos == -1:
                break_pos = cleaned.rfind("\n", start + chunk_size_chars // 2, end)
            if break_pos == -1:
                break_pos = cleaned.rfind(". ", start + chunk_size_chars // 2, end)
            if break_pos != -1 and break_pos > start:
                end = break_pos + 1

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= total:
            break
        next_start = end - safe_overlap
        if next_start <= start:
            next_start = end
        start = next_start

    return chunks


@dataclass
class ChunkingReport:
    used_sources: list[dict[str, Any]] = field(default_factory=list)
    total_chars: int = 0
    estimated_tokens: int = 0
    chunk_count: int = 0
    chunks: list[dict[str, Any]] = field(default_factory=list)
    needs_chunk_summary: bool = False
    context_warning: Optional[str] = None
    log_lines: list[str] = field(default_factory=list)

    def to_dict(self, include_chunks: bool = False) -> dict[str, Any]:
        data: dict[str, Any] = {
            "used_sources": self.used_sources,
            "total_chars": self.total_chars,
            "estimated_tokens": self.estimated_tokens,
            "chunk_count": self.chunk_count,
            "needs_chunk_summary": self.needs_chunk_summary,
            "context_warning": self.context_warning,
            "log_lines": self.log_lines,
        }
        if include_chunks:
            data["chunks"] = self.chunks
        return data


def build_reference_chunks(
    references: list[dict[str, Any]],
    free_text: str = "",
    *,
    chunk_size_chars: int = DEFAULT_CHUNK_SIZE_CHARS,
    overlap_chars: int = DEFAULT_CHUNK_OVERLAP_CHARS,
    context_warn_tokens: int = DEFAULT_CONTEXT_WARN_TOKENS,
    prefer_compact_kpi: bool = True,
) -> ChunkingReport:
    """
    Tổng hợp kho tham chiếu (sắp xếp theo mức ưu tiên priority 1=Cao -> 3=Thấp, nhãn `[Nguồn: tên]`)
    và chia chunk minh bạch kèm cảnh báo giới hạn context.
    Nếu nguồn có `compact_digest` (từ KPI engine Python), ưu tiên dùng bản rút gọn khi `prefer_compact_kpi=True`.
    """
    used_sources: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []
    total_chars = 0

    all_items: list[tuple[int, int, str, str, str, bool, bool]] = []
    for idx, ref in enumerate(references or [], start=1):
        if not isinstance(ref, dict):
            continue
        if ref.get("enabled", True) is False:
            continue
        name = str(ref.get("name") or ref.get("filename") or f"Nguồn {idx}").strip()
        raw_content = str(ref.get("content") or ref.get("text") or "").strip()
        compact = str(ref.get("compact_digest") or "").strip()
        used_compact = False
        if prefer_compact_kpi and compact and len(compact) < len(raw_content):
            content = compact
            used_compact = True
        else:
            content = raw_content
        note = str(ref.get("note") or "").strip()
        combined = content
        if note:
            combined = f"{combined}\n[Ghi chú bổ sung]: {note}".strip()
        if not combined:
            continue
        kind = str(ref.get("kind") or "reference")
        try:
            prio = int(ref.get("priority", 2))
        except (TypeError, ValueError):
            prio = 2
        prio = max(1, min(3, prio))
        cache_hit = bool(ref.get("cache_hit", False))
        all_items.append((prio, idx, name, kind, combined, used_compact, cache_hit))

    # Ưu tiên cao lên trước
    all_items.sort(key=lambda item: (item[0], item[1]))

    if (free_text or "").strip():
        all_items.append((1, 9999, "Văn bản tham chiếu trực tiếp", "text", free_text.strip(), False, False))

    prio_labels = {1: "Cao", 2: "Vừa", 3: "Thấp"}
    chunk_index = 0
    for prio, _orig_i, name, kind, content, used_compact, cache_hit in all_items:
        source_chunks = split_text_into_chunks(
            content,
            chunk_size_chars=chunk_size_chars,
            overlap_chars=overlap_chars,
        )
        total_chars += len(content)
        src_tokens = estimate_tokens_heuristic(content)
        used_sources.append(
            {
                "name": name,
                "kind": kind,
                "priority": prio,
                "priority_label": prio_labels.get(prio, "Vừa"),
                "chars": len(content),
                "estimated_tokens": src_tokens,
                "chunks": len(source_chunks),
                "used_compact_kpi": used_compact,
                "cache_hit": cache_hit,
            }
        )
        for local_idx, piece in enumerate(source_chunks, start=1):
            chunk_index += 1
            header = f"[Nguồn: {name} | Ưu tiên: {prio_labels.get(prio, 'Vừa')} | Phần {local_idx}/{len(source_chunks)}]"
            chunks.append(
                {
                    "chunk_index": chunk_index,
                    "source_name": name,
                    "priority": prio,
                    "part": local_idx,
                    "parts_total": len(source_chunks),
                    "chars": len(piece),
                    "text": f"{header}\n{piece}",
                }
            )

    est_tokens = sum(src["estimated_tokens"] for src in used_sources)
    needs_summary = len(chunks) > 1 or est_tokens > (context_warn_tokens // 2)

    context_warning: Optional[str] = None
    if est_tokens >= context_warn_tokens:
        context_warning = (
            f"Cảnh báo giới hạn context: Tổng tài liệu tham chiếu dài {total_chars:,} ký tự "
            f"(~{est_tokens:,} token, chia thành {len(chunks)} chunk). "
            "Hệ thống sẽ tóm tắt trích xuất theo từng chunk và truy hồi đoạn liên quan thay vì cắt cụt im lặng — "
            "hãy đảm bảo model đủ context hoặc tắt bớt nguồn không cần thiết."
        )
    elif len(chunks) > 1:
        context_warning = (
            f"Tài liệu tham chiếu dài {total_chars:,} ký tự (~{est_tokens:,} token) được chia thành "
            f"{len(chunks)} chunk để xử lý đầy đủ, không cắt cụt."
        )

    log_lines = [
        f"Kho tham chiếu đang bật: {len(used_sources)} nguồn | Tổng {total_chars:,} ký tự (~{est_tokens:,} token ước tính) | {len(chunks)} chunk.",
    ]
    for src in used_sources:
        tags = []
        if src["used_compact_kpi"]:
            tags.append("KPI-Python")
        if src["cache_hit"]:
            tags.append("CACHE HIT")
        tag_str = f" [{' · '.join(tags)}]" if tags else ""
        log_lines.append(
            f"  • [Nguồn: {src['name']}] (Ưu tiên {src['priority_label']}){tag_str} — "
            f"{src['chars']:,} ký tự (~{src['estimated_tokens']:,} tok, {src['chunks']} chunk)"
        )
    if context_warning:
        log_lines.append(f"  ! {context_warning}")

    return ChunkingReport(
        used_sources=used_sources,
        total_chars=total_chars,
        estimated_tokens=est_tokens,
        chunk_count=len(chunks),
        chunks=chunks,
        needs_chunk_summary=needs_summary,
        context_warning=context_warning,
        log_lines=log_lines,
    )


def retrieve_relevant_chunks(
    chunks: list[dict[str, Any]],
    query: str,
    *,
    top_k: int = 4,
    max_total_chars: int = 12000,
) -> list[dict[str, Any]]:
    """
    Truy hồi top-K chunk liên quan nhất theo từ khóa/tiêu đề slide (thuần Python, 0 token AI)
    để tránh gửi toàn bộ kho tài liệu lặp lại ở mỗi slide (SPEC 12.4).
    """
    if not chunks:
        return []
    if len(chunks) <= top_k:
        return list(chunks)

    query_tokens = {
        tok
        for tok in re.findall(r"[A-Za-zÀ-ỹ0-9_]{2,}", (query or "").lower())
        if len(tok) >= 2
    }
    scored: list[tuple[float, int, dict[str, Any]]] = []
    for idx, ch in enumerate(chunks):
        text_lower = str(ch.get("text") or "").lower()
        prio = int(ch.get("priority", 2))
        prio_bonus = (4 - prio) * 1.5
        hits = sum(1 for tok in query_tokens if tok in text_lower)
        # Ưu tiên thêm đoạn chứa số liệu KPI
        num_bonus = 1.0 if re.search(r"\d+(?:\.\d+)?\s*%", text_lower) else 0.0
        score = hits * 3.0 + prio_bonus + num_bonus
        scored.append((score, idx, ch))

    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen: list[tuple[int, dict[str, Any]]] = []
    used_chars = 0
    for _score, orig_idx, ch in scored:
        ch_len = len(str(ch.get("text") or ""))
        if chosen and used_chars + ch_len > max_total_chars:
            continue
        chosen.append((orig_idx, ch))
        used_chars += ch_len
        if len(chosen) >= top_k:
            break

    chosen.sort(key=lambda item: item[0])
    return [c for _i, c in chosen]


def build_extractive_chunk_digest(chunk: dict[str, Any], max_chars: int = 1200) -> str:
    """Tóm tắt trích xuất giữ số liệu/bảng/từ khóa khi xử lý nhanh offline hoặc fallback."""
    raw = str(chunk.get("text") or "")
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not lines:
        return ""
    header = lines[0]
    scored: list[tuple[int, int, str]] = []
    for idx, line in enumerate(lines[1:], start=1):
        score = 0
        if re.search(r"\d", line):
            score += 3
        if "|" in line or ":" in line:
            score += 2
        if any(
            kw in line.lower()
            for kw in (
                "oee", "kpi", "ppm", "fpy", "mtbf", "mttr", "downtime", "spi", "cpi",
                "rủi ro", "nguyên nhân", "hành động", "mục tiêu", "kết luận", "dữ liệu mẫu",
            )
        ):
            score += 3
        if idx <= 3:
            score += 2
        scored.append((score, idx, line))

    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen_indices: list[int] = []
    acc_len = len(header) + 1
    for _score, idx, line in scored:
        if acc_len + len(line) + 1 > max_chars and chosen_indices:
            continue
        chosen_indices.append(idx)
        acc_len += len(line) + 1
        if acc_len >= max_chars:
            break

    chosen_indices.sort()
    body_lines = [lines[i] for i in chosen_indices]
    return "\n".join([header] + body_lines)
