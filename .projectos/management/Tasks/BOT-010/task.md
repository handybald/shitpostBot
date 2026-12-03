---
schema_version: 1
id: BOT-010
title: Replace legacy Query.get() with Session.get() across repositories
project: shitpost-bot
type: refactor
status: backlog
priority: low
risk: low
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

_Not started._

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
