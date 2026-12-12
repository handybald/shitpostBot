# Plan — BOT-011

## Instructions for the developer (manager)

<!-- RUN-0075 · plan · manager · 2026-12-06T00:48:17+00:00 -->

## Acceptance criteria
1. `grep -rnE "except:\s*$" src` returns no matches (exit code 1).
2. `python -m pytest -q` passes, including the new tests listed below.
3. No user-facing behaviour changes. Telegram API failures while editing a message are still swallowed after the fallback, the polling shutdown still completes, and the LLM provider still falls back to TemplateGenerator.
4. Only `src/controllers/telegram_bot.py`, `src/services/llm_provider.py`, `tests/test_telegram_reject.py` and one new LLM provider test file are modified or created.

## Background (verified on this checkout)
The bare excepts are at these lines. They have moved from the line numbers given in the task.
- `src/controllers/telegram_bot.py:771` and `:775`, in `button_reject` (starts at line 744). The code tries `query.edit_message_caption(...)`, falls back to `query.edit_message_text(...)`, and then runs `pass`.
- `src/controllers/telegram_bot.py:1031` and `:1035`, in `approve_reel` (starts at line 978). Same caption-then-text pattern.
- `src/controllers/telegram_bot.py:1471`, in the `finally:` cleanup of `start_polling` (starts at line 1399). It wraps `updater.stop()`, `application.stop()` and `application.shutdown()`.
- `src/services/llm_provider.py:500`, in `LLMProvider.from_config` (the classmethod at about line 443). It is the auto-detect block `generator = GeminiGenerator(api_key=gemini_key)` followed by `except: pass`.

Existing conventions:
- `logger = get_logger(__name__)` is defined in both modules.
- `button_preview` (telegram_bot.py:790) imports `from telegram.error import BadRequest` locally.
- The explicit gemini branch in `from_config` (llm_provider.py:465-468) uses `except ImportError: logger.warning(...)` followed by `except Exception as e: logger.warning(f"Gemini initialization failed: {e}")`.
- The project uses python-telegram-bot>=20.3. In that library, `telegram.error.TelegramError` is the base class of BadRequest, TimedOut, NetworkError, Forbidden and so on.

## Changes

### 1. src/controllers/telegram_bot.py
- Add a module-level import next to the other telegram imports (lines 16-18): `from telegram.error import TelegramError`. Leave the local `BadRequest` import in `button_preview` as it is.
- In both `button_reject` and `approve_reel`, replace the pattern like this:
  ```python
  try:
      await query.edit_message_caption(...)
  except TelegramError as e:
      # Fallback if message is text-only
      logger.debug(f"Caption edit failed for reel #{reel_id}, trying text edit: {e}")
      try:
          await query.edit_message_text(...)
      except TelegramError as e2:
          logger.debug(f"Text edit failed for reel #{reel_id}: {e2}")
  ```
  - Keep the existing arguments, messages and comments unchanged.
  - Use `TelegramError` rather than only `BadRequest`. The bare except currently swallows every Telegram API failure (timeouts, network errors). Narrowing it to `BadRequest` would let those failures reach the outer `except Exception` handler, which re-answers the query, and that would be a user-facing change. Non-Telegram exceptions (programming errors) now propagate to the existing outer handler, which logs them. That is the intended fix.
- In the `finally:` block of `start_polling`, replace `except: pass` with:
  ```python
  except Exception as e:
      logger.debug(f"Telegram bot shutdown cleanup error: {e}")
  ```
  `asyncio.CancelledError`, `KeyboardInterrupt` and `SystemExit` are BaseException subclasses, so they now propagate. That is intended.

### 2. src/services/llm_provider.py
In the auto-detect block (about line 500), replace `except: pass` with the following, mirroring the gemini branch above it:
```python
except ImportError:
    logger.warning("Gemini not available (install: pip install google-genai)")
except Exception as e:
    logger.warning(f"Gemini auto-selection failed, using fallback: {e}")
```
`generator` stays `None`, so the existing TemplateGenerator fallback still applies.

### 3. Tests
Add these to `tests/test_telegram_reject.py`, reusing its `bot` fixture, `FakeQuery`, `FakeCallbackUpdate`, and the `make_reel`/`db_session`/`make_session`/`fake_clock` fixtures from conftest. Follow the style of `test_button_reject_pending_cancels_instead_of_deleting`.
- **Caption edit fails:** `button_reject` on a pending reel whose `edit_message_caption` raises `telegram.error.BadRequest("Message has no caption")`. Monkeypatch or subclass FakeQuery. Assert that the handler does not raise, that `edit_message_text` was called (recorded in `edits`), and that the reel is rejected.
- **Both edits fail:** both edits raise `BadRequest`. Assert that the handler completes without raising and that the DB outcome is unchanged (reel rejected).
- **Non-Telegram error:** `edit_message_caption` raises `RuntimeError`. Assert that `edit_message_text` is NOT called, which proves the except is narrowed. Look at what the outer `except Exception` handler does (it logs and calls `query.answer`) and assert the handler does not raise. Keep this test if it is straightforward; otherwise skip it and say so in the result.
- **Optional:** one equivalent caption-fallback test for `approve_reel`, if a pending reel can be approved through `bot.approve_reel(query, reel.id, context=None)` with `bot.orchestrator = None`. Read `approve_reel` first. If scheduling needs more setup than the existing fixtures provide, skip it and note that in the result.

Create a new test file `tests/test_llm_provider_fallback.py`:
- Monkeypatch `src.services.llm_provider.get_config_instance` to return an object whose `.get("llm", {})` returns `{"provider": "none"}`, so no explicit branch runs.
- Set env `GEMINI_API_KEY=test-key`.
- Monkeypatch `src.services.llm_provider.GeminiGenerator` to a callable that raises `RuntimeError("boom")`.
- Assert that `LLMProvider.from_config()` returns a provider whose `generator` is a `TemplateGenerator`. Check the actual class and attribute names in llm_provider.py first.
- No network access and no real google-genai calls.

### 4. Verification to report in the structured result
- Output of `grep -rnE "except:\s*$" src` (expected: empty).
- `python -m pytest -q` summary line (pass and fail counts).
- If pytest cannot run in your sandbox, say so explicitly and do not claim it passed.

## Conventions and limits
- Do not refactor surrounding code, change messages, or touch other `except Exception` blocks. The scope is only the 6 bare excepts.
- Do not edit `.projectos/` files. Do not commit.

## Human follow-ups
- Optional manual smoke test: approve and reject a reel from Telegram on both a video message and a text-only message, then confirm the message is edited and no error is logged at error level.
