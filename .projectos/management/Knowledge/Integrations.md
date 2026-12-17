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
| fal.ai (`fal-client>=0.5.0`, lazy import) | `src/assets/ai_video_provider.py` | `FAL_KEY` (environment only; CLI loads `.env`) | `assets.ai_video.*` | BOT-034: `kling/v4.5-preview/text-to-video`, 5/10 s, 9:16. Explicit paid opt-in via `--allow-paid-video` or `AI_VIDEO_ALLOW_PAID=true`; default $2 cap. Cached clips require neither key nor opt-in. No live call validated in implementation. |
| Telegram Bot API (python-telegram-bot) | `src/controllers/telegram_bot.py:16-17`, `:44-45`, `:808` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_ID` | `telegram.bot_token`, `telegram.admin_users` (`config.yaml:10-13`) | **Verified**. Admin list `[0]` allows all users (`telegram_bot.py:54-55`). |
| Instagram Graph API (requests) | `src/services/instagram.py` (`InstagramService`) default base `https://graph.facebook.com/{api_version}` (Instagram API with Facebook Login; legacy `https://graph.instagram.com` selectable for plain publishing only). Endpoints: `/{page_id}` and `/me/accounts` (Page IG user ID resolution), `/ig_audio` (Audio API search/trending), `/{user_id}` (preflight), `/{user_id}/media` (with optional `audio_configuration`), `/{creation_id}`, `/{user_id}/media_publish`, `/{media_id}` | `IG_USER_ID`, `FB_PAGE_ID`, `IG_ACCESS_TOKEN`, `INSTAGRAM_API_VERSION`, `INSTAGRAM_GRAPH_BASE_URL`; `IG_APP_ID`, `IG_APP_SECRET` are declared but unused | `instagram.user_id`, `instagram.page_id`, `instagram.access_token`, `instagram.api_version` = `v22.0`, `instagram.graph_base_url` = `https://graph.facebook.com` (`config.yaml:3-18`) | **Verified** (`BOT-033`). `from_config` reads `user_id`, `page_id`, `access_token`, `api_version`, and `graph_base_url`. Page lookup, `/ig_audio`, and Reels `audio_configuration` require Facebook Login (`graph.facebook.com`) and fail fast on `graph.instagram.com`. Nothing in `src/` reads `instagram.app_id` / `app_secret`. |
| AWS S3 (boto3) | `src/services/instagram.py:90-110` (upload and presigned URL), called from `src/controllers/orchestrator.py:808-835` | `S3_BUCKET_NAME`, `AWS_REGION`; `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` are not read explicitly | `aws.s3_bucket_name`, `aws.region` (`config.yaml:22-24`); `storage.s3_bucket` / `storage.s3_region` are also declared (`config.yaml:148-151`) | **Verified**: hosts the reel at a presigned public URL for Instagram. **Inferred**: boto3's default credential chain picks up the AWS key variables from the environment. No read of `storage.*` keys was found in `src/`. |
| Google Gemini (`google.genai`) | `src/services/llm_provider.py:120-133`, `:457`, `:495`; `src/services/gemini_content_generator.py:93-103` | `GEMINI_API_KEY` (read via `os.getenv` and through `llm.api_key`) | `llm.provider` = `gemini`, `llm.api_key`, `llm.model` = `gemini-2.5-flash` (`config.yaml:15-18`) | **Verified**. The default provider. The `google-genai` package is not in `requirements.txt`. |
| OpenAI | `src/services/llm_provider.py:41-55`, `:471-480` | `OPENAI_API_KEY` is listed in `.env.example` but not wired | `llm.provider: openai`, `llm.api_key` | **Verified**: used only when `llm.provider` is `openai`, and then gets `llm.api_key`, which config binds to `GEMINI_API_KEY`. Nothing in `src/` calls `os.getenv("OPENAI_API_KEY")`. **Inferred**: the SDK may fall back to its env var only if the passed key is empty. |
| Anthropic | `src/services/llm_provider.py:196-209`, `:483-491` | `ANTHROPIC_API_KEY` is listed in `.env.example` but not wired | `llm.provider: anthropic`, `llm.api_key` | **Verified**: same wiring as OpenAI. **Inferred**: the same possible SDK env fallback. |
| FFmpeg / ffprobe (local binaries) | `subprocess` in `src/processors/video_generator.py:323-338`, `:356`, `:491-507`, `:522`; `src/processors/quality_checker.py:63-68`; `src/services/instagram.py:56-63`; `src/rendering/quality_gate.py` | `FFMPEG_BIN`, `FFPROBE_BIN` (via `resolve_executable`) | `tools.ffmpeg_bin`, `tools.ffprobe_bin` | **Verified**: `quality_gate.py` (and `quality_checker.py`) resolves `ffprobe`/`ffmpeg` via `src/utils/executables.py:resolve_executable` (`quality_gate.py` runs `ffprobe` metadata probe and `ffmpeg -af ebur128=peak=true`). Earlier legacy notes (`BOT-012`): `VideoGenerator.generate()` previously hardcoded `/usr/bin/ffmpeg` and bare names elsewhere. |

Other environment: `.env.example` lists `ENVIRONMENT`, but nothing in `src/` or `main.py` reads it. **Verified** by grep.

## Instagram API with Facebook Login & Audio API (owner setup)

Publishing with the Instagram Audio API (`/ig_audio` search/trending and `audio_configuration` on Reels containers) requires the **Instagram API with Facebook Login** (`https://graph.facebook.com`). The legacy Instagram Login host (`https://graph.instagram.com`) does not support Page user ID resolution or the Audio API and fails fast with `InstagramUnsupportedFeatureError` if those operations are called.

Owner manual setup steps (credentials are owner-provided only; never commit tokens or secrets):

1. **Instagram Business or Creator account**: Convert the target Instagram account to a Professional account (**Business** or **Creator**). Personal accounts are not supported by the publishing or Audio APIs.
2. **Linked Facebook Page**: Create or select a Facebook Page where the owner has **full control / Admin task permissions**, and link the Instagram Business or Creator account to that Facebook Page in Instagram / Meta Business Suite settings.
3. **Meta App & permissions**: In Meta for Developers, configure a Meta App with **Instagram API with Facebook Login** (Facebook Login for Business) and grant:
   - `instagram_basic` — read Instagram profile and account metadata.
   - `instagram_content_publish` — create Reels containers (including `audio_configuration`) and publish media.
   - `pages_show_list` — list Facebook Pages via `/me/accounts` and resolve the linked `instagram_business_account` ID (`pages_read_engagement` may also be required by Meta's Page Graph API depending on app configuration).
   - Note: Meta App Review is required before publishing on behalf of accounts outside the app's **Admins / Developers / Testers** roles.
4. **Access token & local `.env` configuration**:
   - Generate a Facebook Login User Access Token with the permissions above and exchange it for a **long-lived** token.
   - Store the token only in local `.env` or the OS credential store (never commit `.env` or secret values).
   - Set `IG_ACCESS_TOKEN` and either `IG_USER_ID` (the Page-linked IG Business/Creator ID) or `FB_PAGE_ID` (so `InstagramService` resolves and caches `user_id` automatically via `GET /{page_id}?fields=instagram_business_account`).
   - Optional overrides: `INSTAGRAM_API_VERSION` (defaults to `v22.0`; raise if Meta requires a newer Graph API version for `/ig_audio` or `audio_configuration`) and `INSTAGRAM_GRAPH_BASE_URL` (defaults to `https://graph.facebook.com`; only set `https://graph.instagram.com` for legacy Instagram Login publishing without Audio API).

## Verified facts: Remotion licensing

[DEC-035](../Decisions/DEC-035-confirm-remotion-licence-eligibility-for-this-proj.md), accepted on 2026-12-02 for `BOT-014` in `RUN-0027`, selects option A: **the free Remotion licence applies to this project**.

The decision records that Remotion's free licence covers individuals and very small companies, while larger organisations require a paid company licence. Under this accepted confirmation, no company licence purchase is required; E2-5 (`BOT-022`, the fresh Remotion TypeScript renderer) is cleared to proceed.

## Verified facts: excluded media and TTS integrations

Per [DEC-033](../Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md), Pexels, Pixabay, and Jamendo stock-media sourcing and ElevenLabs TTS are excluded from the issue #1 local-generation pipeline. See [Architecture](Architecture.md) for branch supersession and the reference-only v2 boundary.
