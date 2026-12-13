"""Unit tests for src/utils/paths.py (BOT-018 / DEC-037)."""

from pathlib import Path

import pytest

from src.utils.config_loader import Config
from src.utils.paths import (
    DEFAULT_ASSET_ROOT,
    DEFAULT_OUTPUT_ROOT,
    asset_root,
    ensure_runtime_dirs,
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


def test_ensure_runtime_dirs_creates_output_root_and_storage_local_path(tmp_path):
    out_dir = tmp_path / "custom" / "renders"
    storage_dir = tmp_path / "custom" / "storage"
    cfg = Config({
        "paths": {"output_root": str(out_dir)},
        "storage": {"local_path": str(storage_dir)},
    })

    created = ensure_runtime_dirs(cfg)

    assert created == [out_dir, storage_dir]
    assert out_dir.is_dir()
    assert storage_dir.is_dir()


def test_ensure_runtime_dirs_is_idempotent_and_deduplicates(tmp_path):
    out_dir = tmp_path / "renders"
    cfg = Config({
        "paths": {"output_root": str(out_dir)},
        "storage": {"local_path": str(out_dir)},
    })

    first = ensure_runtime_dirs(cfg)
    second = ensure_runtime_dirs(cfg)

    assert first == [out_dir]
    assert second == [out_dir]
    assert out_dir.is_dir()


def test_ensure_runtime_dirs_never_creates_asset_root(tmp_path):
    assets_dir = tmp_path / "synced-assets"
    out_dir = tmp_path / "renders"
    cfg = Config({
        "paths": {
            "asset_root": str(assets_dir),
            "output_root": str(out_dir),
        },
    })

    created = ensure_runtime_dirs(cfg)

    assert created == [out_dir]
    assert out_dir.is_dir()
    assert not assets_dir.exists()


def test_ensure_runtime_dirs_falls_back_to_legacy_video_output_dir(tmp_path):
    legacy_dir = tmp_path / "legacy" / "output"
    cfg = Config({"video": {"output_dir": str(legacy_dir)}})

    created = ensure_runtime_dirs(cfg)

    assert created == [legacy_dir]
    assert legacy_dir.is_dir()


def test_ensure_runtime_dirs_falls_back_to_default_data_output(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = Config({})

    created = ensure_runtime_dirs(cfg)

    assert created == [DEFAULT_OUTPUT_ROOT]
    assert (tmp_path / "data" / "output").is_dir()
    assert not (tmp_path / "data" / "raw").exists()


def test_main_startup_calls_ensure_runtime_dirs_for_normal_and_render_local(
    tmp_path, monkeypatch
):
    import main

    cfg = Config({
        "llm": {"provider": "gemini"},
        "instagram": {"api_version": "v22.0"},
        "paths": {"output_root": str(tmp_path / "out")},
    })
    calls: list[Config] = []

    monkeypatch.setattr(main, "get_config_instance", lambda: cfg)
    monkeypatch.setattr(main, "ensure_runtime_dirs", lambda c: calls.append(c) or [])

    # --version must not call ensure_runtime_dirs
    with pytest.raises(SystemExit) as exc_info:
        main.main(["--version"])
    assert exc_info.value.code == 0
    assert calls == []

    # Argument errors must not call ensure_runtime_dirs
    with pytest.raises(SystemExit) as exc_info:
        main.main(["--count", "1"])
    assert exc_info.value.code == 2
    assert calls == []

    # --render-local calls ensure_runtime_dirs before run_render_local
    order: list[str] = []

    def _record_ensure(c: Config) -> list[Path]:
        order.append("ensure")
        calls.append(c)
        return []

    def _fake_run_render_local(**kwargs) -> int:
        order.append("render_local")
        return 0

    monkeypatch.setattr(main, "ensure_runtime_dirs", _record_ensure)
    monkeypatch.setattr("src.rendering.local_runner.run_render_local", _fake_run_render_local)
    with pytest.raises(SystemExit) as exc_info:
        main.main(["--render-local", "--count", "1"])
    assert exc_info.value.code == 0
    assert order == ["ensure", "render_local"]
    assert calls == [cfg]

    # Normal path (--analytics) calls ensure_runtime_dirs before work
    order.clear()
    calls.clear()

    async def _fake_show_analytics(days: int) -> None:
        order.append("analytics")

    monkeypatch.setattr(main, "show_analytics", _fake_show_analytics)
    main.main(["--analytics"])
    assert order == ["ensure", "analytics"]
    assert calls == [cfg]


def test_main_startup_exits_1_when_ensure_runtime_dirs_raises_oserror(monkeypatch):
    import main

    cfg = Config({"llm": {"provider": "gemini"}, "instagram": {"api_version": "v22.0"}})
    monkeypatch.setattr(main, "get_config_instance", lambda: cfg)

    def _boom(c: Config) -> list[Path]:
        raise PermissionError("read-only filesystem")

    monkeypatch.setattr(main, "ensure_runtime_dirs", _boom)

    with pytest.raises(SystemExit) as exc_info:
        main.main(["--analytics"])
    assert exc_info.value.code == 1

    with pytest.raises(SystemExit) as exc_info:
        main.main(["--render-local", "--count", "1"])
    assert exc_info.value.code == 1
