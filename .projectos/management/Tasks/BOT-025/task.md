---
schema_version: 1
id: BOT-025
title: Refactor GeminiContentGenerator to emit validated ContentPlan without stock
  fallback
project: shitpost-bot
type: refactor
status: backlog
priority: high
risk: medium
assigned_role: developer
dependencies:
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

Update GeminiContentGenerator to produce validated bilingual (tr/en) ContentPlan JSON with scene visual and negative prompts, removing forced animal/fight video_search_terms and all silent stock fallback lists.

# Context

Re-check of BOT-007 against DEC-033: BOT-007 (add google-genai to requirements.txt and fix llm_provider.py:466) REMAINS REQUIRED because DEC-033 cancels the reel-composer-v2 rebase, leaving google-genai absent from requirements.txt while config/config.yaml:20 selects gemini. BOT-007 is NOT duplicated here and should be completed before or alongside this task. tests/conftest.py no_real_network currently patches only requests and must also block urllib/httpx used by google-genai.

Category: incomplete (confirmed)

Evidence:
- src/services/gemini_content_generator.py:100,358,651-724 — imports google.genai, forces animal/fight video_search_terms (:358), and embeds silent stock fallback lists (:651-724)
- src/services/llm_provider.py:132,466 — imports google.genai and logs wrong google-generativeai package (BOT-007 still required under DEC-033)
- requirements.txt:1-45 — google-genai missing (tracked by BOT-007)
- tests/conftest.py:119-130 — no_real_network only patches requests.request/get/post

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Refactor src/services/gemini_content_generator.py to generate structured ContentPlan JSON (2-4 scenes, 10-15s, visual/negative prompts, motion presets, transitions, tr/en copy), remove video_search_terms, remove the forced animal/predator/fight prompt at :358 and fallback search dicts at :651-724, validate with ContentPlan using bounded retries (max_retries=3) and raise ContentPlanGenerationError on exhaustion (never falling back to stock search terms); harden tests/conftest.py no_real_network to block urllib/httpx outbound requests; add unit tests with mocked Gemini client including Turkish Unicode.

# Out of Scope

Adding google-genai to requirements.txt and fixing llm_provider.py:466 (remains in existing task BOT-007), or changing LLM providers.

# Requirements

# Acceptance Criteria

- [ ] git grep -n 'video_search_terms' -- src/services/gemini_content_generator.py prints nothing
- [ ] Unit tests with mocked Gemini client pass for valid tr (with Turkish Unicode) and en ContentPlan responses
- [ ] Unit test verifies invalid LLM JSON is retried up to max_retries then raises ContentPlanGenerationError with no stock fallback
- [ ] tests/conftest.py no_real_network blocks outbound urllib/httpx calls in addition to requests
- [ ] python -m pytest -q tests/unit/test_gemini_content_plan.py exits 0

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
