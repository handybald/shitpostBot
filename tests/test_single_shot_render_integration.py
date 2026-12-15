"""Offline BOT-034 integration: real local runner, Remotion, FFmpeg and gate.

Requires installed renderer dependencies and its pre-downloaded Chrome; never
downloads a browser or invokes a paid provider. Run with the normal pytest suite.
"""

import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from src.assets.ai_video_provider import AiVideoProvider
from src.rendering.local_runner import run_render_local
from src.rendering.quality_gate import validate_reel
from src.utils.config_loader import Config

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_single_shot_real_render_with_embedded_audio(monkeypatch, tmp_path: Path):
    renderer = REPO_ROOT / "renderer"
    for tool in ("node", "ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            pytest.skip(f"Real render prerequisite missing: {tool}")
    assert (renderer / "node_modules/@remotion/cli/remotion-cli.js").is_file(), (
        "Install renderer dependencies before running the integration render"
    )
    browsers = renderer / "node_modules/.remotion/chrome-headless-shell"
    if not any(p.is_file() for p in browsers.glob("**/chrome-headless-shell*")):
        pytest.skip("Pre-download Remotion Chrome before this offline integration test")

    # Fail before any SDK import or paid call, even if credentials exist on host.
    monkeypatch.delenv("FAL_KEY", raising=False)
    monkeypatch.setitem(sys.modules, "fal_client", None)

    def forbidden_paid_call(*args, **kwargs):
        pytest.fail("The offline local render attempted paid video acquisition")

    monkeypatch.setattr(AiVideoProvider, "acquire", forbidden_paid_call)
    config = Config({"assets": {"ai_video": {"allow_paid": False}}})

    root = tmp_path.resolve()
    assets = root / "assets"
    assets.mkdir()
    assert not (assets / "music").exists()
    source = assets / "single.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-nostdin", "-y",
            "-f", "lavfi", "-i", "color=c=0x203040:s=360x640:r=30:d=10",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=10",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-t", "10", str(source),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    plan = json.loads((renderer / "fixtures/props.json").read_text(encoding="utf-8"))["plan"]
    plan.update(
        plan_id="offline-single-shot",
        caption_style="edit",
        hook="MOST MEN\nBRAKE HERE.",
        punchline_words=["OPEN", "THROTTLE"],
        music_path=None,
        voiceover_text=None,
        voiceover_audio_path=None,
    )
    plan["scenes"] = [
        {
            **plan["scenes"][0],
            "asset_path": "single.mp4",
            "end_sec": 10.0,
            "duration_sec": 10.0,
            "motion_preset": "static",
            "on_screen_text": None,
        }
    ]
    plan_path = root / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    output = root / "output"
    manifest_path = root / "manifest.json"

    # Exercise the real local runner, Remotion, FFmpeg mastering, and quality gate.
    status = run_render_local(
        plan_paths=[plan_path],
        asset_root=assets,
        output_root=output,
        manifest_path=manifest_path,
        config=config,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = manifest["plans"][plan["plan_id"]]
    assert status == 0, entry
    assert entry["status"] == "succeeded", entry

    video = output / "offline-single-shot.mp4"
    assert video.is_file()
    metadata = json.loads((output / "offline-single-shot.render.json").read_text(encoding="utf-8"))
    gate = validate_reel(video, 10.0, config=config)
    assert gate.passed, gate.violations
    for metrics in (metadata["quality_gate"], gate.metrics):
        assert (metrics["width"], metrics["height"]) == (1080, 1920)
        assert metrics["fps"] == "30/1"
        assert metrics["duration_s"] == pytest.approx(10.0, abs=1 / 30)
        assert metrics["video_duration_s"] == pytest.approx(10.0, abs=1 / 30)
        assert metrics["audio_duration_s"] == pytest.approx(10.0, abs=1 / 30)
        assert metrics["video_codec"] == "h264"
        assert metrics["audio_codec"] == "aac"
        assert math.isfinite(metrics["integrated_lufs"])
        assert metrics["integrated_lufs"] == pytest.approx(-14.0, abs=1.5)
        assert math.isfinite(metrics["true_peak_dbtp"])
        assert metrics["true_peak_dbtp"] <= -1.0
    assert metadata["audio_mastering"]["true_peak_dbtp"] == -1.5

    # Check rendered frames: hook appears < 0.2 s and builds in two steps, then
    # clears while centred punchline words cut one at a time with the final word largest.
    def white_pixels(time_sec: float, crop: str) -> int:
        result = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-ss", str(time_sec), "-i", str(video),
                "-vf", f"crop={crop},format=gray", "-frames:v", "1",
                "-f", "rawvideo", "pipe:1",
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
        assert result.stdout
        return sum(value > 220 for value in result.stdout)

    assert white_pixels(0.0, "1080:600:0:0") == 0
    hook_step1 = white_pixels(0.1, "1080:600:0:0")
    hook_step2 = white_pixels(1.5, "1080:600:0:0")
    assert hook_step1 > 500
    assert hook_step2 > hook_step1
    assert white_pixels(6.0, "1080:700:0:650") == 0
    assert white_pixels(7.0, "1080:600:0:0") == 0
    word1 = white_pixels(7.0, "1080:700:0:650")
    word2 = white_pixels(9.0, "1080:700:0:650")
    assert word1 > 500
    assert word2 > word1
    print(f"Real single-shot gate metrics: {json.dumps(gate.metrics, sort_keys=True)}")
