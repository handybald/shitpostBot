---
type: knowledge
topic: local-render
project: shitpost-bot
---

# Local render setup (Apple Silicon / DEC-037)

Local generation and rendering run on Apple-Silicon Macs using external CLI tools resolved through `src/utils/executables.py` and configurable paths from `src/utils/paths.py`.

## Prerequisites

Install the required binaries on each Mac that uses them:

- **FFmpeg & FFprobe** (rendering and media inspection):
  ```bash
  brew install ffmpeg
  ```
- **Node.js LTS (`node` and `npx`)** (Remotion rendering):
  ```bash
  brew install node@22
  ```
  If Homebrew installs `node@22` as keg-only, add its `bin` directory to `PATH` or set `NODE_BIN` and `NPX_BIN`.
- **mflux** (on the machine that generates local images):
  ```bash
  uv tool install mflux
  # or: pip install mflux
  ```

### Verify installed binaries

```bash
ffmpeg -version
ffprobe -version
node --version
npx --version
```

You can also verify what the bot resolves at runtime:

```bash
.venv/bin/python -c "from src.utils.executables import resolve_executable as r; print(r('ffmpeg'), r('ffprobe'))"
```

## Configuration (`tools.*` and `paths.*`)

`config/config.yaml` exposes tool overrides and path settings, all configurable via environment variables:

| Config key | Env var | Default | Purpose |
|---|---|---|---|
| `tools.ffmpeg_bin` | `FFMPEG_BIN` | `""` (PATH lookup) | Path or command name for `ffmpeg` |
| `tools.ffprobe_bin` | `FFPROBE_BIN` | `""` (PATH lookup) | Path or command name for `ffprobe` |
| `tools.node_bin` | `NODE_BIN` | `""` (PATH lookup) | Path or command name for `node` |
| `tools.npx_bin` | `NPX_BIN` | `""` (PATH lookup) | Path or command name for `npx` |
| `tools.mflux_bin` | `MFLUX_BIN` | `""` (PATH lookup) | Path or command name for `mflux` |
| `paths.asset_root` | `ASSET_ROOT` | `data/raw` | Shared or synced input asset root |
| `paths.output_root` | `OUTPUT_ROOT` | `data/output` | Local rendered output directory |

When a binary is not on `PATH` (for example in a launchd job or minimal shell environment), set the matching environment variable or `tools.*` key to the full path (for example `/opt/homebrew/bin/ffmpeg`). Paths starting with `~` are expanded automatically.

For mflux, set `MFLUX_BIN` to the full path of `mflux-generate` (for example `$HOME/.local/bin/mflux-generate`); the package ships no `mflux` binary. Download the FLUX.1-schnell weights in advance with one direct warm-up `mflux-generate` run, because the provider forces `HF_HUB_OFFLINE=1` during rendering.

## Two-Mac workflow (DEC-037)

Per [DEC-037](../../Decisions/DEC-037-how-should-the-two-mac-setup-images-generated-on-t.md), providers run locally on the machine that invokes them, and assets move between machines through a shared or synced `ASSET_ROOT`:

- **MacBook Air** generates images locally and writes assets into the synced `ASSET_ROOT`.
- **Mac mini** reads input assets from the same synced `ASSET_ROOT` and renders reels locally.
- Point `ASSET_ROOT` on both machines to the same synced or shared folder (for example iCloud Drive, Syncthing, or a mounted SMB share).
- Expected directory layout under `ASSET_ROOT`:
  - `<ASSET_ROOT>/videos/`
  - `<ASSET_ROOT>/music/`
- Set `OUTPUT_ROOT` independently per machine (default `data/output`) so local renders do not conflict across hosts.
- Syncing is handled manually or by the chosen sync tool; remote SSH invocation and SSH asset transfer are not used.

## Troubleshooting `ExecutableNotFoundError`

If a required binary is missing or a configured override points to a non-existent or non-executable file, the resolver raises `ExecutableNotFoundError` with the config key, environment variable name, and install command, for example:

```text
ffmpeg executable not found. Set tools.ffmpeg_bin in config/config.yaml (or env FFMPEG_BIN) to its path, or install it: brew install ffmpeg
```

To fix it:

1. Install the tool using the hint in the error message, or confirm its location with `which <tool>` / `ls -l /opt/homebrew/bin/<tool>`.
2. If the binary is installed outside `PATH`, export the named env var (for example `FFMPEG_BIN=/opt/homebrew/bin/ffmpeg`) or set the `tools.*` key in `config/config.yaml`.
3. Note that an invalid configured override raises `ExecutableNotFoundError` immediately and does not silently fall back to `PATH`; clear the override (`""`) to restore `PATH` lookup.

## Renderer commands (`renderer/`, BOT-022)

Install dependencies, typecheck, run unit tests, and run the end-to-end smoke render:

```bash
npm --prefix renderer ci --ignore-scripts
npm --prefix renderer run typecheck
npm --prefix renderer test
npm --prefix renderer run render:smoke
```

> **Note on `tsc` from repository root:** `npm --prefix renderer run typecheck` runs `tsc --noEmit` inside `renderer/`. If invoking `tsc` via `npm --prefix renderer exec` from the repository root, pass the project file explicitly: `npm --prefix renderer exec tsc -- -p renderer/tsconfig.json --noEmit`.

> **First-run network requirement:** The first `render:smoke` (or `npx --prefix renderer remotion browser ensure`) downloads Remotion's headless Chrome browser once, so it needs network access on that initial run. Subsequent renders run offline against local files only.

### Regenerating smoke fixtures (`renderer/fixtures/assets/`)

Checked-in fixtures must stay under 200 KB total. Regenerate `still.jpg` and `clip.mp4` with system `ffmpeg` (`brew install ffmpeg`, which includes the `testsrc2` filter), and `voice.m4a` with either system `ffmpeg` or Remotion's bundled FFmpeg (`npx --prefix renderer remotion ffmpeg`, which includes `sine` and `libx264` but omits `testsrc2`):

```bash
ffmpeg -y -f lavfi -i testsrc2=s=540x960:r=1:d=1 -frames:v 1 -q:v 8 renderer/fixtures/assets/still.jpg
ffmpeg -y -f lavfi -i testsrc2=s=270x480:r=30:d=4 -c:v libx264 -pix_fmt yuv420p -b:v 60k -r 30 -an -movflags +faststart renderer/fixtures/assets/clip.mp4
npx --prefix renderer remotion ffmpeg -y -f lavfi -i sine=frequency=440:duration=2 -c:a aac -b:a 32k renderer/fixtures/assets/voice.m4a
```

To normalize an existing `clip.mp4` using only Remotion's bundled FFmpeg (no system `ffmpeg` required):

```bash
npx --prefix renderer remotion ffmpeg -y -i renderer/fixtures/assets/clip.mp4 -c:v libx264 -pix_fmt yuv420p -b:v 60k -r 30 -an -movflags +faststart renderer/fixtures/assets/clip.tmp.mp4 && mv renderer/fixtures/assets/clip.tmp.mp4 renderer/fixtures/assets/clip.mp4
```

### Known limitation

Video assets shorter than their scene are not looped. Callers must supply clips at least as long as the scene. Asset-length probing belongs to the orchestration tasks (T10/T12).

## Python renderer adapter (BOT-024)

- Entry point: `src.rendering.render_plan(plan, ...)` (re-exported with `RenderResult`, `RenderError`, and `QualityGateError` from `src.rendering`).
- A local background music track (`plan.music_path`) is required on every local render (DEC-042); missing music fails pre-flight before any subprocess runs.
- Staging files live inside `OUTPUT_ROOT` as `.tmp_<plan_id>_<token>.*` so atomic promotion stays on one filesystem, and are unlinked on any error.
- Post-render FFmpeg mastering copies video losslessly (`-c:v copy`) and runs two-pass EBU R128 `loudnorm` to `-14.0 LUFS` / `-1.0 dBTP` (AAC 192k, 48 kHz).
- Outputs promote atomically via `os.replace` to `<OUTPUT_ROOT>/<plan_id>.mp4` and deterministic `<OUTPUT_ROOT>/<plan_id>.render.json` only after `validate_reel` passes.

## `--render-local` (BOT-028)

Isolated CLI mode (`src/rendering/local_runner.py`) that renders hard-quality-gated MP4 reels locally without touching SQLite, Telegram, S3, Instagram, or APScheduler (DEC-044).

### Command forms

```bash
# Render existing plan JSON files (supports globs and custom manifest path)
python main.py --render-local --plans plans/*.json [--manifest PATH] [--asset-provider NAME] [--regenerate-assets]

# Generate N plans with Gemini and render them locally
python main.py --render-local --count N [--theme THEME] [--language en|tr] [--manifest PATH] [--asset-provider NAME] [--regenerate-assets]
```

- `--count` mode calls `GeminiContentGenerator` and therefore requires `GEMINI_API_KEY`; asset generation and rendering stay local, and each generated plan is saved to `<OUTPUT_ROOT>/plans/<plan_id>.json` so failed batches can be resumed with `--plans`.
- `--plans` mode runs completely offline against local files and providers.

### Music requirement (DEC-042)

- Every rendered plan requires a local background music track so outputs strictly pass `-14.0 LUFS +/-1.5` and true peak `<= -1.0 dBTP`.
- If `plan.music_path` is `null`, the runner picks a track deterministically (`plan.seed % len(tracks)`) from `<ASSET_ROOT>/music/` (`.mp3`, `.m4a`, `.aac`, `.wav`, `.ogg`, sorted by filename). If no tracks exist, that plan fails without invoking the renderer.

### Resumable batch manifest

- Default path: `<OUTPUT_ROOT>/render-local-manifest.json` (override with `--manifest`).
- Schema (`schema_version: 1`): `{"schema_version": 1, "plans": {"<plan_id>": {"status": "succeeded|failed", "plan_path": ..., "plan_sha256": ..., "output_path": ..., "metadata_path": ..., "error": ..., "attempts": N}}}`.
- Written atomically after every plan. A plan is skipped on re-run only when `status == "succeeded"`, `plan_sha256` matches the current plan JSON, and `output_path` exists as a file; otherwise it is re-rendered and `attempts` is incremented. A corrupt manifest fails immediately without being overwritten.

### Generated asset reuse (mflux)

- Generated mflux images are reused automatically when `prompt`, `negative_prompt`, `seed`, `width`, `height`, `model`, `steps`, `quantize`, `plan_id`, and `scene_id` are unchanged and the PNG and sidecar are valid.
- Pass `--regenerate-assets` to force regeneration of mflux assets in place and re-render plans even if the manifest already marks them `succeeded`.
- Pre-existing `*_1.png` duplicates from earlier runs are not removed automatically and can be deleted by hand.

### Exit codes

- `0`: all plans succeeded or were skipped.
- `1`: one or more plans failed (asset error, missing music, render error, T9 quality-gate failure, or plan generation failure); failed plans never report an `.mp4` path.
- `2`: CLI usage error or pre-flight input error (invalid/unreadable plan JSON, duplicate `plan_id`, unknown `--asset-provider`, invalid `--theme`, or corrupt manifest).

## Single-shot Kling and edit captions (BOT-034)

Use a 10 s plan with one scene, `caption_style: "edit"`, a `hook`, and `punchline_words` containing 1–6 individual words. Set `motion_preset: "static"`, `transition: "cut"`, and `on_screen_text: null`. `generate_single_shot_plan()` creates this form with a continuous-shot camera prompt and no model-generated text. Impact is supplied by macOS, not bundled; other systems use the CSS fallback stack and need visual verification.

For an existing clip under `ASSET_ROOT`, use `asset_source: "local"` and its relative `asset_path`; run `python main.py --render-local --plans plans/single.json` without paid opt-in. Single local/ai_video clips with embedded audio may set `music_path: null` (DEC-130); no music is automatically attached. Missing embedded audio fails preflight. Audio is mastered to -14 LUFS / -1.5 dBTP and must pass the strict quality gate. Music may be attached at publish time (BOT-033).

For generation, install the declared `fal-client` dependency, configure `FAL_KEY` in the environment or local `.env`, use `asset_source: "ai_video"`, and explicitly pass `--allow-paid-video` (or `AI_VIDEO_ALLOW_PAID=true`). `FAL_KEY` is never stored in Config or cache metadata. Configuration under `assets.ai_video`:

| Key | Environment override | Default |
|---|---|---|
| endpoint | AI_VIDEO_ENDPOINT | kling/v4.5-preview/text-to-video |
| resolution | AI_VIDEO_RESOLUTION | 1080p (480p for drafts) |
| aspect_ratio | AI_VIDEO_ASPECT_RATIO | 9:16 |
| output_subdir | AI_VIDEO_OUTPUT_SUBDIR | ai_video |
| allow_paid | AI_VIDEO_ALLOW_PAID | false |
| max_cost_usd | AI_VIDEO_MAX_COST_USD | 2.00 |
| timeout_sec | AI_VIDEO_TIMEOUT_SEC | 600 |
| download_timeout_sec | AI_VIDEO_DOWNLOAD_TIMEOUT_SEC | 120 |

Prices are centralized in the provider: 1080p $0.197/s, 480p $0.049/s. A 10 s clip estimates $1.97 or $0.49 before the call. A custom endpoint requires an explicit matching price table in provider construction. Cache keys cover endpoint, prompt, duration, resolution and seed; validated cached clips incur no new charge. `--regenerate-assets` intentionally bypasses the cache and requires paid authorization again. API timeout does not guarantee remote cancellation; confirm provider status before retrying.

The approved host clip `data/bench/fal/out/t2v.mp4` is untracked and absent from isolated worktrees. On the host, copy it into the asset root, use a local single-shot plan, and visually confirm the hook avoids the subject’s head. Before the first authorized live call, cross-check the preview endpoint payload against the owner's manual script.
