"""Tests SPEC 16: Style Reference từ ảnh mẫu (Pillow + Vision image_url + fallback) và PPTX mẫu, cache theme, theme.json & áp vào deck."""

from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path

import httpx
from PIL import Image, ImageDraw
from pptx import Presentation

from app.ai_client import OpenAICompatibleClient
from app.design_system import export_theme_json, import_theme_json, list_all_themes, save_custom_theme
from app.pptx_export import export_pptx_bytes
from app.style_reference import (
    analyze_style_reference,
    extract_palette_from_images,
    extract_theme_from_pptx_bytes,
)
from app.templates import THEME_PRESETS, build_demo_slide_plan


def _make_style_image(bg: tuple[int, int, int], accent: tuple[int, int, int]) -> bytes:
    im = Image.new("RGB", (320, 180), bg)
    draw = ImageDraw.Draw(im)
    draw.rectangle([0, 0, 320, 14], fill=accent)
    draw.rectangle([24, 42, 110, 145], fill=accent)
    draw.rectangle([130, 42, 296, 145], fill=(min(255, bg[0] + 18), min(255, bg[1] + 18), min(255, bg[2] + 18)))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_extract_palette_from_synthetic_dark_and_light_images() -> None:
    dark_img = _make_style_image((20, 28, 38), (232, 106, 23))
    pal_dark = extract_palette_from_images([dark_img])
    assert pal_dark["is_light"] is False
    # Kiểm màu nền tối và màu nhấn cam bão hòa
    assert pal_dark["bg_color"].startswith("#")
    r_bg = int(pal_dark["bg_color"][1:3], 16)
    assert r_bg < 40
    r_acc = int(pal_dark["accent_color"][1:3], 16)
    assert r_acc > 180

    light_img = _make_style_image((240, 244, 248), (18, 120, 210))
    pal_light = extract_palette_from_images([light_img])
    assert pal_light["is_light"] is True


def test_extract_theme_from_pptx_and_apply_to_output_deck() -> None:
    demo = build_demo_slide_plan(template_id="production", slide_count=3, theme="presentation-dark")
    ref_pptx = export_pptx_bytes(demo)

    dark_pres = THEME_PRESETS["presentation-dark"]
    extracted = extract_theme_from_pptx_bytes(ref_pptx, filename="mau_nha_may.pptx")
    assert extracted["bg_color"] == dark_pres["bg_color"]
    assert extracted["accent_color"] == dark_pres["accent_color"]
    assert extracted["is_light"] is False

    # Xuất deck mới dùng đúng theme đã trích và kiểm màu nền slide trong PPTX đầu ra
    new_deck = build_demo_slide_plan(template_id="quality", slide_count=3, theme=extracted)
    out_pptx = export_pptx_bytes(new_deck)
    prs = Presentation(io.BytesIO(out_pptx))
    assert f"#{prs.slides[0].background.fill.fore_color.rgb}" == dark_pres["bg_color"]


def test_analyze_style_reference_vision_fallback_and_cache(tmp_path: Path) -> None:
    img_bytes = _make_style_image((18, 26, 36), (31, 166, 154))
    seen = {"calls": 0, "saw_image_url": False}

    async def vision_ok_handler(request: httpx.Request) -> httpx.Response:
        seen["calls"] += 1
        body = json.loads(request.content.decode("utf-8"))
        user_content = body["messages"][1]["content"]
        if isinstance(user_content, list) and any(p.get("type") == "image_url" for p in user_content):
            seen["saw_image_url"] = True
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "name": "Titan Teal Vision",
                                    "is_light": False,
                                    "bg_color": "#121A24",
                                    "surface_color": "#1A2533",
                                    "accent_color": "#1FA69A",
                                    "text_color": "#E8F2F4",
                                    "font_family": "Inter",
                                    "notes": "Lưới kỹ thuật mật độ cao.",
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 180, "completion_tokens": 75, "total_tokens": 255},
            },
        )

    client_ok = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-vision-1234",
        transport=httpx.MockTransport(vision_ok_handler),
        backoff_base=0.0,
    )
    cdir = tmp_path / "style_cache"

    res1 = asyncio.run(
        analyze_style_reference(
            files=[("slide_mau.png", img_bytes)],
            similarity="inspired",
            user_prompt="Giữ tông titan lạnh",
            client=client_ok,
            model="qwen3.8-flash",
            use_vision=True,
            use_cache=True,
            cache_dir=cdir,
        )
    )
    assert res1["ok"] is True
    assert res1["vision_used"] is True
    assert seen["saw_image_url"] is True
    assert res1["theme"]["accent_color"] == "#1FA69A"
    assert res1["cache_hit"] is False

    # Lần 2 cùng ảnh -> CACHE HIT, 0 lần gọi Vision API!
    res2 = asyncio.run(
        analyze_style_reference(
            files=[("slide_mau.png", img_bytes)],
            similarity="inspired",
            user_prompt="Giữ tông titan lạnh",
            client=client_ok,
            model="qwen3.8-flash",
            use_vision=True,
            use_cache=True,
            cache_dir=cdir,
        )
    )
    assert res2["cache_hit"] is True
    assert seen["calls"] == 1

    # API từ chối vision (400) -> fallback bảng màu Pillow + thông báo rõ ràng
    async def vision_reject_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"message": "image_url not supported by this model"}})

    client_no_vision = OpenAICompatibleClient(
        base_url="https://mock.local/v1",
        api_key="sk-novision-1234",
        transport=httpx.MockTransport(vision_reject_handler),
        backoff_base=0.0,
    )
    res_fb = asyncio.run(
        analyze_style_reference(
            files=[("slide_mau.png", img_bytes)],
            similarity="colors_only",
            client=client_no_vision,
            model="text-only-model",
            use_vision=True,
            use_cache=False,
        )
    )
    assert res_fb["vision_used"] is False
    assert "không nhận ảnh" in res_fb["vision_notice"].lower()
    assert res_fb["theme"]["similarity"] == "colors_only"

    # theme.json round-trip & lưu thư viện custom theme
    t_json = export_theme_json(res1["theme"])
    reloaded = import_theme_json(t_json)
    assert reloaded["accent_color"] == "#1FA69A"
    saved_dir = tmp_path / "custom_themes"
    save_custom_theme(reloaded, storage_dir=saved_dir)
    all_themes = list_all_themes(storage_dir=saved_dir)
    assert any(t.get("custom") and t["accent_color"] == "#1FA69A" for t in all_themes)
