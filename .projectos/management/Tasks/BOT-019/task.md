---
schema_version: 1
id: BOT-019
title: Implement ContentPlan and Scene Pydantic v2 models with JSON Schema export
project: shitpost-bot
type: feature
status: done
priority: high
risk: low
assigned_role: developer
dependencies:
- BOT-018
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-05T13:28:25Z'
branch: feature/BOT-019-implement-contentplan-and-scene-pydantic
run_id: RUN-0057
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

Define the typed ContentPlan and Scene contract shared between Python planning/asset generation and the Remotion renderer, including strict timeline invariants and asset_root path-containment security checks.

# Context

Issue #1 (BOT-014/plan.md) specifies deterministic 1080x1920 30fps 10-15s 2-4 scene plans supporting tr/en and strict path confinement to asset_root (DEC-037). pydantic is not yet declared in requirements.txt.

Category: incomplete (confirmed)

Evidence:
- requirements.txt:1-45 — pydantic not currently listed
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:18-32 — Issue #1 local scene-based architecture
- .projectos/management/Decisions/DEC-037-how-should-the-two-mac-setup-images-generated-on-t.md:22-32 — assets confined to shared/synced asset_root
- .projectos/management/Tasks/BOT-014/plan.md:1174-1192 — approved ContentPlan/Scene specification

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Add pydantic>=2.7,<3 to requirements.txt; create src/content_plan/ (models.py, schema.py, __init__.py) validating language (tr|en), duration_sec (10.0-15.0), fps (30), width (1080), height (1920), 2-4 ordered non-overlapping scenes with positive durations summing within ±1/30 s of total, motion presets, transitions, color grades, nullable accessibility_description and voiceover_audio_path, and resolved path containment inside asset_root (blocking ../, external absolute paths, and symlink escapes); export deterministic JSON Schema to renderer/schema/content_plan.schema.json; add unit tests.

# Out of Scope

LLM plan generation (T11), asset generation (T6/T7), or Remotion rendering (T8).

# Requirements

# Acceptance Criteria

- [ ] requirements.txt pins pydantic>=2.7,<3
- [ ] Unit tests in tests/unit/test_content_plan.py verify valid tr/en plans and reject invalid language, duration (<10.0 or >15.0), scene count (<2 or >4), overlapping/out-of-order scenes, duration sum mismatch (>1/30 s), and non-positive scene durations
- [ ] Unit tests verify path traversal (../), absolute paths outside asset_root, and symlink escapes outside asset_root raise ValidationError
- [ ] JSON Schema export produces deterministic valid JSON Schema at renderer/schema/content_plan.schema.json
- [ ] python -m pytest -q tests exits 0

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0057` (tested) — **completed** at 2026-12-05T13:28:25+00:00.

- plan (antigravity): success — Planned Pydantic v2 ContentPlan/Scene models with timeline invariants, asset_root path-containment checks, deterministic Draft 2020-12 JSON Schema export, and unit tests.
- implementation (antigravity): success — Implemented Pydantic v2 ContentPlan and Scene models with timeline invariants and asset_root path-containment checks, exported Draft 2020-12 JSON Schema to renderer/schema/content_plan.schema.json, pinned pydantic>=2.7,<3 in requirements.txt, and added 90 passing unit tests.
- acceptance (claude): review_approved — BOT-019 meets all five acceptance criteria. pydantic>=2.7,<3 is pinned. The ContentPlan and Scene models enforce the language, duration, scene-count, timeline and path-containment rules. The checked-in JSON Schema matches the generated output byte for byte, and `pytest -q tests` passes (236 tests). 
- evaluation (antigravity): review_approved — Approved BOT-019: ContentPlan and Scene Pydantic v2 models, timeline invariants, asset_root path-containment checks, deterministic Draft 2020-12 JSON Schema export, and unit tests meet all five acceptance criteria and pass all deterministic Project OS verification checks. Two non-blocking medium har
- Branch: `feature/BOT-019-implement-contentplan-and-scene-pydantic`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
