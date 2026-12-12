# Reviews — BOT-006

## blocked

<!-- RUN-0038 · acceptance · qa · 2026-12-03T21:41:01+00:00 -->

Static review supports the implementation, but acceptance verification is blocked: python is unavailable and python3 has no pytest.

### Findings

- none

### Acceptance criteria

- PASS: Unset TELEGRAM_BOT_TOKEN resolves to None through Config.get, with a test asserting this. — Static evidence: src/utils/config_loader.py:29-40 returns None for an unset variable without a default; tests/test_config_loader.py:22-26 explicitly deletes TELEGRAM_BOT_TOKEN and asserts both the loaded None and Config(data).get('telegram.bot_token') is None.
- PASS: An unset variable with ${VAR:default} resolves to its default. — Static evidence: src/utils/config_loader.py:32-33 preserves defaults, including empty defaults. tests/test_config_loader.py:29-34 asserts us-east-1, empty-string and numeric defaults with AWS_REGION unset.
- PASS: Set variables override defaults, preserve empty values, and retain numeric conversion. — tests/test_config_loader.py:15-19 asserts both placeholder forms for configured, numeric and empty environment values; lines 53-55 assert numeric admin-list conversion. Implementation: src/utils/config_loader.py:29-31 and 42-46.
- PASS: Unset placeholder list entries are dropped while existing null entries are preserved. — src/utils/config_loader.py:49-56 implements filtering only for original string entries resolving to None. tests/test_config_loader.py:44-50 asserts an empty admin list and preservation of nulls, nested lists and dictionary keys.
- PASS: Missing variable names are reported once per load at WARNING level without values. — src/utils/config_loader.py:70-76 collects a set and logs sorted names. tests/test_config_loader.py:58-76 performs two loads and asserts exactly two WARNING records, the logger name and exact messages containing only missing names.
- PASS: An unset placeholder embedded in a longer config string does not survive literally. — tests/test_config_loader.py:37-41 explicitly asserts the whole mixed string becomes None. src/utils/config_loader.py:38-40 implements this behavior.
- FAIL: python -m pytest -q passes from the repository root. — Execution blocked before tests: PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider --collect-only exited 127: 'command not found: python'. The python3 fallback exited 1: 'No module named pytest'. No full-suite pass is established.

## review_approved

<!-- RUN-0038 · acceptance · qa · 2026-12-03T23:49:40+00:00 -->

BOT-006 meets every acceptance criterion. When a ${VAR} has no default and the variable is unset, it now resolves to None instead of the literal placeholder, and ${VAR:default} still falls back to the default. One warning per load names the missing variables. `python -m pytest -q` passed: 16 tests. A smoke run against the real config/config.yaml confirmed the behaviour.

### Findings

- [info] config/config.yaml:151 `storage.s3_region: ${AWS_REGION}` has no default, so the new warning lists AWS_REGION even though `aws.region` falls back to us-east-1. Nothing in src/ reads `storage.*`, so this is only extra log noise. Optional follow-up: add `:us-east-1` there. Not done here because restructuring config.yaml is out of scope. (`config/config.yaml`)
- [info] `${VAR:}` (empty default) used to keep the literal placeholder and now resolves to "". The plan calls this intended, and a test covers it. (`src/utils/config_loader.py`)
- [info] InstagramService.from_config now passes None, not the literal placeholder, for unset IG_USER_ID/IG_ACCESS_TOKEN. API calls fail either way and nothing validates these values, so this is not a regression. Fail-fast validation there would be a separate task. (`src/services/instagram.py`)

### Acceptance criteria

- PASS: Test: with TELEGRAM_BOT_TOKEN unset, Config().get('telegram.bot_token') is None, not the literal '${TELEGRAM_BOT_TOKEN}' — tests/test_config_loader.py::test_unset_token_is_none deletes the env var, loads YAML {telegram:{bot_token:'${TELEGRAM_BOT_TOKEN}'}} and asserts `Config(data).get('telegram.bot_token') is None`. Smoke run against the real config/config.yaml with the var unset printed `None`.
- PASS: Test: ${VAR:default} still resolves to the default when VAR is unset — test_unset_variable_with_default deletes AWS_REGION and asserts `${AWS_REGION:us-east-1}` → 'us-east-1', `${AWS_REGION:}` → '' and `${AWS_REGION:123}` → 123, with no warning records. Smoke run: aws.region → 'us-east-1'.
- PASS: `python -m pytest -q` passes — `.venv/bin/python -m pytest -q -p no:cacheprovider` from the worktree root → `16 passed in 0.03s`. Project OS also ran it: exit 0.
- PASS: (Plan) Set ${VAR} and ${VAR:default} resolve to the env value; numeric values become int — test_set_variable is parametrized over both placeholder forms and the values 'configured', '12345'→12345 and ''→''. test_set_list_entry_is_converted_to_int checks ["${TELEGRAM_ADMIN_ID}"] → [12345].
- PASS: (Plan) A list item that is only an unset placeholder is dropped; nulls are preserved — test_unset_list_entries_are_dropped_but_nulls_preserved asserts admins → [] and mixed → [None, {'id': None}, [None], 'kept']. Smoke run: telegram.admin_users → [].
- PASS: (Plan) One WARNING per load_config names the missing variables, never values — test_missing_names_warn_once_per_load_without_values: two loads give exactly 2 records. Each has the exact message '...: BOT_TEST_A, BOT_TEST_B', logger name src.utils.config_loader and level WARNING. The set value is not in the message (exact string match).
- PASS: (Plan) No resolved value contains '${' when the variable is unset with no default (embedded placeholder) — test_embedded_missing_variable_invalidates_whole_string: '${BOT_TEST_SET}-prefix-${BOT_TEST_MISSING}' → None. config_loader.py:39-40 returns None whenever any match is unresolved.
- PASS: No regression for plain values; no double expansion; scope respected — test_plain_values_keep_existing_behavior and test_replacements_are_not_expanded_again pass. The diff touches only config_loader.py and the new test file. Config, telegram_bot.py and config.yaml are unchanged, per git status.

## review_approved

<!-- RUN-0038 · evaluation · manager · 2026-12-03T23:50:10+00:00 -->

BOT-006 is approved. When a ${VAR} placeholder has no default and VAR is unset, the value now resolves to None instead of the literal '${VAR}' text, so the existing `if not ...` checks in TelegramBot can fire. ${VAR:default} still falls back to its default. The new tests cover set, unset and defaulted variables. Project OS's verification run (`python -m pytest -q`) exited 0, and my own re-run in the worktree also passed: 16 tests in 0.03s.

### Findings

- [info] Intended small behaviour change: `${VAR:}` with VAR unset now gives "" instead of being treated as having no default. A test covers it and the plan explicitly specified it. (`src/utils/config_loader.py`)
- [info] If a list item that was a string resolves to None, it is dropped silently; only the aggregate warning in load_config reports it. Callers of the bare `substitute_env_vars(value)` (without `_missing`) get no warning. Acceptable because load_config is the only caller in src/ (inferred from a search, not exhaustively verified). (`src/utils/config_loader.py`)

### Acceptance criteria

- PASS: With TELEGRAM_BOT_TOKEN unset, Config().get('telegram.bot_token') is None, not the literal '${TELEGRAM_BOT_TOKEN}' — test_unset_token_is_none deletes TELEGRAM_BOT_TOKEN and loads a YAML file containing bot_token: ${TELEGRAM_BOT_TOKEN}. It asserts that the loaded dict holds None and that Config(data).get('telegram.bot_token') is None. In the implementation, the replacement function sets unresolved=True and the string branch returns None.
- PASS: `${VAR:default}` still resolves to the default when VAR is unset — test_unset_variable_with_default is parametrized over us-east-1, '' and '123' (the last becomes the int 123), with AWS_REGION deleted. It also asserts that no warning is logged. The implementation returns `default` whenever group(2) is not None.
- PASS: `python -m pytest -q` passes — Project OS's verification run (`.venv/bin/python -m pytest -q`) exited 0. My own re-run in the worktree: '16 passed in 0.03s'.
- PASS: Plan extras: set variables and int conversion, list dropping, a single warning that names variables, no leftover '${' text — Covered by test_set_variable, test_set_list_entry_is_converted_to_int, test_unset_list_entries_are_dropped_but_nulls_preserved, test_missing_names_warn_once_per_load_without_values (asserts the exact message and that values are not logged), and test_embedded_missing_variable_invalidates_whole_string.
