"""Đọc tài liệu đa định dạng, tính KPI bằng code, cache SHA-256, chunking & truy hồi đoạn liên quan."""

from __future__ import annotations

import ast
import csv
import errno
import html.parser
import io
import os
import posixpath
import re
import stat as stat_module
import threading
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from urllib.parse import unquote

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
MAX_ZIP_BYTES = 50 * 1024 * 1024  # 50 MB / file .zip nén
MAX_ZIP_FILES = 60  # Tối đa 60 tệp con hợp lệ trong 1 file .zip
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB tổng dung lượng giải nén
MAX_ZIP_COMPRESSION_RATIO = 100.0  # Chống zip bomb (áp dụng khi file giải nén > 1 MB)
ZIP_RATIO_MIN_BYTES = 1024 * 1024  # 1 MB

SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".xlsx", ".xls", ".docx", ".pdf", ".pptx"}
SUPPORTED_CODE_EXTENSIONS = set(CODE_EXTENSIONS)
SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED_ARCHIVE_EXTENSIONS = {".zip"}
SUPPORTED_EXTENSIONS = SUPPORTED_TEXT_EXTENSIONS | SUPPORTED_CODE_EXTENSIONS | SUPPORTED_IMAGE_EXTENSIONS
ALL_SUPPORTED_INPUT_EXTENSIONS = SUPPORTED_EXTENSIONS | SUPPORTED_ARCHIVE_EXTENSIONS

CORPORATE_ZIP_HINT = "Máy công ty chặn đuôi Office? Nén vào .zip rồi nạp"

DEFAULT_CHUNK_SIZE_CHARS = 6000
DEFAULT_CHUNK_OVERLAP_CHARS = 300
DEFAULT_CONTEXT_WARN_TOKENS = 12000


def build_reference_file_filters() -> list[str]:
    """Bộ lọc FileDialog đa dạng dùng chung cho mọi nơi nạp tham chiếu (có ZIP)."""
    all_exts = " ".join(f"*{ext}" for ext in sorted(ALL_SUPPORTED_INPUT_EXTENSIONS))
    office_exts = "*.pptx *.xlsx *.xls *.csv *.docx *.pdf *.zip"
    code_exts = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_CODE_EXTENSIONS | {".md", ".txt"}))
    img_exts = "*.png *.jpg *.jpeg *.webp *.zip"
    return [
        f"Tất cả tệp hỗ trợ ({all_exts})",
        f"Tài liệu Office, PDF & ZIP ({office_exts})",
        f"Mã nguồn, Cấu hình & Văn bản ({code_exts})",
        f"Ảnh mẫu & ZIP ({img_exts})",
        "Gói nén ZIP (*.zip)",
        "Tất cả tệp (*.*)",
    ]


def build_pptx_or_zip_file_filters() -> list[str]:
    """Bộ lọc FileDialog cho Sửa slide, Dịch tài liệu, Tạo theme từ PPTX (hỗ trợ cả ZIP chứa PPTX và chọn file đa dạng)."""
    all_exts = " ".join(f"*{ext}" for ext in sorted(ALL_SUPPORTED_INPUT_EXTENSIONS))
    return [
        "PowerPoint hoặc ZIP chứa PPTX (*.pptx *.zip)",
        "PowerPoint (*.pptx)",
        "Gói nén ZIP (*.zip)",
        f"Tất cả tệp hỗ trợ ({all_exts})",
        "Tất cả tệp (*.*)",
    ]


def build_style_ref_file_filters() -> list[str]:
    """Bộ lọc FileDialog cho Style Reference (ảnh mẫu, PPTX mẫu, ZIP chứa ảnh/PPTX)."""
    all_exts = " ".join(f"*{ext}" for ext in sorted(ALL_SUPPORTED_INPUT_EXTENSIONS))
    return [
        "Ảnh, PPTX & ZIP mẫu (*.png *.jpg *.jpeg *.webp *.pptx *.zip)",
        f"Tất cả tệp hỗ trợ ({all_exts})",
        "Tất cả tệp (*.*)",
    ]


class IngestError(Exception):
    """Lỗi rõ ràng khi không thể đọc file đầu vào."""

    def __init__(self, message: str, filename: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.filename = filename


def _unwrap_qurl_repr(txt: str) -> str:
    """Bóc repr của QUrl khi bị str() hóa: ``PySide6.QtCore.QUrl('file:///...')``.

    Đây là gốc lỗi "không thấy tệp" ở các đường nạp nhiều tệp: QVariantList từ QML
    chứa QUrl thật, ``str(qurl)`` cho repr chứ không phải URL. Tên tệp chứa dấu nháy
    đơn (O'Brien) làm regex ``[^'"]+`` cũ gãy, nên bóc bằng literal_eval.
    """
    m = re.match(r"^(?:[\w.]+\.)?QUrl\((.*)\)$", txt, flags=re.DOTALL)
    if not m:
        return txt
    inner = m.group(1).strip()
    try:
        val = ast.literal_eval(inner)
    except (SyntaxError, ValueError):
        val = None
    if isinstance(val, str):
        return val.strip()
    if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in ("'", '"'):
        return inner[1:-1].strip()
    return inner


def _strip_wrapping_quotes(txt: str) -> str:
    """Bỏ dấu nháy bao quanh đường dẫn (copy-as-path của Explorer bọc nháy kép)."""
    for _ in range(2):
        if len(txt) < 2 or txt[0] != txt[-1] or txt[0] not in ("'", '"'):
            break
        inner = txt[1:-1].strip()
        # Nháy đơn chỉ bóc khi bên trong trông như đường dẫn/URL, tránh cắt tên tệp
        # thật bắt đầu+kết thúc bằng nháy đơn.
        if txt[0] == "'" and not re.search(r"[/\\]|^[A-Za-z]:|^file:", inner, flags=re.IGNORECASE):
            break
        txt = inner
    return txt


def normalize_local_path(raw: Any) -> str:
    """Hàm chuẩn hóa đường dẫn DUY NHẤT cho mọi đường nạp/xuất tệp.

    Nhận: QUrl thật (duck-type ``toString``), repr QUrl do ``str()`` hóa, file URL
    percent-encoded (``%20``/``%23``/UTF-8 tiếng Việt) hoặc chưa encode (dấu ``#``,
    ``?``, khoảng trắng, nháy đơn trong tên), ``file://localhost/...``, UNC
    ``file://server/share`` / ``\\\\server\\share`` / ổ mạng, đường dẫn Windows
    ``C:\\...`` có/không nháy bao, ``~/...``. Trả đường dẫn hệ thống sạch.

    KHÔNG dùng urlparse/QUrl để parse chuỗi: dấu ``#`` chưa encode trong tên thư mục
    (vd ``C#``) sẽ bị cắt thành fragment -> "không tìm thấy tệp".
    """
    if raw is None:
        return ""
    if isinstance(raw, os.PathLike):
        txt = os.fspath(raw)
    elif isinstance(raw, str):
        txt = raw
    else:
        # QUrl thật từ QML FileDialog/FolderDialog/kéo thả: toString() giữ nguyên
        # %23 và cả # chưa encode (fragment nằm trong chuỗi), parser dưới xử lý tiếp.
        to_string = getattr(raw, "toString", None)
        if callable(to_string):
            txt = str(to_string())
        else:
            txt = str(raw)
    txt = _strip_wrapping_quotes(_unwrap_qurl_repr(txt.strip()))
    if not txt:
        return ""
    if txt.lower().startswith("file:"):
        rest = txt[5:].replace("\\", "/")
        if rest.startswith("////"):
            rest = "//" + rest[4:]  # file:////server/share -> UNC //server/share
        elif rest.startswith("///"):
            rest = rest[2:]  # ///C:/ -> /C:/ ; ///home -> /home
        elif rest.startswith("//"):
            body = rest[2:]
            low = body.lower()
            if low == "localhost":
                rest = "/"
            elif low.startswith("localhost/"):
                rest = body[len("localhost"):]  # //localhost/C:/ -> /C:/
            elif re.match(r"^[A-Za-z][:|](/|$)", body):
                rest = body  # file://C:/path (một số công cụ sinh dạng này)
            else:
                rest = "//" + body  # UNC //server/share
        # rest còn lại: /C:/..., /home/..., C:/..., hoặc tương đối — giữ nguyên,
        # # và ? trong tên tệp KHÔNG bị cắt.
        path_part = unquote(rest, encoding="utf-8", errors="replace")
        # /C:/ -> C:/ ; /C|/ -> C:/ ; C|/ -> C:/
        path_part = re.sub(r"^/([A-Za-z])[:|](?=/|$)", r"\1:", path_part)
        path_part = re.sub(r"^([A-Za-z])\|(?=/|$)", r"\1:", path_part)
        if os.name == "nt":
            path_part = path_part.replace("/", "\\")
        return path_part
    if txt == "~" or txt.startswith("~/") or txt.startswith("~\\"):
        return os.path.expanduser(txt)
    return txt


def format_os_error_vi(
    exc: OSError, filename: str, *, action: str = "đọc", path: str = ""
) -> str:
    """Chuyển OSError sang thông báo tiếng Việt: tệp nào, đường dẫn đã hiểu, nguyên nhân thật."""
    err_no = getattr(exc, "errno", None)
    win_err = getattr(exc, "winerror", None)
    name = filename or "tệp"
    if isinstance(exc, FileNotFoundError) or err_no == errno.ENOENT or win_err in (2, 3):
        msg = (
            f"Không tìm thấy tệp '{name}' để {action}. "
            "Kiểm tra lại xem tệp có bị di chuyển/xóa hoặc đường dẫn mạng (UNC) có đang truy cập được không."
        )
    elif isinstance(exc, IsADirectoryError) or err_no == errno.EISDIR:
        msg = f"'{name}' là một thư mục, không phải tệp tin hợp lệ để {action}."
    elif win_err in (32, 33) or err_no in (errno.EBUSY, errno.EAGAIN):
        msg = (
            f"Tệp '{name}' đang bị khóa bởi ứng dụng khác (ví dụ Excel/Word/PowerPoint đang mở). "
            f"Hãy đóng tệp đó trước khi nạp, hoặc nén vào .zip rồi nạp."
        )
    elif isinstance(exc, PermissionError) or err_no in (errno.EACCES, errno.EPERM) or win_err == 5:
        msg = (
            f"Không có quyền {action} tệp '{name}' (bị chặn quyền truy cập hoặc chính sách bảo mật công ty). "
            f"{CORPORATE_ZIP_HINT}."
        )
    elif err_no == errno.EINVAL or win_err in (22, 123, 87):
        msg = (
            f"Hệ điều hành từ chối {action} tệp '{name}' (Invalid argument — có thể chính sách bảo mật chặn đuôi Office "
            f"hoặc đường dẫn chứa ký tự không hợp lệ). {CORPORATE_ZIP_HINT}."
        )
    elif err_no == errno.ENOSPC or win_err == 112:
        msg = f"Không đủ dung lượng ổ đĩa khi {action} tệp '{name}'."
    elif err_no == errno.ENAMETOOLONG or win_err == 206:
        msg = f"Đường dẫn tệp '{name}' quá dài so với giới hạn hệ điều hành. Hãy di chuyển tệp sang thư mục ngắn hơn."
    else:
        msg = f"Lỗi hệ thống khi {action} tệp '{name}': {exc}. {CORPORATE_ZIP_HINT}."
    understood = (path or "").strip()
    if understood and understood != name:
        msg += f" Đường dẫn đã hiểu: '{understood}'."
    return msg


def read_file_bytes_safe(raw_path: Any) -> tuple[str, bytes, Path]:
    """Đọc tệp từ đĩa an toàn với QUrl/file URL/tiếng Việt/khoảng trắng/#/UNC, lỗi nêu đường dẫn đã hiểu + nguyên nhân."""
    norm = normalize_local_path(raw_path)
    if not norm:
        raise IngestError("Đường dẫn tệp trống (không nhận được đường dẫn từ hộp thoại chọn tệp/kéo thả).")
    p = Path(norm)
    display_name = p.name or norm
    try:
        st = p.stat()
    except FileNotFoundError as exc:
        raise IngestError(
            f"Không tìm thấy tệp '{display_name}' để đọc. Đường dẫn đã hiểu: '{norm}'. "
            "Kiểm tra lại xem tệp có bị di chuyển/xóa hoặc đường dẫn mạng (UNC) có đang truy cập được không.",
            filename=display_name,
        ) from exc
    except OSError as exc:
        # exists() nuốt mọi OSError thành False -> báo sai "không thấy tệp" khi thật ra
        # là mất quyền/UNC không tới được; stat() giữ nguyên nhân thật.
        raise IngestError(
            format_os_error_vi(exc, display_name, action="đọc", path=norm), filename=display_name
        ) from exc
    if stat_module.S_ISDIR(st.st_mode):
        raise IngestError(
            f"'{display_name}' là thư mục, không phải tệp tin. Đường dẫn đã hiểu: '{norm}'. "
            "Hãy chọn tệp hoặc nén thư mục thành .zip.",
            filename=display_name,
        )
    size = st.st_size
    ext = p.suffix.lower()
    limit = MAX_ZIP_BYTES if ext == ".zip" else MAX_UPLOAD_BYTES
    if size > limit:
        mb = size / (1024 * 1024)
        lim_mb = limit // (1024 * 1024)
        raise IngestError(
            f"Tệp '{display_name}' quá lớn ({mb:.1f} MB > giới hạn {lim_mb} MB). Đường dẫn đã hiểu: '{norm}'.",
            filename=display_name,
        )
    try:
        content = p.read_bytes()
    except OSError as exc:
        raise IngestError(
            format_os_error_vi(exc, display_name, action="đọc", path=norm), filename=display_name
        ) from exc
    return display_name, content, p


def get_uploads_dir() -> Path:
    """
    Thư mục uploads cũ (giữ tên hàm tương thích ngược, KHÔNG tự tạo và KHÔNG ghi bất kỳ file gốc/.bin nào vào đây).
    Mọi file tham chiếu được đọc tại chỗ hoặc trong RAM; chỉ lưu metadata + hash + nội dung trích xuất (.json/.txt).
    """
    override = os.environ.get("IRS_UPLOADS_DIR", "").strip()
    return Path(override).expanduser() if override else (get_config_dir() / "uploads")


# Bộ nhớ phiên làm việc (CHỈ trong RAM, KHÔNG bao giờ ghi file gốc ra đĩa)
_SESSION_PPTX_LOCK = threading.Lock()
_SESSION_PPTX_BYTES: dict[str, bytes] = {}


def cache_session_pptx_bytes(key: str, content: bytes) -> None:
    """Giữ bytes PPTX gốc trong RAM phiên làm việc hiện tại (không ghi xuống đĩa)."""
    cleaned = (key or "").strip()
    if not cleaned or not content:
        return
    with _SESSION_PPTX_LOCK:
        _SESSION_PPTX_BYTES[cleaned] = bytes(content)


def get_session_pptx_bytes(key: str) -> Optional[bytes]:
    """Lấy lại bytes PPTX gốc từ RAM phiên làm việc hiện tại."""
    cleaned = (key or "").strip()
    if not cleaned:
        return None
    with _SESSION_PPTX_LOCK:
        return _SESSION_PPTX_BYTES.get(cleaned)


def clear_session_pptx_bytes(key: Optional[str] = None) -> None:
    """Xóa bộ nhớ đệm PPTX trong RAM phiên làm việc (toàn bộ hoặc theo khóa)."""
    with _SESSION_PPTX_LOCK:
        if key is None:
            _SESSION_PPTX_BYTES.clear()
        else:
            _SESSION_PPTX_BYTES.pop((key or "").strip(), None)


def get_uploaded_blob_path(file_id: str) -> Optional[Path]:
    """
    Tương thích ngược: ứng dụng KHÔNG copy tệp tham chiếu gốc vào thư mục app nữa (kể cả đuôi .bin),
    nên hàm luôn trả None trừ khi tồn tại tệp legacy không còn được sinh mới.
    """
    if not file_id or "/" in file_id or "\\" in file_id or ".." in file_id:
        return None
    uploads = get_uploads_dir()
    if not uploads.exists():
        return None
    candidate = uploads / file_id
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


def check_source_pptx_status(source_pptx: Optional[dict[str, Any]]) -> tuple[bool, str, str]:
    """
    Kiểm tra tính sẵn sàng của tệp PPTX gốc (đọc tại chỗ từ đường dẫn user chọn hoặc trong RAM phiên).
    Trả `(available, error_message_vi, display_name)`. Nếu tệp gốc bị dời/xóa thì báo rõ yêu cầu chọn lại.
    """
    if not isinstance(source_pptx, dict) or not source_pptx:
        return False, "Chưa nạp file PPTX gốc (hoặc file .zip chứa 1 PPTX).", ""

    display_name = str(
        source_pptx.get("filename")
        or source_pptx.get("original_filename")
        or "deck.pptx"
    ).strip()
    raw_path = str(source_pptx.get("archive_path") or source_pptx.get("source_path") or "").strip()
    norm_path = normalize_local_path(raw_path) if raw_path else ""

    if norm_path:
        p = Path(norm_path)
        if p.exists() and p.is_file():
            return True, "", display_name
        return (
            False,
            f"Không tìm thấy tệp PPTX gốc '{display_name}' tại '{norm_path}' "
            "(tệp có thể đã bị di chuyển hoặc xóa). Vui lòng chọn lại tệp PPTX / ZIP gốc.",
            display_name,
        )

    # Không có đường dẫn trên đĩa (nạp thuần RAM trong phiên) -> kiểm tra bộ nhớ phiên
    for k in (
        str(source_pptx.get("source_id") or ""),
        str(source_pptx.get("sha256") or ""),
        str(source_pptx.get("file_id") or ""),
    ):
        if k and get_session_pptx_bytes(k) is not None:
            return True, "", display_name

    # Tương thích ngược với project cũ từng lưu file_id legacy trên đĩa
    legacy_id = str(source_pptx.get("file_id") or "").strip()
    if legacy_id:
        legacy_p = get_uploaded_blob_path(legacy_id)
        if legacy_p is not None and legacy_p.exists():
            return True, "", display_name

    return (
        False,
        f"Tệp PPTX gốc '{display_name}' không còn đường dẫn gốc hoặc chưa được nạp lại trong phiên này. "
        "Vui lòng chọn lại tệp PPTX / ZIP gốc.",
        display_name,
    )


def resolve_source_pptx_bytes(source_pptx: Optional[dict[str, Any]]) -> tuple[Optional[bytes], str]:
    """
    Đọc bytes PPTX gốc tại chỗ từ đường dẫn user chọn (hoặc giải nén ZIP trong RAM / lấy từ RAM phiên).
    TUYỆT ĐỐI KHÔNG copy hay ghi file PPTX ra thư mục app.
    Nếu tệp gốc bị dời/xóa thì trả `(None, thông báo tiếng Việt rõ ràng yêu cầu chọn lại)`.
    """
    ok, err_msg, display_name = check_source_pptx_status(source_pptx)
    if not ok or not isinstance(source_pptx, dict):
        return None, err_msg

    raw_path = str(source_pptx.get("archive_path") or source_pptx.get("source_path") or "").strip()
    norm_path = normalize_local_path(raw_path) if raw_path else ""
    from_zip = bool(source_pptx.get("from_zip", False))
    inner_path = str(source_pptx.get("inner_path") or "").strip()

    if norm_path:
        try:
            dname, raw_bytes, _p = read_file_bytes_safe(norm_path)
            if from_zip or Path(norm_path).suffix.lower() == ".zip":
                pptx_bytes = extract_pptx_member_from_zip_bytes(dname, raw_bytes, inner_path=inner_path)
            else:
                pptx_bytes = raw_bytes
        except IngestError as exc:
            return (
                None,
                f"Không thể đọc lại tệp PPTX gốc '{display_name}': {exc.message} "
                "Vui lòng kiểm tra hoặc chọn lại tệp PPTX / ZIP gốc.",
            )
        except OSError as exc:
            return (
                None,
                f"{format_os_error_vi(exc, display_name, action='đọc lại')} "
                "Vui lòng chọn lại tệp PPTX / ZIP gốc.",
            )
        for k in (str(source_pptx.get("source_id") or ""), str(source_pptx.get("sha256") or "")):
            if k:
                cache_session_pptx_bytes(k, pptx_bytes)
        return pptx_bytes, ""

    # Phiên nạp thuần RAM (không có đường dẫn đĩa)
    for k in (
        str(source_pptx.get("source_id") or ""),
        str(source_pptx.get("sha256") or ""),
        str(source_pptx.get("file_id") or ""),
    ):
        if k:
            cached = get_session_pptx_bytes(k)
            if cached is not None:
                return cached, ""

    legacy_id = str(source_pptx.get("file_id") or "").strip()
    if legacy_id:
        legacy_p = get_uploaded_blob_path(legacy_id)
        if legacy_p is not None and legacy_p.exists():
            try:
                return legacy_p.read_bytes(), ""
            except OSError as exc:
                return None, format_os_error_vi(exc, display_name, action="đọc lại")

    return (
        None,
        f"Tệp PPTX gốc '{display_name}' không còn sẵn sàng. Vui lòng chọn lại tệp PPTX / ZIP gốc.",
    )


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


class _SimpleHtmlTableParser(html.parser.HTMLParser):
    """Trích bảng từ các file `.xls` xuất từ ERP/SCADA thực chất là HTML table."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._in_table = False
        self._in_row = False
        self._in_cell = False
        self._cur_table: list[list[str]] = []
        self._cur_row: list[str] = []
        self._cur_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t == "table":
            self._in_table = True
            self._cur_table = []
        elif t == "tr" and self._in_table:
            self._in_row = True
            self._cur_row = []
        elif t in ("td", "th") and self._in_row:
            self._in_cell = True
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            self._cur_row.append("".join(self._cur_cell).strip())
            self._in_cell = False
        elif t == "tr" and self._in_row:
            if any(c.strip() for c in self._cur_row):
                self._cur_table.append(self._cur_row)
            self._in_row = False
        elif t == "table" and self._in_table:
            if self._cur_table:
                self.tables.append(self._cur_table)
            self._in_table = False

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_cell.append(data)


def _extract_xls(content: bytes, filename: str = "data.xls") -> tuple[str, list[dict[str, Any]]]:
    """
    Đọc file `.xls` linh hoạt:
    1. Nếu là `.xlsx` đổi tên (header PK ZIP) -> đọc bằng openpyxl.
    2. Nếu máy có `xlrd` -> đọc binary `.xls` trực tiếp trong RAM.
    3. Nếu là bảng HTML / XML Spreadsheet 2003 / TSV xuất từ ERP mang đuôi `.xls` -> trích bảng thuần Python.
    4. Nếu là binary OLE2 `.xls` cũ và thiếu `xlrd` -> báo lỗi tiếng Việt rõ ràng kèm hướng dẫn.
    """
    if content[:2] == b"PK":
        return _extract_xlsx(content)

    # Thử xlrd nếu môi trường có cài đặt
    try:
        import xlrd  # type: ignore

        wb = xlrd.open_workbook(file_contents=content)
        sections: list[str] = []
        tables: list[dict[str, Any]] = []
        for sheet in wb.sheets():
            raw_rows: list[list[str]] = []
            for r_idx in range(sheet.nrows):
                vals = [str(sheet.cell_value(r_idx, c_idx)).strip() for c_idx in range(sheet.ncols)]
                if any(vals):
                    raw_rows.append(vals)
            if not raw_rows:
                continue
            headers = raw_rows[0]
            rows = raw_rows[1:]
            tables.append({"name": sheet.name, "headers": headers, "rows": rows[:500], "total_rows": len(rows)})
            sections.append(f"### Sheet: {sheet.name}\n{_table_to_markdown(headers, rows, max_rows=200)}")
        if sections:
            return "\n\n".join(sections), tables
    except ImportError:
        pass
    except Exception:
        pass

    # Kiểm tra HTML / XML / văn bản phân tách lưu dưới đuôi .xls (rất phổ biến ở báo cáo ERP/SAP)
    is_ole2 = content[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    if not is_ole2:
        decoded = _decode_text_bytes(content)
        low = decoded.lower()
        if "<table" in low and "<tr" in low:
            parser = _SimpleHtmlTableParser()
            parser.feed(decoded)
            if parser.tables:
                sections = []
                tables = []
                for idx, raw_rows in enumerate(parser.tables, start=1):
                    headers = raw_rows[0]
                    rows = raw_rows[1:]
                    tname = f"Sheet {idx}"
                    tables.append({"name": tname, "headers": headers, "rows": rows[:500], "total_rows": len(rows)})
                    sections.append(f"### {tname}\n{_table_to_markdown(headers, rows, max_rows=200)}")
                return "\n\n".join(sections), tables
        if "<workbook" in low and "<row" in low:
            try:
                root = ET.fromstring(decoded)
                sections = []
                tables = []
                ws_idx = 0
                for elem in root.iter():
                    if elem.tag.lower().endswith("worksheet"):
                        ws_idx += 1
                        ws_name = elem.attrib.get("{urn:schemas-microsoft-com:office:spreadsheet}Name") or f"Sheet {ws_idx}"
                        raw_rows = []
                        for row_el in elem.iter():
                            if row_el.tag.lower().endswith("row"):
                                vals = []
                                for cell_el in row_el:
                                    if cell_el.tag.lower().endswith("cell"):
                                        txt = "".join(cell_el.itertext()).strip()
                                        vals.append(txt)
                                if any(vals):
                                    raw_rows.append(vals)
                        if raw_rows:
                            headers = raw_rows[0]
                            rows = raw_rows[1:]
                            tables.append({"name": ws_name, "headers": headers, "rows": rows[:500], "total_rows": len(rows)})
                            sections.append(f"### Sheet: {ws_name}\n{_table_to_markdown(headers, rows, max_rows=200)}")
                if sections:
                    return "\n\n".join(sections), tables
            except ET.ParseError:
                pass
        # Thử đọc như TSV/CSV
        md_csv, tbls_csv = _extract_csv(content)
        if tbls_csv:
            return md_csv, tbls_csv

    raise IngestError(
        f"Tệp '{filename}' là định dạng Excel nhị phân cũ (.xls 97-2003) chưa có thư viện xlrd. "
        f"Hãy lưu lại sang .xlsx hoặc .csv (nếu máy công ty chặn đuôi Office thì nén vào .zip rồi nạp).",
        filename=filename,
    )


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
            # Sheet ẩn/rất ẩn không nạp và không gửi AI (có thể chứa dữ liệu nội bộ).
            if getattr(ws, "sheet_state", "visible") != "visible":
                continue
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
        "theme": "editorial-executive",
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
    source_path: str = "",
    archive_path: str = "",
    inner_path: str = "",
) -> dict[str, Any]:
    """
    Đọc 1 file đầu vào tại chỗ / trong RAM (KHÔNG copy tệp gốc vào thư mục app, kể cả đổi đuôi `.bin`),
    tính KPI tự động bằng Python cho CSV/XLSX/DOCX, và chỉ lưu metadata + hash + nội dung trích xuất
    dạng `.json` an toàn vào cache theo mã băm SHA-256 (SPEC 12.4).
    """
    _ = persist  # Giữ tham số tương thích ngược; TUYỆT ĐỐI không copy file gốc ra đĩa.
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
        # Đuôi lạ/không đuôi: đọc dạng text nếu nội dung an toàn (không byte NUL, giải mã được)
        if b"\x00" not in content[:8192]:
            try:
                content[:8192].decode("utf-8")
                ext = ".txt"
            except UnicodeDecodeError:
                pass
        if ext not in SUPPORTED_EXTENSIONS:
            supported_str = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise IngestError(
                f"Định dạng '{ext or 'không rõ'}' chưa được hỗ trợ. Hỗ trợ: {supported_str}.",
                filename=filename,
            )

    sha256 = compute_sha256_bytes(content)
    source_id = f"src_{sha256[:10]}"
    norm_source_path = normalize_local_path(source_path) if source_path else ""
    norm_archive_path = normalize_local_path(archive_path) if archive_path else ""

    # Với PPTX gốc (phục vụ Sửa slide / Dịch tài liệu), giữ bytes trong RAM phiên làm việc
    # thay vì copy file ra đĩa; ưu tiên đọc lại tại chỗ từ source_path khi cần.
    if ext == ".pptx":
        cache_session_pptx_bytes(source_id, content)
        cache_session_pptx_bytes(sha256, content)

    file_id = ""
    saved_path = ""

    if use_cache:
        cached = get_cached_analysis(sha256, namespace="ingest", cache_dir=cache_dir)
        if isinstance(cached, dict) and cached.get("extension") == ext:
            result = dict(cached)
            result["source_id"] = source_id
            result["filename"] = filename
            result["original_filename"] = filename
            result["file_id"] = file_id
            result["saved_path"] = saved_path
            result["source_path"] = norm_source_path
            result["archive_path"] = norm_archive_path
            result["sha256"] = sha256
            result["cache_hit"] = True
            result["from_zip"] = False
            result["archive_name"] = ""
            result["inner_path"] = inner_path
            result["origin_label"] = ""
            if isinstance(result.get("parsed_pptx"), dict):
                result["parsed_pptx"] = dict(result["parsed_pptx"])
                result["parsed_pptx"]["source_pptx_id"] = source_id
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
    elif ext == ".xls":
        text, tables = _extract_xls(content, filename=filename)
    elif ext == ".docx":
        text, tables = _extract_docx(content)
    elif ext == ".pdf":
        text, tables = _extract_pdf(content)
        if "không trích xuất được lớp văn bản" in text:
            warnings.append("File PDF không có lớp text (có thể là bản scan ảnh; app không có OCR offline).")
    elif ext == ".pptx":
        text, tables, parsed_pptx = _extract_pptx_text_and_tables(content, filename)
        parsed_pptx["source_pptx_id"] = source_id
        kind = "pptx"
    elif ext in SUPPORTED_IMAGE_EXTENSIONS:
        kind = "image"
        text = (
            f"[Tệp hình ảnh tham chiếu: {filename} ({len(content)} bytes). "
            "Ứng dụng đọc tại chỗ (không copy tệp gốc vào thư mục app) kèm ghi chú nhưng KHÔNG chạy OCR offline — "
            "hãy thêm mô tả số liệu/bối cảnh vào ô ghi chú nếu muốn AI trích dẫn.]"
        )
        warnings.append(
            "Ảnh tham chiếu đã được ghi nhận tại chỗ (không copy tệp gốc, không tích hợp OCR offline — bổ sung ghi chú chữ nếu cần AI đọc số liệu)."
        )
    else:
        raise IngestError(f"Không thể xử lý định dạng {ext}.", filename=filename)

    # Tối ưu token: tự động tính KPI + bất thường bằng Python cho bảng CSV/XLSX/DOCX
    kpi_digest: Optional[dict[str, Any]] = None
    compact_digest = ""
    if tables:
        kpi_digest = compute_sources_kpi_digest(tables, source_name=filename)
        compact_digest = kpi_digest.get("compact_summary", "")

    role = infer_source_role(filename, kind=kind, extension=ext)
    result = {
        "source_id": source_id,
        "file_id": file_id,
        "saved_path": saved_path,
        "source_path": norm_source_path,
        "archive_path": norm_archive_path,
        "filename": filename,
        "original_filename": filename,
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
        "from_zip": False,
        "archive_name": "",
        "inner_path": inner_path,
        "origin_label": "",
    }

    if use_cache:
        cacheable = {
            k: v
            for k, v in result.items()
            if k not in (
                "file_id",
                "saved_path",
                "source_path",
                "archive_path",
                "cache_hit",
                "from_zip",
                "archive_name",
                "inner_path",
                "origin_label",
            )
        }
        set_cached_analysis(sha256, cacheable, namespace="ingest", cache_dir=cache_dir)

    return result


# ---------------------- HỖ TRỢ ĐỌC ZIP TRỰC TIẾP TRONG RAM (0 FILE OFFICE TRÊN ĐĨA) ----------------------


def _is_ignored_zip_member(raw_name: str) -> bool:
    """Bỏ qua thư mục, metadata macOS (__MACOSX, .DS_Store, ._*) và tệp ẩn trong ZIP."""
    if not raw_name or raw_name.endswith("/") or raw_name.endswith("\\"):
        return True
    norm = raw_name.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return True
    for seg in parts:
        if seg == "__MACOSX":
            return True
        if seg in (".DS_Store", "Thumbs.db", "desktop.ini"):
            return True
        if seg.startswith("._"):
            return True
        if seg.startswith(".") and seg not in (".", ".."):
            return True
    return False


def _validate_zip_member_path(raw_name: str, zip_name: str) -> str:
    """Chặn path traversal (../, đường dẫn tuyệt đối, ổ đĩa Windows, null byte) trong ZIP."""
    if "\x00" in raw_name:
        raise IngestError(
            f"Chặn tệp ZIP '{zip_name}' không an toàn (tên tệp con chứa ký tự null).",
            filename=zip_name,
        )
    unified = raw_name.replace("\\", "/")
    if unified.startswith("/") or re.match(r"^[A-Za-z]:", unified):
        raise IngestError(
            f"Chặn tệp ZIP '{zip_name}' không an toàn (phát hiện đường dẫn tuyệt đối / path traversal: '{raw_name}').",
            filename=zip_name,
        )
    parts = [p for p in unified.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise IngestError(
            f"Chặn tệp ZIP '{zip_name}' không an toàn (phát hiện path traversal '..' trong '{raw_name}').",
            filename=zip_name,
        )
    cleaned = posixpath.normpath("/".join(parts))
    if not cleaned or cleaned == "." or cleaned.startswith("..") or cleaned.startswith("/"):
        raise IngestError(
            f"Chặn tệp ZIP '{zip_name}' không an toàn (đường dẫn tệp con không hợp lệ: '{raw_name}').",
            filename=zip_name,
        )
    return cleaned


def _read_zip_member_bounded(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    *,
    remaining_budget: int,
    zip_name: str,
    inner_path: str,
) -> bytes:
    """
    Đọc 1 tệp con từ ZIP trong RAM theo luồng có trần dung lượng & tỉ lệ nén (chống zip bomb,
    không tin tưởng mù quáng vào `info.file_size` trong header ZIP).
    """
    if info.flag_bits & 0x1:
        raise IngestError(
            f"Tệp ZIP '{zip_name}' đang được đặt mật khẩu bảo vệ (mục '{inner_path}'). Hãy giải nén và nén lại không mật khẩu.",
            filename=zip_name,
        )

    max_for_member = min(MAX_UPLOAD_BYTES, remaining_budget)
    # Kiểm tra nhanh header trước khi đọc
    if info.file_size > MAX_UPLOAD_BYTES:
        raise IngestError(
            f"Tệp '{inner_path}' trong '{zip_name}' vượt giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB / tệp.",
            filename=zip_name,
        )
    if info.file_size > remaining_budget:
        raise IngestError(
            f"Chặn tệp ZIP '{zip_name}': tổng dung lượng giải nén vượt giới hạn {MAX_ZIP_UNCOMPRESSED_BYTES // (1024 * 1024)} MB (chống zip bomb).",
            filename=zip_name,
        )
    if info.file_size >= ZIP_RATIO_MIN_BYTES:
        comp = max(1, int(info.compress_size))
        ratio = info.file_size / comp
        if ratio > MAX_ZIP_COMPRESSION_RATIO:
            raise IngestError(
                f"Chặn tệp ZIP '{zip_name}' nghi ngờ zip bomb: '{inner_path}' có tỉ lệ nén {ratio:.0f}:1 (vượt ngưỡng {MAX_ZIP_COMPRESSION_RATIO:.0f}:1).",
                filename=zip_name,
            )

    buf = bytearray()
    chunk_sz = 65536
    try:
        with zf.open(info, "r") as stream:
            while True:
                chunk = stream.read(chunk_sz)
                if not chunk:
                    break
                buf.extend(chunk)
                if len(buf) > max_for_member:
                    if len(buf) > MAX_UPLOAD_BYTES:
                        raise IngestError(
                            f"Chặn tệp ZIP '{zip_name}': '{inner_path}' giải nén thực tế vượt {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
                            filename=zip_name,
                        )
                    raise IngestError(
                        f"Chặn tệp ZIP '{zip_name}': tổng dung lượng giải nén thực tế vượt giới hạn {MAX_ZIP_UNCOMPRESSED_BYTES // (1024 * 1024)} MB (chống zip bomb).",
                        filename=zip_name,
                    )
                if len(buf) >= ZIP_RATIO_MIN_BYTES:
                    comp = max(1, int(info.compress_size))
                    ratio = len(buf) / comp
                    if ratio > MAX_ZIP_COMPRESSION_RATIO:
                        raise IngestError(
                            f"Chặn tệp ZIP '{zip_name}' nghi ngờ zip bomb: '{inner_path}' đạt tỉ lệ nén thực tế {ratio:.0f}:1 (vượt ngưỡng {MAX_ZIP_COMPRESSION_RATIO:.0f}:1).",
                            filename=zip_name,
                        )
    except IngestError:
        raise
    except RuntimeError as exc:
        raise IngestError(
            f"Không thể đọc mục '{inner_path}' trong '{zip_name}' (có thể tệp ZIP có mật khẩu hoặc mã hóa không hỗ trợ): {exc}",
            filename=zip_name,
        ) from exc
    except zipfile.BadZipFile as exc:
        raise IngestError(
            f"Tệp ZIP '{zip_name}' bị lỗi/hỏng cấu trúc nén tại mục '{inner_path}': {exc}",
            filename=zip_name,
        ) from exc

    return bytes(buf)


def _open_zip_safely(filename: str, content: bytes) -> zipfile.ZipFile:
    if not content:
        raise IngestError(f"Tệp ZIP '{filename}' rỗng (0 byte).", filename=filename)
    if len(content) > MAX_ZIP_BYTES:
        raise IngestError(
            f"Tệp ZIP '{filename}' vượt quá giới hạn {MAX_ZIP_BYTES // (1024 * 1024)} MB.",
            filename=filename,
        )
    try:
        return zipfile.ZipFile(io.BytesIO(content), "r")
    except zipfile.BadZipFile as exc:
        raise IngestError(
            f"Tệp '{filename}' không phải tệp ZIP hợp lệ hoặc đã bị hỏng: {exc}",
            filename=filename,
        ) from exc


def ingest_zip(
    filename: str,
    content: bytes,
    *,
    persist: bool = True,
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
    source_path: str = "",
) -> dict[str, Any]:
    """
    Đọc trực tiếp tệp `.zip` trong bộ nhớ (`zipfile` + `BytesIO`), KHÔNG giải nén và KHÔNG copy file gốc ra đĩa.
    Mỗi tệp con hợp lệ được tách thành 1 nguồn độc lập có ghi rõ `trong <ten_file>.zip`.
    Chống zip bomb (số file, tổng dung lượng giải nén, tỉ lệ nén), chống path traversal, bỏ qua `__MACOSX`/file ẩn.
    """
    zip_name = Path(filename or "archive.zip").name
    norm_archive_path = normalize_local_path(source_path) if source_path else ""
    files_out: list[dict[str, Any]] = []
    skipped: list[str] = []
    warnings: list[str] = []
    total_uncompressed = 0
    seen_valid_count = 0

    with _open_zip_safely(zip_name, content) as zf:
        infos = zf.infolist()
        for info in infos:
            if info.is_dir():
                continue
            # Kiểm tra path traversal TRƯỚC khi bỏ qua file ẩn (tránh `../../.env` lọt qua im lặng)
            inner_path = _validate_zip_member_path(info.filename, zip_name)
            if _is_ignored_zip_member(inner_path):
                continue

            seen_valid_count += 1
            if seen_valid_count > MAX_ZIP_FILES:
                raise IngestError(
                    f"Chặn tệp ZIP '{zip_name}': chứa quá {MAX_ZIP_FILES} tệp (giới hạn tối đa {MAX_ZIP_FILES} tệp/ZIP để tránh zip bomb).",
                    filename=zip_name,
                )

            child_basename = posixpath.basename(inner_path)
            child_ext = Path(child_basename).suffix.lower()
            if child_ext == ".zip":
                skipped.append(f"{inner_path} (không giải nén ZIP lồng ZIP)")
                continue
            if child_ext not in SUPPORTED_EXTENSIONS:
                skipped.append(f"{inner_path} (định dạng '{child_ext or 'không rõ'}' chưa hỗ trợ)")
                continue

            remaining = MAX_ZIP_UNCOMPRESSED_BYTES - total_uncompressed
            child_bytes = _read_zip_member_bounded(
                zf,
                info,
                remaining_budget=remaining,
                zip_name=zip_name,
                inner_path=inner_path,
            )
            total_uncompressed += len(child_bytes)
            if not child_bytes:
                skipped.append(f"{inner_path} (tệp rỗng 0 byte)")
                continue

            try:
                parsed = ingest_file(
                    child_basename,
                    child_bytes,
                    persist=persist,
                    use_cache=use_cache,
                    cache_dir=cache_dir,
                    source_path="",
                    archive_path=norm_archive_path,
                    inner_path=inner_path,
                )
            except IngestError as exc:
                skipped.append(f"{inner_path} ({exc.message})")
                continue

            parsed["from_zip"] = True
            parsed["archive_name"] = zip_name
            parsed["archive_path"] = norm_archive_path
            parsed["inner_path"] = inner_path
            parsed["original_filename"] = child_basename
            parsed["origin_label"] = f"trong {zip_name}"
            parsed["filename"] = f"{child_basename} (trong {zip_name})"
            if isinstance(parsed.get("parsed_pptx"), dict):
                parsed["parsed_pptx"]["source_pptx_name"] = parsed["filename"]
            files_out.append(parsed)

    if skipped:
        warnings.append(f"Bỏ qua {len(skipped)} mục trong '{zip_name}': " + "; ".join(skipped[:5]))

    if not files_out:
        detail = f" ({'; '.join(skipped[:4])})" if skipped else ""
        raise IngestError(
            f"Tệp ZIP '{zip_name}' không chứa tệp tài liệu/code/ảnh hợp lệ nào để nạp{detail}.",
            filename=zip_name,
        )

    return {
        "archive_name": zip_name,
        "files": files_out,
        "skipped": skipped,
        "warnings": warnings,
        "total_uncompressed_bytes": total_uncompressed,
    }


def ingest_any(
    filename: str,
    content: bytes,
    *,
    persist: bool = True,
    use_cache: bool = True,
    cache_dir: Optional[Path] = None,
    source_path: str = "",
) -> dict[str, Any]:
    """Đọc 1 tệp thường HOẶC 1 tệp `.zip` tại chỗ / trong RAM (trả danh sách nguồn đã trích xuất + cảnh báo)."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".zip":
        return ingest_zip(
            filename,
            content,
            persist=persist,
            use_cache=use_cache,
            cache_dir=cache_dir,
            source_path=source_path,
        )
    item = ingest_file(
        filename,
        content,
        persist=persist,
        use_cache=use_cache,
        cache_dir=cache_dir,
        source_path=source_path,
    )
    return {
        "archive_name": "",
        "files": [item],
        "skipped": [],
        "warnings": list(item.get("warnings") or []),
        "total_uncompressed_bytes": len(content),
    }


def extract_pptx_member_from_zip_bytes(zip_name: str, zip_bytes: bytes, inner_path: str = "") -> bytes:
    """Trích 1 tệp `.pptx` cụ thể (theo `inner_path` nếu có, hoặc PPTX duy nhất) từ ZIP hoàn toàn trong RAM."""
    if not inner_path:
        _disp, pptx_bytes, _meta = extract_single_pptx_from_bytes(zip_name, zip_bytes)
        return pptx_bytes

    base_name = Path(zip_name or "archive.zip").name
    target_norm = _validate_zip_member_path(inner_path, base_name)
    with _open_zip_safely(base_name, zip_bytes) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_norm = _validate_zip_member_path(info.filename, base_name)
            if member_norm == target_norm:
                data = _read_zip_member_bounded(
                    zf,
                    info,
                    remaining_budget=MAX_ZIP_UNCOMPRESSED_BYTES,
                    zip_name=base_name,
                    inner_path=member_norm,
                )
                if not data:
                    raise IngestError(f"Tệp '{target_norm}' trong '{base_name}' rỗng (0 byte).", filename=base_name)
                return data
    raise IngestError(
        f"Không còn tìm thấy tệp '{target_norm}' bên trong '{base_name}'. Vui lòng chọn lại tệp PPTX / ZIP gốc.",
        filename=base_name,
    )


def extract_single_pptx_from_bytes(filename: str, content: bytes) -> tuple[str, bytes, dict[str, Any]]:
    """
    Trích duy nhất 1 file `.pptx` trong RAM từ file `.pptx` gốc hoặc file `.zip` chứa đúng 1 `.pptx`.
    Dùng cho Sửa slide, Dịch tài liệu và Tạo theme từ PPTX (không ghi `.pptx` ra đĩa).
    """
    base_name = Path(filename or "deck.pptx").name
    ext = Path(base_name).suffix.lower()
    if ext == ".pptx":
        if not content:
            raise IngestError(f"Tệp '{base_name}' rỗng (0 byte).", filename=base_name)
        if len(content) > MAX_UPLOAD_BYTES:
            raise IngestError(
                f"Tệp '{base_name}' vượt quá giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
                filename=base_name,
            )
        return base_name, content, {
            "from_zip": False,
            "archive_name": "",
            "inner_path": base_name,
            "original_filename": base_name,
            "origin_label": "",
        }

    if ext != ".zip":
        raise IngestError(
            f"Tệp '{base_name}' không phải PowerPoint (.pptx) hoặc tệp nén (.zip chứa 1 PPTX).",
            filename=base_name,
        )

    pptx_entries: list[tuple[str, str, bytes]] = []
    total_uncompressed = 0
    seen_valid = 0
    with _open_zip_safely(base_name, content) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            inner_path = _validate_zip_member_path(info.filename, base_name)
            if _is_ignored_zip_member(inner_path):
                continue
            seen_valid += 1
            if seen_valid > MAX_ZIP_FILES:
                raise IngestError(
                    f"Chặn tệp ZIP '{base_name}': chứa quá {MAX_ZIP_FILES} tệp (giới hạn an toàn).",
                    filename=base_name,
                )
            child_basename = posixpath.basename(inner_path)
            if Path(child_basename).suffix.lower() != ".pptx":
                continue
            remaining = MAX_ZIP_UNCOMPRESSED_BYTES - total_uncompressed
            child_bytes = _read_zip_member_bounded(
                zf,
                info,
                remaining_budget=remaining,
                zip_name=base_name,
                inner_path=inner_path,
            )
            total_uncompressed += len(child_bytes)
            if child_bytes:
                pptx_entries.append((inner_path, child_basename, child_bytes))

    if len(pptx_entries) == 0:
        raise IngestError(
            f"Tệp ZIP '{base_name}' không chứa tệp PowerPoint (.pptx) nào.",
            filename=base_name,
        )
    if len(pptx_entries) > 1:
        names = ", ".join(b for _ip, b, _raw in pptx_entries[:4])
        raise IngestError(
            f"Tệp ZIP '{base_name}' chứa {len(pptx_entries)} tệp .pptx ({names}). "
            "Hãy nén riêng đúng 1 tệp .pptx để mở cho Sửa slide / Dịch / Tạo theme.",
            filename=base_name,
        )

    inner_path, child_basename, pptx_bytes = pptx_entries[0]
    display_name = f"{child_basename} (trong {base_name})"
    return display_name, pptx_bytes, {
        "from_zip": True,
        "archive_name": base_name,
        "inner_path": inner_path,
        "original_filename": child_basename,
        "origin_label": f"trong {base_name}",
    }


def extract_style_files_from_inputs(files: list[tuple[str, bytes]]) -> tuple[list[tuple[str, bytes]], list[str]]:
    """
    Mở rộng danh sách đầu vào cho Style Reference / Tạo theme: nếu có `.zip`, giải nén trong RAM
    để lấy ảnh mẫu (`.png/.jpg/.jpeg/.webp`) hoặc `.pptx` (KHÔNG ghi file Office ra đĩa).
    """
    out: list[tuple[str, bytes]] = []
    notes: list[str] = []
    for raw_name, raw_bytes in files:
        ext = Path(raw_name or "").suffix.lower()
        if ext != ".zip":
            out.append((raw_name, raw_bytes))
            continue

        zip_name = Path(raw_name).name
        total_uncompressed = 0
        seen_valid = 0
        extracted_here = 0
        with _open_zip_safely(zip_name, raw_bytes) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                inner_path = _validate_zip_member_path(info.filename, zip_name)
                if _is_ignored_zip_member(inner_path):
                    continue
                seen_valid += 1
                if seen_valid > MAX_ZIP_FILES:
                    raise IngestError(
                        f"Chặn tệp ZIP '{zip_name}': chứa quá {MAX_ZIP_FILES} tệp (giới hạn an toàn).",
                        filename=zip_name,
                    )
                child_basename = posixpath.basename(inner_path)
                child_ext = Path(child_basename).suffix.lower()
                if child_ext not in (".pptx", ".png", ".jpg", ".jpeg", ".webp"):
                    continue
                remaining = MAX_ZIP_UNCOMPRESSED_BYTES - total_uncompressed
                child_bytes = _read_zip_member_bounded(
                    zf,
                    info,
                    remaining_budget=remaining,
                    zip_name=zip_name,
                    inner_path=inner_path,
                )
                total_uncompressed += len(child_bytes)
                if child_bytes:
                    out.append((child_basename, child_bytes))
                    extracted_here += 1
                    notes.append(f"{child_basename} (trong {zip_name})")
        if extracted_here == 0:
            raise IngestError(
                f"Tệp ZIP '{zip_name}' không chứa ảnh mẫu (.png/.jpg/.webp) hoặc PowerPoint (.pptx) nào để trích phong cách.",
                filename=zip_name,
            )
    return out, notes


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
