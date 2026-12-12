# Plan — BOT-016

## Instructions for the developer (manager)

<!-- RUN-0047 · plan · manager · 2026-12-04T00:15:20+00:00 -->

## Acceptance criteria
1. A fresh venv created with `/opt/homebrew/bin/python3.12 -m venv <tmpdir>` (OUTSIDE the repository, e.g. `$TMPDIR/bot016-venv`) reports `Python 3.12.x` from `<venv>/bin/python --version`.
2. `<venv>/bin/python -m pip install -r requirements.txt` exits 0 and `<venv>/bin/python -m pip check` exits 0.
3. From the repo root: `<venv>/bin/python -m pytest -q tests` exits 0 and `<venv>/bin/python -m compileall -q src` exits 0.
4. `install.sh` requires Python >= 3.12 (fails with a clear message otherwise), states 3.12+ in its comments/messages, and creates the venv with the selected 3.12+ interpreter. `bash -n install.sh` exits 0.
5. `.projectos/management/Knowledge/Testing.md` states the Python >= 3.12 baseline and how to create/check the venv and run tests.
6. No other files changed except `requirements.txt` IF (and only if) a package fails to install/import on 3.12 — each such change justified with the error output.

## Context (verified)
- `install.sh:72-74`: comment "Check Python version (3.8+)" then only prints `PYTHON_VERSION`; no enforcement. It uses bare `python3` throughout (line 61 check, line 70 message, line 91 `python3 -m venv venv`). Install hint at line 65 is `brew install python3`.
- On this Mac `python3` on PATH is `/usr/bin/python3` = 3.9.6; `/opt/homebrew/bin/python3.12` exists. So install.sh must prefer a `python3.12` binary, not just check `python3`.
- No pyproject/setup.cfg/.python-version/CI workflows exist. `tests/` contains `test_config_loader.py`; no pytest.ini on this branch (BOT-001's pytest.ini lives on another branch — do not add it here).
- `Knowledge/Testing.md` is currently an empty stub.
- `README.md:26` says "Python 3.9 or newer is required; Python 3.12 is the recommended target." README overhaul is BOT-009 — do NOT edit README; just report it as a finding.

## Implementation
### install.sh
- Replace the Python detection block (lines ~59-74) with interpreter selection: set `PYTHON_BIN` to the first of `python3.12`, `python3.13`, `python3` found via `command -v` (do not include anything newer unless you want; keeping python3 fallback is required). If none found, print the existing error with updated hints: `macOS: brew install python@3.12`, `Ubuntu/Debian: sudo apt-get install python3.12 python3.12-venv`, `Fedora: sudo dnf install python3.12`.
- Enforce the minimum: `"$PYTHON_BIN" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'`; on failure `print_error "Python 3.12+ required (found $PYTHON_VERSION at $PYTHON_BIN)"` plus install hints, `exit 1`.
- Update the comment to `# Check Python version (3.12+)` and print `Python found: $("$PYTHON_BIN" --version)`.
- Use `"$PYTHON_BIN" -m venv venv` for venv creation (line ~91). If an existing `venv/` is found, additionally check `venv/bin/python`'s version and print_warning (do not delete) when it is < 3.12, telling the user to remove `venv/` and rerun. Keep everything else (helpers print_step/print_error/etc., later steps) unchanged; follow the script's existing style.
- Run `bash -n install.sh`. Do NOT execute install.sh end to end (it creates venv/ in the repo and runs pip).

### .projectos/management/Knowledge/Testing.md
Edit in place (keep frontmatter). Replace the stub line with short verified content:
- Runtime baseline: Python >= 3.12 (DEC-034); local `.venv` must be recreated with `python3.12 -m venv .venv` (macOS system `python3` is 3.9 and is not supported).
- Install: `.venv/bin/python -m pip install -r requirements.txt` then `.venv/bin/python -m pip check`.
- Tests: `.venv/bin/python -m pytest -q tests`; syntax check: `.venv/bin/python -m compileall -q src`.
- Record what you actually verified (Python patch version, test count passed, date) — only facts you observed.

### requirements.txt
Change only if installation/import fails on 3.12. If something fails, prefer the minimal lower-bound bump needed for a 3.12 wheel and report the exact error. Do not add pydantic, google-genai, keyring or upgrade anything else.

## Verification procedure (shell + network needed)
Create the venv outside the repo (never inside the worktree, never touch `/Users/ratatosk/workspace/Repos/shitpostBot/.venv`):
```
V=$(mktemp -d)/venv
/opt/homebrew/bin/python3.12 -m venv "$V"
"$V/bin/python" --version
"$V/bin/python" -m pip install -r requirements.txt
"$V/bin/python" -m pip check
"$V/bin/python" -m pytest -q tests
"$V/bin/python" -m compileall -q src
bash -n install.sh
```
Delete any `__pycache__`/`.pytest_cache` artefacts created in the repo before finishing (they are untracked; confirm `git status` shows only intended files). Put each command's exit code and key output lines (version string, pip check message, pytest summary line) in the result's `verification` items. If the sandbox has no network and pip install fails for that reason, say so explicitly with the error — do not mark those criteria passed.

## Human follow-ups (not Developer criteria)
- Project OS's configured check uses `/Users/ratatosk/workspace/Repos/shitpostBot/.venv` which is Python 3.9.6. A human must recreate it: `rm -rf .venv && /opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`, then rerun `python -m pytest -q`.
- README.md:26 still states 3.9+ minimum — update in BOT-009.
- Integrating BOT-001's pytest.ini/Testing.md branch will touch Testing.md too; expect a small merge conflict.
