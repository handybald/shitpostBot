---
task: BOT-006
run: RUN-0038
generated_at: 2026-12-03T23:51:25+00:00
---

# Verification Evidence — BOT-006

**Status:** Deterministic verification recorded below

## Acceptance criteria

- Test: with TELEGRAM_BOT_TOKEN unset, Config().get('telegram.bot_token') is None (or a documented error is raised), not the literal '${TELEGRAM_BOT_TOKEN}'
- Test: `${VAR:default}` still resolves to the default when VAR is unset
- `python -m pytest -q` passes

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `(skipped: no verification commands configured)` | None | 2026-12-03T21:40:16+00:00 |
| verification | `/Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q` | 0 | 2026-12-03T23:48:43+00:00 |

## Agent-reported checks

- [ ] Run python -m pytest -q — Exit 127: zsh: command not found: python. _(reported by implementation, not independently verified)_
- [ ] Run pytest using available Python interpreters — python3 -m pytest -q and /opt/homebrew/bin/python3 -m pytest -q both exited 1: No module named pytest. _(reported by implementation, not independently verified)_
- [x] Validate Python syntax — python3 ast.parse succeeded for both modified files. _(reported by implementation, not independently verified)_
- [x] Check patch whitespace — git diff --check exited 0 with no output. _(reported by implementation, not independently verified)_
- [x] Test: with TELEGRAM_BOT_TOKEN unset, Config().get('telegram.bot_token') is None, not the literal '${TELEGRAM_BOT_TOKEN}' — tests/test_config_loader.py::test_unset_token_is_none deletes the env var, loads YAML {telegram:{bot_token:'${TELEGRAM_BOT_TOKEN}'}} and asserts `Config(data).get('telegram.bot_token') is None`. Smoke run against the real config/config.yaml with the var unset printed `None`. _(reported by acceptance, not independently verified)_
- [x] Test: ${VAR:default} still resolves to the default when VAR is unset — test_unset_variable_with_default deletes AWS_REGION and asserts `${AWS_REGION:us-east-1}` → 'us-east-1', `${AWS_REGION:}` → '' and `${AWS_REGION:123}` → 123, with no warning records. Smoke run: aws.region → 'us-east-1'. _(reported by acceptance, not independently verified)_
- [x] `python -m pytest -q` passes — `.venv/bin/python -m pytest -q -p no:cacheprovider` from the worktree root → `16 passed in 0.03s`. Project OS also ran it: exit 0. _(reported by acceptance, not independently verified)_
- [x] (Plan) Set ${VAR} and ${VAR:default} resolve to the env value; numeric values become int — test_set_variable is parametrized over both placeholder forms and the values 'configured', '12345'→12345 and ''→''. test_set_list_entry_is_converted_to_int checks ["${TELEGRAM_ADMIN_ID}"] → [12345]. _(reported by acceptance, not independently verified)_
- [x] (Plan) A list item that is only an unset placeholder is dropped; nulls are preserved — test_unset_list_entries_are_dropped_but_nulls_preserved asserts admins → [] and mixed → [None, {'id': None}, [None], 'kept']. Smoke run: telegram.admin_users → []. _(reported by acceptance, not independently verified)_
- [x] (Plan) One WARNING per load_config names the missing variables, never values — test_missing_names_warn_once_per_load_without_values: two loads give exactly 2 records. Each has the exact message '...: BOT_TEST_A, BOT_TEST_B', logger name src.utils.config_loader and level WARNING. The set value is not in the message (exact string match). _(reported by acceptance, not independently verified)_
- [x] (Plan) No resolved value contains '${' when the variable is unset with no default (embedded placeholder) — test_embedded_missing_variable_invalidates_whole_string: '${BOT_TEST_SET}-prefix-${BOT_TEST_MISSING}' → None. config_loader.py:39-40 returns None whenever any match is unresolved. _(reported by acceptance, not independently verified)_
- [x] No regression for plain values; no double expansion; scope respected — test_plain_values_keep_existing_behavior and test_replacements_are_not_expanded_again pass. The diff touches only config_loader.py and the new test file. Config, telegram_bot.py and config.yaml are unchanged, per git status. _(reported by acceptance, not independently verified)_
- [x] With TELEGRAM_BOT_TOKEN unset, Config().get('telegram.bot_token') is None, not the literal '${TELEGRAM_BOT_TOKEN}' — test_unset_token_is_none deletes TELEGRAM_BOT_TOKEN and loads a YAML file containing bot_token: ${TELEGRAM_BOT_TOKEN}. It asserts that the loaded dict holds None and that Config(data).get('telegram.bot_token') is None. In the implementation, the replacement function sets unresolved=True and the string branch returns None. _(reported by evaluation, not independently verified)_
- [x] `${VAR:default}` still resolves to the default when VAR is unset — test_unset_variable_with_default is parametrized over us-east-1, '' and '123' (the last becomes the int 123), with AWS_REGION deleted. It also asserts that no warning is logged. The implementation returns `default` whenever group(2) is not None. _(reported by evaluation, not independently verified)_
- [x] `python -m pytest -q` passes — Project OS's verification run (`.venv/bin/python -m pytest -q`) exited 0. My own re-run in the worktree: '16 passed in 0.03s'. _(reported by evaluation, not independently verified)_
- [x] Plan extras: set variables and int conversion, list dropping, a single warning that names variables, no leftover '${' text — Covered by test_set_variable, test_set_list_entry_is_converted_to_int, test_unset_list_entries_are_dropped_but_nulls_preserved, test_missing_names_warn_once_per_load_without_values (asserts the exact message and that values are not logged), and test_embedded_missing_variable_invalidates_whole_string. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-059: merge by local:ratatosk
