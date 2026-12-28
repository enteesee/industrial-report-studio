"""Tính KPI, thống kê & phát hiện bất thường bằng Python trước khi gửi AI (SPEC mục 12.4)."""

from __future__ import annotations

import math
import re
from typing import Any, Optional

_NUMBER_PATTERN = re.compile(
    r"^\s*([+\-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[+\-]?\d+(?:\.\d+)?)\s*(%|ppm|h|hr|hrs|giờ|phút|p|s|sp|kwh|idx|ngày|mm/s|°c|c)?\s*$",
    flags=re.IGNORECASE,
)


def parse_numeric_value(raw: Any) -> tuple[Optional[float], str]:
    """
    Chuyển chuỗi số liệu công nghiệp thành (float, unit).
    Tránh hiểu nhầm mã thiết bị (CNC-04), ngày tháng (2026-11-01) hoặc văn bản.
    """
    if isinstance(raw, bool):
        return None, ""
    if isinstance(raw, (int, float)):
        if math.isnan(raw) or math.isinf(raw):
            return None, ""
        return float(raw), ""
    s = str(raw or "").strip()
    if not s or len(s) > 32:
        return None, ""
    m = _NUMBER_PATTERN.match(s)
    if not m:
        return None, ""
    num_str = m.group(1).replace(",", "")
    unit = (m.group(2) or "").strip()
    try:
        return float(num_str), unit
    except ValueError:
        return None, ""


def compute_table_kpis(
    table: dict[str, Any],
    *,
    source_name: str = "",
) -> dict[str, Any]:
    """
    Phân tích 1 bảng (từ CSV/XLSX/DOCX) hoàn toàn bằng Python:
    - Tính count, sum, mean, min, max, first, latest, delta_pct cho mỗi cột số.
    - Phát hiện điểm bất thường (z-score >= 1.45 hoặc có cờ NGUY CƠ/RED/CRITICAL).
    - Sinh bản tóm tắt gọn (`compact_summary`) tiết kiệm token khi gửi AI.
    """
    headers = [str(h).strip() for h in (table.get("headers") or [])]
    rows = table.get("rows") or []
    tbl_name = str(table.get("name") or "Bảng").strip()

    if not headers or not rows:
        return {
            "table_name": tbl_name,
            "source_name": source_name,
            "row_count": len(rows),
            "column_count": len(headers),
            "metrics": [],
            "anomalies": [],
            "compact_summary": "",
        }

    # Xác định cột nhãn đầu tiên (không phải số)
    label_col_idx = 0
    for c_idx in range(len(headers)):
        sample_nums = sum(1 for r in rows[:10] if c_idx < len(r) and parse_numeric_value(r[c_idx])[0] is not None)
        if sample_nums < max(1, min(len(rows), 10) // 2):
            label_col_idx = c_idx
            break

    metrics: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []

    for c_idx, col_name in enumerate(headers):
        parsed_entries: list[tuple[int, str, float, str]] = []
        for r_idx, row in enumerate(rows):
            if c_idx >= len(row):
                continue
            val, unit = parse_numeric_value(row[c_idx])
            if val is not None:
                row_label = (
                    str(row[label_col_idx]).strip()
                    if label_col_idx < len(row) and str(row[label_col_idx]).strip()
                    else f"Dòng {r_idx + 1}"
                )
                parsed_entries.append((r_idx, row_label, val, unit))

        # Chỉ coi là cột số nếu >= 60% dòng có giá trị số hợp lệ
        if len(parsed_entries) < max(1, int(len(rows) * 0.6)):
            continue

        values = [e[2] for e in parsed_entries]
        units = [e[3] for e in parsed_entries if e[3]]
        unit = units[0] if units else ""
        count = len(values)
        total = sum(values)
        mean_val = total / count
        min_entry = min(parsed_entries, key=lambda e: e[2])
        max_entry = max(parsed_entries, key=lambda e: e[2])
        first_val = values[0]
        latest_val = values[-1]
        delta_abs = latest_val - first_val if count >= 2 else 0.0
        delta_pct = ((delta_abs / abs(first_val)) * 100.0) if (count >= 2 and abs(first_val) > 1e-9) else None

        variance = sum((v - mean_val) ** 2 for v in values) / count
        std_dev = math.sqrt(variance)

        metrics.append(
            {
                "column": col_name,
                "unit": unit,
                "count": count,
                "sum": round(total, 4),
                "mean": round(mean_val, 4),
                "min": round(min_entry[2], 4),
                "min_label": min_entry[1],
                "max": round(max_entry[2], 4),
                "max_label": max_entry[1],
                "first": round(first_val, 4),
                "latest": round(latest_val, 4),
                "delta_abs": round(delta_abs, 4),
                "delta_pct": round(delta_pct, 2) if delta_pct is not None else None,
                "std_dev": round(std_dev, 4),
            }
        )

        # Phát hiện bất thường (ngoại lệ thống kê khi có >= 4 điểm và std > 0)
        if count >= 4 and std_dev > 1e-9:
            for r_idx, row_label, val, _u in parsed_entries:
                z = (val - mean_val) / std_dev
                if abs(z) >= 1.45:
                    direction = "cao bất thường" if z > 0 else "thấp bất thường"
                    anomalies.append(
                        {
                            "column": col_name,
                            "row_index": r_idx,
                            "row_label": row_label,
                            "value": round(val, 4),
                            "unit": unit,
                            "mean": round(mean_val, 4),
                            "z_score": round(z, 2),
                            "reason": f"{col_name} tại '{row_label}' = {val:g}{unit} ({direction}, TB={mean_val:.2f}{unit}, z={z:+.2f})",
                        }
                    )

    # Phát hiện thêm dòng có nhãn cảnh báo trạng thái rõ ràng
    for r_idx, row in enumerate(rows):
        joined_upper = " ".join(str(c) for c in row).upper()
        if any(flag in joined_upper for flag in ("NGUY CƠ", "CRITICAL", "FAIL", "QUÁ HẠN")):
            row_label = str(row[label_col_idx]).strip() if label_col_idx < len(row) else f"Dòng {r_idx + 1}"
            anomalies.append(
                {
                    "column": "Trạng thái",
                    "row_index": r_idx,
                    "row_label": row_label,
                    "value": None,
                    "unit": "",
                    "mean": None,
                    "z_score": None,
                    "reason": f"Dòng '{row_label}' có cờ cảnh báo nghiêm trọng trong bảng gốc.",
                }
            )

    # Dựng bản tóm tắt gọn gửi cho AI (tiết kiệm mạnh token so với gửi hàng trăm dòng thô)
    src_tag = f"[Nguồn: {source_name} | {tbl_name}]" if source_name else f"[Bảng: {tbl_name}]"
    lines = [f"{src_tag} Tổng hợp bằng Python ({len(rows)} dòng, {len(headers)} cột):"]
    if metrics:
        lines.append("| Chỉ số (Cột) | Số dòng | Trung bình | Tổng | Nhỏ nhất | Lớn nhất | Biến động đầu→cuối |")
        lines.append("| --- | ---: | ---: | ---: | --- | --- | ---: |")
        for m in metrics[:12]:
            u = m["unit"]
            delta_str = f"{m['delta_pct']:+.2f}%" if m["delta_pct"] is not None else "—"
            lines.append(
                f"| {m['column']} | {m['count']} | {m['mean']:.2f}{u} | {m['sum']:.2f}{u} | "
                f"{m['min']:g}{u} ({m['min_label']}) | {m['max']:g}{u} ({m['max_label']}) | {delta_str} |"
            )

    if anomalies:
        lines.append("Bất thường phát hiện tự động:")
        for a in anomalies[:8]:
            lines.append(f"- {a['reason']}")

    # Kèm mẫu nhỏ tối đa 8 dòng đầu nếu bảng nhỏ hoặc để AI nắm tên thực thể
    sample_rows = rows[:8]
    if sample_rows:
        lines.append(f"Mẫu dữ liệu ({len(sample_rows)}/{len(rows)} dòng):")
        lines.append("| " + " | ".join(headers[:8]) + " |")
        lines.append("| " + " | ".join(["---"] * min(len(headers), 8)) + " |")
        for r in sample_rows:
            padded = [str(r[i] if i < len(r) else "").replace("|", "/") for i in range(min(len(headers), 8))]
            lines.append("| " + " | ".join(padded) + " |")

    return {
        "table_name": tbl_name,
        "source_name": source_name,
        "row_count": len(rows),
        "column_count": len(headers),
        "metrics": metrics,
        "anomalies": anomalies,
        "compact_summary": "\n".join(lines),
    }


def compute_sources_kpi_digest(
    tables: list[dict[str, Any]],
    *,
    source_name: str = "",
) -> dict[str, Any]:
    """Tính KPI bằng code cho toàn bộ bảng trích xuất từ 1 nguồn (CSV/XLSX/DOCX)."""
    table_reports: list[dict[str, Any]] = []
    all_metrics: list[dict[str, Any]] = []
    all_anomalies: list[dict[str, Any]] = []
    summaries: list[str] = []

    for tbl in tables or []:
        if not isinstance(tbl, dict):
            continue
        rep = compute_table_kpis(tbl, source_name=source_name)
        table_reports.append(rep)
        all_metrics.extend(rep["metrics"])
        all_anomalies.extend(rep["anomalies"])
        if rep["compact_summary"]:
            summaries.append(rep["compact_summary"])

    return {
        "source_name": source_name,
        "tables_analyzed": len(table_reports),
        "metrics_count": len(all_metrics),
        "anomalies_count": len(all_anomalies),
        "tables": table_reports,
        "metrics": all_metrics,
        "anomalies": all_anomalies,
        "compact_summary": "\n\n".join(summaries),
    }
