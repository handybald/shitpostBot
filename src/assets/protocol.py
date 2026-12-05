"""AssetProvider protocol, ResolvedAsset result model, and exception hierarchy (BOT-020)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional, Protocol, runtime_checkable

from src.content_plan.models import Scene, VIDEO_HEIGHT, VIDEO_WIDTH

MediaType = Literal["image", "video"]


class AssetError(Exception):
    """Base error for all asset provider failures."""


class ProviderNotConfiguredError(AssetError):
    """Raised when a known asset provider is not configured or available."""


class UnknownAssetProviderError(AssetError):
    """Raised when a requested asset provider name is unrecognized."""


class AssetNotFoundError(AssetError, FileNotFoundError):
    """Raised when a local asset file does not exist."""


class AssetValidationError(AssetError, ValueError):
    """Raised when an asset fails path, format, dimension, or duration validation."""


class AssetProbeError(AssetError):
    """Raised when probing a media asset with ffprobe fails."""


@dataclass(frozen=True)
class ResolvedAsset:
    """Validated local media artifact returned by an AssetProvider."""

    scene_id: str
    provider: str
    media_type: MediaType
    path: Path
    relative_path: Optional[str] = None
    width: int = 0
    height: int = 0
    duration_sec: Optional[float] = None
    seed: Optional[int] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class AssetProvider(Protocol):
    """Interchangeable local asset provider interface (DEC-033 / DEC-037)."""

    name: str

    def acquire(
        self,
        scene: Scene,
        *,
        output_dir: Optional[Path] = None,
        seed: int = 0,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT,
    ) -> ResolvedAsset:
        """Resolve or generate a local media asset for ``scene``."""
        ...
