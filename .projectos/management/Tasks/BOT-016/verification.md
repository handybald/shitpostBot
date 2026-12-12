---
task: BOT-016
run: RUN-0047
generated_at: 2026-12-05T12:46:40+00:00
---

# Verification Evidence — BOT-016

**Status:** Deterministic verification recorded below

## Acceptance criteria

- Fresh Python 3.12 virtual environment reports Python 3.12.x from python --version
- pip install -r requirements.txt and pip check exit 0 under Python 3.12
- python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12
- install.sh and .projectos/management/Knowledge/Testing.md specify Python 3.12+

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `/Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q` | 0 | 2026-12-04T00:16:02+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-04T00:16:02+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-05T12:17:20+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-05T12:17:21+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-05T12:17:37+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-05T12:17:37+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-05T12:17:37+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-05T12:17:39+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-05T12:17:39+00:00 |

## Agent-reported checks

- [ ] A fresh Python 3.12 venv reports Python 3.12.x — Not run. Both `/opt/homebrew/bin/python3.12 --version` and the venv creation command were denied: the session has no way to approve permission prompts. _(reported by implementation, not independently verified)_
- [ ] pip install -r requirements.txt and pip check exit 0 under 3.12 — Not run (shell denied, see above). _(reported by implementation, not independently verified)_
- [ ] pytest -q tests and compileall -q src exit 0 under 3.12 — Not run (shell denied, see above). _(reported by implementation, not independently verified)_
- [x] install.sh and Knowledge/Testing.md specify Python 3.12+ — Checked by reading the edited files. install.sh has the comment '# Check Python version (3.12+)', the version check sys.version_info >= (3, 12), the error message 'Python 3.12+ required', and creates the venv with "$PYTHON_BIN" -m venv venv. Testing.md states 'The project requires Python >= 3.12 (DEC-034)'. bash -n install.sh was not run. _(reported by implementation, not independently verified)_
- [x] AC1: Fresh Python 3.12 virtual environment reports Python 3.12.x from python --version — `.venv/bin/python --version` → Python 3.12.15. pyvenv.cfg shows it was created by /opt/homebrew/opt/python@3.12/bin/python3.12 in the isolated RUN-0047 worktree. Project OS's `python3.12 -m venv .venv` exited 0. _(reported by acceptance, not independently verified)_
- [x] AC2: pip install -r requirements.txt and pip check exit 0 under Python 3.12 — Project OS: `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` → exit 0. My run of `.venv/bin/python -m pip check` → 'No broken requirements found.', exit 0. requirements.txt is unchanged. _(reported by acceptance, not independently verified)_
- [x] AC3: python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12 — My run of `.venv/bin/python -m pytest -q -p no:cacheprovider tests` → 16 passed in 0.08s, exit 0. Project OS's `compileall -q src main.py` → exit 0, and my no-write compile() of every src/**/*.py file plus main.py also succeeded. _(reported by acceptance, not independently verified)_
- [x] AC4: install.sh and Knowledge/Testing.md specify Python 3.12+ — In install.sh, the diff adds the comment '# Check Python version (3.12+)', a sys.version_info >= (3, 12) check that calls print_error (which exits 1, install.sh:39-42), hints to install python@3.12/python3.12, and venv creation with $PYTHON_BIN. Testing.md's 'Python runtime baseline' section says 'The project requires Python >= 3.12 (DEC-034)'. `bash -n install.sh` exits 0. _(reported by acceptance, not independently verified)_
- [x] Scope: only install.sh and Testing.md changed; no out-of-scope dependency changes — `git status --short` lists only install.sh and .projectos/management/Knowledge/Testing.md as modified. _(reported by acceptance, not independently verified)_
- [x] Fresh Python 3.12 virtual environment reports Python 3.12.x — Project OS ran `python3.12 -m venv .venv` (exit 0). The worktree .venv/pyvenv.cfg shows version = 3.12.15, home = /opt/homebrew/opt/python@3.12/bin. _(reported by evaluation, not independently verified)_
- [x] pip install -r requirements.txt and pip check exit 0 under Python 3.12 — `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` exited 0, and `.venv/bin/python -m pip check` exited 0. requirements.txt was not changed. _(reported by evaluation, not independently verified)_
- [x] python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12 — `.venv/bin/python -m pytest -q` exited 0; pytest collects from tests/. `.venv/bin/python -m compileall -q src main.py` exited 0. _(reported by evaluation, not independently verified)_
- [x] install.sh and Knowledge/Testing.md specify Python 3.12+ — install.sh: comment '# Check Python version (3.12+)', a version check that exits with 'Python 3.12+ required', install hints for python@3.12/python3.12, and `"$PYTHON_BIN" -m venv venv`. `bash -n install.sh` exited 0. Testing.md: 'The project requires Python >= 3.12 (DEC-034)'. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-064: merge by tg:1685033650
