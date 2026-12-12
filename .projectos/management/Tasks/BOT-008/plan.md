# Plan — BOT-008

## Instructions for the developer (manager)

<!-- RUN-0073 · plan · manager · 2026-12-06T00:39:53+00:00 -->

## Acceptance criteria
1. `src/database/__init__.py` has module-level state: a cached engine, a cached sessionmaker and a `threading.Lock`. When `get_session()` is called with no argument, the first call runs `init_db()` (create_all plus Alembic migrations) and later calls do not run it again.
2. `get_session(engine)` with an explicit engine works as it does today: it returns a new session bound to that engine and does not call `init_db()` or touch the cache.
3. `main.py` `setup_database()` creates the shared engine through the new cached accessor, so `init_db()` runs once per process at startup and is not called again by the first `get_session()`.
4. A new test file `tests/unit/test_database_session.py` checks all of the following:
   (a) Two `get_session()` calls share the same bind: `s1.get_bind() is s2.get_bind()`.
   (b) A mocked `init_db` is called exactly once across repeated calls.
   (c) Concurrent first calls from several threads still call `init_db` exactly once.
   (d) Passing an explicit engine does not call `init_db`.
5. `python -m pytest -q` passes from the repository root.

## Context (verified)
- `src/database/__init__.py:36-41`: `get_session(engine=None)` calls `init_db()` whenever `engine is None`. Each call builds a new engine, attaches a WAL pragma listener, runs `Base.metadata.create_all` and `run_migrations` (Alembic), then builds a new `sessionmaker`.
- Production code calls `get_session()` with no argument in many places: `src/controllers/telegram_bot.py` (about 13 sites), `src/controllers/orchestrator.py` (about 15 sites), and `src/analytics/performance_analyzer.py:37`. `main.py:32-42` `setup_database()` already calls `init_db()` once at startup; `main.py:88` then calls `get_session()`.
- Tests never use the default path:
  - `tests/helpers.py:84`, `tests/test_telegram_callback_auth.py:58` and `tests/test_telegram_reject.py:63` monkeypatch `get_session` in the controller modules with the `make_session` fixture (`tests/conftest.py`).
  - `tests/test_migrations.py` and `tests/test_telegram_admin_auth.py:91` call `init_db(database_url=...)` directly.
  - Keep all of these working unchanged.

## Implementation (`src/database/__init__.py`)
1. Add `import threading`. Add these module globals:
   - `_engine = None`
   - `_SessionLocal = None`
   - `_engine_lock = threading.Lock()`
2. Leave `init_db(...)` and its signature unchanged. It must still return a new engine on every direct call, because tests depend on that.
3. Add `get_engine()`, which returns the shared engine. Use double-checked locking:
   - If `_engine` is not None, return it.
   - Otherwise, take `with _engine_lock:`, check again, call `init_db()` (default URL), and store both the engine and `sessionmaker(autocommit=False, autoflush=False, bind=engine)`.
   - Store the new engine in `_engine` only after `init_db()` succeeds. If it raises, leave the cache empty so a later call can retry.
   - Call `init_db` through the module-global name, not a captured reference, so `monkeypatch.setattr("src.database.init_db", mock)` works.
4. Rewrite `get_session(engine=None)`:
   - If an engine is passed, keep today's behaviour: create a new sessionmaker bound to it and return a session.
   - Otherwise, call `get_engine()` to make sure the cache is initialised, then return `_SessionLocal()`.
   - Update the docstring: the default path reuses one process-wide engine, and migrations run once.
5. Add `dispose_engine()`. Under the lock, it calls `_engine.dispose()` if an engine is set, then resets `_engine` and `_SessionLocal` to None. Tests use it to reset state, and shutdown code can use it too.
6. Add `get_engine` and `dispose_engine` to `__all__`.
7. Keep the existing style: plain functions, short docstrings, no new dependencies.

## Implementation (`main.py`)
- In `setup_database()`, replace `engine = init_db()` with `engine = get_engine()` and update the import (keep `init_db` imported only if it is still used).
- Change nothing else in `main.py`.
- Do not change `seed_database.py`, `validate_deployment.py` or `scripts/smoke_test_scheduler.py`. They are one-shot scripts, and their explicit `init_db()` plus `get_session()` pattern still works (at worst it runs migrations twice, idempotently).
- Do not change the controllers. Their `get_session()` calls pick up the cache automatically.

## Tests (new `tests/unit/test_database_session.py`)
- Add an autouse fixture that calls `src.database.dispose_engine()` before and after each test, so cached state never leaks between tests.
- Build the real engine for the mock from a temp-file SQLite database:
  - Create the file with `tempfile.mkstemp`, the same way `tests/conftest.py` does.
  - Create an engine for it with `create_engine(..., connect_args={"check_same_thread": False})` and run `Base.metadata.create_all`.
  - Then `monkeypatch.setattr("src.database.init_db", Mock(return_value=engine))`.
  - Do not let the test touch `./database/bot.db`.
- Write one test for each of 4(a), 4(b), 4(c) and 4(d) in the acceptance criteria:
  - 4(a) shared bind: call `get_session()` twice and assert `s1.get_bind() is s2.get_bind()`. Close both sessions.
  - 4(b) init once: assert `mock.call_count == 1`. Also assert `get_engine()` returns the same engine.
  - 4(c) thread safety: start about 8 threads, synchronised with a `threading.Barrier`, that each call `get_session()`. Give the mock a small `side_effect` delay so the threads race. Assert `call_count == 1` and that all sessions share one bind.
  - 4(d) explicit engine: `get_session(engine)` returns a session bound to `engine`, and the mock is not called.
- Clean up: dispose the engine and remove the temp file.

## Knowledge
In `.projectos/management/Knowledge/Architecture.md`, in the "Database" section, add one bullet: "`get_session()` with no argument reuses one process-wide engine/sessionmaker, created lazily and thread-safely by `get_engine()`, which runs `init_db()` (create_all + migrations) once per process. `main.py` `setup_database()` initialises it at startup. **Verified** (BOT-008)." Edit the file in place. Do not create new documents.

## Out of scope
- Changing the DB URL or location, the schema, migrations, or the database engine.
- Refactoring the controllers' session handling.
- Do not write Tasks, Decisions or Reports files.

## Verification evidence to report
- Output of `python -m pytest -q tests/unit/test_database_session.py` and of the full `python -m pytest -q`, both run with Python >= 3.12.
- If the sandbox cannot run them, say so explicitly. Do not claim they passed.

## Human follow-ups
- Optional: start the real bot (`python main.py`) once and confirm the logs show migrations running only at startup.
