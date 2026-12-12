---
schema_version: 1
id: BOT-012
title: Document verified architecture and integrations in Knowledge/ files
project: shitpost-bot
type: docs
status: done
priority: low
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-04T00:05:52Z'
branch: docs/BOT-012-document-verified-architecture-and
run_id: RUN-0046
milestone: null
integration: merged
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

Run `RUN-0046` (tested) — **completed** at 2026-12-04T00:05:52+00:00.

- plan (claude): success — Plan: rewrite Knowledge/Architecture.md and Integrations.md with a verified, path-cited map of the entry point, components, DB and external services, plus env var names. Keep the existing DEC-033/DEC-035 sections.
- implementation (claude): success — I fixed the FFmpeg row in Integrations.md. It now says that VideoGenerator.generate() calls the absolute path /usr/bin/ffmpeg at video_generator.py:323, and that the other ffmpeg/ffprobe calls use bare names. It also notes, labelled Inferred, that this path normally does not exist on macOS. I added 
- acceptance (claude): review_approved — I'm approving BOT-012. Both acceptance criteria are met, and the factual error that caused the last rejection is fixed. Integrations.md and Architecture.md now say that VideoGenerator.generate() hardcodes /usr/bin/ffmpeg (src/processors/video_generator.py:323) and that the other ffmpeg/ffprobe calls
- evaluation (claude): review_approved — Approved. Project OS skipped deterministic verification because this is a documentation-only change and no verification commands are configured, so I judged the diff directly. Architecture.md now maps the entry point (main.py and its CLI modes), every src/ component and the DB location, with Verifie
- Branch: `docs/BOT-012-document-verified-architecture-and`
- Agent calls: 6; repair iterations: 1; review rejections: 1

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
