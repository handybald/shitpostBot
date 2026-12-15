"""Gemini-powered bilingual ContentPlan generator.

Generates validated ``ContentPlan`` JSON (2-4 ordered scenes, 10-15 s total
duration, vertical 1080x1920 at 30 fps) with scene visual/negative prompts,
motion presets, transitions, color grades, and bilingual (``tr`` / ``en``)
copy. Uses bounded retries and raises ``ContentPlanGenerationError`` on
exhaustion with no silent fallback content.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import uuid
from pathlib import Path
from typing import Any, Optional, get_args

from src.content_plan.models import (
    CaptionStyle,
    MAX_PUNCHLINE_WORDS,
    AssetSource,
    ColorGrade,
    ContentPlan,
    FRAME_RATE,
    Language,
    MAX_DURATION_SEC,
    MAX_SCENES,
    MIN_DURATION_SEC,
    MIN_SCENES,
    MotionPreset,
    Transition,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

ALLOWED_CAPTION_STYLES: tuple[str, ...] = get_args(CaptionStyle)
ALLOWED_LANGUAGES: tuple[str, ...] = get_args(Language)
ALLOWED_ASSET_SOURCES: tuple[str, ...] = get_args(AssetSource)
ALLOWED_MOTION_PRESETS: tuple[str, ...] = get_args(MotionPreset)
ALLOWED_TRANSITIONS: tuple[str, ...] = get_args(Transition)
ALLOWED_COLOR_GRADES: tuple[str, ...] = get_args(ColorGrade)

_CODE_FENCE_RE = re.compile(
    r"```(?:json)?\s*(.*?)\s*```",
    flags=re.DOTALL | re.IGNORECASE,
)

__all__ = [
    "ContentPlanGenerationError",
    "GeminiContentGenerator",
    "create_gemini_generator",
]


class ContentPlanGenerationError(Exception):
    """Raised when GeminiContentGenerator cannot produce a valid ContentPlan."""

    def __init__(
        self,
        message: str,
        *,
        attempts: int = 0,
        errors: Optional[list[str]] = None,
        last_error: Optional[Exception] = None,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.errors = list(errors) if errors else []
        self.last_error = last_error


def _validate_positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1 (got {value!r})")
    return value


def _extract_json_text(raw_text: str) -> str:
    """Strip optional surrounding Markdown code fences from a JSON response."""
    text = raw_text.strip()
    if not text:
        raise ValueError("Empty response text from Gemini")

    match = _CODE_FENCE_RE.fullmatch(text)
    if match is not None:
        text = match.group(1).strip()

    if not text:
        raise ValueError("Empty JSON content inside Markdown code fence")
    return text


class GeminiContentGenerator:
    """Generate validated bilingual ContentPlan objects using Google Gemini."""

    DEFAULT_MODEL = "gemini-2.5-flash"
    DEFAULT_MAX_RETRIES = 3

    CONTENT_THEMES: tuple[str, ...] = (
        "redpill_reality",
        "sigma_mindset",
        "financial_freedom",
        "self_improvement",
        "brutal_truth",
        "stoic_philosophy",
        "monk_mode",
        "high_value_mindset",
        "sigma_gaming",
    )

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        model_name: Optional[str] = None,
        client: Any = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        asset_root: Optional[Path | str] = None,
    ) -> None:
        """Initialize the Gemini ContentPlan generator.

        Args:
            api_key: Google Gemini API key (defaults to ``GEMINI_API_KEY`` env var).
            model_name: Gemini model identifier (defaults to ``gemini-2.5-flash``).
            client: Optional pre-configured Gemini client (useful for testing).
            max_retries: Maximum generation/validation attempts (>= 1, default 3).
            asset_root: Optional root directory used when validating asset paths.
        """
        _validate_positive_int(max_retries, "max_retries")
        self.model_name: str = model_name or self.DEFAULT_MODEL
        self.max_retries: int = max_retries
        self.asset_root: Optional[Path] = (
            Path(asset_root) if asset_root is not None else None
        )

        if client is not None:
            self.api_key = api_key
            self.genai_client: Any = client
            self.client: Any = client
            return

        self.api_key = api_key or os.getenv("GEMINI_API_KEY")

        if not self.api_key or self.api_key == "your_gemini_api_key_here":
            logger.warning(
                "Gemini API key not configured; ContentPlan generation requires "
                "GEMINI_API_KEY or an injected client"
            )
            self.genai_client = None
            self.client = None
            return

        try:
            from google import genai

            self.genai_client = genai.Client(api_key=self.api_key)
            self.client = self.genai_client
            logger.info(
                f"Gemini content generator initialized with {self.model_name}"
            )
        except ImportError:
            logger.error(
                "google-genai package not installed. Install with: pip install google-genai"
            )
            self.genai_client = None
            self.client = None
        except Exception as exc:
            logger.error(f"Failed to initialize Gemini client: {exc}")
            self.genai_client = None
            self.client = None

    def generate_single_shot_plan(self, theme=None, language="en", *,
                                  style="redpill_motivational", target_duration_sec=10.0,
                                  default_asset_source="ai_video", seed=None, plan_id=None,
                                  max_retries=None, asset_root=None) -> ContentPlan:
        return self.generate_content_plan(
            theme, language, style=style, target_duration_sec=target_duration_sec,
            default_asset_source=default_asset_source, seed=seed, plan_id=plan_id,
            max_retries=max_retries, asset_root=asset_root, single_shot=True,
            scene_count=1, caption_style="edit",
        )

    def generate_content_plan(
        self,
        theme: Optional[str] = None,
        language: Language = "en",
        *,
        style: str = "redpill_motivational",
        target_duration_sec: float = 12.0,
        scene_count: Optional[int] = None,
        caption_style: Optional[CaptionStyle] = None,
        single_shot: bool = False,
        default_asset_source: AssetSource = "mflux",
        seed: Optional[int] = None,
        plan_id: Optional[str] = None,
        max_retries: Optional[int] = None,
        asset_root: Optional[Path | str] = None,
    ) -> ContentPlan:
        """Generate and validate a bilingual ``ContentPlan`` via Gemini.

        Validates caller arguments before invoking the API, retries malformed or
        schema-invalid LLM responses up to ``max_retries`` times with error
        feedback, and raises ``ContentPlanGenerationError`` on exhaustion.
        """
        if caption_style is not None and caption_style not in ALLOWED_CAPTION_STYLES:
            raise ValueError("Invalid caption_style")
        if not isinstance(single_shot, bool):
            raise ValueError("single_shot must be boolean")
        if single_shot and scene_count is not None and scene_count != 1:
            raise ValueError("single_shot requires exactly one scene")
        if single_shot:
            scene_count = 1
        effective_caption_style = caption_style or ("edit" if single_shot or scene_count == 1 else "default")
        if language not in ALLOWED_LANGUAGES:
            raise ValueError(
                f"Unsupported language {language!r}; expected one of {ALLOWED_LANGUAGES}"
            )

        if (
            isinstance(target_duration_sec, bool)
            or not isinstance(target_duration_sec, (int, float))
            or not math.isfinite(target_duration_sec)
            or not (MIN_DURATION_SEC <= float(target_duration_sec) <= MAX_DURATION_SEC)
        ):
            raise ValueError(
                f"target_duration_sec must be a finite number within "
                f"[{MIN_DURATION_SEC}, {MAX_DURATION_SEC}] (got {target_duration_sec!r})"
            )
        resolved_duration_sec = float(target_duration_sec)

        if scene_count is not None:
            if (
                isinstance(scene_count, bool)
                or not isinstance(scene_count, int)
                or not (MIN_SCENES <= scene_count <= MAX_SCENES)
            ):
                raise ValueError(
                    f"scene_count must be an integer within "
                    f"[{MIN_SCENES}, {MAX_SCENES}] (got {scene_count!r})"
                )

        if default_asset_source not in ALLOWED_ASSET_SOURCES:
            raise ValueError(
                f"Unsupported default_asset_source {default_asset_source!r}; "
                f"expected one of {ALLOWED_ASSET_SOURCES}"
            )

        if seed is not None:
            if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
                raise ValueError(
                    f"seed must be a non-negative integer (got {seed!r})"
                )

        if plan_id is not None:
            if not isinstance(plan_id, str) or not plan_id.strip():
                raise ValueError("plan_id must be a non-blank string")

        effective_retries = (
            self.max_retries
            if max_retries is None
            else _validate_positive_int(max_retries, "max_retries")
        )

        if self.genai_client is None:
            raise ContentPlanGenerationError(
                "Gemini client is not configured (set GEMINI_API_KEY or pass client)",
                attempts=0,
            )

        resolved_theme = (
            theme.strip()
            if isinstance(theme, str) and theme.strip()
            else random.choice(self.CONTENT_THEMES)
        )
        resolved_plan_id = (
            plan_id.strip()
            if plan_id is not None
            else f"plan-{uuid.uuid4().hex[:12]}"
        )
        resolved_seed = (
            seed if seed is not None else random.randint(0, 2**31 - 1)
        )
        resolved_asset_root = (
            Path(asset_root) if asset_root is not None else self.asset_root
        )

        errors: list[str] = []
        last_exc: Optional[Exception] = None
        previous_error: Optional[str] = None

        for attempt in range(1, effective_retries + 1):
            prompt = self._build_content_plan_prompt(
                theme=resolved_theme,
                language=language,
                style=style,
                target_duration_sec=resolved_duration_sec,
                scene_count=scene_count,
                default_asset_source=default_asset_source,
                seed=resolved_seed,
                plan_id=resolved_plan_id,
                previous_error=previous_error,
                caption_style=effective_caption_style,
                single_shot=single_shot,
            )

            try:
                response = self.genai_client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config={"response_mime_type": "application/json"},
                )

                raw_text = getattr(response, "text", None)
                if not isinstance(raw_text, str) or not raw_text.strip():
                    raise ValueError("Gemini returned an empty or non-string response")

                json_text = _extract_json_text(raw_text)
                payload = json.loads(json_text)
                if not isinstance(payload, dict):
                    raise ValueError(
                        f"Expected a top-level JSON object for ContentPlan, got {type(payload).__name__}"
                    )

                if resolved_asset_root is not None:
                    plan = ContentPlan.validate_with_asset_root(
                        payload, resolved_asset_root
                    )
                else:
                    plan = ContentPlan.model_validate(payload)

                if plan.language != language:
                    raise ValueError(
                        f"Expected language {language!r}, got {plan.language!r}"
                    )

                if scene_count is not None and len(plan.scenes) != scene_count:
                    raise ValueError(
                        f"Expected {scene_count} scenes, got {len(plan.scenes)}"
                    )

                if single_shot or scene_count == 1:
                    if (len(plan.scenes) != 1 or plan.caption_style != "edit"
                            or not plan.punchline_words):
                        raise ValueError("Single-shot plans require one scene, edit captions and punchline_words")
                    scene = plan.scenes[0]
                    if (scene.on_screen_text is not None or scene.motion_preset != "static"
                            or scene.transition != "cut" or plan.duration_sec != resolved_duration_sec):
                        raise ValueError("Single-shot plan must use static motion, cut, null on_screen_text and requested duration")
                elif scene_count is None and len(plan.scenes) < 2:
                    raise ValueError("Default planning requires 2–4 scenes")

                logger.info(
                    f"Generated ContentPlan {plan.plan_id} "
                    f"(language={plan.language}, scenes={len(plan.scenes)}, "
                    f"duration_sec={plan.duration_sec}, "
                    f"attempt={attempt}/{effective_retries})"
                )
                return plan

            except Exception as exc:
                error_detail = f"{type(exc).__name__}: {exc}"
                error_entry = f"Attempt {attempt}/{effective_retries}: {error_detail}"
                errors.append(error_entry)
                last_exc = exc
                previous_error = error_detail
                logger.warning(f"ContentPlan generation failed ({error_entry})")

        raise ContentPlanGenerationError(
            f"Failed to generate a valid ContentPlan after {effective_retries} "
            f"attempt(s): {last_exc}",
            attempts=effective_retries,
            errors=errors,
            last_error=last_exc,
        ) from last_exc

    def _get_theme_guidance(self, theme: str) -> str:
        """Return concise creative guidance for a theme."""
        guidance_map = {
            "sigma_gaming": (
                "Theme Guidance: Sigma Gaming — strategic mindset framed through "
                "competitive decision-making, tactical foresight, and disciplined execution."
            ),
            "redpill_reality": (
                "Theme Guidance: Redpill Reality — direct, clear-eyed perspective on "
                "uncomfortable truths and personal accountability."
            ),
            "sigma_mindset": (
                "Theme Guidance: Sigma Mindset — independent thinking, calm focus, "
                "and quiet consistency over external validation."
            ),
            "stoic_philosophy": (
                "Theme Guidance: Stoic Philosophy — emotional composure, control over "
                "reactions, and grounded resilience."
            ),
            "monk_mode": (
                "Theme Guidance: Monk Mode — deep uninterrupted focus, deliberate "
                "solitude, and elimination of distractions."
            ),
        }
        return guidance_map.get(
            theme,
            f"Theme Guidance: {theme.replace('_', ' ').title()} — original, concrete, "
            "and specific storytelling without recycled clichés.",
        )

    def _build_content_plan_prompt(
        self,
        *,
        theme: str,
        language: Language,
        style: str,
        target_duration_sec: float,
        scene_count: Optional[int],
        default_asset_source: AssetSource,
        seed: int,
        plan_id: str,
        previous_error: Optional[str] = None,
        caption_style: str = "default",
        single_shot: bool = False,
    ) -> str:
        """Construct the strict structured-JSON prompt for Gemini."""
        if language == "tr":
            language_rules = (
                '- "language" MUST be "tr".\n'
                '- Write "hook", "caption", every scene\'s "on_screen_text", '
                '"voiceover_text", and "accessibility_description" in natural, '
                "idiomatic Turkish.\n"
                "- Preserve proper Turkish Unicode characters (ğ, ü, ş, ı, İ, ö, ç) "
                "accurately; never ASCII-transliterate them and do not append "
                "generic English hashtags."
            )
        else:
            language_rules = (
                '- "language" MUST be "en".\n'
                '- Write "hook", "caption", every scene\'s "on_screen_text", '
                '"voiceover_text", and "accessibility_description" in crisp, '
                "idiomatic English."
            )

        scene_count_rule = (
            f"exactly {scene_count} ordered scenes"
            if scene_count is not None
            else f"between 2 and {MAX_SCENES} ordered scenes"
        )

        prompt = f"""You are a creative director producing a structured JSON ContentPlan for a vertical short-form reel ({VIDEO_WIDTH}x{VIDEO_HEIGHT}, {FRAME_RATE} fps).

Theme: {theme}
Style: {style}
{self._get_theme_guidance(theme)}

BILINGUAL COPY REQUIREMENTS:
{language_rules}

VISUAL DIRECTION:
- Write concrete, atmospheric, vertical 9:16 photographic or cinematic descriptions in each scene's "visual_prompt" that directly fit the theme and narrative arc (varied composition, lighting, architecture, textures, mood, or abstract visuals).
- Write an explicit "negative_prompt" for every scene excluding watermarks, embedded text, logos, distortion, and low-quality artifacts.
- Do NOT output keyword search queries or unrelated clichés.

STRICT JSON SCHEMA CONTRACT (output ONLY a single valid JSON object with NO extra keys and NO surrounding commentary):
Top-level keys (exact set — no additional properties permitted):
- "plan_id": string (use "{plan_id}")
- "language": one of {json.dumps(list(ALLOWED_LANGUAGES))} (must be "{language}")
- "duration_sec": number between {MIN_DURATION_SEC} and {MAX_DURATION_SEC} (target {target_duration_sec:.2f})
- "fps": {FRAME_RATE}
- "width": {VIDEO_WIDTH}
- "height": {VIDEO_HEIGHT}
- "seed": non-negative integer (use {seed})
- "scenes": array of {scene_count_rule}
- "caption_style": "{caption_style}"
- "punchline_words": null or array of 1–{MAX_PUNCHLINE_WORDS} individual non-blank words
- "hook": non-empty string (punchy opening hook)
- "caption": non-empty string (engaging short caption in "{language}")
- "music_path": null
- "voiceover_text": optional string or null
- "voiceover_audio_path": null
- "accessibility_description": optional string or null

Each item in "scenes" MUST contain ONLY these keys (no additional properties permitted):
- "scene_id": unique non-empty string (e.g. "scene-1", "scene-2", ...)
- "start_sec": number >= 0.0 (first scene MUST start at 0.0)
- "end_sec": number > start_sec (contiguous with next scene; final scene end_sec MUST equal top-level "duration_sec")
- "duration_sec": number > 0.0 equal to (end_sec - start_sec); sum of all scene duration_sec MUST equal top-level "duration_sec"
- "visual_prompt": non-empty string describing the 9:16 visual frame
- "negative_prompt": string listing artifacts/unwanted elements to avoid
- "asset_source": one of {json.dumps(list(ALLOWED_ASSET_SOURCES))} (use "{default_asset_source}")
- "asset_path": null
- "motion_preset": one of {json.dumps(list(ALLOWED_MOTION_PRESETS))}
- "transition": one of {json.dumps(list(ALLOWED_TRANSITIONS))}
- "color_grade": one of {json.dumps(list(ALLOWED_COLOR_GRADES))}
- "on_screen_text": optional concise overlay text string in "{language}" or null

TIMELINE INVARIANTS:
- Scenes must be strictly ordered, non-overlapping, and gapless from 0.0 to duration_sec.
- Total duration_sec must be between {MIN_DURATION_SEC} and {MAX_DURATION_SEC} seconds.
- Every media path field ("asset_path", "music_path", "voiceover_audio_path") MUST be null.
"""

        if single_shot or scene_count == 1:
            prompt += (
                '\nSINGLE-SHOT DIRECTION: Exactly one continuous shot, no cuts, no montage, '
                'no scene changes. Describe an explicit camera move (e.g. slow dolly-in). '
                'End visual_prompt with "No on-screen text, no gauges, no logos." '
                'One scene spans 0.0 to duration_sec; motion_preset="static", transition="cut", '
                'on_screen_text=null. caption_style="edit"; hook is a punchy top hook, optionally '
                'two lines. punchline_words contains 2 to 6 short words, one word per entry.\n'
            )
        if previous_error is not None:
            prompt += (
                "\nPREVIOUS ATTEMPT FAILED VALIDATION — REPAIR THE JSON TO FIX THIS ERROR:\n"
                f"{previous_error}\n"
                "Return ONLY the corrected JSON object matching the exact schema above.\n"
            )

        return prompt


def create_gemini_generator(
    api_key: Optional[str] = None,
    *,
    model_name: Optional[str] = None,
    client: Any = None,
    max_retries: int = GeminiContentGenerator.DEFAULT_MAX_RETRIES,
    asset_root: Optional[Path | str] = None,
) -> GeminiContentGenerator:
    """Factory function to create a ``GeminiContentGenerator`` instance."""
    return GeminiContentGenerator(
        api_key=api_key,
        model_name=model_name,
        client=client,
        max_retries=max_retries,
        asset_root=asset_root,
    )
