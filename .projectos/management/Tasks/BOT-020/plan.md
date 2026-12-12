# Plan — BOT-020

## Instructions for the developer (manager)

<!-- RUN-0060 · plan · manager · 2026-12-05T13:32:42+00:00 -->

## Acceptance criteria

- [ ] `src/assets/` package exists with `protocol.py`, `local_provider.py`, `fake_provider.py`, `ai_video_stub.py`, `registry.py`, and `__init__.py` exporting the public API.
- [ ] `LocalAssetProvider` accepts valid portrait (`height > width`) images (`.png`, `.jpg`, `.jpeg`, `.webp`) and videos (`.mp4`, `.mov`, `.webm`, `.mkv`) strictly inside `asset_root`, validates video orientation (accounting for rotation metadata) and duration via `resolve_executable("ffprobe", config=...)`, and raises actionable errors (`AssetNotFoundError`, `AssetValidationError`, `AssetProbeError`, or `ExecutableNotFoundError`) on missing files, non-files, unsupported extensions, corrupt headers, non-portrait orientation, missing/non-positive/too-short duration, or out-of-root/symlink-escape paths.
- [ ] `FakeAssetProvider` generates deterministic, valid local PNG image files inside the target directory with zero network calls and zero third-party imaging dependencies (pure Python stdlib `struct` + `zlib` + `hashlib`); repeated calls with the same `(scene, seed, width, height)` produce byte-for-byte identical files, and generated portrait PNGs pass `LocalAssetProvider` validation.
- [ ] `AiVideoProvider` conforms to `AssetProvider` and unconditionally raises `ProviderNotConfiguredError("ai_video provider not configured")` (containing `"not configured"`) without network access or fallback.
- [ ] `AssetProviderRegistry` and `create_default_registry()` wire `"local"`, `"fake"`, and `"ai_video"` with no stock-footage providers (`pexels`, `pixabay`, `reddit`, `youtube`) and no silent fallbacks; unregistered known `AssetSource` names (e.g. `"mflux"`) raise `ProviderNotConfiguredError` and unknown names raise `UnknownAssetProviderError`.
- [ ] All unit tests in `tests/unit/test_asset_providers.py` and the existing suite pass offline under `tests/conftest.py`'s `no_real_network` fixture via `python -m pytest -q tests` and `python -m compileall -q src`.

## Context and verified repository facts

- Both prerequisites are already present in this branch:
  - `src/utils/executables.py`: `resolve_executable(name: str, config: Optional[Config] = None) -> str` and `ExecutableNotFoundError`.
  - `src/utils/paths.py`: `asset_root(config: Optional[Config] = None) -> Path`.
  - `src/content_plan/models.py`: `Scene`, `ContentPlan`, `AssetSource = Literal["mflux", "local", "ai_video"]`, `VIDEO_WIDTH = 1080`, `VIDEO_HEIGHT = 1920`, `FRAME_TOLERANCE_SEC = 1.0 / 30.0`, and `validate_path_within_asset_root(raw_path: str, root: Path) -> str`.
- `requirements.txt` does **not** include `Pillow`/`PIL`. Do **not** add any new dependencies; implement PNG encoding and PNG/JPEG/WEBP header dimension parsing with Python stdlib (`struct`, `zlib`, `hashlib`).
- Do **not** import `src/utils/logger.py` (it creates `logs/` and reads global config at import time). Use `logging.getLogger(__name__)` if logging is needed, matching `src/utils/config_loader.py` and `src/content_plan/`.
- Per DEC-033, never import or call `requests`, Pexels, Pixabay, Reddit, or YouTube code, and never add silent fallbacks between providers.
- Out of scope: `MFluxImageProvider` (`BOT-021`), real AI video inference, modifying `ContentPlan`/`Scene`, or deleting legacy downloaders (`BOT-027`).

## Implementation instructions

Create the new package `src/assets/` with the following six modules:

### 1. `src/assets/protocol.py`

Define the shared types, exception hierarchy, and `@runtime_checkable` protocol:

- `MediaType = Literal["image", "video"]`
- Exception hierarchy:
  - `AssetError(Exception)` — base error for all asset provider failures.
  - `ProviderNotConfiguredError(AssetError)` — raised when a provider (such as `ai_video`, or `mflux` prior to registration) is not configured.
  - `UnknownAssetProviderError(AssetError)` — raised when a requested provider name is unrecognized (e.g. legacy stock sources like `"pexels"`).
  - `AssetNotFoundError(AssetError, FileNotFoundError)` — raised when a local asset file does not exist.
  - `AssetValidationError(AssetError, ValueError)` — raised on path containment violations, missing `asset_path`, non-file paths, unsupported extensions, unreadable/corrupt image headers, non-portrait orientation, or invalid/insufficient video duration.
  - `AssetProbeError(AssetError)` — raised when `ffprobe` fails (non-zero exit, timeout, malformed JSON).
- `@dataclass(frozen=True) class ResolvedAsset`:
  - `scene_id: str`
  - `provider: str`
  - `media_type: MediaType`
  - `path: Path` (resolved absolute path)
  - `relative_path: Optional[str] = None` (POSIX path relative to `asset_root` when inside `asset_root`, keeping paths portable across Macs per DEC-037)
  - `width: int = 0`
  - `height: int = 0`
  - `duration_sec: Optional[float] = None` (`None` for images, positive `float` for videos)
  - `seed: Optional[int] = None`
  - `metadata: dict[str, Any] = field(default_factory=dict)`
- `@runtime_checkable class AssetProvider(Protocol)`:
  - `name: str`
  - `def acquire(self, scene: Scene, *, output_dir: Optional[Path] = None, seed: int = 0, width: int = VIDEO_WIDTH, height: int = VIDEO_HEIGHT) -> ResolvedAsset: ...`

### 2. `src/assets/local_provider.py`

Implement `LocalAssetProvider`:

- Constants:
  - `ALLOWED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp"})`
  - `ALLOWED_VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".mov", ".webm", ".mkv"})`
- Class attribute `name: str = "local"`.
- Constructor:
  ```python
  def __init__(
      self,
      asset_root: Optional[Path | str] = None,
      *,
      config: Optional[Config] = None,
      allowed_image_extensions: frozenset[str] = ALLOWED_IMAGE_EXTENSIONS,
      allowed_video_extensions: frozenset[str] = ALLOWED_VIDEO_EXTENSIONS,
      require_portrait: bool = True,
      duration_tolerance_sec: float = FRAME_TOLERANCE_SEC,
      ffprobe_timeout_sec: float = 30.0,
  ) -> None:
  ```
  Resolve `self.asset_root` via `Path(asset_root).expanduser().resolve(strict=False)` when provided, else `get_asset_root(config).expanduser().resolve(strict=False)` from `src.utils.paths.asset_root`. Store `self._config = config`.
- `acquire(self, scene: Scene, *, output_dir: Optional[Path] = None, seed: int = 0, width: int = VIDEO_WIDTH, height: int = VIDEO_HEIGHT) -> ResolvedAsset`:
  1. Require `scene.asset_path` to be a non-empty string; otherwise raise `AssetValidationError` naming `scene.scene_id`.
  2. Independently enforce `asset_root` containment by calling `validate_path_within_asset_root(scene.asset_path, self.asset_root)` from `src.content_plan.models`; catch `ValueError` and raise `AssetValidationError` with `scene.scene_id` and the original message.
  3. Compute the resolved candidate path inside `self.asset_root` (`raw = Path(scene.asset_path).expanduser(); candidate = raw if raw.is_absolute() else (self.asset_root / raw); resolved = candidate.resolve(strict=False)`).
  4. Verify `resolved.exists()` (else raise `AssetNotFoundError` naming the scene, path, and `asset_root`) and `resolved.is_file()` (else raise `AssetValidationError`).
  5. Validate file extension case-insensitively on `resolved.suffix.lower()` (and if the raw path had a different suffix that is not in the allowed set, reject it too so a symlink cannot mask a disallowed extension):
     - If in `self._allowed_image_extensions`: `media_type = "image"`.
     - Else if in `self._allowed_video_extensions`: `media_type = "video"`.
     - Else: raise `AssetValidationError` stating the unsupported extension and listing the allowed image and video extensions.
  6. For **images**, parse dimensions directly from binary file headers (pure Python, no Pillow, no ffprobe):
     - **PNG**: verify 8-byte signature `\x89PNG\r\n\x1a\n` and `IHDR` chunk at bytes `12:16`, unpack `>II` at `16:24`.
     - **JPEG** (`.jpg`, `.jpeg`): verify SOI `\xff\xd8`; iterate markers skipping `0xFF` padding and standalone markers (`0x01`, `0xD0..0xD9`), stopping at SOS `0xDA` / EOI `0xD9`; on SOF markers (`0xC0..0xC3`, `0xC5..0xC7`, `0xC9..0xCB`, `0xCD..0xCF`), read `>HH` `(height, width)`.
     - **WEBP**: verify `RIFF` (`0:4`) and `WEBP` (`8:12`), then handle:
       - `VP8 ` (lossy): verify start code `\x9d\x01\x2a` at `23:26`, unpack `<HH` at `26:30` masked with `0x3FFF`.
       - `VP8L` (lossless): verify `0x2f` at byte 20, read `<I` at `21:25`, `w = (bits & 0x3FFF) + 1`, `h = ((bits >> 14) & 0x3FFF) + 1`.
       - `VP8X` (extended): `w = int.from_bytes(data[24:27], "little") + 1`, `h = int.from_bytes(data[27:30], "little") + 1`.
     - On truncated/corrupted/unrecognized headers or non-positive dimensions, raise `AssetValidationError` with an actionable message.
     - If `self._require_portrait` and `height <= width`, raise `AssetValidationError` reporting `{width}x{height}` and requiring portrait orientation (`height > width`).
     - `duration_sec = None`.
  7. For **videos**, probe via `resolve_executable("ffprobe", config=self._config)`:
     - Let `ExecutableNotFoundError` propagate untouched (it already includes config key, env var, and install hint).
     - Run `subprocess.run([ffprobe_bin, "-v", "error", "-show_format", "-show_streams", "-print_format", "json", str(resolved)], capture_output=True, text=True, timeout=self._ffprobe_timeout_sec, check=False)`.
     - Catch `subprocess.TimeoutExpired` and `json.JSONDecodeError`, and handle `result.returncode != 0`, raising `AssetProbeError` with stderr/reason.
     - Find first stream where `stream.get("codec_type") == "video"`; if missing, raise `AssetValidationError`.
     - Extract positive integer `width` and `height`; if missing or `<= 0`, raise `AssetValidationError`.
     - Check rotation metadata in `video_stream.get("tags", {}).get("rotate")` and `video_stream.get("side_data_list", [])` (`entry.get("rotation")`); if numeric rotation satisfies `abs(int(round(rot))) % 180 == 90`, swap `width, height = height, width`.
     - If `self._require_portrait` and `height <= width`, raise `AssetValidationError` reporting `{width}x{height}` and requiring portrait orientation (`height > width`).
     - Extract duration from `video_stream.get("duration")` falling back to `info.get("format", {}).get("duration")`. Parse to `float`; if missing, non-numeric, non-finite (`not math.isfinite(d)`), or `<= 0.0`, raise `AssetValidationError`.
     - Check duration covers the scene: require `duration_sec >= scene.duration_sec - self._duration_tolerance_sec - 1e-9`; if shorter, raise `AssetValidationError` stating actual video duration vs required `scene.duration_sec`. (Clips longer than `scene.duration_sec` are valid because the renderer trims them.)
  8. Return `ResolvedAsset(scene_id=scene.scene_id, provider=self.name, media_type=media_type, path=resolved, relative_path=resolved.relative_to(self.asset_root).as_posix(), width=width, height=height, duration_sec=duration_sec)`.

### 3. `src/assets/fake_provider.py`

Implement `FakeAssetProvider`:

- Class attribute `name: str = "fake"`.
- Constructor:
  ```python
  def __init__(
      self,
      asset_root: Optional[Path | str] = None,
      *,
      config: Optional[Config] = None,
      default_width: int = VIDEO_WIDTH,
      default_height: int = VIDEO_HEIGHT,
  ) -> None:
  ```
  Store `self._asset_root` (resolved from `asset_root` if given, else `get_asset_root(config).expanduser().resolve(strict=False)`).
- `acquire(self, scene: Scene, *, output_dir: Optional[Path] = None, seed: int = 0, width: int = VIDEO_WIDTH, height: int = VIDEO_HEIGHT) -> ResolvedAsset`:
  1. Validate `width > 0` and `height > 0` (else raise `AssetValidationError`).
  2. Determine `target_dir`: use `Path(output_dir).expanduser().resolve(strict=False)` if `output_dir is not None`, else `(self._asset_root / "fake").resolve(strict=False)`. Create `target_dir.mkdir(parents=True, exist_ok=True)`.
  3. Compute deterministic SHA-256 digest from `f"{seed}|{scene.scene_id}|{scene.visual_prompt}|{width}x{height}".encode("utf-8")`.
  4. Build safe filename inside `target_dir`: sanitize `scene.scene_id` with `re.sub(r"[^A-Za-z0-9_-]+", "_", scene.scene_id).strip("_") or "scene"`, and construct `f"{safe_id}_{digest_hex[:12]}.png"`. Verify `(target_dir / filename).resolve(strict=False).is_relative_to(target_dir)`.
  5. Encode a deterministic RGB PNG in pure Python (`struct` + `zlib`):
     - Build 2–4 horizontal color bands derived from `digest` bytes so the image is valid RGB, visually distinct per `(seed, scene_id, visual_prompt)`, and compresses in milliseconds even at `1080x1920`.
     - Write standard `\x89PNG\r\n\x1a\n` signature, `IHDR` (8-bit RGB, color type 2), `IDAT` (`zlib.compress(..., level=6)`), and `IEND` chunks with valid CRC32 checksums.
     - Write atomically (write to a temp file in `target_dir` and `os.replace` to `target_path`).
  6. Compute `relative_path = target_path.relative_to(self._asset_root).as_posix()` if `target_path.is_relative_to(self._asset_root)` else `None`.
  7. Return `ResolvedAsset(scene_id=scene.scene_id, provider=self.name, media_type="image", path=target_path, relative_path=relative_path, width=width, height=height, duration_sec=None, seed=seed, metadata={"sha256": digest_hex})`.

### 4. `src/assets/ai_video_stub.py`

Implement `AiVideoProvider`:

- Class attribute `name: str = "ai_video"`.
- `acquire(self, scene: Scene, *, output_dir: Optional[Path] = None, seed: int = 0, width: int = VIDEO_WIDTH, height: int = VIDEO_HEIGHT) -> ResolvedAsset`:
  - Unconditionally raises `ProviderNotConfiguredError("ai_video provider not configured")`.

### 5. `src/assets/registry.py`

Implement `AssetProviderRegistry` and `create_default_registry`:

- Track `KNOWN_UNCONFIGURED_SOURCES: frozenset[str] = frozenset(get_args(AssetSource))` (i.e. `{"mflux", "local", "ai_video"}`).
- `class AssetProviderRegistry`:
  - `__init__(self, providers: Optional[Mapping[str, AssetProvider]] = None) -> None`
  - `register(self, provider: AssetProvider, *, name: Optional[str] = None, overwrite: bool = False) -> None`: validates `isinstance(provider, AssetProvider)`, rejects blank names, rejects duplicate names unless `overwrite=True`.
  - `get(self, name: str) -> AssetProvider`:
    - If `name` is registered, return it.
    - Never silently fall back to another provider.
    - If `name` is in `KNOWN_UNCONFIGURED_SOURCES`, raise `ProviderNotConfiguredError(f"{name} provider not configured")`.
    - Otherwise raise `UnknownAssetProviderError(f"Unknown asset provider {name!r}. Registered providers: {', '.join(sorted(self._providers))}")`.
  - `has(self, name: str) -> bool` and `available_providers(self) -> tuple[str, ...]`.
  - `acquire_for_scene(self, scene: Scene, *, output_dir: Optional[Path] = None, seed: int = 0, width: int = VIDEO_WIDTH, height: int = VIDEO_HEIGHT, provider_name: Optional[str] = None) -> ResolvedAsset`: resolves `target = provider_name if provider_name is not None else scene.asset_source` and calls `self.get(target).acquire(...)`.
  - `acquire_for_plan(self, plan: ContentPlan, *, output_dir: Optional[Path] = None, provider_override: Optional[str] = None) -> list[ResolvedAsset]`: calls `acquire_for_scene` for each scene in `plan.scenes` using `seed=plan.seed`, `width=plan.width`, `height=plan.height`.
- `def create_default_registry(*, asset_root: Optional[Path | str] = None, config: Optional[Config] = None) -> AssetProviderRegistry`:
  - Registers `LocalAssetProvider(asset_root=asset_root, config=config)`, `FakeAssetProvider(asset_root=asset_root, config=config)`, and `AiVideoProvider()`.

### 6. `src/assets/__init__.py`

Re-export all public classes, types, constants, exceptions, and helpers with an explicit `__all__`.

### 7. `tests/unit/test_asset_providers.py`

Write comprehensive offline unit tests (all automatically guarded by `tests/conftest.py`'s `no_real_network` fixture):

- **Protocol conformance**: verify `isinstance(..., AssetProvider)` for `LocalAssetProvider`, `FakeAssetProvider`, `AiVideoProvider`.
- **`LocalAssetProvider` — images**:
  - Accepts valid portrait PNG, JPEG (`.jpg` and `.JPEG`), and WEBP (`VP8 `, `VP8L`, `VP8X`) files inside `asset_root` via relative path, absolute in-root path, and in-root symlink; verifies returned `ResolvedAsset` fields (`media_type == "image"`, `width`, `height`, `relative_path`, `duration_sec is None`).
  - Rejects missing file (`AssetNotFoundError`), directory path (`AssetValidationError`), `asset_path=None` (`AssetValidationError`).
  - Rejects unsupported extensions (`.gif`, `.bmp`, `.txt`, `.mp3`, no extension) and symlink pointing to a disallowed extension.
  - Rejects corrupt/truncated PNG, JPEG, and WEBP files (`AssetValidationError`).
  - Rejects landscape (`1920x1080`) and square (`1080x1080`) images (`AssetValidationError` mentioning portrait/orientation).
  - Rejects out-of-root paths constructed via `Scene.model_construct(...)`: relative `..` traversal, external absolute path, symlink file escape, symlink directory escape (`AssetValidationError`).
- **`LocalAssetProvider` — videos (via fake `ffprobe` executable script configured in `Config({"tools": {"ffprobe_bin": str(script)}})` so no real `ffprobe` is needed)**:
  - Accepts valid portrait `.mp4`/`.mov` with duration `>= scene.duration_sec` and within one-frame tolerance (`scene.duration_sec - FRAME_TOLERANCE_SEC`); verifies `ResolvedAsset(media_type="video", ...)`.
  - Accepts coded landscape `1920x1080` video with `90`/`-90` rotation in `side_data_list` or `tags.rotate`, reporting effective `width=1080, height=1920`.
  - Rejects landscape and square videos (`AssetValidationError`).
  - Rejects too-short video (e.g. `2.0s` for a `6.0s` scene), zero/negative duration, missing/non-numeric duration, and container with no video stream (`AssetValidationError`).
  - Raises `AssetProbeError` on non-zero `ffprobe` exit or malformed JSON output.
  - Propagates `ExecutableNotFoundError` when `ffprobe` is unavailable.
- **`FakeAssetProvider`**:
  - Generates valid deterministic PNG inside `output_dir` without network access.
  - Same inputs produce byte-for-byte identical path and file bytes; changing `seed`, `scene_id`, or `visual_prompt` produces different bytes/path.
  - Round-trip: PNG generated by `FakeAssetProvider` inside `asset_root` passes `LocalAssetProvider` validation as a valid `1080x1920` portrait image.
  - Unsafe `scene_id` (e.g. `"../../escape"`) is sanitized so output stays strictly inside `output_dir`.
  - Non-positive width/height raises `AssetValidationError`.
- **`AiVideoProvider`**:
  - Raises `ProviderNotConfiguredError` with `"not configured"` in the message (specifically `"ai_video provider not configured"`).
- **`AssetProviderRegistry`**:
  - `create_default_registry()` exposes `"local"`, `"fake"`, `"ai_video"`.
  - Disallowed/unknown stock providers (`"pexels"`, `"pixabay"`, `"reddit"`, `"youtube"`) raise `UnknownAssetProviderError` with no fallback.
  - Unregistered `"mflux"` raises `ProviderNotConfiguredError` containing `"not configured"` with no fallback.
  - Duplicate `register()` raises `ValueError` unless `overwrite=True`; custom provider registration and `acquire_for_plan(..., provider_override="fake")` work end-to-end.

## Verification

Run from the repository root using Python >= 3.12:
1. `python -m pytest -q tests/unit/test_asset_providers.py`
2. `python -m pytest -q tests`
3. `python -m compileall -q src`

Record the exact commands run and observed output in the `verification` items of your structured result.
