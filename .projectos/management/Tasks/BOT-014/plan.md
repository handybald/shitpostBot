# Plan — BOT-014

## Instructions for the developer (manager)

<!-- RUN-0027 · planning · manager · 2026-12-02T00:08:57+00:00 -->

# BOT-014: Proposed implementation backlog for ShitPoster (V2 issues #1 to #4, V3 #5 blocked)

## Scope
- Plan only. Epics and agent-sized tasks for GitHub issues #1 to #5 (all read in full with `gh issue view`; none has comments), in this order: **E0 repository hygiene → E1 #2 → E2 #1 → E3 #3 → E4 #4 → E5 #5 (blocked)**.
- Each task lists: GitHub issue, dependencies, affected components, acceptance criteria, tests, validation commands and non-goals.
- It also maps the existing backlog (BOT-001 to BOT-013) onto the new plan.

## Out of Scope
- Any implementation, file edit, commit, push, merge, branch deletion, history rewrite or force-push.
- Starting a Project OS run.
- Implementing V3 (#5).

## Requirements (non-negotiables applied to every task)
- No Pexels, Reddit or YouTube footage downloading anywhere in production code, and no silent stock fallback. A missing asset is an actionable error.
- Local generation on Apple Silicon behind interchangeable provider interfaces (AssetProvider, TTSProvider, SpeechAligner, AccessibilityDescriptionProvider, Publisher).
- Rendering uses Remotion plus FFmpeg and is deterministic. Output is 1080x1920, 30 fps, 10 to 15 s, 2 to 4 scenes, H.264/AAC.
- SQLite (with Alembic, non-destructive migrations) and Telegram stay.
- Voice-over, burned-in captions, SRT/VTT and accessibility descriptions in Turkish and English.
- Tests never use credentials, the network, real models or real social APIs. `tests/conftest.py` already blocks the network.

## Evidence (inspected read-only on 2026-12-02)
- **Branches:**
  - HEAD is `feature/issue-2-reliable-scheduler` (e161be2), one commit ahead of `main`/`origin/main` (0cb9e0d). It is unmerged.
  - Also present: `origin/feature/reel-composer-v2` (d5ae393), `origin/claude/other-code-chats-visibility-tu3uhe` (cf1a920) and `chore/BOT-001-…` (8635b0b, on top of e161be2).
- **Hygiene:**
  - Checked every commit in `git rev-list --all` (15 commits) with `git ls-tree`. None contains `*.db`, `*.db-wal`, `*.db-shm` or `settings.local.json`. Commit 0cb9e0d only changed `.gitignore`.
  - `.gitignore` already contains `*.db-wal`, `*.db-shm`, `*.db-journal` and `.claude/settings.local.json`.
  - `gitleaks git --redact --log-opts=--all .` scanned 15 commits and reported "no leaks found".
  - `.gitignore:32` has `lib/`, which would silently ignore `renderer/src/lib/`. The v2 commit message records exactly this problem.
  - `.projectos/`, `AGENTS.md` and `CLAUDE.md` are untracked.
- **Issue #2 status on e161be2:**
  - Already implemented: state machine, Alembic 0001/0002, `compute_next_slot`, typed Instagram exceptions with preflight, `/scheduler_status`, `/retry_failed`, `/publish_now`, stale-row recovery, `scripts/smoke_test_scheduler.py`.
  - `.venv/bin/python -m pytest -q` → **47 passed**.
  - Remaining `datetime.utcnow`: `src/database/repositories.py` lines 43, 81, 115, 153 (`approved_at`), 462, 468, 490, 516, 558, 560 and 601; `orchestrator.py` lines 474–480 and 704–710; `models.py` column defaults.
- **Issue #1 defects confirmed:**
  - `orchestrator.py` lines 37 and 86 construct `ContentDownloader`.
  - `gemini_content_generator.py:358` forces animal and fight search terms.
  - `video_generator.py:323` hardcodes `/usr/bin/ffmpeg`.
  - `content_downloader.py` and `pexels_downloader.py` exist, and README line 129 references Pexels.
- **Environment:**
  - `.venv` runs Python 3.9.6.
  - node, npm, gitleaks and `/usr/bin/say` are present.
  - **ffmpeg, ffprobe, mflux and whisper.cpp are not on PATH.**
  - `renderer/` does not exist on HEAD; it exists only on reel-composer-v2.
- **Prior decisions:**
  - DEC-026 = C: adopt reel-composer-v2, which uses Pexels/Pixabay/Jamendo, optional ElevenLabs and Gemini footage QC.
  - DEC-027 = A: add PEXELS_API_KEY as an optional variable.
  - DEC-030 = A: base BOT-001 on e161be2.
  - **DEC-026 and DEC-027 contradict the new non-negotiables** (see decision 1).

---

## E0: Repository hygiene and baseline (before any feature work)

### E0-1: Hygiene audit, `.gitignore` hardening, full-history secret scan, prepared (not executed) history-rewrite runbook
- **Issue:** #1 ("Remove database/bot.db-wal/-shm from tracking"), plus this objective.
- **Depends on:** nothing.
- **Components:** `.gitignore`, `.projectos/management/Knowledge/Runbooks/` (edit the existing README or add one runbook), `Knowledge/Testing.md`.
- **Requirements:**
  - Run `git rm --cached` only for files that are actually tracked. The evidence says none are, so this should be a verified no-op.
  - Keep the SQLite runtime and `.claude/settings.local.json` patterns.
  - Anchor or except `lib/` so that `renderer/src/lib/` is not ignored.
  - Add patterns for generated media and models: `renderer/node_modules/`, `renderer/out/`, `*.safetensors`, `*.gguf`, `*.bin` model files and the output root.
  - Re-run the full-history scan.
  - Write a `git filter-repo` runbook marked **"DO NOT EXECUTE without explicit user approval; force-push required"**, with backup, rewrite, verify and coordination steps.
- **Acceptance criteria:**
  - `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'` prints nothing.
  - `git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json` exits 0.
  - `git check-ignore -q renderer/src/lib/x.ts` exits 1, meaning the path is not ignored.
  - `gitleaks git --redact --log-opts=--all .` exits 0, and the output is recorded as redacted.
  - The runbook exists and its steps are not executed: `git reflog` shows no rewrite and the remote is unchanged.
- **Tests:** none (configuration only); the checks above are the verification.
- **Validation commands:** the commands above, plus `python -m pytest -q`.
- **Non-goals:**
  - Rewriting history or force-pushing.
  - Deleting branches.
  - Deciding whether `.projectos/`, `AGENTS.md` and `CLAUDE.md` are tracked (owner decision).

### E0-2: BOT-001, pytest configuration (existing task, re-based on e161be2 per DEC-030)
- **Depends on:** E0-1.
- **Acceptance criteria:** `python -m pytest -q` exits 0 with at least 47 tests.

### E0-3: Python runtime baseline (subject to decision 2)
- **Depends on:** E0-2.
- **Components:** `requirements.txt`, `install.sh`, the runbook.
- **Requirements:** recreate `.venv` on the chosen Python version and pin the minimum in docs.
- **Acceptance criteria:** `python --version` matches the decision, and `python -m pytest -q` plus `python -m compileall src` exit 0.
- **Non-goals:** dependency upgrades that are not needed for the version change.

## E1: Issue #2, reliable scheduler and Instagram publishing (largely implemented on e161be2)

### E1-1: Gap audit of e161be2 against the issue #2 Definition of Done (reviewer)
- **Depends on:** E0-2.
- **Output:** a traceability matrix covering every required test and DoD bullet, each marked implemented or gap, with file:line evidence.
- **Acceptance criteria:** each issue #2 bullet is mapped to evidence or a gap.

### E1-2: Close gaps
- **Depends on:** E1-1.
- **Components:** `src/database/repositories.py`, `src/controllers/orchestrator.py`, `src/utils/datetime_helpers.py`, `tests/`.
- **Requirements:** replace every `datetime.utcnow` in scheduling and publishing paths (including `approved_at` at `repositories.py:153`) with `now_utc` / `utc_for_db`, and add a guard test.
- **Acceptance criteria:**
  - `git grep -n "utcnow" -- src/controllers/orchestrator.py src/database/repositories.py src/services/instagram.py src/utils/datetime_helpers.py` prints nothing. Other modules, if left as they are, must be listed in the PR.
  - `git grep -n "v19" -- config src` matches only the warning comment.
  - `python scripts/smoke_test_scheduler.py` prints the transitions pending→publishing→published exactly once.
  - `python -m pytest -q` and `python -m compileall src` exit 0.
- **Non-goals:** YouTube, video pipeline.

### E1-3: Human-approved PR and merge of `feature/issue-2-reliable-scheduler` → `main` (formerly BOT-A)
- **Depends on:** E1-2.
- **Acceptance criteria:**
  - `alembic upgrade head` on a copy of the production `database/bot.db` keeps the row counts of reels and scheduled_posts.
  - The manual Telegram checks pass: `/scheduler_status`, plus approve showing "scheduled" only on success.
  - Issue #2 is closed with a link to the PR.

### E1-4: Telegram and approval correctness (existing BOT-002, BOT-003, BOT-004, BOT-005)
- **Depends on:** E1-3.
- **Requirements:** refresh the line references after the merge.

### E1-5: Low-risk cleanups (existing BOT-006, BOT-008, BOT-010, BOT-011)
- **Depends on:** E1-3.
- **Note:** may run in parallel with E2, but each must merge before the E2 task that touches the same file.

## E2: Issue #1, scene-based local AI video pipeline
Depends on E1-3, decision 1 (supersede DEC-026/027) and decision 3 (Remotion licence).

### E2-1: Toolchain and executable resolution
- **Components:** new `src/utils/executables.py`, `config/config.yaml` (`tools.ffmpeg_bin`, `ffprobe_bin`, `node_bin`, `npx_bin`), `video_generator.py:323`, the ffprobe calls in `instagram.py` and `quality_checker.py`, the runbook (Homebrew ffmpeg, Node LTS).
- **Acceptance criteria:**
  - `git grep -n '/usr/bin/' -- src` prints nothing.
  - A missing executable raises an error naming the config key and the install hint (test).
  - `ffprobe -version` works on the render Mac (manual, recorded).
- **Non-goals:** renderer code.

### E2-2: ContentPlan and Scene models (Pydantic v2, added explicitly to requirements)
- **Components:** new `src/content_plan/` package, plus a JSON Schema export for the renderer.
- **Requirements:** implement every field and validation rule from #1:
  - language is `tr` or `en`, duration is 10.0 to 15.0 s, and there are 2 to 4 scenes;
  - scenes are ordered and non-overlapping, and the total matches the duration within ±1/30 s;
  - every duration is positive;
  - asset paths stay inside the asset root;
  - `accessibility_description` and `voiceover_audio_path` may be null.
- **Tests:**
  - valid and invalid plans;
  - each rule above;
  - path traversal (`../`, absolute paths outside the root, symlink escape).
- **Validation:** `python -m pytest -q`.

### E2-3: AssetProvider protocol, plus LocalAssetProvider, FakeAssetProvider and AiVideoProvider stub
- **Depends on:** E2-2.
- **Requirements:**
  - LocalAssetProvider validates extension, duration and orientation.
  - The ai_video provider returns "provider not configured".
  - No provider ever reaches the network.
- **Tests:** fake generation, local validation, and the "not configured" error.

### E2-4: MFluxImageProvider
- **Depends on:** E2-1 and E2-3.
- **Requirements:**
  - Call it with a subprocess argument array (never `shell=True`).
  - Model, quantization, seed, dimensions and output root are configurable.
  - Write a sidecar JSON with prompt, seed, model and output path.
  - Detect a missing executable or model.
- **Tests:** use a fake executable script in a tmp dir, and include the missing-binary and missing-model errors.
- **Manual check:** one real generation on the M5, recorded. Subject to decision 5.

### E2-5: Remotion renderer project `renderer/` (TypeScript)
- **Depends on:** E0-1 (the `lib/` ignore fix) and E2-2 (the schema).
- **Approach:** re-implement it. The v2 renderer may be used as reference only: the pinned Remotion version that avoids the CVE and the caption line utilities. **Do not merge the v2 branch.**
- **Requirements:**
  - 1080x1920, 30 fps, duration exactly as in the plan.
  - Still images and local video.
  - Deterministic motion presets: `push_in`, `pull_out`, `pan_left`, `pan_right`, `parallax`, `static`.
  - Transitions `cut`, `fade`, `flash`, plus colour grades.
  - Optional voice-over, music and timed-caption inputs, with a caption safe area.
  - No black bars (cover-fit).
  - H.264/AAC output.
- **Tests:** `npm --prefix renderer test` (timeline math, preset determinism). `npm --prefix renderer run render:smoke` uses tiny checked-in fixtures (under 200 KB) and asserts with ffprobe: 1080x1920, `r_frame_rate` 30/1, duration equal to the plan within 1 frame.
- **Non-goals:** TTS and caption generation.

### E2-6: Python renderer adapter
- **Depends on:** E2-1, E2-2 and E2-5.
- **Components:** new `src/rendering/`.
- **Requirements:**
  - Write the validated plan JSON and invoke the renderer through the configured node/npx.
  - Probe the output with ffprobe and fail if the resolution, fps, duration or codec is wrong.
  - Rendering the same plan and seed twice gives identical timeline metadata.
- **Tests:** fake renderer, a probe failure (720x1280 rejected), determinism.

### E2-7: Gemini generator → ContentPlan (absorbs BOT-007, `google-genai` in requirements)
- **Depends on:** E2-2.
- **Requirements:**
  - Remove `video_search_terms` and the forced animal/fight prompt (`gemini_content_generator.py:358`).
  - Generate a timeline with scene prompts and negative prompts in `tr` or `en`.
  - Invalid LLM output is retried a bounded number of times and then fails. There is never a stock fallback.
- **Tests:** a mocked LLM; valid and invalid output; Turkish characters.

### E2-8: Orchestrator integration and migration
- **Depends on:** E2-3, E2-6 and E2-7.
- **Requirements:**
  - Replace `ContentDownloader` (`orchestrator.py:37,86`) with AssetProvider plus the renderer.
  - Alembic 0003 adds nullable `content_plan_json` and `content_plan_id` to the generated-reel table.
  - The Telegram preview shows a plan summary.
  - Telegram approval and scheduling behave as before.
- **Tests:**
  - The orchestrator uses AssetProvider, verified with a mock.
  - Migration upgrade and downgrade keep existing rows.
  - The existing scheduler tests still pass.

### E2-9: Remove legacy stock code and update docs (absorbs BOT-009)
- **Depends on:** E2-8.
- **Requirements:** delete `src/services/content_downloader.py` and `pexels_downloader.py` unless some import requires them; remove PEXELS from `.env.example`, `setup_credentials.py`, `validate_deployment.py` and README (supersedes DEC-027).
- **Tests:** an import-graph test showing that no `pexels`, `pixabay`, `reddit`, `yt_dlp` or `youtube_dl` reference is reachable from `src/`.
- **Acceptance criteria:** `git grep -n -i -E 'pexels|yt.dlp|reddit' -- src config .env.example README.md` prints nothing.

### E2-10: Batch render command
- **Depends on:** E2-8.
- **Example:** `python main.py render-batch plans/*.json`.
- **Requirements:**
  - Five plan files render five distinct videos.
  - The run resumes from a manifest and skips items that already succeeded.
  - Logs carry plan_id, scene_id, provider, seed, status and output_path.
- **Tests:** a resume test (one item fails, the re-run renders only that one) and a log field test.
- **Acceptance criteria:**
  - Manual: five real outputs, all 1080x1920, 30 fps, 10 to 15 s, with 2 to 4 scenes each, checked by ffprobe.
  - A human signs off on visual quality.
  - Issue #1 is closed.

## E3: Issue #3, TTS, captions and accessibility
Depends on E2-10.

### E3-1: Artifact data model
- **Requirements:**
  - Alembic 0004 adds nullable fields: language, voiceover_text, audio path, transcript, timing JSON, SRT and VTT paths, accessibility_description, on-screen text summary, `contains_synthetic_media`, validation status and issues.
  - A configured output root outside the repository.
- **Tests:** migration preserves existing rows.

### E3-2: TTSProvider and MacOSSayTTSProvider plus a fake
- **Requirements:**
  - Call `say` with a subprocess array and configurable tr/en voices. Detect missing voices with `say -v '?'`.
  - Normalise loudness to the project target with FFmpeg loudnorm, without clipping.
  - Keep the exact audio file.
- **Tests:** a fake, unsupported OS, a missing voice.

### E3-3: SpeechAligner and WhisperCppAligner plus a fake
- **Requirements:**
  - Configured through `WHISPER_CPP_BIN` and `WHISPER_MODEL_PATH`.
  - A word error rate above a configurable threshold counts as a mismatch.
- **Tests:** a fake aligner, a missing binary or model, mismatch detection.

### E3-4: Caption segmentation and SRT/VTT
- **Requirements:**
  - UTF-8 SRT and WebVTT serialiser and parser.
  - At most 2 lines and a configurable number of characters per line.
  - Timing comes from the alignment.
  - A single timed-caption JSON drives both the burned-in captions and the caption files.
  - Renderer caption component in the safe area, with high contrast and an outline.
- **Tests:**
  - Turkish Unicode and punctuation, English.
  - Round-trip parse.
  - Video, SRT and VTT durations agree within 100 ms.
  - Readability segmentation.

### E3-5: AccessibilityDescriptionProvider (LLM through the existing `llm_provider`) plus a fake and a validator
- **Requirements:**
  - Non-empty output with no hashtags.
  - Does not copy the marketing caption.
  - Grounded only in plan and render metadata.
- **Tests:** empty output blocks approval, no hashtags, no duplicated caption.

### E3-6: Pipeline wiring
- **Flow:** plan → TTS → align → captions → render with audio → validate → persist.
- **Requirements:** voice-over longer than the plan duration fails with an actionable error; it is never silently truncated.
- **Tests:** a fake-provider end-to-end render.

### E3-7: Telegram approval gate and platform metadata mapping
- **Telegram preview:** language and voice, voice-over text, description, caption validation result, plus buttons to regenerate voice, regenerate description, or override with explicit confirmation.
- **Approval is blocked when:** audio is missing, alignment is missing, captions fail parsing, safe-area or contrast validation fails, the transcript mismatch exceeds the threshold, or the description is empty.
- **Instagram:** append the description to the caption with a separator. Do not send an `alt_text` parameter.
- **YouTube:** build the metadata DTO for E4 (caption file, language, `contains_synthetic_media`).
- **Tests:** each blocking rule; the platform mapping.
- **Acceptance criteria:** `python -m pytest -q`, `python -m compileall src` and `npm --prefix renderer test` pass. Issue #3 is closed.

## E4: Issue #4, YouTube Shorts and multi-platform publishing
Depends on E1-3 and E3-7.

### E4-1: Publication model
- **Requirements:**
  - Alembic 0005 adds a Publication table with all fields from #4 and a unique constraint on (reel_id, platform, channel_key).
  - Copy ScheduledPost and PublishedPost data into Instagram Publication rows. The legacy tables stay.
  - Document rollback.
- **Tests:** upgrade and downgrade with data, and the row counts match.

### E4-2: Publisher protocol
- **Requirements:**
  - Implement `validate_configuration`, `prepare`, `publish` and `get_status`.
  - Adapt InstagramService to it.
  - Move the scheduler's claim, retry and recovery to Publication with the same semantics as #2.
- **Tests:** the ported #2 tests still pass, and states stay independent per platform.

### E4-3: YouTube OAuth
- **Requirements:**
  - Pin google-api-python-client, google-auth, google-auth-oauthlib and google-auth-httplib2.
  - CLI commands `youtube-auth` (installed-app flow) and `youtube-whoami` (read-only).
  - Token store as chosen in decision 4.
  - Redact secrets in logs and Telegram.
- **Tests:** token load and refresh, redaction.

### E4-4: YouTubePublisher upload
- **Requirements:**
  - Resumable `videos.insert` with the metadata from #4.
  - Scheduled posts: upload as private with `publishAt` in UTC ISO 8601.
  - Store the external ID immediately.
  - A retry reconciles by external ID instead of uploading a duplicate.
  - Poll processing status.
  - Report the unverified-project private restriction as an account condition.
- **Tests:**
  - All required #4 cases, with the Google client fully mocked.
  - A conftest test shows no network access.

### E4-5: Caption track upload
- **Requirements:** upload with `captions.insert`. A caption failure is stored separately, and accessibility is not marked complete when the upload fails.
- **Tests:** caption success, caption failure.

### E4-6: Telegram target choice
- **Requirements:**
  - Choose Instagram, YouTube or Both.
  - Edit per-platform metadata.
  - Show status and URL for each Publication.
- **Tests:** Both creates exactly two Publication rows.

### E4-7: Startup configuration validation and setup docs
- **Requirements:**
  - Validate the `YOUTUBE_*` variables at startup.
  - Add a new-Mac setup runbook and a manual checklist for a private test upload.
- **Acceptance criteria:** the manual private upload is recorded. Issue #4 is closed.

## E5: Issue #5, V3 Telegram video studio (BLOCKED)

### E5-1: Architecture proposal and migration plan (BLOCKED)
- **Blocked until:** issues #1, #2, #3 and #4 are closed.
- **Implementation:** none.
- **Unblock criterion:** `gh issue view N --json state` returns CLOSED for N = 1 to 4.

---

## Mapping of the existing backlog
| Existing task | Becomes |
|---|---|
| BOT-001 | E0-2 |
| BOT-002, BOT-003, BOT-004, BOT-005 | E1-4 |
| BOT-006, BOT-008, BOT-010, BOT-011 | E1-5 |
| BOT-007 | Folded into E2-7 |
| BOT-009 | Folded into E2-9 |
| BOT-012 | After E2-10, then refreshed after E4 |

**BOT-013's sub-plan becomes obsolete if decision 1 = A:**
- BOT-A is kept as E1-3.
- BOT-B (rebase v2) is cancelled.
- BOT-C becomes E2-1.
- BOT-D is replaced by E2-6 and E2-10.

**Branches:**
- `reel-composer-v2` and `claude/other-code-chats-visibility-tu3uhe` are closed as superseded and are not deleted without approval.

## Specialists
- Python developer: E0, E1, E2-1 to E2-4, E2-6 to E2-10, E3, E4.
- TypeScript/Remotion developer: E2-5 and the renderer part of E3-4.
- Reviewer: E1-1 and every PR.
- Human: decisions, merges, visual quality sign-off, real-device smoke tests.

## Assumptions and inferences (not verified)
- Remotion licence terms (free for individuals and very small companies) apply to this project. This is inference, so it is decision 3.
- The existing loudness target is −14 LUFS. This comes from earlier BOT-013 planning and was not re-checked.
- The macOS `say` voices for Turkish and English are installed. Not checked.
- mflux needs Python ≥3.10. It is invoked as a separate executable, so it does not block a project that runs on Python 3.9.

## Acceptance Criteria (for this planning task)
- [x] Issues #1 to #5 read in full.
- [x] Repository inspected with cited evidence.
- [x] Epics and tasks follow the required order, and #5 is blocked.
- [x] Every task has a dependency, components, acceptance criteria, tests, validation and non-goals (stated per task or inherited from its epic).
- [x] The hygiene task comes first; history rewrite is prepared, not executed.
- [ ] Human approves the backlog and decisions 1 to 6.

## Instructions for the developer (manager)

<!-- RUN-0027 · planning · manager · 2026-12-02T00:12:07+00:00 -->

# BOT-014: Final backlog for ShitPoster
Covers V2 issues #1 to #4. Issue #5 (V3) stays blocked.

## Scope
- This is a plan only. It contains epics and agent-sized tasks with:
  - GitHub issue traceability
  - dependencies
  - affected components
  - acceptance criteria
  - tests
  - validation commands
  - non-goals
- Order: **E0 hygiene → E1 (#2) → E2 (#1) → E3 (#3) → E4 (#4) → E5 (#5, blocked)**.
- It maps the existing backlog (BOT-001 to BOT-013) onto these epics.

## Out of Scope
- Any implementation or file edit.
- Commit, push, merge, branch deletion, history rewrite or force-push.
- Starting a Project OS run.
- Implementing V3 (#5).

## Requirements (non-negotiables; they apply to every task)
1. Never download from Pexels, Pixabay, Reddit or YouTube, and never fall back silently to stock footage. A missing asset raises an actionable error.
2. All generation runs locally on Apple Silicon, behind interchangeable provider protocols: AssetProvider, TTSProvider, SpeechAligner, AccessibilityDescriptionProvider and Publisher.
   - Per DEC-037, a provider runs on the machine that invokes it, and assets move through a configured shared or synced `asset_root`.
   - Remote invocation is a later, separate provider.
3. Rendering uses Remotion and FFmpeg and is deterministic. Output: 1080x1920, 30 fps, 10–15 s, 2–4 scenes, H.264/AAC.
   - Per DEC-035, the free Remotion licence applies. Remotion is re-implemented per DEC-033, using v2 only as reference for the version pin and caption utilities.
4. Keep SQLite with non-destructive Alembic migrations, and keep Telegram.
5. Turkish and English are supported for voice-over, burned-in captions, SRT/VTT files and accessibility descriptions.
6. Tests never use credentials, the network, real models or real social APIs. `tests/conftest.py` already blocks network access.
7. Runtime: Python 3.12 (DEC-034).

## Decisions applied
| Decision | Choice | Effect on the backlog |
|---|---|---|
| DEC-033 | A | DEC-026 and DEC-027 are superseded. The renderer is written fresh in E2-5. The branches `origin/feature/reel-composer-v2` and `origin/claude/other-code-chats-visibility-tu3uhe` are marked superseded but **not deleted** (task E0-4). |
| DEC-034 | A | E0-3 upgrades to Python 3.12. |
| DEC-035 | A | E2-5 is unblocked. The licence confirmation is recorded in `Knowledge/Integrations.md`. |
| DEC-036 | A | E4-3 uses `keyring` (macOS Keychain). `YOUTUBE_TOKEN_STORE=keyring:<service>/<account>`. |
| DEC-037 | A | E2-1 adds a configurable `asset_root` (local or synced path). E2-4 runs mflux on whichever machine invokes it. |
| DEC-038 | A | E0-1 writes the runbook marked **NOT NEEDED – DO NOT EXECUTE**. |

## Evidence (read-only, 2026-12-02)
- **Branch:** HEAD is e161be2 on `feature/issue-2-reliable-scheduler`, one commit ahead of `main` (0cb9e0d).
- **Untracked runtime files:** `git ls-files` shows no tracked `*.db`, `*.db-wal`, `*.db-shm` or `.claude/settings.local.json`.
  - The planning step checked all 15 commits on every ref. Commit 0cb9e0d only changed `.gitignore`.
- **`.gitignore`:**
  - Lines 87, 88 and 92 already cover `*.db-wal`, `*.db-shm` and `.claude/settings.local.json` (`git check-ignore -v`).
  - Line 32, `lib/`, would ignore `renderer/src/lib/`.
- **Secret scan:** `gitleaks git --redact --log-opts=--all .` reported no leaks (planning step).
- **Tests:** `.venv` is Python 3.9.6, and the test suite gives 47 passed on e161be2.
- **Missing tools:** ffmpeg, ffprobe, mflux and whisper.cpp are not on PATH.
- **Issue #1 defects found in the code:**
  - `orchestrator.py` lines 37 and 86 still construct `ContentDownloader`.
  - `gemini_content_generator.py:358` forces animal/fight search terms.
  - `video_generator.py:323` hardcodes `/usr/bin/ffmpeg`.
  - `pexels_downloader.py` and `content_downloader.py` are still present.
- **Remaining `datetime.utcnow` calls** (planning-step inspection):
  - `repositories.py` lines 43, 81, 115, 153, 462, 468, 490, 516, 558, 560 and 601
  - `orchestrator.py` lines 474–480 and 704–710
  - the column defaults in `models.py`
- **GitHub issues:** `gh issue list` shows issues #1 to #4 open as "[V2][Implementation-ready]" and #5 open as "[V3][Blocked epic]".

---

## E0: Repository hygiene and baseline
Required before any feature work.

### E0-1: Hygiene audit, `.gitignore` hardening, secret scan, runbook (new)
- **GitHub issue:** #1 (hygiene note) and the BOT-014 objective.
- **Depends on:** none.
- **Components:**
  - `.gitignore`
  - `.projectos/management/Knowledge/Runbooks/` (add a history-rewrite runbook, linked from its README)
  - `Knowledge/Testing.md`
- **Requirements:**
  - Run `git rm --cached` only on files that are actually tracked. This is expected to be a verified no-op, and the PR should record the evidence.
  - Keep the SQLite runtime patterns (`*.db`, `*.db-wal`, `*.db-shm`, `*.db-journal`) and the `.claude/settings.local.json` pattern.
  - Anchor `lib/` to `/lib/`, or add `!renderer/src/lib/`.
  - Add ignore patterns for:
    - `renderer/node_modules/` and `renderer/out/`
    - the generated output root
    - model weights (`*.safetensors`, `*.gguf`)
  - Run a full-history gitleaks scan with `--redact`.
  - Runbook: write the `git filter-repo` steps (backup, rewrite, verify, force-push, coordination). Mark it **"NOT NEEDED (DEC-038) – DO NOT EXECUTE without explicit user approval"**.
- **Acceptance criteria:**
  1. `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'` prints nothing.
  2. `git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json` exits 0.
  3. `git check-ignore -q renderer/src/lib/x.ts` exits 1.
  4. `gitleaks git --redact --log-opts=--all .` exits 0. Only redacted output is recorded.
  5. The runbook exists, and nothing was rewritten: `git reflog` and the remote refs are unchanged.
- **Tests:** none (configuration only); the commands above are the verification.
- **Validation:** the commands above, plus `python -m pytest -q`.
- **Non-goals:**
  - Rewriting history or force-pushing.
  - Deleting branches.
  - Deciding whether `.projectos/`, `AGENTS.md` and `CLAUDE.md` are tracked (owner choice).

### E0-2: pytest configuration (existing BOT-001, based on e161be2 per DEC-030)
- **Depends on:** E0-1.
- **Acceptance criteria:** `python -m pytest -q` exits 0 with at least 47 tests and no collection warnings from the configuration.
- **Non-goals:** new tests beyond the configuration.

### E0-3: Python 3.12 baseline (new, per DEC-034)
- **Depends on:** E0-2.
- **Components:** `.venv` (local only), `requirements.txt`, `install.sh`, README, the runbook.
- **Requirements:**
  - Recreate `.venv` on Python 3.12.
  - Document `requires-python >=3.12`.
  - Fix only the incompatibilities the upgrade causes.
- **Acceptance criteria:**
  - `.venv/bin/python --version` reports 3.12.x.
  - `python -m pytest -q` and `python -m compileall -q src` exit 0.
  - `pip check` exits 0.
- **Non-goals:** upgrades that the version change does not require.

### E0-4: Mark the superseded branches (new, per DEC-033)
- **Depends on:** none (can run in parallel).
- **Requirements:**
  - Record in `Knowledge/Architecture.md` that reel-composer-v2 and the claude branch are superseded, and which v2 items are reused as reference (the Remotion version pin and the caption line utilities).
  - Do **not** delete the branches.
- **Acceptance criteria:**
  - `git branch -a` still lists both branches.
  - The Architecture note cites DEC-033.

## E1: Issue #2, reliable scheduler and Instagram publishing
Largely implemented on e161be2.

### E1-1: Gap audit of e161be2 against the issue #2 Definition of Done (reviewer)
- **Depends on:** E0-3.
- **Output:** a traceability matrix in the structured result. Each required test and each DoD bullet is marked "implemented" with file:line evidence, or "gap".
- **Acceptance criteria:** every issue #2 bullet is mapped.
- **Non-goals:** code changes.

### E1-2: Close the gaps
- **Depends on:** E1-1.
- **Components:**
  - `src/database/repositories.py`
  - `src/database/models.py`
  - `src/controllers/orchestrator.py`
  - `src/utils/datetime_helpers.py`
  - `tests/`
- **Requirements:**
  - Replace every `datetime.utcnow` on the scheduling and publishing paths (including `approved_at`) with `now_utc` / `utc_for_db`.
  - Add a guard test.
  - Close any further gaps found in E1-1.
- **Acceptance criteria:**
  - `git grep -n utcnow -- src/controllers/orchestrator.py src/database src/services/instagram.py src/utils/datetime_helpers.py` prints nothing.
  - `python scripts/smoke_test_scheduler.py` shows the transitions pending → publishing → published exactly once.
  - `python -m pytest -q` and `python -m compileall -q src` exit 0.
- **Non-goals:** YouTube and the video pipeline.

### E1-3: Human-approved PR and merge of `feature/issue-2-reliable-scheduler` into `main`
- **Depends on:** E1-2.
- **Acceptance criteria:**
  - `alembic upgrade head` on a **copy** of `database/bot.db` keeps the row counts of reels and scheduled_posts.
  - Manual Telegram checks pass: `/scheduler_status`, `/retry_failed`, and approve replies "scheduled" only on success.
  - The PR links issue #2. Issue #2 is closed after the merge (human action).

### E1-4: Telegram and approval correctness (existing BOT-002, BOT-003, BOT-004, BOT-005)
- **Depends on:** E1-3.
- **Requirements:** re-base and refresh the line references after the merge.
- **Acceptance criteria:** each task meets its own acceptance criteria, and `pytest` passes.

### E1-5: Low-risk cleanups (existing BOT-006, BOT-008, BOT-010, BOT-011)
- **Depends on:** E1-3.
- **Scheduling:** may run in parallel with E2. Each cleanup must merge before any E2 task that touches the same file.

## E2: Issue #1, scene-based local AI video pipeline
- **Depends on:** E1-3.
- **Unblocked by:** DEC-033 and DEC-035.

### E2-1: Toolchain, executable resolution and asset root
- **Components:**
  - new `src/utils/executables.py`
  - `config/config.yaml`: `tools.ffmpeg_bin`, `tools.ffprobe_bin`, `tools.node_bin`, `tools.npx_bin`, `paths.asset_root`, `paths.output_root`
  - `video_generator.py:323`
  - the ffprobe calls in `instagram.py` and `quality_checker.py`
  - the runbook (Homebrew ffmpeg, Node LTS, and the DEC-037 synced-root setup)
- **Acceptance criteria:**
  - `git grep -n '/usr/bin/' -- src` prints nothing.
  - A missing executable raises an error naming its config key and an install hint (tested).
  - `ffprobe -version` runs on the render Mac (manual check, recorded).
- **Tests:** resolver with a temporary PATH, plus the missing-binary case.
- **Non-goals:** renderer code.

### E2-2: ContentPlan and Scene models
- **Dependency:** Pydantic v2, pinned in `requirements.txt`.
- **Components:**
  - new `src/content_plan/`
  - a JSON Schema export to `renderer/schema/`
- **Requirements (all rules from issue #1):**
  - `language` is `tr` or `en`.
  - Duration is 10.0–15.0 s, with 2–4 scenes.
  - Scenes are ordered and non-overlapping.
  - Scene durations sum to the total within ±1/30 s, and every duration is greater than 0.
  - Asset paths resolve inside `asset_root`.
  - `accessibility_description` and `voiceover_audio_path` may be null.
- **Tests:** valid and invalid plans, each rule, and path traversal (`../`, absolute paths, symlink escape).
- **Validation:** `python -m pytest -q`.

### E2-3: AssetProvider protocol
- **Depends on:** E2-2.
- **Implementations:** LocalAssetProvider, FakeAssetProvider, and an AiVideoProvider stub.
- **Requirements:**
  - LocalAssetProvider validates extension, duration and orientation.
  - The AI-video stub raises "provider not configured".
  - No provider ever uses the network.
- **Tests:** the fake provider, local validation, the "not configured" error, and the no-network conftest.

### E2-4: MFluxImageProvider
- **Depends on:** E2-1 and E2-3.
- **Requirements:**
  - Invoke through a subprocess argument list, never with `shell=True`.
  - Model, quantization, seed, size and output directory are configurable.
  - Write a sidecar JSON with prompt, seed, model and path.
  - A missing binary or model is detected and raises an actionable error.
  - Per DEC-037, it runs locally on whichever Mac invokes it and writes into `asset_root`.
- **Tests:** a fake executable script in a tmp dir; the missing-binary and missing-model cases.
- **Manual check:** one real generation on the M5, recorded.

### E2-5: Remotion renderer `renderer/` (TypeScript, re-implemented)
- **Depends on:** E0-1 (the `lib/` ignore fix) and E2-2 (the schema).
- **Reference only:** the v2 Remotion version pin and its caption utilities. **Do not merge v2.**
- **Requirements:**
  - Output 1080x1920 at 30 fps, with exactly the duration in the plan.
  - Inputs: still images or local video.
  - Deterministic motion presets: `push_in`, `pull_out`, `pan_left`, `pan_right`, `parallax`, `static`.
  - Transitions `cut`, `fade`, `flash`, plus colour grades.
  - Optional voice-over, music and timed-caption inputs, with a caption safe area.
  - Cover-fit, with no black bars.
  - H.264/AAC output.
- **Tests:**
  - `npm --prefix renderer test` covers the timeline math and preset determinism.
  - `npm --prefix renderer run render:smoke` renders fixtures under 200 KB. ffprobe then checks for 1080x1920, `r_frame_rate` 30/1, and the plan duration within ±1 frame.
- **Non-goals:** TTS and caption generation.

### E2-6: Python renderer adapter (`src/rendering/`)
- **Depends on:** E2-1, E2-2 and E2-5.
- **Requirements:**
  - Write the validated plan JSON, then call the renderer through the configured node/npx.
  - Probe the result with ffprobe and fail on a wrong resolution, fps, duration or codec.
  - Rendering the same plan with the same seed gives identical timeline metadata.
- **Tests:** a fake renderer, a probe rejection (720x1280 is rejected), and determinism.

### E2-7: Gemini generator produces a ContentPlan (absorbs BOT-007)
- **Depends on:** E2-2.
- **Dependency:** `google-genai`, pinned.
- **Requirements:**
  - Remove `video_search_terms` and the forced animal/fight prompt (`:358`).
  - Generate scene prompts and negative prompts in `tr` or `en`.
  - Retry invalid LLM output a bounded number of times, then fail. There is no stock fallback.
- **Tests:** a mocked LLM, valid and invalid output, and Turkish characters.

### E2-8: Orchestrator integration and migration 0003
- **Depends on:** E2-3, E2-6 and E2-7.
- **Requirements:**
  - Replace `ContentDownloader` (`orchestrator.py:37,86`) with AssetProvider plus the renderer.
  - Alembic 0003 adds nullable `content_plan_json` and `content_plan_id` to the generated-reel table.
  - The Telegram preview shows a plan summary.
  - Approval and scheduling behave as before.
- **Tests:**
  - The orchestrator uses AssetProvider (mocked).
  - Migration upgrade and downgrade keep existing rows.
  - The #2 tests still pass.

### E2-9: Remove the legacy stock code and update docs (absorbs BOT-009, supersedes DEC-027)
- **Depends on:** E2-8.
- **Requirements:**
  - Delete `src/services/content_downloader.py` and `src/services/pexels_downloader.py`.
  - Remove the PEXELS variables from `.env.example`, `setup_credentials.py`, `validate_deployment.py` and README.
- **Tests:** an import-graph test proving that no `pexels`, `pixabay`, `reddit`, `yt_dlp` or `youtube_dl` reference is reachable from `src/`.
- **Acceptance criteria:** `git grep -n -i -E 'pexels|pixabay|yt.dlp|reddit' -- src config .env.example README.md` prints nothing.

### E2-10: Batch render command
- **Depends on:** E2-8.
- **Command:** `python main.py render-batch plans/*.json`.
- **Requirements:**
  - One distinct video per plan.
  - Resume from a manifest, skipping items that already succeeded.
  - Logs carry plan_id, scene_id, provider, seed, status and output_path.
- **Tests:** a resume test (only the failed item is re-run) and a test for the log fields.
- **Acceptance criteria:**
  - Manual: 5 real outputs. ffprobe shows each is 1080x1920, 30 fps, 10–15 s, with 2–4 scenes.
  - A human signs off on visual quality.
  - Issue #1 is closed.

## E3: Issue #3, TTS, captions and accessibility
Depends on E2-10.

### E3-1: Artifact model, migration 0004
- **Requirements:** add nullable fields:
  - language
  - voiceover_text
  - audio path
  - transcript
  - timing JSON
  - SRT and VTT paths
  - accessibility_description
  - on-screen text summary
  - `contains_synthetic_media`
  - validation status and issues
- All artifacts are written under `output_root`, outside the repository.
- **Tests:** the migration keeps existing rows.

### E3-2: TTSProvider
- **Implementations:** MacOSSayTTSProvider and a fake.
- **Requirements:**
  - Call `say` through a subprocess argument list, with configurable tr and en voices.
  - Detect missing voices using `say -v '?'`.
  - Normalise loudness with FFmpeg `loudnorm`, without clipping.
- **Tests:** the fake, an unsupported OS, and a missing voice.

### E3-3: SpeechAligner
- **Implementations:** WhisperCppAligner and a fake.
- **Requirements:**
  - Configured with `WHISPER_CPP_BIN` and `WHISPER_MODEL_PATH`.
  - A word error rate above a configurable threshold counts as a mismatch.
- **Tests:** the fake, a missing binary or model, and mismatch detection.

### E3-4: Caption segmentation and SRT/VTT
- **Requirements:**
  - UTF-8 SRT and WebVTT serialisation and parsing.
  - At most 2 lines per caption, with a configurable number of characters per line.
  - Timing comes from the alignment.
  - One timed-caption JSON drives both the burned-in captions and the caption files.
  - The renderer caption component sits in the safe area, in high contrast with an outline.
- **Tests:**
  - Turkish Unicode and English text.
  - Round-trip parsing.
  - The video, SRT and VTT durations agree within 100 ms.
  - Readable segmentation.

### E3-5: AccessibilityDescriptionProvider
- **Implementations:** one using the existing `llm_provider`, a fake, and a validator.
- **Requirements:**
  - The description is not empty and contains no hashtags.
  - It does not copy the marketing caption.
  - It is grounded only in the plan and render metadata.
- **Tests:** each rule above.

### E3-6: Pipeline wiring
- **Flow:** plan → TTS → alignment → captions → render with audio → validate → persist.
- **Requirements:** if the voice-over is longer than the plan, fail with an actionable error. Never truncate it.
- **Tests:** an end-to-end run with fake providers.

### E3-7: Telegram approval gate and platform metadata
- **Telegram preview:** shows the language, voice, voice-over text, description and caption validation.
- **Buttons:** regenerate the voice, regenerate the description, or override with an explicit confirmation.
- **Approval is blocked when:**
  - audio or alignment is missing,
  - captions fail parsing,
  - the safe-area or contrast check fails,
  - the transcript mismatch exceeds the threshold, or
  - the description is empty.
- **Platform mapping:**
  - Instagram: append the description to the caption with a separator, and do not send `alt_text`.
  - YouTube: produce the metadata data object for E4.
- **Tests:** each blocking rule and the platform mapping.
- **Acceptance criteria:**
  - `python -m pytest -q`, `python -m compileall -q src` and `npm --prefix renderer test` pass.
  - Issue #3 is closed.

## E4: Issue #4, YouTube Shorts and multi-platform publishing
Depends on E1-3 and E3-7.

### E4-1: Publication model, migration 0005
- **Requirements:**
  - Add a Publication table with every field from #4.
  - Unique constraint on (reel_id, platform, channel_key).
  - Backfill Instagram rows from ScheduledPost and PublishedPost. The legacy tables stay.
  - Document the rollback.
- **Tests:** upgrade and downgrade with data, and row counts match.

### E4-2: Publisher protocol
- **Requirements:**
  - Methods: `validate_configuration`, `prepare`, `publish`, `get_status`.
  - Adapt InstagramService to the protocol.
  - The scheduler's claim, retry and recovery move to Publication with #2 semantics.
- **Tests:** the ported #2 tests, and state that is independent per platform.

### E4-3: YouTube OAuth (per DEC-036)
- **Dependencies (pinned):** `google-api-python-client`, `google-auth`, `google-auth-oauthlib`, `google-auth-httplib2`, `keyring`.
- **Requirements:**
  - Commands: `python main.py youtube-auth` (installed-app flow) and `youtube-whoami` (read-only).
  - The refresh token is stored in the macOS Keychain through `keyring`. It is never written to the repository, the database or logs.
  - Secrets are redacted in logs and in Telegram.
  - No service accounts.
- **Tests:** token load and refresh with keyring mocked (in-memory backend), and redaction.

### E4-4: YouTubePublisher upload
- **Requirements:**
  - Resumable `videos.insert` carrying every metadata field from #4, including `containsSyntheticMedia`.
  - Scheduled posts: upload in advance as private, with `publishAt` as aware UTC ISO 8601.
  - Store the video ID immediately.
  - A retry reconciles by external ID and never uploads a duplicate.
  - Poll processing status separately from visibility.
  - Report the "unverified project forces private" restriction as an account condition.
- **Tests:** every #4 test case, with the Google client fully mocked and no network.

### E4-5: Caption track upload
- **Depends on:** E4-4 and E3-4.
- **Requirements:**
  - Upload the SRT/VTT with `captions.insert` in the reel's language.
  - Record caption errors separately. If the upload fails, accessibility is not marked complete.
- **Tests:** success, failure isolation, and the language mapping.

### E4-6: Telegram multi-platform flow
- **Requirements:**
  - Choose Instagram, YouTube or both.
  - Edit the Instagram caption, YouTube title and description, privacy and schedule, and channel.
  - Show per-platform status in `/scheduler_status`.
- **Tests:** handler tests for each option, with one platform failing independently of the other.

### E4-7: Configuration, docs and manual acceptance
- **Requirements:**
  - Config variables: `YOUTUBE_CLIENT_SECRETS_FILE`, `YOUTUBE_TOKEN_STORE`, `YOUTUBE_CHANNEL_KEY`, `YOUTUBE_DEFAULT_PRIVACY`, `YOUTUBE_CATEGORY_ID`, `YOUTUBE_UPLOAD_CHUNK_SIZE`.
  - Update `.env.example`, `validate_deployment.py`, `Knowledge/Integrations.md` and the runbook.
- **Acceptance criteria:**
  - Manual: one private upload to a test channel, with captions attached and the watch URL stored.
  - Issue #4 is closed.

## E5: Issue #5, V3 Telegram video studio (blocked)

### E5-0: Placeholder epic
- **Status:** BLOCKED until issues #1 to #4 are closed.
- **No tasks are created yet.**
- **Unblock condition:** E2-10, E3-7 and E4-7 are done and their issues are closed. A design task will then decompose ContentBrief, ChannelProfile, TemplateProfile and the conversation flow.

## Existing-backlog mapping
| Existing task | New location |
|---|---|
| BOT-001 | E0-2 |
| BOT-002 to BOT-005 | E1-4 |
| BOT-006, BOT-008, BOT-010, BOT-011 | E1-5 |
| BOT-007 | absorbed into E2-7 |
| BOT-009 | absorbed into E2-9 |
| BOT-012, BOT-013 | to be re-triaged against E1-1 (not inspected in this run; listed as an assumption) |

## Specialists
| Epic | Specialists |
|---|---|
| E0 | devops |
| E1 | backend, reviewer |
| E2 | backend, TypeScript/Remotion, media |
| E3 | backend, accessibility |
| E4 | backend, integrations/security |

## Acceptance Criteria (for BOT-014 itself)
- [x] Issues #1 to #5 were read in full. Each epic and task cites its issue.
- [x] Tasks follow the required order, and #5 is blocked as V3.
- [x] The hygiene task comes before feature work. History rewriting is prepared but not executed, per DEC-038.
- [x] Every task has dependencies, components, acceptance criteria, tests, validation and non-goals.
- [x] The non-negotiables and DEC-033 to DEC-038 are applied.
- [x] No files were modified and no run was started.

## Implementation plan (architect)

<!-- RUN-0027 · architecture · architect · 2026-12-02T00:17:25+00:00 -->

# BOT-014 — Software Architecture & Implementation Backlog for ShitPoster (V2 Issues #1–#4, V3 Issue #5 Blocked)

> **Status:** Approval-ready proposal. **No files were modified, no git operations were performed, and no Project OS run was started.**

---

## 1. Executive Summary & Applied Decisions

This document defines the architecture and approval-ready implementation backlog for ShitPoster across **6 epics (E0–E5)** and **34 agent-sized tasks** ordered strictly as:

**E0 (Repository Hygiene & Baseline) → E1 (Issue #2: Scheduler & Instagram Reliability) → E2 (Issue #1: Local Scene-Based Video Pipeline) → E3 (Issue #3: TTS, Captions & Accessibility) → E4 (Issue #4: YouTube Shorts & Multi-Platform Publishing) → E5 (Issue #5: V3 Telegram Video Studio — BLOCKED)**

### Non-Negotiable Architectural Constraints (Applied Everywhere)
1. **Zero stock-footage downloading & zero silent fallback:** No Pexels, Pixabay, Reddit, or YouTube (`yt-dlp`) footage downloading in production code. Missing assets or invalid LLM output fail with an actionable error.
2. **Local Apple-Silicon generation behind interchangeable provider protocols:** `AssetProvider`, `TTSProvider`, `SpeechAligner`, `AccessibilityDescriptionProvider`, and `Publisher`.
3. **Deterministic Remotion + FFmpeg rendering:** Output is strictly `1080x1920`, `30 fps`, `10–15 s`, `2–4` scenes, cover-fit (no black bars), `H.264/AAC`, validated by `ffprobe` as a hard gate.
4. **Preserve SQLite + Telegram:** Non-destructive Alembic migrations on SQLite (`database/bot.db`), preserving existing rows and Telegram operator control.
5. **Bilingual (`tr` / `en`) voice-over, captions & accessibility:** Single timed-caption JSON drives burned-in captions, UTF-8 SRT, and UTF-8 WebVTT; accessibility descriptions are mandatory before approval.
6. **Offline, credential-free tests:** Tests never call external APIs, real models, or the network.

### Authoritative Human Decisions Applied (RUN-0027)
| Decision | Choice | Architectural Impact |
|---|---|---|
| **DEC-033** | **A** | Supersedes DEC-026 and DEC-027. Re-implement `renderer/` fresh per Issue #1; reference `origin/feature/reel-composer-v2` **only** for the CVE-patched Remotion version pin and caption line utilities. Mark `reel-composer-v2` and `claude/other-code-chats-visibility-tu3uhe` superseded in `Knowledge/Architecture.md`; **do not delete** them (E0-4). |
| **DEC-034** | **A** | Upgrade project runtime baseline to **Python 3.12** in E0-3 before feature work. |
| **DEC-035** | **A** | Remotion free licence eligibility confirmed; unblocks E2-5; record in `Knowledge/Integrations.md`. |
| **DEC-036** | **A** | Store YouTube OAuth refresh token in **macOS Keychain** via `keyring` (`YOUTUBE_TOKEN_STORE=keyring:<service>/<account>`) in E4-3. Never write tokens to repo, DB, or logs. |
| **DEC-037** | **A** | Each provider runs locally on the Mac that invokes it (e.g., `mflux` on MacBook Air M5, Remotion/FFmpeg on Mac mini M4); assets transfer via a configurable shared/synced `paths.asset_root`. Remote invocation is deferred to a future provider. |
| **DEC-038** | **A** | **No git history rewrite or force-push.** E0-1 writes the `git filter-repo` runbook marked **"NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval"**. |

---

## 2. Verified Repository State & Architectural Findings

### 2.1 Directly Verified in Repository Files (This Session)
- **`.gitignore`:** Lines 87–89 already ignore `*.db-wal`, `*.db-shm`, `*.db-journal`; line 92 ignores `.claude/settings.local.json`. **Defect:** Line 32 has unanchored `lib/`, which silently ignores `renderer/src/lib/`.
- **`requirements.txt`:** Declares 23 packages (lines 1–45). Missing `google-genai` (despite `from google import genai` in `src/services/gemini_content_generator.py:100` and `src/services/llm_provider.py:132`), `pydantic`, YouTube Google API libraries, and `keyring`. `src/services/llm_provider.py:466` logs the wrong package name `google-generativeai`.
- **Remaining `datetime.utcnow` calls (Issue #2 gap):**
  - `src/database/repositories.py`: lines 43, 81, 115, 153 (`approved_at`), 462, 468, 490, 516, 558, 560, 601.
  - `src/controllers/orchestrator.py`: lines 474, 477, 480, 704, 707, 710.
  - `src/database/models.py`: column defaults at lines 28, 51, 70, 101, 141, 162, 163, 189, 214, 215, 229, 230, 250, 268.
  - `src/processors/video_generator.py`: lines 382, 551.
- **Issue #1 legacy defects verified:**
  - `src/controllers/orchestrator.py:37,86,347,606`: imports, instantiates, and calls `ContentDownloader`.
  - `src/services/content_downloader.py`: downloads from Pexels, Reddit (`r/NatureIsMetal`, `r/HardcoreNature`, `r/fightporn`), YouTube (`yt-dlp`), and Pixabay with silent fallbacks between them.
  - `src/services/pexels_downloader.py`: legacy Pexels downloader with silent placeholder fallback.
  - `src/services/gemini_content_generator.py:358,651-704`: forces animal/predator/fight `video_search_terms` and silent fallback lists.
  - `src/processors/video_generator.py:323`: hardcodes `/usr/bin/ffmpeg`; `src/services/instagram.py:146-147` hardcodes `"ffprobe"` with duplicated `:nokey=1:nokey=1`; `src/processors/quality_checker.py:63` hardcodes `"ffprobe"`.
  - `README.md:129` references `content_sources.py` (Pexels/Pixabay/Freesound) and missing docs (`SETUP_GUIDE.md`, `PHASE1_COMPLETE.md`, `IMPLEMENTATION_STATUS.md`, `migrate_legacy_data.py`).
- **New Architectural Findings Discovered During Code Inspection (Must Be Addressed in E1/E2):**
  1. **Alembic unstamped-DB trap (`src/database/migrations.py:82-88`):** If an existing unstamped SQLite database already has `scheduled_posts.claimed_at` (from `0002`), `run_migrations()` stamps it directly to `"head"`. Once migrations `0003`–`0005` exist, this would silently skip `0003`–`0005` on an unstamped DB. **Fix in E2-8:** inspect the latest present column/table or stamp `0002` and call `_upgrade_to_head(engine)`.
  2. **Non-nullable stock FKs on `GeneratedReel` (`src/database/models.py:84-85`) & unchecked Telegram dereferences (`src/controllers/telegram_bot.py:311-313, 352-354, 757-759, 796-798`):** `video_id` and `music_id` are `nullable=False`. Multi-scene `ContentPlan` reels do not belong to a single stock `Video`/`Music` row. **Fix in E2-8:** Alembic `0003` uses SQLite `batch_alter_table` to make `video_id` and `music_id` nullable alongside adding `content_plan_id` and `content_plan_json`, and `telegram_bot.py` renders a `ContentPlan` summary when legacy FKs are `None`.
  3. **`QualityChecker` duration mismatch (`src/processors/quality_checker.py:26`):** Defaults to `min_duration: float = 15.0` and soft-scores failures instead of hard-gating. Issue #1 produces `10–15 s` videos, so every `10–14.9 s` reel would be penalized `-0.2`. **Fix in E2-6/E2-8:** `src/rendering/` enforces a hard `ffprobe` contract (`1080x1920`, `30/1 fps`, `10.0–15.0 s` matching plan within `±1 frame`, `h264`/`aac`), and `QualityChecker` defaults are aligned to `10.0–15.0 s`.
  4. **`BotOrchestrator.get_calendar_view` bug (`src/controllers/orchestrator.py:1199-1208` vs `src/database/repositories.py:390-399`):** `ScheduledPostRepository.get_calendar_view()` returns `List[ScheduledPost]`, while `orchestrator.py:1205-1206` calls `entry.get("reel")` and `entry.get("scheduled_post")`, raising `AttributeError`. **Fix in E1-2.**
  5. **Test network guard coverage (`tests/conftest.py:119-130`):** Only patches `requests.request/get/post`. When `google-genai` (`httpx`), `google-api-python-client` (`httplib2`), or `urllib` are added in E2-7/E4-3, `no_real_network` must also block raw outbound network sockets (`socket.create_connection` / `urllib` / `httplib2`) while allowing SQLite file I/O. **Fix in E2-7 / E4-3.**
  6. **Existing `BOT-001` status (`.projectos/management/Tasks/BOT-001/task.md:8-18`):** Already `status: done`, `integration: approved` on branch `chore/BOT-001-add-pytest-configuration-so-python-m` (RUN-0025). E0-2 is therefore a merge/verification step rather than re-implementation.

### 2.2 Evidence Recorded in RUN-0027 Planning Step (CLI/GitHub Inspection — Not Re-Run Here Because Shell Is Unavailable)
- Git HEAD is `e161be2` on `feature/issue-2-reliable-scheduler` (1 commit ahead of `main` at `0cb9e0d`, unmerged).
- `git ls-tree` across all 15 commits found no `*.db`, `*.db-wal`, `*.db-shm`, or `.claude/settings.local.json`; `gitleaks git --redact --log-opts=--all .` reported zero leaks.
- `.venv` currently runs Python 3.9.6; `.venv/bin/python -m pytest -q` passed 47 tests.
- `node`, `npm`, `gitleaks`, and `/usr/bin/say` are present; `ffmpeg`, `ffprobe`, `mflux`, and `whisper.cpp` are not yet on PATH.
- GitHub issues #1–#4 are open (`[V2][Implementation-ready]`) and #5 is open (`[V3][Blocked epic]`), all read in full via `gh issue view` in RUN-0027 planning (0 comments).

### 2.3 Assumptions & Inferences (Explicitly Labeled)
- *[Assumption]* `config/config.yaml:50,150` and `src/processors/video_generator.py:46` confirm the existing loudness target is `-14 LUFS`; E3-2 reuses `-14 LUFS` with true-peak ceiling `-1.0 dBTP` (`loudnorm=I=-14:TP=-1.0:LRA=7.0`).
- *[Inference]* macOS `say` voices for Turkish (`Yelda` or installed `tr_TR` voice) and English (`Samantha` or installed `en_US` voice) exist on the target Mac; E3-2 validates installed voices dynamically via `say -v '?'`.
- *[Inference]* `mflux` requires Python `>=3.10`; upgrading `.venv` to Python 3.12 (DEC-034) aligns the project and enables invoking `mflux` either in the same venv or a dedicated binary path configured via `tools.mflux_bin`.

---

## 3. Target V2 Architecture & Cross-Cutting Contracts

```mermaid
flowchart LR
    subgraph Planning["1. Content Planning (E2-2, E2-7)"]
        LLM["GeminiContentGenerator\n(google-genai, tr/en)"] --> Plan["ContentPlan (Pydantic v2)\n10-15s, 2-4 scenes, JSON Schema"]
    end

    subgraph Assets["2. Local Asset Generation (E2-3, E2-4)"]
        Plan --> AP["AssetProvider Protocol"]
        AP --> MFlux["MFluxImageProvider\n(local Apple Silicon)"]
        AP --> Local["LocalAssetProvider\n(validated local media)"]
        AP --> FakeA["FakeAssetProvider (tests)"]
        MFlux --> Root["asset_root (DEC-037\nlocal or synced dir)"]
        Local --> Root
    end

    subgraph AudioCaps["3. Voice, Alignment & Accessibility (E3)"]
        Plan --> TTS["TTSProvider\n(MacOSSayTTSProvider + loudnorm)"]
        TTS --> Align["SpeechAligner\n(WhisperCppAligner)"]
        Align --> Caps["Timed Captions JSON\n-> SRT + WebVTT (UTF-8)"]
        Plan --> A11y["AccessibilityDescriptionProvider\n(LLM + Validator)"]
    end

    subgraph Render["4. Deterministic Rendering (E2-5, E2-6)"]
        Root --> Adapter["src/rendering/ Adapter"]
        Plan --> Adapter
        Caps --> Adapter
        TTS --> Adapter
        Adapter --> Remotion["renderer/ (Remotion TS + FFmpeg)\n1080x1920, 30fps, H.264/AAC"]
        Remotion --> Probe["ffprobe Hard Gate"]
    end

    subgraph Control["5. Persistence, Approval & Publishing (E1, E4)"]
        Probe --> DB[("SQLite + Alembic\n0001..0005")]
        A11y --> Gate["Telegram Approval Gate\n(Admin allowlist + A11y checks)"]
        DB --> Gate
        Gate --> Pub["Publisher Protocol\n(Publication table, claim/retry/recover)"]
        Pub --> IG["InstagramPublisher\n(S3 + Graph API v22.0)"]
        Pub --> YT["YouTubePublisher\n(OAuth Keychain + videos/captions.insert)"]
    end
```

### Key Architectural Contracts
- **Executable & Path Resolution (`src/utils/executables.py`, E2-1):** Single resolver for `ffmpeg`, `ffprobe`, `node`, `npx`, `mflux`, `whisper-cli`, and `say` reading `config.yaml` (`tools.*`) and env overrides, raising `ExecutableNotFoundError(tool, config_key, install_hint)`. Paths resolve strictly inside `paths.asset_root` and `paths.output_root` using `Path.resolve().is_relative_to(...)` to prevent symlink/traversal escapes.
- **Database Migration Chain (SQLite-safe, non-destructive):**
  - `0001` / `0002`: Existing baseline & `scheduled_posts` state machine (Issue #2).
  - `0003` (E2-8): `generated_reels` adds nullable `content_plan_id`, `content_plan_json`, and uses `batch_alter_table` to make `video_id` and `music_id` nullable. Fixes `migrations.py` unstamped-DB detection.
  - `0004` (E3-1): `generated_reels` adds nullable `language`, `voiceover_text`, `voiceover_audio_path`, `transcript_text`, `caption_timing_json`, `srt_path`, `vtt_path`, `accessibility_description`, `on_screen_text_summary`, `contains_synthetic_media`, `accessibility_status`, `accessibility_issues_json`.
  - `0005` (E4-1): Adds `publications` table with unique constraint `(reel_id, platform, channel_key)`, state-machine columns (`status`, `scheduled_time`, `claimed_at`, `last_attempt_at`, `next_attempt_at`, `retry_count`, `error_message`, `external_id`, `external_url`, `processing_status`, `caption_status`, `caption_error`, `metadata_json`, `published_at`), and backfills Instagram rows from `scheduled_posts` and `published_posts` without dropping legacy tables.
- **Provider Protocols (`typing.Protocol`):**
  - `AssetProvider`: `generate_scene_asset(scene, plan, output_dir) -> SceneAssetResult`
  - `TTSProvider`: `synthesize(text, language, voice, output_path) -> TTSResult`
  - `SpeechAligner`: `align(audio_path, expected_text, language) -> AlignmentResult`
  - `AccessibilityDescriptionProvider`: `describe(plan, render_meta) -> str`
  - `Publisher`: `validate_configuration()`, `prepare(publication, reel)`, `publish(publication, reel)`, `get_status(publication)`

---

## 4. Epic & Task Backlog (34 Tasks Across E0–E5)

### Epic Dependency Graph
```mermaid
flowchart TD
    E0["E0: Repo Hygiene & Py 3.12\n(E0-1..E0-4)"] --> E1["E1: Issue #2 Scheduler & IG\n(E1-1..E1-5)"]
    E1 --> E2["E2: Issue #1 Scene Video Pipeline\n(E2-1..E2-10)"]
    E2 --> E3["E3: Issue #3 TTS, Captions & A11y\n(E3-1..E3-7)"]
    E1 --> E4["E4: Issue #4 YouTube Shorts & Multi-Platform\n(E4-1..E4-7)"]
    E3 --> E4
    E2 -.->|"All #1-#4 CLOSED"| E5["E5: Issue #5 V3 Telegram Studio\n(BLOCKED)"]
    E3 -.->|"All #1-#4 CLOSED"| E5
    E4 -.->|"All #1-#4 CLOSED"| E5
```

---

### EPIC E0 — Repository Hygiene & Baseline (Before Any Feature Work)

#### E0-1: Repository Hygiene Audit, `.gitignore` Hardening, Secret Scan & Prepared History-Rewrite Runbook
- **GitHub Issue:** #1 (hygiene prerequisite) + BOT-014 objective
- **Dependencies:** None
- **Affected Components:** `.gitignore`, `.projectos/management/Knowledge/Runbooks/README.md`, new `.projectos/management/Knowledge/Runbooks/git-history-rewrite.md`, `.projectos/management/Knowledge/Testing.md`
- **Requirements:**
  - Verify `git ls-files` for `*.db`, `*.db-wal`, `*.db-shm`, `*.db-journal`, and `.claude/settings.local.json`; run `git rm --cached` **only** if any file is actually tracked (expected verified no-op).
  - Preserve `.gitignore` patterns for SQLite runtime files (lines 87–89) and `.claude/settings.local.json` (line 92).
  - Anchor `.gitignore:32` from `lib/` to `/lib/` (or add `!renderer/src/lib/`) so TypeScript `renderer/src/lib/` is never ignored.
  - Add `.gitignore` entries for `renderer/node_modules/`, `renderer/out/`, `*.safetensors`, `*.gguf`, `models/*.bin`, and configured generated output dirs.
  - Run full-history secret scan (`gitleaks git --redact --log-opts=--all .`) and record redacted summary.
  - Write `git-history-rewrite.md` runbook (backup mirror, `git filter-repo` commands, verification, force-push coordination) stamped **"NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval"**.
- **Acceptance Criteria:**
  1. `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'` returns empty.
  2. `git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json` exits `0`.
  3. `git check-ignore -q renderer/src/lib/timeline.ts` exits `1` (not ignored).
  4. `gitleaks git --redact --log-opts=--all .` exits `0` with redacted evidence recorded.
  5. Runbook exists, linked from `Runbooks/README.md`, and `git reflog` / remote refs show zero rewrite or force-push.
- **Tests:** Configuration/audit verification via the commands below (no unit tests needed).
- **Validation Commands:**
  - `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' || true`
  - `git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json`
  - `! git check-ignore -q renderer/src/lib/timeline.ts`
  - `gitleaks git --redact --log-opts=--all .`
  - `python -m pytest -q`
- **Non-Goals:** Executing `git filter-repo`, force-pushing, deleting branches, deciding tracking policy for `.projectos/`/`AGENTS.md`/`CLAUDE.md`.

#### E0-2: Integrate `BOT-001` Pytest Configuration (Based on `e161be2` per DEC-030)
- **GitHub Issue:** Cross-cutting baseline (maps existing `BOT-001`, already `done` & `approved` on branch `chore/BOT-001-add-pytest-configuration-so-python-m`)
- **Dependencies:** E0-1
- **Affected Components:** `pytest.ini`, `.projectos/management/Knowledge/Testing.md`
- **Requirements:** Land/verify `pytest.ini` (`testpaths = tests`) on the active integration base and ensure `Testing.md` documents the canonical offline test command.
- **Acceptance Criteria:** `python -m pytest -q` collects only `tests/` with `>=47` passing tests and exits `0`.
- **Tests:** Existing 47 tests in `tests/`.
- **Validation Commands:** `python -m pytest -q`
- **Non-Goals:** Adding new tests, CI pipelines, or fixing SQLAlchemy warnings (covered by E1-5 / BOT-010).

#### E0-3: Python 3.12 Runtime Baseline (DEC-034)
- **GitHub Issue:** #1 / #2 / #3 / #4 runtime baseline (DEC-034)
- **Dependencies:** E0-2
- **Affected Components:** `requirements.txt`, `install.sh`, `README.md`, `.projectos/management/Knowledge/Testing.md`, local `.venv` (not tracked)
- **Requirements:**
  - Recreate `.venv` using Python 3.12.
  - Document `Python >=3.12` in `install.sh` (currently says `3.8+` at line 72), `README.md` (currently says `3.8+` at line 38), and `Knowledge/Testing.md`.
  - Resolve only Python 3.12 compatibility issues (e.g., `requirements.txt` wheel compatibility for `numpy`/`pandas`/`librosa`/`SQLAlchemy` if any pin conflicts).
- **Acceptance Criteria:**
  1. `.venv/bin/python --version` prints `Python 3.12.x`.
  2. `pip check` exits `0`.
  3. `python -m pytest -q` and `python -m compileall -q src` exit `0`.
- **Tests:** Full existing test suite under Python 3.12.
- **Validation Commands:** `.venv/bin/python --version`, `pip check`, `python -m pytest -q`, `python -m compileall -q src`
- **Non-Goals:** Unrelated dependency upgrades; introducing new V2 dependencies (deferred to E2/E4).

#### E0-4: Document Superseded Branches & V2 Reference Scope (DEC-033)
- **GitHub Issue:** #1 (branch hygiene, DEC-033)
- **Dependencies:** None (parallel with E0-1..E0-3)
- **Affected Components:** `.projectos/management/Knowledge/Architecture.md`, `.projectos/management/Knowledge/Integrations.md`
- **Requirements:**
  - Record in `Knowledge/Architecture.md` that `origin/feature/reel-composer-v2` and `origin/claude/other-code-chats-visibility-tu3uhe` are **superseded** per DEC-033, must **not** be merged, and must **not** be deleted without explicit approval.
  - Document that `reel-composer-v2` is reference-only for the CVE-patched Remotion version pin and caption line utilities.
  - Record Remotion free licence confirmation (DEC-035) in `Knowledge/Integrations.md`.
- **Acceptance Criteria:**
  1. `Knowledge/Architecture.md` cites DEC-033 and lists both branches and reference-only artifacts.
  2. `Knowledge/Integrations.md` records DEC-035.
  3. `git branch -a` still lists both branches untouched.
- **Tests:** None (documentation only).
- **Validation Commands:** `git branch -a`
- **Non-Goals:** Deleting branches; full Architecture/Integrations documentation (handled by BOT-012 after E2-10 and E4-7).

---

### EPIC E1 — Issue #2: Reliable Scheduler & Instagram Publishing

#### E1-1: Issue #2 Definition-of-Done Gap Audit (Reviewer)
- **GitHub Issue:** #2
- **Dependencies:** E0-3
- **Affected Components:** Read-only audit of `src/controllers/orchestrator.py`, `src/controllers/telegram_bot.py`, `src/database/models.py`, `src/database/repositories.py`, `src/database/migrations.py`, `src/services/instagram.py`, `src/utils/datetime_helpers.py`, `tests/`, `scripts/smoke_test_scheduler.py`
- **Requirements:** Produce a complete traceability matrix mapping every Issue #2 requirement and required test case to `implemented (file:line)` or `gap`.
- **Acceptance Criteria:** Every DoD bullet and test case in Issue #2 has an explicit status and file:line citation in the structured review result.
- **Tests:** Read-only review; run existing suite to confirm baseline.
- **Validation Commands:** `python -m pytest -q`, `python scripts/smoke_test_scheduler.py`
- **Non-Goals:** Modifying code.

#### E1-2: Close Issue #2 Gaps (`datetime.utcnow`, Calendar View Bug, Guard Tests)
- **GitHub Issue:** #2
- **Dependencies:** E1-1
- **Affected Components:** `src/database/repositories.py`, `src/database/models.py`, `src/controllers/orchestrator.py`, `src/utils/datetime_helpers.py`, `tests/`
- **Requirements:**
  - Replace all remaining `datetime.utcnow()` calls in `repositories.py` (lines 43, 81, 115, 153, 462, 468, 490, 516, 558, 560, 601), `orchestrator.py` (lines 474, 477, 480, 704, 707, 710), and `models.py` column defaults with a helper callable (`utc_now_for_db = lambda: utc_for_db(now_utc())`).
  - Fix `BotOrchestrator.get_calendar_view()` (`orchestrator.py:1199-1208`) to read attributes from `ScheduledPost` ORM objects (`post.reel`, `post.scheduled_time`, `post.status`) instead of `entry.get(...)`.
  - Close any additional gaps identified in E1-1.
  - Add an AST/regex guard test ensuring `utcnow` cannot regress in `src/controllers/`, `src/database/`, `src/services/instagram.py`, and `src/utils/datetime_helpers.py`.
- **Acceptance Criteria:**
  1. `git grep -n "utcnow" -- src/controllers/orchestrator.py src/database src/services/instagram.py src/utils/datetime_helpers.py` prints nothing.
  2. `git grep -n "v19" -- config src` matches only deprecation warning comments (`config/config.yaml:8`, `src/services/instagram.py:34`).
  3. `python scripts/smoke_test_scheduler.py` outputs `pending -> publishing -> published` exactly once and exits `0`.
  4. Unit test verifies `get_calendar_view()` returns formatted entries from real `ScheduledPost` rows.
- **Tests:** New `utcnow` guard test, `get_calendar_view` test, plus all existing scheduler tests.
- **Validation Commands:** `python -m pytest -q`, `python -m compileall -q src`, `python scripts/smoke_test_scheduler.py`
- **Non-Goals:** YouTube publishing, local video generation, Telegram authorization bugs (E1-4).

#### E1-3: Human-Approved PR, Migration Drill & Merge of `feature/issue-2-reliable-scheduler` → `main`
- **GitHub Issue:** #2 (supersedes BOT-A from BOT-013)
- **Dependencies:** E1-2
- **Affected Components:** `main` branch, `alembic/`, copy of production `database/bot.db`
- **Requirements:**
  - Run `alembic upgrade head` against a **copy** of production `database/bot.db` and verify `generated_reels` and `scheduled_posts` row counts are identical before and after.
  - Human executes manual Telegram smoke checklist (`/scheduler_status`, `/retry_failed`, `/approve` reporting "scheduled" only on DB success).
  - Human approves PR, merges into `main`, and closes GitHub Issue #2 with the PR link.
- **Acceptance Criteria:**
  1. Row counts preserved on copied DB after `alembic upgrade head`.
  2. Manual Telegram checklist recorded as passed.
  3. Issue #2 state is `CLOSED` on GitHub.
- **Tests:** Automated suite + migration preservation check + manual Telegram checklist.
- **Validation Commands:** `python -m pytest -q`, `alembic upgrade head` (on DB copy), `python scripts/smoke_test_scheduler.py`
- **Non-Goals:** Autonomous merge or push by agents (human-only).

#### E1-4: Telegram Auth & Approval State-Machine Hardening (`BOT-002`, `BOT-003`, `BOT-004`, `BOT-005`)
- **GitHub Issue:** #2 (operational correctness & security policy compliance before V2 approval gates)
- **Dependencies:** E1-3
- **Affected Components:** `src/controllers/telegram_bot.py`, `src/database/repositories.py`, `tests/`
- **Requirements:**
  - `BOT-002`: Enforce admin allowlist on `button_approve`, `button_reject`, and `button_preview` callbacks (using `query.answer("Unauthorized")` since `update.message` is `None`).
  - `BOT-003`: Remove `admin_users == [0]` allow-all wildcard (`telegram_bot.py:55-56`) so auth fails closed per Global Security Policy.
  - `BOT-004`: Make `button_reject` transition `ScheduledPost` to `cancelled` only from `pending`/`retry_wait`, refusing rejection when `publishing`/`published` instead of hard-deleting.
  - `BOT-005`: Require `GeneratedReel.status == "pending"` precondition in `approve_reel` before approving/scheduling.
- **Acceptance Criteria:** All unit tests from `BOT-002`..`BOT-005` pass (non-admin callback blocked, `[0]` does not authorize, reject cancels rather than deletes and refuses in-flight/published, approving rejected/published reel fails cleanly).
- **Tests:** Unit tests with fake Telegram `Update`/`CallbackQuery` objects and file-backed SQLite fixtures.
- **Validation Commands:** `python -m pytest -q`
- **Non-Goals:** Multi-platform UI or accessibility gates (deferred to E3-7 / E4-6).

#### E1-5: Low-Risk Foundation Cleanups (`BOT-006`, `BOT-008`, `BOT-010`, `BOT-011`)
- **GitHub Issue:** #2 / cross-cutting foundation
- **Dependencies:** E1-3 (may run in parallel with early E2 tasks, merging before any E2 task touches the same file)
- **Affected Components:** `src/utils/config_loader.py`, `src/database/__init__.py`, `src/database/repositories.py`, `src/controllers/telegram_bot.py`, `src/services/llm_provider.py`, `tests/`
- **Requirements:**
  - `BOT-006`: Resolve unset `${VAR}` without default to `None` (not literal `"${VAR}"`) in `config_loader.py`.
  - `BOT-008`: Cache singleton SQLAlchemy engine/sessionmaker in `src/database/__init__.py` so `get_session()` does not re-run `init_db()` and Alembic on every call.
  - `BOT-010`: Replace legacy `session.query(Model).get(id)` with `session.get(Model, id)` across `src/`.
  - `BOT-011`: Narrow bare `except:` clauses in `telegram_bot.py` and `llm_provider.py:500`.
- **Acceptance Criteria:**
  1. `grep -rn "query(.*).get(" src` and `grep -rnE "except:\s*$" src` return nothing.
  2. `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning` exits `0`.
  3. Tests prove `get_session()` shares one engine and unset `${VAR}` returns `None`.
- **Tests:** Unit tests for `config_loader`, `get_session()` singleton behavior, and existing suite under `-W error::sqlalchemy.exc.LegacyAPIWarning`.
- **Validation Commands:** `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning`
- **Non-Goals:** Moving Instagram/Telegram secrets to Keychain; schema changes.

---

### EPIC E2 — Issue #1: Local Scene-Based AI Video Pipeline
*Depends on E1-3; unblocked by DEC-033 and DEC-035.*

#### E2-1: Toolchain, Executable Resolution & Configurable `asset_root` / `output_root` (DEC-037)
- **GitHub Issue:** #1 (absorbs BOT-C from BOT-013)
- **Dependencies:** E1-3
- **Affected Components:** new `src/utils/executables.py`, `config/config.yaml`, `src/processors/video_generator.py:323`, `src/services/instagram.py:146-147`, `src/processors/quality_checker.py:63`, `.projectos/management/Knowledge/Runbooks/`
- **Requirements:**
  - Implement `resolve_executable(tool_name, config_key, env_var, install_hint)` using `shutil.which` + configured path overrides.
  - Add `tools.{ffmpeg_bin, ffprobe_bin, node_bin, npx_bin, mflux_bin, whisper_cpp_bin}` and `paths.{asset_root, output_root}` to `config/config.yaml` (with env overrides).
  - Replace hardcoded `/usr/bin/ffmpeg` (`video_generator.py:323`) and bare `ffprobe` calls (`instagram.py`, `quality_checker.py`); fix duplicated `:nokey=1:nokey=1` in `instagram.py:147`.
  - Document Homebrew `ffmpeg`, Node LTS, and DEC-037 two-Mac synced `asset_root` setup in Runbooks.
- **Acceptance Criteria:**
  1. `git grep -n '/usr/bin/' -- src` returns nothing.
  2. Missing binary raises typed `ExecutableNotFoundError` naming config key and install hint.
  3. Manual check recorded: `ffprobe -version` and `node -v` succeed on render Mac.
- **Tests:** Unit tests with temp `PATH`, explicit override path, and missing binary error formatting.
- **Validation Commands:** `git grep -n '/usr/bin/' -- src || true`, `python -m pytest -q`
- **Non-Goals:** Remotion renderer implementation; installing binaries automatically.

#### E2-2: `ContentPlan` & `Scene` Pydantic v2 Models + JSON Schema Export
- **GitHub Issue:** #1
- **Dependencies:** E2-1
- **New Dependency:** `pydantic>=2.7,<3` (pinned in `requirements.txt`)
- **Affected Components:** new `src/content_plan/` (`models.py`, `schema.py`, `__init__.py`), `requirements.txt`, `renderer/schema/content_plan.schema.json` (exported artifact), `tests/unit/test_content_plan.py`
- **Requirements:**
  - Implement all Issue #1 fields and invariants:
    - `plan_id`, `language` (`Literal["tr", "en"]`), `duration_sec` (`10.0 <= d <= 15.0`), `fps` (`30`), `width` (`1080`), `height` (`1920`), `seed`, `scenes` (`2 <= len <= 4`), `hook`, `caption`, `music_path` (optional), `voiceover_text` (optional), `voiceover_audio_path` (nullable), `accessibility_description` (nullable).
    - Each `Scene`: `scene_id`, `start_sec`, `end_sec`, `duration_sec > 0`, `visual_prompt`, `negative_prompt`, `asset_source` (`mflux` | `local` | `ai_video`), `asset_path` (optional until resolved), `motion_preset` (`push_in` | `pull_out` | `pan_left` | `pan_right` | `parallax` | `static`), `transition` (`cut` | `fade` | `flash`), `color_grade`, `on_screen_text`.
    - Scenes strictly ordered, contiguous/non-overlapping, sum of durations matches `duration_sec` within `±1/30 s`.
    - Strict path containment validator: resolved `asset_path` / `music_path` / `voiceover_audio_path` must remain inside `asset_root` (blocks `../`, out-of-root absolute paths, and symlink escapes).
  - Provide deterministic JSON Schema export function for `renderer/`.
- **Acceptance Criteria:**
  1. Every validation rule above passes positive and negative unit tests.
  2. Path traversal (`../`, `/etc/passwd`, symlink pointing outside `asset_root`) is rejected with `ValidationError`.
  3. JSON Schema export is deterministic and valid JSON Schema Draft 2020-12.
- **Tests:** `tests/unit/test_content_plan.py` covering every boundary condition, bilingual text, and symlink escape.
- **Validation Commands:** `python -m pytest -q tests/unit/test_content_plan.py`
- **Non-Goals:** LLM generation (E2-7) or rendering (E2-5).

#### E2-3: `AssetProvider` Protocol, `LocalAssetProvider`, `FakeAssetProvider` & `AiVideoProvider` Stub
- **GitHub Issue:** #1
- **Dependencies:** E2-2
- **Affected Components:** new `src/assets/` (`protocol.py`, `local_provider.py`, `fake_provider.py`, `ai_video_stub.py`, `registry.py`, `__init__.py`), `tests/unit/test_asset_providers.py`
- **Requirements:**
  - Define `AssetProvider` protocol and registry resolving providers by name (`mflux`, `local`, `fake`, `ai_video`).
  - `LocalAssetProvider`: validates path containment inside `asset_root`, allowed extensions (image/video), portrait orientation (`height >= width` or cover-fit check), and duration (via mocked/configured `ffprobe`) for local videos. Never falls back silently.
  - `FakeAssetProvider`: generates deterministic local fixture PNGs/metadata for offline tests.
  - `AiVideoProvider` stub: fails explicitly with `"ai_video provider not configured"` (never downloads stock footage).
- **Acceptance Criteria:**
  1. Zero network calls across all providers.
  2. Invalid extension, missing file, landscape-reject policy, or out-of-root path fails with actionable error.
  3. `ai_video` raises `ProviderNotConfiguredError`.
- **Tests:** Unit tests for each provider and registry dispatch under `no_real_network`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_asset_providers.py`
- **Non-Goals:** Real `mflux` execution (E2-4) or real AI video inference.

#### E2-4: `MFluxImageProvider` (Local Apple Silicon Generation)
- **GitHub Issue:** #1 (DEC-037)
- **Dependencies:** E2-1, E2-3
- **Affected Components:** new `src/assets/mflux_provider.py`, `config/config.yaml` (`assets.mflux.*`), `tests/unit/test_mflux_provider.py`
- **Requirements:**
  - Invoke `mflux` strictly via subprocess argument list (never `shell=True`).
  - Configurable `model`, `quantize`, `steps`, `seed`, `width`, `height`, and output directory under `paths.asset_root`.
  - Persist deterministic sidecar JSON (`prompt`, `negative_prompt`, `seed`, `model`, `quantize`, `output_path`, `plan_id`, `scene_id`).
  - Detect missing `mflux` executable or missing local model weights and raise actionable error with setup hint.
  - Per DEC-037, runs locally on whichever Mac invokes it and writes into `asset_root`.
- **Acceptance Criteria:**
  1. Subprocess test using fake executable script verifies exact argv list (no `shell=True`), sidecar JSON contents, and deterministic path naming.
  2. Missing binary and missing model produce actionable errors naming config keys.
  3. Manual check recorded: one real 9:16 image generated on MacBook Air M5 and stored under `asset_root`.
- **Tests:** Fake CLI executable in `tmp_path`, missing-binary test, missing-model test, non-zero exit code test.
- **Validation Commands:** `python -m pytest -q tests/unit/test_mflux_provider.py`
- **Non-Goals:** Remote SSH/HTTP invocation between Macs (deferred per DEC-037).

#### E2-5: Remotion TypeScript Renderer (`renderer/`, Re-Implemented per DEC-033 & DEC-035)
- **GitHub Issue:** #1
- **Dependencies:** E0-1 (`lib/` gitignore fix), E2-2 (JSON Schema)
- **New Dependencies:** Node/npm packages in `renderer/package.json` (`remotion`, `@remotion/cli`, `@remotion/renderer`, `react`, `react-dom`, `typescript`, test runner — pinned to CVE-patched Remotion version referenced from v2; free licence confirmed per DEC-035)
- **Affected Components:** new `renderer/` (`package.json`, `tsconfig.json`, `src/index.ts`, `src/Root.tsx`, `src/ReelComposition.tsx`, `src/lib/timeline.ts`, `src/lib/motion.ts`, `src/lib/captions.ts`, `scripts/render-smoke.mjs`, `fixtures/` tiny PNGs <200 KB total)
- **Requirements:**
  - Re-implement cleanly from Issue #1 spec; **do not merge `reel-composer-v2`** (reference v2 only for Remotion version pin and caption line utilities).
  - Render `1080x1920`, `30 fps`, exact frame count `round(duration_sec * 30)`, H.264 (`yuv420p`) / AAC output.
  - Support still images and local video clips per scene with cover-fit scaling (zero black bars).
  - Deterministic motion presets: `push_in`, `pull_out`, `pan_left`, `pan_right`, `parallax`, `static`.
  - Transitions (`cut`, `fade`, `flash`) and configurable color grades.
  - Optional input props for voice-over audio, background music (ducked under voice-over), and timed caption JSON with safe-area bounds.
- **Acceptance Criteria:**
  1. `npm --prefix renderer test` passes unit tests for frame/timeline math and motion determinism.
  2. `npm --prefix renderer run render:smoke` renders checked-in fixtures (<200 KB) and `ffprobe` asserts `width=1080`, `height=1920`, `r_frame_rate=30/1`, `codec_name=h264`, duration within `±1/30 s` of plan.
  3. `git ls-files renderer/src/lib/` shows TypeScript files properly tracked.
- **Tests:** Unit tests (`timeline.ts`, `motion.ts`) + automated `render:smoke` + `ffprobe` assertion.
- **Validation Commands:** `npm --prefix renderer test`, `npm --prefix renderer run render:smoke`
- **Non-Goals:** TTS synthesis or Whisper alignment (E3); merging `reel-composer-v2`.

#### E2-6: Python Renderer Adapter & `ffprobe` Hard Quality Gate (`src/rendering/`)
- **GitHub Issue:** #1 (replaces part of BOT-D)
- **Dependencies:** E2-1, E2-2, E2-5
- **Affected Components:** new `src/rendering/` (`renderer.py`, `prober.py`, `__init__.py`), `src/processors/quality_checker.py` (align default `min_duration` to `10.0`), `tests/unit/test_renderer_adapter.py`
- **Requirements:**
  - Validate `ContentPlan` before writing plan JSON to temp/output dir; invoke `renderer/` via resolved `node`/`npx` (subprocess argv list, timeout, captured stderr).
  - Probe output via `src/rendering/prober.py` (using resolved `ffprobe`) and **fail hard** if resolution != `1080x1920`, fps != `30`, duration outside `[10.0, 15.0]` or `> ±1 frame` from plan, or codec not H.264/AAC.
  - Write deterministic render metadata sidecar; rendering the same plan + seed twice yields identical timeline metadata.
- **Acceptance Criteria:**
  1. Fake renderer test confirms end-to-end plan serialization, invocation, and metadata output.
  2. Probe rejection test proves `720x1280`, `24 fps`, `8.0 s`, or wrong codec raises `RenderValidationError`.
  3. Determinism test proves identical timeline metadata across repeated renders.
- **Tests:** `tests/unit/test_renderer_adapter.py` with fake renderer script and mocked `ffprobe` JSON payloads.
- **Validation Commands:** `python -m pytest -q tests/unit/test_renderer_adapter.py`
- **Non-Goals:** Replacing Telegram or scheduler orchestration (E2-8).

#### E2-7: Gemini Content Generator → `ContentPlan` (Absorbs `BOT-007`)
- **GitHub Issue:** #1 (absorbs `BOT-007`)
- **Dependencies:** E2-2
- **New Dependency:** `google-genai` (pinned in `requirements.txt`)
- **Affected Components:** `src/services/gemini_content_generator.py`, `src/services/llm_provider.py:466`, `requirements.txt`, `tests/conftest.py` (extend `no_real_network`), `tests/unit/test_gemini_content_plan.py`
- **Requirements:**
  - Add `google-genai` to `requirements.txt` and fix `llm_provider.py:466` error message (`google-generativeai` → `google-genai`).
  - Remove `video_search_terms`, forced animal/predator/fight prompts (`gemini_content_generator.py:358,651-704`), and silent stock fallback lists.
  - Generate structured `ContentPlan` JSON (2–4 scenes, `10–15 s`, scene visual/negative prompts, motion presets, transitions, `tr` or `en` copy).
  - Validate response through `ContentPlan`; retry invalid LLM output a bounded number of times (`max_retries=3`), then raise `ContentPlanGenerationError`. **Never** fall back to stock search terms.
  - Harden `tests/conftest.py` `no_real_network` to also block `urllib`/`httpx` outbound calls.
- **Acceptance Criteria:**
  1. `grep -rn 'google-generativeai' src/` returns nothing.
  2. `grep -rn 'video_search_terms' src/` returns nothing.
  3. Mocked LLM tests verify valid `en` and `tr` (Turkish Unicode `ğüşiöçİĞÜŞÖÇ`) plans, retry-on-invalid-JSON, and hard failure after bounded retries.
- **Tests:** `tests/unit/test_gemini_content_plan.py` with mocked `google.genai` client.
- **Validation Commands:** `python -m pytest -q tests/unit/test_gemini_content_plan.py`
- **Non-Goals:** Removing `content_downloader.py` / `pexels_downloader.py` (done cleanly in E2-9 after E2-8 switches orchestrator).

#### E2-8: Orchestrator Pipeline Integration & Alembic Migration `0003`
- **GitHub Issue:** #1
- **Dependencies:** E2-3, E2-6, E2-7
- **Affected Components:** `src/controllers/orchestrator.py`, `src/controllers/telegram_bot.py`, `src/database/models.py`, `src/database/repositories.py`, `src/database/migrations.py`, new `alembic/versions/0003_add_content_plan_to_reels.py`, `tests/integration/test_scene_pipeline.py`
- **Requirements:**
  - Replace `ContentDownloader` (`orchestrator.py:37,86,347,606`) and single-clip `VideoGenerator` calls with `GeminiContentGenerator` → `AssetProvider` → `src/rendering/` adapter.
  - Alembic `0003`: add nullable `content_plan_id` (`String(64)`) and `content_plan_json` (`Text`) to `generated_reels`, and use SQLite `batch_alter_table` to make `video_id` and `music_id` nullable so scene-based reels persist cleanly without fake stock rows.
  - Fix `src/database/migrations.py:82-88` so an existing unstamped DB with `scheduled_posts.claimed_at` (and without `generated_reels.content_plan_id`) stamps `0002` and upgrades to `head` instead of skipping `0003`+.
  - Update `telegram_bot.py` (`/queue`, `/preview`, `button_preview`, `send_reel_preview`) to handle nullable `reel.video`/`reel.music`/`reel.quote` and display a `ContentPlan` summary (language, scene count, duration, hook, caption).
  - Preserve all Telegram approval and Issue #2 scheduling behavior.
- **Acceptance Criteria:**
  1. Orchestrator generation test with mocked LLM + `FakeAssetProvider` + fake renderer persists a `GeneratedReel` with `content_plan_id` and `content_plan_json` and sends a Telegram preview.
  2. Alembic `0003` upgrade + downgrade on a populated SQLite DB preserves all existing `generated_reels`, `scheduled_posts`, and `published_posts` rows.
  3. All Issue #2 scheduler tests still pass unchanged.
- **Tests:** `tests/integration/test_scene_pipeline.py` + Alembic `0003` upgrade/downgrade test + unstamped-`0002`-DB upgrade test.
- **Validation Commands:** `python -m pytest -q`, `python -m compileall -q src`
- **Non-Goals:** TTS/captions (E3) or deleting legacy downloader modules (E2-9).

#### E2-9: Remove Legacy Stock Downloaders & Clean Docs (Absorbs `BOT-009`, Supersedes DEC-027)
- **GitHub Issue:** #1 (absorbs `BOT-009`)
- **Dependencies:** E2-8
- **Affected Components:** delete `src/services/content_downloader.py`, delete `src/services/pexels_downloader.py`, edit `.env.example`, `setup_credentials.py`, `validate_deployment.py`, `README.md`, `tests/unit/test_no_stock_downloads.py`
- **Requirements:**
  - Delete `src/services/content_downloader.py` and `src/services/pexels_downloader.py` and remove any remaining imports.
  - Remove `PEXELS`/`PIXABAY`/`yt-dlp`/`reddit` references from `.env.example`, `setup_credentials.py`, `validate_deployment.py`, and `README.md`.
  - Complete `BOT-009` README fixes: remove dead file links (`migrate_legacy_data.py`, `SETUP_GUIDE.md`, `PHASE1_COMPLETE.md`, `IMPLEMENTATION_STATUS.md`, `storage.py`, `content_sources.py`, `metrics_collector.py`) and update installation prerequisites (Python 3.12, FFmpeg, Node LTS).
  - Add an AST/import-graph guard test verifying no `pexels`, `pixabay`, `reddit`, `yt_dlp`, or `youtube_dl` module or reference is reachable from `src/`.
- **Acceptance Criteria:**
  1. `git grep -n -i -E 'pexels|pixabay|yt.dlp|youtube_dl|reddit' -- src config .env.example README.md setup_credentials.py validate_deployment.py` prints nothing.
  2. Every file path cited in `README.md` exists in the repository.
  3. Import-graph guard test passes.
- **Tests:** `tests/unit/test_no_stock_downloads.py`.
- **Validation Commands:** `git grep -n -i -E 'pexels|pixabay|yt.dlp|youtube_dl|reddit' -- src config .env.example README.md || true`, `python -m pytest -q`
- **Non-Goals:** Editing historical `.projectos/management/Decisions/` records (immutable).

#### E2-10: Resumable Batch Render CLI & Issue #1 Acceptance
- **GitHub Issue:** #1 (replaces remaining scope of BOT-D)
- **Dependencies:** E2-8
- **Affected Components:** `main.py` (`render-batch` subcommand), new `src/rendering/batch.py`, `tests/unit/test_batch_render.py`
- **Requirements:**
  - Add CLI command `python main.py render-batch plans/*.json` (with `--manifest`, `--provider`, `--output-dir`).
  - Maintain a JSON manifest recording per-plan status (`pending`, `succeeded`, `failed`), output path, seed, and error; re-running skips items already `succeeded`.
  - Structured log entries include `plan_id`, `scene_id`, `provider`, `seed`, `status`, and `output_path`.
- **Acceptance Criteria:**
  1. Automated resume test: 5 plans with 1 induced failure → re-run renders only the failed plan and produces 5 distinct outputs.
  2. Automated log-field test verifies all 6 structured fields are logged.
  3. Manual acceptance (recorded): 5 real local outputs rendered on Apple Silicon, each verified by `ffprobe` (`1080x1920`, `30 fps`, `10–15 s`, `2–4` scenes) with human visual-quality sign-off; Issue #1 closed.
- **Tests:** `tests/unit/test_batch_render.py` with `FakeAssetProvider` and fake renderer.
- **Validation Commands:** `python -m pytest -q`, `python -m compileall -q src`, `npm --prefix renderer test`
- **Non-Goals:** Multi-Mac remote job queue (DEC-037); TTS/captions (E3).

---

### EPIC E3 — Issue #3: TTS, Burned-In Captions, SRT/VTT & Accessibility
*Depends on E2-10.*

#### E3-1: Accessibility & Audio Artifact Data Model (Alembic `0004`)
- **GitHub Issue:** #3
- **Dependencies:** E2-10
- **Affected Components:** `src/database/models.py`, `src/database/repositories.py`, new `alembic/versions/0004_add_audio_captions_a11y.py`, `config/config.yaml` (`paths.output_root`), `tests/unit/test_migration_0004.py`
- **Requirements:**
  - Add nullable columns to `generated_reels`: `language`, `voiceover_text`, `voiceover_audio_path`, `transcript_text`, `caption_timing_json`, `srt_path`, `vtt_path`, `accessibility_description`, `on_screen_text_summary`, `contains_synthetic_media` (Boolean, nullable/default True for AI-generated reels), `accessibility_status`, `accessibility_issues_json`.
  - Ensure all generated audio/caption/render artifacts write under configured `paths.output_root` outside the repository.
- **Acceptance Criteria:** Alembic `0004` upgrade and downgrade preserve all existing `generated_reels` rows and pass round-trip test.
- **Tests:** `tests/unit/test_migration_0004.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_migration_0004.py`
- **Non-Goals:** TTS or caption logic.

#### E3-2: `TTSProvider` Protocol, `MacOSSayTTSProvider` & Loudness Normalization
- **GitHub Issue:** #3
- **Dependencies:** E2-1, E3-1
- **Affected Components:** new `src/audio/` (`tts_protocol.py`, `macos_say_tts.py`, `fake_tts.py`, `loudness.py`, `__init__.py`), `config/config.yaml` (`tts.*`), `tests/unit/test_tts_providers.py`
- **Requirements:**
  - Define `TTSProvider` protocol returning exact persisted audio path, measured duration, language, and voice name.
  - `MacOSSayTTSProvider`: invoke `/usr/bin/say` (resolved via `executables.py`) with subprocess argument list; configurable `tr` and `en` voices; validate requested voice against `say -v '?'` and fail explicitly if missing or on non-macOS.
  - Normalize synthesized audio to project target (`-14 LUFS`, `TP=-1.0`, no clipping) via FFmpeg `loudnorm` and persist exact audio file under `output_root`.
- **Acceptance Criteria:**
  1. Fake TTS works cross-platform in tests without invoking macOS `say`.
  2. Missing voice, unsupported OS, and FFmpeg failure raise typed actionable errors.
  3. Subprocess tests confirm argv list (no `shell=True`) and `loudnorm` filter parameters.
- **Tests:** `tests/unit/test_tts_providers.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_tts_providers.py`
- **Non-Goals:** Cloud TTS (e.g., ElevenLabs); word alignment (E3-3).

#### E3-3: `SpeechAligner` Protocol & `WhisperCppAligner`
- **GitHub Issue:** #3
- **Dependencies:** E2-1, E3-2
- **Affected Components:** new `src/audio/` (`aligner_protocol.py`, `whisper_cpp_aligner.py`, `fake_aligner.py`), `config/config.yaml` (`alignment.*`), `.env.example` (`WHISPER_CPP_BIN`, `WHISPER_MODEL_PATH`), `tests/unit/test_speech_aligner.py`
- **Requirements:**
  - Define `SpeechAligner` returning word/segment timestamps, full transcript, and computed Word Error Rate (WER) against `voiceover_text`.
  - `WhisperCppAligner`: configured via `WHISPER_CPP_BIN` and `WHISPER_MODEL_PATH` (resolved via `executables.py`); subprocess argv list only; explicit errors for missing binary/model.
  - Flag transcript mismatch when WER exceeds configurable threshold (`alignment.max_wer`, e.g., `0.25`), supporting Turkish Unicode normalization (`İ/i`, `I/ı`, case-folding).
- **Acceptance Criteria:**
  1. Fake aligner returns deterministic word timestamps for `tr` and `en`.
  2. Missing binary/model and WER-above-threshold mismatch are tested and reported as structured issues.
- **Tests:** `tests/unit/test_speech_aligner.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_speech_aligner.py`
- **Non-Goals:** Caption segmentation and rendering (E3-4).

#### E3-4: Caption Segmentation, UTF-8 SRT/WebVTT & Remotion Safe-Area Caption Overlay
- **GitHub Issue:** #3
- **Dependencies:** E2-5, E3-3
- **Affected Components:** new `src/captions/` (`segmenter.py`, `serializers.py`, `validator.py`, `__init__.py`), `renderer/src/components/CaptionsOverlay.tsx`, `renderer/src/lib/captions.ts`, `tests/unit/test_captions.py`
- **Requirements:**
  - Segment aligned words into readable cues: max `2` lines per cue, configurable max chars per line (default `32`), respecting punctuation and Turkish Unicode.
  - Emit a single canonical timed-caption JSON consumed by **both** Remotion burned-in captions and the UTF-8 SRT / WebVTT serializers + parsers.
  - Validate safe-area placement (margins avoiding Instagram/YouTube UI chrome), contrast ratio (`>= 4.5:1` with outline/backing), monotonic timestamps, and duration agreement with video within `100 ms`.
  - Implement Remotion `CaptionsOverlay.tsx` inside the safe area with high-contrast text and outline.
- **Acceptance Criteria:**
  1. Turkish (`ğüşiöçİĞÜŞÖÇ`) and English SRT and WebVTT round-trip parse cleanly without data loss.
  2. Video, SRT, and VTT end timestamps agree within `100 ms`.
  3. Safe-area / contrast / readability validators catch violations.
  4. `npm --prefix renderer test` covers caption layout math.
- **Tests:** `tests/unit/test_captions.py` + `renderer/` caption tests.
- **Validation Commands:** `python -m pytest -q tests/unit/test_captions.py`, `npm --prefix renderer test`
- **Non-Goals:** Uploading captions to YouTube (E4-5).

#### E3-5: `AccessibilityDescriptionProvider` & Grounding Validator
- **GitHub Issue:** #3
- **Dependencies:** E3-1
- **Affected Components:** new `src/accessibility/` (`protocol.py`, `llm_description_provider.py`, `fake_provider.py`, `validator.py`, `__init__.py`), `tests/unit/test_accessibility_description.py`
- **Requirements:**
  - Implement `AccessibilityDescriptionProvider` backed by the existing `LLMProvider` (supporting `tr` and `en`) plus `FakeAccessibilityDescriptionProvider`.
  - Ground prompt strictly on `ContentPlan` scenes, on-screen text, and render metadata (never invent unseen entities).
  - Validator enforces: non-empty, zero hashtags (`#`), not a copy/near-duplicate of the marketing caption, matches reel language.
- **Acceptance Criteria:** Empty description, hashtag presence, or duplicated marketing caption fails validation and blocks approval.
- **Tests:** `tests/unit/test_accessibility_description.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_accessibility_description.py`
- **Non-Goals:** Vision-model frame captioning.

#### E3-6: End-to-End Audio, Caption & Accessibility Pipeline Wiring
- **GitHub Issue:** #3
- **Dependencies:** E3-2, E3-3, E3-4, E3-5
- **Affected Components:** `src/controllers/orchestrator.py`, `src/rendering/renderer.py`, `tests/integration/test_a11y_pipeline.py`
- **Requirements:**
  - Wire full deterministic flow: `ContentPlan` → `AssetProvider` → `TTSProvider` → `SpeechAligner` → `Captions` (JSON + SRT + VTT) → `Remotion` render with voice-over & burned-in captions → `ffprobe` gate → `AccessibilityDescriptionProvider` → accessibility validator → persist all artifact paths and validation status to SQLite.
  - **Hard duration guard:** If synthesized voice-over duration exceeds `plan.duration_sec`, fail with an actionable `VoiceoverOverflowError` — **never** silently truncate audio.
- **Acceptance Criteria:**
  1. Fake-provider end-to-end integration test produces and persists video, audio, SRT, VTT, timing JSON, accessibility description, and `accessibility_status="passed"`.
  2. Voice-over overflow test raises `VoiceoverOverflowError` without truncating or persisting a broken reel.
- **Tests:** `tests/integration/test_a11y_pipeline.py`.
- **Validation Commands:** `python -m pytest -q tests/integration/test_a11y_pipeline.py`
- **Non-Goals:** Telegram approval buttons (E3-7).

#### E3-7: Telegram Accessibility Approval Gate & Platform Metadata Mapping
- **GitHub Issue:** #3
- **Dependencies:** E1-4, E3-6
- **Affected Components:** `src/controllers/telegram_bot.py`, new `src/publishing/metadata_mapper.py`, `src/services/instagram.py`, `tests/unit/test_telegram_a11y_gate.py`
- **Requirements:**
  - Telegram preview shows: language, voice, voice-over text, accessibility description, caption/a11y validation status, and inline buttons for **Regenerate Voice**, **Regenerate Description**, and **Override (with explicit two-step confirmation)**. All callbacks enforce admin allowlist (E1-4).
  - Block approval whenever: audio missing, alignment missing, SRT/VTT parse fails, safe-area/contrast check fails, WER mismatch exceeds threshold, or accessibility description is empty.
  - **Platform metadata mapper:**
    - **Instagram:** append accessibility description to caption after a clear separator (e.g., `\n\n---\n[Visual Description / Görsel Açıklama]: ...`); do **not** send an unsupported `alt_text` Graph API parameter.
    - **YouTube DTO:** build typed metadata object carrying caption path, language (`tr`/`en`), title, description (with accessibility text), and `contains_synthetic_media` for E4.
- **Acceptance Criteria:**
  1. Unit test for every single approval-blocking rule proves approval is refused unless explicitly overridden.
  2. Instagram payload test verifies description appended and `alt_text` absent.
  3. YouTube DTO test verifies language, caption path, and synthetic-media flag.
  4. Full suite passes (`pytest`, `compileall`, `npm --prefix renderer test`); Issue #3 closed.
- **Tests:** `tests/unit/test_telegram_a11y_gate.py`.
- **Validation Commands:** `python -m pytest -q`, `python -m compileall -q src`, `npm --prefix renderer test`
- **Non-Goals:** Actual YouTube API calls (E4).

---

### EPIC E4 — Issue #4: YouTube Shorts & Multi-Platform Publishing
*Depends on E1-3 and E3-7.*

#### E4-1: `Publication` Multi-Platform Data Model & Backfill Migration (`0005`)
- **GitHub Issue:** #4
- **Dependencies:** E1-3, E3-7
- **Affected Components:** `src/database/models.py`, `src/database/repositories.py`, new `alembic/versions/0005_add_publications_table.py`, `.projectos/management/Knowledge/Runbooks/`, `tests/unit/test_migration_0005.py`
- **Requirements:**
  - Add `Publication` table with all Issue #4 columns (`id`, `reel_id`, `platform`, `channel_key`, `status`, `scheduled_time`, `claimed_at`, `last_attempt_at`, `next_attempt_at`, `retry_count`, `error_message`, `external_id`, `external_url`, `processing_status`, `caption_status`, `caption_error`, `metadata_json`, `published_at`, `created_at`, `updated_at`) and unique constraint `uq_publication_reel_platform_channel (reel_id, platform, channel_key)`.
  - Backfill existing `scheduled_posts` and `published_posts` rows into `publications` (`platform="instagram"`, `channel_key="default"`). Keep legacy tables intact for backward compatibility and rollback.
  - Document migration rollback procedure in Runbooks.
- **Acceptance Criteria:** Upgrade and downgrade tests with populated legacy rows verify exact Instagram row-count parity and constraint enforcement.
- **Tests:** `tests/unit/test_migration_0005.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_migration_0005.py`
- **Non-Goals:** Dropping `scheduled_posts` or `published_posts`.

#### E4-2: `Publisher` Protocol, `InstagramPublisher` Adapter & `Publication`-Based Scheduler
- **GitHub Issue:** #4
- **Dependencies:** E4-1
- **Affected Components:** new `src/publishing/` (`protocol.py`, `instagram_publisher.py`, `registry.py`, `__init__.py`), `src/database/repositories.py` (`PublicationRepository`), `src/controllers/orchestrator.py`, `tests/unit/test_multiplatform_scheduler.py`
- **Requirements:**
  - Define `Publisher` protocol: `validate_configuration()`, `prepare(publication, reel)`, `publish(publication, reel)`, `get_status(publication)`.
  - Adapt `InstagramService` into `InstagramPublisher` implementing `Publisher`.
  - Move scheduler's atomic `claim`, `retry_wait` backoff, terminal `failed`, `/retry_failed`, `/publish_now`, and startup stale-row recovery onto `PublicationRepository` with identical Issue #2 semantics, independent per `(reel_id, platform, channel_key)`.
- **Acceptance Criteria:**
  1. All ported Issue #2 scheduler tests pass against `Publication`.
  2. A failure on YouTube never blocks or alters the Instagram `Publication` state for the same reel (and vice versa).
- **Tests:** `tests/unit/test_multiplatform_scheduler.py` + full Issue #2 test suite.
- **Validation Commands:** `python -m pytest -q`
- **Non-Goals:** YouTube OAuth or upload implementation (E4-3 / E4-4).

#### E4-3: YouTube OAuth Installed-App Flow & macOS Keychain Token Store (DEC-036)
- **GitHub Issue:** #4 (DEC-036)
- **Dependencies:** E4-2
- **New Dependencies (pinned in `requirements.txt`):** `google-api-python-client`, `google-auth`, `google-auth-oauthlib`, `google-auth-httplib2`, `keyring`
- **Affected Components:** new `src/services/youtube_auth.py`, `main.py` (`youtube-auth`, `youtube-whoami` subcommands), `src/utils/redaction.py` (shared log/Telegram secret sanitizer), `requirements.txt`, `tests/conftest.py` (block `httplib2`), `tests/unit/test_youtube_auth.py`
- **Requirements:**
  - Implement `python main.py youtube-auth` (installed-app OAuth 2.0 flow using `YOUTUBE_CLIENT_SECRETS_FILE`; **no service accounts**) and `python main.py youtube-whoami` (read-only channel verification).
  - Persist OAuth refresh token strictly in macOS Keychain via `keyring` (`YOUTUBE_TOKEN_STORE=keyring:<service>/<account>`). Never store tokens in repository, SQLite DB, logs, or Telegram messages.
  - Centralize secret redaction (`access_token`, `refresh_token`, `client_secret`, `Bearer ...`) across logs and Telegram notifications.
- **Acceptance Criteria:**
  1. Unit tests using an in-memory mock `keyring` backend verify token save, load, refresh, and missing-token actionable error.
  2. Redaction tests verify refresh tokens and client secrets never appear in logs or Telegram text.
  3. `no_real_network` blocks `httplib2` in tests.
- **Tests:** `tests/unit/test_youtube_auth.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_youtube_auth.py`
- **Non-Goals:** Uploading videos or captions (E4-4 / E4-5).

#### E4-4: `YouTubePublisher` Resumable Upload, Idempotent Reconciliation & Processing Poll
- **GitHub Issue:** #4
- **Dependencies:** E4-2, E4-3
- **Affected Components:** new `src/publishing/youtube_publisher.py`, `tests/unit/test_youtube_publisher.py`
- **Requirements:**
  - Implement `YouTubePublisher` conforming to `Publisher` protocol using resumable `videos.insert` (`YOUTUBE_UPLOAD_CHUNK_SIZE`).
  - Populate Issue #4 metadata: title, description (including accessibility description), category (`YOUTUBE_CATEGORY_ID`), tags, default language / audio language (`tr`/`en`), Shorts vertical criteria, privacy status (`YOUTUBE_DEFAULT_PRIVACY`), and `status.containsSyntheticMedia`.
  - Scheduled posts: upload in advance with `privacyStatus="private"` and `publishAt` formatted as aware UTC ISO 8601 (`Z`).
  - Persist `external_id` (YouTube video ID) and `external_url` (`https://youtube.com/shorts/<id>`) immediately upon upload completion, before polling finishes.
  - **Idempotent retry:** If `publication.external_id` is already persisted, retry reconciles via `videos.list(part="status,processingDetails")` and **never** uploads a duplicate video.
  - Poll `processingDetails.processingStatus` independently from visibility; surface Google's unverified-API-project forced-private restriction as a clear, structured account condition (not an opaque crash).
- **Acceptance Criteria:**
  1. Mocked Google API client tests cover immediate upload, scheduled `publishAt` upload, retry-reconciliation without duplicate upload, processing poll, quota/auth error handling, and unverified-project private warning.
  2. Zero real network calls (verified by `no_real_network`).
- **Tests:** `tests/unit/test_youtube_publisher.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_youtube_publisher.py`
- **Non-Goals:** Caption track upload (E4-5).

#### E4-5: YouTube Caption Track Upload (`captions.insert`) & Failure Isolation
- **GitHub Issue:** #4
- **Dependencies:** E3-4, E4-4
- **Affected Components:** `src/publishing/youtube_publisher.py`, `tests/unit/test_youtube_captions.py`
- **Requirements:**
  - Upload the reel's UTF-8 SRT/VTT caption file via `captions.insert` using the reel's language (`tr` or `en`).
  - Persist `caption_status` (`uploaded` / `failed`) and `caption_error` separately from video upload status: a caption failure must **not** re-upload the video, and must **not** mark accessibility complete.
  - Retrying a publication whose video succeeded but captions failed retries only caption upload.
- **Acceptance Criteria:** Tests cover caption upload success, caption failure isolation (video stays published with `external_id`, `caption_status="failed"`, accessibility not marked complete), and language code mapping.
- **Tests:** `tests/unit/test_youtube_captions.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_youtube_captions.py`
- **Non-Goals:** Telegram UI (E4-6).

#### E4-6: Telegram Multi-Platform Target Selection & Status Reporting
- **GitHub Issue:** #4
- **Dependencies:** E3-7, E4-2, E4-5
- **Affected Components:** `src/controllers/telegram_bot.py`, `src/controllers/orchestrator.py`, `tests/unit/test_telegram_multiplatform.py`
- **Requirements:**
  - Extend Telegram approval workflow to select publishing target: **Instagram**, **YouTube**, or **Both** (creating 1 or 2 independent `Publication` rows).
  - Support editing per-platform metadata (Instagram caption; YouTube title, description, privacy, schedule time, channel key).
  - Update `/scheduler_status`, `/schedule`, `/retry_failed <pub_id>`, and `/publish_now <pub_id>` to display per-platform status, watch/post URLs, and caption status.
- **Acceptance Criteria:**
  1. Selecting "Both" creates exactly two `Publication` rows (`instagram` and `youtube`) that succeed/fail independently.
  2. Per-platform status and URLs render cleanly in `/scheduler_status`.
  3. All new callbacks enforce admin allowlist.
- **Tests:** `tests/unit/test_telegram_multiplatform.py`.
- **Validation Commands:** `python -m pytest -q tests/unit/test_telegram_multiplatform.py`
- **Non-Goals:** V3 conversational video studio (E5 / Issue #5).

#### E4-7: YouTube Startup Configuration Validation, Setup Docs & Manual Acceptance
- **GitHub Issue:** #4
- **Dependencies:** E4-6
- **Affected Components:** `config/config.yaml`, `.env.example`, `validate_deployment.py`, `.projectos/management/Knowledge/Integrations.md`, `.projectos/management/Knowledge/Runbooks/youtube-setup.md`
- **Requirements:**
  - Validate `YOUTUBE_CLIENT_SECRETS_FILE`, `YOUTUBE_TOKEN_STORE`, `YOUTUBE_CHANNEL_KEY`, `YOUTUBE_DEFAULT_PRIVACY`, `YOUTUBE_CATEGORY_ID`, and `YOUTUBE_UPLOAD_CHUNK_SIZE` at startup (fail fast if YouTube publishing is enabled and config is invalid).
  - Document new-Mac setup and OAuth/Keychain onboarding in `Knowledge/Integrations.md` and Runbooks.
  - Provide manual private-upload test checklist.
- **Acceptance Criteria:**
  1. Startup validation unit tests pass for valid, disabled, and misconfigured YouTube settings.
  2. Manual check recorded: one private Shorts upload to a test YouTube channel with caption track attached and Shorts URL stored in `publications`.
  3. `python -m pytest -q`, `python -m compileall -q src`, `npm --prefix renderer test` pass; Issue #4 closed.
- **Tests:** Startup config validation unit tests + manual private upload checklist.
- **Validation Commands:** `python -m pytest -q`, `python -m compileall -q src`, `npm --prefix renderer test`
- **Non-Goals:** Public broadcast without human verification; V3 features.

---

### EPIC E5 — Issue #5: V3 Telegram Video Studio (**BLOCKED**)

#### E5-0: V3 Architecture & Decomposition Placeholder (**BLOCKED**)
- **GitHub Issue:** #5 (`[V3][Blocked epic]`)
- **Dependencies:** **Hard blocked** until E1-3 (#2), E2-10 (#1), E3-7 (#3), and E4-7 (#4) are complete and GitHub issues #1–#4 are `CLOSED`.
- **Affected Components:** None (no tasks created and no code modified until unblocked).
- **Unblock Criterion:** `gh issue view N --json state` returns `CLOSED` for `N` in `{1, 2, 3, 4}`.
- **Next Step Once Unblocked:** Create a dedicated architecture design task decomposing `ContentBrief`, `ChannelProfile`, `TemplateProfile`, and the multi-turn Telegram studio flow.
- **Non-Goals:** Any V3 design or implementation work before V2 completion.

---

## 5. Existing Backlog Mapping (`BOT-001` – `BOT-013`)

| Existing Task | Verified Current Status | Disposition in Proposed Backlog |
|---|---|---|
| **BOT-001** | `done` / `approved` on `chore/BOT-001-…` (RUN-0025) | Mapped to **E0-2** (integrate/verify on active base per DEC-030) |
| **BOT-002** | `backlog` | Mapped to **E1-4** (callback admin auth) |
| **BOT-003** | `backlog` | Mapped to **E1-4** (remove `admin_users == [0]` wildcard) |
| **BOT-004** | `backlog` | Mapped to **E1-4** (`button_reject` → `cancelled` state) |
| **BOT-005** | `backlog` | Mapped to **E1-4** (`approve_reel` pending precondition) |
| **BOT-006** | `backlog` | Mapped to **E1-5** (unset `${ENV_VAR}` → `None`) |
| **BOT-007** | `backlog` | Absorbed into **E2-7** (`google-genai` in `requirements.txt`, fix typo at `llm_provider.py:466`) |
| **BOT-008** | `backlog` | Mapped to **E1-5** (singleton engine/sessionmaker in `src/database/__init__.py`) |
| **BOT-009** | `backlog` | Absorbed into **E2-9** (clean README dead links & stale phase status) |
| **BOT-010** | `backlog` | Mapped to **E1-5** (`Query.get()` → `Session.get()`) |
| **BOT-011** | `backlog` | Mapped to **E1-5** (narrow bare `except:` clauses) |
| **BOT-012** | `backlog` | Scheduled after **E2-10** and refreshed after **E4-7** (verified `Architecture.md` & `Integrations.md`) |
| **BOT-013** | `ready` (RUN-0022, based on superseded DEC-026/027) | **Superseded by DEC-033**: BOT-A → **E1-3**, BOT-B (v2 rebase) → **cancelled**, BOT-C → **E2-1**, BOT-D → **E2-6** + **E2-10** |

---

## 6. New Dependencies Requiring Human Approval

| Dependency | Ecosystem | Epic / Task | Purpose |
|---|---|---|---|
| `pydantic>=2.7,<3` | Python (`requirements.txt`) | E2-2 | `ContentPlan` / `Scene` strict validation & JSON Schema export |
| `google-genai` | Python (`requirements.txt`) | E2-7 (BOT-007) | Official Gemini SDK (already imported in `src/services/`, currently undeclared) |
| `remotion`, `@remotion/cli`, `@remotion/renderer`, `react`, `react-dom`, `typescript` | Node/npm (`renderer/package.json`) | E2-5 | Deterministic 1080x1920 30-fps composition (free licence confirmed via DEC-035; CVE-patched pin) |
| `google-api-python-client` | Python (`requirements.txt`) | E4-3 / E4-4 | YouTube Data API v3 (`videos.insert`, `videos.list`, `captions.insert`) |
| `google-auth` | Python (`requirements.txt`) | E4-3 | Google OAuth 2.0 credential management |
| `google-auth-oauthlib` | Python (`requirements.txt`) | E4-3 | Installed-app OAuth 2.0 desktop authorization flow |
| `google-auth-httplib2` | Python (`requirements.txt`) | E4-3 | HTTP transport adapter for `google-api-python-client` |
| `keyring` | Python (`requirements.txt`) | E4-3 (DEC-036) | macOS Keychain storage for YouTube OAuth refresh token |

*External system tools (not pip packages, installed via Homebrew/manual setup per Runbooks):* `ffmpeg` + `ffprobe`, `node` + `npm` LTS, `mflux` (Apple Silicon), `whisper.cpp` (`whisper-cli` + model weights), macOS `say` (built-in).

---

## 7. Specialist Assignment & Approval Gate

- **DevOps / Repo Hygiene:** E0-1, E0-2, E0-3, E0-4
- **Python Backend:** E1-2, E1-4, E1-5, E2-1..E2-4, E2-6..E2-10, E3-1..E3-3, E3-5..E3-7, E4-1..E4-7
- **TypeScript / Remotion:** E2-5, renderer caption overlay in E3-4
- **Reviewer:** E1-1 and every PR before merge
- **Human Owner:** Backlog & new-dependency approval (this gate), PR merges (E1-3 onward), Apple Silicon smoke tests & visual quality sign-off (E2-4, E2-10), private YouTube test upload (E4-7), closing GitHub issues #1–#4.

**Next action:** Present this backlog and the Section 6 dependency list to the user for approval. Do **not** start any implementation run until approved.

## Instructions for the developer (manager)

<!-- RUN-0028 · plan · manager · 2026-12-02T00:27:00+00:00 -->

# BOT-014: Backlog for approval. PLAN ONLY, DO NOT IMPLEMENT.

## Acceptance criteria (for this developer step)
1. No tracked file is created, modified or deleted. `git status --porcelain` is empty at the end.
2. No commit, push, branch change, history rewrite or force-push.
3. Read-only evidence is returned in `verification`, one item per command:
   - a. `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'` prints nothing.
   - b. `git check-ignore -v database/bot.db-wal database/bot.db-shm .claude/settings.local.json` matches all three paths.
   - c. `git check-ignore -v renderer/src/lib/x.ts` currently matches `lib/` at `.gitignore:32`. This is the known defect for E0-1. Record it; do not fix it.
   - d. `for c in $(git rev-list --all); do git ls-tree -r --name-only $c; done | grep -E '\.db-(wal|shm)$|settings\.local\.json' | sort -u` prints nothing.
   - e. `gitleaks git --redact --log-opts=--all .`: record the exit code and the redacted summary line only. If gitleaks is unavailable, report that; do not install it.
4. Return the backlog below unchanged in the result's `details`, so the human can approve it. Do not start any task.

## Context (verified 2026-12-02, read-only)
- **Branches:**
  - This run's base is `main` = 0cb9e0d. It has no `tests/`, `alembic/` or `src/database/migrations.py`.
  - The issue #2 work exists only on the unmerged `feature/issue-2-reliable-scheduler` (e161be2, one commit ahead of main, 27 files, about +2.7k lines).
  - BOT-001 (`chore/BOT-001…`, 8635b0b) sits on top of e161be2.
  - Superseded per DEC-033: `origin/feature/reel-composer-v2` (d5ae393) and `origin/claude/other-code-chats-visibility-tu3uhe` (cf1a920).
- **Hygiene:**
  - No `*.db*` or `settings.local.json` file is tracked at HEAD.
  - `.gitignore` already has `*.db`, `*.db-wal`, `*.db-shm`, `*.db-journal` and `.claude/settings.local.json` (commit 0cb9e0d).
  - `.gitignore:32` has `lib/`, which would hide `renderer/src/lib/`.
  - RUN-0027 found nothing across the full history (15 commits) with gitleaks.
- **Issues #1 to #5:** all are open, and none has comments. Bodies: #1 6272 chars, #2 6147, #3 5497, #4 5419, #5 4548.
- **Defects confirmed in code:**
  - `src/processors/quality_checker.py:26`: `min_duration=15.0` rejects 10–14 s reels.
  - `src/database/models.py:84-85` on e161be2: `GeneratedReel.video_id` and `music_id` are `nullable=False` FKs, which conflict with AI-generated scenes.
  - `src/database/migrations.py:84-87` on e161be2: an unstamped database that "looks current" is stamped `head`. Once 0003 or later exists, that would skip DDL (latent bug).
  - Stock code: `src/services/content_downloader.py` and `pexels_downloader.py` exist; `orchestrator.py` builds a `ContentDownloader`.
  - `gemini_content_generator.py` forces animal and fight search terms.
  - `video_generator.py` hardcodes `/usr/bin/ffmpeg`.
- **Decisions applied:**
  - DEC-033: supersede DEC-026/027, re-implement the renderer, and use v2 only as reference.
  - DEC-034: Python 3.12.
  - DEC-035: the free Remotion licence applies.
  - DEC-036: YouTube token in the macOS Keychain through `keyring`.
  - DEC-037: providers run locally and share an asset root.
  - DEC-038: no history rewrite; the runbook is kept but marked not needed.

## Non-negotiables (every task)
- No Pexels, Pixabay, Reddit, YouTube, yt-dlp or other stock footage download, and no silent fallback. A missing asset is an actionable error.
- Interchangeable providers: AssetProvider, TTSProvider, SpeechAligner, AccessibilityDescriptionProvider, Publisher. Local Apple-Silicon implementations, plus fakes for tests.
- Remotion plus FFmpeg, deterministic. Output is 1080x1920, 30 fps, 10–15 s, 2–4 scenes, H.264/AAC.
- SQLite with non-destructive Alembic migrations; Telegram approval stays.
- Turkish and English voice-over, burned-in captions, SRT/VTT and accessibility descriptions.
- Tests use no network, credentials, real models or real social APIs.

## BACKLOG
Format: **ID: title** [issue] (depends on). Then components, acceptance criteria (AC), tests, validation commands and non-goals.

### E0: Repository hygiene and baseline
- **E0-1: Hygiene** [objective; #1 hygiene bullet] (none)
  - Components: `.gitignore`, `Knowledge/Runbooks/`, `Knowledge/Testing.md`.
  - Work:
    - Run `git rm --cached` only on paths that are actually tracked (expected: none, a verified no-op).
    - Keep the SQLite and Claude patterns.
    - Anchor `lib/` to `/lib/`.
    - Ignore `renderer/node_modules/`, `renderer/out/`, model weights (`*.safetensors`, `*.gguf`) and the output root.
    - Re-run gitleaks over the full history.
    - Write the `git filter-repo` runbook marked "NOT NEEDED per DEC-038 – DO NOT EXECUTE without explicit user approval".
  - AC: checks 3a–3e above pass; `git check-ignore renderer/src/lib/x.ts` exits 1; reflog and remote are unchanged.
  - Non-goals: history rewrite, force-push, branch deletion.
- **E0-2: BOT-001 pytest configuration** (E0-1; base e161be2 per DEC-030)
  - AC: `python -m pytest -q` passes at least 47 tests.
- **E0-3: Python 3.12 baseline** [DEC-034] (E0-2)
  - Components: `requirements.txt`, `install.sh`, runbook.
  - AC: `python --version` reports 3.12.x; `python -m pytest -q` and `python -m compileall -q src` exit 0.
  - Non-goals: unrelated dependency upgrades.
- **E0-4: Label the superseded branches** [DEC-033] (none)
  - Human/Project OS action: close or annotate the v2 and claude branches and PRs.
  - Non-goals: deleting them.

### E1: Issue #2, scheduler and Instagram reliability
- **E1-1: Gap audit (reviewer)** (E0-2)
  - Output: e161be2 mapped against every #2 test and Definition of Done bullet, each with file:line evidence.
- **E1-2: Close the gaps** (E1-1)
  - Components: `repositories.py`, `orchestrator.py`, `datetime_helpers.py`, `migrations.py`.
  - Work:
    - Replace the remaining `datetime.utcnow` calls (including `approved_at`) with `now_utc`/`utc_for_db`, plus a guard test.
    - Fix the unstamped-head stamping in `migrations.py`: detect the schema revision instead of assuming `head`.
  - AC:
    - `git grep -n utcnow -- src/controllers src/database src/services/instagram.py` prints nothing.
    - `python scripts/smoke_test_scheduler.py` shows pending→publishing→published exactly once.
    - pytest and compileall exit 0.
- **E1-3: Human PR and merge of e161be2 (+E1-2) into main** (E1-2)
  - AC (human):
    - `alembic upgrade head` on a copy of the production `bot.db` keeps the row counts.
    - Telegram `/scheduler_status` works, and approve reports "scheduled" only on success.
    - #2 is closed with a link to the PR.
- **E1-4: BOT-002, BOT-003, BOT-004, BOT-005** (Telegram auth, reject semantics, approve-only-pending) (E1-3)
- **E1-5: BOT-006, BOT-008, BOT-010, BOT-011** cleanups (E1-3)
  - May run in parallel with E2; a cleanup must merge before any E2 task that touches the same file.

### E2: Issue #1, local scene-based video pipeline (after E1-3)
- **E2-1: Executable resolution and asset root**
  - Components: `src/utils/executables.py`, plus `tools.*` keys in `config.yaml`.
  - AC:
    - `git grep -n '/usr/bin/' -- src` prints nothing.
    - A missing binary raises an error naming the config key and an install hint (test).
- **E2-2: ContentPlan and Scene models** (Pydantic v2, JSON Schema export)
  - Rules: language `tr` or `en`; 10.0–15.0 s; 2–4 ordered, non-overlapping scenes; the sum of scene durations is within 1/30 s of the total; assets stay confined to the asset root.
  - Tests: every rule, plus path traversal and symlink escape.
- **E2-3: AssetProvider protocol** (E2-2)
  - Local, Fake, and an AiVideo stub that returns "not configured". No network.
- **E2-4: MFluxImageProvider** (E2-1, E2-3)
  - Calls mflux with an argv array; writes a seed and prompt sidecar; reports missing binary or model errors.
  - Tests: a fake executable.
  - Manual: one real run on the M5 (DEC-037).
- **E2-5: Remotion renderer `renderer/`** (E0-1, E2-2; DEC-035)
  - Re-implemented from scratch; v2 is reference only for the pinned Remotion version and caption utilities.
  - Motion presets, transitions, cover-fit, H.264/AAC.
  - Tests: `npm --prefix renderer test`; `npm --prefix renderer run render:smoke` with ffprobe checks: 1080x1920, 30/1 fps, duration within ±1 frame.
- **E2-6: Python renderer adapter `src/rendering/`** (E2-1, E2-2, E2-5)
  - ffprobe gate on the output; deterministic timeline.
  - Tests: a fake renderer, and 720x1280 output is rejected.
- **E2-7: Gemini → ContentPlan** (absorbs BOT-007) (E2-2)
  - Remove `video_search_terms` and the forced animal/fight prompt.
  - Retry a bounded number of times, then fail; never fall back.
  - Tests: a mocked LLM, Turkish characters.
- **E2-8: Orchestrator integration** (E2-3, E2-6, E2-7)
  - Replace ContentDownloader.
  - Alembic 0003: nullable `content_plan_json` and `content_plan_id`; make `video_id`/`music_id` nullable and null-guard the Telegram dereferences.
  - Align QualityChecker to 10–15 s.
  - Tests: migration with existing rows; the scheduler tests stay green.
- **E2-9: Remove stock code and Pexels docs** (absorbs BOT-009) (E2-8)
  - AC: `git grep -n -i -E 'pexels|pixabay|yt.dlp|reddit' -- src config .env.example README.md` prints nothing.
  - Tests: an import-graph test.
- **E2-10: `render-batch` command with a resumable manifest and structured logs** (E2-8)
  - Manual: 5 videos verified with ffprobe, plus human visual sign-off; then close #1.

### E3: Issue #3, TTS, captions, accessibility (after E2-10)
- **E3-1: Artifact fields** (Alembic 0004, nullable) and an output root outside the repo.
- **E3-2: TTSProvider**
  - MacOSSay implementation with tr/en voices, voice checks via `say -v '?'`, and FFmpeg loudnorm; plus a fake.
- **E3-3: SpeechAligner**
  - WhisperCpp implementation (`WHISPER_CPP_BIN`, `WHISPER_MODEL_PATH`) with a WER threshold; plus a fake.
- **E3-4: Caption segmentation and SRT/VTT**
  - UTF-8 serialiser and parser; at most 2 lines; one timed-caption JSON drives both the burned-in captions and the files; renderer caption component in the safe area.
  - Tests: Turkish and English text, round-trip parsing, durations agree within 100 ms.
- **E3-5: AccessibilityDescriptionProvider and validator**
  - Output is non-empty, has no hashtags, does not copy the caption, and is grounded in the plan.
- **E3-6: Pipeline wiring**
  - Flow: plan → TTS → align → captions → render → validate.
  - Voice-over longer than the plan fails with an actionable error; it is never truncated.
- **E3-7: Telegram approval gate and platform metadata**
  - Approval is blocked on missing audio or alignment, failed caption parsing, safe-area or contrast failures, a WER mismatch, or an empty description.
  - Instagram: append the description to the caption; no `alt_text` parameter.
  - YouTube: build the metadata DTO for E4.
  - Then close #3.

### E4: Issue #4, YouTube Shorts and multi-platform publishing (after E1-3, E3-7)
- **E4-1: Publication table** (Alembic 0005)
  - Unique on (reel_id, platform, channel_key); backfill from the legacy tables, which stay.
  - Tests: row counts match after upgrade and downgrade.
- **E4-2: Publisher protocol**
  - Adapt Instagram to it; move claim, retry and recovery to Publication; the ported #2 tests stay green.
- **E4-3: YouTube OAuth**
  - Pinned google-* libraries plus `keyring` (DEC-036).
  - `youtube-auth` and `youtube-whoami` commands; redaction tests.
- **E4-4: YouTubePublisher**
  - Resumable upload; scheduled posts go up private with `publishAt` in UTC; store the external ID immediately; a retry reconciles instead of re-uploading; poll processing status.
  - Tests: Google client fully mocked.
- **E4-5: Caption track upload** (SRT/VTT, tr/en)
- **E4-6: Telegram target choice** and per-platform status
- **E4-7: Startup configuration validation, setup docs, manual acceptance**
  - Close #4.

### E5: Issue #5, V3 Telegram video studio: BLOCKED
- **E5-0: Placeholder only.** Do not plan in detail or implement until #1 to #4 are closed.

## Existing backlog mapping
| Existing task | Goes to |
|---|---|
| BOT-001 | E0-2 |
| BOT-002 to BOT-005 | E1-4 |
| BOT-006, BOT-008, BOT-010, BOT-011 | E1-5 |
| BOT-007 | E2-7 |
| BOT-009 | E2-9 |
| BOT-012 | runs alongside, Knowledge only |
| BOT-013 | superseded by this backlog; its BOT-B and BOT-D are cancelled per DEC-033 |

## Validation commands (whole project)
- Python: `python -m pytest -q` and `python -m compileall -q src`.
- Renderer (from E2-5): `npm --prefix renderer test`.
- Media: ffprobe checks on rendered output.

## Human follow-ups (not developer criteria)
- Approve this backlog.
- E1-3: merge, plus the production-DB migration dry run.
- E2-4 and E2-10: real-device generation and render, plus visual sign-off.
- E4: Google Cloud project and OAuth client setup, Keychain entry, live upload test.
- Decide whether `.projectos/`, `AGENTS.md` and `CLAUDE.md` should be tracked.
