# Reviews — BOT-011

## review_approved

<!-- RUN-0075 · acceptance · qa · 2026-12-06T00:52:20+00:00 -->

BOT-011 meets both acceptance criteria. No bare `except:` remains in src, and the full test suite passes (349 passed). All 6 bare excepts are narrowed: to TelegramError for the message edits, to Exception for the polling-shutdown cleanup, and to ImportError/Exception for the Gemini auto-detect. The new tests check the narrowed behaviour.

### Findings

- [low] Small intended behaviour change: if a message edit fails with a non-Telegram exception (for example a programming error), the error now reaches the outer `except Exception` handler. That handler logs at ERROR level and calls `query.answer` a second time with an "Error: …" alert; before this change the exception was silently swallowed. This was intended by the plan and is covered by test_button_reject_caption_edit_runtime_error_skips_text_fallback. Normal Telegram API failures (TelegramError) still behave as before. (`src/controllers/telegram_bot.py`)
- [info] Gemini auto-detect failures used to be silent and are now logged at WARNING level. Only logging changes; the user-facing result (TemplateGenerator fallback) is the same. (`src/services/llm_provider.py`)
- [info] approve_reel lost the inline comment `# Message already edited by Telegram` (old `pass` line). The plan asked to keep existing comments; a debug log replaces it, so this is cosmetic only. (`src/controllers/telegram_bot.py`)

### Acceptance criteria

- PASS: `grep -rnE "except:\s*$" src` returns nothing — I ran it in the worktree: no output, exit code 1. A broader `grep -rnE "except\s*:" src` also returned nothing (exit 1).
- PASS: `python -m pytest -q` passes — `.venv/bin/python -m pytest -q -p no:cacheprovider` → `349 passed, 318 warnings in 1.62s`. The Project OS deterministic run also exited 0.
- PASS: Bare excepts are narrowed to specific exceptions and log at the listed sites (scope) — telegram_bot.py:772, 777, 1033, 1038 → `except TelegramError` with logger.debug. telegram_bot.py:1474 → `except Exception as e` with logger.debug. llm_provider.py:500-503 → `except ImportError` / `except Exception` with logger.warning.
- PASS: Narrowed handlers no longer swallow non-target exceptions (objective: KeyboardInterrupt etc.) — test_from_config_auto_detect_gemini_does_not_swallow_keyboard_interrupt asserts `pytest.raises(KeyboardInterrupt)`. test_button_reject_caption_edit_runtime_error_skips_text_fallback asserts that edits == [] (text fallback not called) and that the outer handler answers with the error.
- PASS: No user-facing behaviour change (out of scope) — User-facing strings and arguments are unchanged in the diff. The BadRequest fallback tests (test_button_reject_caption_edit_bad_request_falls_back_to_text_edit, test_button_reject_both_edits_bad_request_completes_cleanly, test_approve_reel_caption_edit_bad_request_falls_back_to_text_edit) assert the same answers and DB outcomes as before. TemplateGenerator fallback is asserted in the test_llm_provider_fallback.py tests. The only new behaviour is on non-Telegram programming errors (see the low-severity finding), which was intended.
- PASS: Only the intended files are modified (plan criterion 4) — `git status --short` and `git diff --stat` list only src/controllers/telegram_bot.py, src/services/llm_provider.py, tests/test_telegram_reject.py and the new tests/test_llm_provider_fallback.py.

## review_approved

<!-- RUN-0075 · evaluation · manager · 2026-12-06T00:52:38+00:00 -->

I'm approving BOT-011. All 6 bare `except:` clauses are now narrowed, and `grep -rnE "except:\s*$" src` finds nothing (exit 1, which I re-checked in the worktree). Project OS ran `pytest -q` and it exited 0. Only the 4 files the plan allows were changed. The message-edit fallbacks catch `TelegramError`, the shutdown cleanup catches `Exception`, and the Gemini auto-detect catches `ImportError` and `Exception`, following the explicit Gemini branch. New tests cover the narrowed behaviour, including that a KeyboardInterrupt now propagates.

### Findings

- [info] Any non-Telegram exception raised while editing a message now reaches the outer handler, so the user gets an 'Error: ...' answer where it used to be swallowed silently. This is intended by the plan and only happens on programming errors. (`src/controllers/telegram_bot.py`)
- [info] When Gemini auto-detection fails, the error is now logged at warning level instead of being swallowed silently. This is a logging change only; no functional behaviour changes. (`src/services/llm_provider.py`)

### Acceptance criteria

- PASS: `grep -rnE "except:\s*$" src` returns nothing — I re-ran the grep in the RUN-0075 worktree: no output, exit=1. The diff replaces all 6 listed sites (telegram_bot.py: 2 in button_reject, 2 in approve_reel, 1 in the start_polling finally block; llm_provider.py: 1 in from_config).
- PASS: `python -m pytest -q` passes — In Project OS's deterministic verification, `.venv/bin/python -m pytest -q` exited 0, and so did compileall and pip check. The new tests are in tests/test_llm_provider_fallback.py (3 tests) and tests/test_telegram_reject.py (4 tests).
