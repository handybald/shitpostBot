---
schema_version: 1
id: BOT-009
title: 'Correct README: remove references to missing files and stale phase status'
project: shitpost-bot
type: docs
status: done
priority: low
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-03T21:25:50Z'
branch: docs/BOT-009-correct-readme-remove-references-to
run_id: RUN-0041
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

The README points to files and modules that do not exist and lists features as 'Coming Soon' that already exist. New operators are misled.

# Context

git ls-files shows none of the files listed in the evidence. video_generator.py, llm_provider.py, telegram_bot.py and orchestrator.py all exist.

Category: tech_debt (confirmed)

Evidence:
- README.md Installation — `python3 migrate_legacy_data.py` (file absent)
- README.md Documentation — SETUP_GUIDE.md, PHASE1_COMPLETE.md, IMPLEMENTATION_STATUS.md (all absent; ls confirmed)
- README.md Architecture — storage.py, content_sources.py, metrics_collector.py (absent from git ls-files)
- README.md Features — 'Phase 3/4: Coming Soon' while src/processors/video_generator.py and src/controllers/telegram_bot.py exist

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Edit README.md only: remove or replace the dead references and update the feature status and setup steps to match the code.

# Out of Scope

New documentation files. Code changes.

# Requirements

# Acceptance Criteria

- [ ] Every file path referenced in README.md exists in the repository (checked by script or by hand)
- [ ] The README install steps include FFmpeg and the Python version actually required

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0041` (tested) — **completed** at 2026-12-03T21:14:47+00:00.

- plan (claude): success — Plan: rewrite stale README.md sections so it only references tracked files, shows the real feature status, and states the FFmpeg and Python requirements.
- implementation (codex): success — Updated README.md to remove dead references and stale feature status.
- acceptance (codex): review_approved — README changes meet the acceptance criteria and planned scope.
- evaluation (claude): review_approved — Approved. Only README.md changed. All the dead references are gone, every path in the README exists (database/bot.db is the one exception and is marked as created at runtime), and the prerequisites now state FFmpeg and Python ≥3.9 (3.12 recommended). Deterministic verification was SKIPPED because th
- Branch: `docs/BOT-009-correct-readme-remove-references-to`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
