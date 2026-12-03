---
schema_version: 1
id: BOT-022
title: Build fresh Remotion TypeScript renderer using reel-composer-v2 as reference
  only
project: shitpost-bot
type: feature
status: backlog
priority: high
risk: medium
assigned_role: developer
dependencies:
- BOT-015
- BOT-017
- BOT-019
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-02T22:19:43Z'
branch: null
run_id: null
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Create a clean, deterministic Remotion + FFmpeg TypeScript renderer in renderer/ that turns validated ContentPlan JSON into 1080x1920 30fps H.264/AAC vertical videos with motion presets, transitions, color grades, and cover-fit framing.

# Context

DEC-033 supersedes DEC-026 and mandates re-implementing renderer/ fresh per Issue #1 while using origin/feature/reel-composer-v2 ONLY as reference for the CVE-patched Remotion version pin and caption line utilities (never merging v2). DEC-035 confirms free Remotion licence eligibility. T1 fixes .gitignore:32 so renderer/src/lib/ is tracked.

Category: incomplete (confirmed)

Evidence:
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:22-32 — re-implement renderer fresh; v2 reference only for Remotion pin and caption utilities
- .projectos/management/Decisions/DEC-035-confirm-remotion-licence-eligibility-for-this-proj.md:30-38 — free Remotion licence confirmed
- .gitignore:32 — unanchored lib/ defect addressed in T1

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Create renderer/ (package.json, package-lock.json, tsconfig.json, src/index.ts, src/Root.tsx, src/ReelComposition.tsx, src/lib/timeline.ts, src/lib/motion.ts, src/lib/captions.ts, scripts/render-smoke.mjs, tiny checked-in fixtures <200 KB). Support still images and local video with cover-fit (no black bars), deterministic motion presets (push_in, pull_out, pan_left, pan_right, parallax, static), transitions (cut, fade, flash), color grades, and optional voiceover/music/timed-captions props with safe-area bounds. Output 1080x1920, 30fps, exact plan frame count, H.264 (yuv420p) / AAC.

# Out of Scope

Merging reel-composer-v2, ElevenLabs TTS, Whisper alignment, or Python orchestration (T10/T12).

# Requirements

# Acceptance Criteria

- [ ] git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored)
- [ ] npm --prefix renderer exec tsc -- --noEmit exits 0
- [ ] npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests
- [ ] npm --prefix renderer run render:smoke renders checked-in fixtures (<200 KB) and ffprobe asserts width=1080, height=1920, r_frame_rate=30/1, codec_name=h264, and duration within ±1/30 s of the fixture plan
- [ ] git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing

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
