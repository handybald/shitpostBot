"""Offline unit tests for src/assets/ AssetProvider implementations (BOT-020).

All tests run under tests/conftest.py's autouse ``no_real_network`` fixture and
use synthetic local image fixtures plus fake executable ``ffprobe`` shims so no
network access or real FFmpeg installation is required.
"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path
from typing import Any, Optional

import pytest

from src.assets import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
    AiVideoProvider,
    AssetError,
    AssetNotFoundError,
    AssetProbeError,
    AssetProvider,
    AssetProviderRegistry,
    AssetValidationError,
    FakeAssetProvider,
    KNOWN_UNCONFIGURED_SOURCES,
    LocalAssetProvider,
    MFluxImageProvider,
    ProviderNotConfiguredError,
    ResolvedAsset,
    UnknownAssetProviderError,
    create_default_registry,
)
from src.content_plan import ContentPlan, FRAME_TOLERANCE_SEC, Scene
from src.utils.config_loader import Config
from src.utils.executables import ExecutableNotFoundError


# ---------------------------------------------------------------------------
# Binary fixture builders (stdlib only, no Pillow/FFmpeg)
# ---------------------------------------------------------------------------


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(data, zlib.crc32(chunk_type)) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _write_png(path: Path, width: int, height: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = (b"\x00" + (b"\x10\x20\x30" * width)) * height
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw, level=1))
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(png_bytes)
    return path


def _write_jpeg(
    path: Path,
    width: int,
    height: int,
    *,
    sof_marker: int = 0xC0,
    with_app0_and_padding: bool = True,
) -> Path:
    """Build a minimal valid JPEG header containing an SOF segment."""
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = [b"\xff\xd8"]
    if with_app0_and_padding:
        app0_payload = b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        parts.append(b"\xff\xe0" + struct.pack(">H", len(app0_payload) + 2) + app0_payload)
        # Standalone marker + 0xFF fill padding before SOF
        parts.append(b"\xff\x01\xff\xff")
    sof_payload = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    parts.append(bytes([0xFF, sof_marker]) + struct.pack(">H", len(sof_payload) + 2) + sof_payload)
    parts.append(b"\xff\xd9")
    path.write_bytes(b"".join(parts))
    return path


def _write_webp_vp8(path: Path, width: int, height: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame_tag = b"\x00\x00\x00"
    start_code = b"\x9d\x01\x2a"
    dims = struct.pack("<HH", width & 0x3FFF, height & 0x3FFF)
    vp8_payload = frame_tag + start_code + dims
    riff_body = b"WEBP" + b"VP8 " + struct.pack("<I", len(vp8_payload)) + vp8_payload
    path.write_bytes(b"RIFF" + struct.pack("<I", len(riff_body)) + riff_body)
    return path


def _write_webp_vp8l(path: Path, width: int, height: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    bits = ((width - 1) & 0x3FFF) | (((height - 1) & 0x3FFF) << 14)
    vp8l_payload = b"\x2f" + struct.pack("<I", bits) + b"\x00"
    riff_body = b"WEBP" + b"VP8L" + struct.pack("<I", len(vp8l_payload)) + vp8l_payload
    path.write_bytes(b"RIFF" + struct.pack("<I", len(riff_body)) + riff_body)
    return path


def _write_webp_vp8x(path: Path, width: int, height: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = b"\x00\x00\x00\x00"
    w_bytes = (width - 1).to_bytes(3, "little")
    h_bytes = (height - 1).to_bytes(3, "little")
    vp8x_payload = flags + w_bytes + h_bytes
    riff_body = b"WEBP" + b"VP8X" + struct.pack("<I", len(vp8x_payload)) + vp8x_payload
    path.write_bytes(b"RIFF" + struct.pack("<I", len(riff_body)) + riff_body)
    return path


def _make_fake_ffprobe(
    directory: Path,
    *,
    stdout_payload: Optional[dict[str, Any]] = None,
    raw_stdout: Optional[str] = None,
    stderr: str = "",
    exit_code: int = 0,
    sleep_sec: float = 0.0,
    name: str = "fake-ffprobe",
) -> Path:
    """Create a tiny executable script acting as ffprobe for offline tests."""
    script_path = directory / name
    out_text = json.dumps(stdout_payload) if stdout_payload is not None else (raw_stdout or "")
    lines = ["#!/bin/sh"]
    if sleep_sec > 0:
        lines.append(f"sleep {sleep_sec}")
    if out_text:
        lines.append("cat <<'__FFPROBE_OUT__'")
        lines.append(out_text)
        lines.append("__FFPROBE_OUT__")
    if stderr:
        lines.append("cat <<'__FFPROBE_ERR__' >&2")
        lines.append(stderr)
        lines.append("__FFPROBE_ERR__")
    lines.append(f"exit {exit_code}")
    script_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    script_path.chmod(0o755)
    return script_path


def _make_scene(
    *,
    scene_id: str = "scene-1",
    start_sec: float = 0.0,
    duration_sec: float = 6.0,
    visual_prompt: str = "moody neon street at midnight, vertical 9:16",
    asset_source: str = "local",
    asset_path: Optional[str] = None,
    asset_root: Optional[Path] = None,
) -> Scene:
    data: dict[str, Any] = {
        "scene_id": scene_id,
        "start_sec": start_sec,
        "end_sec": start_sec + duration_sec,
        "duration_sec": duration_sec,
        "visual_prompt": visual_prompt,
        "negative_prompt": "",
        "asset_source": asset_source,
        "asset_path": asset_path,
        "motion_preset": "push_in",
        "transition": "cut",
        "color_grade": "neutral",
        "on_screen_text": None,
    }
    if asset_root is not None:
        return Scene.model_validate(data, context={"asset_root": asset_root})
    return Scene.model_validate(data)


def _make_unchecked_scene(
    *,
    scene_id: str = "scene-escape",
    duration_sec: float = 5.0,
    asset_source: str = "local",
    asset_path: Optional[str] = None,
) -> Scene:
    """Bypass Scene pydantic validation to test LocalAssetProvider's own defenses."""
    return Scene.model_construct(
        scene_id=scene_id,
        start_sec=0.0,
        end_sec=duration_sec,
        duration_sec=duration_sec,
        visual_prompt="test prompt",
        negative_prompt="",
        asset_source=asset_source,
        asset_path=asset_path,
        motion_preset="static",
        transition="cut",
        color_grade="neutral",
        on_screen_text=None,
    )


def _make_plan(asset_root: Path, *, seed: int = 42, asset_source: str = "mflux") -> ContentPlan:
    return ContentPlan.validate_with_asset_root(
        {
            "plan_id": "plan-bot-020",
            "language": "en",
            "duration_sec": 12.0,
            "fps": 30,
            "width": 1080,
            "height": 1920,
            "seed": seed,
            "scenes": [
                {
                    "scene_id": "scene-1",
                    "start_sec": 0.0,
                    "end_sec": 6.0,
                    "duration_sec": 6.0,
                    "visual_prompt": "rainy city alley at dusk",
                    "asset_source": asset_source,
                    "motion_preset": "push_in",
                    "transition": "fade",
                },
                {
                    "scene_id": "scene-2",
                    "start_sec": 6.0,
                    "end_sec": 12.0,
                    "duration_sec": 6.0,
                    "visual_prompt": "neon diner window reflections",
                    "asset_source": asset_source,
                    "motion_preset": "pan_right",
                    "transition": "cut",
                },
            ],
            "hook": "Watch until the end",
            "caption": "Midnight reflections",
        },
        asset_root=asset_root,
    )


# ---------------------------------------------------------------------------
# Protocol conformance
# ---------------------------------------------------------------------------


def test_providers_conform_to_asset_provider_protocol(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()

    local = LocalAssetProvider(asset_root=root)
    fake = FakeAssetProvider(asset_root=root)
    ai_video = AiVideoProvider()

    assert isinstance(local, AssetProvider)
    assert isinstance(fake, AssetProvider)
    assert isinstance(ai_video, AssetProvider)
    assert local.name == "local"
    assert fake.name == "fake"
    assert ai_video.name == "ai_video"


# ---------------------------------------------------------------------------
# LocalAssetProvider — images
# ---------------------------------------------------------------------------


def test_local_provider_accepts_portrait_png_relative_absolute_and_symlink(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    img = _write_png(root / "clips" / "portrait.png", 1080, 1920)
    link = root / "alias.png"
    link.symlink_to(img)

    provider = LocalAssetProvider(asset_root=root)

    for raw_path in ("clips/portrait.png", str(img), "alias.png"):
        scene = _make_scene(asset_path=raw_path, asset_root=root)
        result = provider.acquire(scene)

        assert isinstance(result, ResolvedAsset)
        assert result.scene_id == "scene-1"
        assert result.provider == "local"
        assert result.media_type == "image"
        assert result.path == img.resolve()
        assert result.relative_path == "clips/portrait.png"
        assert result.width == 1080
        assert result.height == 1920
        assert result.duration_sec is None


@pytest.mark.parametrize(
    ("filename", "writer", "expected_size"),
    [
        ("photo.jpg", lambda p: _write_jpeg(p, 720, 1280, sof_marker=0xC0), (720, 1280)),
        ("PHOTO.JPEG", lambda p: _write_jpeg(p, 1080, 1920, sof_marker=0xC2), (1080, 1920)),
        ("lossy.webp", lambda p: _write_webp_vp8(p, 540, 960), (540, 960)),
        ("lossless.webp", lambda p: _write_webp_vp8l(p, 1080, 1920), (1080, 1920)),
        ("extended.WEBP", lambda p: _write_webp_vp8x(p, 900, 1600), (900, 1600)),
    ],
)
def test_local_provider_accepts_portrait_jpeg_and_webp_variants(
    tmp_path: Path,
    filename: str,
    writer: Any,
    expected_size: tuple[int, int],
) -> None:
    root = tmp_path / "assets"
    file_path = writer(root / filename)

    provider = LocalAssetProvider(asset_root=root)
    scene = _make_scene(asset_path=filename, asset_root=root)
    result = provider.acquire(scene)

    assert result.media_type == "image"
    assert result.path == file_path.resolve()
    assert result.relative_path == filename
    assert (result.width, result.height) == expected_size
    assert result.duration_sec is None


def test_local_provider_reads_asset_root_from_config(tmp_path: Path) -> None:
    root = tmp_path / "synced_assets"
    _write_png(root / "bg.png", 360, 640)
    cfg = Config({"paths": {"asset_root": str(root)}})

    provider = LocalAssetProvider(config=cfg)
    scene = _make_scene(asset_path="bg.png", asset_root=root)
    result = provider.acquire(scene)

    assert result.width == 360
    assert result.height == 640
    assert result.relative_path == "bg.png"


def test_local_provider_rejects_missing_file_directory_and_none_asset_path(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    subdir = root / "folder"
    subdir.mkdir(parents=True)
    provider = LocalAssetProvider(asset_root=root)

    with pytest.raises(AssetNotFoundError) as missing_exc:
        provider.acquire(_make_scene(asset_path="missing.png", asset_root=root))
    assert "missing.png" in str(missing_exc.value)
    assert isinstance(missing_exc.value, FileNotFoundError)
    assert isinstance(missing_exc.value, AssetError)

    with pytest.raises(AssetValidationError, match="not a file"):
        provider.acquire(_make_scene(asset_path="folder", asset_root=root))

    with pytest.raises(AssetValidationError, match="asset_path"):
        provider.acquire(_make_scene(asset_path=None, asset_root=root))


@pytest.mark.parametrize("bad_name", ["anim.gif", "pic.bmp", "notes.txt", "track.mp3", "noext"])
def test_local_provider_rejects_unsupported_extensions(tmp_path: Path, bad_name: str) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / bad_name).write_bytes(b"placeholder")
    provider = LocalAssetProvider(asset_root=root)

    with pytest.raises(AssetValidationError) as exc_info:
        provider.acquire(_make_scene(asset_path=bad_name, asset_root=root))

    msg = str(exc_info.value)
    assert "Unsupported asset extension" in msg
    assert ".png" in msg
    assert ".mp4" in msg


def test_local_provider_rejects_symlink_masking_disallowed_extension(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    disallowed = root / "secret.txt"
    disallowed.write_text("not an image", encoding="utf-8")
    masked_link = root / "masked.png"
    masked_link.symlink_to(disallowed)

    real_png = _write_png(root / "real.png", 1080, 1920)
    bad_ext_link = root / "looks_bad.txt"
    bad_ext_link.symlink_to(real_png)

    provider = LocalAssetProvider(asset_root=root)

    with pytest.raises(AssetValidationError, match="Unsupported asset extension"):
        provider.acquire(_make_scene(asset_path="masked.png", asset_root=root))

    with pytest.raises(AssetValidationError, match="Unsupported asset extension"):
        provider.acquire(_make_scene(asset_path="looks_bad.txt", asset_root=root))


@pytest.mark.parametrize(
    ("filename", "payload"),
    [
        ("corrupt.png", b"not a png at all"),
        ("truncated.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"),
        ("zero_dim.png", b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 0, 100)),
        ("corrupt.jpg", b"not a jpeg"),
        ("no_sof.jpg", b"\xff\xd8\xff\xd9"),
        ("truncated_seg.jpg", b"\xff\xd8\xff\xe0\x00\x20short"),
        ("corrupt.webp", b"RIFF\x10\x00\x00\x00WEBPBAD!\x00\x00\x00\x00"),
        ("truncated_vp8.webp", b"RIFF\x10\x00\x00\x00WEBPVP8 \x04\x00\x00\x00\x00\x00\x00"),
        ("bad_vp8l.webp", b"RIFF\x10\x00\x00\x00WEBPVP8L\x05\x00\x00\x00\x00\x00\x00\x00\x00"),
    ],
)
def test_local_provider_rejects_corrupt_or_truncated_images(
    tmp_path: Path,
    filename: str,
    payload: bytes,
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / filename).write_bytes(payload)
    provider = LocalAssetProvider(asset_root=root)

    with pytest.raises(AssetValidationError):
        provider.acquire(_make_scene(asset_path=filename, asset_root=root))


@pytest.mark.parametrize(("width", "height"), [(1920, 1080), (1080, 1080)])
def test_local_provider_rejects_non_portrait_images(
    tmp_path: Path, width: int, height: int
) -> None:
    root = tmp_path / "assets"
    _write_png(root / "bad_orient.png", width, height)
    provider = LocalAssetProvider(asset_root=root)

    with pytest.raises(AssetValidationError) as exc_info:
        provider.acquire(_make_scene(asset_path="bad_orient.png", asset_root=root))

    msg = str(exc_info.value).lower()
    assert f"{width}x{height}" in msg
    assert "portrait" in msg


def test_local_provider_rejects_out_of_root_and_symlink_escapes(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    outside_dir = tmp_path / "outside"
    outside_img = _write_png(outside_dir / "leak.png", 1080, 1920)

    symlink_file_escape = root / "escape.png"
    symlink_file_escape.symlink_to(outside_img)

    symlink_dir_escape = root / "escape_dir"
    symlink_dir_escape.symlink_to(outside_dir)

    provider = LocalAssetProvider(asset_root=root)

    for bad_path in (
        "../outside/leak.png",
        str(outside_img),
        "escape.png",
        "escape_dir/leak.png",
    ):
        scene = _make_unchecked_scene(asset_path=bad_path)
        with pytest.raises(AssetValidationError):
            provider.acquire(scene)


# ---------------------------------------------------------------------------
# LocalAssetProvider — videos (fake ffprobe executable)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("filename", ["clip.mp4", "clip.MOV", "clip.webm", "clip.mkv"])
def test_local_provider_accepts_valid_portrait_videos(tmp_path: Path, filename: str) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    video_file = root / filename
    video_file.write_bytes(b"fake video bytes")

    ffprobe = _make_fake_ffprobe(
        tmp_path,
        stdout_payload={
            "streams": [
                {
                    "codec_type": "video",
                    "width": 1080,
                    "height": 1920,
                    "duration": "8.500",
                }
            ],
            "format": {"duration": "8.500"},
        },
    )
    cfg = Config({"tools": {"ffprobe_bin": str(ffprobe)}})
    provider = LocalAssetProvider(asset_root=root, config=cfg)

    scene = _make_scene(asset_path=filename, duration_sec=6.0, asset_root=root)
    result = provider.acquire(scene)

    assert result.media_type == "video"
    assert result.provider == "local"
    assert result.path == video_file.resolve()
    assert result.relative_path == filename
    assert result.width == 1080
    assert result.height == 1920
    assert result.duration_sec == pytest.approx(8.5)


def test_local_provider_accepts_video_within_one_frame_tolerance_and_format_duration_fallback(
    tmp_path: Path,
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / "exact.webm").write_bytes(b"fake webm")

    # Stream duration is "N/A" (common in WebM/MKV); fall back to format.duration.
    almost_six = 6.0 - FRAME_TOLERANCE_SEC
    ffprobe = _make_fake_ffprobe(
        tmp_path,
        stdout_payload={
            "streams": [
                {
                    "codec_type": "video",
                    "width": 720,
                    "height": 1280,
                    "duration": "N/A",
                }
            ],
            "format": {"duration": f"{almost_six:.9f}"},
        },
    )
    cfg = Config({"tools": {"ffprobe_bin": str(ffprobe)}})
    provider = LocalAssetProvider(asset_root=root, config=cfg)

    result = provider.acquire(_make_scene(asset_path="exact.webm", duration_sec=6.0, asset_root=root))
    assert result.media_type == "video"
    assert result.duration_sec == pytest.approx(almost_six)


@pytest.mark.parametrize(
    "stream_extra",
    [
        {"side_data_list": [{"side_data_type": "Display Matrix", "rotation": -90}]},
        {"side_data_list": [{"side_data_type": "Display Matrix", "rotation": 90}]},
        {"tags": {"rotate": "90"}},
        # Both tags.rotate and side_data_list present simultaneously must only swap once.
        {
            "tags": {"rotate": "90"},
            "side_data_list": [{"side_data_type": "Display Matrix", "rotation": -90}],
        },
    ],
)
def test_local_provider_accounts_for_video_rotation_metadata(
    tmp_path: Path, stream_extra: dict[str, Any]
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / "rotated.mov").write_bytes(b"fake mov")

    video_stream: dict[str, Any] = {
        "codec_type": "video",
        "width": 1920,
        "height": 1080,
        "duration": "7.0",
        **stream_extra,
    }
    ffprobe = _make_fake_ffprobe(tmp_path, stdout_payload={"streams": [video_stream]})
    cfg = Config({"tools": {"ffprobe_bin": str(ffprobe)}})
    provider = LocalAssetProvider(asset_root=root, config=cfg)

    result = provider.acquire(_make_scene(asset_path="rotated.mov", duration_sec=6.0, asset_root=root))
    assert result.width == 1080
    assert result.height == 1920


@pytest.mark.parametrize(("width", "height"), [(1920, 1080), (1080, 1080)])
def test_local_provider_rejects_non_portrait_videos(
    tmp_path: Path, width: int, height: int
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / "wide.mp4").write_bytes(b"fake mp4")

    ffprobe = _make_fake_ffprobe(
        tmp_path,
        stdout_payload={
            "streams": [
                {"codec_type": "video", "width": width, "height": height, "duration": "10.0"}
            ]
        },
    )
    cfg = Config({"tools": {"ffprobe_bin": str(ffprobe)}})
    provider = LocalAssetProvider(asset_root=root, config=cfg)

    with pytest.raises(AssetValidationError) as exc_info:
        provider.acquire(_make_scene(asset_path="wide.mp4", duration_sec=5.0, asset_root=root))

    msg = str(exc_info.value).lower()
    assert f"{width}x{height}" in msg
    assert "portrait" in msg


@pytest.mark.parametrize(
    ("payload", "expected_fragment"),
    [
        (
            {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "duration": "2.0"}]},
            "too short",
        ),
        (
            {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "duration": "0.0"}]},
            "duration",
        ),
        (
            {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "duration": "-3.5"}]},
            "duration",
        ),
        (
            {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "duration": "not-a-num"}]},
            "duration",
        ),
        (
            {"streams": [{"codec_type": "video", "width": 1080, "height": 1920}], "format": {}},
            "duration",
        ),
        (
            {"streams": [{"codec_type": "audio", "duration": "10.0"}]},
            "no video stream",
        ),
    ],
)
def test_local_provider_rejects_invalid_video_duration_and_missing_stream(
    tmp_path: Path,
    payload: dict[str, Any],
    expected_fragment: str,
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / "bad.mp4").write_bytes(b"fake mp4")

    ffprobe = _make_fake_ffprobe(tmp_path, stdout_payload=payload)
    cfg = Config({"tools": {"ffprobe_bin": str(ffprobe)}})
    provider = LocalAssetProvider(asset_root=root, config=cfg)

    with pytest.raises(AssetValidationError) as exc_info:
        provider.acquire(_make_scene(asset_path="bad.mp4", duration_sec=6.0, asset_root=root))

    assert expected_fragment in str(exc_info.value).lower()


def test_local_provider_raises_asset_probe_error_on_ffprobe_failure_and_bad_json(
    tmp_path: Path,
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / "clip.mp4").write_bytes(b"fake mp4")

    failing_ffprobe = _make_fake_ffprobe(
        tmp_path,
        exit_code=1,
        stderr="moov atom not found",
        name="ffprobe-fail",
    )
    provider_fail = LocalAssetProvider(
        asset_root=root,
        config=Config({"tools": {"ffprobe_bin": str(failing_ffprobe)}}),
    )
    with pytest.raises(AssetProbeError, match="moov atom not found"):
        provider_fail.acquire(_make_scene(asset_path="clip.mp4", asset_root=root))

    malformed_ffprobe = _make_fake_ffprobe(
        tmp_path,
        raw_stdout="{not valid json",
        exit_code=0,
        name="ffprobe-bad-json",
    )
    provider_bad_json = LocalAssetProvider(
        asset_root=root,
        config=Config({"tools": {"ffprobe_bin": str(malformed_ffprobe)}}),
    )
    with pytest.raises(AssetProbeError, match="JSON"):
        provider_bad_json.acquire(_make_scene(asset_path="clip.mp4", asset_root=root))

    slow_ffprobe = _make_fake_ffprobe(
        tmp_path,
        sleep_sec=2.0,
        stdout_payload={"streams": []},
        name="ffprobe-slow",
    )
    provider_timeout = LocalAssetProvider(
        asset_root=root,
        config=Config({"tools": {"ffprobe_bin": str(slow_ffprobe)}}),
        ffprobe_timeout_sec=0.05,
    )
    with pytest.raises(AssetProbeError, match="timed out"):
        provider_timeout.acquire(_make_scene(asset_path="clip.mp4", asset_root=root))


def test_local_provider_propagates_executable_not_found_when_ffprobe_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    (root / "clip.mp4").write_bytes(b"fake mp4")
    monkeypatch.setattr("src.utils.executables.shutil.which", lambda _name: None)

    provider = LocalAssetProvider(asset_root=root, config=Config({}))

    with pytest.raises(ExecutableNotFoundError) as exc_info:
        provider.acquire(_make_scene(asset_path="clip.mp4", asset_root=root))

    assert exc_info.value.name == "ffprobe"
    assert "tools.ffprobe_bin" in str(exc_info.value)


# ---------------------------------------------------------------------------
# FakeAssetProvider
# ---------------------------------------------------------------------------


def test_fake_provider_is_deterministic_offline_and_passes_local_validation(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    out_dir = root / "generated"

    fake = FakeAssetProvider(asset_root=root)
    local = LocalAssetProvider(asset_root=root)
    scene = _make_scene(scene_id="scene-intro", visual_prompt="neon skyline in rain", asset_source="mflux")

    first = fake.acquire(scene, output_dir=out_dir, seed=123, width=1080, height=1920)
    first_bytes = first.path.read_bytes()

    second = fake.acquire(scene, output_dir=out_dir, seed=123, width=1080, height=1920)
    second_bytes = second.path.read_bytes()

    assert first.path == second.path
    assert first.path.parent == out_dir.resolve()
    assert first_bytes == second_bytes
    assert first.media_type == "image"
    assert first.provider == "fake"
    assert first.width == 1080
    assert first.height == 1920
    assert first.duration_sec is None
    assert first.seed == 123
    assert first.relative_path is not None
    assert first.relative_path.startswith("generated/")
    assert "sha256" in first.metadata

    # Changing seed, scene_id, or visual_prompt changes path and bytes
    diff_seed = fake.acquire(scene, output_dir=out_dir, seed=124, width=1080, height=1920)
    diff_id = fake.acquire(
        _make_scene(scene_id="scene-other", visual_prompt="neon skyline in rain", asset_source="mflux"),
        output_dir=out_dir,
        seed=123,
        width=1080,
        height=1920,
    )
    diff_prompt = fake.acquire(
        _make_scene(scene_id="scene-intro", visual_prompt="sunny desert highway", asset_source="mflux"),
        output_dir=out_dir,
        seed=123,
        width=1080,
        height=1920,
    )
    assert diff_seed.path != first.path
    assert diff_seed.path.read_bytes() != first_bytes
    assert diff_id.path != first.path
    assert diff_id.path.read_bytes() != first_bytes
    assert diff_prompt.path != first.path
    assert diff_prompt.path.read_bytes() != first_bytes

    # Round-trip: generated portrait PNG passes LocalAssetProvider validation
    local_scene = _make_scene(
        scene_id=scene.scene_id,
        asset_source="local",
        asset_path=first.relative_path,
        asset_root=root,
    )
    validated = local.acquire(local_scene)
    assert validated.media_type == "image"
    assert validated.path == first.path
    assert validated.width == 1080
    assert validated.height == 1920


def test_fake_provider_defaults_to_asset_root_fake_subdir_and_sanitizes_scene_id(
    tmp_path: Path,
) -> None:
    root = tmp_path / "assets"
    fake = FakeAssetProvider(asset_root=root)

    unsafe_scene = _make_scene(scene_id="../../escape/../../evil", asset_source="mflux")
    result = fake.acquire(unsafe_scene, seed=0)

    expected_dir = (root / "fake").resolve()
    assert result.path.parent == expected_dir
    assert result.path.is_relative_to(expected_dir)
    assert result.path.is_file()
    assert result.relative_path is not None
    assert result.relative_path.startswith("fake/")
    assert ".." not in result.path.name


@pytest.mark.parametrize(("width", "height"), [(0, 1920), (-10, 1920), (1080, 0), (1080, -1)])
def test_fake_provider_rejects_non_positive_dimensions(
    tmp_path: Path, width: int, height: int
) -> None:
    fake = FakeAssetProvider(asset_root=tmp_path / "assets")
    scene = _make_scene(asset_source="mflux")

    with pytest.raises(AssetValidationError):
        fake.acquire(scene, width=width, height=height)


# ---------------------------------------------------------------------------
# AiVideoProvider
# ---------------------------------------------------------------------------


def test_ai_video_provider_raises_provider_not_configured_error() -> None:
    provider = AiVideoProvider()
    scene = _make_scene(asset_source="ai_video")

    with pytest.raises(ProviderNotConfiguredError) as exc_info:
        provider.acquire(scene)

    assert "not configured" in str(exc_info.value).lower()
    assert str(exc_info.value) == "ai_video provider not configured"


# ---------------------------------------------------------------------------
# AssetProviderRegistry
# ---------------------------------------------------------------------------


def test_default_registry_exposes_local_fake_mflux_and_ai_video(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    registry = create_default_registry(asset_root=root)

    assert registry.available_providers() == ("ai_video", "fake", "local", "mflux")
    assert registry.has("local")
    assert registry.has("fake")
    assert registry.has("ai_video")
    assert registry.has("mflux")
    assert isinstance(registry.get("mflux"), MFluxImageProvider)
    assert "mflux" in KNOWN_UNCONFIGURED_SOURCES
    assert ALLOWED_IMAGE_EXTENSIONS == frozenset({".png", ".jpg", ".jpeg", ".webp"})
    assert ALLOWED_VIDEO_EXTENSIONS == frozenset({".mp4", ".mov", ".webm", ".mkv"})


@pytest.mark.parametrize("stock_name", ["pexels", "pixabay", "reddit", "youtube", "stock"])
def test_registry_rejects_stock_and_unknown_providers_without_fallback(
    tmp_path: Path, stock_name: str
) -> None:
    registry = create_default_registry(asset_root=tmp_path / "assets")

    with pytest.raises(UnknownAssetProviderError):
        registry.get(stock_name)


def test_registry_raises_not_configured_for_mflux_and_ai_video_without_fallback(
    tmp_path: Path,
) -> None:
    root = tmp_path / "assets"
    registry = create_default_registry(asset_root=root)

    with pytest.raises(ProviderNotConfiguredError, match="not configured"):
        AssetProviderRegistry().get("mflux")

    mflux_scene = _make_scene(asset_source="mflux")
    with pytest.raises(ProviderNotConfiguredError, match="not configured"):
        AssetProviderRegistry().acquire_for_scene(mflux_scene)

    ai_scene = _make_scene(asset_source="ai_video")
    with pytest.raises(ProviderNotConfiguredError, match="not configured"):
        registry.acquire_for_scene(ai_scene)


def test_registry_registration_rules_and_acquire_for_plan_override(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    registry = create_default_registry(asset_root=root)

    # Duplicate registration fails unless overwrite=True
    with pytest.raises(ValueError, match="already registered"):
        registry.register(FakeAssetProvider(asset_root=root))

    # Overwriting succeeds
    custom_fake = FakeAssetProvider(asset_root=root)
    registry.register(custom_fake, overwrite=True)
    assert registry.get("fake") is custom_fake

    # Invalid provider objects and blank names are rejected
    with pytest.raises(TypeError):
        registry.register(object())  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        registry.register(custom_fake, name="   ")

    # End-to-end acquire_for_plan with provider_override="fake"
    plan = _make_plan(root, seed=99, asset_source="mflux")
    out_dir = root / "plan_out"
    assets = registry.acquire_for_plan(plan, output_dir=out_dir, provider_override="fake")

    assert len(assets) == 2
    assert [asset.scene_id for asset in assets] == ["scene-1", "scene-2"]
    for asset in assets:
        assert asset.provider == "fake"
        assert asset.media_type == "image"
        assert asset.path.is_file()
        assert asset.width == 1080
        assert asset.height == 1920
        assert asset.seed == 99
