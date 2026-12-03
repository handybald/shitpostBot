---
schema_version: 1
id: BOT-016
title: Upgrade project Python runtime baseline to Python 3.12 (DEC-034)
project: shitpost-bot
type: chore
status: backlog
priority: high
risk: medium
assigned_role: developer
dependencies:
- BOT-015
created_at: '2026-12-02T22:19:42Z'
updated_at: '2026-12-02T22:19:42Z'
branch: null
run_id: null
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Move the project runtime baseline from Python 3.9.6 to Python 3.12 before Issue #1 feature work so modern dependencies (including Pydantic v2 and google-genai) install cleanly and stay supported.

# Context

DEC-034 accepted Option A (upgrade to Python 3.12 in E0-3). BOT-001/task.md records that the local .venv currently runs Python 3.9.6, and install.sh still documents 3.8+. BOT-001 (pytest.ini + Testing.md) is already done on branch chore/BOT-001-add-pytest-configuration-so-python-m and should be integrated alongside feature/issue-2-reliable-scheduler.

Category: tech_debt (confirmed)

Evidence:
- .projectos/management/Decisions/DEC-034-which-python-version-should-the-project-run-on-bef.md:14-38 — Option A accepted: upgrade to Python 3.12 in E0-3
- install.sh:72-74 — comment and check still assume Python 3.8+
- requirements.txt:1-45 — dependency manifest to verify on Python 3.12
- .projectos/management/Tasks/BOT-001/task.md:30 — records local .venv runs Python 3.9.6

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Update minimum Python version checks/messages in install.sh (3.8+ -> 3.12+) and record Python >=3.12 in .projectos/management/Knowledge/Testing.md; resolve only Python 3.12 wheel or runtime incompatibilities in requirements.txt if any arise when installing in a fresh Python 3.12 .venv.

# Out of Scope

Unrelated dependency upgrades, adding E2/E4 dependencies (pydantic, google-genai, keyring), or full README overhaul (tracked in BOT-009).

# Requirements

# Acceptance Criteria

- [ ] Fresh Python 3.12 virtual environment reports Python 3.12.x from python --version
- [ ] pip install -r requirements.txt and pip check exit 0 under Python 3.12
- [ ] python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12
- [ ] install.sh and .projectos/management/Knowledge/Testing.md specify Python 3.12+

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

_Not started._

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
