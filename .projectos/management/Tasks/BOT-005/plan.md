# Plan — BOT-005

## Instructions for the developer (manager)

<!-- RUN-0055 · plan · manager · 2026-12-05T13:05:13+00:00 -->

## Acceptance criteria
1. Pressing the inline "Approve" button (`TelegramBot.button_approve` → `approve_reel`) on a reel whose status is `rejected`, `published` or `approved` leaves its status (and `approved_at`) unchanged, does NOT call `orchestrator.schedule_reel`, creates no `ScheduledPost`, and answers the callback with an error message that starts with "⚠️" and names the current status. The preview message is not edited.
2. Pressing "Approve" on a missing reel id answers "❌ Reel not found" and calls nothing.
3. Pressing "Approve" on a `pending` reel sets status `approved` (and `approved_at`), calls `orchestrator.schedule_reel(reel_id)` exactly once, and answers with a message starting with "✅". This is today's behaviour and must stay the same.
4. The pending→approved change is one conditional UPDATE (`... WHERE id = :id AND status = 'pending'`), so if the button is pressed twice quickly, or by two admins at once, only one press succeeds.
5. New tests cover 1–4. The existing tests in `tests/test_telegram_callback_auth.py` still pass, and `python -m pytest -q` passes.

## Background (verified in code)
- `src/controllers/telegram_bot.py`, `approve_reel` (around lines 946–990): calls `reel_repo.update_status(reel_id, "approved")` with no status check, then calls `self.orchestrator.schedule_reel(reel_id)`.
- `src/database/repositories.py`, `GeneratedReelRepository.update_status` (lines 148–155): sets any status unconditionally and sets `approved_at` when the status is "approved".
- `src/controllers/orchestrator.py` `schedule_reel` (line 753) only refuses when a `ScheduledPost` already exists. It never checks the reel status.
- Valid reel statuses (`src/database/models.py` line 92): pending, approved, rejected, published.

## Implementation
### 1. `src/database/repositories.py`: add a guarded method to `GeneratedReelRepository`
Add the method below next to `update_status`. Do NOT change `update_status`: the orchestrator and the reject paths use it.
```python
def approve_if_pending(self, reel_id: int) -> bool:
    """Atomically move a reel from 'pending' to 'approved'.

    Returns True only if this call made the change; False if the reel does
    not exist or is no longer pending (already approved, rejected, published).
    """
    updated = (
        self.session.query(GeneratedReel)
        .filter(GeneratedReel.id == reel_id, GeneratedReel.status == "pending")
        .update({"status": "approved", "approved_at": datetime.utcnow()},
                synchronize_session=False)
    )
    self.session.commit()
    return updated == 1
```
Use `datetime.utcnow()`, as `update_status` does, so both methods store `approved_at` the same way.

### 2. `src/controllers/telegram_bot.py`: change `approve_reel`
Inside the existing `try`, replace `reel_repo.update_status(reel_id, "approved")` with:
- `reel = reel_repo.get_by_id(reel_id)`. If it is None: `await query.answer("❌ Reel not found", show_alert=True)` and `return` (the `finally` still closes the session).
- `if not reel_repo.approve_if_pending(reel_id):` re-read the current status. Use `session.refresh(reel)` or a fresh `get_by_id`, and don't let a refresh error hide the answer. Then `await query.answer(f"⚠️ Reel #{reel_id} is already {status}; only pending reels can be approved", show_alert=True)`, log a warning, and `return`. Do not call the orchestrator and do not edit the message.
- Keep the rest (scheduling, answers, caption/text edit, logging) unchanged.
Keep the existing style: `query.answer(..., show_alert=True)` and f-string logging.

Do NOT change `button_approve`, the `/approve` command handler (`TelegramBot.approve`), `/approve_at`, or the orchestrator. They are out of scope for this task (see findings).

### 3. Tests: add to `tests/test_telegram_callback_auth.py`
That file already has the fixtures you need (`bot`, `FakeUpdate`, `FakeQuery`, `FakeOrchestrator`, admin id 111, and the `make_reel`/`db_session`/`make_session` fixtures from `tests/conftest.py`). Note that `make_reel()` creates reels with status "approved", so set `reel.status` and commit before each test.
- `@pytest.mark.parametrize("status", ["rejected", "published", "approved"])` test: set the status, record `approved_at` (None, or a set value for "approved"), then call `await bot.button_approve(FakeUpdate(111, f"approve_{reel.id}"), context=None)`. In a fresh session, assert the status is unchanged and `approved_at` is unchanged, `ScheduledPost` count for the reel is 0, `bot.orchestrator.calls == []`, `answers[0]` starts with "⚠️" and contains the status, and `edits == []`.
- Test for a missing reel id (e.g. `approve_999999`): answer contains "not found" and `orchestrator.calls == []`.
- Pending test: the existing `test_admin_approve_callback_approves_reel` already covers it. Extend it to also assert `approved_at is not None`.
- Repository test, in `tests/test_repositories_scheduling.py` or a new `tests/test_reel_approval.py`: `approve_if_pending` returns True once for a pending reel, then False on a second call, and returns False for rejected/published/nonexistent reels without changing their status.

### 4. Verify
Run `python -m pytest -q` and report the pass/fail counts in the `verification` items, one per acceptance criterion, naming the tests. Do not edit `.projectos/` task/decision records.

## Human follow-ups
- None required for this task. Optionally, check by hand in Telegram that an old Approve button on a rejected reel now shows the "⚠️ … only pending reels can be approved" alert.
