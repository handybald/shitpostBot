---
type: knowledge
topic: architecture
project: shitpost-bot
---

# Architecture

This document maps the current code (checked in `BOT-012` on 2026-12-04) and records verified architectural constraints from accepted decisions. Labels: **Verified** (path:line) means the statement was read in code; **Inferred** means it was not confirmed in code.

## System map (verified against code, BOT-012)

### Entry point

- `main.py` is the CLI entry point. It loads `.env` with python-dotenv at import time. **Verified** (`main.py:20-21`)
- argparse modes. **Verified** (`main.py:103-129`, dispatch `main.py:148-167`):
  - no flags (the default): `run_bot()` creates the DB, `TelegramBot` and `BotOrchestrator`, then awaits `orchestrator.start()` (`main.py:44-62`)
  - `--generate COUNT` generates N reels and exits
  - `--analytics [--analytics-days N]` prints a `PerformanceAnalyzer` report (default 7 days; `main.py:82-89`)
  - `--version` prints the version and exits (`main.py:133-136`)
- Config loads through `get_config_instance()`. Any exception exits with code 1. **Verified** (`main.py:139-145`). Startup calls `ensure_runtime_dirs(config)` (creating configured output roots without creating `asset_root`) before running work on both `--render-local` and normal paths (BOT-031). If DB setup fails, the process also exits 1. **Verified** (`main.py:32-41`)
- `start_bot.sh`, `install.sh`, `quick_setup.py`, `setup_credentials.py` and `validate_deployment.py` are root-level launch, setup and check scripts. **Inferred** from their names only; not read.

### Components (`src/`)

| Area | File / class | Role | Label |
|---|---|---|---|
| Controller | `src/controllers/orchestrator.py` `BotOrchestrator` | Wires the services in `start()`: ContentSelector, `VideoGenerator.from_config()`, QualityChecker, `InstagramService.from_config()`, `LLMProvider.from_config()`, GeminiContentGenerator, AssetProviderRegistry and `render_plan` (BOT-026). Runs APScheduler `AsyncIOScheduler` jobs and starts Telegram polling. | **Verified** (`orchestrator.py:16-20`, `:56-59`, `:75-84`, `:96-103`) |
| Controller | `orchestrator.py` publish flow | Reads `aws.s3_bucket_name` / `aws.region`, uploads to S3 and presigns via `InstagramService.s3_upload_and_presign`, then publishes through the Graph API | **Verified** (`orchestrator.py:808-835`) |
| Controller | `src/controllers/telegram_bot.py` `TelegramBot` | python-telegram-bot `Application`. Reads `telegram.bot_token` and `telegram.admin_users`. Admin list `[0]` allows all users. | **Verified** (`telegram_bot.py:16-17`, `:44-57`, `:808`) |
| Service | `src/services/instagram.py` `InstagramService` | Graph API container/publish calls, S3 upload and presign (boto3), ffprobe duration | **Verified** (`instagram.py:43`, `:56-63`, `:69-110`) |
| Service | `src/services/llm_provider.py` | `CaptionGenerator` implementations: OpenAI, Gemini, Anthropic, Template. `LLMProvider.from_config` picks one by `llm.provider` and uses a Template fallback. | **Verified** (`llm_provider.py:27`, `:41`, `:120`, `:196`, `:268`, `:374-508`) |
| Service | `src/services/gemini_content_generator.py` `GeminiContentGenerator` | Gemini (`google.genai`) content suggestions | **Verified** (`gemini_content_generator.py:51`, `:93-103`) |
| Processor | `src/processors/video_generator.py` `VideoGenerator` | Builds reels with `ffmpeg`/`ffprobe` via `subprocess`; `generate()` hardcodes `/usr/bin/ffmpeg`, other calls use bare names | **Verified** (`video_generator.py:14`, `:323-338`, `:491-507`) |
| Processor | `src/processors/quality_checker.py` `QualityChecker` | Probes output with `ffprobe` (default duration window 10.0-15.0 s) | **Verified** (`quality_checker.py:25-33`, `:63-68`) |
| Rendering | `src/rendering/quality_gate.py` `validate_reel` | Hard pass/fail quality gate using `ffprobe` and `ffmpeg -af ebur128=peak=true` (via `resolve_executable`): enforces 1080x1920, 30/1 fps, h264/aac, 10.0-15.0 s within +/-1/30 s of plan, -14.0 LUFS +/-1.5 (silence `-inf` fails per DEC-042), true peak <= -1.0 dBTP. Enforced by `render_plan` in the orchestrator ContentPlan pipeline (BOT-026). | **Verified** (`quality_gate.py`) |
| Renderer (`renderer/`, BOT-022) | `renderer/src/Root.tsx`, `ReelComposition.tsx`, `src/lib/{timeline,motion,grades,captions}.ts` | Fresh Remotion 4.0.500 TypeScript composition `Reel` consuming `{plan, captions?, maxWordsPerLine?}`; local assets resolve via `--public-dir=<ASSET_ROOT>` and `staticFile(asset_path)` (URLs, absolute paths, and `..` segments are rejected). Outputs 1080x1920, 30 fps, H.264 (`yuv420p`) / AAC with exact `planFrameCount(plan)` frames, cover-fit framing, deterministic motion presets, transitions (`cut`/`fade`/`flash`), color grades, and safe-area overlays/captions. | **Verified** (`renderer/src/`) |
| Processor | `src/processors/audio_processor.py` `AudioProcessor` | Music analysis with librosa/numpy (optional imports). Exported from the package, but no use outside it was found. | **Verified** (`audio_processor.py:15-20`, `src/processors/__init__.py:5`) |
| Processor | `src/processors/content_selector.py` `ContentSelector` | Picks video, music and quote combinations from the DB repositories | **Verified** (`content_selector.py:10`, `:30`) |
| Analytics | `src/analytics/performance_analyzer.py` `PerformanceAnalyzer` | Engagement analysis, used by `main.py --analytics` | **Verified** (`performance_analyzer.py:27`, `main.py:89`) |
| Utils | `src/utils/config_loader.py` | Loads `config/config.yaml` and substitutes `${VAR}` / `${VAR:default}`. An unset variable with no default makes the value `None` (and drops it from lists), and the loader logs a warning listing the missing names. It does not raise. | **Verified** (`config_loader.py:10-11`, `:15-40`, `:61-78`) |
| Utils | `src/utils/logger.py`, `src/utils/datetime_helpers.py` | Logging and date helpers | **Verified** (files exist) |
| Agents | `src/agents/__init__.py` | Empty package | **Verified** |

### Database

- SQLAlchemy with SQLite at `sqlite:///./database/bot.db`. The URL is hardcoded in code, and the relative path resolves against the process working directory. **Verified** (`src/database/__init__.py:8`)
- `init_db()` creates any missing parent directory for file-backed SQLite URLs (BOT-031), turns on WAL mode, creates tables with `Base.metadata.create_all`, and runs pending Alembic migrations. **Verified** (`src/database/__init__.py`)
- `get_session()` with no argument reuses one process-wide engine/sessionmaker, created lazily and thread-safely by `get_engine()`, which runs `init_db()` (create_all + migrations) once per process. `main.py` `setup_database()` initialises it at startup. **Verified** (BOT-008).
- Models are in `src/database/models.py` (Video, Music, Quote, GeneratedReel, ScheduledPost, PublishedPost, PostMetrics, ContentCalendar, ScheduleConfig, Job, AgentLog). Repositories are in `src/database/repositories.py`. **Verified**
- `config/config.yaml:155-156` declares `database.url` with the same value, but nothing in `src/` or `main.py` reads it. **Verified** by grep
- Alembic revision 0003 adds ContentPlan ID/JSON and nullable legacy video/music FKs. Unstamped databases are detected as 0001/0002/0003 and always upgraded after stamping; downgrade refuses NULL-FK reels. **Verified** (`src/database/migrations.py`, `alembic/versions/0003_content_plan_reels.py`, BOT-026)

### Tests

- The only test module is `tests/test_config_loader.py`. **Verified**
- Renderer unit tests live in `renderer/test/{timeline,motion,captions}.test.ts` (run with `npm --prefix renderer test`), plus the smoke render check `npm --prefix renderer run render:smoke`. **Verified** (`renderer/package.json`)

### Note on legacy stock-media code

BOT-027 deleted `src/services/content_downloader.py` and `src/services/pexels_downloader.py` per DEC-033. `tests/unit/test_no_stock_downloaders.py` guards against stock-downloader imports, source references, and runtime module loading. **Verified** (BOT-027).

## Verified facts: renderer direction and superseded branches

[DEC-033](../Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md), accepted on 2026-12-02 for `BOT-014` in `RUN-0027`, supersedes both:

- [DEC-026](../Decisions/DEC-026-which-render-pipeline-should-become-the-basis-for-.md), option C: adopt `feature/reel-composer-v2` with optional ElevenLabs voiceover and a text-only fallback.
- [DEC-027](../Decisions/DEC-027-what-should-happen-to-branch-claude-other-code-cha.md), option A: close the claude branch as replaced and carry optional `PEXELS_API_KEY` setup/validation hints into `BOT-B`.

The accepted direction is to re-implement the renderer fresh per issue #1 using local Apple-Silicon providers, Remotion, and FFmpeg. Stock footage APIs and ElevenLabs are forbidden. `BOT-013`'s `BOT-B` and `BOT-D` are cancelled; E2 proceeds without Pexels or ElevenLabs code landing.

Both branches are closed as superseded: **do not merge, do not delete; retain untouched on the remote**.

- `origin/feature/reel-composer-v2`: reference-only, subject to the boundary below.
- `origin/claude/other-code-chats-visibility-tu3uhe`: do not port its `PEXELS_API_KEY` setup/validation hints.

### Reference-only boundary for reel-composer-v2

Allowed as reference only during fresh renderer work in `BOT-022`:

- CVE-patched Remotion version pin (no version number is asserted here).
- Caption line utilities / caption utilities.

Explicitly excluded: **do not port or merge**:

- Pexels, Pixabay, and Jamendo stock footage/audio sourcing, including `PEXELS_API_KEY` setup/validation hints.
- ElevenLabs voiceover / TTS integration.
- The v2 Gemini stock-footage quality check (footage QC).

## Single-shot video (BOT-034; DEC-130, DEC-131, DEC-132)

`ContentPlan` permits 1–4 scenes, with backward-compatible `caption_style` (`default` or `edit`) and optional 1–6 `punchline_words`. `generate_single_shot_plan()` requests one continuous 10 s camera shot. `src/assets/ai_video_provider.py` supplies opt-in Kling video with content-addressed, probed cache entries and portable cost metadata. The SDK is imported lazily.

Remotion edit captions use the system Impact CSS stack (no bundled font), a top-safe-area hook from 0.05 s and hard-cut centred words over the final 3.5 s. A single local/ai_video clip with embedded audio may omit music per DEC-130; preflight probes for audio. Remotion unmutes the clip only without music or voiceover. Mastering targets -14 LUFS / -1.5 dBTP; the existing strict quality gate remains -14 ±1.5 LUFS and ≤ -1 dBTP, rejecting missing or silent audio.

## Line-derived scene images (BOT-036)

Multi-scene Gemini plans (not single-shot / `scene_count == 1`) must return a top-level `visual_anchor` (`subject`, `palette`, `lighting`, `style`, persisted as optional `ContentPlan.visual_anchor`) and per scene a non-null `on_screen_text` plus planner-only `line_keywords`. `GeminiContentGenerator` validates that each `visual_prompt` depicts its line and asks for no text (`src/content_plan/image_prompts.py`), retrying with feedback. It then appends the shared anchor clause to every prompt. `MFluxImageProvider.build_prompts` adds a no-text clause and negative terms, configurable via `assets.mflux.forbid_text` (`MFLUX_FORBID_TEXT`, default true), `no_text_positive` and `no_text_negative`. `scripts/eval_scene_prompts.py` prints an offline, deterministic prompt-vs-line table for 5 fixture plans. **Verified** (BOT-036)
