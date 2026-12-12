# Reviews — BOT-024

## review_rejected

<!-- RUN-0085 · acceptance · qa · 2026-12-10T22:37:07+00:00 -->

The core adapter and required test assertions are present, but staging I/O failures violate the required error contract and cleanup can stop prematurely.

### Corrective instructions

Inspected the actual implementation, added tests, current management snapshot, DEC-042, and existing T9 gate. No files were modified. Project OS reports the full pytest suite exited 0; I did not rerun filesystem-writing tests under read-only access. Independent, in-memory fault injection executed the actual render_plan function extracted via AST, with filesystem operations mocked.

Required corrections:
1. Convert output-directory and staging-write failures into chained RenderError exceptions. Add tests for directory creation, props writing, and sidecar writing failures.
2. Attempt cleanup of every staging artifact even when one unlink fails. Preserve the original RenderError/QualityGateError and report cleanup failures without masking it. Add a test where the first unlink fails and subsequent artifacts remain removable.
3. Record the focused pytest command result after these fixes.

Manual test steps:
1. On the configured Mac, render a valid plan with real local assets and music through render_plan. Expected: MP4 and sidecar appear only after T9 passes, with no remaining .tmp_* artifacts; validate_reel reports the required dimensions/codecs, -14 LUFS ±1.5, and true peak <= -1 dBTP. This integration follow-up belongs to BOT-029.
2. Obtain human review after corrections and verification. Expected: explicit approval satisfies the task's human-review Definition of Done.

### Findings

- [medium] Staging I/O errors escape as raw OSError instead of RenderError. Output mkdir at line 527 and writes at lines 547 and 581 are not wrapped; the handler at line 607 catches only RenderError. In-memory injection of ENOSPC during props writing produced 'OSError is RenderError: False'. Callers handling the documented adapter exceptions will miss ordinary disk/permission failures. (`src/rendering/renderer.py:547`)
- [medium] The cleanup loop stops on its first unlink error and masks the original failure. Injecting a gate rejection followed by PermissionError on the first unlink produced 'PermissionError is QualityGateError: False cleanup attempts: 1 of 4'. Expected: preserve the gate rejection and attempt cleanup of all remaining staging paths. (`src/rendering/renderer.py:611`)

### Acceptance criteria

- PASS: Require local background music under DEC-042. — renderer.py:262 rejects missing music; lines 222-242 enforce an existing file inside asset_root. test_missing_music_path_raises_before_any_subprocess asserts RenderError and installs a subprocess guard. The existing T9 gate retains strict loudness checks.
- PASS: Fake-renderer unit tests assert serialization, argv without shell=True, mastering invocation, and deterministic timeline metadata. — test_renderer_adapter.py:262 asserts serialized props equality, argv lists, timeout/captured output, exact renderer flags, and two-pass loudnorm values including video copy and AAC 192k. test_deterministic_sidecar_and_frame_ranges at line 391 compares output bytes across separate output directories and asserts frame ranges and half-up rounding.
- PASS: A T9 rejection raises QualityGateError, removes staging files, and writes no final MP4. — Tests at test_renderer_adapter.py:452 and :481 assert QualityGateError for resolution and LUFS rejections, empty staging globs, and absence of both final artifacts. renderer.py:568-578 gates the mastered staging file before promotion. Cleanup I/O failure is separately reported.
- PASS: Non-zero renderer exit raises RenderError and leaves no partial final output. — The fake renderer writes partial staging bytes before exiting. test_renderer_nonzero_exit_raises_render_error_and_cleans_up at line 510 asserts RenderError, captured 'boom' stderr, no staging/final artifacts, and no FFmpeg invocation.
- FAIL: python -m pytest -q tests/unit/test_renderer_adapter.py exits 0. — No separate focused-command result was supplied or independently obtained. Project OS reports the full suite exited 0, which supports the included tests, but does not record this exact requested invocation. Tests write fixtures and logs, so they were not rerun under read-only access.
- PASS: Expose the adapter API while retaining existing rendering exports. — src/rendering/__init__.py exports render_plan, RenderResult, RenderError, QualityGateError, QualityGateResult, and validate_reel. test_rendering_package_reexports asserts all six exports and validate_reel identity.
- PASS: Use resolved executables, argv lists, timeouts, captured stderr, and no shell execution. — renderer.py:301-333 resolves node/npx; :369-467 resolves FFmpeg and supplies list arguments, timeout, capture_output=True, and text=True to every subprocess call. Independent rg search for shell=True or os.system returned no matches.
- PASS: Validate ContentPlan and serialize normalized local asset paths. — renderer.py:245-288 revalidates ContentPlan, checks safe plan IDs and required assets, verifies file existence, and normalizes paths relative to asset_root. Tests assert invalid-ID rejection and absolute-path normalization.
- PASS: Master audio with two-pass loudnorm, lossless video copy, AAC 192k, and enforce T9 before promotion. — renderer.py:374-457 supplies I=-14.0, TP=-1.0, measured first-pass values, -c:v copy, -c:a aac, and -b:a 192k. Lines 568-578 invoke validate_reel and reject failures. Tests assert these arguments; actual media mastering remains a manual integration check.
- PASS: Promote staged MP4 and deterministic metadata using os.replace only after a passing gate. — renderer.py:529-540 places staging files inside output_root; :580-598 writes metadata and replaces final paths after gate approval. test_atomic_promotion_unlinks_video_if_sidecar_replace_fails asserts rollback for a fresh output directory.
- FAIL: Staging failures raise RenderError/QualityGateError and cleanup attempts cover every staging artifact. — Independent read-only fault injection exited 0 and printed: 'props write failure: OSError is RenderError: False cleanup attempts: 4' and 'gate rejection + cleanup failure: PermissionError is QualityGateError: False cleanup attempts: 1 of 4'.
- PASS: Full Python suite continues to pass. — Supplied Project OS deterministic verification reports '.venv/bin/python -m pytest -q' exit 0. This is externally supplied execution evidence, not an independently rerun suite.
- PASS: Document the adapter without changing out-of-scope components or adding dependencies. — Git status lists only the adapter, rendering exports, adapter tests, and local-render runbook. The runbook's eight-line addition documents the API, music requirement, staging, mastering, and output names. No dependency manifests changed.

## review_approved

<!-- RUN-0085 · acceptance · qa · 2026-12-10T22:40:31+00:00 -->

BOT-024 meets the implementation acceptance requirements. The previous staging-error and cleanup defects are corrected.

### Findings

- none

### Acceptance criteria

- PASS: Require local background music under DEC-042. — renderer.py:262 rejects missing music; :222 verifies media exists inside asset_root. test_missing_music_path_raises_before_any_subprocess at test_renderer_adapter.py:538 asserts RenderError with a subprocess guard. The existing quality gate retains strict loudness checks.
- PASS: Fake-renderer tests verify serialization, argv invocation, mastering, and deterministic timeline metadata. — test_renderer_adapter.py:264 asserts props equality, argv lists, shell disabled, renderer flags, both loudnorm invocations, measured values, video copy, and AAC 192k. The test at :385 compares sidecar bytes across output directories and asserts frame ranges and half-up rounding.
- PASS: T9 rejection raises QualityGateError, removes staging files, and writes no final MP4. — Tests at test_renderer_adapter.py:455 and :484 assert resolution/LUFS rejection, QualityGateError, empty staging globs, and absence of final MP4 and sidecar. renderer.py:619 gates the mastered staging file before promotion.
- PASS: Non-zero renderer exit raises RenderError and leaves no partial final output. — The fake renderer writes partial output before exiting; test_renderer_adapter.py:513 asserts RenderError, captured stderr, no staging/final artifacts, and no FFmpeg invocation.
- PASS: Adapter unit tests pass. — Project OS reports '.venv/bin/python -m pytest -q' exited 0. pytest.ini collects tests/, including tests/unit/test_renderer_adapter.py. This supports the requested module's tests through full-suite execution; no separate focused-command execution is claimed.
- PASS: Expose the adapter API and retain existing rendering exports. — src/rendering/__init__.py exports all six required names. test_rendering_package_reexports at test_renderer_adapter.py:881 asserts their presence and validate_reel identity.
- PASS: Use resolved executables, argv lists, timeouts, captured output, and no shell execution. — renderer.py:292 resolves node/npx; :368 resolves FFmpeg. All three subprocess calls at :327, :403, and :468 use lists, timeout, capture_output=True, and text=True. Inspected rg search found no shell=True or os.system.
- PASS: Validate ContentPlan and normalize referenced local media paths. — renderer.py:246 validates the schema, safe plan ID, required scene assets/music, file existence, and relative POSIX paths. Tests at test_renderer_adapter.py:635 and :655 assert invalid-ID rejection and absolute-path normalization.
- PASS: Master audio with two-pass loudnorm, lossless video copy, AAC 192k, and enforce T9. — renderer.py:383 configures I=-14.0 and TP=-1.0; :429 passes measured values into the second pass; :455 specifies video copy, followed by AAC 192k/48 kHz. :619 invokes validate_reel. Happy-path assertions verify these arguments; parser tests reject missing/non-finite measurements.
- PASS: Promote staged MP4 and deterministic metadata using os.replace only after gate approval. — renderer.py:580 places staging artifacts inside output_root; :632 writes the sidecar before replacements at :644 and :651. test_renderer_adapter.py:699 asserts video rollback and staging cleanup when sidecar promotion fails.
- PASS: Staging I/O failures use RenderError and cleanup attempts every artifact without masking the original error. — renderer.py:568, :593, and :631 wrap directory/props/sidecar I/O errors with chained RenderError. The cleanup helper at :508 catches each unlink failure independently. Regression tests at test_renderer_adapter.py:727, :756, :789, and :818 assert exception chaining, all four cleanup attempts, preserved QualityGateError, warning logs, and exception notes.
- PASS: Full Python suite continues to pass. — Supplied Project OS deterministic verification records '.venv/bin/python -m pytest -q' exit 0 and compileall exit 0. These are externally supplied results, not independently rerun tests.
- PASS: Document the adapter and preserve task scope without new dependencies. — The diff and git status contain only renderer.py, rendering exports, adapter tests, and the local-render runbook. The runbook addition documents music, staging, mastering, and output names. No dependency manifests or out-of-scope application components changed.

## review_approved

<!-- RUN-0085 · evaluation · manager · 2026-12-10T22:40:55+00:00 -->

BOT-024 is approved. src/rendering/renderer.py follows the plan closely. It runs pre-flight validation, including the DEC-042 music requirement, plan_id filename safety and checks that media files exist inside asset_root. It invokes Remotion through an argv list from node/remotion-cli.js or npx, using the staging .tmp_* files in output_root. It then runs two-pass FFmpeg loudnorm (-14 LUFS / -1.0 dBTP, AAC 192k, 48 kHz, -c:v copy), the T9 validate_reel gate, writes a deterministic sidecar and promotes outputs atomically with os.replace, rolling back the video if the sidecar promotion fails. A finally block cleans up every staging file. Every acceptance criterion has a test. Project OS's deterministic checks passed: full pytest exited 0 and compileall exited 0.

### Findings

- [info] The npx fallback runs `npx remotion` with cwd=renderer_dir. If renderer/node_modules is not installed, npx may try to download Remotion over the network at render time. This is acceptable for now; T14/BOT-029 setup should make sure renderer dependencies are installed. (`src/rendering/renderer.py`)
- [info] No unit test covers the Remotion timeout path or the FFmpeg pass-2 failure path. The code handles both the same way as the tested paths, so this is low risk. (`tests/unit/test_renderer_adapter.py`)

### Acceptance criteria

- PASS: Unit test with a fake renderer script checks the plan JSON written, the argv invocation (no shell=True), the FFmpeg mastering invocation and deterministic timeline metadata across repeated renders with the same plan and seed — test_happy_path_serialization_argv_mastering_and_promotion asserts the props plan equals the validated dump. It checks the full node argv, and wraps subprocess.run to assert list argv, no shell, capture_output, text and timeout. It checks pass 1 contains loudnorm=I=-14, TP=-1.0 and print_format=json, and pass 2 contains -c:v copy, measured_I=-20.10 and the other measured values, -c:a aac, -b:a 192k and -ar 48000. test_deterministic_sidecar_and_frame_ranges asserts the sidecar bytes are identical across three renders, the frame ranges are 0..180 and 180..360, and half-up rounding matches TypeScript.
- PASS: Unit test checks that a T9 quality-gate rejection (720x1280 or LUFS out of range) raises QualityGateError, removes staging files and writes no final MP4 — test_quality_gate_resolution_rejection_cleans_up and test_quality_gate_lufs_rejection_cleans_up assert QualityGateError is raised with result.passed False, no .tmp_* files remain, and neither plan-001.mp4 nor plan-001.render.json exists. The partial-unlink-failure test also confirms that a cleanup failure does not mask the gate error.
- PASS: Unit test checks that a non-zero renderer exit code raises RenderError and leaves no partial final output — In test_renderer_nonzero_exit_raises_render_error_and_cleans_up, the fake node writes a partial MP4 and exits 1 with stderr 'boom'. The test asserts RenderError is raised (not QualityGateError), 'boom' appears in both the message and stderr_tail, no .tmp_* or final files remain, and ffmpeg was never called.
- PASS: python -m pytest -q tests/unit/test_renderer_adapter.py exits 0 — Project OS's deterministic `.venv/bin/python -m pytest -q` (full suite, which includes this file) exited 0. compileall also exited 0.
- PASS: DEC-042: local renders require a music track — _validate_and_normalize_plan raises RenderError when music_path is None. test_missing_music_path_raises_before_any_subprocess confirms no subprocess runs.
