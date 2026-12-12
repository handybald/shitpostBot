---
schema_version: 1
id: BOT-025
title: Refactor GeminiContentGenerator to emit validated ContentPlan without stock
  fallback
project: shitpost-bot
type: refactor
status: done
priority: high
risk: medium
assigned_role: developer
dependencies:
- BOT-019
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-06T20:48:07Z'
branch: refactor/BOT-025-refactor-geminicontentgenerator-to-emit
run_id: RUN-0072
milestone: null
integration: merged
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

Run `RUN-0072` (tested) — **completed** at 2026-12-06T20:46:04+00:00.

- plan (antigravity): success — Plan BOT-025 refactor of GeminiContentGenerator to emit validated bilingual ContentPlan with bounded retries, zero stock fallback, hardened network blocking in conftest.py, and unit tests.
- implementation (antigravity): success — Refactored GeminiContentGenerator to emit validated bilingual ContentPlan JSON with bounded retries and no stock fallback, hardened conftest.py no_real_network to block urllib/http.client/httpx alongside requests, and added offline unit tests in tests/unit/test_gemini_content_plan.py.
- acceptance (claude): review_approved — BOT-025 meets all five acceptance criteria. No `video_search_terms` remain in gemini_content_generator.py. The new tests pass (45 passed), and so does the full suite (387 passed). Invalid LLM output is retried up to max_retries and then raises ContentPlanGenerationError, with no stock fallback. no_r
- evaluation (antigravity): review_approved — Approved BOT-025: GeminiContentGenerator is cleanly refactored to emit validated bilingual ContentPlan JSON with bounded retries and no stock fallback, conftest.py no_real_network blocks requests/urllib/http.client/httpx, all 5 acceptance criteria are verified, and deterministic verification (includ
- Branch: `refactor/BOT-025-refactor-geminicontentgenerator-to-emit`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
