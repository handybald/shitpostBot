"""Unit tests for ContentPlan and Scene Pydantic v2 models and JSON Schema export (BOT-019)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, get_args

import pytest
from pydantic import ValidationError

import src.content_plan.models as models_module
from src.content_plan import (
    AssetSource,
    ColorGrade,
    ContentPlan,
    DEFAULT_SCHEMA_PATH,
    FRAME_TOLERANCE_SEC,
    Language,
    MotionPreset,
    SCHEMA_DRAFT_2020_12,
    SCHEMA_ID,
    Scene,
    Transition,
    build_content_plan_schema,
    export_content_plan_schema,
    render_content_plan_schema_json,
)


def _make_scene(
    scene_id: str,
    start_sec: float,
    end_sec: float,
    *,
    duration_sec: float | None = None,
    visual_prompt: str = "dramatic moody alleyway at night, vertical 9:16 composition",
    negative_prompt: str = "watermark, blurry text",
    asset_source: str = "mflux",
    asset_path: str | None = None,
    motion_preset: str = "push_in",
    transition: str = "cut",
    color_grade: str = "cinematic_dark",
    on_screen_text: str | None = "Wait for it...",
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


def _make_plan(
    *,
    plan_id: str = "plan-2026-001",
    language: str = "en",
    duration_sec: float = 12.0,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    seed: int = 42,
    scenes: list[dict[str, Any]] | None = None,
    hook: str = "You won't believe this plot twist",
    caption: str = "Late night reality check #shorts",
    music_path: str | None = None,
    voiceover_text: str | None = None,
    voiceover_audio_path: str | None = None,
    accessibility_description: str | None = None,
) -> dict[str, Any]:
    if scenes is None:
        half = duration_sec / 2.0
        scenes = [
            _make_scene("scene-1", 0.0, half, transition="fade"),
            _make_scene("scene-2", half, duration_sec, motion_preset="pan_right", transition="cut"),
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
# Valid plans (en, tr, nullable fields, in-root paths, tolerances, enums)
# ---------------------------------------------------------------------------


def test_valid_en_two_scene_min_duration_and_four_scene_max_duration(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    plan_min = ContentPlan.validate_with_asset_root(
        _make_plan(
            plan_id="plan-en-10s",
            language="en",
            duration_sec=10.0,
            scenes=[
                _make_scene("s1", 0.0, 5.0),
                _make_scene("s2", 5.0, 10.0),
            ],
        ),
        root,
    )
    assert plan_min.language == "en"
    assert plan_min.duration_sec == 10.0
    assert len(plan_min.scenes) == 2
    assert (plan_min.fps, plan_min.width, plan_min.height) == (30, 1080, 1920)

    plan_max = ContentPlan.validate_with_asset_root(
        _make_plan(
            plan_id="plan-en-15s",
            language="en",
            duration_sec=15.0,
            scenes=[
                _make_scene("s1", 0.0, 3.5),
                _make_scene("s2", 3.5, 7.5),
                _make_scene("s3", 7.5, 11.0),
                _make_scene("s4", 11.0, 15.0),
            ],
        ),
        root,
    )
    assert plan_max.duration_sec == 15.0
    assert len(plan_max.scenes) == 4


def test_valid_tr_three_scene_plan_with_turkish_unicode(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    turkish_sample = "ğüşiöçİĞÜŞÖÇ — Gece yarısı İstanbul sokaklarında şaşırtıcı anlar"
    plan = ContentPlan.validate_with_asset_root(
        _make_plan(
            plan_id="plan-tr-001",
            language="tr",
            duration_sec=12.0,
            scenes=[
                _make_scene("s1", 0.0, 4.0, on_screen_text=f"Açılış: {turkish_sample}"),
                _make_scene("s2", 4.0, 8.0, on_screen_text="Gelişme: ışıklar söner"),
                _make_scene("s3", 8.0, 12.0, on_screen_text="Sonuç: sürpriz final"),
            ],
            hook=f"Şok eden detay: {turkish_sample}",
            caption=f"İstanbul geceleri #keşfet {turkish_sample}",
            voiceover_text=f"Dış ses: {turkish_sample}",
            accessibility_description=f"Betimleme: {turkish_sample}",
        ),
        root,
    )
    assert plan.language == "tr"
    assert "ğüşiöçİĞÜŞÖÇ" in plan.hook
    assert "ğüşiöçİĞÜŞÖÇ" in plan.caption
    assert plan.scenes[0].on_screen_text is not None
    assert "ğüşiöçİĞÜŞÖÇ" in plan.scenes[0].on_screen_text
    assert plan.voiceover_text is not None and "ğüşiöçİĞÜŞÖÇ" in plan.voiceover_text
    assert (
        plan.accessibility_description is not None
        and "ğüşiöçİĞÜŞÖÇ" in plan.accessibility_description
    )


def test_valid_plan_with_all_nullable_fields_none(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    plan = ContentPlan.validate_with_asset_root(
        _make_plan(
            scenes=[
                _make_scene("s1", 0.0, 6.0, asset_path=None, on_screen_text=None),
                _make_scene("s2", 6.0, 12.0, asset_path=None, on_screen_text=None),
            ],
            music_path=None,
            voiceover_text=None,
            voiceover_audio_path=None,
            accessibility_description=None,
        ),
        root,
    )
    assert plan.music_path is None
    assert plan.voiceover_text is None
    assert plan.voiceover_audio_path is None
    assert plan.accessibility_description is None
    assert all(s.asset_path is None and s.on_screen_text is None for s in plan.scenes)


def test_valid_plan_accepts_relative_absolute_and_in_root_symlink_paths(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    (root / "images").mkdir(parents=True)
    (root / "music").mkdir(parents=True)
    (root / "voice").mkdir(parents=True)

    img1 = root / "images" / "scene1.png"
    img1.write_bytes(b"png")
    img2_target = root / "images" / "scene2_real.png"
    img2_target.write_bytes(b"png")
    img2_symlink = root / "images" / "scene2_link.png"
    img2_symlink.symlink_to(img2_target)

    music_file = root / "music" / "track.mp3"
    music_file.write_bytes(b"mp3")
    voice_file = root / "voice" / "vo.wav"
    voice_file.write_bytes(b"wav")

    plan = ContentPlan.validate_with_asset_root(
        _make_plan(
            scenes=[
                _make_scene("s1", 0.0, 6.0, asset_path="images/scene1.png"),
                _make_scene("s2", 6.0, 12.0, asset_path="images/scene2_link.png"),
            ],
            music_path=str(music_file),
            voiceover_audio_path="voice/vo.wav",
        ),
        root,
    )
    assert plan.scenes[0].asset_path == "images/scene1.png"
    assert plan.scenes[1].asset_path == "images/scene2_link.png"
    assert plan.music_path == str(music_file)
    assert plan.voiceover_audio_path == "voice/vo.wav"


@pytest.mark.parametrize("delta", [FRAME_TOLERANCE_SEC, -FRAME_TOLERANCE_SEC])
def test_valid_plan_accepts_duration_sum_within_one_frame_tolerance(
    tmp_path: Path, delta: float
) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    end = 12.0 + delta
    plan = ContentPlan.validate_with_asset_root(
        _make_plan(
            duration_sec=12.0,
            scenes=[
                _make_scene("s1", 0.0, 6.0, duration_sec=6.0),
                _make_scene("s2", 6.0, end, duration_sec=6.0 + delta),
            ],
        ),
        root,
    )
    assert plan.duration_sec == 12.0


def test_all_supported_enum_values_accepted(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    for asset_source in get_args(AssetSource):
        plan = ContentPlan.validate_with_asset_root(
            _make_plan(
                scenes=[
                    _make_scene("s1", 0.0, 6.0, asset_source=asset_source),
                    _make_scene("s2", 6.0, 12.0, asset_source=asset_source),
                ]
            ),
            root,
        )
        assert plan.scenes[0].asset_source == asset_source

    for motion_preset in get_args(MotionPreset):
        plan = ContentPlan.validate_with_asset_root(
            _make_plan(
                scenes=[
                    _make_scene("s1", 0.0, 6.0, motion_preset=motion_preset),
                    _make_scene("s2", 6.0, 12.0, motion_preset=motion_preset),
                ]
            ),
            root,
        )
        assert plan.scenes[0].motion_preset == motion_preset

    for transition in get_args(Transition):
        plan = ContentPlan.validate_with_asset_root(
            _make_plan(
                scenes=[
                    _make_scene("s1", 0.0, 6.0, transition=transition),
                    _make_scene("s2", 6.0, 12.0, transition=transition),
                ]
            ),
            root,
        )
        assert plan.scenes[0].transition == transition

    for color_grade in get_args(ColorGrade):
        plan = ContentPlan.validate_with_asset_root(
            _make_plan(
                scenes=[
                    _make_scene("s1", 0.0, 6.0, color_grade=color_grade),
                    _make_scene("s2", 6.0, 12.0, color_grade=color_grade),
                ]
            ),
            root,
        )
        assert plan.scenes[0].color_grade == color_grade


def test_model_validate_json_round_trip(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    original = ContentPlan.validate_with_asset_root(
        _make_plan(
            scenes=[
                _make_scene("s1", 0.0, 6.0, asset_path="frames/s1.png"),
                _make_scene("s2", 6.0, 12.0, asset_path="frames/s2.png"),
            ],
            music_path="audio/bg.mp3",
            voiceover_audio_path="audio/vo.wav",
        ),
        root,
    )
    payload_json = original.model_dump_json()
    restored = ContentPlan.model_validate_json(payload_json, context={"asset_root": root})
    assert restored == original


# ---------------------------------------------------------------------------
# Field and timeline rejections
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_language", ["de", "", "TR", "EN", "fr"])
def test_rejects_invalid_language(tmp_path: Path, bad_language: str) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(_make_plan(language=bad_language), tmp_path)


@pytest.mark.parametrize("bad_duration", [9.99, 0.0, -1.0, 15.01, float("nan"), float("inf"), float("-inf")])
def test_rejects_invalid_duration_sec(tmp_path: Path, bad_duration: float) -> None:
    payload = _make_plan(
        duration_sec=bad_duration,
        scenes=[
            _make_scene("s1", 0.0, 5.0),
            _make_scene("s2", 5.0, 10.0),
        ],
    )
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(payload, tmp_path)


@pytest.mark.parametrize(
    "overrides",
    [
        {"fps": 24},
        {"fps": 60},
        {"width": 720},
        {"height": 1280},
    ],
)
def test_rejects_invalid_video_geometry_or_fps(
    tmp_path: Path, overrides: dict[str, int]
) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(_make_plan(**overrides), tmp_path)


@pytest.mark.parametrize("bad_seed", [-1, True, False])
def test_rejects_invalid_seed(tmp_path: Path, bad_seed: Any) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(_make_plan(seed=bad_seed), tmp_path)


def test_rejects_scene_count_below_min_or_above_max(tmp_path: Path) -> None:
    # 0 scenes
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(_make_plan(scenes=[]), tmp_path)

    # Single-shot plans are supported by BOT-034.
    ContentPlan.validate_with_asset_root(
        _make_plan(duration_sec=10.0, scenes=[_make_scene("s1", 0.0, 10.0)]), tmp_path,
    )

    # 5 scenes
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=15.0,
                scenes=[
                    _make_scene(f"s{i}", float(i * 3), float((i + 1) * 3)) for i in range(5)
                ],
            ),
            tmp_path,
        )


def test_rejects_duplicate_scene_ids(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="Duplicate scene_id"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("dup", 0.0, 6.0),
                    _make_scene("dup", 6.0, 12.0),
                ],
            ),
            tmp_path,
        )


@pytest.mark.parametrize("field_name", ["plan_id", "hook", "caption"])
@pytest.mark.parametrize("blank_value", ["", "   ", "\t\n"])
def test_rejects_blank_plan_text_fields(
    tmp_path: Path, field_name: str, blank_value: str
) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(_make_plan(**{field_name: blank_value}), tmp_path)


@pytest.mark.parametrize("field_name", ["scene_id", "visual_prompt"])
@pytest.mark.parametrize("blank_value", ["", "   ", "\n\t"])
def test_rejects_blank_scene_text_fields(
    tmp_path: Path, field_name: str, blank_value: str
) -> None:
    scene = _make_scene("s1", 0.0, 6.0)
    scene[field_name] = blank_value
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _make_plan(scenes=[scene, _make_scene("s2", 6.0, 12.0)]),
            tmp_path,
        )


@pytest.mark.parametrize("bad_duration", [0.0, -2.0])
def test_rejects_non_positive_scene_duration(tmp_path: Path, bad_duration: float) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.0, 6.0, duration_sec=bad_duration),
                    _make_scene("s2", 6.0, 12.0, duration_sec=6.0),
                ],
            ),
            tmp_path,
        )


def test_rejects_scene_end_before_or_equal_start_and_span_mismatch(tmp_path: Path) -> None:
    # end_sec == start_sec
    with pytest.raises(ValidationError):
        Scene.model_validate(
            _make_scene("s1", 3.0, 3.0, duration_sec=1.0),
            context={"asset_root": tmp_path},
        )

    # end_sec < start_sec
    with pytest.raises(ValidationError):
        Scene.model_validate(
            _make_scene("s1", 5.0, 4.0, duration_sec=1.0),
            context={"asset_root": tmp_path},
        )

    # abs((end_sec - start_sec) - duration_sec) > 1/30
    with pytest.raises(ValidationError):
        Scene.model_validate(
            _make_scene("s1", 0.0, 6.0, duration_sec=6.05),
            context={"asset_root": tmp_path},
        )


def test_rejects_first_scene_not_starting_at_zero(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="start at 0.0"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.5, 6.5, duration_sec=6.0),
                    _make_scene("s2", 6.5, 12.5, duration_sec=6.0),
                ],
            ),
            tmp_path,
        )


def test_rejects_overlapping_scenes(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="overlap"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.0, 6.0, duration_sec=6.0),
                    _make_scene("s2", 5.5, 12.0, duration_sec=6.5),
                ],
            ),
            tmp_path,
        )


def test_rejects_out_of_order_scenes(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 6.0, 12.0, duration_sec=6.0),
                    _make_scene("s2", 0.0, 6.0, duration_sec=6.0),
                ],
            ),
            tmp_path,
        )

    # First scene starts at 0.0, third scene jumps backwards before second scene
    with pytest.raises(ValidationError, match="out of order"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.0, 4.0, duration_sec=4.0),
                    _make_scene("s2", 4.0, 8.0, duration_sec=4.0),
                    _make_scene("s3", 3.0, 7.0, duration_sec=4.0),
                ],
            ),
            tmp_path,
        )


def test_rejects_gap_between_scenes_exceeding_one_frame(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="Gap between scenes"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.0, 5.0, duration_sec=5.0),
                    _make_scene("s2", 6.0, 12.0, duration_sec=6.0),
                ],
            ),
            tmp_path,
        )


@pytest.mark.parametrize("delta", [0.05, -0.05])
def test_rejects_duration_sum_mismatch_exceeding_one_frame(
    tmp_path: Path, delta: float
) -> None:
    end = 12.0 + delta
    with pytest.raises(ValidationError, match="Sum of scene durations"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.0, 6.0, duration_sec=6.0),
                    _make_scene("s2", 6.0, end, duration_sec=6.0 + delta),
                ],
            ),
            tmp_path,
        )


def test_rejects_final_scene_end_mismatch_even_when_duration_sum_matches(
    tmp_path: Path,
) -> None:
    # Each scene satisfies abs((end - start) - duration) <= 1/30, and durations sum to 12.0,
    # but cumulative drift pushes final end_sec to 12.05 (> 1/30 past plan duration_sec).
    with pytest.raises(ValidationError, match="Final scene end_sec"):
        ContentPlan.validate_with_asset_root(
            _make_plan(
                duration_sec=12.0,
                scenes=[
                    _make_scene("s1", 0.0, 6.025, duration_sec=6.0),
                    _make_scene("s2", 6.025, 12.05, duration_sec=6.0),
                ],
            ),
            tmp_path,
        )


@pytest.mark.parametrize(
    ("field_name", "bad_value"),
    [
        ("asset_source", "pexels"),
        ("motion_preset", "spin_360"),
        ("transition", "wipe_star"),
        ("color_grade", "sepia_vhs"),
    ],
)
def test_rejects_invalid_scene_enums(
    tmp_path: Path, field_name: str, bad_value: str
) -> None:
    scene = _make_scene("s1", 0.0, 6.0)
    scene[field_name] = bad_value
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _make_plan(scenes=[scene, _make_scene("s2", 6.0, 12.0)]),
            tmp_path,
        )


def test_rejects_unknown_extra_fields_on_plan_and_scene(tmp_path: Path) -> None:
    plan_with_extra = _make_plan()
    plan_with_extra["video_search_terms"] = ["city", "night"]
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(plan_with_extra, tmp_path)

    scene_with_extra = _make_scene("s1", 0.0, 6.0)
    scene_with_extra["video_search_terms"] = ["alley"]
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _make_plan(scenes=[scene_with_extra, _make_scene("s2", 6.0, 12.0)]),
            tmp_path,
        )


# ---------------------------------------------------------------------------
# Path containment security rejections (DEC-037)
# ---------------------------------------------------------------------------


def _plan_with_path_field(field_target: str, path_value: str) -> dict[str, Any]:
    if field_target == "scene.asset_path":
        return _make_plan(
            scenes=[
                _make_scene("s1", 0.0, 6.0, asset_path=path_value),
                _make_scene("s2", 6.0, 12.0),
            ]
        )
    if field_target == "music_path":
        return _make_plan(music_path=path_value)
    if field_target == "voiceover_audio_path":
        return _make_plan(voiceover_audio_path=path_value)
    raise AssertionError(f"Unexpected target: {field_target}")


@pytest.mark.parametrize(
    "field_target",
    ["scene.asset_path", "music_path", "voiceover_audio_path"],
)
@pytest.mark.parametrize(
    "bad_path",
    [
        "../secret.png",
        "../../etc/passwd",
        "subdir/../../escape.png",
        "subdir/../still_blocked.png",
    ],
)
def test_rejects_relative_parent_traversal(
    tmp_path: Path, field_target: str, bad_path: str
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field(field_target, bad_path),
            root,
        )


@pytest.mark.parametrize(
    "field_target",
    ["scene.asset_path", "music_path", "voiceover_audio_path"],
)
def test_rejects_external_absolute_paths(tmp_path: Path, field_target: str) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.png"
    outside_file.write_bytes(b"secret")

    for external in ("/etc/passwd", str(outside_file)):
        with pytest.raises(ValidationError):
            ContentPlan.validate_with_asset_root(
                _plan_with_path_field(field_target, external),
                root,
            )


@pytest.mark.parametrize(
    "field_target",
    ["scene.asset_path", "music_path", "voiceover_audio_path"],
)
def test_rejects_symlink_file_escape_outside_asset_root(
    tmp_path: Path, field_target: str
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    outside_file = tmp_path / "outside.bin"
    outside_file.write_bytes(b"secret")

    escape_link = root / "innocent.bin"
    escape_link.symlink_to(outside_file)

    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field(field_target, "innocent.bin"),
            root,
        )


def test_rejects_symlinked_directory_escape_outside_asset_root(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "image.png").write_bytes(b"secret")

    (root / "escape_dir").symlink_to(outside_dir)

    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field("scene.asset_path", "escape_dir/image.png"),
            root,
        )


def test_rejects_broken_symlink_targeting_outside_asset_root(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    nonexistent_outside = tmp_path / "does_not_exist" / "secret.png"

    (root / "broken_escape.png").symlink_to(nonexistent_outside)

    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field("scene.asset_path", "broken_escape.png"),
            root,
        )


def test_rejects_symlink_loop_inside_asset_root(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    loop_a = root / "loop_a.png"
    loop_b = root / "loop_b.png"
    loop_a.symlink_to(loop_b)
    loop_b.symlink_to(loop_a)

    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field("scene.asset_path", "loop_a.png"),
            root,
        )


@pytest.mark.parametrize("bad_path", ["", "   ", "frames/img\x00.png", "."])
def test_rejects_empty_null_byte_and_root_directory_paths(
    tmp_path: Path, bad_path: str
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field("scene.asset_path", bad_path),
            root,
        )


def test_rejects_absolute_asset_root_directory_itself(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root(
            _plan_with_path_field("scene.asset_path", str(root)),
            root,
        )


def test_default_asset_root_fallback_when_no_context_provided(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "configured_assets"
    root.mkdir()
    monkeypatch.setattr(models_module, "get_default_asset_root", lambda: root)

    valid = ContentPlan.model_validate(
        _make_plan(
            scenes=[
                _make_scene("s1", 0.0, 6.0, asset_path="frames/ok.png"),
                _make_scene("s2", 6.0, 12.0),
            ]
        )
    )
    assert valid.scenes[0].asset_path == "frames/ok.png"

    with pytest.raises(ValidationError):
        ContentPlan.model_validate(
            _make_plan(
                scenes=[
                    _make_scene("s1", 0.0, 6.0, asset_path="../escape.png"),
                    _make_scene("s2", 6.0, 12.0),
                ]
            )
        )


# ---------------------------------------------------------------------------
# JSON Schema export and Draft 2020-12 structural tests
# ---------------------------------------------------------------------------


def _collect_refs(node: Any) -> list[str]:
    refs: list[str] = []
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str):
            refs.append(node["$ref"])
        for value in node.values():
            refs.extend(_collect_refs(value))
    elif isinstance(node, list):
        for item in node:
            refs.extend(_collect_refs(item))
    return refs


def test_schema_render_is_deterministic() -> None:
    first = render_content_plan_schema_json()
    second = render_content_plan_schema_json()
    assert first == second
    assert first.endswith("\n")


def test_export_content_plan_schema_writes_valid_utf8_json(tmp_path: Path) -> None:
    out_file = tmp_path / "nested" / "content_plan.schema.json"
    written_path = export_content_plan_schema(out_file)
    assert written_path == out_file
    content = out_file.read_text(encoding="utf-8")
    assert content == render_content_plan_schema_json()
    parsed = json.loads(content)
    assert parsed == build_content_plan_schema()


def test_checked_in_schema_file_matches_rendered_output_byte_for_byte() -> None:
    assert DEFAULT_SCHEMA_PATH.is_file(), f"Missing exported schema at {DEFAULT_SCHEMA_PATH}"
    checked_in = DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8")
    assert checked_in == render_content_plan_schema_json()


def test_schema_draft_2020_12_structure_and_constraints() -> None:
    schema = json.loads(DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8"))

    assert schema["$schema"] == SCHEMA_DRAFT_2020_12
    assert schema["$id"] == SCHEMA_ID
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False

    props = schema["properties"]
    assert props["language"]["enum"] == list(get_args(Language))
    assert props["duration_sec"]["minimum"] == 10.0
    assert props["duration_sec"]["maximum"] == 15.0
    assert props["fps"]["const"] == 30
    assert props["width"]["const"] == 1080
    assert props["height"]["const"] == 1920
    assert props["seed"]["minimum"] == 0
    assert props["scenes"]["minItems"] == 1
    assert props["scenes"]["maxItems"] == 4

    defs = schema["$defs"]
    for ref in _collect_refs(schema):
        assert ref.startswith("#/$defs/"), f"Unexpected $ref target: {ref}"
        def_name = ref.removeprefix("#/$defs/")
        assert def_name in defs, f"Unresolved $ref target: {ref}"

    scene_schema = defs["Scene"]
    assert scene_schema["type"] == "object"
    assert scene_schema["additionalProperties"] is False
    scene_props = scene_schema["properties"]
    assert scene_props["asset_source"]["enum"] == list(get_args(AssetSource))
    assert scene_props["motion_preset"]["enum"] == list(get_args(MotionPreset))
    assert scene_props["transition"]["enum"] == list(get_args(Transition))
    assert scene_props["color_grade"]["enum"] == list(get_args(ColorGrade))


def test_single_shot_edit_contract(tmp_path):
    data = _make_plan(duration_sec=10, scenes=[_make_scene("single", 0, 10)])
    data.update(caption_style="edit", punchline_words=[" YOU ", "OPEN", "THE", "THROTTLE."])
    plan = ContentPlan.validate_with_asset_root(data, tmp_path)
    assert plan.punchline_words == ["YOU", "OPEN", "THE", "THROTTLE."]
    assert plan.caption_style == "edit"
    for invalid in ([], ["x"] * 7, [" "], ["two words"]):
        with pytest.raises(ValidationError):
            ContentPlan.validate_with_asset_root({**data, "punchline_words": invalid}, tmp_path)
    with pytest.raises(ValidationError):
        ContentPlan.validate_with_asset_root({**data, "caption_style": "other"}, tmp_path)


# ---------------------------------------------------------------------------
# BOT-036: optional visual_anchor
# ---------------------------------------------------------------------------

_ANCHOR = {
    "subject": "a lean man in a charcoal hoodie",
    "palette": "muted slate blue and warm amber",
    "lighting": "soft low-angle dawn light",
    "style": "photorealistic 35mm film photograph",
}


def test_plan_validates_with_and_without_visual_anchor() -> None:
    without = ContentPlan.model_validate(_make_plan())
    assert without.visual_anchor is None
    plan = ContentPlan.model_validate({**_make_plan(), "visual_anchor": dict(_ANCHOR)})
    assert plan.visual_anchor is not None
    assert plan.visual_anchor.model_dump() == _ANCHOR
    assert ContentPlan.model_validate_json(plan.model_dump_json()) == plan


@pytest.mark.parametrize(
    "mutation",
    [
        {"mood": "calm"},
        {"subject": "   "},
        {"palette": ""},
        {"lighting": " \t"},
        {"subject": "statue"},
        {"subject": "a cinematic moody statue"},
        {"style": "neon sign typography poster"},
    ],
)
def test_invalid_visual_anchor_rejected(mutation: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        ContentPlan.model_validate({**_make_plan(), "visual_anchor": {**_ANCHOR, **mutation}})


@pytest.mark.parametrize("missing", ["subject", "palette", "lighting", "style"])
def test_visual_anchor_requires_all_fields(missing: str) -> None:
    anchor = {key: value for key, value in _ANCHOR.items() if key != missing}
    with pytest.raises(ValidationError):
        ContentPlan.model_validate({**_make_plan(), "visual_anchor": anchor})
