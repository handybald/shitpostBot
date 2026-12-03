---
schema_version: 1
id: BOT-012
title: Document verified architecture and integrations in Knowledge/ files
project: shitpost-bot
type: docs
status: backlog
priority: low
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-01T23:15:22Z'
branch: null
run_id: null
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Architecture.md and Integrations.md are empty placeholders. Future agent runs need a verified map of entry points, components and external services.

# Context

Entry point: main.py. Components: src/controllers (orchestrator, telegram_bot), src/services (instagram, llm_provider, gemini_content_generator, pexels_downloader, content_downloader), src/processors (video_generator, audio_processor, quality_checker, content_selector), src/database (SQLite at ./database/bot.db, Alembic migrations). External services: Telegram, Instagram Graph API, S3, OpenAI/Anthropic/Gemini, Pexels, FFmpeg via subprocess.

Category: improvement (confirmed)

Evidence:
- .projectos/management/Knowledge/Architecture.md — placeholder only
- src/database/__init__.py:9 — DATABASE_URL = sqlite:///./database/bot.db
- .env.example — TELEGRAM_*, OPENAI_API_KEY, GEMINI_API_KEY, IG_*, S3/AWS_*, ANTHROPIC_API_KEY variable names

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Edit .projectos/management/Knowledge/Architecture.md and Integrations.md in place, marking each statement as verified (with a path) or inferred.

# Out of Scope

Code changes. Files under Tasks/ or Decisions/.

# Requirements

# Acceptance Criteria

- [ ] Architecture.md lists the entry point, main components and DB location, each with a file-path citation
- [ ] Integrations.md lists every external service with the env var names it needs (names only, no values)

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
