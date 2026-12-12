---
schema_version: 1
id: BOT-023
title: Implement hard ffprobe and EBU R128 loudness quality gate for rendered reels
project: shitpost-bot
type: feature
status: done
priority: high
risk: low
assigned_role: developer
dependencies:
- BOT-018
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-05T13:41:13Z'
branch: feature/BOT-023-implement-hard-ffprobe-and-ebu-r128
run_id: RUN-0059
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

Replace soft score-deduction checks with an objective pass/fail quality gate enforcing 1080x1920 resolution, 30fps frame rate, H.264/AAC codecs, 10-15s duration alignment, and EBU R128 loudness (-14 LUFS ±1.5, true peak <= -1 dBTP).

# Context

QualityChecker currently defaults to min_duration=15.0 (penalizing 10-14.9s Issue #1 reels), uses soft score averaging where a 720x1280 video loses only 0.15 and still passes (0.85 >= 0.7), and does not verify 30fps, AAC codec, or EBU R128 loudness/true peak. Silence-only handling before E3 TTS is tracked in product_decisions.

Category: incomplete (confirmed)

Evidence:
- src/processors/quality_checker.py:26-32,123-240 — min_duration=15.0 and soft quality_score model allows 720x1280 (0.85 >= 0.7) and omits fps/aac/ebur128 checks
- config/config.yaml:50,139-152 — target_lufs=-14, 1080x1920, 30fps, libx264, aac
- Owner request — hard quality gate requiring 1080x1920, 30fps, h264/aac, -14 LUFS ±1.5, true peak <= -1 dBTP

Open product decision(s) to settle before implementation:
- (answered in DEC-042) Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music?

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Create src/rendering/quality_gate.py with QualityGateResult and validate_reel() using resolved ffprobe and ffmpeg (-af ebur128=peak=true) via src/utils/executables.py; fail hard on any violation of file existence/size, 1080x1920, 30/1 fps, h264 video, aac audio, duration in [10.0, 15.0] and within ±1/30 s of expected plan duration, integrated loudness in [-15.5, -12.5] LUFS, or true peak > -1.0 dBTP; align QualityChecker default min_duration/max_duration in src/processors/quality_checker.py to 10.0-15.0 s; add unit tests with mocked ffprobe/ebur128 outputs.

# Out of Scope

Audio mastering/loudnorm processing (T10), visual aesthetic/LLM scoring, or Remotion rendering (T8).

# Requirements

- Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music? → **Require a local background music track for --render-local so every output strictly passes -14 LUFS ±1.5 and true peak <= -1 dBTP** (DEC-042)

# Acceptance Criteria

- [ ] Unit tests pass for a compliant 1080x1920 30/1 h264/aac 12.0s -14.0 LUFS -1.2 dBTP payload
- [ ] Unit tests confirm hard failure with descriptive logged reason for each individual violation: 720x1280 resolution, 24/1 fps, non-h264 video, missing or non-aac audio, duration <10.0s or >15.0s or >1 frame off plan, integrated loudness -12.0 LUFS or -16.0 LUFS, and true peak -0.5 dBTP
- [ ] QualityChecker default min_duration in src/processors/quality_checker.py no longer rejects 10.0-14.9s reels
- [ ] python -m pytest -q tests/unit/test_quality_gate.py exits 0

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0059` (tested) — **completed** at 2026-12-05T13:40:53+00:00.

- plan (claude): success — Plan: add src/rendering/quality_gate.py (a hard ffprobe + EBU R128 pass/fail gate), change QualityChecker's default duration to 10–15 s, and add mocked unit tests in tests/unit/test_quality_gate.py.
- implementation (antigravity): success — Implemented the hard ffprobe and EBU R128 loudness quality gate in src/rendering/quality_gate.py, aligned QualityChecker default duration bounds to 10.0-15.0 s, added mocked unit tests in tests/unit/test_quality_gate.py, and updated Architecture.md and Integrations.md.
- acceptance (claude): review_approved — BOT-023 meets all four acceptance criteria. src/rendering/quality_gate.py adds a hard pass/fail gate: ffprobe plus ffmpeg `ebur128=peak=true`, both resolved through resolve_executable. QualityChecker now defaults to 10.0–15.0 s. I ran the new unit tests (35 passed) and the full suite (191 passed) wi
- evaluation (claude): review_approved — I'm approving BOT-023. The diff adds src/rendering/quality_gate.py, a hard pass/fail gate. It checks file existence and size, 1080x1920, exactly 30/1 fps, h264 video, aac audio, a 10.0–15.0 s duration within ±1/30 s of the plan, integrated loudness in [-15.5, -12.5] LUFS and true peak <= -1.0 dBTP. 
- Branch: `feature/BOT-023-implement-hard-ffprobe-and-ebu-r128`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
