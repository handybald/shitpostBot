# Plan — BOT-021

## Instructions for the developer (manager)

<!-- RUN-0069 · plan · manager · 2026-12-06T00:04:07+00:00 -->

## Acceptance criteria

- [ ] `src/assets/mflux_provider.py` defines `MFluxImageProvider` implementing the `AssetProvider` protocol (`name == "mflux"`), along with `MFluxModelWeightsError(AssetError)` and `MFluxExecutionError(AssetError)`, all re-exported from `src/assets/__init__.py`.
- [ ] `src/assets/registry.py` registers `MFluxImageProvider(asset_root=asset_root, config=config)` in `create_default_registry()` and forwards `plan_id=plan.plan_id` from `acquire_for_plan()` through `acquire_for_scene()` to providers that accept `plan_id`.
- [ ] `config/config.yaml` defines `assets.mflux` with DEC-043 defaults (`model: ${MFLUX_MODEL:schnell}`, `quantize: ${MFLUX_QUANTIZE:4}`, `steps: ${MFLUX_STEPS:4}`, `width: ${MFLUX_WIDTH:1080}`, `height: ${MFLUX_HEIGHT:1920}`, `output_subdir: ${MFLUX_OUTPUT_SUBDIR:mflux}`, `model_path: ${MFLUX_MODEL_PATH:}`, `timeout_sec: ${MFLUX_TIMEOUT_SEC:600}`) so `load_config()` emits zero unset-variable warnings.
- [ ] `MFluxImageProvider.acquire()` resolves the `mflux` executable via `src.utils.executables.resolve_executable("mflux", config=...)`, invokes `subprocess.run(argv, shell=False, ...)` strictly with an argv list (never `shell=True`), places outputs strictly inside `paths.asset_root`, validates the generated PNG header and portrait dimensions (`height > width`), and atomically writes a deterministic UTF-8 sidecar JSON (`<output_stem>.json`) containing `plan_id`, `scene_id`, `prompt`, `negative_prompt`, `seed`, `model`, `quantize`, `steps`, `width`, `height`, and `output_path` (POSIX path relative to `asset_root`).
- [ ] Missing `mflux` binary propagates `ExecutableNotFoundError` naming `tools.mflux_bin` and `MFLUX_BIN`; missing local model weights (pre-flight missing/empty `assets.mflux.model_path` or subprocess stderr indicating missing local weights/cache) raises `MFluxModelWeightsError` naming `assets.mflux.model` and `assets.mflux.model_path`; other non-zero exit codes, timeouts, or missing output files raise `MFluxExecutionError` naming the exit code and relevant config keys (`tools.mflux_bin`, `assets.mflux.model`, `assets.mflux.quantize`, `assets.mflux.steps`, or `assets.mflux.timeout_sec`).
- [ ] `tests/unit/test_mflux_provider.py` uses fake executable scripts in `tmp_path` and passes `python -m pytest -q tests/unit/test_mflux_provider.py` with exit code 0 and zero network calls.
- [ ] `tests/unit/test_asset_providers.py` is updated for `"mflux"` registration in `create_default_registry()` and passes `python -m pytest -q` (full suite) with exit code 0 and zero network calls.

---

## Implementation instructions

### 1. Add `assets.mflux.*` configuration in `config/config.yaml`

Add an `assets:` section immediately after `paths:` (around line 42 of `config/config.yaml`) using `${ENV_VAR:default}` syntax so `src/utils/config_loader.py` resolves defaults without warnings and converts integer defaults cleanly:

```yaml
# Local AI image generation settings (DEC-037 / DEC-043 / BOT-021).
assets:
  mflux:
    model: ${MFLUX_MODEL:schnell}          # FLUX.1-schnell (DEC-043); override with "dev" on M5
    quantize: ${MFLUX_QUANTIZE:4}          # 4-bit for 16 GB compatibility; override with 8 on M5
    steps: ${MFLUX_STEPS:4}                # 4 steps for schnell; override (e.g. 20) for dev
    width: ${MFLUX_WIDTH:1080}             # 9:16 portrait width
    height: ${MFLUX_HEIGHT:1920}           # 9:16 portrait height
    output_subdir: ${MFLUX_OUTPUT_SUBDIR:mflux}
    model_path: ${MFLUX_MODEL_PATH:}       # Optional local model weights dir; empty = mflux local cache
    timeout_sec: ${MFLUX_TIMEOUT_SEC:600}  # Subprocess timeout in seconds
```

Notes:
- `tools.mflux_bin` (`MFLUX_BIN`) and `paths.asset_root` (`ASSET_ROOT`) already exist in `config/config.yaml:36,40` and `src/utils/executables.py:44-48`. Do not rename them.

---

### 2. Create `src/assets/mflux_provider.py`

Follow existing conventions in `src/assets/local_provider.py` and `src/assets/fake_provider.py` (`from __future__ import annotations`, stdlib only, type annotations, docstrings, no network calls).

#### Defaults & constants
- `DEFAULT_MFLUX_MODEL = "schnell"`
- `DEFAULT_MFLUX_QUANTIZE = 4`
- `DEFAULT_MFLUX_STEPS = 4`
- `DEFAULT_MFLUX_WIDTH = VIDEO_WIDTH` (`1080`)
- `DEFAULT_MFLUX_HEIGHT = VIDEO_HEIGHT` (`1920`)
- `DEFAULT_MFLUX_OUTPUT_SUBDIR = "mflux"`
- `DEFAULT_MFLUX_TIMEOUT_SEC = 600.0`

#### Exceptions
- `class MFluxModelWeightsError(AssetError):` — raised when configured local model weights are missing/empty or `mflux` fails due to missing local weights/cache.
- `class MFluxExecutionError(AssetError):` — raised when invoking `mflux` fails with a non-zero exit code, times out, raises `OSError`, or exits 0 without producing a non-empty output file.

#### `MFluxImageProvider` class
- `name: str = "mflux"`
- `__init__` signature:
  ```python
  def __init__(
      self,
      asset_root: Optional[Path | str] = None,
      *,
      config: Optional[Config] = None,
      model: object = _UNSET,
      quantize: object = _UNSET,
      steps: object = _UNSET,
      width: object = _UNSET,
      height: object = _UNSET,
      output_subdir: object = _UNSET,
      model_path: object = _UNSET,
      timeout_sec: object = _UNSET,
  ) -> None:
  ```
  - Resolve `self._config = config`.
  - Resolve `self._asset_root`: explicit `asset_root` if provided, else `src.utils.paths.asset_root(config)`; normalize via `.expanduser().resolve(strict=False)`. Expose read-only `@property def asset_root(self) -> Path`.
  - Read config values from `assets.mflux.*` when constructor overrides are `_UNSET`:
    - If `config is None`, read defaults via `get_config_instance()` ONLY if needed, or even safer: check how `LocalAssetProvider` and `FakeAssetProvider` work — `get_asset_root(config)` falls back to `get_config_instance()`, and `resolve_executable("mflux", config=self._config)` falls back to `get_config_instance()`. For `assets.mflux.*`, if `config is not None` read from `config.get("assets.mflux.<key>")`, otherwise use the DEC-043 constants (or read from `get_config_instance()` when `config is None`? Be careful: `get_config_instance()` reads real `config/config.yaml`, which now has the exact DEC-043 defaults, AND allows env var overrides to work when `MFluxImageProvider()` is constructed with no args!). Verify in tests that `Config({})` cleanly falls back to DEC-043 defaults (`schnell`, `4`, `4`, `1080`, `1920`, `"mflux"`, `None`, `600.0`).
    - Handle `quantize`: if `assets.mflux.quantize` is explicitly set to `""` or `None` in the raw `assets.mflux` dict (or passed as `quantize=None` to `__init__`), treat quantization as disabled (`self._quantize = None`); if the key is absent, default to `4`; if set, validate positive `int` (reject `bool`, `<= 0`, non-int strings; convert numeric strings via `int()` if needed) or raise `AssetValidationError` naming `assets.mflux.quantize`.
    - Validate `model` (non-empty `str` after `.strip()`), `steps` (positive `int`, not `bool`), `width` and `height` (positive `int`, not `bool`, portrait `height > width` — raise `AssetValidationError` naming `assets.mflux.width` / `assets.mflux.height`), `output_subdir` (validate strictly inside `self._asset_root` using `validate_path_within_asset_root(output_subdir, self._asset_root)` — raise `AssetValidationError` naming `assets.mflux.output_subdir` on escape/empty/`..`), `timeout_sec` (positive finite float).
    - Keep `model_path` optional (`Optional[str]`): strip whitespace; treat `None` / `""` as unset (`None`). Do **not** require `model_path` to exist during `__init__` (so `create_default_registry()` never crashes at startup on machines without weights); validate it during `acquire()`!

#### `acquire()` method
Signature:
```python
def acquire(
    self,
    scene: Scene,
    *,
    output_dir: Optional[Path] = None,
    seed: int = 0,
    width: Optional[int] = None,
    height: Optional[int] = None,
    plan_id: Optional[str] = None,
) -> ResolvedAsset:
```
Step-by-step behaviour:
1. **Validate inputs**:
   - `prompt = scene.visual_prompt.strip()` (if empty, raise `AssetValidationError`).
   - `negative_prompt = (scene.negative_prompt or "").strip()`.
   - `seed`: must be `int` (not `bool`) and `>= 0`; else raise `AssetValidationError`.
   - `resolved_width` / `resolved_height`: use `self._width` / `self._height` if `None`; validate positive `int` (not `bool`) and portrait (`resolved_height > resolved_width`), else raise `AssetValidationError`.
   - `normalized_plan_id`: if `plan_id is not None`, strip whitespace (treat blank string as `None` or raise `AssetValidationError` if non-str).
2. **Resolve and validate output paths inside `asset_root`**:
   - If `output_dir is None`:
     `target_dir = (self._asset_root / self._output_subdir).resolve(strict=False)`
   - Else:
     `target_dir = Path(output_dir).expanduser().resolve(strict=False)`
     Verify `target_dir.is_relative_to(self._asset_root)` (reject any `output_dir` outside `self._asset_root` with `AssetValidationError` naming `paths.asset_root`). Also reject `..` segments in raw `output_dir` if desired, and verify containment after `.resolve(strict=False)`.
   - Compute deterministic filename:
     - Hash canonical JSON (`sort_keys=True`) of `{"plan_id": normalized_plan_id, "scene_id": scene.scene_id, "prompt": prompt, "negative_prompt": negative_prompt, "seed": seed, "model": self._model, "quantize": self._quantize, "steps": self._steps, "width": resolved_width, "height": resolved_height}` with `hashlib.sha256(...).hexdigest()[:12]`.
     - Sanitize `scene.scene_id` (and `normalized_plan_id` when present) using `re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")[:64]`.
     - Filename: `f"{safe_plan}_{safe_scene}_{digest_hex}.png"` when `normalized_plan_id` is set, else `f"{safe_scene}_{digest_hex}.png"`.
     - `output_path = (target_dir / filename).resolve(strict=False)`
     - `sidecar_path = output_path.with_suffix(".json")`
     - Verify both `output_path.is_relative_to(self._asset_root)` and `output_path.is_relative_to(target_dir)` (and same for `sidecar_path`).
3. **Resolve executable via `src/utils/executables.py`**:
   - `mflux_bin = resolve_executable("mflux", config=self._config)`
   - Let `ExecutableNotFoundError` propagate untouched (it already names `tools.mflux_bin`, `MFLUX_BIN`, and the install hint).
4. **Pre-flight local model weights check**:
   - If `self._model_path is not None`:
     `resolved_model_path = Path(self._model_path).expanduser().resolve(strict=False)`
     If `not resolved_model_path.exists()` or (`resolved_model_path.is_dir()` and not any(resolved_model_path.iterdir())):
       raise `MFluxModelWeightsError` naming `assets.mflux.model_path` (`MFLUX_MODEL_PATH`) and `assets.mflux.model` (`MFLUX_MODEL`), stating the missing/empty path and noting that local weights must be pre-downloaded (automatic download is out of scope).
   - Also, if `self._model_path is None` and `self._model` looks like a local path (`self._model.startswith(("/", "./", "../", "~/"))`):
     if `not Path(self._model).expanduser().exists()`:
       raise `MFluxModelWeightsError` naming `assets.mflux.model` and `assets.mflux.model_path`.
5. **Create `target_dir` and build exact subprocess argv list**:
   - `target_dir.mkdir(parents=True, exist_ok=True)`
   - Build exact deterministic `argv: list[str]`:
     ```python
     argv: list[str] = [
         mflux_bin,
         "--model",
         self._model,
         "--prompt",
         prompt,
     ]
     if negative_prompt:
         argv.extend(["--negative-prompt", negative_prompt])
     if self._quantize is not None:
         argv.extend(["--quantize", str(self._quantize)])
     if resolved_model_path is not None:
         argv.extend(["--path", str(resolved_model_path)])
     argv.extend(
         [
             "--steps",
             str(self._steps),
             "--seed",
             str(seed),
             "--width",
             str(resolved_width),
             "--height",
             str(resolved_height),
             "--output",
             str(output_path),
         ]
     )
     ```
6. **Invoke subprocess safely (never `shell=True`)**:
   - Track `existed_before = output_path.exists()`.
   - Run:
     ```python
     result = subprocess.run(
         argv,
         capture_output=True,
         text=True,
         timeout=self._timeout_sec,
         check=False,
         shell=False,
     )
     ```
   - Handle `subprocess.TimeoutExpired`: clean up `output_path` if `not existed_before`, raise `MFluxExecutionError` naming `assets.mflux.timeout_sec`, `assets.mflux.model`, `assets.mflux.steps`.
   - Handle `OSError`: clean up `output_path` if `not existed_before`, raise `MFluxExecutionError` naming `tools.mflux_bin`.
   - Handle `result.returncode != 0`:
     - Clean up `output_path` if `not existed_before`.
     - Combine `stderr` and `stdout` excerpt (trimmed).
     - Inspect lowercased combined output for missing-weights indicators (`"localentrynotfound"`, `"repositorynotfound"`, `"weights not found"`, `"model not found"`, `"cannot find the requested files"`, `"not found in local cache"`, `"missing weights"`, `"missing model"`, `"offline mode"`, or `"no such file"` alongside `"weight"` / `"model"` / `"safetensors"` / `"huggingface"` / `"cache"`).
     - If matched, raise `MFluxModelWeightsError` naming `assets.mflux.model`, `assets.mflux.model_path`, `assets.mflux.quantize`, exit code, and stderr detail.
     - Otherwise raise `MFluxExecutionError` naming exit code, `tools.mflux_bin`, `assets.mflux.model`, `assets.mflux.quantize`, `assets.mflux.steps`, and stderr detail.
7. **Validate generated image**:
   - Re-resolve `output_path` (`output_path.resolve(strict=False)`) and confirm it still resides strictly inside `self._asset_root`.
   - Verify `output_path.is_file()` and `output_path.stat().st_size > 0`; otherwise raise `MFluxExecutionError` naming `tools.mflux_bin` and `output_path`.
   - Parse PNG dimensions using `_read_png_dimensions(output_path)` (imported from `src.assets.local_provider` or shared helper) to verify it is a valid PNG and confirm portrait orientation (`actual_height > actual_width`), raising `AssetValidationError` on corrupt PNG or non-portrait dimensions.
8. **Write deterministic sidecar JSON atomically**:
   - Compute `relative_output_path = output_path.relative_to(self._asset_root).as_posix()`.
   - Build sidecar dict (no timestamps, hostnames, or absolute paths so it is byte-identical across runs and portable across Macs per DEC-037):
     ```python
     sidecar_data: dict[str, Any] = {
         "height": actual_height,
         "model": self._model,
         "negative_prompt": negative_prompt,
         "output_path": relative_output_path,
         "plan_id": normalized_plan_id,
         "prompt": prompt,
         "quantize": self._quantize,
         "scene_id": scene.scene_id,
         "seed": seed,
         "steps": self._steps,
         "width": actual_width,
     }
     ```
   - Serialize with `json.dumps(sidecar_data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"`.
   - Write atomically via `tempfile.mkstemp(prefix=".mflux_sidecar_", suffix=".tmp", dir=str(target_dir))` + `os.replace(tmp_path, sidecar_path)` (cleaning up `tmp_path` on exception).
9. **Return `ResolvedAsset`**:
   ```python
   return ResolvedAsset(
       scene_id=scene.scene_id,
       provider=self.name,
       media_type="image",
       path=output_path,
       relative_path=relative_output_path,
       width=actual_width,
       height=actual_height,
       duration_sec=None,
       seed=seed,
       metadata={
           "sidecar_path": str(sidecar_path),
           "sidecar_relative_path": sidecar_path.relative_to(self._asset_root).as_posix(),
           "model": self._model,
           "quantize": self._quantize,
           "steps": self._steps,
           "plan_id": normalized_plan_id,
           "prompt": prompt,
           "negative_prompt": negative_prompt,
       },
   )
   ```

---

### 3. Register `MFluxImageProvider` in `src/assets/registry.py` and export in `src/assets/__init__.py`

In `src/assets/registry.py`:
- Import `inspect` and `MFluxImageProvider` from `src.assets.mflux_provider`.
- In `AssetProviderRegistry.acquire_for_scene(...)`:
  - Add optional keyword parameter `plan_id: Optional[str] = None`.
  - Forward `plan_id=plan_id` to `provider.acquire(...)` only when `plan_id is not None` and `provider.acquire` accepts `plan_id` (check via `inspect.signature(provider.acquire).parameters` for `"plan_id"` or `VAR_KEYWORD`). This preserves full backward compatibility with any custom `AssetProvider` implementing the original 5-parameter signature.
- In `AssetProviderRegistry.acquire_for_plan(...)`:
  - Pass `plan_id=plan.plan_id` to `self.acquire_for_scene(...)`.
- In `create_default_registry(...)`:
  - Register `MFluxImageProvider(asset_root=asset_root, config=config)` alongside `LocalAssetProvider`, `FakeAssetProvider`, and `AiVideoProvider`. Update the docstring accordingly.

In `src/assets/__init__.py`:
- Import and add to `__all__`: `MFluxExecutionError`, `MFluxImageProvider`, `MFluxModelWeightsError`.

---

### 4. Add unit tests in `tests/unit/test_mflux_provider.py` and update `tests/unit/test_asset_providers.py`

#### New file: `tests/unit/test_mflux_provider.py`
Use executable fake-mflux scripts created in `tmp_path` (Python `#!/usr/bin/env python3` or `/bin/sh` scripts using `sys.executable` so they run reliably in any virtualenv/sandbox, with `chmod(0o755)`). No network calls anywhere (tests run under `tests/conftest.py`'s `no_real_network` fixture).

Test cases to include:
1. **Protocol & real `config/config.yaml` defaults (DEC-043)**:
   - `isinstance(MFluxImageProvider(...), AssetProvider)` and `provider.name == "mflux"`.
   - Loading real `config/config.yaml` with `MFLUX_*` env vars unset yields `model="schnell"`, `quantize=4`, `steps=4`, `width=1080`, `height=1920`, `output_subdir="mflux"`, `model_path=""`, `timeout_sec=600`, with zero `config_loader` warnings.
   - Setting `MFLUX_MODEL=dev`, `MFLUX_QUANTIZE=8`, `MFLUX_STEPS=20` overrides defaults as specified by DEC-043.
2. **Happy path with fake executable + exact argv & `shell=False` verification**:
   - Spy/wrap `subprocess.run` (calling through to real `subprocess.run`) to assert `kwargs.get("shell", False) is False` and `isinstance(args[0], list)`.
   - Fake executable records received `sys.argv[1:]` to a log file in `tmp_path` and writes a valid portrait PNG matching `--width` and `--height` to `--output`.
   - Verify exact subprocess argv list matches:
     `[str(fake_bin), "--model", "schnell", "--prompt", ..., "--quantize", "4", "--steps", "4", "--seed", "42", "--width", "1080", "--height", "1920", "--output", str(result.path)]`.
   - Verify output PNG and sidecar JSON are placed inside `asset_root / "mflux"` (`result.path.is_relative_to(asset_root)`).
   - Verify sidecar JSON contains exact deterministic fields: `prompt`, `negative_prompt`, `seed`, `model`, `quantize`, `steps`, `width`, `height`, `output_path` (equal to `result.relative_path`), `plan_id`, `scene_id`.
   - Verify running twice with identical inputs produces byte-identical sidecar JSON and identical output path; changing `seed`, `prompt`, or `plan_id` produces a different output path and sidecar.
   - Verify non-empty `scene.negative_prompt` adds `["--negative-prompt", ...]` to argv and populates `negative_prompt` in sidecar JSON; Turkish Unicode prompts round-trip cleanly in UTF-8 sidecar JSON.
3. **Config overrides (`dev` / 8-bit / custom `steps`, `width`, `height`, `output_subdir`, `model_path`, and `quantize=None`)**:
   - Verify `--model dev`, `--quantize 8`, `--steps 20`, `--path <local_weights_dir>` appear in exact argv; verify `quantize=None` omits `--quantize` from argv.
4. **Registry & `acquire_for_plan()` integration**:
   - `create_default_registry(asset_root=root, config=cfg)` resolves `"mflux"` to `MFluxImageProvider` and `acquire_for_plan(plan)` propagates `plan.plan_id`, `plan.seed`, `plan.width`, `plan.height` into each scene's generated image and sidecar JSON.
5. **Missing `mflux` binary**:
   - Monkeypatch `src.utils.executables.shutil.which` to return `None` with empty `tools.mflux_bin`, and separately configure a non-existent `tools.mflux_bin`.
   - Assert `ExecutableNotFoundError` is raised and message names `tools.mflux_bin` and `MFLUX_BIN`.
6. **Missing local model weights (pre-flight & subprocess stderr)**:
   - Configure `assets.mflux.model_path` to a non-existent path and to an empty directory -> assert `MFluxModelWeightsError` is raised (before invoking subprocess) naming `assets.mflux.model_path` and `assets.mflux.model`.
   - Fake executable exits non-zero with stderr containing HuggingFace/mflux missing-weights messages (e.g., `LocalEntryNotFoundError: Cannot find the requested files in the local cache`) -> assert `MFluxModelWeightsError` is raised naming `assets.mflux.model` and `assets.mflux.model_path`.
7. **Non-zero subprocess exit codes, timeout, missing/corrupt output**:
   - Fake executable exits with code 1 and generic stderr -> assert `MFluxExecutionError` naming exit code, `tools.mflux_bin`, `assets.mflux.model`, `assets.mflux.quantize`, `assets.mflux.steps`, and stderr text.
   - Slow fake executable exceeds `timeout_sec` -> assert `MFluxExecutionError` naming `assets.mflux.timeout_sec`.
   - Fake executable exits 0 without writing `--output` -> assert `MFluxExecutionError`.
   - Fake executable writes corrupt bytes or landscape PNG (`1920x1080`) -> assert `AssetValidationError`.
8. **Path containment & input validation**:
   - Reject `assets.mflux.output_subdir` with `../escape` or absolute path outside `asset_root` (`AssetValidationError`).
   - Reject `output_dir` outside `asset_root` (`AssetValidationError`).
   - Reject negative/bool `seed`, non-portrait dimensions, and unsafe `scene_id` (sanitized to stay inside target dir).

#### Update `tests/unit/test_asset_providers.py`
- Update `test_default_registry_exposes_only_local_fake_and_ai_video` (rename or update assertions around line 826) to expect `registry.available_providers() == ("ai_video", "fake", "local", "mflux")` and `registry.has("mflux") is True` (`isinstance(registry.get("mflux"), MFluxImageProvider)`).
- Update `test_registry_raises_not_configured_for_mflux_and_ai_video_without_fallback` (around line 850) so that:
  - An empty `AssetProviderRegistry()` raises `ProviderNotConfiguredError` for `"mflux"` (confirming `KNOWN_UNCONFIGURED_SOURCES` behavior without fallback).
  - `create_default_registry(asset_root=root)` still raises `ProviderNotConfiguredError` for `"ai_video"` without fallback.

---

## Verification

Run from repository root using the Python >= 3.12 environment:
1. `python -m pytest -q tests/unit/test_mflux_provider.py`
2. `python -m pytest -q tests/unit/test_asset_providers.py tests/test_executables.py`
3. `python -m pytest -q`

Record exact command outputs and pass counts in the structured `verification` evidence.

---

## Human follow-ups

- Real-device Apple-Silicon smoke run with actual `mflux` binary and locally downloaded `FLUX.1-schnell` 4-bit weights (tracked in `BOT-029` / T15; out of scope for BOT-021).
- On each Mac that generates images locally, confirm whether the installed CLI command is `mflux` or `mflux-generate` and set `MFLUX_BIN` / `tools.mflux_bin` accordingly per `.projectos/management/Knowledge/Runbooks/local-render.md`.
