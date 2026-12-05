"""FakeAssetProvider for deterministic offline PNG fixtures (BOT-020)."""

from __future__ import annotations

import hashlib
import os
import re
import struct
import tempfile
import zlib
from pathlib import Path
from typing import Optional

from src.assets.protocol import AssetValidationError, ResolvedAsset
from src.content_plan.models import Scene, VIDEO_HEIGHT, VIDEO_WIDTH
from src.utils.config_loader import Config
from src.utils.paths import asset_root as get_asset_root

_PNG_SIGNATURE: bytes = b"\x89PNG\r\n\x1a\n"
_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _encode_deterministic_rgb_png(width: int, height: int, digest: bytes) -> bytes:
    """Build a valid 8-bit RGB PNG with deterministic horizontal color bands."""
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)

    band_count = 4
    colors = [digest[i * 3 : (i + 1) * 3] for i in range(band_count)]
    rows_per_band = height // band_count
    remainder = height % band_count

    scanlines: list[bytes] = []
    for idx, color in enumerate(colors):
        band_rows = rows_per_band + (1 if idx < remainder else 0)
        if band_rows > 0:
            row = b"\x00" + (color * width)
            scanlines.append(row * band_rows)

    compressed = zlib.compress(b"".join(scanlines), level=6)
    return (
        _PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr_data)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )


def _validate_dimension(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise AssetValidationError(f"{name} must be a positive integer (got {value!r})")
    return value


class FakeAssetProvider:
    """Generates deterministic local PNG image fixtures offline for tests."""

    name: str = "fake"

    def __init__(
        self,
        asset_root: Optional[Path | str] = None,
        *,
        config: Optional[Config] = None,
        default_width: int = VIDEO_WIDTH,
        default_height: int = VIDEO_HEIGHT,
    ) -> None:
        raw_root = Path(asset_root) if asset_root is not None else get_asset_root(config)
        self._asset_root: Path = raw_root.expanduser().resolve(strict=False)
        self._default_width = _validate_dimension(default_width, "default_width")
        self._default_height = _validate_dimension(default_height, "default_height")

    @property
    def asset_root(self) -> Path:
        """Resolved asset root used when no explicit output_dir is supplied."""
        return self._asset_root

    def acquire(
        self,
        scene: Scene,
        *,
        output_dir: Optional[Path] = None,
        seed: int = 0,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> ResolvedAsset:
        """Generate a deterministic local PNG for ``scene`` without network access."""
        resolved_width = _validate_dimension(
            self._default_width if width is None else width, "width"
        )
        resolved_height = _validate_dimension(
            self._default_height if height is None else height, "height"
        )

        target_dir = (
            Path(output_dir).expanduser().resolve(strict=False)
            if output_dir is not None
            else (self._asset_root / "fake").resolve(strict=False)
        )
        target_dir.mkdir(parents=True, exist_ok=True)

        key = f"{seed}|{scene.scene_id}|{scene.visual_prompt}|{resolved_width}x{resolved_height}"
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        digest_hex = digest.hex()

        safe_id = _SAFE_ID_RE.sub("_", scene.scene_id).strip("_")[:64] or "scene"
        filename = f"{safe_id}_{digest_hex[:12]}.png"
        target_path = (target_dir / filename).resolve(strict=False)

        if not target_path.is_relative_to(target_dir):
            raise AssetValidationError(
                f"Generated fake asset path {target_path} escapes target directory {target_dir}"
            )

        png_bytes = _encode_deterministic_rgb_png(resolved_width, resolved_height, digest)

        fd, tmp_name = tempfile.mkstemp(prefix=".fake_asset_", suffix=".tmp", dir=str(target_dir))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(png_bytes)
            os.replace(tmp_path, target_path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise

        relative_path = (
            target_path.relative_to(self._asset_root).as_posix()
            if target_path.is_relative_to(self._asset_root)
            else None
        )

        return ResolvedAsset(
            scene_id=scene.scene_id,
            provider=self.name,
            media_type="image",
            path=target_path,
            relative_path=relative_path,
            width=resolved_width,
            height=resolved_height,
            duration_sec=None,
            seed=seed,
            metadata={"sha256": digest_hex},
        )
