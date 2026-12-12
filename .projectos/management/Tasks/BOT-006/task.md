---
schema_version: 1
id: BOT-006
title: Fail fast when a required ${ENV_VAR} in config.yaml is unset
project: shitpost-bot
type: bug
status: done
priority: medium
risk: medium
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-03T23:51:26Z'
branch: fix/BOT-006-fail-fast-when-a-required-env-var-in
run_id: RUN-0038
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

When an env var is missing, its literal placeholder (e.g. `${TELEGRAM_BOT_TOKEN}`) is left in the config value. Checks such as `if not self.bot_token` then never fire, and the bot runs with fake credentials.

# Context

substitute_env_vars uses os.getenv(var, default or f"${{{var}}}"). TelegramBot only warns when bot_token is falsy.

Category: bug (confirmed)

Evidence:
- src/utils/config_loader.py:18-20 — the fallback is the literal `${VAR}` string
- src/controllers/telegram_bot.py:44-48 — `if not self.bot_token: logger.warning(...)` cannot fire when the var is unset
- config/config.yaml:15 — bot_token: ${TELEGRAM_BOT_TOKEN}

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Make src/utils/config_loader.py resolve unset variables with no default to None, or report them clearly. Add unit tests for set, unset and defaulted variables.

# Out of Scope

Moving secrets to an OS credential store. Restructuring config.yaml.

# Requirements

# Acceptance Criteria

- [ ] Test: with TELEGRAM_BOT_TOKEN unset, Config().get('telegram.bot_token') is None (or a documented error is raised), not the literal '${TELEGRAM_BOT_TOKEN}'
- [ ] Test: `${VAR:default}` still resolves to the default when VAR is unset
- [ ] `python -m pytest -q` passes

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0038` (tested) — **completed** at 2026-12-03T23:51:25+00:00.

- plan (claude): success — Make substitute_env_vars resolve unset ${VAR} (no default) to None, warn with the variable name, and add pytest coverage for set/unset/defaulted cases.
- implementation (codex): success — Implemented missing environment variable handling and regression tests for BOT-006.
- acceptance (claude): review_approved — BOT-006 meets every acceptance criterion. When a ${VAR} has no default and the variable is unset, it now resolves to None instead of the literal placeholder, and ${VAR:default} still falls back to the default. One warning per load names the missing variables. `python -m pytest -q` passed: 16 tests. 
- evaluation (claude): review_approved — BOT-006 is approved. When a ${VAR} placeholder has no default and VAR is unset, the value now resolves to None instead of the literal '${VAR}' text, so the existing `if not ...` checks in TelegramBot can fire. ${VAR:default} still falls back to its default. The new tests cover set, unset and default
- Branch: `fix/BOT-006-fail-fast-when-a-required-env-var-in`
- Agent calls: 6; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
