---
schema_version: 1
id: BOT-026
title: Wire local AssetProvider and renderer into BotOrchestrator with Alembic 0003
project: shitpost-bot
type: refactor
status: done
priority: high
risk: high
assigned_role: developer
dependencies:
- BOT-020
- BOT-024
- BOT-025
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-12T19:35:44Z'
branch: refactor/BOT-026-wire-local-assetprovider-and-renderer
run_id: RUN-0086
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

Replace ContentDownloader in BotOrchestrator with local AssetProvider + Remotion rendering, add non-destructive Alembic 0003 for ContentPlan persistence and nullable legacy stock FKs, fix the unstamped-DB head-stamp trap in migrations.py, and null-guard Telegram reel previews.

# Context

orchestrator.py constructs and calls ContentDownloader. GeneratedReel.video_id and music_id are non-nullable FKs incompatible with multi-scene ContentPlan reels, and telegram_bot.py dereferences reel.video.filename/reel.music.filename/reel.quote.text unconditionally. migrations.py:82-88 stamps an unstamped 0002 DB straight to 'head', which would silently skip 0003. Execute after feature/issue-2-reliable-scheduler is merged to main.

Category: incomplete (confirmed)

Evidence:
- src/controllers/orchestrator.py:37,86,347,606 — imports, instantiates, and invokes ContentDownloader
- src/database/models.py:84-85 — GeneratedReel.video_id and music_id are nullable=False
- src/database/migrations.py:82-88 — unstamped DB with claimed_at is stamped directly to 'head', skipping future migrations
- src/controllers/telegram_bot.py:311-313,352-354,757-759,796-798 — unchecked dereferences of reel.video.filename, reel.music.filename, reel.quote.text

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Replace ContentDownloader usage in src/controllers/orchestrator.py with AssetProvider + src/rendering/ adapter; create Alembic revision 0003 using SQLite batch_alter_table to add nullable content_plan_id and content_plan_json and make video_id and music_id nullable on generated_reels; fix src/database/migrations.py:82-88 to detect revision 0002 vs 0003 before stamping and always run _upgrade_to_head(); update src/controllers/telegram_bot.py:311-313,352-354,757-759,796-798 to render a ContentPlan summary when legacy FKs are None; add migration, orchestrator, and Telegram preview unit tests.

# Out of Scope

Deleting stock downloader modules (T13), CLI --render-local (T14), Telegram callback auth fixes (BOT-002..005), or Issue #3 TTS/accessibility gates.

# Requirements

# Acceptance Criteria

- [ ] src/controllers/orchestrator.py has zero imports or references to ContentDownloader
- [ ] Alembic upgrade head and downgrade -1 for revision 0003 succeed on a file-backed SQLite DB with existing rows and preserve all row counts
- [ ] Test confirms run_migrations() on an unstamped 0002 database applies revision 0003 instead of skipping it via head-stamping
- [ ] Unit test confirms Telegram queue and preview handlers format a ContentPlan summary without AttributeError when reel.video, reel.music, and reel.quote are None
- [ ] python -m pytest -q tests exits 0 (including all existing scheduler tests)

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0086` (tested) — **completed** at 2026-12-12T19:34:50+00:00.

- plan (claude): success — Plan: route orchestrator reel generation through GeminiContentGenerator.generate_content_plan → AssetProviderRegistry → render_plan, add Alembic 0003 (batch, nullable legacy FKs + content_plan columns), fix unstamped-DB stamping in migrations.py, and make Telegram reel summaries work when the legacy
- implementation (codex): success — Fixed both analytics null dereferences and added regression tests. All 509 tests pass.
- acceptance (codex): review_approved — BOT-026 meets the acceptance criteria. The previously reported analytics regression is fixed.
- evaluation (claude): review_approved — BOT-026 is approved. All five acceptance criteria are met. Project OS verification passed: pytest, compileall and pip check all exited 0. I also ran `.venv/bin/python -m pytest -q tests` myself: 509 passed. The orchestrator no longer references ContentDownloader. Alembic 0003 is additive and its dow
- Branch: `refactor/BOT-026-wire-local-assetprovider-and-renderer`
- Agent calls: 6; repair iterations: 1; review rejections: 1

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
