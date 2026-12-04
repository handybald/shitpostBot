---
type: knowledge
topic: integrations
project: shitpost-bot
---

# Integrations

This document lists the external services the current code uses (checked in `BOT-012` on 2026-12-04) and records verified integration and licensing constraints from accepted decisions. Env vars are given as names only. Config keys refer to `config/config.yaml`, which `src/utils/config_loader.py` resolves from the environment. `.env` is loaded by python-dotenv in `main.py:20-21`.

## External services inventory (verified against code, BOT-012)

| Service | Used in | Env vars (names only) | Config key | Status / notes |
|---|---|---|---|---|
| Telegram Bot API (python-telegram-bot) | `src/controllers/telegram_bot.py:16-17`, `:44-45`, `:808` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_ID` | `telegram.bot_token`, `telegram.admin_users` (`config.yaml:10-13`) | **Verified**. Admin list `[0]` allows all users (`telegram_bot.py:54-55`). |
| Instagram Graph API (requests) | `src/services/instagram.py:43` base `https://graph.instagram.com/{api_version}` (graph.instagram.com, not graph.facebook.com). Endpoints: `/{user_id}/media` (`:137`), `/{creation_id}` (`:190`), `/{user_id}/media_publish` (`:227`), `/{media_id}` (`:337`) | `IG_USER_ID`, `IG_ACCESS_TOKEN`; `IG_APP_ID`, `IG_APP_SECRET` are declared but unused | `instagram.user_id`, `instagram.access_token`, `instagram.api_version` = `v19.0` (`config.yaml:3-8`) | **Verified**. `from_config` reads only user_id, access_token and api_version (`instagram.py:45-52`). Nothing in `src/` reads `instagram.app_id` / `app_secret`. |
| AWS S3 (boto3) | `src/services/instagram.py:90-110` (upload and presigned URL), called from `src/controllers/orchestrator.py:808-835` | `S3_BUCKET_NAME`, `AWS_REGION`; `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` are not read explicitly | `aws.s3_bucket_name`, `aws.region` (`config.yaml:22-24`); `storage.s3_bucket` / `storage.s3_region` are also declared (`config.yaml:148-151`) | **Verified**: hosts the reel at a presigned public URL for Instagram. **Inferred**: boto3's default credential chain picks up the AWS key variables from the environment. No read of `storage.*` keys was found in `src/`. |
| Google Gemini (`google.genai`) | `src/services/llm_provider.py:120-133`, `:457`, `:495`; `src/services/gemini_content_generator.py:93-103` | `GEMINI_API_KEY` (read via `os.getenv` and through `llm.api_key`) | `llm.provider` = `gemini`, `llm.api_key`, `llm.model` = `gemini-2.5-flash` (`config.yaml:15-18`) | **Verified**. The default provider. The `google-genai` package is not in `requirements.txt`. |
| OpenAI | `src/services/llm_provider.py:41-55`, `:471-480` | `OPENAI_API_KEY` is listed in `.env.example` but not wired | `llm.provider: openai`, `llm.api_key` | **Verified**: used only when `llm.provider` is `openai`, and then gets `llm.api_key`, which config binds to `GEMINI_API_KEY`. Nothing in `src/` calls `os.getenv("OPENAI_API_KEY")`. **Inferred**: the SDK may fall back to its env var only if the passed key is empty. |
| Anthropic | `src/services/llm_provider.py:196-209`, `:483-491` | `ANTHROPIC_API_KEY` is listed in `.env.example` but not wired | `llm.provider: anthropic`, `llm.api_key` | **Verified**: same wiring as OpenAI. **Inferred**: the same possible SDK env fallback. |
| Pexels | `src/services/pexels_downloader.py:29`, `:68` (`https://api.pexels.com/videos/search`); `src/services/content_downloader.py:34`, `:120` | `PEXELS_API_KEY` (not in `.env.example`) | none | **Verified** in code. Legacy: excluded from the new pipeline by DEC-033. |
| Pixabay | `src/services/content_downloader.py:36-46` | `PIXABAY_API_KEY` (not in `.env.example`) | none | **Verified** in code. Legacy: excluded by DEC-033. |
| FFmpeg / ffprobe (local binaries) | `subprocess` in `src/processors/video_generator.py:323-338`, `:356`, `:491-507`, `:522`; `src/processors/quality_checker.py:63-68`; `src/services/instagram.py:56-63` | none | none | **Verified**: `VideoGenerator.generate()` (also reached via `generate_from_combination`, `video_generator.py:423`) invokes the absolute path `/usr/bin/ffmpeg` (`video_generator.py:323`). The other ffmpeg/ffprobe calls use bare names (`video_generator.py:356`, `:491`, `:522`; `quality_checker.py:63`; `instagram.py:59`). **Inferred**: `generate()` needs ffmpeg at `/usr/bin/ffmpeg` specifically, a path that normally does not exist on macOS (Homebrew installs to `/opt/homebrew/bin`); the bare-name calls need the binaries on `PATH`. |

Other environment: `.env.example` lists `ENVIRONMENT`, but nothing in `src/` or `main.py` reads it. **Verified** by grep.

## Verified facts: Remotion licensing

[DEC-035](../Decisions/DEC-035-confirm-remotion-licence-eligibility-for-this-proj.md), accepted on 2026-12-02 for `BOT-014` in `RUN-0027`, selects option A: **the free Remotion licence applies to this project**.

The decision records that Remotion's free licence covers individuals and very small companies, while larger organisations require a paid company licence. Under this accepted confirmation, no company licence purchase is required; E2-5 (`BOT-022`, the fresh Remotion TypeScript renderer) is cleared to proceed.

## Verified facts: excluded media and TTS integrations

Per [DEC-033](../Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md), Pexels, Pixabay, and Jamendo stock-media sourcing and ElevenLabs TTS are excluded from the issue #1 local-generation pipeline. See [Architecture](Architecture.md) for branch supersession and the reference-only v2 boundary.
