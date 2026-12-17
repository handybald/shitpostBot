"""Opt-in single-shot Kling generation with validated, content-addressed reuse."""

from __future__ import annotations

from concurrent.futures import Future, TimeoutError as FutureTimeout
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import sys
import tempfile
from threading import Thread
from typing import Any, Callable, TextIO

from src.assets.local_provider import LocalAssetProvider
from src.assets.protocol import (
    AssetError,
    AssetProbeError,
    AssetValidationError,
    ProviderNotConfiguredError,
    ResolvedAsset,
)
from src.content_plan.models import (
    Scene,
    VIDEO_WIDTH,
    VIDEO_HEIGHT,
    validate_path_within_asset_root,
)
from src.utils.config_loader import Config, get_config_instance
from src.utils.paths import asset_root as get_asset_root
from src.utils.executables import ExecutableNotFoundError

DEFAULT_AI_VIDEO_ENDPOINT = "kling/v4.5-preview/text-to-video"
DEFAULT_AI_VIDEO_PRICE_PER_SEC: dict[str, float] = {"1080p": 0.197, "480p": 0.049}
DEFAULT_AI_VIDEO_RESOLUTION = "1080p"
DEFAULT_AI_VIDEO_ASPECT_RATIO = "9:16"
DEFAULT_AI_VIDEO_OUTPUT_SUBDIR = "ai_video"
DEFAULT_AI_VIDEO_ALLOW_PAID = False
DEFAULT_AI_VIDEO_MAX_COST_USD = 2.00
DEFAULT_AI_VIDEO_TIMEOUT_SEC = 600.0
DEFAULT_AI_VIDEO_DOWNLOAD_TIMEOUT_SEC = 120.0
_UNSET = object()
logger = logging.getLogger(__name__)


class AiVideoSpendGuardError(AssetError):
    """Paid generation was not authorized or exceeds its cap."""


class AiVideoExecutionError(AssetError):
    """The generation API failed or returned an invalid response."""


class AiVideoTimeoutError(AiVideoExecutionError):
    """Generation exceeded the configured wait timeout."""


class AiVideoDownloadError(AiVideoExecutionError):
    """The generated clip could not be downloaded."""


def _finite(
    value: object, name: str, minimum: float = 0, exclusive: bool = False
) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise AssetValidationError(f"{name} must be a finite number") from None
    if (
        isinstance(value, bool)
        or not math.isfinite(result)
        or result < minimum
        or (exclusive and result == minimum)
    ):
        raise AssetValidationError(f"Invalid {name}")
    return result


def _boolean(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        if value.lower() in ("true", "1", "yes"):
            return True
        if value.lower() in ("false", "0", "no"):
            return False
    raise AssetValidationError("allow_paid must be a boolean")


class AiVideoProvider:
    name: str = "ai_video"

    def __init__(
        self,
        asset_root: Path | str | None = None,
        *,
        config: Config | None = None,
        endpoint=_UNSET,
        resolution=_UNSET,
        aspect_ratio=_UNSET,
        output_subdir=_UNSET,
        allow_paid=_UNSET,
        max_cost_usd=_UNSET,
        timeout_sec=_UNSET,
        download_timeout_sec=_UNSET,
        price_per_sec: dict[str, float] | None = None,
        fal_client: Any = None,
        downloader: Callable[[str, Path], None] | None = None,
        cost_stream: TextIO | None = None,
    ) -> None:
        self._config = config if config is not None else get_config_instance()
        self._asset_root = (
            Path(asset_root if asset_root is not None else get_asset_root(self._config))
            .expanduser()
            .resolve()
        )
        settings = self._config.get("assets.ai_video", {})
        if not isinstance(settings, dict):
            raise AssetValidationError("assets.ai_video must be a mapping")

        def setting(key, value, default):
            return settings.get(key, default) if value is _UNSET else value

        self._endpoint = setting("endpoint", endpoint, DEFAULT_AI_VIDEO_ENDPOINT)
        self._resolution = setting(
            "resolution", resolution, DEFAULT_AI_VIDEO_RESOLUTION
        )
        self._aspect_ratio = setting(
            "aspect_ratio", aspect_ratio, DEFAULT_AI_VIDEO_ASPECT_RATIO
        )
        self._price_per_sec = dict(
            DEFAULT_AI_VIDEO_PRICE_PER_SEC if price_per_sec is None else price_per_sec
        )
        for key, price in self._price_per_sec.items():
            self._price_per_sec[key] = _finite(price, "price_per_sec", exclusive=True)
        if not isinstance(self._endpoint, str) or not self._endpoint.strip():
            raise AssetValidationError("endpoint must be non-blank")
        if self._endpoint != DEFAULT_AI_VIDEO_ENDPOINT and price_per_sec is None:
            raise AssetValidationError(
                "A custom endpoint requires an explicit price_per_sec table"
            )
        if (
            not isinstance(self._resolution, str)
            or self._resolution not in self._price_per_sec
        ):
            raise AssetValidationError("Unsupported ai_video resolution")
        if self._aspect_ratio != "9:16":
            raise AssetValidationError("ai_video aspect_ratio must be 9:16")
        self._allow_paid = _boolean(
            setting("allow_paid", allow_paid, DEFAULT_AI_VIDEO_ALLOW_PAID)
        )
        self._max_cost_usd = _finite(
            setting("max_cost_usd", max_cost_usd, DEFAULT_AI_VIDEO_MAX_COST_USD),
            "max_cost_usd",
        )
        self._timeout_sec = _finite(
            setting("timeout_sec", timeout_sec, DEFAULT_AI_VIDEO_TIMEOUT_SEC),
            "timeout_sec",
            exclusive=True,
        )
        self._download_timeout_sec = _finite(
            setting(
                "download_timeout_sec",
                download_timeout_sec,
                DEFAULT_AI_VIDEO_DOWNLOAD_TIMEOUT_SEC,
            ),
            "download_timeout_sec",
            exclusive=True,
        )
        self._output_subdir = setting(
            "output_subdir", output_subdir, DEFAULT_AI_VIDEO_OUTPUT_SUBDIR
        )
        self._contained(self._output_subdir)
        self._fal_client, self._downloader, self._cost_stream = (
            fal_client,
            downloader,
            cost_stream,
        )

    def _contained(self, path: Path | str) -> Path:
        if not isinstance(path, (str, Path)):
            raise AssetValidationError("Asset directory must be a path string")
        try:
            validate_path_within_asset_root(str(path), self._asset_root)
        except ValueError as exc:
            raise AssetValidationError(str(exc)) from None
        return (self._asset_root / path).resolve()

    @staticmethod
    def select_duration(scene_duration_sec: float) -> int:
        return 5 if scene_duration_sec <= 5.0 else 10

    def estimate_cost_usd(self, duration: int, resolution: str) -> float:
        return round(duration * self._price_per_sec[resolution], 4)

    @staticmethod
    def compute_cache_key(
        endpoint: str, prompt: str, duration: int, resolution: str, seed: int
    ) -> str:
        payload = dict(
            endpoint=endpoint,
            prompt=prompt,
            duration=duration,
            resolution=resolution,
            seed=seed,
        )
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def _probe_video(self, path: Path, scene: Scene) -> tuple[int, int, float, bool]:
        try:
            return LocalAssetProvider(
                self._asset_root, config=self._config
            )._probe_video(path, scene, include_audio=True)
        except ExecutableNotFoundError:
            raise AssetProbeError("ffprobe executable is not available") from None

    @staticmethod
    def _scrub_secret(text: str, secret: str) -> str:
        return text.replace(secret, "[REDACTED]") if secret else text

    def _import_fal_client(self):
        if self._fal_client is not None:
            return self._fal_client
        try:
            import fal_client
        except ImportError:
            raise ProviderNotConfiguredError(
                "fal-client package is not installed. Install with: pip install fal-client"
            ) from None
        return fal_client

    def _download_video(self, url: str, dest_path: Path) -> None:
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise AiVideoDownloadError("Invalid video download URL")
        try:
            if self._downloader is not None:
                self._downloader(url, dest_path)
            else:
                import requests

                with requests.get(
                    url, stream=True, timeout=self._download_timeout_sec
                ) as response:
                    if response.status_code != 200:
                        raise AiVideoDownloadError(
                            f"Video download HTTP status {response.status_code}"
                        )
                    with dest_path.open("wb") as handle:
                        for chunk in response.iter_content(chunk_size=1024 * 1024):
                            handle.write(chunk)
            if not dest_path.is_file() or dest_path.stat().st_size == 0:
                raise AiVideoDownloadError("Empty video download")
        except Exception:
            # URLs and transport exception details may contain credentials.
            raise AiVideoDownloadError("Video download failed or was empty") from None

    def acquire(
        self,
        scene: Scene,
        *,
        output_dir: Path | None = None,
        seed: int = 0,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT,
        plan_id: str | None = None,
        regenerate: bool = False,
        allow_paid: bool | None = None,
    ) -> ResolvedAsset:
        prompt = scene.visual_prompt
        if not isinstance(prompt, str) or not prompt.strip():
            raise AssetValidationError("visual_prompt must be non-blank")
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise AssetValidationError("seed must be a non-negative integer")
        if not isinstance(regenerate, bool) or (
            allow_paid is not None and not isinstance(allow_paid, bool)
        ):
            raise AssetValidationError("regenerate and allow_paid must be boolean")
        target = self._contained(
            output_dir if output_dir is not None else self._output_subdir
        )
        duration = self.select_duration(scene.duration_sec)
        cost = self.estimate_cost_usd(duration, self._resolution)
        key = self.compute_cache_key(
            self._endpoint, prompt, duration, self._resolution, seed
        )
        output = self._contained(target / f"kling_{key[:16]}.mp4")
        sidecar = self._contained(output.with_suffix(".json"))
        if output.parent != target or sidecar.parent != target:
            raise AssetValidationError("Cache paths must stay inside target directory")
        relative = output.relative_to(self._asset_root).as_posix()
        expected = dict(
            endpoint=self._endpoint,
            prompt=prompt,
            duration=duration,
            resolution=self._resolution,
            seed=seed,
            cache_key=key,
            output_path=relative,
        )

        def resolved(probe, cached):
            w, h, seconds, audio = probe
            return ResolvedAsset(
                scene.scene_id,
                self.name,
                "video",
                output,
                relative,
                w,
                h,
                seconds,
                seed,
                {
                    **expected,
                    "reused": cached,
                    "cached": cached,
                    "has_audio": audio,
                    "estimated_cost_usd": cost,
                    "paid_cost_usd": 0.0 if cached else cost,
                    "sidecar_path": sidecar.relative_to(self._asset_root).as_posix(),
                    "sidecar_relative_path": sidecar.relative_to(
                        self._asset_root
                    ).as_posix(),
                },
            )

        if (
            not regenerate
            and output.is_file()
            and output.stat().st_size
            and sidecar.is_file()
        ):
            try:
                data = json.loads(sidecar.read_text())
                if isinstance(data, dict) and all(
                    data.get(k) == v for k, v in expected.items()
                ):
                    return resolved(self._probe_video(output, scene), True)
            except (ValueError, OSError, AssetError):
                pass
        estimate = (
            f"Estimated ai_video cost: ${cost:.4f} USD (endpoint={self._endpoint}, "
            f"resolution={self._resolution}, duration={duration}s, cap=${self._max_cost_usd:.2f} USD)"
        )
        print(estimate, file=self._cost_stream or sys.stdout, flush=True)
        logger.info(estimate)
        if not (self._allow_paid if allow_paid is None else allow_paid):
            raise AiVideoSpendGuardError(
                f"Paid ai_video generation refused (estimated cost ${cost:.4f} USD). Pass --allow-paid-video or set AI_VIDEO_ALLOW_PAID=true to opt in."
            )
        if cost > self._max_cost_usd + 1e-9:
            raise AiVideoSpendGuardError(
                f"Estimated ai_video cost ${cost:.4f} USD exceeds per-video cap ${self._max_cost_usd:.2f} USD"
            )
        secret = (os.getenv("FAL_KEY") or "").strip()
        if not secret or secret == "your_fal_api_key_here":
            raise ProviderNotConfiguredError(
                "FAL_KEY environment variable is not set; configure FAL_KEY in your environment or .env to use ai_video."
            )
        client = self._import_fal_client()
        future: Future = Future()

        def invoke() -> None:
            try:
                future.set_result(
                    client.subscribe(
                        self._endpoint,
                        arguments={
                            "prompt": prompt,
                            "duration": duration,
                            "resolution": self._resolution,
                            "aspect_ratio": self._aspect_ratio,
                            "seed": seed,
                        },
                    )
                )
            except Exception as exc:
                future.set_exception(
                    AiVideoExecutionError(
                        self._scrub_secret(f"ai_video API failure: {exc}", secret)
                    )
                )

        # A daemon worker avoids ThreadPoolExecutor's exit-time join of a hung SDK
        # request. Timing out does not cancel billing on the remote service.
        Thread(target=invoke, name="ai-video-request", daemon=True).start()
        try:
            result = future.result(timeout=self._timeout_sec)
        except FutureTimeout:
            raise AiVideoTimeoutError(
                "ai_video API timed out; remote generation may still incur cost"
            ) from None
        except AiVideoExecutionError as exc:
            raise exc from None
        video = result.get("video") if isinstance(result, dict) else None
        url = video.get("url") if isinstance(video, dict) else None
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise AiVideoExecutionError(
                "ai_video API response contains no valid video URL"
            )
        target.mkdir(parents=True, exist_ok=True)
        temporary = []

        def temp(suffix):
            fd, name = tempfile.mkstemp(prefix=".ai_video_", suffix=suffix, dir=target)
            os.close(fd)
            path = Path(name)
            temporary.append(path)
            return path

        try:
            clip = temp(".mp4.tmp")
            self._download_video(url, clip)
            probe = self._probe_video(clip, scene)
            w, h, seconds, audio = probe
            metadata = {
                **expected,
                "aspect_ratio": self._aspect_ratio,
                "width": w,
                "height": h,
                "duration_sec": seconds,
                "has_audio": audio,
                "estimated_cost_usd": cost,
                "price_per_sec_usd": self._price_per_sec[self._resolution],
            }
            meta = temp(".json.tmp")
            meta.write_text(json.dumps(metadata, sort_keys=True, indent=2) + "\n")
            # Keep the old pair recoverable if either replacement fails.
            backup = temp(".backup") if output.exists() else None
            if backup is not None:
                backup.write_bytes(output.read_bytes())
            os.replace(clip, output)
            try:
                os.replace(meta, sidecar)
            except OSError:
                if backup is not None:
                    os.replace(backup, output)
                else:
                    output.unlink(missing_ok=True)
                raise
            return resolved(probe, False)
        except AssetError:
            raise
        except Exception as exc:
            raise AiVideoExecutionError(
                self._scrub_secret(f"ai_video cache write failed: {exc}", secret)
            ) from None
        finally:
            for path in temporary:
                path.unlink(missing_ok=True)
