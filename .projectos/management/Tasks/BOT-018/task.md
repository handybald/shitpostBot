---
schema_version: 1
id: BOT-018
title: Add executable resolver and configurable asset_root/output_root paths (DEC-037)
project: shitpost-bot
type: refactor
status: backlog
priority: high
risk: low
assigned_role: developer
dependencies:
- BOT-016
created_at: '2026-12-02T22:19:42Z'
updated_at: '2026-12-02T22:19:42Z'
branch: null
run_id: null
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Replace hardcoded binary paths with a central executable resolver and add configurable paths.asset_root and paths.output_root settings so local generation and rendering work cleanly across Apple-Silicon Macs per DEC-037.

# Context

video_generator.py hardcodes /usr/bin/ffmpeg, while instagram.py and quality_checker.py call bare ffprobe (and instagram.py:147 has duplicated :nokey=1:nokey=1). DEC-037 requires local providers to exchange assets through a shared or synced asset_root.

Category: incomplete (confirmed)

Evidence:
- src/processors/video_generator.py:323 — hardcoded '/usr/bin/ffmpeg'
- src/services/instagram.py:146-147 — bare 'ffprobe' and duplicated ':nokey=1:nokey=1'
- src/processors/quality_checker.py:63 — bare 'ffprobe'
- config/config.yaml:30-31,138-160 — no tools.* or paths.asset_root/output_root keys
- .projectos/management/Decisions/DEC-037-how-should-the-two-mac-setup-images-generated-on-t.md:14-38 — local providers exchange assets via shared/synced asset_root

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Create src/utils/executables.py with resolve_executable() and ExecutableNotFoundError (naming config key and install hint); add tools.{ffmpeg_bin, ffprobe_bin, node_bin, npx_bin, mflux_bin} and paths.{asset_root, output_root} (with env overrides) to config/config.yaml; update video_generator.py:323, instagram.py:146-147 (also fixing :nokey=1:nokey=1), and quality_checker.py:63; create .projectos/management/Knowledge/Runbooks/local-render.md documenting Homebrew ffmpeg, Node LTS, and DEC-037 synced asset_root setup; add unit tests.

# Out of Scope

Implementing the Remotion renderer, installing system binaries automatically, or adding remote SSH asset transfer.

# Requirements

# Acceptance Criteria

- [ ] git grep -n '/usr/bin/' -- src prints nothing
- [ ] Unit tests verify resolve_executable() resolves configured override paths, falls back to PATH, and raises ExecutableNotFoundError naming the config key and install hint when missing
- [ ] instagram.py:147 no longer contains duplicated ':nokey=1:nokey=1'
- [ ] .projectos/management/Knowledge/Runbooks/local-render.md documents ffmpeg, Node LTS, and DEC-037 synced asset_root setup without any credentials
- [ ] python -m pytest -q tests exits 0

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
