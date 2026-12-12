---
task: BOT-020
run: RUN-0060
generated_at: 2026-12-05T13:41:19+00:00
---

# Verification Evidence — BOT-020

**Status:** Deterministic verification recorded below

## Acceptance criteria

- LocalAssetProvider accepts valid portrait images/videos inside asset_root and raises actionable errors on missing files, unsupported extensions, invalid duration/orientation, or out-of-root paths
- FakeAssetProvider generates deterministic local image files inside the target directory without network access
- AiVideoProvider stub raises ProviderNotConfiguredError containing 'not configured'
- All unit tests in tests/unit/test_asset_providers.py pass under tests/conftest.py no_real_network with python -m pytest -q tests

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-05T13:38:26+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-05T13:38:42+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-05T13:38:42+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-05T13:38:42+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-05T13:38:47+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-05T13:38:47+00:00 |

## Agent-reported checks

- [x] python -m compileall -q src (and tests/unit/test_asset_providers.py) — Ran `/opt/homebrew/bin/python3.12 -m compileall -q src tests/unit/test_asset_providers.py` in worktree /Users/ratatosk/.local/state/projectos/worktrees/shitpost-bot/RUN-0060; exited with code 0 (Python 3.12.15). _(reported by implementation, not independently verified)_
- [x] No forbidden stock-footage, requests, or src.utils.logger imports in src/assets/ — Ran `grep -rnE "requests|pexels|pixabay|reddit|youtube|elevenlabs|src\.utils\.logger" src/assets/`; returned no matches (CLEAN). _(reported by implementation, not independently verified)_
- [x] In-memory Python 3.12 runtime smoke verification of src/assets/ providers, binary PNG/JPEG/WEBP parsers, fake ffprobe video probing, path containment, and registry — Executed inline Python 3.12.15 script against src/assets/* (with minimal in-memory stubs only for uninstalled pydantic/yaml): verified protocol conformance, FakeAssetProvider determinism and LocalAssetProvider round-trip validation, JPEG/WEBP(VP8/VP8L/VP8X) dimension parsing, rotated video ffprobe probing with format.duration fallback, path/symlink escape rejection, scene_id sanitization, AiVideoProvider ProviderNotConfiguredError, and AssetProviderRegistry strict errors; output: ALL_CHECKS_PASSED (exit code 0). _(reported by implementation, not independently verified)_
- [ ] python -m pytest -q tests/unit/test_asset_providers.py and python -m pytest -q tests under no_real_network — Could not run in sandbox: `/opt/homebrew/bin/python3.12 -m pytest` failed with `No module named pytest` (`pip list` shows only pip 26.2.1 and wheel 0.48.0, and no `.venv` exists in the worktree). Ready for Project OS verification outside the sandbox. _(reported by implementation, not independently verified)_
- [x] LocalAssetProvider accepts valid portrait images and videos inside asset_root — Images: test_local_provider_accepts_portrait_png_relative_absolute_and_symlink (relative, absolute and in-root symlink paths) and test_local_provider_accepts_portrait_jpeg_and_webp_variants (JPEG SOF0/SOF2; WEBP VP8, VP8L, VP8X). Videos: test_local_provider_accepts_valid_portrait_videos (mp4, MOV, webm, mkv), test_local_provider_accepts_video_within_one_frame_tolerance_and_format_duration_fallback, and test_local_provider_accepts_coded_landscape_video_with_rotation_metadata. All pass (61 passed). _(reported by acceptance, not independently verified)_
- [x] LocalAssetProvider raises actionable errors on missing files, unsupported extensions, invalid duration/orientation, or out-of-root paths — Missing file: AssetNotFoundError naming the path (test_local_provider_rejects_missing_file_directory_and_none_asset_path). Unsupported extension: message lists the allowed extensions (test_local_provider_rejects_unsupported_extensions, plus the symlink-masking test). Orientation: message includes WxH and 'portrait' (test_local_provider_rejects_non_portrait_images and test_local_provider_rejects_non_portrait_videos). Duration: 'too short' or 'duration' (test_local_provider_rejects_invalid_video_duration_and_missing_stream). Out-of-root: '..', external absolute path, and file/directory symlink escapes via model_construct (test_local_provider_rejects_out_of_root_and_symlink_escapes). The provider calls validate_path_within_asset_root itself in local_provider.py acquire(). _(reported by acceptance, not independently verified)_
- [x] FakeAssetProvider generates deterministic local image files inside the target directory without network access — test_fake_provider_is_deterministic_offline_and_passes_local_validation: same path and identical bytes on repeat calls; path.parent == out_dir; changing seed, scene_id or prompt changes the output; the generated PNG passes LocalAssetProvider validation. test_fake_provider_defaults_to_asset_root_fake_subdir_and_sanitizes_scene_id keeps the output inside the directory. The implementation uses only stdlib struct, zlib and hashlib, with no network imports (grep found none). _(reported by acceptance, not independently verified)_
- [x] AiVideoProvider stub raises ProviderNotConfiguredError containing 'not configured' — ai_video_stub.py raises ProviderNotConfiguredError('ai_video provider not configured') unconditionally. test_ai_video_provider_raises_provider_not_configured_error asserts the exact message. The registry path is also covered by test_registry_raises_not_configured_for_mflux_and_ai_video_without_fallback. _(reported by acceptance, not independently verified)_
- [x] All unit tests in tests/unit/test_asset_providers.py pass under no_real_network with python -m pytest -q tests — I ran it myself: tests/unit/test_asset_providers.py → 61 passed; full tests/ → 307 passed. The autouse no_real_network fixture is at tests/conftest.py:119-130. The Project OS deterministic pytest run also exited 0. _(reported by acceptance, not independently verified)_
- [x] DEC-033: no stock downloading and no silent fallback — create_default_registry registers only local, fake and ai_video. test_registry_rejects_stock_and_unknown_providers_without_fallback raises UnknownAssetProviderError for pexels, pixabay, reddit, youtube and stock. AssetProviderRegistry.get never substitutes another provider. _(reported by acceptance, not independently verified)_
- [x] LocalAssetProvider accepts valid portrait images/videos inside asset_root and raises actionable errors on missing files, unsupported extensions, invalid duration/orientation, or out-of-root paths — Verified in diff (src/assets/local_provider.py): validates asset_root containment via validate_path_within_asset_root, checks file existence/type (AssetNotFoundError/AssetValidationError), checks allowed image/video extensions including symlink-masking defense, parses PNG/JPEG/WEBP headers in pure Python, enforces portrait height > width, and probes video streams via resolve_executable('ffprobe') with rotation handling, format.duration fallback, and duration tolerance. Covered by tests/unit/test_asset_providers.py (portrait PNG/JPEG/WEBP, mp4/MOV/webm/mkv, missing file, unsupported extensions, non-portrait, invalid/too-short duration, out-of-root/symlink escapes, ffprobe errors) and Project OS deterministic `.venv/bin/python -m pytest -q` (exit 0). _(reported by evaluation, not independently verified)_
- [x] FakeAssetProvider generates deterministic local image files inside the target directory without network access — Verified in diff (src/assets/fake_provider.py): pure stdlib hashlib + struct + zlib RGB PNG encoder with atomic write, scene_id sanitization, target_dir containment check, and zero network imports. Covered by test_fake_provider_is_deterministic_offline_and_passes_local_validation, test_fake_provider_defaults_to_asset_root_fake_subdir_and_sanitizes_scene_id, and test_fake_provider_rejects_non_positive_dimensions under autouse no_real_network; Project OS deterministic pytest exited 0. _(reported by evaluation, not independently verified)_
- [x] AiVideoProvider stub raises ProviderNotConfiguredError containing 'not configured' — Verified in diff (src/assets/ai_video_stub.py:28): acquire() unconditionally raises ProviderNotConfiguredError('ai_video provider not configured'). Verified via test_ai_video_provider_raises_provider_not_configured_error and test_registry_raises_not_configured_for_mflux_and_ai_video_without_fallback; Project OS deterministic pytest exited 0. _(reported by evaluation, not independently verified)_
- [x] All unit tests in tests/unit/test_asset_providers.py pass under tests/conftest.py no_real_network with python -m pytest -q tests — Project OS deterministic verification ran `.venv/bin/python -m pytest -q` (exit 0) and `.venv/bin/python -m compileall -q src main.py` (exit 0), with tests/conftest.py:119-130 providing the autouse no_real_network guard; QA acceptance review also confirmed 61 passed in tests/unit/test_asset_providers.py and 307 passed across tests/. _(reported by evaluation, not independently verified)_

## Human approval

- DEC-079: merge by tg:1685033650
