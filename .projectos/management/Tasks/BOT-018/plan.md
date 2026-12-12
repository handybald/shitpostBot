# Plan — BOT-018

## Instructions for the developer (manager)

<!-- RUN-0051 · plan · manager · 2026-12-05T12:48:46+00:00 -->

## Acceptance criteria
1. `git grep -n '/usr/bin/' -- src` prints nothing.
2. No `ffmpeg`/`ffprobe` command list in `src/` starts with a bare string literal. Each one gets its binary from `resolve_executable(...)`. Check with `git grep -nE '"(ffmpeg|ffprobe)", "-' -- src`, which must print nothing.
3. `src/services/instagram.py` no longer contains `:nokey=1:nokey=1`. The ffprobe `-of` value there is exactly `default=noprint_wrappers=1:nokey=1`.
4. `tests/test_executables.py` exists and covers these cases: (a) a configured absolute override path that is executable is returned; (b) a configured bare command name is found with PATH lookup; (c) when nothing is configured, it falls back to PATH lookup of the default name; (d) when the binary is missing, it raises `ExecutableNotFoundError`, and the message contains the config key (for example `tools.ffmpeg_bin`), the env var name and the install hint; (e) a configured override that points to a missing or non-executable file raises `ExecutableNotFoundError` and does NOT silently fall back to PATH; (f) an empty string config value (what `${FFMPEG_BIN:}` produces when unset) counts as not configured.
5. `tests/test_paths.py` covers `asset_root()`/`output_root()`: the configured value is used, `~` is expanded, and the defaults are used when the value is unset or empty.
6. A test checks that the `InstagramService.get_video_duration` command uses the resolved ffprobe and has a single `nokey=1`. Mock `subprocess.run` and the resolver; do not run a real binary.
7. `config/config.yaml` has a `tools:` section with keys `ffmpeg_bin`, `ffprobe_bin`, `node_bin`, `npx_bin`, `mflux_bin`, and a `paths:` section with `asset_root`, `output_root`. All of them can be overridden by env vars.
8. `.projectos/management/Knowledge/Runbooks/local-render.md` exists. It documents Homebrew ffmpeg/ffprobe, Node LTS (node/npx), mflux, the tools.* and paths.* settings with their env vars, and the DEC-037 shared or synced asset_root setup. It contains no credentials, tokens or account identifiers. `Runbooks/README.md` links to it.
9. `python -m pytest -q tests` exits 0. Report the actual output in `verification`.

## Context (verified)
- `src/processors/video_generator.py:323` uses `"/usr/bin/ffmpeg"`. More bare calls are at :356 (ffprobe), :491 (ffmpeg) and :522 (ffprobe).
- `src/services/instagram.py:146-147` uses bare `"ffprobe"` with `nokey=1:nokey=1`.
- `src/processors/quality_checker.py:63` uses bare `"ffprobe"`.
- `src/services/content_downloader.py:209` uses bare `"ffmpeg"`. Switch it to the resolver too, for consistency.
- Config is read through `src/utils/config_loader.py`. `Config.get("a.b", default)` uses dot paths and returns `default` only for None. `substitute_env_vars` turns `${VAR:}` into `""` when VAR is unset. That `""` is NOT None, so the resolver and the path helpers must treat empty strings as "not configured".
- DEC-037 (accepted): providers run on the machine that invokes them, and assets move through a shared or synced asset root. Remote/SSH invocation is out of scope.
- Current hardcoded paths: `data/raw/videos` and `data/raw/music` (in `orchestrator.py:444-445,656-657`, `content_downloader.py:26-27` and `pexels_downloader.py:30-31`), and `video.output_dir: "data/output"` (read in `VideoGenerator.from_config`, video_generator.py:97).

## Implementation
### 1. `src/utils/executables.py` (new)
- `class ExecutableNotFoundError(FileNotFoundError)`: it keeps `name`, `config_key`, `env_var` and `install_hint` as attributes.
- A module-level registry, for example `TOOLS: dict[str, ToolSpec]` with a frozen dataclass `ToolSpec(config_key, env_var, install_hint)`:
  - ffmpeg → `tools.ffmpeg_bin`, `FFMPEG_BIN`, `brew install ffmpeg`
  - ffprobe → `tools.ffprobe_bin`, `FFPROBE_BIN`, `brew install ffmpeg (ffprobe ships with ffmpeg)`
  - node → `tools.node_bin`, `NODE_BIN`, `brew install node@22 (Node.js LTS)`
  - npx → `tools.npx_bin`, `NPX_BIN`, `installed with Node.js LTS: brew install node@22`
  - mflux → `tools.mflux_bin`, `MFLUX_BIN`, `uv tool install mflux (or pip install mflux)`
- `resolve_executable(name: str, config: Config | None = None) -> str`:
  1. If `config` is None, use `get_config_instance()`. Look up the spec; raise `KeyError`/`ValueError` for unknown names.
  2. Read `config.get(spec.config_key)`. If it is a non-empty string, call `os.path.expanduser`. If it contains a path separator, it must be an existing file with `os.access(path, os.X_OK)`, and the resolver returns `str(path)`. Otherwise use `shutil.which(value)`. If that check fails, raise `ExecutableNotFoundError` saying the configured value is invalid. Do not fall back to PATH.
  3. If nothing is configured, return `shutil.which(name)` when it finds the binary.
  4. Otherwise raise `ExecutableNotFoundError` with a message such as `"ffmpeg executable not found. Set tools.ffmpeg_bin in config/config.yaml (or env FFMPEG_BIN) to its path, or install it: brew install ffmpeg"`.
- Resolve at call time (no import-time resolution and no module-level cache), so tests and config changes take effect.
- Use type hints and a short module docstring, following the style of `config_loader.py`.

### 2. `src/utils/paths.py` (new, small)
- `asset_root(config=None) -> Path` reads `paths.asset_root`, with default `data/raw`.
- `output_root(config=None) -> Path` reads `paths.output_root`. The default is the existing `video.output_dir` value if set, otherwise `data/output`.
- Treat empty strings as unset and apply `expanduser()`. Relative paths stay relative to the CWD, which preserves current behaviour. Do not create directories in these helpers.

### 3. `config/config.yaml`
Add near the `video:` section:
```yaml
# External executables (DEC-037 / BOT-018). Empty = look up on PATH.
tools:
  ffmpeg_bin: ${FFMPEG_BIN:}
  ffprobe_bin: ${FFPROBE_BIN:}
  node_bin: ${NODE_BIN:}
  npx_bin: ${NPX_BIN:}
  mflux_bin: ${MFLUX_BIN:}

# Shared/synced asset root and render output root (DEC-037).
paths:
  asset_root: ${ASSET_ROOT:data/raw}
  output_root: ${OUTPUT_ROOT:data/output}
```
Leave `video.output_dir` in place for backward compatibility.

### 4. Call sites
- `video_generator.py`: replace the ffmpeg/ffprobe literals at :323, :356, :491 and :522 with `resolve_executable("ffmpeg")` / `resolve_executable("ffprobe")`. In `from_config`, set `output_dir=output_root(config)`. Keep the existing try/except structure. `ExecutableNotFoundError` will propagate from the ffmpeg steps; that is acceptable and intended.
- `instagram.py:146-147`: use `resolve_executable("ffprobe")` and fix `-of` to `default=noprint_wrappers=1:nokey=1`.
- `quality_checker.py:63`: use `resolve_executable("ffprobe")`.
- `content_downloader.py:209`: use `resolve_executable("ffmpeg")`.
- Asset root: replace `Path("data/raw/videos")` / `Path("data/raw/music")` with `asset_root() / "videos"` / `asset_root() / "music"` in `orchestrator.py` (both generate sites), `content_downloader.py:26-27` and `pexels_downloader.py:30-31`. The default `data/raw` keeps behaviour identical. Do not change anything else in these files.
- Do not add node/npx/mflux call sites. Those binaries are only registered; the Remotion and mflux providers are out of scope.

### 5. Tests
- `tests/test_executables.py`: build `Config({...})` objects directly (see `tests/test_config_loader.py` for style). Use `tmp_path` to create a fake executable (write a file, `chmod 0o755`) and a non-executable file. Use `monkeypatch.setenv("PATH", str(tmp_path))` or monkeypatch `shutil.which` for the PATH fallback and the missing-binary cases. Never depend on a real ffmpeg being installed.
- `tests/test_paths.py`: test the defaults, the configured value, empty-string handling and `~` expansion.
- Extend `tests/test_instagram_service.py` (or add to it) with the ffprobe command test: monkeypatch `src.services.instagram.resolve_executable` and `subprocess.run`, then assert on the argv.
- Optionally, add one test that `load_config()` on the real `config/config.yaml`, with FFMPEG_BIN unset, yields `tools.ffmpeg_bin == ""` and `paths.asset_root == "data/raw"`.

### 6. Knowledge
- Create `.projectos/management/Knowledge/Runbooks/local-render.md` (short, with `type: knowledge` frontmatter like the other Knowledge files). Cover:
  - prerequisites on Apple-Silicon Macs: `brew install ffmpeg`, Node LTS via `brew install node@22`, and mflux (on the machine that generates images)
  - checking them with `ffmpeg -version`, `ffprobe -version`, `node --version` and `npx --version`
  - setting `FFMPEG_BIN` etc. when a binary is not on PATH (for example `/opt/homebrew/bin/ffmpeg`)
  - the DEC-037 two-Mac setup: images are generated locally on the MacBook Air and rendering happens locally on the Mac mini. Both point `ASSET_ROOT` at the same synced or shared folder (for example an iCloud/Syncthing/SMB folder), with the layout `videos/` and `music/` under it. `OUTPUT_ROOT` is set per machine. Syncing is a manual or sync-tool step, and there is no SSH transfer.
  - the `ExecutableNotFoundError` message and how to fix it
  - No credentials, tokens, hostnames or account IDs.
- Add a bullet linking it in `.projectos/management/Knowledge/Runbooks/README.md`.
- Do not touch Tasks/ or Decisions/.

## Verification to report
Report the output of `git grep -n '/usr/bin/' -- src`, of `git grep -nE '"(ffmpeg|ffprobe)", "-' -- src`, and of `grep -n 'nokey' src/services/instagram.py`. Run `python -m pytest -q tests` with Python 3.12 (`.venv/bin/python` if it exists) and paste the summary line. If the sandbox cannot run pytest, say so explicitly; do not claim it passed.

## Out of scope
Remotion renderer, automatic installation of binaries, SSH or remote asset transfer, and changes to the requirements.txt dependencies.

## Human follow-ups
- On each Mac, check the real binaries: `python -c "from src.utils.executables import resolve_executable as r; print(r('ffmpeg'), r('ffprobe'))"`.
- Set up the synced `ASSET_ROOT` folder on both machines.
