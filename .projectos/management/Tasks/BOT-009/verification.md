---
task: BOT-009
run: RUN-0041
generated_at: 2026-12-03T21:14:47+00:00
---

# Verification Evidence — BOT-009

**Status:** UNVERIFIED — no deterministic verification commands are configured

## Acceptance criteria

- Every file path referenced in README.md exists in the repository (checked by script or by hand)
- The README install steps include FFmpeg and the Python version actually required

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `(skipped: no verification commands configured)` | None | 2026-12-03T01:08:08+00:00 |

## Agent-reported checks

- [x] All referenced repository paths exist or are explicitly marked as generated. — Python check compared extracted file references, Markdown links, source paths and project-tree directories against git ls-files. Output: PASS: 38 unique paths; 0 missing. Explicitly auto-created exceptions: .env, data/, database/bot.db, logs/. _(reported by implementation, not independently verified)_
- [x] Dead references and stale phase status removed. — Ran the plan's grep -nE check, extended with Phase [0-9], uploadToInstagram and generateVideo. Output: empty. _(reported by implementation, not independently verified)_
- [x] Required Python and FFmpeg prerequisites documented. — README.md:26: Python 3.9 or newer is required; Python 3.12 is the recommended target. README.md:27: FFmpeg is required for video generation: brew install ffmpeg (macOS) or sudo apt-get install ffmpeg (Debian/Ubuntu). _(reported by implementation, not independently verified)_
- [x] Only README.md changed, with no whitespace errors. — git status --porcelain output: ' M README.md'. git diff --check produced no output. _(reported by implementation, not independently verified)_
- [x] Every README file or directory reference exists, except explicitly identified generated runtime paths. — Read-only Python audit compared extracted path tokens and expanded project-tree directories against git ls-files: 32 tracked paths, four explicitly marked runtime exceptions, zero missing paths. Exceptions are .env (README.md:41), data/, database/bot.db and logs/ (README.md:215–217). Documentation links at README.md:65–67 target tracked files. _(reported by acceptance, not independently verified)_
- [x] Installation instructions include FFmpeg and the required Python version. — README.md:26 states Python 3.9 or newer and recommends Python 3.12; README.md:27 requires FFmpeg and supplies both brew and apt-get installation commands. This matches the accepted plan's dependency baseline and DEC-034's Python 3.12 target. requirements.txt includes numpy>=1.26.2 and pandas>=2.1.3. _(reported by acceptance, not independently verified)_
- [x] All specifically prohibited dead references are removed. — Regex audit covering all eleven prohibited names, including migrate_legacy_data.py, the three missing documentation files, missing modules and obsolete test/script references, returned STALE REFERENCES: []. _(reported by acceptance, not independently verified)_
- [x] Existing features are no longer described as Coming Soon, Phase N or unchecked roadmap items. — Regex audit found no Coming Soon, numbered phase labels or unchecked items. README.md:12–18 describes implemented features. Supporting code includes src/services/instagram.py:69, src/controllers/orchestrator.py:135–173, src/controllers/telegram_bot.py:1193–1211 and src/analytics/performance_analyzer.py:327. _(reported by acceptance, not independently verified)_
- [x] Setup steps and updated descriptions match the code. — install.sh creates and activates venv, installs requirements.txt and copies .env.example; start_bot.sh activates venv and invokes main.py. Both scripts are tracked with executable mode 100755. README.md:54–58 matches arguments in main.py:103–128. Inspection confirmed 11 ORM tables, 10 repository classes, the Gemini default and the documented selection-weight floor. _(reported by acceptance, not independently verified)_
- [x] Only README.md is modified; no new documentation files or code changes. — git status --porcelain returned only ' M README.md'. git diff --stat reported one file changed, with 93 insertions and 204 deletions. git diff --check exited 0. _(reported by acceptance, not independently verified)_
- [x] Every file path referenced in README.md exists in the repository — I ran a grep over README.md for path tokens and checked each against git ls-files. 25 are OK (install.sh, start_bot.sh, .env.example, config/config.yaml, main.py, requirements.txt, START_HERE.md, plus 18 src/* modules). The only missing one is database/bot.db, which the README marks 'auto-created at runtime'. The grep for migrate_legacy_data, SETUP_GUIDE, PHASE1_COMPLETE, IMPLEMENTATION_STATUS, storage.py, content_sources, metrics_collector, Coming Soon, shitPostBot1, tests/unit and Phase returned nothing. _(reported by evaluation, not independently verified)_
- [x] README install steps include FFmpeg and the Python version actually required — README.md:26 reads '**Python 3.9 or newer is required; Python 3.12 is the recommended target.**'. README.md:27 reads '**FFmpeg is required** for video generation: `brew install ffmpeg` (macOS) or `sudo apt-get install ffmpeg` (Debian/Ubuntu).' _(reported by evaluation, not independently verified)_
- [x] Scope: only README.md modified — git status --porcelain output: ' M README.md' _(reported by evaluation, not independently verified)_
- [x] Deterministic verification — SKIPPED: the project has no verification commands configured and the change is docs-only. I judged the diff by manual read-only checks against the repository instead. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-055: merge by local:ratatosk
