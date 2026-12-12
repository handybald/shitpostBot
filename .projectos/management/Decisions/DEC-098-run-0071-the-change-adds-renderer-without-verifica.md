---
id: DEC-098
type: decision
status: accepted
project: shitpost-bot
task: BOT-022
run: RUN-0071
decided_at: '2026-12-07T22:54:43+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-098: RUN-0071: the change adds renderer/ without verification checks. Let Project OS prepare dependencies and run these checks?

## Context

Component `renderer` in `renderer/` (network: prepare)
- lockfile package-lock.json: npm install --package-lock-only --ignore-scripts --no-audit --no-fund
- prepare: npm ci --ignore-scripts --no-audit --no-fund
- typecheck: npm run typecheck
- test: npm test

Manifest review:
renderer/package.json: 9 dependencies; lifecycle scripts: none; non-registry: none

Project OS runs these itself in the run's worktree (no agent). Network only for lockfile/prepare steps; credentials removed; dependency install scripts disabled (--ignore-scripts); never deploys or publishes. A generated lockfile becomes part of the change.

## Options

- **A: Authorize and add to the project's verification config** — consequences: Future runs touching these paths are verified the same way.
- **B: Authorize for this run only**
- **stop: Stop the run (work kept)**

## Recommendation

_none_

## Decision

**A: Authorize and add to the project's verification config**



## Consequences

Future runs touching these paths are verified the same way.
