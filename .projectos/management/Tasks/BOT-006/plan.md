# Plan — BOT-006

## Instructions for the developer (manager)

<!-- RUN-0038 · plan · manager · 2026-12-03T00:10:54+00:00 -->

## Acceptance criteria
1. With `TELEGRAM_BOT_TOKEN` unset, `Config(load_config(<yaml containing "telegram: {bot_token: ${TELEGRAM_BOT_TOKEN}}">)).get('telegram.bot_token')` is `None`, not the literal string `'${TELEGRAM_BOT_TOKEN}'`. A test asserts this.
2. With `AWS_REGION` unset, `${AWS_REGION:us-east-1}` still resolves to `'us-east-1'`. A test asserts this.
3. With the variable set, `${VAR}` and `${VAR:default}` both resolve to the env value. Numeric-looking values are still converted to `int`, e.g. `TELEGRAM_ADMIN_ID=12345` → `12345`. Tests assert both.
4. A list item that is only an unset placeholder is dropped. With `TELEGRAM_ADMIN_ID` unset, `["${TELEGRAM_ADMIN_ID}"]` resolves to `[]`, so `TelegramBot`'s existing `if not self.admin_users` warning can fire. A test asserts this.
5. Each unset variable that has no default is reported once per `load_config` call with a stdlib `logging` WARNING that names the variable (never a value). A test checks this with `caplog`.
6. No resolved config value contains the substring `${` when its variable is unset and has no default. A test covers a placeholder embedded in a longer string.
7. `python -m pytest -q` passes when run from the repo root. Report the command output in `verification`.

## Context (verified)
- `src/utils/config_loader.py:16-20`: when a variable is unset and has no default, `os.getenv(var, default or f"${{{var}}}")` puts the literal placeholder back into the value. So `if not self.bot_token` in `src/controllers/telegram_bot.py:47` never fires.
- `config/config.yaml` has `${VAR}` placeholders for Instagram, Telegram, Gemini and S3 credentials. It has `["${TELEGRAM_ADMIN_ID}"]` inside a list (line 12) and `${AWS_REGION:us-east-1}` with a default (line 24).
- No `tests/` directory exists on this branch, and there is no pytest config. `pytest>=7.4.3` is already in `requirements.txt`. `src/__init__.py` and `src/utils/__init__.py` are empty, so importing `src.utils.config_loader` needs only `yaml`.
- `src/utils/logger.py` imports `config_loader`. Do NOT import `src.utils.logger` from `config_loader`, because that would be a circular import. Use `logging.getLogger(__name__)`.

## Implementation (src/utils/config_loader.py only)
1. Move `import re` to module level. Compile the pattern once: `_ENV_PATTERN = re.compile(r'\$\{([^:}]+)(?::([^}]*))?\}')`.
2. Rewrite the string branch of `substitute_env_vars` with `_ENV_PATTERN.sub(callback, value)`, so each match is replaced exactly once:
   - If `os.getenv(name)` is not None, use it. This includes set-but-empty values, which stay `""`.
   - Otherwise, if `match.group(2) is not None`, use the default. This covers `${VAR:default}`, and `${VAR:}` gives `""`. The old code treated `${VAR:}` as having no default; this is an intended small change.
   - Otherwise the variable is unresolved. Record the name and mark the whole value as unresolved.
   - If any placeholder in the string is unresolved, return `None` for the whole value, whether the placeholder is the whole value or part of a longer string. Otherwise keep the current `int()` conversion attempt. Strings that contain no placeholder keep exactly their current behaviour, including `int` conversion.
3. In the list branch, drop items whose original value was a string that resolved to `None` because of an unresolved placeholder. Keep YAML `null` items and everything else unchanged. Dict values that are unresolved become `None`; do not drop the key.
4. Report unresolved names without breaking the public signature `substitute_env_vars(value)`:
   - Add an optional keyword parameter, e.g. `_missing: set | None = None`, that collects the names and is threaded through the recursion.
   - `load_config` passes a set and then logs one `logger.warning("Config references unset environment variable(s) with no default: %s", ", ".join(sorted(names)))`. Never log values.
5. Update the docstring: `${VAR}` with VAR unset becomes None; list entries that become None are dropped.
6. Do not change `Config`, `get_config_instance`, `config/config.yaml` or `telegram_bot.py`. Existing `if not ...` checks will now work. Raising an error on missing values is out of scope: many credentials, such as Instagram and S3, are legitimately optional at startup.

## Tests (create tests/test_config_loader.py)
- Use `monkeypatch.setenv`/`delenv(raising=False)` and `tmp_path` for YAML files passed to `load_config(path)`. Do not read the real `config/config.yaml` or `.env`.
- Cover:
  - set `${VAR}`
  - unset `${VAR}` → None, including through `Config(...).get('telegram.bot_token')`
  - unset `${VAR:default}` → default
  - set `${VAR:default}` → env value
  - `${VAR:}` → `""`
  - numeric env value → int
  - embedded placeholder (`"prefix-${VAR}"`) unset → None
  - list with an unset placeholder → item dropped; list with a set placeholder → `[12345]`
  - `caplog` WARNING contains the variable name
  - plain strings and non-string values are unchanged
- Create an empty `tests/__init__.py` only if imports fail without it. `python -m pytest` from the repo root puts the root on `sys.path`.

## Conventions
- Keep the change small and use type hints that match the file's style.
- Do not add dependencies or create docs or notes files.
- You may add a short note about how env placeholders resolve to `.projectos/management/Knowledge/Architecture.md` or `Testing.md`, for example "tests live in tests/, run `python -m pytest -q`". This is optional.

## Human follow-ups
- Start the bot locally once with `TELEGRAM_BOT_TOKEN` unset and confirm the "TELEGRAM_BOT_TOKEN not configured" warning and the new config warning appear.
