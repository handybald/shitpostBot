# Plan — BOT-024

## Instructions for the developer (manager)

<!-- RUN-0085 · plan · manager · 2026-12-10T22:29:35+00:00 -->

# BOT-024 — Python renderer adapter: FFmpeg audio mastering and atomic staging

## Acceptance criteria
1. `src/rendering/renderer.py` exists. `src/rendering/__init__.py` re-exports `render_plan`, `RenderResult`, `RenderError` and `QualityGateError`, and keeps the existing `QualityGateResult` and `validate_reel` exports.
2. Every subprocess call in `renderer.py` uses an argv list. `shell=True` and `os.system` are never used. Every call sets `timeout=`, `capture_output=True` and `text=True`.
3. Test with a fake renderer script: the props/plan JSON file is written, and its `plan` equals the validated ContentPlan dump. The renderer argv has the expected shape (resolved node or npx binary, `render`, `src/index.ts`, `Reel`, staging path inside output_root, `--props=…`, `--public-dir=<asset_root>`, `--codec=h264`, `--audio-codec=aac`, `--enforce-audio-track`). Both FFmpeg mastering passes are invoked with `-c:v copy` and `loudnorm=I=-14:TP=-1.0…`, and the second pass gets the measured values from the first. The sidecar JSON is byte-identical across two renders of the same plan and seed.
4. Test: a T9 gate rejection (a fake `validate_reel` returning `passed=False` with a violation such as "resolution 720x1280 …" or a LUFS violation) raises `QualityGateError`. No `.tmp_*` files remain in output_root, and no final `<plan_id>.mp4` or `<plan_id>.render.json` exists.
5. Test: a fake renderer that exits non-zero, and writes a partial staging file first, raises `RenderError`. The error message contains the stderr tail. No `.tmp_*` files and no final MP4 remain.
6. Test: a plan with `music_path=None` raises `RenderError` before any subprocess runs (DEC-042).
7. `python -m pytest -q tests/unit/test_renderer_adapter.py` exits 0. The full `python -m pytest -q` still passes; report both results with their output.

## Context (verified in repo)
- The T9 gate already exists: `src/rendering/quality_gate.py` has `validate_reel(video_path, expected_duration, *, config=None) -> QualityGateResult(passed, violations, metrics)`. Reuse it; do not reimplement any checks.
- Executable resolution: `src/utils/executables.py::resolve_executable(name, config)` supports `ffmpeg`, `ffprobe`, `node` and `npx`. A configured `tools.<x>_bin` that is a path must be an existing executable file, which is how tests inject fake scripts.
- Output and asset roots: `src/utils/paths.py::output_root(config)` and `asset_root(config)`.
- Plan model: `src/content_plan/models.py::ContentPlan`. Use `ContentPlan.validate_with_asset_root(data, asset_root)` to validate dicts or models. Remotion's TS parser (`renderer/src/lib/timeline.ts::parseReelProps`) expects props `{"plan": {...}, "captions"?: [...], "maxWordsPerLine"?: int}`. It requires `scene.asset_path` to be a non-null string. Assets load through `staticFile(path)` with `--public-dir`, so props paths must be **relative POSIX paths under asset_root**.
- Remotion CLI invocation reference: `renderer/scripts/render-smoke.mjs`. Prefer `node <renderer>/node_modules/@remotion/cli/remotion-cli.js` when that file exists; otherwise use `npx remotion`. Flags: `render src/index.ts Reel <out> --props=<file> --public-dir=<dir> --codec=h264 --pixel-format=yuv420p --color-space=bt709 --audio-codec=aac --enforce-audio-track`. Set `cwd=renderer_dir`.
- Frame math must mirror TS: `secToFrame(sec) = Math.round(sec*30)`, which rounds half up. Use `math.floor(sec*30 + 0.5)`, not Python's `round()`. `sceneFrameRanges`: the first scene starts at 0, each start equals the previous end, the end is `secToFrame(end_sec)`, and the last scene ends at `planFrameCount = secToFrame(duration_sec)`.
- DEC-042 (accepted, option A): local renders **require a local background music track**. Do not mux silent AAC and do not skip the LUFS check. `validate_reel` already fails silence.
- Test conventions: see `tests/unit/test_quality_gate.py` (monkeypatching `src.rendering.quality_gate.resolve_executable` and `subprocess.run`) and `tests/unit/test_asset_providers.py` (`Config({...})` from `src.utils.config_loader`).

## Implementation: `src/rendering/renderer.py`

Public API:
```python
class RenderError(RuntimeError): ...              # optional attrs: stderr_tail: str | None
class QualityGateError(RenderError):              # attr: result: QualityGateResult
@dataclass(frozen=True)
class RenderResult:
    video_path: Path        # final MP4
    metadata_path: Path     # final sidecar JSON
    metadata: dict
    gate: QualityGateResult

def render_plan(plan: ContentPlan | dict, *, config: Config | None = None,
                asset_root: Path | None = None, output_root: Path | None = None,
                renderer_dir: Path | None = None, captions: list[dict] | None = None,
                render_timeout_s: float = 900, ffmpeg_timeout_s: float = 300) -> RenderResult
```
Keep the module-level constants `MASTER_TARGET_LUFS = -14.0`, `MASTER_TRUE_PEAK_DBTP = -1.0`, `MASTER_LRA = 11.0`, `AUDIO_BITRATE = "192k"` and `AUDIO_SAMPLE_RATE = 48000`. `renderer_dir` defaults to `Path(__file__).resolve().parents[2] / "renderer"`. `asset_root` and `output_root` default to the `src.utils.paths` helpers. Call `.expanduser().resolve()` on both, and run `output_root.mkdir(parents=True, exist_ok=True)`.

Steps:
1. **Validate**: run `ContentPlan.validate_with_asset_root(plan.model_dump() if model else plan, asset_root)`. Convert pydantic `ValidationError` into `RenderError`. Then apply these extra pre-flight checks, raising `RenderError` with no subprocess run and no files left behind:
   - `plan_id` must match `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`, because it becomes a filename.
   - `music_path` must not be None (DEC-042).
   - Every `scene.asset_path` must not be None.
   - Every referenced media file (scene assets, music, voiceover) must exist as a file. Resolve absolute paths directly; resolve relative paths against asset_root.
   
   In the props copy, rewrite absolute paths as `Path(p).resolve().relative_to(asset_root).as_posix()`.
2. **Staging names**: use `token = uuid4().hex`. In output_root, create `.tmp_<plan_id>_<token>.render.mp4`, `.tmp_<plan_id>_<token>.mastered.mp4`, `.tmp_<plan_id>_<token>.props.json` and `.tmp_<plan_id>_<token>.render.json`. Put all of the following inside `try:`. On any exception, run `finally`-style cleanup that unlinks every staging path with `missing_ok=True`, then re-raise. On success, remove only the leftover staging files.
3. **Write props JSON**: write `{"plan": <plan json-mode dump with rewritten paths>, **({"captions": captions} if captions else {})}` with `json.dumps(..., indent=2, sort_keys=True, ensure_ascii=False)` and UTF-8 encoding.
4. **Render**: if `renderer_dir/node_modules/@remotion/cli/remotion-cli.js` exists, use `[resolve_executable("node", config), cli_js]`. Otherwise use `[resolve_executable("npx", config), "remotion"]`. Append the flags listed above, with the staging `.render.mp4` as the output and `--public-dir=<asset_root>`. Call `subprocess.run(argv, cwd=renderer_dir, capture_output=True, text=True, timeout=render_timeout_s, check=False)`.
   - Raise `RenderError` with the last ~20 stderr lines when the exit code is non-zero, the staging file is missing or empty, or `TimeoutExpired`, `OSError` or `ExecutableNotFoundError` is raised (chain them with `from exc`).
   - Add a test seam: tests must be able to make the "remotion-cli.js exists" branch deterministic. Have tests pass a temporary `renderer_dir` that contains a fake `node_modules/@remotion/cli/remotion-cli.js` file, and set `tools.node_bin` to a fake executable script.
5. **Master audio (two-pass loudnorm, video copied losslessly)**, using `ffmpeg = resolve_executable("ffmpeg", config)`:
   - Pass 1: `[ffmpeg, "-hide_banner", "-nostats", "-i", staging, "-map", "0:a:0", "-af", f"loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json", "-f", "null", "-"]`. Parse the **last** `{...}` JSON object in stderr and take `input_i`, `input_tp`, `input_lra`, `input_thresh` and `target_offset`. If any is missing or non-finite (for example `-inf` from silence), raise `RenderError("audio track is silent or unmeasurable")`.
   - Pass 2: `[ffmpeg, "-hide_banner", "-nostats", "-y", "-i", staging, "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", f"loudnorm=I=…:TP=…:LRA=…:measured_I=…:measured_TP=…:measured_LRA=…:measured_thresh=…:offset=…:linear=true:print_format=summary", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", mastered]`.
   - On a non-zero exit, timeout or missing output, raise `RenderError`. Put the parsing in a pure helper, `parse_loudnorm_json(stderr) -> dict[str, float]`, and unit-test it.
6. **Gate**: `gate = validate_reel(mastered, plan.duration_sec, config=config)`. Import it as a module-level name so tests can monkeypatch `src.rendering.renderer.validate_reel`. If `not gate.passed`, raise `QualityGateError(f"quality gate failed: {'; '.join(gate.violations)}", result=gate)`.
7. **Deterministic sidecar** (`<plan_id>.render.json`): build it with `sort_keys=True, indent=2`, plus a trailing newline. It contains no wall-clock timestamps, no uuid tokens and no absolute or temporary paths. Contents:
   - `schema_version: 1`, `plan_id`, `seed`.
   - `plan_sha256`: the sha256 of the canonical props-plan JSON (`sort_keys=True, separators=(",", ":")`).
   - `fps: 30`, `width`, `height`, `duration_sec`, `total_frames`.
   - `scenes`: `[{scene_id, start_frame, end_frame, motion_preset, transition, color_grade, asset_path(relative)}]`, computed with the TS-mirroring frame math.
   - `audio_mastering`: `{target_lufs, true_peak_dbtp, lra, codec: "aac", bitrate: "192k", sample_rate: 48000, video: "copy"}`.
   - `quality_gate`: `gate.metrics`.
   - `video_file: "<plan_id>.mp4"`.
   
   Expose the timeline part as a pure function, `build_render_metadata(plan, gate_metrics) -> dict`, so determinism can be asserted directly as well.
8. **Atomic promotion**: write the sidecar to its staging path, then `os.replace(mastered, output_root/f"{plan_id}.mp4")`, then `os.replace(sidecar_tmp, output_root/f"{plan_id}.render.json")`. If the second replace fails, unlink the promoted MP4 and raise `RenderError`. Both staging files live in output_root, so `os.replace` stays on the same filesystem and is atomic. An existing final file with the same plan_id is overwritten, so re-renders are idempotent. Log with `src.utils.logger.get_logger(__name__)`, at INFO on success and ERROR on failure.

Do not touch `video_generator.py`, the orchestrator, CLI/main.py, the DB, Alembic or any `renderer/` TS sources (all out of scope).

## Tests: `tests/unit/test_renderer_adapter.py`
These tests use no real node or ffmpeg and no network.
- Fixtures:
  - `tmp_path/assets` holds small dummy files: `a.jpg`, `b.jpg`, `music.m4a`.
  - `tmp_path/out` is the output root.
  - `tmp_path/renderer` holds `node_modules/@remotion/cli/remotion-cli.js` (any content).
  - Fake executables (`chmod 0o755`) with a shebang of `#!{sys.executable}`:
    - **fake node**: appends `sys.argv` as a JSON line to a log file named by an env var or a fixed path in tmp. It finds the output path (the first arg ending in `.mp4`) and writes bytes to it. It copies the `--props=` file contents to the log. Its exit code is controlled by an env var or flag file, for the failure test, which also writes a partial MP4 before exiting 1 with stderr "boom".
    - **fake ffmpeg**: logs argv. If `-f null` is in argv, it prints a realistic loudnorm JSON block to stderr (input_i "-20.10", input_tp "-3.50", input_lra "5.00", input_thresh "-30.40", target_offset "0.20"). Otherwise it copies the input to the last argv path.
  - `Config({"tools": {"node_bin": fake_node, "ffmpeg_bin": fake_ffmpeg}, "paths": {"asset_root": ..., "output_root": ...}})`. Use `monkeypatch.setenv` for log paths.
  - Monkeypatch `src.rendering.renderer.validate_reel` to return `QualityGateResult(True, [], {...fixed metrics...})`, or a failing result.
  - A valid 2-scene, 12 s plan dict with `music_path="music.m4a"`.
- Cases:
  - (a) Happy path: the props file had `plan` equal to the validated dump. The node argv matches the expected list. Neither argv is a string and `shell` is unused (also patch `subprocess.run` with a wrapper that asserts `kwargs.get("shell") in (None, False)` and that `isinstance(args[0], list)`). The ffmpeg pass 1 contains `loudnorm=I=-14` and `TP=-1.0`. Pass 2 contains `-c:v copy`, `measured_I=-20.10`, `-c:a aac` and `-b:a 192k`. The final MP4 and sidecar exist, and no `.tmp_*` remain.
  - (b) Determinism: render the same plan twice (into the same or a fresh out dir). The sidecar bytes are identical. `scenes` frame ranges are as expected, for example 0..180 and 180..360 for a 6 s + 6 s plan.
  - (c) Gate rejection, "resolution 720x1280 != required 1080x1920": raises `QualityGateError` and `exc.result.passed is False`. No `.tmp_*`, no `<plan_id>.mp4`, no sidecar.
  - (d) Gate rejection on LUFS: same assertions as (c).
  - (e) The renderer exits 1 after writing a partial file: raises `RenderError` (not `QualityGateError`) with "boom" in the message, no `.tmp_*` and no final MP4. Also assert that ffmpeg was never called.
  - (f) `music_path=None` raises `RenderError` with no subprocess calls.
  - (g) `parse_loudnorm_json` handles realistic stderr containing earlier noise, and raises on a missing block or `-inf`.
  - (h) An invalid plan_id (for example containing `/`) is rejected. The test must use a plan that otherwise validates.

## Knowledge update
Append a short "Python renderer adapter (BOT-024)" subsection to `.projectos/management/Knowledge/Runbooks/local-render.md`. Cover:
- the `render_plan` entry point;
- the staging `.tmp_*` naming in OUTPUT_ROOT;
- the outputs `<plan_id>.mp4` and `<plan_id>.render.json`;
- that music is required (DEC-042);
- the two-pass loudnorm to -14 LUFS / -1 dBTP, AAC 192k, with video copied.

Keep it to 10 lines or fewer.

## Conventions
Follow the style in `quality_gate.py`: `from __future__ import annotations`, type hints, module docstring referencing BOT-024, `logger = get_logger(__name__)`. Add no new dependencies.

## Verification evidence to report
In the result's `verification` field, report the command output of `python -m pytest -q tests/unit/test_renderer_adapter.py` and of `python -m pytest -q`. Also report a grep showing no `shell=True` in `src/rendering/renderer.py`.

## Human follow-ups (not Developer criteria)
- A real end-to-end render on a Mac with node, Remotion's browser and ffmpeg installed, using real music, to confirm the mastered output passes `validate_reel`. This belongs to BOT-029.
