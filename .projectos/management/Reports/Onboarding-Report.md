---
type: onboarding-report
project: shitpost-bot
generated_at: 2026-12-01T23:02:24+00:00
generator: pos onboard (deterministic discovery, read-only)
---

# Onboarding Report — shitpostBot

Generated from repository files only. No dependencies were installed and no project commands were executed.

## Verified Facts

- Files scanned (excluding vendored/build dirs): 76
- Languages by file extension: Python (45 files), Shell (2 files)
- Build/dependency manifests: requirements.txt
- Existing agent instruction files: AGENTS.md, CLAUDE.md
- CI configuration: none
- Git: {"branch": "feature/issue-2-reliable-scheduler", "base": "main", "has_commits": true, "dirty": true}
- Top-level entries: .env.example, .gitignore, .projectos/, .pytest_cache/, .venv/, AGENTS.md, CLAUDE.md, README.md, START_HERE.md, alembic.ini, alembic/, config/, generate_test_assets.py, install.sh, logs/, main.py, quick_setup.py, requirements.txt, scripts/, seed_database.py, setup_credentials.py, src/, start_bot.sh, tests/, validate_deployment.py

## Inferences

- Frameworks/libraries referenced in manifests: none
- Candidate verification commands (UNTRUSTED until you add them to `.projectos/config.yaml` → `verification`):
- none identified

## Existing Documentation

- `AGENTS.md`
- `CLAUDE.md`
- `README.md`
- `START_HERE.md`

## Documentation Gaps

- No test command could be identified from repository evidence.
- No CI configuration found.

## Risks

- Working tree has uncommitted changes; runs use isolated worktrees and will not include them.

## Unknowns

- Runtime architecture, deployment targets, and external integrations are not inferred from file names; run the onboarding agent workflow (`pos onboard <id> --agent`) or document them in `Knowledge/`.

## Recommendations

1. Review the candidate commands above and add the trusted ones to the project config.
2. Fill in `Overview.md` and `Knowledge/Architecture.md`.
3. Create initial tasks with `pos task create`.
