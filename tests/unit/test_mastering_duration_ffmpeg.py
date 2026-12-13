"""Offline regression for AAC audio outlasting the rendered video."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from src.rendering.quality_gate import validate_reel
from src.rendering.renderer import _master_audio


FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def _has_libx264() -> bool:
    if FFMPEG is None:
        return False
    result = subprocess.run(
        [FFMPEG, "-hide_banner", "-encoders"],
        capture_output=True, text=True, timeout=30, check=True,
    )
    return "libx264" in result.stdout


pytestmark = pytest.mark.skipif(
    FFMPEG is None or FFPROBE is None or not _has_libx264(),
    reason="ffmpeg, ffprobe and libx264 are required",
)


@pytest.fixture()
def untrimmed_reel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Pin resolution to the same tools checked above, independent of user overrides.
    def resolve_tool(name, config=None):
        return {"ffmpeg": FFMPEG, "ffprobe": FFPROBE}[name]

    monkeypatch.setattr("src.rendering.renderer.resolve_executable", resolve_tool)
    monkeypatch.setattr("src.rendering.quality_gate.resolve_executable", resolve_tool)
    path = tmp_path / "untrimmed.mp4"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-y",
            "-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=10",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=10.5",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(path),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )
    probe = subprocess.run(
        [FFPROBE, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    data = json.loads(probe.stdout)
    assert float(data["format"]["duration"]) > 10.0333
    durations = {s["codec_type"]: float(s["duration"]) for s in data["streams"]}
    assert durations["video"] == pytest.approx(10.0)
    assert durations["audio"] > durations["video"]
    print(f"Untrimmed: container={data['format']['duration']}s, streams={durations}")
    return path


def test_mastered_audio_is_capped_and_passes_gate(untrimmed_reel: Path, tmp_path: Path):
    mastered = tmp_path / "mastered.mp4"
    _master_audio(
        staging_render=untrimmed_reel, staging_mastered=mastered,
        config=None, timeout_s=120, duration_sec=10.0,
    )
    result = validate_reel(mastered, 10.0)
    print(f"Mastered metrics: {result.metrics}")
    assert result.passed, result.violations
    for key in ("duration_s", "video_duration_s", "audio_duration_s"):
        assert abs(result.metrics[key] - 10.0) <= 1 / 30, result.metrics
    assert -15.5 <= result.metrics["integrated_lufs"] <= -12.5
    assert result.metrics["true_peak_dbtp"] <= -1.0


def test_untrimmed_audio_fails_duration_gate(untrimmed_reel: Path):
    result = validate_reel(untrimmed_reel, 10.0)
    assert not result.passed
    assert any("duration" in v and "differs from expected" in v for v in result.violations)
