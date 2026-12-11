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
