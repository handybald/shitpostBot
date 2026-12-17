"""LocalAssetProvider for validated local images and videos inside asset_root (BOT-020)."""

from __future__ import annotations

import json
import math
import os
import struct
import subprocess
from pathlib import Path
from typing import Any, Optional

from src.assets.protocol import (
    AssetNotFoundError,
    AssetProbeError,
    AssetValidationError,
    MediaType,
    ResolvedAsset,
)
from src.content_plan.models import (
    FRAME_TOLERANCE_SEC,
    Scene,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
    validate_path_within_asset_root,
)
from src.utils.config_loader import Config
from src.utils.executables import resolve_executable
from src.utils.paths import asset_root as get_asset_root

ALLOWED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp"})
ALLOWED_VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".mov", ".m4v", ".webm", ".mkv"})

_FLOAT_EPS: float = 1e-9
_PNG_SIGNATURE: bytes = b"\x89PNG\r\n\x1a\n"
_JPEG_SOF_MARKERS: frozenset[int] = frozenset(
    {
        0xC0,
        0xC1,
        0xC2,
        0xC3,
        0xC5,
        0xC6,
        0xC7,
        0xC9,
        0xCA,
        0xCB,
        0xCD,
        0xCE,
        0xCF,
    }
)
_JPEG_STANDALONE_MARKERS: frozenset[int] = frozenset(
    {0x01, 0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9}
)


def _read_png_dimensions(path: Path) -> tuple[int, int]:
    try:
        with path.open("rb") as handle:
            header = handle.read(24)
    except OSError as exc:
        raise AssetValidationError(f"Failed to read PNG image {path}: {exc}") from exc

    if len(header) < 24 or header[:8] != _PNG_SIGNATURE:
        raise AssetValidationError(f"Invalid or truncated PNG header in {path}")
    (ihdr_len,) = struct.unpack(">I", header[8:12])
    if ihdr_len != 13 or header[12:16] != b"IHDR":
        raise AssetValidationError(f"Missing or malformed PNG IHDR chunk in {path}")

    width, height = struct.unpack(">II", header[16:24])
    if width <= 0 or height <= 0:
        raise AssetValidationError(
            f"PNG image {path} has non-positive dimensions ({width}x{height})"
        )
    return width, height


def _read_jpeg_dimensions(path: Path) -> tuple[int, int]:
    try:
        file_size = path.stat().st_size
        with path.open("rb") as handle:
            soi = handle.read(2)
            if soi != b"\xff\xd8":
                raise AssetValidationError(f"Invalid JPEG header (missing SOI marker) in {path}")

            while True:
                marker_prefix = handle.read(1)
                if not marker_prefix:
                    raise AssetValidationError(
                        f"Truncated JPEG file {path}: reached EOF before SOF marker"
                    )
                if marker_prefix[0] != 0xFF:
                    raise AssetValidationError(
                        f"Corrupt JPEG marker stream in {path}: expected 0xFF, got 0x{marker_prefix[0]:02x}"
                    )

                marker = 0xFF
                while marker == 0xFF:
                    nxt = handle.read(1)
                    if not nxt:
                        raise AssetValidationError(
                            f"Truncated JPEG file {path}: EOF while reading marker byte"
                        )
                    marker = nxt[0]

                if marker == 0x00:
                    raise AssetValidationError(f"Corrupt JPEG stuffed zero byte in {path}")

                if marker in (0xD9, 0xDA):
                    raise AssetValidationError(
                        f"JPEG file {path} contains no start-of-frame (SOF) dimension marker"
                    )

                if marker in _JPEG_STANDALONE_MARKERS:
                    continue

                length_bytes = handle.read(2)
                if len(length_bytes) != 2:
                    raise AssetValidationError(
                        f"Truncated JPEG segment length in {path} for marker 0x{marker:02x}"
                    )
                (segment_length,) = struct.unpack(">H", length_bytes)
                if segment_length < 2:
                    raise AssetValidationError(
                        f"Invalid JPEG segment length {segment_length} in {path}"
                    )
                payload_length = segment_length - 2

                if marker in _JPEG_SOF_MARKERS:
                    if payload_length < 5:
                        raise AssetValidationError(
                            f"Truncated JPEG SOF segment in {path} (payload {payload_length} bytes)"
                        )
                    sof_header = handle.read(5)
                    if len(sof_header) != 5:
                        raise AssetValidationError(f"Truncated JPEG SOF payload in {path}")
                    height, width = struct.unpack(">HH", sof_header[1:5])
                    if width <= 0 or height <= 0:
                        raise AssetValidationError(
                            f"JPEG image {path} has non-positive dimensions ({width}x{height})"
                        )
                    return width, height

                next_pos = handle.tell() + payload_length
                if next_pos > file_size:
                    raise AssetValidationError(
                        f"Truncated JPEG segment payload in {path} for marker 0x{marker:02x}"
                    )
                handle.seek(payload_length, os.SEEK_CUR)
    except AssetValidationError:
        raise
    except OSError as exc:
        raise AssetValidationError(f"Failed to read JPEG image {path}: {exc}") from exc


def _read_webp_dimensions(path: Path) -> tuple[int, int]:
    try:
        with path.open("rb") as handle:
            data = handle.read(30)
    except OSError as exc:
        raise AssetValidationError(f"Failed to read WEBP image {path}: {exc}") from exc

    if len(data) < 20 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise AssetValidationError(f"Invalid or truncated WEBP RIFF header in {path}")

    fourcc = data[12:16]
    if fourcc == b"VP8 ":
        if len(data) < 30 or data[23:26] != b"\x9d\x01\x2a":
            raise AssetValidationError(f"Invalid or truncated lossy WEBP (VP8 ) header in {path}")
        raw_w, raw_h = struct.unpack("<HH", data[26:30])
        width = raw_w & 0x3FFF
        height = raw_h & 0x3FFF
    elif fourcc == b"VP8L":
        if len(data) < 25 or data[20] != 0x2F:
            raise AssetValidationError(
                f"Invalid or truncated lossless WEBP (VP8L) header in {path}"
            )
        (bits,) = struct.unpack("<I", data[21:25])
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
    elif fourcc == b"VP8X":
        if len(data) < 30:
            raise AssetValidationError(
                f"Invalid or truncated extended WEBP (VP8X) header in {path}"
            )
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
    else:
        raise AssetValidationError(
            f"Unsupported or corrupt WEBP chunk type {fourcc!r} in {path}"
        )

    if width <= 0 or height <= 0:
        raise AssetValidationError(
            f"WEBP image {path} has non-positive dimensions ({width}x{height})"
        )
    return width, height


def _read_image_dimensions(path: Path, extension: str) -> tuple[int, int]:
    ext = extension.lower()
    if ext == ".png":
        return _read_png_dimensions(path)
    if ext in (".jpg", ".jpeg"):
        return _read_jpeg_dimensions(path)
    if ext == ".webp":
        return _read_webp_dimensions(path)
    raise AssetValidationError(
        f"No built-in image header parser available for extension {extension!r} ({path})"
    )


def _parse_positive_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            parsed = int(stripped)
        except ValueError:
            return None
        return parsed if parsed > 0 else None
    return None


def _parse_finite_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


def _is_missing_duration(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and value.strip().upper() in ("", "N/A"):
        return True
    return False


def _extract_rotation_degrees(video_stream: dict[str, Any]) -> Optional[float]:
    side_data_list = video_stream.get("side_data_list")
    if isinstance(side_data_list, list):
        for entry in side_data_list:
            if isinstance(entry, dict) and "rotation" in entry:
                rot = _parse_finite_float(entry.get("rotation"))
                if rot is not None:
                    return rot

    tags = video_stream.get("tags")
    if isinstance(tags, dict) and "rotate" in tags:
        rot = _parse_finite_float(tags.get("rotate"))
        if rot is not None:
            return rot

    return None


class LocalAssetProvider:
    """Validates and resolves local image/video files strictly inside ``asset_root``."""

    name: str = "local"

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
        raw_root = Path(asset_root) if asset_root is not None else get_asset_root(config)
        self.asset_root: Path = raw_root.expanduser().resolve(strict=False)
        self._config = config
        self._allowed_image_extensions: frozenset[str] = frozenset(
            ext.lower() for ext in allowed_image_extensions
        )
        self._allowed_video_extensions: frozenset[str] = frozenset(
            ext.lower() for ext in allowed_video_extensions
        )
        self._require_portrait = require_portrait
        self._duration_tolerance_sec = duration_tolerance_sec
        self._ffprobe_timeout_sec = ffprobe_timeout_sec

    def _unsupported_extension_error(self, scene_id: str, ext: str, filename: str) -> AssetValidationError:
        allowed_images = ", ".join(sorted(self._allowed_image_extensions))
        allowed_videos = ", ".join(sorted(self._allowed_video_extensions))
        ext_display = ext if ext else "<none>"
        return AssetValidationError(
            f"Unsupported asset extension {ext_display!r} for scene {scene_id!r} ({filename}). "
            f"Allowed image extensions: [{allowed_images}]; "
            f"allowed video extensions: [{allowed_videos}]"
        )

    def _probe_video(self, path: Path, scene: Scene, *, include_audio: bool = False):
        ffprobe_bin = resolve_executable("ffprobe", config=self._config)
        cmd = [
            ffprobe_bin,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-print_format",
            "json",
            str(path),
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self._ffprobe_timeout_sec,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise AssetProbeError(
                f"ffprobe timed out after {self._ffprobe_timeout_sec}s probing "
                f"{path} for scene {scene.scene_id!r}"
            ) from exc
        except OSError as exc:
            raise AssetProbeError(
                f"Failed to invoke ffprobe ({ffprobe_bin}) for {path} "
                f"(scene {scene.scene_id!r}): {exc}"
            ) from exc

        if result.returncode != 0:
            stderr = (result.stderr or "").strip()
            detail = f": {stderr}" if stderr else ""
            raise AssetProbeError(
                f"ffprobe exited with code {result.returncode} probing "
                f"{path} for scene {scene.scene_id!r}{detail}"
            )

        try:
            info = json.loads(result.stdout or "")
        except json.JSONDecodeError as exc:
            raise AssetProbeError(
                f"ffprobe produced malformed JSON for {path} "
                f"(scene {scene.scene_id!r}): {exc}"
            ) from exc

        if not isinstance(info, dict):
            raise AssetProbeError(
                f"ffprobe returned unexpected JSON root type {type(info).__name__} "
                f"for {path} (scene {scene.scene_id!r})"
            )

        streams = info.get("streams")
        video_stream: Optional[dict[str, Any]] = None
        if isinstance(streams, list):
            for stream in streams:
                if isinstance(stream, dict) and stream.get("codec_type") == "video":
                    video_stream = stream
                    break

        if video_stream is None:
            raise AssetValidationError(
                f"Local video for scene {scene.scene_id!r} ({path.name}) contains no video stream"
            )

        vid_width = _parse_positive_int(video_stream.get("width"))
        vid_height = _parse_positive_int(video_stream.get("height"))
        if vid_width is None or vid_height is None:
            raise AssetValidationError(
                f"Local video for scene {scene.scene_id!r} ({path.name}) has missing or "
                f"non-positive dimensions (width={video_stream.get('width')!r}, "
                f"height={video_stream.get('height')!r})"
            )

        rotation = _extract_rotation_degrees(video_stream)
        if rotation is not None and abs(int(round(rotation))) % 180 == 90:
            vid_width, vid_height = vid_height, vid_width

        if self._require_portrait and vid_height <= vid_width:
            raise AssetValidationError(
                f"Local video for scene {scene.scene_id!r} ({path.name}) has non-portrait "
                f"orientation ({vid_width}x{vid_height}); portrait orientation "
                f"(height > width) is required"
            )

        raw_duration = video_stream.get("duration")
        if _is_missing_duration(raw_duration):
            fmt = info.get("format")
            raw_duration = fmt.get("duration") if isinstance(fmt, dict) else None

        duration_sec = _parse_finite_float(raw_duration)
        if duration_sec is None or duration_sec <= 0.0:
            raise AssetValidationError(
                f"Local video for scene {scene.scene_id!r} ({path.name}) has missing or "
                f"invalid duration ({raw_duration!r}); a positive finite duration is required"
            )

        min_required = scene.duration_sec - self._duration_tolerance_sec - _FLOAT_EPS
        if duration_sec < min_required:
            raise AssetValidationError(
                f"Local video for scene {scene.scene_id!r} ({path.name}) is too short: "
                f"duration is {duration_sec:.3f}s, but scene requires {scene.duration_sec:.3f}s "
                f"(tolerance {self._duration_tolerance_sec:.4f}s)"
            )

        if include_audio:
            return vid_width, vid_height, duration_sec, any(
                isinstance(s, dict) and s.get("codec_type") == "audio" for s in streams
            )
        return vid_width, vid_height, duration_sec

    def acquire(
        self,
        scene: Scene,
        *,
        output_dir: Optional[Path] = None,
        seed: int = 0,
        width: int = VIDEO_WIDTH,
        height: int = VIDEO_HEIGHT,
    ) -> ResolvedAsset:
        """Validate ``scene.asset_path`` inside ``asset_root`` and return a ``ResolvedAsset``."""
        del output_dir, seed, width, height

        if not isinstance(scene.asset_path, str) or not scene.asset_path.strip():
            raise AssetValidationError(
                f"Scene {scene.scene_id!r} requires a non-empty asset_path for the 'local' provider"
            )

        try:
            validate_path_within_asset_root(scene.asset_path, self.asset_root)
        except ValueError as exc:
            raise AssetValidationError(
                f"Invalid local asset path for scene {scene.scene_id!r}: {exc}"
            ) from exc

        raw = Path(scene.asset_path).expanduser()
        candidate = raw if raw.is_absolute() else (self.asset_root / raw)
        resolved = candidate.resolve(strict=False)

        if not resolved.exists():
            raise AssetNotFoundError(
                f"Local asset for scene {scene.scene_id!r} not found at {resolved} "
                f"(asset_root={self.asset_root})"
            )
        if not resolved.is_file():
            raise AssetValidationError(
                f"Local asset for scene {scene.scene_id!r} is not a file: {resolved}"
            )

        allowed_all = self._allowed_image_extensions | self._allowed_video_extensions
        resolved_ext = resolved.suffix.lower()
        raw_ext = raw.suffix.lower()

        if resolved_ext not in allowed_all:
            raise self._unsupported_extension_error(scene.scene_id, resolved_ext, resolved.name)
        if raw_ext and raw_ext != resolved_ext and raw_ext not in allowed_all:
            raise self._unsupported_extension_error(scene.scene_id, raw_ext, raw.name)

        media_type: MediaType
        duration_sec: Optional[float]

        if resolved_ext in self._allowed_image_extensions:
            media_type = "image"
            asset_width, asset_height = _read_image_dimensions(resolved, resolved_ext)
            if self._require_portrait and asset_height <= asset_width:
                raise AssetValidationError(
                    f"Local image for scene {scene.scene_id!r} ({resolved.name}) has non-portrait "
                    f"orientation ({asset_width}x{asset_height}); portrait orientation "
                    f"(height > width) is required"
                )
            duration_sec = None
        else:
            media_type = "video"
            asset_width, asset_height, duration_sec = self._probe_video(resolved, scene)

        return ResolvedAsset(
            scene_id=scene.scene_id,
            provider=self.name,
            media_type=media_type,
            path=resolved,
            relative_path=resolved.relative_to(self.asset_root).as_posix(),
            width=asset_width,
            height=asset_height,
            duration_sec=duration_sec,
        )
