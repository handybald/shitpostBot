"""Strict ffprobe/EBU R128 gate for music or embedded audio (DEC-042 / DEC-130)."""

from __future__ import annotations

import json
import math
import re
import subprocess
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from src.utils.config_loader import Config
from src.utils.executables import ExecutableNotFoundError, resolve_executable
from src.utils.logger import get_logger

logger = get_logger(__name__)

EXPECTED_WIDTH = 1080
EXPECTED_HEIGHT = 1920
EXPECTED_FPS = Fraction(30, 1)
EXPECTED_VIDEO_CODEC = "h264"
EXPECTED_AUDIO_CODEC = "aac"
MIN_DURATION_S = 10.0
MAX_DURATION_S = 15.0
FRAME_TOLERANCE_S = 1 / 30
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.5
MAX_TRUE_PEAK_DBTP = -1.0
MIN_FILE_SIZE = 1
MAX_FILE_SIZE = 500_000_000

_INTEGRATED_LUFS_RE = re.compile(r"I:\s+([-+]?inf|[-+]?\d+(?:\.\d+)?)\s+LUFS")
_TRUE_PEAK_RE = re.compile(
    r"True peak:\s*\n\s*Peak:\s+([-+]?inf|[-+]?\d+(?:\.\d+)?)\s+dBFS"
)


@dataclass
class QualityGateResult:
    """Pass/fail result and measured metrics from the hard reel quality gate."""

    passed: bool
    violations: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)


def parse_ebur128_summary(stderr: str) -> tuple[float, float]:
    """Parse integrated loudness (LUFS) and true peak (dBTP) from ffmpeg ebur128 stderr.

    Uses the text after the last ``Summary:`` marker so per-frame loudness lines
    are ignored. ``-inf`` values map to ``float("-inf")``.

    Raises:
        ValueError: If the summary block, integrated loudness, or true peak is missing.
    """
    summary_idx = stderr.rfind("Summary:")
    if summary_idx == -1:
        raise ValueError("ebur128 Summary block not found in ffmpeg output")

    summary = stderr[summary_idx:]

    integrated_match = _INTEGRATED_LUFS_RE.search(summary)
    if integrated_match is None:
        raise ValueError("ebur128 integrated loudness (I) not found in Summary block")

    peak_match = _TRUE_PEAK_RE.search(summary)
    if peak_match is None:
        raise ValueError("ebur128 True peak not found in Summary block")

    return float(integrated_match.group(1)), float(peak_match.group(1))


def _probe(path: Path, ffprobe: str) -> dict[str, Any]:
    """Run ffprobe and return parsed JSON metadata."""
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-print_format",
        "json",
        path.as_posix(),
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise ValueError("ffprobe returned non-object JSON payload")
    return data


def _measure_loudness(path: Path, ffmpeg: str) -> tuple[float, float]:
    """Measure integrated loudness and true peak with ffmpeg ebur128."""
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-i",
        path.as_posix(),
        "-af",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    return parse_ebur128_summary(result.stderr)


def _format_error(exc: Exception) -> str:
    """Return a concise, descriptive message for a subprocess or resolver failure."""
    if isinstance(exc, subprocess.CalledProcessError):
        stderr = (exc.stderr or "").strip()
        if stderr:
            detail = stderr.splitlines()[-1].strip()
            return f"exit code {exc.returncode}: {detail}"
        return f"exit code {exc.returncode}"
    return str(exc) or exc.__class__.__name__


def _parse_finite_float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _parse_fps(raw_fps: Any) -> Fraction | None:
    if raw_fps is None or isinstance(raw_fps, bool):
        return None
    text = str(raw_fps).strip()
    if not text:
        return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def _first_stream(streams: list[Any], codec_type: str) -> dict[str, Any] | None:
    for stream in streams:
        if isinstance(stream, dict) and stream.get("codec_type") == codec_type:
            return stream
    return None


def validate_reel(
    video_path: Path | str,
    expected_duration: float,
    *,
    config: Config | None = None,
    min_file_size: int = MIN_FILE_SIZE,
    max_file_size: int = MAX_FILE_SIZE,
) -> QualityGateResult:
    """Run hard pass/fail ffprobe and EBU R128 loudness checks on a rendered reel.

    Every violation fails the gate and is logged at ERROR level. Silence (-inf LUFS)
    fails the loudness check (DEC-042 / DEC-130).
    """
    path = Path(video_path)
    violations: list[str] = []
    metrics: dict[str, Any] = {
        "width": None,
        "height": None,
        "fps": None,
        "video_codec": None,
        "audio_codec": None,
        "duration_s": None,
        "video_duration_s": None,
        "audio_duration_s": None,
        "integrated_lufs": None,
        "true_peak_dbtp": None,
        "file_size": None,
    }

    def _finalize() -> QualityGateResult:
        if violations:
            for reason in violations:
                logger.error("Quality gate failed for %s: %s", path.name, reason)
            return QualityGateResult(passed=False, violations=violations, metrics=metrics)

        logger.info(
            "Quality gate passed for %s (%sx%s, %s fps, %s/%s, %.3fs, %.1f LUFS, %.1f dBTP)",
            path.name,
            metrics["width"],
            metrics["height"],
            metrics["fps"],
            metrics["video_codec"],
            metrics["audio_codec"],
            metrics["duration_s"],
            metrics["integrated_lufs"],
            metrics["true_peak_dbtp"],
        )
        return QualityGateResult(passed=True, violations=[], metrics=metrics)

    # 1. File checks
    if not path.exists():
        violations.append(f"file does not exist: {path}")
        return _finalize()

    if not path.is_file():
        violations.append(f"path is not a regular file: {path}")
        return _finalize()

    try:
        file_size = path.stat().st_size
    except OSError as exc:
        violations.append(f"unable to stat file: {_format_error(exc)}")
        return _finalize()

    metrics["file_size"] = file_size
    if not (min_file_size <= file_size <= max_file_size):
        violations.append(
            f"file size {file_size} bytes outside [{min_file_size}, {max_file_size}]"
        )

    # 2. Probing
    try:
        ffprobe = resolve_executable("ffprobe", config)
        probe_data = _probe(path, ffprobe)
    except (
        ExecutableNotFoundError,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
        json.JSONDecodeError,
        OSError,
        ValueError,
    ) as exc:
        violations.append(f"ffprobe failed: {_format_error(exc)}")
        return _finalize()

    raw_streams = probe_data.get("streams")
    streams = raw_streams if isinstance(raw_streams, list) else []

    # 3. Video stream checks
    video_stream = _first_stream(streams, "video")
    if video_stream is None:
        violations.append("no video stream")
    else:
        width = video_stream.get("width")
        height = video_stream.get("height")
        metrics["width"] = width
        metrics["height"] = height
        if (
            isinstance(width, bool)
            or isinstance(height, bool)
            or width != EXPECTED_WIDTH
            or height != EXPECTED_HEIGHT
        ):
            violations.append(
                f"resolution {width}x{height} != required {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
            )

        raw_fps = video_stream.get("r_frame_rate")
        metrics["fps"] = raw_fps
        parsed_fps = _parse_fps(raw_fps)
        if parsed_fps is None:
            violations.append(f"invalid frame rate {raw_fps!r} != required 30/1")
        elif parsed_fps != EXPECTED_FPS:
            violations.append(f"frame rate {raw_fps} != required 30/1")

        raw_vcodec = video_stream.get("codec_name")
        vcodec = str(raw_vcodec).lower() if raw_vcodec is not None else None
        metrics["video_codec"] = vcodec
        if vcodec != EXPECTED_VIDEO_CODEC:
            violations.append(
                f"video codec {vcodec} != required {EXPECTED_VIDEO_CODEC}"
            )

    # 4. Audio stream checks
    audio_stream = _first_stream(streams, "audio")
    if audio_stream is None:
        violations.append("no audio stream")
    else:
        raw_acodec = audio_stream.get("codec_name")
        acodec = str(raw_acodec).lower() if raw_acodec is not None else None
        metrics["audio_codec"] = acodec
        if acodec != EXPECTED_AUDIO_CODEC:
            violations.append(
                f"audio codec {acodec} != required {EXPECTED_AUDIO_CODEC}"
            )

    # 5. Duration checks
    format_info = probe_data.get("format")
    format_dict = format_info if isinstance(format_info, dict) else {}
    duration_s = _parse_finite_float(format_dict.get("duration"))
    if duration_s is None and video_stream is not None:
        duration_s = _parse_finite_float(video_stream.get("duration"))

    if duration_s is None:
        violations.append("duration missing or unreadable from ffprobe output")
    else:
        metrics["duration_s"] = duration_s
        if not (MIN_DURATION_S <= duration_s <= MAX_DURATION_S):
            violations.append(
                f"duration {duration_s:.3f}s outside [{MIN_DURATION_S:.1f}, {MAX_DURATION_S:.1f}]s"
            )
        delta = abs(duration_s - expected_duration)
        if delta > FRAME_TOLERANCE_S + 1e-9:
            violations.append(
                f"duration {duration_s:.3f}s differs from expected {expected_duration:.3f}s "
                f"by {delta:.4f}s (tolerance +/-{FRAME_TOLERANCE_S:.4f}s)"
            )

    for name, stream in (("video", video_stream), ("audio", audio_stream)):
        stream_duration = _parse_finite_float(stream.get("duration")) if stream else None
        metrics[f"{name}_duration_s"] = stream_duration
        if stream_duration is not None:
            delta = abs(stream_duration - expected_duration)
            if delta > FRAME_TOLERANCE_S + 1e-9:
                violations.append(
                    f"{name} stream duration {stream_duration:.3f}s differs from "
                    f"expected {expected_duration:.3f}s by {delta:.4f}s "
                    f"(tolerance +/-{FRAME_TOLERANCE_S:.4f}s)"
                )

    # 6. Loudness checks (only when an audio stream exists)
    if audio_stream is not None:
        try:
            ffmpeg = resolve_executable("ffmpeg", config)
            integrated_lufs, true_peak_dbtp = _measure_loudness(path, ffmpeg)
        except (
            ExecutableNotFoundError,
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
            OSError,
            ValueError,
        ) as exc:
            violations.append(f"loudness measurement failed: {_format_error(exc)}")
        else:
            metrics["integrated_lufs"] = integrated_lufs
            metrics["true_peak_dbtp"] = true_peak_dbtp

            min_lufs = TARGET_LUFS - LUFS_TOLERANCE
            max_lufs = TARGET_LUFS + LUFS_TOLERANCE
            if not math.isfinite(integrated_lufs) or not (
                min_lufs <= integrated_lufs <= max_lufs
            ):
                violations.append(
                    f"integrated loudness {integrated_lufs:.1f} LUFS "
                    f"outside [{min_lufs:.1f}, {max_lufs:.1f}]"
                )

            if not (true_peak_dbtp <= MAX_TRUE_PEAK_DBTP):
                violations.append(
                    f"true peak {true_peak_dbtp:.1f} dBTP > {MAX_TRUE_PEAK_DBTP:.1f} dBTP"
                )

    return _finalize()
