---
schema_version: 1
id: BOT-014
title: 'Create an implementation backlog for ShitPoster by inspecting the current
  repository and fully reading GitHub issues #1 through #5. Do not implement anything
  yet. First create approval-ready epics and'
project: shitpost-bot
type: feature
status: done
priority: medium
risk: medium
assigned_role: developer
dependencies: []
created_at: '2026-12-02T00:04:52Z'
updated_at: '2026-12-02T00:51:23Z'
branch: feature/BOT-014-create-an-implementation-backlog-for
run_id: RUN-0028
milestone: null
integration: approved
revisions: []
providers: {}
path_grants: []
---

# Objective

Create an implementation backlog for ShitPoster by inspecting the current repository and fully reading GitHub issues #1 through #5. Do not implement anything yet. First create approval-ready epics and agent-sized tasks with dependencies, acceptance criteria, tests, validation commands, affected components, non-goals and GitHub issue traceability.

Required order: repository cleanup -> issue #2 scheduler and Instagram reliability -> issue #1 local scene-based video pipeline -> issue #3 TTS, captions and accessibility -> issue #4 YouTube Shorts and multi-platform publishing. Keep issue #5 blocked as V3 until issues #1-#4 are complete.

Before feature work, create a repository hygiene task to remove database/bot.db-wal, database/bot.db-shm and .claude/settings.local.json from tracking; update .gitignore for SQLite runtime files and local Claude settings; run a full-history secret scan; prepare but do not execute history rewriting or force-push without explicit user approval.

Non-negotiable decisions: no Pexels, Reddit or YouTube stock-footage downloading; no silent stock fallback; use local Apple-Silicon generation with an interchangeable provider architecture, Remotion plus FFmpeg for deterministic 1080x1920 30-fps 10-15-second multi-scene videos; preserve SQLite and Telegram; support Turkish and English voice-over, captions, SRT/VTT and accessibility descriptions. Present the proposed backlog for approval and do not start a run.

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] The objective is achieved: Create an implementation backlog for ShitPoster by inspecting the current repository and fully reading GitHub issues #1 through #5. Do not implement anything yet. First create approval-ready epics and agent-sized tasks with dependencies, acceptance criteria, tests, validation commands, affected components, non-goals and GitHub issue traceability.

Required order: repository cleanup -> issue #2 scheduler and Instagram reliability -> issue #1 local scene-based video pipeline -> issue #3 TTS, captions and accessibility -> issue #4 YouTube Shorts and multi-platform publishing. Keep issue #5 blocked as V3 until issues #1-#4 are complete.

Before feature work, create a repository hygiene task to remove database/bot.db-wal, database/bot.db-shm and .claude/settings.local.json from tracking; update .gitignore for SQLite runtime files and local Claude settings; run a full-history secret scan; prepare but do not execute history rewriting or force-push without explicit user approval.

Non-negotiable decisions: no Pexels, Reddit or YouTube stock-footage downloading; no silent stock fallback; use local Apple-Silicon generation with an interchangeable provider architecture, Remotion plus FFmpeg for deterministic 1080x1920 30-fps 10-15-second multi-scene videos; preserve SQLite and Telegram; support Turkish and English voice-over, captions, SRT/VTT and accessibility descriptions. Present the proposed backlog for approval and do not start a run.

# Implementation Plan

See [plan.md](plan.md). Summary: Produced the approval-ready software architecture and implementation backlog for BOT-014 across 6 epics (E0-E5) and 34 agent-sized tasks in the required order (E0 hygiene -> E1 #2 -> E2 #1 -> E3 #3 -> E4 #4, with E5 #5 blocked as V3), applying all non-negotiables and human decisions DEC-033 through DEC-038. Directly inspected repository source files and uncovered critical architectural gaps to incorporate (migrations.py unstamped-DB head-stamp bug, GeneratedReel non-nullable video_id/music_id FKs and unchecked Telegram dereferences, QualityChecker 15s min_duration clash, orchestrator.get_calendar_view ORM bug, and conftest.py network guard scope). No files were modified and no run was started.

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0028` (fast) — **completed** at 2026-12-02T00:51:23+00:00.

- plan (claude): success — The backlog for BOT-014 is ready for approval: 6 epics and 34 tasks in the order E0 hygiene → E1 (#2) → E2 (#1) → E3 (#3) → E4 (#4), with E5 (#5) blocked as V3. It applies DEC-033 to DEC-038. It is plan-only: the developer step changes no files and only re-runs read-only checks.
- implementation (codex): success — Completed the plan-only developer step. The manager’s backlog is reproduced unchanged for human approval. No files changed and no implementation run started. Live GitHub issue reads were unavailable.
- evaluation (claude): review_approved — Approved. BOT-014 only asked for a plan, so the empty diff is correct. No verification commands are configured for this project, so Project OS skipped verification. That skip is not a pass. I approved by reading the plan itself and re-running the hygiene checks myself, read-only. The backlog in plan
- Branch: `feature/BOT-014-create-an-implementation-backlog-for`
- Agent calls: 3; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
