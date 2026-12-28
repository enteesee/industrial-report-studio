"""Tests SPEC 20, 21, 22: Quản lý Skill .md chuẩn Agent Skills, Design System / Creativity, Bounded AI Repair & Golden Samples regression."""

from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path

import httpx
from pptx import Presentation

from app.ai_client import OpenAICompatibleClient
from app.design_system import (
    Grid12,
    list_custom_variants,
    resolve_creativity_level,
    save_custom_variant,
    validate_variant,
)
from app.pipeline import run_pipeline, split_slide
from app.pptx_export import export_pptx_bytes
from app.qc_code import run_code_qc
from app.skills_loader import (
    delete_skill,
    duplicate_skill,
    export_skill_markdown,
    get_skill_for_step,
    import_skill_markdown,
    list_skills_metadata,
    parse_agent_skill_markdown,
    save_skill_edit,
    set_skill_enabled,
    set_skill_priority,
)
from app.templates import THEME_PRESETS

GOLDEN_DIR = Path(__file__).resolve().parent / "golden_samples"


def test_agent_skills_md_import_validation_progressive_disclosure_and_roundtrip(tmp_path: Path) -> None:
    user_dir = tmp_path / "user_skills"

    # 1. Import chuẩn Agent Skills frontmatter
    valid_md = """---
name: scada-kpi-rules
description: Quy tắc trình bày KPI SCADA nghiêm ngặt.
license: MIT
compatibility: industrial-report-studio>=2.0
steps: [analyst, writer]
modes: [all]
priority: 5
metadata:
  domain: manufacturing
---

# Quy tắc SCADA KPI
- Luôn ghi đơn vị đo chuẩn SI.
- Không chạy bất kỳ lệnh hệ thống nào.
"""
    sk1 = import_skill_markdown("scada-kpi.md", valid_md, user_skills_dir=user_dir)
    assert sk1.name == "scada-kpi-rules"
    assert sk1.source == "user"
    assert sk1.has_frontmatter is True
    assert sk1.errors == []
    assert sk1.estimated_tokens > 0

    # 2. Import không frontmatter vẫn nhận và tự suy tên/mô tả
    plain_md = "# Quy tắc Viết Báo Cáo Bảo Trì\nLuôn nêu MTBF và MTTR kèm mã thiết bị."
    sk2 = import_skill_markdown("plain-maint.md", plain_md, user_skills_dir=user_dir)
    assert sk2.name == "Quy tắc Viết Báo Cáo Bảo Trì"
    assert sk2.has_frontmatter is False
    assert any("frontmatter" in w.lower() for w in sk2.warnings)

    # 3. Kiểm lỗi định dạng (frontmatter mở không đóng & skill quá dài)
    broken = parse_agent_skill_markdown("---\nname: broken\nkhông có dấu đóng")
    assert broken["valid"] is False
    assert any("thiếu dấu đóng" in e.lower() for e in broken["errors"])

    very_long = "# Skill quá dài\n" + ("Nội dung lặp lại rất dài để kiểm tra ngưỡng cảnh báo token. " * 400)
    long_parsed = parse_agent_skill_markdown(very_long)
    assert any("khá dài" in w.lower() for w in long_parsed["warnings"])

    # 4. Progressive disclosure: metadata không nạp thân `content`
    meta_list = list_skills_metadata(user_skills_dir=user_dir)
    assert len(meta_list) >= 7  # 5 builtin + 2 user
    assert all("content" not in item for item in meta_list)
    assert all("estimated_tokens" in item for item in meta_list)

    # 5. Priority + Bật/tắt đúng bước
    set_skill_priority(sk1.id, 1, user_skills_dir=user_dir)
    active_analyst = get_skill_for_step("analyst", user_skills_dir=user_dir)
    assert "scada-kpi-rules" in active_analyst.content

    set_skill_enabled(sk1.id, False, user_skills_dir=user_dir)
    after_disable = get_skill_for_step("analyst", user_skills_dir=user_dir)
    assert "scada-kpi-rules" not in after_disable.content

    # 6. Edit, Duplicate, Export -> Import vòng tròn khớp nội dung, không xóa được builtin
    edited_md = valid_md + "\n- Ghi rõ nguồn đo kiểm."
    save_skill_edit(sk1.id, edited_md, user_skills_dir=user_dir)
    fname, exported_md = export_skill_markdown(sk1.id, user_skills_dir=user_dir)
    reimported = import_skill_markdown(fname, exported_md, user_skills_dir=user_dir)
    assert reimported.raw_markdown.strip() == edited_md.strip()

    dup = duplicate_skill(sk1.id, user_skills_dir=user_dir)
    assert dup.source == "user"
    assert delete_skill(dup.id, user_skills_dir=user_dir) is True
    assert delete_skill("01-ppt-master-workflow", user_skills_dir=user_dir) is False


def test_creativity_levels_variant_validator_and_grid12(tmp_path: Path) -> None:
    grid = Grid12(slide_w=13.333, slide_h=7.5, margin=0.55)
    lx, lw = grid.span(0, 7)
    rx, rw = grid.span(7, 5)
    assert grid.box_in_bounds(lx, 1.2, lw, 4.0)
    assert grid.box_in_bounds(rx, 1.2, rw, 4.0)
    assert not grid.box_in_bounds(0.0, 1.2, 14.0, 4.0)

    # Strict khóa variant về mặc định
    v_strict = validate_variant("kpi", "hero_stat_3", creativity="strict")
    assert v_strict["accepted"] is False and v_strict["variant"] == "cards_4"

    # Balanced / Creative chấp nhận variant hợp lệ và đảm bảo tương phản
    v_bal = validate_variant("kpi", "hero_stat_3", creativity="balanced")
    assert v_bal["accepted"] is True and v_bal["variant"] == "hero_stat_3"

    # Variant không hợp lệ hoặc theme tương phản kém -> fallback an toàn
    v_bad = validate_variant("kpi", "floating_random_chaos", creativity="creative")
    assert v_bad["accepted"] is False and v_bad["fallback"] is True

    low_contrast_theme = {"bg_color": "#222222", "surface_color": "#252525", "text_color": "#2F2F2F"}
    v_low = validate_variant("kpi", "hero_stat_3", theme=low_contrast_theme, creativity="creative")
    assert v_low["contrast_ok"] is False and v_low["fallback"] is True

    # Lưu custom variant dùng lại
    vdir = tmp_path / "variants"
    save_custom_variant("kpi_exec_split", "kpi", {"cols": [5, 7]}, storage_dir=vdir)
    customs = list_custom_variants(storage_dir=vdir)
    v_custom = validate_variant("kpi", "kpi_exec_split", creativity="creative", custom_variants=customs)
    assert v_custom["accepted"] is True and v_custom["variant"] == "kpi_exec_split"

    assert resolve_creativity_level("strict")["temperature_writer"] < resolve_creativity_level("creative")["temperature_writer"]


def test_weak_model_bounded_repair_loop() -> None:
    """SPEC 21: Khi Designer trả slide fail QC code (lỗi nặng hình học/tràn), pipeline chỉ gọi sửa slide fail tối đa 1-2 vòng."""
    calls = {"designer": 0, "repair": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"]
        if "Skill 01" in sys_msg:
            content = "Slide 1: Cover\nSlide 2: Conclusion"
        elif "Skill 04" in sys_msg:
            calls["designer"] += 1
            # Trả slide fail nặng (khối vượt biên canvas + thiếu conclusion) để kích hoạt vòng sửa giới hạn
            content = json.dumps(
                {
                    "title": "Báo cáo Kiểm định",
                    "theme": "industrial-steel-dark",
                    "slides": [
                        {"layout": "cover", "title": "Bìa OK", "notes": "N0", "source": "[Nguồn: log]"},
                        {
                            "layout": "agenda",
                            "title": "Slide fail nặng",
                            "conclusion": "",
                            "boxes": [{"left": 0.0, "top": 0.0, "width": 20.0, "height": 9.0}],
                            "bullets": ["Ý 1"],
                            "notes": "N1",
                            "source": "[Nguồn: log]",
                        },
                        {"layout": "conclusion", "title": "Kết luận", "conclusion": "Đạt.", "bullets": ["Xong"], "notes": "N2", "source": "[Nguồn: log]"},
                    ],
                },
                ensure_ascii=False,
            )
        else:
            calls["repair"] += 1
            content = json.dumps(
                {
                    "slides": [
                        {
                            "slide_index": 1,
                            "slide": {
                                "layout": "agenda",
                                "title": "Slide đã sửa sạch",
                                "conclusion": "Đã đưa về đúng biên lưới 12 cột.",
                                "bullets": ["Ý 1 gọn"],
                                "notes": "N1 đã sửa",
                                "source": "[Nguồn: log]",
                            },
                        }
                    ]
                },
                ensure_ascii=False,
            )
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 80, "completion_tokens": 60, "total_tokens": 140},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-repair-test",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )
    res = asyncio.run(
        run_pipeline(
            client=client,
            model="qwen3.8-flash",
            optimization_mode="economy",
            max_repair_rounds=2,
            free_text="Test vòng sửa slide fail",
            use_cache=False,
        )
    )
    assert calls["designer"] == 1
    assert calls["repair"] == 1  # Chỉ cần 1 vòng là pass, không đốt token
    assert res["qa"]["passed"] is True
    assert res["qa"]["repair_rounds"] == 1
    assert res["slide_plan"]["slides"][1]["title"] == "Slide đã sửa sạch"


def test_golden_samples_regression_across_all_6_themes_and_stress_cases() -> None:
    golden_deck = json.loads((GOLDEN_DIR / "golden_industrial_deck.json").read_text(encoding="utf-8"))
    qc_res = run_code_qc(golden_deck)
    assert qc_res["passed"] is True
    assert qc_res["score"] >= 90

    # Render đầy đủ 14 archetype với TẤT CẢ 6 theme công nghiệp và kiểm chứng PPTX mở lại sạch sẽ
    for theme_id, theme_obj in THEME_PRESETS.items():
        plan_copy = dict(golden_deck)
        plan_copy["theme"] = theme_id
        pptx_bytes = export_pptx_bytes(plan_copy)
        prs = Presentation(io.BytesIO(pptx_bytes))
        assert len(prs.slides) == 14
        # Kiểm màu nền slide khớp theme
        assert f"#{prs.slides[0].background.fill.fore_color.rgb}" == theme_obj["bg_color"]
        # Kiểm có chart native & table native & khối code thụt lề
        assert any(any(getattr(sh, "has_chart", False) for sh in sl.shapes) for sl in prs.slides)
        assert any(any(getattr(sh, "has_table", False) for sh in sl.shapes) for sl in prs.slides)
        code_slide_txt = "\n".join(
            sh.text_frame.text for sh in prs.slides[5].shapes if getattr(sh, "has_text_frame", False)
        )
        assert "def check_vibration_alarm" in code_slide_txt
        assert "    if len(recent) < window:" in code_slide_txt

    # Kiểm thử Stress Cases (số liệu nhiều, tiêu đề tràn, bảng lệch cột, code dài 25 dòng)
    stress_deck = json.loads((GOLDEN_DIR / "golden_stress_cases.json").read_text(encoding="utf-8"))
    stress_qc = run_code_qc(stress_deck)
    assert stress_qc["auto_fixed_count"] >= 2  # tự rút gọn title + cân bằng dòng bảng lệch cột
    categories = {i["category"] for i in stress_qc["issues"]}
    assert "overflow" in categories
    assert any("khối code dài" in i["message"].lower() for i in stress_qc["issues"])

    # Tách slide code dài thành 2 slide cân đối -> render sạch
    recovered = split_slide(stress_qc["revised_slide_plan"], 2)
    assert len(recovered["slides"]) == 5
    rec_prs = Presentation(io.BytesIO(export_pptx_bytes(recovered)))
    assert len(rec_prs.slides) == 5
