---
schema_version: 1
id: BOT-029
title: Run real-device --render-local verification and record human sample sign-off
project: shitpost-bot
type: chore
status: blocked
priority: medium
risk: low
assigned_role: developer
dependencies:
- BOT-021
- BOT-027
- BOT-028
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-12T20:33:26Z'
branch: chore/BOT-029-run-real-device-render-local
run_id: RUN-0089
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Execute real local Apple-Silicon generation and rendering via --render-local, verify hard quality gate metrics with ffprobe and ebur128 on real outputs, and record explicit human visual/audio quality sign-off to close Issue #1.

# Context

Because visual/editorial quality is subjective and real Apple-Silicon binaries (ffmpeg, ffprobe, node, mflux) run outside offline unit tests, Issue #1 and the owner request require real-device verification and human sign-off.

Category: improvement (confirmed)

Evidence:
- Owner request — explicitly requires human sample sign-off and hard quality gate compliance (1080x1920, 30fps, h264/aac, -14 LUFS ±1.5, true peak <= -1 dBTP)
- .projectos/management/Decisions/DEC-037-how-should-the-two-mac-setup-images-generated-on-t.md:14-38 — Apple-Silicon local generation with synced asset_root
- .projectos/management/Tasks/BOT-014/plan.md:1733,1754 — real M5 generation check, 5 ffprobe-verified renders, and human visual sign-off

Open product decision(s) to settle before implementation:
- (answered in DEC-043) Which default mflux model, quantization, and step count should config/config.yaml specify for MFluxImageProvider?

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Manual operator verification (zero code edits): install/verify local prerequisites per Knowledge/Runbooks/local-render.md, run at least one real mflux 9:16 image generation on Apple Silicon into paths.asset_root (DEC-037), render 5 distinct plan videos via --render-local, run ffprobe and ffmpeg -af ebur128=peak=true on every output, and capture human sign-off on visual and audio quality.

# Out of Scope

Automated CI execution on real models, code modifications, or publishing to Instagram/YouTube.

# Requirements

- Which default mflux model, quantization, and step count should config/config.yaml specify for MFluxImageProvider? → **Default to FLUX.1-schnell at 4-bit quantization (4 steps) for fast execution and 16 GB compatibility, with config overrides for dev/8-bit on M5** (DEC-043)

# Acceptance Criteria

- [ ] At least one real 9:16 mflux image and sidecar JSON are generated on Apple Silicon inside paths.asset_root and recorded
- [ ] Five distinct MP4 outputs from --render-local pass ffprobe checks: 1080x1920, r_frame_rate 30/1, codecs h264 and aac, duration 10.0-15.0s, 2-4 scenes each
- [ ] ffmpeg -af ebur128=peak=true confirms integrated loudness between -15.5 and -12.5 LUFS and true peak <= -1.0 dBTP on mastered sample outputs
- [ ] Human owner reviews rendered sample(s) and explicitly records visual and audio quality sign-off (enabling closure of GitHub Issue #1)

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0089` (tested) — **blocked: review limit (2) exhausted at evaluation; continue with `pos resume RUN-0089 --from implementation` (fresh limits, the reviewer's findings go to the Developer)** at 2026-12-12T20:33:26+00:00.

- plan (claude): success — The Developer, authorized by DEC-108 (B), installs the tools on this Mac, generates real FLUX.1-schnell q4 images, renders 5 plans with --render-local, and runs ffprobe and ebur128 on each output. The owner then reviews the videos and signs off. No code changes.
- implementation (antigravity): blocked — Blocked at Step 2 pre-check: Hugging Face authentication succeeds as user=handybald, but read-only metadata/download checks for black-forest-labs/FLUX.1-schnell/model_index.json still fail with HTTP 403 GatedRepoError ("Access to model black-forest-labs/FLUX.1-schnell is restricted and you are not i
- evaluation (claude): review_rejected — Rejected: none of the four acceptance criteria is met. Project OS ran no deterministic verification because the only change is documentation and no outputs exist to measure. Skipped verification does not count as a pass. The Developer stopped again at Step 2, the FLUX.1-schnell weights warm-up. Hugg
- Branch: `chore/BOT-029-run-real-device-render-local`
- Agent calls: 9; repair iterations: 2; review rejections: 3

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
