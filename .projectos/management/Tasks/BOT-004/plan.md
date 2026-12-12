# Plan — BOT-004

## Instructions for the developer (manager)

<!-- RUN-0054 · plan · manager · 2026-12-05T12:58:17+00:00 -->

## Acceptance criteria

- [ ] Rejecting a reel (via `button_reject` or `/reject`) whose `ScheduledPost` has status `'pending'` transitions the `ScheduledPost` row to `'cancelled'` (with `next_attempt_at = None`) instead of deleting it, and marks `GeneratedReel.status = 'rejected'`.
- [ ] Rejecting a reel whose `ScheduledPost` has status `'retry_wait'` transitions the `ScheduledPost` row to `'cancelled'` (with `next_attempt_at = None`) instead of deleting it, and marks `GeneratedReel.status = 'rejected'`.
- [ ] Rejecting a reel while its `ScheduledPost` has status `'publishing'` or `'published'` (including when `GeneratedReel.status == 'published'`) refuses with a clear message, leaves both `ScheduledPost` and `GeneratedReel` unchanged, and does not edit the Telegram preview message to a rejected state.
- [ ] Rejecting a reel whose `ScheduledPost` is already in a terminal `'failed'` or `'cancelled'` state does not delete the row and does not overwrite its `ScheduledPost.status`, while still marking `GeneratedReel.status = 'rejected'`.
- [ ] Rejecting a reel with no `ScheduledPost` still marks a non-published reel `'rejected'`, and refuses if `GeneratedReel.status == 'published'`.
- [ ] `ScheduledPostRepository.cancel()` uses an atomic conditional `UPDATE` (`WHERE id = :id AND status IN ('pending', 'retry_wait')`) so a reject racing with `claim()`/`force_claim_now()` cannot cancel an in-flight publish.
- [ ] Automated tests covering all scenarios above are added in `tests/test_telegram_reject.py` and `python -m pytest -q` passes.

## Context & Verified Code Locations

- `src/database/models.py:115-149` defines `ScheduledPost` with the 6-state machine: `pending`, `publishing`, `retry_wait`, `published`, `failed`, `cancelled`.
- `src/database/repositories.py:202-233` shows the existing conditional-UPDATE pattern (`claim`, `force_claim_now`) using `sqlalchemy.update` (already imported at line 6). All scheduler queries (`get_due_posts`, `get_claimable`, `force_claim_now`, `get_upcoming`, `get_overdue_count`, `reset_for_manual_retry`) already exclude `'cancelled'`.
- `src/controllers/telegram_bot.py:701-752` (`button_reject`) and `src/controllers/telegram_bot.py:480-527` (`reject`) both duplicate the bug: they gate on `if reel.status == "approved":` and call `sched_repo.session.delete(scheduled)` with no `ScheduledPost.status` check.
- Note that `src/controllers/orchestrator.py:950-951` sets `reel.status = "published"` alongside `sched_repo.mark_published(...)`. Because `button_reject` and `reject` currently check `if reel.status == "approved":`, they would skip the `ScheduledPost` check entirely for a published reel and overwrite `reel.status` to `"rejected"`. Query `sched_repo.get_by_reel_id(reel_id)` unconditionally instead.

## Implementation Instructions

### 1. `src/database/repositories.py` — Add `ScheduledPostRepository.cancel`

Add a `cancel(self, post_id: int) -> bool` method to `ScheduledPostRepository` (alongside `claim` / `force_claim_now`):

- Execute a conditional SQLAlchemy Core `update(ScheduledPost)` matching `ScheduledPost.id == post_id` and `ScheduledPost.status.in_(["pending", "retry_wait"])`, setting `status="cancelled"` and `next_attempt_at=None`.
- Commit the session and return `result.rowcount == 1`.
- Do not delete the row or clear historical fields (`scheduled_time`, `retry_count`, `error_message`, `last_attempt_at`, `created_at`).

### 2. `src/controllers/telegram_bot.py` — Cancel instead of delete, refuse when publishing/published

Add a small private helper method on `TelegramBot`, e.g. `_reject_reel(self, session, reel_id: int) -> tuple[str, str]` (or a small status/message tuple distinguishing `"not_found"`, `"refused"`, and `"rejected"`), and use it from both `button_reject` (lines 701-752) and `reject` (lines 480-527):

1. Fetch `reel = reel_repo.get_by_id(reel_id)`. If missing, return not-found.
2. Fetch `scheduled = sched_repo.get_by_reel_id(reel_id)` unconditionally (do not gate on `reel.status == "approved"`).
3. If `scheduled` exists:
   - If `scheduled.status in ("pending", "retry_wait")`:
     - Call `sched_repo.cancel(scheduled.id)`.
     - If `True`: log that the scheduled post was cancelled (e.g., `logger.info(f"Scheduled post #{scheduled.id} for reel #{reel_id} cancelled during reject")`).
     - If `False` (concurrent state change, e.g. worker claimed it): call `session.refresh(scheduled)`. If `scheduled.status in ("publishing", "published")`, refuse without modifying `GeneratedReel`.
   - Else if `scheduled.status in ("publishing", "published")`:
     - Refuse without modifying `ScheduledPost` or `GeneratedReel`.
   - Else (`"failed"` or `"cancelled"`):
     - Leave `ScheduledPost` untouched (neither delete nor change status).
4. Else if `reel.status == "published"`:
   - Refuse without modifying `GeneratedReel`.
5. Otherwise, call `reel_repo.update_status(reel_id, "rejected")` and return success.

Refusal messages (clear and specific to the blocking state):
- For `'publishing'`: `"Cannot reject reel #{reel_id}: scheduled post is currently publishing."`
- For `'published'`: `"Cannot reject reel #{reel_id}: post has already been published."`

Handler behavior:
- **`button_reject`**:
  - Keep existing `_check_admin_callback(update)` guard first.
  - On not-found: keep `await query.answer("❌ Reel not found", show_alert=True)` and return.
  - On refused: `await query.answer(f"❌ {message}", show_alert=True)` and return immediately without calling `edit_message_caption` or `edit_message_text`.
  - On rejected: keep the existing success alert and caption/text edit flow (do not redesign UI copy; out of scope).
- **`reject` (`/reject <reel_id>`)**:
  - Keep existing `_check_admin(update, context)` and argument parsing.
  - On not-found: keep `await update.message.reply_text(f"❌ Reel #{reel_id} not found")` and return.
  - On refused: `await update.message.reply_text(f"❌ {message}")` and return without modifying DB state.
  - On rejected: keep existing confirmation reply and info log.

Out of scope — do NOT modify:
- Video file deletion or Instagram API calls.
- `/deleteschedule` (`telegram_bot.py:604-639`).
- Unrelated UI copy or bare `except:` cleanup (tracked separately in BOT-011).

### 3. `tests/test_telegram_reject.py` — Add regression tests

Follow the conventions in `tests/test_telegram_callback_auth.py` and `tests/conftest.py`:
- `pytest.ini` uses `asyncio_mode = strict`, so decorate all async tests with `@pytest.mark.asyncio`.
- Use the `db_session`, `make_session`, and `make_reel` fixtures from `tests/conftest.py`.
- Construct `TelegramBot` via `TelegramBot.__new__(TelegramBot)` with `admin_users = [111]`, `orchestrator = None`, `config = None`, and `monkeypatch.setattr("src.controllers.telegram_bot.get_session", make_session)` so no real Telegram/network/config state is touched.

Include tests for:
1. `ScheduledPostRepository.cancel`:
   - Cancels `'pending'` and `'retry_wait'` (clears `next_attempt_at`, preserves row and `retry_count`, excluded from `get_due_posts`, `get_claimable`, and `force_claim_now`).
   - Returns `False` and leaves status unchanged for `'publishing'`, `'published'`, `'failed'`, and `'cancelled'`.
2. `button_reject`:
   - `ScheduledPost.status == 'pending'` -> row remains with `status == 'cancelled'`, `reel.status == 'rejected'`, callback answered and message edited.
   - `ScheduledPost.status == 'retry_wait'` -> row remains with `status == 'cancelled'`, `next_attempt_at is None`, `reel.status == 'rejected'`.
   - `ScheduledPost.status == 'publishing'` -> row remains `'publishing'`, `reel.status` stays `'approved'`, refusal alert sent (`show_alert=True`), `query.edits == []`.
   - `ScheduledPost.status == 'published'` (both `reel.status == 'published'` and `reel.status == 'approved'`) -> row remains `'published'`, `reel.status` unchanged, refusal alert sent (`show_alert=True`), `query.edits == []`.
   - `ScheduledPost.status == 'failed'` -> row remains `'failed'` (not deleted, not overwritten), `reel.status == 'rejected'`.
   - `ScheduledPost.status == 'cancelled'` -> row remains `'cancelled'` (not deleted), `reel.status == 'rejected'`.
   - No `ScheduledPost` with `reel.status == 'pending'` -> `reel.status == 'rejected'`.
   - No `ScheduledPost` with `reel.status == 'published'` -> refused, `reel.status` stays `'published'`, `query.edits == []`.
   - Race condition: `ScheduledPost` starts `'pending'`, a separate session (`make_session()`) calls `claim()` before `cancel()` executes -> `button_reject` refuses, `ScheduledPost.status == 'publishing'`, `reel.status == 'approved'`, `query.edits == []`.
3. `/reject` command handler (`bot.reject`):
   - Cancels `'pending'` and `'retry_wait'` posts instead of deleting them.
   - Refuses `'publishing'` and `'published'` posts without modifying either row and replies with a refusal message.

## Verification

Run the full test suite from the repository root using Python >= 3.12:
- `python -m pytest -q`

Report the exact command output and pass/fail counts in the structured `verification` field. Do not create or edit files under `.projectos/management/Tasks/`, `Decisions/`, or `Reports/`.
