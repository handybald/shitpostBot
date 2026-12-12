# Reviews — BOT-005

## review_approved

<!-- RUN-0055 · acceptance · qa · 2026-12-05T13:08:49+00:00 -->

BOT-005 meets all acceptance criteria. The inline Approve button now approves a reel only while it is 'pending', using a single conditional UPDATE (`approve_if_pending`). Rejected, published and already-approved reels keep their status and approved_at, the orchestrator is not called, and the user gets a ⚠️ alert. The full suite passes: 109 passed, as I re-ran it.

### Findings

- [info] The /approve text command (TelegramBot.approve, src/controllers/telegram_bot.py:446) still calls update_status(reel_id, 'approved') with no status check, so `/approve <id>` can still bring back a rejected or published reel. The plan deliberately left this out of scope and the button path is fixed. I recommend a follow-up task that reuses approve_if_pending there. (`src/controllers/telegram_bot.py`)
- [info] orchestrator.schedule_reel_at (src/controllers/orchestrator.py:1167), used by /approve_at, also sets 'approved' with no status check. Same class of bug, out of scope for this task. (`src/controllers/orchestrator.py`)
- [info] If schedule_reel fails after approve_if_pending succeeds, the reel stays 'approved' with no ScheduledPost, and the button can't retry because it is no longer pending. This matches the old behaviour, where the 'Approved but scheduling failed' message existed before the change. The plan keeps the happy and failure paths unchanged. Recovery is through /approve_at or the orchestrator. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: Test: approving a reel with status 'rejected' or 'published' leaves its status unchanged and returns an error answer — tests/test_telegram_callback_auth.py::test_admin_approve_callback_rejects_non_pending_reel[rejected|published|approved] PASSED. In a fresh session it asserts that status and approved_at are unchanged, ScheduledPost count is 0, orchestrator.calls == [], one answer starting with '⚠️' that contains the status, and edits == []. Repository level: tests/test_reel_approval.py::test_approve_if_pending_returns_false_for_non_pending_statuses[rejected|published|approved] PASSED. Code: telegram_bot.py approve_reel returns after the ⚠️ answer when approve_if_pending is False.
- PASS: Test: approving a 'pending' reel sets it to 'approved' and calls orchestrator.schedule_reel — tests/test_telegram_callback_auth.py::test_admin_approve_callback_approves_reel PASSED. It asserts status == 'approved', approved_at is not None, orchestrator.calls == [reel.id], and that the answer starts with '✅'.
- PASS: Pending→approved is one atomic conditional update (double press or concurrent admins: only one succeeds), from plan AC4 — repositories.py approve_if_pending: query.filter(id==reel_id, status=='pending').update(...) and returns updated == 1. Tests that passed: test_approve_if_pending_succeeds_once_for_pending_reel (two separate sessions: first True, second False, approved_at unchanged) and test_admin_approve_callback_second_press_is_rejected (orchestrator called once, second answer is ⚠️ and contains 'approved').
- PASS: Missing reel id answers '❌ Reel not found' and calls nothing (plan AC2) — test_admin_approve_callback_missing_reel_returns_not_found PASSED (answer == '❌ Reel not found', calls == [], edits == []). test_approve_if_pending_returns_false_for_missing_reel PASSED.
- PASS: `python -m pytest -q` passes — I ran `.venv/bin/python -m pytest -q -p no:cacheprovider`: 109 passed, 194 warnings in 0.48s. Project OS's deterministic verification also shows pytest exit 0 and compileall exit 0.
- PASS: Existing tests (BOT-002 non-admin authorization) still pass; update_status is unchanged for other callers — test_non_admin_approve_callback_changes_nothing, test_non_admin_reject_callback_keeps_reel_and_schedule and test_non_admin_preview_callback_is_refused PASSED. The diff does not touch update_status.

## review_approved

<!-- RUN-0055 · evaluation · manager · 2026-12-05T13:09:12+00:00 -->

I'm approving BOT-005. The inline Approve button now checks that a reel exists, then approves it with one conditional UPDATE (`approve_if_pending`: WHERE id=:id AND status='pending'). If the reel is rejected, published or already approved, it keeps its status and approved_at. The orchestrator is not called, no ScheduledPost is created, and the user gets a ⚠️ alert naming the current status. A pending reel still gets approved and scheduled as before. Project OS verification passed (pytest exit 0). I re-ran the tests: the targeted files give 14 passed and the full suite gives 109 passed.

### Findings

- [info] approve_reel only answers ⚠️ and returns when the reel is not pending. It never reaches the orchestrator or the message edits. Behaviour for pending reels is unchanged. (`src/controllers/telegram_bot.py`)
- [info] The status-refresh fallback with nested try/except is a bit more defensive than needed. It's a style nit only and does no harm. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: Test: approving a reel with status 'rejected' or 'published' leaves its status unchanged and returns an error answer — tests/test_telegram_callback_auth.py::test_admin_approve_callback_rejects_non_pending_reel is parametrized over rejected, published and approved. For each, it asserts that status and approved_at are unchanged, there are 0 ScheduledPosts, orchestrator.calls == [], there is one answer that starts with '⚠️' and contains the status, and there are no edits. The repository side is covered by tests/test_reel_approval.py::test_approve_if_pending_returns_false_for_non_pending_statuses. Both pass (14 passed in the targeted run).
- PASS: Test: approving a 'pending' reel sets it to 'approved' and calls orchestrator.schedule_reel — test_admin_approve_callback_approves_reel asserts status == 'approved', approved_at is not None, orchestrator.calls == [reel.id] and the answer starts with '✅'. test_admin_approve_callback_second_press_is_rejected and test_approve_if_pending_succeeds_once_for_pending_reel show that a repeated press is rejected. All pass.
- PASS: `python -m pytest -q` passes — Project OS deterministic verification: `.venv/bin/python -m pytest -q` returned exit 0. My re-run of the full suite gave 109 passed.
