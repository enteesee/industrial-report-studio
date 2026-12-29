"""Benchmark đo chất lượng bù model yếu: 24 prompt chuẩn, chấm tất định,
đo token trên mỗi slide đạt. Chạy với model thật tại công ty để có số thật;
ở đây chỉ có harness + chấm offline, không bịa kết quả Qwen."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.brief import extract_brief, verify_deck_brief
from app.weak_model import score_deck

PROMPTS_PATH = Path(__file__).resolve().parent.parent / "docs" / "benchmark_prompts.json"


def load_benchmark_prompts(path: Path | None = None) -> list[dict[str, Any]]:
    data = json.loads((path or PROMPTS_PATH).read_text(encoding="utf-8"))
    return list(data.get("prompts") or [])


def score_benchmark_run(prompt: dict[str, Any], plan: dict[str, Any],
                        total_tokens: int = 0) -> dict[str, Any]:
    brief = extract_brief(str(prompt.get("prompt") or ""),
                          slide_count=prompt.get("slide_count"))
    verdicts = score_deck(plan, brief)
    passed = [v for v in verdicts if not v["weak"]]
    brief_check = verify_deck_brief(plan, brief)
    return {
        "id": prompt.get("id"), "domain": prompt.get("domain"),
        "slides": len(verdicts), "slides_passed": len(passed),
        "mean_slide_score": round(sum(v["score"] for v in verdicts) / len(verdicts), 1) if verdicts else 0,
        "brief_score": brief_check["score"],
        "total_tokens": int(total_tokens),
        "tokens_per_passed_slide": (round(total_tokens / len(passed), 1)
                                    if passed and total_tokens else None),
    }
