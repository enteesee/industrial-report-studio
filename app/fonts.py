"""Font an toàn Windows cho slide/live view/xuất PPTX.

Luật cứng (user 29/12/2026, lỗi 'Cannot be installed' khi mở file xuất):
KHÔNG nhúng font vào PPTX, chỉ dùng font cơ bản Windows có sẵn. Mọi tên
font lạ (font đóng gói cũ, font trích từ PPTX mẫu, font hệ thống tùy ý)
đều được ánh xạ về font Windows an toàn gần nhất ở CẢ live view lẫn file
xuất, để hai phía khớp nhau và PowerPoint máy công ty mở được ngay.
"""
from __future__ import annotations

WINDOWS_SAFE_FONTS = (
    "Calibri", "Arial", "Times New Roman", "Consolas",
    "Courier New", "Segoe UI", "Tahoma", "Verdana",
)
WINDOWS_SAFE_MONO_FONTS = ("Consolas", "Courier New")
DEFAULT_SANS_FONT = "Calibri"
DEFAULT_MONO_FONT = "Consolas"

_CANONICAL = {f.casefold(): f for f in WINDOWS_SAFE_FONTS}

# Font cũ/khác -> font Windows an toàn gần nhất về mặt chữ.
_ALIASES = {
    "be vietnam pro": "Calibri",
    "inter": "Segoe UI",
    "jetbrains mono": "Consolas",
    "ibm plex sans": "Calibri",
    "ibm plex mono": "Consolas",
    "dejavu sans": "Arial",
    "dejavu sans mono": "Consolas",
    "liberation sans": "Arial",
    "liberation mono": "Courier New",
    "helvetica": "Arial",
    "helvetica neue": "Arial",
    "georgia": "Times New Roman",
    "cambria": "Times New Roman",
    "calibri light": "Calibri",
    "arial narrow": "Arial",
    "segoe ui semibold": "Segoe UI",
    "segoe ui light": "Segoe UI",
    "courier": "Courier New",
    "menlo": "Consolas",
    "monaco": "Consolas",
    "roboto": "Arial",
    "open sans": "Calibri",
    "lato": "Calibri",
    "montserrat": "Arial",
}


def safe_font(name: object, role: str = "sans") -> tuple[str, bool]:
    """Trả (font Windows an toàn, có bị thay thế không)."""
    raw = str(name or "").strip()
    default = DEFAULT_MONO_FONT if role == "mono" else DEFAULT_SANS_FONT
    if not raw:
        return default, False
    hit = _CANONICAL.get(raw.casefold())
    if hit:
        # Font mono chọn font sans (hoặc ngược lại) vẫn giữ lựa chọn user
        # nếu nó thuộc danh sách an toàn — chỉ font lạ mới bị thay.
        return hit, hit != raw
    alias = _ALIASES.get(raw.casefold())
    if alias:
        return alias, True
    return default, True


def safe_font_name(name: object, role: str = "sans") -> str:
    return safe_font(name, role)[0]


def sanitize_theme_fonts(theme: dict) -> dict:
    """Chuẩn hóa 3 trường font của theme về font Windows an toàn (tại chỗ)."""
    if isinstance(theme, dict):
        theme["font_family"] = safe_font_name(theme.get("font_family"))
        theme["title_font_family"] = safe_font_name(
            theme.get("title_font_family") or theme["font_family"])
        theme["mono_font"] = safe_font_name(theme.get("mono_font"), "mono")
    return theme


def strip_embedded_fonts(prs: object) -> None:
    """Gỡ font nhúng khỏi Presentation trước khi lưu (mọi đường xuất/dịch)."""
    try:
        from pptx.oxml.ns import qn
        pres_el = prs.part._element  # type: ignore[attr-defined]
        for lst in pres_el.findall(qn("p:embeddedFontLst")):
            pres_el.remove(lst)
        pres_el.attrib.pop("embedTrueTypeFonts", None)
    except Exception:
        pass
