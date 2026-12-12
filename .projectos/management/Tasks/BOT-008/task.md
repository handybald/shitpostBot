---
schema_version: 1
id: BOT-008
title: Reuse one engine in get_session instead of running init_db on every call
project: shitpost-bot
type: refactor
status: done
priority: medium
risk: medium
assigned_role: developer
dependencies:
- BOT-001
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-06T15:54:30Z'
branch: refactor/BOT-008-reuse-one-engine-in-get-session-instead
run_id: RUN-0073
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

get_session() with no argument calls init_db(), which builds a new engine, runs create_all and Alembic migrations on every session. Telegram handlers and orchestrator jobs open sessions often, so this is wasteful and risks migrations running concurrently.

# Context

Tests pass the engine in through their own fixtures, so the production path is untested.

Category: tech_debt (confirmed)

Evidence:
- src/database/__init__.py:36-41 — `if engine is None: engine = init_db()` on every call
- src/database/__init__.py:12-19 — init_db creates the engine and runs pending migrations
- src/controllers/telegram_bot.py:665, 908 — get_session() is called per callback

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Cache the engine/sessionmaker at module level in src/database/__init__.py (lazy, thread-safe). Run init_db once at startup. Add a test that two get_session() calls share the same engine.

# Out of Scope

Changing the DB location or schema. Switching databases.

# Requirements

# Acceptance Criteria

- [ ] Test: repeated get_session() calls share the same bind engine and init_db/migrations run only once (verified with a mock)
- [ ] `python -m pytest -q` passes

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0073` (tested) — **completed** at 2026-12-06T15:54:06+00:00.

- plan (claude): success — Plan: cache one lazily-created, lock-guarded engine and sessionmaker in src/database/__init__.py, have main.py set it up once at startup, and add mock-based tests in tests/unit/test_database_session.py.
- implementation (antigravity): success — Cached a single lazily-initialized, thread-safe engine and sessionmaker in src/database/__init__.py, updated main.py setup_database() to initialize via get_engine(), added unit tests in tests/unit/test_database_session.py, and updated Architecture.md.
- acceptance (claude): review_approved — BOT-008 meets both acceptance criteria. Calling get_session() with no argument now reuses one cached engine and sessionmaker. The cache is created lazily behind a double-checked lock, and init_db (create_all + migrations) runs once per process. A mock-based test proves both the shared bind and the s
- evaluation (claude): review_approved — BOT-008 is approved. When get_session() is called with no argument, it now reuses one cached engine and sessionmaker. get_engine() creates them lazily behind a double-checked lock, so init_db (create_all + migrations) runs once per process. main.py setup_database() sets up that cache at startup. New
- Branch: `refactor/BOT-008-reuse-one-engine-in-get-session-instead`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
