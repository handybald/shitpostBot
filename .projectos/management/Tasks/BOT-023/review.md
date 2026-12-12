# Reviews — BOT-023

## review_approved

<!-- RUN-0059 · acceptance · qa · 2026-12-05T13:27:59+00:00 -->

BOT-023 meets all four acceptance criteria. src/rendering/quality_gate.py adds a hard pass/fail gate: ffprobe plus ffmpeg `ebur128=peak=true`, both resolved through resolve_executable. QualityChecker now defaults to 10.0–15.0 s. I ran the new unit tests (35 passed) and the full suite (191 passed) with the project .venv. I found no high or critical issues; there are a few low/info notes.

### Findings

- [low] This change also affects the legacy pipeline. The orchestrator builds QualityChecker() with defaults (src/controllers/orchestrator.py:83), and max_duration dropped from 180 to 15 s, while config.yaml:70 still allows content.generation.max_duration: 90. A legacy reel longer than 15 s now loses 0.2 points (quality_checker.py:195-202). On its own that leaves 0.8, which still clears the 0.75 threshold, but combined with any other deduction the reel is now rejected. The task requested this alignment, so it is in scope; it is still a behaviour change to note. (`src/processors/quality_checker.py`)
- [info] The duration check uses format.duration, not the video stream's duration, with a ±1/30 s tolerance. AAC encoder priming and padding can make the container longer than the video by about 20–25 ms. That fits within one frame but leaves little margin, so it should be confirmed on a real render (manual step 3). (`src/rendering/quality_gate.py`)
- [info] The ebur128 summary regexes have only been tested against synthetic stderr. They are not yet confirmed against the installed ffmpeg version's output format (manual step 2). If the format differs, the gate fails closed with 'loudness measurement failed' rather than passing a bad reel. (`src/rendering/quality_gate.py`)
- [info] validate_reel is not yet called from the orchestrator or the render path, as the plan intends (integration is planned for BOT-024/BOT-028). Until then the hard gate does not protect production output. (`src/rendering/quality_gate.py`)

### Acceptance criteria

- PASS: Unit tests pass for a compliant 1080x1920 30/1 h264/aac 12.0s -14.0 LUFS -1.2 dBTP payload — tests/unit/test_quality_gate.py::test_compliant_reel_passes: the default make_probe() is 1080x1920, '30/1', h264/aac, duration 12.000000, and make_ebur128_stderr defaults to i=-14.0, tp=-1.2. The test asserts passed is True, violations == [], the exact metrics dict, an INFO 'Quality gate passed' line and no ERROR records. It passed in my run (35 passed).
- PASS: Hard failure with a descriptive logged reason for each single violation (720x1280, 24/1 fps, non-h264, missing or non-aac audio, duration <10/>15/>1 frame off plan, -12.0 LUFS, -16.0 LUFS, -0.5 dBTP) — test_single_violation_fails_and_logs_error is parametrized over resolution-720x1280, fps-24, video-codec-hevc, missing-audio-stream, audio-codec-mp3, duration-below-min (9.5), duration-above-max (15.5), duration-off-plan (12.1 vs 12.0), lufs-too-loud (-12.0), lufs-too-quiet (-16.0) and true-peak-too-high (-0.5), plus fps 30000/1001 and 0/0. Each case asserts passed is False, the descriptive substring in violations, and the same substring in an ERROR caplog record. The out-of-range duration cases pass a matching expected_duration, so each one isolates a single violation. Implementation: quality_gate.py's video/audio/duration/loudness blocks and _finalize's logger.error. All cases passed.
- PASS: QualityChecker default min_duration no longer rejects 10.0-14.9s reels — src/processors/quality_checker.py:27-28 now defaults to min_duration=10.0, max_duration=15.0. test_quality_checker_defaults_accept_12s_reel asserts both defaults and that check_integrity on a mocked 12.0 s probe gives duration_ok True and quality_score 1.0. The check is inclusive (quality_checker.py:195 `min <= duration <= max`), so 10.0–14.9 s is accepted.
- PASS: python -m pytest -q tests/unit/test_quality_gate.py exits 0 — I ran `.venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_quality_gate.py` → '35 passed, 1 warning in 0.08s'. The full suite gave '191 passed', so there are no regressions. Project OS's deterministic `pytest -q` also exited 0.
- PASS: DEC-042: a --render-local output with no voiceover or music must strictly fail the loudness gate (no silence exception) — quality_gate.py has no skip path for silence: `not math.isfinite(integrated_lufs)` produces a violation. A missing audio stream gives the violation 'no audio stream'. test_silent_audio_neg_inf_lufs_fails asserts the failure and an ERROR log containing '-inf LUFS'.
- PASS: Scope: ffprobe/ffmpeg resolved via src/utils/executables.py; loudness measured with -af ebur128=peak=true; file existence/size checks; no new dependencies — quality_gate.py calls resolve_executable('ffprobe', config) and resolve_executable('ffmpeg', config). The ffmpeg argv ends with ['-af','ebur128=peak=true','-f','null','-'], which test_ffmpeg_argv_includes_ebur128_peak_true asserts. test_missing_file_fails_and_logs_error and test_empty_file_fails_size_check cover the file checks. Only stdlib imports are used. Fail-closed behaviour is covered by test_ffprobe_called_process_error_fails_closed and test_executable_not_found_fails_closed[ffprobe/ffmpeg].

## review_approved

<!-- RUN-0059 · evaluation · manager · 2026-12-05T13:28:24+00:00 -->

I'm approving BOT-023. The diff adds src/rendering/quality_gate.py, a hard pass/fail gate. It checks file existence and size, 1080x1920, exactly 30/1 fps, h264 video, aac audio, a 10.0–15.0 s duration within ±1/30 s of the plan, integrated loudness in [-15.5, -12.5] LUFS and true peak <= -1.0 dBTP. ffprobe and ffmpeg (`-af ebur128=peak=true`) are both found through resolve_executable. Silence (-inf LUFS) fails, as DEC-042 requires. QualityChecker now defaults to 10.0–15.0 s and nothing else in it changed. Project OS ran the full suite and it exited 0. I re-ran tests/unit/test_quality_gate.py with .venv and got 35 passed.

### Findings

- [info] validate_reel is not wired into the orchestrator or video generator yet. This is intentional: integration is planned for BOT-024/BOT-028. (`src/rendering/quality_gate.py`)
- [low] The ebur128 Summary regexes are only tested against synthetic stderr. A different ffmpeg version could format the output differently. If it does, the gate fails rather than passes (ValueError → violation), so the cost is false rejections, not bad reels getting through. (`src/rendering/quality_gate.py`)
- [info] QualityChecker's maximum duration dropped from 180 s to 15 s. The task asked for this, but any caller that relied on the default for longer videos will now see duration_ok=False, a soft score deduction. (`src/processors/quality_checker.py`)

### Acceptance criteria

- PASS: Unit tests pass for a compliant 1080x1920 30/1 h264/aac 12.0s -14.0 LUFS -1.2 dBTP payload — test_compliant_reel_passes checks passed=True, an empty violations list, the exact metrics dict and an INFO 'Quality gate passed' log. It is among the 35 tests that passed in my .venv run.
- PASS: Hard failure with a descriptive logged reason for each individual violation — test_single_violation_fails_and_logs_error is parametrized over 720x1280, 24/1 fps, 30000/1001, 0/0, hevc, missing audio, mp3, 9.5 s, 15.5 s, 12.1 s against an expected 12.0 s, -12.0 LUFS, -16.0 LUFS and -0.5 dBTP. Each case asserts passed=False and that the substring appears both in the violations and in an ERROR caplog record. Boundary-value, -inf silence and fail-on-error tests are also included.
- PASS: QualityChecker default min_duration no longer rejects 10.0-14.9s reels — quality_checker.py now defaults to min_duration=10.0 and max_duration=15.0. test_quality_checker_defaults_accept_12s_reel asserts duration_ok is True and quality_score == 1.0.
- PASS: python -m pytest -q tests/unit/test_quality_gate.py exits 0 — My run of .venv/bin/python -m pytest -q tests/unit/test_quality_gate.py gave 35 passed, 1 warning. Project OS's full-suite `.venv/bin/python -m pytest -q` also exited 0.
