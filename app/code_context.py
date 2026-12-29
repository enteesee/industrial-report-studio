"""Trích xuất ngữ cảnh mã nguồn bằng code 0 token cho chế độ Patch + layout `code` (SPEC 17)."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

CODE_EXTENSIONS: set[str] = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".h", ".cpp", ".hpp",
    ".cs", ".go", ".rs", ".html", ".htm", ".css", ".scss", ".json", ".yaml", ".yml", ".toml",
    ".sql", ".sh", ".bash", ".ps1", ".bat", ".cmd", ".xml", ".ini", ".cfg",
    ".php", ".rb", ".kt", ".kts", ".swift", ".r", ".vb", ".cc", ".cxx", ".hxx", ".csx", ".fs", ".pl", ".lua", ".dart", ".scala", ".groovy", ".vue", ".svelte", ".env", ".properties", ".gradle", ".cmake", ".tf", ".proto", ".graphql", ".sol",
}

EXT_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".jsx": "jsx",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".go": "go",
    ".rs": "rust",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "scss",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".sql": "sql",
    ".sh": "bash",
    ".bash": "bash",
    ".ps1": "powershell",
    ".bat": "batch",
    ".cmd": "batch",
    ".xml": "xml",
    ".ini": "ini",
    ".cfg": "ini",
    ".php": "php",
    ".rb": "ruby",
    ".kt": "kotlin",
    ".swift": "swift",
    ".r": "r",
    ".vb": "vbnet",
}


def detect_code_language(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    return EXT_TO_LANGUAGE.get(ext, "text")


def index_code_symbols(code_text: str, filename: str = "") -> list[dict[str, Any]]:
    """Lập chỉ mục hàm / lớp / khối lệnh bằng Python (0 token AI) để truy hồi đúng đoạn liên quan."""
    lines = (code_text or "").splitlines()
    if not lines:
        return []
    lang = detect_code_language(filename)
    symbols: list[dict[str, Any]] = []

    if lang == "python":
        try:
            tree = ast.parse(code_text)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    start = getattr(node, "lineno", 1)
                    end = getattr(node, "end_lineno", min(len(lines), start + 25))
                    args_str = ""
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        args_str = ", ".join(a.arg for a in node.args.args)
                    doc = ast.get_docstring(node) or ""
                    symbols.append(
                        {
                            "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                            "name": node.name,
                            "params": args_str,
                            "doc": doc[:160],
                            "start_line": start,
                            "end_line": end,
                            "snippet": "\n".join(lines[start - 1 : end]),
                        }
                    )
            symbols.sort(key=lambda s: s["start_line"])
            if symbols:
                return symbols
        except SyntaxError:
            pass

    # Regex tổng quát cho JS/TS/Java/C/C++/C#/SQL/Bash...
    sig_re = re.compile(
        r"^\s*(?:export\s+)?(?:async\s+)?(?:def|function|class|struct|interface|public|private|protected|CREATE\s+(?:OR\s+REPLACE\s+)?(?:FUNCTION|PROCEDURE|TABLE))\s+([A-Za-z_][A-Za-z0-9_]*)",
        flags=re.IGNORECASE,
    )
    hit_starts: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
        m = sig_re.match(line)
        if m:
            hit_starts.append((idx, m.group(1)))

    for i, (start_ln, sym_name) in enumerate(hit_starts):
        end_ln = (hit_starts[i + 1][0] - 1) if (i + 1 < len(hit_starts)) else min(len(lines), start_ln + 35)
        end_ln = min(end_ln, start_ln + 45)
        symbols.append(
            {
                "kind": "symbol",
                "name": sym_name,
                "params": "",
                "doc": "",
                "start_line": start_ln,
                "end_line": end_ln,
                "snippet": "\n".join(lines[start_ln - 1 : end_ln]),
            }
        )
    return symbols


def extract_relevant_code_segments(
    code_text: str,
    query: str,
    *,
    filename: str = "code.py",
    max_chars: int = 3600,
    max_segments: int = 4,
) -> dict[str, Any]:
    """
    Trích đoạn mã nguồn liên quan nhất tới prompt/slide bằng code (0 token AI — SPEC 17).
    Luôn giữ thụt lề nguyên vẹn và ghi rõ khoảng dòng `L{start}-L{end}`.
    """
    lang = detect_code_language(filename)
    lines = (code_text or "").splitlines()
    if len(code_text or "") <= max_chars:
        return {
            "filename": filename,
            "language": lang,
            "total_lines": len(lines),
            "sliced": False,
            "symbols": [s["name"] for s in index_code_symbols(code_text, filename)],
            "excerpt": code_text,
            "locator": f"L1-L{max(1, len(lines))}",
        }

    symbols = index_code_symbols(code_text, filename)
    query_tokens = {
        tok.lower()
        for tok in re.findall(r"[A-Za-zÀ-ỹ0-9_]{2,}", query or "")
        if len(tok) >= 2
    }

    chosen: list[dict[str, Any]] = []
    if symbols:
        scored: list[tuple[float, int, dict[str, Any]]] = []
        for idx, sym in enumerate(symbols):
            name_low = sym["name"].lower()
            snip_low = sym["snippet"].lower()
            score = 0.0
            for tok in query_tokens:
                if tok == name_low:
                    score += 8.0
                elif tok in name_low:
                    score += 4.0
                elif tok in snip_low:
                    score += 1.0
            scored.append((score, -idx, sym))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        used_chars = 0
        for _sc, _ni, sym in scored:
            if len(chosen) >= max_segments:
                break
            snip = sym["snippet"]
            if used_chars + len(snip) > max_chars and chosen:
                continue
            chosen.append(sym)
            used_chars += len(snip)

    if chosen:
        chosen.sort(key=lambda s: s["start_line"])
        parts = []
        locators = []
        for sym in chosen:
            loc = f"L{sym['start_line']}-L{sym['end_line']}"
            locators.append(loc)
            parts.append(f"# [{filename} | {sym['name']} ({loc})]\n{sym['snippet']}")
        return {
            "filename": filename,
            "language": lang,
            "total_lines": len(lines),
            "sliced": True,
            "symbols": [s["name"] for s in chosen],
            "excerpt": "\n\n".join(parts),
            "locator": ", ".join(locators),
        }

    # Fallback: chọn cửa sổ dòng quanh từ khóa hoặc phần đầu file
    excerpt = "\n".join(lines[:60])[:max_chars]
    return {
        "filename": filename,
        "language": lang,
        "total_lines": len(lines),
        "sliced": True,
        "symbols": [],
        "excerpt": excerpt + ("\n# ... (đã rút gọn phần còn lại)" if len(lines) > 60 else ""),
        "locator": f"L1-L{min(60, len(lines))}",
    }


def format_code_block_for_slide(
    code: str,
    *,
    language: str = "python",
    max_lines: int = 18,
    max_line_chars: int = 78,
) -> dict[str, Any]:
    """
    Chuẩn hóa khối code đưa lên slide `code` (SPEC 17):
    - Giữ nguyên thụt lề (đổi tab -> 4 khoảng trắng).
    - Cắt dòng quá dài sạch sẽ, thêm dấu tiếp nối khi vượt `max_lines`.
    - Báo cờ `should_split` nếu đoạn code nên tách sang 2 slide.
    """
    raw_lines = (code or "").replace("\t", "    ").splitlines()
    # Bỏ dòng trống thừa ở đầu/cuối nhưng giữ thụt lề
    while raw_lines and not raw_lines[0].strip():
        raw_lines.pop(0)
    while raw_lines and not raw_lines[-1].strip():
        raw_lines.pop()

    trimmed_lines: list[str] = []
    for ln in raw_lines[:max_lines]:
        if len(ln) > max_line_chars:
            trimmed_lines.append(ln[: max_line_chars - 3] + "...")
        else:
            trimmed_lines.append(ln)

    truncated = len(raw_lines) > max_lines
    if truncated:
        comment_prefix = "#" if language in ("python", "bash", "yaml", "toml", "ini") else "//"
        trimmed_lines.append(f"{comment_prefix} ... (còn {len(raw_lines) - max_lines} dòng — tiếp slide sau)")

    return {
        "language": language or "text",
        "code": "\n".join(trimmed_lines),
        "line_count": len(raw_lines),
        "truncated": truncated,
        "should_split": len(raw_lines) > max_lines + 4,
    }
