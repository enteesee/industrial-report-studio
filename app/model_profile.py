"""Hồ sơ năng lực model: một chỗ duy nhất quyết định mức hỗ trợ theo sức model.

Mục tiêu module hoá: đổi model ngon hơn không phải sửa pipeline/skill.
- Model yếu (Flash/Mini/Haiku/Small...): slot cứng, few-shot, vòng sửa, chia nhỏ.
- Model chuẩn: giữ khung nhưng ít few-shot, vòng sửa 1.
- Model mạnh (Max/Plus/Pro/Opus/Sonnet/GPT-5...): bỏ few-shot thừa, cho phép
  sáng tạo rộng hơn trong cùng schema, vòng sửa ít hơn vì đầu ra đầu đã tốt.
Người dùng ghi đè bằng `model_tier` = auto|weak|standard|strong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

VALID_MODEL_TIERS = ("auto", "weak", "standard", "strong")

_WEAK = re.compile(r"(flash|mini|haiku|small|lite|nano|turbo|7b|8b|9b|14b)", re.I)
_STRONG = re.compile(
    r"(max|plus|pro|opus|sonnet|ultra|large|gpt-5|gpt-4\.1|o3|o4|gemini.*(pro|ultra)|qwen.*(max|plus)|deepseek.*(r1|v3))",
    re.I,
)


@dataclass(frozen=True)
class ModelProfile:
    tier: str  # weak | standard | strong
    model: str
    few_shot: bool
    repair_rounds: int
    skill_token_budget: int
    creativity_headroom: str  # tight | normal | wide
    note: str

    def to_dict(self) -> dict:
        return {
            "tier": self.tier,
            "model": self.model,
            "few_shot": self.few_shot,
            "repair_rounds": self.repair_rounds,
            "skill_token_budget": self.skill_token_budget,
            "creativity_headroom": self.creativity_headroom,
            "note": self.note,
        }


def detect_model_tier(model: str) -> str:
    name = (model or "").strip().lower()
    if not name:
        return "weak"  # chưa biết model: hỗ trợ tối đa, an toàn nhất
    if _WEAK.search(name):
        return "weak"
    if _STRONG.search(name):
        return "strong"
    return "standard"


def resolve_model_profile(model: str, tier_override: str = "auto") -> ModelProfile:
    override = (tier_override or "auto").strip().lower()
    tier = override if override in ("weak", "standard", "strong") else detect_model_tier(model)
    if tier == "weak":
        return ModelProfile(tier, model or "", True, 2, 3600, "tight",
                            "Model yếu: slot cứng + few-shot + tối đa 2 vòng sửa slide yếu.")
    if tier == "strong":
        return ModelProfile(tier, model or "", False, 1, 5200, "wide",
                            "Model mạnh: bỏ few-shot thừa, sáng tạo rộng trong cùng schema.")
    return ModelProfile(tier, model or "", True, 1, 4200, "normal",
                        "Model chuẩn: khung đầy đủ, 1 vòng sửa.")
