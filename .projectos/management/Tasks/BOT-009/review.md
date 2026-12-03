# Reviews — BOT-009

## review_approved

<!-- RUN-0041 · acceptance · qa · 2026-12-03T02:17:29+00:00 -->

README changes meet the acceptance criteria and planned scope.

### Findings

- none

### Acceptance criteria

- PASS: Every README file or directory reference exists, except explicitly identified generated runtime paths. — Read-only Python audit compared extracted path tokens and expanded project-tree directories against git ls-files: 32 tracked paths, four explicitly marked runtime exceptions, zero missing paths. Exceptions are .env (README.md:41), data/, database/bot.db and logs/ (README.md:215–217). Documentation links at README.md:65–67 target tracked files.
- PASS: Installation instructions include FFmpeg and the required Python version. — README.md:26 states Python 3.9 or newer and recommends Python 3.12; README.md:27 requires FFmpeg and supplies both brew and apt-get installation commands. This matches the accepted plan's dependency baseline and DEC-034's Python 3.12 target. requirements.txt includes numpy>=1.26.2 and pandas>=2.1.3.
- PASS: All specifically prohibited dead references are removed. — Regex audit covering all eleven prohibited names, including migrate_legacy_data.py, the three missing documentation files, missing modules and obsolete test/script references, returned STALE REFERENCES: [].
- PASS: Existing features are no longer described as Coming Soon, Phase N or unchecked roadmap items. — Regex audit found no Coming Soon, numbered phase labels or unchecked items. README.md:12–18 describes implemented features. Supporting code includes src/services/instagram.py:69, src/controllers/orchestrator.py:135–173, src/controllers/telegram_bot.py:1193–1211 and src/analytics/performance_analyzer.py:327.
- PASS: Setup steps and updated descriptions match the code. — install.sh creates and activates venv, installs requirements.txt and copies .env.example; start_bot.sh activates venv and invokes main.py. Both scripts are tracked with executable mode 100755. README.md:54–58 matches arguments in main.py:103–128. Inspection confirmed 11 ORM tables, 10 repository classes, the Gemini default and the documented selection-weight floor.
- PASS: Only README.md is modified; no new documentation files or code changes. — git status --porcelain returned only ' M README.md'. git diff --stat reported one file changed, with 93 insertions and 204 deletions. git diff --check exited 0.

## review_approved

<!-- RUN-0041 · evaluation · manager · 2026-12-03T02:18:00+00:00 -->

Approved. Only README.md changed. All the dead references are gone, every path in the README exists (database/bot.db is the one exception and is marked as created at runtime), and the prerequisites now state FFmpeg and Python ≥3.9 (3.12 recommended). Deterministic verification was SKIPPED because the project has no verification commands configured and this is a docs-only change. I judged the diff and checked it read-only against the repository instead.

### Findings

- [info] install.sh has no minimum Python version check; the README now says ≥3.9 with 3.12 recommended (DEC-034). Aligning the script is a separate code task. (`install.sh`)
- [info] The Performance section still makes unverified claims (WAL mode, ~100ms selection). The plan said to leave that section as it was, so this is not a regression. (`README.md`)

### Acceptance criteria

- PASS: Every file path referenced in README.md exists in the repository — I ran a grep over README.md for path tokens and checked each against git ls-files. 25 are OK (install.sh, start_bot.sh, .env.example, config/config.yaml, main.py, requirements.txt, START_HERE.md, plus 18 src/* modules). The only missing one is database/bot.db, which the README marks 'auto-created at runtime'. The grep for migrate_legacy_data, SETUP_GUIDE, PHASE1_COMPLETE, IMPLEMENTATION_STATUS, storage.py, content_sources, metrics_collector, Coming Soon, shitPostBot1, tests/unit and Phase returned nothing.
- PASS: README install steps include FFmpeg and the Python version actually required — README.md:26 reads '**Python 3.9 or newer is required; Python 3.12 is the recommended target.**'. README.md:27 reads '**FFmpeg is required** for video generation: `brew install ffmpeg` (macOS) or `sudo apt-get install ffmpeg` (Debian/Ubuntu).'
- PASS: Scope: only README.md modified — git status --porcelain output: ' M README.md'
- PASS: Deterministic verification — SKIPPED: the project has no verification commands configured and the change is docs-only. I judged the diff by manual read-only checks against the repository instead.
