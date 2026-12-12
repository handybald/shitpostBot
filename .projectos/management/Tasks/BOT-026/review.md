# Reviews — BOT-026

## review_rejected

<!-- RUN-0086 · acceptance · qa · 2026-12-11T22:44:02+00:00 -->

The explicit acceptance criteria are supported, but newly nullable video relationships break existing analytics.

### Corrective instructions

Correction required: guard post.reel.video in both analytics methods and use the existing 'unknown' fallback for ContentPlan-only reels. Add regression tests with mixed legacy and ContentPlan posts, including metrics, proving that analytics retains valid results instead of returning empty collections.

Evidence basis: inspected working-directory code, added test assertions, and Project OS deterministic verification. The full suite was not rerun because fixtures and application logging write files, which this invocation forbids. A read-only Python probe executed the actual analytics method bodies extracted with AST, using fake repository inputs; both methods logged AttributeError and returned empty collections.

Manual test steps
1. On the configured rendering machine, generate a ContentPlan reel with local music. Expected: a playable rendered video, persisted plan JSON, and a pending reel with NULL legacy FKs.
2. Open Telegram queue, preview, scheduled preview, and preview button for that reel. Expected: readable plan ID, scene count, duration and hook, with working video playback where available.
3. Obtain human review approval after the regression is fixed; this QA result does not satisfy the human-approval requirement.

### Findings

- [medium] New ContentPlan reels have video=None, but analyze_by_theme at line 132 and find_top_performers at line 261 unconditionally access post.reel.video.theme. Reproduction with a recent published ContentPlan reel and metrics logs "'NoneType' object has no attribute 'theme'" and returns {} and [] respectively. Their outer exception handlers discard the entire analysis, including previously accumulated legacy results. Expected: missing video uses the existing 'unknown' fallback and other results remain available. (`src/analytics/performance_analyzer.py`)

### Acceptance criteria

- PASS: Orchestrator has zero ContentDownloader imports or references. — Read-only rg search for contentdownloader|content_downloader returned no matches in src/controllers/orchestrator.py; provider wiring is at lines 90-92.
- PASS: Alembic 0003 upgrade head and downgrade -1 preserve existing SQLite row counts. — tests/test_migrations.py:155 executes upgrade, downgrade, and upgrade on a file-backed populated database. Assertions at lines 138-150 check all five table counts, column types/nullability, and existing output_path. Revision implementation is alembic/versions/0003_content_plan_reels.py:21-39. Project OS recorded pytest exit 0.
- PASS: Unstamped 0002 database receives 0003 DDL rather than only a head stamp. — test_unstamped_0002_applies_0003_ddl at tests/test_migrations.py:164 calls run_migrations twice, asserts revision 0003, and checks actual columns and nullability. src/database/migrations.py:42-50 detects the revision; lines 76-79 stamp then upgrade. Project OS recorded pytest exit 0.
- PASS: Telegram queue and preview handlers format ContentPlan summaries with NULL video, music, quote, and quality. — tests/test_telegram_content_plan_preview.py:22-57 invokes queue, preview, schedulepreview, and both button-preview file states; asserts plan ID, hook, scene count, duration, language, and Quality: N/A. Lines 60-76 cover legacy/partial relationships and malformed JSON. Project OS recorded pytest exit 0.
- PASS: Orchestrator uses AssetProvider and rendering, persists the rendered plan, and handles required failures without creating rows. — src/controllers/orchestrator.py:329-374 wires generation, acquisition, rendering, persistence, and notification. tests/test_orchestrator_content_plan.py:42-65 checks both generation entry points and persisted fields; lines 68-88 assert no rows and error notification for missing music, RenderError, QualityGateError, asset, generation, and unexpected failures. Project OS recorded pytest exit 0.
- PASS: python -m pytest -q tests exits 0, including existing scheduler tests. — Project OS recorded '.venv/bin/python -m pytest -q' exit 0. Inspected pytest.ini sets testpaths = tests, making this the configured full tests-directory run. No independent rerun or test-count claim is made.
- PASS: Downgrade remains non-destructive when ContentPlan-only rows exist. — alembic/versions/0003_content_plan_reels.py:29-34 refuses downgrade before DDL. tests/test_migrations.py:181-194 asserts refusal, preserved rows/schema, and unchanged revision. Project OS recorded pytest exit 0.
- FAIL: Preserve existing behavior unless explicitly changed, as required by the project Constitution. — Read-only Python execution of the actual analyze_by_theme and find_top_performers method bodies with video=None reproduced AttributeError logs and empty results. Unsafe accesses remain at src/analytics/performance_analyzer.py:132 and :261.

## review_approved

<!-- RUN-0086 · acceptance · qa · 2026-12-11T22:46:31+00:00 -->

BOT-026 meets the acceptance criteria. The previously reported analytics regression is fixed.

### Findings

- none

### Acceptance criteria

- PASS: Orchestrator has zero ContentDownloader imports or references. — Read-only rg -ni 'contentdownloader|content_downloader' src/controllers/orchestrator.py returned no matches (exit 1).
- PASS: Alembic 0003 upgrade head and downgrade -1 preserve existing file-backed SQLite rows. — tests/test_migrations.py:155-161 runs upgrade, downgrade, then upgrade. Assertions at lines 132-150 reopen the database and check counts in all five populated tables, column types/nullability, and existing output_path. Revision uses batch_alter_table at alembic/versions/0003_content_plan_reels.py:21-39. Project OS recorded pytest exit 0.
- PASS: run_migrations on an unstamped 0002 database applies 0003 DDL. — tests/test_migrations.py:164-178 calls run_migrations twice, asserts revision 0003, and checks actual columns and nullability. src/database/migrations.py:42-49 detects the revision; lines 76-79 stamp then upgrade. Project OS recorded pytest exit 0.
- PASS: Telegram queue and preview handlers format ContentPlan summaries with NULL legacy relationships. — tests/test_telegram_content_plan_preview.py:22-57 invokes queue, preview, schedulepreview, and both preview-button file states with NULL relationships and quality. Assertions check plan ID, hook, scene count, duration, language, and Quality: N/A. Lines 60-76 cover legacy/partial relationships and malformed JSON. Project OS recorded pytest exit 0.
- PASS: Orchestrator wires AssetProvider and rendering, persists rendered plans, and handles required failures. — src/controllers/orchestrator.py:329-374 implements acquisition, rendering, persistence, and notification. tests/test_orchestrator_content_plan.py:42-65 asserts both generation entry points and persisted fields; lines 68-88 assert no rows and error notification for missing music, RenderError, QualityGateError, asset, generation, and unexpected failures. Project OS recorded pytest exit 0.
- PASS: python -m pytest -q tests exits 0, including existing scheduler tests. — Project OS recorded '.venv/bin/python -m pytest -q' exit 0. Inspected pytest.ini sets testpaths = tests, so this is the configured full tests-directory run. No independent full-suite rerun or test-count claim is made.
- PASS: Downgrade remains non-destructive when ContentPlan-only rows exist. — alembic/versions/0003_content_plan_reels.py:29-34 refuses downgrade before DDL when legacy FKs are NULL. tests/test_migrations.py:181-194 asserts refusal, preserved rows/schema, and unchanged revision. Project OS recorded pytest exit 0.
- PASS: Nullable video relationships preserve existing analytics behavior. — src/analytics/performance_analyzer.py:132 and :261 guard missing video and use 'unknown'. tests/test_performance_analyzer.py asserts mixed legacy/ContentPlan aggregates and ranking. Independent read-only execution of both actual method bodies exited 0, retained both themes and engagement totals [36, 13], and logged no errors.

## review_approved

<!-- RUN-0086 · evaluation · manager · 2026-12-11T22:47:11+00:00 -->

BOT-026 is approved. All five acceptance criteria are met. Project OS verification passed: pytest, compileall and pip check all exited 0. I also ran `.venv/bin/python -m pytest -q tests` myself: 509 passed. The orchestrator no longer references ContentDownloader. Alembic 0003 is additive and its downgrade refuses to run while ContentPlan reels exist. Unstamped databases are now detected as 0001, 0002 or 0003 and always upgraded to head. The Telegram handlers and analytics no longer fail when the legacy foreign keys are NULL.

### Findings

- [low] The typed except block in _generate_plan_reel duplicates the generic Exception handler. It is harmless redundancy. (`src/controllers/orchestrator.py`)
- [low] gemini_generator.generate_content_plan is called synchronously inside an async method and can block the event loop. Asset acquisition and rendering correctly use asyncio.to_thread. (`src/controllers/orchestrator.py`)
- [info] The ContentPlan hook and plan_id go into ParseMode.MARKDOWN messages unescaped. Legacy quotes had the same existing issue. (`src/controllers/telegram_bot.py`)
- [info] Analytics now use theme 'unknown' when reel.video is None. This change was needed so analytics do not crash on ContentPlan reels, and it is covered by tests/test_performance_analyzer.py. (`src/analytics/performance_analyzer.py`)

### Acceptance criteria

- PASS: src/controllers/orchestrator.py has zero imports or references to ContentDownloader — Running grep -n -i 'contentdownloader|content_downloader' on src/controllers/orchestrator.py returns nothing. The diff removes the import, the instantiation in start(), and both call sites. start() now builds the asset registry with create_default_registry, and generation goes through render_plan.
- PASS: Alembic upgrade head and downgrade -1 for revision 0003 succeed on a file-backed SQLite DB with existing rows and preserve all row counts — tests/test_migrations.py::test_0003_upgrade_downgrade_preserves_rows builds a file-backed DB at the 0002 schema with rows in all five tables and runs upgrade head, downgrade -1, then upgrade head. After each step it reopens the file and checks row counts, PRAGMA columns, types and nullability. test_0003_downgrade_refuses_null_fk_reels checks that downgrade refuses to run without losing rows. The 0003 revision uses batch_alter_table, as required.
- PASS: Test confirms run_migrations() on an unstamped 0002 database applies revision 0003 instead of skipping it via head-stamping — test_unstamped_0002_applies_0003_ddl calls run_migrations twice, for idempotence, and asserts alembic_version == '0003'. It also asserts the content_plan columns exist and video_id/music_id are nullable. In migrations.py, _detect_unstamped_revision stamps the detected revision and then always calls _upgrade_to_head.
- PASS: Unit test confirms Telegram queue and preview handlers format a ContentPlan summary without AttributeError when reel.video, reel.music, and reel.quote are None — tests/test_telegram_content_plan_preview.py::test_null_fk_plan_preview is parametrized over queue, preview, schedulepreview and button_preview, the last both with and without a video file. It uses a NULL-FK reel with quality_score=None and asserts the output contains plan_id, hook, 'Scenes: 2', '12.0s', the language and 'Quality: N/A'. Two more tests cover legacy and partial reels and malformed JSON.
- PASS: python -m pytest -q tests exits 0 (including all existing scheduler tests) — Project OS ran `.venv/bin/python -m pytest -q` with exit 0. My own run of `.venv/bin/python -m pytest -q tests` reported: 509 passed, 249 warnings in 5.32s.
