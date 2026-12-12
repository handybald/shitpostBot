---
task: BOT-018
run: RUN-0051
generated_at: 2026-12-05T13:09:13+00:00
---

# Verification Evidence — BOT-018

**Status:** Deterministic verification recorded below

## Acceptance criteria

- git grep -n '/usr/bin/' -- src prints nothing
- Unit tests verify resolve_executable() resolves configured override paths, falls back to PATH, and raises ExecutableNotFoundError naming the config key and install hint when missing
- instagram.py:147 no longer contains duplicated ':nokey=1:nokey=1'
- .projectos/management/Knowledge/Runbooks/local-render.md documents ffmpeg, Node LTS, and DEC-037 synced asset_root setup without any credentials
- python -m pytest -q tests exits 0

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-05T12:53:48+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-05T12:54:04+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-05T12:54:04+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-05T12:54:04+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-05T12:54:05+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-05T12:54:05+00:00 |

## Agent-reported checks

- [x] No /usr/bin/ paths remain in src/ — Ran `grep -rn '/usr/bin/' src` in the worktree: returned no matches (note: `git grep` could not run inside sandbox because the worktree `.git` file points outside the sandbox, returning `fatal: not a git repository: (null)`). _(reported by implementation, not independently verified)_
- [x] No bare ffmpeg/ffprobe string literals start command lists in src/ — Ran `grep -rnE '"(ffmpeg|ffprobe)", "-' src` in the worktree: returned no matches. Inspected `grep -rnE 'ffmpeg|ffprobe' src`: all subprocess invocations in video_generator.py, instagram.py, quality_checker.py, and content_downloader.py call `resolve_executable(...)`. _(reported by implementation, not independently verified)_
- [x] src/services/instagram.py uses a single nokey=1 flag in ffprobe -of — Ran `grep -n 'nokey' src/services/instagram.py`: `148:                "-of", "default=noprint_wrappers=1:nokey=1",`. Also ran Python 3.12 stubbed check verifying `InstagramService.get_video_duration` passes resolved ffprobe and exact `-of default=noprint_wrappers=1:nokey=1` (`INSTAGRAM_DURATION_CHECK_PASSED`). _(reported by implementation, not independently verified)_
- [x] Python syntax compilation and stdlib logic checks for executables.py and paths.py — Ran `/opt/homebrew/bin/python3.12 -m compileall -q src tests` (exit 0, `compileall OK`) and a Python 3.12.15 self-check exercising absolute override, tilde expansion, bare command PATH lookup, empty/unset fallback, missing/non-executable/directory override rejection without PATH fallback, missing binary error attributes/message for all 5 tools, unknown tool ValueError, and asset_root/output_root defaults/legacy fallback/tilde expansion/no-mkdir (`ALL_STDLIB_SELF_CHECKS_PASSED`). _(reported by implementation, not independently verified)_
- [x] .projectos/management/Knowledge/Runbooks/local-render.md documents ffmpeg, Node LTS, mflux, tools.*/paths.* settings, and DEC-037 synced asset_root without credentials, and Runbooks/README.md links to it — Created and inspected `.projectos/management/Knowledge/Runbooks/local-render.md` (86 lines, `type: knowledge` frontmatter, no credentials/tokens/hostnames/account IDs) and updated `.projectos/management/Knowledge/Runbooks/README.md` line 6 to link to `local-render.md`. _(reported by implementation, not independently verified)_
- [ ] python -m pytest -q tests exits 0 — Could not execute pytest in the sandbox: no `.venv` exists in the isolated worktree, `/opt/homebrew/bin/python3.12` (3.12.15) has only pip/wheel installed (`No module named pytest`), and the sandbox has no network access to install requirements.txt. Deferred to Project OS external verification. _(reported by implementation, not independently verified)_
- [x] git grep -n '/usr/bin/' -- src prints nothing — `git grep -n '/usr/bin/' -- src` printed nothing. A filesystem `grep -rn '/usr/bin/' src` also printed nothing. _(reported by acceptance, not independently verified)_
- [x] Unit tests verify resolve_executable() resolves configured override paths, falls back to PATH, and raises ExecutableNotFoundError naming config key and install hint when missing — tests/test_executables.py covers each case. Override paths: test_configured_absolute_executable_path_is_returned, test_configured_path_expands_tilde and test_configured_bare_command_name_uses_path_lookup. PATH fallback: test_unconfigured_falls_back_to_path_lookup and test_empty_config_value_treated_as_unconfigured (with '', whitespace and None). Missing binary: test_missing_binary_raises_error_with_config_key_env_and_hint, run for all 5 tools, asserts err.config_key, err.env_var and err.install_hint, and that config_key, env_var and install_hint all appear in str(err). Invalid overrides do not fall back to PATH: test_configured_missing_path_does_not_fall_back_to_path, test_configured_non_executable_file_does_not_fall_back_to_path, test_configured_directory_is_rejected_without_path_fallback and test_configured_missing_bare_command_does_not_fall_back_to_default_name. All passed. _(reported by acceptance, not independently verified)_
- [x] instagram.py:147 no longer contains duplicated ':nokey=1:nokey=1' — `grep -n nokey src/services/instagram.py` shows only line 148: `"-of", "default=noprint_wrappers=1:nokey=1",`. tests/test_instagram_service.py::TestGetVideoDuration::test_uses_resolved_ffprobe_and_single_nokey_flag asserts the exact -of value and that the resolved ffprobe path is argv[0]. It passed. _(reported by acceptance, not independently verified)_
- [x] local-render.md documents ffmpeg, Node LTS, and DEC-037 synced asset_root setup without credentials — The runbook has these sections: Prerequisites (`brew install ffmpeg`, `brew install node@22` for Node LTS, mflux), a config table of tools.* and paths.* with their env vars, a 'Two-Mac workflow (DEC-037)' section on the synced ASSET_ROOT with the videos/ and music/ layout, and ExecutableNotFoundError troubleshooting. A grep for token|password|secret|key= found nothing, and no hostnames or account IDs appear. Runbooks/README.md links to it. _(reported by acceptance, not independently verified)_
- [x] python -m pytest -q tests exits 0 — `.venv/bin/python -m pytest -q -p no:cacheprovider tests` gave `121 passed, 137 warnings in 0.43s` (exit 0). Project OS's own deterministic run of `.venv/bin/python -m pytest -q` also exited 0. _(reported by acceptance, not independently verified)_
- [x] Plan AC2: no bare ffmpeg/ffprobe string literal starts a command list in src — `git grep -nE '"(ffmpeg|ffprobe)", "-' -- src` printed nothing. The remaining 'ffmpeg'/'ffprobe' matches in src are only the TOOLS registry, docstrings and _ffmpeg_filter_escape. _(reported by acceptance, not independently verified)_
- [x] Plan AC7: config.yaml tools.* and paths.* keys with env overrides — config/config.yaml has a tools section (ffmpeg_bin, ffprobe_bin, node_bin, npx_bin, mflux_bin as ${X_BIN:}) and a paths section (asset_root ${ASSET_ROOT:data/raw}, output_root ${OUTPUT_ROOT:data/output}). test_real_config_yaml_defaults_and_env_overrides checks the defaults and the env overrides against the real file. It passed. _(reported by acceptance, not independently verified)_
- [x] Plan AC5: tests/test_paths.py covers configured value, ~ expansion, defaults when unset/empty — tests/test_paths.py has 7 tests covering asset_root and output_root: the defaults, empty and whitespace values, None, ~ expansion, the legacy video.output_dir fallback, and that no directory is created. All passed. _(reported by acceptance, not independently verified)_
- [x] git grep -n '/usr/bin/' -- src prints nothing — Ran `git grep -n '/usr/bin/' -- src` in the worktree: no output. The ffmpeg/ffprobe call sites in video_generator.py (lines 325, 358, 493, 524), quality_checker.py:64, instagram.py:147 and content_downloader.py:212 all use resolve_executable(...). _(reported by evaluation, not independently verified)_
- [x] Unit tests verify resolve_executable() resolves configured override paths, falls back to PATH, and raises ExecutableNotFoundError naming the config key and install hint when missing — tests/test_executables.py covers: an absolute override path, `~` expansion, a bare command name found through PATH, PATH fallback when nothing is configured, empty/whitespace/None values treated as unset, and a parametrised missing-binary test for all 5 tools that checks the config_key, env_var and install_hint attributes and that they appear in the message. It also checks that a missing, non-executable or directory override raises without falling back to PATH. _(reported by evaluation, not independently verified)_
- [x] instagram.py:147 no longer contains duplicated ':nokey=1:nokey=1' — `grep -n nokey src/services/instagram.py` returns only line 148: `"-of", "default=noprint_wrappers=1:nokey=1"`. TestGetVideoDuration in tests/test_instagram_service.py checks the exact -of value and the resolved ffprobe path. _(reported by evaluation, not independently verified)_
- [x] .projectos/management/Knowledge/Runbooks/local-render.md documents ffmpeg, Node LTS, and DEC-037 synced asset_root setup without any credentials — The runbook covers `brew install ffmpeg`, `brew install node@22` (Node.js LTS), mflux, a table of the tools.*/paths.* settings and their env vars, the DEC-037 two-Mac synced ASSET_ROOT layout (videos/ and music/), and troubleshooting. A grep for token/password/secret finds nothing, and it names no hostnames or accounts. The Runbooks README links to it. _(reported by evaluation, not independently verified)_
- [x] python -m pytest -q tests exits 0 — Project OS ran `.venv/bin/python -m pytest -q`: exit 0. I re-ran it in the worktree: `121 passed, 137 warnings in 0.41s`. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-070: merge by tg:1685033650
