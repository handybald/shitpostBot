"""Executable binary resolver for external CLI tools (DEC-037 / BOT-018)."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from src.utils.config_loader import Config, get_config_instance


@dataclass(frozen=True)
class ToolSpec:
    """Configuration metadata and install guidance for a managed executable."""

    config_key: str
    env_var: str
    install_hint: str


TOOLS: Dict[str, ToolSpec] = {
    "ffmpeg": ToolSpec(
        config_key="tools.ffmpeg_bin",
        env_var="FFMPEG_BIN",
        install_hint="brew install ffmpeg",
    ),
    "ffprobe": ToolSpec(
        config_key="tools.ffprobe_bin",
        env_var="FFPROBE_BIN",
        install_hint="brew install ffmpeg (ffprobe ships with ffmpeg)",
    ),
    "node": ToolSpec(
        config_key="tools.node_bin",
        env_var="NODE_BIN",
        install_hint="brew install node@22 (Node.js LTS)",
    ),
    "npx": ToolSpec(
        config_key="tools.npx_bin",
        env_var="NPX_BIN",
        install_hint="installed with Node.js LTS: brew install node@22",
    ),
    "mflux": ToolSpec(
        config_key="tools.mflux_bin",
        env_var="MFLUX_BIN",
        install_hint="uv tool install mflux (or pip install mflux)",
    ),
}


class ExecutableNotFoundError(FileNotFoundError):
    """Raised when a required external executable cannot be resolved."""

    def __init__(
        self,
        message: str,
        *,
        name: str,
        config_key: str,
        env_var: str,
        install_hint: str,
    ) -> None:
        super().__init__(message)
        self.name = name
        self.config_key = config_key
        self.env_var = env_var
        self.install_hint = install_hint


def _has_path_separator(value: str) -> bool:
    return os.sep in value or (os.altsep is not None and os.altsep in value)


def resolve_executable(name: str, config: Optional[Config] = None) -> str:
    """Resolve an external executable from config override or PATH.

    Resolution order (evaluated on each call, without caching):
    1. If ``config.get(spec.config_key)`` is a non-empty string:
       - Expand ``~``.
       - If it contains a path separator, verify it is an existing executable file.
       - Otherwise resolve it via ``shutil.which``.
       - If that fails, raise ``ExecutableNotFoundError`` without falling back to PATH.
    2. Otherwise, look up ``name`` on ``PATH`` via ``shutil.which``.
    3. If not found, raise ``ExecutableNotFoundError`` naming the config key,
       environment variable, and install hint.
    """
    spec = TOOLS.get(name)
    if spec is None:
        supported = ", ".join(sorted(TOOLS))
        raise ValueError(f"Unknown executable {name!r}. Supported tools: {supported}")

    if config is None:
        config = get_config_instance()

    configured = config.get(spec.config_key)
    raw = str(configured).strip() if configured is not None else ""

    if raw:
        expanded = os.path.expanduser(raw)
        if _has_path_separator(expanded):
            candidate = Path(expanded)
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
        else:
            resolved = shutil.which(expanded)
            if resolved:
                return resolved

        raise ExecutableNotFoundError(
            f"Configured {name} executable {raw!r} is invalid or not executable. "
            f"Check {spec.config_key} in config/config.yaml (or env {spec.env_var}), "
            f"or install it: {spec.install_hint}",
            name=name,
            config_key=spec.config_key,
            env_var=spec.env_var,
            install_hint=spec.install_hint,
        )

    resolved = shutil.which(name)
    if resolved:
        return resolved

    raise ExecutableNotFoundError(
        f"{name} executable not found. Set {spec.config_key} in config/config.yaml "
        f"(or env {spec.env_var}) to its path, or install it: {spec.install_hint}",
        name=name,
        config_key=spec.config_key,
        env_var=spec.env_var,
        install_hint=spec.install_hint,
    )
