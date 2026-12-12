# Reviews — BOT-016

## blocked

<!-- RUN-0047 · acceptance · qa · 2026-12-04T00:16:52+00:00 -->

The install.sh and Knowledge/Testing.md changes meet AC4 and the plan. AC1–AC3 (fresh 3.12 venv, pip install, pip check, pytest and compileall under 3.12) have never been run by anyone. The developer's shell was denied. Project OS ran its pytest check with the 3.9.6 .venv, which is not 3.12. My session is read-only and has no network approval, so I could not create a venv or install anything either. A human or Project OS must run the 3.12 verification before this can be approved.

### Findings

- [medium] AC1–AC3 have no 3.12 evidence. Neither the developer nor Project OS ran a fresh 3.12 venv, pip install, pip check, pytest or compileall. The only pytest run used .venv with Python 3.9.6.
- [low] The configured deterministic check uses /Users/ratatosk/workspace/Repos/shitpostBot/.venv, which is Python 3.9.6. It will keep passing against the old runtime and cannot catch 3.12 regressions until it is recreated with python3.12.
- [low] When an existing venv/ is older than 3.12, install.sh only warns and then continues to activate it and pip install into the old interpreter. This matches the plan's 'warn, do not delete', but it is easy to miss. Consider stopping with print_error instead. (`install.sh`)
- [info] Testing.md correctly says 3.12 verification is pending. Update it with the observed version and pytest result once steps 1–6 are run. (`.projectos/management/Knowledge/Testing.md`)
- [info] README.md:26 still says the minimum is Python 3.9 (out of scope, BOT-009). (`README.md`)

### Acceptance criteria

- FAIL: Fresh Python 3.12 virtual environment reports Python 3.12.x from python --version — No fresh venv was created by the developer, Project OS or QA (QA is read-only). /opt/homebrew/bin/python3.12 --version → Python 3.12.15 shows the interpreter exists, but no venv was made from it. The configured .venv reports Python 3.9.6.
- FAIL: pip install -r requirements.txt and pip check exit 0 under Python 3.12 — Not run (needs network and a write-capable environment). No evidence exists.
- FAIL: python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12 — Not run under 3.12. Proxy only: ast.parse with python3.12 -I -B over 26 files in src/ and tests/ → 0 syntax errors. Project OS pytest exit 0 was under 3.9.6, so it does not count.
- PASS: install.sh and Knowledge/Testing.md specify Python 3.12+ — install.sh:62 'Please install Python 3.12 or newer', install.sh:82 '# Check Python version (3.12+)', install.sh:85-88 checks sys.version_info >= (3,12) and calls print_error, which exits 1 (install.sh:38-41), install.sh:110 runs "$PYTHON_BIN" -m venv venv. bash -n install.sh → exit 0. Testing.md 'The project requires Python >= 3.12 (DEC-034)'.
- PASS: Scope: only install.sh and Testing.md changed (requirements.txt only if needed) — git status / git diff --stat: only .projectos/management/Knowledge/Testing.md and install.sh are modified.

## review_approved

<!-- RUN-0047 · acceptance · qa · 2026-12-05T12:18:21+00:00 -->

All four acceptance criteria are met. In the fresh worktree .venv (built by Homebrew python3.12, reports Python 3.12.15), pip check, pytest (16 passed) and a no-write compile of src/ and main.py all exit 0. Project OS's runs of pip install, compileall and bash -n also exit 0. install.sh and Knowledge/Testing.md both state 3.12+, and install.sh enforces it. There are only low/info findings: the Testing.md verification note is now out of date, and README.md still says 3.9+ (BOT-009).

### Findings

- [low] Testing.md closes by saying the fresh 3.12 install and test pass have 'not yet been verified'. They now have been (Python 3.12.15, pip check OK, 16 tests passed). The note is stale and should record the observed results. (`.projectos/management/Knowledge/Testing.md`)
- [low] When an existing venv/ is older than 3.12, install.sh only warns and then goes on to pip install into that venv, so the install still finishes on an unsupported interpreter. This matches the plan (warn, don't delete). Stopping with print_error would be stricter. (`install.sh`)
- [info] README.md:26 still says Python 3.9+ is the minimum. That is out of scope here and tracked in BOT-009. (`README.md`)
- [info] pytest-asyncio prints a PytestDeprecationWarning because asyncio_default_fixture_loop_scope is not set. BOT-001's pytest.ini integration can set it.

### Acceptance criteria

- PASS: AC1: Fresh Python 3.12 virtual environment reports Python 3.12.x from python --version — `.venv/bin/python --version` → Python 3.12.15. pyvenv.cfg shows it was created by /opt/homebrew/opt/python@3.12/bin/python3.12 in the isolated RUN-0047 worktree. Project OS's `python3.12 -m venv .venv` exited 0.
- PASS: AC2: pip install -r requirements.txt and pip check exit 0 under Python 3.12 — Project OS: `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` → exit 0. My run of `.venv/bin/python -m pip check` → 'No broken requirements found.', exit 0. requirements.txt is unchanged.
- PASS: AC3: python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12 — My run of `.venv/bin/python -m pytest -q -p no:cacheprovider tests` → 16 passed in 0.08s, exit 0. Project OS's `compileall -q src main.py` → exit 0, and my no-write compile() of every src/**/*.py file plus main.py also succeeded.
- PASS: AC4: install.sh and Knowledge/Testing.md specify Python 3.12+ — In install.sh, the diff adds the comment '# Check Python version (3.12+)', a sys.version_info >= (3, 12) check that calls print_error (which exits 1, install.sh:39-42), hints to install python@3.12/python3.12, and venv creation with $PYTHON_BIN. Testing.md's 'Python runtime baseline' section says 'The project requires Python >= 3.12 (DEC-034)'. `bash -n install.sh` exits 0.
- PASS: Scope: only install.sh and Testing.md changed; no out-of-scope dependency changes — `git status --short` lists only install.sh and .projectos/management/Knowledge/Testing.md as modified.

## review_approved

<!-- RUN-0047 · evaluation · manager · 2026-12-05T12:18:52+00:00 -->

Approved. All four acceptance criteria are met. Project OS's own checks all exit 0: a fresh python3.12 venv, `pip install --only-binary=:all: -r requirements.txt`, `pip check`, `pytest -q`, `compileall -q src main.py` and `bash -n install.sh`. The worktree `.venv/pyvenv.cfg` shows version 3.12.15, built with Homebrew python3.12. `install.sh` now picks a 3.12+ interpreter, refuses older ones, and builds the venv with the interpreter it picked. Knowledge/Testing.md records the Python >= 3.12 baseline. requirements.txt was not changed and did not need to be. Two small doc issues remain and do not block approval: the Testing.md note saying this is not yet verified is now out of date, and Testing.md uses `.venv` where install.sh uses `venv/`.

### Findings

- [low] Testing.md says the 3.12 install and test pass are 'not yet verified'. Project OS has since verified them (Python 3.12.15; pip check, pytest and compileall all exit 0), so the note is out of date. (`.projectos/management/Knowledge/Testing.md`)
- [low] Venv name mismatch: Testing.md documents .venv, but install.sh creates venv/. (`install.sh`)
- [info] README.md:26 still says the minimum is Python 3.9+. This is tracked in BOT-009. (`README.md`)
- [info] The main checkout's .venv is still Python 3.9.6, and a human needs to recreate it with python3.12.

### Acceptance criteria

- PASS: Fresh Python 3.12 virtual environment reports Python 3.12.x — Project OS ran `python3.12 -m venv .venv` (exit 0). The worktree .venv/pyvenv.cfg shows version = 3.12.15, home = /opt/homebrew/opt/python@3.12/bin.
- PASS: pip install -r requirements.txt and pip check exit 0 under Python 3.12 — `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` exited 0, and `.venv/bin/python -m pip check` exited 0. requirements.txt was not changed.
- PASS: python -m pytest -q tests and python -m compileall -q src exit 0 under Python 3.12 — `.venv/bin/python -m pytest -q` exited 0; pytest collects from tests/. `.venv/bin/python -m compileall -q src main.py` exited 0.
- PASS: install.sh and Knowledge/Testing.md specify Python 3.12+ — install.sh: comment '# Check Python version (3.12+)', a version check that exits with 'Python 3.12+ required', install hints for python@3.12/python3.12, and `"$PYTHON_BIN" -m venv venv`. `bash -n install.sh` exited 0. Testing.md: 'The project requires Python >= 3.12 (DEC-034)'.
