# Plan — BOT-003

## Instructions for the developer (manager)

<!-- RUN-0036 · plan · manager · 2026-12-03T00:06:49+00:00 -->

## Acceptance criteria
1. `src/controllers/telegram_bot.py` no longer contains the `admin_users == [0]` check. `TelegramBot._is_admin` returns True only when `user_id` is in an allowlist of positive integer Telegram ids.
2. A test shows that with `admin_users=[0]`, `_is_admin` returns False for an arbitrary user id (e.g. 12345, 999) and also for 0.
3. A test shows that with `admin_users=[12345]`, `_is_admin(12345)` is True and `_is_admin(54321)` and `_is_admin(0)` are False.
4. A test shows that an empty list, or an unresolved placeholder (`["${TELEGRAM_ADMIN_ID}"]`, `["your_telegram_user_id_here"]`), authorizes nobody.
5. A test (using `caplog`) shows that constructing `TelegramBot` with no valid admin id logs a WARNING saying Telegram control is disabled. With a valid id, no such warning is logged.
6. `python -m pytest -q` passes when run from the repository root. Report the exact command and its pass/fail output in `verification`.

## Context (verified)
- `src/controllers/telegram_bot.py:45`: `self.admin_users = self.config.get("telegram.admin_users", [])`. Lines 52-57: `_is_admin` returns True for everyone when `self.admin_users == [0]`.
- `config/config.yaml:12`: `admin_users: ["${TELEGRAM_ADMIN_ID}"]`. `src/utils/config_loader.py` `substitute_env_vars` casts numeric-looking strings to int. When the env var is unset, the literal string `"${TELEGRAM_ADMIN_ID}"` is left in place. `.env.example` uses the placeholder `your_telegram_user_id_here`.
- `self.admin_users` is also used as the list of chat ids in `send_reel_preview` (`if not self.admin_users` guard, then `for admin_id in self.admin_users`) and in `send_notification`. Normalising the list therefore also stops sends to chat id 0 or to placeholder strings.
- The workspace security policy says remote (Telegram) control is limited to allowlisted numeric user ids. Product question PD1 ("should 0 mean allow everyone?") is answered by that policy and by this task's acceptance criteria: **no**. There is no setup mode.
- This branch (cut from main) has no `tests/` directory and no `pytest.ini`. `requirements.txt` already lists pytest and pytest-asyncio. Another branch (`chore/BOT-001-...`) adds `tests/__init__.py`, `tests/conftest.py` and `pytest.ini`. To merge cleanly later, do NOT create `tests/__init__.py`, `tests/conftest.py` or `pytest.ini`. Add only one uniquely named, self-contained test file.

## Implementation
### 1. `src/controllers/telegram_bot.py`
- Add a module-level helper, e.g. `_normalize_admin_ids(raw) -> list[int]`:
  - If `raw` is None or not a list or tuple, treat it as empty. If it is a single int or str, wrap it in a list.
  - For each entry: accept an `int` that is not a `bool` and is `> 0`. Also accept a `str` whose `.strip()` is all digits and converts to an int `> 0`. Drop everything else: 0, negative numbers, bools, placeholders such as `"${TELEGRAM_ADMIN_ID}"` or `"your_telegram_user_id_here"`, and None.
  - Remove duplicates but keep the original order.
- In `__init__`: read the raw value as today, then set `self.admin_users = _normalize_admin_ids(raw)`. If the result is empty, log `logger.warning(...)` with a clear message, e.g. "No valid Telegram admin id configured (TELEGRAM_ADMIN_ID must be a positive numeric user id); Telegram control is disabled for all users". Never log the bot token. Keep the existing info log line.
- Replace `_is_admin` with fail-closed logic: return `isinstance(user_id, int) and not isinstance(user_id, bool) and user_id in self.admin_users`. With an empty list this returns False. Remove the `[0]` comment and branch. Update the docstring to say authorization fails closed.
- Do not change `_check_admin`, the command handlers, callback handlers (callback auth is BOT-002, out of scope) or the send functions, apart from what the normalisation already implies.

### 2. `config/config.yaml`
- Optional, one comment only: update the comment on the `admin_users` line to say it must be a positive numeric Telegram user id and that an unset value, 0 or a non-numeric value disables Telegram control. Do not change the value.

### 3. New test file `tests/test_telegram_admin_auth.py`
- Must work without a conftest. At the top: `sys.path.insert(0, str(Path(__file__).resolve().parent.parent))`, then `from src.controllers import telegram_bot` and `from src.utils.config_loader import Config`.
- Build bots with a helper that does `monkeypatch.setattr(telegram_bot, "get_config_instance", lambda: Config({"telegram": {"bot_token": "test-token", "admin_users": <value>}}))` and then `telegram_bot.TelegramBot()`. Make no network calls. Do not build an `Application`.
- Tests (plain sync tests, no asyncio needed):
  - `[0]` → `_is_admin(12345)`, `_is_admin(999)` and `_is_admin(0)` are all False. `bot.admin_users == []`.
  - `[12345]` → `_is_admin(12345)` is True. `_is_admin(54321)` and `_is_admin(0)` are False.
  - `["12345"]` (string) → normalised to `[12345]`.
  - `[]`, `None` (key missing), `["${TELEGRAM_ADMIN_ID}"]`, `["your_telegram_user_id_here"]`, `[-5]`, `[True]` → `admin_users == []` and `_is_admin(12345)` is False. Use `pytest.mark.parametrize`.
  - `[0, 12345]` → only 12345 is authorized.
  - Startup warning: with `caplog.at_level(logging.WARNING, logger="src.controllers.telegram_bot")`, constructing with `[0]` produces a WARNING record mentioning "admin". With `[12345]`, no such warning appears.
- Follow the existing code style: 4-space indent, plain functions, short docstrings.

### 4. Knowledge (optional, small)
- If you document it, add 2-3 lines to `.projectos/management/Knowledge/Architecture.md` (or `Integrations.md` if it has a Telegram section): Telegram auth is fail-closed and needs a positive numeric `TELEGRAM_ADMIN_ID`. Do not create new docs.

## Verification to report
- Output of `python -m pytest -q` (from the repo root), or the narrower `python -m pytest -q tests/test_telegram_admin_auth.py` if the full run cannot execute. If dependencies such as python-telegram-bot are missing from the sandbox, say so explicitly. Do not claim a pass.
- A grep showing `admin_users == [0]` no longer appears in `src/`.

## Human follow-ups
- Make sure the deployed environment sets `TELEGRAM_ADMIN_ID` to the real numeric admin id. Any deployment that relied on `0` loses Telegram control after this change, by design.
