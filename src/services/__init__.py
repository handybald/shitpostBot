"""Services layer - External API integrations."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .instagram import AudioConfiguration, AudioTrack, InstagramService
    from .llm_provider import LLMProvider, TemplateGenerator

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "AudioConfiguration": (".instagram", "AudioConfiguration"),
    "AudioTrack": (".instagram", "AudioTrack"),
    "InstagramService": (".instagram", "InstagramService"),
    "LLMProvider": (".llm_provider", "LLMProvider"),
    "TemplateGenerator": (".llm_provider", "TemplateGenerator"),
}

__all__ = [
    "AudioConfiguration",
    "AudioTrack",
    "InstagramService",
    "LLMProvider",
    "TemplateGenerator",
]


def __getattr__(name: str) -> Any:
    if name in _LAZY_EXPORTS:
        module_name, attr_name = _LAZY_EXPORTS[name]
        module = import_module(module_name, __name__)
        value = getattr(module, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
