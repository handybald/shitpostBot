# Reviews — BOT-022

## review_rejected

<!-- RUN-0071 · acceptance · qa · 2026-12-07T22:56:22+00:00 -->

17 tests and the configured typecheck pass, but the exact acceptance typecheck command fails, smoke-render evidence is missing, and text safe-area bounds are not enforced.

### Corrective instructions

No files were modified. Independently ran the unit tests, both typecheck commands, tracking checks, and forbidden-name grep. Git returned usable results with sandbox-related xcrun cache warnings.

Required corrections:
1. Replace the broken root-level typecheck instruction with `npm --prefix renderer run typecheck` or explicitly select renderer/tsconfig.json; Project OS should reconcile the acceptance command accordingly.
2. Have Project OS run `npm --prefix renderer run render:smoke` and retain its JSON/ffprobe evidence. This invocation cannot execute it because the script writes renderer/out/ and rendering creates caches. This is unverified, not an observed rendering failure.
3. Enforce text bounds through fitting, pagination, or clipping, with regression coverage for oversized text. Existing safe-area tests only assert rectangle coordinates.

Manual test steps:
1. After an authorized smoke render, play renderer/out/smoke.mp4. Expect a 10-second vertical video, no black bars, a fade at 4 seconds, a flash at 7 seconds, and captions inside x=60..1020 and y=220..1500.
2. Preview a valid plan whose on_screen_text contains 500 repeated words, then a timed caption containing a very long word. Expect all displayed text to remain within the safe area. Code inspection predicts overflow with the current implementation; visual confirmation remains pending.
3. Preview landscape and square images/videos with each motion preset. Expect cover-fit framing throughout the motion without exposed edges.

Human approval required by the Definition of Done remains a subsequent workflow step.

### Findings

- [medium] The exact acceptance command `npm --prefix renderer exec tsc -- --noEmit` exits 1 from the repository root and prints TypeScript help because it does not select renderer/tsconfig.json. The runbook repeats this broken command. `npm --prefix renderer run typecheck` exits 0. (`.projectos/management/Knowledge/Runbooks/local-render.md:94`)
- [medium] Safe-area placement does not enforce safe-area bounds for oversized text. The on-screen-text container has maxHeight but no clipping or fitting; its child has unrestricted height. Captions similarly have no height limit or fitting. Valid long text can overflow the safe rectangle. This is a code-derived finding; rendered overflow has not been visually measured. (`renderer/src/ReelComposition.tsx:95`)
- [medium] The required end-to-end render and ffprobe acceptance result is absent from deterministic verification. The smoke script contains the expected assertions, but their existence does not establish that rendering succeeds. (`renderer/scripts/render-smoke.mjs:83`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows tracked TypeScript library files. — Command exited 0 and listed captions.ts, grades.ts, motion.ts, timeline.ts. git check-ignore -v renderer/src/lib/timeline.ts exited 1 with no matching ignore rule; stderr contained sandbox xcrun cache warnings.
- FAIL: npm --prefix renderer exec tsc -- --noEmit exits 0. — Independently executed from repository root: exit 1, TypeScript 5.6.3 help output. Separately, npm --prefix renderer run typecheck exited 0.
- PASS: npm --prefix renderer test passes deterministic timeline and motion tests. — Independently executed: 17 tests, 17 pass, 0 fail. Inspected assertions in renderer/test/timeline.test.ts, motion.test.ts, and captions.test.ts: frame counts, fractional boundaries, contiguous ranges, invalid plans, six-preset edge bounds, seed determinism, transitions, grades, captions, and music fades.
- FAIL: render:smoke renders checked-in fixtures below 200 KB and ffprobe verifies dimensions, frame rate, codecs, pixel format, and duration. — Independent fixture byte sum: 61,470. renderer/scripts/render-smoke.mjs:83-201 invokes rendering and checks the required values. No smoke execution result was supplied; not run in this read-only invocation because it writes files.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints no matches. — Independently executed: exit 1, no matching content. Only sandbox xcrun cache warnings appeared on stderr.
- PASS: Changes stay within renderer/ and the two permitted Knowledge documents; existing schema remains unchanged. — git diff HEAD --stat lists 22 files exclusively in the permitted locations. git diff HEAD -- renderer/schema/content_plan.schema.json produced no diff.
- PASS: Provide the scoped TypeScript renderer structure and pinned Remotion dependencies. — Inspected package.json, package-lock.json, tsconfig.json, index.ts, Root.tsx, ReelComposition.tsx, four library modules, fixtures, and smoke script. package.json pins remotion/@remotion/cli to 4.0.500 and React/react-dom to 18.3.1.
- PASS: Consume validated ContentPlan props and derive exact plan frame count. — Root.tsx:16-24 validates props and derives metadata with planFrameCount. timeline.ts validates dimensions, scene counts, timing, enums, resolved assets, and paths. Passing timeline tests assert 300/450 frames and contiguous fractional-boundary ranges.
- PASS: Support still images and local videos with cover-fit framing and six deterministic motion presets. — ReelComposition.tsx:32-39 sets objectFit=cover; lines 85-88 select Img or muted OffthreadVideo. motion.test.ts passes edge-bound assertions across all six presets, multiple progress values and seeds, and same-seed determinism.
- PASS: Support cut, fade, flash, and color grades. — ReelComposition.tsx applies gradeFilter, transitionInOpacity, outgoing fade overlap, and flashOpacity. Passing tests assert transition boundary/midpoint/end values and filter strings for all seven grades.
- PASS: Support optional voiceover, music, and timed captions. — ReelComposition.tsx:144-150 handles absent captions; lines 229-239 conditionally render voiceover and looping music. Passing caption tests assert grouping and active-line timing; musicVolume tests assert fade endpoints and base volume. Audio playback itself remains unverified.
- FAIL: Keep captions and on-screen text within safe-area bounds. — captions.test.ts verifies only SAFE_AREA rectangle coordinates. ReelComposition.tsx:95-122 and :181-215 position text but do not constrain oversized content vertically. parseReelProps accepts unrestricted text lengths.
- PASS: Keep rendering local and exclude stock-media, TTS, and Python orchestration integrations. — timeline.ts:146-173 rejects URL, absolute, and parent-traversal paths; composition uses staticFile for assets and audio. Inspected new source contains no provider or Python orchestration integration; forbidden-name grep found no matches.

## failure

<!-- RUN-0071 · evaluation · manager · 2026-12-07T23:15:26+00:00 -->

claude reported an error: API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)

### Findings

- none

### Acceptance criteria

- not reported

## decision_required

<!-- RUN-0071 · evaluation · manager · 2026-12-09T21:00:22+00:00 -->

The renderer code looks correct and fixes the code defect from the earlier QA rejection: text is now fitted and clipped to the safe area, and regression tests cover oversized text. Two criteria still can't be marked as passing, and the Developer can't fix either. (1) The tsc command, exactly as written in the criterion, still exits 1 from the repo root because it never selects renderer/tsconfig.json. The equivalent commands exit 0. (2) Nobody has run `render:smoke`. Project OS ran only typecheck and the unit tests, and no renderer/out/ exists. A human needs to fix the criterion wording and authorize or run the smoke render.

### Findings

- [medium] The acceptance command `npm --prefix renderer exec tsc -- --noEmit` exits 1 from the repo root because npm exec runs in the caller's directory and tsc finds no tsconfig. The equivalent `-p renderer/tsconfig.json` and `npm --prefix renderer run typecheck` both exit 0. This is a wording defect in the criterion, not a code defect. (`.projectos/management/Knowledge/Runbooks/local-render.md`)
- [medium] No end-to-end smoke render has run. render:smoke is not in the deterministic verification, the Developer run failed with an executor network error, and renderer/out/ does not exist. The script's ffprobe assertions are correct on inspection, but there is no evidence that a render works. (`renderer/scripts/render-smoke.mjs`)
- [info] The QA finding on text overflowing the safe area is resolved. fitTextToBox shrinks or ellipsizes text and textRegionContainment clips it, and new tests cover a 500-word on_screen_text and very long unspaced words. (`renderer/src/lib/captions.ts`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored) — Lists captions.ts, grades.ts, motion.ts, timeline.ts; `git check-ignore -v renderer/src/lib/timeline.ts` exits 1 with no output.
- FAIL: npm --prefix renderer exec tsc -- --noEmit exits 0 — Exact command run from repo root exits 1 (tsc finds no tsconfig and prints help). `npm --prefix renderer exec tsc -- -p renderer/tsconfig.json --noEmit` exits 0, and Project OS `npm run typecheck` exits 0. The criterion's wording needs fixing; the code typechecks.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — tests 21, pass 21, fail 0. Covers planFrameCount 300/450, contiguous/fractional sceneFrameRanges, parseReelProps rejections, edge invariant for all 6 presets, seed determinism, transitions, flash, musicVolume, grades and captions. Project OS `npm test` also exits 0.
- FAIL: npm --prefix renderer run render:smoke renders checked-in fixtures (<200 KB) and ffprobe asserts width=1080, height=1920, r_frame_rate=30/1, codec_name=h264, duration within ±1/30 s — Not executed by anyone; no renderer/out/ exists. Fixtures are about 61 KB. The script's assertions match the criterion on inspection, but there is no run evidence.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — No output, exit 1.

## review_rejected

<!-- RUN-0071 · evaluation · manager · 2026-12-09T22:05:29+00:00 -->

I can't approve yet: there is no evidence for the render:smoke criterion. The renderer code itself needs no correction. Under DEC-101 the typecheck criterion is now `npm --prefix renderer run typecheck`, and it exits 0. The unit tests pass (exit 0). The lib files are tracked, and the forbidden-vendor grep prints nothing. Under DEC-102 the smoke render has to run as a Project OS verification check, but this run's verification included only typecheck and test. No renderer/out/ exists, so the ffprobe-based criterion has no evidence. Below I give the verification component to add. Re-verify with that component in place; no Developer code change is needed.

### Corrective instructions

What's wrong: acceptance criterion 4 (`npm --prefix renderer run render:smoke` plus the ffprobe checks) has no evidence. DEC-102 (option A) requires Project OS to run render:smoke as a verification step, with the headless-browser download in a network-enabled prepare step. In this run Project OS executed only `npm run typecheck` and `npm test` for renderer/, and no renderer/out/smoke.mp4 exists in the worktree.

What to do:
1. Project OS: register the `renderer` verification component below. Prepare runs with network: `npm ci --ignore-scripts --no-audit --no-fund`, then `npx remotion browser ensure`. Then re-run verification and record the JSON summary that `scripts/render-smoke.mjs` prints. That summary covers width, height, r_frame_rate, codec, pix_fmt, AAC audio, duration delta and fixtureBytes.
2. Developer: no code change is required unless the smoke render fails. If it fails, fix the failure the script reports and keep all other files unchanged.

Code review (from my reading; not executed by me):
- The script `renderer/scripts/render-smoke.mjs` implements the planned checks. It enforces the fixture budget below 200 KB, renders with h264/yuv420p/aac and `--enforce-audio-track`, then asserts with ffprobe that width=1080, height=1920, r_frame_rate=30/1, codec h264, pix_fmt yuv420p, audio aac, and duration within ±1/30 s. It exits 1 on any mismatch.
- Fixtures on disk total 61,470 bytes, under the 200 KB limit.
- `parseReelProps` in `timeline.ts` rejects `..` segments, absolute paths and backslash-rooted paths.
- `remotion` and `@remotion/cli` are pinned exactly at 4.0.500.
- `renderer/schema/` shows no diff.

Human follow-ups after the smoke render passes:
- Visually spot-check `renderer/out/smoke.mp4`: no black bars, the fade and flash transitions look right, and captions and on-screen text sit inside the safe area.

### Findings

- [high] The render:smoke acceptance criterion has no evidence. DEC-102 requires a Project OS verification step for it, and that step is not configured or run yet. renderer/out/ does not exist. (`renderer/scripts/render-smoke.mjs`)
- [info] Per DEC-101 the typecheck criterion is `npm --prefix renderer run typecheck`. Project OS ran `npm run typecheck` inside renderer/, which exited 0. (`renderer/package.json`)
- [low] `resolveFfprobe` runs an unconditional `ffprobe -version` probe and falls back to `npx remotion ffprobe`. This does not affect correctness. (`renderer/scripts/render-smoke.mjs`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked — I ran `git ls-files renderer/src/lib/`. It lists captions.ts, grades.ts, motion.ts and timeline.ts (all staged).
- PASS: Typecheck exits 0 (amended by DEC-101 to `npm --prefix renderer run typecheck`) — Project OS ran `npm run typecheck` in renderer/, which exited 0. renderer/tsconfig.json is strict and includes src and test.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — Project OS ran `npm test`, which exited 0. There are 21 test() cases across test/timeline.test.ts (8), motion.test.ts (5) and captions.test.ts (8).
- FAIL: npm --prefix renderer run render:smoke renders fixtures (<200 KB); ffprobe asserts 1080x1920, 30/1, h264, duration ±1/30 s — Not run. The Project OS verification list contains no render:smoke step, and renderer/out/ does not exist. Fixtures total 61,470 bytes by stat. The script's assertions are correct on reading, but no execution evidence exists.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — I ran the command. It printed nothing and exited 1 (no matches).

## review_rejected

<!-- RUN-0071 · acceptance · qa · 2026-12-09T22:08:23+00:00 -->

Rejected again for missing evidence, not for a code defect. Four of the five criteria pass with evidence I checked myself. The render:smoke criterion still has no evidence. DEC-102 says Project OS must run it, but this run's checks were still only typecheck and test. renderer/out/ does not exist, so nothing has proved the 1080x1920 / 30/1 / h264 / duration output.

### Corrective instructions

## Result
- **Criterion 1 (tracked lib files): passes.**
- **Criterion 2 (typecheck): passes** under the amended command from DEC-101.
- **Criterion 3 (unit tests): passes.** 21 of 21 pass.
- **Criterion 5 (forbidden-vendor grep): passes.** It prints nothing.
- **Criterion 4 (render:smoke): fails for lack of evidence.**
  - Project OS ran only the npm typecheck and npm test steps for renderer/. It did not run render:smoke.
  - `ls renderer/out` gives "No such file or directory".
  - My role is read-only, so I did not run the smoke render. It writes renderer/out/ and needs a one-time Chrome download.

## Code review notes
- `scripts/render-smoke.mjs` does the checks the plan asks for:
  - fails when the fixtures total 200 KB or more;
  - renders with `spawnSync` without a shell;
  - finds ffprobe in the order FFPROBE_BIN, then PATH, then `remotion ffprobe`;
  - asserts width, height, r_frame_rate, codec h264, pix_fmt yuv420p, audio codec aac, and duration within 1/30 s + 1e-9;
  - exits 1 on any failure.
- **Fixtures total 61,470 bytes:** plan.json 1806, props.json 2588, still.jpg 15758, clip.mp4 30619, voice.m4a 10699.
- **Safe-area issue from the earlier rejection is fixed.** `fitTextToBox` and `textRegionContainment` now keep text inside the safe area. The test "fitTextToBox enforces safe-area bounds for 500-word on_screen_text" (`test/captions.test.ts:128`) asserts that the containment box lies inside `safeAreaRect`.

## Correction required (Project OS / verification config, not Developer code)
Add the verification component below so that render:smoke runs. Then re-run acceptance. No Developer code change is needed unless the smoke render itself fails.

## Manual test steps
1. Run `npm --prefix renderer ci --ignore-scripts`.
2. Run `npx --prefix renderer remotion browser ensure`. This needs network once.
3. Run `npm --prefix renderer run render:smoke`. Expected: exit 0, and a one-line JSON containing width 1080, height 1920, r_frame_rate "30/1", video_codec h264, pix_fmt yuv420p, audio_codec aac, duration_delta_sec ≤ 0.0333 and fixtureBytes 61470.
4. Open `renderer/out/smoke.mp4`. Check that:
   - there are no black bars in any scene;
   - the push-in on scene 1 is visible;
   - scene 2 fades in over 9 frames and pans left;
   - a white flash starts at 7.0 s and scene 3 is monochrome;
   - the "Local Renderer Smoke Test" text and the captions stay inside the safe area;
   - the 440 Hz tone is audible during the first 2 s.

### Findings

- [high] Acceptance criterion 4 (render:smoke with ffprobe asserts) has no evidence. Project OS verification for this run did not run render:smoke (only npm ci, typecheck and test), and renderer/out/smoke.mp4 does not exist. DEC-102 requires the smoke render to run as a Project OS verification step. (`renderer/scripts/render-smoke.mjs`)
- [info] Fixture budget is fine: 61,470 bytes, under the 200 KB limit. render-smoke.mjs also enforces the limit at run time. (`renderer/fixtures`)
- [info] The earlier safe-area finding is resolved. Text is bounded by fitTextToBox and textRegionContainment, and a test asserts it (test/captions.test.ts:128-155). (`renderer/src/lib/captions.ts`)
- [low] Known limitation, documented in the runbook: video assets shorter than their scene are not looped. This is deferred to T10/T12. (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked — `git ls-files renderer/src/lib/` printed captions.ts, grades.ts, motion.ts and timeline.ts.
- PASS: Typecheck exits 0 (amended by DEC-101 to `npm --prefix renderer run typecheck`) — `npm run typecheck` (tsc --noEmit) in renderer/ exited 0. The Project OS deterministic step `npm run typecheck` also exited 0.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — `npm test`: tests 21, pass 21, fail 0. Notable tests: test/motion.test.ts edge invariant over all presets, progress values and seeds 0/1/2/42 (lines 18-36); static is the identity (line 43); parallax is deterministic and differs between seeds (line 71). test/timeline.test.ts: planFrameCount gives 300 and 450 (lines 34-36); parseReelProps rejects fps 25, '../x.png' and https URLs (lines 114-205).
- FAIL: npm --prefix renderer run render:smoke renders checked-in fixtures (<200 KB) and ffprobe asserts width=1080, height=1920, r_frame_rate=30/1, codec_name=h264, duration within ±1/30 s — Not executed by anyone. The Project OS deterministic verification list contains no render:smoke step, and `ls renderer/out` gives 'No such file or directory'. The fixture budget alone checks out at 61,470 bytes. The script's assertion logic looks correct on review, but that is not run evidence.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — The command printed nothing and exited 1 (no matches).

## review_rejected

<!-- RUN-0071 · evaluation · manager · 2026-12-09T22:11:26+00:00 -->

Rejected because the render:smoke criterion still has no evidence; the renderer code does not need changes. DEC-102 Option A requires Project OS to run render:smoke as a verification check, but this run again ran only `npm ci`, `npm run typecheck` and `npm test` for the renderer. renderer/out/ does not exist, so the ffprobe checks have never run: 1080x1920, 30/1 fps, h264/yuv420p, aac, and duration within ±1/30 s. The other four criteria pass, with evidence I checked myself or that Project OS ran. The fix belongs in the verification config. Add the component below so Project OS runs `remotion browser ensure` in a prepare step with network, then runs render:smoke. Re-verify after that, with no Developer code change.

### Corrective instructions

What blocks approval: under DEC-102 Option A, the smoke render must run as a Project OS verification check. It is still missing from the deterministic results for this run, which list only typecheck and test for the renderer. `ls renderer/out` gives 'No such file or directory', so nothing has proved the 1080x1920 / 30/1 / h264 / duration output.

Corrective action (Project OS config, not a Developer code change): update the `renderer` verification component allowed by DEC-098 to match the one in verification_components.
- prepare, with network:
  - `npm ci --ignore-scripts --no-audit --no-fund`
  - `npx remotion browser ensure`, a one-time Chrome Headless Shell download
- test, without network:
  - `npm test`
  - `npm run render:smoke`

render-smoke.mjs then:
- checks that fixtures/ is under 200 KB;
- renders out/smoke.mp4 using the local @remotion/cli;
- probes it with ffprobe from PATH, or falls back to Remotion's bundled ffprobe;
- asserts width, height, r_frame_rate, h264, yuv420p, aac and duration within 1/30 s, and exits 1 on any mismatch.

Developer: no code changes are requested. Leave the code as it is.

Code review notes (diff inspected; no defects that block approval):
- Remotion 4.0.500 and React 18.3.1 are pinned exactly, per DEC-033.
- The Sequence overlap for fades keeps the total at planFrameCount.
- Cover-fit uses objectFit: 'cover'.
- Motion transforms are pure and seeded with mulberry32.
- The smoke script uses spawnSync with no shell and writes only to renderer/out/, which is gitignored.

Human follow-ups (non-blocking, need a human):
- Watch out/smoke.mp4 once: no black bars, the fade and flash transitions look right, and captions and on-screen text sit inside the safe area.

### Findings

- [medium] render:smoke acceptance criterion has no evidence. The Project OS verification component still runs only typecheck and test; DEC-102 Option A (add render:smoke with a network prepare step for the browser download) has not been applied. renderer/out/ is absent. (`renderer/scripts/render-smoke.mjs`)
- [info] Known limitation documented in the runbook: video assets shorter than their scene are not looped. Asset-length probing is deferred to T10/T12. (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked — `git ls-files renderer/src/lib/` lists captions.ts, grades.ts, motion.ts and timeline.ts (staged as added in git status).
- PASS: Typecheck exits 0 (amended by DEC-101 to `npm --prefix renderer run typecheck`) — Project OS deterministic verification: `npm run typecheck` in renderer/ → exit 0.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — Project OS deterministic verification: `npm test` → exit 0. Test files in the diff: test/timeline.test.ts, test/motion.test.ts, test/captions.test.ts.
- FAIL: npm --prefix renderer run render:smoke renders fixtures (<200 KB) and ffprobe asserts 1080x1920, 30/1, h264, duration ±1/30 s — Not run. It is absent from this run's Project OS verification commands, and renderer/out/ does not exist. The script's logic asserts all the required values, but no execution evidence exists. The Developer reports a fixture total of 61,470 bytes, which is a claim, not verified evidence.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — I ran it: no output, exit code 1.

## review_rejected

<!-- RUN-0071 · acceptance · qa · 2026-12-09T22:14:26+00:00 -->

Rejected again, for the same reason as the last three reviews: there is still no evidence for the render:smoke criterion. The renderer code is not the problem. Four of the five criteria pass with evidence I checked myself. DEC-102 Option A says Project OS must run render:smoke, but this run's verification (batch 5, logs verification-5-0..8) ran only npm ci, typecheck and test for the renderer again. renderer/out/ does not exist, so the ffprobe checks have never run.

### Corrective instructions

Evidence I checked (read-only):
- `git ls-files renderer/src/lib/` lists captions.ts, grades.ts, motion.ts and timeline.ts. `git check-ignore -v renderer/src/lib/timeline.ts` prints nothing and exits 1, so they are not ignored.
- Typecheck: verification-5-7 ran `npm run typecheck` (tsc --noEmit) in renderer/ and exited 0. DEC-101 amended the criterion to this command.
- Unit tests: verification-5-8 shows tests 21, pass 21, fail 0. They include the motion edge invariant for all 6 presets, static as identity, parallax seed determinism, planFrameCount 300/450, contiguous sceneFrameRanges, parseReelProps rejections, and transition and flash opacity.
- Fixtures total 61,470 bytes (1806 + 2588 + 15758 + 30619 + 10699), under 200 KB.
- `git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/` prints nothing and exits 1.
- render:smoke: none of the run's verification logs mention render:smoke or smoke.mp4, and renderer/out/ is missing. The ffprobe assertions have never been executed: width=1080, height=1920, r_frame_rate=30/1, h264/yuv420p, aac, and duration within ±1/30 s of 10.0 s.

The code path looks right on inspection: render-smoke.mjs asserts every required ffprobe field and the ±1/30 s duration, and checks the fixture budget. Inspection is not execution evidence, though, and that criterion must pass with evidence.

Correction required (Project OS / Manager; no Developer code change needed): apply DEC-102 Option A. Add the renderer verification component below so that prepare (with network) runs `npm ci` and `npx remotion browser ensure`, and test runs `npm test` and then `npm run render:smoke`. Then re-run verification and attach the render:smoke JSON summary line.

Manual test steps (alternative evidence, or visual QA after the automated run):
1. On the Mac mini: `npm --prefix renderer ci --ignore-scripts`. Expected: exit 0.
2. `npx --prefix renderer remotion browser ensure` (needs network once). Expected: headless Chrome is present.
3. `npm --prefix renderer run render:smoke`. Expected: exit 0 and a one-line JSON summary with ok:true, width 1080, height 1920, r_frame_rate "30/1", video_codec h264, pix_fmt yuv420p, audio_codec aac, and duration_delta_sec ≤ 0.033334.
4. Open renderer/out/smoke.mp4. Expected: no black bars in any scene (still, clip, still), a smooth push-in on scene 1, a fade into scene 2 at 4 s with a pan to the left and a warm grade, a white flash at 7 s into a monochrome parallax scene, and the on-screen text and captions inside the safe area.

### Findings

- [high] The render:smoke acceptance criterion has no execution evidence. DEC-102 Option A (accepted) requires Project OS to run render:smoke, but the latest verification batch (verification-5-*) ran only npm ci, typecheck and test for renderer/, and renderer/out/smoke.mp4 does not exist. Expected: a recorded render:smoke run whose JSON summary includes the ffprobe values. Actual: none. (`renderer/scripts/render-smoke.mjs`)
- [low] Known limitation (documented in the runbook): video assets shorter than their scene are not looped, so a short clip would freeze or go blank. This is out of scope for BOT-022 and assigned to T10/T12. (`renderer/src/ReelComposition.tsx`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored) — `git ls-files renderer/src/lib/` lists captions.ts, grades.ts, motion.ts and timeline.ts; `git check-ignore -v renderer/src/lib/timeline.ts` exits 1 with no output.
- PASS: Typecheck exits 0 (amended by DEC-101 to `npm --prefix renderer run typecheck`) — Project OS log verification-5-7: `> tsc --noEmit` in renderer/ exited 0.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — Project OS log verification-5-8: tests 21, pass 21, fail 0. Includes the motion no-exposed-edge invariant for all 6 presets, the static identity transform, parallax seed determinism, planFrameCount 300/450, and contiguous sceneFrameRanges.
- FAIL: npm --prefix renderer run render:smoke renders fixtures (<200 KB) and ffprobe asserts 1080x1920, 30/1, h264, duration ±1/30 s — Fixtures total 61,470 bytes (this part is fine). But none of the verification logs show render:smoke, and renderer/out/ does not exist, so the ffprobe assertions have never been executed.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — Ran it: no output, exit 1.

## review_approved

<!-- RUN-0071 · acceptance · qa · 2026-12-09T22:29:09+00:00 -->

Approved. All five acceptance criteria now have checked evidence, with the typecheck criterion amended by DEC-101. This run's Project OS verification ran render:smoke (log verification-8-10), as DEC-102 Option A requires. It exited 0, and its ffprobe summary reports 1080x1920, 30/1, h264/yuv420p, aac, a 10.0 s duration with delta 0, and 38,630 fixture bytes. I probed renderer/out/smoke.mp4 myself and got the same values plus nb_frames=300.

### Findings

- [info] In the smoke output the AAC audio stream lasts 10.048 s and the video lasts exactly 10.000 s. This is normal AAC frame padding and inside the ±1/30 s video tolerance, but the BOT-023 quality gate should keep measuring duration from the video stream. (`renderer/scripts/render-smoke.mjs`)
- [info] Known limitation, documented in the runbook: video assets shorter than their scene are not looped. Callers must supply long enough clips; asset-length probing is deferred to T10/T12. (`.projectos/management/Knowledge/Runbooks/local-render.md`)
- [low] The literal criterion `npm --prefix renderer exec tsc -- --noEmit` cannot select renderer/tsconfig.json from the repository root. DEC-101 amended the criterion to `npm --prefix renderer run typecheck`, which is how it was verified here. (`renderer/package.json`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored) — `git ls-files renderer/src/lib/` lists captions.ts, grades.ts, motion.ts and timeline.ts. `git check-ignore -v renderer/src/lib/timeline.ts` prints nothing and exits 1.
- PASS: TypeScript typecheck exits 0 (amended by DEC-101 to npm --prefix renderer run typecheck) — Project OS verification-8-8 ran `npm run typecheck` (tsc --noEmit) and it exited 0 with no diagnostics.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — verification-8-9 reports 21 tests, 21 pass, 0 fail. motion.test.ts asserts the edge invariant for 6 presets × 5 progress values, the static identity, and seed determinism and variation. timeline.test.ts asserts planFrameCount 300/450, contiguous sceneFrameRanges, and parseReelProps rejections.
- PASS: render:smoke renders fixtures (<200 KB) and ffprobe asserts 1080x1920, 30/1, h264, duration within ±1/30 s — verification-8-10 exited 0 with summary {ok:true, fixtureBytes:38630, width:1080, height:1920, r_frame_rate:'30/1', video_codec:'h264', pix_fmt:'yuv420p', audio_codec:'aac', duration_sec:10, duration_delta_sec:0}. My own probe of renderer/out/smoke.mp4 confirms h264 1080x1920 yuv420p 30/1, duration 10.000000, nb_frames=300, and an aac audio stream.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — The command produced no output and exited 1.

## review_approved

<!-- RUN-0071 · evaluation · manager · 2026-12-09T22:29:35+00:00 -->

Approved. All five acceptance criteria have evidence from this run. Project OS ran the deterministic verification: npm ci, remotion browser ensure, typecheck, test and render:smoke all exited 0, and the Python checks also passed. DEC-102 asked for render:smoke to run in Project OS verification, and it did. I probed renderer/out/smoke.mp4 myself: 1080x1920, r_frame_rate 30/1, h264, yuv420p, duration 10.000000 s, 300 packets. The typecheck criterion is satisfied by `npm --prefix renderer run typecheck`, as DEC-101 amended it.

### Findings

- [info] remotion.config.ts adds Config.setColorSpace('bt709') beyond the plan's two settings. It is needed so the output is yuv420p rather than yuvj420p, and the smoke script passes --color-space=bt709 to match. (`renderer/remotion.config.ts`)
- [low] Known limitation, documented in the runbook: video assets shorter than their scene are not looped. Callers must supply clips long enough (T10/T12). (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- PASS: git ls-files renderer/src/lib/ shows TypeScript library files are tracked (not ignored) — git ls-files renderer/src/lib/ lists captions.ts, grades.ts, motion.ts and timeline.ts. git check-ignore -v renderer/src/lib/timeline.ts printed nothing and exited 1.
- PASS: TypeScript typecheck exits 0 (amended by DEC-101 to npm --prefix renderer run typecheck) — Project OS verification: `npm run typecheck` (tsc --noEmit) in renderer/ exited 0.
- PASS: npm --prefix renderer test passes deterministic timeline-math and motion-preset unit tests — Project OS verification: `npm test` exited 0. The test files contain 21 test cases: timeline.test.ts 8, motion.test.ts 5, captions.test.ts 8.
- PASS: render:smoke renders checked-in fixtures (<200 KB) and ffprobe asserts 1080x1920, 30/1, h264, duration within ±1/30 s — Project OS verification: `npm run render:smoke` exited 0 after `remotion browser ensure`. The script exits non-zero on any mismatch. I probed renderer/out/smoke.mp4 independently (Remotion's bundled ffprobe): codec h264, 1080x1920, pix_fmt yuv420p, r_frame_rate 30/1, duration 10.000000 s, 300 packets. The fixture files total 38,630 bytes, under 200 KB.
- PASS: git grep -i -E 'pexels|pixabay|elevenlabs' -- renderer/ prints nothing — git grep printed nothing and exited 1.
