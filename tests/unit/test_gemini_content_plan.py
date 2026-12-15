"""Offline unit tests for GeminiContentGenerator ContentPlan generation (BOT-025)."""

from __future__ import annotations

import asyncio
import http.client
import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx
import pytest
import requests

from src.content_plan.models import ContentPlan
from src.services.gemini_content_generator import (
    ContentPlanGenerationError,
    GeminiContentGenerator,
    create_gemini_generator,
)


# ---------------------------------------------------------------------------
# Deterministic mocked Gemini client & payload builders
# ---------------------------------------------------------------------------


@dataclass
class _FakeResponse:
    text: Any


class _FakeModels:
    def __init__(self, responses: list[Any]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def generate_content(
        self,
        *,
        model: str,
        contents: str,
        config: Optional[dict[str, Any]] = None,
    ) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        if not self._responses:
            raise AssertionError("FakeGeminiClient ran out of scripted responses")
        item = self._responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


class _FakeGeminiClient:
    def __init__(self, responses: list[Any]) -> None:
        self.models = _FakeModels(responses)


def _make_scene(
    scene_id: str,
    start_sec: float,
    end_sec: float,
    *,
    duration_sec: Optional[float] = None,
    visual_prompt: str = (
        "Vertical 9:16 moody architectural concrete staircase bathed in low amber dusk light"
    ),
    negative_prompt: str = "watermark, embedded text, logos, blur, distortion",
    asset_source: str = "mflux",
    asset_path: Optional[str] = None,
    motion_preset: str = "push_in",
    transition: str = "cut",
    color_grade: str = "cinematic_dark",
    on_screen_text: Optional[str] = "Quiet work compounds.",
) -> dict[str, Any]:
    return {
        "scene_id": scene_id,
        "start_sec": start_sec,
        "end_sec": end_sec,
        "duration_sec": (end_sec - start_sec) if duration_sec is None else duration_sec,
        "visual_prompt": visual_prompt,
        "negative_prompt": negative_prompt,
        "asset_source": asset_source,
        "asset_path": asset_path,
        "motion_preset": motion_preset,
        "transition": transition,
        "color_grade": color_grade,
        "on_screen_text": on_screen_text,
    }


def _make_plan_payload(
    *,
    plan_id: str = "plan-en-001",
    language: str = "en",
    duration_sec: float = 12.0,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    seed: int = 12345,
    scenes: Optional[list[dict[str, Any]]] = None,
    hook: str = "Nobody notices the quiet hours until the result arrives.",
    caption: str = "Consistency outlasts intensity.",
    music_path: Optional[str] = None,
    voiceover_text: Optional[str] = "Build in silence and let the craft speak.",
    voiceover_audio_path: Optional[str] = None,
    accessibility_description: Optional[str] = (
        "Three moody vertical scenes following a solitary dawn routine."
    ),
) -> dict[str, Any]:
    if scenes is None:
        scenes = [
            _make_scene(
                "scene-1",
                0.0,
                4.0,
                motion_preset="push_in",
                transition="fade",
                color_grade="cinematic_dark",
                on_screen_text="Silence builds clarity.",
            ),
            _make_scene(
                "scene-2",
                4.0,
                8.0,
                visual_prompt=(
                    "Vertical 9:16 rain droplets tracing glass overlooking warm streetlamps at dawn"
                ),
                motion_preset="pan_right",
                transition="cut",
                color_grade="cold_noir",
                on_screen_text="Skip the applause.",
            ),
            _make_scene(
                "scene-3",
                8.0,
                12.0,
                visual_prompt=(
                    "Vertical 9:16 minimalist wooden desk with open notebook and crisp morning sunbeam"
                ),
                motion_preset="pull_out",
                transition="flash",
                color_grade="warm_film",
                on_screen_text="Keep the promise.",
            ),
        ]
    return {
        "plan_id": plan_id,
        "language": language,
        "duration_sec": duration_sec,
        "fps": fps,
        "width": width,
        "height": height,
        "seed": seed,
        "scenes": scenes,
        "hook": hook,
        "caption": caption,
        "music_path": music_path,
        "voiceover_text": voiceover_text,
        "voiceover_audio_path": voiceover_audio_path,
        "accessibility_description": accessibility_description,
    }


# ---------------------------------------------------------------------------
# Valid generation (en & tr with Turkish Unicode)
# ---------------------------------------------------------------------------


def test_generate_valid_en_content_plan() -> None:
    payload = _make_plan_payload(
        plan_id="plan-en-stoic",
        language="en",
        duration_sec=12.0,
        seed=777,
    )
    fake_client = _FakeGeminiClient([_FakeResponse(text=json.dumps(payload))])
    generator = GeminiContentGenerator(client=fake_client)

    plan = generator.generate_content_plan(
        theme="stoic_philosophy",
        language="en",
        target_duration_sec=12.0,
        scene_count=3,
        seed=777,
        plan_id="plan-en-stoic",
    )

    assert isinstance(plan, ContentPlan)
    assert plan.plan_id == "plan-en-stoic"
    assert plan.language == "en"
    assert plan.duration_sec == 12.0
    assert (plan.fps, plan.width, plan.height) == (30, 1080, 1920)
    assert plan.seed == 777
    assert len(plan.scenes) == 3
    assert all(scene.asset_source == "mflux" for scene in plan.scenes)
    assert all(scene.visual_prompt and scene.negative_prompt for scene in plan.scenes)
    assert plan.hook == payload["hook"]
    assert plan.caption == payload["caption"]

    assert len(fake_client.models.calls) == 1
    call = fake_client.models.calls[0]
    assert call["model"] == GeminiContentGenerator.DEFAULT_MODEL
    assert call["config"] == {"response_mime_type": "application/json"}

    prompt_lower = call["contents"].lower()
    assert "video_search_terms" not in prompt_lower
    for forbidden_keyword in ("lion", "tiger", "shark", "predator", "boxer"):
        assert forbidden_keyword not in prompt_lower


@pytest.mark.parametrize("wrapped_in_fence", [False, True])
def test_generate_valid_tr_content_plan_preserves_turkish_unicode(
    wrapped_in_fence: bool,
) -> None:
    turkish_chars = "ğüşiöçİĞÜŞÖÇ"
    payload = _make_plan_payload(
        plan_id="plan-tr-001",
        language="tr",
        duration_sec=12.0,
        seed=909,
        scenes=[
            _make_scene(
                "sahne-1",
                0.0,
                4.0,
                visual_prompt=(
                    "Vertical 9:16 misty Bosphorus shoreline at first light, cinematic dark photography"
                ),
                on_screen_text=f"Sessiz emek: {turkish_chars}",
                transition="fade",
            ),
            _make_scene(
                "sahne-2",
                4.0,
                8.0,
                visual_prompt=(
                    "Vertical 9:16 quiet library table with warm lamp glow and open notebook"
                ),
                motion_preset="pan_left",
                transition="cut",
                on_screen_text="Gürültüyü kapat, odaklan.",
            ),
            _make_scene(
                "sahne-3",
                8.0,
                12.0,
                visual_prompt=(
                    "Vertical 9:16 sunlit stone courtyard after rain, minimal shadows"
                ),
                motion_preset="pull_out",
                transition="flash",
                on_screen_text="Sonuçlar kendi konuşur.",
            ),
        ],
        hook=f"Gerçek değişim sessiz başlar ({turkish_chars})",
        caption=f"İstanbul sabahlarında disiplin ve süreklilik {turkish_chars} #keşfet",
        voiceover_text=f"Dış ses metni: {turkish_chars} ile sağlam adımlar.",
        accessibility_description=(
            f"Betimleme: Boğaz kıyısı, sakin çalışma masası ve gün doğumu ({turkish_chars})."
        ),
    )

    raw_json = json.dumps(payload, ensure_ascii=False)
    response_text = f"```json\n{raw_json}\n```" if wrapped_in_fence else raw_json

    fake_client = _FakeGeminiClient([_FakeResponse(text=response_text)])
    generator = GeminiContentGenerator(client=fake_client)

    plan = generator.generate_content_plan(
        theme="monk_mode",
        language="tr",
        seed=909,
        plan_id="plan-tr-001",
    )

    assert plan.language == "tr"
    assert turkish_chars in plan.hook
    assert turkish_chars in plan.caption
    assert plan.scenes[0].on_screen_text is not None
    assert turkish_chars in plan.scenes[0].on_screen_text
    assert plan.voiceover_text is not None and turkish_chars in plan.voiceover_text
    assert (
        plan.accessibility_description is not None
        and turkish_chars in plan.accessibility_description
    )
    for english_tag in ("#Motivation", "#Mindset", "#Success"):
        assert english_tag not in plan.caption

    assert len(fake_client.models.calls) == 1
    assert "Turkish" in fake_client.models.calls[0]["contents"]


# ---------------------------------------------------------------------------
# Retry recovery
# ---------------------------------------------------------------------------


def test_retry_recovers_after_malformed_and_schema_invalid_responses() -> None:
    invalid_payload = _make_plan_payload()
    invalid_payload["video_search_terms"] = ["city night", "rain"]

    valid_payload = _make_plan_payload(plan_id="plan-recovered-001")

    fake_client = _FakeGeminiClient(
        [
            _FakeResponse(text="{broken json"),
            _FakeResponse(text=json.dumps(invalid_payload)),
            _FakeResponse(text=json.dumps(valid_payload)),
        ]
    )
    generator = GeminiContentGenerator(client=fake_client, max_retries=3)

    plan = generator.generate_content_plan(
        theme="redpill_reality",
        language="en",
        plan_id="plan-recovered-001",
    )

    assert plan.plan_id == "plan-recovered-001"
    assert len(fake_client.models.calls) == 3
    assert "JSONDecodeError" in fake_client.models.calls[1]["contents"]
    assert "ValidationError" in fake_client.models.calls[2]["contents"]


def test_retry_recovers_after_api_error_and_language_mismatch() -> None:
    wrong_language_payload = _make_plan_payload(plan_id="plan-tr-recover", language="en")
    valid_tr_payload = _make_plan_payload(
        plan_id="plan-tr-recover",
        language="tr",
        hook="Sabır sessiz bir güçtür",
        caption="İstikrar kazandırır",
    )

    fake_client = _FakeGeminiClient(
        [
            RuntimeError("503 Service Unavailable"),
            _FakeResponse(text=json.dumps(wrong_language_payload)),
            _FakeResponse(text=json.dumps(valid_tr_payload, ensure_ascii=False)),
        ]
    )
    generator = GeminiContentGenerator(client=fake_client, max_retries=3)

    plan = generator.generate_content_plan(
        language="tr",
        plan_id="plan-tr-recover",
    )

    assert plan.language == "tr"
    assert len(fake_client.models.calls) == 3
    assert "RuntimeError" in fake_client.models.calls[1]["contents"]
    assert "Expected language 'tr'" in fake_client.models.calls[2]["contents"]


# ---------------------------------------------------------------------------
# Retry exhaustion raises ContentPlanGenerationError with no stock fallback
# ---------------------------------------------------------------------------


def test_exhausted_malformed_json_raises_content_plan_generation_error() -> None:
    fake_client = _FakeGeminiClient(
        [
            _FakeResponse(text="not json at all"),
            _FakeResponse(text='{"unterminated": '),
            _FakeResponse(text="still not valid json"),
        ]
    )
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")

    assert exc_info.value.attempts == 3
    assert len(exc_info.value.errors) == 3
    assert isinstance(exc_info.value.last_error, json.JSONDecodeError)
    assert len(fake_client.models.calls) == 3


def test_exhausted_non_object_json_raises_content_plan_generation_error() -> None:
    fake_client = _FakeGeminiClient(
        [_FakeResponse(text='["not", "an", "object"]')] * 3
    )
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")

    assert exc_info.value.attempts == 3
    assert len(fake_client.models.calls) == 3


def _build_invalid_schema_payload(case: str) -> dict[str, Any]:
    if case == "top_level_video_search_terms":
        payload = _make_plan_payload()
        payload["video_search_terms"] = ["storm", "ocean"]
        return payload
    if case == "scene_video_search_terms":
        payload = _make_plan_payload()
        payload["scenes"][0]["video_search_terms"] = ["night drive"]
        return payload
    if case == "pexels_asset_source":
        payload = _make_plan_payload()
        payload["scenes"][0]["asset_source"] = "pexels"
        return payload
    if case == "duration_out_of_range":
        return _make_plan_payload(
            duration_sec=20.0,
            scenes=[
                _make_scene("s1", 0.0, 10.0),
                _make_scene("s2", 10.0, 20.0),
            ],
        )
    if case == "too_few_scenes":
        payload = _make_plan_payload()
        payload["scenes"] = []
        return payload
    if case == "timeline_gap":
        return _make_plan_payload(
            duration_sec=12.0,
            scenes=[
                _make_scene("s1", 0.0, 5.0),
                _make_scene("s2", 6.0, 12.0),
            ],
        )
    if case == "asset_path_traversal":
        payload = _make_plan_payload()
        payload["scenes"][0]["asset_path"] = "../secret.png"
        return payload
    raise AssertionError(f"Unknown invalid schema case: {case}")


@pytest.mark.parametrize(
    "case",
    [
        "top_level_video_search_terms",
        "scene_video_search_terms",
        "pexels_asset_source",
        "duration_out_of_range",
        "too_few_scenes",
        "timeline_gap",
        "asset_path_traversal",
    ],
)
def test_exhausted_schema_invalid_json_raises_without_fallback(
    case: str, tmp_path: Path
) -> None:
    bad_payload = _build_invalid_schema_payload(case)
    fake_client = _FakeGeminiClient(
        [_FakeResponse(text=json.dumps(bad_payload))] * 3
    )
    generator = GeminiContentGenerator(client=fake_client, asset_root=tmp_path)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")

    assert exc_info.value.attempts == 3
    assert len(exc_info.value.errors) == 3
    assert len(fake_client.models.calls) == 3


def test_exhausted_language_mismatch_raises() -> None:
    wrong_lang = _make_plan_payload(language="en")
    fake_client = _FakeGeminiClient(
        [_FakeResponse(text=json.dumps(wrong_lang))] * 3
    )
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="tr")

    assert exc_info.value.attempts == 3
    assert len(fake_client.models.calls) == 3


def test_exhausted_scene_count_mismatch_raises() -> None:
    two_scene_payload = _make_plan_payload(
        duration_sec=12.0,
        scenes=[
            _make_scene("s1", 0.0, 6.0),
            _make_scene("s2", 6.0, 12.0),
        ],
    )
    fake_client = _FakeGeminiClient(
        [_FakeResponse(text=json.dumps(two_scene_payload))] * 3
    )
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en", scene_count=3)

    assert exc_info.value.attempts == 3
    assert len(fake_client.models.calls) == 3


@pytest.mark.parametrize("empty_text", ["", "   \n\t ", None, "```json\n   \n```"])
def test_exhausted_empty_response_raises(empty_text: Any) -> None:
    fake_client = _FakeGeminiClient([_FakeResponse(text=empty_text)] * 3)
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")

    assert exc_info.value.attempts == 3
    assert len(fake_client.models.calls) == 3


def test_exhausted_client_exception_raises() -> None:
    fake_client = _FakeGeminiClient(
        [
            RuntimeError("transient error 1"),
            RuntimeError("transient error 2"),
            RuntimeError("transient error 3"),
        ]
    )
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")

    assert exc_info.value.attempts == 3
    assert isinstance(exc_info.value.last_error, RuntimeError)
    assert len(fake_client.models.calls) == 3


def test_custom_max_retries_on_constructor_and_call() -> None:
    fake_client = _FakeGeminiClient([_FakeResponse(text="{invalid")] * 4)
    generator = GeminiContentGenerator(client=fake_client, max_retries=2)

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")
    assert exc_info.value.attempts == 2
    assert len(fake_client.models.calls) == 2

    with pytest.raises(ContentPlanGenerationError) as exc_override:
        generator.generate_content_plan(language="en", max_retries=1)
    assert exc_override.value.attempts == 1
    assert len(fake_client.models.calls) == 3


# ---------------------------------------------------------------------------
# Unconfigured generator & factory function
# ---------------------------------------------------------------------------


def test_unconfigured_generator_constructs_cleanly_and_fails_loudly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    generator = GeminiContentGenerator()
    assert generator.client is None
    assert generator.genai_client is None

    with pytest.raises(ContentPlanGenerationError) as exc_info:
        generator.generate_content_plan(language="en")
    assert exc_info.value.attempts == 0

    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")
    placeholder_generator = create_gemini_generator()
    assert placeholder_generator.client is None
    with pytest.raises(ContentPlanGenerationError) as exc_placeholder:
        placeholder_generator.generate_content_plan(language="tr")
    assert exc_placeholder.value.attempts == 0


def test_create_gemini_generator_forwards_kwargs(tmp_path: Path) -> None:
    fake_client = _FakeGeminiClient(
        [_FakeResponse(text=json.dumps(_make_plan_payload(plan_id="factory-plan")))]
    )
    generator = create_gemini_generator(
        model_name="gemini-2.5-pro",
        client=fake_client,
        max_retries=2,
        asset_root=tmp_path,
    )
    assert generator.model_name == "gemini-2.5-pro"
    assert generator.max_retries == 2
    assert generator.asset_root == tmp_path

    plan = generator.generate_content_plan(plan_id="factory-plan")
    assert plan.plan_id == "factory-plan"
    assert fake_client.models.calls[0]["model"] == "gemini-2.5-pro"


# ---------------------------------------------------------------------------
# Caller argument validation (before any Gemini API call)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_retries", [0, -1, True, False, "3"])
def test_invalid_constructor_max_retries_raises_value_error(bad_retries: Any) -> None:
    with pytest.raises(ValueError):
        GeminiContentGenerator(client=_FakeGeminiClient([]), max_retries=bad_retries)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"language": "de"},
        {"target_duration_sec": 5.0},
        {"target_duration_sec": 20.0},
        {"target_duration_sec": float("nan")},
        {"target_duration_sec": True},
        {"scene_count": 0},
        {"scene_count": 5},
        {"scene_count": True},
        {"default_asset_source": "pexels"},
        {"seed": -1},
        {"seed": True},
        {"plan_id": ""},
        {"plan_id": "   "},
        {"max_retries": 0},
        {"max_retries": False},
    ],
)
def test_invalid_caller_arguments_raise_value_error_without_calling_gemini(
    kwargs: dict[str, Any],
) -> None:
    fake_client = _FakeGeminiClient([])
    generator = GeminiContentGenerator(client=fake_client)

    with pytest.raises(ValueError):
        generator.generate_content_plan(**kwargs)

    assert len(fake_client.models.calls) == 0


# ---------------------------------------------------------------------------
# Hardened no_real_network enforcement (requests, urllib/http.client, httpx)
# ---------------------------------------------------------------------------


def test_no_real_network_blocks_requests_urllib_and_httpx() -> None:
    with pytest.raises(AssertionError, match="requests"):
        requests.get("https://example.com")

    with pytest.raises(AssertionError, match="requests"):
        requests.Session().get("https://example.com")

    with pytest.raises(AssertionError, match="urllib.request"):
        urllib.request.urlopen("https://example.com")

    with pytest.raises(AssertionError, match="http.client"):
        http.client.HTTPSConnection("example.com").connect()

    with pytest.raises(AssertionError, match="httpx"):
        httpx.get("https://example.com")

    with pytest.raises(AssertionError, match="httpx"):
        with httpx.Client() as client:
            client.get("https://example.com")

    async def _async_request() -> None:
        async with httpx.AsyncClient() as client:
            await client.get("https://example.com")

    with pytest.raises(AssertionError, match="httpx"):
        asyncio.run(_async_request())


@pytest.mark.parametrize("invalid", ["missing_words", "multi_scene", "default_style", "overlay"])
def test_single_shot_retries_and_prompt(tmp_path, invalid):
    payload = _make_plan_payload(duration_sec=10, scenes=[_make_scene(
        "single", 0, 10, asset_source="ai_video", motion_preset="static", on_screen_text=None)])
    payload.update(caption_style="edit", punchline_words=["OPEN", "THE", "THROTTLE."])
    bad = json.loads(json.dumps(payload))
    if invalid == "missing_words": bad.pop("punchline_words")
    if invalid == "multi_scene": bad = _make_plan_payload()
    if invalid == "default_style": bad["caption_style"] = "default"
    if invalid == "overlay": bad["scenes"][0]["on_screen_text"] = "Wrong overlay"
    client = _FakeGeminiClient([_FakeResponse(json.dumps(bad)), _FakeResponse(json.dumps(payload))])
    generator = GeminiContentGenerator(client=client, asset_root=tmp_path)
    plan = generator.generate_single_shot_plan()
    assert len(plan.scenes) == 1 and plan.caption_style == "edit"
    assert len(client.models.calls) == 2
    prompt = client.models.calls[0]["contents"]
    for phrase in ("one continuous shot", "explicit camera move", "No on-screen text, no gauges, no logos.", '"ai_video"'):
        assert phrase in prompt


def test_default_planner_retains_multi_scene_prompt(tmp_path):
    client = _FakeGeminiClient([_FakeResponse(json.dumps(_make_plan_payload()))])
    GeminiContentGenerator(client=client, asset_root=tmp_path).generate_content_plan()
    assert "between 2 and 4 ordered scenes" in client.models.calls[0]["contents"]
    assert '"caption_style": "default"' in client.models.calls[0]["contents"]
