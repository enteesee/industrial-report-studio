"""Tests SPEC 15: Dịch PPTX (VI->EN & EN->VI), giữ số/mã/tên riêng, glossary, không sửa slide ngoài phạm vi, tràn chữ, ZIP RAM & cache hit."""

from __future__ import annotations

import asyncio
import io
import json
import zipfile
from pathlib import Path

import httpx
from pptx import Presentation
from pptx.util import Inches, Pt

from app.ai_client import OpenAICompatibleClient
from app.translate import (
    detect_language_heuristic,
    export_translated_zip_bytes,
    rebuild_translated_pptx_with_decisions,
    translate_pptx_deck,
)


def _create_sample_pptx(lang: str = "vi") -> bytes:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 0 (không chọn dịch — phải giữ nguyên 100%)
    s0 = prs.slides.add_slide(blank)
    tb0 = s0.shapes.add_textbox(Inches(0.8), Inches(0.8), Inches(10), Inches(1.2))
    p0 = tb0.text_frame.paragraphs[0]
    r0 = p0.add_run()
    r0.text = "BÌA GIỮ NGUYÊN KHÔNG DỊCH" if lang == "vi" else "COVER UNTOUCHED SLIDE"
    r0.font.size = Pt(24)

    # Slide 1 (được chọn dịch: có text, số liệu/mã thiết bị, bảng & speaker notes)
    s1 = prs.slides.add_slide(blank)
    tb1 = s1.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11), Inches(0.9))
    p1 = tb1.text_frame.paragraphs[0]
    r1 = p1.add_run()
    r1.text = (
        "Báo cáo phế phẩm máy CNC-04 đạt 84.2% OEE và 19.5h dừng máy"
        if lang == "vi"
        else "Scrap report for CNC-04 machine at 84.2% OEE and 19.5h downtime"
    )
    r1.font.size = Pt(18)

    # Shape kề ngay phía dưới để kiểm tra không mở rộng chồng lấn
    tb_near = s1.shapes.add_textbox(Inches(0.8), Inches(1.55), Inches(11), Inches(0.7))
    pn = tb_near.text_frame.paragraphs[0]
    rn = pn.add_run()
    rn.text = "Ghi chú ngắn cần dịch" if lang == "vi" else "Short note to translate"
    rn.font.size = Pt(14)

    # Bảng
    tbl_shape = s1.shapes.add_table(2, 2, Inches(0.8), Inches(2.6), Inches(8.0), Inches(1.6))
    tbl = tbl_shape.table
    tbl.cell(0, 0).text = "Thiết bị" if lang == "vi" else "Equipment"
    tbl.cell(0, 1).text = "Tỷ lệ phế phẩm" if lang == "vi" else "Scrap rate"
    tbl.cell(1, 0).text = "CNC-04"
    tbl.cell(1, 1).text = "1.65%"

    s1.notes_slide.notes_text_frame.text = (
        "Ghi chú diễn giả cho máy CNC-04." if lang == "vi" else "Speaker notes for CNC-04."
    )

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_detect_language_heuristic() -> None:
    assert detect_language_heuristic("Báo cáo sản xuất dây chuyền đóng gói tháng 11") == "vi"
    assert detect_language_heuristic("Production efficiency report for line 2") == "en"
    assert detect_language_heuristic("生产线效率报告和设备维护计划") == "zh"
    assert detect_language_heuristic("生産ラインの稼働率レポートです") == "ja"
    assert detect_language_heuristic("생산 라인 효율 보고서입니다") == "ko"


def test_translate_vi_to_en_glossary_overflow_cache_and_zip(tmp_path: Path) -> None:
    pptx_vi = _create_sample_pptx("vi")
    api_calls = {"count": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        api_calls["count"] += 1
        body = json.loads(request.content.decode("utf-8"))
        user_msg = body["messages"][1]["content"]
        # Parse payload JSON sau dòng "Các đoạn cần dịch"
        marker = "Các đoạn cần dịch (JSON id -> text):\n"
        items = json.loads(user_msg.split(marker, 1)[1])
        translated = {}
        for k, v in items.items():
            if "CNC-04" in v and "84.2%" in v:
                # Cố tình tạo bản dịch dài > 1.4x để kích cảnh báo tràn & co cỡ chữ
                translated[k] = (
                    "Comprehensive Industrial Scrap Report for CNC-04 reaching 84.2% OEE with 19.5h "
                    "unplanned downtime across shifts requiring immediate maintenance inspection"
                )
            elif "Thiết bị" in v:
                translated[k] = "Equipment"
            elif "Tỷ lệ phế phẩm" in v:
                translated[k] = "Scrap Ratio"
            elif "Ghi chú ngắn" in v:
                translated[k] = "Short translated technical note for operators"
            elif "Ghi chú diễn giả" in v:
                translated[k] = "Speaker notes for CNC-04 maintenance review."
            else:
                translated[k] = v
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": json.dumps({"translations": translated}, ensure_ascii=False)}}],
                "usage": {"prompt_tokens": 90, "completion_tokens": 70, "total_tokens": 160},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-mock-tr",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )
    cache_dir = tmp_path / "tr_cache"

    res1 = asyncio.run(
        translate_pptx_deck(
            pptx_bytes=pptx_vi,
            filename="bao_cao.pptx",
            client=client,
            model="qwen3.8-flash",
            source_lang="auto",
            target_lang="en",
            selected_slide_indices=[1],
            glossary={"phế phẩm": "Scrap"},
            do_not_translate=["CNC-04", "OEE"],
            user_prompt="Giữ ngắn gọn cho kỹ sư vận hành.",
            use_cache=True,
            cache_dir=cache_dir,
        )
    )
    assert res1["ok"] is True
    assert res1["source_lang"] == "vi"
    assert res1["target_lang"] == "en"
    assert res1["api_calls"] == 1
    assert len(res1["overflow_warnings"]) >= 1

    # Kiểm tra PPTX đầu ra: slide 0 không đổi, slide 1 đã dịch & giữ CNC-04, 84.2%, 19.5h, Scrap
    out_prs = Presentation(io.BytesIO(res1["translated_pptx_bytes"]))
    assert "BÌA GIỮ NGUYÊN KHÔNG DỊCH" in out_prs.slides[0].shapes[0].text_frame.text
    s1_text = "\n".join(
        sh.text_frame.text for sh in out_prs.slides[1].shapes if getattr(sh, "has_text_frame", False)
    )
    assert "CNC-04" in s1_text
    assert "84.2%" in s1_text
    assert "19.5h" in s1_text
    assert "Scrap" in s1_text
    assert "Speaker notes for CNC-04" in out_prs.slides[1].notes_slide.notes_text_frame.text

    # Accept / Reject: Reject slide 1 -> khôi phục nguyên bản tiếng Việt
    rejected_bytes = rebuild_translated_pptx_with_decisions(pptx_vi, res1, {1: "reject"})
    rej_prs = Presentation(io.BytesIO(rejected_bytes))
    assert "Báo cáo phế phẩm máy CNC-04" in rej_prs.slides[1].shapes[0].text_frame.text

    # Xuất ZIP thuần RAM kèm mã ngôn ngữ đích & kiểm 0 file .pptx trên đĩa
    zip_bytes, inner_name = export_translated_zip_bytes(
        res1["translated_pptx_bytes"],
        base_stem="bao_cao",
        target_lang="en",
        manifest={"mode": "translate_pptx", "target_lang": "en"},
    )
    assert inner_name == "bao_cao_en.pptx"
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        assert inner_name in zf.namelist()
        assert "manifest.json" in zf.namelist()
        assert len(Presentation(io.BytesIO(zf.read(inner_name))).slides) == 2
    assert list(tmp_path.rglob("*.pptx")) == []

    # Lần 2 chạy cùng tham số -> CACHE HIT 100%, 0 gọi API mới!
    res2 = asyncio.run(
        translate_pptx_deck(
            pptx_bytes=pptx_vi,
            filename="bao_cao.pptx",
            client=client,
            model="qwen3.8-flash",
            source_lang="auto",
            target_lang="en",
            selected_slide_indices=[1],
            glossary={"phế phẩm": "Scrap"},
            do_not_translate=["CNC-04", "OEE"],
            user_prompt="Giữ ngắn gọn cho kỹ sư vận hành.",
            use_cache=True,
            cache_dir=cache_dir,
        )
    )
    assert res2["api_calls"] == 0
    assert res2["cache_hits"] >= 4
    assert api_calls["count"] == 1


def test_translate_en_to_vi_preserves_codes_and_numbers(tmp_path: Path) -> None:
    pptx_en = _create_sample_pptx("en")

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        marker = "Các đoạn cần dịch (JSON id -> text):\n"
        items = json.loads(body["messages"][1]["content"].split(marker, 1)[1])
        translated = {
            k: v.replace("Scrap report", "Báo cáo phế phẩm").replace("Equipment", "Thiết bị").replace("Scrap rate", "Tỷ lệ phế phẩm")
            for k, v in items.items()
        }
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [{"message": {"content": json.dumps({"translations": translated}, ensure_ascii=False)}}],
                "usage": {"prompt_tokens": 60, "completion_tokens": 50, "total_tokens": 110},
            },
        )

    client = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-mock-tr-vi",
        transport=httpx.MockTransport(handler),
        backoff_base=0.0,
    )
    res = asyncio.run(
        translate_pptx_deck(
            pptx_bytes=pptx_en,
            filename="report_en.pptx",
            client=client,
            model="qwen3.8-flash",
            source_lang="en",
            target_lang="vi",
            selected_slide_indices=[1],
            do_not_translate=["CNC-04", "OEE"],
            use_cache=False,
            cache_dir=tmp_path / "cache",
        )
    )
    assert res["source_lang"] == "en"
    assert res["target_lang"] == "vi"
    out_prs = Presentation(io.BytesIO(res["translated_pptx_bytes"]))
    assert "COVER UNTOUCHED SLIDE" in out_prs.slides[0].shapes[0].text_frame.text
    s1_title = out_prs.slides[1].shapes[0].text_frame.text
    assert "Báo cáo phế phẩm" in s1_title and "CNC-04" in s1_title and "84.2%" in s1_title
