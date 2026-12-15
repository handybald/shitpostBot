"""Interchangeable local AssetProvider package (BOT-020 / DEC-033 / DEC-037)."""

from __future__ import annotations

from src.assets.ai_video_provider import (
    AiVideoProvider, AiVideoSpendGuardError, AiVideoExecutionError,
    AiVideoTimeoutError, AiVideoDownloadError,
)
from src.assets.fake_provider import FakeAssetProvider
from src.assets.local_provider import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
    LocalAssetProvider,
)
from src.assets.mflux_provider import (
    MFluxExecutionError,
    MFluxImageProvider,
    MFluxModelWeightsError,
)
from src.assets.protocol import (
    AssetError,
    AssetNotFoundError,
    AssetProbeError,
    AssetProvider,
    AssetValidationError,
    MediaType,
    ProviderNotConfiguredError,
    ResolvedAsset,
    UnknownAssetProviderError,
)
from src.assets.registry import (
    AssetProviderRegistry,
    KNOWN_UNCONFIGURED_SOURCES,
    create_default_registry,
)

__all__ = [
    "ALLOWED_IMAGE_EXTENSIONS",
    "ALLOWED_VIDEO_EXTENSIONS",
    "AiVideoProvider",
    "AiVideoSpendGuardError",
    "AiVideoExecutionError",
    "AiVideoTimeoutError",
    "AiVideoDownloadError",
    "AssetError",
    "AssetNotFoundError",
    "AssetProbeError",
    "AssetProvider",
    "AssetProviderRegistry",
    "AssetValidationError",
    "FakeAssetProvider",
    "KNOWN_UNCONFIGURED_SOURCES",
    "LocalAssetProvider",
    "MediaType",
    "MFluxExecutionError",
    "MFluxImageProvider",
    "MFluxModelWeightsError",
    "ProviderNotConfiguredError",
    "ResolvedAsset",
    "UnknownAssetProviderError",
    "create_default_registry",
]
