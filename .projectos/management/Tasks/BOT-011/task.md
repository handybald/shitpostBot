---
schema_version: 1
id: BOT-011
title: Replace bare `except:` clauses in telegram_bot and llm_provider with specific
  exceptions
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

Bare excepts also swallow KeyboardInterrupt, SystemExit and asyncio cancellation, and they hide errors.

# Context

Most of these wrap Telegram message edits, where telegram.error.BadRequest is the expected failure.

Category: tech_debt (confirmed)

Evidence:
- src/controllers/telegram_bot.py:696, 700, 930, 934, 1370 — bare `except:`
- src/services/llm_provider.py:500 — bare `except:` followed by pass

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Narrow the bare excepts to telegram.error.BadRequest or Exception (with debug logging) at the listed lines.

# Out of Scope

Changing user-facing behaviour.

# Requirements

# Acceptance Criteria

- [ ] `grep -rnE "except:\s*$" src` returns nothing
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
