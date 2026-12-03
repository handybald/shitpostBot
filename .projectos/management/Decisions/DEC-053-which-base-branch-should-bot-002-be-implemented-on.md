---
id: DEC-053
type: adr
status: accepted
project: shitpost-bot
task: BOT-002
run: RUN-0035
decided_at: '2026-12-03T00:04:41+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-053: Which base branch should BOT-002 be implemented on?

## Context

The task's evidence line numbers (653-716, 1338-1340) and the criterion that `python -m pytest -q` passes match chore/BOT-001-add-pytest-configuration-so-python-m (8635b0b = main + e161be2 scheduler + pytest.ini; it has tests/ and conftest fixtures). The current branch was cut from main, which has no tests/ and an older telegram_bot.py. DEC-030 resolved the same situation for BOT-001 by re-cutting onto the scheduler work.

## Options

- **A: Re-cut this run from chore/BOT-001-add-pytest-configuration-so-python-m (`pos resume RUN-0035 --from plan --base chore/BOT-001-add-pytest-configuration-so-python-m`)** — consequences: The plan in `details` applies as written. Tests use the existing fixtures, and all acceptance criteria are verifiable.; trade-offs: BOT-002 then depends on the BOT-001 and scheduler branches being merged first, or being merged together with it.
- **B: Implement on main as-is** — consequences: The developer would also have to add pytest.ini, a conftest.py and DB fixtures. This duplicates BOT-001's work and conflicts with the scheduler branch's telegram_bot.py on merge.; trade-offs: No dependency on unmerged branches, but more duplicated work and later merge conflicts.
- **C: Stop the run [stop]** — consequences: No change. The callbacks remain unauthenticated.; trade-offs: None.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: Re-cut this run from chore/BOT-001-add-pytest-configuration-so-python-m (`pos resume RUN-0035 --from plan --base chore/BOT-001-add-pytest-configuration-so-python-m`)**



## Consequences

The plan in `details` applies as written. Tests use the existing fixtures, and all acceptance criteria are verifiable.
