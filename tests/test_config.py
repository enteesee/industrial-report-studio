"""Tests bảo mật cấu hình cục bộ: mask key, chmod 600, không lộ secret, lưu setting mặc định."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from app.config import load_config, mask_api_key, save_config, scrub_secret


def test_mask_and_scrub_secret() -> None:
    secret = "sk-test-industrial-9876543210"
    assert mask_api_key(secret) == "••••••••3210"
    assert mask_api_key("abcd") == "••••"
    assert mask_api_key("") == ""

    leaked = f"Authorization failed for {secret} at region sg"
    cleaned = scrub_secret(leaked, secret)
    assert secret not in cleaned
    assert "[REDACTED_API_KEY]" in cleaned


def test_save_and_load_config_mask_permissions_and_defaults(tmp_path: Path, monkeypatch) -> None:
    cfg_path = tmp_path / "irs_cfg" / "config.json"
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_path))
    monkeypatch.delenv("IRS_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)

    secret = "sk-qwen-secret-value-7788"
    saved = save_config(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key=secret,
        model="qwen3.8-flash",
        temperature=0.2,
        max_tokens=4096,
        optimization_mode="economy",
        ui_theme="light",
        budget={"total_budget_tokens": 25000},
        default_report_settings={"export_format": "zip", "slide_size": "a4_landscape"},
    )
    assert cfg_path.exists()
    if os.name != "nt":
        mode = stat.S_IMODE(cfg_path.stat().st_mode)
        assert mode == 0o600

    public = saved.to_public_dict()
    assert public["has_api_key"] is True
    assert public["api_key_masked"] == "••••••••7788"
    assert public["optimization_mode"] == "economy"
    assert public["ui_theme"] == "light"
    assert public["default_report_settings"]["export_format"] == "zip"
    assert secret not in str(public)

    # Lưu lại không truyền key mới (hoặc truyền mask) phải giữ nguyên key cũ
    resaved = save_config(api_key="••••••••7788", model="qwen-plus")
    assert resaved.api_key == secret
    assert resaved.model == "qwen-plus"
    assert resaved.ui_theme == "light"

    cleared = save_config(clear_api_key=True)
    assert cleared.to_public_dict()["has_api_key"] is False
    assert load_config(cfg_path).api_key == ""


def test_context_window_and_reasoning_effort_defaults_and_persistence(tmp_path: Path, monkeypatch) -> None:
    cfg_path = tmp_path / "irs_ctx_cfg" / "config.json"
    monkeypatch.setenv("IRS_CONFIG_PATH", str(cfg_path))
    monkeypatch.delenv("IRS_CONTEXT_WINDOW", raising=False)
    monkeypatch.delenv("IRS_REASONING_EFFORT", raising=False)

    # Mặc định: context_window=250000, reasoning_effort="medium"
    default_cfg = load_config(cfg_path)
    assert default_cfg.context_window == 250000
    assert default_cfg.reasoning_effort == "medium"
    pub_default = default_cfg.to_public_dict()
    assert pub_default["context_window"] == 250000
    assert pub_default["reasoning_effort"] == "medium"

    # Lưu giá trị tùy chỉnh và đọc lại
    saved = save_config(context_window=128000, reasoning_effort="high", config_path=cfg_path)
    assert saved.context_window == 128000
    assert saved.reasoning_effort == "high"
    reloaded = load_config(cfg_path)
    assert reloaded.context_window == 128000
    assert reloaded.reasoning_effort == "high"
    assert reloaded.to_public_dict()["context_window"] == 128000
    assert reloaded.to_public_dict()["reasoning_effort"] == "high"

    # Lưu lại không truyền 2 trường này -> giữ nguyên; truyền giá trị không hợp lệ -> giữ hợp lệ/clamp
    kept = save_config(model="qwen-plus", reasoning_effort="invalid-level", config_path=cfg_path)
    assert kept.context_window == 128000
    assert kept.reasoning_effort == "high"

    clamped = save_config(context_window=100, reasoning_effort="low", config_path=cfg_path)
    assert clamped.context_window == 4096
    assert clamped.reasoning_effort == "low"
