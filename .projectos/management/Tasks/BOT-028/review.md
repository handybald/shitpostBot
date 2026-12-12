# Reviews — BOT-028

## review_rejected

<!-- RUN-0087 · acceptance · qa · 2026-12-11T22:58:04+00:00 -->

The acceptance tests cover the requested behavior, but count mode retains an Instagram/S3 import dependency that violates isolation.

### Corrective instructions

Correction required: remove the transitive publishing imports reached by the count-mode Gemini import. Add a fresh-process isolation test for count mode that blocks forbidden imports; the existing constructor patches and direct-import AST check do not detect this dependency.

Verification basis: inspected working-directory code, test assertions, accepted decisions, and supplied Project OS results. Project OS reports the full pytest suite and compileall exited 0. I did not rerun pytest because these tests create files and this invocation permits no writes. A read-only Python probe with bytecode disabled and logging stubbed confirmed that importing the Gemini generator fails when boto3 is unavailable: src/services/__init__.py:3 imports InstagramService, then src/services/instagram.py:24 imports boto3. No files were modified.

Manual test steps
1. On the Mac mini, run --render-local --plans with valid local assets and real music. Expect exit 0, a playable MP4, metadata, and a succeeded manifest entry; verify loudness is -14 LUFS ±1.5 and true peak <= -1 dBTP.
2. Repeat that command unchanged. Expect the plan to be skipped and its output preserved.
3. With Gemini credentials configured, run --render-local --count 1 --theme sigma_mindset. Expect a persisted plan JSON, quality-gated MP4, and no database or publishing activity.
4. Obtain human review approval after the isolation correction; human sign-off is not established by this QA review.

### Findings

- [medium] Count mode still requires publishing dependencies. src/rendering/local_runner.py:580 imports src.services.gemini_content_generator, which executes src/services/__init__.py:3 and imports InstagramService; instagram.py:24 then imports boto3. A read-only fresh-process probe with sys.modules['boto3'] = None reproduced ModuleNotFoundError through this chain. Expected: both local modes work independently of Instagram/S3 dependencies. Actual: count mode fails before generation if boto3 is unavailable. The tests preload the services package and only check direct imports or construction, missing this transitive dependency. (`src/rendering/local_runner.py`)

### Acceptance criteria

- PASS: AC1: Offline CLI test uses FakeAssetProvider and a fake renderer without initializing Telegram, S3, InstagramService, or APScheduler. — tests/unit/test_render_local_cli.py:187 patches forbidden constructors/factories to raise, invokes main.main with --plans and --asset-provider fake, and asserts exit 0 and generated assets. tests/conftest.py:119 defines the autouse no_real_network fixture. Supplied full-suite verification exited 0.
- PASS: AC2: A failed batch resumes by rendering only the previously failed plan. — test_resumable_batch_manifest_skips_succeeded_and_retries_failed at tests/unit/test_render_local_cli.py:266 asserts three initial calls, one failure, two successes, and only batch-2 rendered on retry with attempts incremented to 2.
- PASS: AC3: Structured logs include plan_id, scene_id, provider, seed, status, and output_path. — tests/unit/test_render_local_cli.py:407 checks all six LogRecord attributes and JSON keys, their equality, scene identities, provider, seed, status, and output paths. local_runner.py:65 implements these fields.
- PASS: AC4: Render and quality-gate failures return non-zero and do not report broken MP4 outputs. — tests/unit/test_render_local_cli.py:489 parametrizes RenderError and QualityGateError, asserting exit 1, null manifest and plan-log output paths, absent final MP4, and no MP4 path in stdout. renderer.py:621 gates output before promotion.
- PASS: AC5: tests/unit/test_render_local_cli.py passes pytest. — Supplied Project OS result: .venv/bin/python -m pytest -q exited 0; pytest.ini includes tests, including this module. This supports the module's tests passing within the full suite; the standalone targeted command was not independently executed.
- PASS: DEC-042: Require local background music and preserve strict loudness gating. — local_runner.py:209 resolves mandatory music; test_missing_music_fails_without_calling_renderer and test_deterministic_music_selection_by_seed assert failure and deterministic selection respectively. renderer.py:621 invokes validate_reel; quality_gate.py:28-30 defines -14 LUFS, 1.5 tolerance, and -1 dBTP maximum.
- PASS: DEC-044: Support count and plans modes with filesystem-only persistence and no SQLite writes. — main.py:137-238 parses and dispatches both modes. tests/unit/test_render_local_cli.py:614 asserts count-mode plan persistence and generation-error handling. The CLI isolation test blocks setup_database/get_engine; local_runner.py persists JSON and has no database calls.
- FAIL: Objective: Both local-render modes have zero dependency on Telegram, S3, Instagram, or APScheduler. — Count-mode import at local_runner.py:580 reaches services/__init__.py:3 and instagram.py:24. The read-only import probe reproduced ModuleNotFoundError when boto3 was blocked.
- PASS: Implementation-plan criterion: Existing tests continue to pass. — Supplied deterministic Project OS verification reports .venv/bin/python -m pytest -q exited 0. No test count or detailed output was supplied; I did not independently rerun it.

## review_approved

<!-- RUN-0087 · acceptance · qa · 2026-12-11T23:01:52+00:00 -->

BOT-028 meets the acceptance criteria. The previous count-mode import-isolation defect is resolved.

### Findings

- none

### Acceptance criteria

- PASS: DEC-042: Require local background music and preserve strict loudness gating. — src/rendering/local_runner.py:209 selects music or raises; tests/unit/test_render_local_cli.py:552 asserts missing music fails with the expected error, and :592 checks deterministic selection. src/rendering/renderer.py:263 requires music and :621 invokes validate_reel before promotion. src/rendering/quality_gate.py:337 enforces the LUFS window and :347 the true-peak ceiling.
- PASS: DEC-044: Support count/theme and plans/manifest modes with filesystem-only persistence. — main.py:140 defines the CLI and :215 dispatches directly to the local runner. tests/unit/test_render_local_cli.py:618 checks generated-plan persistence and generation failures; :910 and :1046 exercise both CLI modes in fresh processes with SQLAlchemy and database imports blocked.
- PASS: Offline end-to-end CLI test uses FakeAssetProvider and a fake renderer without initializing publishing or scheduling components. — tests/unit/test_render_local_cli.py:191 forbids database, Telegram, orchestrator, Instagram, APScheduler, and boto3 calls, invokes main.main, and asserts exit 0 and fake assets. tests/conftest.py:119 supplies autouse no_real_network. Fresh-process tests at :910 and :1046 additionally block forbidden imports and socket connections. Project OS reports full-suite exit 0.
- PASS: Resumable manifest skips succeeded plans and retries only the failed plan. — tests/unit/test_render_local_cli.py:270 asserts the first three-plan run exits 1 with two successes and one failure; the second run calls the renderer only for batch-2, exits 0, and increments only its attempts. :340 additionally checks deleted outputs and changed plans.
- PASS: Structured logs include plan_id, scene_id, provider, seed, status, and output_path. — tests/unit/test_render_local_cli.py:411 checks all six LogRecord attributes and matching JSON fields, then asserts scene and plan values. src/rendering/local_runner.py:65 constructs these fields for every runner event.
- PASS: Render and T9 quality-gate failures exit non-zero without reporting broken MP4 outputs. — tests/unit/test_render_local_cli.py:493 is parameterized for RenderError and QualityGateError and asserts exit 1, failed manifest state, null output/metadata paths, error logs, no final MP4, and no MP4 path in stdout. main.py:240 propagates the runner exit code.
- PASS: python -m pytest -q tests/unit/test_render_local_cli.py exits 0. — Supported by Project OS's supplied `.venv/bin/python -m pytest -q` exit 0, which includes this normally discovered test module under pytest.ini's testpaths=tests. A separate targeted invocation was not supplied or independently executed.
- PASS: Existing tests continue to pass. — Project OS deterministic verification reports `.venv/bin/python -m pytest -q` exit 0. tests/unit/test_render_local_cli.py:1150 also checks compatibility of the three lazy service exports.
- PASS: Python source compiles successfully. — Project OS deterministic verification reports `.venv/bin/python -m compileall -q src main.py` exit 0.

## review_approved

<!-- RUN-0087 · evaluation · manager · 2026-12-11T23:02:28+00:00 -->

BOT-028 meets every acceptance criterion, and Project OS verification passed: the full pytest suite, compileall, pip check and bash -n all exited 0. I also ran tests/unit/test_render_local_cli.py read-only (27 passed). The --render-local path is isolated: main.py imports the heavy modules lazily, local_runner never imports controllers, database, Instagram, boto3 or APScheduler, and src.services uses lazy exports. Two fresh-process tests block those imports and still succeed in both --plans and --count modes.

### Findings

- [info] src/services/__init__.py was changed to lazy exports. It was outside the plan's allowed file list, but the change is justified for import isolation, and backward compatibility is tested and used by orchestrator.py. (`src/services/__init__.py`)
- [low] Plan-level failure logs pass provider=target_provider. When there is no --asset-provider override, that falls back to scene.asset_source, which is acceptable. Separately, the plan said `--language` defaults to en, but argparse uses None and the code maps it to 'en' so it can detect misuse with --plans. The behaviour is equivalent. (`src/rendering/local_runner.py`)
- [info] In --count mode Gemini is still called over the network for planning, as allowed by DEC-044 and documented in the runbook. Asset generation and rendering stay local. (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- PASS: Unit test under no_real_network confirms --render-local runs end-to-end with FakeAssetProvider and a fake renderer without initializing Telegram, S3, InstagramService or APScheduler — test_end_to_end_cli_isolation_and_no_db runs main.main(['--render-local','--plans',...,'--asset-provider','fake']) with setup_database, get_engine, TelegramBot, BotOrchestrator, InstagramService, AsyncIOScheduler and boto3.client/resource all monkeypatched to raise; it exits 0. The no_real_network fixture is autouse (tests/conftest.py:119). Two fresh-process tests also block those modules at import time in plans and count modes.
- PASS: Resumable batch manifest: when 1 of N plans fails, a re-run skips succeeded plans and renders only the failed one — test_resumable_batch_manifest_skips_succeeded_and_retries_failed: 3 plans, batch-2 raises RenderError, first run exits 1. The second run's renderer calls == ['batch-2'], it exits 0, and attempts goes to 2. test_rerenders_when_output_deleted_or_plan_changed covers the sha and missing-file rules.
- PASS: Structured log records include plan_id, scene_id, provider, seed, status and output_path — test_structured_log_fields_for_scenes_and_plan checks all six attributes on the records and in the parsed JSON message, for 2 scene records (provider=fake, seed=777, asset_ready) and 1 plan record (remotion, succeeded, the mp4 path).
- PASS: A render or T9 quality-gate failure exits non-zero and does not report a broken MP4 — test_render_and_quality_gate_failures_exit_nonzero_and_hide_broken_mp4 is parametrized over RenderError and QualityGateError (with a failing QualityGateResult). It asserts exit 1, no <plan_id>.mp4 on disk, a manifest entry with output_path null and an error string, a log record with output_path None, and no '.mp4' in stdout.
- PASS: python -m pytest -q tests/unit/test_render_local_cli.py exits 0 — Ran it read-only in the worktree venv: 27 passed, 1 warning in 0.81s. Project OS's full `.venv/bin/python -m pytest -q` also exited 0.
