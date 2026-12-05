"""Unit tests for src/utils/executables.py (BOT-018 / DEC-037)."""

from pathlib import Path
import stat

import pytest

from src.utils.config_loader import Config, load_config
from src.utils.executables import (
    ExecutableNotFoundError,
    TOOLS,
    resolve_executable,
)


def _make_fake_binary(directory: Path, name: str, *, executable: bool = True) -> Path:
    binary = directory / name
    binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    mode = 0o755 if executable else 0o644
    binary.chmod(mode)
    return binary


def test_configured_absolute_executable_path_is_returned(tmp_path):
    fake_ffmpeg = _make_fake_binary(tmp_path, "custom-ffmpeg", executable=True)
    cfg = Config({"tools": {"ffmpeg_bin": str(fake_ffmpeg)}})

    assert resolve_executable("ffmpeg", config=cfg) == str(fake_ffmpeg)


def test_configured_path_expands_tilde(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_ffmpeg = _make_fake_binary(bin_dir, "ffmpeg", executable=True)
    cfg = Config({"tools": {"ffmpeg_bin": "~/bin/ffmpeg"}})

    assert resolve_executable("ffmpeg", config=cfg) == str(fake_ffmpeg)


def test_configured_bare_command_name_uses_path_lookup(tmp_path, monkeypatch):
    fake_bin = _make_fake_binary(tmp_path, "my-ffprobe", executable=True)
    monkeypatch.setenv("PATH", str(tmp_path))
    cfg = Config({"tools": {"ffprobe_bin": "my-ffprobe"}})

    assert resolve_executable("ffprobe", config=cfg) == str(fake_bin)


def test_unconfigured_falls_back_to_path_lookup(tmp_path, monkeypatch):
    fake_ffmpeg = _make_fake_binary(tmp_path, "ffmpeg", executable=True)
    monkeypatch.setenv("PATH", str(tmp_path))
    cfg = Config({})

    assert resolve_executable("ffmpeg", config=cfg) == str(fake_ffmpeg)


@pytest.mark.parametrize("empty_value", ["", "   ", None])
def test_empty_config_value_treated_as_unconfigured(tmp_path, monkeypatch, empty_value):
    fake_ffmpeg = _make_fake_binary(tmp_path, "ffmpeg", executable=True)
    monkeypatch.setenv("PATH", str(tmp_path))
    cfg = Config({"tools": {"ffmpeg_bin": empty_value}})

    assert resolve_executable("ffmpeg", config=cfg) == str(fake_ffmpeg)


@pytest.mark.parametrize("tool_name", sorted(TOOLS))
def test_missing_binary_raises_error_with_config_key_env_and_hint(monkeypatch, tool_name):
    monkeypatch.setattr("src.utils.executables.shutil.which", lambda _cmd: None)
    cfg = Config({})
    spec = TOOLS[tool_name]

    with pytest.raises(ExecutableNotFoundError) as exc_info:
        resolve_executable(tool_name, config=cfg)

    err = exc_info.value
    assert isinstance(err, FileNotFoundError)
    assert err.name == tool_name
    assert err.config_key == spec.config_key
    assert err.env_var == spec.env_var
    assert err.install_hint == spec.install_hint

    message = str(err)
    assert spec.config_key in message
    assert spec.env_var in message
    assert spec.install_hint in message


def test_configured_missing_path_does_not_fall_back_to_path(tmp_path, monkeypatch):
    # Put a valid ffmpeg on PATH to verify we never silently fall back to it.
    _make_fake_binary(tmp_path, "ffmpeg", executable=True)
    monkeypatch.setenv("PATH", str(tmp_path))

    missing = tmp_path / "does-not-exist" / "ffmpeg"
    cfg = Config({"tools": {"ffmpeg_bin": str(missing)}})

    with pytest.raises(ExecutableNotFoundError) as exc_info:
        resolve_executable("ffmpeg", config=cfg)

    message = str(exc_info.value)
    assert "tools.ffmpeg_bin" in message
    assert "FFMPEG_BIN" in message
    assert TOOLS["ffmpeg"].install_hint in message


def test_configured_non_executable_file_does_not_fall_back_to_path(tmp_path, monkeypatch):
    path_dir = tmp_path / "path_bin"
    path_dir.mkdir()
    _make_fake_binary(path_dir, "ffmpeg", executable=True)
    monkeypatch.setenv("PATH", str(path_dir))

    non_exec = _make_fake_binary(tmp_path, "not-exec-ffmpeg", executable=False)
    # Sanity check that the file exists and has no execute bit set.
    assert non_exec.is_file()
    assert not (non_exec.stat().st_mode & stat.S_IXUSR)

    cfg = Config({"tools": {"ffmpeg_bin": str(non_exec)}})

    with pytest.raises(ExecutableNotFoundError) as exc_info:
        resolve_executable("ffmpeg", config=cfg)

    assert "tools.ffmpeg_bin" in str(exc_info.value)


def test_configured_directory_is_rejected_without_path_fallback(tmp_path, monkeypatch):
    _make_fake_binary(tmp_path, "ffmpeg", executable=True)
    monkeypatch.setenv("PATH", str(tmp_path))

    subdir = tmp_path / "not-a-file"
    subdir.mkdir()
    cfg = Config({"tools": {"ffmpeg_bin": str(subdir)}})

    with pytest.raises(ExecutableNotFoundError):
        resolve_executable("ffmpeg", config=cfg)


def test_configured_missing_bare_command_does_not_fall_back_to_default_name(tmp_path, monkeypatch):
    _make_fake_binary(tmp_path, "ffmpeg", executable=True)
    monkeypatch.setenv("PATH", str(tmp_path))

    cfg = Config({"tools": {"ffmpeg_bin": "nonexistent-custom-ffmpeg"}})

    with pytest.raises(ExecutableNotFoundError) as exc_info:
        resolve_executable("ffmpeg", config=cfg)

    assert "tools.ffmpeg_bin" in str(exc_info.value)


def test_unknown_tool_raises_value_error():
    with pytest.raises(ValueError, match="Unknown executable"):
        resolve_executable("unknown_tool", config=Config({}))


def test_real_config_yaml_defaults_and_env_overrides(monkeypatch):
    for var in ("FFMPEG_BIN", "FFPROBE_BIN", "NODE_BIN", "NPX_BIN", "MFLUX_BIN", "ASSET_ROOT", "OUTPUT_ROOT"):
        monkeypatch.delenv(var, raising=False)

    data = load_config()
    cfg = Config(data)
    assert cfg.get("tools.ffmpeg_bin") == ""
    assert cfg.get("tools.ffprobe_bin") == ""
    assert cfg.get("tools.node_bin") == ""
    assert cfg.get("tools.npx_bin") == ""
    assert cfg.get("tools.mflux_bin") == ""
    assert cfg.get("paths.asset_root") == "data/raw"
    assert cfg.get("paths.output_root") == "data/output"

    monkeypatch.setenv("FFMPEG_BIN", "/opt/homebrew/bin/ffmpeg")
    monkeypatch.setenv("ASSET_ROOT", "/Volumes/Shared/assets")
    monkeypatch.setenv("OUTPUT_ROOT", "/tmp/renders")

    overridden = Config(load_config())
    assert overridden.get("tools.ffmpeg_bin") == "/opt/homebrew/bin/ffmpeg"
    assert overridden.get("paths.asset_root") == "/Volumes/Shared/assets"
    assert overridden.get("paths.output_root") == "/tmp/renders"
