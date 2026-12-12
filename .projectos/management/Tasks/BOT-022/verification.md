---
task: BOT-022
run: RUN-0071
generated_at: 2026-12-10T22:26:37+00:00
---

# Verification Evidence — BOT-022

**Status:** Deterministic verification recorded below

## Acceptance criteria

- git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored)
- npm --prefix renderer exec tsc -- --noEmit exits 0
- npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests
- npm --prefix renderer run render:smoke renders checked-in fixtures (<200 KB) and ffprobe asserts width=1080, height=1920, r_frame_rate=30/1, codec_name=h264, and duration within ±1/30 s of the fixture plan
- git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `(incomplete: renderer/: proposed checks rejected (    For further information visit https://errors.pydantic.dev/2.14/v/value_error))` | None | 2026-12-06T00:28:26+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-07T22:54:44+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-07T22:55:02+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-07T22:55:02+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-07T22:55:02+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-07T22:55:07+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-07T22:55:07+00:00 |
| verification | `(renderer: dependency manifest review)` | None | 2026-12-07T22:55:07+00:00 |
| verification | `npm install --package-lock-only --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-07T22:55:12+00:00 |
| verification | `npm ci --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-07T22:55:15+00:00 |
| verification | `npm run typecheck` | 0 | 2026-12-07T22:55:16+00:00 |
| verification | `npm test` | 0 | 2026-12-07T22:55:17+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-09T22:07:28+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-09T22:07:29+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-09T22:07:29+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-09T22:07:29+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-09T22:07:34+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-09T22:07:34+00:00 |
| verification | `(renderer: dependency manifest review)` | None | 2026-12-09T22:07:34+00:00 |
| verification | `npm ci --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-09T22:07:41+00:00 |
| verification | `npm run typecheck` | 0 | 2026-12-09T22:07:43+00:00 |
| verification | `npm test` | 0 | 2026-12-09T22:07:44+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-09T22:13:44+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-09T22:13:45+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-09T22:13:45+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-09T22:13:45+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-09T22:13:49+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-09T22:13:49+00:00 |
| verification | `(renderer: dependency manifest review)` | None | 2026-12-09T22:13:49+00:00 |
| verification | `npm ci --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-09T22:13:53+00:00 |
| verification | `npm run typecheck` | 0 | 2026-12-09T22:13:54+00:00 |
| verification | `npm test` | 0 | 2026-12-09T22:13:55+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-09T22:20:20+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-09T22:20:20+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-09T22:20:20+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-09T22:20:20+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-09T22:20:24+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-09T22:20:24+00:00 |
| verification | `(renderer: dependency manifest review)` | None | 2026-12-09T22:20:24+00:00 |
| verification | `npm ci --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-09T22:20:28+00:00 |
| verification | `node node_modules/.bin/remotion browser ensure` | 0 | 2026-12-09T22:20:36+00:00 |
| verification | `npm run typecheck` | 0 | 2026-12-09T22:20:38+00:00 |
| verification | `npm test` | 0 | 2026-12-09T22:20:39+00:00 |
| verification | `npm run render:smoke` | 1 | 2026-12-09T22:20:52+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-09T22:24:24+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-09T22:24:24+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-09T22:24:25+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-09T22:24:25+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-09T22:24:27+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-09T22:24:27+00:00 |
| verification | `(renderer: dependency manifest review)` | None | 2026-12-09T22:24:27+00:00 |
| verification | `npm ci --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-09T22:24:31+00:00 |
| verification | `node node_modules/.bin/remotion browser ensure` | 0 | 2026-12-09T22:24:36+00:00 |
| verification | `npm run typecheck` | 0 | 2026-12-09T22:24:37+00:00 |
| verification | `npm test` | 0 | 2026-12-09T22:24:37+00:00 |
| verification | `npm run render:smoke` | 1 | 2026-12-09T22:25:07+00:00 |
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-09T22:28:05+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-09T22:28:06+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-09T22:28:06+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-09T22:28:06+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-09T22:28:11+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-09T22:28:12+00:00 |
| verification | `(renderer: dependency manifest review)` | None | 2026-12-09T22:28:12+00:00 |
| verification | `npm ci --ignore-scripts --no-audit --no-fund` | 0 | 2026-12-09T22:28:13+00:00 |
| verification | `node node_modules/.bin/remotion browser ensure` | 0 | 2026-12-09T22:28:18+00:00 |
| verification | `npm run typecheck` | 0 | 2026-12-09T22:28:19+00:00 |
| verification | `npm test` | 0 | 2026-12-09T22:28:19+00:00 |
| verification | `npm run render:smoke` | 0 | 2026-12-09T22:28:33+00:00 |

## Agent-reported checks

- [x] npm --prefix renderer run typecheck exits 0 (DEC-101) — `npm --prefix renderer run typecheck` (`tsc --noEmit`) exited 0; standalone strict check of `renderer/remotion.config.ts` also exited 0. _(reported by implementation, not independently verified)_
- [x] npm --prefix renderer test passes deterministic timeline-math, motion-preset, and caption unit tests — `npm --prefix renderer test` exited 0: tests 21, pass 21, fail 0 (122.997ms). _(reported by implementation, not independently verified)_
- [x] Checked-in fixtures total < 200 KB — `find renderer/fixtures -type f` totals 38,630 bytes across 5 files (plan.json 1,806, props.json 2,588, still.jpg 15,758, clip.mp4 7,779, voice.m4a 10,699). _(reported by implementation, not independently verified)_
- [x] No forbidden vendor references (pexels|pixabay|elevenlabs) in renderer/ — `grep -riE 'pexels|pixabay|elevenlabs'` across all tracked files in `renderer/` exited 1 (no matches). _(reported by implementation, not independently verified)_
- [x] Remotion FFmpeg pipeline with colorSpace=bt709 outputs pix_fmt=yuv420p — Tested Remotion's bundled ffmpeg (`node node_modules/@remotion/cli/remotion-cli.js ffmpeg`) with exact `prespawnFfmpeg` and `internalStitchFramesToVideo` args: `default` reproduced `pix_fmt=yuvj420p`, `color_range=pc`, `color_space=bt470bg`; `bt709` exited 0 in both steps and ffprobe reported `pix_fmt=yuv420p`, `color_range=tv`, `color_space=bt709`, `codec_name=h264`, `r_frame_rate=30/1`, `audio codec_name=aac` across yuvj420p/yuvj422p/yuvj444p JPEG inputs. _(reported by implementation, not independently verified)_
- [ ] npm --prefix renderer run render:smoke end-to-end execution — Not run end-to-end inside the sandbox: Remotion bundling failed with `UnhandledPromiseRejection (#<ErrorEvent>)` due to sandbox local socket restrictions. Prior Project OS verification outside the sandbox rendered 300/300 frames and failed solely on `pix_fmt=yuvj420p`; re-verification by Project OS outside the sandbox is required to capture the passing JSON summary. _(reported by implementation, not independently verified)_
- [x] git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored) — `git ls-files renderer/src/lib/` lists captions.ts, grades.ts, motion.ts and timeline.ts. `git check-ignore -v renderer/src/lib/timeline.ts` prints nothing and exits 1. _(reported by acceptance, not independently verified)_
- [x] TypeScript typecheck exits 0 (amended by DEC-101 to npm --prefix renderer run typecheck) — Project OS verification-8-8 ran `npm run typecheck` (tsc --noEmit) and it exited 0 with no diagnostics. _(reported by acceptance, not independently verified)_
- [x] npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — verification-8-9 reports 21 tests, 21 pass, 0 fail. motion.test.ts asserts the edge invariant for 6 presets × 5 progress values, the static identity, and seed determinism and variation. timeline.test.ts asserts planFrameCount 300/450, contiguous sceneFrameRanges, and parseReelProps rejections. _(reported by acceptance, not independently verified)_
- [x] render:smoke renders fixtures (<200 KB) and ffprobe asserts 1080x1920, 30/1, h264, duration within ±1/30 s — verification-8-10 exited 0 with summary {ok:true, fixtureBytes:38630, width:1080, height:1920, r_frame_rate:'30/1', video_codec:'h264', pix_fmt:'yuv420p', audio_codec:'aac', duration_sec:10, duration_delta_sec:0}. My own probe of renderer/out/smoke.mp4 confirms h264 1080x1920 yuv420p 30/1, duration 10.000000, nb_frames=300, and an aac audio stream. _(reported by acceptance, not independently verified)_
- [x] git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — The command produced no output and exited 1. _(reported by acceptance, not independently verified)_
- [x] git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored) — git ls-files renderer/src/lib/ lists captions.ts, grades.ts, motion.ts and timeline.ts. git check-ignore -v renderer/src/lib/timeline.ts printed nothing and exited 1. _(reported by evaluation, not independently verified)_
- [x] TypeScript typecheck exits 0 (amended by DEC-101 to npm --prefix renderer run typecheck) — Project OS verification: `npm run typecheck` (tsc --noEmit) in renderer/ exited 0. _(reported by evaluation, not independently verified)_
- [x] npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — Project OS verification: `npm test` exited 0. The test files contain 21 test cases: timeline.test.ts 8, motion.test.ts 5, captions.test.ts 8. _(reported by evaluation, not independently verified)_
- [x] render:smoke renders checked-in fixtures (<200 KB) and ffprobe asserts 1080x1920, 30/1, h264, duration within ±1/30 s — Project OS verification: `npm run render:smoke` exited 0 after `remotion browser ensure`. The script exits non-zero on any mismatch. I probed renderer/out/smoke.mp4 independently (Remotion's bundled ffprobe): codec h264, 1080x1920, pix_fmt yuv420p, r_frame_rate 30/1, duration 10.000000 s, 300 packets. The fixture files total 38,630 bytes, under 200 KB. _(reported by evaluation, not independently verified)_
- [x] git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — git grep printed nothing and exited 1. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-103: merge by tg:1685033650
