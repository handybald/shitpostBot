"""ContentPlan and Scene contract models and JSON Schema exporter (BOT-019)."""

from __future__ import annotations

from src.content_plan.models import (
    AssetSource,
    CaptionStyle,
    MAX_PUNCHLINE_WORDS,
    ColorGrade,
    ContentPlan,
    FRAME_RATE,
    FRAME_TOLERANCE_SEC,
    Language,
    MAX_DURATION_SEC,
    MAX_SCENES,
    MIN_DURATION_SEC,
    MIN_SCENES,
    MotionPreset,
    Scene,
    Transition,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
    validate_path_within_asset_root,
)
from src.content_plan.schema import (
    DEFAULT_SCHEMA_PATH,
    SCHEMA_DRAFT_2020_12,
    SCHEMA_ID,
    build_content_plan_schema,
    export_content_plan_schema,
    render_content_plan_schema_json,
)

__all__ = [
    "AssetSource",
    "CaptionStyle",
    "MAX_PUNCHLINE_WORDS",
    "ColorGrade",
    "ContentPlan",
    "DEFAULT_SCHEMA_PATH",
    "FRAME_RATE",
    "FRAME_TOLERANCE_SEC",
    "Language",
    "MAX_DURATION_SEC",
    "MAX_SCENES",
    "MIN_DURATION_SEC",
    "MIN_SCENES",
    "MotionPreset",
    "SCHEMA_DRAFT_2020_12",
    "SCHEMA_ID",
    "Scene",
    "Transition",
    "VIDEO_HEIGHT",
    "VIDEO_WIDTH",
    "build_content_plan_schema",
    "export_content_plan_schema",
    "render_content_plan_schema_json",
    "validate_path_within_asset_root",
]
