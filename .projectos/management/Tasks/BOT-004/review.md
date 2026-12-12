# Reviews — BOT-004

## review_approved

<!-- RUN-0054 · acceptance · qa · 2026-12-05T13:03:18+00:00 -->

BOT-004 meets all three acceptance criteria. When a reel is rejected, a pending or retry_wait ScheduledPost is now set to 'cancelled' with an atomic conditional UPDATE instead of being deleted. Reject is refused when the post is publishing or published, and both rows stay unchanged. Both the button handler and the /reject command use the same shared logic. I ran the tests myself: 21 of 21 new tests pass and the full suite passes (120 tests). One medium follow-up: because the cancelled row is now kept and reel_id is unique, re-approving a rejected reel can no longer schedule it.

### Findings

- [medium] Keeping the 'cancelled' ScheduledPost row (reel_id is unique) means a rejected reel can't be scheduled again: schedule_reel and schedule_reel_at return 'already scheduled' for any existing row, and approve_reel has already set the reel to 'approved' by then, leaving it approved with a dead cancelled post. Before this change reject deleted the row, so re-approval worked. Suggest a follow-up task: revive or replace cancelled rows when scheduling, or block re-approving rejected reels. (`src/controllers/orchestrator.py`)
- [low] The success text still says 'rejected and deleted' / 'Deleted from queue', but the row is now kept as cancelled. UI text was out of scope; noted only. (`src/controllers/telegram_bot.py`)
- [low] When a reel has no ScheduledPost, reel_repo.update_status(reel_id, 'rejected') runs with no status condition, so a /post_now publish happening at the same moment could be overwritten. The window is very small and the risk existed before this change. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: Test: rejecting a reel whose ScheduledPost is pending leaves the row with status 'cancelled' instead of deleting it — tests/test_telegram_reject.py::test_button_reject_pending_cancels_instead_of_deleting checks the row is not None, status=='cancelled', next_attempt_at is None and reel.status=='rejected'. test_command_reject_cancels_pending_and_retry_wait[pending] checks the same through /reject. Implementation: ScheduledPostRepository.cancel does a conditional UPDATE limited to status IN ('pending','retry_wait'); _reject_reel in telegram_bot.py:~497 calls it. Passed in my test run.
- PASS: Test: rejecting while the post is 'publishing' or 'published' does not change the row and the user gets a refusal message — test_button_reject_publishing_refuses_without_modifying_rows and test_button_reject_published_refuses_without_modifying_rows[published|approved] check that ScheduledPost and reel status are unchanged, the exact refusal alert is sent with show_alert=True, and edits==[]. test_command_reject_refuses_publishing_and_published (3 cases) checks the exact reply text. test_button_reject_race_with_claim_refuses covers the claim race. Passed.
- PASS: `python -m pytest -q` passes — I ran `.venv/bin/python -m pytest -q -p no:cacheprovider` → '120 passed, 257 warnings in 0.56s'. The Project OS deterministic run also exited 0.
- PASS: Scope: only pending/retry_wait are cancelled; failed/cancelled rows are kept and not overwritten — test_cancel_returns_false_for_non_cancellable_statuses (4 statuses) and test_button_reject_terminal_failed_or_cancelled_preserves_row (2 statuses) pass. The code comment at telegram_bot.py:~523 documents this.
- PASS: Out of scope respected (no video/Instagram deletion, no UI redesign) — The diff only touches _reject_reel/reject/button_reject, the new cancel() repo method and the new test file. It adds no file or Instagram API calls, and the existing success copy is left as it was.

## review_approved

<!-- RUN-0054 · evaluation · manager · 2026-12-05T13:04:21+00:00 -->

BOT-004 approved. The diff cleanly replaces hard-deletion in both button_reject and /reject with an atomic conditional cancel for pending/retry_wait ScheduledPost rows, refuses publishing/published posts without modifying DB rows or editing the Telegram preview, and adds thorough regression tests; all deterministic verification commands passed (exit 0).

### Findings

- [medium] Retaining cancelled ScheduledPost rows interacts with the UNIQUE constraint on ScheduledPost.reel_id (src/database/models.py:129): re-approving a rejected reel sets GeneratedReel.status='approved' (src/controllers/telegram_bot.py:446), then orchestrator.schedule_reel (src/controllers/orchestrator.py:769-771) returns 'already scheduled' for the existing cancelled row. Out of scope for BOT-004; track as a follow-up task to decide whether to block re-approval or re-activate cancelled rows. (`src/controllers/orchestrator.py`)
- [low] Success copy in reject (line 558) and button_reject (lines 763, 768, 774) still says 'rejected and deleted' / 'Deleted from queue' even though the ScheduledPost row is now retained as 'cancelled'. UI copy redesign was explicitly out of scope for BOT-004. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: Test: rejecting a reel whose ScheduledPost is pending leaves the row with status 'cancelled' instead of deleting it — Verified in diff: ScheduledPostRepository.cancel() (src/database/repositories.py:234-250) executes an atomic conditional UPDATE for status IN ('pending', 'retry_wait') setting status='cancelled' and next_attempt_at=None. TelegramBot._reject_reel() (src/controllers/telegram_bot.py:480-532) invokes it for both button_reject and /reject. Covered by tests/test_telegram_reject.py::TestScheduledPostCancel::test_cancel_pending_sets_cancelled_and_excludes_from_scheduler, test_button_reject_pending_cancels_instead_of_deleting, and test_command_reject_cancels_pending_and_retry_wait[pending] (plus retry_wait equivalents). Deterministic pytest exited 0.
- PASS: Test: rejecting while the post is 'publishing' or 'published' does not change the row and the user gets a refusal message — Verified in diff: TelegramBot._reject_reel() (src/controllers/telegram_bot.py:503-529) returns ('refused', ...) for ScheduledPost.status in ('publishing', 'published'), after a lost race with claim(), and when reel.status == 'published' with no ScheduledPost, without updating either table; button_reject answers with show_alert=True and skips message edits (lines 759-761), and /reject replies with the refusal text (lines 553-555). Covered by test_button_reject_publishing_refuses_without_modifying_rows, test_button_reject_published_refuses_without_modifying_rows[published|approved], test_button_reject_no_scheduled_post_refuses_published_reel, test_button_reject_race_with_claim_refuses, and test_command_reject_refuses_publishing_and_published. Deterministic pytest exited 0.
- PASS: `python -m pytest -q` passes — Deterministic verification run by Project OS passed: `.venv/bin/python -m pytest -q` -> exit 0, alongside `.venv/bin/python -m compileall -q src main.py` -> exit 0, `.venv/bin/python -m pip check` -> exit 0, and `bash -n install.sh` -> exit 0. Acceptance QA also recorded 120 passed (including all 21 new tests in tests/test_telegram_reject.py).
