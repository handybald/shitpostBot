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
