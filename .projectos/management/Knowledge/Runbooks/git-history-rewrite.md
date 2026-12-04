---
type: runbook
topic: git-history-rewrite
project: shitpost-bot
---

# Git history rewrite

> **Status: NOT NEEDED (DEC-038) — DO NOT EXECUTE without explicit user approval**

## Decision basis

[DEC-038](../../Decisions/DEC-038-should-git-history-be-rewritten-for-the-hygiene-ta.md) accepted
Option A: no history rewrite and no force-push. SQLite runtime files (`*.db-wal`, `*.db-shm`,
`*.db-journal`) and `.claude/settings.local.json` were never committed, and a full-history
redacted `gitleaks` scan found no leaks. This runbook exists only so the
procedure is ready if that changes.

## When to use

Only when **both** are true:

1. A future redacted secret scan confirms a real secret or disallowed artifact in git history.
2. The owner has recorded an explicit approval that supersedes DEC-038.

## Pre-execution safety checklist

1. Get explicit written owner approval and agree a freeze window (no pushes, no Project OS runs).
2. Rotate or revoke any leaked credential **first**. Rewriting history does not invalidate a
   secret that was already exposed.
3. Make an offline bare mirror backup outside the repository:
   `git clone --mirror <remote-url> shitpost-bot-backup.git`
4. Confirm `git-filter-repo` is installed (`git filter-repo --version`).

## Prepared procedure (DO NOT EXECUTE without approval)

1. Clone a fresh mirror to work in:
   `git clone --mirror <remote-url> shitpost-bot-rewrite.git && cd shitpost-bot-rewrite.git`
2. Run a targeted rewrite:
   - unwanted files: `git filter-repo --invert-paths --path <path>`
   - secret literals: `git filter-repo --replace-text <expressions.txt>` (keep the expressions
     file outside any repository and delete it afterwards)
3. Re-scan locally: `gitleaks git --redact --log-opts=--all .`, and inspect
   `git log --all --stat` before touching any remote.
4. Only after human verification and explicit sign-off:
   `git push --force --all && git push --force --tags`

## Post-rewrite recovery

- All collaborators and Project OS worktrees re-clone, or hard-reset onto the rewritten refs.
  Never merge pre-rewrite branches back in; that reintroduces the removed objects.
- Verify the rotated credentials work and the old ones are revoked.
- Keep the backup mirror offline until the owner confirms it can be destroyed.
