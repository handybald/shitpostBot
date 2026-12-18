"""Local subprocess-backed mflux still images (DEC-037 / DEC-043)."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from src.assets.local_provider import _read_png_dimensions
from src.assets.protocol import AssetError, AssetValidationError, ResolvedAsset
from src.content_plan.image_prompts import (
    DEFAULT_NO_TEXT_NEGATIVE,
    DEFAULT_NO_TEXT_POSITIVE,
    apply_no_text_guard,
)
from src.content_plan.models import (
    Scene,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
    validate_path_within_asset_root,
)
from src.utils.config_loader import Config, get_config_instance
from src.utils.executables import resolve_executable
from src.utils.paths import asset_root as get_asset_root

DEFAULT_MFLUX_MODEL = "schnell"
DEFAULT_MFLUX_QUANTIZE = 4
DEFAULT_MFLUX_STEPS = 4
DEFAULT_MFLUX_WIDTH = VIDEO_WIDTH
DEFAULT_MFLUX_HEIGHT = VIDEO_HEIGHT
DEFAULT_MFLUX_OUTPUT_SUBDIR = "mflux"
DEFAULT_MFLUX_TIMEOUT_SEC = 600.0
_UNSET = object()


class MFluxModelWeightsError(AssetError):
    """Local model weights are missing or unavailable in the local cache."""


class MFluxExecutionError(AssetError):
    """The mflux executable failed or did not produce an image."""


def _positive_int(value: object, key: str, *, coerce: bool = True) -> int:
    if coerce and isinstance(value, str):
        try:
            value = int(value)
        except ValueError:
            pass
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise AssetValidationError(f"assets.mflux.{key} must be a positive integer")
    return value


def _boolean(value: object, key: str) -> bool:
    # Same parsing as ``ai_video_provider._boolean`` (copied, not imported from the paid module).
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        if value.lower() in ("true", "1", "yes"):
            return True
        if value.lower() in ("false", "0", "no"):
            return False
    raise AssetValidationError(f"assets.mflux.{key} must be a boolean")


def _non_blank(value: object, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AssetValidationError(f"assets.mflux.{key} must be a non-blank string")
    return value.strip()


def _term_list(value: object, key: str) -> tuple[str, ...]:
    if isinstance(value, str):
        items: list[object] = value.split(",")
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        raise AssetValidationError(
            f"assets.mflux.{key} must be a list of strings or a comma-separated string"
        )
    if any(not isinstance(item, str) for item in items):
        raise AssetValidationError(f"assets.mflux.{key} must contain only strings")
    terms = tuple(item.strip() for item in items if item.strip())  # type: ignore[union-attr]
    if not terms:
        raise AssetValidationError(f"assets.mflux.{key} must name at least one term")
    return terms


def _portrait(width: int, height: int) -> None:
    if height <= width:
        raise AssetValidationError(
            "assets.mflux.width / assets.mflux.height must be portrait (height > width)"
        )


def _missing_weights(detail: str) -> bool:
    detail = detail.lower()
    return any(
        marker in detail
        for marker in (
            "localentrynotfound",
            "repositorynotfound",
            "weights not found",
            "model not found",
            "cannot find the requested files",
            "not found in local cache",
            "missing weights",
            "missing model",
            "offline mode",
            "offlinemodeisenabled",
            "outgoing traffic has been disabled",
        )
    ) or (
        "no such file" in detail
        and any(
            word in detail
            for word in (
                "weight",
                "model",
                "safetensors",
                "huggingface",
                "cache",
            )
        )
    )


class MFluxImageProvider:
    """Generate portrait PNGs locally with content-hash reuse and portable metadata."""

    name: str = "mflux"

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
        forbid_text: object = _UNSET,
        no_text_positive: object = _UNSET,
        no_text_negative: object = _UNSET,
    ) -> None:
        self._config = config if config is not None else get_config_instance()
        root = (
            Path(asset_root) if asset_root is not None else get_asset_root(self._config)
        )
        self._asset_root = root.expanduser().resolve(strict=False)
        settings = self._config.get("assets.mflux", {})
        if not isinstance(settings, dict):
            raise AssetValidationError("assets.mflux must be a mapping")

        def setting(key: str, override: object, default: object) -> object:
            return settings.get(key, default) if override is _UNSET else override

        model = setting("model", model, DEFAULT_MFLUX_MODEL)
        if not isinstance(model, str) or not model.strip():
            raise AssetValidationError("assets.mflux.model must be a non-empty string")
        self._model = model.strip()
        quantize = setting("quantize", quantize, DEFAULT_MFLUX_QUANTIZE)
        self._quantize = (
            None if quantize in (None, "") else _positive_int(quantize, "quantize")
        )
        self._steps = _positive_int(
            setting("steps", steps, DEFAULT_MFLUX_STEPS), "steps"
        )
        self._width = _positive_int(
            setting("width", width, DEFAULT_MFLUX_WIDTH), "width"
        )
        self._height = _positive_int(
            setting("height", height, DEFAULT_MFLUX_HEIGHT), "height"
        )
        _portrait(self._width, self._height)
        output_subdir = setting(
            "output_subdir", output_subdir, DEFAULT_MFLUX_OUTPUT_SUBDIR
        )
        try:
            self._output_subdir = validate_path_within_asset_root(
                output_subdir, self._asset_root
            )
        except ValueError as exc:
            raise AssetValidationError(f"assets.mflux.output_subdir: {exc}") from exc
        model_path = setting("model_path", model_path, None)
        if model_path is not None and not isinstance(model_path, str):
            raise AssetValidationError("assets.mflux.model_path must be a string")
        self._model_path = (
            model_path.strip() or None if model_path is not None else None
        )
        timeout_sec = setting("timeout_sec", timeout_sec, DEFAULT_MFLUX_TIMEOUT_SEC)
        try:
            if isinstance(timeout_sec, bool):
                raise ValueError
            self._timeout_sec = float(timeout_sec)
            if not math.isfinite(self._timeout_sec) or self._timeout_sec <= 0:
                raise ValueError
        except (TypeError, ValueError, OverflowError) as exc:
            raise AssetValidationError(
                "assets.mflux.timeout_sec must be positive and finite"
            ) from exc
        self._forbid_text = _boolean(
            setting("forbid_text", forbid_text, True), "forbid_text"
        )
        self._no_text_positive = _non_blank(
            setting("no_text_positive", no_text_positive, DEFAULT_NO_TEXT_POSITIVE),
            "no_text_positive",
        )
        self._no_text_negative = _term_list(
            setting("no_text_negative", no_text_negative, DEFAULT_NO_TEXT_NEGATIVE),
            "no_text_negative",
        )

    @property
    def asset_root(self) -> Path:
        """Resolved root containing all generated assets."""
        return self._asset_root

    def build_prompts(self, scene: Scene) -> tuple[str, str]:
        """Final (prompt, negative_prompt) sent to mflux, with the no-text guard if enabled."""
        prompt = scene.visual_prompt.strip()
        if not prompt:
            raise AssetValidationError("visual_prompt must not be blank")
        negative_prompt = (scene.negative_prompt or "").strip()
        if not self._forbid_text:
            return prompt, negative_prompt
        return apply_no_text_guard(
            prompt,
            negative_prompt,
            positive=self._no_text_positive,
            negative_terms=self._no_text_negative,
        )

    def _contained(
        self,
        path: Path,
        target_dir: Optional[Path] = None,
        *,
        allow_root: bool = False,
    ) -> Path:
        try:
            resolved = path.resolve(strict=False)
            if not (allow_root and resolved == self._asset_root):
                validate_path_within_asset_root(str(resolved), self._asset_root)
            if target_dir is not None and not resolved.is_relative_to(target_dir):
                raise ValueError(f"{path} escapes target directory {target_dir}")
            return resolved
        except (ValueError, OSError, RuntimeError) as exc:
            raise AssetValidationError(f"paths.asset_root containment: {exc}") from exc

    @staticmethod
    def _reusable(
        output_path: Path,
        sidecar_path: Path,
        data: dict[str, object],
        relative_path: str,
    ) -> Optional[tuple[int, int]]:
        try:
            if not output_path.is_file() or output_path.stat().st_size == 0:
                return None
            actual_width, actual_height = _read_png_dimensions(output_path)
            _portrait(actual_width, actual_height)
            if not sidecar_path.is_file():
                return None
            sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError, AssetValidationError):
            return None
        if not isinstance(sidecar, dict):
            return None
        for key, expected in data.items():
            if key in ("width", "height"):
                continue
            if key not in sidecar:
                return None
            actual = sidecar[key]
            if isinstance(actual, bool) != isinstance(expected, bool) or actual != expected:
                return None
        if sidecar.get("output_path") != relative_path:
            return None
        sidecar_width = sidecar.get("width")
        sidecar_height = sidecar.get("height")
        if (
            isinstance(sidecar_width, bool)
            or not isinstance(sidecar_width, int)
            or isinstance(sidecar_height, bool)
            or not isinstance(sidecar_height, int)
            or sidecar_width != actual_width
            or sidecar_height != actual_height
        ):
            return None
        return actual_width, actual_height

    def _build_resolved_asset(
        self,
        *,
        scene_id: str,
        output_path: Path,
        relative_path: str,
        sidecar_path: Path,
        width: int,
        height: int,
        seed: int,
        plan_id: Optional[str],
        prompt: str,
        negative_prompt: str,
        reused: bool,
    ) -> ResolvedAsset:
        return ResolvedAsset(
            scene_id=scene_id,
            provider=self.name,
            media_type="image",
            path=output_path,
            relative_path=relative_path,
            width=width,
            height=height,
            seed=seed,
            duration_sec=None,
            metadata={
                "sidecar_path": str(sidecar_path),
                "sidecar_relative_path": sidecar_path.relative_to(
                    self._asset_root
                ).as_posix(),
                "model": self._model,
                "quantize": self._quantize,
                "steps": self._steps,
                "plan_id": plan_id,
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "reused": reused,
            },
        )

    def acquire(
        self,
        scene: Scene,
        *,
        output_dir: Optional[Path] = None,
        seed: int = 0,
        width: Optional[int] = None,
        height: Optional[int] = None,
        plan_id: Optional[str] = None,
        regenerate: bool = False,
    ) -> ResolvedAsset:
        """Reuse a valid content-hashed PNG or invoke mflux and publish deterministic metadata."""
        if not isinstance(regenerate, bool):
            raise AssetValidationError("regenerate must be a boolean")
        prompt, negative_prompt = self.build_prompts(scene)
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise AssetValidationError("seed must be a non-negative integer")
        width = _positive_int(
            self._width if width is None else width, "width", coerce=False
        )
        height = _positive_int(
            self._height if height is None else height, "height", coerce=False
        )
        _portrait(width, height)
        if plan_id is not None and not isinstance(plan_id, str):
            raise AssetValidationError("plan_id must be a string or None")
        plan_id = plan_id.strip() or None if plan_id is not None else None
        target_dir = self._contained(
            (
                Path(output_dir).expanduser()
                if output_dir is not None
                else self._asset_root / self._output_subdir
            ),
            allow_root=output_dir is not None,
        )
        data: dict[str, object] = dict(
            plan_id=plan_id,
            scene_id=scene.scene_id,
            prompt=prompt,
            negative_prompt=negative_prompt,
            seed=seed,
            model=self._model,
            quantize=self._quantize,
            steps=self._steps,
            width=width,
            height=height,
        )
        digest = hashlib.sha256(
            json.dumps(data, sort_keys=True).encode("utf-8")
        ).hexdigest()[:12]
        ids = [plan_id, scene.scene_id] if plan_id is not None else [scene.scene_id]
        prefix = "_".join(
            re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")[:64] for value in ids
        )
        output_path = self._contained(target_dir / f"{prefix}_{digest}.png", target_dir)
        sidecar_path = output_path.with_suffix(".json")
        self._contained(sidecar_path, target_dir)
        relative_path = output_path.relative_to(self._asset_root).as_posix()
        if not regenerate:
            reusable_dims = self._reusable(output_path, sidecar_path, data, relative_path)
            if reusable_dims is not None:
                actual_width, actual_height = reusable_dims
                return self._build_resolved_asset(
                    scene_id=scene.scene_id,
                    output_path=output_path,
                    relative_path=relative_path,
                    sidecar_path=sidecar_path,
                    width=actual_width,
                    height=actual_height,
                    seed=seed,
                    plan_id=plan_id,
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    reused=True,
                )
        mflux_bin = resolve_executable("mflux", config=self._config)
        resolved_model_path = None
        local_path = self._model_path
        if local_path is None and self._model.startswith(("/", "./", "../", "~/")):
            local_path = self._model
        if local_path is not None:
            weights = Path(local_path).expanduser().resolve(strict=False)
            if (
                not weights.exists()
                or (weights.is_dir() and not any(weights.iterdir()))
                or (weights.is_file() and weights.stat().st_size == 0)
            ):
                raise MFluxModelWeightsError(
                    f"Missing or empty local weights at {weights}. Check assets.mflux.model_path "
                    "(MFLUX_MODEL_PATH) and assets.mflux.model (MFLUX_MODEL); local weights "
                    "must be pre-downloaded; automatic download is out of scope."
                )
            if self._model_path is not None:
                resolved_model_path = weights
        target_dir.mkdir(parents=True, exist_ok=True)
        argv = [mflux_bin, "--model", self._model, "--prompt", prompt]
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
                str(width),
                "--height",
                str(height),
                "--output",
                str(output_path),
            ]
        )
        backup_path: Optional[Path] = None
        if output_path.exists() or output_path.is_symlink():
            candidate_backup = self._contained(
                target_dir / f".{output_path.name}.bak", target_dir
            )
            os.replace(output_path, candidate_backup)
            backup_path = candidate_backup

        def restore_backup() -> None:
            if output_path.is_symlink() or output_path.is_file():
                output_path.unlink(missing_ok=True)
            if backup_path is not None and (
                backup_path.exists() or backup_path.is_symlink()
            ):
                os.replace(backup_path, output_path)

        # Set these before the child imports Hugging Face / Transformers. Even
        # cache-based loading must never download missing weights or tokenizers.
        child_env = os.environ.copy()
        child_env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        try:
            try:
                result = subprocess.run(
                    argv,
                    capture_output=True,
                    text=True,
                    timeout=self._timeout_sec,
                    check=False,
                    shell=False,
                    env=child_env,
                )
            except subprocess.TimeoutExpired as exc:
                raise MFluxExecutionError(
                    "mflux timed out; check assets.mflux.timeout_sec, assets.mflux.model, assets.mflux.steps"
                ) from exc
            except OSError as exc:
                raise MFluxExecutionError(
                    f"Cannot invoke mflux; check tools.mflux_bin: {exc}"
                ) from exc
            if result.returncode != 0:
                detail = f"{result.stderr}\n{result.stdout}".strip()
                error = (
                    MFluxModelWeightsError
                    if _missing_weights(detail)
                    else MFluxExecutionError
                )
                raise error(
                    f"mflux exit code {result.returncode}; check tools.mflux_bin, assets.mflux.model, "
                    f"assets.mflux.model_path, assets.mflux.quantize, assets.mflux.steps. "
                    f"Local weights must be pre-downloaded. Details: {detail[:2000]}"
                )
            resolved_output = self._contained(output_path, target_dir)
            self._contained(sidecar_path, target_dir)
            if not resolved_output.is_file() or resolved_output.stat().st_size == 0:
                raise MFluxExecutionError(
                    f"mflux exit code 0 produced no non-empty image at {resolved_output}; check tools.mflux_bin"
                )
            actual_width, actual_height = _read_png_dimensions(resolved_output)
            _portrait(actual_width, actual_height)
            relative_path = resolved_output.relative_to(self._asset_root).as_posix()
            data.update(
                width=actual_width, height=actual_height, output_path=relative_path
            )
            fd, tmp_name = tempfile.mkstemp(
                prefix=".mflux_sidecar_", suffix=".tmp", dir=str(target_dir)
            )
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(
                        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
                        + "\n"
                    )
                os.replace(tmp_path, sidecar_path)
            except BaseException:
                tmp_path.unlink(missing_ok=True)
                raise
        except BaseException:
            restore_backup()
            raise
        if backup_path is not None:
            backup_path.unlink(missing_ok=True)
        return self._build_resolved_asset(
            scene_id=scene.scene_id,
            output_path=resolved_output,
            relative_path=relative_path,
            sidecar_path=sidecar_path,
            width=actual_width,
            height=actual_height,
            seed=seed,
            plan_id=plan_id,
            prompt=prompt,
            negative_prompt=negative_prompt,
            reused=False,
        )
