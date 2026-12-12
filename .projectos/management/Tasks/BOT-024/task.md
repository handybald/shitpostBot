---
schema_version: 1
id: BOT-024
title: Implement Python renderer adapter with FFmpeg audio mastering and atomic staging
project: shitpost-bot
type: feature
status: done
priority: high
risk: medium
assigned_role: developer
dependencies:
- BOT-018
- BOT-019
- BOT-022
- BOT-023
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-11T22:35:54Z'
branch: feature/BOT-024-implement-python-renderer-adapter-with
run_id: RUN-0085
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

Bridge Python ContentPlans to the Remotion renderer via a deterministic adapter that masters audio to -14 LUFS / <= -1 dBTP with lossless video copy, enforces the T9 hard quality gate, and promotes outputs atomically only on pass.

# Context

The legacy video_generator.py builds FFmpeg+ASS videos with hardcoded /usr/bin/ffmpeg and fixed 13s clips. Remotion output alone does not guarantee EBU R128 loudness or an AAC stream when audio inputs are absent; post-render FFmpeg mastering (-c:v copy + two-pass loudnorm) ensures compliance before atomic promotion.

Category: incomplete (confirmed)

Evidence:
- src/processors/video_generator.py:322-335 — legacy FFmpeg+ASS composition with hardcoded /usr/bin/ffmpeg
- config/config.yaml:138-152 — video/audio output encoding settings (libx264, aac, target_lufs=-14)
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:22-32 — Remotion + FFmpeg local rendering architecture

Open product decision(s) to settle before implementation:
- (answered in DEC-042) Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music?

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Create src/rendering/renderer.py (and __init__.py) that validates ContentPlan, writes plan JSON, invokes renderer/ through resolved node/npx (subprocess argv list, timeout, captured stderr) to a staging .tmp_*.mp4 inside paths.output_root, runs FFmpeg audio mastering (-c:v copy, two-pass loudnorm=I=-14:TP=-1.0 to AAC 192k, or attaches silent AAC per product_decisions), invokes T9 validate_reel(), atomically moves (os.replace) the MP4 and deterministic render metadata sidecar on pass, and unlinks staging artifacts on failure while raising RenderError/QualityGateError.

# Out of Scope

Orchestrator DB persistence (T12), CLI wiring (T14), or Remotion component authoring (T8).

# Requirements

- Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music? → **Require a local background music track for --render-local so every output strictly passes -14 LUFS ±1.5 and true peak <= -1 dBTP** (DEC-042)

# Acceptance Criteria

- [ ] Unit test with a fake renderer script verifies plan JSON serialization, argv invocation (no shell=True), FFmpeg mastering invocation, and deterministic timeline metadata across repeated renders with the same plan and seed
- [ ] Unit test verifies that a T9 quality-gate rejection (e.g., 720x1280 or out-of-range LUFS) raises QualityGateError, removes staging files, and writes no final MP4
- [ ] Unit test verifies non-zero renderer exit code raises RenderError and leaves no partial final output
- [ ] python -m pytest -q tests/unit/test_renderer_adapter.py exits 0

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0085` (tested) — **completed** at 2026-12-11T22:35:00+00:00.

- plan (claude): success — Plan for src/rendering/renderer.py: validate the plan, render with Remotion to a staging file, master audio with two-pass FFmpeg loudnorm, run the validate_reel gate, then promote atomically. DEC-042 option A applies, so a music track is required.
- implementation (antigravity): success — Fixed staging I/O error wrapping and resilient staging cleanup in src/rendering/renderer.py, added regression unit tests for directory creation, staging writes, and partial unlink failures, and verified focused (26 passed) and full (483 passed) pytest suites.
- acceptance (codex): review_approved — BOT-024 meets the implementation acceptance requirements. The previous staging-error and cleanup defects are corrected.
- evaluation (claude): review_approved — BOT-024 is approved. src/rendering/renderer.py follows the plan closely. It runs pre-flight validation, including the DEC-042 music requirement, plan_id filename safety and checks that media files exist inside asset_root. It invokes Remotion through an argv list from node/remotion-cli.js or npx, usi
- Branch: `feature/BOT-024-implement-python-renderer-adapter-with`
- Agent calls: 6; repair iterations: 1; review rejections: 1

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
