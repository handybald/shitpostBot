"""AiVideoProvider stub raising ProviderNotConfiguredError (BOT-020)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from src.assets.protocol import ProviderNotConfiguredError, ResolvedAsset
from src.content_plan.models import Scene, VIDEO_HEIGHT, VIDEO_WIDTH


class AiVideoProvider:
    """Unconfigured placeholder for future local AI video generation."""

    name: str = "ai_video"

    def acquire(
        self,
        scene: Scene,
        *,
        output_dir: Optional[Path] = None,
        seed: int = 0,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT,
    ) -> ResolvedAsset:
        """Unconditionally raise ``ProviderNotConfiguredError`` without fallback."""
        del scene, output_dir, seed, width, height
        raise ProviderNotConfiguredError("ai_video provider not configured")
