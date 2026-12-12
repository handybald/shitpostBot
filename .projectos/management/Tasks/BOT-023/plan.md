# Plan — BOT-023

## Instructions for the developer (manager)

<!-- RUN-0059 · plan · manager · 2026-12-05T13:21:52+00:00 -->

## Acceptance criteria
1. `src/rendering/__init__.py` and `src/rendering/quality_gate.py` exist. `quality_gate.py` exposes the `QualityGateResult` dataclass and `validate_reel(video_path, expected_duration, *, config=None, ...)`. It gets ffprobe and ffmpeg only through `src.utils.executables.resolve_executable`. Loudness is measured with `ffmpeg ... -af ebur128=peak=true -f null -`.
2. A compliant payload returns `passed is True` with an empty `violations` list: 1080x1920, r_frame_rate `30/1`, h264 video, aac audio, 12.0 s duration with expected_duration 12.0, -14.0 LUFS integrated, -1.2 dBTP true peak.
3. Each of these single violations returns `passed is False`, adds a descriptive reason to `violations`, and logs that reason at ERROR level (checked with `caplog`):
   - resolution 720x1280
   - fps 24/1
   - video codec not h264 (e.g. hevc)
   - no audio stream
   - audio codec not aac (e.g. mp3)
   - duration 9.5 s
   - duration 15.5 s
   - duration more than 1/30 s off the plan (e.g. 12.1 s against an expected 12.0 s)
   - integrated loudness -12.0 LUFS
   - integrated loudness -16.0 LUFS
   - true peak -0.5 dBTP
4. `QualityChecker()` defaults in `src/processors/quality_checker.py` are `min_duration=10.0, max_duration=15.0`. A test proves that a mocked 12.0 s 1080x1920 h264/aac probe gives `checks["duration_ok"] is True`.
5. `python -m pytest -q tests/unit/test_quality_gate.py` exits 0. The full suite `python -m pytest -q tests` has no new failures. Use Python >= 3.12 per DEC-034 (`.venv/bin/python` if present; system python3 is 3.9). If you cannot run it, say so in the result.

## Context (verified)
- `src/utils/executables.py` provides `resolve_executable(name, config=None)` for `ffprobe` and `ffmpeg`. It raises `ExecutableNotFoundError`.
- `src/processors/quality_checker.py` has a soft scoring model: `__init__` defaults `min_duration=15.0, max_duration=180.0` (lines 26-32), and `check_integrity` deducts points from a score. `src/controllers/orchestrator.py:452,665` reads `check_integrity()`'s result. **Do NOT change the QualityChecker scoring contract.** Only change the default durations and their docstring.
- `config/config.yaml` targets 1080x1920, 30 fps, libx264, aac, and target_lufs -14. `video_generator.py:260` already applies loudnorm with TP=-1.0. Mastering is out of scope (T10).
- DEC-042: no silent-audio exception. A silent or -inf LUFS track must FAIL the loudness gate (--render-local will need background music). Do not add any skip path for silence.
- `src/rendering/` and `tests/unit/` do not exist yet. `tests/conftest.py` puts the repo root on sys.path, and `pytest.ini` sets `testpaths = tests`.
- `get_logger` loggers propagate, so `caplog` works (see `tests/test_config_loader.py`).

## Implementation
### 1. `src/rendering/__init__.py` (new)
Short docstring. Re-export `QualityGateResult` and `validate_reel`.

### 2. `src/rendering/quality_gate.py` (new)
Module constants:
- `EXPECTED_WIDTH=1080`, `EXPECTED_HEIGHT=1920`
- `EXPECTED_FPS=Fraction(30, 1)`
- `EXPECTED_VIDEO_CODEC="h264"`, `EXPECTED_AUDIO_CODEC="aac"`
- `MIN_DURATION_S=10.0`, `MAX_DURATION_S=15.0`
- `FRAME_TOLERANCE_S=1/30`
- `TARGET_LUFS=-14.0`, `LUFS_TOLERANCE=1.5` (window [-15.5, -12.5] inclusive)
- `MAX_TRUE_PEAK_DBTP=-1.0`
- `MIN_FILE_SIZE=1`, `MAX_FILE_SIZE=500_000_000`

`@dataclass class QualityGateResult`: `passed: bool`, `violations: list[str]` (default empty), `metrics: dict[str, Any]` (width, height, fps, video_codec, audio_codec, duration_s, integrated_lufs, true_peak_dbtp, file_size).

Pure helpers, so they can be tested without subprocess:
- `parse_ebur128_summary(stderr: str) -> tuple[float, float]`
  - Use the text after the LAST `Summary:` occurrence.
  - Integrated loudness regex: `I:\s+(-?inf|-?\d+(?:\.\d+)?)\s+LUFS`.
  - True peak regex: `True peak:\s*\n\s*Peak:\s+(-?inf|-?\d+(?:\.\d+)?)\s+dBFS`. ffmpeg labels true peak "dBFS" in this block.
  - `-inf` maps to `float("-inf")`.
  - Raise `ValueError` if either value is missing.
- `_probe(path, ffprobe)`: run `[ffprobe, "-v", "error", "-show_format", "-show_streams", "-print_format", "json", path.as_posix()]` with `subprocess.run(..., capture_output=True, text=True, timeout=60, check=True)`. Return the parsed JSON.
- `_measure_loudness(path, ffmpeg)`: run `[ffmpeg, "-hide_banner", "-nostats", "-i", path.as_posix(), "-af", "ebur128=peak=true", "-f", "null", "-"]` with `capture_output=True, text=True, timeout=120, check=True`. Return `parse_ebur128_summary(result.stderr)`.

`validate_reel(video_path: Path | str, expected_duration: float, *, config: Config | None = None, min_file_size=MIN_FILE_SIZE, max_file_size=MAX_FILE_SIZE) -> QualityGateResult`:
1. File checks:
   - Missing file → violation, return immediately.
   - Size outside [min, max] → violation, continue.
2. Probing:
   - Resolve ffprobe with `resolve_executable("ffprobe", config)` and probe.
   - Fail closed on `ExecutableNotFoundError`, `subprocess.CalledProcessError`, `subprocess.TimeoutExpired`, `json.JSONDecodeError`, or `OSError`: add the violation (include the error message) and return.
3. Video stream (first `codec_type == "video"`):
   - Missing → violation.
   - Otherwise check `width/height == 1080x1920`.
   - Check `Fraction(stream["r_frame_rate"]) == EXPECTED_FPS`. Handle a missing or `0/0` value as a violation; `30000/1001` must fail.
   - Check `codec_name == "h264"`.
4. Audio stream (first `codec_type == "audio"`): missing → violation "no audio stream"; `codec_name != "aac"` → violation.
5. Duration:
   - Use `format.duration`, falling back to the video stream's `duration`. Missing or unparsable → violation.
   - Must be within [10.0, 15.0] inclusive.
   - Must satisfy `abs(duration - expected_duration) <= FRAME_TOLERANCE_S + 1e-9`. The message should include the actual value, the expected value and the tolerance.
6. Loudness, only if an audio stream exists:
   - Resolve ffmpeg with `resolve_executable("ffmpeg", config)` and measure. Fail closed on the same exceptions plus `ValueError`.
   - Integrated loudness must be within [-15.5, -12.5] (`-inf` fails).
   - True peak must be `<= -1.0`.
7. Collect all violations; do not stop at the first one, except in the two early-return cases above.
8. Log each violation with `logger.error("Quality gate failed for %s: %s", name, reason)`. Log a single INFO line on pass.
9. Return `QualityGateResult(passed=not violations, ...)`.

Message wording must name the measured value and the requirement, e.g. "resolution 720x1280 != required 1080x1920", "frame rate 24/1 != required 30/1", "integrated loudness -12.0 LUFS outside [-15.5, -12.5]", "true peak -0.5 dBTP > -1.0 dBTP".

Conventions: type hints, `from __future__ import annotations`, `get_logger(__name__)`, list-form subprocess args (no `shell=True`), no new dependencies (stdlib `fractions`, `json`, `re`, `subprocess`, `dataclasses`). Do not wire `validate_reel` into the orchestrator or video_generator; integration belongs to later tasks (BOT-024/BOT-028).

### 3. `src/processors/quality_checker.py`
Change the defaults to `min_duration: float = 10.0, max_duration: float = 15.0` and update the Args docstring to say the reel window is 10–15 s. Make no other behaviour changes.

### 4. Tests (new): `tests/unit/__init__.py` (empty) and `tests/unit/test_quality_gate.py`
- Fixtures:
  - Write a real temp file of a few KB in `tmp_path`.
  - Monkeypatch `src.rendering.quality_gate.resolve_executable` to return `/fake/ffprobe` or `/fake/ffmpeg` by name.
  - Monkeypatch `src.rendering.quality_gate.subprocess.run` with a fake. It returns `subprocess.CompletedProcess` with ffprobe JSON stdout when argv[0] is ffprobe, and an ebur128 stderr text when argv[0] is ffmpeg.
- Builder helpers: `make_probe(width=1080, height=1920, r_frame_rate="30/1", vcodec="h264", acodec="aac" | None, duration="12.000000")`, and `make_ebur128_stderr(i=-14.0, tp=-1.2)`. The ebur128 helper produces realistic ffmpeg output: some per-frame `[Parsed_ebur128_0 @ ...] t: ... M: ... I: -70.0 LUFS` lines (to prove only the Summary is parsed), then the block:
  ```
  Summary:

    Integrated loudness:
      I:         -14.0 LUFS
      Threshold: -24.0 LUFS

    Loudness range:
      LRA:         5.0 LU
      ...

    True peak:
      Peak:       -1.2 dBFS
  ```
- Tests:
  - The compliant case passes.
  - Use `pytest.mark.parametrize` over every violation in acceptance criterion 3. Assert `passed is False`, the expected substring in `violations`, and the same substring in an ERROR record from `caplog`.
  - Boundary passes: duration exactly 10.0 and 15.0 (with matching expected), LUFS -15.5 and -12.5, TP -1.0, duration off by exactly 1/30.
  - Missing file fails.
  - ffprobe `CalledProcessError` fails closed.
  - `ExecutableNotFoundError` fails closed.
  - `-inf` integrated loudness (silence, DEC-042) fails.
  - The ffmpeg argv contains `"-af"` and `"ebur128=peak=true"`.
  - `parse_ebur128_summary` raises `ValueError` on output with no summary.
  - QualityChecker default test: `QualityChecker().min_duration == 10.0`, `.max_duration == 15.0`. Monkeypatch `QualityChecker.get_video_info` to return a 12.0 s 1080x1920 h264/aac dict and a file of >= 1 MB (or pass `min_file_size=1`… better to keep defaults and only patch `get_video_info`, writing a 1_000_001-byte file). Assert `check_integrity(...)["checks"]["duration_ok"] is True`.
- Tests must never call real ffmpeg/ffprobe.

### 5. Knowledge (brief, edit in place)
- `.projectos/management/Knowledge/Architecture.md`: add a component-table row for `src/rendering/quality_gate.py` `validate_reel` (hard pass/fail gate: ffprobe + ffmpeg ebur128; thresholds as above; not yet wired into the pipeline).
- `.projectos/management/Knowledge/Integrations.md`: mention in the FFmpeg/ffprobe row that `quality_gate.py` resolves the binaries via `resolve_executable`.
- No other docs.

## Verification evidence to report
Report the `python -m pytest -q tests/unit/test_quality_gate.py` output, the full-suite `python -m pytest -q tests` summary line, and the Python version used.

## Human follow-ups
- Optional: run `validate_reel` on a real rendered reel on the Mac to confirm the ebur128 summary parsing against the installed ffmpeg version.
