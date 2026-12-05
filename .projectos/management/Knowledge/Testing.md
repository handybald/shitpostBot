---
type: knowledge
topic: testing
project: shitpost-bot
---

# Testing

> Distinguish **verified facts** (with evidence) from inferences.

## Python runtime baseline

- The project requires Python >= 3.12 ([DEC-034](../Decisions/DEC-034-which-python-version-should-the-project-run-on-bef.md)). `install.sh` picks `python3.12`, then `python3.13`, then `python3`, and exits with an error if the interpreter it finds is older than 3.12. **Verified** (`install.sh`, BOT-016)
- On macOS the system `python3` (`/usr/bin/python3`) is 3.9 and is not supported. Use the Homebrew `python3.12` (`brew install python@3.12`).
- An existing local `.venv` built with 3.9 must be recreated:
  `rm -rf .venv && python3.12 -m venv .venv`

## Setup and checks

```
.venv/bin/python --version                      # expect Python 3.12.x
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q tests             # tests: tests/test_config_loader.py
.venv/bin/python -m compileall -q src           # syntax check
```

Verification status: the BOT-016 developer run (2026-12-04) could not execute these commands in its sandbox, so a fresh 3.12 install and test pass have **not yet been verified**. Record the observed Python patch version and pytest result here once they have been run.

## Canonical pytest command (BOT-001)

- Run `python -m pytest -q` from the repository root with the Python >= 3.12
  environment activated (see the runtime baseline above).
- **Verified configuration:** `pytest.ini` sets `testpaths = tests` and
  `asyncio_mode = strict`.
- Install dependencies with `pip install -r requirements.txt`; test dependencies
  are pytest, pytest-asyncio and pytest-cov (`requirements.txt:35-37`).
- **Verified fixtures:** tests need no network or credentials: external services
  use fakes/mocks (`tests/conftest.py:8-10`), the autouse fixture blocks
  requests.get/post/request (`tests/conftest.py:119-130`), and SQLite uses
  temporary files (`tests/conftest.py:30-38`).
