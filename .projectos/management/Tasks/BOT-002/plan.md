# Plan — BOT-002

## Instructions for the developer (manager)

<!-- RUN-0035 · plan · manager · 2026-12-02T23:49:57+00:00 -->

NOTE TO PROJECT OS: These instructions assume the branch is re-cut from chore/BOT-001-add-pytest-configuration-so-python-m (8635b0b). That branch contains main, e161be2 (the scheduler work) and pytest.ini. The line numbers below refer to that branch.

## Acceptance criteria
1. Every callback handler in src/controllers/telegram_bot.py (button_approve, button_reject, button_preview) checks admin status first, before parsing the callback data and before any get_session() call.
2. A non-admin callback is answered through query.answer() with a message containing "Unauthorized". It never touches update.message, and it calls no DB write, no orchestrator.schedule_reel, and no edit_message_*.
3. New test: a non-admin `approve_<id>` callback leaves GeneratedReel.status unchanged ("pending") and does not call orchestrator.schedule_reel. The fake query records an answer containing "Unauthorized".
4. New test: a non-admin `reject_<id>` callback on an approved reel that has a ScheduledPost row leaves reel.status "approved" and leaves the ScheduledPost row in place (the count is still 1). The answer contains "Unauthorized".
5. New test: a non-admin `preview_<id>` callback answers "Unauthorized" and sends or edits nothing.
6. New test: an admin `approve_<id>` callback still sets reel.status to "approved" and calls orchestrator.schedule_reel(reel_id) exactly once.
7. `python -m pytest -q` exits 0, and the existing tests are unchanged and still pass.
8. Command handlers, _is_admin semantics (including the `[0]` wildcard, which is BOT-003's scope) and _check_admin's behaviour for commands are unchanged.

## Implementation (src/controllers/telegram_bot.py)
1. Add a helper next to `_check_admin` (around line 59):
   ```python
   async def _check_admin_callback(self, update: Update) -> bool:
       """Verify the user who pressed an inline button is an admin. Answers the callback if not."""
       query = update.callback_query
       user = update.effective_user
       if user is None or not self._is_admin(user.id):
           logger.warning(f"Unauthorized callback {getattr(query, 'data', None)!r} from user {getattr(user, 'id', None)}")
           try:
               await query.answer("❌ Unauthorized. Admin access required.", show_alert=True)
           except Exception as e:  # e.g. expired query
               logger.warning(f"Could not answer unauthorized callback: {e}")
           return False
       return True
   ```
   Reuse `self._is_admin`. Do not modify `_check_admin` or `_is_admin`.
2. In `button_approve` (around line 653), `button_reject` (around line 660) and `button_preview` (around line 711), insert the guard as the first statement:
   ```python
   if not await self._check_admin_callback(update):
       return
   ```
   In button_approve and button_reject, put it before `reel_id = int(query.data.split("_")[1])`. In button_preview, put it before the `logger.info("Preview button clicked")` / parse block. Keep it minimal and change nothing else in these handlers. The bare `except:` clauses are BOT-011's scope, and reject semantics are BOT-004's.
3. Leave the handler registration (around line 1338) unchanged.

## Tests: create tests/test_telegram_callback_auth.py
Follow the existing conventions in tests/conftest.py and tests/helpers.py:
- Use `@pytest.mark.asyncio`. pytest.ini sets asyncio_mode = strict.
- Use the `make_session` / `db_session` fixtures (file-backed SQLite).
- The autouse `no_real_network` fixture blocks network access.
- Build the bot without `__init__`, which reads the real config: `bot = TelegramBot.__new__(TelegramBot); bot.admin_users = [111]; bot.orchestrator = FakeOrchestrator(); bot.config = None`. Admin id is 111, intruder is 999.
- Monkeypatch the module-level session factory: `monkeypatch.setattr("src.controllers.telegram_bot.get_session", make_session)`. Handlers call get_session() and then close(); make_session returns a fresh session on the same engine. Re-read state in assertions with a new session from make_session(), or call db_session.expire_all() first.
- Create reels with the `make_reel` fixture. It creates status "approved", so set `reel.status = "pending"; db_session.commit()` where the test needs pending. For the reject test, add `ScheduledPost(reel_id=reel.id, scheduled_time=datetime.utcnow(), status="pending")` and commit.
- Define simple fakes, with no telegram objects and no network:
  - `FakeQuery(data)` with `.data`, `answers: list`, `async answer(text=None, show_alert=False)` which appends text, `async edit_message_caption(**kw)` / `edit_message_text(*a, **kw)` / `edit_message_media(**kw)` which record calls in `edits`, and `message = None`.
  - `FakeUser(id)`.
  - `FakeUpdate(user_id, data)` with `.effective_user`, `.callback_query`, and `.message = None`. `.message = None` proves _check_admin isn't used.
  - `FakeOrchestrator` with `calls: list` and `async schedule_reel(reel_id)`, which appends and returns `(True, "scheduled")`.
- Tests:
  1. `test_non_admin_approve_callback_changes_nothing`
  2. `test_non_admin_reject_callback_keeps_reel_and_schedule`
  3. `test_non_admin_preview_callback_is_refused`: assert "Unauthorized" in answers[0] and edits is empty.
  4. `test_admin_approve_callback_approves_reel`: status is "approved", orchestrator.calls == [reel.id], and answers[0] starts with "✅".
  Assert `"Unauthorized" in query.answers[0]` for the non-admin cases.
- Pass `context=None` to the handlers. They don't use context on these paths.

## Verification evidence to report
- Output of `python -m pytest -q`: total count, 0 failures, and the 4 new tests listed.
- The diff of src/controllers/telegram_bot.py, limited to the helper plus three guard lines.

## Out of scope
Changing who is an admin (`[0]` wildcard, BOT-003), command handlers, reject/approve state rules (BOT-004/BOT-005), and the bare-except cleanup (BOT-011).

## Human follow-ups
- Manual check on a real Telegram chat: press Approve/Reject/Preview as a non-admin account and confirm the "Unauthorized" alert appears with no state change. This needs a live bot token and a second Telegram account.

## Instructions for the developer (manager)

<!-- RUN-0035 · plan · manager · 2026-12-03T00:07:26+00:00 -->

Base: this worktree is at 8635b0b (BOT-001: main + e161be2 scheduler work + pytest.ini with asyncio_mode = strict). tests/ already exists with conftest.py and helpers.py. I checked every line number below against this checkout.

## Acceptance criteria
1. Every callback handler in src/controllers/telegram_bot.py checks admin status as its first statement: button_approve (line 653), button_reject (line 660) and button_preview (line 711). The check runs before the callback data is parsed and before any get_session() call.
2. A non-admin callback is answered with query.answer(...) and a message containing "Unauthorized". The handler never touches update.message. It does no DB write, does not call orchestrator.schedule_reel, and calls no edit_message_* method.
3. New test: a non-admin `approve_<id>` callback leaves GeneratedReel.status as "pending" and does not call orchestrator.schedule_reel. The fake query records an answer containing "Unauthorized".
4. New test: a non-admin `reject_<id>` callback on an "approved" reel with a ScheduledPost row leaves reel.status as "approved". The ScheduledPost count for that reel stays at 1, and the answer contains "Unauthorized".
5. New test: a non-admin `preview_<id>` callback answers "Unauthorized" and sends or edits nothing.
6. New test: an admin `approve_<id>` callback still sets reel.status to "approved" and calls orchestrator.schedule_reel(reel_id) exactly once.
7. `python -m pytest -q` exits 0. Existing tests are not modified and still pass.
8. Command handlers stay unchanged. _is_admin keeps its current behaviour, including the `[0]` allow-all wildcard (changing that is BOT-003). _check_admin stays unchanged.

## Implementation (src/controllers/telegram_bot.py)
1. Add a new method directly after `_check_admin` (lines 59-64):
```python
async def _check_admin_callback(self, update: Update) -> bool:
    """Verify the user who pressed an inline button is an admin. Answers the callback if not."""
    query = update.callback_query
    user = update.effective_user
    if user is None or not self._is_admin(user.id):
        logger.warning(f"Unauthorized callback {getattr(query, 'data', None)!r} from user {getattr(user, 'id', None)}")
        try:
            await query.answer("❌ Unauthorized. Admin access required.", show_alert=True)
        except Exception as e:  # e.g. expired query
            logger.warning(f"Could not answer unauthorized callback: {e}")
        return False
    return True
```
Reuse self._is_admin. Do not change _check_admin or _is_admin.
2. Add this guard as the very first statement of button_approve, button_reject and button_preview:
```python
if not await self._check_admin_callback(update):
    return
```
- In button_approve and button_reject, the guard goes before `query = update.callback_query` / `reel_id = int(query.data.split("_")[1])`.
- In button_preview, the guard can go after the local `from telegram.error import BadRequest` import, but it must come before `query = update.callback_query`, the logger.info and the try/parse block.
- Change nothing else in these handlers. Bare `except:` cleanup is BOT-011, and reject/approve state rules are BOT-004/BOT-005.
3. Leave the handler registration at lines 1338-1340 and approve_reel (line 901) unchanged.

## Tests: create tests/test_telegram_callback_auth.py
Follow the conventions in tests/conftest.py:
- Mark async tests with `@pytest.mark.asyncio`. Strict mode is on, and pytest-asyncio is already in requirements.txt.
- Use the `make_session`, `db_session` and `make_reel` fixtures (file-backed SQLite). The autouse `no_real_network` fixture is already in place.
- Build the bot without running `__init__` (it loads the real config): `bot = TelegramBot.__new__(TelegramBot); bot.admin_users = [111]; bot.orchestrator = FakeOrchestrator(); bot.config = None`. The admin id is 111 and the intruder id is 999.
- Patch the session factory the handlers use: `monkeypatch.setattr("src.controllers.telegram_bot.get_session", make_session)`. The handlers call session.close() themselves, which is fine. To read state in assertions, use a fresh `make_session()`, or call `db_session.expire_all()` and re-query.
- `make_reel()` creates a reel with status "approved". For the approve tests, set `reel.status = "pending"; db_session.commit()`. For the reject test, keep it "approved", add `ScheduledPost(reel_id=reel.id, scheduled_time=datetime.utcnow(), status="pending")` (from src.database.models) and commit.
- Use local fakes only (no telegram objects, no network):
  - `FakeQuery(data)`: has `.data`, `answers = []`, `edits = []` and `message = None`. `async answer(self, text=None, show_alert=False)` appends text to answers. `async edit_message_caption(**kw)`, `async edit_message_text(*a, **kw)` and `async edit_message_media(**kw)` append to edits.
  - `FakeUser(id)`.
  - `FakeUpdate(user_id, data)`: `.effective_user = FakeUser(user_id)`, `.callback_query = FakeQuery(data)`, `.message = None`. Setting `.message = None` proves _check_admin is not used.
  - `FakeOrchestrator`: `calls = []`, and `async schedule_reel(self, reel_id)` appends reel_id and returns `(True, "scheduled")`.
- Pass `context=None` to the handlers.
- Tests:
  1. `test_non_admin_approve_callback_changes_nothing`: user 999, `approve_<id>`. Status stays "pending", orchestrator.calls == [], "Unauthorized" in query.answers[0], and edits == [].
  2. `test_non_admin_reject_callback_keeps_reel_and_schedule`: user 999, `reject_<id>`. Status stays "approved", the ScheduledPost count for reel_id == 1, and "Unauthorized" in query.answers[0].
  3. `test_non_admin_preview_callback_is_refused`: user 999, `preview_<id>`. "Unauthorized" in query.answers[0], and edits == [].
  4. `test_admin_approve_callback_approves_reel`: user 111, `approve_<id>`. Status is "approved", orchestrator.calls == [reel.id], and query.answers[0] starts with "✅".

## Verification evidence to report
- Output of `python -m pytest -q`: the total count, 0 failures, and the 4 new tests passing (`-v` output for the new file is welcome).
- The diff of src/controllers/telegram_bot.py, which should be limited to the new helper and the three guards.

## Out of scope
- Changing who counts as an admin (the `[0]` wildcard, BOT-003).
- Command handlers.
- Reject/approve state rules (BOT-004/BOT-005).
- Bare-except cleanup (BOT-011).

## Human follow-ups
- Manual check on a live Telegram chat: press Approve, Reject and Preview from a non-admin account and confirm the "Unauthorized" alert appears with no state change. This needs a bot token and a second Telegram account.
