# Plan — BOT-012

## Instructions for the developer (manager)

<!-- RUN-0046 · plan · manager · 2026-12-04T00:00:57+00:00 -->

## Acceptance criteria
1. `.projectos/management/Knowledge/Architecture.md` lists the entry point (`main.py` and its CLI modes), every main component under `src/` (controllers, services, processors, database, analytics, utils) and the DB location. Each statement cites a file path (`path` or `path:line`) and is marked **Verified** or **Inferred**.
2. `.projectos/management/Knowledge/Integrations.md` lists every external service the code uses: Telegram, Instagram Graph API, AWS S3, Gemini, OpenAI, Anthropic, Pexels, Pixabay and FFmpeg/ffprobe. Each one gets its env var names (names only, never values or placeholder values), the file where it is used, and a Verified/Inferred label.
3. The existing "Verified facts" sections (DEC-033 renderer/superseded branches in Architecture.md; DEC-035 Remotion licence and excluded media/TTS in Integrations.md) are kept, with their content unchanged. Only the opening sentence "…remains tracked in `BOT-012`" may be reworded.
4. Only those two files change. No code, Tasks/, Decisions/ or other files are touched, and no new files are created.
5. `/Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q` still passes. Project OS runs it; this is docs-only.

## Instructions
Edit both files in place and keep the YAML front matter. Keep the documents short: use tables or bullets. Use the label convention `**Verified** (path:line)` / `**Inferred**`. Re-open each cited file before writing a citation so line numbers are exact. The facts below were inspected by the manager; re-check them.

### Architecture.md — add a section "System map (verified against code, BOT-012)" above the existing DEC-033 section
- **Entry point:** `main.py`. It calls `load_dotenv()` at import. Modes come from argparse: default runs the Telegram bot plus the orchestrator (`run_bot`), `--generate COUNT`, `--analytics [--analytics-days N]`, and `--version`. It loads config through `get_config_instance()` (`src/utils/config_loader.py`) and exits 1 on a config error. Also mention `start_bot.sh` / `install.sh` as launch/setup scripts: Inferred, unless you read them.
- **Controllers:** `src/controllers/orchestrator.py`, `BotOrchestrator`, wires the components at lines ~75–84: ContentSelector, `VideoGenerator.from_config()`, QualityChecker, `InstagramService.from_config()`, GeminiContentGenerator, ContentDownloader, and LLMProvider (confirm). It starts Telegram polling and does the S3 upload/publish flow at ~line 810. `src/controllers/telegram_bot.py`, `TelegramBot`, uses python-telegram-bot and reads `telegram.bot_token` / `telegram.admin_users` from config (line ~44).
- **Services:** `src/services/instagram.py` (InstagramService, S3 presign, ffprobe duration), `llm_provider.py` (CaptionGenerator implementations OpenAI/Gemini/Anthropic/Template, and `LLMProvider.from_config` with Template fallback), `gemini_content_generator.py`, `pexels_downloader.py`, `content_downloader.py`.
- **Processors:** `src/processors/video_generator.py` (FFmpeg via subprocess), `audio_processor.py`, `quality_checker.py` (ffprobe), `content_selector.py`.
- **Analytics:** `src/analytics/performance_analyzer.py`, used by `main.py --analytics`.
- **Utils:** `src/utils/config_loader.py` (`${VAR}` / `${VAR:default}` substitution; per BOT-006 it fails fast on an unset required var), `logger.py`, `datetime_helpers.py`. Config file: `config/config.yaml`.
- **Database:** SQLAlchemy plus SQLite at `sqlite:///./database/bot.db`, a relative path resolved against the process CWD (`src/database/__init__.py:8-9`). WAL mode is enabled and tables are created with `Base.metadata.create_all` in `init_db()`. Models are in `src/database/models.py` and repositories in `src/database/repositories.py`. `config/config.yaml` also has `database.url` with the same value, but `src/database/__init__.py` hardcodes the URL; check whether anything reads `database.url` and label the result. **Alembic:** `alembic` is listed in `requirements.txt`, but the repo has no alembic.ini and no migrations directory. Document it as "dependency declared, no migrations present; schema is created via create_all". Do NOT repeat the task context's claim that Alembic migrations exist.
- **Tests:** only `tests/test_config_loader.py` exists. Mention this in one line, or leave it out; do not edit Testing.md.
- Add one sentence noting that the current code still contains Pexels/Pixabay sourcing (`pexels_downloader.py`, `content_downloader.py`) even though DEC-033 excludes stock media from the new pipeline. This is a fact about the present code, not a direction.

### Integrations.md — add a section "External services inventory (verified against code, BOT-012)" above the existing sections
Use one table with these columns: service | used in | env vars (names only) | config key | status/notes.
- **Telegram Bot API:** `src/controllers/telegram_bot.py`. Env vars `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_ID`, via `config/config.yaml` `telegram.*`.
- **Instagram Graph API:** `src/services/instagram.py`. The base URL is `https://graph.instagram.com/{api_version}` (line ~43); note that it is graph.instagram.com, not graph.facebook.com. `api_version` is `v19.0` in config. Endpoints used: `/{user_id}/media`, `/{creation_id}`, `/{user_id}/media_publish`, and `/{media_id}`. Env vars `IG_USER_ID`, `IG_ACCESS_TOKEN`, `IG_APP_ID`, `IG_APP_SECRET` (config `instagram.*`). Check whether `app_id`/`app_secret` are actually read anywhere in code and label accordingly.
- **AWS S3:** boto3 in `src/services/instagram.py` (~line 90) and the orchestrator (~line 810). It is used to host the video at a presigned public URL for Instagram. Env vars `S3_BUCKET_NAME` and `AWS_REGION` come through config (`aws.*`, `storage.*`). `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` are not read explicitly; **Inferred**: boto3's default credential chain picks them up from the environment.
- **Google Gemini:** `src/services/llm_provider.py` (GeminiGenerator, `from google import genai`) and `src/services/gemini_content_generator.py`. Env var `GEMINI_API_KEY`, read directly via `os.getenv` and also through config `llm.api_key`. Default provider `gemini`, model `gemini-2.5-flash`. Note that the `google-genai` package is NOT in `requirements.txt`.
- **OpenAI** and **Anthropic:** `src/services/llm_provider.py`. They are used only when `llm.provider` is `openai`/`anthropic`. `.env.example` lists `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`, but `LLMProvider.from_config` passes `llm.api_key`, which `config.yaml` binds to `${GEMINI_API_KEY}`, and no `os.getenv("OPENAI_API_KEY"/"ANTHROPIC_API_KEY")` exists in `src/`. Document this as a verified discrepancy; any SDK fallback to environment variables is Inferred and should be labelled that way.
- **Pexels:** `src/services/pexels_downloader.py` (`https://api.pexels.com/videos/search`) and `content_downloader.py`. Env var `PEXELS_API_KEY`, which is NOT in `.env.example`. Mark it as legacy/excluded per DEC-033.
- **Pixabay:** `src/services/content_downloader.py`. Env var `PIXABAY_API_KEY`, which is NOT in `.env.example`. Legacy/excluded per DEC-033.
- **FFmpeg / ffprobe (local binaries):** called via `subprocess` in `src/processors/video_generator.py`, `src/processors/quality_checker.py` and `src/services/instagram.py`. No env vars; the binaries must be on PATH (Inferred).
- **Other env:** `ENVIRONMENT` (in `.env.example`). Check whether code reads it and label accordingly. `.env` is loaded by python-dotenv in `main.py`.

Never copy values from `.env.example` or any `.env`, including placeholders such as "your_..._here". Write names only.

### Report in your structured result
- Add a `verification` item for each acceptance criterion, with evidence such as the section headings added and examples of citations.
- Add `findings` (severity low/info) for these discrepancies: Alembic declared but no migrations; google-genai missing from requirements; OPENAI/ANTHROPIC env vars not wired; PEXELS/PIXABAY keys missing from `.env.example`; DB URL hardcoded versus `config database.url`. Do not fix them; they are out of scope.
