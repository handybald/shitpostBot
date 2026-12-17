"""AssetProviderRegistry and default local provider wiring (BOT-020)."""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import Mapping, Optional, get_args

from src.assets.ai_video_provider import AiVideoProvider
from src.assets.fake_provider import FakeAssetProvider
from src.assets.local_provider import LocalAssetProvider
from src.assets.mflux_provider import MFluxImageProvider
from src.assets.protocol import (
    AssetProvider,
    ProviderNotConfiguredError,
    ResolvedAsset,
    UnknownAssetProviderError,
)
from src.content_plan.models import (
    AssetSource,
    ContentPlan,
    Scene,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from src.utils.config_loader import Config

KNOWN_UNCONFIGURED_SOURCES: frozenset[str] = frozenset(get_args(AssetSource))


def _accepts_kwarg(func: object, name: str) -> bool:
    """Return True if callable ``func`` accepts keyword argument ``name``."""
    parameters = inspect.signature(func).parameters
    param = parameters.get(name)
    if param is not None and param.kind in (
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
        inspect.Parameter.KEYWORD_ONLY,
    ):
        return True
    return any(p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters.values())


class AssetProviderRegistry:
    """Strict name-to-provider registry with zero silent fallbacks (DEC-033 / DEC-037)."""

    def __init__(self, providers: Optional[Mapping[str, AssetProvider]] = None) -> None:
        self._providers: dict[str, AssetProvider] = {}
        if providers is not None:
            for provider_name, provider in providers.items():
                self.register(provider, name=provider_name)

    def register(
        self,
        provider: AssetProvider,
        *,
        name: Optional[str] = None,
        overwrite: bool = False,
    ) -> None:
        """Register an ``AssetProvider`` under ``name`` (defaults to ``provider.name``)."""
        if not isinstance(provider, AssetProvider):
            raise TypeError(
                f"Provider must satisfy AssetProvider protocol (got {type(provider).__name__})"
            )
        raw_name = provider.name if name is None else name
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError("Provider name must be a non-empty string")
        normalized = raw_name.strip()
        if normalized in self._providers and not overwrite:
            raise ValueError(
                f"Asset provider {normalized!r} is already registered; pass overwrite=True to replace it"
            )
        self._providers[normalized] = provider

    def get(self, name: str) -> AssetProvider:
        """Look up a provider by name; never silently falls back to another provider."""
        normalized = name.strip() if isinstance(name, str) else ""
        if normalized in self._providers:
            return self._providers[normalized]
        if normalized in KNOWN_UNCONFIGURED_SOURCES:
            raise ProviderNotConfiguredError(f"{normalized} provider not configured")
        registered = ", ".join(sorted(self._providers)) or "<none>"
        raise UnknownAssetProviderError(
            f"Unknown asset provider {name!r}. Registered providers: {registered}"
        )

    def has(self, name: str) -> bool:
        """Return True if a provider is registered under ``name``."""
        return isinstance(name, str) and name.strip() in self._providers

    def available_providers(self) -> tuple[str, ...]:
        """Return sorted registered provider names."""
        return tuple(sorted(self._providers))

    def acquire_for_scene(
        self,
        scene: Scene,
        *,
        output_dir: Optional[Path] = None,
        seed: int = 0,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT,
        provider_name: Optional[str] = None,
        plan_id: Optional[str] = None,
        regenerate: bool = False,
        allow_paid: Optional[bool] = None,
    ) -> ResolvedAsset:
        """Acquire the asset for ``scene`` using ``provider_name`` or ``scene.asset_source``."""
        target = provider_name if provider_name is not None else scene.asset_source
        provider = self.get(target)
        extra: dict[str, object] = {}
        if plan_id is not None and _accepts_kwarg(provider.acquire, "plan_id"):
            extra["plan_id"] = plan_id
        if regenerate and _accepts_kwarg(provider.acquire, "regenerate"):
            extra["regenerate"] = True
        if allow_paid is not None and _accepts_kwarg(provider.acquire, "allow_paid"):
            extra["allow_paid"] = allow_paid
        return provider.acquire(
            scene,
            output_dir=output_dir,
            seed=seed,
            width=width,
            height=height,
            **extra,
        )

    def acquire_for_plan(
        self,
        plan: ContentPlan,
        *,
        output_dir: Optional[Path] = None,
        provider_override: Optional[str] = None,
        regenerate: bool = False,
        allow_paid: Optional[bool] = None,
    ) -> list[ResolvedAsset]:
        """Acquire assets for every scene in ``plan`` in timeline order."""
        return [
            self.acquire_for_scene(
                scene,
                output_dir=output_dir,
                seed=plan.seed,
                width=plan.width,
                height=plan.height,
                provider_name=provider_override,
                plan_id=plan.plan_id,
                regenerate=regenerate,
                allow_paid=allow_paid,
            )
            for scene in plan.scenes
        ]


def create_default_registry(
    *,
    asset_root: Optional[Path | str] = None,
    config: Optional[Config] = None,
    allow_paid_video: Optional[bool] = None,
) -> AssetProviderRegistry:
    """Create a registry pre-wired with local, fake, mflux, and ai_video providers."""
    registry = AssetProviderRegistry()
    registry.register(LocalAssetProvider(asset_root=asset_root, config=config))
    registry.register(FakeAssetProvider(asset_root=asset_root, config=config))
    registry.register(MFluxImageProvider(asset_root=asset_root, config=config))
    registry.register(AiVideoProvider(asset_root=asset_root, config=config,
        **({"allow_paid": allow_paid_video} if allow_paid_video is not None else {})))
    return registry
