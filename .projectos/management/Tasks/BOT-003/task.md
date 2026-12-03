---
schema_version: 1
id: BOT-003
title: Remove the `admin_users == [0]` allow-everyone wildcard from Telegram auth
project: shitpost-bot
type: bug
status: blocked
priority: high
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-03T00:06:49Z'
branch: fix/BOT-003-remove-the-admin-users-0-allow-everyone
run_id: RUN-0036
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

If TELEGRAM_ADMIN_ID is 0, every Telegram user can control the bot. The workspace security policy requires remote control to be limited to allowlisted numeric ids. Authorization must fail closed.

# Context

config.yaml sets admin_users: ["${TELEGRAM_ADMIN_ID}"]. config_loader turns numeric strings into ints, so TELEGRAM_ADMIN_ID=0 becomes [0], and _is_admin then returns True for everyone. This task is blocked on product decision PD1.

Category: security (confirmed)

Evidence:
- src/controllers/telegram_bot.py:52-57 — `if self.admin_users == [0]: return True`
- config/config.yaml:16 — admin_users: ["${TELEGRAM_ADMIN_ID}"]
- src/utils/config_loader.py:22-26 — numeric-looking strings are cast to int

Open product decision(s) to settle before implementation:
- Should TELEGRAM_ADMIN_ID=0 keep meaning 'allow any Telegram user' (setup mode)?

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Change _is_admin in src/controllers/telegram_bot.py, plus tests and a log warning at startup when no valid admin id is configured.

# Out of Scope

Multi-admin management UI. Callback auth (T2).

# Requirements

# Acceptance Criteria

- [ ] A test shows that admin_users=[0] does not authorize an arbitrary user id
- [ ] A test shows that admin_users=[12345] authorizes only 12345
- [ ] `python -m pytest -q` passes

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0036` (tested) — **blocked: developer: no authorized provider (antigravity, claude, codex) is available with create, edit, read, shell, structured_output in write mode. Recovery: choose a capable provider for this run (`pos resume RUN-0036 --from implementation --provider developer=<provider>`)** at 2026-12-03T00:06:49+00:00.

- plan (claude): success — Make Telegram admin auth fail closed: drop the [0] wildcard, normalise admin_users to positive int ids, warn at startup when none are valid, and add focused pytest tests.
- Branch: `fix/BOT-003-remove-the-admin-users-0-allow-everyone`
- Agent calls: 1; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
