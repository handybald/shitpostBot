---
task: BOT-024
run: RUN-0085
generated_at: 2026-12-11T22:35:00+00:00
---

# Verification Evidence — BOT-024

**Status:** Deterministic verification recorded below

## Acceptance criteria

- Unit test with a fake renderer script verifies plan JSON serialization, argv invocation (no shell=True), FFmpeg mastering invocation, and deterministic timeline metadata across repeated renders with the same plan and seed
- Unit test verifies that a T9 quality-gate rejection (e.g., 720x1280 or out-of-range LUFS) raises QualityGateError, removes staging files, and writes no final MP4
- Unit test verifies non-zero renderer exit code raises RenderError and leaves no partial final output
- python -m pytest -q tests/unit/test_renderer_adapter.py exits 0

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-10T22:34:52+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-10T22:35:07+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-10T22:35:07+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-10T22:35:07+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-10T22:35:16+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-10T22:35:16+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-10T22:39:24+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-10T22:39:25+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-10T22:39:25+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-10T22:39:25+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-10T22:39:30+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-10T22:39:30+00:00 |

## Agent-reported checks

- [x] Focused renderer adapter unit tests pass (python -m pytest -q tests/unit/test_renderer_adapter.py) — .venv/bin/python -m pytest -q tests/unit/test_renderer_adapter.py -> exit 0: "26 passed, 1 warning in 1.31s" _(reported by implementation, not independently verified)_
- [x] Full pytest suite continues to pass (python -m pytest -q) — .venv/bin/python -m pytest -q -> exit 0: "483 passed, 217 warnings in 5.03s" _(reported by implementation, not independently verified)_
- [x] No shell=True or os.system in src/rendering/renderer.py — grep -nE "shell=True|os\.system" src/rendering/renderer.py -> no matches (exit 0) _(reported by implementation, not independently verified)_
- [x] Python syntax compilation of rendering package and tests — .venv/bin/python -m compileall -q src/rendering tests/unit/test_renderer_adapter.py -> exit 0 (no errors) _(reported by implementation, not independently verified)_
- [x] Require local background music under DEC-042. — renderer.py:262 rejects missing music; :222 verifies media exists inside asset_root. test_missing_music_path_raises_before_any_subprocess at test_renderer_adapter.py:538 asserts RenderError with a subprocess guard. The existing quality gate retains strict loudness checks. _(reported by acceptance, not independently verified)_
- [x] Fake-renderer tests verify serialization, argv invocation, mastering, and deterministic timeline metadata. — test_renderer_adapter.py:264 asserts props equality, argv lists, shell disabled, renderer flags, both loudnorm invocations, measured values, video copy, and AAC 192k. The test at :385 compares sidecar bytes across output directories and asserts frame ranges and half-up rounding. _(reported by acceptance, not independently verified)_
- [x] T9 rejection raises QualityGateError, removes staging files, and writes no final MP4. — Tests at test_renderer_adapter.py:455 and :484 assert resolution/LUFS rejection, QualityGateError, empty staging globs, and absence of final MP4 and sidecar. renderer.py:619 gates the mastered staging file before promotion. _(reported by acceptance, not independently verified)_
- [x] Non-zero renderer exit raises RenderError and leaves no partial final output. — The fake renderer writes partial output before exiting; test_renderer_adapter.py:513 asserts RenderError, captured stderr, no staging/final artifacts, and no FFmpeg invocation. _(reported by acceptance, not independently verified)_
- [x] Adapter unit tests pass. — Project OS reports '.venv/bin/python -m pytest -q' exited 0. pytest.ini collects tests/, including tests/unit/test_renderer_adapter.py. This supports the requested module's tests through full-suite execution; no separate focused-command execution is claimed. _(reported by acceptance, not independently verified)_
- [x] Expose the adapter API and retain existing rendering exports. — src/rendering/__init__.py exports all six required names. test_rendering_package_reexports at test_renderer_adapter.py:881 asserts their presence and validate_reel identity. _(reported by acceptance, not independently verified)_
- [x] Use resolved executables, argv lists, timeouts, captured output, and no shell execution. — renderer.py:292 resolves node/npx; :368 resolves FFmpeg. All three subprocess calls at :327, :403, and :468 use lists, timeout, capture_output=True, and text=True. Inspected rg search found no shell=True or os.system. _(reported by acceptance, not independently verified)_
- [x] Validate ContentPlan and normalize referenced local media paths. — renderer.py:246 validates the schema, safe plan ID, required scene assets/music, file existence, and relative POSIX paths. Tests at test_renderer_adapter.py:635 and :655 assert invalid-ID rejection and absolute-path normalization. _(reported by acceptance, not independently verified)_
- [x] Master audio with two-pass loudnorm, lossless video copy, AAC 192k, and enforce T9. — renderer.py:383 configures I=-14.0 and TP=-1.0; :429 passes measured values into the second pass; :455 specifies video copy, followed by AAC 192k/48 kHz. :619 invokes validate_reel. Happy-path assertions verify these arguments; parser tests reject missing/non-finite measurements. _(reported by acceptance, not independently verified)_
- [x] Promote staged MP4 and deterministic metadata using os.replace only after gate approval. — renderer.py:580 places staging artifacts inside output_root; :632 writes the sidecar before replacements at :644 and :651. test_renderer_adapter.py:699 asserts video rollback and staging cleanup when sidecar promotion fails. _(reported by acceptance, not independently verified)_
- [x] Staging I/O failures use RenderError and cleanup attempts every artifact without masking the original error. — renderer.py:568, :593, and :631 wrap directory/props/sidecar I/O errors with chained RenderError. The cleanup helper at :508 catches each unlink failure independently. Regression tests at test_renderer_adapter.py:727, :756, :789, and :818 assert exception chaining, all four cleanup attempts, preserved QualityGateError, warning logs, and exception notes. _(reported by acceptance, not independently verified)_
- [x] Full Python suite continues to pass. — Supplied Project OS deterministic verification records '.venv/bin/python -m pytest -q' exit 0 and compileall exit 0. These are externally supplied results, not independently rerun tests. _(reported by acceptance, not independently verified)_
- [x] Document the adapter and preserve task scope without new dependencies. — The diff and git status contain only renderer.py, rendering exports, adapter tests, and the local-render runbook. The runbook addition documents music, staging, mastering, and output names. No dependency manifests or out-of-scope application components changed. _(reported by acceptance, not independently verified)_
- [x] Unit test with a fake renderer script checks the plan JSON written, the argv invocation (no shell=True), the FFmpeg mastering invocation and deterministic timeline metadata across repeated renders with the same plan and seed — test_happy_path_serialization_argv_mastering_and_promotion asserts the props plan equals the validated dump. It checks the full node argv, and wraps subprocess.run to assert list argv, no shell, capture_output, text and timeout. It checks pass 1 contains loudnorm=I=-14, TP=-1.0 and print_format=json, and pass 2 contains -c:v copy, measured_I=-20.10 and the other measured values, -c:a aac, -b:a 192k and -ar 48000. test_deterministic_sidecar_and_frame_ranges asserts the sidecar bytes are identical across three renders, the frame ranges are 0..180 and 180..360, and half-up rounding matches TypeScript. _(reported by evaluation, not independently verified)_
- [x] Unit test checks that a T9 quality-gate rejection (720x1280 or LUFS out of range) raises QualityGateError, removes staging files and writes no final MP4 — test_quality_gate_resolution_rejection_cleans_up and test_quality_gate_lufs_rejection_cleans_up assert QualityGateError is raised with result.passed False, no .tmp_* files remain, and neither plan-001.mp4 nor plan-001.render.json exists. The partial-unlink-failure test also confirms that a cleanup failure does not mask the gate error. _(reported by evaluation, not independently verified)_
- [x] Unit test checks that a non-zero renderer exit code raises RenderError and leaves no partial final output — In test_renderer_nonzero_exit_raises_render_error_and_cleans_up, the fake node writes a partial MP4 and exits 1 with stderr 'boom'. The test asserts RenderError is raised (not QualityGateError), 'boom' appears in both the message and stderr_tail, no .tmp_* or final files remain, and ffmpeg was never called. _(reported by evaluation, not independently verified)_
- [x] python -m pytest -q tests/unit/test_renderer_adapter.py exits 0 — Project OS's deterministic `.venv/bin/python -m pytest -q` (full suite, which includes this file) exited 0. compileall also exited 0. _(reported by evaluation, not independently verified)_
- [x] DEC-042: local renders require a music track — _validate_and_normalize_plan raises RenderError when music_path is None. test_missing_music_path_raises_before_any_subprocess confirms no subprocess runs. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-104: merge by tg:1685033650
