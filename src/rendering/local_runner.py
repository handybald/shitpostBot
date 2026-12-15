"""Isolated local render runner with resumable batch manifest and structured logs.

Implements BOT-028 per DEC-042 (mandatory local background music track for strict
loudness gating) and DEC-044 (both ``--count`` and ``--plans`` modes under
``--render-local`` with filesystem-only persistence and zero SQLite/Telegram/S3/
Instagram/APScheduler initialization).
"""

from __future__ import annotations

import glob
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Sequence, TextIO

from pydantic import ValidationError

from src.assets.protocol import (
    AssetError,
    AssetValidationError,
    ProviderNotConfiguredError,
    UnknownAssetProviderError,
)
from src.assets.registry import AssetProviderRegistry, create_default_registry
from src.content_plan.models import ContentPlan
from src.rendering import renderer as _renderer
from src.rendering.renderer import QualityGateError, RenderError, RenderResult
from src.utils.config_loader import Config
from src.utils.logger import get_logger
from src.utils.paths import asset_root as get_default_asset_root
from src.utils.paths import output_root as get_default_output_root

logger = get_logger(__name__)

MANIFEST_SCHEMA_VERSION: int = 1
DEFAULT_MANIFEST_FILENAME: str = "render-local-manifest.json"
MUSIC_EXTENSIONS: frozenset[str] = frozenset({".mp3", ".m4a", ".aac", ".wav", ".ogg"})

_PLAN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_GLOB_CHARS = ("*", "?", "[")

# Keep a module-level alias to render_plan so tests can monkeypatch either
# src.rendering.local_runner.render_plan or src.rendering.renderer.render_plan.
_ORIG_RENDER_PLAN = _renderer.render_plan
render_plan = _ORIG_RENDER_PLAN

RenderFn = Callable[..., RenderResult]


def _resolve_render_fn(render_fn: RenderFn | None) -> RenderFn:
    """Resolve the active render callable at call time so monkeypatching works."""
    if render_fn is not None:
        return render_fn
    if render_plan is not _ORIG_RENDER_PLAN:
        return render_plan
    return _renderer.render_plan


def _log_event(
    level: int,
    event: str,
    *,
    plan_id: str | None = None,
    scene_id: str | None = None,
    provider: str | None = None,
    seed: int | None = None,
    status: str | None = None,
    output_path: str | None = None,
    error: str | None = None,
) -> None:
    """Emit a structured JSON log record with standard extra attributes."""
    payload: dict[str, Any] = {
        "event": event,
        "plan_id": plan_id,
        "scene_id": scene_id,
        "provider": provider,
        "seed": seed,
        "status": status,
        "output_path": output_path,
    }
    extra: dict[str, Any] = dict(payload)
    if error is not None:
        payload["error"] = error
        extra["error"] = error

    logger.log(
        level,
        json.dumps(payload, sort_keys=True, default=str),
        extra=extra,
    )


def _compute_plan_sha256(plan: ContentPlan) -> str:
    """Return the deterministic SHA-256 hex digest of a plan's canonical JSON."""
    canonical = json.dumps(
        plan.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON to ``path`` using a same-directory temporary file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _load_manifest(manifest_path: Path) -> dict[str, Any]:
    """Load and validate an existing batch manifest, or return an empty manifest."""
    if not manifest_path.exists():
        return {"schema_version": MANIFEST_SCHEMA_VERSION, "plans": {}}
    if not manifest_path.is_file():
        raise ValueError(f"Manifest path is not a file: {manifest_path}")

    raw_text = manifest_path.read_text(encoding="utf-8")
    data = json.loads(raw_text)
    if not isinstance(data, dict):
        raise ValueError("Manifest root must be a JSON object")

    schema_version = data.get("schema_version")
    if isinstance(schema_version, bool) or schema_version != MANIFEST_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported manifest schema_version {schema_version!r} "
            f"(expected {MANIFEST_SCHEMA_VERSION})"
        )

    plans = data.get("plans")
    if not isinstance(plans, dict):
        raise ValueError("Manifest 'plans' field must be a JSON object")

    for plan_id, entry in plans.items():
        if not isinstance(plan_id, str) or not isinstance(entry, dict):
            raise ValueError(f"Invalid manifest entry for plan {plan_id!r}")

    return data


def _expand_plan_paths(raw_paths: Sequence[Path | str]) -> list[Path]:
    """Expand glob patterns (sorted) and resolve all candidate plan file paths."""
    expanded: list[Path] = []
    for item in raw_paths:
        raw_str = os.path.expanduser(str(item))
        if any(ch in raw_str for ch in _GLOB_CHARS):
            matches = sorted(glob.glob(raw_str, recursive=True))
            if not matches:
                raise FileNotFoundError(f"No plan files matched pattern: {item}")
            expanded.extend(Path(match).resolve() for match in matches)
        else:
            expanded.append(Path(raw_str).resolve())
    return expanded


def _load_plans_from_files(
    plan_paths: Sequence[Path | str],
    resolved_asset_root: Path,
) -> list[tuple[ContentPlan, Path, str]]:
    """Load, validate, and deduplicate all plan JSON files before rendering."""
    expanded_paths = _expand_plan_paths(plan_paths)
    if not expanded_paths:
        raise ValueError("No plan files provided")

    loaded: list[tuple[ContentPlan, Path, str]] = []
    seen_plan_ids: dict[str, Path] = {}

    for plan_path in expanded_paths:
        if not plan_path.exists():
            raise FileNotFoundError(f"Plan file does not exist: {plan_path}")
        if not plan_path.is_file():
            raise ValueError(f"Plan path is not a file: {plan_path}")

        raw_text = plan_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        if not isinstance(data, dict):
            raise ValueError(f"Plan file {plan_path} must contain a JSON object")

        plan = ContentPlan.validate_with_asset_root(data, resolved_asset_root)
        if plan.plan_id in seen_plan_ids:
            raise ValueError(
                f"Duplicate plan_id {plan.plan_id!r} found in {plan_path} "
                f"(already defined in {seen_plan_ids[plan.plan_id]})"
            )
        seen_plan_ids[plan.plan_id] = plan_path
        loaded.append((plan, plan_path, _compute_plan_sha256(plan)))

    return loaded


def _resolve_music_path(plan: ContentPlan, resolved_asset_root: Path) -> str:
    """Return the plan's music path or pick a deterministic track from ``<asset_root>/music/``."""
    if plan.music_path is not None:
        return plan.music_path

    music_dir = resolved_asset_root / "music"
    tracks: list[Path] = []
    if music_dir.is_dir():
        tracks = sorted(
            (
                candidate
                for candidate in music_dir.iterdir()
                if candidate.is_file() and candidate.suffix.lower() in MUSIC_EXTENSIONS
            ),
            key=lambda p: p.name,
        )

    if not tracks:
        raise RenderError(
            f"music_path is required for local renders (DEC-042): no tracks in {music_dir}"
        )

    chosen = tracks[plan.seed % len(tracks)]
    return chosen.relative_to(resolved_asset_root).as_posix()


def _should_skip_plan(entry: dict[str, Any] | None, plan_sha256: str) -> str | None:
    """Return recorded ``output_path`` if the plan succeeded, matches sha, and output exists."""
    if not isinstance(entry, dict):
        return None
    if entry.get("status") != "succeeded":
        return None
    if entry.get("plan_sha256") != plan_sha256:
        return None
    output_path = entry.get("output_path")
    if not isinstance(output_path, str) or not output_path:
        return None
    try:
        if not Path(output_path).is_file():
            return None
    except OSError:
        return None
    return output_path


def _previous_attempts(entry: dict[str, Any] | None) -> int:
    if not isinstance(entry, dict):
        return 0
    raw = entry.get("attempts", 0)
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
        return 0
    return raw


def _is_single_shot_video_candidate(plan, asset_provider) -> bool:
    if len(plan.scenes) != 1:
        return False
    scene = plan.scenes[0]
    provider = asset_provider or scene.asset_source
    return provider == "ai_video" or (
        provider == "local" and scene.asset_path is not None
        and Path(scene.asset_path).suffix.lower() in {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
    )


def _execute_single_plan(
    *,
    plan: ContentPlan,
    plan_path: Path | None,
    plan_sha256: str,
    manifest: dict[str, Any],
    manifest_path: Path,
    asset_provider: str | None,
    regenerate_assets: bool = False,
    allow_paid_video: bool = False,
    config: Config | None,
    resolved_asset_root: Path,
    resolved_output_root: Path,
    registry: AssetProviderRegistry,
    render_fn: RenderFn,
    succeeded_outputs: list[tuple[str, str]],
    skipped_outputs: list[tuple[str, str]],
    failed_items: list[tuple[str | None, str]],
) -> None:
    """Run skip check, music resolution, scene assets, rendering, and manifest update for one plan."""
    plans_map: dict[str, Any] = manifest["plans"]
    existing_entry = plans_map.get(plan.plan_id)

    skipped_path = (
        None if regenerate_assets else _should_skip_plan(existing_entry, plan_sha256)
    )
    if skipped_path is not None:
        _log_event(
            logging.INFO,
            "plan_skipped",
            plan_id=plan.plan_id,
            scene_id=None,
            provider="remotion",
            seed=plan.seed,
            status="skipped",
            output_path=skipped_path,
        )
        skipped_outputs.append((plan.plan_id, skipped_path))
        return

    attempts = _previous_attempts(existing_entry) + 1
    plan_path_str = str(plan_path) if plan_path is not None else None

    def _record_failure(error_msg: str, *, status: str = "failed", provider: str = "remotion") -> None:
        plans_map[plan.plan_id] = {
            "status": "failed",
            "plan_path": plan_path_str,
            "plan_sha256": plan_sha256,
            "output_path": None,
            "metadata_path": None,
            "error": error_msg,
            "attempts": attempts,
        }
        _write_json_atomic(manifest_path, manifest)
        _log_event(
            logging.ERROR,
            "plan_render",
            plan_id=plan.plan_id,
            scene_id=None,
            provider=provider,
            seed=plan.seed,
            status=status,
            output_path=None,
            error=error_msg,
        )
        failed_items.append((plan.plan_id, error_msg))

    # 1. Require music except for single-shot video candidates (DEC-042 / DEC-130)
    try:
        resolved_music_path = (None if plan.music_path is None and
            _is_single_shot_video_candidate(plan, asset_provider) else
            _resolve_music_path(plan, resolved_asset_root))
    except Exception as exc:
        _record_failure(str(exc), status="failed", provider="remotion")
        return

    # 2. Acquire scene assets
    resolved_assets = []
    for scene in plan.scenes:
        target_provider = asset_provider if asset_provider is not None else scene.asset_source
        try:
            resolved = registry.acquire_for_scene(
                scene,
                seed=plan.seed,
                width=plan.width,
                height=plan.height,
                provider_name=asset_provider,
                plan_id=plan.plan_id,
                regenerate=regenerate_assets,
                **({"allow_paid": True} if allow_paid_video else {}),
            )
            if resolved.relative_path is None:
                raise AssetValidationError(
                    f"Resolved asset for scene {scene.scene_id!r} ({resolved.path}) "
                    f"lies outside asset_root {resolved_asset_root}"
                )
        except (AssetError, Exception) as exc:
            _log_event(
                logging.ERROR,
                "scene_asset",
                plan_id=plan.plan_id,
                scene_id=scene.scene_id,
                provider=target_provider,
                seed=plan.seed,
                status="failed",
                output_path=None,
                error=str(exc),
            )
            _record_failure(str(exc), status="failed", provider=target_provider)
            return

        resolved_seed = resolved.seed if resolved.seed is not None else plan.seed
        asset_status = (
            "asset_reused" if resolved.metadata.get("reused") is True else "asset_ready"
        )
        _log_event(
            logging.INFO,
            "scene_asset",
            plan_id=plan.plan_id,
            scene_id=scene.scene_id,
            provider=resolved.provider,
            seed=resolved_seed,
            status=asset_status,
            output_path=str(resolved.path),
        )
        resolved_assets.append(resolved)

    # 3. Build and re-validate render plan with resolved relative asset paths and music
    try:
        if resolved_music_path is None and resolved_assets[0].media_type != "video":
            resolved_music_path = _resolve_music_path(plan, resolved_asset_root)
        render_data = plan.model_dump(mode="json")
        render_data["music_path"] = resolved_music_path
        for scene_dict, resolved in zip(render_data["scenes"], resolved_assets):
            scene_dict["asset_path"] = resolved.relative_path
            if resolved.provider in ("ai_video", "local"):
                scene_dict["asset_source"] = resolved.provider
        render_plan_obj = ContentPlan.validate_with_asset_root(render_data, resolved_asset_root)
    except (ValidationError, Exception) as exc:
        _record_failure(str(exc), status="failed", provider="remotion")
        return

    # 4. Invoke renderer adapter (Remotion + FFmpeg loudnorm + T9 hard quality gate)
    try:
        result = render_fn(
            render_plan_obj,
            config=config,
            asset_root=resolved_asset_root,
            output_root=resolved_output_root,
        )
    except QualityGateError as exc:
        _record_failure(str(exc), status="qc_failed", provider="remotion")
        return
    except RenderError as exc:
        _record_failure(str(exc), status="failed", provider="remotion")
        return
    except Exception as exc:
        _record_failure(str(exc), status="failed", provider="remotion")
        return

    # 5. Record success atomically
    output_path_str = str(result.video_path)
    metadata_path_str = str(result.metadata_path)
    plans_map[plan.plan_id] = {
        "status": "succeeded",
        "plan_path": plan_path_str,
        "plan_sha256": plan_sha256,
        "output_path": output_path_str,
        "metadata_path": metadata_path_str,
        "error": None,
        "attempts": attempts,
    }
    _write_json_atomic(manifest_path, manifest)
    _log_event(
        logging.INFO,
        "plan_render",
        plan_id=plan.plan_id,
        scene_id=None,
        provider="remotion",
        seed=plan.seed,
        status="succeeded",
        output_path=output_path_str,
    )
    succeeded_outputs.append((plan.plan_id, output_path_str))


def run_render_local(
    *,
    plan_paths: Sequence[Path | str] | None = None,
    count: int | None = None,
    theme: str | None = None,
    language: str = "en",
    manifest_path: Path | str | None = None,
    asset_provider: str | None = None,
    regenerate_assets: bool = False,
    allow_paid_video: bool = False,
    config: Config | None = None,
    asset_root: Path | str | None = None,
    output_root: Path | str | None = None,
    registry: AssetProviderRegistry | None = None,
    render_fn: RenderFn | None = None,
    plan_generator: Any | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Run an isolated local render batch in ``--plans`` or ``--count`` mode.

    Returns:
        ``0`` when every plan succeeded or was skipped, ``1`` when any plan
        failed, and ``2`` for usage or input validation errors.
    """
    out = stdout if stdout is not None else sys.stdout

    # Validate mode selection
    has_plans = plan_paths is not None
    has_count = count is not None
    if has_plans == has_count:
        _log_event(
            logging.ERROR,
            "invalid_arguments",
            status="invalid",
            error="Exactly one of plan_paths or count must be provided",
        )
        return 2

    if has_count:
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            _log_event(
                logging.ERROR,
                "invalid_arguments",
                status="invalid",
                error=f"count must be an integer >= 1 (got {count!r})",
            )
            return 2

    if has_plans and len(plan_paths) == 0:  # type: ignore[arg-type]
        _log_event(
            logging.ERROR,
            "invalid_arguments",
            status="invalid",
            error="plan_paths must not be empty",
        )
        return 2

    # Resolve roots and manifest path once
    try:
        resolved_asset_root = (
            Path(asset_root) if asset_root is not None else get_default_asset_root(config)
        ).expanduser().resolve()
        resolved_output_root = (
            Path(output_root) if output_root is not None else get_default_output_root(config)
        ).expanduser().resolve()
        resolved_manifest_path = (
            Path(manifest_path)
            if manifest_path is not None
            else resolved_output_root / DEFAULT_MANIFEST_FILENAME
        ).expanduser().resolve()
    except (OSError, RuntimeError) as exc:
        _log_event(
            logging.ERROR,
            "path_resolution_failed",
            status="invalid",
            error=str(exc),
        )
        return 2

    # Validate asset provider override before rendering anything
    active_registry = (
        registry
        if registry is not None
        else create_default_registry(asset_root=resolved_asset_root, config=config,
                                     allow_paid_video=True if allow_paid_video else None)
    )
    if asset_provider is not None:
        try:
            active_registry.get(asset_provider)
        except (UnknownAssetProviderError, ProviderNotConfiguredError, AssetError) as exc:
            _log_event(
                logging.ERROR,
                "invalid_asset_provider",
                provider=asset_provider,
                status="invalid",
                error=str(exc),
            )
            return 2

    # Load and validate existing manifest (never overwrite a corrupt manifest)
    try:
        manifest = _load_manifest(resolved_manifest_path)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        _log_event(
            logging.ERROR,
            "invalid_manifest",
            status="invalid",
            error=f"Failed to load manifest {resolved_manifest_path}: {exc}",
        )
        return 2

    active_render_fn = _resolve_render_fn(render_fn)

    succeeded_outputs: list[tuple[str, str]] = []
    skipped_outputs: list[tuple[str, str]] = []
    failed_items: list[tuple[str | None, str]] = []

    if has_plans:
        assert plan_paths is not None
        try:
            loaded_plans = _load_plans_from_files(plan_paths, resolved_asset_root)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError) as exc:
            _log_event(
                logging.ERROR,
                "invalid_plan",
                status="invalid",
                error=str(exc),
            )
            return 2

        for plan, plan_path, plan_sha256 in loaded_plans:
            _execute_single_plan(
                plan=plan,
                plan_path=plan_path,
                plan_sha256=plan_sha256,
                manifest=manifest,
                manifest_path=resolved_manifest_path,
                asset_provider=asset_provider,
                regenerate_assets=regenerate_assets,
                allow_paid_video=allow_paid_video,
                config=config,
                resolved_asset_root=resolved_asset_root,
                resolved_output_root=resolved_output_root,
                registry=active_registry,
                render_fn=active_render_fn,
                succeeded_outputs=succeeded_outputs,
                skipped_outputs=skipped_outputs,
                failed_items=failed_items,
            )
    else:
        assert count is not None
        from src.services.gemini_content_generator import (
            ALLOWED_LANGUAGES,
            GeminiContentGenerator,
        )

        if language not in ALLOWED_LANGUAGES:
            _log_event(
                logging.ERROR,
                "invalid_arguments",
                status="invalid",
                error=f"Unsupported language {language!r}; expected one of {ALLOWED_LANGUAGES}",
            )
            return 2

        if theme is not None and theme not in GeminiContentGenerator.CONTENT_THEMES:
            _log_event(
                logging.ERROR,
                "invalid_arguments",
                status="invalid",
                error=(
                    f"Unsupported theme {theme!r}; expected one of "
                    f"{GeminiContentGenerator.CONTENT_THEMES}"
                ),
            )
            return 2

        active_generator = (
            plan_generator
            if plan_generator is not None
            else GeminiContentGenerator(asset_root=resolved_asset_root)
        )
        plans_dir = resolved_output_root / "plans"

        for _ in range(count):
            try:
                generated = active_generator.generate_content_plan(
                    theme=theme,
                    language=language,
                    asset_root=resolved_asset_root,
                )
                plan = (
                    generated
                    if isinstance(generated, ContentPlan)
                    else ContentPlan.validate_with_asset_root(generated, resolved_asset_root)
                )
                if not _PLAN_ID_RE.fullmatch(plan.plan_id):
                    raise ValueError(
                        f"Generated plan_id {plan.plan_id!r} does not match safe filename pattern"
                    )
                persisted_path = (plans_dir / f"{plan.plan_id}.json").resolve()
                if not persisted_path.is_relative_to(plans_dir.resolve()):
                    raise ValueError(
                        f"Persisted plan path {persisted_path} escapes {plans_dir}"
                    )
                _write_json_atomic(persisted_path, plan.model_dump(mode="json"))
            except Exception as exc:
                _log_event(
                    logging.ERROR,
                    "plan_generation",
                    plan_id=None,
                    scene_id=None,
                    provider="gemini",
                    seed=None,
                    status="failed",
                    output_path=None,
                    error=str(exc),
                )
                failed_items.append((None, str(exc)))
                continue

            plan_sha256 = _compute_plan_sha256(plan)
            _execute_single_plan(
                plan=plan,
                plan_path=persisted_path,
                plan_sha256=plan_sha256,
                manifest=manifest,
                manifest_path=resolved_manifest_path,
                asset_provider=asset_provider,
                regenerate_assets=regenerate_assets,
                allow_paid_video=allow_paid_video,
                config=config,
                resolved_asset_root=resolved_asset_root,
                resolved_output_root=resolved_output_root,
                registry=active_registry,
                render_fn=active_render_fn,
                succeeded_outputs=succeeded_outputs,
                skipped_outputs=skipped_outputs,
                failed_items=failed_items,
            )

    # Print summary (only succeeded and skipped output paths; never failed paths)
    print(
        f"Render local summary: succeeded={len(succeeded_outputs)}, "
        f"skipped={len(skipped_outputs)}, failed={len(failed_items)}",
        file=out,
    )
    for item_plan_id, output_path_str in succeeded_outputs:
        print(f"  [succeeded] {item_plan_id}: {output_path_str}", file=out)
    for item_plan_id, output_path_str in skipped_outputs:
        print(f"  [skipped] {item_plan_id}: {output_path_str}", file=out)
    for item_plan_id, err_msg in failed_items:
        label = item_plan_id if item_plan_id is not None else "<generation>"
        print(f"  [failed] {label}: {err_msg}", file=out)

    return 1 if failed_items else 0
