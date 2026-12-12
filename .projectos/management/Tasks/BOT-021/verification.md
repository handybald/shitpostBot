---
task: BOT-021
run: RUN-0076
generated_at: 2026-12-06T15:55:12+00:00
---

# Verification Evidence — BOT-021

**Status:** Deterministic verification recorded below

## Acceptance criteria

- Fake-executable unit test verifies exact subprocess argv list (no shell=True), output file placement inside asset_root, and deterministic sidecar JSON fields (prompt, seed, model, output_path, plan_id, scene_id)
- Unit tests verify missing mflux binary, missing model weights, and non-zero subprocess exit codes raise actionable errors naming the relevant config keys
- python -m pytest -q tests/unit/test_mflux_provider.py exits 0 with zero network calls

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-06T13:20:53+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-06T13:20:53+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-06T13:20:53+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-06T13:20:53+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-06T13:20:58+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-06T13:20:58+00:00 |

## Agent-reported checks

- [x] Full suite, first run — .venv/bin/python -m pytest -q on Python 3.12.15: exit 0; 400 passed, 298 warnings in 7.27s. _(reported by implementation, not independently verified)_
- [x] Full suite, second run — .venv/bin/python -m pytest -q: exit 0; 400 passed, 298 warnings in 3.77s. _(reported by implementation, not independently verified)_
- [x] Change scope and whitespace — git status --short lists only tests/unit/test_mflux_provider.py; git diff --check exited 0. _(reported by implementation, not independently verified)_

## Human approval

- DEC-094: merge by tg:1685033650
