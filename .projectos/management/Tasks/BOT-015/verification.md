---
task: BOT-015
run: RUN-0037
generated_at: 2026-12-04T00:14:12+00:00
---

# Verification Evidence — BOT-015

**Status:** Deterministic verification recorded below

## Acceptance criteria

- git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' prints nothing
- git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0
- git check-ignore -q renderer/src/lib/timeline.ts exits 1 (not ignored)
- gitleaks git --redact --log-opts=--all . exits 0 and only redacted summary output is recorded
- .projectos/management/Knowledge/Runbooks/git-history-rewrite.md exists, is linked from Runbooks/README.md, is marked NOT NEEDED per DEC-038 / DO NOT EXECUTE, and git reflog/remotes show no rewrite

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `/Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q` | 0 | 2026-12-04T00:11:47+00:00 |

## Agent-reported checks

- [x] No tracked *.db / WAL / SHM / journal or .claude/settings.local.json files — `git ls-files -- '*.db' '*.db-wal' '*.db-shm' '*.db-journal' '.claude/settings.local.json' '**/.claude/settings.local.json'` printed nothing. This pathspec check is equivalent to the grep pipeline, which the sandbox denied. _(reported by implementation, not independently verified)_
- [ ] git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0; -v shows renderer/model paths are ignored — NOT RUN: the sandbox denied `git check-ignore`. By reading the file: the *.db-wal, *.db-shm, *.db-journal and .claude/settings.local.json rules are unchanged, and the renderer/model rules were added at the end of .gitignore. Project OS must run the check. _(reported by implementation, not independently verified)_
- [ ] git check-ignore -q renderer/src/lib/timeline.ts exits 1 — NOT RUN: the sandbox denied it. By reading the file: line 32 is now `/lib/`, which is anchored to the repo root. Project OS must run the check. _(reported by implementation, not independently verified)_
- [ ] gitleaks git --redact --log-opts=--all . exits 0 — NOT RUN: gitleaks is installed at /opt/homebrew/bin/gitleaks, but the sandbox denied running it. Project OS or a human must run it. _(reported by implementation, not independently verified)_
- [x] Runbook exists, is linked, is marked NOT NEEDED / DO NOT EXECUTE, and there was no rewrite, commit or push — git-history-rewrite.md was created with the exact banner and is linked from Runbooks/README.md. `git status -sb` shows only M .gitignore, M Runbooks/README.md and ?? Runbooks/git-history-rewrite.md. `git reflog -n 5` shows HEAD unchanged at 5fe9845. `git remote -v` shows only origin (github.com/handybald/shitpostBot). _(reported by implementation, not independently verified)_
- [x] git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' prints nothing — No output; grep exit 1. _(reported by acceptance, not independently verified)_
- [x] git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0 — The literal command exits 128 because git allows -q with only one path. Run one path at a time with -q, all three exit 0. Without -q, the three-path command exits 0. -v shows the matching rules at .gitignore:87, :88 and :92. _(reported by acceptance, not independently verified)_
- [x] New ignore rules (renderer/node_modules, renderer/out, *.safetensors, *.gguf, models/*.bin) and *.db-journal are active — git check-ignore -v matches them to .gitignore:95, 96, 99, 100, 101 and 89. _(reported by acceptance, not independently verified)_
- [x] git check-ignore -q renderer/src/lib/timeline.ts exits 1 — Exit 1. .gitignore:32 is now `/lib/`. lib/x is still ignored by .gitignore:32. _(reported by acceptance, not independently verified)_
- [x] gitleaks git --redact --log-opts=--all . exits 0 with redacted summary only — gitleaks: '21 commits scanned. scanned ~1.18 MB. no leaks found', exit 0. _(reported by acceptance, not independently verified)_
- [x] Runbook exists, linked from README, marked NOT NEEDED (DEC-038) / DO NOT EXECUTE, no rewrite in reflog/remotes — git-history-rewrite.md:9 has the banner; README.md:5 has the link; the link to DEC-038 resolves. Reflog shows only 5fe9845 (reset to HEAD); the only remote is origin; status shows the 3 expected files changed and nothing committed. _(reported by acceptance, not independently verified)_
- [x] DEC-045: .projectos/, AGENTS.md and CLAUDE.md not ignored by this change — The diff adds no such ignore rules. AGENTS.md and CLAUDE.md are already tracked in git ls-files. _(reported by acceptance, not independently verified)_
- [x] No regression in existing tests — pytest -q exit 0, run by Project OS. The change touches no code. _(reported by acceptance, not independently verified)_
- [x] git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json' prints nothing — Verified by QA acceptance (`RUN-0037 · acceptance · qa`, `review.md:16`): command printed no output and `grep` exited 1. Developer tracked-file audit also found no matches. _(reported by evaluation, not independently verified)_
- [x] git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json exits 0 (and new renderer/model ignores and *.db-journal match active rules) — Verified in `.gitignore:87-89, 92, 95-96, 99-101` and by QA acceptance (`review.md:17-18`): git rejects `-q` with multiple paths (exit 128), but running `-q` on each path individually exits 0, running all three without `-q` exits 0, and `git check-ignore -v` matches `database/bot.db-wal` (.gitignore:87), `database/bot.db-shm` (.gitignore:88), `database/bot.db-journal` (.gitignore:89), `.claude/settings.local.json` (.gitignore:92), `renderer/node_modules/` (.gitignore:95), `renderer/out/` (.gitignore:96), `*.safetensors` (.gitignore:99), `*.gguf` (.gitignore:100), and `models/*.bin` (.gitignore:101). _(reported by evaluation, not independently verified)_
- [x] git check-ignore -q renderer/src/lib/timeline.ts exits 1 (not ignored) — Verified in `.gitignore:32` (`lib/` changed to `/lib/`) and by QA acceptance (`review.md:19`): `git check-ignore -q renderer/src/lib/timeline.ts` exited 1 (not ignored), while root `lib/x` remains ignored by `.gitignore:32`. _(reported by evaluation, not independently verified)_
- [x] gitleaks git --redact --log-opts=--all . exits 0 and only redacted summary output is recorded — Verified by QA acceptance (`review.md:20`): `gitleaks git --redact --log-opts=--all .` exited 0 with redacted summary `'21 commits scanned. scanned ~1.18 MB. no leaks found'` and no raw secret values recorded. _(reported by evaluation, not independently verified)_
- [x] .projectos/management/Knowledge/Runbooks/git-history-rewrite.md exists, is linked from Runbooks/README.md, is marked NOT NEEDED per DEC-038 / DO NOT EXECUTE, and git reflog/remotes show no rewrite — Verified by direct file inspection (`git-history-rewrite.md:9` has `Status: NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval`, `git-history-rewrite.md:13` links to `../../Decisions/DEC-038-should-git-history-be-rewritten-for-the-hygiene-ta.md`, `Runbooks/README.md:5` links to `git-history-rewrite.md` with the same status marker) and by QA acceptance (`review.md:21`): reflog shows only `5fe9845` (reset to HEAD), only remote is `origin`, and `git status` shows only the 3 expected files changed with nothing committed. _(reported by evaluation, not independently verified)_
- [x] Deterministic project test suite passes without regressions — Project OS deterministic verification ran `/Users/ratatosk/workspace/Repos/shitpostBot/.venv/bin/python -m pytest -q` → exit 0. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-062: merge by tg:1685033650
