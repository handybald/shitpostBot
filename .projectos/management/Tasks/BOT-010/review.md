# Reviews — BOT-010

## review_approved

<!-- RUN-0074 · acceptance · qa · 2026-12-06T00:46:33+00:00 -->

BOT-010 passes QA. No legacy `query(Model).get(id)` calls remain in src or tests, and the full suite passes (342 tests) with LegacyAPIWarning treated as an error. All 21 changes are one-for-one swaps that keep the existing None handling.

### Findings

- [info] The 204 test warnings left are all out of scope: DeprecationWarning from datetime.utcnow() and PytestDeprecationWarning. None is a LegacyAPIWarning. The task's '66 warnings' baseline predates newer tests, so the total count cannot be compared directly.

### Acceptance criteria

- PASS: `grep -rn "query(.*).get(" src` returns nothing — The command exits 1 with empty output. Multi-line `query(` chains in src/database/repositories.py and src/analytics/performance_analyzer.py were checked by hand; none ends in .get().
- PASS: `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning` passes — .venv/bin/python -m pytest -q -p no:cacheprovider -W error::sqlalchemy.exc.LegacyAPIWarning → '342 passed, 204 warnings in 1.60s', exit 0
- PASS: (plan) `grep -rn "query(.*).get(" tests` returns nothing — grep exits 1 with empty output
- PASS: (plan) Same pass count as plain pytest — The plain run gives '342 passed, 204 warnings'; 0 LegacyAPIWarning entries appear in the warning output
- PASS: (plan) No behaviour change: signatures, return values and None handling are unchanged — The diff changes only the lookup expression on 21 lines (git diff --stat 21+/21-). The None guards stay as they were, e.g. repositories.py:307 `if not post: return "missing"`. Session.get returns None for a missing primary key, as Query.get did.

## review_approved

<!-- RUN-0074 · evaluation · manager · 2026-12-06T00:47:09+00:00 -->

BOT-010 is approved. All 16 legacy `query(Model).get(id)` calls in src (15 in repositories.py, 1 in orchestrator.py) and the 5 in tests are now `session.get(Model, id)`. Each is a one-for-one swap that keeps the existing None handling. The grep finds no matches in src or tests. I re-ran the suite with `-W error::sqlalchemy.exc.LegacyAPIWarning` and got 342 passed, the same count as the plain run. The Project OS verification also passed.

### Findings

- [info] The 204 remaining warnings are DeprecationWarning (datetime.utcnow, out of scope) and one PytestDeprecationWarning; no LegacyAPIWarning is left. Clearing them is follow-up work under the existing datetime.utcnow idea.

### Acceptance criteria

- PASS: `grep -rn "query(.*).get(" src` returns nothing — I ran `grep -rn "query(.*).get(" src tests` in the worktree: no output, exit 1.
- PASS: `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning` passes — `.venv/bin/python -m pytest -q -p no:cacheprovider -W error::sqlalchemy.exc.LegacyAPIWarning` gave '342 passed, 204 warnings'. The plain run also gave 342 passed. Its output contains 0 lines matching LegacyAPIWarning. Project OS's `pytest -q` also exited 0.
- PASS: (Plan) No behaviour change: only the lookup call is replaced — The diff shows 21 one-line swaps that keep the same variable names and the same `if post:` / `if not post` guards, with no other edits.
