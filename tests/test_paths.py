"""Unit tests for src/utils/paths.py (BOT-018 / DEC-037)."""

from pathlib import Path

import pytest

from src.utils.config_loader import Config
from src.utils.paths import (
    DEFAULT_ASSET_ROOT,
    DEFAULT_OUTPUT_ROOT,
    asset_root,
    output_root,
)


def test_asset_root_defaults_when_unset_or_empty():
    assert asset_root(Config({})) == DEFAULT_ASSET_ROOT
    assert asset_root(Config({"paths": {"asset_root": ""}})) == DEFAULT_ASSET_ROOT
    assert asset_root(Config({"paths": {"asset_root": "   "}})) == DEFAULT_ASSET_ROOT
    assert asset_root(Config({"paths": {"asset_root": None}})) == DEFAULT_ASSET_ROOT


def test_asset_root_uses_configured_value_without_creating_directory(tmp_path):
    target = tmp_path / "synced-assets"
    cfg = Config({"paths": {"asset_root": str(target)}})

    result = asset_root(cfg)
    assert result == target
    assert not target.exists()


def test_asset_root_expands_tilde(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = Config({"paths": {"asset_root": "~/SharedAssets/shitpost-bot"}})

    assert asset_root(cfg) == tmp_path / "SharedAssets" / "shitpost-bot"


def test_output_root_defaults_when_unset_or_empty():
    assert output_root(Config({})) == DEFAULT_OUTPUT_ROOT
    assert output_root(Config({"paths": {"output_root": ""}})) == DEFAULT_OUTPUT_ROOT
    assert output_root(Config({"paths": {"output_root": ""}, "video": {"output_dir": ""}})) == DEFAULT_OUTPUT_ROOT


def test_output_root_falls_back_to_legacy_video_output_dir():
    cfg = Config({"paths": {"output_root": ""}, "video": {"output_dir": "legacy/output"}})
    assert output_root(cfg) == Path("legacy/output")

    cfg_no_paths = Config({"video": {"output_dir": "legacy/output"}})
    assert output_root(cfg_no_paths) == Path("legacy/output")


def test_output_root_prefers_paths_output_root_over_legacy():
    cfg = Config({
        "paths": {"output_root": "custom/renders"},
        "video": {"output_dir": "legacy/output"},
    })
    assert output_root(cfg) == Path("custom/renders")


def test_output_root_expands_tilde_and_does_not_create_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = Config({"paths": {"output_root": "~/renders/output"}})

    result = output_root(cfg)
    assert result == tmp_path / "renders" / "output"
    assert not result.exists()
