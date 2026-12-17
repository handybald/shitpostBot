"""Offline unit tests for the Python Remotion renderer adapter (BOT-024).

All tests run without real Node.js, Remotion, FFmpeg, or network access using
fake executable shims and monkeypatched ``validate_reel``.
"""

from __future__ import annotations

import copy
import errno
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from src.content_plan.models import ContentPlan
from src.rendering import (
    QualityGateError,
    QualityGateResult,
    RenderError,
    RenderResult,
    render_plan,
    validate_reel,
)
from src.rendering.renderer import (
    AUDIO_BITRATE,
    AUDIO_SAMPLE_RATE,
    MASTER_LRA,
    MASTER_TARGET_LUFS,
    MASTER_TRUE_PEAK_DBTP,
    build_render_metadata,
    parse_loudnorm_json,
)
from src.utils.config_loader import Config


FIXED_GATE_METRICS: dict[str, Any] = {
    "width": 1080,
    "height": 1920,
    "fps": "30/1",
    "video_codec": "h264",
    "audio_codec": "aac",
    "duration_s": 12.0,
    "integrated_lufs": -14.0,
    "true_peak_dbtp": -1.2,
    "file_size": 4096,
}


def _make_fake_node(path: Path) -> Path:
    """Create a fake node/npx executable that logs argv + props and writes an MP4."""
    script = (
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "\n"
        "argv = sys.argv\n"
        "props_data = None\n"
        "output_path = None\n"
        "for arg in argv[1:]:\n"
        "    if arg.startswith('--props='):\n"
        "        props_file = Path(arg.split('=', 1)[1])\n"
        "        props_data = json.loads(props_file.read_text(encoding='utf-8'))\n"
        "    elif output_path is None and arg.endswith('.mp4'):\n"
        "        output_path = Path(arg)\n"
        "\n"
        "log_file = os.environ.get('FAKE_NODE_LOG')\n"
        "if log_file:\n"
        "    with open(log_file, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'argv': argv, 'props': props_data}) + '\\n')\n"
        "\n"
        "exit_code = int(os.environ.get('FAKE_NODE_EXIT_CODE', '0'))\n"
        "if exit_code != 0:\n"
        "    if output_path is not None:\n"
        "        output_path.write_bytes(b'partial-render-output')\n"
        "    sys.stderr.write(os.environ.get('FAKE_NODE_STDERR', 'boom\\n'))\n"
        "    sys.exit(exit_code)\n"
        "\n"
        "if output_path is not None:\n"
        "    output_path.write_bytes(b'fake-rendered-mp4-payload')\n"
    )
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)
    return path


def _make_fake_ffmpeg(path: Path) -> Path:
    """Create a fake ffmpeg executable supporting loudnorm pass 1 and pass 2."""
    script = (
        f"#!{sys.executable}\n"
        "import json, os, shutil, sys\n"
        "from pathlib import Path\n"
        "\n"
        "argv = sys.argv\n"
        "log_file = os.environ.get('FAKE_FFMPEG_LOG')\n"
        "if log_file:\n"
        "    with open(log_file, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(argv) + '\\n')\n"
        "\n"
        "is_null_pass = False\n"
        "for idx, token in enumerate(argv[1:], start=1):\n"
        "    if token == '-f' and idx + 1 < len(argv) and argv[idx + 1] == 'null':\n"
        "        is_null_pass = True\n"
        "        break\n"
        "\n"
        "if is_null_pass:\n"
        "    sys.stderr.write(\n"
        "        '[Parsed_loudnorm_0 @ 0x600001] \\n'\n"
        "        '{\\n'\n"
        "        '\\t\"input_i\" : \"-20.10\",\\n'\n"
        "        '\\t\"input_tp\" : \"-3.50\",\\n'\n"
        "        '\\t\"input_lra\" : \"5.00\",\\n'\n"
        "        '\\t\"input_thresh\" : \"-30.40\",\\n'\n"
        "        '\\t\"output_i\" : \"-14.01\",\\n'\n"
        "        '\\t\"output_tp\" : \"-1.00\",\\n'\n"
        "        '\\t\"output_lra\" : \"4.90\",\\n'\n"
        "        '\\t\"output_thresh\" : \"-24.10\",\\n'\n"
        "        '\\t\"normalization_type\" : \"dynamic\",\\n'\n"
        "        '\\t\"target_offset\" : \"0.20\"\\n'\n"
        "        '}\\n'\n"
        "    )\n"
        "    sys.exit(0)\n"
        "\n"
        "input_idx = argv.index('-i') + 1\n"
        "src = Path(argv[input_idx])\n"
        "dst = Path(argv[-1])\n"
        "shutil.copyfile(src, dst)\n"
    )
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)
    return path


def _make_valid_plan(
    *,
    plan_id: str = "plan-001",
    seed: int = 42,
    music_path: str | None = "music.m4a",
    asset_a: str = "a.jpg",
    asset_b: str = "b.jpg",
) -> dict[str, Any]:
    return {
        "plan_id": plan_id,
        "language": "en",
        "duration_sec": 12.0,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "seed": seed,
        "scenes": [
            {
                "scene_id": "scene-1",
                "start_sec": 0.0,
                "end_sec": 6.0,
                "duration_sec": 6.0,
                "visual_prompt": "neon alley at midnight, vertical 9:16",
                "negative_prompt": "blurry",
                "asset_source": "local",
                "asset_path": asset_a,
                "motion_preset": "push_in",
                "transition": "cut",
                "color_grade": "cinematic_dark",
                "on_screen_text": "First beat",
            },
            {
                "scene_id": "scene-2",
                "start_sec": 6.0,
                "end_sec": 12.0,
                "duration_sec": 6.0,
                "visual_prompt": "rainy rooftop overlooking skyline, vertical 9:16",
                "negative_prompt": "",
                "asset_source": "local",
                "asset_path": asset_b,
                "motion_preset": "pan_left",
                "transition": "fade",
                "color_grade": "warm_film",
                "on_screen_text": "Second beat",
            },
        ],
        "hook": "Watch until the drop",
        "caption": "Late night motion test #reels",
        "music_path": music_path,
        "voiceover_text": None,
        "voiceover_audio_path": None,
        "accessibility_description": "Two dark urban scenes with text overlays",
    }


@pytest.fixture()
def render_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (assets_dir / "a.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (assets_dir / "b.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (assets_dir / "music.m4a").write_bytes(b"fake-music-stream")

    out_dir = tmp_path / "out"
    out_dir.mkdir()

    renderer_dir = tmp_path / "renderer"
    cli_js = renderer_dir / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    cli_js.parent.mkdir(parents=True)
    cli_js.write_text("// fake remotion cli\n", encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_node = _make_fake_node(bin_dir / "fake-node")
    fake_ffmpeg = _make_fake_ffmpeg(bin_dir / "fake-ffmpeg")

    node_log = tmp_path / "node.jsonl"
    ffmpeg_log = tmp_path / "ffmpeg.jsonl"
    monkeypatch.setenv("FAKE_NODE_LOG", str(node_log))
    monkeypatch.setenv("FAKE_FFMPEG_LOG", str(ffmpeg_log))
    monkeypatch.delenv("FAKE_NODE_EXIT_CODE", raising=False)
    monkeypatch.delenv("FAKE_NODE_STDERR", raising=False)

    config = Config(
        {
            "tools": {
                "node_bin": str(fake_node),
                "npx_bin": str(fake_node),
                "ffmpeg_bin": str(fake_ffmpeg),
            },
            "paths": {
                "asset_root": str(assets_dir),
                "output_root": str(out_dir),
            },
        }
    )

    gate_calls: list[tuple[Path, float]] = []

    def _passing_gate(video_path: Path | str, expected_duration: float, *, config=None):
        gate_calls.append((Path(video_path), expected_duration))
        return QualityGateResult(passed=True, violations=[], metrics=dict(FIXED_GATE_METRICS))

    monkeypatch.setattr("src.rendering.renderer.validate_reel", _passing_gate)

    return {
        "assets_dir": assets_dir,
        "out_dir": out_dir,
        "renderer_dir": renderer_dir,
        "cli_js": cli_js,
        "fake_node": fake_node,
        "fake_ffmpeg": fake_ffmpeg,
        "node_log": node_log,
        "ffmpeg_log": ffmpeg_log,
        "config": config,
        "gate_calls": gate_calls,
    }


def _read_jsonl(path: Path) -> list[Any]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_happy_path_serialization_argv_mastering_and_promotion(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    real_run = subprocess.run
    captured_calls: list[tuple[Any, dict[str, Any]]] = []

    def _checked_run(*args, **kwargs):
        assert isinstance(args[0], list), f"argv must be a list, got {type(args[0])}"
        assert kwargs.get("shell") in (None, False)
        assert kwargs.get("capture_output") is True
        assert kwargs.get("text") is True
        assert kwargs.get("timeout") is not None
        captured_calls.append((args[0], kwargs))
        return real_run(*args, **kwargs)

    monkeypatch.setattr("src.rendering.renderer.subprocess.run", _checked_run)

    plan_dict = _make_valid_plan()
    expected_plan_dump = ContentPlan.validate_with_asset_root(
        plan_dict, render_env["assets_dir"]
    ).model_dump(mode="json")

    result = render_plan(
        plan_dict,
        config=render_env["config"],
        renderer_dir=render_env["renderer_dir"],
    )

    out_dir: Path = render_env["out_dir"].resolve()
    assets_dir: Path = render_env["assets_dir"].resolve()

    assert isinstance(result, RenderResult)
    assert result.video_path == out_dir / "plan-001.mp4"
    assert result.metadata_path == out_dir / "plan-001.render.json"
    assert result.video_path.is_file()
    assert result.metadata_path.is_file()
    assert result.gate.passed is True
    assert list(out_dir.glob(".tmp_*")) == []
    assert len(captured_calls) == 3

    # Verify props JSON and Remotion CLI argv
    node_entries = _read_jsonl(render_env["node_log"])
    assert len(node_entries) == 1
    # captions is always sent (empty when there is no voiceover) so the Remotion
    # fixture defaultProps captions never leak into real renders.
    assert node_entries[0]["props"] == {"plan": expected_plan_dump, "captions": []}

    node_argv = node_entries[0]["argv"]
    assert node_argv[0] == str(render_env["fake_node"])
    assert node_argv[1] == str(render_env["cli_js"].resolve())
    assert node_argv[2:5] == ["render", "src/index.ts", "Reel"]
    staging_render = Path(node_argv[5])
    assert staging_render.parent == out_dir
    assert staging_render.name.startswith(".tmp_plan-001_")
    assert staging_render.name.endswith(".render.mp4")
    assert node_argv[6].startswith("--props=")
    staging_props = Path(node_argv[6].split("=", 1)[1])
    assert staging_props.parent == out_dir
    assert staging_props.name.startswith(".tmp_plan-001_")
    assert node_argv[7] == f"--public-dir={assets_dir}"
    assert node_argv[8:] == [
        "--codec=h264",
        "--pixel-format=yuv420p",
        "--color-space=bt709",
        "--audio-codec=aac",
        "--enforce-audio-track",
    ]

    # Verify two-pass FFmpeg loudnorm mastering argv
    ffmpeg_calls = _read_jsonl(render_env["ffmpeg_log"])
    assert len(ffmpeg_calls) == 2

    pass1, pass2 = ffmpeg_calls
    for argv in (pass1, pass2):
        assert argv[argv.index("-i") - 2:argv.index("-i")] == ["-t", "12.000000"]
    assert pass1.count("-t") == 1
    assert pass2.count("-t") == 2
    assert pass2[-3:-1] == ["-t", "12.000000"]
    assert pass2.index("-af") < len(pass2) - 3
    assert pass1[0] == str(render_env["fake_ffmpeg"])
    assert pass1[pass1.index("-f") + 1] == "null"
    assert pass1[-1] == "-"
    pass1_af = pass1[pass1.index("-af") + 1]
    assert "loudnorm=I=-14" in pass1_af
    assert "TP=-1.5" in pass1_af
    assert "print_format=json" in pass1_af

    assert pass2[0] == str(render_env["fake_ffmpeg"])
    assert pass2[pass2.index("-c:v") + 1] == "copy"
    assert pass2[pass2.index("-c:a") + 1] == "aac"
    assert pass2[pass2.index("-b:a") + 1] == AUDIO_BITRATE
    assert pass2[pass2.index("-ar") + 1] == str(AUDIO_SAMPLE_RATE)
    assert pass2[pass2.index("-movflags") + 1] == "+faststart"
    pass2_af = pass2[pass2.index("-af") + 1]
    assert "loudnorm=I=-14" in pass2_af
    assert "TP=-1.5" in pass2_af
    assert "measured_I=-20.10" in pass2_af
    assert "measured_TP=-3.50" in pass2_af
    assert "measured_LRA=5.00" in pass2_af
    assert "measured_thresh=-30.40" in pass2_af
    assert "offset=0.20" in pass2_af
    assert "linear=true" in pass2_af

    # Verify quality gate was invoked on staged mastered file with expected duration
    assert len(render_env["gate_calls"]) == 1
    gated_path, gated_duration = render_env["gate_calls"][0]
    assert gated_path.parent == out_dir
    assert gated_path.name.endswith(".mastered.mp4")
    assert gated_duration == 12.0

    # Verify sidecar contents
    sidecar = json.loads(result.metadata_path.read_text(encoding="utf-8"))
    assert sidecar == result.metadata
    assert sidecar["schema_version"] == 1
    assert sidecar["plan_id"] == "plan-001"
    assert sidecar["seed"] == 42
    assert sidecar["video_file"] == "plan-001.mp4"
    assert sidecar["audio_mastering"] == {
        "target_lufs": MASTER_TARGET_LUFS,
        "true_peak_dbtp": MASTER_TRUE_PEAK_DBTP,
        "lra": MASTER_LRA,
        "codec": "aac",
        "bitrate": AUDIO_BITRATE,
        "sample_rate": AUDIO_SAMPLE_RATE,
        "video": "copy",
    }
    assert sidecar["quality_gate"] == FIXED_GATE_METRICS


def test_deterministic_sidecar_and_frame_ranges(render_env: dict[str, Any], tmp_path: Path):
    plan_dict = _make_valid_plan()
    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"

    first = render_plan(
        plan_dict,
        config=render_env["config"],
        output_root=out_a,
        renderer_dir=render_env["renderer_dir"],
    )
    second = render_plan(
        copy.deepcopy(plan_dict),
        config=render_env["config"],
        output_root=out_b,
        renderer_dir=render_env["renderer_dir"],
    )
    # Re-render into the same output directory to verify idempotent overwrite
    third = render_plan(
        plan_dict,
        config=render_env["config"],
        output_root=out_a,
        renderer_dir=render_env["renderer_dir"],
    )

    bytes_first = first.metadata_path.read_bytes()
    bytes_second = second.metadata_path.read_bytes()
    bytes_third = third.metadata_path.read_bytes()
    assert bytes_first == bytes_second == bytes_third

    assert first.metadata["total_frames"] == 360
    assert first.metadata["scenes"] == [
        {
            "scene_id": "scene-1",
            "start_frame": 0,
            "end_frame": 180,
            "motion_preset": "push_in",
            "transition": "cut",
            "color_grade": "cinematic_dark",
            "asset_path": "a.jpg",
        },
        {
            "scene_id": "scene-2",
            "start_frame": 180,
            "end_frame": 360,
            "motion_preset": "pan_left",
            "transition": "fade",
            "color_grade": "warm_film",
            "asset_path": "b.jpg",
        },
    ]

    # Half-up rounding check: 180.5 frames must round to 181 (matching JS Math.round),
    # whereas Python's round(180.5) would return 180.
    half_frame_sec = 180.5 / 30.0
    fractional_plan = _make_valid_plan()
    fractional_plan["scenes"][0]["end_sec"] = half_frame_sec
    fractional_plan["scenes"][0]["duration_sec"] = half_frame_sec
    fractional_plan["scenes"][1]["start_sec"] = half_frame_sec
    fractional_plan["scenes"][1]["duration_sec"] = 12.0 - half_frame_sec
    validated = ContentPlan.validate_with_asset_root(
        fractional_plan, render_env["assets_dir"]
    )
    meta = build_render_metadata(validated, FIXED_GATE_METRICS)
    assert meta["scenes"][0]["start_frame"] == 0
    assert meta["scenes"][0]["end_frame"] == 181
    assert meta["scenes"][1]["start_frame"] == 181
    assert meta["scenes"][1]["end_frame"] == 360


def test_mastering_duration_is_frame_aligned(render_env: dict[str, Any]):
    plan = _make_valid_plan()
    plan["duration_sec"] = 10.01
    plan["scenes"][1]["end_sec"] = 10.01
    plan["scenes"][1]["duration_sec"] = 4.01
    validated = ContentPlan.validate_with_asset_root(plan, render_env["assets_dir"])
    assert validated.duration_sec == 10.01

    render_plan(
        validated,
        config=render_env["config"],
        renderer_dir=render_env["renderer_dir"],
    )
    pass1, pass2 = _read_jsonl(render_env["ffmpeg_log"])
    for argv in (pass1, pass2):
        assert argv[argv.index("-i") - 2:argv.index("-i")] == ["-t", "10.000000"]
    assert pass2[-3:-1] == ["-t", "10.000000"]


def test_quality_gate_resolution_rejection_cleans_up(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    failed_gate = QualityGateResult(
        passed=False,
        violations=["resolution 720x1280 != required 1080x1920"],
        metrics={**FIXED_GATE_METRICS, "width": 720, "height": 1280},
    )
    monkeypatch.setattr(
        "src.rendering.renderer.validate_reel",
        lambda video_path, expected_duration, *, config=None: failed_gate,
    )

    with pytest.raises(QualityGateError) as exc_info:
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )

    assert exc_info.value.result.passed is False
    assert "720x1280" in str(exc_info.value)

    out_dir: Path = render_env["out_dir"]
    assert list(out_dir.glob(".tmp_*")) == []
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()


def test_quality_gate_lufs_rejection_cleans_up(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    failed_gate = QualityGateResult(
        passed=False,
        violations=["integrated loudness -18.0 LUFS outside [-15.5, -12.5]"],
        metrics={**FIXED_GATE_METRICS, "integrated_lufs": -18.0},
    )
    monkeypatch.setattr(
        "src.rendering.renderer.validate_reel",
        lambda video_path, expected_duration, *, config=None: failed_gate,
    )

    with pytest.raises(QualityGateError) as exc_info:
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )

    assert exc_info.value.result.passed is False
    assert "-18.0 LUFS" in str(exc_info.value)

    out_dir: Path = render_env["out_dir"]
    assert list(out_dir.glob(".tmp_*")) == []
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()


def test_renderer_nonzero_exit_raises_render_error_and_cleans_up(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("FAKE_NODE_EXIT_CODE", "1")
    monkeypatch.setenv("FAKE_NODE_STDERR", "rendering frame 10\nboom\n")

    with pytest.raises(RenderError) as exc_info:
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )

    assert not isinstance(exc_info.value, QualityGateError)
    assert "boom" in str(exc_info.value)
    assert exc_info.value.stderr_tail is not None
    assert "boom" in exc_info.value.stderr_tail

    out_dir: Path = render_env["out_dir"]
    assert list(out_dir.glob(".tmp_*")) == []
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()
    assert _read_jsonl(render_env["ffmpeg_log"]) == []


def test_missing_music_path_raises_before_any_subprocess(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    def _fail_if_called(*args, **kwargs):
        raise AssertionError(f"subprocess.run must not be called: {args!r}")

    monkeypatch.setattr("src.rendering.renderer.subprocess.run", _fail_if_called)

    with pytest.raises(RenderError, match="music_path"):
        render_plan(
            _make_valid_plan(music_path=None),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )


def test_parse_loudnorm_json_handles_noise_and_uses_last_object():
    stderr = (
        "[info] starting ffmpeg with {not valid json}\n"
        '{"input_i": "-99.0", "input_tp": "-99.0", "input_lra": "0.0", '
        '"input_thresh": "-99.0", "target_offset": "0.0"}\n'
        "[Parsed_loudnorm_0 @ 0x600001]\n"
        "{\n"
        '\t"input_i" : "-20.10",\n'
        '\t"input_tp" : "-3.50",\n'
        '\t"input_lra" : "5.00",\n'
        '\t"input_thresh" : "-30.40",\n'
        '\t"output_i" : "-14.01",\n'
        '\t"output_tp" : "-1.00",\n'
        '\t"output_lra" : "4.90",\n'
        '\t"output_thresh" : "-24.10",\n'
        '\t"normalization_type" : "dynamic",\n'
        '\t"target_offset" : "0.20"\n'
        "}\n"
        "[out#0/null @ 0x600002] trailing noise {ignored}\n"
    )
    parsed = parse_loudnorm_json(stderr)
    assert parsed == {
        "input_i": -20.10,
        "input_tp": -3.50,
        "input_lra": 5.00,
        "input_thresh": -30.40,
        "target_offset": 0.20,
    }


@pytest.mark.parametrize(
    "bad_stderr",
    [
        "no json block at all\n",
        "{not valid json}\n",
        json.dumps(
            {
                "input_i": "-inf",
                "input_tp": "-inf",
                "input_lra": "0.00",
                "input_thresh": "-inf",
                "target_offset": "inf",
            }
        ),
        json.dumps(
            {
                "input_i": "-20.0",
                "input_tp": "-3.0",
                "input_lra": "5.0",
                "input_thresh": "-30.0",
            }
        ),
        json.dumps(
            {
                "input_i": "nan",
                "input_tp": "-3.0",
                "input_lra": "5.0",
                "input_thresh": "-30.0",
                "target_offset": "0.1",
            }
        ),
    ],
    ids=["missing-block", "invalid-json", "neg-inf-silence", "missing-key", "nan-value"],
)
def test_parse_loudnorm_json_rejects_missing_or_unmeasurable(bad_stderr: str):
    with pytest.raises(RenderError):
        parse_loudnorm_json(bad_stderr)


@pytest.mark.parametrize(
    "bad_plan_id",
    [
        "bad/plan",
        "../escape",
        ".hidden",
        "has space",
        "a" * 129,
        "plan\n",
    ],
    ids=["slash", "traversal", "leading-dot", "space", "too-long", "newline"],
)
def test_invalid_plan_id_rejected_before_subprocess(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch, bad_plan_id: str
):
    def _fail_if_called(*args, **kwargs):
        raise AssertionError(f"subprocess.run must not be called: {args!r}")

    monkeypatch.setattr("src.rendering.renderer.subprocess.run", _fail_if_called)

    plan_dict = _make_valid_plan(plan_id=bad_plan_id)
    # Confirm the plan itself satisfies ContentPlan schema validation
    ContentPlan.validate_with_asset_root(plan_dict, render_env["assets_dir"])

    with pytest.raises(RenderError, match="plan_id"):
        render_plan(
            plan_dict,
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )


def test_absolute_asset_paths_rewritten_to_relative_posix(render_env: dict[str, Any]):
    assets_dir: Path = render_env["assets_dir"]
    plan_dict = _make_valid_plan(
        asset_a=str(assets_dir / "a.jpg"),
        asset_b=str(assets_dir / "b.jpg"),
        music_path=str(assets_dir / "music.m4a"),
    )

    result = render_plan(
        plan_dict,
        config=render_env["config"],
        renderer_dir=render_env["renderer_dir"],
    )

    node_entries = _read_jsonl(render_env["node_log"])
    props_plan = node_entries[0]["props"]["plan"]
    assert props_plan["music_path"] == "music.m4a"
    assert [s["asset_path"] for s in props_plan["scenes"]] == ["a.jpg", "b.jpg"]
    assert [s["asset_path"] for s in result.metadata["scenes"]] == ["a.jpg", "b.jpg"]


def test_npx_fallback_when_local_remotion_cli_absent(
    render_env: dict[str, Any], tmp_path: Path
):
    empty_renderer_dir = tmp_path / "renderer_no_node_modules"
    empty_renderer_dir.mkdir()

    render_plan(
        _make_valid_plan(),
        config=render_env["config"],
        renderer_dir=empty_renderer_dir,
    )

    node_entries = _read_jsonl(render_env["node_log"])
    assert len(node_entries) == 1
    assert node_entries[0]["argv"][:5] == [
        str(render_env["fake_node"]),
        "remotion",
        "render",
        "src/index.ts",
        "Reel",
    ]


def test_atomic_promotion_unlinks_video_if_sidecar_replace_fails(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    real_replace = os.replace
    calls = 0

    def _flaky_replace(src, dst):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated sidecar promotion failure")
        return real_replace(src, dst)

    monkeypatch.setattr("src.rendering.renderer.os.replace", _flaky_replace)

    with pytest.raises(RenderError, match="Failed to promote render metadata"):
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )

    out_dir: Path = render_env["out_dir"]
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()
    assert list(out_dir.glob(".tmp_*")) == []


def test_output_directory_creation_failure_raises_chained_render_error(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    blocked_output = tmp_path / "blocked_out"
    real_mkdir = Path.mkdir

    def _failing_mkdir(self: Path, *args, **kwargs):
        if self == blocked_output.resolve():
            raise PermissionError(errno.EACCES, "Permission denied", str(self))
        return real_mkdir(self, *args, **kwargs)

    def _fail_if_called(*args, **kwargs):
        raise AssertionError(f"subprocess.run must not be called: {args!r}")

    monkeypatch.setattr(Path, "mkdir", _failing_mkdir)
    monkeypatch.setattr("src.rendering.renderer.subprocess.run", _fail_if_called)

    with pytest.raises(RenderError, match="Failed to create output directory") as exc_info:
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            output_root=blocked_output,
            renderer_dir=render_env["renderer_dir"],
        )

    assert not isinstance(exc_info.value, QualityGateError)
    assert isinstance(exc_info.value.__cause__, PermissionError)


def test_staging_props_write_failure_raises_chained_render_error_and_cleans_up(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    real_write_text = Path.write_text

    def _failing_props_write(self: Path, *args, **kwargs):
        if self.name.endswith(".props.json"):
            raise OSError(errno.ENOSPC, "No space left on device", str(self))
        return real_write_text(self, *args, **kwargs)

    def _fail_if_called(*args, **kwargs):
        raise AssertionError(f"subprocess.run must not be called: {args!r}")

    monkeypatch.setattr(Path, "write_text", _failing_props_write)
    monkeypatch.setattr("src.rendering.renderer.subprocess.run", _fail_if_called)

    with pytest.raises(RenderError, match="Failed to write staging props") as exc_info:
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )

    assert not isinstance(exc_info.value, QualityGateError)
    assert isinstance(exc_info.value.__cause__, OSError)
    assert exc_info.value.__cause__.errno == errno.ENOSPC

    out_dir: Path = render_env["out_dir"]
    assert list(out_dir.glob(".tmp_*")) == []
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()


def test_staging_sidecar_write_failure_raises_chained_render_error_and_cleans_up(
    render_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
):
    real_write_text = Path.write_text

    def _failing_sidecar_write(self: Path, *args, **kwargs):
        if self.name.endswith(".render.json"):
            raise OSError(errno.ENOSPC, "No space left on device", str(self))
        return real_write_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", _failing_sidecar_write)

    with pytest.raises(RenderError, match="Failed to write staging render metadata") as exc_info:
        render_plan(
            _make_valid_plan(),
            config=render_env["config"],
            renderer_dir=render_env["renderer_dir"],
        )

    assert not isinstance(exc_info.value, QualityGateError)
    assert isinstance(exc_info.value.__cause__, OSError)
    assert exc_info.value.__cause__.errno == errno.ENOSPC

    out_dir: Path = render_env["out_dir"]
    assert list(out_dir.glob(".tmp_*")) == []
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()


def test_cleanup_attempts_all_artifacts_and_preserves_quality_gate_error_when_first_unlink_fails(
    render_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    failed_gate = QualityGateResult(
        passed=False,
        violations=["resolution 720x1280 != required 1080x1920"],
        metrics={**FIXED_GATE_METRICS, "width": 720, "height": 1280},
    )
    monkeypatch.setattr(
        "src.rendering.renderer.validate_reel",
        lambda video_path, expected_duration, *, config=None: failed_gate,
    )

    real_unlink = Path.unlink
    unlink_attempts: list[Path] = []
    out_dir: Path = render_env["out_dir"].resolve()

    def _flaky_unlink(self: Path, *args, **kwargs):
        if self.parent == out_dir and self.name.startswith(".tmp_"):
            unlink_attempts.append(self)
            if len(unlink_attempts) == 1:
                raise PermissionError(errno.EACCES, "Permission denied", str(self))
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", _flaky_unlink)

    with caplog.at_level(logging.WARNING, logger="src.rendering.renderer"):
        with pytest.raises(QualityGateError) as exc_info:
            render_plan(
                _make_valid_plan(),
                config=render_env["config"],
                renderer_dir=render_env["renderer_dir"],
            )

    assert exc_info.value.result.passed is False
    assert "720x1280" in str(exc_info.value)
    assert len(unlink_attempts) == 4
    assert unlink_attempts[0].name.endswith(".props.json")
    assert {p.name.split(".", 2)[2] for p in unlink_attempts} == {
        "props.json",
        "render.mp4",
        "mastered.mp4",
        "render.json",
    }

    # First artifact could not be unlinked, but all subsequent staging artifacts were removed
    remaining_tmp = list(out_dir.glob(".tmp_*"))
    assert remaining_tmp == [unlink_attempts[0]]
    assert not (out_dir / "plan-001.mp4").exists()
    assert not (out_dir / "plan-001.render.json").exists()

    # Cleanup failure is reported via warning log and exception note without masking gate error
    assert any(
        "Failed to clean up staging artifact" in record.getMessage()
        and unlink_attempts[0].name in record.getMessage()
        for record in caplog.records
    )
    notes = getattr(exc_info.value, "__notes__", [])
    assert any(unlink_attempts[0].name in note for note in notes)


def test_rendering_package_reexports():
    import src.rendering as rendering_pkg

    for name in (
        "QualityGateError",
        "QualityGateResult",
        "RenderError",
        "RenderResult",
        "render_plan",
        "validate_reel",
    ):
        assert hasattr(rendering_pkg, name)
    assert rendering_pkg.validate_reel is validate_reel


@pytest.mark.parametrize("source", ["local", "ai_video"])
@pytest.mark.parametrize("has_audio", [True, False])
def test_single_shot_audio_preflight_and_render(render_env, monkeypatch, source, has_audio):
    env = render_env
    (env["assets_dir"] / "single.mp4").write_bytes(b"mock-source")
    plan = _make_valid_plan(music_path=None)
    plan.update(duration_sec=10, caption_style="edit", punchline_words=["OPEN", "THROTTLE."])
    plan["scenes"] = [{**plan["scenes"][0], "start_sec": 0, "end_sec": 10,
        "duration_sec": 10, "asset_source": source, "asset_path": "single.mp4"}]
    actual_run = subprocess.run
    def run(argv, **kwargs):
        if "-show_streams" in argv:
            return subprocess.CompletedProcess(argv, 0, json.dumps({"streams":
                [{"codec_type": "video"}] + ([{"codec_type": "audio"}] if has_audio else [])}), "")
        return actual_run(argv, **kwargs)
    monkeypatch.setattr("src.rendering.renderer.subprocess.run", run)
    actual_resolve = __import__("src.rendering.renderer", fromlist=["resolve_executable"]).resolve_executable
    monkeypatch.setattr("src.rendering.renderer.resolve_executable",
        lambda name, config=None: "ffprobe" if name == "ffprobe" else actual_resolve(name, config))
    if not has_audio:
        with pytest.raises(RenderError, match="no embedded audio.*DEC-130"):
            render_plan(plan, config=env["config"], renderer_dir=env["renderer_dir"])
        assert not _read_jsonl(env["node_log"])
        return
    result = render_plan(plan, config=env["config"], renderer_dir=env["renderer_dir"])
    assert result.gate.passed
    props = _read_jsonl(env["node_log"])[0]["props"]["plan"]
    assert props["music_path"] is None and props["caption_style"] == "edit"
    assert props["punchline_words"] == ["OPEN", "THROTTLE."]
    assert env["gate_calls"][0][1] == 10
    for call in _read_jsonl(env["ffmpeg_log"]):
        assert "TP=-1.5" in call[call.index("-af") + 1]


def test_single_shot_image_still_requires_music(render_env):
    plan = _make_valid_plan(music_path=None)
    plan["scenes"] = [{**plan["scenes"][0], "end_sec": 12, "duration_sec": 12}]
    with pytest.raises(RenderError, match="DEC-042"):
        render_plan(plan, config=render_env["config"], renderer_dir=render_env["renderer_dir"])
    assert not _read_jsonl(render_env["node_log"])
    assert not _read_jsonl(render_env["ffmpeg_log"])
