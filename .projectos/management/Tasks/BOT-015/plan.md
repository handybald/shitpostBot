# Plan — BOT-015

## Instructions for the developer (manager)

<!-- RUN-0037 · plan · manager · 2026-12-03T00:09:31+00:00 -->

## Acceptance criteria

- [ ] `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'` prints nothing (exit status 1 from `grep` = zero matches).
- [ ] `git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json` exits 0, and `git check-ignore -v` confirms each of `database/bot.db-wal`, `database/bot.db-shm`, `database/bot.db-journal`, `.claude/settings.local.json`, `renderer/node_modules/pkg`, `renderer/out/reel.mp4`, `weights.safetensors`, `model.gguf`, and `models/weights.bin` matches an active `.gitignore` rule.
- [ ] `git check-ignore -q renderer/src/lib/timeline.ts` exits 1 (not ignored).
- [ ] `gitleaks git --redact --log-opts=--all .` exits 0 and only redacted summary output (no raw secret values) is recorded in `verification`.
- [ ] `.projectos/management/Knowledge/Runbooks/git-history-rewrite.md` exists, is linked from `.projectos/management/Knowledge/Runbooks/README.md`, is clearly marked `NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval`, and `git reflog` / `git remote -v` / `git status` confirm no history rewrite, commit, or push occurred.

## Implementation instructions

### 1. Audit tracked files first (read-only unless a violation is found)
- Run:
  `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'`
- Expected result (per DEC-038): empty output (zero tracked SQLite runtime/DB files and no tracked `.claude/settings.local.json`).
- **Only if** any matching file is unexpectedly tracked, remove it from the index without deleting the working copy using `git rm --cached <path>` and record it in `findings`. Do not touch git history.

### 2. Harden `.gitignore`
Edit `.gitignore` in the repository root:
- **Line 32**: anchor `lib/` to `/lib/` so Python root packaging directories remain ignored while nested directories such as `renderer/src/lib/` are NOT ignored.
- **Lines 86–92**: keep the existing `# SQLite runtime files` (`*.db-wal`, `*.db-shm`, `*.db-journal`) and `# Local AI-agent permissions` (`.claude/settings.local.json`) rules unchanged.
- **Append** the following sections at the end of `.gitignore` (ensuring a trailing newline at EOF):
  ```gitignore

  # Remotion renderer build & dependencies
  renderer/node_modules/
  renderer/out/

  # Local ML models & weights
  *.safetensors
  *.gguf
  models/*.bin
  ```
- **Do NOT add** `.projectos/`, `AGENTS.md`, or `CLAUDE.md` to `.gitignore` (per DEC-045 and task Out of Scope).

### 3. Add the DO-NOT-EXECUTE history-rewrite runbook and link it
Note: `.projectos/` is currently untracked on `main`, so `.projectos/management/Knowledge/Runbooks/README.md` does not yet exist in this isolated worktree (the current snapshot version contains only `# Runbooks\n\nOperational procedures for shitpostBot.\n`). Only `.projectos/management/Knowledge/` may be created/edited; never create or modify files under `Tasks/`, `Decisions/`, `Reports/`, or `.projectos/` configuration.

1. Create `.projectos/management/Knowledge/Runbooks/git-history-rewrite.md` with:
   - A prominent top banner/status line containing the exact marker:
     `NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval`
   - **Decision basis (DEC-038)**: explain that DEC-038 accepted Option A (no rewrite, no force-push) because SQLite runtime files (`*.db-wal`, `*.db-shm`, `*.db-journal`) and `.claude/settings.local.json` were never committed and full-history `gitleaks` scanning found zero leaks.
   - **When to use**: only if a future redacted secret scan confirms a real secret or disallowed artifact in git history AND the owner records an explicit approval superseding DEC-038.
   - **Pre-execution safety checklist**:
     1. Obtain explicit written owner approval and coordinate a freeze window.
     2. Rotate/revoke any leaked credentials **before** rewriting history (rewriting git history does not invalidate exposed secrets).
     3. Create an offline bare mirror backup (`git clone --mirror <remote-url> shitpost-bot-backup.git`) outside the repository.
     4. Confirm `git-filter-repo` is installed.
   - **Prepared reference procedure (DO NOT EXECUTE without approval)**:
     - Clone a fresh mirror (`git clone --mirror <remote-url> shitpost-bot-rewrite.git`).
     - Run targeted `git filter-repo` (`--invert-paths --path <path>` for unwanted files or `--replace-text <expressions.txt>` for secret literals).
     - Re-scan locally with `gitleaks git --redact --log-opts=--all .` and inspect `git log --all --stat` before touching any remote.
     - Force-push refs/tags (`git push --force --all && git push --force --tags`) only after human verification and explicit sign-off.
   - **Post-rewrite recovery**: instruct collaborators and Project OS worktrees to re-clone or hard-reset onto rewritten refs (never merge pre-rewrite branches back in), and verify rotated credentials.
   - Cross-reference `.projectos/management/Decisions/DEC-038-should-git-history-be-rewritten-for-the-hygiene-ta.md`.

2. Create (or update if already present) `.projectos/management/Knowledge/Runbooks/README.md` preserving the snapshot's existing content and linking the new runbook:
   ```markdown
   # Runbooks

   Operational procedures for shitpostBot.

   - [Git history rewrite](git-history-rewrite.md) — **NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval**
   ```

### 4. Run full-history secret scan and verification checks
Run the following commands and report exact command outcomes in `verification`:
1. `git ls-files | grep -E '\.db(-wal|-shm|-journal)?$|\.claude/settings\.local\.json'`
   - Confirm empty output (`grep` exit code 1).
2. `git check-ignore -q database/bot.db-wal database/bot.db-shm .claude/settings.local.json`
   - Confirm exit code 0.
3. `git check-ignore -v database/bot.db-wal database/bot.db-shm database/bot.db-journal .claude/settings.local.json renderer/node_modules/pkg renderer/out/reel.mp4 weights.safetensors model.gguf models/weights.bin`
   - Confirm every listed path matches its expected `.gitignore` line.
4. `git check-ignore -q renderer/src/lib/timeline.ts`
   - Confirm exit code 1 (not ignored).
5. `gitleaks git --redact --log-opts=--all .`
   - Confirm exit code 0 and record **only** the redacted summary output (commits scanned, leaks found, exit code).
   - If `gitleaks` is unavailable in the environment, stop and report `status: "blocked"` with the exact error (do not fabricate or skip verification).
   - If `gitleaks` reports any leak, **do NOT print unredacted secret values** and **do NOT rewrite history**; report redacted metadata in `findings` and return `status: "decision_required"` / `"blocked"` per DEC-038.
6. `git reflog -n 10`, `git remote -v`, and `git status -sb`
   - Confirm no history rewrite, no commits, and no pushes were performed, and only `.gitignore`, `.projectos/management/Knowledge/Runbooks/README.md`, and `.projectos/management/Knowledge/Runbooks/git-history-rewrite.md` are modified/created.

### Strict Out-of-Scope / Safety Guardrails
- **NEVER** run `git filter-repo`, `git filter-branch`, `git commit`, `git push`, `git merge`, or branch deletion commands.
- **NEVER** create or edit files under `.projectos/management/Tasks/`, `Decisions/`, `Reports/`, or `.projectos/` configuration.
- **NEVER** print secrets, tokens, or unredacted scanner output.

## Human follow-ups
- Per DEC-045 (outside BOT-015 scope and absent from this isolated worktree): commit `AGENTS.md` and `CLAUDE.md` on the main repository checkout, decide whether `.projectos/` is tracked or ignored going forward (reconciling `.projectos/management/Knowledge/Runbooks/README.md` with the untracked local copy if needed when merging this branch), and close `BOT-013` as superseded in Project OS.
