"""Model profile (thay model ngon hơn không sửa code) + skill loader chịu file hỏng."""
from pathlib import Path

from app.model_profile import detect_model_tier, resolve_model_profile
from app.skills_loader import import_skill_markdown, list_skills


def test_tier_detection():
    assert detect_model_tier("qwen3.8-flash") == "weak"
    assert detect_model_tier("gpt-5-mini") == "weak"
    assert detect_model_tier("qwen-max") == "strong"
    assert detect_model_tier("claude-opus-5") == "strong"
    assert detect_model_tier("some-unknown-model") == "standard"
    assert detect_model_tier("") == "weak"


def test_profile_override_and_strong_benefits():
    weak = resolve_model_profile("qwen3.8-flash")
    assert weak.few_shot and weak.repair_rounds == 2
    strong = resolve_model_profile("qwen-max")
    assert not strong.few_shot and strong.creativity_headroom == "wide"
    forced = resolve_model_profile("qwen3.8-flash", "strong")
    assert forced.tier == "strong"
    bad = resolve_model_profile("qwen3.8-flash", "nonsense")
    assert bad.tier == "weak"


def test_skill_registry_survives_broken_file(tmp_path):
    (tmp_path / "01-good.md").write_text(
        "---\nname: Good\ndescription: ok\nsteps: [planner]\n---\n# Good\nNội dung.\n",
        encoding="utf-8",
    )
    (tmp_path / "02-broken.md").write_bytes(b"\xff\xfe\x00binary\x80\x81")
    skills = list_skills(skills_dir=tmp_path, user_skills_dir=tmp_path / "user")
    assert any(s.filename == "01-good.md" for s in skills)


def test_import_skill_atomic_no_tmp_left(tmp_path):
    sk = import_skill_markdown(
        "my-skill.md",
        "---\nname: Mine\ndescription: d\nsteps: [writer]\n---\n# Mine\nLàm tốt.\n",
        user_skills_dir=tmp_path,
    )
    assert sk.name == "Mine"
    assert not list(Path(tmp_path).glob("*.tmp"))
