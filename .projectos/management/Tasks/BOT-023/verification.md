---
task: BOT-023
run: RUN-0059
generated_at: 2026-12-05T13:40:53+00:00
---

# Verification Evidence — BOT-023

**Status:** Deterministic verification recorded below

## Acceptance criteria

- Unit tests pass for a compliant 1080x1920 30/1 h264/aac 12.0s -14.0 LUFS -1.2 dBTP payload
- Unit tests confirm hard failure with descriptive logged reason for each individual violation: 720x1280 resolution, 24/1 fps, non-h264 video, missing or non-aac audio, duration <10.0s or >15.0s or >1 frame off plan, integrated loudness -12.0 LUFS or -16.0 LUFS, and true peak -0.5 dBTP
- QualityChecker default min_duration in src/processors/quality_checker.py no longer rejects 10.0-14.9s reels
- python -m pytest -q tests/unit/test_quality_gate.py exits 0

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-05T13:26:49+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-05T13:27:05+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-05T13:27:05+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-05T13:27:05+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-05T13:27:07+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-05T13:27:07+00:00 |

## Agent-reported checks

- [x] Syntax compilation with Python >= 3.12 (DEC-034) — Ran `/opt/homebrew/bin/python3.12 --version` (Python 3.12.15) and `/opt/homebrew/bin/python3.12 -m py_compile src/rendering/__init__.py src/rendering/quality_gate.py src/processors/quality_checker.py tests/unit/__init__.py tests/unit/test_quality_gate.py` — exited 0 with no errors. _(reported by implementation, not independently verified)_
- [x] Unit test logic check for all 35 cases in tests/unit/test_quality_gate.py (sandbox stdlib harness) — Executed all 35 parametrized test cases in `tests/unit/test_quality_gate.py` under `/opt/homebrew/bin/python3.12` (Python 3.12.15) using an in-memory stdlib shim for pytest/yaml/logger/processors package init (because `.venv` is absent in the worktree and global Python 3.12 lacks third-party packages): `ALL 35 TEST CASES PASSED`. _(reported by implementation, not independently verified)_
- [ ] python -m pytest -q tests/unit/test_quality_gate.py and python -m pytest -q tests — Not run in sandbox: `.venv` does not exist in the isolated worktree and `/opt/homebrew/bin/python3.12` (Python 3.12.15) has only `pip` and `wheel` installed (`No module named pytest`), with no network access in the sandbox to install requirements.txt. Deferred to Project OS post-run verification outside the sandbox. _(reported by implementation, not independently verified)_
- [x] Unit tests pass for a compliant 1080x1920 30/1 h264/aac 12.0s -14.0 LUFS -1.2 dBTP payload — tests/unit/test_quality_gate.py::test_compliant_reel_passes: the default make_probe() is 1080x1920, '30/1', h264/aac, duration 12.000000, and make_ebur128_stderr defaults to i=-14.0, tp=-1.2. The test asserts passed is True, violations == [], the exact metrics dict, an INFO 'Quality gate passed' line and no ERROR records. It passed in my run (35 passed). _(reported by acceptance, not independently verified)_
- [x] Hard failure with a descriptive logged reason for each single violation (720x1280, 24/1 fps, non-h264, missing or non-aac audio, duration <10/>15/>1 frame off plan, -12.0 LUFS, -16.0 LUFS, -0.5 dBTP) — test_single_violation_fails_and_logs_error is parametrized over resolution-720x1280, fps-24, video-codec-hevc, missing-audio-stream, audio-codec-mp3, duration-below-min (9.5), duration-above-max (15.5), duration-off-plan (12.1 vs 12.0), lufs-too-loud (-12.0), lufs-too-quiet (-16.0) and true-peak-too-high (-0.5), plus fps 30000/1001 and 0/0. Each case asserts passed is False, the descriptive substring in violations, and the same substring in an ERROR caplog record. The out-of-range duration cases pass a matching expected_duration, so each one isolates a single violation. Implementation: quality_gate.py's video/audio/duration/loudness blocks and _finalize's logger.error. All cases passed. _(reported by acceptance, not independently verified)_
- [x] QualityChecker default min_duration no longer rejects 10.0-14.9s reels — src/processors/quality_checker.py:27-28 now defaults to min_duration=10.0, max_duration=15.0. test_quality_checker_defaults_accept_12s_reel asserts both defaults and that check_integrity on a mocked 12.0 s probe gives duration_ok True and quality_score 1.0. The check is inclusive (quality_checker.py:195 `min <= duration <= max`), so 10.0–14.9 s is accepted. _(reported by acceptance, not independently verified)_
- [x] python -m pytest -q tests/unit/test_quality_gate.py exits 0 — I ran `.venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_quality_gate.py` → '35 passed, 1 warning in 0.08s'. The full suite gave '191 passed', so there are no regressions. Project OS's deterministic `pytest -q` also exited 0. _(reported by acceptance, not independently verified)_
- [x] DEC-042: a --render-local output with no voiceover or music must strictly fail the loudness gate (no silence exception) — quality_gate.py has no skip path for silence: `not math.isfinite(integrated_lufs)` produces a violation. A missing audio stream gives the violation 'no audio stream'. test_silent_audio_neg_inf_lufs_fails asserts the failure and an ERROR log containing '-inf LUFS'. _(reported by acceptance, not independently verified)_
- [x] Scope: ffprobe/ffmpeg resolved via src/utils/executables.py; loudness measured with -af ebur128=peak=true; file existence/size checks; no new dependencies — quality_gate.py calls resolve_executable('ffprobe', config) and resolve_executable('ffmpeg', config). The ffmpeg argv ends with ['-af','ebur128=peak=true','-f','null','-'], which test_ffmpeg_argv_includes_ebur128_peak_true asserts. test_missing_file_fails_and_logs_error and test_empty_file_fails_size_check cover the file checks. Only stdlib imports are used. Fail-closed behaviour is covered by test_ffprobe_called_process_error_fails_closed and test_executable_not_found_fails_closed[ffprobe/ffmpeg]. _(reported by acceptance, not independently verified)_
- [x] Unit tests pass for a compliant 1080x1920 30/1 h264/aac 12.0s -14.0 LUFS -1.2 dBTP payload — test_compliant_reel_passes checks passed=True, an empty violations list, the exact metrics dict and an INFO 'Quality gate passed' log. It is among the 35 tests that passed in my .venv run. _(reported by evaluation, not independently verified)_
- [x] Hard failure with a descriptive logged reason for each individual violation — test_single_violation_fails_and_logs_error is parametrized over 720x1280, 24/1 fps, 30000/1001, 0/0, hevc, missing audio, mp3, 9.5 s, 15.5 s, 12.1 s against an expected 12.0 s, -12.0 LUFS, -16.0 LUFS and -0.5 dBTP. Each case asserts passed=False and that the substring appears both in the violations and in an ERROR caplog record. Boundary-value, -inf silence and fail-on-error tests are also included. _(reported by evaluation, not independently verified)_
- [x] QualityChecker default min_duration no longer rejects 10.0-14.9s reels — quality_checker.py now defaults to min_duration=10.0 and max_duration=15.0. test_quality_checker_defaults_accept_12s_reel asserts duration_ok is True and quality_score == 1.0. _(reported by evaluation, not independently verified)_
- [x] python -m pytest -q tests/unit/test_quality_gate.py exits 0 — My run of .venv/bin/python -m pytest -q tests/unit/test_quality_gate.py gave 35 passed, 1 warning. Project OS's full-suite `.venv/bin/python -m pytest -q` also exited 0. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-077: merge by tg:1685033650
