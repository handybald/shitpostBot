"""Unit tests for the hard reel quality gate and QualityChecker duration defaults."""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

import pytest

from src.processors.quality_checker import QualityChecker
from src.rendering import QualityGateResult, validate_reel
from src.rendering.quality_gate import parse_ebur128_summary
from src.utils.executables import ExecutableNotFoundError


def make_probe(
    *,
    width: int = 1080,
    height: int = 1920,
    r_frame_rate: str | None = "30/1",
    vcodec: str | None = "h264",
    acodec: str | None = "aac",
    duration: str | None = "12.000000",
    stream_duration: str | None = None,
    audio_stream_duration: str | None = None,
    include_video: bool = True,
) -> dict[str, Any]:
    """Build a realistic ffprobe JSON payload."""
    streams: list[dict[str, Any]] = []
    if include_video:
        video_stream: dict[str, Any] = {
            "index": 0,
            "codec_type": "video",
            "width": width,
            "height": height,
        }
        if r_frame_rate is not None:
            video_stream["r_frame_rate"] = r_frame_rate
        if vcodec is not None:
            video_stream["codec_name"] = vcodec
        if stream_duration is not None:
            video_stream["duration"] = stream_duration
        elif duration is not None:
            video_stream["duration"] = duration
        streams.append(video_stream)

    if acodec is not None:
        streams.append(
            {
                "index": 1,
                "codec_type": "audio",
                "codec_name": acodec,
                "sample_rate": "48000",
                "channels": 2,
                **({"duration": audio_stream_duration} if audio_stream_duration is not None else {}),
            }
        )

    fmt: dict[str, Any] = {"format_name": "mov,mp4,m4a,3gp,3g2,mj2"}
    if duration is not None:
        fmt["duration"] = duration

    return {"streams": streams, "format": fmt}


def make_ebur128_stderr(*, i: float = -14.0, tp: float = -1.2) -> str:
    """Build realistic ffmpeg -af ebur128=peak=true stderr output."""
    return (
        "[Parsed_ebur128_0 @ 0x600001] t: 0.4    TARGET:-23 LUFS    "
        "M: -70.0 S: -70.0     I: -70.0 LUFS       LRA:   0.0 LU  "
        "FTPK: -inf -inf dBFS  TPK: -inf -inf dBFS\n"
        "[Parsed_ebur128_0 @ 0x600001] t: 6.0    TARGET:-23 LUFS    "
        "M: -13.2 S: -14.1     I: -19.5 LUFS       LRA:   4.2 LU  "
        "FTPK: -2.1 -2.0 dBFS  TPK: -1.8 -1.9 dBFS\n"
        "[Parsed_ebur128_0 @ 0x600001] Summary:\n"
        "\n"
        "  Integrated loudness:\n"
        f"    I:         {i:.1f} LUFS\n"
        "    Threshold: -24.0 LUFS\n"
        "\n"
        "  Loudness range:\n"
        "    LRA:         5.0 LU\n"
        "    Threshold: -34.0 LUFS\n"
        "    LRA low:   -17.0 LUFS\n"
        "    LRA high:  -12.0 LUFS\n"
        "\n"
        "  True peak:\n"
        f"    Peak:       {tp:.1f} dBFS\n"
    )


@pytest.fixture()
def reel_file(tmp_path: Path) -> Path:
    path = tmp_path / "rendered_reel.mp4"
    path.write_bytes(b"\x00" * 4096)
    return path


@pytest.fixture()
def fake_media_tools(monkeypatch: pytest.MonkeyPatch):
    """Monkeypatch executable resolution and subprocess.run so no real binaries run."""
    state: dict[str, Any] = {
        "probe": make_probe(),
        "ebur128": make_ebur128_stderr(),
        "calls": [],
        "ffprobe_error": None,
        "ffmpeg_error": None,
        "missing_tools": set(),
    }

    def _fake_resolve(name: str, config=None) -> str:
        if name in state["missing_tools"]:
            raise ExecutableNotFoundError(
                f"{name} executable not found",
                name=name,
                config_key=f"tools.{name}_bin",
                env_var=f"{name.upper()}_BIN",
                install_hint="brew install ffmpeg",
            )
        return f"/fake/{name}"

    def _fake_run(cmd, *args, **kwargs):
        state["calls"].append(list(cmd))
        exe = cmd[0]
        if exe == "/fake/ffprobe":
            if state["ffprobe_error"] is not None:
                raise state["ffprobe_error"]
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=json.dumps(state["probe"]),
                stderr="",
            )
        if exe == "/fake/ffmpeg":
            if state["ffmpeg_error"] is not None:
                raise state["ffmpeg_error"]
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout="",
                stderr=state["ebur128"],
            )
        raise AssertionError(f"Unexpected subprocess command: {cmd!r}")

    monkeypatch.setattr("src.rendering.quality_gate.resolve_executable", _fake_resolve)
    monkeypatch.setattr("src.rendering.quality_gate.subprocess.run", _fake_run)
    return state


def test_compliant_reel_passes(reel_file: Path, fake_media_tools, caplog):
    with caplog.at_level(logging.INFO, logger="src.rendering.quality_gate"):
        result = validate_reel(reel_file, expected_duration=12.0)

    assert isinstance(result, QualityGateResult)
    assert result.passed is True
    assert result.violations == []
    assert result.metrics == {
        "width": 1080,
        "height": 1920,
        "fps": "30/1",
        "video_codec": "h264",
        "audio_codec": "aac",
        "duration_s": 12.0,
        "video_duration_s": 12.0,
        "audio_duration_s": None,
        "integrated_lufs": -14.0,
        "true_peak_dbtp": -1.2,
        "file_size": 4096,
    }
    assert any(
        rec.levelno == logging.INFO and "Quality gate passed" in rec.getMessage()
        for rec in caplog.records
    )
    assert not any(rec.levelno >= logging.ERROR for rec in caplog.records)


@pytest.mark.parametrize(
    ("probe_kwargs", "ebur_kwargs", "expected_duration", "expected_substring"),
    [
        ({"width": 720, "height": 1280}, {}, 12.0, "resolution 720x1280 != required 1080x1920"),
        ({"r_frame_rate": "24/1"}, {}, 12.0, "frame rate 24/1 != required 30/1"),
        ({"r_frame_rate": "30000/1001"}, {}, 12.0, "frame rate 30000/1001 != required 30/1"),
        ({"r_frame_rate": "0/0"}, {}, 12.0, "0/0"),
        ({"vcodec": "hevc"}, {}, 12.0, "video codec hevc != required h264"),
        ({"acodec": None}, {}, 12.0, "no audio stream"),
        ({"acodec": "mp3"}, {}, 12.0, "audio codec mp3 != required aac"),
        ({"duration": "9.500000"}, {}, 9.5, "duration 9.500s outside [10.0, 15.0]s"),
        ({"duration": "15.500000"}, {}, 15.5, "duration 15.500s outside [10.0, 15.0]s"),
        ({"duration": "12.100000"}, {}, 12.0, "differs from expected 12.000s"),
        ({}, {"i": -12.0}, 12.0, "integrated loudness -12.0 LUFS outside [-15.5, -12.5]"),
        ({}, {"i": -16.0}, 12.0, "integrated loudness -16.0 LUFS outside [-15.5, -12.5]"),
        ({}, {"tp": -0.5}, 12.0, "true peak -0.5 dBTP > -1.0 dBTP"),
    ],
    ids=[
        "resolution-720x1280",
        "fps-24",
        "fps-29.97-ntsc",
        "fps-0-over-0",
        "video-codec-hevc",
        "missing-audio-stream",
        "audio-codec-mp3",
        "duration-below-min",
        "duration-above-max",
        "duration-off-plan",
        "lufs-too-loud",
        "lufs-too-quiet",
        "true-peak-too-high",
    ],
)
def test_single_violation_fails_and_logs_error(
    reel_file: Path,
    fake_media_tools,
    caplog,
    probe_kwargs: dict[str, Any],
    ebur_kwargs: dict[str, Any],
    expected_duration: float,
    expected_substring: str,
):
    fake_media_tools["probe"] = make_probe(**probe_kwargs)
    fake_media_tools["ebur128"] = make_ebur128_stderr(**ebur_kwargs)

    with caplog.at_level(logging.ERROR, logger="src.rendering.quality_gate"):
        result = validate_reel(reel_file, expected_duration=expected_duration)

    assert result.passed is False
    assert any(expected_substring in v for v in result.violations), result.violations
    error_messages = [
        rec.getMessage() for rec in caplog.records if rec.levelno == logging.ERROR
    ]
    assert any(expected_substring in msg for msg in error_messages), error_messages

    if probe_kwargs.get("acodec", "aac") is None:
        # Loudness measurement must not be invoked when there is no audio stream.
        assert all(cmd[0] != "/fake/ffmpeg" for cmd in fake_media_tools["calls"])


@pytest.mark.parametrize(
    ("probe_kwargs", "ebur_kwargs", "expected_duration"),
    [
        ({"duration": "10.000000"}, {}, 10.0),
        ({"duration": "15.000000"}, {}, 15.0),
        ({}, {"i": -15.5}, 12.0),
        ({}, {"i": -12.5}, 12.0),
        ({}, {"tp": -1.0}, 12.0),
        ({"duration": f"{12.0 + 1 / 30:.9f}"}, {}, 12.0),
        ({"duration": f"{12.0 - 1 / 30:.9f}"}, {}, 12.0),
    ],
    ids=[
        "duration-min-10s",
        "duration-max-15s",
        "lufs-min-bound",
        "lufs-max-bound",
        "true-peak-max-bound",
        "duration-plus-one-frame",
        "duration-minus-one-frame",
    ],
)
def test_boundary_values_pass(
    reel_file: Path,
    fake_media_tools,
    probe_kwargs: dict[str, Any],
    ebur_kwargs: dict[str, Any],
    expected_duration: float,
):
    fake_media_tools["probe"] = make_probe(**probe_kwargs)
    fake_media_tools["ebur128"] = make_ebur128_stderr(**ebur_kwargs)

    result = validate_reel(reel_file, expected_duration=expected_duration)
    assert result.passed is True, result.violations
    assert result.violations == []


def test_missing_file_fails_and_logs_error(tmp_path: Path, fake_media_tools, caplog):
    missing = tmp_path / "does_not_exist.mp4"

    with caplog.at_level(logging.ERROR, logger="src.rendering.quality_gate"):
        result = validate_reel(missing, expected_duration=12.0)

    assert result.passed is False
    assert any("does not exist" in v for v in result.violations)
    assert fake_media_tools["calls"] == []
    assert any(rec.levelno == logging.ERROR for rec in caplog.records)


def test_empty_file_fails_size_check(tmp_path: Path, fake_media_tools):
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")

    result = validate_reel(empty, expected_duration=12.0)
    assert result.passed is False
    assert any("file size 0 bytes" in v for v in result.violations)


def test_ffprobe_called_process_error_fails_closed(
    reel_file: Path, fake_media_tools, caplog
):
    fake_media_tools["ffprobe_error"] = subprocess.CalledProcessError(
        returncode=1,
        cmd=["/fake/ffprobe"],
        stderr="Invalid data found when processing input",
    )

    with caplog.at_level(logging.ERROR, logger="src.rendering.quality_gate"):
        result = validate_reel(reel_file, expected_duration=12.0)

    assert result.passed is False
    assert any(
        "ffprobe failed" in v and "Invalid data found when processing input" in v
        for v in result.violations
    )
    assert any(rec.levelno == logging.ERROR for rec in caplog.records)


@pytest.mark.parametrize("missing_tool", ["ffprobe", "ffmpeg"])
def test_executable_not_found_fails_closed(
    reel_file: Path, fake_media_tools, caplog, missing_tool: str
):
    fake_media_tools["missing_tools"].add(missing_tool)

    with caplog.at_level(logging.ERROR, logger="src.rendering.quality_gate"):
        result = validate_reel(reel_file, expected_duration=12.0)

    assert result.passed is False
    assert any(missing_tool in v for v in result.violations)
    assert any(rec.levelno == logging.ERROR for rec in caplog.records)


def test_silent_audio_neg_inf_lufs_fails(reel_file: Path, fake_media_tools, caplog):
    """Per DEC-042, silent audio (-inf LUFS) must fail the loudness gate."""
    fake_media_tools["ebur128"] = make_ebur128_stderr(
        i=float("-inf"), tp=float("-inf")
    )

    with caplog.at_level(logging.ERROR, logger="src.rendering.quality_gate"):
        result = validate_reel(reel_file, expected_duration=12.0)

    assert result.passed is False
    assert result.metrics["integrated_lufs"] == float("-inf")
    assert any("-inf LUFS" in v for v in result.violations)
    assert any(
        rec.levelno == logging.ERROR and "-inf LUFS" in rec.getMessage()
        for rec in caplog.records
    )


def test_ffmpeg_argv_includes_ebur128_peak_true(reel_file: Path, fake_media_tools):
    result = validate_reel(reel_file, expected_duration=12.0)
    assert result.passed is True

    ffmpeg_calls = [cmd for cmd in fake_media_tools["calls"] if cmd[0] == "/fake/ffmpeg"]
    assert len(ffmpeg_calls) == 1
    cmd = ffmpeg_calls[0]
    assert "-af" in cmd
    assert cmd[cmd.index("-af") + 1] == "ebur128=peak=true"
    assert "-f" in cmd
    assert cmd[cmd.index("-f") + 1] == "null"
    assert cmd[-1] == "-"


def test_collects_multiple_violations_together(reel_file: Path, fake_media_tools):
    fake_media_tools["probe"] = make_probe(
        width=720, height=1280, r_frame_rate="24/1", vcodec="vp9", acodec="mp3"
    )
    fake_media_tools["ebur128"] = make_ebur128_stderr(i=-10.0, tp=0.2)

    result = validate_reel(reel_file, expected_duration=12.0)
    assert result.passed is False
    assert len(result.violations) == 6


@pytest.mark.parametrize("stream", ["audio", "video"])
def test_stream_duration_overrun_fails(reel_file: Path, fake_media_tools, stream):
    kwargs = {"audio_stream_duration" if stream == "audio" else "stream_duration": "10.048"}
    fake_media_tools["probe"] = make_probe(duration="10.000", **kwargs)
    result = validate_reel(reel_file, 10.0)
    assert not result.passed
    assert any(f"{stream} stream duration 10.048s" in v for v in result.violations)
    assert result.metrics[f"{stream}_duration_s"] == 10.048


def test_container_duration_overrun_fails(reel_file: Path, fake_media_tools):
    fake_media_tools["probe"] = make_probe(
        duration="10.048", stream_duration="10.000", audio_stream_duration="10.000"
    )
    result = validate_reel(reel_file, 10.0)
    assert not result.passed
    assert any(v.startswith("duration 10.048s differs") for v in result.violations)


@pytest.mark.parametrize("offset", [-1 / 30, 1 / 30])
def test_stream_durations_within_tolerance_pass(reel_file: Path, fake_media_tools, offset):
    duration = f"{10 + offset:.9f}"
    fake_media_tools["probe"] = make_probe(
        duration="10.000", stream_duration=duration, audio_stream_duration=duration
    )
    result = validate_reel(reel_file, 10.0)
    assert result.passed, result.violations


@pytest.mark.parametrize("duration", [None, "N/A", "nan", "inf"])
def test_unavailable_stream_durations_pass(reel_file: Path, fake_media_tools, duration):
    probe = make_probe(duration="10.000")
    for stream in probe["streams"]:
        stream.pop("duration", None)
        if duration is not None:
            stream["duration"] = duration
    fake_media_tools["probe"] = probe
    result = validate_reel(reel_file, 10.0)
    assert result.passed, result.violations
    assert result.metrics["video_duration_s"] is None
    assert result.metrics["audio_duration_s"] is None


def test_duration_falls_back_to_video_stream(reel_file: Path, fake_media_tools):
    fake_media_tools["probe"] = make_probe(duration=None, stream_duration="12.000000")

    result = validate_reel(reel_file, expected_duration=12.0)
    assert result.passed is True
    assert result.metrics["duration_s"] == 12.0


def test_parse_ebur128_summary_uses_last_summary_and_neg_inf():
    stderr = (
        "Summary:\n"
        "  Integrated loudness:\n"
        "    I:         -20.0 LUFS\n"
        "  True peak:\n"
        "    Peak:      -5.0 dBFS\n"
        + make_ebur128_stderr(i=float("-inf"), tp=-1.2)
    )
    integrated, peak = parse_ebur128_summary(stderr)
    assert integrated == float("-inf")
    assert peak == -1.2


@pytest.mark.parametrize(
    "bad_stderr",
    [
        "no summary block at all",
        "Summary:\n  True peak:\n    Peak: -1.2 dBFS\n",
        "Summary:\n  Integrated loudness:\n    I: -14.0 LUFS\n",
    ],
    ids=["missing-summary", "missing-integrated", "missing-true-peak"],
)
def test_parse_ebur128_summary_raises_value_error(bad_stderr: str):
    with pytest.raises(ValueError):
        parse_ebur128_summary(bad_stderr)


def test_quality_checker_defaults_accept_12s_reel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    checker = QualityChecker()
    assert checker.min_duration == 10.0
    assert checker.max_duration == 15.0

    video_path = tmp_path / "reel_12s.mp4"
    video_path.write_bytes(b"\x00" * 1_000_001)

    probe = make_probe(
        width=1080, height=1920, r_frame_rate="30/1", vcodec="h264", acodec="aac", duration="12.0"
    )
    monkeypatch.setattr(QualityChecker, "get_video_info", lambda self, path: probe)

    report = checker.check_integrity(video_path)
    assert report["checks"]["duration_ok"] is True
    assert report["checks"]["resolution_ok"] is True
    assert report["checks"]["codec_ok"] is True
    assert report["checks"]["file_size_ok"] is True
    assert report["quality_score"] == 1.0


@pytest.mark.parametrize("audio,lufs,passed", [(True, -14, True), (False, -14, False), (True, float("-inf"), False)])
def test_dec130_single_shot_embedded_audio_is_strict(reel_file, fake_media_tools, audio, lufs, passed):
    fake_media_tools["probe"] = make_probe(duration="10.000000", acodec="aac" if audio else None)
    fake_media_tools["ebur128"] = make_ebur128_stderr(i=lufs, tp=-1.5)
    assert validate_reel(reel_file, 10).passed is passed
