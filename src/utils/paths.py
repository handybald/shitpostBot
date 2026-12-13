"""Configurable asset and output root path helpers (DEC-037 / BOT-018)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from src.utils.config_loader import Config, get_config_instance

DEFAULT_ASSET_ROOT = Path("data/raw")
DEFAULT_OUTPUT_ROOT = Path("data/output")


def _configured_path(value: object) -> Optional[Path]:
    """Convert a non-empty config value to a Path with ``~`` expanded."""
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    return Path(raw).expanduser()


def asset_root(config: Optional[Config] = None) -> Path:
    """Return the configured shared/synced asset root (default: ``data/raw``)."""
    if config is None:
        config = get_config_instance()
    configured = _configured_path(config.get("paths.asset_root"))
    return configured if configured is not None else DEFAULT_ASSET_ROOT


def output_root(config: Optional[Config] = None) -> Path:
    """Return the configured render output root.

    Reads ``paths.output_root``, falling back to legacy ``video.output_dir``
    and finally ``data/output``.
    """
    if config is None:
        config = get_config_instance()
    configured = _configured_path(config.get("paths.output_root"))
    if configured is not None:
        return configured
    legacy = _configured_path(config.get("video.output_dir"))
    if legacy is not None:
        return legacy
    return DEFAULT_OUTPUT_ROOT


def runtime_dirs(config: Optional[Config] = None) -> list[Path]:
    """Return writable runtime output directories to ensure at startup (BOT-031).

    Collects ``output_root(config)`` and, when configured, ``storage.local_path``
    with duplicates removed while preserving order. Never includes ``asset_root``.
    """
    if config is None:
        config = get_config_instance()

    candidates: list[Path] = [output_root(config)]
    storage_local = _configured_path(config.get("storage.local_path"))
    if storage_local is not None:
        candidates.append(storage_local)

    dirs: list[Path] = []
    seen: set[Path] = set()
    for path in candidates:
        key = path.resolve()
        if key not in seen:
            seen.add(key)
            dirs.append(path)
    return dirs


def ensure_runtime_dirs(config: Optional[Config] = None) -> list[Path]:
    """Create writable runtime output directories if missing (BOT-031). Never creates asset_root."""
    dirs = runtime_dirs(config)
    for path in dirs:
        path.mkdir(parents=True, exist_ok=True)
    return dirs
