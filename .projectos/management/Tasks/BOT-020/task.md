---
schema_version: 1
id: BOT-020
title: Implement AssetProvider protocol with Local, Fake, and AiVideo stub providers
project: shitpost-bot
type: feature
status: backlog
priority: high
risk: low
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

Introduce an interchangeable local AssetProvider interface so scenes can be fulfilled from validated local media or offline test fakes without ever touching stock-footage APIs or falling back silently.

# Context

DEC-033 forbids Pexels, Pixabay, Reddit, and YouTube stock downloading and silent fallbacks. DEC-037 relies on swappable AssetProvider implementations operating on paths.asset_root.

Category: incomplete (confirmed)

Evidence:
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:18-32 — interchangeable local providers; no stock downloading
- .projectos/management/Decisions/DEC-037-how-should-the-two-mac-setup-images-generated-on-t.md:18-32 — swappable AssetProvider interface on asset_root
- tests/conftest.py:119-130 — offline test network guard

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Create src/assets/ (protocol.py, local_provider.py, fake_provider.py, ai_video_stub.py, registry.py, __init__.py). LocalAssetProvider validates asset_root containment, allowed image/video extensions, orientation, and local video duration via resolved ffprobe; FakeAssetProvider generates deterministic local PNG fixtures for offline tests; AiVideoProvider raises ProviderNotConfiguredError('ai_video provider not configured'). Add unit tests under no_real_network.

# Out of Scope

MFluxImageProvider (T7), real AI video inference, or deleting legacy downloaders (T13).

# Requirements

# Acceptance Criteria

- [ ] LocalAssetProvider accepts valid portrait images/videos inside asset_root and raises actionable errors on missing files, unsupported extensions, invalid duration/orientation, or out-of-root paths
- [ ] FakeAssetProvider generates deterministic local image files inside the target directory without network access
- [ ] AiVideoProvider stub raises ProviderNotConfiguredError containing 'not configured'
- [ ] All unit tests in tests/unit/test_asset_providers.py pass under tests/conftest.py no_real_network with python -m pytest -q tests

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
