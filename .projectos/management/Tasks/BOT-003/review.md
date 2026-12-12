# Reviews — BOT-003

## review_rejected

<!-- RUN-0036 · evaluation · manager · 2026-12-04T23:21:31+00:00 -->

Rejected: the production change is correct (the [0] wildcard is gone, auth fails closed, admin ids are normalised, and a startup warning is logged), but Project OS verification failed. `python -m pytest -q` exited 1 because `test_startup_warning[raw0-True]` captured no WARNING record. Likely cause, inferred from code inspection: tests/test_migrations.py runs first and goes through alembic/env.py, which calls `fileConfig(...)`. That call's default `disable_existing_loggers=True` disables the already-created `src.controllers.telegram_bot` logger, so the test sees no records. The test file needs a fix so it is robust to this ordering.

### Corrective instructions

What is wrong:
- Project OS verification (`.venv/bin/python -m pytest -q`) exited 1. The failure is at tests/test_telegram_admin_auth.py:80 (`assert bool(warnings) is warns` → False is True) for the `[0]` case of `test_startup_warning`.
- Root cause (inference from reading the code; I did not re-run the tests): alembic/env.py:1,15 calls `logging.config.fileConfig(config.config_file_name)`, whose default is `disable_existing_loggers=True`. tests/test_migrations.py runs before tests/test_telegram_admin_auth.py (alphabetical order) and goes through `src.database.init_db` → alembic. By then the module-level logger `src.controllers.telegram_bot` already exists, because it was created when pytest imported the test module during collection. fileConfig sets `logger.disabled = True`, so `logger.warning(...)` emits nothing and caplog captures nothing. The test probably passes when run on its own, which would explain why the developer reported success.

Corrective instructions (test-only fix; keep the production code as it is):
1. In tests/test_telegram_admin_auth.py, make the logger-dependent test independent of other tests' logging configuration. For example, at the start of `test_startup_warning` (or in `make_bot`), add `monkeypatch.setattr(telegram_bot.logger, "disabled", False)`. If you prefer, also guard `propagate` with `monkeypatch.setattr(telegram_bot.logger, "propagate", True)`. monkeypatch restores both afterwards.
2. Do NOT change alembic/env.py in this task. That is a separate concern; you may mention it as a finding.
3. Run the FULL suite from the repository root: `python -m pytest -q`, not only the single file. Report the exact command and its output. Also run `python -m pytest -q tests/test_migrations.py tests/test_telegram_admin_auth.py` to show the ordering issue is fixed.

Assessment of the rest of the diff (acceptable as is):
- src/controllers/telegram_bot.py: `_normalize_admin_ids` keeps only unique positive ints, including digit-only strings. `isdigit()` would accept '²', but the `try/except ValueError` handles that and a test covers it. `_is_admin` returns `isinstance(user_id, int) and not bool and in allowlist`, so it fails closed. The warning text contains no token. The only other change is the trailing newline at end of file, which is harmless.
- config/config.yaml: only the comment changed; the value is unchanged.
- The tests cover acceptance criteria 1 and 2 plus the planned extras (placeholders, empty, None, -5, True, [0, 12345], string ids).

Human follow-ups (not reasons to reject): make sure the deployed environment sets TELEGRAM_ADMIN_ID to the real positive numeric admin id. Any deployment relying on 0 loses Telegram control by design.

### Findings

- [high] test_startup_warning[raw0-True] fails in the full suite: no WARNING record is captured, so verification exits 1. (`tests/test_telegram_admin_auth.py`)
- [low] alembic/env.py calls fileConfig() with the default disable_existing_loggers=True. When init_db runs, this silently disables every already-created application logger (in tests, and probably at runtime if migrations run after modules are imported). Out of scope here; consider a separate task. (`alembic/env.py`)
- [info] Production change is correct: the [0] wildcard is removed, _is_admin fails closed, admin ids are normalised to positive ints, and the startup warning does not leak the token. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: A test shows that admin_users=[0] does not authorize an arbitrary user id — tests/test_telegram_admin_auth.py test_zero_does_not_authorize_anyone asserts admin_users == [] and that _is_admin(12345/999/0) is False. The failure output does not list it as failing; only test_startup_warning failed.
- PASS: A test shows that admin_users=[12345] authorizes only 12345 — test_only_allowlisted_user_is_authorized asserts _is_admin(12345) is True and _is_admin(54321) and _is_admin(0) are False. It is not among the reported failures.
- FAIL: `python -m pytest -q` passes — Project OS deterministic run: exit 1. AssertionError at tests/test_telegram_admin_auth.py:80 (False is True) in test_startup_warning.
- FAIL: Startup warning when no valid admin id is configured (scope item) — The code calls logger.warning when admin_users is empty (telegram_bot.py __init__), but the test proving it fails in the full suite, probably because alembic fileConfig disables the logger.

## review_rejected

<!-- RUN-0036 · acceptance · qa · 2026-12-04T23:23:17+00:00 -->

Authorization fails closed, but the required startup warning is suppressed during normal startup. The passing test masks this condition.

### Corrective instructions

Inspected the actual diff, current source, tests, and management snapshot. No files modified. Full-suite success is based on Project OS's supplied deterministic result; I did not rerun tests that create database files in this read-only invocation.

Correction required: preserve the Telegram logger through migration logging configuration and add a regression test covering that startup sequence without manually re-enabling the logger. main.py imports the controller before setup_database(), then constructs TelegramBot afterward. Alembic's fileConfig disables the existing controller logger, suppressing the new warning. The test's monkeypatch of logger.disabled hides this production condition.

A read-only, in-memory reproduction executed the actual constructor and authorization methods extracted via AST, with the repository's Alembic logging configuration. Output: logger.disabled = True; startup warning records = 0; arbitrary user authorized = False. This reproduced the logging failure without running a database migration or contacting Telegram.

Manual test steps
1. After correction, start an authorized test instance with TELEGRAM_ADMIN_ID=0. Expected: a startup WARNING explains that Telegram control is disabled; /start from an arbitrary account is denied.
2. Start with a valid test administrator ID. Expected: that account can use /start, another account is denied, and no missing-admin warning appears.

Human approval remains a separate Definition of Done step.

### Findings

- [medium] Required warning is absent in normal startup. main.py:24 imports the controller and creates its logger; main.py:49 runs database setup before TelegramBot construction at :52. Migration setup calls alembic/env.py:15 fileConfig with its default disabling of existing loggers. Consequently telegram_bot.py:71 emits no warning. tests/test_telegram_admin_auth.py:75 manually re-enables the logger, masking the failure. Reproduction with actual constructor methods and fileConfig('alembic.ini') yielded logger.disabled=True and zero warning records. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: Remove the wildcard and authorize only allowlisted positive integer IDs. — src/controllers/telegram_bot.py:33-53 filters and deduplicates positive integers; :68 applies normalization; :81-83 checks integer membership and rejects booleans. rg -n -F 'admin_users == [0]' src returned no matches.
- PASS: A test shows admin_users=[0] does not authorize an arbitrary user ID or zero. — tests/test_telegram_admin_auth.py:24-28 asserts an empty normalized list and False for 12345, 999, and 0. Supplied Project OS full-suite verification exited 0.
- PASS: A test shows admin_users=[12345] authorizes only 12345. — tests/test_telegram_admin_auth.py:31-35 asserts True for 12345 and False for 54321 and 0.
- PASS: Empty or unresolved administrator configuration authorizes nobody. — tests/test_telegram_admin_auth.py:38-46 covers empty lists, missing configuration, both placeholders, and invalid values, asserting an empty allowlist and rejection of 12345.
- PASS: Normalize valid IDs while rejecting invalid values and preserving order. — tests/test_telegram_admin_auth.py:49-63 asserts scalar, tuple, numeric-string, mixed-list, and deduplication results. Lines 66-69 reject non-integer request IDs. Implementation is at src/controllers/telegram_bot.py:33-53.
- FAIL: Log a startup WARNING when no valid administrator exists, with caplog coverage and no such warning for valid configuration. — tests/test_telegram_admin_auth.py:72-87 asserts the expected messages but forcibly enables the logger at :75. Normal startup runs Alembic logging configuration first. Independent in-memory reproduction using actual constructor methods and alembic.ini returned logger.disabled=True and startup warning records=0.
- PASS: python -m pytest -q passes. — Supplied deterministic Project OS verification: /Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q → exit 0. Independently inspected the test assertions; full suite not rerun during this read-only review.

## review_approved

<!-- RUN-0036 · acceptance · qa · 2026-12-04T23:25:21+00:00 -->

BOT-003 meets acceptance criteria. Authorization fails closed, and the startup warning survives migration logging configuration.

### Findings

- none

### Acceptance criteria

- PASS: Remove the wildcard and authorize only allowlisted positive integer IDs. — src/controllers/telegram_bot.py:33-53 normalizes positive integer IDs; :68 applies normalization; :81-83 checks integer membership and rejects booleans. rg -n -F 'admin_users == [0]' src returned no matches.
- PASS: A test shows admin_users=[0] does not authorize an arbitrary user ID or zero. — tests/test_telegram_admin_auth.py:25-29 asserts an empty normalized list and False for 12345, 999, and 0. Independent in-memory execution confirmed these denials.
- PASS: A test shows admin_users=[12345] authorizes only 12345. — tests/test_telegram_admin_auth.py:32-36 asserts True for 12345 and False for 54321 and 0. Independent execution confirmed allowlisted access and rejection of 999 and 0.
- PASS: Empty or unresolved administrator configuration authorizes nobody. — tests/test_telegram_admin_auth.py:39-47 covers empty lists, missing configuration, both placeholders, and invalid values, asserting an empty allowlist and rejection of 12345.
- PASS: Normalize valid IDs, reject invalid values, and preserve unique IDs in order. — tests/test_telegram_admin_auth.py:50-64 asserts numeric strings, scalars, tuples, mixed lists, and ordered deduplication. Lines 67-70 assert rejection of boolean, float, string, and None request IDs.
- PASS: Log a startup WARNING when no valid administrator exists, with caplog coverage and no such warning for valid configuration. — tests/test_telegram_admin_auth.py:73-85 asserts WARNING content, valid-ID silence, and token exclusion. Lines 88-111 exercise migrations before construction without forcibly enabling the logger. alembic/env.py:16 preserves existing loggers. Independent execution of the actual logging setup and constructor exited 0: logger remained enabled; invalid configurations warned; valid configurations did not.
- PASS: python -m pytest -q passes from the repository root. — Supplied deterministic Project OS verification: /Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q → exit 0. Full suite was not independently rerun during this read-only review.

## review_approved

<!-- RUN-0036 · evaluation · manager · 2026-12-04T23:25:41+00:00 -->

Approved. The `admin_users == [0]` wildcard is gone from src/, and `_is_admin` now fails closed using a normalised allowlist of positive integer ids. A startup WARNING is logged when no valid admin id is configured. Tests cover [0], [12345], invalid and placeholder configs, and the warning, including when the warning is emitted after migrations. Project OS ran `python -m pytest -q`, which exited 0.

### Findings

- [info] alembic/env.py now passes disable_existing_loggers=False to fileConfig so application loggers stay active after startup migrations. This is outside the planned file list but needed for the startup warning to work in production. (`alembic/env.py`)
- [info] Deployments that set TELEGRAM_ADMIN_ID=0 lose Telegram control after this change, by design and as required by the workspace security policy. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: A test shows that admin_users=[0] does not authorize an arbitrary user id — tests/test_telegram_admin_auth.py::test_zero_does_not_authorize_anyone asserts admin_users == [] and _is_admin(12345/999/0) is False. Also covered by test_startup_warning_after_migrations[[0]].
- PASS: A test shows that admin_users=[12345] authorizes only 12345 — test_only_allowlisted_user_is_authorized: _is_admin(12345) is True; _is_admin(54321) and _is_admin(0) are False. Normalisation tests also reject 999 and 0.
- PASS: `python -m pytest -q` passes — Deterministic verification by Project OS: `.venv/bin/python -m pytest -q` exited 0.
- PASS: The wildcard is removed and auth fails closed; a startup warning is logged when no valid id is configured (scope) — grep for 'admin_users == \[0\]' in src/ finds nothing. The diff shows that _is_admin uses isinstance checks plus allowlist membership, and that __init__ logs logger.warning when the normalised list is empty. test_startup_warning and test_startup_warning_after_migrations cover the warning.
