---
schema_version: 1
id: BOT-017
title: Document DEC-033 superseded branches and DEC-035 Remotion licence in Knowledge/
project: shitpost-bot
type: docs
status: done
priority: medium
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-02T22:19:42Z'
updated_at: '2026-12-03T21:35:39Z'
branch: docs/BOT-017-document-dec-033-superseded-branches-and
run_id: RUN-0040
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

Record the DEC-033 branch supersession and reference-only boundary for reel-composer-v2, plus the DEC-035 Remotion free-licence confirmation, in durable Knowledge files so renderer work proceeds with unambiguous constraints.

# Context

DEC-033 supersedes DEC-026 and DEC-027, specifies that origin/feature/reel-composer-v2 and origin/claude/other-code-chats-visibility-tu3uhe are closed as superseded without deleting them, and limits v2 reuse to the CVE-patched Remotion version pin and caption line utilities. DEC-035 confirms free Remotion licence eligibility. Full system architecture/integrations documentation remains in BOT-012 (to be completed after E2).

Category: improvement (confirmed)

Evidence:
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:14-38 — supersedes DEC-026/027; v2 reference-only; do not delete branches
- .projectos/management/Decisions/DEC-035-confirm-remotion-licence-eligibility-for-this-proj.md:14-38 — free Remotion licence eligibility confirmed
- .projectos/management/Knowledge/Architecture.md:1-9 — placeholder file
- .projectos/management/Knowledge/Integrations.md:1-9 — placeholder file

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Update .projectos/management/Knowledge/Architecture.md with DEC-033 branch status and reference-only v2 boundaries, and update .projectos/management/Knowledge/Integrations.md with DEC-035 Remotion free-licence confirmation.

# Out of Scope

Deleting git branches, modifying application code, or writing the complete post-E2 architecture/integrations inventory (tracked in BOT-012).

# Requirements

# Acceptance Criteria

- [ ] .projectos/management/Knowledge/Architecture.md cites DEC-033, marks reel-composer-v2 and claude/other-code-chats-visibility-tu3uhe as superseded (do not merge, do not delete), and lists the reference-only v2 items (Remotion pin, caption utilities)
- [ ] .projectos/management/Knowledge/Integrations.md records the DEC-035 Remotion free-licence confirmation
- [ ] git branch -a still lists both remote branches untouched

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0040` (tested) — **completed** at 2026-12-03T21:30:29+00:00.

- plan (antigravity): success — Planned Knowledge/Architecture.md (DEC-033 branch supersession and v2 reference-only boundary) and Knowledge/Integrations.md (DEC-035 free Remotion licence confirmation) updates for BOT-017.
- implementation (codex): success — Created both Knowledge documents with DEC-033 branch constraints and DEC-035 licence confirmation.
- acceptance (codex): review_approved — BOT-017 meets the documentation acceptance criteria. Both remote-tracking branches remain present, and only the two intended Knowledge files changed.
- evaluation (antigravity): review_approved — Approved BOT-017: both Knowledge/Architecture.md and Knowledge/Integrations.md accurately document DEC-033 and DEC-035 with preserved metadata and strict scope containment. Deterministic verification was skipped because no verification commands are configured for this project (documentation-only cha
- Branch: `docs/BOT-017-document-dec-033-superseded-branches-and`
- Agent calls: 4; repair iterations: 1; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
