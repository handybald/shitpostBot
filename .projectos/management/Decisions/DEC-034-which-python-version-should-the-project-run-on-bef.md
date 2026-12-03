---
id: DEC-034
type: decision
status: accepted
project: shitpost-bot
task: BOT-014
run: RUN-0027
decided_at: '2026-12-02T00:09:54+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-034: Which Python version should the project run on before feature work (E0-3)?

## Context

The .venv runs Python 3.9.6, which is end-of-life (inference). Pydantic v2 supports 3.9. mflux is invoked as a separate executable, so its own Python requirement does not bind the project.

## Options

- **A: Upgrade to Python 3.12 in E0-3** — consequences: Recreate the venv, re-run the 47 tests, update install.sh and the runbook.; trade-offs: Small effort now, and future dependency pins stay possible.
- **B: Stay on 3.9** — consequences: E0-3 is dropped.; trade-offs: No change now; the risk of dependency incompatibility grows later.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: Upgrade to Python 3.12 in E0-3**



## Consequences

Recreate the venv, re-run the 47 tests, update install.sh and the runbook.
