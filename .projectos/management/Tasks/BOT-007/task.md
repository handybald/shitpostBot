---
schema_version: 1
id: BOT-007
title: Add google-genai to requirements.txt to match the Gemini code paths
project: shitpost-bot
type: chore
status: done
priority: medium
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-03T21:29:25Z'
branch: chore/BOT-007-add-google-genai-to-requirements-txt-to
run_id: RUN-0039
milestone: null
integration: approved
revisions: []
providers: {}
path_grants: []
---

# Objective

The Gemini provider and content generator import `google.genai`, but the package is not declared, so a fresh install cannot use Gemini. One error message also names the wrong package.

# Context

.env.example presents Gemini as a free alternative. The local .venv raises ModuleNotFoundError: No module named 'google'.

Category: incomplete (confirmed)

Evidence:
- src/services/llm_provider.py:132 — `from google import genai`
- src/services/gemini_content_generator.py:100 — `from google import genai`
- src/services/llm_provider.py:466 — message says `pip install google-generativeai`
- requirements.txt — no google-genai entry
- .venv: `import google.genai` -> ModuleNotFoundError

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Add google-genai to requirements.txt. Fix the message at llm_provider.py:466 that says google-generativeai.

# Out of Scope

Pinning or upgrading other dependencies. Changing the default LLM provider.

# Requirements

# Acceptance Criteria

- [ ] requirements.txt lists google-genai
- [ ] After `pip install -r requirements.txt`, `python -c "from google import genai"` exits 0
- [ ] grep finds no 'google-generativeai' in src/

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0039` (tested) — **completed** at 2026-12-03T21:29:25+00:00.

- plan (claude): success — Add google-genai>=1.0.0 to requirements.txt and fix the wrong package name in the warning at llm_provider.py:466
- implementation (claude): success — Added google-genai>=1.0.0 to requirements.txt under '# LLM & AI', right after anthropic. Also changed the Gemini fallback warning at src/services/llm_provider.py:466 so it names google-genai instead of google-generativeai.
- acceptance (claude): review_approved — The diff does what BOT-007 asks. requirements.txt:22 now lists google-genai>=1.0.0. The warning at llm_provider.py:466 names google-genai. grep finds no google-generativeai in src/ (exit 1). Only the two planned files changed. I could not run the install check (AC2) because installing is forbidden f
- evaluation (claude): review_approved — Approved. The diff does what BOT-007 asks. requirements.txt:22 adds google-genai>=1.0.0. The warning at src/services/llm_provider.py:466 now names google-genai. A grep finds no google-generativeai in src/. Project OS ran no automated checks because this project has no verification commands configure
- Branch: `chore/BOT-007-add-google-genai-to-requirements-txt-to`
- Agent calls: 4; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
