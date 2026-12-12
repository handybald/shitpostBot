# Reviews — BOT-008

## review_approved

<!-- RUN-0073 · acceptance · qa · 2026-12-06T00:43:21+00:00 -->

BOT-008 meets both acceptance criteria. Calling get_session() with no argument now reuses one cached engine and sessionmaker. The cache is created lazily behind a double-checked lock, and init_db (create_all + migrations) runs once per process. A mock-based test proves both the shared bind and the single init_db call. I ran the new tests (5 passed) and the full suite (347 passed).

### Findings

- [low] get_session() calls get_engine() and then reads the module global _SessionLocal without holding the lock (src/database/__init__.py:73-74). If dispose_engine() runs at the same time in another thread, _SessionLocal can become None and get_session() raises TypeError. Today dispose_engine() is called only by tests, so this is low risk. Fix: have get_engine return the sessionmaker as well, or read both under the lock. (`src/database/__init__.py`)
- [info] The one-shot scripts seed_database.py, validate_deployment.py and scripts/smoke_test_scheduler.py still call init_db() and then get_session(), so migrations run twice in those scripts. The migrations are idempotent, and the plan left these scripts unchanged on purpose. (`seed_database.py`)
- [info] No automated test exercises the real init_db() through get_engine() against the default ./database/bot.db. The tests mock it on purpose; the manual test steps cover it. (`tests/unit/test_database_session.py`)

### Acceptance criteria

- PASS: Test: repeated get_session() calls share the same bind engine and init_db/migrations run only once (verified with a mock) — test_repeated_get_session_calls_share_same_bind asserts s1.get_bind() is s2.get_bind() is temp_engine. test_init_db_runs_only_once_across_repeated_calls asserts the mock init_db has call_count == 1 after 3 get_session() calls and one get_engine() call. test_concurrent_first_calls_initialize_once uses 8 threads behind a barrier and asserts call_count == 1 with every bind being the same engine (tests/unit/test_database_session.py:39-105). Run result: 5 passed.
- PASS: `python -m pytest -q` passes — .venv/bin/python -m pytest -q -p no:cacheprovider → 347 passed, 298 warnings in 1.75s (run by QA). Project OS also reports exit 0.
- PASS: Scope: cache the engine/sessionmaker at module level, lazily and thread-safely; run init_db once at startup — src/database/__init__.py:14-16 adds the module globals and the lock, and :43-57 adds get_engine() with double-checked locking. main.py:36 setup_database() calls get_engine().
- PASS: get_session(engine) with an explicit engine keeps its current behaviour and leaves the cache alone — src/database/__init__.py:69-71. test_explicit_engine_does_not_call_init_db_or_populate_cache asserts the mock is not called and that _engine and _SessionLocal stay None.
- PASS: Out of scope respected (no DB location/schema/engine change) — The diff leaves DATABASE_URL, init_db and the models unchanged. No new dependencies.

## review_approved

<!-- RUN-0073 · evaluation · manager · 2026-12-06T00:43:39+00:00 -->

BOT-008 is approved. When get_session() is called with no argument, it now reuses one cached engine and sessionmaker. get_engine() creates them lazily behind a double-checked lock, so init_db (create_all + migrations) runs once per process. main.py setup_database() sets up that cache at startup. New mock-based tests show that repeated calls share one bind, that init_db runs once (including when several threads make the first call at the same time), and that the explicit-engine path is unchanged. The Project OS verification run passed: pytest -q and compileall both exited 0.

### Findings

- [info] get_session() reads _SessionLocal after get_engine() returns, without holding the lock. If dispose_engine() runs at the same moment on another thread, the call can fail. This only matters at shutdown or in tests, so the risk is negligible. (`src/database/__init__.py`)

### Acceptance criteria

- PASS: Test: repeated get_session() calls share the same bind engine and init_db/migrations run only once (verified with a mock) — tests/unit/test_database_session.py contains these tests: test_repeated_get_session_calls_share_same_bind (asserts s1.get_bind() is s2.get_bind() is temp_engine), test_init_db_runs_only_once_across_repeated_calls (Mock init_db, call_count == 1 after 3 get_session() calls plus get_engine()), test_concurrent_first_calls_initialize_once (8 threads synchronised by a barrier, call_count == 1, all binds identical), test_explicit_engine_does_not_call_init_db_or_populate_cache, and test_failed_init_db_leaves_cache_empty_for_retry. All of them monkeypatch src.database.init_db, which get_engine() looks up by its module-global name.
- PASS: `python -m pytest -q` passes — Project OS ran `.venv/bin/python -m pytest -q` and it exited 0; `compileall -q src main.py` also exited 0. The acceptance step reported 347 passed.
