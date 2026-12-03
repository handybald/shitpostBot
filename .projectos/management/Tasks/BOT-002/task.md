---
schema_version: 1
id: BOT-002
title: Enforce admin authorization on Telegram inline-button callbacks
project: shitpost-bot
type: bug
status: blocked
priority: high
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-03T00:07:26Z'
branch: fix/BOT-002-enforce-admin-authorization-on-telegram
run_id: RUN-0035
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

The approve, reject and preview callback handlers run state-changing actions without checking the admin allowlist. Every command handler does check it. Add the same check to the callbacks.

# Context

button_approve and button_reject parse reel_id from callback data and act on it directly. button_approve approves and schedules the reel for Instagram publishing. button_reject marks the reel rejected and deletes its schedule. _check_admin replies through update.message, which is None for callback queries, so the check cannot be reused as is.

Category: security (confirmed)

Evidence:
- src/controllers/telegram_bot.py:653-658 — button_approve calls approve_reel with no _check_admin
- src/controllers/telegram_bot.py:660-709 — button_reject changes the DB with no _check_admin
- src/controllers/telegram_bot.py:713-716 — button_preview has no _check_admin
- src/controllers/telegram_bot.py:59-64 — _check_admin uses update.message.reply_text, which is not valid for callback queries
- src/controllers/telegram_bot.py:1338-1340 — the callback handlers are registered

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Add an authorization guard for callback queries in src/controllers/telegram_bot.py. Non-admins get query.answer('Unauthorized') and nothing changes. Add unit tests with fake Update/CallbackQuery objects.

# Out of Scope

Changing who counts as an admin (see T3). Changing command handlers.

# Requirements

# Acceptance Criteria

- [ ] A new test shows a callback from a non-admin user_id does not change GeneratedReel.status or ScheduledPost rows and answers with an unauthorized message
- [ ] A new test shows an admin callback still approves the reel
- [ ] `python -m pytest -q` passes

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0035` (tested) — **blocked: developer: no authorized provider (antigravity, claude, codex) is available with create, edit, read, shell, structured_output in write mode. Recovery: choose a capable provider for this run (`pos resume RUN-0035 --from implementation --provider developer=<provider>`)** at 2026-12-03T00:07:26+00:00.

- plan (claude): success — Add an admin guard for callback queries (approve, reject, preview) in telegram_bot.py, plus 4 fake-object tests. The worktree has been re-cut onto 8635b0b, as decided in DEC-053.
- Branch: `fix/BOT-002-enforce-admin-authorization-on-telegram`
- Agent calls: 3; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
