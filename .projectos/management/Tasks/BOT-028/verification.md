---
task: BOT-028
run: RUN-0087
generated_at: 2026-12-12T19:35:45+00:00
---

# Verification Evidence — BOT-028

**Status:** Deterministic verification recorded below

## Acceptance criteria

- Unit test under no_real_network confirms --render-local executes end-to-end with FakeAssetProvider and fake renderer without initializing Telegram, S3, InstagramService, or APScheduler
- Unit test verifies resumable batch manifest: when 1 of N plans fails, re-running skips already-succeeded plans and renders only the failed plan
- Unit test asserts structured log records include plan_id, scene_id, provider, seed, status, and output_path
- Unit test verifies a render or T9 quality-gate failure exits non-zero and does not report a broken MP4 as output
- python -m pytest -q tests/unit/test_render_local_cli.py exits 0

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-11T22:56:25+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-11T22:56:41+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-11T22:56:41+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-11T22:56:41+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-11T22:56:52+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-11T22:56:52+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-11T23:00:53+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-11T23:00:53+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-11T23:00:53+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-11T23:00:53+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-11T23:00:59+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-11T23:00:59+00:00 |

## Agent-reported checks

- [x] python -m pytest -q tests/unit/test_render_local_cli.py exits 0 — Ran `.venv/bin/python -m pytest -q tests/unit/test_render_local_cli.py` in worktree: 27 passed, 1 warning in 1.02s (exit code 0). Includes fresh-process count-mode and plans-mode isolation tests blocking boto3/botocore/telegram/apscheduler/sqlalchemy/src.controllers/src.database/src.services.instagram. _(reported by implementation, not independently verified)_
- [x] python -m pytest -q (full suite) exits 0 — Ran `.venv/bin/python -m pytest -q` in worktree: 510 passed, 217 warnings in 5.63s (exit code 0). _(reported by implementation, not independently verified)_
- [x] python -m compileall -q src main.py exits 0 — Ran `.venv/bin/python -m compileall -q src main.py` in worktree: exited with code 0 and no output. _(reported by implementation, not independently verified)_
- [x] Fresh-process import probe with boto3 and publishing/DB/scheduler modules blocked succeeds for GeminiContentGenerator — Ran isolated `.venv/bin/python -c` probe with `sys.modules[m] = None` for boto3, botocore, telegram, apscheduler, sqlalchemy, src.controllers, src.database, and src.services.instagram: `from src.services.gemini_content_generator import GeminiContentGenerator` exited 0 (`OK: ('redpill_reality', 'sigma_mindset')`). Transitive import inspection confirmed zero forbidden modules loaded. _(reported by implementation, not independently verified)_
- [x] DEC-042: Require local background music and preserve strict loudness gating. — src/rendering/local_runner.py:209 selects music or raises; tests/unit/test_render_local_cli.py:552 asserts missing music fails with the expected error, and :592 checks deterministic selection. src/rendering/renderer.py:263 requires music and :621 invokes validate_reel before promotion. src/rendering/quality_gate.py:337 enforces the LUFS window and :347 the true-peak ceiling. _(reported by acceptance, not independently verified)_
- [x] DEC-044: Support count/theme and plans/manifest modes with filesystem-only persistence. — main.py:140 defines the CLI and :215 dispatches directly to the local runner. tests/unit/test_render_local_cli.py:618 checks generated-plan persistence and generation failures; :910 and :1046 exercise both CLI modes in fresh processes with SQLAlchemy and database imports blocked. _(reported by acceptance, not independently verified)_
- [x] Offline end-to-end CLI test uses FakeAssetProvider and a fake renderer without initializing publishing or scheduling components. — tests/unit/test_render_local_cli.py:191 forbids database, Telegram, orchestrator, Instagram, APScheduler, and boto3 calls, invokes main.main, and asserts exit 0 and fake assets. tests/conftest.py:119 supplies autouse no_real_network. Fresh-process tests at :910 and :1046 additionally block forbidden imports and socket connections. Project OS reports full-suite exit 0. _(reported by acceptance, not independently verified)_
- [x] Resumable manifest skips succeeded plans and retries only the failed plan. — tests/unit/test_render_local_cli.py:270 asserts the first three-plan run exits 1 with two successes and one failure; the second run calls the renderer only for batch-2, exits 0, and increments only its attempts. :340 additionally checks deleted outputs and changed plans. _(reported by acceptance, not independently verified)_
- [x] Structured logs include plan_id, scene_id, provider, seed, status, and output_path. — tests/unit/test_render_local_cli.py:411 checks all six LogRecord attributes and matching JSON fields, then asserts scene and plan values. src/rendering/local_runner.py:65 constructs these fields for every runner event. _(reported by acceptance, not independently verified)_
- [x] Render and T9 quality-gate failures exit non-zero without reporting broken MP4 outputs. — tests/unit/test_render_local_cli.py:493 is parameterized for RenderError and QualityGateError and asserts exit 1, failed manifest state, null output/metadata paths, error logs, no final MP4, and no MP4 path in stdout. main.py:240 propagates the runner exit code. _(reported by acceptance, not independently verified)_
- [x] python -m pytest -q tests/unit/test_render_local_cli.py exits 0. — Supported by Project OS's supplied `.venv/bin/python -m pytest -q` exit 0, which includes this normally discovered test module under pytest.ini's testpaths=tests. A separate targeted invocation was not supplied or independently executed. _(reported by acceptance, not independently verified)_
- [x] Existing tests continue to pass. — Project OS deterministic verification reports `.venv/bin/python -m pytest -q` exit 0. tests/unit/test_render_local_cli.py:1150 also checks compatibility of the three lazy service exports. _(reported by acceptance, not independently verified)_
- [x] Python source compiles successfully. — Project OS deterministic verification reports `.venv/bin/python -m compileall -q src main.py` exit 0. _(reported by acceptance, not independently verified)_
- [x] Unit test under no_real_network confirms --render-local runs end-to-end with FakeAssetProvider and a fake renderer without initializing Telegram, S3, InstagramService or APScheduler — test_end_to_end_cli_isolation_and_no_db runs main.main(['--render-local','--plans',...,'--asset-provider','fake']) with setup_database, get_engine, TelegramBot, BotOrchestrator, InstagramService, AsyncIOScheduler and boto3.client/resource all monkeypatched to raise; it exits 0. The no_real_network fixture is autouse (tests/conftest.py:119). Two fresh-process tests also block those modules at import time in plans and count modes. _(reported by evaluation, not independently verified)_
- [x] Resumable batch manifest: when 1 of N plans fails, a re-run skips succeeded plans and renders only the failed one — test_resumable_batch_manifest_skips_succeeded_and_retries_failed: 3 plans, batch-2 raises RenderError, first run exits 1. The second run's renderer calls == ['batch-2'], it exits 0, and attempts goes to 2. test_rerenders_when_output_deleted_or_plan_changed covers the sha and missing-file rules. _(reported by evaluation, not independently verified)_
- [x] Structured log records include plan_id, scene_id, provider, seed, status and output_path — test_structured_log_fields_for_scenes_and_plan checks all six attributes on the records and in the parsed JSON message, for 2 scene records (provider=fake, seed=777, asset_ready) and 1 plan record (remotion, succeeded, the mp4 path). _(reported by evaluation, not independently verified)_
- [x] A render or T9 quality-gate failure exits non-zero and does not report a broken MP4 — test_render_and_quality_gate_failures_exit_nonzero_and_hide_broken_mp4 is parametrized over RenderError and QualityGateError (with a failing QualityGateResult). It asserts exit 1, no <plan_id>.mp4 on disk, a manifest entry with output_path null and an error string, a log record with output_path None, and no '.mp4' in stdout. _(reported by evaluation, not independently verified)_
- [x] python -m pytest -q tests/unit/test_render_local_cli.py exits 0 — Ran it read-only in the worktree venv: 27 passed, 1 warning in 0.81s. Project OS's full `.venv/bin/python -m pytest -q` also exited 0. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-106: merge by tg:1685033650
