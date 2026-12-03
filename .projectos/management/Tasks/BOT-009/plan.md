# Plan — BOT-009

## Instructions for the developer (manager)

<!-- RUN-0041 · plan · manager · 2026-12-03T01:06:25+00:00 -->

## Acceptance criteria
1. Every repository file or directory path mentioned in README.md (Markdown links, code blocks, commands, architecture listings, project tree) exists in `git ls-files` or is a directory that contains tracked files. Runtime paths created at runtime are the only exception, and each one must be marked as auto-created (`database/bot.db`, `logs/`, `data/`, `.env`, which is created by copying `.env.example`).
2. README.md no longer mentions any of these: `migrate_legacy_data.py`, `SETUP_GUIDE.md`, `PHASE1_COMPLETE.md`, `IMPLEMENTATION_STATUS.md`, `storage.py`, `content_sources.py`, `metrics_collector.py`, `tests/unit/test_content_selector.py`, `uploadToInstagram.py`, `generateVideo.py`, `shitPostBot1`.
3. README.md contains no "Coming Soon", "Phase N" status or unchecked roadmap items for features that already exist. The existing features are: video generation (`src/processors/video_generator.py`), LLM captions (`src/services/llm_provider.py`, `src/services/gemini_content_generator.py`), S3 upload plus presigned URLs (`s3_upload_and_presign` in `src/services/instagram.py`), the Telegram bot (`src/controllers/telegram_bot.py`), the orchestrator/scheduler (`src/controllers/orchestrator.py`) and the performance analyzer (`src/analytics/performance_analyzer.py`).
4. The Prerequisites/Installation section lists FFmpeg as a required system dependency, with install hints (`brew install ffmpeg` / `sudo apt-get install ffmpeg`). It also states the Python version: **Python 3.9 or newer is required** (numpy>=1.26.2 and pandas>=2.1.3 in requirements.txt need ≥3.9), and **Python 3.12 is the recommended target** (accepted decision DEC-034). Replace the current "Python 3.8+".
5. Only README.md is modified.

## Facts established during planning (verified in this checkout)
- Tracked top-level files: `.env.example`, `README.md`, `START_HERE.md`, `config/config.yaml`, `generate_test_assets.py`, `install.sh`, `main.py`, `quick_setup.py`, `requirements.txt`, `seed_database.py`, `setup_credentials.py`, `start_bot.sh`, `validate_deployment.py`.
- `src/` contents:
  - `agents/__init__.py`, which is empty apart from the init file
  - `analytics/performance_analyzer.py`
  - `controllers/orchestrator.py`, `controllers/telegram_bot.py`
  - `database/{__init__,models,repositories}.py`
  - `processors/{audio_processor,content_selector,quality_checker,video_generator}.py`
  - `services/{content_downloader,gemini_content_generator,instagram,llm_provider,pexels_downloader}.py`
  - `utils/{config_loader,datetime_helpers,logger}.py`
- There is **no `tests/` directory**.
- `src/database/models.py` defines 11 tables, not 9: Video, Music, Quote, GeneratedReel, ScheduledPost, PublishedPost, PostMetrics, ContentCalendar, ScheduleConfig, Job, AgentLog.
- `src/database/repositories.py` has 10 repositories: Video, Music, Quote, GeneratedReel, ScheduledPost, PublishedPost, PostMetrics, ContentCalendar, Job, ScheduleConfig.
- The default LLM provider in `config/config.yaml` is `gemini` (`gemini-2.5-flash`). openai and anthropic are the alternatives.
- `main.py` CLI:
  - no args → runs the bot
  - `--generate N` → generates N reels and exits
  - `--analytics [--analytics-days D]` → shows the analytics report
  - `--version` → shows the version and exits
- Telegram commands registered in `telegram_bot.py` (around line 1190): `/start /help /status /generate /queue /schedule /approve /reject /analytics /insights /top /deleteschedule /schedulepreview /preview /post_now /reschedule /calendar /approve_at /set_schedule /get_schedule`.
- The existing setup path is `./install.sh`, then `./start_bot.sh`, as described in `START_HERE.md`. `init_db` and `get_session` exist in `src/database/__init__.py`. `get_config` exists in `src/utils/config_loader.py`.

## Changes to README.md (only this file)
1. **Features**: replace the Phase 1–5 blocks with one "Features" list of what exists today, using the facts above. Don't claim behaviour you haven't confirmed in code. For example, call "self-learning" what it is: `calculate_recommended_weights` in the performance analyzer. Remove "Data Migration – import legacy ledger.jsonl" because no migration script exists.
2. **Prerequisites**:
   - Python ≥3.9, 3.12 recommended (DEC-034)
   - FFmpeg (required, with install hints)
   - Instagram Business account and token
   - an LLM API key (Gemini by default; OpenAI or Anthropic optional)
   - a Telegram bot token
3. **Installation**:
   - Replace `cd shitPostBot1` with "cd into the repository root".
   - Recommend `./install.sh`, or the manual route: `python3 -m venv .venv`, `pip install -r requirements.txt`, `cp .env.example .env`, edit `config/config.yaml`, then the `init_db` one-liner.
   - Delete the `migrate_legacy_data.py` step.
   - Add a Run section: `./start_bot.sh` or `python3 main.py`, plus the `main.py` flags listed above.
   - Point to `START_HERE.md` (it exists) for the step-by-step guide.
4. **Documentation section**: remove the three dead links. Link only to existing files: `START_HERE.md`, `config/config.yaml`, `.env.example`.
5. **Architecture**: list the real modules with their real paths under `src/` (as above). Remove `storage.py`, `content_sources.py` and `metrics_collector.py`. Note that S3 upload lives in `src/services/instagram.py`. Remove "(Phase N)" tags.
6. **Database Schema**: change "9 tables" to the 11 real tables. Add one-line entries for ScheduleConfig, Job and AgentLog, or just list them by name. Don't invent column details. If you add columns, copy them from `models.py`.
7. **Configuration example**: make the `llm` block match `config/config.yaml` (`provider: "gemini"`, `model: "gemini-2.5-flash"`). Check the other keys shown against `config/config.yaml` and fix any that don't match.
8. **Workflow**: replace the "Current / Coming Soon" lists with the real flow: select content → generate video → caption → Telegram preview/approve → scheduled publish → metrics/analytics.
9. **Project Structure tree**:
   - Replace `shitPostBot1/` with a neutral root.
   - Drop the "(Phase N)" comments.
   - Mark `src/agents/` as a placeholder package.
   - Mark `database/bot.db`, `logs/` and `data/` as created at runtime.
10. **Running Tests**: there is no `tests/` directory. Replace the section with one sentence saying no test suite is checked in yet. Remove the `tests/unit/test_content_selector.py` reference. Keep the Code Quality commands (black, flake8 and isort are in requirements.txt).
11. **Support section**: remove the references to the three missing docs. Point to `START_HERE.md` and the Troubleshooting section instead.
12. **Roadmap and the closing "Status: Phase 1 & 2 Complete" block**: delete them. Don't add a new roadmap.
13. **Performance and Security sections**: leave them as they are, except for any wording that names missing files. Keep the License section.

Keep the existing tone and emoji headings. Keep the README concise. Do not create any new files.

## Verification evidence to report (in the structured `verification` result)
- Paste the output of a check over the edited README showing that every path-like token (Markdown link targets, and tokens ending in `.py`, `.md`, `.sh`, `.yaml`, `.txt`, `.example`, or containing `src/`) is in `git ls-files` or is an explicitly marked runtime path. One way to do it: extract the tokens with grep, then compare them against `git ls-files`.
- Paste the output of `grep -nE 'migrate_legacy_data|SETUP_GUIDE|PHASE1_COMPLETE|IMPLEMENTATION_STATUS|storage\.py|content_sources|metrics_collector|Coming Soon|shitPostBot1|tests/unit' README.md`. It must return nothing.
- Quote the Prerequisites lines that mention FFmpeg and Python 3.9+/3.12.
- Paste `git status --porcelain`, showing that only README.md changed.

## Human follow-ups (not for the Developer)
- `install.sh` still says "Python 3.8+" and doesn't enforce a minimum version. Aligning it with DEC-034 is a code change and out of scope here.
