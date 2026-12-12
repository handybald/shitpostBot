# Reviews — BOT-029

## decision_required

<!-- RUN-0089 · evaluation · manager · 2026-12-12T20:17:56+00:00 -->

Nothing can be approved yet. The Developer stopped as the plan told it to, at Step 2 (weights warm-up). black-forest-labs/FLUX.1-schnell is a gated Hugging Face repo, so the download failed with HTTP 401 GatedRepoError. The Developer did not try to work around it with credentials, which is correct. Its report says ffmpeg/ffprobe 9.1, node v26.14.0, mflux v0.24.0 (Python 3.12), .venv and the renderer deps are installed. I could not check those claims myself: this was a read-only review and no command output was supplied. There is no diff, the worktree is clean, and Project OS ran no deterministic verification. Verification was skipped because no code changed and no evidence was produced. None of criteria 1–4 is met. A human has to unblock the weights download. Getting a Hugging Face token is a credential action, which agents may not take.

### Findings

- [high] BOT-029 is blocked: the black-forest-labs/FLUX.1-schnell weights are gated on Hugging Face (HTTP 401 GatedRepoError). A human has to accept the licence and authenticate this Mac before mflux can generate anything, so criteria 1–3 can't be produced yet. (`src/assets/mflux_provider.py`)
- [low] The runbook doesn't mention that FLUX weights need HF licence acceptance and a one-time login, that MFLUX_BIN must point at mflux-generate, or that weights must be cached before rendering because the provider forces HF offline mode. Add a minimal note once this is unblocked. (`.projectos/management/Knowledge/Runbooks/local-render.md`)
- [info] No diff and no deterministic verification. The Developer's claim that the prerequisites are installed is not evidence (Constitution §3) and has to be shown again with command output when the task resumes.

### Acceptance criteria

- FAIL: At least one real 9:16 mflux image and sidecar JSON generated on Apple Silicon inside paths.asset_root and recorded — Not produced. The Developer stopped at the weights warm-up with HTTP 401 GatedRepoError for black-forest-labs/FLUX.1-schnell. No image paths, dimensions or sidecar contents were reported.
- FAIL: Five distinct --render-local MP4s pass ffprobe (1080x1920, 30/1, h264/aac, 10.0–15.0s, 2–4 scenes) — Not run. Rendering comes after the blocked warm-up step. No manifest and no ffprobe output.
- FAIL: ebur128 shows integrated loudness -15.5..-12.5 LUFS and true peak <= -1.0 dBTP — Not run. There are no MP4 outputs to measure.
- FAIL: Human owner records visual and audio quality sign-off — Human-only follow-up. There are no samples to review yet.

## review_rejected

<!-- RUN-0089 · evaluation · manager · 2026-12-12T20:26:40+00:00 -->

Not acceptable yet. This is the same blocked Developer result as before: the FLUX.1-schnell download failed with HTTP 401 GatedRepoError at Step 2. There is no diff, Project OS ran no deterministic verification, and none of criteria 1–4 has evidence. Verification was skipped because nothing was changed or produced. The blocker is now resolved by DEC-109 (A): the owner accepts the licence and runs `hf auth login`. I checked read-only and found that a Hugging Face token file now exists on this Mac (~/.cache/huggingface/token, created 21:25 local; contents not read). ~/.cache/huggingface/hub does not exist, so the weights have not been downloaded yet. The Developer should resume from Step 2.

### Corrective instructions

Corrective instructions for the Developer (resume under DEC-108 B and DEC-109 A; still zero code edits, no commits):

1. Re-establish prerequisites with real command output, not claims. Record the version output of `ffmpeg -version | head -1`, `ffprobe -version | head -1`, `node --version` and `uv tool list | grep mflux`. Also record the `.venv/bin/python -c "from src.utils.executables import resolve_executable as r; print(r('ffmpeg'), r('ffprobe'), r('mflux'))"` line, run with `MFLUX_BIN` exported to the mflux-generate path. Do not reinstall anything that already exists.
2. Step 2 warm-up: run the mflux-generate warm-up command from the plan (schnell, q4, 4 steps, 1080x1920) WITHOUT HF_HUB_OFFLINE, so the cached owner token is used implicitly. Never read, print or copy the token. You may check auth with `hf auth whoami`, but only report the username or a pass/fail. Record the exit code, the wall time and the PNG dimensions from `sips`. If it still fails (401/403 = licence not accepted, disk, Metal), STOP and report `blocked` with the exact error.
3. Continue plan Steps 3–8 exactly as written. Use a synthetic music bed only if no owner track exists in $ASSET_ROOT/music/; if you use one, add the medium finding. Write 5 validated plans with all-mflux scenes, then run `.venv/bin/python main.py --render-local --plans "$OUTPUT_ROOT/plans/bot029-*.json"` and record the exit code and the full manifest. Record ffprobe and ebur128 values per MP4 against the thresholds, plus the mflux sidecar JSON and image dimensions.
4. Report one verification item per criterion and per MP4 for criteria 2 and 3. Report criterion 4 as passed:false, "awaiting owner visual/audio sign-off", and list the 5 absolute MP4 paths.
5. Allowed edit: a minimal note in .projectos/management/Knowledge/Runbooks/local-render.md. It should say: accept the FLUX licence and run `hf auth login` once; point MFLUX_BIN at mflux-generate; pre-cache the weights, because the provider forces HF offline mode. No other repo edits.

Human follow-ups (not reasons to reject): the owner's visual and audio sign-off on the 5 MP4s (criterion 4); closing GitHub Issue #1; supplying a licensed music track if a synthetic one was used; choosing the synced ASSET_ROOT for the two-Mac setup (DEC-037).

### Findings

- [high] Still no evidence for any criterion: the Developer result is the earlier blocked run (GatedRepoError 401 at Step 2). DEC-109 A has since been decided and an HF token file is now present, so implementation should resume from Step 2.
- [info] Read-only host check: ~/.cache/huggingface/token exists (not read). ~/.cache/huggingface/hub is absent, so the FLUX weights are not cached yet. ~/shitpostbot-bot029/{assets,output} exist from the earlier attempt.
- [low] The runbook still lacks the HF licence/login, MFLUX_BIN=mflux-generate and offline-cache notes. Add a minimal note when you resume. (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- FAIL: At least one real 9:16 mflux image and sidecar JSON generated on Apple Silicon inside paths.asset_root and recorded — Not produced. The Developer stopped at the weights warm-up with HTTP 401 GatedRepoError. ~/.cache/huggingface/hub is absent, so the weights were never downloaded. No image paths or sidecar reported.
- FAIL: Five distinct --render-local MP4s pass ffprobe (1080x1920, 30/1, h264/aac, 10.0–15.0s, 2–4 scenes) — Not run. No render exit code, manifest or ffprobe output in the result.
- FAIL: ebur128: integrated loudness -15.5..-12.5 LUFS and true peak <= -1.0 dBTP — Not run; there are no MP4 outputs to measure.
- FAIL: Human owner records visual and audio quality sign-off — Human-only follow-up. There are no samples to review yet.

## review_rejected

<!-- RUN-0089 · evaluation · manager · 2026-12-12T20:30:56+00:00 -->

Rejected: no acceptance criteria have been met yet. Project OS ran no deterministic verification because the only change is documentation and no outputs were produced. The Developer stopped again at Step 2 (FLUX.1-schnell weights warm-up). The error is now HTTP 403 GatedRepoError, where the previous attempt got 401. That means the HF token is now present and authenticates as a user, but that account/token is not authorized for the gated black-forest-labs/FLUX.1-schnell repo. I checked read-only: ~/.cache/huggingface/token exists (21:25), and ~/.cache/huggingface/hub still does not exist, so no weights are cached. The single diff, a 2-line note in the local-render runbook, is accurate and allowed by the plan. It matches src/assets/mflux_provider.py:250,300 (resolve_executable('mflux') plus forced HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE) and config/config.yaml:36 (mflux_bin: ${MFLUX_BIN:}). It can stay. The DEC-109 owner action is only half done (login done, gated access not granted), so the run needs the owner to act before the Developer can resume from Step 2.

### Corrective instructions

What is wrong: none of criteria 1–4 has evidence. No mflux image or sidecar exists, no --render-local MP4s exist, and there are no ffprobe or ebur128 measurements. The cause is outside the Developer's control. Hugging Face returns 403 for black-forest-labs/FLUX.1-schnell with the token of the logged-in account. A 403 GatedRepoError (unlike 401) means one of two things: (a) that HF account has not accepted the FLUX.1-schnell licence on the model page, or (b) the token is fine-grained and lacks the 'Read access to contents of all public gated repos you can access' permission.

Owner action needed before re-running (completes DEC-109 A; the Developer cannot do this):
1. Signed in on huggingface.co as the same account the CLI uses (`hf auth whoami`), open https://huggingface.co/black-forest-labs/FLUX.1-schnell and accept the licence / access request until the page shows that access is granted.
2. If the token is fine-grained, edit it to enable read access to public gated repos, or create a classic 'Read' token, then run `hf auth login` again.
3. Optional self-check: `hf download black-forest-labs/FLUX.1-schnell model_index.json` should succeed without a 403.

Developer instructions for the next attempt:
- Resume at Step 2 of plan.md (warm-up `"$MFLUX_BIN" --model schnell --quantize 4 --steps 4 --seed 1 --width 1080 --height 1920 ...`). Reuse the prerequisites already installed under ~/shitpostbot-bot029 and the existing .venv; do not reinstall.
- Before running, check access read-only, without printing the token: `hf auth whoami`, plus a metadata fetch of model_index.json. If it still returns 403, stop and report blocked with the exact message. Do not try credential workarounds or alternative mirrors or models.
- Then continue Steps 3–8 exactly as the plan says. Provide one verification item per criterion and one item per MP4 for criteria 2 and 3, record the manifest and exit code, and add the synthetic-music finding if a placeholder track is used.
- Keep the current runbook edit. Make no other repository edits.

Human follow-ups (not reasons to reject): owner visual/audio sign-off on the 5 MP4s (criterion 4); closing GitHub Issue #1; supplying a real licensed music track and choosing the synced ASSET_ROOT (DEC-037).

### Findings

- [medium] FLUX.1-schnell download returns HTTP 403 GatedRepoError even though an HF token is present (~/.cache/huggingface/token, 21:25), and ~/.cache/huggingface/hub does not exist. The owner still needs to accept the licence for this account and/or give a fine-grained token gated-repo read access. Real-device generation is blocked until then.
- [info] The runbook addition (MFLUX_BIN must point at mflux-generate; weights must be pre-cached because the provider forces HF offline mode) is correct according to src/assets/mflux_provider.py:250,300 and config/config.yaml:36, and it is the edit plan.md allows. (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- FAIL: 1. Real 9:16 mflux image and sidecar JSON generated on Apple Silicon in paths.asset_root — Developer stopped at the Step 2 warm-up with HTTP 403 GatedRepoError. ~/.cache/huggingface/hub does not exist, so no weights are cached. The Developer reported no image or sidecar.
- FAIL: 2. Five --render-local MP4s pass ffprobe (1080x1920, 30/1, h264/aac, 10–15 s, 2–4 scenes) — Not executed. Rendering was never reached because of the Step 2 block. No MP4s or manifest were reported.
- FAIL: 3. ebur128: integrated loudness -15.5..-12.5 LUFS, true peak <= -1.0 dBTP — Not executed. There are no outputs to measure.
- FAIL: 4. Human owner visual and audio sign-off recorded — No samples exist to review. This is a human follow-up.
- PASS: Runbook edit is minimal and accurate (allowed by plan) — The diff adds 2 bullets to local-render.md. They are consistent with mflux_provider.py:250 (resolve_executable('mflux')), :300 (HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE forced), and config.yaml:36 (mflux_bin: ${MFLUX_BIN:}).
- FAIL: Deterministic verification — Skipped/none. Project OS ran no checks because the only change is documentation and no outputs were produced. This is not a pass.

## review_rejected

<!-- RUN-0089 · evaluation · manager · 2026-12-12T20:33:26+00:00 -->

Rejected: none of the four acceptance criteria is met. Project OS ran no deterministic verification because the only change is documentation and no outputs exist to measure. Skipped verification does not count as a pass. The Developer stopped again at Step 2, the FLUX.1-schnell weights warm-up. Hugging Face login now works as user `handybald`, but the gated repo `black-forest-labs/FLUX.1-schnell` returns HTTP 403 GatedRepoError ("not in the authorized list"). I checked read-only: `~/.cache/huggingface/token` exists (written 21:25), and `~/.cache/huggingface/hub` does not exist, so no weights are cached. The diff is two lines in the local-render runbook. Both are accurate and allowed by the plan, so they can stay. The owner action from DEC-109 is only half done: login is done, but the licence has not been accepted or granted for that account. The owner has to finish it before the Developer can continue from Step 2.

### Corrective instructions

Why this is rejected: the acceptance criteria need real outputs (an mflux image and sidecar, 5 MP4s, ffprobe and ebur128 measurements, owner sign-off). None of these exist yet. The block is outside the Developer's control. The Developer stopped as Step 2 requires and did not try any credential workaround. That was correct.

Diff review (keep it):
- Line 1: `mflux` installs `mflux-generate`, so `MFLUX_BIN` / `tools.mflux_bin` must point at it. This matches `src/assets/mflux_provider.py:250` (`resolve_executable('mflux')`), `src/utils/executables.py:44-47` and `config/config.yaml:36` (`mflux_bin: ${MFLUX_BIN:}`).
- Line 2: FLUX.1-schnell is gated and needs licence acceptance, `hf auth login`, and a one-time warm-up, because the provider forces `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1`. This matches `src/assets/mflux_provider.py:297-299`.
- Both lines are the minimal runbook fix the plan explicitly allowed.

Human follow-up before re-running (DEC-109 option A, not finished):
1. Signed in on huggingface.co as the same account the token belongs to (`handybald`), the owner opens https://huggingface.co/black-forest-labs/FLUX.1-schnell, accepts the licence or access request, and confirms the page shows access granted. This is my inference: a 403 'not in the authorized list' usually means the licence was accepted on a different HF account, or the request has not been approved yet.
2. If the token is fine-grained, the owner enables 'Read access to contents of all public gated repos you can access', or uses a classic Read token, then runs `hf auth login` again.
3. The owner checks this without printing the token: `hf download black-forest-labs/FLUX.1-schnell model_index.json` should succeed.

Developer instructions after the owner confirms:
- Start again at Step 2 (warm-up) of the RUN-0089 plan, then carry out Steps 3–8 as written.
- Report one verification item each for prerequisites, criterion 1, render exit code plus manifest, criterion 2 per MP4, criterion 3 per MP4, and criterion 4 (pending human).
- Do not touch `src/`, `config/` or `tests/`, and do not add further Knowledge edits unless another runbook step turns out to be wrong.

Remaining human-only follow-ups once outputs exist: the owner's separate visual and audio sign-off (criterion 4), closing GitHub Issue #1, and supplying a real licensed music track if the synthetic placeholder is used.

### Findings

- [medium] BOT-029 is still blocked on an owner action: HF account `handybald` authenticates but gets 403 GatedRepoError for black-forest-labs/FLUX.1-schnell. The licence or access must be granted for that same account (and a fine-grained token needs public gated repo read). ~/.cache/huggingface/hub does not exist, so no weights are cached.
- [info] The 2-line runbook addition (MFLUX_BIN -> mflux-generate; gated repo, login, warm-up because the provider forces HF offline mode) is accurate against mflux_provider.py:250,297-299 and config.yaml:36. Keep it. (`.projectos/management/Knowledge/Runbooks/local-render.md`)

### Acceptance criteria

- FAIL: 1. At least one real 9:16 mflux image and sidecar JSON generated on Apple Silicon inside paths.asset_root and recorded — Not produced. The Developer stopped at the Step 2 warm-up with HTTP 403 GatedRepoError. ~/.cache/huggingface/hub does not exist (checked read-only), so no weights are cached and no image or sidecar is reported.
- FAIL: 2. Five distinct MP4 outputs from --render-local pass ffprobe (1080x1920, 30/1, h264/aac, 10.0-15.0s, 2-4 scenes) — No render was run, so there are no MP4s and no ffprobe output. Project OS ran no deterministic verification (documentation-only diff).
- FAIL: 3. ffmpeg ebur128 confirms integrated loudness -15.5..-12.5 LUFS and true peak <= -1.0 dBTP — No outputs to measure, so there are no ebur128 results.
- FAIL: 4. Human owner records explicit visual and audio quality sign-off — Pending human. Nothing exists to review yet. This is a human follow-up once outputs exist.
- PASS: Diff limited to an allowed minimal runbook correction — git diff --stat: only .projectos/management/Knowledge/Runbooks/local-render.md, +2 lines. The content matches src/assets/mflux_provider.py:250 (resolve_executable('mflux')), :297-299 (HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE forced) and config/config.yaml:36.
