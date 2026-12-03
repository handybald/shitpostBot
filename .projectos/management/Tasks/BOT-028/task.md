---
schema_version: 1
id: BOT-028
title: Add isolated --render-local CLI with resumable batch manifest and structured
  logs
project: shitpost-bot
type: feature
status: backlog
priority: high
risk: medium
assigned_role: developer
dependencies:
- BOT-020
- BOT-024
- BOT-025
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-02T22:23:29Z'
branch: null
run_id: null
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Provide a --render-local entry point in main.py that renders local hard-quality-gated MP4 reels (single or resumable batch of plan JSONs) with structured logs and zero dependency on Telegram, S3, Instagram, or APScheduler.

# Context

main.py --generate calls orchestrator.start(blocking=False), which unconditionally initializes InstagramService, runs a live Graph API preflight, and starts APScheduler. Exact CLI flag options and DB persistence mode are listed in product_decisions.

Category: incomplete (confirmed)

Evidence:
- main.py:65-80,97-153 — --generate calls orchestrator.start(blocking=False); no --render-local flag exists
- src/controllers/orchestrator.py:65-101 — start() unconditionally initializes InstagramService, _run_instagram_preflight(), and AsyncIOScheduler
- Owner request — explicitly requires a --render-local command with local providers and hard quality gate

Open product decision(s) to settle before implementation:
- (answered in DEC-042) Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music?
- (answered in DEC-044) What exact CLI interface and database persistence behavior should --render-local provide?

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Add --render-local CLI option(s) to main.py and an isolated local render runner that initializes only local asset providers, renderer adapter (T10), and hard quality gate (T9) — never Telegram, S3, Instagram, or APScheduler; support resumable batch execution via a manifest JSON skipping already-succeeded plans; emit structured logs with plan_id, scene_id, provider, seed, status, and output_path; return non-zero exit code on render/QC failure without reporting partial/failed outputs; add offline unit tests (resume after failure, structured log fields, zero publishing/network calls).

# Out of Scope

Instagram/YouTube publishing, Telegram approval UI, or real-device manual sign-off (T15).

# Requirements

- Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music? → **Require a local background music track for --render-local so every output strictly passes -14 LUFS ±1.5 and true peak <= -1 dBTP** (DEC-042)
- What exact CLI interface and database persistence behavior should --render-local provide? → **Support both modes under --render-local (e.g., --render-local --count N [--theme X] and --render-local --plans plans/*.json --manifest ...) and keep --render-local filesystem-only (no SQLite writes)** (DEC-044)

# Acceptance Criteria

- [ ] Unit test under no_real_network confirms --render-local executes end-to-end with FakeAssetProvider and fake renderer without initializing Telegram, S3, InstagramService, or APScheduler
- [ ] Unit test verifies resumable batch manifest: when 1 of N plans fails, re-running skips already-succeeded plans and renders only the failed plan
- [ ] Unit test asserts structured log records include plan_id, scene_id, provider, seed, status, and output_path
- [ ] Unit test verifies a render or T9 quality-gate failure exits non-zero and does not report a broken MP4 as output
- [ ] python -m pytest -q tests/unit/test_render_local_cli.py exits 0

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
