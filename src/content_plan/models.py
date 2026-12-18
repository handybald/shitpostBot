"""Typed ContentPlan and Scene Pydantic v2 models (BOT-019 / DEC-037)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from src.content_plan.image_prompts import find_text_terms, is_generic_phrase
from src.utils.paths import asset_root as get_default_asset_root

FRAME_RATE: Literal[30] = 30
VIDEO_WIDTH: Literal[1080] = 1080
VIDEO_HEIGHT: Literal[1920] = 1920
MIN_DURATION_SEC: float = 10.0
MAX_DURATION_SEC: float = 15.0
MIN_SCENES: int = 1
MAX_PUNCHLINE_WORDS: int = 6
CaptionStyle = Literal["default", "edit"]
MAX_SCENES: int = 4
FRAME_TOLERANCE_SEC: float = 1.0 / 30.0
_FLOAT_EPS: float = 1e-9

Language = Literal["tr", "en"]
AssetSource = Literal["mflux", "local", "ai_video"]
MotionPreset = Literal[
    "push_in",
    "pull_out",
    "pan_left",
    "pan_right",
    "parallax",
    "static",
]
Transition = Literal["cut", "fade", "flash"]
ColorGrade = Literal[
    "neutral",
    "high_contrast",
    "cinematic_dark",
    "warm_film",
    "cold_noir",
    "monochrome",
    "vibrant",
]


def _resolve_asset_root(info: ValidationInfo) -> Path:
    """Resolve the canonical ``asset_root`` from validation context or config."""
    context = info.context
    if isinstance(context, dict) and context.get("asset_root") is not None:
        raw_root = Path(context["asset_root"]).expanduser()
    else:
        raw_root = get_default_asset_root().expanduser()
    return raw_root.resolve(strict=False)


def validate_path_within_asset_root(raw_path: str, root: Path) -> str:
    """Verify ``raw_path`` resolves strictly inside ``root`` (DEC-037).

    Blocks empty/whitespace strings, null bytes, ``..`` traversal segments,
    external absolute paths, symlink escapes (files, directories, broken
    symlinks, symlink loops), and ``root`` itself. Returns ``raw_path``
    unchanged so relative paths remain portable across Macs.
    """
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError("Asset path must be a non-empty string")
    if "\x00" in raw_path:
        raise ValueError("Asset path must not contain null bytes")

    raw_candidate = Path(raw_path)
    if ".." in raw_candidate.parts:
        raise ValueError(f"Asset path must not contain '..' traversal segments: {raw_path!r}")

    candidate_input = raw_candidate.expanduser()
    if ".." in candidate_input.parts:
        raise ValueError(f"Asset path must not contain '..' traversal segments: {raw_path!r}")

    try:
        resolved_root = Path(root).expanduser().resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Failed to resolve asset_root {root!r}: {exc}") from exc

    candidate = (
        candidate_input if candidate_input.is_absolute() else (resolved_root / candidate_input)
    )

    try:
        resolved = candidate.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Failed to resolve asset path {raw_path!r}: {exc}") from exc

    if not resolved.is_relative_to(resolved_root):
        raise ValueError(
            f"Asset path {raw_path!r} resolves outside asset_root {str(resolved_root)!r}"
        )
    if resolved == resolved_root:
        raise ValueError(
            f"Asset path {raw_path!r} resolves to asset_root itself, not a file inside it"
        )

    return raw_path


def _reject_blank(value: str, field_name: str) -> str:
    if not value.strip():
        raise ValueError(f"{field_name} must not be blank or whitespace-only")
    return value


class Scene(BaseModel):
    """Single ordered scene within a deterministic vertical reel ContentPlan."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    scene_id: str = Field(..., min_length=1)
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., gt=0.0)
    duration_sec: float = Field(..., gt=0.0)
    visual_prompt: str = Field(..., min_length=1)
    negative_prompt: str = Field(default="")
    asset_source: AssetSource
    asset_path: Optional[str] = Field(default=None)
    motion_preset: MotionPreset
    transition: Transition
    color_grade: ColorGrade = Field(default="neutral")
    on_screen_text: Optional[str] = Field(default=None)

    @field_validator("scene_id", "visual_prompt")
    @classmethod
    def _validate_non_blank(cls, value: str, info: ValidationInfo) -> str:
        return _reject_blank(value, info.field_name or "field")

    @field_validator("asset_path")
    @classmethod
    def _validate_asset_path(cls, value: Optional[str], info: ValidationInfo) -> Optional[str]:
        if value is None:
            return None
        return validate_path_within_asset_root(value, _resolve_asset_root(info))

    @model_validator(mode="after")
    def _validate_timing(self) -> Scene:
        if self.end_sec <= self.start_sec:
            raise ValueError(
                f"Scene {self.scene_id!r} must satisfy end_sec > start_sec "
                f"(got start_sec={self.start_sec}, end_sec={self.end_sec})"
            )
        span = self.end_sec - self.start_sec
        if abs(span - self.duration_sec) > FRAME_TOLERANCE_SEC + _FLOAT_EPS:
            raise ValueError(
                f"Scene {self.scene_id!r} duration_sec ({self.duration_sec:.6f} s) "
                f"differs from end_sec - start_sec ({span:.6f} s) by more than 1/30 s"
            )
        return self


class VisualAnchor(BaseModel):
    """Shared look carried into every scene prompt of one reel (BOT-036)."""

    model_config = ConfigDict(extra="forbid")

    subject: str = Field(..., min_length=1)
    palette: str = Field(..., min_length=1)
    lighting: str = Field(..., min_length=1)
    style: str = Field(..., min_length=1)

    @field_validator("subject", "palette", "lighting", "style")
    @classmethod
    def _validate_field(cls, value: str, info: ValidationInfo) -> str:
        name = f"visual_anchor.{info.field_name}"
        value = _reject_blank(value, name).strip()
        text_terms = find_text_terms(value)
        if text_terms:
            raise ValueError(f"{name} must not request readable text (found {text_terms!r})")
        if info.field_name == "subject":
            if len(value.split()) < 2:
                raise ValueError(f"{name} must describe a concrete subject in at least 2 words")
            if is_generic_phrase(value):
                raise ValueError(f"{name} {value!r} is generic; name a concrete recurring subject")
        return value


class ContentPlan(BaseModel):
    """Shared typed contract between Python planning/asset generation and Remotion."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    plan_id: str = Field(..., min_length=1)
    language: Language
    duration_sec: float = Field(..., ge=MIN_DURATION_SEC, le=MAX_DURATION_SEC)
    fps: Literal[30] = Field(default=FRAME_RATE)
    width: Literal[1080] = Field(default=VIDEO_WIDTH)
    height: Literal[1920] = Field(default=VIDEO_HEIGHT)
    seed: int = Field(..., ge=0)
    scenes: list[Scene] = Field(..., min_length=MIN_SCENES, max_length=MAX_SCENES)
    caption_style: CaptionStyle = Field(default="default")
    punchline_words: Optional[list[str]] = Field(default=None, min_length=1, max_length=MAX_PUNCHLINE_WORDS)
    hook: str = Field(..., min_length=1)
    caption: str = Field(..., min_length=1)
    music_path: Optional[str] = Field(default=None)
    voiceover_text: Optional[str] = Field(default=None)
    voiceover_audio_path: Optional[str] = Field(default=None)
    accessibility_description: Optional[str] = Field(default=None)
    visual_anchor: Optional[VisualAnchor] = Field(default=None)

    @field_validator("punchline_words")
    @classmethod
    def _validate_punchline_words(cls, value):
        if value is None:
            return None
        words = [word.strip() for word in value]
        if any(not word or len(word.split()) != 1 for word in words):
            raise ValueError("punchline_words must contain individual non-blank words")
        return words

    @field_validator("plan_id", "hook", "caption")
    @classmethod
    def _validate_non_blank(cls, value: str, info: ValidationInfo) -> str:
        return _reject_blank(value, info.field_name or "field")

    @field_validator("seed", mode="before")
    @classmethod
    def _reject_bool_seed(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("seed must be an integer, not bool")
        return value

    @field_validator("music_path", "voiceover_audio_path")
    @classmethod
    def _validate_media_paths(cls, value: Optional[str], info: ValidationInfo) -> Optional[str]:
        if value is None:
            return None
        return validate_path_within_asset_root(value, _resolve_asset_root(info))

    @model_validator(mode="after")
    def _validate_timeline(self) -> ContentPlan:
        seen_ids: set[str] = set()
        for scene in self.scenes:
            if scene.scene_id in seen_ids:
                raise ValueError(f"Duplicate scene_id: {scene.scene_id!r}")
            seen_ids.add(scene.scene_id)

        if abs(self.scenes[0].start_sec) > _FLOAT_EPS:
            raise ValueError(
                f"First scene must start at 0.0 s (got start_sec={self.scenes[0].start_sec})"
            )

        for prev, curr in zip(self.scenes, self.scenes[1:]):
            if curr.start_sec < prev.start_sec:
                raise ValueError(
                    f"Scenes are out of order: {curr.scene_id!r} starts at {curr.start_sec} s "
                    f"before {prev.scene_id!r} at {prev.start_sec} s"
                )
            if curr.start_sec < prev.end_sec - _FLOAT_EPS:
                raise ValueError(
                    f"Scenes overlap: {curr.scene_id!r} starts at {curr.start_sec} s "
                    f"before {prev.scene_id!r} ends at {prev.end_sec} s"
                )
            if curr.start_sec - prev.end_sec > FRAME_TOLERANCE_SEC + _FLOAT_EPS:
                raise ValueError(
                    f"Gap between scenes exceeds 1/30 s: {prev.scene_id!r} ends at "
                    f"{prev.end_sec} s and {curr.scene_id!r} starts at {curr.start_sec} s"
                )

        total_scene_duration = sum(scene.duration_sec for scene in self.scenes)
        if abs(total_scene_duration - self.duration_sec) > FRAME_TOLERANCE_SEC + _FLOAT_EPS:
            raise ValueError(
                f"Sum of scene durations ({total_scene_duration:.6f} s) differs from "
                f"plan duration_sec ({self.duration_sec:.6f} s) by more than 1/30 s"
            )

        final_end = self.scenes[-1].end_sec
        if abs(final_end - self.duration_sec) > FRAME_TOLERANCE_SEC + _FLOAT_EPS:
            raise ValueError(
                f"Final scene end_sec ({final_end:.6f} s) differs from "
                f"plan duration_sec ({self.duration_sec:.6f} s) by more than 1/30 s"
            )

        return self

    @classmethod
    def validate_with_asset_root(
        cls,
        data: Any,
        asset_root: Path | str,
    ) -> ContentPlan:
        """Validate a plan dict/model while confining asset paths to ``asset_root``."""
        return cls.model_validate(data, context={"asset_root": Path(asset_root)})
