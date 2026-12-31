"""Skill ngắn cho model yếu: đủ khái niệm, có đúng/sai và tự kiểm, không có số mẫu để chép."""

import re

from app.graphics import sample_multidomain_deck, sample_technical_deck
from app.skills_loader import SKILL_WARN_TOKENS, list_skills

REQUIRED = {
    "01-ppt-master-workflow": ["quyết định", "bằng chứng", "giả định", "đồ họa", "token"],
    "02-data-analysis": ["đơn vị", "dung sai", "không chắc chắn", "hiệu chuẩn", "đường cơ sở", "token"],
    "03-industrial-report-writing": ["kết luận", "bằng chứng", "chú thích", "giả định", "token"],
    "04-presentation-design": ["data-ink", "nhãn trực tiếp", "đa lĩnh vực", "live view", "token"],
    "05-qc-review": ["truy ngược", "cơ bản", "live view", "sửa tối thiểu", "token"],
}


def test_builtin_skills_2026_2_decision_engines_within_token_ceiling() -> None:
    skills = {s.id: s for s in list_skills()}
    assert set(REQUIRED) <= set(skills)
    for skill_id, concepts in REQUIRED.items():
        skill = skills[skill_id]
        body = skill.content.lower()
        assert "đúng" in body and "sai" in body
        assert "## tự kiểm" in body or "## soi" in body
        # Không metric mẫu nào (94,2% · 23,6 ms) để model yếu chép vào báo cáo.
        assert not re.search(r"\d+[.,]\d+\s*(%|đ%|ms|fps|mm)", body), skill_id
        assert all(concept in body for concept in concepts)
        assert skill.estimated_tokens <= SKILL_WARN_TOKENS
        assert skill.warnings == []


def _deck_score(deck: dict) -> int:
    slides = deck.get("slides") or []
    layouts = [s.get("layout") for s in slides]
    kinds = {
        (s.get("graphic_spec") or {}).get("kind")
        for s in slides
        if isinstance(s.get("graphic_spec"), dict)
    }
    score = 0
    score += min(25, len(set(layouts) | (kinds - {None})) * 5)  # rhythm / variety
    score += min(25, len(kinds - {None}) * 5)        # real graphics, not text boxes
    score += 20 if slides and all(s.get("source") for s in slides) else 0
    score += 15 if slides and all(s.get("notes") for s in slides) else 0
    score += 15 if any((s.get("animation") or {}).get("enabled") for s in slides) else 0
    return score


def test_simulated_technical_brief_skill_guided_design_beats_generic() -> None:
    """Same brief, deterministic simulation: generic text deck vs skill-guided decks.

    This does not claim a live Qwen measurement; it verifies the rubric the
    skills teach (variety, real graphics, source, notes, restrained effects)
    discriminates basic output from the intended output.
    """
    generic = {
        "slides": [
            {"layout": "two-col", "title": t, "bullets": ["Ý chính"], "source": "", "notes": ""}
            for t in ["Giới thiệu", "Hệ thống", "Kết quả", "Kết luận"]
        ]
    }
    guided = sample_technical_deck()
    multidomain = sample_multidomain_deck()
    assert _deck_score(guided) >= 85
    assert _deck_score(multidomain) >= 70
    assert _deck_score(guided) - _deck_score(generic) >= 50
    kinds = {
        (s.get("graphic_spec") or {}).get("kind") for s in multidomain["slides"]
    }
    assert {"ai_architecture", "optical_system", "software_architecture"} <= kinds
