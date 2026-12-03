# Plan — BOT-013

## Instructions for the developer (manager)

<!-- RUN-0022 · planning · manager · 2026-12-01T23:22:58+00:00 -->

## Evidence: branches (inspected 2026-12-02, nothing changed)

| Branch | Base | Content | State |
|---|---|---|---|
| `main` (0cb9e0d) | – | Stops tracking SQLite runtime files | local = origin |
| `feature/issue-2-reliable-scheduler` (e161be2, checked out) | main 0cb9e0d | Scheduler state machine, Alembic (0001, 0002), Instagram exceptions, 47-test suite (count from BOT-001; I did not re-run it), `tests/conftest.py` blocks network | **Not merged.** 27 files, +2686/−343 |
| `feature/reel-composer-v2` (d5ae393, 2026-07-29) | a8ff307 (**older than main**) | Remotion renderer in `renderer/`, ElevenLabs TTS in `src/services/tts_provider.py`, footage QC in `src/processors/footage_qc.py`, beat-sheet scripts, Pexels/Pixabay video and Jamendo music, adds google-genai/Pillow/imagehash, deletes `pexels_downloader.py`, tests in `tests/unit/` | **Not merged.** 34 files, +6269/−1593 |
| `claude/other-code-chats-visibility-tu3uhe` (cf1a920) | a8ff307 | Adds PEXELS_API_KEY to `.env.example`, `setup_credentials.py` and `validate_deployment.py` (as a *required* variable) | 3 files, +17 |

How I checked conflicts (`git merge-tree`, which changes nothing):
- issue-2 + reel-composer-v2: conflicts in `src/controllers/orchestrator.py` and `.gitignore`. `telegram_bot.py`, `models.py`, `config.yaml` and `README.md` merge automatically but need review.
- reel-composer-v2 + claude branch: conflict in `.env.example`.

Other facts:
- reel-composer-v2 adds `scripts/migrate_add_footage_qc_columns.py` because, in its own words, "no alembic env exists". The scheduler branch now has Alembic, so this script must become Alembic revision 0003.
- reel-composer-v2 needs ElevenLabs to render at all: `orchestrator.py:313` calls `tts_provider.generate` and raises `TTSProviderError` when it is not configured. Its `.env.example` notes that the ElevenLabs free tier has no commercial licence.
- `which ffmpeg` returns nothing on this machine. ffprobe/ffmpeg are called from `footage_qc.py`, `quality_checker.py`, `video_generator.py` and `instagram.py`. node/npx are present. `.venv` is Python 3.9.6.
- The current pipeline (`src/processors/video_generator.py` on issue-2) hardcodes a 13-second duration (`-t 13`, line 502) and uses hand-built ASS subtitles.
- No local "render only" entry point exists. `main.py --generate N` runs the full orchestrator. I did not check whether it can run without Telegram, S3 or Instagram.

## Evidence: backlog review

- BOT-002, 003, 004, 005, 006, 008, 010 and 011 cite line numbers from the unmerged issue-2 branch (BOT-004 cites the ScheduledPost state machine). They are valid only once issue-2 is merged, and their line numbers will move once reel-composer-v2 lands. They should depend on BOT-A below.
- **BOT-007** (add google-genai) is mostly covered by reel-composer-v2, which adds `google-genai>=0.3.0`. The wrong message at `llm_provider.py:466` still needs fixing. If option A is chosen, fold BOT-007 into BOT-B.
- **BOT-009** (README) and **BOT-012** (Architecture/Integrations docs) would go stale if done now, because v2 rewrites the pipeline, README, config and services. Make them depend on BOT-B.
- **BOT-001** (pytest config) is still valid. It must also collect `tests/unit/` from v2 (or those tests move into `tests/`). It should be done first.

## Proposed task changes (for Project OS to record)

BOT-013 becomes the umbrella: **"Consolidate branches and deliver a local, good-quality reel render."** Its children:

- **BOT-A: Review and merge `feature/issue-2-reliable-scheduler` into main.** Needs a human-approved PR. Depends on BOT-001.
- **BOT-B: Rebase `feature/reel-composer-v2` onto main (after BOT-A) and resolve conflicts.** Only if option A or C is chosen.
  - Resolve the conflicts in `orchestrator.py` and `.gitignore`, keeping the scheduler state machine.
  - Replace `scripts/migrate_add_footage_qc_columns.py` with Alembic revision `0003`.
  - Move `tests/unit/*` under the shared `tests/conftest.py` network block.
  - Keep Python 3.9 compatibility.
  - Absorb BOT-007.
- **BOT-C: Set up the local render environment and runbook.** Covers ffmpeg/ffprobe, Node and `npm ci` in `renderer/`, and the required environment variables. Update `Knowledge/Runbooks/` and `Knowledge/Testing.md`. No credentials are written.
- **BOT-D: Add a local render command plus a quality gate.** Depends on BOT-B and BOT-C. Specified below.
- **Claude branch:** close it as replaced by v2 (decision 2). Do not delete it without approval.
- Move BOT-009 and BOT-012 after BOT-B. Add BOT-A as a dependency of BOT-002 to 006, 008, 010 and 011.

## BOT-D (core deliverable of this objective)

### Scope
- A command that produces N reels as MP4 files in `data/output/` without Telegram, S3 or Instagram, for example `python main.py --render-local N --theme X`. "Local" is my reading of your request; you have not confirmed it.
- An automated quality check of every output.

### Out of Scope
- Publishing or scheduling.
- Changing Telegram approval.
- Deleting branches.
- Paid plan or licence purchases.
- Changing the LLM provider.

### Requirements
- R1: It runs with only the credentials the chosen pipeline needs. Publishing credentials (Telegram, S3, Instagram) are not required.
- R2: Each output is 1080x1920, 30 fps, H.264 video and AAC audio, and 3 to 90 seconds long.
- R3: Integrated loudness is −14 LUFS ±1.5, with true peak ≤ −1 dBTP.
- R4: Caption timing comes from the voiceover's word timestamps (option A) or from config (option B). No fixed 13-second hardcoding.
- R5: A failed QC or render returns an error. It never produces a "success" record pointing to a missing or broken file.
- R6: Unit tests use mocked network calls and a mocked renderer.

### Acceptance Criteria
- [ ] `python -m pytest -q` exits 0, including the new tests for the render command and quality gate.
- [ ] With the prerequisites from the BOT-C runbook installed, `python main.py --render-local 1` exits 0 and writes exactly one new `.mp4` to `data/output/`.
- [ ] `ffprobe` on that file reports width 1080, height 1920, `r_frame_rate` 30/1, codecs h264 and aac, and a duration between 3 and 90 seconds.
- [ ] `ffmpeg -af ebur128` reports integrated loudness between −15.5 and −12.5 LUFS.
- [ ] The quality gate rejects a deliberately wrong input (for example a 720x1280 file): non-zero exit and a logged reason, shown by a test.
- [ ] During the render, no request goes to Telegram, S3 or the Instagram Graph API, shown by a test using the conftest network block.
- [ ] A human reviews one rendered sample and approves its visual quality. This is recorded as manual verification because "good quality" is subjective.

## Specialists
- Developer (Python) for BOT-A, BOT-B and BOT-D.
- Developer (TypeScript/Remotion) for the `renderer/` parts of BOT-B.
- Reviewer for the BOT-A and BOT-B merges.
- A human for the merges, the sample quality review and the pipeline decision.

## Assumptions and inferences
- "Local reels" means rendered on this machine without publishing. This is my inference and is not confirmed.
- That Remotion 4.0.500 installs cleanly and that its licence terms fit your use are not verified. Remotion's licence is free only for individuals and small companies, which needs checking.
- I did not run any branch's tests.

## Instructions for the developer (manager)

<!-- RUN-0022 · planning · manager · 2026-12-01T23:25:18+00:00 -->

# BOT-013 — Consolidate branches and deliver good-quality local reel renders (umbrella)

## Decisions applied
- **DEC-026 = C:** reel-composer-v2 (Remotion renderer, footage QC, beat-sheet scripts) becomes the render pipeline. ElevenLabs voiceover becomes **optional**. Without it, captions are text-only and the reel length comes from config.
- **DEC-027 = A:** close `claude/other-code-chats-visibility-tu3uhe` as replaced. Redo its PEXELS_API_KEY hints for `.env.example`, `setup_credentials.py` and `validate_deployment.py` inside BOT-B as **optional** variables. Deleting the branch still needs separate human approval and is not part of this task.

## Evidence (inspected 2026-12-02, read-only)
- Remote branches: `origin/main`, `origin/feature/issue-2-reliable-scheduler` (the current HEAD, e161be2), `origin/feature/reel-composer-v2` (d5ae393) and `origin/claude/other-code-chats-visibility-tu3uhe`.
- Where v2 requires the voiceover today:
  - `src/controllers/orchestrator.py:37,83`: imports `ElevenLabsTTSProvider` and builds it with `from_config()`.
  - `orchestrator.py:313-319`: `tts_provider.generate(...)`. On `TTSProviderError` the reel is skipped. `voiceover.duration` sets `target_duration` for footage selection.
  - `orchestrator.py:350-355`: `video_generator.generate(background_clips=..., voiceover=voiceover, caption=..., music_path=...)`.
  - `src/services/tts_provider.py:82-84`: `is_configured()` requires an API key that is not the placeholder, plus a voice id. `generate()` raises if either is missing (line 95).
  - `renderer/src/types.ts`: `voiceoverSrc: z.string()` (required). `words: z.array(wordTimingSchema)`.
  - `renderer/src/Reel.tsx` (`calculateReelMetadata`): duration = last word's `end` + `outroPaddingSeconds`. With no words this gives about 0.6 s.
  - `renderer/src/components/AudioMix.tsx`: always renders `<Audio src={voiceoverSrc}>`.
- v2 tests are in `tests/unit/` (beat_sheet, content_downloader, footage_qc, tts_provider, video_generator). v2 also adds `scripts/migrate_add_footage_qc_columns.py`.
- From the earlier planning step, not re-checked: merge conflicts in issue-2 + v2 (`orchestrator.py`, `.gitignore`) and v2 + claude branch (`.env.example`). ffmpeg/ffprobe are not installed. `.venv` is Python 3.9.6.

## Task breakdown and order
1. **BOT-001** (existing: pytest config). Do this first. It must also collect `tests/unit/`.
2. **BOT-A: Review and merge `feature/issue-2-reliable-scheduler` into main.** A human approves the PR. Depends on BOT-001.
3. **BOT-B: Rebase `feature/reel-composer-v2` onto main after BOT-A.** Developer (Python + TypeScript), then reviewer.
   - Resolve the conflicts in `orchestrator.py` and `.gitignore`. Keep the scheduler state machine and its idempotency.
   - Replace `scripts/migrate_add_footage_qc_columns.py` with Alembic revision `0003`. Test both upgrade and downgrade.
   - Bring `tests/unit/*` under the shared `tests/conftest.py` network block.
   - Keep Python 3.9 compatibility.
   - Absorb BOT-007: keep v2's `google-genai` dependency and fix the misleading message at `llm_provider.py:466`.
   - Add PEXELS_API_KEY, ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID as **optional** variables in `.env.example`, `setup_credentials.py` and `validate_deployment.py` (DEC-027). Validation warns but does not fail.
   - After this, close the claude branch as replaced. Deletion needs human approval.
4. **BOT-C: Local render environment and runbook.** Documentation and config only, no credentials written. Covers ffmpeg/ffprobe, Node version and `npm ci` in `renderer/`, and which variables are optional or required in each mode. Update `Knowledge/Runbooks/` and `Knowledge/Testing.md`. Can run in parallel with BOT-B.
5. **BOT-D: Optional voiceover, local render command and quality gate (core deliverable).** Depends on BOT-B and BOT-C. Specified below.
6. **Re-sequencing:**
   - BOT-002, 003, 004, 005, 006, 008, 010 and 011 depend on BOT-A, and their line references must be refreshed after BOT-B.
   - BOT-009 (README) and BOT-012 (docs) depend on BOT-D.

## Scope (BOT-D)
- Make the voiceover optional across the whole pipeline:
  - **Python side:** if `tts_provider.is_configured()` is false, skip TTS and build a "text-only" plan. The duration comes from `content.generation.text_only_duration_seconds` in `config.yaml`, with a proposed default of 12 seconds. Caption word timings are spread evenly over that duration, or weighted by reading speed (e.g. `words_per_second` from config).
  - **Renderer side:** make `voiceoverSrc` nullable in `types.ts`. Add `durationOverrideSeconds` (nullable) and use it in `calculateReelMetadata` when there is no voiceover. `AudioMix` must render no voiceover `<Audio>` when `voiceoverSrc` is null. Music alone then carries the audio track.
  - **Failure behaviour:** if ElevenLabs *is* configured but a call fails, keep today's behaviour (skip that reel, log an error). Do not silently fall back to text-only. The mode is chosen by configuration, not by errors. *This is my inference of DEC-026's intent. Confirm during review.*
- Add a local entry point, `python main.py --render-local N [--theme X]`, that writes MP4s to `data/output/` without starting Telegram, S3 or Instagram.
- Add an automated quality gate (ffprobe and ebur128 checks) on every output.

## Out of Scope
- Publishing, scheduling and Telegram approval flow changes.
- Deleting branches.
- Buying paid plans or licences (ElevenLabs commercial tier, Remotion company licence).
- Changing the LLM provider.
- Merging without human approval.

## Requirements
- R1: Text-only mode needs no ElevenLabs, Telegram, S3 or Instagram credentials. It still needs a footage source key (Pexels/Pixabay) and an LLM key, *assumed from v2's design and not verified to be the minimum set.* A missing required key fails fast with a clear message.
- R2: Each output is 1080x1920, 30 fps, H.264 video with an AAC audio track, 3 to 90 seconds long. Text-only reels have an audio track (music, or silence if no music).
- R3: Integrated loudness is −14 LUFS ±1.5 and true peak is ≤ −1 dBTP. If the reel contains only silence, the loudness check is skipped and the skip is logged.
- R4: Length comes from the voiceover's word timestamps (voiceover mode) or from config (text-only mode). There is no hardcoded 13 s. Text-only reels last within ±0.1 s of the configured value plus the outro padding.
- R5: A failed render or QC exits non-zero, writes no "success" DB record, and does not leave a partial file reported as output.
- R6: Unit tests mock the network and the renderer subprocess. They cover both modes.
- R7: Python 3.9 compatible. The renderer still type-checks (`npx tsc --noEmit` in `renderer/`).

## Acceptance Criteria
- [ ] `python -m pytest -q` exits 0, including `tests/unit/` and the new tests for text-only planning, the render command and the quality gate.
- [ ] `cd renderer && npx tsc --noEmit` exits 0.
- [ ] Unit test: with ELEVENLABS_API_KEY unset, the orchestrator plan has `voiceoverSrc=None`, the duration equals the configured `text_only_duration_seconds`, and the TTS provider is never called.
- [ ] Unit test: with ElevenLabs configured but the mock raising `TTSProviderError`, the reel is skipped, nothing reports success, and there is no text-only fallback.
- [ ] Following the BOT-C runbook with ELEVENLABS_API_KEY unset, `python main.py --render-local 1` exits 0 and writes exactly one new `.mp4` to `data/output/`.
- [ ] `ffprobe` on that file shows width 1080, height 1920, `r_frame_rate` 30/1, codecs h264 and aac, and a duration within ±0.1 s of the configured duration plus padding (and between 3 and 90 s).
- [ ] When music is present, `ffmpeg -af ebur128=peak=true` reports integrated loudness between −15.5 and −12.5 LUFS and true peak ≤ −1 dBTP.
- [ ] (Optional, only if a human supplies ElevenLabs credentials) The same command in voiceover mode produces a file that passes the same checks, and its length follows the last word timestamp.
- [ ] A test shows the quality gate rejecting a 720x1280 input with a non-zero exit and a logged reason.
- [ ] A test using the conftest network block shows that no request goes to Telegram, S3 or the Instagram Graph API during `--render-local`.
- [ ] Alembic `upgrade head` then `downgrade -1` succeeds on a scratch SQLite DB for revision 0003 (part of BOT-B).
- [ ] A human watches one rendered text-only sample and approves its visual quality. This is recorded as manual verification.

## Specialists
- Python developer: BOT-A, BOT-B (backend), BOT-D.
- TypeScript/Remotion developer: renderer changes in BOT-B and BOT-D.
- Reviewer: BOT-A and BOT-B merges, and BOT-D.
- Human: PR approvals, sample quality sign-off, branch deletion, licence check.

## Assumptions and inferences (unverified)
- "Local reels" means rendered on this machine without publishing.
- Text-only mode still needs an LLM key and a stock-footage key (inferred from v2's design).
- Remotion's licence is free for individuals and small companies, and this has to be confirmed for this project. Remotion 4.x installing cleanly on this machine is not verified.
- I ran no tests on any branch.

## Implementation plan (architect)

<!-- RUN-0022 · architecture · architect · 2026-12-01T23:29:58+00:00 -->

# Architectural Implementation Plan — BOT-013

## 1. Goal & Decisions Applied

Consolidate the repository's diverged branches onto `main`, align the task backlog, and deliver a reliable local reel rendering pipeline (`--render-local`) with optional voiceover and an objective pass/fail quality gate.

Authoritative decisions applied:
- **DEC-026 (Option C):** Adopt `feature/reel-composer-v2` (Remotion renderer, footage QC, beat-sheet scripts, Pexels/Pixabay/Jamendo sourcing) as the render pipeline, and make ElevenLabs voiceover **optional** (text-only captions with config-driven duration when ElevenLabs is not configured).
- **DEC-027 (Option A):** Close `claude/other-code-chats-visibility-tu3uhe` as replaced; re-implement its `PEXELS_API_KEY` hints (alongside v2's optional service variables) in `.env.example`, `setup_credentials.py`, and `validate_deployment.py` as **optional** variables inside `BOT-B`. Branch deletion remains out of scope pending explicit human approval.

---

## 2. Verified Current Architecture & Gaps

### 2.1 Directly inspected in current working tree (`feature/issue-2-reliable-scheduler` @ `e161be2`)
- **Git refs (`.git/HEAD`, `.git/packed-refs`, `.git/refs/heads/feature/issue-2-reliable-scheduler`):**
  - `main` = `0cb9e0d`
  - `feature/issue-2-reliable-scheduler` = `e161be2` (checked out, based on `0cb9e0d`)
  - `origin/feature/reel-composer-v2` = `d5ae393`
  - `origin/claude/other-code-chats-visibility-tu3uhe` = `cf1a920`
- **Entry point (`main.py:65-80`, `src/controllers/orchestrator.py:65-101`):**
  - `main.py --generate N` calls `orchestrator.start(blocking=False)`, which unconditionally instantiates `InstagramService.from_config()`, invokes `_run_instagram_preflight()` (live Graph API HTTP GET), runs `_recover_stale_publishing()`, schedules 5 APScheduler jobs, and starts `AsyncIOScheduler`. This makes `--generate` unusable for isolated local rendering without publishing credentials/network.
- **Legacy renderer (`src/processors/video_generator.py:323, 491, 502`):**
  - Uses FFmpeg + ASS subtitles, hardcodes `/usr/bin/ffmpeg` in `generate()` (`:323`) and `-t 13` in `generate_two_part()` (`:502`). Replaced by v2's Remotion pipeline.
- **Output quality checker (`src/processors/quality_checker.py:24-32, 110-222`):**
  - Uses a soft score-deduction model (`quality_score` starting at `1.0`, threshold `0.75`). A wrong-resolution 720x1280 video loses only `0.15` (`0.85 >= 0.75`) and **passes**.
  - Defaults to `min_duration=15.0, max_duration=180.0`, which rejects valid 3–14s Reels (including the proposed 12s text-only default).
  - Does not verify frame rate (`30/1`), audio codec (`aac`), or EBU R128 loudness (`-14 LUFS ±1.5`, true peak `<= -1 dBTP`).
- **Alembic migration wrapper (`src/database/migrations.py:58-94`, `alembic.ini`, `alembic/env.py`):**
  - `run_migrations()` checks `if "claimed_at" in existing_columns:` on `scheduled_posts` (`:83`) and stamps `"head"` directly when `alembic_version` is absent. Once revision `0003` is added, an unstamped issue-2 database would be stamped at `0003` without applying `0003`'s `videos` columns unless this check is updated.
- **Config placeholder bug (`src/utils/config_loader.py:18-20`):**
  - Unset `${VAR}` without a default resolves to the literal truthy string `"${VAR}"` (tracked by `BOT-006`; manually worked around in `orchestrator.py:913`). All `is_configured()` checks in `BOT-B`/`BOT-D` must reject empty strings, `${...}` literals, and `your_*_here` placeholders.
- **Dependency & script drift:**
  - `requirements.txt` (45 lines) lacks `google-genai` (imported in `src/services/llm_provider.py:132` and `src/services/gemini_content_generator.py:100`); `src/services/llm_provider.py:466` wrongly suggests `pip install google-generativeai` (`BOT-007`).
  - `setup_credentials.py:32-46` and `validate_deployment.py:55-63, 87-101, 140` hardcode `OPENAI_API_KEY`/`IG_*`/`TELEGRAM_BOT_TOKEN` as required, check for non-existent `QUICKSTART.md` and `DEPLOYMENT_GUIDE.md`, and check `__import__("ffmpeg")` (`ffmpeg-python`, not in `requirements.txt`).
  - `tests/conftest.py:119-130` blocks `requests.request/get/post` via an `autouse` fixture, but does not block `boto3`, `urllib`, or `aiohttp`.

### 2.2 From prior RUN-0022 planning evidence (`BOT-013/plan.md`) on non-checked-out branches
*(Inferred/unverified in this read-only no-shell session; implementing developer must confirm exact line numbers upon checking out `origin/feature/reel-composer-v2` in `BOT-B`.)*
- `origin/feature/reel-composer-v2` (`d5ae393`, based on `a8ff307`):
  - Adds Remotion 4.x renderer (`renderer/src/types.ts`, `renderer/src/Reel.tsx`, `renderer/src/components/AudioMix.tsx`), `src/services/tts_provider.py` (ElevenLabs), `src/processors/footage_qc.py` (Gemini + Pillow + imagehash), beat-sheet script generation, Pexels/Pixabay/Jamendo sourcing, `scripts/migrate_add_footage_qc_columns.py`, and `tests/unit/*`. Deletes `src/services/pexels_downloader.py`.
  - Voiceover is currently mandatory in 4 places: `orchestrator.py:313-319` (skips reel on `TTSProviderError`, uses `voiceover.duration` for footage length), `src/services/tts_provider.py:82-95`, `renderer/src/types.ts` (`voiceoverSrc: z.string()`), `renderer/src/Reel.tsx` (`calculateReelMetadata` derives duration from last word end + outro padding), and `renderer/src/components/AudioMix.tsx` (unconditionally renders `<Audio src={voiceoverSrc}>`).
  - Merge conflicts against `issue-2`: `src/controllers/orchestrator.py` and `.gitignore`. Auto-merged files needing manual review: `src/controllers/telegram_bot.py`, `src/database/models.py`, `config/config.yaml`, `README.md`.
- Host environment (from prior planning): `ffmpeg`/`ffprobe` are not installed; `node`/`npx` are present; `.venv` is Python 3.9.6.

---

## 3. Step-by-Step Implementation Plan

### Stage 0 — `BOT-001`: Canonical Pytest Configuration (Prerequisite)
- **Affected files:**
  - `[NEW] pytest.ini`
  - `[MODIFY] .projectos/management/Knowledge/Testing.md`
- **Changes:**
  1. Create `pytest.ini` with:
     ```ini
     [pytest]
     testpaths = tests
     ```
     (`testpaths = tests` automatically discovers both `tests/test_*.py` and v2's `tests/unit/test_*.py`.)
  2. Update `.projectos/management/Knowledge/Testing.md` with the canonical command (`python -m pytest -q`), Python 3.9.6+ runtime note, and guarantee that the test suite requires no network or credentials.
- **Verification:** `python -m pytest -q` exits 0 collecting only `tests/`.

---

### Stage 1 — `BOT-A`: Review and Merge `feature/issue-2-reliable-scheduler` into `main`
- **Dependency:** `BOT-001`
- **Action:** Human-approved PR merging `feature/issue-2-reliable-scheduler` (with `BOT-001`) into `main`.
- **Outcome:** Establishes Alembic (`0001`, `0002`), the `ScheduledPost` state machine, typed Instagram exceptions, `datetime_helpers`, and the offline 47-test baseline on `main`.

---

### Stage 2 — `BOT-B`: Rebase `feature/reel-composer-v2` onto `main`, Port Migrations, Absorb `BOT-007` & `DEC-027`
- **Dependency:** `BOT-A`
- **Affected files:**
  - `[MODIFY] src/controllers/orchestrator.py` (conflict resolution)
  - `[MODIFY] .gitignore` (conflict resolution)
  - `[MODIFY] src/database/models.py` (audit merged columns)
  - `[MODIFY] src/database/migrations.py` (fix unstamped 0002 -> 0003 path)
  - `[NEW] alembic/versions/0003_add_footage_qc_columns.py`
  - `[DELETE] scripts/migrate_add_footage_qc_columns.py`
  - `[MODIFY] src/controllers/telegram_bot.py` (audit merged scheduler commands + v2 `/generate`)
  - `[MODIFY] config/config.yaml` (audit merged sections)
  - `[MODIFY] requirements.txt` (merge `alembic>=1.13.0` + v2 deps including `google-genai>=0.3.0`, `Pillow`, `imagehash`)
  - `[MODIFY] src/services/llm_provider.py` (fix line 466 `google-generativeai` -> `google-genai`, absorbing `BOT-007`)
  - `[MODIFY] .env.example`, `setup_credentials.py`, `validate_deployment.py` (`DEC-027` optional vars)
  - `[MODIFY] tests/test_migrations.py`, `tests/conftest.py`, `tests/unit/*`
- **Steps:**
  1. **Rebase `feature/reel-composer-v2` onto `main`.**
  2. **Resolve `src/controllers/orchestrator.py`:**
     - Preserve the entire `issue-2` scheduling/publishing state machine (`publish_scheduled_job`, `_execute_publish`, `_fail_attempt`, `_run_instagram_preflight`, `_recover_stale_publishing`, `retry_failed`, `publish_now`, `get_scheduler_status`, `datetime_helpers` usage, per-job sessions).
     - Keep v2's content generation pipeline (beat-sheet generation, stock footage download, footage QC, TTS, Remotion composition) inside `generate_content()`.
  3. **Resolve `.gitignore`:** Keep both `issue-2` SQLite runtime ignores (`*.db-wal`, `*.db-shm`, `*.db-journal`, `.claude/settings.local.json`) and v2 Node/Remotion ignores (`renderer/node_modules/`, `renderer/build/`, `renderer/.remotion/`).
  4. **Audit auto-merged files (`models.py`, `telegram_bot.py`, `config/config.yaml`, `requirements.txt`):**
     - Ensure `ScheduledPost` retains `last_attempt_at`, `next_attempt_at`, `claimed_at`, and `Video` (plus any other v2 tables) retains all footage-QC columns.
     - Ensure `config/config.yaml` keeps `instagram.api_version: ${INSTAGRAM_API_VERSION:v22.0}`, `instagram.graph_base_url`, and `scheduling.post_times` (`0=Monday`) alongside v2's renderer/TTS/footage-QC blocks.
     - Ensure Python 3.9 compatibility across all v2 Python files (add `from __future__ import annotations` where PEP 604 `X | Y` or built-in generics are used in annotations; avoid `match`/`case` or Python 3.10+ stdlib features).
  5. **Replace `scripts/migrate_add_footage_qc_columns.py` with Alembic revision `0003`:**
     - Create `alembic/versions/0003_add_footage_qc_columns.py` with `revision = "0003"`, `down_revision = "0002"`.
     - Implement `upgrade()` adding the exact footage-QC columns from the deleted script (inspect existing columns or add via `op.add_column` so upgrading an existing DB is non-destructive).
     - Implement `downgrade()` using `with op.batch_alter_table("videos") as batch_op: batch_op.drop_column(...)` (SQLite-safe across older SQLite builds).
     - Update `src/database/migrations.py:82-88`: when `alembic_version` is absent and `scheduled_posts.claimed_at` exists, inspect the `videos` table for the `0003` columns — if present, stamp `"head"`; if missing, stamp `"0002"` and run `_upgrade_to_head(engine)` so `0003` is applied cleanly.
     - Remove `scripts/migrate_add_footage_qc_columns.py`.
  6. **Absorb `BOT-007`:** Verify `google-genai>=0.3.0` is in `requirements.txt` and replace `google-generativeai` with `google-genai` in `src/services/llm_provider.py:466`.
  7. **Apply `DEC-027` (optional variables):**
     - Ensure `.env.example`, `setup_credentials.py`, and `validate_deployment.py` list `PEXELS_API_KEY`, `PIXABAY_API_KEY`, `JAMENDO_CLIENT_ID`, `ELEVENLABS_API_KEY`, and `ELEVENLABS_VOICE_ID` as **optional** variables (log/print a warning when unset or placeholder `your_*_here`, never fail validation).
     - Clean up broken checks in `validate_deployment.py` where directly blocking (`QUICKSTART.md`, `DEPLOYMENT_GUIDE.md`, `ffmpeg` Python module import) or guard them appropriately.
  8. **Integrate `tests/unit/*`:** Verify all v2 unit tests run under `tests/conftest.py` with `no_real_network` active and pass on Python 3.9.
  9. **Close `claude/other-code-chats-visibility-tu3uhe` as replaced** (status/tracking only; do not delete remote branch without separate human approval).
- **Verification:** `python -m pytest -q` (including `tests/unit/` and new `0003` upgrade/downgrade tests), `cd renderer && npx tsc --noEmit` (once `npm ci` done), and human PR review.

---

### Stage 3 — `BOT-C`: Local Render Environment & Runbook (Parallel with `BOT-B`)
- **Affected files:**
  - `[NEW] .projectos/management/Knowledge/Runbooks/local-render.md`
  - `[MODIFY] .projectos/management/Knowledge/Testing.md`
- **Content (documentation only, zero credentials written):**
  1. **System binaries:** Installing `ffmpeg` and `ffprobe` (macOS `brew install ffmpeg`, Debian/Ubuntu `apt install ffmpeg`) and verifying `ffmpeg -version` / `ffprobe -version`.
  2. **Node & Remotion:** Supported Node.js LTS version (verified against `renderer/package.json`), running `cd renderer && npm ci`, verifying `npx tsc --noEmit`, noting Chromium headless download on first render, and flagging the **Remotion license check** (free for individuals and companies with <= 3 people; paid license required otherwise).
  3. **Python environment:** Python 3.9+, `.venv` creation, `pip install -r requirements.txt`, Alembic `upgrade head`.
  4. **Environment variable matrix by mode (names only):**
     - *Local text-only render (`--render-local`, no ElevenLabs):* stock footage key (`PEXELS_API_KEY` / `PIXABAY_API_KEY`), LLM key (`GEMINI_API_KEY` or configured provider; verify exact fallback behavior on v2 checkout), optional music (`JAMENDO_CLIENT_ID` or local `data/raw/music/`). **Not required:** `ELEVENLABS_*`, `TELEGRAM_*`, `IG_*`, `AWS_*`, `S3_*`.
     - *Local voiceover render:* adds `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` (with note that ElevenLabs free tier lacks commercial license).
     - *Full bot:* adds Telegram, S3, and Instagram variables.
  5. **Smoke-check commands:** Exact `python main.py --render-local 1`, `ffprobe`, and `ffmpeg -af ebur128=peak=true` commands for manual verification.

---

### Stage 4 — `BOT-D`: Optional Voiceover, Local Render Command, Audio Mastering & Quality Gate
- **Dependencies:** `BOT-B`, `BOT-C`
- **Affected files:**
  - `[MODIFY] config/config.yaml`
  - `[MODIFY] src/services/tts_provider.py`
  - `[NEW] src/processors/caption_timing.py` (pure deterministic word-timing planner for text-only mode)
  - `[MODIFY] renderer/src/types.ts`
  - `[MODIFY] renderer/src/Reel.tsx`
  - `[MODIFY] renderer/src/components/AudioMix.tsx`
  - `[MODIFY] src/processors/video_generator.py` (nullable voiceover props, duration override, post-render audio mastering, atomic staging)
  - `[MODIFY] src/processors/quality_checker.py` (hard pass/fail `validate_reel()` with ffprobe + ebur128 checks)
  - `[MODIFY] src/controllers/orchestrator.py` (`init_generation_services()`, optional-voiceover branching, `render_local()` pipeline)
  - `[MODIFY] main.py` (`--render-local N` and `--theme X` CLI flags)
  - `[NEW] tests/unit/test_text_only_timing.py`
  - `[NEW] tests/unit/test_optional_voiceover.py`
  - `[NEW] tests/unit/test_quality_gate.py`
  - `[NEW] tests/unit/test_render_local_cli.py`

#### 4.1 Configuration & Env-Var Hygiene (`config/config.yaml`, `src/services/tts_provider.py`)
- Add under `content.generation`:
  ```yaml
  text_only_duration_seconds: 12.0   # Duration (excluding outro padding) when ElevenLabs is unconfigured
  outro_padding_seconds: 0.6         # Trailing buffer after last caption word / configured duration
  min_duration: 3.0
  max_duration: 90.0
  ```
- Harden `ElevenLabsTTSProvider.is_configured()` to reject `None`, blank strings, unresolved `${...}` placeholders (due to `config_loader.py:19`), and `your_*_here` template values.

#### 4.2 Deterministic Text-Only Caption Timing (`src/processors/caption_timing.py`)
- Implement pure helper `build_text_only_word_timings(text: str, duration_seconds: float, lead_in_seconds: float = 0.2) -> List[Dict[str, Any]]`:
  - Tokenizes the beat-sheet / caption text into words (`{word, start, end}`).
  - Allocates time across `[lead_in_seconds, duration_seconds]` weighted by word character length + minor sentence-punctuation pause weight, with a floor per word so short words remain legible and the final word's `end` equals `duration_seconds` (never exceeding it).
  - Returns `[]` for empty text.

#### 4.3 Optional Voiceover Branching (`src/controllers/orchestrator.py`)
- Extract `init_generation_services()` from `start()` so generation initializes ONLY:
  - DB session, LLM / beat-sheet generator, `ContentDownloader`, `FootageQC`, `ElevenLabsTTSProvider.from_config()`, `VideoGenerator.from_config()`, and `QualityChecker`.
  - **Explicitly excludes** `InstagramService`, `_run_instagram_preflight()`, `TelegramBot`, S3/`boto3`, and `AsyncIOScheduler`.
- In the reel generation step:
  - **If `not self.tts_provider.is_configured()` (text-only mode):**
    - Do NOT invoke `self.tts_provider.generate()`.
    - Set `target_duration = float(self.config.get("content.generation.text_only_duration_seconds", 12.0))`.
    - Validate `3.0 <= target_duration <= 90.0`.
    - Compute word timings via `build_text_only_word_timings(script_text, target_duration)`.
    - Pass `voiceover=None`, `words=word_timings`, `duration_override_seconds=target_duration` to `video_generator.generate(...)`.
  - **If `self.tts_provider.is_configured()` (voiceover mode):**
    - Call `self.tts_provider.generate(...)`.
    - On `TTSProviderError`: log error and **fail/skip the reel** (do NOT silently fall back to text-only; confirm this policy during PR review per planning note).

#### 4.4 Remotion Renderer Changes (`renderer/src/`)
- **`renderer/src/types.ts`:**
  - `voiceoverSrc: z.string().nullable().default(null)`
  - `durationOverrideSeconds: z.number().positive().nullable().default(null)`
- **`renderer/src/Reel.tsx` (`calculateReelMetadata`):**
  - Determine `contentDurationSeconds`:
    - If `props.voiceoverSrc` is non-null and `props.words.length > 0`: `props.words[props.words.length - 1].end`.
    - Else if `props.durationOverrideSeconds != null`: `props.durationOverrideSeconds`.
    - Else if `props.words.length > 0`: `props.words[props.words.length - 1].end`.
    - Else fallback default (`12.0`).
  - `totalSeconds = contentDurationSeconds + outroPaddingSeconds`.
  - `durationInFrames = Math.max(1, Math.round(totalSeconds * fps))`.
- **`renderer/src/components/AudioMix.tsx`:**
  - Render `<Audio src={voiceoverSrc} ... />` ONLY when `Boolean(voiceoverSrc)`.
  - When `voiceoverSrc` is null and `musicSrc` is provided, play music at full target gain (skip voiceover ducking).

#### 4.5 Post-Render Audio Mastering & Atomic Output Staging (`src/processors/video_generator.py`)
- **Why needed (architectural finding):** Remotion does not guarantee EBU R128 loudness (`-14 LUFS ±1.5`, `TP <= -1.0 dBTP`) across arbitrary Jamendo/Pixabay tracks, and may emit a video-only MP4 when both `voiceoverSrc` and `musicSrc` are absent (which would violate R2's AAC audio track requirement).
- **Design:**
  1. Render Remotion output to a staging path inside `data/output/.tmp_<uuid>.mp4` (never directly to the final filename).
  2. Probe the staged file with `ffprobe` for an audio stream:
     - **No audio stream (text-only without music):** run `ffmpeg` with `-c:v copy -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 -shortest -c:a aac -b:a 192k` to attach a clean silent AAC stream matching video duration.
     - **Has audio stream:** run two-pass `ffmpeg` EBU R128 `loudnorm` (`I=-14:TP=-1.0:LRA=11`) with `-c:v copy -c:a aac -b:a 192k` (if pass-1 measures silence `< -70 LUFS`, skip loudnorm and keep/re-encode AAC stream as-is).
     - Using `-c:v copy` preserves Remotion's H.264 1080x1920 30fps video frames losslessly and fast.
  3. Pass the mastered staging MP4 to `QualityChecker.validate_reel(...)`.
  4. **On pass:** atomically move (`os.replace`) staged MP4 (and `.meta.json`) to `data/output/reel_<id>.mp4`, then persist the `GeneratedReel` DB row.
  5. **On any failure (render, mastering, or QC):** unlink staging file(s), write **no** `GeneratedReel` row, log all failure reasons, and raise `ReelRenderError` / `QualityGateError`.

#### 4.6 Hard Output Quality Gate (`src/processors/quality_checker.py`)
- Add `@dataclass class QualityGateResult`: `passed: bool`, `reasons: List[str]`, `metrics: Dict[str, Any]`, `loudness_skipped: bool = False`.
- Add `QualityChecker.validate_reel(video_path: Path, expected_duration: Optional[float] = None, duration_tolerance: float = 0.15) -> QualityGateResult`:
  - **Every check is a hard requirement** (no score-averaging bypass):
    1. File exists, readable, `file_size > 0`.
    2. `ffprobe` JSON succeeds (`-show_format -show_streams`).
    3. Video stream present: `width == 1080`, `height == 1920`, `codec_name == "h264"`, `r_frame_rate` parses to `30.0` (e.g., `"30/1"`), `3.0 <= duration <= 90.0` (and if `expected_duration` provided, `abs(duration - expected_duration) <= duration_tolerance`).
    4. Audio stream present: `codec_name == "aac"`.
    5. Loudness check via `ffmpeg -i <path> -af ebur128=peak=true -f null -`:
       - Parse integrated loudness (`I:`) and true peak (`Peak:`) from stderr summary.
       - If `I` is `-inf` or `< -70.0` LUFS (silence-only): set `loudness_skipped = True`, log skip explicitly, do not fail loudness.
       - Otherwise require `-15.5 <= integrated_lufs <= -12.5` and `true_peak_dbtp <= -1.0`.
  - Update default `QualityChecker.__init__` duration bounds from `15.0..180.0` to `3.0..90.0` for consistency.

#### 4.7 Local Render CLI (`main.py`)
- Add CLI arguments:
  - `--render-local COUNT` (`type=int`, must be `>= 1`)
  - `--theme THEME` (`type=str`, default `None`)
- Implement `async def render_local_reels(count: int, theme: Optional[str]) -> int`:
  1. Fail-fast prerequisite check: verify `ffmpeg`, `ffprobe`, and `node`/`npx` (via `shutil.which`) and required mode credentials before starting work; print clear actionable error and exit non-zero if missing.
  2. Call `setup_database()`.
  3. Create `orchestrator = BotOrchestrator()` and call `orchestrator.init_generation_services()` (never `start()`).
  4. Generate `count` reels via `orchestrator.render_local(count=count, theme=theme)` (no Telegram previews, no S3, no Instagram).
  5. If any requested reel fails render or QC (i.e. `len(results) < count` or exception raised): log failure summary and exit with code `1`.
  6. Otherwise print output paths in `data/output/` and exit `0`.

---

### Stage 5 — Backlog Re-sequencing (for Project OS to record)
- `BOT-001`: Execute first (no dependencies).
- `BOT-A`: Depends on `BOT-001`.
- `BOT-B`: Depends on `BOT-A`; absorbs `BOT-007` and closes `claude/other-code-chats-visibility-tu3uhe` per `DEC-027`.
- `BOT-C`: Can execute in parallel with `BOT-B`.
- `BOT-D`: Depends on `BOT-B` and `BOT-C`.
- `BOT-002`, `BOT-003`, `BOT-004`, `BOT-005`, `BOT-006`, `BOT-008`, `BOT-010`, `BOT-011`: Add `BOT-A` as dependency and refresh cited line numbers after `BOT-B` lands (note: `BOT-006` fixes unset `${VAR}` resolution globally and pairs well with `BOT-D`).
- `BOT-009` (README) and `BOT-012` (Architecture/Integrations docs): Depend on `BOT-D`.

---

## 4. Test & Verification Strategy

1. **Automated Unit Tests (`python -m pytest -q`, offline under `tests/conftest.py`):**
   - Extend `tests/conftest.py` (or add a dedicated fixture for local-render tests) to block `boto3.client`, `urllib.request.urlopen`, `InstagramService`, and `TelegramBot` in addition to `requests.*`.
   - `tests/test_migrations.py`: Verify `pre-issue-2 -> head`, `unstamped-0002 -> 0003`, and `alembic upgrade head` -> `downgrade -1` -> `upgrade head` on scratch SQLite DBs without data loss.
   - `tests/unit/test_text_only_timing.py`: Deterministic caption word timing distribution, empty/single-word edge cases, final timestamp `<= duration`.
   - `tests/unit/test_optional_voiceover.py`:
     - Unset / placeholder `ELEVENLABS_API_KEY`: `voiceoverSrc is None`, `durationOverrideSeconds == text_only_duration_seconds`, `tts_provider.generate` never called.
     - Configured ElevenLabs raising `TTSProviderError`: reel fails/skips, no text-only fallback, no DB success record.
   - `tests/unit/test_quality_gate.py`: Mocked `ffprobe`/`ffmpeg ebur128` covering valid pass, 720x1280 rejection (with logged reason), wrong fps/codec/duration, loudness out-of-range, true peak > -1.0 dBTP, and silence-only loudness skip.
   - `tests/unit/test_render_local_cli.py`: End-to-end mocked `--render-local 1` verifying exit 0, atomic move to `data/output/`, DB insert, zero calls to Telegram/S3/Instagram/APScheduler; plus failure path verifying non-zero exit, no leftover partial file in `data/output/`, and no DB record.
2. **TypeScript Typecheck (after `BOT-B` lands `renderer/`):**
   - `cd renderer && npx tsc --noEmit` exits 0.
3. **Real Local Render Verification (after `BOT-C` installs `ffmpeg`/`ffprobe` and `renderer` deps):**
   - With `ELEVENLABS_API_KEY` unset: `python main.py --render-local 1` exits 0 and writes 1 `.mp4` to `data/output/`.
   - `ffprobe` verifies `1080x1920`, `r_frame_rate=30/1`, `h264`, `aac`, duration within `±0.1s` of `text_only_duration_seconds + outro_padding_seconds` and within `3..90s`.
   - `ffmpeg -i <file> -af ebur128=peak=true -f null -` verifies `-15.5 <= I <= -12.5` LUFS and `Peak <= -1.0 dBTP` when music is present.
   - Optional voiceover smoke check if a human supplies ElevenLabs credentials.
4. **Manual Verification:**
   - Human watches one rendered text-only sample and signs off on visual/caption/audio quality.

