"""Regression tests for LLMProvider.from_config auto-detect fallback exception handling."""

import pytest

from src.services.llm_provider import LLMProvider, TemplateGenerator


def test_from_config_auto_detect_gemini_runtime_error_falls_back_to_template(monkeypatch):
    calls = []

    def failing_gemini(api_key, **kwargs):
        calls.append(api_key)
        raise RuntimeError("boom")

    monkeypatch.setattr(
        "src.services.llm_provider.get_config_instance",
        lambda: {"llm": {"provider": "none"}},
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("src.services.llm_provider.GeminiGenerator", failing_gemini)

    provider = LLMProvider.from_config()

    assert calls == ["test-key"]
    assert isinstance(provider.generator, TemplateGenerator)
    assert isinstance(provider.fallback, TemplateGenerator)


def test_from_config_auto_detect_gemini_import_error_falls_back_to_template(monkeypatch):
    def missing_gemini(api_key, **kwargs):
        raise ImportError("google-genai not installed")

    monkeypatch.setattr(
        "src.services.llm_provider.get_config_instance",
        lambda: {"llm": {"provider": "none"}},
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("src.services.llm_provider.GeminiGenerator", missing_gemini)

    provider = LLMProvider.from_config()

    assert isinstance(provider.generator, TemplateGenerator)
    assert isinstance(provider.fallback, TemplateGenerator)


def test_from_config_auto_detect_gemini_does_not_swallow_keyboard_interrupt(monkeypatch):
    def interrupted_gemini(api_key, **kwargs):
        raise KeyboardInterrupt()

    monkeypatch.setattr(
        "src.services.llm_provider.get_config_instance",
        lambda: {"llm": {"provider": "none"}},
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("src.services.llm_provider.GeminiGenerator", interrupted_gemini)

    with pytest.raises(KeyboardInterrupt):
        LLMProvider.from_config()
