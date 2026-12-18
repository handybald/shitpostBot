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


_OMIT: Any = object()

DEFAULT_ANCHOR: dict[str, str] = {
    "subject": "a lean man in a charcoal hoodie",
    "palette": "muted slate blue and warm amber",
    "lighting": "soft low-angle dawn light",
    "style": "photorealistic 35mm film photograph",
}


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
    line_keywords: Any = _OMIT,
) -> dict[str, Any]:
    scene = {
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
    if line_keywords is not _OMIT:
        scene["line_keywords"] = line_keywords
    return scene


def _make_line_scene(
    scene_id: str,
    start_sec: float,
    end_sec: float,
    *,
    on_screen_text: Any = "Quiet work compounds.",
    line_keywords: Any = ("quiet", "work"),
    visual_prompt: Optional[str] = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Multi-scene scene in the BOT-036 format (line-derived prompt + keywords)."""
    if visual_prompt is None:
        visual_prompt = (
            f"The man does quiet work alone at a bare wooden desk before dawn ({scene_id})"
        )
    return _make_scene(
        scene_id,
        start_sec,
        end_sec,
        visual_prompt=visual_prompt,
        on_screen_text=on_screen_text,
        line_keywords=list(line_keywords) if isinstance(line_keywords, tuple) else line_keywords,
        **kwargs,
    )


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
    visual_anchor: Any = _OMIT,
) -> dict[str, Any]:
    """Plan payload; default scenes (and default anchor) use the BOT-036 multi-scene format."""
    if scenes is None:
        if visual_anchor is _OMIT:
            visual_anchor = dict(DEFAULT_ANCHOR)
        scenes = [
            _make_line_scene(
                "scene-1",
                0.0,
                4.0,
                visual_prompt=(
                    "The man sits in complete silence at a bare desk, his face showing "
                    "calm clarity as dawn breaks"
                ),
                motion_preset="push_in",
                transition="fade",
                color_grade="cinematic_dark",
                on_screen_text="Silence builds clarity.",
                line_keywords=["silence", "clarity"],
            ),
            _make_line_scene(
                "scene-2",
                4.0,
                8.0,
                visual_prompt=(
                    "The man walks past an applauding crowd without looking back, choosing "
                    "to skip the applause"
                ),
                motion_preset="pan_right",
                transition="cut",
                color_grade="cold_noir",
                on_screen_text="Skip the applause.",
                line_keywords=["applause", "skip"],
            ),
            _make_line_scene(
                "scene-3",
                8.0,
                12.0,
                visual_prompt=(
                    "The man laces his running shoes in the dark at 5am to keep the "
                    "promise he made to himself"
                ),
                motion_preset="pull_out",
                transition="flash",
                color_grade="warm_film",
                on_screen_text="Keep the promise.",
                line_keywords=["promise", "keep"],
            ),
        ]
    payload = {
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
    if visual_anchor is not _OMIT:
        payload["visual_anchor"] = visual_anchor
    return payload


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
            _make_line_scene(
                "sahne-1",
                0.0,
                4.0,
                visual_prompt=(
                    "The man carries heavy stones alone along the misty Bosphorus shoreline, "
                    "silent effort at first light"
                ),
                on_screen_text=f"Sessiz emek: {turkish_chars}",
                line_keywords=["silent", "effort"],
                transition="fade",
            ),
            _make_line_scene(
                "sahne-2",
                4.0,
                8.0,
                visual_prompt=(
                    "The man pulls out his earbuds and shuts out the noise, eyes "
                    "locked in deep focus"
                ),
                motion_preset="pan_left",
                transition="cut",
                on_screen_text="Gürültüyü kapat, odaklan.",
                line_keywords=["noise", "focus"],
            ),
            _make_line_scene(
                "sahne-3",
                8.0,
                12.0,
                visual_prompt=(
                    "The man stands beside a finished stone wall he built, the results "
                    "speaking for him without a word spoken"
                ),
                motion_preset="pull_out",
                transition="flash",
                on_screen_text="Sonuçlar kendi konuşur.",
                line_keywords=["results", "wall"],
            ),
        ],
        visual_anchor=dict(DEFAULT_ANCHOR),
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
                _make_line_scene("s1", 0.0, 10.0),
                _make_line_scene("s2", 10.0, 20.0),
            ],
            visual_anchor=dict(DEFAULT_ANCHOR),
        )
    if case == "too_few_scenes":
        payload = _make_plan_payload()
        payload["scenes"] = []
        return payload
    if case == "timeline_gap":
        return _make_plan_payload(
            duration_sec=12.0,
            scenes=[
                _make_line_scene("s1", 0.0, 5.0),
                _make_line_scene("s2", 6.0, 12.0),
            ],
            visual_anchor=dict(DEFAULT_ANCHOR),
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
            _make_line_scene("s1", 0.0, 6.0),
            _make_line_scene("s2", 6.0, 12.0),
        ],
        visual_anchor=dict(DEFAULT_ANCHOR),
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


# ---------------------------------------------------------------------------
# BOT-036: line-derived scene image prompts, visual anchor, no text
# ---------------------------------------------------------------------------

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _generate(payloads: list[dict[str, Any]], **kwargs: Any) -> tuple[ContentPlan, _FakeGeminiClient]:
    client = _FakeGeminiClient(
        [_FakeResponse(text=json.dumps(item, ensure_ascii=False)) for item in payloads]
    )
    plan = GeminiContentGenerator(client=client).generate_content_plan(**kwargs)
    return plan, client


def test_multi_scene_prompt_requires_line_derived_image_prompts() -> None:
    _, client = _generate([_make_plan_payload()], theme="stoic_philosophy", language="en")
    prompt = client.models.calls[0]["contents"]
    for phrase in (
        '"visual_anchor"',
        '"subject", "palette", "lighting", "style"',
        '"line_keywords"',
        'MUST have a non-null "on_screen_text"',
        "literal, concrete depiction of that scene's on_screen_text and the reel topic",
        "at least 8 words",
        "NEVER describe signs, posters, screens, books, neon signs",
        "No generic filler visuals (empty foggy rooftops, statues or marble busts, neon streets)",
        'Use the same "color_grade" for all scenes.',
        'REQUIRED non-null concise overlay line in "en"',
        "Example: on_screen_text",
    ):
        assert phrase in prompt, phrase
    assert "architecture, textures, mood, or abstract visuals" not in prompt


def test_turkish_multi_scene_prompt_asks_for_english_keywords_and_prompts() -> None:
    _, client = _generate([_make_plan_payload(language="tr")], language="tr")
    assert "line_keywords and visual_prompt in English" in client.models.calls[0]["contents"]


@pytest.mark.parametrize(
    "single_shot, kwargs, fixture",
    [
        (
            True,
            dict(theme="sigma_mindset", language="en", style="redpill_motivational",
                 target_duration_sec=10.0, scene_count=1, default_asset_source="ai_video",
                 seed=42, plan_id="plan-snapshot", previous_error=None, caption_style="edit"),
            "single_shot_prompt_snapshot.txt",
        ),
        (
            False,
            dict(theme="monk_mode", language="tr", style="redpill_motivational",
                 target_duration_sec=10.0, scene_count=1, default_asset_source="mflux",
                 seed=7, plan_id="plan-snapshot-tr", previous_error="ValueError: boom",
                 caption_style="edit"),
            "single_scene_tr_prompt_snapshot.txt",
        ),
    ],
)
def test_single_shot_prompt_matches_pre_bot036_snapshot(
    single_shot: bool, kwargs: dict[str, Any], fixture: str
) -> None:
    """Snapshots were captured from the implementation before BOT-036 edits."""
    prompt = GeminiContentGenerator(client=_FakeGeminiClient([]))._build_content_plan_prompt(
        single_shot=single_shot, **kwargs
    )
    assert prompt == (_FIXTURES / fixture).read_text(encoding="utf-8")


def _break(case: str) -> dict[str, Any]:
    payload = _make_plan_payload()
    first = payload["scenes"][0]
    if case == "anchor_missing":
        payload.pop("visual_anchor")
    elif case == "anchor_blank":
        payload["visual_anchor"]["palette"] = "   "
    elif case == "anchor_generic":
        payload["visual_anchor"]["subject"] = "cinematic moody statue"
    elif case == "anchor_extra_key":
        payload["visual_anchor"]["mood"] = "calm"
    elif case == "on_screen_text_null":
        first["on_screen_text"] = None
    elif case == "on_screen_text_blank":
        first["on_screen_text"] = "  "
    elif case == "keywords_missing":
        first.pop("line_keywords")
    elif case == "keywords_empty":
        first["line_keywords"] = []
    elif case == "keywords_not_list":
        first["line_keywords"] = "silence"
    elif case == "keywords_generic":
        first["line_keywords"] = ["aesthetic", "cinematic"]
    elif case == "prompt_too_short":
        first["visual_prompt"] = "Silence at a desk"
    elif case == "prompt_missing_keyword":
        first["visual_prompt"] = "Vertical 9:16 foggy rooftop at dawn with soft amber haze everywhere"
    elif case == "keyword_not_in_line":
        first["line_keywords"] = ["desk"]
        first["visual_prompt"] = "The man sits at a bare desk as the dawn breaks behind him"
    elif case == "duplicate_prompts":
        payload["scenes"][1]["visual_prompt"] = "  " + first["visual_prompt"].upper() + " "
        payload["scenes"][1]["line_keywords"] = ["silence"]
        payload["scenes"][1]["on_screen_text"] = "Silence again."
    elif case == "text_in_prompt":
        first["visual_prompt"] = (
            "The man in silence under a glowing neon sign that reads clarity at night"
        )
    else:  # pragma: no cover
        raise AssertionError(case)
    return payload


_REJECTION_CASES = {
    "anchor_missing": "visual_anchor is required",
    "anchor_blank": "visual_anchor.palette",
    "anchor_generic": "visual_anchor.subject",
    "anchor_extra_key": "mood",
    "on_screen_text_null": "on_screen_text must be a non-blank line",
    "on_screen_text_blank": "on_screen_text must be a non-blank line",
    "keywords_missing": "missing line_keywords",
    "keywords_empty": "line_keywords must be a non-empty list",
    "keywords_not_list": "line_keywords must be a non-empty list",
    "keywords_generic": "generic filler",
    "prompt_too_short": "at least 8 words",
    "prompt_missing_keyword": "contain at least one of its line_keywords",
    "keyword_not_in_line": "occurs in its on_screen_text",
    "duplicate_prompts": "duplicate prompt",
    "text_in_prompt": "neon sign",
}


@pytest.mark.parametrize("case", sorted(_REJECTION_CASES))
def test_multi_scene_image_prompt_rule_rejects_then_retries_with_feedback(case: str) -> None:
    plan, client = _generate(
        [_break(case), _make_plan_payload()], theme="stoic_philosophy", language="en"
    )
    assert len(client.models.calls) == 2
    retry_prompt = client.models.calls[1]["contents"]
    assert "PREVIOUS ATTEMPT FAILED VALIDATION" in retry_prompt
    assert _REJECTION_CASES[case] in retry_prompt
    assert plan.visual_anchor is not None


@pytest.mark.parametrize("case", ["keywords_generic", "text_in_prompt", "anchor_missing"])
def test_multi_scene_image_prompt_rule_exhaustion_raises(case: str) -> None:
    client = _FakeGeminiClient([_FakeResponse(text=json.dumps(_break(case)))] * 3)
    with pytest.raises(ContentPlanGenerationError) as exc_info:
        GeminiContentGenerator(client=client).generate_content_plan(language="en")
    assert exc_info.value.attempts == 3
    assert len(client.models.calls) == 3


def test_negated_text_mentions_are_allowed() -> None:
    payload = _make_plan_payload()
    payload["scenes"][0]["visual_prompt"] += ", no text, without signs or logos"
    plan, client = _generate([payload])
    assert len(client.models.calls) == 1
    assert "no text, without signs or logos" in plan.scenes[0].visual_prompt


def test_composed_prompts_carry_line_prompt_and_shared_anchor() -> None:
    payload = _make_plan_payload()
    raw_prompts = [scene["visual_prompt"] for scene in payload["scenes"]]
    plan, _ = _generate([payload], language="en")

    assert plan.visual_anchor is not None
    assert plan.visual_anchor.model_dump() == DEFAULT_ANCHOR
    clause = (
        f"Recurring subject: {DEFAULT_ANCHOR['subject']}. "
        f"Colour palette: {DEFAULT_ANCHOR['palette']}. "
        f"Lighting: {DEFAULT_ANCHOR['lighting']}. "
        f"Style: {DEFAULT_ANCHOR['style']}. Vertical 9:16 frame."
    )
    for scene, raw in zip(plan.scenes, raw_prompts):
        assert scene.visual_prompt == f"{raw}. {clause}"
        for value in DEFAULT_ANCHOR.values():
            assert value in scene.visual_prompt
    # line_keywords are planner-only metadata and never reach the plan.
    assert "line_keywords" not in plan.model_dump_json()
    assert json.loads(plan.model_dump_json())["visual_anchor"] == DEFAULT_ANCHOR


def test_turkish_multi_scene_plan_with_english_keywords_passes() -> None:
    payload = _make_plan_payload(
        language="tr",
        scenes=[
            _make_line_scene(
                "sahne-1", 0.0, 6.0,
                on_screen_text="Fırtınayı kontrol edemezsin.",
                line_keywords=["storm", "control"],
                visual_prompt="The man stands calmly on a wet pier as a violent storm rolls in",
            ),
            _make_line_scene(
                "sahne-2", 6.0, 12.0,
                on_screen_text="Tepkini kontrol edersin.",
                line_keywords=["reaction", "calm"],
                visual_prompt="The man breathes slowly with a calm face, choosing his reaction to the wind",
            ),
        ],
        visual_anchor=dict(DEFAULT_ANCHOR),
    )
    plan, client = _generate([payload], language="tr", theme="stoic_philosophy")
    assert len(client.models.calls) == 1
    assert plan.scenes[0].on_screen_text == "Fırtınayı kontrol edemezsin."
    assert plan.scenes[0].visual_prompt.startswith("The man stands calmly on a wet pier")


def test_english_keyword_prefix_match_against_line() -> None:
    payload = _make_plan_payload()
    payload["scenes"][0]["line_keywords"] = ["silent"]
    payload["scenes"][0]["visual_prompt"] = "The man stays silent at a bare desk while dawn breaks outside"
    plan, client = _generate([payload], language="en")
    assert len(client.models.calls) == 1
    assert plan.scenes[0].visual_prompt.startswith("The man stays silent")


def test_single_shot_payload_is_not_subject_to_line_rules(tmp_path: Path) -> None:
    payload = _make_plan_payload(duration_sec=10, scenes=[_make_scene(
        "single", 0, 10, asset_source="ai_video", motion_preset="static", on_screen_text=None,
        visual_prompt="Slow dolly-in on a car")])
    payload.update(caption_style="edit", punchline_words=["OPEN", "UP."])
    client = _FakeGeminiClient([_FakeResponse(json.dumps(payload))])
    plan = GeminiContentGenerator(client=client, asset_root=tmp_path).generate_single_shot_plan()
    assert plan.scenes[0].visual_prompt == "Slow dolly-in on a car"
    assert plan.visual_anchor is None
