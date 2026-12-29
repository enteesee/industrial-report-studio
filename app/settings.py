"""Cài đặt báo cáo chi tiết (SPEC mục 11.1–11.2) và quản lý Preset lưu dùng lại."""

from __future__ import annotations

import copy
import json
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir
from app.fonts import safe_font_name

SLIDE_SIZE_PRESETS: dict[str, dict[str, Any]] = {
    "16:9": {"label": "16:9 Màn hình rộng (13.33 × 7.5 in)", "width": 13.333, "height": 7.5},
    "4:3": {"label": "4:3 Tiêu chuẩn (10.0 × 7.5 in)", "width": 10.0, "height": 7.5},
    "16:10": {"label": "16:10 Kỹ thuật (12.8 × 8.0 in)", "width": 12.8, "height": 8.0},
    "a4_landscape": {"label": "A4 Ngang (29.7 × 21.0 cm)", "width": 11.693, "height": 8.268},
    "a4_portrait": {"label": "A4 Dọc (21.0 × 29.7 cm)", "width": 8.268, "height": 11.693},
    "custom": {"label": "Tùy chỉnh (Rộng × Cao)", "width": 13.333, "height": 7.5},
}

VALID_EXPORT_FORMATS = ("pptx", "zip", "both")
VALID_DENSITIES = ("compact", "balanced", "detailed")
VALID_CHART_TYPES = ("column", "line", "pie")
VALID_TABLE_STYLES = ("striped", "grid", "compact")
VALID_ORIENTATIONS = ("landscape", "portrait")
VALID_CUSTOM_UNITS = ("in", "cm")


@dataclass
class ReportSettings:
    """Toàn bộ setting báo cáo theo SPEC 11.1 & 11.2."""

    slide_size: str = "16:9"
    custom_width: float = 13.333
    custom_height: float = 7.5
    custom_unit: str = "in"          # "in" | "cm"
    orientation: str = "landscape"   # "landscape" | "portrait"
    margin_inches: float = 0.55
    theme_id: str = "editorial-executive"
    accent_color: str = ""
    bg_color: str = ""
    font_family: str = ""            # font chính; "" = theo theme
    title_font_family: str = ""      # font phụ/tiêu đề; "" = theo theme
    mono_font: str = ""              # font mono/code/số liệu; "" = theo theme
    base_font_size: int = 0          # 0 = theo theme; 10–18 pt khi user chốt
    slide_font_scale: float = 1.0    # hệ số phóng chữ slide 0.80–1.40
    language: str = "vi"             # "vi" | "en"
    target_slide_count: int = 8
    density: str = "balanced"        # "compact" | "balanced" | "detailed"
    header_enabled: bool = True
    header_text: str = ""
    footer_enabled: bool = True
    footer_text: str = ""
    show_page_numbers: bool = True
    show_date: bool = True
    date_text: str = ""
    company_name: str = ""
    author_name: str = ""
    logo_path: str = ""
    confidentiality_label: str = "Nội bộ"
    default_chart_type: str = "column"
    table_style: str = "striped"
    speaker_notes_enabled: bool = True
    filename_pattern: str = "{title}_{date}"
    export_format: str = "zip"       # mặc định ZIP: máy công ty có thể chặn ghi .pptx trực tiếp

    def __post_init__(self) -> None:
        # Khổ đã chọn là chuẩn duy nhất. Orientation chỉ là trạng thái suy ra,
        # không được phép hoán đổi rộng/cao của preset/custom (lỗi trạng thái
        # dọc còn sót sau khi chọn A4 dọc rồi chuyển sang 16:9/A4 ngang).
        if self.slide_size not in SLIDE_SIZE_PRESETS:
            self.slide_size = "16:9"
        _w, _h = self.get_slide_dimensions_inches()
        self.orientation = "portrait" if _h > _w else "landscape"
        # Chỉ font Windows an toàn, kể cả khi khởi tạo trực tiếp bằng tên cũ.
        if self.font_family:
            self.font_family = safe_font_name(self.font_family)
        if self.title_font_family:
            self.title_font_family = safe_font_name(self.title_font_family)
        if self.mono_font:
            self.mono_font = safe_font_name(self.mono_font, "mono")

    def get_slide_dimensions_inches(self) -> tuple[float, float]:
        """Trả (width_inches, height_inches) thực tế cho python-pptx."""
        size_key = self.slide_size if self.slide_size in SLIDE_SIZE_PRESETS else "16:9"
        if size_key == "custom":
            factor = (1.0 / 2.54) if self.custom_unit == "cm" else 1.0
            w = max(4.0, min(56.0, float(self.custom_width) * factor))
            h = max(4.0, min(56.0, float(self.custom_height) * factor))
        else:
            preset = SLIDE_SIZE_PRESETS[size_key]
            w = float(preset["width"])
            h = float(preset["height"])

        # Không hoán đổi theo orientation: preset đã mã hóa hướng trong
        # width/height, custom là đúng Rộng × Cao người dùng nhập.
        return round(w, 3), round(h, 3)

    def format_output_stem(self, title: str = "", date_override: str = "") -> str:
        """Sinh tên file an toàn theo mẫu `filename_pattern` (vd `{title}_{date}`)."""
        raw_title = (title or "Bao_cao_cong_nghiep").strip()
        date_str = (date_override or self.date_text or datetime.now().strftime("%Y%m%d")).strip()
        company = (self.company_name or "Factory").strip()
        pattern = (self.filename_pattern or "{title}_{date}").strip()

        rendered = (
            pattern.replace("{title}", raw_title)
            .replace("{date}", date_str)
            .replace("{company}", company)
            .replace("{lang}", self.language)
        )
        # Dọn ký tự cấm của Windows/Linux
        cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", rendered)
        cleaned = re.sub(r"\s+", "_", cleaned).strip("._")
        return (cleaned[:96] or "industrial_report")

    def to_dict(self) -> dict[str, Any]:
        return {
            "slide_size": self.slide_size,
            "custom_width": self.custom_width,
            "custom_height": self.custom_height,
            "custom_unit": self.custom_unit,
            "orientation": self.orientation,
            "margin_inches": self.margin_inches,
            "theme_id": self.theme_id,
            "accent_color": self.accent_color,
            "bg_color": self.bg_color,
            "font_family": self.font_family,
            "title_font_family": self.title_font_family,
            "mono_font": self.mono_font,
            "base_font_size": self.base_font_size,
            "slide_font_scale": self.slide_font_scale,
            "language": self.language,
            "target_slide_count": self.target_slide_count,
            "density": self.density,
            "header_enabled": self.header_enabled,
            "header_text": self.header_text,
            "footer_enabled": self.footer_enabled,
            "footer_text": self.footer_text,
            "show_page_numbers": self.show_page_numbers,
            "show_date": self.show_date,
            "date_text": self.date_text,
            "company_name": self.company_name,
            "author_name": self.author_name,
            "logo_path": self.logo_path,
            "confidentiality_label": self.confidentiality_label,
            "default_chart_type": self.default_chart_type,
            "table_style": self.table_style,
            "speaker_notes_enabled": self.speaker_notes_enabled,
            "filename_pattern": self.filename_pattern,
            "export_format": self.export_format,
        }

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> "ReportSettings":
        if not isinstance(data, dict):
            return cls()
        d = cls()
        size = str(data.get("slide_size") or d.slide_size).strip()
        d.slide_size = size if size in SLIDE_SIZE_PRESETS else "16:9"
        try:
            d.custom_width = max(4.0, min(140.0, float(data.get("custom_width", d.custom_width))))
            d.custom_height = max(4.0, min(140.0, float(data.get("custom_height", d.custom_height))))
        except (TypeError, ValueError):
            pass
        unit = str(data.get("custom_unit") or d.custom_unit).lower()
        d.custom_unit = unit if unit in VALID_CUSTOM_UNITS else "in"
        # Bỏ qua orientation đã lưu có thể cũ/sai: suy ra từ khổ thực tế.
        _w, _h = d.get_slide_dimensions_inches()
        d.orientation = "portrait" if _h > _w else "landscape"
        try:
            d.margin_inches = max(0.2, min(1.5, float(data.get("margin_inches", d.margin_inches))))
        except (TypeError, ValueError):
            pass
        d.theme_id = str(data.get("theme_id") or d.theme_id).strip()
        d.accent_color = str(data.get("accent_color") or "").strip()
        d.bg_color = str(data.get("bg_color") or "").strip()
        def _font_name(v: Any) -> str:
            return re.sub(r"[\x00-\x1f\x7f]", "", str(v or "")).strip()[:80]
        # Chỉ font Windows an toàn; lựa chọn cũ (font đóng gói/hệ thống lạ)
        # tự ánh xạ về font an toàn gần nhất, trống = theo theme.
        _ff, _tf, _mf = (_font_name(data.get("font_family")),
                         _font_name(data.get("title_font_family")),
                         _font_name(data.get("mono_font")))
        d.font_family = safe_font_name(_ff) if _ff else ""
        d.title_font_family = safe_font_name(_tf) if _tf else ""
        d.mono_font = safe_font_name(_mf, "mono") if _mf else ""
        try:
            bf = int(data.get("base_font_size", 0) or 0)
            d.base_font_size = 0 if bf <= 0 else max(10, min(18, bf))
        except (TypeError, ValueError):
            d.base_font_size = 0
        try:
            d.slide_font_scale = round(max(0.8, min(1.4, float(data.get("slide_font_scale", 1.0)))), 2)
        except (TypeError, ValueError):
            d.slide_font_scale = 1.0
        lang = str(data.get("language") or d.language).strip().lower()
        d.language = lang if lang in ("vi", "en") else "vi"
        try:
            d.target_slide_count = max(3, min(30, int(data.get("target_slide_count", d.target_slide_count))))
        except (TypeError, ValueError):
            pass
        dens = str(data.get("density") or d.density).lower()
        d.density = dens if dens in VALID_DENSITIES else "balanced"
        d.header_enabled = bool(data.get("header_enabled", d.header_enabled))
        d.header_text = str(data.get("header_text") or "").strip()
        d.footer_enabled = bool(data.get("footer_enabled", d.footer_enabled))
        d.footer_text = str(data.get("footer_text") or "").strip()
        d.show_page_numbers = bool(data.get("show_page_numbers", d.show_page_numbers))
        d.show_date = bool(data.get("show_date", d.show_date))
        d.date_text = str(data.get("date_text") or "").strip()
        d.company_name = str(data.get("company_name") or "").strip()
        d.author_name = str(data.get("author_name") or "").strip()
        d.logo_path = str(data.get("logo_path") or "").strip()
        d.confidentiality_label = str(
            data.get("confidentiality_label") if "confidentiality_label" in data else d.confidentiality_label
        ).strip()
        ct = str(data.get("default_chart_type") or d.default_chart_type).lower()
        d.default_chart_type = ct if ct in VALID_CHART_TYPES else "column"
        ts = str(data.get("table_style") or d.table_style).lower()
        d.table_style = ts if ts in VALID_TABLE_STYLES else "striped"
        d.speaker_notes_enabled = bool(data.get("speaker_notes_enabled", d.speaker_notes_enabled))
        d.filename_pattern = str(data.get("filename_pattern") or d.filename_pattern).strip() or "{title}_{date}"
        ef = str(data.get("export_format") or d.export_format).lower()
        d.export_format = ef if ef in VALID_EXPORT_FORMATS else "zip"
        return d


def get_presets_path() -> Path:
    override = os.environ.get("IRS_PRESETS_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return get_config_dir() / "presets.json"


BUILTIN_PRESETS: list[dict[str, Any]] = [
    {
        "id": "preset_factory_zip",
        "name": "Chuẩn Nhà máy 16:9 (Duotone · Xuất ZIP an toàn)",
        "builtin": True,
        "settings": ReportSettings(
            slide_size="16:9",
            theme_id="duotone-manufacturing",
            confidentiality_label="Nội bộ — Sản xuất",
            export_format="zip",
            density="balanced",
        ).to_dict(),
    },
    {
        "id": "preset_exec_a4",
        "name": "Họp Điều hành A4 Ngang (Editorial Sáng)",
        "builtin": True,
        "settings": ReportSettings(
            slide_size="a4_landscape",
            theme_id="editorial-executive",
            confidentiality_label="Nội bộ — Ban Giám đốc",
            export_format="zip",
            density="compact",
        ).to_dict(),
    },
    {
        "id": "preset_tech_1610",
        "name": "Kỹ thuật Chi tiết 16:10 (Blueprint CAD)",
        "builtin": True,
        "settings": ReportSettings(
            slide_size="16:10",
            theme_id="technical-blueprint",
            confidentiality_label="Tài liệu Kỹ thuật",
            export_format="zip",
            density="detailed",
        ).to_dict(),
    },
]


def _load_custom_presets(presets_path: Optional[Path] = None) -> list[dict[str, Any]]:
    path = presets_path or get_presets_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [item for item in raw if isinstance(item, dict) and item.get("id")]
    except (OSError, json.JSONDecodeError):
        return []
    return []


def _write_custom_presets(items: list[dict[str, Any]], presets_path: Optional[Path] = None) -> None:
    path = presets_path or get_presets_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def list_presets(presets_path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Trả về toàn bộ preset mặc định + preset người dùng đã lưu."""
    custom = _load_custom_presets(presets_path)
    return copy.deepcopy(BUILTIN_PRESETS) + custom


def get_preset(preset_id: str, presets_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    for item in list_presets(presets_path):
        if item.get("id") == preset_id:
            return item
    return None


def save_preset(
    name: str,
    settings: dict[str, Any] | ReportSettings,
    *,
    preset_id: Optional[str] = None,
    presets_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Tạo mới hoặc cập nhật preset người dùng lưu cục bộ."""
    cleaned_name = (name or "").strip()[:80]
    if not cleaned_name:
        raise ValueError("Tên preset không được để trống.")
    norm_settings = (
        settings.to_dict()
        if isinstance(settings, ReportSettings)
        else ReportSettings.from_dict(settings).to_dict()
    )
    items = _load_custom_presets(presets_path)
    pid = (preset_id or "").strip()
    if pid:
        for item in items:
            if item.get("id") == pid:
                item["name"] = cleaned_name
                item["settings"] = norm_settings
                _write_custom_presets(items, presets_path)
                return item

    new_item = {
        "id": pid or f"preset_{uuid.uuid4().hex[:10]}",
        "name": cleaned_name,
        "builtin": False,
        "settings": norm_settings,
    }
    items.append(new_item)
    _write_custom_presets(items, presets_path)
    return new_item


def rename_preset(
    preset_id: str,
    new_name: str,
    *,
    presets_path: Optional[Path] = None,
) -> dict[str, Any]:
    cleaned = (new_name or "").strip()[:80]
    if not cleaned:
        raise ValueError("Tên preset mới không được để trống.")
    items = _load_custom_presets(presets_path)
    for item in items:
        if item.get("id") == preset_id:
            item["name"] = cleaned
            _write_custom_presets(items, presets_path)
            return item
    raise FileNotFoundError(f"Không tìm thấy preset tùy biến '{preset_id}'.")


def delete_preset(preset_id: str, *, presets_path: Optional[Path] = None) -> bool:
    items = _load_custom_presets(presets_path)
    new_items = [item for item in items if item.get("id") != preset_id]
    if len(new_items) == len(items):
        return False
    _write_custom_presets(new_items, presets_path)
    return True
