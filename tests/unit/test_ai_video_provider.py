"""All Kling SDK calls, downloads and probes are offline fakes."""

import builtins
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.assets import (
    AiVideoProvider,
    AiVideoSpendGuardError,
    AiVideoExecutionError,
    AiVideoTimeoutError,
    AiVideoDownloadError,
    AssetProvider,
    AssetValidationError,
    AssetProbeError,
    ProviderNotConfiguredError,
)
from src.assets.ai_video_provider import DEFAULT_AI_VIDEO_ENDPOINT
from src.content_plan.models import Scene
from src.utils.config_loader import Config


@pytest.fixture
def scene():
    return Scene(
        scene_id="s1",
        start_sec=0,
        end_sec=10,
        duration_sec=10,
        visual_prompt="One continuous dolly-in. No on-screen text, no gauges, no logos.",
        asset_source="ai_video",
        motion_preset="static",
        transition="cut",
    )


@pytest.fixture
def provider(tmp_path, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "fake-secret-for-test")
    client = Mock()
    client.subscribe.return_value = {
        "video": {"url": "https://example.invalid/video.mp4"}
    }
    download = Mock(side_effect=lambda url, path: path.write_bytes(b"mock-mp4"))
    p = AiVideoProvider(
        tmp_path,
        config=Config({}),
        allow_paid=True,
        fal_client=client,
        downloader=download,
        cost_stream=io.StringIO(),
    )
    monkeypatch.setattr(p, "_probe_video", Mock(return_value=(1080, 1920, 10.0, True)))
    return p


def test_generation_cache_and_portable_metadata(provider, scene, monkeypatch):
    assert isinstance(provider, AssetProvider)
    first = provider.acquire(scene, seed=7)
    assert first.metadata["paid_cost_usd"] == 1.97
    assert first.metadata["has_audio"] is True
    assert "$1.9700" in provider._cost_stream.getvalue()
    provider._fal_client.subscribe.assert_called_once_with(
        DEFAULT_AI_VIDEO_ENDPOINT,
        arguments=dict(
            prompt=scene.visual_prompt,
            duration=10,
            resolution="1080p",
            aspect_ratio="9:16",
            seed=7,
        ),
    )
    sidecar = first.path.with_suffix(".json")
    data = json.loads(sidecar.read_text())
    assert data["estimated_cost_usd"] == 1.97
    assert not Path(data["output_path"]).is_absolute()
    assert (
        "fake-secret" not in sidecar.read_text()
        and "https://" not in sidecar.read_text()
    )
    monkeypatch.delenv("FAL_KEY")
    second = provider.acquire(scene, seed=7, allow_paid=False)
    assert second.metadata["cached"] and second.metadata["paid_cost_usd"] == 0
    assert first.path == second.path
    assert (
        provider._fal_client.subscribe.call_count
        == provider._downloader.call_count
        == 1
    )
    assert provider._probe_video.call_count == 2


@pytest.mark.parametrize(
    "resolution,duration,cost",
    [("1080p", 10, 1.97), ("1080p", 5, 0.985), ("480p", 10, 0.49), ("480p", 5, 0.245)],
)
def test_prices_and_duration(provider, resolution, duration, cost):
    assert provider.estimate_cost_usd(duration, resolution) == cost
    assert provider.select_duration(5) == 5
    assert provider.select_duration(5.01) == 10


@pytest.mark.parametrize("opt_in,cap", [(False, 2), (True, 1.96)])
def test_spend_guard(provider, scene, opt_in, cap):
    provider._max_cost_usd = cap
    with pytest.raises(AiVideoSpendGuardError, match="1.9700"):
        provider.acquire(scene, allow_paid=opt_in)
    assert "$1.9700" in provider._cost_stream.getvalue()
    provider._fal_client.subscribe.assert_not_called()


@pytest.mark.parametrize("secret", [None, "", "your_fal_api_key_here"])
def test_missing_key(provider, scene, monkeypatch, secret):
    if secret is None:
        monkeypatch.delenv("FAL_KEY")
    else:
        monkeypatch.setenv("FAL_KEY", secret)
    with pytest.raises(ProviderNotConfiguredError, match="FAL_KEY"):
        provider.acquire(scene)
    provider._fal_client.subscribe.assert_not_called()


def test_missing_sdk(provider, scene, monkeypatch):
    provider._fal_client = None
    real_import = builtins.__import__

    def importer(name, *args, **kwargs):
        if name == "fal_client":
            raise ImportError("mock missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importer)
    with pytest.raises(ProviderNotConfiguredError, match="fal-client package"):
        provider.acquire(scene)


def test_api_failure_redacts_secret(provider, scene, caplog):
    provider._fal_client.subscribe.side_effect = RuntimeError(
        "fake-secret-for-test failed"
    )
    with pytest.raises(AiVideoExecutionError) as error:
        provider.acquire(scene)
    assert "fake-secret-for-test" not in str(error.value) + caplog.text
    assert "[REDACTED]" in str(error.value)
    assert error.value.__suppress_context__


def test_api_timeout_returns_without_waiting(provider, scene, monkeypatch):
    import threading

    event = threading.Event()
    provider._fal_client.subscribe.side_effect = lambda *a, **k: event.wait(2)
    provider._timeout_sec = 0.01
    try:
        with pytest.raises(AiVideoTimeoutError):
            provider.acquire(scene)
    finally:
        event.set()
    provider._downloader.assert_not_called()


@pytest.mark.parametrize(
    "response", [None, {}, {"video": {}}, {"video": {"url": "file:///secret"}}]
)
def test_bad_api_response(provider, scene, response):
    provider._fal_client.subscribe.return_value = response
    with pytest.raises(AiVideoExecutionError, match="URL"):
        provider.acquire(scene)


@pytest.mark.parametrize("failure", ["empty", "http", "probe", "short"])
def test_failed_regeneration_preserves_previous_pair(provider, scene, failure):
    first = provider.acquire(scene)
    old_clip, old_meta = (
        first.path.read_bytes(),
        first.path.with_suffix(".json").read_bytes(),
    )
    if failure == "empty":
        provider._downloader.side_effect = lambda url, path: None
    elif failure == "http":
        provider._downloader.side_effect = RuntimeError("fake-secret-for-test")
    elif failure == "probe":
        provider._probe_video.side_effect = AssetProbeError("probe failed")
    else:
        provider._probe_video.side_effect = AssetValidationError("too short")
    with pytest.raises((AiVideoDownloadError, AssetProbeError, AssetValidationError)):
        provider.acquire(scene, regenerate=True)
    assert first.path.read_bytes() == old_clip
    assert first.path.with_suffix(".json").read_bytes() == old_meta
    assert not list(first.path.parent.glob(".ai_video_*"))


@pytest.mark.parametrize(
    "change", ["prompt", "seed", "duration", "resolution", "regenerate"]
)
def test_cache_inputs(provider, scene, change):
    first = provider.acquire(scene)
    kwargs = {}
    if change == "prompt":
        scene = scene.model_copy(update={"visual_prompt": "Another shot"})
    if change == "seed":
        kwargs["seed"] = 1
    if change == "duration":
        scene = scene.model_copy(update={"duration_sec": 5})
    if change == "resolution":
        provider._resolution = "480p"
    if change == "regenerate":
        kwargs["regenerate"] = True
    second = provider.acquire(scene, **kwargs)
    assert provider._fal_client.subscribe.call_count == 2
    assert second.metadata["cached"] is False
    assert (first.path == second.path) == (change == "regenerate")


@pytest.mark.parametrize(
    "settings",
    [
        {"allow_paid": "bad"},
        {"max_cost_usd": -1},
        {"max_cost_usd": float("nan")},
        {"timeout_sec": 0},
        {"download_timeout_sec": float("inf")},
        {"resolution": "720p"},
        {"output_subdir": "../escape"},
    ],
)
def test_invalid_settings(tmp_path, settings):
    with pytest.raises(AssetValidationError):
        AiVideoProvider(tmp_path, config=Config({}), **settings)


def test_config_and_explicit_boolean_override(tmp_path):
    p = AiVideoProvider(
        tmp_path,
        config=Config({"assets": {"ai_video": {"allow_paid": "true"}}}),
        allow_paid=False,
    )
    assert p._allow_paid is False


@pytest.mark.parametrize(
    "streams,expected",
    [
        (
            [
                {
                    "codec_type": "video",
                    "width": 1080,
                    "height": 1920,
                    "duration": "10",
                },
                {"codec_type": "audio"},
            ],
            True,
        ),
        (
            [{"codec_type": "video", "width": 1080, "height": 1920, "duration": "10"}],
            False,
        ),
        (
            [{"codec_type": "video", "width": 1920, "height": 1080, "duration": "10"}],
            AssetValidationError,
        ),
        (
            [{"codec_type": "video", "width": 1080, "height": 1920, "duration": "3"}],
            AssetValidationError,
        ),
        ([], AssetValidationError),
    ],
)
def test_real_probe_validation(tmp_path, scene, monkeypatch, streams, expected):
    p = AiVideoProvider(tmp_path, config=Config({}))
    monkeypatch.setattr(
        "src.assets.local_provider.resolve_executable", lambda *a, **k: "ffprobe"
    )
    monkeypatch.setattr(
        "src.assets.local_provider.subprocess.run",
        lambda *a, **k: SimpleNamespace(
            returncode=0, stdout=json.dumps({"streams": streams})
        ),
    )
    if isinstance(expected, type):
        with pytest.raises(expected):
            p._probe_video(tmp_path / "clip.mp4", scene)
    else:
        assert p._probe_video(tmp_path / "clip.mp4", scene)[3] is expected


def test_failed_sidecar_commit_restores_old_clip(provider, scene, monkeypatch):
    import os

    first = provider.acquire(scene)
    old_pair = first.path.read_bytes(), first.path.with_suffix(".json").read_bytes()
    provider._downloader.side_effect = lambda url, path: path.write_bytes(b"new-clip")
    real_replace = os.replace

    def replace(src, dst):
        if str(src).endswith(".json.tmp"):
            raise OSError("mock metadata replacement failure")
        return real_replace(src, dst)

    monkeypatch.setattr("src.assets.ai_video_provider.os.replace", replace)
    with pytest.raises(AiVideoExecutionError, match="cache write failed"):
        provider.acquire(scene, regenerate=True)
    assert (
        first.path.read_bytes(),
        first.path.with_suffix(".json").read_bytes(),
    ) == old_pair
    assert not list(first.path.parent.glob(".ai_video_*"))


@pytest.mark.parametrize("status,body", [(403, b"error"), (200, b"")])
def test_http_download_errors(tmp_path, monkeypatch, status, body):
    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.status_code = status
    response.iter_content.return_value = [body]
    monkeypatch.setattr("requests.get", Mock(return_value=response))
    p = AiVideoProvider(tmp_path, config=Config({}))
    with pytest.raises(AiVideoDownloadError):
        p._download_video("https://example.invalid/clip", tmp_path / "download.mp4")


@pytest.mark.parametrize("returncode,stdout", [(1, ""), (0, "not-json"), (0, "[]")])
def test_probe_errors(tmp_path, scene, monkeypatch, returncode, stdout):
    p = AiVideoProvider(tmp_path, config=Config({}))
    monkeypatch.setattr(
        "src.assets.local_provider.resolve_executable", lambda *a, **k: "ffprobe"
    )
    monkeypatch.setattr(
        "src.assets.local_provider.subprocess.run",
        lambda *a, **k: SimpleNamespace(
            returncode=returncode, stdout=stdout, stderr="mock failure"
        ),
    )
    with pytest.raises(AssetProbeError):
        p._probe_video(tmp_path / "clip.mp4", scene)


def test_invalid_cache_needs_paid_opt_in(provider, scene):
    first = provider.acquire(scene)
    first.path.with_suffix(".json").write_text("{}")
    with pytest.raises(AiVideoSpendGuardError):
        provider.acquire(scene, allow_paid=False)
    assert provider._fal_client.subscribe.call_count == 1


def test_timeout_does_not_hold_cli_process_open(tmp_path):
    import subprocess
    import sys

    script = """
import os, threading
from types import SimpleNamespace
from src.assets import AiVideoProvider, AiVideoTimeoutError
from src.content_plan import Scene
from src.utils.config_loader import Config
os.environ['FAL_KEY'] = 'fake-subprocess-test-key'
client = SimpleNamespace(subscribe=lambda *a, **k: threading.Event().wait())
p = AiVideoProvider(config=Config({}), allow_paid=True, timeout_sec=.01, fal_client=client)
scene = Scene(scene_id='s', start_sec=0, end_sec=10, duration_sec=10,
    visual_prompt='Test', asset_source='ai_video', motion_preset='static', transition='cut')
try:
    p.acquire(scene)
except AiVideoTimeoutError:
    print('timeout handled')
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    assert "timeout handled" in result.stdout
