---
type: knowledge
topic: testing
project: shitpost-bot
---

# Testing

## Verified facts

- Run the canonical command `python -m pytest -q` from the repository root.
  `pytest.ini` sets `testpaths = tests` and `asyncio_mode = strict`.
- Python 3.9.6 is verified by the passing suite (BOT-001 verification).
- Install dependencies with `pip install -r requirements.txt`; test dependencies
  are pytest, pytest-asyncio and pytest-cov (`requirements.txt:35-37`).
- Tests need no network or credentials: external services use fakes/mocks
  (`tests/conftest.py:8-10`), the autouse fixture blocks requests.get/post/request
  (`tests/conftest.py:119-130`), and SQLite uses temporary files
  (`tests/conftest.py:30-38`).

## Documented, not verified

- README.md:38 specifies Python 3.8+; compatibility beyond Python 3.9.6
  has not been verified for BOT-001.
