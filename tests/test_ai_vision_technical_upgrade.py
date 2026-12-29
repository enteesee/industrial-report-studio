"""Kiểm định toàn diện nâng cấp AI Vision / bài báo kỹ thuật / code & Qwen 3.8 Flash."""

from __future__ import annotations

import asyncio
import io
import json
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from pptx import Presentation

from app.brief import extract_brief, verify_deck_brief
from app.fonts import WINDOWS_SAFE_FONTS
from app.graphics import compile_scene, render_scene_png_bytes
from app.live_stream import SlideStreamExtractor
from app.pipeline import normalize_slide, normalize_slide_plan, run_pipeline
from app.pptx_export import export_pptx_bytes, export_pptx_to_zip_bytes, export_report_to_disk
from app.settings import ReportSettings
from app.skills_loader import list_skills
from app.templates import resolve_theme
from app.weak_model import detect_domain, score_slide


def _sample_ai_vision_deck(theme_id: str = "editorial-executive") -> dict[str, Any]:
    raw = {
        "title": "EdgeDet-V3 Technical Report",
        "subtitle": "PCB Defect Detection on Jetson Orin",
        "theme": theme_id,
        "slides": [
            {
                "layout": "cover",
                "title": "EdgeDet-V3: Tăng +4,8 đ% mAP@0.5 và giảm 38% trễ trên Jetson Orin",
                "conclusion": "BiFPN-Lite + INT8 QAT vượt YOLOv8n trên tập 12.400 ảnh kiểm tra PCB.",
                "bullets": ["mAP@0.5: 94,2%", "Latency: 4,1 ms", "INT8 QAT: −0,3 đ%", "243 FPS"],
                "source": "Nguồn: EdgeDet-V3 Paper · 2026",
                "icon_id": "brain",
            },
            {
                "layout": "graphic",
                "title": "Pipeline 3 tầng EdgeDet-V3: RepGhost + BiFPN-Lite + INT8 TensorRT",
                "conclusion": "Gộp Conv-BN giảm 31% băng thông bộ nhớ, giữ ổn định vật thể nhỏ <16 px.",
                "graphic_spec": {
                    "kind": "ai_architecture",
                    "layers": [
                        {
                            "name": "Input & Preproc",
                            "nodes": [
                                {"id": "CAM", "code": "IN-01", "label": "Camera 5MP ROI", "sub": "640×640 RGB", "icon": "camera"},
                                {"id": "PRE", "code": "PRE-02", "label": "CUDA Letterbox", "sub": "0,28 ms GPU", "icon": "cpu"},
                            ],
                        },
                        {
                            "name": "Backbone + Neck",
                            "nodes": [
                                {"id": "BB", "code": "RG-03", "label": "RepGhost-S", "sub": "C3/C4/C5 fused", "icon": "brain"},
                                {"id": "FPN", "code": "FPN-04", "label": "BiFPN-Lite", "sub": "P3..P5 weighted", "icon": "network"},
                            ],
                        },
                        {
                            "name": "Head & TensorRT",
                            "nodes": [
                                {"id": "HD", "code": "DEC-05", "label": "Decoupled Head", "sub": "Cls + DFL Box", "icon": "lens"},
                                {"id": "TRT", "code": "TRT-06", "label": "Batched NMS", "sub": "INT8 · 4,1 ms", "icon": "bolt"},
                            ],
                        },
                    ],
                    "edges": [
                        {"from": "CAM", "to": "PRE", "label": "raw frame", "flow": "data"},
                        {"from": "PRE", "to": "BB", "label": "FP16 tensor", "flow": "data"},
                        {"from": "BB", "to": "FPN", "label": "C3..C5", "flow": "data"},
                        {"from": "FPN", "to": "HD", "label": "P3..P5", "flow": "signal"},
                        {"from": "HD", "to": "TRT", "label": "anchor-free", "flow": "control"},
                    ],
                },
                "source": "Nguồn: Sơ đồ kiến trúc EdgeDet-V3",
            },
            {
                "layout": "chart",
                "title": "EdgeDet-V3 dẫn đầu mAP@0.5 (94,2%) vượt 4 mô hình SOTA cùng cỡ",
                "conclusion": "Ở ngưỡng độ trễ < 5 ms, EdgeDet-V3 vượt YOLOv8n +4,8 đ% [Nguồn: benchmark.csv].",
                "chart": {
                    "type": "column",
                    "title": "mAP@0.5 (%) trên tập PCB-12K",
                    "unit": "%",
                    "categories": ["YOLOv8n", "YOLOv10n", "PP-YOLOE-s", "RT-DETR-R18", "EdgeDet-V3"],
                    "series": [{"name": "mAP@0.5", "values": [89.4, 90.6, 91.5, 92.3, 94.2]}],
                    "highlight_indices": [4],
                    "target_value": 92.0,
                    "target_label": "Ngưỡng 92%",
                    "annotation": "+4,8 đ% vs YOLOv8n · 4,1 ms",
                },
                "bullets": [
                    "Đạt 94,2% mAP@0.5 tại 4,1 ms trên Jetson Orin Nano.",
                    "Cải thiện mạnh nhất ở lớp cầu chì hàn (+7,1 đ% AP).",
                ],
                "source": "Nguồn: benchmark.csv · N=1.800 ảnh",
            },
            {
                "layout": "table",
                "title": "Nghiên cứu lược bỏ: BiFPN-Lite + QAT INT8 đóng góp +4,8 đ% mAP",
                "conclusion": "INT8 QAT chỉ sụt 0,3 đ% mAP nhưng tăng tốc 1,62× trên Orin [Nguồn: ablation.csv].",
                "table": {
                    "headers": ["Cấu hình", "Params (M)", "Latency (ms)", "mAP@0.5 (%)", "Δ mAP"],
                    "rows": [
                        ["Baseline (CSP + PAN)", "3,2", "6,6", "89,4", "—"],
                        ["+ RepGhost + BiFPN-Lite", "2,6", "5,1", "93,0", "+3,6"],
                        ["+ Focal-EIoU + QAT INT8", "2,6", "4,1", "94,2", "+4,8"],
                    ],
                    "highlight_rows": [2],
                    "highlight_tone": "positive",
                },
                "bullets": ["Đo trung bình 1.000 lần infer sau warm-up."],
                "source": "Nguồn: ablation.csv",
            },
            {
                "layout": "code",
                "title": "Hợp nhất Conv-BN và lượng tử hóa INT8 QAT trong 8 dòng PyTorch",
                "conclusion": "Gộp Conv-BN trước prepare_qat loại bỏ 18 node ONNX dư [Nguồn: fuse_qat.py].",
                "code_block": {
                    "filename": "edgedet/quant/fuse_qat.py",
                    "language": "python",
                    "highlight_lines": [3, 4, 7],
                    "code": (
                        "def fuse_qat(model, loader):\n"
                        "    model.eval()\n"
                        "    model.fuse_reparam()\n"
                        "    model.qconfig = get_default_qat_qconfig('tensorrt')\n"
                        "    prepare_qat(model, inplace=True)\n"
                        "    for x, _ in loader:\n"
                        "        model(x.cuda())\n"
                        "    return convert(model)"
                    ),
                },
                "bullets": [
                    "Dòng 3: hợp nhất Conv+BN trước lượng tử hóa.",
                    "Dòng 4: dùng scale đối xứng tương thích TensorRT.",
                ],
                "source": "Nguồn: edgedet/quant/fuse_qat.py",
            },
            {
                "layout": "image-caption",
                "title": "Phân tích lỗi định tính: bắt đúng 99,3% cầu chì hàn, còn 2,4% FP",
                "conclusion": "Vết lóa trên tụ SMD gây FP; lỗ rỗng 10 px bị sót ở góc nghiêng 15° [Nguồn: val_err.md].",
                "image_caption": "ROI 640×640 · Đèn vòng 45° · conf ≥ 0,35",
                "vision_boxes": [
                    {"x": 14, "y": 22, "w": 26, "h": 24, "label": "TP · Bridge 0.94", "kind": "TP"},
                    {"x": 52, "y": 26, "w": 24, "h": 22, "label": "FP · Glare 0.41", "kind": "FP"},
                    {"x": 34, "y": 62, "w": 22, "h": 20, "label": "FN · Micro-void", "kind": "FN"},
                ],
                "callouts": [
                    {"num": 1, "x": 27, "y": 30, "part": "TP · Cầu chì hàn", "spec": "Conf 0,94", "status": "ĐẠT", "rag": "green"},
                    {"num": 2, "x": 64, "y": 35, "part": "FP · Vết lóa tụ", "spec": "Conf 0,41", "status": "CẢNH BÁO", "rag": "red"},
                ],
                "source": "Nguồn: val_err.md",
            },
        ],
    }
    return normalize_slide_plan(raw, default_theme=theme_id)


def test_rewritten_qwen38_skills_ai_vision_and_token_budget() -> None:
    skills = {s.id: s for s in list_skills()}
    for sid in (
        "01-ppt-master-workflow",
        "02-data-analysis",
        "03-industrial-report-writing",
        "04-presentation-design",
        "05-qc-review",
    ):
        sk = skills[sid]
        low = sk.content.lower()
        assert "qwen 3.8 flash" in low, f"{sid} thiếu định hướng Qwen 3.8 Flash"
        assert "ai vision" in low, f"{sid} thiếu hướng dẫn AI Vision"
        assert sk.estimated_tokens <= 3600
        assert sk.warnings == []


def test_normalize_slide_preserves_new_ai_vision_and_code_fields() -> None:
    plan = _sample_ai_vision_deck("editorial-executive")
    slides = plan["slides"]
    # Nested layers[].nodes unpacked cleanly into canonical graphic_spec
    gs = slides[1]["graphic_spec"]
    assert len(gs["layers"]) == 3 and gs["layers"][0]["label"] == "Input & Preproc"
    assert len(gs["nodes"]) == 6 and gs["nodes"][0]["id"] == "CAM"
    # Chart highlight_indices preserved
    assert slides[2]["chart"]["highlight_indices"] == [4]
    # Table highlight_tone preserved
    assert slides[3]["table"]["highlight_tone"] == "positive"
    # Code highlight_lines preserved
    assert slides[4]["code_block"]["highlight_lines"] == [3, 4, 7]
    # Vision boxes preserved
    assert len(slides[5]["vision_boxes"]) == 3
    assert [b["kind"] for b in slides[5]["vision_boxes"]] == ["TP", "FP", "FN"]


def test_scenes_score_high_zero_qc_issues_and_clean_native_pptx_xml() -> None:
    for theme_id in ("editorial-executive", "technical-blueprint"):
        plan = _sample_ai_vision_deck(theme_id)
        theme = resolve_theme(theme_id)
        for idx, s in enumerate(plan["slides"], 1):
            scene = compile_scene(s, theme, number=idx, total=len(plan["slides"]))
            assert scene["qc"]["passed"], (theme_id, idx, scene["qc"])
            assert scene["aesthetic"]["score"] >= 95, (theme_id, idx, scene["aesthetic"])
            png = render_scene_png_bytes(scene, width=960)
            assert png[:8] == b"\x89PNG\r\n\x1a\n"

        # Export via default ZIP (settings=None MUST preserve dark theme!)
        zbytes, inner_name = export_pptx_to_zip_bytes(plan, qa_report_md="# OK")
        assert inner_name.endswith(".pptx")
        with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
            pptx_bytes = zf.read(inner_name)

        prs = Presentation(io.BytesIO(pptx_bytes))
        assert len(prs.slides) == len(plan["slides"])

        # Inspect PPTX XML: zero Office drop shadows (effectRef idx="0"), Windows-only fonts,
        # zero embedded fonts, chart manualLayout present, and dark theme background preserved!
        with zipfile.ZipFile(io.BytesIO(pptx_bytes), "r") as pzf:
            names = pzf.namelist()
            assert not any("/fonts/" in n.lower() or n.lower().endswith((".fntdata", ".ttf", ".otf")) for n in names)

            slide1_xml = pzf.read("ppt/slides/slide1.xml").decode("utf-8")
            expected_bg = theme["bg_color"].lstrip("#").upper()
            assert expected_bg in slide1_xml.upper(), f"Theme {theme_id} bg {expected_bg} bị mất khi export ZIP!"

            # Zero muddy Office 2007 drop shadow references (idx="2") across all slides
            for n in names:
                if n.startswith("ppt/slides/slide") and n.endswith(".xml"):
                    xml_txt = pzf.read(n).decode("utf-8")
                    root = ET.fromstring(xml_txt)
                    for el in root.iter():
                        if el.tag.endswith("}effectRef"):
                            assert el.attrib.get("idx") == "0", f"{n} còn effectRef idx={el.attrib.get('idx')}"
                        if el.tag.endswith("}latin") and "typeface" in el.attrib:
                            tf = el.attrib["typeface"]
                            if not tf.startswith("+"):
                                assert tf in WINDOWS_SAFE_FONTS, f"{n} chứa font ngoài Windows cơ bản: {tf}"

            # Chart has manualLayout + focal bar color points
            chart_xmls = [n for n in names if n.startswith("ppt/charts/chart") and n.endswith(".xml")]
            assert len(chart_xmls) == 1
            c_xml = pzf.read(chart_xmls[0]).decode("utf-8")
            assert "manualLayout" in c_xml
            assert "<c:dPt>" in c_xml or "dPt" in c_xml


def test_default_zip_export_writes_zero_office_or_csv_files_to_disk(tmp_path: Path) -> None:
    cfg = ReportSettings()
    assert cfg.export_format == "zip"
    plan = _sample_ai_vision_deck("technical-blueprint")
    res = export_report_to_disk(tmp_path, plan, settings=cfg)
    assert res["format"] == "zip"
    out_files = list(tmp_path.rglob("*"))
    assert all(p.suffix.lower() not in (".pptx", ".xlsx", ".docx", ".csv") for p in out_files if p.is_file())
    assert any(p.suffix.lower() == ".zip" for p in out_files if p.is_file())


def test_prompt_compliance_ai_vision_brief_and_weak_model() -> None:
    prompt = (
        'Trình bày bài báo AI Vision "EdgeDet-V3" cho nhóm R&D, 6 slide, nền tối blueprint, '
        'bắt buộc có sơ đồ kiến trúc mạng, biểu đồ so sánh SOTA, bảng ablation, đoạn code PyTorch '
        'và phân tích lỗi bounding box TP/FP, không dùng "OEE".'
    )
    brief = extract_brief(prompt, slide_count=6)
    assert brief["audience"] == "nhóm r&d"
    assert brief["theme_hint"] == "technical-blueprint"
    for v in ("diagram", "chart", "table", "code", "image"):
        assert v in brief["requested_visuals"], (v, brief["requested_visuals"])
    assert detect_domain(prompt) == "ai"

    plan = _sample_ai_vision_deck("technical-blueprint")
    check = verify_deck_brief(plan, brief)
    assert check["passed"], check["missing"]

    # Code slide with `code_block` must NOT be falsely penalized as missing code
    code_slide = plan["slides"][4]
    verdict = score_slide(code_slide, brief=brief, deck_slides=plan["slides"], index=4)
    assert not any("không có code" in iss for iss in verdict["issues"])
    assert verdict["score"] >= 85


def test_live_stream_extractor_preserves_rich_mid_stream_layouts() -> None:
    # Mid-stream partial KPI slide
    kpi_partial = (
        '{"slides": [{"layout": "kpi", "title": "EdgeDet-V3 đạt 94,2% mAP", '
        '"kpis": [{"label": "mAP@0.5", "value": "94,2", "unit": "%", "rag": "green"}, {"label": "Độ trễ'
    )
    ex1 = SlideStreamExtractor()
    got1 = ex1.feed(kpi_partial)
    assert got1["slides"] == []
    assert got1["partial"]["draft_slide"]["layout"] == "kpi"
    assert len(got1["partial"]["draft_slide"]["kpis"]) == 1

    # Mid-stream partial code slide
    code_partial = (
        '{"slides": [{"layout": "code", "title": "Hàm fuse_qat", '
        '"code_block": {"filename": "fuse.py", "language": "python", "code": "def fuse(m):\\n    m.eval()'
    )
    ex2 = SlideStreamExtractor()
    got2 = ex2.feed(code_partial)
    assert got2["partial"]["draft_slide"]["layout"] == "code"
    assert "def fuse(m):" in got2["partial"]["draft_slide"]["code_block"]["code"]

    # Mid-stream partial comparison slide
    cmp_partial = (
        '{"slides": [{"layout": "comparison", "title": "So sánh", '
        '"left_title": "YOLOv8n", "left_bullets": ["mAP 89,4%"], "right_title": "EdgeDet-V3'
    )
    ex3 = SlideStreamExtractor()
    got3 = ex3.feed(cmp_partial)
    assert got3["partial"]["draft_slide"]["layout"] == "comparison"
    assert got3["partial"]["draft_slide"]["left_bullets"] == ["mAP 89,4%"]


def test_pipeline_honors_prompt_theme_hint_and_technical_audience() -> None:
    captured_prompts: list[str] = []

    class _FakeClient:
        api_key = ""
        proxy_url = ""
        extra_headers: dict[str, str] = {}
        reasoning_effort = ""

        async def chat_completion(self, *, messages, model, **kwargs):
            from app.ai_client import ChatResult
            user_msg = messages[-1]["content"]
            captured_prompts.append(user_msg)
            if kwargs.get("response_format"):
                deck = _sample_ai_vision_deck("technical-blueprint")
                return ChatResult(
                    content=json.dumps(deck, ensure_ascii=False),
                    model=model,
                    usage={"prompt_tokens": 100, "completion_tokens": 200, "total_tokens": 300},
                    latency_ms=10,
                )
            return ChatResult(
                content="**THESIS**: EdgeDet-V3 đạt 94,2% mAP@0.5 ở 4,1 ms.",
                model=model,
                usage={"prompt_tokens": 50, "completion_tokens": 50, "total_tokens": 100},
                latency_ms=5,
            )

    res = asyncio.run(
        run_pipeline(
            client=_FakeClient(),  # type: ignore[arg-type]
            model="qwen-3.8-flash",
            optimization_mode="economy",
            template_id="production",  # stale UI default must NOT override AI Vision prompt!
            title="Báo cáo hiệu suất vận hành Xưởng A",  # stale default title
            objective="Tổng hợp OEE, phân tích nguyên nhân dừng máy và đề xuất kế hoạch cải tiến dây chuyền",
            audience="Ban Giám đốc & Quản lý vận hành",
            user_prompt="Trình bày bài báo AI Vision EdgeDet-V3, 6 slide, phong cách blueprint kỹ thuật, có code và bảng ablation.",
            slide_count=6,
        )
    )
    assert res["ok"] is True
    assert res["slide_plan"]["theme"]["id"] == "technical-blueprint"
    assert any("Kỹ sư kỹ thuật & Nhóm R&D" in p for p in captured_prompts)
    assert all("Xưởng A" not in p for p in captured_prompts)
