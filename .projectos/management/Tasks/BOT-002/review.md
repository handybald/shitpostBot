# Reviews — BOT-002

## review_approved

<!-- RUN-0035 · acceptance · qa · 2026-12-05T12:23:17+00:00 -->

BOT-002 meets the acceptance criteria. All three callbacks authorize before acting, and the regression tests assert the required behavior.

### Findings

- none

### Acceptance criteria

- PASS: Task AC1: A new non-admin test proves reel status and schedule rows remain unchanged and an unauthorized answer is sent. — tests/test_telegram_callback_auth.py:63-93 asserts pending status with zero schedules for approve, approved status with one retained schedule for reject, and Unauthorized answers. Fresh sessions read persisted state.
- PASS: Task AC2: A new test proves an admin callback still approves the reel. — test_admin_approve_callback_approves_reel, tests/test_telegram_callback_auth.py:109-120, asserts persisted approved status, exactly one scheduling call with reel.id, and a success answer.
- PASS: Task AC3: python -m pytest -q passes. — Supplied Project OS deterministic verification reports `.venv/bin/python -m pytest -q` exited 0; not independently rerun during this read-only review.
- PASS: Plan AC1: All three callbacks check authorization before parsing data or accessing the database. — src/controllers/telegram_bot.py:668-669, 677-678, and 730-731 contain guards as the first executable statements; all parsing and session access follows them.
- PASS: Plan AC2: Non-admin callbacks answer through query.answer and perform no message access, database writes, scheduling, or edits. — src/controllers/telegram_bot.py:67-78 uses effective_user and callback_query, answers Unauthorized at line 74, and returns False at line 77. All three callers immediately return on denial. Tests set update.message=None at tests/test_telegram_callback_auth.py:40.
- PASS: Plan AC3: Non-admin approve retains pending status, does not schedule, and answers Unauthorized. — test_non_admin_approve_callback_changes_nothing explicitly asserts all three outcomes at tests/test_telegram_callback_auth.py:72-75.
- PASS: Plan AC4: Non-admin reject retains approved status and the existing schedule and answers Unauthorized. — test_non_admin_reject_callback_keeps_reel_and_schedule creates a schedule at line 82 and asserts approved status, schedule count 1, and Unauthorized at lines 89-92. tests/conftest.py:82 establishes the initial approved status.
- PASS: Plan AC5: Non-admin preview answers Unauthorized and sends or edits nothing. — test_non_admin_preview_callback_is_refused asserts Unauthorized, no edits, and no orchestrator calls at tests/test_telegram_callback_auth.py:103-105. The guard at telegram_bot.py:730-731 returns before any preview operations.
- PASS: Plan AC6: Admin approve sets approved status and schedules exactly once. — tests/test_telegram_callback_auth.py:118-119 asserts approved status and orchestrator.calls == [reel.id].
- PASS: Plan AC7: Existing tests remain unchanged and the full suite passes. — Actual git diff contains only the controller guard additions and the new test file; existing tests are unchanged. Project OS reports full pytest exit 0.
- PASS: Plan AC8 and scope constraints: Command handlers, admin semantics, and command authorization remain unchanged. — Actual controller diff adds only the callback helper and three guards. _is_admin and _check_admin remain unchanged at src/controllers/telegram_bot.py:52-65, including the [0] wildcard; handler registrations remain unchanged at lines 1357-1359.

## review_approved

<!-- RUN-0035 · evaluation · manager · 2026-12-05T12:23:38+00:00 -->

BOT-002 is approved. I checked the actual code: button_approve, button_reject and button_preview now call _check_admin_callback before anything else. That is before the callback data is parsed, before any get_session() call and before any edit or orchestrator call. A non-admin gets query.answer("❌ Unauthorized. Admin access required.", show_alert=True), and the check never touches update.message. There are four new tests, covering non-admin approve, reject and preview plus admin approve, and they assert the required state. Project OS ran the verification and every step exited 0 (`python -m pytest -q` and compileall included). The diff only touches telegram_bot.py (one helper and three guards) and the new test file.

### Findings

- [info] While admin_users == [0], _is_admin still allows every user, so callbacks are open to everyone until an admin is configured. This was out of scope here; BOT-003 covers it. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: A new test shows a callback from a non-admin user_id does not change GeneratedReel.status or ScheduledPost rows and answers with an unauthorized message — Two tests cover this. test_non_admin_approve_callback_changes_nothing checks that status stays 'pending', the ScheduledPost count is 0, orchestrator.calls is empty, 'Unauthorized' is in answers[0], and there are no edits. test_non_admin_reject_callback_keeps_reel_and_schedule checks that status stays 'approved', the ScheduledPost count stays 1, and 'Unauthorized' is in answers[0]. State is re-read through a fresh make_session(). Both pass under pytest (exit 0).
- PASS: A new test shows an admin callback still approves the reel — test_admin_approve_callback_approves_reel checks that status becomes 'approved', orchestrator.calls == [reel.id], and answers[0] starts with '✅'. It passes under pytest (exit 0).
- PASS: `python -m pytest -q` passes — Project OS ran `.venv/bin/python -m pytest -q` and it exited 0. pip check, bash -n install.sh and compileall also exited 0.
- PASS: Scope: guard is added to all callbacks only, and command handlers and _check_admin/_is_admin are unchanged — The diff only adds _check_admin_callback and three guard lines. The CallbackQueryHandler registrations at lines 1357-1359 are approve_, reject_ and preview_, and all three are guarded.
