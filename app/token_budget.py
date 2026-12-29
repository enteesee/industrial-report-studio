"""Đếm/ước lượng token, kiểm soát ngân sách, lịch sử usage và xuất CSV (SPEC mục 10.2)."""

from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class BudgetExceededError(Exception):
    """Dừng an toàn khi ước tính hoặc mức dùng thật vượt trần ngân sách token người dùng đặt."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        limit: int = 0,
        current: int = 0,
        hint: str = "",
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.limit = limit
        self.current = current
        self.hint = hint or (
            "Tăng trần ngân sách token, chuyển sang chế độ 'Tiết kiệm', tắt bớt nguồn tham chiếu "
            "hoặc xác nhận cho phép vượt trần trong giao diện."
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "limit": self.limit,
            "current": self.current,
            "hint": self.hint,
        }


DEFAULT_MAX_OUTPUT_TOKENS = 16384
MAX_OUTPUT_TOKENS_CEILING = 65536
DEFAULT_TOTAL_BUDGET_TOKENS = 1_000_000


@dataclass
class BudgetConfig:
    """Cấu hình kiểm soát ngân sách & đơn giá tùy chọn (mặc định không bịa giá)."""

    max_input_tokens: int = 0                           # 0 = không đặt trần
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS  # trần đầu ra mỗi lượt gọi (mặc định 16.384 cho model reasoning, trần 65.536)
    total_budget_tokens: int = DEFAULT_TOTAL_BUDGET_TOKENS  # ngân sách tổng mặc định 1.000.000 token (0 = không giới hạn)
    warn_ratio: float = 0.8                             # cảnh báo khi đạt >= 80% trần
    allow_over_budget: bool = False                     # mặc định dừng an toàn
    input_price: Optional[float] = None
    output_price: Optional[float] = None
    price_unit: str = "1M"                              # "1K" hoặc "1M"
    currency: str = "USD"
    calibration_factor: float = 1.0                     # hệ số hiệu chỉnh heuristic từ lịch sử usage thật

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> "BudgetConfig":
        if not isinstance(data, dict):
            return cls()

        def _opt_float(val: Any) -> Optional[float]:
            if val is None or val == "":
                return None
            try:
                f = float(val)
                return f if f >= 0 else None
            except (TypeError, ValueError):
                return None

        def _nonneg_int(val: Any, default: int = 0) -> int:
            try:
                return max(0, int(val))
            except (TypeError, ValueError):
                return default

        unit = str(data.get("price_unit") or "1M").strip().upper()
        if unit not in ("1K", "1M"):
            unit = "1M"

        try:
            cal = float(data.get("calibration_factor", 1.0))
        except (TypeError, ValueError):
            cal = 1.0
        cal = max(0.5, min(2.5, cal))

        raw_max_out = data.get("max_output_tokens")
        if raw_max_out is None or raw_max_out == "":
            max_out = DEFAULT_MAX_OUTPUT_TOKENS
        else:
            max_out = max(256, min(MAX_OUTPUT_TOKENS_CEILING, _nonneg_int(raw_max_out, DEFAULT_MAX_OUTPUT_TOKENS)))

        if "total_budget_tokens" in data and data.get("total_budget_tokens") not in (None, ""):
            tot_budget = _nonneg_int(data.get("total_budget_tokens"), DEFAULT_TOTAL_BUDGET_TOKENS)
        else:
            tot_budget = DEFAULT_TOTAL_BUDGET_TOKENS

        return cls(
            max_input_tokens=_nonneg_int(data.get("max_input_tokens"), 0),
            max_output_tokens=max_out,
            total_budget_tokens=tot_budget,
            warn_ratio=max(0.5, min(0.99, float(data.get("warn_ratio", 0.8) or 0.8))),
            allow_over_budget=bool(data.get("allow_over_budget", False)),
            input_price=_opt_float(data.get("input_price")),
            output_price=_opt_float(data.get("output_price")),
            price_unit=unit,
            currency=str(data.get("currency") or "USD").strip()[:10] or "USD",
            calibration_factor=cal,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_input_tokens": self.max_input_tokens,
            "max_output_tokens": self.max_output_tokens,
            "total_budget_tokens": self.total_budget_tokens,
            "warn_ratio": self.warn_ratio,
            "allow_over_budget": self.allow_over_budget,
            "input_price": self.input_price,
            "output_price": self.output_price,
            "price_unit": self.price_unit,
            "currency": self.currency,
            "calibration_factor": round(self.calibration_factor, 4),
        }


def estimate_tokens_heuristic(text: str, calibration: float = 1.0) -> int:
    """
    Ước tính số token không cần thư viện tokenizer nặng (ghi rõ là ước tính).
    Phân biệt ký tự ASCII/số/bảng (~3.8 ký tự/token), tiếng Việt có dấu (~2.7 ký tự/token)
    và ký tự CJK (~1.4 ký tự/token).
    """
    if not text:
        return 0

    ascii_chars = 0
    cjk_chars = 0
    non_ascii_latin = 0
    for ch in text:
        code = ord(ch)
        if code < 128:
            ascii_chars += 1
        elif 0x4E00 <= code <= 0x9FFF or 0x3040 <= code <= 0x30FF or 0xAC00 <= code <= 0xD7AF:
            cjk_chars += 1
        else:
            non_ascii_latin += 1

    raw = (ascii_chars / 3.8) + (non_ascii_latin / 2.65) + (cjk_chars / 1.45)
    # Cộng nhỏ cho ký tự cấu trúc bảng/JSON
    structural = len(re.findall(r"[|{}\[\]:;]", text)) * 0.15
    cal = max(0.5, min(2.5, float(calibration or 1.0)))
    return max(1, int(math.ceil((raw + structural) * cal)))


def calibrate_factor(
    current_factor: float,
    estimated_tokens: int,
    actual_tokens: int,
) -> float:
    """Hiệu chỉnh nhẹ hệ số ước tính nếu usage thật từ API lệch đáng kể (>20%)."""
    if estimated_tokens <= 20 or actual_tokens <= 20:
        return current_factor
    ratio = actual_tokens / float(estimated_tokens)
    if abs(ratio - 1.0) < 0.20:
        return current_factor
    # Trung bình động chậm để tránh dao động mạnh
    target = current_factor * ratio
    updated = (0.7 * current_factor) + (0.3 * target)
    return round(max(0.5, min(2.5, updated)), 4)


def calculate_cost(
    prompt_tokens: int,
    completion_tokens: int,
    *,
    input_price: Optional[float] = None,
    output_price: Optional[float] = None,
    price_unit: str = "1M",
    currency: str = "USD",
) -> Optional[dict[str, Any]]:
    """
    Tính chi phí ước tính CHỈ KHI người dùng đã nhập đơn giá (mặc định trống — không bao giờ bịa giá).
    """
    if input_price is None and output_price is None:
        return None
    divisor = 1000.0 if str(price_unit).upper() == "1K" else 1_000_000.0
    in_cost = (max(0, prompt_tokens) / divisor) * float(input_price or 0.0)
    out_cost = (max(0, completion_tokens) / divisor) * float(output_price or 0.0)
    total = in_cost + out_cost
    decimals = 2 if currency.upper() == "VND" else 6
    return {
        "input_cost": round(in_cost, decimals),
        "output_cost": round(out_cost, decimals),
        "total_cost": round(total, decimals),
        "currency": currency,
        "price_unit": str(price_unit).upper(),
        "formatted": f"{total:,.{min(4, decimals)}f} {currency}",
    }


def extract_usage_from_response(
    raw_usage: Optional[dict[str, Any]],
    *,
    prompt_text: str = "",
    completion_text: str = "",
    calibration: float = 1.0,
) -> dict[str, Any]:
    """
    Chuẩn hóa thông tin usage từ API (bao gồm cached_tokens / reasoning_tokens nếu có).
    Nếu API KHÔNG trả usage -> tính số ước tính và gắn cờ `is_estimated = True` rõ ràng.
    """
    if isinstance(raw_usage, dict) and any(
        isinstance(raw_usage.get(k), (int, float))
        for k in ("prompt_tokens", "completion_tokens", "total_tokens")
    ):
        prompt_t = int(raw_usage.get("prompt_tokens") or 0)
        comp_t = int(raw_usage.get("completion_tokens") or 0)
        total_t = int(raw_usage.get("total_tokens") or (prompt_t + comp_t))
        if total_t == 0 and (prompt_t or comp_t):
            total_t = prompt_t + comp_t

        cached_t = 0
        pt_details = raw_usage.get("prompt_tokens_details")
        if isinstance(pt_details, dict) and isinstance(pt_details.get("cached_tokens"), (int, float)):
            cached_t = int(pt_details["cached_tokens"])
        elif isinstance(raw_usage.get("prompt_cache_hit_tokens"), (int, float)):
            cached_t = int(raw_usage["prompt_cache_hit_tokens"])

        reasoning_t = 0
        ct_details = raw_usage.get("completion_tokens_details")
        if isinstance(ct_details, dict) and isinstance(ct_details.get("reasoning_tokens"), (int, float)):
            reasoning_t = int(ct_details["reasoning_tokens"])
        else:
            ot_details = raw_usage.get("output_tokens_details")
            if isinstance(ot_details, dict) and isinstance(ot_details.get("reasoning_tokens"), (int, float)):
                reasoning_t = int(ot_details["reasoning_tokens"])
            elif isinstance(raw_usage.get("reasoning_tokens"), (int, float)):
                reasoning_t = int(raw_usage["reasoning_tokens"])

        out: dict[str, Any] = {
            "prompt_tokens": prompt_t,
            "completion_tokens": comp_t,
            "total_tokens": total_t,
            "is_estimated": False,
        }
        if cached_t > 0:
            out["cached_tokens"] = cached_t
        if reasoning_t > 0:
            out["reasoning_tokens"] = reasoning_t
        return out

    # Provider không trả usage -> ước tính minh bạch
    est_in = estimate_tokens_heuristic(prompt_text, calibration=calibration)
    est_out = estimate_tokens_heuristic(completion_text, calibration=calibration)
    return {
        "prompt_tokens": est_in,
        "completion_tokens": est_out,
        "total_tokens": est_in + est_out,
        "is_estimated": True,
        "note": "ước tính (API không trả trường usage)",
    }


def estimate_run_tokens(
    *,
    references: Optional[list[dict[str, Any]]] = None,
    free_text: str = "",
    system_prompt_text: str = "",
    extra_prompt_text: str = "",
    slide_count: int = 8,
    optimization_mode: str = "balanced",
    budget: Optional[BudgetConfig] = None,
    context_window: int = 0,
) -> dict[str, Any]:
    """
    Ước tính token trước khi chạy tách theo từng nguồn tham chiếu + prompt hệ thống/skill + tổng.
    Kiểm tra cảnh báo và vượt trần so với BudgetConfig.
    """
    cfg = budget or BudgetConfig()
    cal = cfg.calibration_factor

    per_source: list[dict[str, Any]] = []
    sources_total = 0
    for idx, ref in enumerate(references or [], start=1):
        if not isinstance(ref, dict):
            continue
        enabled = ref.get("enabled", True) is not False
        name = str(ref.get("name") or ref.get("filename") or f"Nguồn {idx}").strip()
        # Nếu đã có bản rút gọn KPI (code-first), ưu tiên ước lượng theo bản sẽ gửi cho AI
        send_text = str(ref.get("compact_digest") or ref.get("content") or ref.get("text") or "")
        note = str(ref.get("note") or "")
        combined = f"{send_text}\n{note}".strip()
        est = estimate_tokens_heuristic(combined, calibration=cal) if (enabled and combined) else 0
        per_source.append(
            {
                "name": name,
                "enabled": enabled,
                "chars": len(combined),
                "estimated_tokens": est,
                "used_compact_kpi": bool(ref.get("compact_digest")),
                "cache_hit": bool(ref.get("cache_hit", False)),
            }
        )
        if enabled:
            sources_total += est

    free_text_tokens = estimate_tokens_heuristic(free_text or "", calibration=cal)
    if free_text_tokens > 0:
        per_source.append(
            {
                "name": "Văn bản tham chiếu trực tiếp",
                "enabled": True,
                "chars": len(free_text or ""),
                "estimated_tokens": free_text_tokens,
                "used_compact_kpi": False,
                "cache_hit": False,
            }
        )
        sources_total += free_text_tokens

    system_tokens = estimate_tokens_heuristic(system_prompt_text, calibration=cal)
    if system_tokens == 0:
        # Ước lượng mặc định cho skill prompt hệ thống
        system_tokens = 650 if optimization_mode == "economy" else 1100

    prompt_overhead = estimate_tokens_heuristic(extra_prompt_text, calibration=cal) + 220

    # Số bước AI phụ thuộc chế độ tối ưu token
    step_multiplier = {
        "economy": 2,
        "balanced": 4,
        "quality": 5,
    }.get(optimization_mode, 4)

    single_call_input = sources_total + system_tokens + prompt_overhead
    # Các bước sau nhận ngữ cảnh cô đọng nên không nhân nguyên bản tất cả nguồn
    total_estimated_input = int(single_call_input + max(0, step_multiplier - 1) * (system_tokens + min(sources_total, 1800) + 450))
    est_output_per_step = min(cfg.max_output_tokens, max(400, int(slide_count * 190)))
    total_estimated_output = est_output_per_step * step_multiplier
    total_estimated = total_estimated_input + total_estimated_output

    warnings: list[str] = []
    exceeds_input = bool(cfg.max_input_tokens > 0 and total_estimated_input > cfg.max_input_tokens)
    exceeds_total = bool(cfg.total_budget_tokens > 0 and total_estimated > cfg.total_budget_tokens)
    eff_context_window = max(0, int(context_window or 0))
    exceeds_context_window = bool(eff_context_window > 0 and single_call_input > eff_context_window)

    if exceeds_context_window:
        warnings.append(
            f"Ước tính token 1 lượt gọi (~{single_call_input:,}) vượt Context Window ({eff_context_window:,})."
        )
    elif eff_context_window > 0 and single_call_input >= int(eff_context_window * cfg.warn_ratio):
        warnings.append(
            f"Ước tính token 1 lượt gọi (~{single_call_input:,}) sắp chạm Context Window ({eff_context_window:,})."
        )

    if exceeds_input:
        warnings.append(
            f"Ước tính token đầu vào (~{total_estimated_input:,}) vượt trần đầu vào ({cfg.max_input_tokens:,})."
        )
    elif cfg.max_input_tokens > 0 and total_estimated_input >= int(cfg.max_input_tokens * cfg.warn_ratio):
        warnings.append(
            f"Ước tính token đầu vào (~{total_estimated_input:,}) sắp chạm trần ({cfg.max_input_tokens:,})."
        )

    if exceeds_total:
        warnings.append(
            f"Ước tính tổng token lượt chạy (~{total_estimated:,}) vượt ngân sách ({cfg.total_budget_tokens:,})."
        )
    elif cfg.total_budget_tokens > 0 and total_estimated >= int(cfg.total_budget_tokens * cfg.warn_ratio):
        warnings.append(
            f"Ước tính tổng token (~{total_estimated:,}) sắp chạm ngân sách ({cfg.total_budget_tokens:,})."
        )

    cost_est = calculate_cost(
        total_estimated_input,
        total_estimated_output,
        input_price=cfg.input_price,
        output_price=cfg.output_price,
        price_unit=cfg.price_unit,
        currency=cfg.currency,
    )

    return {
        "is_estimated": True,
        "label": "ước tính",
        "optimization_mode": optimization_mode,
        "estimated_ai_calls": step_multiplier,
        "per_source": per_source,
        "sources_tokens": sources_total,
        "system_tokens": system_tokens,
        "prompt_overhead_tokens": prompt_overhead,
        "single_call_input_tokens": single_call_input,
        "estimated_input_tokens": total_estimated_input,
        "estimated_output_tokens": total_estimated_output,
        "estimated_total_tokens": total_estimated,
        "max_input_tokens": cfg.max_input_tokens,
        "max_output_tokens": cfg.max_output_tokens,
        "total_budget_tokens": cfg.total_budget_tokens,
        "context_window": eff_context_window,
        "exceeds_context_window": exceeds_context_window,
        "exceeds_input_cap": exceeds_input,
        "exceeds_total_budget": exceeds_total,
        "exceeds_budget": exceeds_input or exceeds_total,
        "warnings": warnings,
        "cost_estimate": cost_est,
    }


@dataclass
class BudgetTracker:
    """Theo dõi cộng dồn token theo thời gian thực trong một lượt chạy và chặn khi vượt trần."""

    config: BudgetConfig = field(default_factory=BudgetConfig)
    run_id: str = ""
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    has_estimated_calls: bool = False
    records: list[dict[str, Any]] = field(default_factory=list)

    def remaining_budget(self) -> Optional[int]:
        if self.config.total_budget_tokens <= 0:
            return None
        return max(0, self.config.total_budget_tokens - self.total_tokens)

    def check_before_call(self, step: str, prompt_text: str, max_output_tokens: int = 0) -> int:
        """Kiểm tra trước khi gọi AI (gồm token đầu ra dự trữ); ném BudgetExceededError nếu vượt trần."""
        est_in = estimate_tokens_heuristic(prompt_text, calibration=self.config.calibration_factor)
        projected_in = self.prompt_tokens + est_in
        projected_total = self.total_tokens + est_in + max(0, int(max_output_tokens))

        if (
            self.config.max_input_tokens > 0
            and projected_in > self.config.max_input_tokens
            and not self.config.allow_over_budget
        ):
            raise BudgetExceededError(
                code="INPUT_TOKEN_CAP_EXCEEDED",
                message=(
                    f"Dừng trước bước '{step}': tổng token đầu vào dự kiến ({projected_in:,}) "
                    f"vượt trần đầu vào đã đặt ({self.config.max_input_tokens:,})."
                ),
                limit=self.config.max_input_tokens,
                current=projected_in,
            )

        if (
            self.config.total_budget_tokens > 0
            and projected_total > self.config.total_budget_tokens
            and not self.config.allow_over_budget
        ):
            raise BudgetExceededError(
                code="TOTAL_BUDGET_EXCEEDED",
                message=(
                    f"Dừng trước bước '{step}': tổng token dự kiến ({projected_total:,}) "
                    f"vượt ngân sách cả lượt ({self.config.total_budget_tokens:,})."
                ),
                limit=self.config.total_budget_tokens,
                current=projected_total,
            )
        return est_in

    def make_guard(self, step: str, extra_spent_fn=None):
        """Guard retry: chặn trước lượt thử lại sẽ vượt ngân sách (đã tiêu + dự phóng)."""
        def _guard(estimated_prompt_tokens: int, max_tokens: int, spent_tokens: int) -> None:
            if self.config.allow_over_budget:
                return
            extra = int(extra_spent_fn() or 0) if extra_spent_fn else 0
            projected = self.total_tokens + extra + max(0, int(spent_tokens)) + max(0, int(estimated_prompt_tokens)) + max(0, int(max_tokens))
            if self.config.total_budget_tokens > 0 and projected > self.config.total_budget_tokens:
                raise BudgetExceededError(
                    code="TOTAL_BUDGET_EXCEEDED",
                    message=(
                        f"Dừng trước khi thử lại bước '{step}': dự phóng tổng token ({projected:,}) "
                        f"vượt ngân sách cả lượt ({self.config.total_budget_tokens:,}). "
                        "Hãy tăng ngân sách hoặc bật 'Cho vượt ngân sách'."
                    ),
                    limit=self.config.total_budget_tokens,
                    current=projected,
                )
        return _guard

    def record_call(
        self,
        *,
        step: str,
        model: str,
        usage: dict[str, Any],
        slide_index: Optional[int] = None,
        latency_ms: int = 0,
        estimated_prompt_tokens: int = 0,
    ) -> dict[str, Any]:
        p_tok = int(usage.get("prompt_tokens") or 0)
        c_tok = int(usage.get("completion_tokens") or 0)
        t_tok = int(usage.get("total_tokens") or (p_tok + c_tok))
        cached = int(usage.get("cached_tokens") or 0)
        reasoning = int(usage.get("reasoning_tokens") or 0)
        is_est = bool(usage.get("is_estimated", False))

        self.prompt_tokens += p_tok
        self.completion_tokens += c_tok
        self.total_tokens += t_tok
        self.cached_tokens += cached
        self.reasoning_tokens += reasoning
        if is_est:
            self.has_estimated_calls = True
        elif estimated_prompt_tokens > 0:
            self.config.calibration_factor = calibrate_factor(
                self.config.calibration_factor, estimated_prompt_tokens, p_tok
            )

        cost = calculate_cost(
            p_tok,
            c_tok,
            input_price=self.config.input_price,
            output_price=self.config.output_price,
            price_unit=self.config.price_unit,
            currency=self.config.currency,
        )
        rec = {
            "timestamp": _utc_now_iso(),
            "run_id": self.run_id,
            "step": step,
            "slide_index": slide_index,
            "model": model or self.model,
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "total_tokens": t_tok,
            "cached_tokens": cached,
            "reasoning_tokens": reasoning,
            "is_estimated": is_est,
            "latency_ms": latency_ms,
            "cost": cost,
        }
        self.records.append(rec)

        # Kiểm tra sau khi ghi nhận thật để dừng sớm trước bước tiếp theo
        if (
            self.config.total_budget_tokens > 0
            and self.total_tokens > self.config.total_budget_tokens
            and not self.config.allow_over_budget
        ):
            raise BudgetExceededError(
                code="TOTAL_BUDGET_EXCEEDED",
                message=(
                    f"Đã vượt ngân sách cả lượt sau bước '{step}': đã dùng {self.total_tokens:,} / "
                    f"{self.config.total_budget_tokens:,} token."
                ),
                limit=self.config.total_budget_tokens,
                current=self.total_tokens,
            )

        return rec

    def to_summary(self) -> dict[str, Any]:
        cost = calculate_cost(
            self.prompt_tokens,
            self.completion_tokens,
            input_price=self.config.input_price,
            output_price=self.config.output_price,
            price_unit=self.config.price_unit,
            currency=self.config.currency,
        )
        return {
            "run_id": self.run_id,
            "model": self.model,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "cached_tokens": self.cached_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "is_estimated": self.has_estimated_calls,
            "usage_label": "ước tính (một phần/toàn bộ API không trả usage)"
            if self.has_estimated_calls
            else "thực tế (từ API usage)",
            "total_budget_tokens": self.config.total_budget_tokens,
            "remaining_budget_tokens": self.remaining_budget(),
            "cost": cost,
            "calibration_factor": self.config.calibration_factor,
            "records": list(self.records),
        }


def export_usage_history_csv(
    history: list[dict[str, Any]],
    *,
    project_name: str = "",
) -> str:
    """Xuất lịch sử token usage (theo lượt chạy và từng bước) sang chuỗi CSV chuẩn UTF-8."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "timestamp",
            "project_name",
            "run_id",
            "model",
            "step",
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
            "cached_tokens",
            "reasoning_tokens",
            "is_estimated",
            "cost_total",
            "currency",
        ]
    )
    for item in history or []:
        if not isinstance(item, dict):
            continue
        # Nếu là bản ghi tóm tắt lượt chạy có `records`, xuất chi tiết từng bước
        sub_records = item.get("records")
        rows_to_emit = sub_records if isinstance(sub_records, list) and sub_records else [item]
        for rec in rows_to_emit:
            if not isinstance(rec, dict):
                continue
            cost = rec.get("cost") if isinstance(rec.get("cost"), dict) else {}
            writer.writerow(
                [
                    rec.get("timestamp", item.get("timestamp", "")),
                    project_name or rec.get("project_name", ""),
                    rec.get("run_id", item.get("run_id", "")),
                    rec.get("model", item.get("model", "")),
                    rec.get("step", "total"),
                    int(rec.get("prompt_tokens") or 0),
                    int(rec.get("completion_tokens") or 0),
                    int(rec.get("total_tokens") or 0),
                    int(rec.get("cached_tokens") or 0),
                    int(rec.get("reasoning_tokens") or 0),
                    "estimated" if rec.get("is_estimated") else "actual",
                    cost.get("total_cost", ""),
                    cost.get("currency", ""),
                ]
            )
    return buf.getvalue()


# ---------------------- SPEC 14: NGƯỠNG TOKEN, MAX_TOKENS THEO ARTIFACT & MODEL ROUTING ----------------------

DEFAULT_TOKEN_THRESHOLDS: dict[str, int] = {
    "direct_max": 20_000,       # <20k: gửi thẳng
    "extract_max": 100_000,     # 20k–100k: trích / lọc
    "chapter_max": 300_000,     # 100k–300k: chia chương
    "index_max": 1_000_000,     # 300k–1M: index + truy xuất; >1M: phân tầng
}


def classify_token_strategy(
    estimated_tokens: int,
    thresholds: Optional[dict[str, int]] = None,
) -> dict[str, Any]:
    """
    Phân loại chiến lược xử lý nguồn theo 5 ngưỡng cấu hình được (SPEC 14):
    <20k gửi thẳng; 20–100k trích/lọc; 100–300k chia chương; 300k–1M index+truy xuất; >1M phân tầng.
    """
    t = dict(DEFAULT_TOKEN_THRESHOLDS)
    if isinstance(thresholds, dict):
        for k in t:
            if k in thresholds:
                try:
                    t[k] = max(1000, int(thresholds[k]))
                except (TypeError, ValueError):
                    pass

    tok = max(0, int(estimated_tokens))
    if tok < t["direct_max"]:
        return {"tier": "direct", "label": "Gửi thẳng (<20k)", "max_chunks": 2, "use_index": False, "hierarchical": False}
    if tok < t["extract_max"]:
        return {"tier": "extract_filter", "label": "Trích / lọc theo mục tiêu (20k–100k)", "max_chunks": 5, "use_index": False, "hierarchical": False}
    if tok < t["chapter_max"]:
        return {"tier": "chapter_split", "label": "Chia chương & tóm tắt (100k–300k)", "max_chunks": 8, "use_index": True, "hierarchical": False}
    if tok < t["index_max"]:
        return {"tier": "index_retrieve", "label": "Index + truy xuất theo slide (300k–1M)", "max_chunks": 10, "use_index": True, "hierarchical": False}
    return {"tier": "hierarchical", "label": "Phân tầng nhiều cấp (>1M)", "max_chunks": 12, "use_index": True, "hierarchical": True}


REASONING_HEADROOM_TOKENS: dict[str, int] = {
    "low": 1024,
    "medium": 2560,
    "high": 4096,
}


def compute_artifact_max_tokens(
    artifact: str,
    *,
    count: int = 1,
    user_cap: int = DEFAULT_MAX_OUTPUT_TOKENS,
    optimization_mode: str = "balanced",
    reasoning_effort: Optional[str] = "medium",
) -> int:
    """
    Tính `max_tokens` đủ rộng theo từng loại artifact + dự phòng cho model reasoning (Qwen Flash / DeepSeek / o-series):
    - Tránh lỗi model reasoning đốt hết ngân sách token vào suy luận trước khi ra content (`finish_reason=length`).
    - Luôn tôn trọng trần `user_cap` người dùng đặt (mặc định 16.384 cho model reasoning, trần config tối đa 65.536).
    """
    n = max(1, int(count))
    cap = max(256, min(MAX_OUTPUT_TOKENS_CEILING, int(user_cap)))
    scale = 0.85 if optimization_mode == "economy" else (1.15 if optimization_mode == "quality" else 1.0)
    art = (artifact or "design").strip().lower()

    effort_key = str(reasoning_effort or "").strip().lower()
    headroom = REASONING_HEADROOM_TOKENS.get(effort_key, 0)

    if art == "summary":
        per = int(1400 * scale)
        raw = max(1200, min(2200, per)) * min(n, 2) + headroom
    elif art == "outline":
        raw = max(1600, int((1200 + 200 * n) * scale)) + headroom
    elif art == "content":
        raw = max(2400, int((1400 + 380 * n) * scale)) + headroom
    elif art == "design":
        raw = max(3200, int((1800 + 460 * n) * scale)) + headroom
    elif art in ("qc", "critic", "repair"):
        raw = max(2000, int((1400 + 320 * n) * scale)) + headroom
    elif art == "translate":
        raw = max(2000, int((1200 + 360 * n) * scale)) + headroom
    elif art in ("style", "theme"):
        raw = max(1600, int(1800 * scale)) + headroom
    elif art == "chat":
        raw = max(2048, int(3072 * scale)) + headroom
    elif art == "ping":
        raw = 512 if headroom else 128
    else:
        raw = cap
    return max(256, min(cap, raw))


def route_model_for_task(
    task: str,
    *,
    primary_model: str,
    cheap_model: str = "",
) -> str:
    """
    Model routing (SPEC 14):
    - Model rẻ (nếu user có cấu hình `cheap_model`) cho: phân loại, mapping, format, tóm tắt chunk, QC đơn giản.
    - Model chính cho: strategy, outline, viết kỹ thuật, mâu thuẫn số liệu, slide điều hành, sửa slide fail phức tạp.
    """
    cheap_tasks = {"chunk_summary", "classify", "mapping", "format", "simple_qc", "style_json"}
    if cheap_model and cheap_model.strip() and (task or "").strip().lower() in cheap_tasks:
        return cheap_model.strip()
    return (primary_model or "qwen3.8-flash").strip()

