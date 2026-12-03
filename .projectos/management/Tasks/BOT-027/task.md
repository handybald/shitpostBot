---
schema_version: 1
id: BOT-027
title: Remove legacy stock-footage downloaders and stock API references (DEC-033)
project: shitpost-bot
type: chore
status: backlog
priority: medium
risk: low
assigned_role: developer
dependencies:
- BOT-026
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

Delete legacy Pexels/Pixabay/Reddit/YouTube stock downloaders and add an automated import-graph regression test so stock-footage downloading can never be re-introduced.

# Context

DEC-033 supersedes DEC-027 and forbids stock-footage downloading anywhere in production code. Full README dead-link and phase-status cleanup remains in BOT-009 (sequenced after E2).

Category: tech_debt (confirmed)

Evidence:
- src/services/content_downloader.py:1-60 — downloads from Pexels/Pixabay/Reddit/YouTube with silent fallbacks
- src/services/pexels_downloader.py:1-60 — legacy Pexels downloader
- README.md:129 — references content_sources.py (Pexels, Pixabay, Freesound)
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:18-38 — supersedes DEC-027; forbids stock-footage downloading

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Delete src/services/content_downloader.py and src/services/pexels_downloader.py; remove any Pexels/Pixabay/Reddit/yt-dlp references from src/, config/, .env.example, setup_credentials.py, and validate_deployment.py (plus the stale content_sources.py line at README.md:129); add an import-graph unit test verifying no module under src/ imports or references pexels, pixabay, reddit, yt_dlp, or youtube_dl.

# Out of Scope

Full README overhaul (tracked in BOT-009) or full Knowledge/Architecture.md documentation (tracked in BOT-012).

# Requirements

# Acceptance Criteria

- [ ] src/services/content_downloader.py and src/services/pexels_downloader.py do not exist
- [ ] git grep -n -i -E 'pexels|pixabay|yt.dlp|youtube_dl|reddit' -- src config .env.example setup_credentials.py validate_deployment.py README.md prints nothing
- [ ] New import-graph unit test passes and proves zero stock-downloader modules are reachable from src/
- [ ] python -m pytest -q tests and python -m compileall -q src exit 0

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
