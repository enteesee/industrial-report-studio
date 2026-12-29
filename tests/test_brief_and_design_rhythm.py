"""Brief tối cao + nhịp thiết kế: prompt thắng mặc định, deck chán bị bắt."""
import json
from pathlib import Path

from app.brief import brief_block, extract_brief, repair_deck_brief, verify_deck_brief
from app.graphics import compile_scene
from app.templates import resolve_theme

GOLDEN = json.loads(Path("tests/golden_samples/golden_industrial_deck.json").read_text(encoding="utf-8"))


def test_extract_brief_must_forbidden_style():
    b = extract_brief(
        'Báo cáo OEE Q4 cho Ban Giám đốc, 10 slide, nhấn mạnh Chuyền 2 và CAPA, '
        'phong cách kỹ thuật ít chữ, không dùng "chữ mẫu"',
        audience="Ban Giám đốc", slide_count=10)
    assert b["must_include"] and "chuyền 2" in b["must_include"][0]
    assert any("chữ mẫu" in f for f in b["forbidden"])
    assert "kỹ thuật" in b["style"] and b["slide_count"] == 10
    block = brief_block(b)
    assert block.startswith("=== BRIEF TỐI CAO")
    assert "thắng mẫu" in block


def test_verify_catches_boring_generic_deck():
    deck = {"title": "Báo cáo", "slides": [
        {"layout": "agenda", "title": "Tổng quan", "conclusion": "Nâng cao hiệu quả",
         "bullets": ["Tối ưu hóa quy trình", "Đảm bảo chất lượng"]},
        {"layout": "agenda", "title": "Tổng quan", "conclusion": "Nâng cao hiệu quả",
         "bullets": ["Tăng cường phối hợp"]},
        {"layout": "agenda", "title": "Tổng quan", "conclusion": "Nâng cao hiệu quả",
         "bullets": ["Cải thiện hiệu suất"]},
    ]}
    brief = extract_brief("Báo cáo OEE, 3 slide, nhấn mạnh Chuyền 2", slide_count=3)
    check = verify_deck_brief(deck, brief)
    assert not check["passed"] and check["score"] < 70
    assert any("chuyền 2" in m.lower() for m in check["missing"])


def test_golden_deck_passes_brief_and_aesthetic_scored():
    deck = dict(GOLDEN, slides=GOLDEN["slides"][:10])
    deck["slides"] = [dict(s) for s in deck["slides"]]
    deck["slides"][1]["variant"] = "alt"
    brief = extract_brief(
        "Báo cáo OEE xưởng cơ khí Q4, 10 slide, nhấn mạnh Chuyền 2 và CAPA",
        slide_count=10)
    repair_deck_brief(deck, brief)
    check = verify_deck_brief(deck, brief)
    assert check["passed"], check["missing"]
    theme = resolve_theme(deck.get("theme"))
    for i, s in enumerate(deck["slides"]):
        scene = compile_scene(s, theme, number=i + 1, total=10)
        assert scene["aesthetic"].get("score") is not None


def test_repair_strips_forbidden_and_diversifies_variant():
    deck = {"slides": [
        {"layout": "two-col", "title": "A chữ mẫu", "conclusion": "x", "bullets": ["chữ mẫu 1"]},
        {"layout": "two-col", "title": "B", "conclusion": "y", "bullets": ["ok"]},
    ]}
    brief = extract_brief("không dùng chữ mẫu")
    actions = repair_deck_brief(deck, brief)
    assert "chữ mẫu" not in deck["slides"][0]["title"].lower()
    assert deck["slides"][1]["variant"] == "alt"
    assert actions
