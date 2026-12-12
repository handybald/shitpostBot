---
schema_version: 1
id: BOT-013
title: 'Look at your tasks and branches in the repository. Adjust your tasks and branches
  because some of them might be outdated. Aim is to produce local reels videos which
  has good quality. I have some work '
project: shitpost-bot
type: feature
status: cancelled
priority: medium
risk: medium
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:21:06Z'
updated_at: '2026-12-05T13:04:55Z'
branch: feature/BOT-013-look-at-your-tasks-and-branches-in-the
run_id: RUN-0030
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Look at your tasks and branches in the repository. Adjust your tasks and branches because some of them might be outdated. Aim is to produce local reels videos which has good quality. I have some work in different branches but they need to be checked

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] The objective is achieved: Look at your tasks and branches in the repository. Adjust your tasks and branches because some of them might be outdated. Aim is to produce local reels videos which has good quality. I have some work in different branches but they need to be checked

# Implementation Plan

See [plan.md](plan.md). Summary: Produced a detailed, staged architectural implementation plan for BOT-013 applying DEC-026 (Option C: adopt reel-composer-v2 with optional voiceover) and DEC-027 (Option A: close claude/* branch as replaced and re-add optional env hints in BOT-B). Covers BOT-001 -> BOT-A -> BOT-B || BOT-C -> BOT-D -> backlog re-sequencing, plus newly identified architectural gaps in QualityChecker (soft scoring vs hard gate), BotOrchestrator.start() (Instagram preflight/scheduler coupling), Alembic 0003 unstamped-DB handling, and post-render EBU R128 audio mastering. No files were modified.

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0030` (fast) — **blocked: plan (manager via claude) → blocked: planning request. Recovery: pos backlog generate shitpost-bot --guidance "Re-plan per DEC-033 (supersedes DEC-026/027): 1) merge feature/issue-2-reliable-scheduler plus the BOT-001 commit (8635b0b) into main after human PR approval; 2) create the BOT-014 epic tasks for issue #1 (E0 hygiene and Python 3.12 per DEC-034; E2 local Remotion+FFmpeg renderer using reel-composer-v2 only as reference; local asset providers per DEC-037; a --render-local command; a hard quality gate checking 1080x1920, 30fps, h264/aac, -14 LUFS ±1.5, true peak ≤ -1 dBTP; human sample sign-off); 3) make BOT-002–006, 008, 010, 011 depend on the issue-2 merge; 4) re-check BOT-007 against DEC-033; 5) move BOT-009 and BOT-012 after E2; 6) close reel-composer-v2 and the claude branch as superseded (no deletion); 7) close BOT-013 or replace its outdated plan."; then `pos run shitpost-bot --task BOT-013`** at 2026-12-02T21:39:51+00:00.

- plan (claude): blocked — planning request
- Branch: `feature/BOT-013-look-at-your-tasks-and-branches-in-the`
- Agent calls: 1; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
