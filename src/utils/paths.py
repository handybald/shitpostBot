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
