---
schema_version: 1
id: BOT-010
title: Replace legacy Query.get() with Session.get() across repositories
project: shitpost-bot
type: refactor
status: done
priority: low
risk: low
assigned_role: developer
dependencies:
- BOT-001
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-06T15:54:51Z'
branch: refactor/BOT-010-replace-legacy-query-get-with-session
run_id: RUN-0074
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

The test run produces 66 warnings, mostly SQLAlchemy LegacyAPIWarning for Query.get(). Clearing them makes real warnings visible and prepares for future SQLAlchemy versions.

# Context

requirements.txt pins SQLAlchemy>=2.0.23.

Category: tech_debt (confirmed)

Evidence:
- pytest output: LegacyAPIWarning at src/database/repositories.py:305
- src/database/repositories.py:149, 361 — `self.session.query(...).get(...)`

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Replace session.query(Model).get(id) with session.get(Model, id) in src/database/repositories.py and other src/ files.

# Out of Scope

Other API modernisation, such as datetime.utcnow (see ideas).

# Requirements

# Acceptance Criteria

- [ ] `grep -rn "query(.*).get(" src` returns nothing
- [ ] `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning` passes

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0074` (tested) — **completed** at 2026-12-06T15:54:31+00:00.

- plan (claude): success — Swap all 16 legacy `session.query(Model).get(id)` calls in src (15 in repositories.py, 1 in orchestrator.py) and the 5 in tests for `session.get(Model, id)`.
- implementation (antigravity): success — Replaced all 21 legacy SQLAlchemy `query(Model).get(id)` calls with `session.get(Model, id)` across repositories, orchestrator, and scheduling tests.
- acceptance (claude): review_approved — BOT-010 passes QA. No legacy `query(Model).get(id)` calls remain in src or tests, and the full suite passes (342 tests) with LegacyAPIWarning treated as an error. All 21 changes are one-for-one swaps that keep the existing None handling.
- evaluation (claude): review_approved — BOT-010 is approved. All 16 legacy `query(Model).get(id)` calls in src (15 in repositories.py, 1 in orchestrator.py) and the 5 in tests are now `session.get(Model, id)`. Each is a one-for-one swap that keeps the existing None handling. The grep finds no matches in src or tests. I re-ran the suite wi
- Branch: `refactor/BOT-010-replace-legacy-query-get-with-session`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
