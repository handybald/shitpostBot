---
schema_version: 1
id: BOT-015
title: Harden .gitignore, run secret scan, and add DO-NOT-EXECUTE history-rewrite
  runbook
project: shitpost-bot
type: chore
status: done
priority: high
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-02T22:19:42Z'
updated_at: '2026-12-04T00:14:13Z'
branch: chore/BOT-015-harden-gitignore-run-secret-scan-and-add
run_id: RUN-0037
milestone: null
integration: merged
revisions: []
providers: {}
path_grants: []
---

# Objective

Establish repository hygiene before feature work by verifying no SQLite runtime or local Claude files are tracked, fixing the unanchored lib/ ignore rule that blocks renderer/src/lib/, adding local media/model ignore patterns, running a redacted full-history secret scan, and preparing a DO-NOT-EXECUTE history-rewrite runbook per DEC-038.

# Context

DEC-038 accepted Option A: no git history rewrite or force-push because prior inspection found no leaked secrets or tracked WAL/SHM/settings.local.json files, while still requiring a prepared runbook marked NOT NEEDED. Unanchored lib/ at .gitignore:32 would silently ignore renderer/src/lib/ once E2 creates the Remotion renderer.

Category: security (confirmed)

Evidence:
- .gitignore:32 — unanchored 'lib/' pattern would ignore renderer/src/lib/
- .gitignore:87-92 — already ignores *.db-wal, *.db-shm, *.db-journal, and .claude/settings.local.json
- .projectos/management/Decisions/DEC-038-should-git-history-be-rewritten-for-the-hygiene-ta.md:14-38 — Option A accepted: no history rewrite; keep prepared runbook marked not needed
- .projectos/management/Knowledge/Runbooks/README.md:1-3 — runbooks index exists

Open product decision(s) to settle before implementation:
- (answered in DEC-045) Should .projectos/, AGENTS.md, and CLAUDE.md remain untracked or be explicitly ignored/tracked, and should blocked task BOT-013 be closed as superseded by this DEC-033 backlog?

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Verify tracked files with git ls-files (run git rm --cached only if any *.db*, *.db-wal, *.db-shm, or .claude/settings.local.json is tracked); anchor .gitignore:32 from lib/ to /lib/ (or add !renderer/src/lib/); keep SQLite runtime and .claude/settings.local.json ignores; add ignores for renderer/node_modules/, renderer/out/, *.safetensors, *.gguf, and models/*.bin; run gitleaks full-history scan with --redact; add .projectos/management/Knowledge/Runbooks/git-history-rewrite.md marked 'NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval' and link it in Runbooks/README.md.

# Out of Scope

Executing git filter-repo, force-pushing, deleting branches, or deciding tracking policy for .projectos/, AGENTS.md, and CLAUDE.md.

# Requirements

- Should .projectos/, AGENTS.md, and CLAUDE.md remain untracked or be explicitly ignored/tracked, and should blocked task BOT-013 be closed as superseded by this DEC-033 backlog? → **Commit AGENTS.md and CLAUDE.md (ignore or track .projectos/ per preference) and close BOT-013 as superseded** (DEC-045)

# Acceptance Criteria

- [ ] git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' prints nothing
- [ ] git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0
- [ ] git check-ignore -q renderer/src/lib/timeline.ts exits 1 (not ignored)
- [ ] gitleaks git --redact --log-opts=--all . exits 0 and only redacted summary output is recorded
- [ ] .projectos/management/Knowledge/Runbooks/git-history-rewrite.md exists, is linked from Runbooks/README.md, is marked NOT NEEDED per DEC-038 / DO NOT EXECUTE, and git reflog/remotes show no rewrite

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0037` (tested) — **completed** at 2026-12-04T00:14:12+00:00.

- plan (antigravity): success — Planned BOT-015: audit tracked files, anchor /lib/ and add renderer/model ignores in .gitignore, run redacted gitleaks full-history scan, and add the DEC-038 DO-NOT-EXECUTE history-rewrite runbook.
- implementation (claude): success — BOT-015 changes are made. In .gitignore, `lib/` is now anchored as `/lib/`, and new ignore rules cover renderer/node_modules/, renderer/out/, *.safetensors, *.gguf and models/*.bin. The DEC-038 history-rewrite runbook (marked DO NOT EXECUTE) is added and linked from the runbooks README. The tracked-
- acceptance (claude): review_approved — BOT-015 meets all acceptance criteria. No SQLite runtime files or .claude/settings.local.json are tracked. The SQLite and settings ignore rules still work, and the new renderer and model-weight ignores match. renderer/src/lib/timeline.ts is no longer ignored. The redacted gitleaks scan of all histor
- evaluation (antigravity): review_approved — Approved BOT-015: the diff cleanly anchors `/lib/` and adds the required renderer/model ignores in `.gitignore`, adds the DEC-038 DO-NOT-EXECUTE history-rewrite runbook linked from `Runbooks/README.md`, passes deterministic `pytest -q` (exit 0), and meets all acceptance criteria per QA acceptance ve
- Branch: `chore/BOT-015-harden-gitignore-run-secret-scan-and-add`
- Agent calls: 4; repair iterations: 1; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
