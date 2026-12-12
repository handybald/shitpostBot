# Reviews — BOT-015

## review_approved

<!-- RUN-0037 · acceptance · qa · 2026-12-04T00:12:24+00:00 -->

BOT-015 meets all acceptance criteria. No SQLite runtime files or .claude/settings.local.json are tracked. The SQLite and settings ignore rules still work, and the new renderer and model-weight ignores match. renderer/src/lib/timeline.ts is no longer ignored. The redacted gitleaks scan of all history exited 0 with no leaks. The DO-NOT-EXECUTE runbook exists and is linked from the runbooks README, and no history was rewritten. One problem is in the criterion, not the code: AC2's literal command (`git check-ignore -q` with three paths) exits 128, because git only accepts `--quiet` with a single path. The intent is met: each path exits 0 on its own, and the same three paths without -q also exit 0.

### Findings

- [low] AC2's literal command, `git check-ignore -q` with three paths, exits 128 (`--quiet is only valid with a single pathname`), so it can never exit 0 as written. The implementation meets the intent: each path exits 0 on its own, and all three exit 0 without -q. The criterion's wording should be fixed. This is not an implementation defect. (`.projectos/management/Tasks/BOT-015/task.md`)
- [info] gitleaks reports 21 commits scanned, while `git rev-list --all` counts 25, 4 of which are merges. Inference: gitleaks skips merge commits. No leaks were found and the exit code was 0.

### Acceptance criteria

- PASS: git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' prints nothing — No output; grep exit 1.
- PASS: git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0 — The literal command exits 128 because git allows -q with only one path. Run one path at a time with -q, all three exit 0. Without -q, the three-path command exits 0. -v shows the matching rules at .gitignore:87, :88 and :92.
- PASS: New ignore rules (renderer/node_modules, renderer/out, *.safetensors, *.gguf, models/*.bin) and *.db-journal are active — git check-ignore -v matches them to .gitignore:95, 96, 99, 100, 101 and 89.
- PASS: git check-ignore -q renderer/src/lib/timeline.ts exits 1 — Exit 1. .gitignore:32 is now `/lib/`. lib/x is still ignored by .gitignore:32.
- PASS: gitleaks git --redact --log-opts=--all . exits 0 with redacted summary only — gitleaks: '21 commits scanned. scanned ~1.18 MB. no leaks found', exit 0.
- PASS: Runbook exists, linked from README, marked NOT NEEDED (DEC-038) / DO NOT EXECUTE, no rewrite in reflog/remotes — git-history-rewrite.md:9 has the banner; README.md:5 has the link; the link to DEC-038 resolves. Reflog shows only 5fe9845 (reset to HEAD); the only remote is origin; status shows the 3 expected files changed and nothing committed.
- PASS: DEC-045: .projectos/, AGENTS.md and CLAUDE.md not ignored by this change — The diff adds no such ignore rules. AGENTS.md and CLAUDE.md are already tracked in git ls-files.
- PASS: No regression in existing tests — pytest -q exit 0, run by Project OS. The change touches no code.

## review_approved

<!-- RUN-0037 · evaluation · manager · 2026-12-04T00:13:28+00:00 -->

Approved BOT-015: the diff cleanly anchors `/lib/` and adds the required renderer/model ignores in `.gitignore`, adds the DEC-038 DO-NOT-EXECUTE history-rewrite runbook linked from `Runbooks/README.md`, passes deterministic `pytest -q` (exit 0), and meets all acceptance criteria per QA acceptance verification (with zero tracked DB/local-settings files, zero redacted gitleaks findings, and no history rewrite). AC2's literal `-q` multi-path command has a git CLI wording quirk (exit 128), but the intent is verified per-path and via `-v`.

### Findings

- [low] AC2's literal command (`git check-ignore -q` with three paths) exits 128 because git only allows `--quiet` with a single pathname. The implementation satisfies the intent: QA confirmed each path exits 0 individually with `-q`, all three exit 0 together without `-q`, and `-v` matches `.gitignore:87`, `:88`, and `:92`. This is a criterion wording defect, not an implementation defect. (`.projectos/management/Tasks/BOT-015/task.md`)
- [info] QA noted `gitleaks git --redact --log-opts=--all .` reported 21 commits scanned (~1.18 MB, 0 leaks, exit 0) while `git rev-list --all` counts 25 commits including 4 merges (inference: gitleaks skips merge commits). (`null`)

### Acceptance criteria

- PASS: git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' prints nothing — Verified by QA acceptance (`RUN-0037 · acceptance · qa`, `review.md:16`): command printed no output and `grep` exited 1. Developer tracked-file audit also found no matches.
- PASS: git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0 (and new renderer/model ignores and *.db-journal match active rules) — Verified in `.gitignore:87-89, 92, 95-96, 99-101` and by QA acceptance (`review.md:17-18`): git rejects `-q` with multiple paths (exit 128), but running `-q` on each path individually exits 0, running all three without `-q` exits 0, and `git check-ignore -v` matches `database/bot.db-wal` (.gitignore:87), `database/bot.db-shm` (.gitignore:88), `database/bot.db-journal` (.gitignore:89), `.claude/settings.local.json` (.gitignore:92), `renderer/node_modules/` (.gitignore:95), `renderer/out/` (.gitignore:96), `*.safetensors` (.gitignore:99), `*.gguf` (.gitignore:100), and `models/*.bin` (.gitignore:101).
- PASS: git check-ignore -q renderer/src/lib/timeline.ts exits 1 (not ignored) — Verified in `.gitignore:32` (`lib/` changed to `/lib/`) and by QA acceptance (`review.md:19`): `git check-ignore -q renderer/src/lib/timeline.ts` exited 1 (not ignored), while root `lib/x` remains ignored by `.gitignore:32`.
- PASS: gitleaks git --redact --log-opts=--all . exits 0 and only redacted summary output is recorded — Verified by QA acceptance (`review.md:20`): `gitleaks git --redact --log-opts=--all .` exited 0 with redacted summary `'21 commits scanned. scanned ~1.18 MB. no leaks found'` and no raw secret values recorded.
- PASS: .projectos/management/Knowledge/Runbooks/git-history-rewrite.md exists, is linked from Runbooks/README.md, is marked NOT NEEDED per DEC-038 / DO NOT EXECUTE, and git reflog/remotes show no rewrite — Verified by direct file inspection (`git-history-rewrite.md:9` has `Status: NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval`, `git-history-rewrite.md:13` links to `../../Decisions/DEC-038-should-git-history-be-rewritten-for-the-hygiene-ta.md`, `Runbooks/README.md:5` links to `git-history-rewrite.md` with the same status marker) and by QA acceptance (`review.md:21`): reflog shows only `5fe9845` (reset to HEAD), only remote is `origin`, and `git status` shows only the 3 expected files changed with nothing committed.
- PASS: Deterministic project test suite passes without regressions — Project OS deterministic verification ran `/Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q` → exit 0.
