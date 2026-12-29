"""Tests SPEC 14: Slide IR v2.0, Source Registry, SQLite storage, 5-tier token strategy, model routing, cache invalidation & ZIP manifest/QA."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from pptx import Presentation

from app.cache import get_tiered_cache, invalidate_cache_by_part, set_tiered_cache
from app.pptx_export import build_export_manifest, export_pptx_bytes, export_pptx_to_zip_bytes
from app.qc_code import format_qa_report_markdown, run_code_qc
from app.slide_ir import (
    apply_slide_diff_decisions,
    normalize_locks,
    normalize_permission,
    parse_slide_scope,
    upgrade_plan_to_ir,
)
from app.source_registry import (
    build_source_manifest_entries,
    filter_sources_for_slide,
    infer_source_role,
    normalize_source_entry,
)
from app.storage_db import StudioDatabase
from app.templates import build_demo_slide_plan
from app.token_budget import classify_token_strategy, compute_artifact_max_tokens, route_model_for_task


def test_slide_ir_v2_scope_locks_permissions_and_diff_accept_reject() -> None:
    demo = build_demo_slide_plan(template_id="production", slide_count=6)
    ir = upgrade_plan_to_ir(demo, creativity="balanced")
    assert ir["ir_version"] == "2.0"
    assert ir["deck_id"].startswith("deck_")
    assert len(ir["slides"]) == 6
    for s in ir["slides"]:
        assert s["slide_id"].startswith("sld_")
        assert s["ir_version"] == "2.0"
        assert "archetype" in s and "variant" in s
        assert isinstance(s["citations"], list)
        assert s["overflow_policy"] == "auto_shrink"

    # parse_slide_scope: hỗ trợ 1,3-5 và tự bỏ slide khóa
    assert parse_slide_scope("1,3-5", 6, locked_indices=[2]) == [0, 3, 4]
    assert parse_slide_scope("all", 4, locked_indices=[0]) == [1, 2, 3]

    # 4 mức quyền + alias ngược
    assert normalize_permission("text_only") == "text_only"
    assert normalize_permission("content") == "content"
    assert normalize_permission("text_and_layout") == "layout"
    assert normalize_permission("full") == "redesign"

    locks = normalize_locks({"lock_logo": True, "lock_colors": True, "locked_slide_indices": [0, "2", -1]})
    assert locks["locked_slide_indices"] == [0, 2]

    # Diff Accept/Reject từng slide
    proposed = upgrade_plan_to_ir(demo)
    proposed["slides"][1]["title"] = "SLIDE_1_PROPOSED"
    proposed["slides"][2]["title"] = "SLIDE_2_PROPOSED"
    merged = apply_slide_diff_decisions(ir, proposed, {1: "accept", 2: "reject"})
    assert merged["slides"][1]["title"] == "SLIDE_1_PROPOSED"
    assert merged["slides"][1]["diff_decision"] == "accepted"
    assert merged["slides"][2]["title"] == ir["slides"][2]["title"]
    assert merged["slides"][2]["diff_decision"] == "rejected"


def test_source_registry_roles_per_slide_filter_and_manifest() -> None:
    assert infer_source_role("driver.py") == "code"
    assert infer_source_role("oee.xlsx") == "data"
    assert infer_source_role("style.png") == "style_reference"
    assert infer_source_role("deck.pptx") == "content_pptx"

    sources = [
        normalize_source_entry({"name": "oee.csv", "content": "SECRET_RAW_DATA_123", "priority": 1}),
        normalize_source_entry({"name": "driver.py", "content": "def run(): pass", "priority": 2, "enabled_slides": [2]}),
        normalize_source_entry({"name": "brand.png", "content": "img", "kind": "image", "priority": 1}),
        normalize_source_entry({"name": "disabled.md", "content": "off", "enabled": False}),
    ]
    # Tách style_reference khỏi nguồn nội dung & lọc theo slide
    for_slide_0 = filter_sources_for_slide(sources, slide_index=0)
    assert [s["name"] for s in for_slide_0] == ["oee.csv"]

    for_slide_2 = filter_sources_for_slide(sources, slide_index=2)
    assert [s["name"] for s in for_slide_2] == ["oee.csv", "driver.py"]

    # Manifest KHÔNG chứa nội dung thô tài liệu nhạy cảm
    manifest_entries = build_source_manifest_entries(sources)
    raw_manifest = json.dumps(manifest_entries, ensure_ascii=False)
    assert "SECRET_RAW_DATA_123" not in raw_manifest
    assert all("sha256" in e and "role" in e for e in manifest_entries)


def test_sqlite_storage_db_full_lifecycle(tmp_path: Path) -> None:
    db = StudioDatabase(tmp_path / "studio.db")
    demo = build_demo_slide_plan(template_id="production", slide_count=4)
    prj = {
        "id": "prj_test_sql",
        "name": "SQLite Test Project",
        "mode": "create_from_files",
        "template_id": "production",
        "optimization_mode": "balanced",
        "creativity_level": "creative",
        "references": [{"source_id": "src_1", "name": "oee.csv", "sha256": "abc123", "role": "data", "content": "raw"}],
        "slide_plan": upgrade_plan_to_ir(demo),
    }
    db.upsert_project(prj)
    db.record_version("prj_test_sql", {"id": "ver_1", "label": "v1", "slides_count": 4})
    db.record_ai_run(
        "prj_test_sql",
        run_id="run_1",
        mode="create_from_files",
        model="qwen3.8-flash",
        user_prompt="Tập trung vào Chuyền 2",
        usage={"prompt_tokens": 500, "completion_tokens": 250, "total_tokens": 750, "cached_tokens": 120},
    )
    db.record_artifact("art_1", "prj_test_sql", kind="zip", path="report.zip", size_bytes=12345, manifest={"version": "v1"})
    db.put_cache(cache_key="k1", tier="tier2", namespace="analysis", input_hash="h1", payload={"ok": True}, model="qwen3.8-flash")
    db.save_glossary("app_global", {"Phế phẩm": "Scrap"}, ["OEE", "CNC-04"])

    assert db.get_cache("k1") == {"ok": True}
    runs = db.list_ai_runs("prj_test_sql")
    assert len(runs) == 1 and runs[0]["user_prompt"] == "Tập trung vào Chuyền 2"
    g, dnt = db.load_glossary("app_global")
    assert g["Phế phẩm"] == "Scrap" and "CNC-04" in dnt

    stats = db.get_stats()
    assert stats["counts"]["projects"] == 1
    assert stats["counts"]["slides"] == 4
    assert stats["counts"]["ai_runs"] == 1

    assert db.invalidate_cache(model="qwen3.8-flash") == 1
    assert db.get_cache("k1") is None

    db.delete_project("prj_test_sql")
    assert db.get_stats()["counts"]["projects"] == 0


def test_token_strategy_routing_tiered_cache_and_zip_manifest_qa(tmp_path: Path) -> None:
    assert classify_token_strategy(5_000)["tier"] == "direct"
    assert classify_token_strategy(50_000)["tier"] == "extract_filter"
    assert classify_token_strategy(200_000)["tier"] == "chapter_split"
    assert classify_token_strategy(500_000)["tier"] == "index_retrieve"
    assert classify_token_strategy(1_500_000)["tier"] == "hierarchical"

    assert 2000 <= compute_artifact_max_tokens("summary", count=1) <= 8192
    assert compute_artifact_max_tokens("outline", count=6) < compute_artifact_max_tokens("content", count=6)
    assert compute_artifact_max_tokens("outline", count=6, user_cap=2048) == 2048
    assert route_model_for_task("chunk_summary", primary_model="qwen3.8-flash", cheap_model="qwen-turbo") == "qwen-turbo"
    assert route_model_for_task("planner", primary_model="qwen3.8-flash", cheap_model="qwen-turbo") == "qwen3.8-flash"

    # Tier 2 cache + partial invalidation
    cdir = tmp_path / "cache"
    set_tiered_cache({"k": 1}, namespace="analysis", input_hash="aaa111", prompt_hash="p1", model="qwen3.8-flash", cache_dir=cdir)
    hit = get_tiered_cache(namespace="analysis", input_hash="aaa111", prompt_hash="p1", model="qwen3.8-flash", cache_dir=cdir)
    assert hit is not None and hit["data"] == {"k": 1}
    removed = invalidate_cache_by_part(namespace="analysis", input_hash="aaa111", cache_dir=cdir)
    assert removed == 1
    assert get_tiered_cache(namespace="analysis", input_hash="aaa111", prompt_hash="p1", model="qwen3.8-flash", cache_dir=cdir) is None

    # ZIP export kèm manifest.json + qa_report.md và không lộ nội dung tài liệu nguồn
    demo = upgrade_plan_to_ir(build_demo_slide_plan(template_id="production", slide_count=4))
    qc = run_code_qc(demo)
    qa_md = format_qa_report_markdown(qc, demo)
    manifest = build_export_manifest(
        slide_plan=demo,
        sources=[{"name": "secret_doc.txt", "content": "DO_NOT_LEAK_BODY", "role": "primary"}],
        model="qwen3.8-flash",
        user_prompt="Nhấn mạnh OEE Chuyền 2",
    )
    zip_bytes, inner = export_pptx_to_zip_bytes(demo, manifest=manifest, qa_report_md=qa_md)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = set(zf.namelist())
        assert inner in names
        assert "manifest.json" in names
        assert "qa_report.md" in names
        m_json = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert m_json["user_prompt"] == "Nhấn mạnh OEE Chuyền 2"
        assert "DO_NOT_LEAK_BODY" not in zf.read("manifest.json").decode("utf-8")
        assert "QA Report" in zf.read("qa_report.md").decode("utf-8")

    # SPEC 14: Không sửa gì khi patch PPTX -> trả nguyên byte gốc (không load-save vô điều kiện)
    orig_pptx = tmp_path / "orig.pptx"
    orig_bytes = export_pptx_bytes(demo)
    orig_pptx.write_bytes(orig_bytes)
    untouched_plan = {
        "title": demo["title"],
        "slides": [{"original_slide_index": i, "edited": False} for i in range(len(demo["slides"]))],
    }
    same_bytes = export_pptx_bytes(untouched_plan, source_pptx_path=orig_pptx)
    assert same_bytes == orig_bytes
    assert len(Presentation(io.BytesIO(same_bytes)).slides) == 4
