---
schema_version: 1
id: BOT-001
title: Add pytest configuration so `python -m pytest -q` is the canonical verification
  command
project: shitpost-bot
type: chore
status: done
priority: high
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-01T23:15:22Z'
updated_at: '2026-12-05T12:53:48Z'
branch: chore/BOT-001-add-pytest-configuration-so-python-m
run_id: RUN-0049
milestone: null
integration: merged
revisions:
- n: 1
  run: RUN-0049
  of: RUN-0025
  feedback: 'Bring this branch up to date with main: main changed .projectos/management/Knowledge/Testing.md
    (BOT-016, Python 3.12 baseline). Re-apply this task''s change on top of main''s
    current Testing.md: keep main''s text and add this task''s pytest section, and
    keep pytest.ini (testpaths = tests, asyncio_mode = strict). No other changes.'
  by: local:ratatosk
  at: '2026-12-05T12:21:42+00:00'
providers: {}
path_grants: []
---

# Objective

Make the project verifiable by Project OS with one stable test command. Tests exist and pass, but there is no pytest config and onboarding found no test command.

# Context

I ran `.venv/bin/python -m pytest -q -p no:cacheprovider`: 47 passed, 66 warnings in 1.07s (Python 3.9.6). There is no pytest.ini, pyproject.toml, setup.cfg or tox.ini. The README documents `python -m pytest -q`. tests/conftest.py inserts the repo root into sys.path and blocks real network calls.

Category: improvement (confirmed)

Evidence:
- pytest run: 47 passed, 66 warnings
- repo root: no pytest.ini, pyproject.toml, setup.cfg or tox.ini
- README.md (Testing the Scheduler section): `python -m pytest -q`
- tests/conftest.py:118-129: autouse fixture blocks requests.get/post/request

_Source: `pos backlog` proposal shitpost-bot-20261201T231213Z.json._

# Scope

Add a minimal pytest.ini (or a [tool.pytest.ini_options] section) with testpaths=tests. Record the command in .projectos/management/Knowledge/Testing.md.

# Out of Scope

CI workflows, lint configuration, fixing warnings, new tests.

# Requirements

# Acceptance Criteria

- [ ] `python -m pytest -q` run from the repo root collects only tests/ and exits 0
- [ ] Knowledge/Testing.md names the test command, the required Python version and states that tests need no network or credentials

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0049` (revision) — **completed** at 2026-12-05T12:47:03+00:00.

- implementation (codex): success — Preserved BOT-016’s Python 3.12 testing documentation and appended the canonical pytest section.
- Branch: `chore/BOT-001-add-pytest-configuration-so-python-m`
- Agent calls: 1; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
