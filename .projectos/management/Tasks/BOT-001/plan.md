# Plan — BOT-001

## Instructions for the developer (manager)

<!-- RUN-0025 · plan · manager · 2026-12-01T23:47:34+00:00 -->

BLOCKED ON DECISION. Do not implement until the base branch is resolved.

What I found:
- The task branch chore/BOT-001-add-pytest-configuration-so-python-m is at 0cb9e0d, which is the same commit as main. `git ls-files` shows no tests/ directory, no conftest.py and no pytest config.
- The tests from the task context (tests/__init__.py, conftest.py, helpers.py, test_datetime_helpers.py, test_end_to_end_scheduling.py, test_instagram_service.py, test_migrations.py, test_orchestrator_publish.py, test_repositories_scheduling.py) exist only on feature/issue-2-reliable-scheduler at e161be2. That branch is one commit ahead of main and is not merged. The main checkout at /Users/ratatosk/workspace/Repos/shitpostBot currently has it checked out, which is where the 47-passed run came from.
- On main, README.md documents `pytest tests/ -v --cov=src` and `tests/unit/...`. The `python -m pytest -q` line in README (line 84) exists only on the scheduler branch.
- .projectos/ is untracked in the main checkout (`git status`: `?? .projectos/`), so the worktree has no .projectos/management/Knowledge/Testing.md. The Developer would have to create it at that path, using the snapshot version as the starting content.
- Installed in the main checkout's .venv: pytest 8.4.2, pytest-asyncio 1.2.0, pytest-cov 7.1.0. The tests use `@pytest.mark.asyncio`, so strict mode works.

Implementation once the decision is made (option A, a branch that includes e161be2):

Acceptance criteria
1. A new file pytest.ini at the repo root contains:
   [pytest]
   testpaths = tests
   asyncio_mode = strict
   Nothing else: no addopts, no filterwarnings (fixing warnings is out of scope).
2. `python -m pytest -q` from the repo root collects only tests/ and exits 0. Report the pass count in verification; 47 is expected.
3. .projectos/management/Knowledge/Testing.md (keep the existing frontmatter type/topic/project) records:
   - the command `python -m pytest -q`, run from the repo root
   - the Python version: 3.9.6 is verified in the .venv; the README says "Python 3.8+", so label that one as documented, not verified
   - the dependencies, which come from requirements.txt (pytest, pytest-asyncio)
   - that tests need no network or credentials. Evidence: the tests/conftest.py autouse fixture blocks requests.get/post/request, and tests use temporary file-backed SQLite.
   Keep the file short and mark verified facts versus inferences.
4. No other files change. README, CI and tests stay out of scope.

Verification evidence to return: the pytest output summary line, and `git status --short` showing only pytest.ini and Testing.md.

## Instructions for the developer (manager)

<!-- RUN-0025 · plan · manager · 2026-12-01T23:59:11+00:00 -->

Base check (verified by the manager): this worktree is at e161be2 and includes tests/ (conftest.py, helpers.py, and 6 test_*.py modules). The repo root has no pytest.ini, pyproject.toml, setup.cfg or tox.ini. There are no test_*.py, *_test.py or conftest.py files outside tests/. requirements.txt pins pytest>=7.4.3, pytest-asyncio>=0.21.1 and pytest-cov>=4.1.0. README.md line 38 says "Python 3.8+" and line 84 says `python -m pytest -q`. The worktree has no .projectos/management/Knowledge/ directory and no .venv.

## Acceptance criteria
1. A new file `pytest.ini` exists at the repo root with exactly this content:
   ```
   [pytest]
   testpaths = tests
   asyncio_mode = strict
   ```
   Add nothing else: no addopts and no filterwarnings, because fixing warnings is out of scope. `asyncio_mode = strict` is the pytest-asyncio default. The tests use explicit `@pytest.mark.asyncio`, so setting it only pins the existing behaviour.
2. `python -m pytest -q`, run from the repo root, collects only tests under tests/ and exits 0. The expected result is 47 passed, with warnings allowed.
3. `.projectos/management/Knowledge/Testing.md` exists. Create it at that path, including the directories. Start from this frontmatter, which matches the current snapshot:
   ```
   ---
   type: knowledge
   topic: testing
   project: shitpost-bot
   ---
   ```
   Then add a short `# Testing` body that states:
   - The canonical command is `python -m pytest -q`, run from the repo root. pytest.ini sets testpaths=tests.
   - Python: 3.9.6 is verified, because the suite passes there (BOT-001 evidence). "Python 3.8+" is what README documents and has not been verified.
   - Test dependencies come from requirements.txt (pytest, pytest-asyncio, pytest-cov) and are installed with `pip install -r requirements.txt`.
   - Tests need no network and no credentials. Evidence: the autouse fixture in tests/conftest.py blocks requests.get/post/request, and the tests use temporary file-backed SQLite. Read tests/conftest.py and cite the actual line numbers you find.
   - Mark verified facts and inferences separately. Keep the file under about 25 lines.
4. No other files change. README.md, CI, the tests and the source code all stay untouched.

## Steps
1. Create pytest.ini as shown above.
2. Read tests/conftest.py to confirm the network-blocking fixture and the SQLite setup, then create Knowledge/Testing.md.
3. Run `python -m pytest -q` from the repo root. Use any interpreter that has the requirements.txt deps installed. The worktree has no .venv. If the sandbox cannot install the deps, say so instead of claiming a pass. Also run `python -m pytest -q --collect-only` (or check the header and summary) to confirm that only tests/ is collected.
4. Run `git status --short`.

## Verification evidence to return
- The pytest summary line and exit code.
- Evidence that collection comes only from tests/ (for example, the rootdir/configfile header line `configfile: pytest.ini`, `testpaths: tests`).
- `git status --short` showing only pytest.ini and .projectos/management/Knowledge/Testing.md. .projectos/ may show up as untracked, which is fine.

Do not commit. Do not write task records.
