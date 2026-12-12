---
id: DEC-101
type: decision
status: accepted
project: shitpost-bot
task: BOT-022
run: RUN-0071
decided_at: '2026-12-09T22:04:52+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-101: How should BOT-022's typecheck criterion be satisfied, given that `npm --prefix renderer exec tsc -- --noEmit` can't select renderer/tsconfig.json from the repo root?

## Context

npm exec runs in the caller's directory, so tsc finds no tsconfig there. `npm --prefix renderer run typecheck` and `npm --prefix renderer exec tsc -- -p renderer/tsconfig.json --noEmit` both exit 0. Making the literal command pass would need a tsconfig at the repo root, which is outside the task's scope.

## Options

- **A: Amend the criterion to `npm --prefix renderer run typecheck`** — consequences: The criterion passes with existing evidence; no code change.; trade-offs: Changes the criterion text; same strictness.
- **B: Amend the criterion to `npm --prefix renderer exec tsc -- -p renderer/tsconfig.json --noEmit`** — consequences: Passes with existing evidence; keeps the exec form.; trade-offs: More verbose; same result.
- **C: Require a root-level tsconfig so the literal command works** — consequences: Another Developer iteration that touches the repo root.; trade-offs: Scope creep; could confuse Python tooling.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: Amend the criterion to `npm --prefix renderer run typecheck`**



## Consequences

The criterion passes with existing evidence; no code change.
