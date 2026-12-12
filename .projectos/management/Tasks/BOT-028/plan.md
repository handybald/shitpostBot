# Plan — BOT-028

## Instructions for the developer (manager)

<!-- RUN-0087 · plan · manager · 2026-12-11T22:49:32+00:00 -->

# BOT-028 — Isolated `--render-local` CLI with resumable manifest and structured logs

## Acceptance criteria
1. `python -m pytest -q tests/unit/test_render_local_cli.py` exits 0. The autouse `no_real_network` fixture in `tests/conftest.py` is active.
2. A test runs `main.main(["--render-local", "--plans", ..., "--asset-provider", "fake", ...])` end-to-end with `FakeAssetProvider` and a fake render function. It asserts that none of these is constructed or called: `TelegramBot`, `BotOrchestrator`, `InstagramService`, `apscheduler...AsyncIOScheduler`, `boto3.client`/`boto3.resource`, `main.setup_database`/`src.database.get_engine`. Monkeypatch each of them so it raises `AssertionError`. The exit code is 0.
3. Resume test: 3 plans, and the fake renderer fails for exactly one. The first run exits non-zero, and the manifest marks 2 plans `succeeded` and 1 `failed`. On the second run the renderer succeeds for all. The renderer is called only for the previously failed plan, and the exit code is 0.
4. Structured log test (`caplog`): per-scene and per-plan records carry the attributes `plan_id`, `scene_id`, `provider`, `seed`, `status`, `output_path`. Values come from the plan and the resolved assets.
5. Failure test, covering both `RenderError` and `QualityGateError` (built with a failing `QualityGateResult`):
   - the exit code is non-zero
   - the manifest entry is `failed`, with `output_path: null` and an `error` string
   - the failed plan's `output_path` is null in its log records
   - stdout does not list a `.mp4` path for the failed plan
   - no `<plan_id>.mp4` exists in the output root for it
6. `--render-local` never writes to SQLite: the database engine is never created (see criterion 2).
7. All existing tests still pass: `python -m pytest -q` (report the actual output).

## Background (verified in code)
- `main.py` imports `src.controllers` (TelegramBot, BotOrchestrator) and `src.database` at module top level. `--generate` calls `BotOrchestrator.start(blocking=False)`, which initialises Instagram, runs the Graph preflight and starts APScheduler. `main()` calls `parser.parse_args()` with no argv.
- `src/rendering/renderer.py` provides `render_plan(plan, *, config, asset_root, output_root, ...) -> RenderResult(video_path, metadata_path, metadata, gate)`. It raises `RenderError`, or `QualityGateError(RenderError)` with a `.result`. It already:
  - requires `music_path` (DEC-042)
  - requires every scene to have an `asset_path` inside `asset_root`
  - runs the T9 `validate_reel` gate
  - promotes `<output_root>/<plan_id>.mp4` and `<plan_id>.render.json` atomically, and only on a pass
  - cleans up staging files

  Reuse it; do not reimplement any of this.
- `src/assets/registry.py` provides `create_default_registry(asset_root=, config=)`, which registers local, fake, mflux and ai_video. `AssetProviderRegistry.acquire_for_scene(scene, seed=, width=, height=, provider_name=, plan_id=)` returns a `ResolvedAsset(scene_id, provider, media_type, path, relative_path, seed, ...)`.
- `Scene.asset_source` only allows `mflux`, `local` or `ai_video`. The fake provider is therefore only reachable through `provider_name` override, which is why `--asset-provider` is needed.
- `src/content_plan/models.py`: `ContentPlan.validate_with_asset_root(data, asset_root)`.
- `src/services/gemini_content_generator.py`: `GeminiContentGenerator.generate_content_plan(theme=, language=, ...) -> ContentPlan` raises `ContentPlanGenerationError`. Its `CONTENT_THEMES` tuple lists the valid themes.
- `src/utils/paths.py`: `asset_root(config)` and `output_root(config)`. The music layout is `<ASSET_ROOT>/music/` (see the local-render runbook).
- Decisions:
  - DEC-042: a local background music track is mandatory, and the loudness gate is strict.
  - DEC-044: both modes live under `--render-local` (`--count N [--theme X]` and `--plans ... --manifest ...`). The mode is filesystem-only, with no SQLite writes.

## Implementation

### 1. New module `src/rendering/local_runner.py`
Do NOT re-export it from `src/rendering/__init__.py`, to avoid import cycles and weight.

It must not import `src.controllers`, `src.database`, `src.services.instagram`, `telegram`, `boto3` or `apscheduler`. `GeminiContentGenerator` is imported lazily, only in count mode.

Public API (keep the dependencies injectable for tests):

```python
RenderFn = Callable[..., RenderResult]   # signature-compatible with render_plan

def run_render_local(
    *,
    plan_paths: Sequence[Path] | None = None,
    count: int | None = None,
    theme: str | None = None,
    language: str = "en",
    manifest_path: Path | None = None,
    asset_provider: str | None = None,   # override for every scene, e.g. "fake"/"local"/"mflux"
    config: Config | None = None,
    asset_root: Path | None = None,
    output_root: Path | None = None,
    registry: AssetProviderRegistry | None = None,      # default create_default_registry(asset_root=..., config=...)
    render_fn: RenderFn | None = None,                  # default src.rendering.renderer.render_plan (looked up at call time so monkeypatch works)
    plan_generator: Any | None = None,                  # count mode; default GeminiContentGenerator(asset_root=...)
    stdout: TextIO | None = None,
) -> int
```

Exit codes: `0` when every plan succeeded or was skipped; `1` when any plan failed; `2` for usage or input errors (an unreadable or invalid plan file, duplicate `plan_id`, an unknown provider, an unreadable manifest).

**Resolve roots once.** Use the arguments when given, otherwise `paths.asset_root(config)` / `paths.output_root(config)`, then `.expanduser().resolve()`.

**Plans mode:**
- Expand any argument containing `*`, `?` or `[` with `glob.glob`, and sort the results.
- Load each file as JSON and validate it with `ContentPlan.validate_with_asset_root`. Any invalid file means exit 2 before rendering anything; log it with `status="invalid"`.
- Reject duplicate `plan_id`s across files (exit 2).
- Compute `plan_sha256` = sha256 of canonical JSON (`sort_keys=True, separators=(",",":")`) of `plan.model_dump(mode="json")`.

**Count mode:**
- Require `count >= 1`. Validate `theme` against `GeminiContentGenerator.CONTENT_THEMES` when it is given.
- Call `plan_generator.generate_content_plan(theme=theme, language=language, asset_root=asset_root)` N times.
- Persist each generated plan to `<output_root>/plans/<plan_id>.json`, atomically (tmp file plus `os.replace`), so a failed batch can be resumed later with `--plans`.
- A `ContentPlanGenerationError` (or any `Exception`) from the generator counts as a failed item. Log it with `status="failed"` and `plan_id=None`, then continue to the next item.

**Music (DEC-042):**
- If `plan.music_path` is None, pick a file deterministically from `<asset_root>/music/` with extension `.mp3`, `.m4a`, `.aac`, `.wav` or `.ogg`. Sort the files by name and take index `plan.seed % len(files)`. Set `music_path` to the asset_root-relative POSIX path.
- If there are no music files, that plan fails with the error `"music_path is required for local renders (DEC-042): no tracks in <asset_root>/music"`, and the renderer is not called.
- Never render without music.

**Manifest:**
- Default location: `<output_root>/render-local-manifest.json`.
- Format:

  ```json
  {"schema_version": 1, "plans": {"<plan_id>": {"status": "succeeded|failed", "plan_path": str|null, "plan_sha256": str, "output_path": str|null, "metadata_path": str|null, "error": str|null, "attempts": int}}}
  ```

- Load it if it exists. A corrupt manifest gives exit 2 with a clear error; never overwrite it silently.
- Write it atomically (tmp in the same directory, then `os.replace`) after EVERY plan, so a crash mid-batch keeps the earlier progress.
- Skip a plan only when all of these hold:
  - its entry is `status == "succeeded"`
  - `plan_sha256` matches
  - `output_path` exists as a file

  Log skipped plans with `status="skipped"` and the recorded `output_path`. Otherwise re-render and increment `attempts`.
- On failure, store `output_path: null`, `metadata_path: null` and `error: str(exc)`.

**Per-plan pipeline:**
1. For each scene, call `registry.acquire_for_scene(scene, seed=plan.seed, width=plan.width, height=plan.height, provider_name=asset_provider, plan_id=plan.plan_id)`.
   - An `AssetError`, or a `ResolvedAsset.relative_path` of None (the asset is outside asset_root), fails the plan.
   - Emit one scene record per scene, with `status` set to `asset_ready` or `failed`, and `output_path` = the resolved asset path, or None when it failed.
2. Build the render plan: `plan.model_dump(mode="json")`, with each scene's `asset_path` replaced by `relative_path` and `music_path` filled in. Re-validate it with `ContentPlan.validate_with_asset_root`.
3. Call `render_fn(render_plan_obj, config=config, asset_root=asset_root, output_root=output_root)`.
   - Catch `QualityGateError` (status `qc_failed`), `RenderError` (status `failed`) and any other `Exception` (status `failed`).
   - Do NOT catch `KeyboardInterrupt`/`BaseException`. On an interrupt, the manifest written so far remains valid.
4. On success, record `output_path=str(result.video_path)` and `metadata_path=str(result.metadata_path)`.

**Structured logging:**
- Use `logger = get_logger(__name__)`.
- Add a helper `_log_event(level, event, **fields)` that always passes `extra={"event": event, "plan_id":…, "scene_id":…, "provider":…, "seed":…, "status":…, "output_path":…}`, with all six keys present and None where not applicable.
- The message is `json.dumps({"event": event, **fields}, sort_keys=True, default=str)`, so the line can be parsed from the existing text formatter.
- Plan-level records use `scene_id=None` and `provider="remotion"` (or the override name in asset-only failures).
- Use ERROR level for failures.
- Never put a failed plan's would-be MP4 path in `output_path`.

**Summary to `stdout`** (default `sys.stdout`):
- Print counts (succeeded / skipped / failed).
- Print ONLY the succeeded and skipped output paths. List failed `plan_id`s with their error, but give no path for them.

### 2. `main.py`
- Add `--render-local` (store_true), plus:
  - `--count N` (int)
  - `--theme X`
  - `--language {en,tr}` (default en)
  - `--plans PATH [PATH ...]` (`nargs="+"`)
  - `--manifest PATH`
  - `--asset-provider NAME`
- Validation, all via `parser.error` (exit 2):
  - with `--render-local`, exactly one of `--count`/`--plans` is required
  - `--theme`/`--language` only go with `--count`
  - `--manifest` is allowed in both modes
  - using `--count`/`--plans`/`--manifest`/`--asset-provider` without `--render-local` is an error
- Change the signature to `def main(argv: list[str] | None = None) -> None` and use `parser.parse_args(argv)`. Keep the `__main__` behaviour.
- Dispatch `--render-local` BEFORE every other operation. It must NOT call `setup_database()`, create `BotOrchestrator`/`TelegramBot`, or use asyncio/APScheduler. Do the import inside the branch: `from src.rendering.local_runner import run_render_local`. Then call `sys.exit(run_render_local(...))`, passing the parsed args (`Path` objects) and `config=get_config_instance()`.
- Move the heavy top-level imports (`src.database`, `src.controllers`, `src.analytics`) into the functions that use them: `setup_database`, `run_bot`, `generate_content`, `show_analytics`. That way `--render-local` does not even import Telegram, Instagram or APScheduler code. Keep `get_logger`/`get_config_instance`/`load_dotenv` at top level.
- Existing `--generate`, `--analytics` and default bot behaviour must stay unchanged.
- Update the module docstring usage block with both `--render-local` forms.

### 3. Tests: new `tests/unit/test_render_local_cli.py`
The tests must be fully offline. Use no real ffmpeg/node/remotion: inject a fake render function or monkeypatch `src.rendering.local_runner.render_plan` (or whatever name the runner resolves at call time). Use `tmp_path` for asset_root, output_root and the manifest.

Pass `asset_root`/`output_root` through a `Config`, or monkeypatch `src.utils.paths`, when going through `main.main`. Follow how `tests/unit/test_renderer_adapter.py` builds a `Config`/plans, and reuse its plan-builder style: 2–4 scenes, 10–15 s, contiguous.

Put a small music file under `tmp_path/music/` (any bytes; the fake renderer does not decode it).

The fake renderer writes `<output_root>/<plan_id>.mp4` and `.render.json` and returns a `RenderResult` with a passing `QualityGateResult`. In failure mode it raises without writing the final file.

Tests to write:
- (a) End-to-end through `main.main([...])` with `--asset-provider fake`, plus the isolation assertions from AC2. Also assert there are no SQLite writes (engine factory not called), and that the exit is via `SystemExit` with code 0.
- (b) Resume after a failure (AC3), including checking the manifest contents and that `attempts` increments for the retried plan.
- (c) A succeeded plan whose output file was deleted is re-rendered. A succeeded plan whose content changed (different sha) is re-rendered.
- (d) Structured log fields (AC4), for both scene and plan records. Assert `record.seed == plan.seed` and `record.provider == "fake"` for scene records.
- (e) `RenderError` and `QualityGateError` failures (AC5), checked through `capsys` stdout and the filesystem.
- (f) Missing music under `<asset_root>/music/` with `music_path` None: the plan fails, the renderer is never called, and the exit is non-zero.
- (g) Count mode with an injected fake `plan_generator` that returns valid plans. Assert the plan JSONs are persisted under `<output_root>/plans/` and the run succeeds. Generator errors count as failures and give exit 1.
- (h) CLI argument errors (`--render-local` alone; both `--count` and `--plans`; `--theme` with `--plans`) raise `SystemExit` with code 2.
- (i) Duplicate `plan_id` across plan files gives exit 2, and nothing is rendered.

### 4. Knowledge
Add a short "`--render-local` (BOT-028)" section to `.projectos/management/Knowledge/Runbooks/local-render.md`. It should cover:
- both command forms
- the default manifest location and format, and the resume/skip rules
- that music is required from `<ASSET_ROOT>/music/` (DEC-042)
- that the mode is filesystem-only, with no SQLite, Telegram, S3, Instagram or scheduler (DEC-044)
- that count mode needs `GEMINI_API_KEY`, because planning calls Gemini; rendering and assets stay local
- exit codes 0/1/2

Edit it in place, keep it brief, and create no other docs.

## Constraints
- Modify only `main.py` and `.projectos/management/Knowledge/Runbooks/local-render.md`, and create `src/rendering/local_runner.py` and `tests/unit/test_render_local_cli.py`.
- No new dependencies.
- Do not touch `Tasks/`, `Decisions/`, `Reports/` or the Project OS config.
- Do not commit.
- Follow existing style: `from __future__ import annotations`, type hints, module docstring citing BOT-028/DEC-042/DEC-044, and `get_logger`.

## Verification to report (in the structured result)
- The output of `python -m pytest -q tests/unit/test_render_local_cli.py`.
- The output of `python -m pytest -q` (full suite).
- `python -m compileall -q src main.py`.

If the sandbox cannot run them, say so explicitly; do not claim they passed.

## Human follow-ups (not developer criteria)
- A real local render smoke on the Mac mini, with real Remotion/ffmpeg and a real music track: `python main.py --render-local --plans renderer/fixtures/plan.json` (adjust paths to `ASSET_ROOT`).
- A real `--count` run, which needs `GEMINI_API_KEY` and network access.
