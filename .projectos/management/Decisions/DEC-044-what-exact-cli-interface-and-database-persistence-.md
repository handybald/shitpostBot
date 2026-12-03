---
id: DEC-044
type: decision
status: accepted
project: shitpost-bot
task: BOT-028
run: null
decided_at: '2026-12-02T22:23:29+00:00'
decided_by: local:ratatosk
supersedes: null
superseded_by: null
---

# DEC-044: What exact CLI interface and database persistence behavior should --render-local provide?

## Context

The owner request names --render-local (from BOT-013, originally --render-local N --theme X) while BOT-014/plan.md specifies render-batch plans/*.json with a resumable manifest. It is also unsettled whether --render-local should be filesystem-only or persist GeneratedReel rows in SQLite.

Blocks: BOT-028

## Options

- **A: Support both modes under --render-local (e.g., --render-local --count N [--theme X] and --render-local --plans plans/*.json --manifest ...) and keep --render-local filesystem-only (no SQLite writes)**
- **B: Support both modes under --render-local and persist GeneratedReel rows in SQLite with status='pending' for later Telegram review**
- **other: Other: give your answer with --note**

## Recommendation

_none_

## Decision

**A: Support both modes under --render-local (e.g., --render-local --count N [--theme X] and --render-local --plans plans/*.json --manifest ...) and keep --render-local filesystem-only (no SQLite writes)**



## Consequences

_not stated_
