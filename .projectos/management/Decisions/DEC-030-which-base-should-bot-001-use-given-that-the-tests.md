---
id: DEC-030
type: decision
status: accepted
project: shitpost-bot
task: BOT-001
run: RUN-0025
decided_at: '2026-12-01T23:54:25+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-030: Which base should BOT-001 use, given that the tests exist only on the unmerged feature/issue-2-reliable-scheduler branch?

## Context

The BOT-001 branch was cut from main (0cb9e0d), which has no tests/. The 47 passing tests are on feature/issue-2-reliable-scheduler (e161be2, one commit ahead of main, not merged). The acceptance criterion requires `python -m pytest -q` to exit 0.

## Options

- **A: Merge feature/issue-2-reliable-scheduler into main first (or recreate the BOT-001 branch from e161be2), then implement** — consequences: The acceptance criteria can be met as written. Project OS or a human has to merge or re-cut the branch before the Developer step.; trade-offs: Depends on the scheduler branch being reviewed and approved; it is the clean path.
- **B: Implement on main now (pytest.ini + Testing.md) and accept exit 5 until the scheduler branch merges** — consequences: The config lands independently. The acceptance criterion "exits 0" is deferred, and Project OS verification would fail on main.; trade-offs: No dependency on the other branch, but the change can't be verified now.
- **C: Stop the run [stop]** — consequences: No change.; trade-offs: None.
- **stop: Stop the run**

## Recommendation

A: recreate the BOT-001 branch from feature/issue-2-reliable-scheduler, or merge that branch to main first. That is the only way the acceptance criteria can be verified.

## Decision

**A: Merge feature/issue-2-reliable-scheduler into main first (or recreate the BOT-001 branch from e161be2), then implement**



## Consequences

The acceptance criteria can be met as written. Project OS or a human has to merge or re-cut the branch before the Developer step.
