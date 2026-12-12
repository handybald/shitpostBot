# Plan — BOT-029

## Instructions for the developer (manager)

<!-- RUN-0089 · plan · manager · 2026-12-12T20:11:00+00:00 -->

## Nature of this task
This task changes no code. Its evidence has to come from real Apple-Silicon binaries, real model weights, and a human reviewing the output. A Developer agent cannot produce criterion 4 (human sign-off) under any option. It can produce criteria 1–3 only if it is explicitly allowed to install host tools and download weights (see decision request).

Host state I checked (read-only, 2026-12-12, this Mac, arm64):
- `which ffmpeg ffprobe mflux` found none of them. `node` and `npx` are at /opt/homebrew/bin.
- The worktree has no `.venv/`. `data/` does not exist, so `ASSET_ROOT` has no `music/` tracks yet.
- `config/config.yaml:45-52` already uses the DEC-043 defaults (model `schnell`, quantize 4, steps 4, output_subdir `mflux`). `src/assets/mflux_provider.py` and the `mflux` provider in `src/assets/registry.py` exist (BOT-021 has landed).
- The only plan JSON in the repo is `renderer/fixtures/plan.json`, which uses `local` assets and is 10 s with 3 scenes.

## Acceptance criteria
1. At least one real 9:16 mflux PNG (1080x1920, schnell / q4 / 4 steps per DEC-043) and its sidecar JSON exist under `<ASSET_ROOT>/mflux/`, generated on Apple Silicon. The result records the absolute paths, image dimensions, sidecar contents and the mflux version.
2. Five MP4s with distinct `plan_id`s, produced by `python main.py --render-local --plans ...` (exit code 0). Each passes ffprobe: 1080x1920, `r_frame_rate=30/1`, video `h264`, audio `aac`, duration 10.0–15.0 s, and 2–4 scenes in the source plan / `.render.json`.
3. For each of the 5 outputs, `ffmpeg -nostats -i OUT.mp4 -af ebur128=peak=true -f null -` reports integrated loudness I between −15.5 and −12.5 LUFS and true peak ≤ −1.0 dBTP.
4. The human owner records explicit visual and audio sign-off on the reviewed sample(s). A human must do this; it enables closing GitHub Issue #1.

## Procedure (follows Knowledge/Runbooks/local-render.md)
Run everything from the repository root. Keep all generated files outside the repository, or under the gitignored `data/output` and `data/raw`. Do not commit anything. Do not edit source files.

0. Prerequisites:
   - `brew install ffmpeg`
   - `uv tool install mflux`
   - `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (Python version per DEC-034)
   - `npm --prefix renderer ci --ignore-scripts`
   - `npx --prefix renderer remotion browser ensure` (needs network once)
   - Record the output of `ffmpeg -version | head -1`, `ffprobe -version | head -1`, `node --version`, `mflux-generate --help | head -1` (or the mflux version), and `.venv/bin/python -c "from src.utils.executables import resolve_executable as r; print(r('ffmpeg'), r('ffprobe'), r('mflux'))"`.
1. Asset root: `export ASSET_ROOT=<synced folder or abs path>/` and `export OUTPUT_ROOT=<abs path>/` (DEC-037). Put at least one licensed music track (`.mp3`/`.m4a`/`.wav`) into `$ASSET_ROOT/music/`. The music track is required by DEC-042.
2. Write 5 plan JSONs outside the repo, e.g. `$OUTPUT_ROOT/plans/bot029-0{1..5}.json`, using the `renderer/fixtures/plan.json` schema (validated by `src/content_plan/models.py`). Each plan needs:
   - a distinct `plan_id` and `seed`
   - `duration_sec` between 10.0 and 15.0
   - 2–4 contiguous scenes whose durations sum to the plan duration within 1/30 s
   - `music_path: null`
   - at least one scene in the batch with `asset_source: "mflux"` and a 9:16 `visual_prompt`, which satisfies criterion 1
   - remaining scenes may use `local` assets that exist under `$ASSET_ROOT`

   Alternatively, use `--count 5` if `GEMINI_API_KEY` is available in the environment (never print it).
3. Render: `.venv/bin/python main.py --render-local --plans "$OUTPUT_ROOT/plans/bot029-*.json"`. Record the exit code and the contents of `$OUTPUT_ROOT/render-local-manifest.json`. If a plan fails, record its error. Re-running is resumable.
4. For each `$OUTPUT_ROOT/<plan_id>.mp4`, run:
   - `ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate:format=duration -of json OUT.mp4`
   - `ffmpeg -nostats -i OUT.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -15`

   Record each value against the thresholds in criteria 2–3, with a pass/fail per file.
5. List the image paths under `$ASSET_ROOT/mflux/` along with each sidecar JSON's contents.
6. Give the 5 MP4 paths to the owner. The owner watches and listens to them and states sign-off (or rejects) for visual quality and audio quality separately.

## Reporting
Put every command, its output excerpt, and a pass/fail into the result's `verification` items, one per criterion and one per output file for criteria 2–3. If a quality gate fails, report it as a finding with the exact numbers. Do not change code or re-tune mastering in this task. Do not write logs or outputs into tracked repository paths. Do not edit `Tasks/` or `Decisions/`. Update Knowledge/Runbooks/local-render.md only if a runbook step turned out to be wrong, and keep that edit minimal.

## Human follow-ups (cannot be done by an agent)
- Owner's visual and audio sign-off (criterion 4).
- Closing GitHub Issue #1 after sign-off.
- Supplying a licensed music track for `$ASSET_ROOT/music/` and, for the two-Mac setup, choosing the synced `ASSET_ROOT`.

## Instructions for the developer (manager)

<!-- RUN-0089 · plan · manager · 2026-12-12T20:12:46+00:00 -->

# BOT-029 — Developer instructions (DEC-108 option B: you run the real-device steps on this Mac)

This task changes NO source code. You install host tools, generate images, render videos, measure them, and report all evidence in the structured result. Do not commit or push anything. Do not edit `src/`, `config/`, `renderer/src`, `tests/`, `Tasks/` or `Decisions/`.

## Acceptance criteria
1. At least one real portrait mflux PNG and its sidecar JSON exist under `$ASSET_ROOT/mflux/`. They were produced on this Apple-Silicon Mac by `MFluxImageProvider` during `--render-local`, using DEC-043 defaults (model `schnell`, quantize 4, steps 4, requested size 1080x1920). The result records the absolute paths, the actual PNG dimensions (mflux may round to multiples of 16; record whatever you get), the full sidecar JSON, and the mflux version.
2. `.venv/bin/python main.py --render-local --plans "$OUTPUT_ROOT/plans/bot029-*.json"` exits with code 0 and produces 5 MP4s with distinct `plan_id`s. Each MP4 passes ffprobe: width 1080, height 1920, video `r_frame_rate` `30/1`, video codec `h264`, audio codec `aac`, format duration 10.0–15.0 s. Each source plan (and its `.render.json`) has 2–4 scenes.
3. For each of the 5 MP4s, `ffmpeg -nostats -i OUT.mp4 -af ebur128=peak=true -f null -` reports integrated loudness `I` between −15.5 and −12.5 LUFS and true peak ≤ −1.0 dBTP.
4. (Human, not you.) You list the 5 MP4 absolute paths so the owner can review them. Report criterion 4 as `passed: false` with evidence "awaiting owner visual/audio sign-off".

## Host facts (checked read-only)
- arm64 Mac. `/opt/homebrew/bin/{brew,uv,python3.12,node,npx}` exist. `ffmpeg`, `ffprobe` and `mflux` are NOT installed. There is no `.venv/`. `data/` does not exist (it is gitignored, as is `.venv/`).
- `config/config.yaml:45-52` already uses the DEC-043 defaults.
- `src/assets/mflux_provider.py` calls the executable resolved for key `mflux` (`src/utils/executables.py:44`, env `MFLUX_BIN`) as `<bin> --model schnell --prompt … --quantize 4 --steps 4 --seed N --width 1080 --height 1920 --output …`. It runs the child with `HF_HUB_OFFLINE=1`/`TRANSFORMERS_OFFLINE=1`, so **weights must already be in the HF cache before the render**.
- The mflux package installs `mflux-generate`, not a binary called `mflux`. You must therefore `export MFLUX_BIN="$(command -v mflux-generate)"` (or its absolute path under `~/.local/bin`).
- `--render-local` needs a music track in `$ASSET_ROOT/music/` (DEC-042). Without one, the plan fails before rendering. If `plan.music_path` is null, the track is picked as `seed % len(tracks)`.

## Procedure (run from the repository root)
0. Prerequisites. Record each command's version output in the result.
   - `brew install ffmpeg`
   - `uv tool install mflux`. Then `export MFLUX_BIN="$(command -v mflux-generate || echo $HOME/.local/bin/mflux-generate)"`.
   - `/opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt` (Python 3.12 per DEC-034)
   - `npm --prefix renderer ci --ignore-scripts`, then `npx --prefix renderer remotion browser ensure` (one-time network download)
   - Record: `ffmpeg -version | head -1`, `ffprobe -version | head -1`, `node --version`, `uv tool list | grep mflux`, and `.venv/bin/python -c "from src.utils.executables import resolve_executable as r; print(r('ffmpeg'), r('ffprobe'), r('mflux'))"` (with MFLUX_BIN exported).
1. Paths. Keep everything outside tracked repo paths:
   `export ASSET_ROOT="$HOME/shitpostbot-bot029/assets" OUTPUT_ROOT="$HOME/shitpostbot-bot029/output"` and `mkdir -p "$ASSET_ROOT/music" "$OUTPUT_ROOT/plans"`.
2. Weights warm-up (network). Run mflux once directly so FLUX.1-schnell lands in the HF cache:
   `"$MFLUX_BIN" --model schnell --quantize 4 --steps 4 --seed 1 --width 1080 --height 1920 --prompt "warm-up portrait test" --output "$HOME/shitpostbot-bot029/warmup.png"`.
   Record the exit code, the wall time and the PNG dimensions (`sips -g pixelWidth -g pixelHeight`). If the download fails (gated or auth error, disk space, or Metal/MLX unavailable in the sandbox), STOP. Report `blocked` with the exact error. Do not try workarounds that involve credentials.
3. Music. If the owner has already put a track in `$ASSET_ROOT/music/`, use it. Otherwise, generate a license-free synthetic bed so the gates can be measured, e.g.
   `ffmpeg -y -f lavfi -i "aevalsrc=0.25*sin(2*PI*220*t)+0.2*sin(2*PI*277.18*t)+0.2*sin(2*PI*329.63*t):s=48000:d=20" -af "volume=0.6,afade=t=in:d=1,afade=t=out:st=19:d=1" -c:a aac -b:a 192k "$ASSET_ROOT/music/bot029-synthetic.m4a"`.
   If you do this, add a `medium` finding: "audio sign-off used a synthetic placeholder track; owner should re-check with real licensed music".
4. Plans. Write 5 plan JSONs at `$OUTPUT_ROOT/plans/bot029-01.json` … `bot029-05.json` using the schema of `renderer/fixtures/plan.json` (validated by `src/content_plan/models.py`). For each plan:
   - Use a distinct `plan_id` (`bot029-01` …) and a distinct `seed`. Set `fps` 30, `width` 1080, `height` 1920, and `language` `en`.
   - Set `duration_sec` in [10.0, 15.0]. Vary it across plans (e.g. 10, 11.5, 12, 13.5, 15). Use 2–4 contiguous scenes, at least one plan with 2 and one with 4, whose `start_sec`/`end_sec`/`duration_sec` sum exactly to the plan duration.
   - Every scene uses `asset_source: "mflux"`, `asset_path: null`, and a distinct, concrete portrait `visual_prompt` that suits the shitpost/meme style. Vary `motion_preset`/`transition`/`color_grade` using only the values that appear in the fixture or that the model allows. Use short `on_screen_text` on some scenes.
   - Set `music_path: null`, `voiceover_text: null` and `voiceover_audio_path: null`. Fill in `hook`, `caption` and `accessibility_description`.
   - Validate each plan before rendering: `.venv/bin/python -c "import json,sys; from src.content_plan.models import *; ..."`. Use whatever plan model class the module exports. Check the module for its name; do not modify it.
5. Render: `.venv/bin/python main.py --render-local --plans "$OUTPUT_ROOT/plans/bot029-*.json"` (with ASSET_ROOT, OUTPUT_ROOT and MFLUX_BIN exported). Record the exit code and the full `$OUTPUT_ROOT/render-local-manifest.json`. If a plan fails, record its `error` verbatim. You may re-run, since the runner resumes. Only change the plan JSONs or the environment, never the code. If a failure needs a code change, stop and report it as a finding.
6. Measure every `$OUTPUT_ROOT/bot029-0N.mp4`:
   - `ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate:format=duration -of json OUT.mp4`
   - `ffmpeg -nostats -i OUT.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -15` (take `I:` and the true `Peak:` from the Summary)
   - Scene count from `$OUTPUT_ROOT/bot029-0N.render.json` (or the plan).
7. Images: `ls -l "$ASSET_ROOT/mflux/"`. Then for at least one image, record the full sidecar JSON and its PNG dimensions. Report the total image count.
8. Hand-off: list the 5 MP4 absolute paths, plus `open "$OUTPUT_ROOT"`, for the owner.

## Reporting (structured result only; write no files in the repo)
- `verification` items:
  - one for prerequisites/versions
  - one for criterion 1
  - one per MP4 for criterion 2 (all values next to thresholds, pass/fail)
  - one per MP4 for criterion 3 (I and true peak, pass/fail)
  - one for the render exit code and manifest
  - criterion 4 as pending human
- Any gate failure becomes a finding with the exact numbers. Do not re-tune mastering or change code.
- `modified_files` should be empty. Edit `.projectos/management/Knowledge/Runbooks/local-render.md` only to fix a step that turned out to be wrong, and keep the edit minimal. Likely fix: document that `MFLUX_BIN` must point at `mflux-generate`, and that the weights must be pre-downloaded because the provider forces HF offline mode. That edit is allowed and is the only one.
- Do not print secrets. No GEMINI key is needed (`--plans` mode is offline).

## Human follow-ups
- Owner watches and listens to the 5 MP4s and records visual and audio sign-off (or rejection) separately (criterion 4).
- Close GitHub Issue #1 after sign-off.
- Provide a real licensed music track if the synthetic placeholder was used, and choose the synced ASSET_ROOT for the two-Mac setup (DEC-037).
