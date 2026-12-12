# Reviews — BOT-018

## review_approved

<!-- RUN-0051 · acceptance · qa · 2026-12-05T12:54:53+00:00 -->

BOT-018 meets all 5 acceptance criteria. I checked each one against the working tree and ran the full test suite (121 passed). I found no high or critical issues, only a few low/info ones.

### Findings

- [low] Nothing tests the rewired call sites beyond instagram. Nothing checks that video_generator.generate/generate_two_part, quality_checker.get_video_info or content_downloader use resolve_executable; this is confirmed only by grep. asset_root wiring in orchestrator, content_downloader and pexels_downloader is also untested. (`src/processors/video_generator.py`)
- [low] ContentDownloader and PexelsDownloader call asset_root() in __init__ and then mkdir. If ASSET_ROOT points to an unmounted SMB share or an offline sync folder, mkdir creates a local directory at that path, or raises when /Volumes is not writable. Inference from the code; the runbook does not warn about it. (`src/services/content_downloader.py`)
- [info] output_root falls back to the legacy video.output_dir only when paths.output_root is empty. config.yaml always sets paths.output_root (default data/output), so a user who changes only video.output_dir will see that change ignored. Defaults are identical, so behaviour is unchanged unless someone edited video.output_dir. (`src/utils/paths.py`)
- [info] Test-suite noise from pre-existing code: 137 warnings, including SQLAlchemy LegacyAPIWarning at repositories.py:305. These are not introduced by this diff. (`src/database/repositories.py`)

### Acceptance criteria

- PASS: git grep -n '/usr/bin/' -- src prints nothing — `git grep -n '/usr/bin/' -- src` printed nothing. A filesystem `grep -rn '/usr/bin/' src` also printed nothing.
- PASS: Unit tests verify resolve_executable() resolves configured override paths, falls back to PATH, and raises ExecutableNotFoundError naming config key and install hint when missing — tests/test_executables.py covers each case. Override paths: test_configured_absolute_executable_path_is_returned, test_configured_path_expands_tilde and test_configured_bare_command_name_uses_path_lookup. PATH fallback: test_unconfigured_falls_back_to_path_lookup and test_empty_config_value_treated_as_unconfigured (with '', whitespace and None). Missing binary: test_missing_binary_raises_error_with_config_key_env_and_hint, run for all 5 tools, asserts err.config_key, err.env_var and err.install_hint, and that config_key, env_var and install_hint all appear in str(err). Invalid overrides do not fall back to PATH: test_configured_missing_path_does_not_fall_back_to_path, test_configured_non_executable_file_does_not_fall_back_to_path, test_configured_directory_is_rejected_without_path_fallback and test_configured_missing_bare_command_does_not_fall_back_to_default_name. All passed.
- PASS: instagram.py:147 no longer contains duplicated ':nokey=1:nokey=1' — `grep -n nokey src/services/instagram.py` shows only line 148: `"-of", "default=noprint_wrappers=1:nokey=1",`. tests/test_instagram_service.py::TestGetVideoDuration::test_uses_resolved_ffprobe_and_single_nokey_flag asserts the exact -of value and that the resolved ffprobe path is argv[0]. It passed.
- PASS: local-render.md documents ffmpeg, Node LTS, and DEC-037 synced asset_root setup without credentials — The runbook has these sections: Prerequisites (`brew install ffmpeg`, `brew install node@22` for Node LTS, mflux), a config table of tools.* and paths.* with their env vars, a 'Two-Mac workflow (DEC-037)' section on the synced ASSET_ROOT with the videos/ and music/ layout, and ExecutableNotFoundError troubleshooting. A grep for token|password|secret|key= found nothing, and no hostnames or account IDs appear. Runbooks/README.md links to it.
- PASS: python -m pytest -q tests exits 0 — `.venv/bin/python -m pytest -q -p no:cacheprovider tests` gave `121 passed, 137 warnings in 0.43s` (exit 0). Project OS's own deterministic run of `.venv/bin/python -m pytest -q` also exited 0.
- PASS: Plan AC2: no bare ffmpeg/ffprobe string literal starts a command list in src — `git grep -nE '"(ffmpeg|ffprobe)", "-' -- src` printed nothing. The remaining 'ffmpeg'/'ffprobe' matches in src are only the TOOLS registry, docstrings and _ffmpeg_filter_escape.
- PASS: Plan AC7: config.yaml tools.* and paths.* keys with env overrides — config/config.yaml has a tools section (ffmpeg_bin, ffprobe_bin, node_bin, npx_bin, mflux_bin as ${X_BIN:}) and a paths section (asset_root ${ASSET_ROOT:data/raw}, output_root ${OUTPUT_ROOT:data/output}). test_real_config_yaml_defaults_and_env_overrides checks the defaults and the env overrides against the real file. It passed.
- PASS: Plan AC5: tests/test_paths.py covers configured value, ~ expansion, defaults when unset/empty — tests/test_paths.py has 7 tests covering asset_root and output_root: the defaults, empty and whitespace values, None, ~ expansion, the legacy video.output_dir fallback, and that no directory is created. All passed.

## review_approved

<!-- RUN-0051 · evaluation · manager · 2026-12-05T12:55:24+00:00 -->

BOT-018 approved. All 5 acceptance criteria are met, and the deterministic verification passed. I re-ran the test suite in the worktree (`.venv/bin/python -m pytest -q`: 121 passed). `git grep '/usr/bin/' -- src` prints nothing. No ffmpeg or ffprobe command list starts with a bare string literal any more. The doubled `:nokey=1:nokey=1` in instagram.py is fixed. The local-render runbook exists, is linked from the Runbooks README, and contains no credentials.

### Findings

- [info] ContentDownloader and PexelsDownloader call asset_root() in __init__ with no argument, so they use the global config singleton. That is acceptable and matches existing patterns, but they cannot be given a config for testing. (`src/services/content_downloader.py`)
- [info] node, npx and mflux are only registered in the resolver; no code calls them yet. This matches the scope (the Remotion and mflux providers are out of scope). (`src/utils/executables.py`)
- [low] Under the default config, video.output_dir is now redundant because paths.output_root takes precedence. It is kept as a legacy fallback, so values in the two settings can drift apart without anyone noticing. (`config/config.yaml`)

### Acceptance criteria

- PASS: git grep -n '/usr/bin/' -- src prints nothing — Ran `git grep -n '/usr/bin/' -- src` in the worktree: no output. The ffmpeg/ffprobe call sites in video_generator.py (lines 325, 358, 493, 524), quality_checker.py:64, instagram.py:147 and content_downloader.py:212 all use resolve_executable(...).
- PASS: Unit tests verify resolve_executable() resolves configured override paths, falls back to PATH, and raises ExecutableNotFoundError naming the config key and install hint when missing — tests/test_executables.py covers: an absolute override path, `~` expansion, a bare command name found through PATH, PATH fallback when nothing is configured, empty/whitespace/None values treated as unset, and a parametrised missing-binary test for all 5 tools that checks the config_key, env_var and install_hint attributes and that they appear in the message. It also checks that a missing, non-executable or directory override raises without falling back to PATH.
- PASS: instagram.py:147 no longer contains duplicated ':nokey=1:nokey=1' — `grep -n nokey src/services/instagram.py` returns only line 148: `"-of", "default=noprint_wrappers=1:nokey=1"`. TestGetVideoDuration in tests/test_instagram_service.py checks the exact -of value and the resolved ffprobe path.
- PASS: .projectos/management/Knowledge/Runbooks/local-render.md documents ffmpeg, Node LTS, and DEC-037 synced asset_root setup without any credentials — The runbook covers `brew install ffmpeg`, `brew install node@22` (Node.js LTS), mflux, a table of the tools.*/paths.* settings and their env vars, the DEC-037 two-Mac synced ASSET_ROOT layout (videos/ and music/), and troubleshooting. A grep for token/password/secret finds nothing, and it names no hostnames or accounts. The Runbooks README links to it.
- PASS: python -m pytest -q tests exits 0 — Project OS ran `.venv/bin/python -m pytest -q`: exit 0. I re-ran it in the worktree: `121 passed, 137 warnings in 0.41s`.
