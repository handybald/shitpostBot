---
schema_version: 1
id: BOT-005
title: Only allow approving reels that are still pending
project: shitpost-bot
type: bug
status: backlog
priority: medium
risk: low
assigned_role: developer
dependencies:
- BOT-002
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

approve_reel marks any reel as approved, including rejected or published ones, before it tries to schedule. So a stale button can bring back a rejected reel or reschedule a published one.

# Context

update_status sets the status with no precondition. schedule_reel refuses a reel that is already scheduled, but the status has been overwritten to 'approved' by then.

Category: bug (confirmed)

Evidence:
- src/controllers/telegram_bot.py:908-916 — update_status(reel_id, 'approved') runs before any status check
- src/database/repositories.py:148-155 — GeneratedReelRepository.update_status has no precondition

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Add a status precondition in approve_reel (telegram_bot.py), or a guarded repository method. Add tests.

# Out of Scope

Changing the /approve command flow in the orchestrator unless it shares the same code path.

# Requirements

# Acceptance Criteria

- [ ] Test: approving a reel with status 'rejected' or 'published' leaves its status unchanged and returns an error answer
- [ ] Test: approving a 'pending' reel sets it to 'approved' and calls orchestrator.schedule_reel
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
