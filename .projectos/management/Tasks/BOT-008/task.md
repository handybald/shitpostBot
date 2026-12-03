---
schema_version: 1
id: BOT-008
title: Reuse one engine in get_session instead of running init_db on every call
project: shitpost-bot
type: refactor
status: backlog
priority: medium
risk: medium
assigned_role: developer
dependencies:
- BOT-001
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-01T23:15:22Z'
branch: null
run_id: null
milestone: null
integration: null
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

_Not started._

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
