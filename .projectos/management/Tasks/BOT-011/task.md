---
schema_version: 1
id: BOT-011
title: Replace bare `except:` clauses in telegram_bot and llm_provider with specific
  exceptions
project: shitpost-bot
type: refactor
status: done
priority: low
risk: low
assigned_role: developer
dependencies:
- BOT-001
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-06T15:55:11Z'
branch: refactor/BOT-011-replace-bare-except-clauses-in-telegram
run_id: RUN-0075
milestone: null
integration: merged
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

Run `RUN-0075` (tested) — **completed** at 2026-12-06T15:54:52+00:00.

- plan (claude): success — Plan: narrow the 6 bare `except:` clauses in telegram_bot.py and llm_provider.py to specific exceptions with logging, and add regression tests.
- implementation (antigravity): success — Replaced all 6 bare `except:` clauses in telegram_bot.py and llm_provider.py with specific exceptions and logging, and added regression tests.
- acceptance (claude): review_approved — BOT-011 meets both acceptance criteria. No bare `except:` remains in src, and the full test suite passes (349 passed). All 6 bare excepts are narrowed: to TelegramError for the message edits, to Exception for the polling-shutdown cleanup, and to ImportError/Exception for the Gemini auto-detect. The 
- evaluation (claude): review_approved — I'm approving BOT-011. All 6 bare `except:` clauses are now narrowed, and `grep -rnE "except:\s*$" src` finds nothing (exit 1, which I re-checked in the worktree). Project OS ran `pytest -q` and it exited 0. Only the 4 files the plan allows were changed. The message-edit fallbacks catch `TelegramErr
- Branch: `refactor/BOT-011-replace-bare-except-clauses-in-telegram`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
