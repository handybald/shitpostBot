"""Unit tests for validate_deployment.py (BOT-031)."""

from __future__ import annotations

import builtins
from pathlib import Path

import pytest

import validate_deployment
from src.utils.config_loader import Config
from src.utils.executables import ExecutableNotFoundError


def test_check_binaries_passes_when_ffmpeg_and_ffprobe_resolve(monkeypatch, capsys):
    seen: list[str] = []

    def _fake_resolve(name: str, config=None) -> str:
        seen.append(name)
        return f"/opt/homebrew/bin/{name}"

    monkeypatch.setattr("src.utils.executables.resolve_executable", _fake_resolve)

    assert validate_deployment.check_binaries() is True
    assert seen == ["ffmpeg", "ffprobe"]
    out = capsys.readouterr().out
    assert "/opt/homebrew/bin/ffmpeg" in out
    assert "/opt/homebrew/bin/ffprobe" in out


def test_check_binaries_fails_when_ffprobe_missing(monkeypatch, capsys):
    def _fake_resolve(name: str, config=None) -> str:
        if name == "ffprobe":
            raise ExecutableNotFoundError(
                "ffprobe executable not found. Set tools.ffprobe_bin in config/config.yaml "
                "(or env FFPROBE_BIN) to its path, or install it: brew install ffmpeg (ffprobe ships with ffmpeg)",
                name="ffprobe",
                config_key="tools.ffprobe_bin",
                env_var="FFPROBE_BIN",
                install_hint="brew install ffmpeg (ffprobe ships with ffmpeg)",
            )
        return "/opt/homebrew/bin/ffmpeg"

    monkeypatch.setattr("src.utils.executables.resolve_executable", _fake_resolve)

    assert validate_deployment.check_binaries() is False
    out = capsys.readouterr().out
    assert "/opt/homebrew/bin/ffmpeg" in out
    assert "brew install ffmpeg" in out


def test_check_files_succeeds_without_removed_docs_or_database_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "main.py").write_text("# entry\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "config.yaml").write_text("database: {}\n", encoding="utf-8")
    (tmp_path / ".env").write_text("", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("sqlalchemy\n", encoding="utf-8")

    # Ensure removed docs and database/bot.db do not exist
    assert not (tmp_path / "QUICKSTART.md").exists()
    assert not (tmp_path / "DEPLOYMENT_GUIDE.md").exists()
    assert not (tmp_path / "database" / "bot.db").exists()

    assert validate_deployment.check_files() is True


def test_check_python_imports_does_not_require_ffmpeg_package(monkeypatch):
    package_names = [pkg for pkg, _desc in validate_deployment.REQUIRED_PACKAGES]
    assert "ffmpeg" not in package_names

    imported: list[str] = []
    real_import = builtins.__import__

    def _tracking_import(name, globals=None, locals=None, fromlist=(), level=0):
        imported.append(name)
        if name in package_names:
            return object()
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _tracking_import)

    assert validate_deployment.check_python_imports() is True
    assert "ffmpeg" not in imported


def test_check_directories_creates_missing_runtime_dirs_and_reports_status(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    for rel in (
        "src",
        "src/database",
        "src/services",
        "src/processors",
        "src/controllers",
        "src/analytics",
        "src/utils",
        "config",
    ):
        (tmp_path / rel).mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr("src.utils.paths.get_config_instance", lambda: Config({}))

    assert not (tmp_path / "database").exists()
    assert not (tmp_path / "data" / "output").exists()

    assert validate_deployment.check_directories() is True
    assert (tmp_path / "database").is_dir()
    assert (tmp_path / "data" / "output").is_dir()
    assert not (tmp_path / "data" / "raw").exists()

    first_out = capsys.readouterr().out
    assert "created" in first_out

    # Second run reports existing directories
    assert validate_deployment.check_directories() is True
    second_out = capsys.readouterr().out
    assert "created" not in second_out


def test_check_directories_fails_when_source_dir_missing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("src.utils.paths.get_config_instance", lambda: Config({}))

    assert validate_deployment.check_directories() is False


def test_check_directories_fails_on_oserror_creating_runtime_dirs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for rel in (
        "src",
        "src/database",
        "src/services",
        "src/processors",
        "src/controllers",
        "src/analytics",
        "src/utils",
        "config",
    ):
        (tmp_path / rel).mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr("src.utils.paths.get_config_instance", lambda: Config({}))

    def _boom(config=None):
        raise PermissionError("cannot create output dir")

    monkeypatch.setattr("src.utils.paths.ensure_runtime_dirs", _boom)

    assert validate_deployment.check_directories() is False


def test_main_runs_check_binaries_and_uses_start_here_help_text(monkeypatch, capsys):
    order: list[str] = []

    def _make_check(name: str, result: bool):
        def _fn():
            order.append(name)
            return result

        return _fn

    monkeypatch.setattr(validate_deployment, "check_directories", _make_check("Directories", True))
    monkeypatch.setattr(validate_deployment, "check_files", _make_check("Files", True))
    monkeypatch.setattr(validate_deployment, "check_env_vars", _make_check("Environment Variables", True))
    monkeypatch.setattr(validate_deployment, "check_python_imports", _make_check("Python Packages", True))
    monkeypatch.setattr(validate_deployment, "check_binaries", _make_check("Binaries", False))
    monkeypatch.setattr(validate_deployment, "check_config", _make_check("Configuration", True))
    monkeypatch.setattr(validate_deployment, "check_database", _make_check("Database", True))
    monkeypatch.setattr(validate_deployment, "check_services", _make_check("Services", True))
    monkeypatch.setattr(validate_deployment, "check_content_directories", _make_check("Content", True))

    rc = validate_deployment.main()
    assert rc == 1
    assert order.index("Binaries") == order.index("Python Packages") + 1

    out = capsys.readouterr().out
    assert "START_HERE.md" in out
    assert "QUICKSTART.md" not in out
    assert "DEPLOYMENT_GUIDE.md" not in out

    # When all checks pass, preserve the ALL CHECKS PASSED marker used by start_bot.sh
    monkeypatch.setattr(validate_deployment, "check_binaries", _make_check("Binaries", True))
    rc_ok = validate_deployment.main()
    assert rc_ok == 0
    ok_out = capsys.readouterr().out
    assert "ALL CHECKS PASSED" in ok_out
