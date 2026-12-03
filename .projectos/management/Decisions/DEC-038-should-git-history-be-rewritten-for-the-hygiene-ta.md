---
id: DEC-038
type: decision
status: accepted
project: shitpost-bot
task: BOT-014
run: RUN-0027
decided_at: '2026-12-02T00:10:24+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-038: Should git history be rewritten for the hygiene task?

## Context

The evidence shows the WAL/SHM files and settings.local.json were never in any commit, and gitleaks found no leaks across the full history.

## Options

- **A: No rewrite. Keep only the prepared runbook, marked not needed.** — consequences: No force-push, and collaborators are not affected.; trade-offs: None, based on the evidence.
- **B: Rewrite anyway with git filter-repo and force-push** — consequences: All refs are rewritten and every clone must be re-cloned.; trade-offs: Disruptive, with no evidence-based benefit.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: No rewrite. Keep only the prepared runbook, marked not needed.**



## Consequences

No force-push, and collaborators are not affected.
