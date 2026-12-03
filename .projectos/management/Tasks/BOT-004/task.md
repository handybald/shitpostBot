---
schema_version: 1
id: BOT-004
title: Make reject cancel the scheduled post instead of hard-deleting it in any state
project: shitpost-bot
type: bug
status: backlog
priority: high
risk: medium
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

Rejecting an approved reel deletes its ScheduledPost row whatever its status, including publishing (in flight) or published. This bypasses the new scheduler state machine, which has a `cancelled` terminal state, and loses history.

# Context

The ScheduledPost states are pending, publishing, retry_wait, published, failed and cancelled. The reject handler runs session.delete(scheduled) with no status check.

Category: bug (confirmed)

Evidence:
- src/controllers/telegram_bot.py:675-683 — `if reel.status == "approved": ... sched_repo.session.delete(scheduled)` with no ScheduledPost.status check
- src/database/models.py:117-124 — state machine docstring that includes `cancelled`

Open product decision(s) to settle before implementation:
- When a reel is rejected after it was scheduled, should the ScheduledPost row be kept as 'cancelled' (audit trail) or deleted?

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

In button_reject, set the post to `cancelled` only when its status is pending or retry_wait. Refuse with a clear message when it is publishing or published. Add tests.

# Out of Scope

Deleting the video file or any Instagram media. UI text redesign.

# Requirements

# Acceptance Criteria

- [ ] Test: rejecting a reel whose ScheduledPost is pending leaves the row with status 'cancelled' instead of deleting it
- [ ] Test: rejecting while the post is 'publishing' or 'published' does not change the row and the user gets a refusal message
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
