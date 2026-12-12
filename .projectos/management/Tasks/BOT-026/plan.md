# Plan — BOT-026

## Instructions for the developer (manager)

<!-- RUN-0086 · plan · manager · 2026-12-11T22:38:17+00:00 -->

## Acceptance criteria
1. `src/controllers/orchestrator.py` has no imports of, or references to, `ContentDownloader` / `content_downloader`. Check: `grep -n -i "contentdownloader\|content_downloader" src/controllers/orchestrator.py` prints nothing.
2. New Alembic revision `alembic/versions/0003_content_plan_reels.py` (revision "0003", down_revision "0002") uses `op.batch_alter_table("generated_reels")` to add the nullable `content_plan_id` and `content_plan_json` columns and to make `video_id` and `music_id` nullable. A test on a file-backed SQLite DB that already holds rows in generated_reels, scheduled_posts, videos, music and quotes runs `upgrade head`, then `downgrade -1`, then `upgrade head` again. Row counts in every table must match after each step, and the columns and nullability must be what the test expects.
3. A test shows that `run_migrations()` on an unstamped DB at the 0002 schema (scheduled_posts.claimed_at present, generated_reels.content_plan_id missing) ends up with `alembic_version == "0003"` and the new generated_reels columns present. It must not be head-stamped without the DDL running.
4. Unit tests call the Telegram `/queue`, `/preview`, `/schedulepreview` and preview-button handlers with a reel whose `video`, `music` and `quote` are None, whose `content_plan_json` is set and whose `quality_score` is None. Each handler replies with a ContentPlan summary (plan_id, scene count, duration, hook) and raises no AttributeError or TypeError. Legacy reels still show Video/Music/Quote lines.
5. Orchestrator unit tests (fake Gemini generator, fake asset registry, monkeypatched `render_plan`, no network, no mflux/ffmpeg/node) show that the new plan pipeline persists a `GeneratedReel` with `video_id`/`music_id`/`quote_id` None, `content_plan_id == plan.plan_id`, `content_plan_json` holding the rendered plan, and `output_path` equal to the render result's video path. Test the failure paths too: no music track found, `RenderError`, and `QualityGateError`. Each must skip the reel without creating a row and must send a Telegram error notification.
6. `python -m pytest -q tests` exits 0, including all existing scheduler, migration and Telegram tests.

## Context (verified)
- The `feature/issue-2-reliable-scheduler` prerequisite is already merged into this branch (`git merge-base --is-ancestor` succeeded).
- `orchestrator.py:38` imports `ContentDownloader`, `:87` instantiates it in `start()`, and it is called at `:348` (`generate_content`, AI branch) and `:607` (`generate_two_part_content`).
- `models.py:84-85`: `GeneratedReel.video_id` and `music_id` are `nullable=False`. `quote_id` is already nullable.
- `migrations.py:82-88` stamps an unstamped DB that has `claimed_at` straight to `head`, so it would skip 0003.
- Unsafe Telegram dereferences at current line numbers: `telegram_bot.py:351-353` (queue), `392-394` (preview), `712-714` (schedulepreview), `836-838` and `875-877` (button_preview video branch and text fallback). `reel.quality_score:.2f` is also formatted in these handlers and fails on None.
- Pieces to reuse:
  - `GeminiContentGenerator.generate_content_plan(theme, language, *, default_asset_source="mflux", asset_root=...)` returns a `ContentPlan` in which every `asset_path`/`music_path` is null (`gemini_content_generator.py:175`, prompt at `:438-460`).
  - `src.assets.registry.create_default_registry(asset_root=..., config=...)` and `AssetProviderRegistry.acquire_for_plan(plan)` return a `list[ResolvedAsset]` in scene order, with `.relative_path` relative to asset_root.
  - `src.rendering.render_plan(plan, config=..., asset_root=...)` returns `RenderResult(video_path, metadata_path, metadata, gate)` and raises `RenderError` / `QualityGateError`. It requires `plan.music_path` (DEC-042) and every scene's `asset_path`, given relative to asset_root.
  - `src.utils.paths.asset_root(config)` gives the asset root. Its layout puts music under `<ASSET_ROOT>/music/` (Runbooks/local-render.md).

## Implementation

### 1. Model (`src/database/models.py`)
- `video_id`: `nullable=True`. `music_id`: `nullable=True`. Add a short comment: legacy stock FKs, None for ContentPlan reels.
- Add `content_plan_id = Column(String(128), nullable=True)`. This matches the renderer's plan_id regex, which caps at 128 characters.
- Add `content_plan_json = Column(Text, nullable=True)`. It stores the JSON-serialised rendered ContentPlan.
- No other schema changes.

### 2. Alembic `alembic/versions/0003_content_plan_reels.py`
- Copy the docstring and header style of `0002_scheduled_post_state_machine.py`.
- `upgrade()`: inside `with op.batch_alter_table("generated_reels", schema=None) as batch_op:`
  - add `content_plan_id` as `sa.String(128)`, nullable
  - add `content_plan_json` as `sa.Text()`, nullable
  - `batch_op.alter_column("video_id", existing_type=sa.Integer(), nullable=True)`
  - the same `alter_column` call for `music_id`
- `downgrade()`: stay non-destructive.
  - First run `SELECT COUNT(*) FROM generated_reels WHERE video_id IS NULL OR music_id IS NULL` through `op.get_bind()`. If the count is above 0, raise `RuntimeError` with a clear message: the downgrade is refused because ContentPlan reels exist, and no rows are deleted.
  - Otherwise, in one batch block, drop both new columns and set `video_id`/`music_id` back to `nullable=False` (pass `existing_type`).
- Do not modify `alembic/env.py`.

### 3. `src/database/migrations.py`
- Rewrite the "unstamped but has tables" branch so it detects the current schema revision and then always calls `_upgrade_to_head(engine)`:
  - `claimed_at` missing from scheduled_posts → stamp `"0001"`
  - `claimed_at` present and `content_plan_id` missing from generated_reels (or no generated_reels table) → stamp `"0002"`
  - both present → stamp `"0003"`
- Leave these paths as they are:
  - fresh DB (no scheduled_posts before create_all): `_stamp(engine, "head")`
  - already-tracked DB: `_upgrade_to_head`
- Put the detection in a small helper such as `_detect_unstamped_revision(inspector) -> str`.
- Update the module docstring to describe the new cases.
- Keep the code idempotent.

### 4. Orchestrator (`src/controllers/orchestrator.py`)
- Remove the `ContentDownloader` import and the instantiation in `start()`.
- In `start()`, add `self.asset_registry = create_default_registry(asset_root=asset_root(self.config), config=self.config)`. Import `create_default_registry` from `src.assets.registry`, and `render_plan`, `RenderError` and `QualityGateError` from `src.rendering`.
- Add a private helper `_select_music_track(self, plan) -> str`. It lists audio files (`.mp3`, `.m4a`, `.aac`, `.wav`, `.flac`) directly under `asset_root(self.config) / "music"`, sorts them by name, picks one deterministically with `files[plan.seed % len(files)]`, and returns the asset-root-relative POSIX path, e.g. `music/foo.mp3`. If there are none, raise `RenderError("No local music track found under <asset_root>/music (required by DEC-042)")`.
- Add `async def _generate_plan_reel(self, index, count, theme) -> Optional[Dict]`:
  1. `plan = self.gemini_generator.generate_content_plan(theme=theme, asset_root=asset_root(self.config))`.
  2. `assets = await asyncio.to_thread(self.asset_registry.acquire_for_plan, plan)`.
  3. Build an updated plan with `plan.model_copy(update=...)`, or with model_dump plus `ContentPlan.validate_with_asset_root`. Each scene gets `asset_path = resolved.relative_path` (fall back to `str(resolved.path)` when relative_path is None), and `music_path = self._select_music_track(plan)`.
  4. `result = await asyncio.to_thread(render_plan, updated_plan, config=self.config, asset_root=asset_root(self.config))`. Measure render_time around the call.
  5. Persist with `GeneratedReelRepository(self.session).create(...)`, passing:
     - `video_id=None`, `music_id=None`, `quote_id=None`
     - `content_plan_id=updated_plan.plan_id`
     - `content_plan_json=updated_plan.model_dump_json()`
     - `output_path=result.video_path.as_posix()`
     - `caption=updated_plan.caption`, `status="pending"`
     - `duration=updated_plan.duration_sec`
     - `file_size=result.video_path.stat().st_size`
     - `render_time=...`
     - `quality_score=1.0`, because the hard gate passed. Add a comment saying so.
     Then commit.
  6. If `self.telegram_bot` is set, call `send_reel_preview(reel.id, preview_data)` with:
     - `video_name`: `f"ContentPlan {plan_id} ({len(scenes)} scenes)"`
     - `music_name`: the music path basename
     - `quote`: `plan.hook`
     - `caption`, `quality_score`
     - `ai_generated=True`, `content_plan_id`
  7. Return `{"id", "output_path", "caption", "content_plan_id"}`.
  - Catch `ContentPlanGenerationError`, `AssetError`, `RenderError` (which includes `QualityGateError`) and `Exception`. Log, notify Telegram at level "error", return None, and create no DB row.
- `generate_content()`: when `self.gemini_generator.client is not None`, replace the whole AI branch (the content_idea, download and Video/Music/Quote creation from the old lines 330-404 through to the end of that iteration) with `await self._generate_plan_reel(...)` and append any non-None result. Leave the non-AI `ContentSelector` branch untouched; BOT-027 owns its removal.
- `generate_two_part_content()`: it cannot work without stock downloads, so make it delegate per iteration to `_generate_plan_reel`. Keep its signature, and return dicts that also carry `"hook": plan.hook` and `"payoff": None` so the existing caller at `telegram_bot.py:283` keeps working. Remove the dead download, Video and Music code inside it. (This is an assumption that DEC-033 implies it; record it in the result.)
- Do not touch the publish, scheduling or claim logic.

### 5. Telegram (`src/controllers/telegram_bot.py`)
- Add one helper on `TelegramBot`, e.g. `_reel_content_lines(reel, quote_len: Optional[int]) -> str`:
  - If `reel.video` or `reel.music` or `reel.quote` is present, keep the legacy lines, and render each missing one as `N/A`.
  - Otherwise, if `reel.content_plan_json` is set, parse it with `json.loads` (catch `ValueError`) and show `🧩 Plan: \`<plan_id>\``, `🎞️ Scenes: N · ⏱️ <duration>s · 🌐 <language>` and `🎣 Hook: <hook truncated to quote_len>`.
  - Otherwise show `Content details unavailable`.
- Add `_fmt_quality(score)` returning `f"{score:.2f}"` or `"N/A"`.
- Apply both helpers to queue, preview, schedulepreview and both button_preview captions. Keep the existing text and truncation lengths: 40 in queue, 60 in preview and schedulepreview, no truncation in button_preview.
- Do not change the auth checks or callback handling (BOT-002..005 are out of scope).

### 6. Tests (pytest, no network, no external binaries)
- `tests/test_migrations.py`: add tests for criteria 2 and 3.
  - Build a 0002-schema DB with raw sqlite3, following `_create_pre_issue_2_schema` but including the `claimed_at`/`last_attempt_at`/`next_attempt_at` columns, plus rows in videos, music, quotes, generated_reels and scheduled_posts.
  - Drive Alembic through `src.database.migrations._alembic_config()` with `cfg.attributes["connection"]`, the same way `_upgrade_to_head` does, using `command.upgrade(cfg, "head")` and `command.downgrade(cfg, "-1")`.
  - Reopen a fresh engine to assert row counts and `PRAGMA table_info` nullability.
  - Add a test that downgrade refuses (raises) when a NULL-FK reel exists, and that the rows are still there afterwards.
- `tests/test_orchestrator_content_plan.py` (new): build the orchestrator with `tests/helpers.make_orchestrator`. Set:
  - `orch.session = make_session()`
  - `orch.gemini_generator`: a fake with `.client = object()` and `generate_content_plan` returning a valid 2-scene `ContentPlan`
  - `orch.asset_registry`: a fake returning `ResolvedAsset`s with relative paths to files created under a tmp asset_root
  - a config whose `paths.asset_root` points to that tmp dir, with `music/track.mp3`
  - `orchestrator_module.render_plan` monkeypatched to return a `RenderResult`-like object whose video file exists
  - a fake Telegram bot that records `send_reel_preview` and `send_notification`
  Cover the success path and the failure paths listed in criterion 5. Use `ContentPlan.validate_with_asset_root` fixtures, or plain `model_validate` since asset paths are null. Look at `tests/unit/test_content_plan.py` for a valid plan fixture to copy.
- `tests/test_telegram_content_plan_preview.py` (new): follow the fake Update/Context patterns in `tests/test_telegram_reject.py` and `tests/test_telegram_callback_auth.py`. Persist a reel with NULL FKs and `content_plan_json`, monkeypatch `get_session` in `src.controllers.telegram_bot` to the test session factory, and call `queue`, `preview`, `schedulepreview` and `button_preview`. For button_preview, use an `output_path` that does not exist so the text fallback runs, plus one case with an existing tiny file and the media methods mocked. Assert the reply text contains the plan_id and hook, and that no AttributeError is raised. Add one legacy-reel regression assertion.
- Run `python -m pytest -q tests` and report the actual output summary line in `verification`.

### 7. Knowledge
- Update `.projectos/management/Knowledge/Architecture.md` in place:
  - line 28: the orchestrator wires `AssetProviderRegistry` and `render_plan`, not ContentDownloader
  - line 62 note: the orchestrator no longer instantiates the downloader; the modules still exist until BOT-027
  - add one line on Alembic 0003 and the stamping logic
- Do not create other docs.

## Conventions and constraints
- Python 3.12 (DEC-034). Follow the existing logger usage (`get_logger(__name__)`).
- Additive, non-destructive migrations only.
- Do not delete `src/services/content_downloader.py`, `pexels_downloader.py` or `processors/*` (BOT-027).
- Do not add a CLI flag (BOT-028).
- No new dependencies.
- Do not edit `.projectos/management/Tasks|Decisions|Reports`.
- Do not commit.

## Human follow-ups (not developer criteria)
- A real end-to-end generation needs Gemini credentials, the mflux weights, node/Remotion, ffmpeg and a music track under `ASSET_ROOT/music`, all on the Mac mini or MacBook Air. That is BOT-029.
- Back up `database/bot.db` before the first startup on the new code (0003 batch-recreates generated_reels).
